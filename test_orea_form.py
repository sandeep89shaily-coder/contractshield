# ══════════════════════════════════════════════════════════════
# A REAL EXECUTED OREA FORM 100
#
# Ten pages, scanned, handwritten entries on printed lines. This is
# the standard form used for every residential resale in Ontario and
# it is exactly what the buyer of this product handles all day.
#
# Run against it, the product produced two findings and both were
# wrong. Four extraction bugs were responsible, and every one of them
# was invisible on a typed agreement:
#
#   • "Dollars (CDN$) 20,471.71" — the currency marker is inside
#     brackets, so the purchase price and the deposit were not read
#     AT ALL
#   • "25th day of April 20 17" — the form prints "20" and the year
#     is written after it, so every date came out as 2020
#   • "the 28 day of April" — read as a duration of 28 days,
#     inventing deadlines that are not in the document
#   • a status certificate demanded of vacant land
#
# And it exposed two defects the product could not see at all, both
# of them real and both in the executed agreement:
#
#   • a requisition date reading "the 27 day of ......, 20......" —
#     day written, month and year blank
#   • the deposit holder line left empty while the boilerplate still
#     says the deposit is held in trust
#
# The text below is a faithful transcription of the relevant parts.
# ══════════════════════════════════════════════════════════════
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fact_extraction as fx                                  # noqa: E402
from core_service import CoreService                           # noqa: E402

OREA = """OREA Ontario Real Estate Association Agreement of Purchase and Sale
Form 100 for use in the Province of Ontario
This Agreement of Purchase and Sale dated this 25th day of April 20 17
BUYER, 2498810 Ontario Inc. (Full legal names of all Buyers), agrees to purchase from
SELLER, The Corporation of the County of Brant (Full legal names of all Sellers), the following
REAL PROPERTY:
Address Vacant land at 194 East River Road, Brant
and legally described as Part of the Road Allowance between Concession 2 and 3,
former Township of South Dumfries, County of Brant (the "property")
PURCHASE PRICE: Dollars (CDN$) 20,471.71
TWENTY THOUSAND FOUR HUNDRED SEVENTY ONE -----71/100 Dollars
DEPOSIT: Buyer submits ONE-----xx/100 (Herewith/Upon Acceptance)
Dollars (CDN$) 1.00
by negotiable cheque payable to .................... "Deposit Holder" to be held
in trust pending completion or other termination of this Agreement. For the purposes
of this Agreement, "Upon Acceptance" shall mean that the Buyer is required to deliver
the deposit to the Deposit Holder within 24 hours of the acceptance of this Agreement.
The Deposit Holder shall place the deposit in trust in the Deposit Holder's
non-interest bearing Real Estate Trust Account.
Buyer agrees to pay the balance as more particularly set out in Schedule A attached.
SCHEDULE(S) A and B - detailed legal description attached hereto form(s) part of this Agreement.
1. IRREVOCABILITY: This offer shall be irrevocable by Buyer until 5:00 p.m. on the
26th day of April 20 17, after which time, if not accepted, this offer shall be null and void.
2. COMPLETION DATE: This Agreement shall be completed by no later than 6:00 p.m.
on the 28 day of April 20 17.
7. HST: If the sale of the property is subject to Harmonized Sales Tax (HST), then such
tax shall be in addition to the Purchase Price.
8. TITLE SEARCH: Buyer shall be allowed until 6:00 p.m. on the 27 day of ....................,
20.......... (Requisition Date) to examine the title to the property at Buyer's own expense.
17. RESIDENCY: The Seller represents and warrants that the Seller is not and on completion
will not be a non-resident under the non-residency provisions of the Income Tax Act.
23. UFFI: Seller represents and warrants to Buyer that during the time Seller has owned
the property, Seller has not caused any building to be insulated with ureaformaldehyde.
"""


def _facts():
    return fx.extract(OREA)


def _scan():
    return CoreService().scan(OREA, province="Ontario")


