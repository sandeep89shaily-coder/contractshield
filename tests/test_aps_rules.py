# ══════════════════════════════════════════════════════════════
# ONTARIO APS RULE PACK
#
# The value of a deterministic pack is that it fires when it should
# and stays quiet when it should. Half the tests here are the
# second kind, because a rule that flags a correctly drafted
# agreement is worse than no rule: it costs the reviewer time on
# every clean file and teaches them to skim the output.
#
# The date-coherence tests matter most. A requisition date after
# closing is arithmetic, and arithmetic is exactly what a language
# model reads past and what a rule engine should never miss.
# ══════════════════════════════════════════════════════════════
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import aps_rules                                             # noqa: E402
import core_schema as cs                                     # noqa: E402
from core_service import CoreService                          # noqa: E402
from policy_store import PolicyStore, DEFAULT_POLICY          # noqa: E402


def _service():
    return CoreService(policy_store=PolicyStore(items=DEFAULT_POLICY))


def _authorities(analysis):
    return " | ".join(f.authority for f in analysis.statutory())


# A deliberately broken agreement: no trust holder, requisition after
# closing, a condition with no waiver mechanism, no residency clause.
BROKEN_APS = """AGREEMENT OF PURCHASE AND SALE
(Residential - Ontario)
This Agreement of Purchase and Sale dated this 10th day of March, 2026.
BETWEEN: John Smith (the "Buyer") AND Michael Brown (the "Seller")
1. The Buyer agrees to purchase the property for a purchase price of $850,000.
2. The Buyer submits a deposit of $50,000.
3. This offer is irrevocable until 11:59 p.m. on March 12, 2026.
4. The completion date shall be June 1, 2026.
5. The Buyer shall be allowed until the requisition date of June 15, 2026 to
   examine the title to the property.
6. This offer is conditional upon the Buyer arranging financing.
7. Title shall be good and marketable, free from all encumbrances.
"""

# The same transaction drafted properly. Nothing in the pack should
# fire on this.
CLEAN_APS = """AGREEMENT OF PURCHASE AND SALE
(Residential - Ontario)
This Agreement of Purchase and Sale dated this 10th day of March, 2026.
BETWEEN: John Smith (the "Buyer") AND Michael Brown (the "Seller")
1. The Buyer agrees to purchase the property for a purchase price of $850,000,
   which price includes any applicable Harmonized Sales Tax (HST).
2. The Buyer shall deliver a deposit of $50,000 to King Kay Realty Inc., to be
   held in trust in the Brokerage's real estate trust account, upon acceptance
   of this Agreement, and credited toward the Purchase Price on completion.
3. This offer is irrevocable by the Buyer until 11:59 p.m. on March 12, 2026.
4. The completion date shall be June 1, 2026.
5. The Buyer shall be allowed until 6:00 p.m. on May 1, 2026, being the
   requisition date, to examine the title to the property at the Buyer's own
   expense.
6. This offer is conditional upon the Buyer arranging financing on or before
   March 25, 2026. The Buyer may waive this condition or give notice of its
   fulfilment in writing to the Seller by that date, failing which this
   Agreement shall be at an end and the deposit returned to the Buyer in full
   without deduction.
7. Title shall be good and marketable, free from all encumbrances.
8. The Seller represents and warrants that the Seller is not a non-resident of
   Canada within the meaning of section 116 of the Income Tax Act (Canada).
"""


# ── The pack fires where it should ───────────────────────────
def test_deposit_with_no_trust_holder_is_critical():
    a = _service().scan(BROKEN_APS, province="Ontario")
    assert "TRESA" in _authorities(a)
    f = next(x for x in a.statutory() if "TRESA" in x.authority)
    assert f.risk == cs.RISK_CRITICAL
    assert f.alternative_language, "A trust finding must ship with the clause"


def test_requisition_date_after_completion_is_caught():
    """The flagship deterministic finding: pure arithmetic that a
    language model reads straight past.

    APS now runs through the fact layer, which formats the date with
    a zero-padded day. The requirement is unchanged — the finding
    must name BOTH dates so the reviewer can verify it without
    reopening the agreement — so the assertion accepts either form.
    """
    a = _service().scan(BROKEN_APS, province="Ontario")
    assert "Requisition date after completion" in _authorities(a)
    f = next(x for x in a.statutory()
             if x.authority == "Requisition date after completion")
    assert "June 15, 2026" in f.finding
    assert ("June 1, 2026" in f.finding or "June 01, 2026" in f.finding)


