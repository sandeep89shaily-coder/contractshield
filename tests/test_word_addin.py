# ══════════════════════════════════════════════════════════════
# WORD ADD-IN DELIVERY
#
# v9 shipped a working pane that a solo practitioner could not
# install: it needed npm, a dev-cert tool, an http server and a
# Trust Center visit. These tests cover the parts that replaced
# that, and in particular the certificate — because asking a user
# to trust a certificate is a real ask, and the narrowness of what
# they are trusting is the whole justification for it.
# ══════════════════════════════════════════════════════════════
import os
import pathlib
import ssl
import sys
import tempfile
import urllib.request

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core_service                                          # noqa: E402
import local_tls                                             # noqa: E402
from core_service import CoreService                          # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def issued_cert():
    d = tempfile.mkdtemp()
    return local_tls.generate_certificate(d)


# ── Certificate scope ────────────────────────────────────────
def test_certificate_covers_loopback_only(issued_cert):
    from cryptography import x509
    cert_path, _ = issued_cert
    cert = x509.load_pem_x509_certificate(open(cert_path, "rb").read())
    san = cert.extensions.get_extension_for_class(
        x509.SubjectAlternativeName).value
    names = {str(g.value) for g in san}
    assert names == {"localhost", "127.0.0.1", "::1"}, (
        "A certificate the user is asked to trust must not cover anything "
        "beyond this machine")


def test_certificate_is_not_a_certificate_authority(issued_cert):
    from cryptography import x509
    cert_path, _ = issued_cert
    cert = x509.load_pem_x509_certificate(open(cert_path, "rb").read())
    bc = cert.extensions.get_extension_for_class(x509.BasicConstraints).value
    assert bc.ca is False, (
        "A CA certificate in a user's root store could vouch for anything. "
        "This one must only identify itself")
    ku = cert.extensions.get_extension_for_class(x509.KeyUsage).value
    assert not ku.key_cert_sign


def test_private_key_is_owner_readable_only(issued_cert):
    if os.name == "nt":
        pytest.skip("POSIX permissions do not apply on Windows")
    _, key_path = issued_cert
    assert oct(os.stat(key_path).st_mode)[-3:] == "600"


def test_certificate_is_reused_not_reissued_on_every_launch():
    d = tempfile.mkdtemp()
    first = local_tls.ensure_certificate(d)
    fp1 = local_tls.certificate_fingerprint(first[0])
    second = local_tls.ensure_certificate(d)
    fp2 = local_tls.certificate_fingerprint(second[0])
    assert fp1 == fp2, (
        "Reissuing on each launch would leave a pile of stale trusted "
        "certificates in the user's store")


def test_fingerprint_is_displayable(issued_cert):
    fp = local_tls.certificate_fingerprint(issued_cert[0])
    assert len(fp.split(":")) == 32


# ── The pane host ────────────────────────────────────────────
@pytest.fixture(scope="module")
def running(issued_cert):
    cert_path, key_path = issued_cert
    api = core_service.serve(CoreService(), port=8833, background=True,
                             asset_root=str(ROOT))
    pane = core_service.serve(CoreService(), port=8834, background=True,
                              asset_root=str(ROOT), use_tls=True,
                              cert_path=cert_path, key_path=key_path)
    yield {"api": "http://127.0.0.1:8833", "pane": "https://127.0.0.1:8834",
           "cert": cert_path}
    api.shutdown()
    pane.shutdown()


def _get(url, cert=None):
    ctx = None
    if url.startswith("https"):
        ctx = ssl.create_default_context(cafile=cert)
        ctx.check_hostname = False
    return urllib.request.urlopen(url, context=ctx, timeout=10)


def test_pane_is_served_over_tls(running):
    r = _get(running["pane"] + "/taskpane.html", running["cert"])
    assert r.status == 200
    body = r.read().decode("utf-8")
    assert "ContractShield" in body
    assert "127.0.0.1:8733" in body, "The pane must call the local API"


