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
