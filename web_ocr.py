"""Local OCR preview only; no automatic transmission to a model."""
import io
from ocr_engine import read_with_tesseract
from web_review import MAX_BYTES, MAX_CHARS

def extract_scan(data):
    import pdfplumber
    if not data or len(data)>MAX_BYTES:
        raise ValueError("Invalid PDF size")
    chunks=[]
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        if not 1<=len(pdf.pages)<=10:
            raise ValueError("OCR preview supports 1–10 pages")
        for page in pdf.pages:
            if page.width>1800 or page.height>1800 or page.width<=0 or page.height<=0:
                raise ValueError("Unsupported page dimensions")
            text=page.extract_text() or ""
            if len(text.strip())<40:
                image=page.to_image(resolution=150).original
                try:
                    result=read_with_tesseract([image])
                    text=result.text
                finally:
                    image.close()
            if len(text.strip())<40:
                raise ValueError("A page could not be read; no partial extraction returned")
            chunks.append(text)
    text="\n\n".join(chunks)
    if not 100<=len(text.strip())<=MAX_CHARS:
        raise ValueError("Extraction outside preview limits")
    return text