def test_condition_without_waiver_mechanism_is_caught():
    a = _service().scan(BROKEN_APS, province="Ontario")
    assert "Condition without waiver mechanism" in _authorities(a)


def test_missing_residency_representation_is_caught():
    a = _service().scan(BROKEN_APS, province="Ontario")
    assert "s.116" in _authorities(a)


def test_hst_silence_is_flagged_but_only_moderately():
    a = _service().scan(BROKEN_APS, province="Ontario")
    f = next(x for x in a.statutory() if "HST" in x.authority)
    assert f.risk == cs.RISK_MODERATE, (
        "Silence on HST is a drafting gap, not a void term")


def test_every_aps_finding_is_citable():
    a = _service().scan(BROKEN_APS, province="Ontario")
    for f in a.statutory():
        assert f.authority, "A deterministic finding without an authority "
        assert f.evidence, f"{f.authority} has no evidence"


# ── And stays quiet where it should ──────────────────────────
def test_a_properly_drafted_agreement_produces_no_statutory_findings():
    """The test that decides whether this pack is usable. A rule that
    fires on a clean agreement costs the reviewer time on every file."""
    a = _service().scan(CLEAN_APS, province="Ontario")
    assert not a.statutory(), (
        "False positives on a correctly drafted agreement: "
        + _authorities(a))


def test_clean_agreement_is_safe_to_sign_on_the_statutory_layer():
    import xray
    x = xray.build_xray(_service().scan(CLEAN_APS, province="Ontario"))
    assert x.signing_recommendation != xray.SIGN_DO_NOT


# ── Gating ───────────────────────────────────────────────────
def test_the_pack_does_not_fire_outside_ontario():
    a = _service().scan(BROKEN_APS, province="Alberta")
    assert not [f for f in a.statutory() if "TRESA" in f.authority], (
        "TRESA is Ontario legislation")


def test_the_pack_does_not_fire_on_other_contract_types():
    lease = ("RESIDENTIAL TENANCY AGREEMENT between the Landlord and the "
             "Tenant. The Tenant shall pay a deposit of $2,000. Monthly rent "
             "is payable on the first day of each month. The rental unit is "
             "located in Brampton, Ontario.")
    a = _service().scan(lease, province="Ontario")
    assert not [f for f in a.statutory() if "TRESA" in f.authority], (
        "A tenancy deposit is governed by the RTA, not TRESA")


# ── Date parsing, which everything above depends on ──────────
def test_dates_parse_in_the_formats_these_agreements_actually_use():
    for text, expected in (
        ("completion date shall be June 1, 2026", date(2026, 6, 1)),
        ("completion date of 1st day of June, 2026", date(2026, 6, 1)),
        ("completion date: 2026-06-01", date(2026, 6, 1)),
        ("completion date shall be 1 June 2026", date(2026, 6, 1)),
    ):
        got = aps_rules._date_near(text.lower(), ("completion date",))
        assert got == expected, f"{text!r} parsed as {got}"


def test_date_attribution_is_by_proximity_not_document_order():
    """These agreements are full of dates. A date is only safely
    attributed to the label sitting next to it."""
    text = ("this agreement dated march 10, 2026. the completion date shall "
            "be june 1, 2026. the requisition date is may 1, 2026.")
    assert aps_rules._date_near(text, ("completion date",)) == date(2026, 6, 1)
    assert aps_rules._date_near(text, ("requisition date",)) == date(2026, 5, 1)


def test_a_missing_date_never_produces_a_false_comparison():
    text = ("the completion date shall be june 1, 2026. the buyer shall "
            "examine title before closing.")
    assert aps_rules._aps_requisition_after_completion(text) is None, (
        "With no requisition date there is nothing to compare, and a rule "
        "must not invent one")


def test_irrevocable_after_completion_is_caught():
    text = ("this offer is irrevocable until 11:59 p.m. on june 15, 2026. "
            "the completion date shall be june 1, 2026.")
    assert aps_rules._aps_irrevocable_after_completion(text)


