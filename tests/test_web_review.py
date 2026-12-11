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


def test_validated_party_impact_and_reason():
    d = valid()
    d["issues"][0].update(party_impact="indirect", party_impact_reason="Supplier may dispute the provision.")
    assert validate_response(json.dumps(d), TEXT)["issues"][0]["party_impact"] == "indirect"

def test_invalid_party_impact_is_not_used_to_reduce_score():
    d = valid()
    d["issues"][0].update(party_impact="safe", party_impact_reason="No risk.")
    assert "party_impact" not in validate_response(json.dumps(d), TEXT)["issues"][0]
