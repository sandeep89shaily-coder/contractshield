import json
import pathlib
import sys
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from web_review import read_document, validate_response, MAX_CHARS

TEXT = "The Supplier accepts unlimited liability for all losses arising under this agreement. " * 3

def valid():
    return {"summary": "Supplier faces unlimited exposure.", "questions": ["What cap is acceptable?"], "issues": [{"title": "Unlimited liability", "quote": "unlimited liability", "risk": "high", "explanation": "Exposure is uncapped.", "replacement": "Aggregate liability shall not exceed the fees paid under this Agreement.", "rationale": "Limits exposure.", "fallback": "Aggregate liability shall not exceed twice the fees paid under this Agreement.", "priority": "essential"}]}

def test_text_intake():
    assert read_document("sample.txt", TEXT.encode()) == TEXT

def test_oversize_is_rejected_not_truncated():
    with pytest.raises(ValueError):
        read_document("sample.txt", b"x" * (MAX_CHARS + 1))

def test_empty_and_short_documents():
    for data in (b"", b"short"):
        with pytest.raises(ValueError):
            read_document("sample.txt", data)

def test_unsupported_extension():
    with pytest.raises(ValueError):
        read_document("sample.exe", TEXT.encode())

def test_valid_recommendation():
    assert validate_response(json.dumps(valid()), TEXT) == valid()

@pytest.mark.parametrize("field,value", [("quote", "invented provision"), ("quote", " "), ("risk", "extreme"), ("priority", "unknown"), ("replacement", ""), ("fallback", None)])
def test_invalid_recommendation(field, value):
    d = valid()
    d["issues"][0][field] = value
    with pytest.raises(ValueError):
        validate_response(json.dumps(d), TEXT)

def test_duplicate_recommendation():
    d = valid()
    d["issues"].append(d["issues"][0].copy())
    with pytest.raises(ValueError):
        validate_response(json.dumps(d), TEXT)

def test_malformed_json():
    with pytest.raises(ValueError):
        validate_response("not json", TEXT)

def test_invalid_questions():
    d = valid()
    d["questions"] = [42]
    with pytest.raises(ValueError):
        validate_response(json.dumps(d), TEXT)


# Contract intake must fail closed when python-docx could omit source clauses.
def _docx_bytes(configure=None):
    from io import BytesIO
    from docx import Document
    doc = Document()
    doc.add_paragraph(TEXT)
    if configure:
        configure(doc)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()

def test_simple_docx_text_and_table():
    def add_table(doc):
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Delivery"
        table.cell(0, 1).text = "Within ten days"
        doc.add_paragraph("Final clause.")
    assert read_document("sample.docx", _docx_bytes(add_table)) == TEXT + "\nDelivery | Within ten days\nFinal clause."

@pytest.mark.parametrize("part", ["header", "footer"])
def test_docx_rejects_header_footer(part):
    def configure(doc):
        getattr(doc.sections[0], part).paragraphs[0].text = "Additional obligation."
    with pytest.raises(ValueError, match="unsupported document structures"):
        read_document("sample.docx", _docx_bytes(configure))

def test_docx_rejects_nested_table():
    def configure(doc):
        outer = doc.add_table(rows=1, cols=1)
        inner = outer.cell(0, 0).add_table(rows=1, cols=1)
        inner.cell(0, 0).text = "Additional obligation."
    with pytest.raises(ValueError, match="unsupported document structures"):
        read_document("sample.docx", _docx_bytes(configure))

@pytest.mark.parametrize("tag", ["ins", "del", "sdt", "fldSimple", "hyperlink", "numPr"])
def test_docx_rejects_unsupported_markup(tag):
    from docx.oxml import OxmlElement
    def configure(doc):
        doc.paragraphs[0]._p.append(OxmlElement("w:" + tag))
    with pytest.raises(ValueError, match="unsupported document structures"):
        read_document("sample.docx", _docx_bytes(configure))
