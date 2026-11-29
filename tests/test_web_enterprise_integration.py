import io
import zipfile
from web_redline import amendment_plan, make_amendment_schedule
from web_negotiation import browser_position, indicative_guideline
from web_deal import deal_snapshot
from web_compare import compare_versions

def issue(quote="Payment is due in 120 days.", **overrides):
    item=dict(title="Payment",quote=quote,replacement="Payment is due in 30 days.",
              fallback="Payment is due in 45 days.",explanation="Long payment delay.",
              priority="essential",risk="high",release_status="draft_for_review",quality_warnings=[])
    item.update(overrides)
    return item

def result(*items, rules=()):
    return dict(issues=list(items),rule_findings=list(rules))

def test_unique_match():
    accepted, skipped=amendment_plan("Payment is due in 120 days.",result(issue()))
    assert len(accepted)==1 and not skipped

def test_ambiguous_match():
    accepted, skipped=amendment_plan("Payment is due in 120 days. Payment is due in 120 days.",result(issue()))
    assert not accepted and len(skipped)==1

def test_overlap():
    accepted, skipped=amendment_plan("Payment is due in 120 days.",result(issue(),issue("120 days")))
    assert not accepted and len(skipped)==2

def test_withheld():
    accepted, skipped=amendment_plan("Payment is due in 120 days.",result(issue(release_status="withheld_pending_review")))
    assert not accepted and len(skipped)==1

def test_missing_source():
    accepted, skipped=amendment_plan("Different source",result(issue()))
    assert not accepted and len(skipped)==1

def test_statutory_hold():
    r=result(issue(),rules=[dict(kind="STATUTORY",issue="Check statute")])
    assert not amendment_plan("Payment is due in 120 days.",r)[0]
    assert browser_position(r)["must_change"][0]["fallback"]==""

def test_docx_xml():
    data=make_amendment_schedule("Payment is due in 120 days.",result(issue()))
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml=z.read("word/document.xml").decode()
    assert "<w:ins " in xml and "<w:del " in xml
    assert "Payment is due in 120 days." in xml
    assert "Payment is due in 30 days." in xml

def test_negotiation_excludes_flagged():
    pos=browser_position(result(issue(),issue(release_status="requires_review")))
    assert len(pos["must_change"])==1

def test_deal_unknown():
    snap=deal_snapshot(0,0,"General / Other","Seller / supplier")
    assert snap["size_tier"]=="UNKNOWN"

def test_deal_size():
    assert deal_snapshot(250000,0,"General / Other","Seller / supplier")["size_tier"]=="LARGE"

def test_guidelines_not_market_data():
    assert "unverified" in indicative_guideline("payment_terms","Master Services Agreement")["status"]
    assert not indicative_guideline("non_compete","Master Services Agreement")

def test_compare():
    prefix="This agreement contains the following agreed provisions. "*3+"\n"
    changes=compare_versions(prefix+"Payment in 120 days.",prefix+"Payment in 30 days.")
    assert changes==[dict(kind="replace",original="Payment in 120 days.",revised="Payment in 30 days.")]

from web_counteroffer import amendment_status
from web_negotiation import negotiation_email
from web_consequences import consequence_scenarios

def test_counteroffer_exact_replacement():
    prefix="The parties agree to the following commercial provisions. "*3
    original=prefix+"Payment is due in 120 days."
    revised=prefix+"Payment is due in 30 days."
    assert amendment_status(original,revised,result(issue()))[0]["status"]=="proposed_wording_found_review_context"

def test_counteroffer_disappearance_not_acceptance():
    prefix="The parties agree to the following commercial provisions. "*3
    assert amendment_status(prefix+"Payment is due in 120 days.",prefix,result(issue()))[0]["status"]=="original_changed_resolution_unconfirmed"

def test_counteroffer_unchanged():
    original="The parties agree to the following commercial provisions. "*3+"Payment is due in 120 days."
    assert amendment_status(original,original,result(issue()))[0]["status"]=="original_wording_still_present"

def test_counteroffer_preexisting_proposal():
    prefix="The parties agree to the following commercial provisions. "*3+"Payment is due in 30 days."
    assert amendment_status(prefix+"Payment is due in 120 days.",prefix,result(issue()))[0]["status"]=="original_changed_resolution_unconfirmed"

def test_negotiation_email_private_fallback():
    email=negotiation_email(result(issue()))
    assert "Payment is due in 30 days." in email
    assert "Payment is due in 45 days." not in email

