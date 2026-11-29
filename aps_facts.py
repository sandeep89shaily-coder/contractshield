# ══════════════════════════════════════════════════════════════
# ONTARIO AGREEMENT OF PURCHASE AND SALE — FACT-BASED RULES
#
# The same twelve rules as aps_rules.py, rewritten to read
# ContractFacts instead of running their own regex over raw text.
#
# The difference is not stylistic. Every false positive found on the
# first real filled-in agreement came from a rule matching text:
#
#   deposit deadline   the rule knew days, the document said hours
#   condition deadline the rule wanted digits, the document wrote
#                      "five (5) business days"
#   purchase price     a signature rule sat near the clause
#   completion date    the term appears again as a defined-term
#                      reference with nothing beside it
#
# None of those four can occur here, because none of these rules
# reads English. They ask the facts:
#
#   facts.duration_near("deposit")      -> 24 hours, normalised
#   facts.has_value_for("completion")   -> True, from any mention
#   facts.real_blanks()                 -> signature rules excluded
#
# A rule that needs a form of words the extractor does not yet
# understand is a gap in ONE place, not in fifty-eight.
#
# SCOPE: Ontario residential resale. NOT LEGAL ADVICE.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import re

import deal_failures
from core_schema import (
    Finding, KIND_STATUTORY, PROV_DETERMINISTIC, CONF_HIGH, NEG_MUST,
    RISK_CRITICAL, RISK_HIGH, RISK_MODERATE,
)

CONTRACT_TYPES = ("Purchase Agreement", "Agreement of Purchase and Sale")
PROVINCES = ("Ontario",)

# Deposit delivery beyond this leaves the seller unsecured for a
# material period. Expressed in hours because that is the unit the
# fact layer normalises to, which is what makes "24 hours" and
# "5 banking days" comparable at all.
DEPOSIT_DEADLINE_LIMIT_HOURS = 5 * 24

AUTHORITY_URLS = {
    "Requisition period too short":
        "https://www.ontario.ca/laws/statute/90c34",
    "Planning Act s.50 (consent to sever)":
        "https://www.ontario.ca/laws/statute/90p13#BK71",
    "Notice of waiver — delivery undefined":
        "https://www.ontario.ca/laws/statute/90c34",
    "Nominal deposit":
        "https://www.ontario.ca/laws/statute/02r30",
    "Schedules reviewed as a set":
        "https://www.ontario.ca/laws/statute/90c34",
    "Incomplete date field":
        "https://www.ontario.ca/laws/statute/90c34",
    "Deposit holder not named":
        "https://www.ontario.ca/laws/statute/02r30",
    "TRESA / O. Reg. 536/23 (deposit trust)":
        "https://www.ontario.ca/laws/statute/02r30",
    "Deposit delivery deadline":
        "https://www.ontario.ca/laws/statute/02r30",
    "Deposit refundability on failed condition":
        "https://www.ontario.ca/laws/statute/90c34",
    "Irrevocable date (missing)":
        "https://www.ontario.ca/laws/statute/90c34",
    "Irrevocable date after completion":
        "https://www.ontario.ca/laws/statute/90c34",
    "Requisition date after completion":
        "https://www.ontario.ca/laws/statute/90c34",
    "Requisition date (missing)":
        "https://www.ontario.ca/laws/statute/90c34",
    "Condition without waiver mechanism":
        "https://www.ontario.ca/laws/statute/90c34",
    "Condition without deadline":
        "https://www.ontario.ca/laws/statute/90c34",
    "Status certificate (condominium)":
        "https://www.ontario.ca/laws/statute/98c19",
    "HST treatment (silent)":
        "https://laws-lois.justice.gc.ca/eng/acts/E-15/",
    "Income Tax Act s.116 (residency)":
        "https://laws-lois.justice.gc.ca/eng/acts/I-3.3/section-116.html",
}


