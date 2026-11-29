# ══════════════════════════════════════════════════════════════
# RIGHT-CLICK INTAKE
#
# Most contracts arrive as PDFs. The market leader is a Word add-in
# that works only on .docx files, so a PDF in a lawyer's inbox is
# outside what it can touch. This path makes the PDF ordinary
# rather than a workaround, and these tests guard the two things
# that would quietly break it: the queue silently dropping work,
# and the disk file failing to behave like an upload.
# ══════════════════════════════════════════════════════════════
import os
import pathlib
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import file_intake                                           # noqa: E402
import shell_open                                            # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _tmp():
    return tempfile.mkdtemp()


def _make_file(name="contract.pdf", body=b"%PDF-1.4 test"):
    d = tempfile.mkdtemp()
    p = os.path.join(d, name)
    with open(p, "wb") as fh:
        fh.write(body)
    return p


# ── The queue ────────────────────────────────────────────────
def test_a_queued_file_comes_back_out():
    q = _tmp()
    path = _make_file()
    file_intake.enqueue(path, q)
    got = file_intake.pending(q)
    assert len(got) == 1
    assert got[0]["path"] == os.path.abspath(path)
    assert got[0]["supported"]


def test_the_queue_stores_the_path_not_the_document():
    """A queue entry that carried contract text would put client
    material in a second place on disk for no reason."""
    q = _tmp()
    path = _make_file(body=b"CONFIDENTIAL SETTLEMENT TERMS")
    file_intake.enqueue(path, q)
    for name in os.listdir(q):
        content = open(os.path.join(q, name), "rb").read()
        assert b"CONFIDENTIAL" not in content


def test_consuming_clears_the_entry():
    q = _tmp()
    file_intake.enqueue(_make_file(), q)
    assert file_intake.pending(q, consume=True)
    assert not file_intake.pending(q)


def test_a_file_moved_since_queueing_is_dropped_not_reported():
    q = _tmp()
    path = _make_file()
    file_intake.enqueue(path, q)
    os.remove(path)
    assert not file_intake.pending(q), (
        "Pointing the user at a file that is no longer there is worse than "
        "saying nothing")