def test_negotiation_email_statutory_hold():
    assert not negotiation_email(result(issue(),rules=[dict(kind="STATUTORY",issue="Check statute")]))

def test_consequence_requires_rule_match():
    assert not consequence_scenarios(result(issue(quote="")))
    rows=consequence_scenarios(result(issue(),rules=[dict(kind="RISK",issue="Unknown rule")]))
    assert rows and all(r["source_key"].startswith("recommendation-") for r in rows)

def test_consequence_grounded():
    rows=consequence_scenarios(result(issue(),rules=[dict(kind="RISK",issue="Deposit holder not named")]))
    recovered=[r for r in rows if r["source_key"]=="deposit_holder_line_blank"]
    assert recovered and "not independently validated" in recovered[0]["note"]

import pytest
from web_questions import answer_question
from web_bilingual import compare_languages
from web_drafting import generate_sample

def test_question_exact_evidence(monkeypatch):
    monkeypatch.setattr("web_questions.detect_personal_information",lambda t: [])
    source="The supplier provides services under this agreement. "*3+"Payment is due in 30 days."
    r=answer_question(source,"When is payment due?",{"province":"Ontario","role":"Seller / supplier"},
                      lambda *a:'{"status":"answered","answer":"30 days","evidence":["Payment is due in 30 days."]}')
    assert r["status"]=="answered"

def test_question_invented_evidence(monkeypatch):
    monkeypatch.setattr("web_questions.detect_personal_information",lambda t: [])
    with pytest.raises(ValueError):
        answer_question("The supplier provides services under this agreement. "*3,"When is payment due?",
                        {"province":"Ontario","role":"Seller / supplier"},
                        lambda *a:'{"status":"answered","answer":"30 days","evidence":["Payment is due in 30 days."]}')

def test_question_insufficient_evidence(monkeypatch):
    monkeypatch.setattr("web_questions.detect_personal_information",lambda t: [])
    r=answer_question("The supplier provides services under this agreement. "*3,"When is payment due?",
                      {"province":"Ontario","role":"Seller / supplier"},
                      lambda *a:'{"status":"insufficient_evidence","answer":"An unsupported answer","evidence":[]}')
    assert "does not establish" in r["answer"]

def test_question_privacy_blocks_api(monkeypatch):
    monkeypatch.setattr("web_questions.detect_personal_information",lambda t: [object()])
    with pytest.raises(ValueError):
        answer_question("The supplier provides services under this agreement. "*3,"Question",
                        {"province":"Ontario","role":"Seller / supplier"},lambda *a:pytest.fail("Unexpected API call"))

def test_bilingual_limit():
    with pytest.raises(ValueError):
        compare_languages("short","short")

def test_bilingual_disclosure():
    en="1. The supplier shall provide services under the agreement. Payment is due in 30 days. The parties agree to the following provisions."
    fr="1. Le fournisseur fournit les services en vertu du contrat. Le paiement est dû dans 60 jours. Les parties acceptent les dispositions suivantes."
    r=compare_languages(en,fr)
    assert "No semantic equivalence" in r["note"]

def test_draft_restricted_type():
    with pytest.raises(ValueError):
        generate_sample("Employment Agreement","Employer","Sample",lambda *a:pytest.fail("Unexpected API call"))

def test_draft_privacy_blocks_api(monkeypatch):
    monkeypatch.setattr("web_drafting.detect_personal_information",lambda t: [object()])
    with pytest.raises(ValueError):
        generate_sample("Supply Agreement","Seller / supplier","Sample",lambda *a:pytest.fail("Unexpected API call"))

from web_privacy import redact_preview
from web_ocr import extract_scan
from web_negotiation import commercial_guidelines

def test_redact_email_and_signature():
    src="This synthetic contract contains example terms for the parties. "*3+"\nSigned by Jane Smith\nEmail: jane@example.com"
    r=redact_preview(src)
    assert "jane@example.com" not in r["text"]
    assert "Jane Smith" not in r["text"]
    assert r["counts"]["Email address"]==1
    assert "guarantee" not in r["note"].lower() or "prohibited" in r["note"]

def test_redaction_preserves_unmatched_text():
    src="The supplier delivers equipment and payment is due within thirty days. "*3
    assert redact_preview(src)["text"]==src

def test_redaction_length():
    with pytest.raises(ValueError):
        redact_preview("short")