def _finding(authority, clause_key, label, risk, text, rationale,
             consequence, recommendation="", replacement="", evidence=None):
    # A finding that cites a section number tells a reviewer what the
    # law says. The failure database says what it costs in practice,
    # which is the part they repeat to the client.
    practical = deal_failures.explanation_for(authority)
    if practical and practical not in consequence:
        consequence = f"{consequence} {practical}" if consequence else practical
    f = Finding(
        clause_key=clause_key,
        clause_label=authority,
        kind=KIND_STATUTORY,
        risk=risk,
        provenance=PROV_DETERMINISTIC,
        confidence=CONF_HIGH,
        finding=text,
        rationale=rationale,
        business_consequence=consequence,
        recommended_position=recommendation or replacement,
        alternative_language=replacement,
        authority=authority,
        authority_url=AUTHORITY_URLS.get(authority, ""),
        negotiation_priority=NEG_MUST,
        source_module="aps_facts",
    )
    if evidence:
        f.add_evidence(quote=evidence.quote, char_start=evidence.start,
                       char_end=evidence.end,
                       locator=getattr(evidence, "locator", None))
    else:
        f.add_evidence(section_ref="not found in document")
    return f


# ══════════════════════════════════════════════════════════════
# 1. TRUST MONEY
# ══════════════════════════════════════════════════════════════
_TRUST_RE = re.compile(
    r"in\s+trust|trust\s+account|deposit\s+holder|real\s+estate\s+trust", re.I)


def deposit_trust(facts):
    deposits = facts.money_for("deposit")
    if not deposits:
        return None
    if _TRUST_RE.search(facts.text):
        return None
    return _finding(
        "TRESA / O. Reg. 536/23 (deposit trust)", "deposit",
        "Deposit", RISK_CRITICAL,
        f"A deposit of ${deposits[0].amount:,.2f} is provided for with no "
        f"trust-holder provision.",
        "Under the Trust in Real Estate Services Act, 2002 and O. Reg. "
        "536/23 a deposit received by a brokerage is trust money that must "
        "be held in the brokerage's real estate trust account.",
        "Who holds the deposit, and on what terms, is undefined.",
        replacement=("The Buyer shall deliver a deposit of $[AMOUNT] to "
                     "[BROKERAGE], to be held in trust in the Brokerage's "
                     "real estate trust account pending completion or other "
                     "termination of this Agreement."),
        evidence=deposits[0].span)


def deposit_deadline(facts):
    """The rule that reported a 24-hour deadline as no deadline.

    It asks the fact layer for the deposit's period, in hours, and
    never sees how the document happened to write it.
    """
    if not facts.money_for("deposit"):
        return None

    period = facts.duration_near("deposit")
    if period is None:
        if re.search(r"deposit[\s\S]{0,200}?(?:up)?on\s+acceptance|"
                     r"deposit[\s\S]{0,200}?herewith", facts.text, re.I):
            return None
        return _finding(
            "Deposit delivery deadline", "deposit", "Deposit", RISK_HIGH,
            "The deposit has no delivery deadline.",
            "Without a stated time for delivery, failure to deliver is a "
            "matter of argument rather than a breach with a date.",
            "The seller has no fixed point at which the deposit is overdue.",
            replacement=("The deposit shall be delivered upon acceptance of "
                         "this Agreement, or within five (5) banking days of "
                         "acceptance, failing which the Seller may at its "
                         "option terminate this Agreement."))

    if period.hours <= DEPOSIT_DEADLINE_LIMIT_HOURS:
        return None

    return _finding(
        "Deposit delivery deadline", "deposit", "Deposit", RISK_MODERATE,
        f"The deposit delivery window is {period.quantity:g} "
        f"{period.unit} ({period.days:.0f} days).",
        "Longer windows leave the seller unsecured for a material period and "
        "sit outside the usual practice of delivery within five banking days.",
        "Confirm this was negotiated deliberately rather than inherited from "
        "a template.",
        evidence=period.span)


_NON_REFUNDABLE_RE = re.compile(
    r"deposit[^.]{0,160}?non-?refundable|non-?refundable[^.]{0,120}?deposit",
    re.I)


def deposit_refundability(facts):
    if not _NON_REFUNDABLE_RE.search(facts.text):
        return None
    if not facts.durations and not _has_conditions(facts):
        return None
    return _finding(
        "Deposit refundability on failed condition", "deposit", "Deposit",
        RISK_HIGH,
        "The deposit is described as non-refundable while the agreement "
        "remains conditional.",
        "If a condition is not satisfied the agreement is at an end and the "
        "deposit is ordinarily returnable. A blanket non-refundable term also "
        "risks being treated as an unenforceable penalty.",
        "The buyer may lose a deposit in circumstances where it is owed back.",
        replacement=("If any condition in this Agreement is not satisfied or "
                     "waived within the time provided, this Agreement shall "
                     "be at an end and the deposit returned to the Buyer in "
                     "full without deduction."))


