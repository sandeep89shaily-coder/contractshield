# ══════════════════════════════════════════════════════════════
# PDF TO WORD
#
# Turning a PDF into a .docx is the obvious fix for "Word won't let
# the add-in read this". It is also the place a subtle and serious
# failure hides, so the routing here matters more than the
# conversion.
#
# A PDF is one of two very different things:
#
#   TEXT-LAYER PDF. Characters are in the file. Word's own converter
#   reconstructs a genuine editable document, and the result can be
#   redlined and sent. This is the good case.
#
#   SCANNED PDF. The page is an image. Word's converter produces a
#   .docx containing a PICTURE of the contract. It opens, it looks
#   converted, and it contains no text at all — so every rule in the
#   engine finds nothing and the document reads as clean. That is
#   exactly the failure mode the completeness check exists to
#   prevent, and it must not be allowed back in through this door.
#
# So the kind of PDF is determined FIRST, and the two are handled
# differently:
#
#   text layer  -> convert with Word, open it, review in the pane
#   scanned     -> do not convert; OCR locally and review in the app,
#                  then offer a rebuilt .docx labelled as
#                  reconstructed rather than original
#
# Nothing here sends a document anywhere. Conversion is Word on this
# machine; OCR is PaddleOCR on this machine.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import logging
import os
import tempfile

_log = logging.getLogger("contractshield.pdf2word")

KIND_TEXT = "text-layer"
KIND_SCANNED = "scanned"
KIND_UNREADABLE = "unreadable"
KIND_NOT_PDF = "not-a-pdf"

# Characters per page below which a text layer is treated as absent
# rather than sparse. A page of a contract carries well over a
# thousand; a scan carries a handful of stray marks at most.
MIN_CHARS_PER_PAGE = 120


def classify(path: str, sample_pages: int = 5) -> dict:
    """Is this a text-layer PDF or a scan?

    Reads only the first few pages: the answer is the same for the
    whole document in practice, and a 200-page scan should not cost
    a full parse to find out.
    """
    if not path.lower().endswith(".pdf"):
        return {"kind": KIND_NOT_PDF, "pages": 0, "chars": 0}

    try:
        import pdfplumber
    except ImportError:
        return {"kind": KIND_UNREADABLE, "pages": 0, "chars": 0,
                "note": "pdfplumber is not installed."}

    try:
        with pdfplumber.open(path) as pdf:
            pages = len(pdf.pages)
            chars = 0
            looked = 0
            for page in pdf.pages[:sample_pages]:
                chars += len((page.extract_text() or "").strip())
                looked += 1
    except Exception as e:
        _log.warning("Could not read %s: %s", path, e)
        return {"kind": KIND_UNREADABLE, "pages": 0, "chars": 0,
                "note": str(e)}

    per_page = chars / max(1, looked)
    kind = KIND_TEXT if per_page >= MIN_CHARS_PER_PAGE else KIND_SCANNED
    return {"kind": kind, "pages": pages, "chars": chars,
            "chars_per_page": round(per_page)}


def explain(result: dict) -> str:
    """What the user is told about the routing decision."""
    kind = result.get("kind")
    if kind == KIND_TEXT:
        return ("This PDF contains real text, so Word can convert it into an "
                "editable document. Findings will appear beside the text and "
                "replacement clauses can be inserted as tracked changes.")
    if kind == KIND_SCANNED:
        return ("This PDF is a scan. Converting it to Word would produce a "
                "document containing a picture of the contract and no text at "
                "all, which every rule would then read as a clean document. "
                "It is being read here instead, on this machine, and the "
                "findings are the same.")
    if kind == KIND_UNREADABLE:
        return ("This PDF could not be opened. It may be encrypted, corrupt, "
                "or password protected.")
    return "This is not a PDF."


