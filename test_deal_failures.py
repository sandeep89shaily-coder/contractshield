# ══════════════════════════════════════════════════════════════
# THE DEAL FAILURE RULES
#
# A statute tells you what the law requires. It does not tell you
# which clause blew up someone's closing. These rules come from
# deal_failures.py and cover defects that are LAWFUL — the clause is
# valid and the problem is what it does in practice.
#
# They are the ones a statute reader would not think to look for,
# and they are where the product stops being a section-number
# checker.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import aps_facts                                              # noqa: E402
import core_schema as cs                                      # noqa: E402
import deal_failures as df                                    # noqa: E402
import fact_extraction as fx                                  # noqa: E402
from core_service import CoreService                           # noqa: E402


def _run(text):
    return aps_facts.run(fx.extract(text), province="Ontario")


def _authorities(findings):
    return " | ".join(f.authority for f in findings)


# ── Requisition period too short ─────────────────────────────
def test_a_requisition_date_one_day_before_closing_is_flagged():
    """Coherent on its face, useless in practice. A search, a
    requisition letter and an answer do not fit into a day."""
    text = ("AGREEMENT OF PURCHASE AND SALE. The completion date shall be "
            "June 1, 2026. The Buyer is allowed until the requisition date "
            "of May 31, 2026 to examine title.")
    f = next(x for x in _run(text)
             if x.authority == "Requisition period too short")
    assert "1 day" in f.finding
    assert f.risk == cs.RISK_HIGH


def test_a_workable_requisition_period_is_not_flagged():
    text = ("AGREEMENT OF PURCHASE AND SALE. The completion date shall be "
            "June 1, 2026. The Buyer is allowed until the requisition date "
            "of May 10, 2026 to examine title.")
    assert "Requisition period too short" not in _authorities(_run(text))


def test_the_short_period_rule_does_not_double_up_with_the_arithmetic_rule():
    """A requisition date AFTER completion is a different finding.
    Reporting both would be one defect shown twice."""
    text = ("The completion date shall be June 1, 2026. The requisition date "
            "of June 15, 2026 applies.")
    authorities = _authorities(_run(text))
    assert "Requisition date after completion" in authorities
    assert "Requisition period too short" not in authorities


# ── Planning Act ─────────────────────────────────────────────
def test_a_part_lot_conveyance_without_consent_is_critical():
    """The defect that VOIDS a closing rather than delaying it."""
    text = ("AGREEMENT OF PURCHASE AND SALE. The property is legally "
            "described as Part of the Road Allowance between Concession 2 "
            "and 3, former Township of South Dumfries. Purchase price "
            "$20,471.71.")
    f = next(x for x in _run(text) if "Planning Act" in x.authority)
    assert f.risk == cs.RISK_CRITICAL
    assert f.alternative_language


def test_the_boilerplate_planning_clause_does_not_satisfy_the_rule():
    """The OREA clause makes the agreement effective only if the
    seller complies. It obliges nobody to obtain the consent."""
    text = ("The property is described as Part of Lot 5, Plan 2R-8104. "
            "15. PLANNING ACT: This Agreement shall be effective to create an "
            "interest in the property only if Seller complies with the "
            "subdivision control provisions of the Planning Act.")
    findings = _run(text)
    f = next(x for x in findings if "Planning Act" in x.authority)
    assert "does not oblige anyone" in f.finding


def test_a_real_consent_condition_satisfies_the_rule():
    text = ("The property is described as Part of Lot 5, Plan 2R-8104. This "
            "Agreement is conditional upon the Seller obtaining consent to "
            "sever from the Committee of Adjustment on or before May 1, 2026.")
    assert "Planning Act" not in _authorities(_run(text))


def test_a_whole_lot_conveyance_is_not_flagged():
    text = ("AGREEMENT OF PURCHASE AND SALE for 124 Maplewood Drive, "
            "Brampton. Purchase price $850,000.")
    assert "Planning Act" not in _authorities(_run(text))


# ── Nominal deposit ──────────────────────────────────────────
def test_a_one_dollar_deposit_on_a_twenty_thousand_purchase_is_named():
    """Found on a real agreement. Perfectly lawful, and it leaves the
    seller with no practical security."""
    text = ("The Buyer agrees to purchase for a purchase price of "
            "$20,471.71. The Buyer submits a deposit of $1.00 to be held in "
            "trust upon acceptance.")
    f = next(x for x in _run(text) if x.authority == "Nominal deposit")
    assert "$1.00" in f.finding
    assert f.risk == cs.RISK_MODERATE, "lawful, so not critical"