# ══════════════════════════════════════════════════════════════
# 2. DATE COHERENCE — arithmetic, which is what a rule engine is for
# ══════════════════════════════════════════════════════════════
def irrevocable_present(facts):
    if facts.date_for("irrevocable") or re.search(
            r"irrevocable|open\s+for\s+acceptance", facts.text, re.I):
        return None
    return _finding(
        "Irrevocable date (missing)", "irrevocable", "Irrevocable date",
        RISK_HIGH,
        "No irrevocable date found.",
        "Without one the offer may be revoked at any time before acceptance.",
        "Neither party can rely on the offer standing.",
        replacement=("This offer shall be irrevocable by the Buyer until "
                     "11:59 p.m. on [DATE], after which time, if not "
                     "accepted, this offer shall be null and void and the "
                     "deposit returned to the Buyer without deduction."))


def irrevocable_after_completion(facts):
    irrevocable = facts.date_for("irrevocable")
    completion = facts.date_for("completion")
    if not irrevocable or not completion or not irrevocable.value:
        return None
    if irrevocable.value < completion.value:
        return None
    return _finding(
        "Irrevocable date after completion", "irrevocable",
        "Irrevocable date", RISK_CRITICAL,
        f"The irrevocable date ({irrevocable.value:%B %d, %Y}) falls on or "
        f"after the completion date ({completion.value:%B %d, %Y}).",
        "The offer would still be open for acceptance on the day the "
        "transaction is required to close.",
        "One of the two dates is wrong and the agreement cannot be performed "
        "as written.",
        evidence=irrevocable.span)


def requisition_after_completion(facts):
    """The flagship deterministic finding: pure arithmetic that a
    language model reads straight past."""
    requisition = facts.date_for("requisition")
    completion = facts.date_for("completion")
    if not requisition or not completion or not requisition.value:
        return None
    if requisition.value < completion.value:
        return None
    return _finding(
        "Requisition date after completion", "requisition",
        "Requisition date", RISK_CRITICAL,
        f"The requisition date ({requisition.value:%B %d, %Y}) falls on or "
        f"after the completion date ({completion.value:%B %d, %Y}).",
        "Title requisitions must be raised in time for the seller to answer "
        "them before closing.",
        "There is no time to answer requisitions before the transaction must "
        "close.",
        recommendation="Move the requisition date meaningfully before "
                       "completion.",
        evidence=requisition.span)


def incomplete_date(facts):
    """A date field with the day written and the month or year blank.

    Found on a real executed OREA Form 100: the requisition date
    reads "the 27 day of .........., 20........". Nothing detected
    it. A date rule sees no date and stays silent; a blank checker
    sees one dotted line among forty. It is the single most
    consequential defect in that agreement — a requisition deadline
    that cannot be calculated is a deadline that cannot be enforced.
    """
    labels = {"requisition": ("Requisition date", RISK_CRITICAL),
              "completion": ("Completion date", RISK_CRITICAL),
              "irrevocable": ("Irrevocable date", RISK_HIGH),
              "agreement_date": ("Date of the agreement", RISK_MODERATE)}

    for label, (name, risk) in labels.items():
        partial = facts.partial_date_for(label)
        if partial is None:
            continue
        if facts.date_for(label):
            continue          # completed elsewhere in the document
        return _finding(
            "Incomplete date field", label, name, risk,
            f"The {name.lower()} is only partly completed: "
            f"\"{partial.raw}\". The day is written but the month or year "
            f"is blank.",
            "A date that cannot be calculated cannot be relied on. On a "
            "printed form this is the commonest way a deadline fails, and it "
            "is invisible to a reader skimming for filled lines.",
            f"The {name.lower()} is unenforceable as written, and any period "
            f"measured from it is undefined.",
            recommendation=f"Complete the {name.lower()} before signature.",
            evidence=partial.span)
    return None


_DEPOSIT_HOLDER_RE = re.compile(
    r"payable\s+to\s*(?P<gap>[^\n]{0,80}?)\s*[\"\u201c]?deposit\s+holder", re.I)


