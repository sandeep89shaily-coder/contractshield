import json
from web_repair import repair_recommendations, apply_release_gate
from web_quality import risk_indicator
from run_web_benchmark import safe_error_reason

def issue():
    return dict(title="Liability", quote="Unlimited liability", risk="high",
                replacement="Cap at fees.", fallback="Cap at twice fees.", rationale="Limit exposure.")

def repair_row(index=0):
    return dict(issue_index=index, replacement="Cap at agreed fees.", fallback="Cap at twice agreed fees.", rationale="Limit exposure.")

def run(items, rows, kind="Supply Agreement"):
    return repair_recommendations("sample", "Ontario", "Supplier", items,
        {"warnings":[{"issue_index":0,"concern":"Check cap"}]},
        lambda *a: json.dumps({"repairs":rows}), kind)

def test_repair_preserves_evidence():
    items=[issue()]
    result=run(items,[dict(repair_row(),quote="invented",risk="low")])
    assert result["status"]=="revised_unverified"
    assert items[0]["quote"]=="Unlimited liability" and items[0]["risk"]=="high"

def test_invalid_index_atomic():
    items=[issue()]
    assert run(items,[repair_row(9)])["status"]=="unavailable"
    assert items[0]["replacement"]=="Cap at fees."

def test_missing_repair_atomic():
    items=[issue()]
    assert run(items,[])["status"]=="unavailable"
    assert items[0]["replacement"]=="Cap at fees."

def test_duplicate_repair_atomic():
    items=[issue()]
    assert run(items,[repair_row(),repair_row()])["status"]=="unavailable"

def test_employment_hold_sticky():
    items=[dict(issue(),title="Termination")]
    result=run(items,[], "Employment Agreement")
    assert result["status"]=="not_needed"
    items[0]["title"]="Other"
    apply_release_gate(items,"Employment Agreement",{"warnings":[]},result)
    assert items[0]["release_status"].startswith("withheld")
    assert "Draft withheld" in items[0]["replacement"]

def test_repaired_draft_requires_review():
    items=[issue()]
    result=run(items,[repair_row()])
    apply_release_gate(items,"Supply Agreement",{"status":"completed","warnings":[]},result)
    assert items[0]["release_status"]=="requires_review"

def test_missing_gap_cap():
    issues=[dict(issue(),quote="",title=str(i)) for i in range(100)]
    assert risk_indicator(issues)==39

def test_safe_error_reason():
    assert safe_error_reason(ValueError("Model quoted text not present in the contract."))=="Model quoted text not present in the contract."
    assert "secret" not in safe_error_reason(ValueError("secret"))

def test_no_paid_call_for_withheld_clause():
    items=[dict(issue(),title="Termination")]
    def forbidden(*args):
        raise AssertionError("Unexpected call")
    result=repair_recommendations("sample","Ontario","Employee",items,{"warnings":[]},forbidden,"Employment Agreement")
    assert result["status"]=="not_needed"


def test_privacy_held_commentary_not_resent_for_repair():
    items = [issue()]
    audit = {"status":"completed","warnings":[{"issue_index":0,"concern":"Manual review","local_privacy_hold":True}]}
    def forbidden(*args):
        raise AssertionError("Unexpected external call")
    outcome = repair_recommendations("sample","Ontario","Supplier",items,audit,forbidden,"Supply Agreement")
    assert outcome["status"] == "requires_manual_privacy_review"
    apply_release_gate(items,"Supply Agreement",audit,outcome)
    assert items[0]["release_status"] == "requires_review"


def test_repair_fenced_json_and_bounded_schema_retry():
    items = [issue()]
    good = "```json\n" + json.dumps({"repairs":[repair_row()]}) + "\n```"
    responses = iter(['{"repairs":[]}', good])
    calls = []
    def caller(system, payload, budget):
        sent = json.loads(payload)
        calls.append(sent)
        assert sent["flagged_indices"] == [0]
        assert sent["issues"][0]["issue_index"] == 0
        return next(responses)
    result = repair_recommendations("sample","Ontario","Supplier",items,
        {"warnings":[{"issue_index":0,"concern":"Check cap"}]},caller,"Supply Agreement")
    assert result["status"] == "revised_unverified"
    assert len(calls) == 2
    assert items[0]["replacement"] == repair_row()["replacement"]

def test_repair_provider_failure_not_retried_and_atomic():
    items = [issue()]
    calls = []
    def caller(*args):
        calls.append(1)
        raise ValueError("Potential personal information detected in AI payload.")
    result = repair_recommendations("sample","Ontario","Supplier",items,
        {"warnings":[{"issue_index":0,"concern":"Check cap"}]},caller,"Supply Agreement")
    assert result["reason"] == "privacy_guard"
    assert len(calls) == 1
    assert items[0]["replacement"] == "Cap at fees."

def test_repair_rejects_generated_personal_data():
    items = [issue()]
    row = dict(repair_row(), rationale="Contact jane@example.com.")
    result = run(items,[row])
    assert result["status"] == "requires_manual_privacy_review"
    assert result["reason"] == "generated_privacy_hold"
    assert items[0]["replacement"] == "Cap at fees."
