# ══════════════════════════════════════════════════════════════
# ONTARIO PRE-CONSTRUCTION RULE PACK
#
# The resale pack is deliberately gated away from builder
# agreements because four of its rules would give wrong answers on
# one. The first tests here prove that separation actually holds,
# because a resale rule firing on a builder agreement is exactly
# the kind of confident wrong answer that discredits a
# deterministic engine.
#
# As with the resale pack, half these tests assert silence. A rule
# that flags a fairly drafted builder agreement costs the reviewer
# time on every clean file.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core_schema as cs                                     # noqa: E402
import precon_rules                                          # noqa: E402
from core_service import CoreService, detect_contract_type    # noqa: E402
from policy_store import PolicyStore, DEFAULT_POLICY          # noqa: E402


def _service():
    return CoreService(policy_store=PolicyStore(items=DEFAULT_POLICY))


def _authorities(analysis):
    return " | ".join(f.authority for f in analysis.statutory())


# A builder agreement with the terms that actually hurt buyers.
BAD_PRECON = """AGREEMENT OF PURCHASE AND SALE - NEW CONDOMINIUM
The Vendor agrees to sell and the Purchaser agrees to buy Unit 1204, Level 12
of the proposed condominium.
1. Purchase price $749,900.
2. The Purchaser shall pay a deposit of $50,000 on signing and a further
   deposit of $25,000 within 90 days.
3. Interim occupancy is expected in Fall 2027, during which the Purchaser
   shall pay an occupancy fee.
4. The Vendor may extend the occupancy date at its sole discretion without
   compensation to the Purchaser.
5. The Vendor may substitute materials and finishes at its discretion.
6. Development charges, education levies and utility connection charges are
   payable by the Purchaser on closing.
7. HST is payable by the Purchaser.
8. In the event of any conflict, this Agreement shall prevail over the Tarion
   Addendum.
"""

# The same deal drafted fairly. Nothing in the pack should fire.
FAIR_PRECON = """AGREEMENT OF PURCHASE AND SALE - NEW CONDOMINIUM
The Vendor agrees to sell and the Purchaser agrees to buy Unit 1204, Level 12
of the proposed condominium corporation.
1. Purchase price $749,900.
2. The Purchaser shall pay a deposit of $50,000 on signing. All deposits are
   protected under the Ontario New Home Warranties Plan Act to the statutory
   limits, and any excess is covered by excess deposit insurance, particulars
   of which are delivered to the Purchaser.
3. The Tarion Addendum, including a completed Statement of Critical Dates
   showing the tentative occupancy date, the firm occupancy date and the
   outside occupancy date, is attached and forms part of this Agreement. In
   the event of any conflict or inconsistency, the Addendum shall prevail.
4. Delayed occupancy compensation is payable in accordance with the Addendum.
5. Interim occupancy precedes registration, during which the Purchaser pays an
   occupancy fee that does not reduce the Purchase Price.
6. The Purchaser may rescind this Agreement within ten (10) days of receiving
   the executed Agreement or the disclosure statement, whichever is later, in
   accordance with section 73 of the Condominium Act, 1998.
7. The disclosure statement, including the proposed declaration, by-laws and
   budget statement, shall be delivered to the Purchaser.
8. The Purchase Price includes the new housing rebate, which the Purchaser
   assigns to the Vendor. If the Purchaser does not qualify, the rebate amount
   is payable on closing.
9. Development charges, education levies and utility connection charges
   charged to the Purchaser on closing are capped at $12,000 in aggregate.
10. The Purchaser may assign this Agreement with the Vendor's consent, not to
    be unreasonably withheld, on payment of an assignment fee of $5,000.
11. The Vendor may substitute materials and finishes only with items of equal
    or better quality and value, and no material change to the plans shall be
    made without the Purchaser's prior written consent.
"""


# ── Detection and separation from the resale pack ────────────
def test_a_builder_agreement_is_not_read_as_a_resale_purchase():
    ctype, _, _ = detect_contract_type(BAD_PRECON)
    assert ctype == "Pre-Construction Purchase Agreement", (
        "Read as a resale agreement, four resale rules would fire wrongly on "
        "this document")


def test_resale_rules_do_not_fire_on_a_builder_agreement():
    a = _service().scan(BAD_PRECON, province="Ontario")
    for resale_only in ("TRESA", "Requisition date", "Irrevocable date"):
        assert resale_only not in _authorities(a), (
            f"{resale_only} is a resale rule and gives a wrong answer on a "
            f"builder agreement")


