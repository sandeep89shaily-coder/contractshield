import json
import pathlib
import sys
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from web_review import review
from web_report import make_pdf

TEXT = ("SERVICE AGREEMENT. The Supplier shall deliver services to the Customer. "
        "The Supplier accepts unlimited liability for all losses. "
        "Payment is due within thirty days. This Agreement is governed by Ontario law.")

def response():
    return json.dumps({"summary": "The supplier faces uncapped liability.",
        "questions": ["What cap can the parties agree to?"],
        "issues": [{"title": "Liability", "quote": "The Supplier accepts unlimited liability for all losses.",
        "risk": "high", "priority": "essential", "explanation": "Exposure may exceed fees.",
        "replacement": "The Supplier's aggregate liability shall not exceed fees paid under this Agreement, subject to applicable law.",
        "rationale": "Limits exposure.", "fallback": "The Supplier's aggregate liability shall not exceed twice the fees paid under this Agreement, subject to applicable law."}]})

def test_review_pipeline(monkeypatch):
    import pipeda_compliance
    monkeypatch.setattr(pipeda_compliance, "detect_personal_information", lambda text: [])
    def caller(system, user, max_tokens):
        payload = json.loads(user)
        assert payload["contract"] == TEXT
        assert payload["role"] == "Supplier"
        assert payload["province"] == "Ontario"
        assert payload["precedents"]
        assert isinstance(payload["rule_findings"], list)
        return response()
    result = review(TEXT, "Ontario", "Supplier", caller)
    assert result["issues"][0]["replacement"]
    assert result["risk_indicator"] >= 15
    assert make_pdf(result).startswith(b"%PDF")

def test_privacy_detection_blocks_provider(monkeypatch):
    import pipeda_compliance
    monkeypatch.setattr(pipeda_compliance, "detect_personal_information", lambda text: [object()])
    def caller(*args):
        pytest.fail("Provider must not receive flagged sample")
    with pytest.raises(ValueError, match="personal information"):
        review(TEXT, "Ontario", "Supplier", caller)

def test_jurisdiction_blocks_provider():
    with pytest.raises(ValueError, match="Ontario"):
        review(TEXT, "Quebec", "Supplier", lambda *args: pytest.fail("Unexpected provider call"))

def test_unconfigured_ui_fails_closed(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv("CONTRACTSHIELD_PREVIEW_PASSWORD", raising=False)
    at = AppTest.from_file(str(ROOT / "web_app.py")).run()
    assert not at.exception
    assert at.error[0].value == "Preview is not configured."

def test_locked_ui_has_no_upload(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("CONTRACTSHIELD_PREVIEW_PASSWORD", "synthetic-test-password")
    at = AppTest.from_file(str(ROOT / "web_app.py")).run()
    assert not at.exception
    assert at.text_input[0].label == "Preview access password"
    assert not at.get("file_uploader")
    at.text_input[0].set_value("incorrect")
    at.button[0].click().run()
    assert at.error[0].value == "Access denied."
    assert not at.get("file_uploader")