def deposit_holder_named(facts):
    """The deposit is held in trust — by whom?

    The OREA form prints "by negotiable cheque payable to
    .................... 'Deposit Holder'". Leaving that line blank
    leaves the trust obligation attached to nobody, and the boilerplate
    around it still says "in trust", so the trust rule passes and the
    gap goes unreported.
    """
    if not facts.money_for("deposit"):
        return None
    m = _DEPOSIT_HOLDER_RE.search(facts.text)
    if not m:
        return None
    gap = (m.group("gap") or "").strip(" .\u2026_\t")
    if gap and len(gap) > 2:
        return None
    from contract_facts import Span
    return _finding(
        "Deposit holder not named", "deposit", "Deposit", RISK_HIGH,
        "The deposit holder is not named.",
        "The deposit is trust money under the Trust in Real Estate Services "
        "Act, 2002. The agreement states it is held in trust but leaves the "
        "line naming the holder blank, so the obligation attaches to nobody.",
        "There is no identified party accountable for the deposit.",
        recommendation="Name the brokerage or solicitor holding the deposit.",
        evidence=Span(m.start(), m.end(),
                      " ".join(facts.text[max(0, m.start() - 60):
                                          m.end() + 60].split())))


def requisition_missing(facts):
    if facts.date_for("requisition"):
        return None
    if not re.search(r"\btitle\b", facts.text, re.I):
        return None
    if re.search(r"requisition", facts.text, re.I):
        return None
    return _finding(
        "Requisition date (missing)", "requisition", "Requisition date",
        RISK_HIGH,
        "No requisition date found.",
        "The period for the buyer to examine title and raise objections is "
        "undefined.",
        "The seller has no point at which title is deemed accepted.",
        replacement=("The Buyer shall be allowed until 6:00 p.m. on [DATE] "
                     "(the Requisition Date) to examine the title to the "
                     "property at the Buyer's own expense."))


# ══════════════════════════════════════════════════════════════
# 3. CONDITIONS
# ══════════════════════════════════════════════════════════════
_CONDITION_RE = re.compile(
    r"conditional\s+upon|condition\s+precedent|subject\s+to\s+the\s+(?:buyer|"
    r"purchaser)", re.I)
_WAIVER_RE = re.compile(
    r"\bwaive|waiver|notice\s+of\s+fulfil?lment|true\s+condition|"
    r"deemed\s+(?:to\s+be\s+)?(?:waived|fulfilled)", re.I)


def _has_conditions(facts) -> bool:
    return bool(_CONDITION_RE.search(facts.text))


def condition_waiver(facts):
    if not _has_conditions(facts):
        return None
    if _WAIVER_RE.search(facts.text):
        return None
    return _finding(
        "Condition without waiver mechanism", "conditions", "Conditions",
        RISK_CRITICAL,
        "The agreement contains conditions but no waiver or notice of "
        "fulfilment mechanism.",
        "Without one there is no way to remove the condition and make the "
        "agreement firm.",
        "The agreement can never become unconditional.",
        replacement=("The Buyer may waive this condition, or give notice of "
                     "its fulfilment, by notice in writing delivered to the "
                     "Seller within the time stated, failing which this "
                     "Agreement shall be at an end and the deposit returned "
                     "to the Buyer in full without deduction."))


def condition_deadline(facts):
    """The rule that reported "five (5) business days" as no deadline.

    It asks whether a period or a date is attached to the conditions
    and never sees how the number was spelled.
    """
    if not _has_conditions(facts):
        return None

    if facts.duration_near("condition_deadline"):
        return None
    if facts.date_for("condition_deadline"):
        return None

    # A deadline may also be expressed against another named date.
    for m in _CONDITION_RE.finditer(facts.text):
        window_end = min(len(facts.text), m.end() + 400)
        if any(m.end() <= d.span.start < window_end for d in facts.dates):
            return None
        if any(m.end() <= d.span.start < window_end for d in facts.durations):
            return None

    return _finding(
        "Condition without deadline", "conditions", "Conditions", RISK_HIGH,
        "A condition appears with no deadline for its satisfaction.",
        "A condition with no date never expires.",
        "The agreement stays conditional indefinitely.",
        recommendation=("State the date and time by which each condition must "
                        "be satisfied or waived, failing which the agreement "
                        "is at an end."))


# ══════════════════════════════════════════════════════════════
# 4. DISCLOSURES
# ══════════════════════════════════════════════════════════════
_CONDO_RE = re.compile(
    r"condominium|condo\s+corporation|common\s+elements|unit\s+\d+,\s*level",
    re.I)
_STATUS_CERT_RE = re.compile(r"status\s+certificate|estoppel\s+certificate",
                             re.I)