def test_ocr_reject_empty():
    with pytest.raises(ValueError):
        extract_scan(b"")

def test_ocr_text_pdf():
    from reportlab.pdfgen import canvas
    buf=io.BytesIO()
    c=canvas.Canvas(buf)
    for i in range(4):
        c.drawString(50,750-i*25,"This synthetic agreement contains ordinary readable contractual language.")
    c.save()
    assert "synthetic agreement" in extract_scan(buf.getvalue())

def test_guidelines_disclosure_and_scope():
    rows=commercial_guidelines("Master Services Agreement")
    assert rows and all("not surveyed market data" in r["note"] for r in rows)
    assert not commercial_guidelines("Employment Agreement")

from web_docx_redline import apply_docx

def sample_docx(split=False, table=False):
    from docx import Document
    doc=Document()
    doc.add_paragraph("This synthetic agreement contains ordinary commercial provisions. "*3)
    p=doc.add_paragraph()
    if split:
        p.add_run("Payment is due in ")
        p.add_run("120 days.")
    else:
        p.add_run("Payment is due in 120 days.").bold=True
    if table:
        doc.add_table(rows=1,cols=1)
    buf=io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

def test_full_redline_preserves_original_and_format():
    data=sample_docx()
    edited,applied,skipped=apply_docx(data,result(issue()))
    assert applied==[1] and not skipped
    with zipfile.ZipFile(io.BytesIO(edited)) as z:
        xml=z.read("word/document.xml").decode()
    assert "<w:ins " in xml and "<w:del " in xml
    assert "Payment is due in 30 days." in xml and "<w:b" in xml
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert b"<w:ins " not in z.read("word/document.xml")

def test_full_redline_split_run_skipped():
    edited,applied,skipped=apply_docx(sample_docx(split=True),result(issue()))
    assert edited is None and not applied and skipped

def test_full_redline_complex_document_rejected():
    with pytest.raises(ValueError):
        apply_docx(sample_docx(table=True),result(issue()))

from web_exposure import calculate_exposure

@pytest.mark.parametrize("kind,a,b,value,unit",[
    ("Liability cap comparison",50000,100000,"200.00","%"),
    ("Early termination",15000,5000,"20000.00","CAD"),
    ("Cancellation penalty",50000,20,"10000.00","CAD"),
    ("Automatic renewal",2000,12,"24000.00","CAD"),
    ("Deposit forfeiture",25000,100,"25000.00","CAD"),
    ("Price escalation",100000,8,"8000.00","CAD"),
    ("Indemnity claim",150000,100000,"100000.00","CAD"),
])
def test_financial_scenarios(kind,a,b,value,unit):
    r=calculate_exposure(kind,a,b)
    assert r["value"]==value and r["unit"]==unit
    assert "Not a forecast" in r["note"]

@pytest.mark.parametrize("kind,a,b",[
    ("Liability cap comparison",0,100),
    ("Cancellation penalty",1000,101),
    ("Automatic renewal",100,1.5),
    ("Early termination",-1,20),
    ("Indemnity claim",float("nan"),10),
])
def test_invalid_exposure_assumptions(kind,a,b):
    with pytest.raises(ValueError):
        calculate_exposure(kind,a,b)

from web_authorities import citation_review, verification_label, ontario_references, drafting_references

@pytest.mark.parametrize("claim",["Under section 123 of an Act","2024 ONCA 123","O. Reg. 288/01","https://example.com/authority"])
def test_model_citations_flagged(claim):
    assert citation_review([issue(explanation=claim)])==[0]

def test_plain_commercial_language_not_flagged():
    assert citation_review([issue()])==[]

def test_verification_unknown_is_not_verified():
    assert verification_label({})=="Verification status unknown"
    assert "pending" in verification_label({"verification":"pending_full_verification"}).lower()

def test_employment_termination_reference():
    refs=ontario_references("The employer may terminate for cause.","Employment Agreement","Ontario")
    assert any("288/01" in r["authority"] and r["verification"]=="official_search_excerpt_only" for r in refs)

def test_moral_rights_source_status():
    refs=drafting_references([issue(replacement="Copyright and moral rights must be addressed.")])
    assert any(r["authority"]=="Copyright Act, s. 14.1" and r["verification"]=="official_text_retrieved" for r in refs)

def test_tenancy_not_marked_verified():
    refs=ontario_references("The tenant must pay a deposit.","Residential Lease","Ontario")
    assert refs and all(r["verification"]=="pending_full_verification" for r in refs)

