# ══════════════════════════════════════════════════════════════
# PDF ROUTING
#
# Converting a PDF to Word is the obvious fix for "Word will not let
# the add-in read this", and it hides a serious failure.
#
# A text-layer PDF converts into a real editable document. A SCAN
# converts into a .docx containing a PICTURE of the contract and no
# text at all. It opens, it looks converted, and every rule in the
# engine then finds nothing — so the document reads as clean when
# nothing was actually read.
#
# The single most important test in this file is the one asserting a
# scan is never converted, whatever was asked for.
# ══════════════════════════════════════════════════════════════
import os
import pathlib
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pdf_to_word                                            # noqa: E402
import shell_open                                             # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _text_pdf(lines: int = 40) -> str:
    reportlab = pytest.importorskip("reportlab")             # noqa: F841
    from reportlab.pdfgen import canvas
    path = os.path.join(tempfile.mkdtemp(), "text.pdf")
    c = canvas.Canvas(path)
    y = 800
    for i in range(lines):
        c.drawString(50, y, f"AGREEMENT OF PURCHASE AND SALE clause {i} text "
                            f"of the contract between the parties")
        y -= 18
    c.save()
    return path


def _scanned_pdf() -> str:
    """A PDF with effectively no text layer, which is what a scan
    looks like to any extractor."""
    pytest.importorskip("reportlab")
    from reportlab.pdfgen import canvas
    path = os.path.join(tempfile.mkdtemp(), "scan.pdf")
    c = canvas.Canvas(path)
    c.drawString(50, 800, ".")
    c.save()
    return path


# ── Classification ───────────────────────────────────────────
def test_a_text_layer_pdf_is_recognised():
    info = pdf_to_word.classify(_text_pdf())
    assert info["kind"] == pdf_to_word.KIND_TEXT
    assert info["chars_per_page"] > pdf_to_word.MIN_CHARS_PER_PAGE


def test_a_scan_is_recognised():
    info = pdf_to_word.classify(_scanned_pdf())
    assert info["kind"] == pdf_to_word.KIND_SCANNED


def test_a_non_pdf_is_rejected_without_being_parsed():
    assert pdf_to_word.classify("contract.docx")["kind"] == \
        pdf_to_word.KIND_NOT_PDF


def test_an_unreadable_file_does_not_raise():
    path = os.path.join(tempfile.mkdtemp(), "broken.pdf")
    with open(path, "wb") as fh:
        fh.write(b"this is not really a pdf")
    assert pdf_to_word.classify(path)["kind"] == pdf_to_word.KIND_UNREADABLE


# ── Routing: the decision that matters ───────────────────────
def test_a_scan_is_never_converted_even_when_word_is_asked_for():
    """The whole reason this module exists. Word's converter would
    produce a document holding a picture and no text, and every rule
    would then report a clean contract."""
    decision = pdf_to_word.route(_scanned_pdf(), want_word=True)
    assert decision["action"] == "ocr_here"
    assert decision["action"] != "convert"


def test_a_text_layer_pdf_converts_when_word_is_asked_for():
    decision = pdf_to_word.route(_text_pdf(), want_word=True)
    assert decision["action"] == "convert"


def test_a_text_layer_pdf_is_reviewed_here_when_word_is_not_asked_for():
    decision = pdf_to_word.route(_text_pdf(), want_word=False)
    assert decision["action"] == "review_here"


def test_an_unreadable_pdf_says_so_rather_than_failing_silently():
    path = os.path.join(tempfile.mkdtemp(), "broken.pdf")
    with open(path, "wb") as fh:
        fh.write(b"nope")
    decision = pdf_to_word.route(path)
    assert decision["action"] == "cannot_read"
    assert "encrypted" in decision["message"] or "corrupt" in decision["message"]


def test_every_routing_decision_explains_itself():
    for path in (_text_pdf(), _scanned_pdf()):
        for want in (True, False):
            decision = pdf_to_word.route(path, want_word=want)
            assert decision["message"], "A routing decision with no reason"
            assert len(decision["message"]) > 40