# ── The four extraction bugs ─────────────────────────────────
def test_a_bracketed_currency_marker_is_read():
    """"Dollars (CDN$) 20,471.71". Both figures on the form were
    invisible, on the standard form used for every residential
    resale in Ontario."""
    facts = _facts()
    price = facts.money_for("purchase_price")
    deposit = facts.money_for("deposit")
    assert price and price[0].amount == 20471.71
    assert deposit and deposit[0].amount == 1.00


def test_the_split_year_on_a_printed_form_is_read():
    """The form prints "20" and the year is written after it. Read
    literally, every date on every executed OREA form was 2020 —
    including the completion date the arithmetic compares against."""
    facts = _facts()
    assert facts.date_for("completion").value == date(2017, 4, 28)
    assert facts.date_for("irrevocable").value == date(2017, 4, 26)
    assert facts.date_for("agreement_date").value == date(2017, 4, 25)


def test_a_day_of_month_is_not_a_duration():
    """"the 28 day of April" produced a 28-day deadline that is not
    in the document — the worst kind of false fact, because a rule
    looking for a missing deadline then finds one."""
    facts = _facts()
    invented = [d for d in facts.durations
                if d.label in ("completion", "requisition", "purchase_price")]
    assert not invented, [d.raw if hasattr(d, "raw") else d.unit
                          for d in invented]


def test_the_deposit_deadline_is_still_read():
    facts = _facts()
    deposit = facts.duration_near("deposit")
    assert deposit is not None and deposit.hours == 24


def test_no_status_certificate_is_demanded_of_vacant_land():
    """A road allowance in South Dumfries is not a condominium.
    Asking for a status certificate is the kind of wrong question
    that teaches a reviewer to skim the list."""
    labels = " ".join(f.clause_label.lower() for f in _scan().findings)
    assert "status certificate" not in labels


# ── The two real defects ─────────────────────────────────────
def test_the_half_completed_requisition_date_is_caught():
    """The single most consequential defect in the agreement. A date
    rule sees no date and stays silent; a blank checker sees one
    dotted line among forty."""
    findings = _scan().statutory()
    incomplete = [f for f in findings if f.authority == "Incomplete date field"]
    assert incomplete, "the half-filled requisition date was not reported"
    assert incomplete[0].clause_key == "requisition"
    assert "27 day of" in incomplete[0].finding


def test_the_unnamed_deposit_holder_is_caught():
    """The boilerplate still says "in trust", so the trust rule
    passes and the gap goes unreported."""
    authorities = " ".join(f.authority for f in _scan().statutory())
    assert "Deposit holder not named" in authorities


# ── And nothing false ────────────────────────────────────────
def test_the_stated_price_is_not_reported_blank():
    labels = " ".join(f.clause_label for f in _scan().findings)
    assert "Blank: the purchase price" not in labels
    assert "Blank: the deposit amount" not in labels


def test_the_completed_dates_are_not_reported_missing_or_incoherent():
    authorities = " ".join(f.authority for f in _scan().statutory())
    assert "Irrevocable date (missing)" not in authorities
    assert "after completion" not in authorities


def test_residency_and_hst_are_seen_as_present():
    authorities = " ".join(f.authority for f in _scan().statutory())
    assert "s.116" not in authorities
    assert "HST treatment (silent)" not in authorities


def test_the_whole_form_produces_only_real_findings():
    """Five findings, and every one is a defect in the executed
    agreement rather than an artefact of reading it:

      • the parcel is part of a road allowance with no consent
        condition — the defect that voids a closing
      • a $1.00 deposit against a $20,471.71 price
      • Schedules A and B that must be read against the body
      • a requisition date with no month or year
      • a blank deposit holder line

    Two of these were invisible to the product a day ago."""
    authorities = {f.authority for f in _scan().statutory()}
    expected = {
        "Planning Act s.50 (consent to sever)",
        "Nominal deposit",
        "Schedules reviewed as a set",
        "Incomplete date field",
        "Deposit holder not named",
    }
    assert authorities == expected, sorted(authorities ^ expected)