from web_security import guarded_caller, screen_payload

@pytest.mark.parametrize("payload",[
    '{"role":"jane@example.com"}',
    '{"issues":[{"replacement":"Contact jane@example.com"}]}',
    '{"contract":"Example\\nEmail: jane@example.com"}',
    "Contact jane@example.com",
])
def test_outbound_privacy_blocks(payload):
    with pytest.raises(ValueError):
        guarded_caller(lambda *args:pytest.fail("Unexpected external transmission"))("Review sample",payload,1000)

def test_outbound_guard_allows_plain_sample():
    assert guarded_caller(lambda *args:"ok")("Review sample",'{"contract":"Payment is due within thirty days."}',1000)=="ok"

def test_outbound_size_limit():
    with pytest.raises(ValueError):
        screen_payload("Review sample","x"*400001)

def test_outbound_late_identifier():
    with pytest.raises(ValueError):
        screen_payload("Review sample","x "*110000+" jane@example.com")

def test_outbound_detector_failure_blocks(monkeypatch):
    def fail(text):
        raise RuntimeError("Detector unavailable")
    monkeypatch.setattr("web_security.detect_personal_information",fail)
    with pytest.raises(RuntimeError):
        guarded_caller(lambda *args:pytest.fail("Unexpected external transmission"))("Review sample","Sample",1000)

from web_access import PreviewAccess

def test_preview_login_throttle():
    now=[0]
    access=PreviewAccess(clock=lambda:now[0])
    for _ in range(5):
        assert access.login("wrong","correct")=="denied"
    assert access.login("correct","correct")=="throttled"
    now[0]=300
    assert access.login("correct","correct")=="authorized"

def test_preview_empty_password_denied():
    assert PreviewAccess().login("","")=="denied"

def test_preview_idle_expiry():
    access=PreviewAccess(clock=lambda:1800)
    assert not access.valid_session(0,0)
    assert access.valid_session(0,1)

def test_preview_absolute_expiry():
    access=PreviewAccess(clock=lambda:14400)
    assert not access.valid_session(0,14399)

def test_preview_missing_session():
    assert not PreviewAccess().valid_session(None,None)

def test_preview_request_budget():
    now=[0]
    access=PreviewAccess(clock=lambda:now[0],max_requests=2)
    access.reserve_request()
    access.reserve_request()
    with pytest.raises(ValueError):
        access.reserve_request()
    now[0]=3600
    access.reserve_request()

from web_obligations import extract_obligations

def test_obligation_original_offsets_and_periods():
    text="Sample commercial agreement.\nThe Customer shall pay each invoice within 30 calendar days.\nEither party may terminate upon 60 days of written notice."
    rows=extract_obligations(text)["items"]
    assert all(text[r["start"]:r["end"]]==r["evidence"] for r in rows)
    assert {"30 calendar days","60 days"} <= {t["stated"] for r in rows for t in r["timing"]}

def test_obligation_date_not_calculated():
    text="Sample agreement for synthetic commercial testing only. The Supplier shall deliver the product by March 31, 2027. Payment must be made within thirty days."
    timings=[t for r in extract_obligations(text)["items"] for t in r["timing"]]
    assert any(t["date"]=="2027-03-31" for t in timings)
    assert any(t["stated"]=="thirty days" and t["date"] is None for t in timings)

def test_obligation_ambiguous_date():
    text="Sample agreement for synthetic commercial testing only. The Supplier shall deliver the product by 03/04/2027. This is an example."
    assert any(t["kind"]=="numeric_date_requires_confirmation" and t["date"] is None for r in extract_obligations(text)["items"] for t in r["timing"])

def test_obligation_candidate_limit():
    result=extract_obligations("The customer shall pay within 30 days.\n"*201)
    assert len(result["items"])==200 and result["limited"]

def test_commercial_consequence_exact_evidence():
    from web_consequences import consequence_scenarios
    quote="The Customer shall pay invoices within 120 days."
    rows=consequence_scenarios({"issues":[{"title":"Payment","quote":quote}]})
    assert any(r.get("topic")=="Payment timing" and r.get("evidence")==quote for r in rows)

from web_conflicts import conflict_candidates