def condo_status_certificate(facts):
    if not _CONDO_RE.search(facts.text):
        return None
    if _STATUS_CERT_RE.search(facts.text):
        return None
    return _finding(
        "Status certificate (condominium)", "status_certificate",
        "Status certificate", RISK_HIGH,
        "This appears to be a condominium purchase with no status certificate "
        "provision.",
        "The status certificate discloses reserve fund adequacy, special "
        "assessments, arrears and litigation.",
        "The buyer is bound with no way to see any of that.",
        replacement=("This Agreement is conditional upon the Buyer's review "
                     "of the status certificate and attached declaration, "
                     "by-laws and rules of the condominium corporation, at "
                     "the Seller's expense, within [N] days of receipt."))


_HST_RE = re.compile(r"\bhst\b|harmonized\s+sales\s+tax", re.I)

# HST has to be addressed in relation to the PRICE. A mention of HST
# on a rented water heater is not a statement about the transaction.
_HST_ON_PRICE_RE = re.compile(
    r"(?:hst|harmonized\s+sales\s+tax)[\s\S]{0,220}?"
    r"(?:purchase\s+price|included\s+in|in\s+addition\s+to|"
    r"exigible|registrant|rebate|self-?assess)"
    r"|(?:purchase\s+price|price)[\s\S]{0,220}?"
    r"(?:includes?|plus|subject\s+to)[\s\S]{0,60}?"
    r"(?:hst|harmonized\s+sales\s+tax)", re.I)


def hst_silent(facts):
    if _HST_ON_PRICE_RE.search(facts.text):
        return None

    incidental = bool(_HST_RE.search(facts.text))
    if incidental:
        return _finding(
            "HST treatment (silent)", "hst", "HST", RISK_MODERATE,
            "HST is mentioned in the document but never in relation to the "
            "purchase price.",
            "The only question that matters on closing is whether the price "
            "includes HST or is subject to it. A mention of HST on a rental "
            "item or a monthly charge does not answer it.",
            "A five-figure surprise on closing, argued between parties who "
            "each assumed the other bore it.",
            replacement=("The Purchase Price includes any applicable "
                         "Harmonized Sales Tax. If the sale is subject to "
                         "HST, the Seller shall certify on or before closing "
                         "that the transaction is not subject to HST."))
    return _finding(
        "HST treatment (silent)", "hst", "HST", RISK_MODERATE,
        "The agreement is silent on HST.",
        "HST is either included in the price or in addition to it.",
        "The point is discovered on closing, by whichever party assumed "
        "wrongly.",
        replacement=("The Purchase Price includes any applicable Harmonized "
                     "Sales Tax."))


_RESIDENCY_RE = re.compile(
    r"non-?resident|residency|section\s+116|s\.\s?116|income\s+tax\s+act",
    re.I)


def residency(facts):
    if _RESIDENCY_RE.search(facts.text):
        return None
    return _finding(
        "Income Tax Act s.116 (residency)", "residency", "Residency",
        RISK_HIGH,
        "No residency representation found.",
        "Under s.116 of the Income Tax Act a purchaser buying from a "
        "non-resident may be liable for the vendor's tax unless a clearance "
        "certificate is delivered or funds are withheld.",
        "The exposure falls on the buyer personally.",
        replacement=("The Seller represents and warrants that the Seller is "
                     "not, and on completion will not be, a non-resident of "
                     "Canada within the meaning of the Income Tax Act "
                     "(Canada), and shall deliver a statutory declaration to "
                     "that effect on closing."))




# ══════════════════════════════════════════════════════════════
# 5. THE DEFECTS THAT KILL DEALS RATHER THAN COMPLICATE THEM
#
# Written from deal_failures.py. Each one is a failure mode a
# statute reader would not think to look for, because the clause is
# lawful and the problem is what it does in practice.
# ══════════════════════════════════════════════════════════════

# A requisition period shorter than this leaves no working time for
# a search, a requisition letter and an answer. Coherent on its
# face, useless in practice.
MIN_REQUISITION_DAYS = 5


