# ══════════════════════════════════════════════════════════════
# WIRING CONTRACT
#
# surfaces.render(ctx) is called from app.py with a dict. Nothing
# checks that the keys app.py passes are the keys surfaces.py
# reads, and the boot gate cannot catch a mismatch because the app
# stops at the credential gate before the tabs render. So the
# mismatch would only appear on a user's machine, after they
# entered their keys — which is exactly how v8 shipped broken.
# This test closes that gap statically.
# ══════════════════════════════════════════════════════════════
import ast
import os
import pathlib
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = (ROOT / "app.py").read_text(encoding="utf-8")
SURFACES = (ROOT / "surfaces.py").read_text(encoding="utf-8")


def _keys_app_passes() -> set:
    """The dict literal handed to surfaces.render() in app.py."""
    tree = ast.parse(APP)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if (isinstance(fn, ast.Attribute) and fn.attr == "render"
                and isinstance(fn.value, ast.Name) and fn.value.id == "surfaces"):
            arg = node.args[0]
            assert isinstance(arg, ast.Dict), "ctx must be a dict literal"
            return {k.value for k in arg.keys if isinstance(k, ast.Constant)}
    raise AssertionError("app.py never calls surfaces.render()")


def _keys_surfaces_reads() -> set:
    """Both access styles: ctx['x'] for required keys, ctx.get('x') for
    ones the surface tolerates being absent."""
    subscript = re.findall(r"ctx\[['\"]([a-z_]+)['\"]\]", SURFACES)
    getter = re.findall(r"ctx\.get\(\s*['\"]([a-z_]+)['\"]", SURFACES)
    return set(subscript) | set(getter)


def test_every_key_surfaces_reads_is_supplied_by_app():
    missing = _keys_surfaces_reads() - _keys_app_passes()
    assert not missing, (
        f"surfaces.py reads ctx keys app.py never passes: {sorted(missing)}. "
        f"This would raise KeyError on a user's machine after they enter "
        f"credentials, which the boot gate cannot reach.")


def test_app_passes_no_keys_surfaces_ignores():
    unused = _keys_app_passes() - _keys_surfaces_reads()
    assert not unused, (
        f"app.py passes ctx keys nothing reads: {sorted(unused)}. Either "
        f"wire them up or drop them.")


def test_surfaces_render_takes_exactly_one_argument():
    tree = ast.parse(SURFACES)
    fn = next((n for n in tree.body
               if isinstance(n, ast.FunctionDef) and n.name == "render"), None)
    assert fn is not None, "surfaces.py must expose render()"
    assert len(fn.args.args) == 1


def test_surface_failure_cannot_take_the_whole_app_down():
    assert "except Exception as _surface_err" in APP, (
        "A broken surface must degrade to an error message in one tab, not "
        "crash the application at import time")


def test_surfaces_module_is_covered_by_the_static_gate():
    gate = (ROOT / "tests" / "test_static.py").read_text(encoding="utf-8")
    assert '"surfaces.py"' in gate, (
        "A 400-line file invisible to pyflakes reopens the v8 hole")


def test_core_modules_are_all_covered_by_the_static_gate():
    gate = (ROOT / "tests" / "test_static.py").read_text(encoding="utf-8")
    for module in ("core_schema.py", "core_service.py", "xray.py",
                   "negotiation.py", "drafting.py", "bilingual.py",
                   "policy_store.py", "ocr_engine.py", "local_tls.py",
                   "contract_profiles.py", "aps_rules.py",
                   "precon_rules.py", "precon_profile.py",
                   "employment_rules.py", "consumer_rules.py",
                   "commercial_profiles.py", "completeness.py",
                   "file_intake.py", "shell_open.py",
                   "pdf_to_word.py", "contract_facts.py",
                   "fact_extraction.py", "aps_facts.py",
                   "doc_structure.py", "deal_failures.py",
                   "contractshield_service.py", "launcher.py",
                   "pilot_credentials.py", "data_residency.py"):
        assert f'"{module}"' in gate, f"{module} is not in the static gate"


