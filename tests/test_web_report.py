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


def test_executive_summary_matrix_and_diagnostics():
    result = {"risk_indicator":52,"general_risk_indicator":62,"risk_band":"Moderate",
        "disclaimer":"Human review required.", "summary":"A commercial agreement.",
        "review_context":{"role":"Buyer / customer","province":"Ontario","contract_type":"Master Services Agreement"},
        "issues":[{"title":"Insurance gap","risk":"high","priority":"essential","quote":"",
                   "explanation":"Confirm coverage.","replacement":"Maintain insurance.",
                   "rationale":"Protect the parties.","fallback":"Confirm suitable coverage.",
                   "party_impact":"direct","release_status":"requires_review"}],
        "rule_findings":[],"questions":["Which coverage is needed?"],
        "amount_signals":[{"evidence":"CAD $48,000","currency":"CAD","amount":"48000"}],
        "financial_signals":[{"evidence":"invoices within 120 days","days":120}],
        "repair":{"status":"unavailable","reason":"invalid_response"}}
    with pdfplumber.open(io.BytesIO(make_pdf(result))) as pdf:
        first = pdf.pages[0].extract_text()
        second = pdf.pages[1].extract_text()
        full = "\n".join(p.extract_text() or "" for p in pdf.pages)
    assert "Executive summary" in first and "52/100" in first and "Insurance gap" in first
    assert "Risk matrix & negotiation checklist" in second and "CAD $48,000" in second
    assert "Correction diagnostic: invalid response" in full
    assert "Maintain insurance." in full


def test_summary_pages_do_not_orphan_negotiation_questions():
    result = {"risk_indicator":66,"risk_band":"High","disclaimer":"Human review required.",
              "summary":"Synthetic commercial agreement.","rule_findings":[],
              "questions":["What insurance limits and additional-insured requirements are commercially appropriate?"]*4,
              "issues":[{"title":f"Missing service standards and contractual protection for the parties {i}",
                         "risk":"high","priority":"essential","quote":"","explanation":"Review terms.",
                         "replacement":"Agree terms.","rationale":"Clarify terms.","fallback":"Discuss terms.",
                         "party_impact":"direct","release_status":"requires_review"} for i in range(12)],
              "second_pass":{"status":"unavailable","warnings":[]},
              "repair":{"status":"not_needed"}}
    with pdfplumber.open(io.BytesIO(make_pdf(result))) as pdf:
        first = pdf.pages[0].extract_text()
        second = pdf.pages[1].extract_text()
        full = "\n".join(p.extract_text() or "" for p in pdf.pages)
    assert "not attempted because critique unavailable" in first
    assert "Questions to take into negotiation" not in second
    assert "Questions to take into negotiation" in full