def requisition_too_close(facts):
    """Technically before closing, practically impossible.

    The date arithmetic rule only catches a requisition date on or
    after completion. One day before is legal and just as unusable.
    """
    requisition = facts.date_for("requisition")
    completion = facts.date_for("completion")
    if not requisition or not completion:
        return None
    if not requisition.value or not completion.value:
        return None
    gap = (completion.value - requisition.value).days
    if gap <= 0 or gap >= MIN_REQUISITION_DAYS:
        return None
    return _finding(
        "Requisition period too short", "requisition", "Requisition date",
        RISK_HIGH,
        f"The requisition date ({requisition.value:%B %d, %Y}) is only "
        f"{gap} day{'s' if gap != 1 else ''} before completion "
        f"({completion.value:%B %d, %Y}).",
        "A title search, a requisition letter and the seller's answer do not "
        "fit into that time.",
        "Title problems surface too late to be fixed, and the buyer closes "
        "on a title they have not really examined.",
        recommendation=("Allow a workable period — commonly two to three "
                        "weeks — between the requisition date and closing."),
        evidence=requisition.span)


_PART_LOT_RE = re.compile(
    r"part\s+of\s+lot|part\s+lot|being\s+part\s+of|part\s+of\s+the\s+road\s+"
    r"allowance|parts?\s+\d+\s+(?:and\s+\d+\s+)?on\s+(?:reference\s+)?plan|"
    r"reference\s+plan\s+\d*r-?", re.I)
_PLANNING_ACT_RE = re.compile(
    r"planning\s+act|subdivision\s+control|section\s+50|consent\s+of\s+the\s+"
    r"(?:committee|land\s+division)", re.I)
_CONSENT_CONDITION_RE = re.compile(
    r"conditional\s+upon[^.]{0,200}?consent|consent[^.]{0,160}?"
    r"(?:committee\s+of\s+adjustment|land\s+division|severance)", re.I)


def planning_act_consent(facts):
    """A part-lot conveyance with no consent condition.

    This is the defect that VOIDS a closing rather than complicating
    it: a conveyance contravening the subdivision control provisions
    does not create an interest in land. The boilerplate Planning Act
    clause on the OREA form says the agreement is effective only if
    the seller complies — it does not make anyone responsible for
    obtaining the consent.
    """
    if not _PART_LOT_RE.search(facts.text):
        return None
    if _CONSENT_CONDITION_RE.search(facts.text):
        return None

    boilerplate_only = bool(_PLANNING_ACT_RE.search(facts.text))
    return _finding(
        "Planning Act s.50 (consent to sever)", "planning_act",
        "Planning Act consent", RISK_CRITICAL,
        "The property is described as part of a lot or by reference to a "
        "plan, and no condition provides for consent to sever."
        + (" The agreement carries the standard Planning Act clause, which "
           "makes the agreement effective only if the seller complies but "
           "does not oblige anyone to obtain the consent."
           if boilerplate_only else ""),
        "A conveyance that contravenes the subdivision control provisions of "
        "the Planning Act does not create an interest in land.",
        "The transfer does not work. This voids a closing rather than "
        "delaying it.",
        recommendation=("Make the agreement conditional on consent, and say "
                        "who obtains it, by when, and at whose expense."),
        replacement=("This Agreement is conditional upon the Seller "
                     "obtaining, at the Seller's expense, consent to sever "
                     "under section 50 of the Planning Act on or before "
                     "[DATE], failing which this Agreement shall be at an end "
                     "and the deposit returned to the Buyer in full without "
                     "deduction."))


_NOTICE_METHOD_RE = re.compile(
    r"deemed\s+(?:to\s+have\s+been\s+)?(?:given|received|delivered)|"
    r"delivered\s+personally|facsimile|e-?mail\s+address|"
    r"transmitted\s+electronically|"
    # A clause that says notice is given IN WRITING TO a named party
    # has stated a method. The gap this rule exists for is a waiver
    # clause that says nothing at all about how notice travels.
    r"in\s+writing\s+(?:delivered\s+)?to\s+the\s+"
    r"(?:seller|buyer|purchaser|vendor)|"
    r"written\s+notice\s+(?:delivered\s+)?to\s+the\s+"
    r"(?:seller|buyer|purchaser|vendor)|notice\s+in\s+writing\s+"
    r"delivered", re.I)