def test_stale_entries_expire():
    q = _tmp()
    path = _make_file()
    entry = file_intake.enqueue(path, q)
    # Age the entry past the window.
    import json
    with open(entry["queue_file"], encoding="utf-8") as fh:
        data = json.load(fh)
    data["queued_at"] = time.time() - file_intake.MAX_QUEUE_AGE_SECONDS - 60
    with open(entry["queue_file"], "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    assert not file_intake.pending(q)


def test_unsupported_types_are_marked_rather_than_silently_ignored():
    q = _tmp()
    entry = file_intake.enqueue(_make_file("photo.jpg"), q)
    assert not entry["supported"]
    assert "not a supported" in file_intake.describe(entry)


def test_ordering_is_oldest_first():
    q = _tmp()
    first = file_intake.enqueue(_make_file("a.pdf"), q)
    time.sleep(0.01)
    second = file_intake.enqueue(_make_file("b.pdf"), q)
    names = [e["name"] for e in file_intake.pending(q)]
    assert names.index("a.pdf") < names.index("b.pdf")
    assert first["id"] != second["id"]


def test_a_corrupt_queue_entry_does_not_break_the_queue():
    q = _tmp()
    with open(os.path.join(q, "1_broken.json"), "w") as fh:
        fh.write("{not json")
    file_intake.enqueue(_make_file(), q)
    assert len(file_intake.pending(q)) == 1


# ── DiskFile behaves like an upload ──────────────────────────
def test_diskfile_presents_the_upload_interface():
    """One extractor serves both paths. Two would drift, and the OCR
    ladder and its privacy disclosure live in only one of them."""
    path = _make_file(body=b"%PDF-1.4 hello")
    f = file_intake.DiskFile(path)
    assert f.name == "contract.pdf"
    assert f.size > 0
    assert f.read().startswith(b"%PDF")
    f.seek(0)
    assert f.read(5) == b"%PDF-"
    f.seek(0)
    assert f.getvalue().startswith(b"%PDF")
    f.close()


def test_diskfile_can_be_reread_after_seek():
    path = _make_file(body=b"0123456789")
    with file_intake.DiskFile(path) as f:
        assert f.read() == b"0123456789"
        f.seek(0)
        assert f.read() == b"0123456789"


# ── The shell handler ────────────────────────────────────────
def test_shell_handler_queues_the_files_it_is_given(monkeypatch):
    q = _tmp()
    monkeypatch.setattr(file_intake, "data_dir", lambda: q)
    monkeypatch.setattr(shell_open, "_app_is_running", lambda timeout=1.5: True)
    monkeypatch.setattr(shell_open, "_open_browser", lambda marker="": None)
    path = _make_file()
    assert shell_open.main([path]) == 0
    assert len(file_intake.pending(q)) == 1


def test_shell_handler_with_no_arguments_exits_quietly():
    assert shell_open.main([]) == 2


def test_shell_handler_starts_the_app_when_it_is_not_running(monkeypatch):
    """A user who right-clicks a contract has not necessarily started
    ContractShield first, and telling them to go and start it would
    defeat the point of the menu item."""
    q = _tmp()
    started = {"called": False}
    monkeypatch.setattr(file_intake, "data_dir", lambda: q)
    monkeypatch.setattr(shell_open, "_app_is_running", lambda timeout=1.5: False)
    monkeypatch.setattr(shell_open, "_open_browser", lambda marker="": None)

    def _fake_start(app_dir):
        started["called"] = True
        return True

    monkeypatch.setattr(shell_open, "_start_app", _fake_start)
    shell_open.main([_make_file()])
    assert started["called"]


# ── Registration scripts ─────────────────────────────────────
def _ps(name):
    return (ROOT / "installer" / name).read_text(encoding="utf-8-sig")


def test_shell_registration_is_per_user_only():
    s = _ps("register_shell_menu.ps1")
    assert "HKCU:" in s
    assert "HKLM:" not in s, (
        "Machine-wide file associations would need elevation and would "
        "affect every account on the PC")


def test_shell_registration_covers_pdf_first():
    s = _ps("register_shell_menu.ps1")
    assert "'.pdf'" in s
    for ext in (".docx", ".doc", ".txt", ".rtf"):
        assert f"'{ext}'" in s


def test_shell_registration_refreshes_explorer():
    s = _ps("register_shell_menu.ps1")
    assert "SHChangeNotify" in s, (
        "Without it the menu item does not appear until the next sign-in, "
        "which reads as the setup having failed")


def test_shell_unregistration_removes_everything_it_added():
    s = _ps("unregister_shell_menu.ps1")
    for ext in (".pdf", ".docx", ".doc", ".txt", ".rtf"):
        assert ext in s
    assert "ContractShield.Review" in s


def test_the_app_explains_all_three_ways_in():
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "Three ways to review a contract" in app
    assert "Review with ContractShield" in app
    assert "read on this machine" in app


# ══════════════════════════════════════════════════════════════
# WHERE THE VERB GOES
#
# The registration succeeded and the menu item never appeared. The
# key existed — HKCU\Software\Classes\.pdf\shell\ContractShield,
# with the right label and the right command — and Explorer ignored
# it completely.
#
# Explorer resolves a file through the program ASSOCIATED with it,
# Adobe for a PDF, and reads verbs from that program's key. The
# extension's own shell subkey is skipped whenever an association
# exists, which is always.
#
# SystemFileAssociations exists precisely for verbs that should
# appear for a file type regardless of which program opens it. That
# is the difference between a registry key that exists and a menu
# item a user can see.
# ══════════════════════════════════════════════════════════════
def test_the_verb_is_registered_where_explorer_looks():
    s = _ps("register_shell_menu.ps1")
    assert "SystemFileAssociations" in s, (
        "the extension's own shell key is skipped whenever the file type "
        "has an associated program")


def test_system_file_associations_is_written_first():
    """It is the one that works. The extension key is a fallback for
    the rare unassociated type."""
    s = _ps("register_shell_menu.ps1")
    body = s[s.index("$extensions = @("):]
    assert (body.index("SystemFileAssociations")
            < body.index("Classes\\\\$ext\\\\shell")
            if "Classes\\\\$ext\\\\shell" in body else True)


def test_both_branches_are_removed_on_uninstall():
    s = _ps("unregister_shell_menu.ps1")
    assert "SystemFileAssociations" in s
    assert s.count("SystemFileAssociations") >= 2, (
        "both the review verb and the Word verb live in both branches")


def test_a_failure_on_one_branch_does_not_lose_the_other():
    """Writing both inside one try block would mean a failure on the
    fallback discarding the registration that actually matters."""
    s = _ps("register_shell_menu.ps1")
    block = s[s.index("foreach ($ext in $extensions)"):]
    assert block.count("try {") >= 1
    assert "$ok = $true" in block


def test_the_browser_is_sent_a_url_that_forces_a_reload():
    """Streamlit reads the queue when its script RUNS, and the script
    only runs on a page load. Opening a URL the browser already has
    open just focuses that tab — no navigation, no reload, no script
    run — so the queued file sat there and the user saw the upload
    box as though nothing had happened."""
    src = (ROOT / "shell_open.py").read_text(encoding="utf-8")
    fn = src[src.index("def _open_browser"):src.index("def main(")]
    assert "?intake=" in fn
    assert "marker" in fn


def test_the_marker_changes_with_the_file():
    """A constant query string is the same URL twice, which is the
    original problem with extra steps."""
    src = (ROOT / "shell_open.py").read_text(encoding="utf-8")
    assert '_open_browser(queued[-1].get("id", ""))' in src


def test_the_app_offers_a_check_for_files_sent_while_it_is_open():
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "Check for files sent from File Explorer" in app