def test_manifest_and_icons_are_served(running):
    r = _get(running["pane"] + "/manifest.xml", running["cert"])
    assert r.status == 200
    assert b"<OfficeApp" in r.read()
    for size in (16, 32, 64, 80):
        icon = _get(running["pane"] + f"/assets/icon-{size}.png",
                    running["cert"])
        assert icon.status == 200
        assert icon.read()[:8] == b"\x89PNG\r\n\x1a\n"


def test_api_health_reports_whether_the_pane_is_available(running):
    import json
    data = json.loads(_get(running["api"] + "/health").read())
    assert data["ok"] is True
    assert data["pane"] is True


def test_service_without_an_asset_root_serves_no_files():
    httpd = core_service.serve(CoreService(), port=8835, background=True)
    try:
        with pytest.raises(Exception):
            _get("http://127.0.0.1:8835/taskpane.html")
    finally:
        httpd.shutdown()


def test_unknown_paths_are_not_served(running):
    for path in ("/../core_schema.py", "/matter_store.py", "/policy.db"):
        with pytest.raises(Exception):
            _get(running["pane"] + path, running["cert"])


def test_a_second_instance_cannot_take_the_port():
    """Two copies of ContractShield must not share a port.

    This is the test that caught a Windows-only bug: the default
    socket options there let a second process bind a port already in
    use, and the two then split incoming connections. Word would
    appear to work intermittently. On POSIX this always failed; on
    Windows it needed SO_EXCLUSIVEADDRUSE.
    """
    blocker = core_service.serve(CoreService(), port=8836, background=True)
    try:
        with pytest.raises(OSError):
            core_service.serve(CoreService(), port=8836, background=True)
    finally:
        blocker.shutdown()


def test_serve_all_degrades_rather_than_raising_on_a_busy_port():
    blocker = core_service.serve(CoreService(), port=8838, background=True)
    try:
        status = core_service.serve_all(CoreService(), asset_root=str(ROOT),
                                        api_port=8838, pane_port=8839)
        assert status["api"] is None
        assert status["errors"]
        assert status["pane"], (
            "One busy port must not take the other listener down with it")
    finally:
        blocker.shutdown()


# ── Manifest correctness ─────────────────────────────────────
def test_manifest_points_at_the_local_pane_host():
    xml = (ROOT / "word_addin" / "manifest.xml").read_text(encoding="utf-8")
    assert "https://127.0.0.1:8734/taskpane.html" in xml
    assert "localhost:3000" not in xml, (
        "The npm dev-server URL is what made this sideload-only")


def test_manifest_is_valid_xml_with_the_required_office_elements():
    import xml.etree.ElementTree as ET
    tree = ET.parse(ROOT / "word_addin" / "manifest.xml")
    root = tree.getroot()
    assert root.tag.endswith("OfficeApp")
    text = (ROOT / "word_addin" / "manifest.xml").read_text(encoding="utf-8")
    for required in ("<Id>", "<Version>", "<DisplayName", "<Permissions>",
                     "<SourceLocation"):
        assert required in text


def test_every_manifest_asset_is_actually_served():
    import re
    xml = (ROOT / "word_addin" / "manifest.xml").read_text(encoding="utf-8")
    referenced = set(re.findall(r"https://127\.0\.0\.1:8734(/[^\"]+)", xml))
    assert referenced, "Manifest references no local assets"
    missing = referenced - set(core_service.PANE_FILES)
    assert not missing, (
        f"The manifest points at assets the service does not serve: "
        f"{sorted(missing)}. Word would show a broken icon or a blank pane")


# ── Installer scripts ────────────────────────────────────────
def _ps(name):
    return (ROOT / "installer" / name).read_text(encoding="utf-8")


def test_registration_script_writes_only_per_user_keys():
    s = _ps("register_word_addin.ps1")
    assert "HKCU:" in s
    assert "HKLM:" not in s, (
        "Machine-wide registration would need elevation and would affect "
        "other accounts on the same PC")
    assert "'Root', 'CurrentUser'" in s