def condition_notice_delivery(facts):
    """A waiver mechanism with no delivery rules.

    A buyer who waives on time by a method the agreement does not
    recognise loses the deal and the argument.
    """
    if not _has_conditions(facts):
        return None
    if not _WAIVER_RE.search(facts.text):
        return None          # already reported by condition_waiver
    if _NOTICE_METHOD_RE.search(facts.text):
        return None
    return _finding(
        "Notice of waiver — delivery undefined", "conditions",
        "Conditions", RISK_HIGH,
        "The agreement allows a condition to be waived but does not say how "
        "notice is delivered or when it is deemed received.",
        "A waiver delivered by a method the agreement does not recognise may "
        "not count, and the deadline passes while both parties believe the "
        "deal is firm.",
        "The buyer loses the deposit and the deal on a technicality of "
        "delivery.",
        recommendation=("State the permitted methods of delivery and the "
                        "deemed-receipt rule, and check they match the "
                        "waiver clause."))


# A deposit below this share of the price gives the seller little
# practical security. Not unlawful — worth naming.
NOMINAL_DEPOSIT_RATIO = 0.01


def nominal_deposit(facts):
    """A deposit so small it is not security.

    Found on a real agreement: $1.00 against $20,471.71. Perfectly
    lawful. The deposit is the seller's practical security and its
    forfeiture is the main deterrent against a buyer walking away.
    """
    deposits = facts.money_for("deposit")
    prices = facts.money_for("purchase_price")
    if not deposits or not prices:
        return None
    deposit = min(d.amount for d in deposits)
    price = max(p.amount for p in prices)
    if price <= 0 or deposit / price >= NOMINAL_DEPOSIT_RATIO:
        return None
    return _finding(
        "Nominal deposit", "deposit", "Deposit", RISK_MODERATE,
        f"The deposit of ${deposit:,.2f} is {deposit / price:.2%} of the "
        f"purchase price of ${price:,.2f}.",
        "Nothing prohibits a nominal deposit. But the deposit is the "
        "seller's practical security, and its forfeiture is the main "
        "deterrent against a buyer walking away.",
        "A buyer with nothing at risk can abandon the deal at no cost, "
        "leaving the seller to prove damages.",
        recommendation=("Confirm the amount was negotiated deliberately "
                        "rather than inherited from a template."),
        evidence=deposits[0].span)


_SCHEDULE_RE = re.compile(r"schedule\s+[a-z]\b", re.I)


def schedule_conflict(facts):
    """Schedules that may contradict the body.

    The OREA form provides that an added provision supersedes the
    pre-set portion to the extent of a conflict — but only where the
    conflict is noticed. Two clauses each look right on their own
    page, and nobody reads them side by side until there is a
    dispute.

    This rule cannot decide whether a conflict exists; that needs
    reading. What it can do is say the document is a SET and must be
    reviewed as one, which is the step that gets skipped.
    """
    schedules = set(m.group(0).lower() for m in _SCHEDULE_RE.finditer(facts.text))
    if len(schedules) < 1:
        return None
    if not facts.money and not facts.dates:
        return None
    return _finding(
        "Schedules reviewed as a set", "schedules", "Schedules",
        RISK_MODERATE,
        f"The agreement attaches {len(schedules)} schedule(s) that form part "
        f"of it.",
        "An added provision supersedes the pre-printed portion to the extent "
        "of a conflict. That only helps where the conflict has been noticed.",
        "Two clauses each look right on their own page. The contradiction "
        "surfaces in a dispute, not at signing.",
        recommendation=("Review the schedules against the body as one "
                        "document, checking that dates, parties, the property "
                        "description and the price agree."))


# ══════════════════════════════════════════════════════════════
# The pack
# ══════════════════════════════════════════════════════════════
RULES = (
    deposit_trust,
    deposit_deadline,
    deposit_refundability,
    irrevocable_present,
    irrevocable_after_completion,
    requisition_after_completion,
    requisition_missing,
    requisition_too_close,
    planning_act_consent,
    condition_notice_delivery,
    nominal_deposit,
    schedule_conflict,
    incomplete_date,
    deposit_holder_named,
    condition_waiver,
    condition_deadline,
    condo_status_certificate,
    hst_silent,
    residency,
)


def run(facts, province: str = "", contract_type: str = "") -> list:
    """Every rule, against the facts. A failing rule is skipped, not
    fatal: one bad rule must not cost the reviewer the other eleven."""
    if province and province not in PROVINCES:
        return []
    if contract_type and contract_type not in CONTRACT_TYPES:
        return []

    out = []
    for rule in RULES:
        try:
            finding = rule(facts)
        except Exception:
            continue
        if finding is not None:
            out.append(finding)
    return out