def test_an_ordinary_deposit_is_not_flagged():
    text = ("The Buyer agrees to purchase for a purchase price of $850,000. "
            "The Buyer submits a deposit of $50,000 to be held in trust upon "
            "acceptance.")
    assert "Nominal deposit" not in _authorities(_run(text))


# ── Waiver delivery ──────────────────────────────────────────
def test_a_waiver_with_no_delivery_rules_is_flagged():
    text = ("This offer is conditional upon the Buyer arranging financing by "
            "May 1, 2026. The Buyer may waive this condition by notice.")
    assert "delivery undefined" in _authorities(_run(text))


def test_a_waiver_with_delivery_rules_is_not_flagged():
    text = ("This offer is conditional upon financing by May 1, 2026. The "
            "Buyer may waive this condition by notice in writing delivered "
            "personally or transmitted electronically, and such notice shall "
            "be deemed received on the day of transmission.")
    assert "delivery undefined" not in _authorities(_run(text))


# ── Pre-construction financing ───────────────────────────────
def test_an_unconditional_builder_agreement_names_the_financing_risk():
    """The risk pre-construction buyers understand least."""
    text = ("AGREEMENT OF PURCHASE AND SALE - NEW CONDOMINIUM. The Vendor "
            "agrees to sell Unit 1204. Purchase price $749,900. Tentative "
            "occupancy is expected in 2029. The Tarion Addendum is attached.")
    a = CoreService().scan(text, province="Ontario")
    f = next(x for x in a.statutory() if "Financing risk" in x.authority)
    assert f.risk == cs.RISK_MODERATE, (
        "Almost every builder agreement is unconditional as to financing, so "
        "this is a standing characteristic of the class rather than a defect "
        "in one document. Flagged higher it would put a red banner on every "
        "pre-construction review, which is how a reviewer learns to ignore "
        "red banners")
    assert "shortfall on resale" in f.finding
    assert "Advisory" in f.finding


def test_a_builder_agreement_with_a_financing_condition_is_not_flagged():
    text = ("AGREEMENT OF PURCHASE AND SALE - NEW CONDOMINIUM for Unit 1204. "
            "Tentative occupancy 2029. This agreement is conditional upon the "
            "Purchaser obtaining mortgage financing. The Tarion Addendum is "
            "attached.")
    a = CoreService().scan(text, province="Ontario")
    assert "Financing risk" not in " ".join(f.authority for f in a.statutory())


# ── The database itself ──────────────────────────────────────
def test_every_detected_entry_names_a_rule():
    for f in df.ALL:
        if f.detection == df.DETECTED:
            assert f.rule, f"{f.key} is marked detected but names no rule"


def test_every_named_rule_actually_exists():
    """A database claiming coverage the engine does not have is worse
    than one admitting the gap."""
    import precon_rules
    import rules_engine
    known = set(aps_facts.AUTHORITY_URLS) | set(rules_engine.STATUTORY_REDLINES)
    known |= set(precon_rules.ONTARIO_PRECON_RULES)
    for f in df.ALL:
        if f.detection == df.DETECTED and f.rule:
            assert f.rule in known, f"{f.key} names a rule that does not exist: {f.rule}"


def test_every_entry_says_what_it_costs():
    for f in df.ALL:
        assert f.consequence, f"{f.key} has no consequence"
        assert len(f.consequence) > 30


def test_draft_entries_are_flagged_for_review():
    """Anything marked DRAFT is my reading and nobody has checked it.
    It must not reach a customer-facing finding unreviewed."""
    drafts = [f for f in df.ALL if f.confidence == df.DRAFT]
    for f in drafts:
        assert f.detection != df.DETECTED, (
            f"{f.key} is unverified but is being asserted as a finding")


def test_findings_carry_the_practical_consequence():
    """A finding that cites a section number tells a reviewer what the
    law says. This tells them what it costs, which is the part they
    repeat to the client."""
    text = ("The Buyer agrees to purchase for $850,000 with a deposit of "
            "$50,000. The completion date shall be June 1, 2026. The "
            "requisition date is June 15, 2026.")
    f = next(x for x in _run(text)
             if x.authority == "Requisition date after completion")
    expected = df.find("requisition_after_completion").consequence
    assert expected[:40] in f.business_consequence


def test_the_backlog_is_ordered_worst_first():
    backlog = df.backlog()
    severities = [f.severity for f in backlog]
    ranks = {df.SEV_CRITICAL: 0, df.SEV_HIGH: 1, df.SEV_MODERATE: 2}
    assert severities == sorted(severities, key=lambda s: ranks[s])
