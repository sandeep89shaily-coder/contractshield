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