# ── Registration integrity ───────────────────────────────────
def test_every_rule_in_the_pack_is_registered_and_gated():
    import rules_engine
    for name in aps_rules.ONTARIO_APS_RULES:
        entry = rules_engine.STATUTORY_REDLINES.get(name)
        assert entry, f"{name} was not registered with the engine"
        assert entry["provinces"] == ["Ontario"]
        assert "Purchase Agreement" in entry["contract_types"]


def test_no_checker_raises_on_empty_or_junk_input():
    for text in ("", "   ", "asdf " * 400, "deposit", "completion date"):
        for name, rule in aps_rules.ONTARIO_APS_RULES.items():
            rule["checker"](text.lower())      # must not raise


# ══════════════════════════════════════════════════════════════
# FALSE POSITIVES FOUND ON A REAL FILLED-IN AGREEMENT
#
# A completed Ontario purchase and sale agreement produced six
# findings, four of them wrong. Each had a distinct cause, and every
# one of them is the same class of error: a rule that could not read
# the form the document was actually written in, reporting a term as
# missing when it was there.
#
# Four wrong findings out of six is not a tuning problem. It is the
# difference between a tool a reviewer trusts and one they skim.
# ══════════════════════════════════════════════════════════════
FILLED_APS = """ONTARIO RESIDENTIAL PURCHASE AND SALE AGREEMENT
1. THE PARTIES This Agreement of Purchase and Sale dated this 17th day of
August, 2026, between Jonathan D. Miller (the "Vendor") and Sarah A. Jenkins
(the "Purchaser"), for 124 Maplewood Drive, Brampton, Ontario.
2. PURCHASE PRICE The Purchase Price is $1,250,000.00 Canadian Dollars, payable
as follows: a deposit of $62,500.00 submitted via wire transfer to the Listing
Brokerage within 24 hours of acceptance, to be held in trust pending completion.
3. SCHEDULING & COMPLETION DATE This Agreement shall be completed on or before
the 30th day of September, 2026 (the "Completion Date").
4. CONDITIONAL CLAUSES: (a) Financing Condition: This offer is conditional upon
the Purchaser obtaining a firm commitment for financing within five (5) business
days of acceptance. (b) Home Inspection Condition: This offer is conditional
upon the inspection being satisfactory. The Purchaser shall have seven (7)
business days from acceptance to waive or fulfill this condition.
5. TITLE REQUISITIONS The Purchaser is allowed until September 9, 2026
(twenty-one (21) days prior to the Completion Date) to examine the title.
6. HST: If the sale is subject to HST, such HST shall be included in the price.
"""


def test_a_deposit_due_within_hours_has_a_deadline():
    """"Within 24 hours of acceptance" is tighter than any day-based
    form and was reported as having no deadline at all."""
    a = _service().scan(FILLED_APS, province="Ontario")
    assert "Deposit delivery deadline" not in _authorities(a)


def test_conditions_with_spelled_out_deadlines_are_recognised():
    """"five (5) business days" puts the digits inside brackets the
    pattern did not expect, so a condition with a deadline was
    reported as having none."""
    a = _service().scan(FILLED_APS, province="Ontario")
    assert "Condition without deadline" not in _authorities(a)


def test_legal_number_style_is_normalised_before_any_numeric_rule():
    assert aps_rules._norm("five (5) business days") == "5 business days"
    assert aps_rules._norm("twenty-one (21) days") == "21 days"
    assert aps_rules._norm("seven (7) business days") == "7 business days"


def test_the_filled_agreement_only_reports_what_is_genuinely_absent():
    """Two findings survive, and both are real: there is no
    irrevocable date and no residency representation."""
    a = _service().scan(FILLED_APS, province="Ontario")
    authorities = _authorities(a)
    assert "Irrevocable date (missing)" in authorities
    assert "s.116" in authorities
    assert len(a.statutory()) == 3, (
        "Anything beyond these three is a false positive. The third is the "
        "waiver clause with no delivery mechanism: " + authorities)


def test_a_deposit_held_in_trust_is_not_flagged():
    a = _service().scan(FILLED_APS, province="Ontario")
    assert "TRESA" not in _authorities(a)


def test_hst_addressed_in_the_price_is_not_flagged():
    a = _service().scan(FILLED_APS, province="Ontario")
    assert "HST" not in _authorities(a)
