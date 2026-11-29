import io
import pathlib
import sys
import pdfplumber
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from web_report import make_pdf

def test_report_includes_complete_recommendations():
    result = {"risk_indicator": 70, "disclaimer": "Human review required.",
              "summary": "A & B < C", "issues": [{"title": "Liability",
              "risk": "high", "priority": "essential", "quote": "Unlimited liability",
              "explanation": "Exposure is unlimited.", "replacement": "Cap at total fees.",
              "rationale": "Limits exposure.", "fallback": "Cap at twice total fees."}],
              "rule_findings": [{"issue": "Check applicable law.", "authority": "Example authority",
              "quote": "Unlimited liability", "suggestion": "Review cap."}],
              "questions": ["What cap is acceptable?"]}
    data = make_pdf(result)
    assert data.startswith(b"%PDF")
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    for expected in ("70/100", "A & B < C", "Cap at total fees.", "Cap at twice total fees.", "Example authority", "Human review required."):
        assert expected in text