def test_precedent_count_claim_matches_the_library():
    import precedent_clauses
    actual = sum(len(v) if isinstance(v, dict) else 1
                 for v in precedent_clauses.PRECEDENT_CLAUSES.values())
    assert actual == 35
    assert "40+ pre-approved" not in APP, (
        "The marketing copy claimed 40+ precedents; the library holds 35. "
        "Overstating a countable number is how the last website rewrite "
        "started")


def test_vision_fallback_is_not_automatic():
    assert "allow_vision_fallback" in APP
    assert "allow_network_fallback=allow_net" in APP, (
        "Page images must only reach the network on explicit consent")


# ══════════════════════════════════════════════════════════════
# BATCH FILES
#
# A .bat runs under the console codepage. Non-ASCII characters and
# LF-only line endings both produce failures that look like the
# script is broken rather than mis-encoded, on the user's machine,
# during install, which is the worst possible moment.
# ══════════════════════════════════════════════════════════════
import glob


def _bat_files():
    return sorted(glob.glob(str(ROOT / "*.bat")) +
                  glob.glob(str(ROOT / "installer" / "*.bat")))


def test_batch_files_are_ascii_and_crlf():
    assert _bat_files(), "No batch files found"
    for path in _bat_files():
        raw = open(path, "rb").read()
        bad = [b for b in raw if b > 127]
        assert not bad, f"{path} contains non-ASCII bytes"
        assert raw.count(b"\n") == raw.count(b"\r\n"), (
            f"{path} has bare LF line endings; cmd.exe expects CRLF")


def test_install_script_backs_up_before_overwriting():
    s = open(ROOT / "INSTALL.bat", "rb").read().decode("ascii")
    assert s.index("Backing up") < s.index("Copying the new version"), (
        "The backup must happen before anything is overwritten")
    assert "exit /b 1" in s.split("Backing up")[1][:600], (
        "A failed backup must stop the install rather than continue")


def test_install_script_uses_no_removed_windows_tools():
    s = open(ROOT / "INSTALL.bat", "rb").read().decode("ascii")
    assert "wmic" not in s.lower(), (
        "wmic is removed from current Windows 11 builds")


def test_no_shipped_file_is_empty():
    """An empty file is worse than a missing one.

    A zero-byte .bat still double-clicks, and Windows answers with
    "This app can't run on your PC", which sends the user looking
    for a hardware or Windows-version problem that does not exist.
    This shipped once: a text-encoding pass opened the file for
    writing, which truncates it, and then raised before writing
    anything back.
    """
    skip = {".gitkeep"}
    empties = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.name in skip:
            continue
        if path.stat().st_size == 0:
            empties.append(str(path.relative_to(ROOT)))
    assert not empties, f"Zero-byte files would ship: {empties}"


def test_batch_files_have_real_content():
    for path in _bat_files():
        text = open(path, "rb").read().decode("ascii")
        assert "@echo off" in text, f"{path} does not look like a batch file"
        assert len(text) > 200, f"{path} is suspiciously short"


def test_the_top_level_holds_only_files_meant_to_be_double_clicked():
    """The top level is what the user sees first.

    build_installer.bat used to sit beside INSTALL.bat with a very
    similar name, and it got double-clicked three times in a row
    instead of the installer. Developer tooling lives in
    installer\\ for that reason.

    MAKE_SETUP_EXE.bat and SET_PILOT_KEY.bat are the exceptions and
    they earn their place: building the distributable and setting
    the pilot key both have to be one double-click. What none of
    them may do is share a name with another, which is why the build
    script is not called BUILD_INSTALLER.
    """
    top = {pathlib.Path(p).name for p in glob.glob(str(ROOT / "*.bat"))}
    assert top == {"INSTALL.bat", "run_app.bat", "MAKE_SETUP_EXE.bat",
                   "SET_PILOT_KEY.bat", "CHECK_CANADA_ROUTING.bat"}, (
        f"Unexpected batch files at the top level: {sorted(top)}")


