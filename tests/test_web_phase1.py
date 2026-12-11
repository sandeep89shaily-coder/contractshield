import json
from pathlib import Path
import pytest
from web_context import financing_scenario, contract_amount_signals, select_type
from web_quality import financial_signals, risk_indicator
from web_authorities import ontario_references, drafting_references
from web_review import audit_recommendations

def test_financing():
    assert financing_scenario(25000, 120, 30, 8)["illustrative_cost"] == "493.15"

def test_invalid_financing():
    with pytest.raises(ValueError):
        financing_scenario(25000, 30, 120, 8)

def test_amount():
    assert contract_amount_signals("Fees CAD $25,000.") == [{"evidence":"CAD $25,000", "amount":"25000", "currency":"CAD"}]

def test_financial_signals():
    assert financial_signals("Payment shall be made within 120 days of invoice.")[0]["days"] == 120

def test_uppercase_statutory():
    assert risk_indicator([], [{"kind":"STATUTORY","risk":"HIGH"}]) == 70

def test_service_heading():
    assert select_type("SERVICE AGREEMENT\nThe parties agree.")[0] == "Master Services Agreement"

def test_tenancy_reference():
    assert len(ontario_references("No pets. Damage deposit.", "Residential Tenancy Agreement", "Ontario")) == 2
    assert not ontario_references("No pets.", "Commercial Lease", "Ontario")

def test_federal_reference():
    assert len(drafting_references([{"replacement":"Moral rights are waived.", "fallback":"Copyright assignment."}])) == 2

def test_critique():
    audit = audit_recommendations("sample", "Ontario", "Supplier", [{}], lambda *a: '{"warnings":[{"issue_index":0,"concern":"Check cap."}]}')
    assert audit["status"] == "completed"

def test_bad_critique():
    assert audit_recommendations("sample","Ontario","Supplier",[{}],lambda *a:'{"warnings":[{"issue_index":9,"concern":"Invalid"}]}')["status"] == "unavailable"

def test_benchmark_inventory():
    cases=json.loads((Path(__file__).parent/"fixtures/web_contract_benchmark.json").read_text())
    assert len(cases)==100 and len({c["id"] for c in cases})==100
    assert len({c["contract_type"] for c in cases})==8
    assert all(c["review_target"] in c["text"] for c in cases)


def test_commercial_services_heading_and_amounts_from_sample():
    text = ("COMMERCIAL SERVICES AGREEMENT\n"
            "The fixed contract price is CAD $48,000, payable in four equal quarterly invoices. "
            "The Customer's aggregate liability shall not exceed CAD $1,000.")
    assert select_type(text) == ("Master Services Agreement", "heading_alias")
    assert [r["amount"] for r in contract_amount_signals(text)] == ["48000", "1000"]

def test_amount_parser_does_not_accept_partial_malformed_number():
    assert contract_amount_signals("Price CAD $48,00.") == []
    assert contract_amount_signals("Price CAD $1.234.") == []
    assert contract_amount_signals("Price CAD $48,000.50, payable now.")[0]["amount"] == "48000.50"

def test_critique_accepts_strict_fenced_json():
    result = audit_recommendations("sample", "Ontario", "Supplier", [{}],
        lambda *a: '```json\n{"warnings":[]}\n```')
    assert result["status"] == "completed"

def test_critique_retries_invalid_schema_once():
    calls = iter(['{"warnings":[{"issue_index":9,"concern":"Invalid"}]}', '{"warnings":[]}'])
    assert audit_recommendations("sample", "Ontario", "Supplier", [{}], lambda *a: next(calls))["status"] == "completed"

def test_critique_preserves_privacy_guard():
    calls = []
    def blocked(*args):
        calls.append(1)
        raise ValueError("Potential personal information detected in AI payload.")
    result = audit_recommendations("sample", "Ontario", "Supplier", [{}], blocked)
    assert result == {"status":"unavailable","warnings":[],"reason":"privacy_guard"}
    assert len(calls) == 1


def test_critique_omits_flagged_generated_commentary_only():
    from web_security import guarded_caller
    from pipeda_compliance import detect_personal_information
    rationale = "Confirm whether personal health information is involved."
    assert detect_personal_information(rationale)
    item = {"title":"Privacy", "quote":"", "replacement":"Protect personal information.",
            "fallback":"Use reasonable safeguards.", "rationale":rationale}
    def provider(system, payload, tokens):
        sent = json.loads(payload)["issues"][0]
        assert "rationale" not in sent
        assert sent["replacement"] == item["replacement"]
        assert sent["fallback"] == item["fallback"]
        return '{"warnings":[]}'
    result = audit_recommendations("Synthetic agreement", "Ontario", "Supplier", [item], guarded_caller(provider))
    assert result["status"] == "completed"
    assert result["warnings"][0]["local_privacy_hold"]
    assert item["rationale"] == rationale


def test_generic_execution_language_passes_guarded_critique():
    from web_security import guarded_caller
    item = {"title":"Scope", "quote":"", "replacement":"No change is binding unless signed by both parties.",
            "fallback":"Use specifications agreed by the parties.", "rationale":"Clarify approval."}
    result = audit_recommendations("Synthetic agreement", "Ontario", "Supplier", [item],
        guarded_caller(lambda *args: '{"warnings":[]}'))
    assert result["status"] == "completed"
    assert not result["warnings"]

def test_actual_signature_name_still_blocks_critique():
    from web_security import guarded_caller
    item = {"title":"Scope", "quote":"", "replacement":"No change is binding unless signed by both parties.",
            "fallback":"Signed by Jane Smith.", "rationale":"Clarify approval."}
    def forbidden(*args):
        raise AssertionError("Personal information must not reach provider")
    result = audit_recommendations("Synthetic agreement", "Ontario", "Supplier", [item], guarded_caller(forbidden))
    assert result["status"] == "unavailable"
    assert result["reason"] == "privacy_guard"


def test_generic_execution_phrase_followed_by_temporal_connector():
    from web_security import guarded_caller
    from pipeda_compliance import detect_personal_information
    clause = "The parties shall attempt non-binding mediation with a mediator agreed by the parties before starting litigation."
    assert not detect_personal_information(clause)
    assert detect_personal_information("The agreement was signed by Jane Smith before starting litigation.")
    item = {"title":"Dispute resolution","quote":"","replacement":clause,"fallback":"Negotiate first.","rationale":"Resolve disputes."}
    result = audit_recommendations("Synthetic agreement","Ontario","Buyer",[item],guarded_caller(lambda *args: '{"warnings":[]}'))
    assert result["status"] == "completed"