# ══════════════════════════════════════════════════════════════
# Conversion via Word itself
# ══════════════════════════════════════════════════════════════
def convert_with_word(pdf_path: str, out_path: str = None,
                      visible: bool = False) -> dict:
    """Convert a text-layer PDF to .docx using the installed Word.

    Word's own converter is used rather than a third-party library
    because it is the one whose output Word will then reopen
    faithfully, and because it keeps the document on this machine.
    """
    if os.name != "nt":
        return {"ok": False, "reason": "Conversion requires Word on Windows."}

    out_path = out_path or os.path.splitext(pdf_path)[0] + ".docx"

    try:
        import win32com.client as win32
    except ImportError:
        return {"ok": False,
                "reason": ("The Word automation library is not installed. "
                           "Run: pip install pywin32")}

    word = None
    try:
        word = win32.gencache.EnsureDispatch("Word.Application")
        word.Visible = bool(visible)
        word.DisplayAlerts = 0
        # ConfirmConversions off, ReadOnly, and no repair prompt: this
        # runs unattended from a right-click and any modal dialog would
        # hang with no window for the user to find.
        doc = word.Documents.Open(pdf_path, ConfirmConversions=False,
                                  ReadOnly=False, AddToRecentFiles=False,
                                  Visible=bool(visible))
        doc.SaveAs2(out_path, FileFormat=16)      # wdFormatDocumentDefault
        doc.Close(SaveChanges=0)
        return {"ok": True, "path": out_path}
    except Exception as e:
        _log.error("Word conversion failed: %s", e)
        return {"ok": False, "reason": f"Word could not convert this file: {e}"}
    finally:
        if word is not None and not visible:
            try:
                word.Quit()
            except Exception:
                pass


def open_in_word(path: str) -> bool:
    """Open a document in Word for the user."""
    try:
        if os.name == "nt":
            os.startfile(path)      # noqa: S606
            return True
    except Exception as e:
        _log.warning("Could not open %s: %s", path, e)
    return False


# ══════════════════════════════════════════════════════════════
# Rebuilding a document from OCR'd text
# ══════════════════════════════════════════════════════════════
def build_docx_from_text(text: str, out_path: str = None,
                         source_name: str = "") -> dict:
    """Write OCR'd text into a plain .docx.

    Labelled on its first page as reconstructed. A scan turned into
    a Word file is not the original agreement: OCR makes mistakes,
    and a document that looks authoritative but was assembled by a
    machine should say so on its face.
    """
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        return {"ok": False, "reason": "python-docx is not installed."}

    out_path = out_path or os.path.join(
        tempfile.gettempdir(), "contractshield_reconstructed.docx")

    try:
        doc = Document()
        warn = doc.add_paragraph()
        run = warn.add_run(
            "RECONSTRUCTED TEXT - NOT THE ORIGINAL DOCUMENT\n"
            + (f"Read from: {source_name}\n" if source_name else "")
            + "This text was produced by optical character recognition from a "
              "scanned PDF. Character errors are possible. Verify against the "
              "original before relying on any wording, and do not execute "
              "this version."
        )
        run.bold = True
        run.font.size = Pt(9)
        doc.add_paragraph()

        for block in (text or "").split("\n\n"):
            block = block.strip()
            if block:
                doc.add_paragraph(block)

        doc.save(out_path)
        return {"ok": True, "path": out_path}
    except Exception as e:
        _log.error("Could not build the document: %s", e)
        return {"ok": False, "reason": str(e)}


# ══════════════════════════════════════════════════════════════
# The decision, in one call
# ══════════════════════════════════════════════════════════════
def route(pdf_path: str, want_word: bool = True) -> dict:
    """Decide how this PDF should be handled and say why.

    Returns {action, kind, message, path}. The caller performs the
    action; keeping the decision separate from the doing is what
    lets the tests cover the routing without Word installed.
    """
    info = classify(pdf_path)
    kind = info["kind"]
    message = explain(info)

    if kind == KIND_TEXT and want_word:
        return {"action": "convert", "kind": kind, "message": message,
                "info": info}
    if kind == KIND_TEXT:
        return {"action": "review_here", "kind": kind, "message": message,
                "info": info}
    if kind == KIND_SCANNED:
        # Deliberately never "convert", whatever was asked for.
        return {"action": "ocr_here", "kind": kind, "message": message,
                "info": info}
    return {"action": "cannot_read", "kind": kind, "message": message,
            "info": info}