def test_no_two_top_level_scripts_start_with_the_same_word():
    """The original mistake was not carelessness. It was two files
    whose names both began with the same idea — build_installer.bat
    beside INSTALL.bat — and the eye reads the first word.

    Matching anywhere in the name was too crude: MAKE_SETUP_EXE and
    SET_PILOT_KEY share the letters "set" and are not remotely
    confusable. The first word is the test.
    """
    firsts = [pathlib.Path(p).stem.lower().split("_")[0]
              for p in glob.glob(str(ROOT / "*.bat"))]
    duplicates = {w for w in firsts if firsts.count(w) > 1}
    assert not duplicates, (
        f"more than one top-level script starts with {sorted(duplicates)}")


def test_build_script_climbs_to_the_project_root():
    s = open(ROOT / "installer" / "build_installer.bat", "rb").read().decode("ascii")
    assert "%~dp0.." in s, (
        "The build script moved into installer/, so it must step back up "
        "to where app.py and tests/ live before running anything")


# ══════════════════════════════════════════════════════════════
# POWERSHELL SCRIPTS
#
# Windows PowerShell 5.1 reads a UTF-8 file with no BOM using the
# ANSI codepage. An em dash then decodes to three CP1252 characters
# ending in U+201D, a curly double quote, which PowerShell accepts
# as a string delimiter. One em dash inside one quoted string
# therefore closed the string early and produced a dozen parser
# errors on lines that were fine. It shipped, and it cost an hour
# of the user's evening.
# ══════════════════════════════════════════════════════════════
def _ps1_files():
    return sorted(glob.glob(str(ROOT / "installer" / "*.ps1")))


def test_powershell_scripts_are_ascii_with_a_bom_and_crlf():
    assert _ps1_files(), "No PowerShell scripts found"
    for path in _ps1_files():
        raw = open(path, "rb").read()
        assert raw[:3] == b"\xef\xbb\xbf", (
            f"{path} has no UTF-8 BOM; PowerShell 5.1 will decode it "
            f"with the ANSI codepage")
        body = raw[3:]
        assert not [b for b in body if b > 127], (
            f"{path} contains non-ASCII bytes")
        assert body.count(b"\n") == body.count(b"\r\n"), (
            f"{path} has bare LF line endings")


def test_powershell_quotes_and_brackets_balance():
    """Catches the class of error the em dash produced, whatever
    causes it next time."""
    for path in _ps1_files():
        s = open(path, "rb").read()[3:].decode("ascii")
        parens = braces = 0
        in_heredoc = False
        for n, line in enumerate(s.split("\r\n"), 1):
            # Here-strings (@' ... '@ and @" ... "@) carry arbitrary
            # text, including the C# needed for Add-Type. Counting
            # quotes inside one is meaningless, so the block is
            # skipped rather than the construct being avoided.
            stripped = line.strip()
            if in_heredoc:
                if stripped in ("'@", '"@'):
                    in_heredoc = False
                continue
            if stripped.endswith("@'") or stripped.endswith('@"'):
                in_heredoc = True
                continue
            if stripped.startswith("#"):
                continue
            bare = re.sub(r'"(?:[^"`]|`.)*"', '""', line)
            bare = re.sub(r"'(?:[^']|'')*'", "''", bare)
            bare = bare.split("#")[0]
            assert bare.count('"') % 2 == 0, f"{path}:{n} unbalanced \" "
            assert bare.count("'") % 2 == 0, f"{path}:{n} unbalanced '"
            parens += bare.count("(") - bare.count(")")
            braces += bare.count("{") - bare.count("}")
        assert parens == 0, f"{path} ends with {parens} unclosed parens"
        assert braces == 0, f"{path} ends with {braces} unclosed braces"