def test_the_scan_message_explains_why_conversion_was_refused():
    decision = pdf_to_word.route(_scanned_pdf(), want_word=True)
    msg = decision["message"].lower()
    assert "picture" in msg and "no text" in msg, (
        "A user who asked for Word and did not get it must be told why, or "
        "they will assume the feature is broken")


# ── The shell handler honours the routing ────────────────────
def test_the_word_flag_never_converts_a_scan(monkeypatch):
    import file_intake
    q = tempfile.mkdtemp()
    converted = {"called": False}

    def _never(*a, **k):
        converted["called"] = True
        return {"ok": True, "path": "should-not-happen.docx"}

    monkeypatch.setattr(file_intake, "data_dir", lambda: q)
    monkeypatch.setattr(pdf_to_word, "convert_with_word", _never)
    monkeypatch.setattr(shell_open, "_app_is_running", lambda timeout=1.5: True)
    monkeypatch.setattr(shell_open, "_open_browser", lambda marker="": None)

    shell_open.main(["--word", _scanned_pdf()])
    assert not converted["called"]
    queued = file_intake.pending(q)
    assert queued and queued[0]["ext"] == ".pdf", (
        "The scan must go through for local OCR, not be dropped")


def test_a_failed_conversion_falls_back_to_reviewing_the_pdf(monkeypatch):
    """Word not installed, or a conversion error, must not lose the
    document: the ordinary review path still works."""
    import file_intake
    q = tempfile.mkdtemp()
    monkeypatch.setattr(file_intake, "data_dir", lambda: q)
    monkeypatch.setattr(pdf_to_word, "convert_with_word",
                        lambda *a, **k: {"ok": False, "reason": "no Word"})
    monkeypatch.setattr(shell_open, "_app_is_running", lambda timeout=1.5: True)
    monkeypatch.setattr(shell_open, "_open_browser", lambda marker="": None)

    path = _text_pdf()
    assert shell_open.main(["--word", path]) == 0
    queued = file_intake.pending(q)
    assert queued and queued[0]["path"] == os.path.abspath(path)


def test_the_word_flag_is_not_treated_as_a_filename(monkeypatch):
    import file_intake
    q = tempfile.mkdtemp()
    monkeypatch.setattr(file_intake, "data_dir", lambda: q)
    monkeypatch.setattr(shell_open, "_app_is_running", lambda timeout=1.5: True)
    monkeypatch.setattr(shell_open, "_open_browser", lambda marker="": None)
    shell_open.main(["--word", _text_pdf()])
    assert all(not e["name"].startswith("--") for e in file_intake.pending(q))


# ── Reconstructed documents are labelled ─────────────────────
def test_a_document_rebuilt_from_ocr_says_so_on_its_face():
    """A scan turned into a Word file is not the original agreement.
    OCR makes mistakes, and a document that looks authoritative but was
    assembled by a machine has to say so."""
    pytest.importorskip("docx")
    out = os.path.join(tempfile.mkdtemp(), "rebuilt.docx")
    result = pdf_to_word.build_docx_from_text(
        "RESIDENTIAL TENANCY AGREEMENT\n\nThe Tenant shall pay rent.",
        out, source_name="lease_scan.pdf")
    assert result["ok"]

    from docx import Document
    text = "\n".join(p.text for p in Document(out).paragraphs)
    assert "NOT THE ORIGINAL" in text
    assert "do not execute" in text.lower()
    assert "lease_scan.pdf" in text


# ── Registration ─────────────────────────────────────────────
def _ps(name):
    return (ROOT / "installer" / name).read_text(encoding="utf-8-sig")


def test_both_right_click_verbs_are_registered():
    s = _ps("register_shell_menu.ps1")
    assert "Review with ContractShield" in s
    assert "Convert and review in Word" in s
    assert "--word" in s


def test_the_word_verb_is_offered_only_for_pdfs():
    s = _ps("register_shell_menu.ps1")
    assert "Classes\\.pdf\\shell\\ContractShieldWord" in s


def test_both_verbs_are_removed_on_uninstall():
    s = _ps("unregister_shell_menu.ps1")
    assert "ContractShieldWord" in s
    assert "ContractShield.Review" in s
