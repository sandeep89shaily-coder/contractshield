# ══════════════════════════════════════════════════════════════
# THE FACT LAYER
#
# Every test in the first half of this file is one of the four
# false positives found on a real filled-in Ontario purchase
# agreement, expressed as a question about facts rather than about
# a rule. They are here because the fact layer exists to make that
# whole class of bug impossible, not to fix four instances of it.
#
# The four:
#   • "within 24 hours" read as no deadline (rule knew only days)
#   • "five (5) business days" read as no deadline (digits in
#     brackets)
#   • $1,250,000.00 purchase price read as blank (signature rule
#     nearby)
#   • a stated completion date read as blank (defined-term
#     reference counted as an empty second mention)
# ══════════════════════════════════════════════════════════════
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fact_extraction as fx                                  # noqa: E402
from contract_facts import normalise                           # noqa: E402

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
the Purchaser obtaining financing within five (5) business days of acceptance.
(b) Home Inspection Condition: The Purchaser shall have seven (7) business days
from acceptance to waive or fulfill this condition.
5. TITLE REQUISITIONS The Purchaser is allowed until September 9, 2026
(twenty-one (21) days prior to the Completion Date) to examine the title.

_______________________          _______________________
Jonathan D. Miller (Vendor)      Sarah A. Jenkins (Purchaser)
"""


# ── The four bugs, as facts ──────────────────────────────────
def test_hours_and_days_are_the_same_kind_of_fact():
    """The deposit deadline bug. "24 hours" and "5 days" were two
    unrelated patterns and one was missing."""
    facts = fx.extract(FILLED_APS)
    deposit = facts.duration_near("deposit")
    assert deposit is not None, "The deposit's deadline was not seen at all"
    assert deposit.hours == 24
    assert deposit.days == 1.0


def test_legal_number_style_never_reaches_a_rule():
    """The condition deadline bug. Digits inside brackets defeated a
    pattern in two separate packs before it was understood as one
    problem."""
    facts = fx.extract(FILLED_APS)
    conditions = [d for d in facts.durations
                  if d.label == "condition_deadline"]
    assert len(conditions) == 2
    assert {d.hours for d in conditions} == {5 * 24, 7 * 24}


def test_a_signature_rule_is_not_a_blank():
    """The purchase price bug. A drawn rule near a clause was read as
    the clause being unfilled."""
    facts = fx.extract(FILLED_APS)
    assert facts.real_blanks() == []
    assert facts.signature_zone > 0


def test_a_stated_value_is_found_whatever_else_the_term_does():
    """The completion date bug. The term appears again as a
    defined-term reference with nothing beside it."""
    facts = fx.extract(FILLED_APS)
    assert facts.has_value_for("purchase_price")
    assert facts.has_value_for("completion")
    assert facts.is_defined("Completion Date")


# ── Normalisation ────────────────────────────────────────────
def test_normalisation_changes_only_the_number():
    """Caught by the very first fixture: a greedy pattern swallowed
    "this offer is conditional upon the Purchaser obtaining financing
    within five (5)" and replaced the whole phrase with "5",
    destroying the label the duration belonged to."""
    text = "This offer is conditional upon financing within five (5) days."
    assert normalise(text) == (
        "This offer is conditional upon financing within 5 days.")


def test_hyphenated_numbers_normalise():
    assert normalise("twenty-one (21) days") == "21 days"


def test_normalisation_leaves_money_alone():
    assert "$62,500.00" in normalise("a deposit of $62,500.00 is payable")


# ── Money ────────────────────────────────────────────────────
def test_money_is_attributed_to_the_term_it_belongs_to():
    facts = fx.extract(FILLED_APS)
    price = facts.money_for("purchase_price")
    deposit = facts.money_for("deposit")
    assert price and price[0].amount == 1250000.0
    assert deposit and deposit[0].amount == 62500.0


def test_money_carries_its_position_and_quote():
    facts = fx.extract(FILLED_APS)
    for m in facts.money:
        assert m.span.quote
        assert m.span.start >= 0


# ── Dates ────────────────────────────────────────────────────
def test_dates_parse_in_the_forms_agreements_actually_use():
    for text, expected in (
        ("the completion date shall be June 1, 2026", date(2026, 6, 1)),
        ("completed on or before the 30th day of September, 2026",
         date(2026, 9, 30)),
        ("the completion date is 2026-06-01", date(2026, 6, 1)),
        ("the completion date shall be 1 June 2026", date(2026, 6, 1)),
    ):
        facts = fx.extract(text)
        found = facts.date_for("completion")
        assert found is not None and found.value == expected, (
            f"{text!r} gave {found.value if found else None}")


def test_dates_are_attributed_by_label_not_by_order():
    facts = fx.extract(FILLED_APS)
    assert facts.date_for("completion").value == date(2026, 9, 30)
    assert facts.date_for("requisition").value == date(2026, 9, 9)
    assert facts.date_for("agreement_date").value == date(2026, 8, 17)


def test_an_absent_date_is_absent_not_guessed():
    facts = fx.extract(FILLED_APS)
    assert facts.date_for("irrevocable") is None


# ── Durations ────────────────────────────────────────────────
def test_business_days_are_marked_as_such():
    facts = fx.extract(FILLED_APS)
    conditions = [d for d in facts.durations
                  if d.label == "condition_deadline"]
    assert all(d.business_days for d in conditions)


def test_every_unit_converts_to_hours():
    for text, hours in (("within 24 hours", 24),
                        ("within 5 days", 120),
                        ("within 2 weeks", 336),
                        ("within 1 month", 730)):
        facts = fx.extract("The deposit is payable " + text + ".")
        d = facts.duration_near("deposit")
        assert d is not None and d.hours == hours, text


# ── Defined terms ────────────────────────────────────────────
def test_defined_terms_and_their_references_are_distinguished():
    facts = fx.extract(FILLED_APS)
    completion = next(t for t in facts.defined_terms
                      if t.name == "Completion Date")
    assert completion.reference_spans, (
        "The later reference must be recorded as a reference, not as a "
        "second definition with nothing beside it")


def test_party_definitions_are_recognised():
    facts = fx.extract(FILLED_APS)
    names = {t.name for t in facts.defined_terms}
    assert {"Vendor", "Purchaser"} <= names


# ── Blanks ───────────────────────────────────────────────────
def test_a_real_blank_is_still_found():
    """The fixes must not buy silence at the cost of the finding that
    matters."""
    template = ("The Purchase Price is $__________ Canadian Dollars, with a "
                "deposit of $__________ payable on signing.")
    facts = fx.extract(template)
    assert len(facts.real_blanks()) == 2


def test_placeholders_count_as_blanks():
    facts = fx.extract("between [SELLER NAME] and [BUYER NAME] for the sale.")
    assert facts.real_blanks()


# ── Clauses ──────────────────────────────────────────────────
def test_clauses_are_split_and_numbered():
    facts = fx.extract(FILLED_APS)
    numbers = [c.number for c in facts.clauses]
    assert numbers[:5] == ["1", "2", "3", "4", "5"]


def test_a_position_resolves_to_its_clause():
    facts = fx.extract(FILLED_APS)
    price = facts.money_for("purchase_price")[0]
    clause = facts.clause_containing(price.span.start)
    assert clause is not None and clause.number == "2"


# ── Robustness ───────────────────────────────────────────────
def test_extraction_never_raises():
    for text in ("", "   ", "$" * 500, "(" * 200, "\n" * 100,
                 "the completion date shall be February 30, 2026",
                 "a" * 40000):
        facts = fx.extract(text)
        assert facts.counts() is not None


def test_an_impossible_date_is_discarded_not_invented():
    facts = fx.extract("completed on or before February 30, 2026")
    assert facts.date_for("completion") is None


def test_facts_serialise():
    import json
    facts = fx.extract(FILLED_APS)
    payload = json.loads(json.dumps(facts.to_dict()))
    assert payload["counts"]["money"] == 2
    assert payload["schema_version"]