def _registry():
    """The registry is populated by importing core_service, which is the
    single place every rule pack and profile registers itself. Importing
    rules_engine alone gives an empty registry, so anything checking
    coverage has to come through here."""
    import core_service                                       # noqa: F401
    import contract_profiles
    import rules_engine
    return (set(contract_profiles.PROFILES)
            | set(contract_profiles.COMMERCIAL_TYPES)
            | set(rules_engine.CONTRACT_TYPE_PROFILES))


def test_core_service_is_the_single_registration_point():
    """Every pack and profile registers on importing core_service. If a
    new one is added without being wired in there, the type becomes
    detectable but has no checklist behind it, and nothing at runtime
    would say so."""
    src = (ROOT / "core_service.py").read_text(encoding="utf-8")
    for module in ("aps_rules", "precon_rules", "precon_profile",
                   "employment_rules", "consumer_rules",
                   "commercial_profiles"):
        assert f"{module}.register()" in src, (
            f"{module} does not register itself in core_service")


def test_app_contract_type_dropdown_matches_the_profile_registry():
    """Every option in the app must resolve to a real checklist.

    An option labelled one way in the UI and another way in the
    registry silently loses its checklist: the user picks
    "Employment Contract", the engine has "Employment Agreement",
    and the document is measured against nothing. That mismatch is
    invisible at runtime, so it is checked here.
    """
    m = re.search(r'ctype = st\.selectbox\("Contract Type", \[(.*?)\]\)',
                  APP, re.S)
    assert m, "Could not find the contract type dropdown in app.py"
    options = [o.strip().strip('"') for o in m.group(1).split(",")
               if o.strip().strip('"')]

    known = _registry() | {"Auto-Detect", "Other"}
    unmatched = [o for o in options if o not in known]
    assert not unmatched, (
        f"Dropdown options with no matching checklist: {unmatched}")


def test_detection_types_all_have_somewhere_to_land():
    """Anything the detector can name must have a checklist or be
    explicitly treated as commercial. Detecting a type and then
    having no profile for it is the same silent gap."""
    import core_service
    known = _registry()
    orphans = [t for t in core_service.TYPE_SIGNALS if t not in known]
    assert not orphans, (
        f"The detector can return types with no checklist: {orphans}")


def test_powershell_scripts_do_not_use_psscriptroot_in_parameter_defaults():
    """Windows PowerShell 5.1 does not populate $PSScriptRoot while
    parameter defaults are being bound. A default built from it comes
    out empty, and the script fails on its first line with an error
    about an empty Path — before any of its own logic runs. One
    script shipped that way; the other had it latent and worked only
    because the installer always passed the argument explicitly."""
    for path in _ps1_files():
        s = open(path, "rb").read()[3:].decode("ascii")
        block = s[s.index("param("):s.index(")", s.index("param("))]
        assert "$PSScriptRoot" not in block, (
            f"{path} uses $PSScriptRoot in a parameter default")
        assert "$MyInvocation" not in block


def test_powershell_scripts_resolve_their_own_location_in_the_body():
    for name in ("register_shell_menu.ps1", "register_word_addin.ps1"):
        s = (ROOT / "installer" / name).read_bytes()[3:].decode("ascii")
        assert "IsNullOrWhiteSpace($InstallDir)" in s, (
            f"{name} must work out where it is when run with no arguments")
        assert "$MyInvocation.MyCommand.Path" in s, (
            f"{name} needs a fallback for hosts without $PSScriptRoot")


def test_the_ported_pack_replaces_rather_than_duplicates():
    """A ported rule must suppress its text-based twin, or the
    reviewer sees the same finding twice with two different
    severities — which is what the core's merge was built to stop."""
    src = (ROOT / "core_service.py").read_text(encoding="utf-8")
    assert "aps_facts.run(" in src
    assert "ported = set(aps_facts.AUTHORITY_URLS)" in src
    assert "f.get(\"statute\") not in ported" in src


def test_facts_are_extracted_once_per_scan():
    """Reading the document twice invites the two reads to disagree,
    which is the failure the fact layer exists to prevent."""
    src = (ROOT / "core_service.py").read_text(encoding="utf-8")
    assert src.count("fact_extraction.extract(") == 1
