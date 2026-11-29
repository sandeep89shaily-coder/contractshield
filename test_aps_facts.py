# ══════════════════════════════════════════════════════════════
# APS PACK ON FACTS
#
# The same twelve rules, reading facts instead of text. These tests
# are the acceptance criteria for the port: the pack must find
# everything the text-based version found on a broken agreement, and
# must be silent on the parts of a real one that were false
# positives.
#
# The four false positives are asserted individually, because each
# was a separate patch in the old pack and the whole point of the
# fact layer is that none of them can recur.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import aps_facts                                              # noqa: E402
import core_schema as cs                                      # noqa: E402
import fact_extraction as fx                                  # noqa: E402

# The real agreement, as it reached the Word pane.
FILLED = """ONTARIO RESIDENTIAL PURCHASE AND SALE AGREEMENT
1. THE PARTIES This Agreement of Purchase and Sale dated this 17th day of
August, 2026, between Jonathan D. Miller (the "Vendor") and Sarah A. Jenkins
(the "Purchaser"), for 124 Maplewood Drive, Brampton, Ontario.
2. PURCHASE PRICE The Purchase Price is $1,250,000.00 Canadian Dollars, payable
as follows: a deposit of $62,500.00 submitted via wire transfer to the Listing
Brokerage within 24 hours of acceptance, to be held in trust pending completion.
3. SCHEDULING & COMPLETION DATE This Agreement shall be completed on or before
the 30th day of September, 2026 (the "Completion Date").
4. CONDITIONAL CLAUSES: (a) Financing Condition: This offer is conditional upon
the Purchaser obtaining financing within five (5) business days of acceptance.
(b) Home Inspection Condition: The Purchaser shall have seven (7) business days
from acceptance to waive or fulfill this condition.
5. TITLE REQUISITIONS The Purchaser is allowed until September 9, 2026
(twenty-one (21) days prior to the Completion Date) to examine the title.
6. HST: If the sale is subject to HST, such HST shall be included in the price.

_______________________          _______________________
Jonathan D. Miller (Vendor)      Sarah A. Jenkins (Purchaser)
"""

BROKEN = """AGREEMENT OF PURCHASE AND SALE
1. The Buyer agrees to purchase the property for a purchase price of $850,000.
2. The Buyer submits a deposit of $50,000.
3. This offer is irrevocable until March 12, 2026.
4. The completion date shall be June 1, 2026.
5. The Buyer is allowed until the requisition date of June 15, 2026 to examine
   the title to the property.
6. This offer is conditional upon the Buyer arranging financing.
"""


def _run(text, province="Ontario"):
    return aps_facts.run(fx.extract(text), province=province)


def _authorities(findings):
    return " | ".join(f.authority for f in findings)


# ── The four false positives, one test each ──────────────────
def test_a_deposit_due_within_hours_is_not_reported_as_deadline_free():
    assert "Deposit delivery deadline" not in _authorities(_run(FILLED))


def test_conditions_with_bracketed_numbers_are_not_reported_deadline_free():
    assert "Condition without deadline" not in _authorities(_run(FILLED))


def test_a_stated_purchase_price_produces_no_finding():
    findings = _run(FILLED)
    assert not [f for f in findings if "purchase price" in f.finding.lower()
                and "blank" in f.finding.lower()]


def test_a_deposit_held_in_trust_is_not_flagged():
    assert "TRESA" not in _authorities(_run(FILLED))


# ── What the real agreement genuinely lacks ──────────────────
def test_the_filled_agreement_reports_only_real_gaps():
    """Three now, and the third is real: the waiver clause gives the
    Purchaser seven business days to waive but never says how notice
    of the waiver is delivered or when it is deemed received. A buyer
    who waives on time by a method the agreement does not recognise
    loses the deal on a technicality of delivery."""
    findings = _run(FILLED)
    authorities = _authorities(findings)
    assert "Irrevocable date (missing)" in authorities
    assert "s.116" in authorities
    assert "delivery undefined" in authorities
    assert len(findings) == 3, (
        "Anything beyond these three is a false positive: " + authorities)


# ── The broken agreement still fires ─────────────────────────
def test_the_broken_agreement_still_produces_its_findings():
    authorities = _authorities(_run(BROKEN))
    for expected in ("TRESA", "Deposit delivery deadline",
                     "Requisition date after completion",
                     "Condition without waiver mechanism",
                     "HST treatment (silent)", "s.116"):
        assert expected in authorities, f"{expected} stopped firing"


def test_requisition_after_completion_names_both_dates():
    """The flagship deterministic finding. A reviewer has to be able
    to verify it without reopening the agreement."""
    f = next(x for x in _run(BROKEN)
             if x.authority == "Requisition date after completion")
    assert "June 15, 2026" in f.finding
    assert "June 01, 2026" in f.finding or "June 1, 2026" in f.finding
    assert f.risk == cs.RISK_CRITICAL


def test_a_trust_finding_names_the_amount():
    f = next(x for x in _run(BROKEN) if "TRESA" in x.authority)
    assert "50,000" in f.finding


# ── Contract shape ───────────────────────────────────────────
def test_every_finding_is_citable_and_evidenced():
    for text in (FILLED, BROKEN):
        for f in _run(text):
            assert f.authority, "a finding with no authority"
            assert f.authority_url, f"{f.authority} is not citable"
            assert f.evidence, f"{f.authority} has no evidence"
            assert f.provenance == cs.PROV_DETERMINISTIC


def test_findings_that_ship_a_fix_ship_a_usable_one():
    for f in _run(BROKEN):
        if f.alternative_language:
            assert len(f.alternative_language) > 40


def test_the_pack_is_gated_to_ontario():
    assert _run(BROKEN, province="Alberta") == []


def test_the_pack_is_gated_by_contract_type():
    facts = fx.extract(BROKEN)
    assert aps_facts.run(facts, province="Ontario",
                         contract_type="Employment Agreement") == []


# ── Robustness ───────────────────────────────────────────────
def test_a_failing_rule_costs_only_its_own_finding(monkeypatch):
    """One bad rule must not cost the reviewer the other eleven."""
    def _explode(facts):
        raise RuntimeError("boom")

    original = aps_facts.RULES
    monkeypatch.setattr(aps_facts, "RULES", (_explode,) + original)
    findings = _run(BROKEN)
    assert len(findings) >= 6


def test_no_rule_raises_on_junk():
    for text in ("", "   ", "deposit " * 500, "$" * 200, "\n" * 50):
        aps_facts.run(fx.extract(text), province="Ontario")


def test_an_empty_document_produces_no_findings_about_dates():
    findings = _run("")
    assert not [f for f in findings if "date" in f.authority.lower()
                and "after" in f.authority.lower()]
