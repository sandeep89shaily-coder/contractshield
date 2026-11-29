# ══════════════════════════════════════════════════════════════
# OCR ENGINE — local first
#
# The privacy claim on the website is that contract text is
# redacted before any model call. For scanned documents that claim
# was thin: if Tesseract produced garbage, the pages were sent to
# Claude Vision as images, and an image of a lease cannot be
# redacted before it leaves. Vision saw the client's document.
#
# PaddleOCR was tested head to head against Claude Vision on the
# hardest scanned document in the BookKeep corpus and read it
# better, locally, at zero cost. That result makes the ladder here
# the right one:
#
#   1. Embedded text layer      (free, exact, no OCR at all)
#   2. PaddleOCR                (free, local, high accuracy)
#   3. Tesseract                (free, local, fallback)
#   4. Claude Vision            (network — OFF unless the user opts
#                                in for that specific document)
#
# Step 4 is now opt-in rather than automatic. That is the behaviour
# change that makes "scanned documents are read on your machine"
# an accurate sentence.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import logging
from dataclasses import dataclass, field

_log = logging.getLogger("contractshield.ocr")

ENGINE_TEXT_LAYER = "embedded text layer"
ENGINE_PADDLE     = "PaddleOCR (local)"
ENGINE_TESSERACT  = "Tesseract (local)"
ENGINE_VISION     = "Claude Vision (network)"
ENGINE_NONE       = "none"

# Below this many characters per page, a text layer is treated as
# absent rather than sparse.
MIN_CHARS_PER_PAGE = 40

# Confidence floor under which a local OCR result is considered
# unusable and we fall through to the next engine.
PADDLE_MIN_CONFIDENCE = 0.55


@dataclass
class OCRResult:
    text: str = ""
    engine: str = ENGINE_NONE
    pages: int = 0
    confidence: float = 0.0
    local_only: bool = True
    notes: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.text.strip())

    def disclosure(self) -> str:
        """The sentence shown in the UI and written to the audit log."""
        if self.engine == ENGINE_TEXT_LAYER:
            return ("Text was read directly from the document's own text "
                    "layer. No OCR and no network access were used.")
        if self.local_only:
            return (f"Scanned pages were read on this machine using "
                    f"{self.engine}. The document image was not transmitted.")
        return ("Scanned pages could not be read locally and were sent to "
                "Claude Vision for reading. The page images left this "
                "machine. This happened because you enabled the network "
                "fallback for this document.")


# ══════════════════════════════════════════════════════════════
# Engine availability (checked once, cheaply)
# ══════════════════════════════════════════════════════════════
_paddle_instance = None
_paddle_checked = False


def paddle_available() -> bool:
    global _paddle_checked, _paddle_instance
    if _paddle_checked:
        return _paddle_instance is not None
    _paddle_checked = True
    try:
        from paddleocr import PaddleOCR
        _paddle_instance = PaddleOCR(use_angle_cls=True, lang="en",
                                     show_log=False)
        _log.info("PaddleOCR available")
    except Exception as e:
        _log.info("PaddleOCR unavailable: %s", e)
        _paddle_instance = None
    return _paddle_instance is not None


def tesseract_available() -> bool:
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def available_engines() -> list:
    out = [ENGINE_TEXT_LAYER]
    if paddle_available():
        out.append(ENGINE_PADDLE)
    if tesseract_available():
        out.append(ENGINE_TESSERACT)
    return out


# ══════════════════════════════════════════════════════════════
# Individual readers
# ══════════════════════════════════════════════════════════════
def read_with_paddle(images) -> OCRResult:
    """images: list of PIL images or numpy arrays."""
    res = OCRResult(engine=ENGINE_PADDLE, pages=len(images), local_only=True)
    if not paddle_available():
        res.notes.append("PaddleOCR not installed.")
        res.engine = ENGINE_NONE
        return res

    import numpy as np
    chunks, confs = [], []
    for i, img in enumerate(images):
        try:
            arr = img if isinstance(img, np.ndarray) else np.array(img.convert("RGB"))
            out = _paddle_instance.ocr(arr, cls=True)
            page_lines = []
            for block in (out or []):
                for line in (block or []):
                    try:
                        txt, conf = line[1][0], float(line[1][1])
                    except Exception:
                        continue
                    page_lines.append(txt)
                    confs.append(conf)
            chunks.append("\n".join(page_lines))
        except Exception as e:
            _log.warning("PaddleOCR failed on page %d: %s", i + 1, e)
            res.notes.append(f"Page {i + 1} failed: {e}")
            chunks.append("")

    res.text = "\n\n".join(chunks).strip()
    res.confidence = (sum(confs) / len(confs)) if confs else 0.0
    if res.confidence and res.confidence < PADDLE_MIN_CONFIDENCE:
        res.notes.append(f"Low mean confidence ({res.confidence:.2f}).")
    return res