def test_registration_verifies_the_pane_before_claiming_success():
    s = _ps("register_word_addin.ps1")
    assert "Invoke-WebRequest" in s and "taskpane.html" in s, (
        "Registering a manifest pointing at a dead endpoint produces a "
        "button that fails silently inside Word")


def test_uninstall_removes_everything_the_install_added():
    s = _ps("unregister_word_addin.ps1")
    assert "Remove-ItemProperty" in s
    assert "$store.Remove" in s, (
        "Leaving a trusted certificate behind is not an uninstall")
    assert "Remove-Item $certDir" in s


def test_uninstall_does_not_delete_client_records():
    s = _ps("unregister_word_addin.ps1")
    assert "if (-not $KeepData)" in s
    assert "left in" in s
    assert "matter" in s.lower()


# ══════════════════════════════════════════════════════════════
# READ-ONLY AND PROTECTED DOCUMENTS
#
# A PDF or an emailed attachment opens in Word in Read-Only or
# Protected View, and Word then hands an add-in an empty string.
# The pane reported "Not enough text to review" while the user was
# looking at four pages of contract, which reads as a broken tool
# rather than as a document state they can fix in one click.
# ══════════════════════════════════════════════════════════════
def _pane_source():
    return (ROOT / "word_addin" / "taskpane.html").read_text(encoding="utf-8")


def test_pane_diagnoses_empty_text_instead_of_reporting_the_symptom():
    s = _pane_source()
    assert "diagnoseEmpty" in s
    assert "Not enough text to review" not in s, (
        "That message named the symptom, not the cause, and sent the user "
        "looking for a problem with the tool")


def test_pane_tells_the_user_exactly_which_control_to_change():
    s = _pane_source()
    assert "Viewing to Editing" in s, (
        "The fix is one dropdown. The message has to name it")
    assert "Save As" in s, (
        "And the fallback for documents that will not switch")


def test_pane_survives_word_refusing_body_access():
    """Word throws rather than returning empty on some protected
    documents. A rejected promise there left the pane silent."""
    s = _pane_source()
    body = s[s.index("function getBody()"):s.index("function diagnoseEmpty")]
    assert ".catch(" in body
    assert "resolve({ text: \"\"" in body, (
        "A refusal must resolve to an empty result the diagnoser can read, "
        "not reject and leave the pane with no message at all")


def test_selection_reader_uses_the_same_shape():
    s = _pane_source()
    sel = s[s.index("function getSelection()"):s.index("const TYPE_SIGNALS")
            if "const TYPE_SIGNALS" in s else s.index("const TAG")]
    assert "resolve({ text:" in sel


def test_pane_reports_blank_count_from_the_completeness_check():
    s = _pane_source()
    assert "blank_count" in s, (
        "An unfilled template must be called out in the pane, not left to "
        "read as a clean contract")


# ══════════════════════════════════════════════════════════════
# READING A CONVERTED PDF
#
# Word's Body.text excludes anything in a floating text box or
# frame, and a PDF that Word converted routinely puts whole clauses
# in exactly those. The page looks full and the API returns an
# empty string, which is indistinguishable from a read-only
# document unless the add-in looks harder.
# ══════════════════════════════════════════════════════════════
def test_pane_reads_the_document_three_ways():
    s = _pane_source()
    body = s[s.index("function getBody()"):s.index("function textFromOoxml")]
    assert 'body.load("text")' in body
    assert 'paras.load("items/text' in body   # style added alongside
    assert "body.getOoxml()" in body, (
        "OOXML is the only view that includes text boxes and frames, which "
        "is where a converted PDF puts its clauses")


def test_pane_reports_which_route_produced_the_text():
    s = _pane_source()
    assert 'via === "ooxml"' in s, (
        "Text recovered from frames means the file came from a PDF "
        "conversion and may read oddly; the user should be told")
    assert "recovered from the document's frames" in s