@pytest.mark.parametrize("topic,a,b",[
    ("Payment period","Payment is due within 30 days.","Payment is due within 90 days."),
    ("Termination notice","Either party may terminate this agreement upon 30 days written notice.","Either party may terminate this agreement upon 60 days written notice."),
    ("Aggregate liability cap","Aggregate liability shall not exceed CAD $50,000.","Aggregate liability shall not exceed CAD $100,000."),
    ("Confidentiality survival","Confidentiality obligations shall survive termination for 2 years.","Confidentiality obligations shall survive termination for 5 years."),
])
def test_conflict_candidates(topic,a,b):
    text="Synthetic commercial agreement for testing purposes only.\n"+a+"\n"+b
    rows=conflict_candidates(text)["items"]
    assert any(r["topic"]==topic and r["first_evidence"]==a and r["second_evidence"]==b for r in rows)

def test_conflicts_distinct_day_basis():
    text="Synthetic commercial agreement for testing purposes only.\nPayment is due within 30 business days.\nPayment is due within 45 calendar days."
    assert not conflict_candidates(text)["items"]

def test_conflicts_same_value():
    text="Synthetic commercial agreement for testing purposes only.\nPayment is due within 30 days.\nPayment is due within 30 days."
    assert not conflict_candidates(text)["items"]

def test_conflicts_distinct_currencies():
    text="Synthetic commercial agreement for testing purposes only.\nAggregate liability shall not exceed CAD $50,000.\nAggregate liability shall not exceed USD $100,000."
    assert not conflict_candidates(text)["items"]

from web_perspectives import dual_perspectives

@pytest.mark.parametrize("role",["Seller / supplier","Buyer / customer"])
def test_both_parties_source_and_symmetry(role):
    quote="Payment is due within 90 days."
    r=dual_perspectives({"review_context":{"role":role,"contract_type":"Master Services Agreement"},"issues":[{"quote":quote}]})
    assert r["items"]
    row=r["items"][0]
    assert row["evidence"]==quote and row["seller"] and row["buyer"] and row["discussion"]
    assert row["topic"]=="Payment timing"

def test_both_parties_unsupported_context():
    assert not dual_perspectives({"review_context":{"role":"Employee","contract_type":"Employment Agreement"},"issues":[{"quote":"Payment is due within 90 days."}]})["items"]

def test_both_parties_requires_quote():
    assert not dual_perspectives({"review_context":{"role":"Seller / supplier","contract_type":"Supply Agreement"},"issues":[{"quote":"","title":"Liability"}]})["items"]

def test_both_parties_deduplicates():
    r=dual_perspectives({"review_context":{"role":"Buyer / customer","contract_type":"Supply Agreement"},"issues":[{"quote":"Payment is due within 90 days."}]*2})
    assert len(r["items"])==1

from web_revision_risk import revision_risk

def test_revision_risk_new_and_removed_rules():
    prefix="Synthetic commercial agreement for testing purposes only. The parties agree to provide services. "
    original=prefix+"Payment is due in 120 days."
    revised=prefix+"Payment is due in 30 days."
    review=result(issue())
    review["review_context"]={"province":"Ontario","role":"Seller / supplier","contract_type":"Master Services Agreement"}
    def scanner(t,c):
        return [{"issue":"Payment period","kind":"RISK","risk":"HIGH","quote":t[len(prefix):]}]
    r=revision_risk(original,revised,review,scanner)
    assert r["new_or_changed_rules"][0]["quote"]=="Payment is due in 30 days."
    assert r["no_longer_matching_rules"][0]["quote"]=="Payment is due in 120 days."
    assert r["tracked"][0]["status"]=="proposed_wording_found_review_context"

def test_revision_risk_identical_document():
    t="Synthetic commercial agreement for testing purposes only. The parties agree to provide services. Payment is due in 120 days."
    review=result(issue())
    review["review_context"]={"province":"Ontario","role":"Seller / supplier","contract_type":"Master Services Agreement"}
    r=revision_risk(t,t,review,lambda t,c:[])
    assert not r["new_or_changed_rules"] and not r["new_or_changed_conflicts"]
    assert r["changed_blocks"]==0

def test_revision_new_conflict():
    t="Synthetic commercial agreement for testing purposes only. The parties agree to provide services.\nPayment is due in 120 days."
    review=result(issue())
    review["review_context"]={"province":"Ontario","role":"Seller / supplier","contract_type":"Master Services Agreement"}
    r=revision_risk(t,t+"\nPayment is due in 30 days.",review,lambda t,c:[])
    assert r["new_or_changed_conflicts"][0]["topic"]=="Payment period"