def read_with_tesseract(images) -> OCRResult:
    res = OCRResult(engine=ENGINE_TESSERACT, pages=len(images), local_only=True)
    try:
        import pytesseract
    except Exception as e:
        res.notes.append(f"Tesseract not available: {e}")
        res.engine = ENGINE_NONE
        return res
    chunks = []
    for i, img in enumerate(images):
        try:
            chunks.append(pytesseract.image_to_string(img))
        except Exception as e:
            _log.warning("Tesseract failed on page %d: %s", i + 1, e)
            chunks.append("")
    res.text = "\n\n".join(chunks).strip()
    return res


# ══════════════════════════════════════════════════════════════
# The ladder
# ══════════════════════════════════════════════════════════════
def read_document(text_layer: str = "", images=None, page_count: int = 0,
                  allow_network_fallback: bool = False,
                  vision_reader=None, preprocess=None) -> OCRResult:
    """Read a document with the cheapest, most private engine that works.

    text_layer: text already extracted from the PDF/DOCX, if any.
    images: rasterised pages, supplied lazily by the caller.
    vision_reader: callable(images) -> str, only called when
                   allow_network_fallback is True.
    preprocess: callable(image) -> image, applied before local OCR.
    """
    page_count = page_count or (len(images) if images else 1)

    # 1. Embedded text layer
    if text_layer and len(text_layer.strip()) >= MIN_CHARS_PER_PAGE * max(1, page_count):
        return OCRResult(text=text_layer, engine=ENGINE_TEXT_LAYER,
                         pages=page_count, confidence=1.0, local_only=True)

    if not images:
        r = OCRResult(text=text_layer or "", engine=ENGINE_TEXT_LAYER,
                      pages=page_count, local_only=True)
        if not r.ok:
            r.engine = ENGINE_NONE
            r.notes.append("No text layer and no page images supplied.")
        else:
            r.notes.append("Sparse text layer accepted: no page images "
                           "available to OCR.")
        return r

    prepped = images
    if preprocess:
        try:
            prepped = [preprocess(im) for im in images]
        except Exception as e:
            _log.warning("Preprocessing failed, using raw images: %s", e)
            prepped = images

    # 2. PaddleOCR
    if paddle_available():
        r = read_with_paddle(prepped)
        if r.ok and r.confidence >= PADDLE_MIN_CONFIDENCE:
            return r
        best = r if r.ok else None
    else:
        best = None

    # 3. Tesseract
    if tesseract_available():
        t = read_with_tesseract(prepped)
        if t.ok and (best is None or len(t.text) > len(best.text) * 1.3):
            best = t
        elif best is None and t.ok:
            best = t

    if best and best.ok and _looks_readable(best.text):
        return best

    # 4. Network fallback, only with explicit consent
    if allow_network_fallback and vision_reader is not None:
        try:
            vtext = vision_reader(images)
            if vtext and vtext.strip():
                return OCRResult(text=vtext, engine=ENGINE_VISION,
                                 pages=page_count, confidence=0.0,
                                 local_only=False,
                                 notes=["Local OCR could not read this "
                                        "document; page images were sent to "
                                        "Claude Vision with your consent."])
        except Exception as e:
            _log.error("Vision fallback failed: %s", e)

    if best and best.ok:
        best.notes.append("Local OCR output is poor quality. Review the "
                          "extracted text before relying on the analysis.")
        return best

    r = OCRResult(engine=ENGINE_NONE, pages=page_count, local_only=True)
    r.notes.append(
        "This document could not be read on this machine. Install PaddleOCR "
        "(pip install paddleocr paddlepaddle) for local reading of scanned "
        "documents, or enable the network fallback for this document to have "
        "the page images read by Claude Vision.")
    return r


_READABLE_MARKERS = ("agreement", "party", "shall", "clause", "landlord",
                     "tenant", "contractor", "term", "payment", "entente",
                     "partie", "bail", "locateur")


def _looks_readable(text: str) -> bool:
    """Cheap sanity check that OCR produced language, not noise."""
    if len(text.strip()) < 200:
        return False
    low = text.lower()
    if sum(1 for m in _READABLE_MARKERS if m in low) >= 2:
        return True
    letters = sum(1 for ch in text if ch.isalpha())
    return letters / max(1, len(text)) > 0.6