def test_precon_rules_do_not_fire_on_a_resale_agreement():
    resale = ("AGREEMENT OF PURCHASE AND SALE (Residential - Ontario). The "
              "Buyer agrees to purchase for $850,000. Deposit of $50,000 held "
              "in trust by the brokerage. This offer is irrevocable until "
              "March 12, 2026. The completion date shall be June 1, 2026.")
    a = _service().scan(resale, province="Ontario")
    for precon_only in ("Tarion", "Condominium Act s.73", "Interim occupancy"):
        assert precon_only not in _authorities(a)


# ── The pack fires where it should ───────────────────────────
def test_reversed_addendum_precedence_is_critical():
    a = _service().scan(BAD_PRECON, province="Ontario")
    assert "Tarion Addendum precedence reversed" in _authorities(a)
    f = next(x for x in a.statutory()
             if x.authority == "Tarion Addendum precedence reversed")
    assert f.risk == cs.RISK_CRITICAL


def test_unilateral_extension_of_closing_is_caught():
    a = _service().scan(BAD_PRECON, province="Ontario")
    assert "Unilateral extension of closing" in _authorities(a)


def test_missing_deposit_protection_is_critical():
    a = _service().scan(BAD_PRECON, province="Ontario")
    f = next(x for x in a.statutory()
             if x.authority == "Deposit protection not stated")
    assert f.risk == cs.RISK_CRITICAL
    assert f.alternative_language


def test_condo_rescission_right_is_flagged_when_absent():
    """The most valuable right the buyer has, and it expires in ten
    days."""
    a = _service().scan(BAD_PRECON, province="Ontario")
    assert "Condominium Act s.73" in _authorities(a)


def test_hst_rebate_assignment_is_flagged_when_unaddressed():
    """The most common unpleasant surprise in pre-construction: an
    investor who will not occupy does not qualify for the rebate and
    finds a five-figure adjustment on closing."""
    a = _service().scan(BAD_PRECON, province="Ontario")
    assert "HST new housing rebate" in _authorities(a)


def test_uncapped_levies_are_flagged():
    a = _service().scan(BAD_PRECON, province="Ontario")
    assert "Uncapped closing adjustments" in _authorities(a)


def test_unrestricted_substitution_right_is_flagged():
    a = _service().scan(BAD_PRECON, province="Ontario")
    assert "Unilateral change of materials" in _authorities(a)


def test_every_precon_finding_is_citable_with_evidence():
    a = _service().scan(BAD_PRECON, province="Ontario")
    for f in a.statutory():
        assert f.authority_url, f"{f.authority} has no citation"
        assert f.evidence, f"{f.authority} has no evidence"


# ── And stays quiet where it should ──────────────────────────
def test_a_fairly_drafted_builder_agreement_raises_no_defects():
    """The test that decides whether this pack is usable in practice.

    Advisories are allowed through: the financing point is true of
    almost every builder agreement and is worth saying once, but it
    is not a defect in this one. What must not appear is anything
    critical or high.
    """
    a = _service().scan(FAIR_PRECON, province="Ontario")
    defects = [f for f in a.statutory()
               if f.risk in (cs.RISK_CRITICAL, cs.RISK_HIGH)]
    assert not defects, (
        "False positives on a fairly drafted builder agreement: "
        + " | ".join(f.authority for f in defects))


def test_the_pack_does_not_fire_outside_ontario():
    a = _service().scan(BAD_PRECON, province="British Columbia")
    assert not [f for f in a.statutory() if "Tarion" in f.authority], (
        "Tarion and the ONHWP Act are Ontario instruments")


# ── Checklist ────────────────────────────────────────────────
def test_precon_checklist_asks_for_the_right_things():
    a = _service().scan(BAD_PRECON, province="Ontario")
    labels = " ".join(f.clause_label.lower() for f in a.missing())
    for expected in ("critical dates", "rescission", "cap on closing"):
        assert expected in labels, f"Pre-construction checklist missed {expected}"


def test_precon_checklist_never_asks_for_resale_clauses():
    a = _service().scan(BAD_PRECON, province="Ontario")
    labels = " ".join(f.clause_label.lower() for f in a.findings)
    for wrong in ("requisition date", "chattels", "uffi", "indemnity",
                  "limitation of liability"):
        assert wrong not in labels, (
            f"'{wrong}' belongs to a resale agreement, not a builder one")


# ── Robustness ───────────────────────────────────────────────
def test_no_checker_raises_on_empty_or_junk_input():
    for text in ("", "   ", "tarion " * 300, "deposit", "condominium"):
        for name, rule in precon_rules.ONTARIO_PRECON_RULES.items():
            rule["checker"](text.lower())


def test_every_rule_is_registered_and_gated():
    import rules_engine
    for name in precon_rules.ONTARIO_PRECON_RULES:
        entry = rules_engine.STATUTORY_REDLINES.get(name)
        assert entry, f"{name} was not registered"
        assert entry["provinces"] == ["Ontario"]
        assert entry["contract_types"] == ["Pre-Construction Purchase Agreement"]
