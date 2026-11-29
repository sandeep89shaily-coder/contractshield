# ══════════════════════════════════════════════════════════════
# A WELL-DRAFTED ONTARIO PURCHASE AGREEMENT
#
# Typed, complete, properly executed, with a named deposit holder,
# coherent dates and a full chattels list. The opposite of the
# scanned OREA form: everything a rule could want is present, so
# every finding it produces has to be genuinely absent from the
# document.
#
# Three bugs surfaced here, and the first is the dangerous kind.
#
#   1. HST was never addressed against the purchase price, and the
#      product said nothing — because the words "+ HST" appear in a
#      line about a rented water heater at $48.50 a month. A false
#      NEGATIVE is worse than a false positive: the reviewer is told
#      nothing and concludes the point is covered.
#   2. The residency gap was reported TWICE, once by the statutory
#      rule and once by the clause checklist, at two different
#      severities.
#   3. The standard documents-and-discharge clause was reported
#      missing because the keywords wanted "deeds" plural and "in
#      THE seller's possession" with the article.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core_schema as cs                                      # noqa: E402
from core_service import CoreService                           # noqa: E402

WELL_DRAFTED = """AGREEMENT OF PURCHASE AND SALE
Standard Residential Freehold Form (Ontario, Canada)
1. PARTIES & PROPERTY INFORMATION
BUYER(S): Michael Edward Ross & Sarah Jane Ross
SELLER(S): David Alexander Miller & Karen Louise Miller
PROPERTY ADDRESS: 142 Oakridge Drive, Brampton, ON L6X 0B9
LEGAL DESCRIPTION: LT 42 PL 43M-1102; CITY OF BRAMPTON, REGIONAL
MUNICIPALITY OF PEEL
2. PURCHASE PRICE & FINANCIAL TERMS
PURCHASE PRICE: $1,185,000.00
DEPOSIT AMOUNT: $50,000.00 payable by Bank Draft within 24 hours of acceptance.
DEPOSIT HOLDER: Royal LePage Real Estate Services Ltd., Brokerage (In Trust)
BALANCE DUE: $1,135,000.00 payable on Completion, subject to adjustments.
3. SCHEDULE & KEY DATES
IRREVOCABILITY: This Offer shall be irrevocable by the Buyer until 11:59 PM on
August 24, 2026.
COMPLETION DATE: The Agreement shall be completed by 5:00 PM on October 15,
2026 (Completion Date).
TITLE SEARCH DATE: Requisition Date: Buyer shall have until 5:00 PM on
September 30, 2026 to examine Title.
4. CHATTELS INCLUDED & FIXTURES EXCLUDED
CHATTELS INCLUDED: refrigerator, gas stove, dishwasher, washer, dryer, all
existing window coverings and light fixtures.
FIXTURES EXCLUDED: Dining room chandelier.
RENTAL ITEMS: Tankless Water Heater ($48.50/month + HST payable to Reliance
Home Comfort).
5. GENERAL PROVISIONS & LEGAL TERMS
TITLE: Seller agrees to convey good and marketable title free from all
encumbrances except registered easements for public utilities.
DOCUMENTS & DISCHARGE: Buyer shall not call for the production of any title
deed, abstract, or proof of title, save as in Seller's possession.
INSPECTION & FINANCING CONDITION: This Offer is conditional upon the Buyer
securing a satisfactory Mortgage Commitment and a satisfactory Building
Inspection report at the Buyer's expense on or before 5:00 PM on September 5,
2026, failing which this Offer shall become null and void and the deposit
returned in full without interest.
ADJUSTMENTS: Any rents, mortgage interest, taxes and unmetered public utility
charges shall be apportioned and allowed to the Completion Date.
6. EXECUTION & SIGNATURES
SIGNED, SEALED & DELIVERED BY SELLER(S): David A. Miller, Karen L. Miller
Date: August 20, 2026
SIGNED, SEALED & DELIVERED BY BUYER(S): Michael E. Ross, Sarah J. Ross
Date: August 20, 2026
"""


def _scan():
    return CoreService().scan(WELL_DRAFTED, province="Ontario")


def _labels():
    return [f.clause_label for f in _scan().findings]


# ── The false negative ───────────────────────────────────────
def test_hst_mentioned_only_on_a_rental_item_does_not_count():
    """The only question that matters on closing is whether the price
    includes HST or is subject to it. "+ HST" on a water heater does
    not answer it, and the product said nothing at all."""
    f = next(x for x in _scan().statutory()
             if x.authority == "HST treatment (silent)")
    assert "never in relation to the purchase price" in f.finding
    assert f.alternative_language


def test_hst_properly_addressed_is_not_flagged():
    text = WELL_DRAFTED.replace(
        "ADJUSTMENTS:",
        "HST: The Purchase Price includes any applicable Harmonized Sales "
        "Tax.\nADJUSTMENTS:")
    a = CoreService().scan(text, province="Ontario")
    assert "HST treatment (silent)" not in " ".join(
        f.authority for f in a.statutory())


# ── The duplicate ────────────────────────────────────────────
def test_one_gap_is_reported_once():
    """The statutory rule says "residency", the checklist says
    "residency_declaration". One gap shown twice, at two severities,
    teaches a reviewer that the list repeats itself."""
    labels = _labels()
    residency = [l for l in labels if "esidency" in l or "s.116" in l]
    assert len(residency) == 1, residency


# ── The false positive ───────────────────────────────────────
def test_the_standard_documents_clause_is_recognised():
    """"Buyer shall not call for the production of any title deed,
    abstract, or proof of title, save as in Seller's possession" IS
    the clause. The keywords wanted "deeds" plural and the article."""
    assert "Survey / Title Documents Delivery" not in _labels()


# ── What is genuinely absent ─────────────────────────────────
def test_the_missing_waiver_mechanism_is_caught():
    """The condition expires into nullity but the Buyer is given no
    right to waive it and make the agreement firm. This is the most
    valuable finding on the document."""
    f = next(x for x in _scan().statutory()
             if x.authority == "Condition without waiver mechanism")
    assert f.risk == cs.RISK_CRITICAL


def test_the_missing_residency_representation_is_caught():
    assert "s.116" in " ".join(f.authority for f in _scan().statutory())


def test_uffi_is_reported_missing():
    assert "UFFI Warranty" in _labels()


def test_nothing_else_is_reported():
    """Four findings, all genuinely absent from the agreement."""
    labels = _labels()
    assert len(labels) == 4, labels


# ── What must NOT be reported ────────────────────────────────
def test_a_named_deposit_holder_is_not_flagged():
    joined = " ".join(_labels())
    assert "TRESA" not in joined
    assert "Deposit holder not named" not in joined


def test_a_normal_deposit_is_not_called_nominal():
    assert "Nominal deposit" not in _labels()


def test_coherent_dates_produce_no_arithmetic_finding():
    joined = " ".join(f.authority for f in _scan().statutory())
    assert "after completion" not in joined
    assert "too short" not in joined, (
        "September 30 to October 15 is fifteen days, which is workable")


def test_a_whole_lot_on_a_registered_plan_is_not_a_severance():
    assert "Planning Act" not in " ".join(_labels())


def test_a_freehold_house_needs_no_status_certificate():
    assert "Status Certificate" not in " ".join(_labels())


def test_no_blanks_are_reported_on_a_completed_agreement():
    assert not [l for l in _labels() if l.startswith("Blank:")]