def test_ooxml_extractor_unescapes_entities():
    s = _pane_source()
    fn = s[s.index("function textFromOoxml"):s.index("// Word's own signals")]
    amp = chr(38)
    for entity in ("lt;", "gt;", "quot;", "apos;", "amp;"):
        assert amp + entity in fn, f"{amp + entity} is not unescaped"
    assert fn.index(amp + "amp;") > fn.index(amp + "lt;"), (
        "The ampersand entity must be unescaped LAST. Doing it first turns "
        "an escaped sequence back into a live entity and corrupts the rest")


def test_the_empty_message_reflects_all_three_attempts():
    s = _pane_source()
    assert "its paragraphs" in s and "underlying XML" in s, (
        "Saying only that the body was empty understates what was tried")


# ══════════════════════════════════════════════════════════════
# ACTION BUTTONS
#
# "Find in document" and "Insert replacement" were silently dead in
# two different ways, and both failures looked identical to nothing
# happening:
#
#   1. Word.search() ran with no error handling. Word treats
#      ^ [ ] ? * as wildcards and rejects a string over 255
#      characters, so a quote lifted from a scanned form — full of
#      dotted leaders and stray marks — threw, and the exception
#      killed the whole click handler with no message.
#
#   2. "Go to clause" swallowed every error with an empty catch and
#      then reported success regardless. A failure and a success
#      were indistinguishable.
# ══════════════════════════════════════════════════════════════
def test_search_text_is_sanitised_before_it_reaches_word():
    s = _pane_source()
    fn = s[s.index("function searchable"):s.index("async function selectByLocator")]
    for wildcard in ("^", "[", "]", "?", "*"):
        assert wildcard in fn, f"{wildcard} is a Word wildcard and must be stripped"
    assert "120" in fn, "an overlong search string is rejected by Word"


def test_dotted_leaders_are_stripped_from_a_search():
    """A scanned form is mostly dotted leaders. Searching for one
    finds nothing and may throw."""
    s = _pane_source()
    fn = s[s.index("function searchable"):s.index("async function selectByLocator")]
    assert ".{2,}" in fn, "dotted leaders must be collapsed"
    assert "_{2,}" in fn, "underscore rules must be collapsed"


def test_no_action_reports_success_it_did_not_achieve():
    """The old goto handler said "Selected in the document" whether
    or not anything was selected."""
    s = _pane_source()
    block = s[s.index('if (act === "goto"'):s.index('if (act === "fix"')]
    assert "await selectByLocator" in block
    assert "Could not locate this in the document" in block
    assert ".catch(() => {})" not in block, (
        "An empty catch turns a failure into a silent success")


def test_every_action_surfaces_a_word_error():
    s = _pane_source()
    handler = s[s.index('getElementById("findings").addEventListener'):]
    assert "catch (err)" in handler
    assert "Word refused that action" in handler


def test_buttons_show_that_they_were_pressed():
    """Without feedback the reader cannot tell a slow action from a
    dead one."""
    s = _pane_source()
    handler = s[s.index('getElementById("findings").addEventListener'):]
    assert "btn.disabled = true" in handler
    assert "Working" in handler
    assert "finally" in handler, "the button must come back on failure too"


def test_the_locator_is_preferred_over_a_text_search():
    s = _pane_source()
    block = s[s.index('if (act === "goto"'):s.index('if (act === "fix"')]
    assert block.index("selectByLocator") < block.index("selectByQuote")


def test_a_replacement_never_guesses_at_a_paragraph():
    """A wrong replacement is worse than none. Where the original
    cannot be located, the text goes in at the cursor and says so."""
    s = _pane_source()
    block = s[s.index('if (act === "fix"'):]
    assert "inserted at your cursor" in block
    assert "Move or delete it" in block


def test_buttons_look_pressable():
    s = _pane_source()
    assert "button:active:not(:disabled)" in s
    assert "button:disabled" in s
    assert "button:hover:not(:disabled)" in s
    assert "box-shadow" in s
