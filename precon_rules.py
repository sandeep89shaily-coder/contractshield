# ══════════════════════════════════════════════════════════════
# ONTARIO PRE-CONSTRUCTION PURCHASE — RULE PACK
#
# Builder agreements are a different animal from resale, which is
# why the resale pack is deliberately gated away from them. Four
# resale rules would give wrong answers here:
#
#   • Deposits go to Tarion deposit protection or an approved
#     alternative, not a brokerage trust account, so the TRESA
#     trust rule would flag a correctly drafted builder agreement.
#   • Closing dates are tentative by design and move under the
#     addendum's extension mechanics, so requisition-versus-
#     completion arithmetic compares against a moving target.
#   • HST is genuinely payable with a rebate assignment, where the
#     resale rule assumes it usually is not.
#   • Title is conveyed by the builder on registration, so resale
#     requisition conventions do not apply.
#
# So this is its own pack, gated to Ontario pre-construction. The
# governing instruments are the Ontario New Home Warranties Plan
# Act and the Tarion Addendum (freehold and condominium forms), the
# Condominium Act, 1998, and the New Home Construction Licensing
# Act, 2017.
#
# THE CENTRAL RULE OF THIS PACK: the Tarion Addendum takes
# precedence over the agreement wherever they conflict. Most of the
# real damage in these deals comes from a body clause that quietly
# contradicts the addendum and a buyer who does not know the
# addendum wins. So the checks are mostly about contradiction and
# omission rather than about the terms in isolation.
#
# SCOPE: Ontario. Freehold and condominium pre-construction from a
# builder. Assignment agreements are flagged but not analysed as
# such. NOT LEGAL ADVICE — first pass for a licensed reviewer.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import re

import rules_engine

PRECON_TYPES = ["Pre-Construction Purchase Agreement"]
PRECON_PROVINCES = ["Ontario"]


# ══════════════════════════════════════════════════════════════
# 1. THE ADDENDUM ITSELF
# ══════════════════════════════════════════════════════════════
_ADDENDUM_RE = re.compile(
    r"tarion\s+addendum|statement\s+of\s+critical\s+dates|addendum\s+to\s+the\s+"
    r"agreement\s+of\s+purchase\s+and\s+sale|ontario\s+new\s+home\s+warrant")
_TARION_RE = re.compile(r"\btarion\b|new\s+home\s+warrant|hcra|"
                        r"home\s+construction\s+regulatory")


def _precon_addendum_missing(text_lower: str):
    """Every purchase of a new home from a builder requires the
    Tarion Addendum. Without it there is no Statement of Critical
    Dates, no delayed closing compensation entitlement, and no
    early termination conditions list, and the buyer cannot tell
    when the builder is allowed to move the closing."""
    if _ADDENDUM_RE.search(text_lower):
        return None
    return ("No Tarion Addendum or Statement of Critical Dates found. Every "
            "purchase of a new home from a builder in Ontario requires the "
            "Addendum, which sets the critical dates, the delayed closing "
            "compensation entitlement and the builder's early termination "
            "conditions. Without it the buyer has no way to know when the "
            "closing may lawfully be moved. Obtain the Addendum and confirm "
            "the Statement of Critical Dates is completed and signed.")


_PRECEDENCE_RE = re.compile(
    r"addendum[^.]{0,120}?(?:prevail|take[s]?\s+precedence|govern|paramount)|"
    r"(?:prevail|precedence|govern)[^.]{0,80}?addendum")
_AGREEMENT_PREVAILS_RE = re.compile(
    r"(?:this\s+)?agreement[^.]{0,90}?(?:shall\s+)?(?:prevail|take[s]?\s+"
    r"precedence|govern)[^.]{0,90}?addendum|"
    r"in\s+the\s+event\s+of\s+(?:any\s+)?(?:conflict|inconsistency)[^.]{0,140}?"
    r"(?:this\s+)?agreement\s+(?:shall\s+)?(?:prevail|govern)")


def _precon_addendum_precedence_reversed(text_lower: str):
    """The Addendum prevails over the agreement. A clause purporting
    to reverse that is void as against the buyer, and its presence
    usually signals the body contains terms that contradict the
    addendum elsewhere."""
    if not _TARION_RE.search(text_lower):
        return None
    if not _AGREEMENT_PREVAILS_RE.search(text_lower):
        return None
    return ("The agreement appears to state that its own terms prevail over "
            "the Tarion Addendum. The Addendum takes precedence over the "
            "agreement of purchase and sale wherever they conflict, and a "
            "term purporting to reverse that is ineffective. Its presence is "
            "also a signal to read the body of the agreement for other terms "
            "that contradict the Addendum.")


def _precon_no_precedence_clause(text_lower: str):
    """Where the addendum is referred to but nothing states that it
    governs, a buyer reading only the agreement will not know the
    addendum overrides it."""
    if not _ADDENDUM_RE.search(text_lower):
        return None
    if _PRECEDENCE_RE.search(text_lower):
        return None
    if _AGREEMENT_PREVAILS_RE.search(text_lower):
        return None      # already reported by the rule above
    return ("The Addendum is referred to but nothing states that it prevails "
            "over the agreement. Confirm the Addendum is attached and add a "
            "clause recording that it takes precedence over any conflicting "
            "term of this agreement.")


# ══════════════════════════════════════════════════════════════
# 2. CRITICAL DATES AND CLOSING
# ══════════════════════════════════════════════════════════════
_CRITICAL_DATES_RE = re.compile(
    r"statement\s+of\s+critical\s+dates|firm\s+occupancy\s+date|"
    r"outside\s+(?:occupancy|closing)\s+date|first\s+tentative")


def _precon_no_critical_dates(text_lower: str):
    """Tentative, firm and outside dates are what limit how long the
    builder can delay. An agreement referring to closing without them
    leaves the delay open-ended in practice."""
    if not _TARION_RE.search(text_lower):
        return None
    if _CRITICAL_DATES_RE.search(text_lower):
        return None
    return ("No Statement of Critical Dates found. The tentative, firm and "
            "outside dates are what limit how long the builder may delay "
            "occupancy or closing, and they are the basis of any delayed "
            "closing compensation claim. Confirm the Statement is completed "
            "and attached.")


_UNILATERAL_EXTENSION_RE = re.compile(
    r"(?:vendor|builder|seller)[^.]{0,140}?(?:sole\s+discretion|at\s+its\s+"
    r"option|unilateral\w*)[^.]{0,140}?(?:extend|postpone|delay)[^.]{0,80}?"
    r"(?:closing|occupancy|completion)|"
    r"(?:extend|postpone)[^.]{0,100}?(?:closing|occupancy)[^.]{0,120}?"
    r"(?:without\s+(?:notice|compensation)|sole\s+discretion)")


def _precon_unilateral_extension(text_lower: str):
    """The Addendum controls how and how often the builder may move a
    closing date, and what notice and compensation follow. A clause
    giving an unrestricted right to extend contradicts it."""
    if not _UNILATERAL_EXTENSION_RE.search(text_lower):
        return None
    return ("The agreement appears to give the builder an unrestricted right "
            "to extend the closing or occupancy date. The Tarion Addendum "
            "governs how and how often those dates may be moved, the notice "
            "required, and the delayed closing or occupancy compensation "
            "payable. A broader right in the body of the agreement does not "
            "displace the Addendum and should be removed.")


_COMPENSATION_RE = re.compile(
    r"delayed\s+(?:closing|occupancy)\s+compensation|compensation\s+for\s+delay|"
    r"\$150\s+per\s+day|per\s+diem\s+compensation")
_WAIVE_COMPENSATION_RE = re.compile(
    r"(?:waive|no\s+claim|not\s+be\s+entitled|no\s+compensation)[^.]{0,160}?"
    r"(?:delay|delayed\s+closing|delayed\s+occupancy)|"
    r"(?:delay|delayed\s+closing)[^.]{0,140}?(?:waive|no\s+compensation|"
    r"no\s+claim\s+for\s+damages)")


def _precon_compensation_waived(text_lower: str):
    """Delayed closing and delayed occupancy compensation are
    statutory entitlements under the Addendum. A waiver is void."""
    if not _WAIVE_COMPENSATION_RE.search(text_lower):
        return None
    return ("The agreement appears to waive or limit the buyer's right to "
            "delayed closing or delayed occupancy compensation. That "
            "entitlement arises under the Tarion Addendum and cannot be "
            "waived by agreement. Remove the term.")


# ══════════════════════════════════════════════════════════════
# 3. DEPOSITS
# ══════════════════════════════════════════════════════════════
_DEPOSIT_RE = re.compile(r"\bdeposit\b")
_DEPOSIT_PROTECTION_RE = re.compile(
    r"deposit\s+(?:protection|insurance|trust)|tarion[^.]{0,80}?deposit|"
    r"excess\s+condominium\s+deposit|deposit[^.]{0,80}?(?:tarion|warranty|"
    r"insur)|held\s+in\s+trust|trust\s+account")


def _precon_deposit_no_protection(text_lower: str):
    """Deposits on a new home are protected under the Ontario New
    Home Warranties Plan Act up to the statutory limits, and on a
    condominium, amounts above those limits require excess deposit
    insurance or trust treatment under the Condominium Act. An
    agreement silent on where the deposit goes tells the buyer
    nothing about whether their money is protected."""
    if not _DEPOSIT_RE.search(text_lower):
        return None
    if _DEPOSIT_PROTECTION_RE.search(text_lower):
        return None
    return ("Deposits are referred to with no statement of how they are "
            "protected. Deposits on a new home are covered by the Ontario New "
            "Home Warranties Plan Act up to the statutory limits, and on a "
            "condominium purchase amounts above those limits require excess "
            "deposit insurance or trust treatment under the Condominium Act, "
            "1998. State where the deposit is held and how it is protected.")


_DEPOSIT_RELEASE_RE = re.compile(
    r"deposit[^.]{0,160}?(?:released?\s+to|paid\s+to|applied\s+by)[^.]{0,80}?"
    r"(?:vendor|builder|seller)[^.]{0,120}?(?:construction|general\s+"
    r"purposes|prior\s+to\s+closing)|"
    r"(?:vendor|builder)[^.]{0,100}?(?:use|apply)[^.]{0,80}?deposit"
    r"[^.]{0,100}?construction")


def _precon_deposit_released_to_builder(text_lower: str):
    """A deposit released to the builder for construction is a
    materially different risk from one held in trust, and it is the
    provision that leaves buyers exposed when a project fails."""
    if not _DEPOSIT_RELEASE_RE.search(text_lower):
        return None
    return ("The agreement appears to permit deposits to be released to the "
            "builder for construction or general use before closing. This is "
            "a materially different risk from a deposit held in trust or "
            "insured: if the project does not complete, recovery depends on "
            "the statutory protection limits rather than on the money still "
            "being there. Confirm the protection in place and the amount "
            "exposed above the statutory limit.")


# ══════════════════════════════════════════════════════════════
# 4. CONDOMINIUM-SPECIFIC
# ══════════════════════════════════════════════════════════════
_CONDO_RE = re.compile(
    r"condominium|condo\s+corporation|common\s+elements|declaration\s+and\s+"
    r"by-?laws|unit\s+and\s+(?:its\s+)?(?:appurtenant|proportionate)")
_COOLING_OFF_RE = re.compile(
    r"ten\s*\(?10\)?\s*day|10-day|cooling[\s-]?off|rescind|rescission|"
    r"section\s+73|s\.\s?73")
_DISCLOSURE_STATEMENT_RE = re.compile(
    r"disclosure\s+statement|budget\s+statement|proposed\s+declaration")


def _precon_condo_no_cooling_off(text_lower: str):
    """Condominium Act s.73: a buyer of a new condominium unit has ten
    days from receipt of the agreement or the disclosure statement,
    whichever is later, to rescind. It is the single most valuable
    right the buyer has and it expires quickly."""
    if not _CONDO_RE.search(text_lower):
        return None
    if _COOLING_OFF_RE.search(text_lower):
        return None
    return ("This appears to be a pre-construction condominium purchase with "
            "no reference to the ten-day rescission period. Under s.73 of the "
            "Condominium Act, 1998 the buyer may rescind within ten days of "
            "receiving the executed agreement or the disclosure statement, "
            "whichever is later. The right expires quickly and the agreement "
            "should record it and the date it runs from.")


def _precon_condo_no_disclosure_statement(text_lower: str):
    """The disclosure statement carries the proposed declaration,
    budget and common expense estimates. The rescission clock runs
    from its delivery, so its absence affects the buyer's rights and
    not only their information."""
    if not _CONDO_RE.search(text_lower):
        return None
    if _DISCLOSURE_STATEMENT_RE.search(text_lower):
        return None
    return ("No disclosure statement provision found on what appears to be a "
            "pre-construction condominium purchase. The disclosure statement "
            "contains the proposed declaration, by-laws and budget, and the "
            "ten-day rescission period runs from its delivery where that is "
            "later than the agreement. Record the delivery obligation and the "
            "date it occurred.")


_OCCUPANCY_FEE_RE = re.compile(
    r"occupancy\s+fee|interim\s+occupancy|phantom\s+(?:rent|mortgage)")


def _precon_condo_no_occupancy_terms(text_lower: str):
    """Interim occupancy can run for months on a condominium and the
    fee is not mortgage payment, it buys no equity. Buyers routinely
    do not understand this and agreements routinely do not spell it
    out."""
    if not _CONDO_RE.search(text_lower):
        return None
    if _OCCUPANCY_FEE_RE.search(text_lower):
        return None
    return ("No interim occupancy provision found on a pre-construction "
            "condominium purchase. Occupancy commonly precedes registration "
            "by months, during which the buyer pays an occupancy fee that "
            "builds no equity. State the basis of the fee and how long "
            "occupancy may run before registration.")


# ══════════════════════════════════════════════════════════════
# 5. HST AND ADJUSTMENTS
# ══════════════════════════════════════════════════════════════
_HST_RE = re.compile(r"\bhst\b|harmonized\s+sales\s+tax")
_HST_REBATE_RE = re.compile(
    r"(?:new\s+housing|hst)\s+rebate|rebate[^.]{0,80}?assign|"
    r"assign[^.]{0,80}?rebate")


def _precon_hst_rebate_not_addressed(text_lower: str):
    """On a new build HST is payable and the price usually assumes the
    buyer qualifies for and assigns the new housing rebate. An
    investor who will not occupy does not qualify, and discovers a
    five-figure adjustment on closing. This is the most common
    unpleasant surprise in pre-construction.

    Note the rebate is itself an HST provision: an agreement that
    deals with the rebate assignment has dealt with HST even if it
    never uses the three letters, so silence is only silence when
    neither appears."""
    if not _HST_RE.search(text_lower) and not _HST_REBATE_RE.search(text_lower):
        return ("The agreement is silent on HST. On a new build HST is "
                "payable, and the purchase price usually assumes the buyer "
                "qualifies for the new housing rebate and assigns it to the "
                "builder. State the treatment expressly.")
    if _HST_REBATE_RE.search(text_lower):
        return None
    return ("HST is referred to but the new housing rebate assignment is not "
            "addressed. Builder prices are commonly quoted on the assumption "
            "that the buyer qualifies for the rebate and assigns it. A buyer "
            "who will not occupy the home as a principal residence does not "
            "qualify, and the rebate amount becomes payable on closing. State "
            "who bears it if the buyer does not qualify.")


_ADJUSTMENT_CAP_RE = re.compile(
    r"cap(?:ped)?[^.]{0,120}?(?:adjustment|levies|development\s+charge)|"
    r"(?:adjustment|development\s+charge|levy|levies)[^.]{0,120}?"
    r"(?:cap(?:ped)?|maximum\s+of|not\s+exceed)")
_LEVIES_RE = re.compile(
    r"development\s+charge|education\s+levy|levies|utility\s+connection|"
    r"tarion\s+enrolment|enrolment\s+fee")


def _precon_uncapped_adjustments(text_lower: str):
    """Development charges, levies, utility connections and enrolment
    fees are charged on closing and are open-ended unless capped.
    Uncapped, they routinely add five figures to a closing the buyer
    budgeted years earlier."""
    if not _LEVIES_RE.search(text_lower):
        return None
    if _ADJUSTMENT_CAP_RE.search(text_lower):
        return None
    return ("Development charges, levies or connection fees are payable on "
            "closing with no cap. These are open-ended and commonly add a "
            "five-figure amount to a closing the buyer budgeted for years "
            "earlier. Negotiate a stated maximum on each adjustment.")


# ══════════════════════════════════════════════════════════════
# 6. ASSIGNMENT
# ══════════════════════════════════════════════════════════════
_ASSIGNMENT_RE = re.compile(r"\bassign(?:ment|ing|ed)?\b")
_ASSIGNMENT_PROHIBITED_RE = re.compile(
    r"(?:shall\s+not|may\s+not|prohibited\s+from)[^.]{0,100}?assign|"
    r"assign[^.]{0,100}?(?:strictly\s+)?prohibited|no\s+assignment")
_ASSIGNMENT_FEE_RE = re.compile(
    r"assignment\s+fee|fee[^.]{0,80}?assignment|"
    r"consent[^.]{0,100}?assign[^.]{0,120}?\$")


def _precon_assignment_terms(text_lower: str):
    """Assignment terms decide whether an investor buyer has an exit
    before closing. A prohibition, or consent at the builder's sole
    discretion with an unstated fee, is the difference between a
    liquid position and a trapped one."""
    if not _ASSIGNMENT_RE.search(text_lower):
        return ("The agreement is silent on assignment. Whether the buyer may "
                "assign before closing, on what consent and at what fee, "
                "determines whether there is any exit before completion. "
                "Address it expressly.")
    if _ASSIGNMENT_PROHIBITED_RE.search(text_lower):
        return ("Assignment appears to be prohibited. The buyer has no exit "
                "before closing other than completing the purchase or "
                "defaulting. Confirm this is understood, and note that any "
                "resale marketing before registration may also be restricted.")
    if not _ASSIGNMENT_FEE_RE.search(text_lower):
        return ("Assignment is contemplated but no fee or consent standard is "
                "stated. Builder assignment fees are commonly substantial and "
                "consent is commonly at the builder's sole discretion. Pin "
                "both down before signing.")
    return None


# ══════════════════════════════════════════════════════════════
# 7. UNILATERAL CHANGES BY THE BUILDER
# ══════════════════════════════════════════════════════════════
_SPEC_CHANGE_RE = re.compile(
    r"(?:vendor|builder)[^.]{0,140}?(?:right|entitled|may)[^.]{0,120}?"
    r"(?:substitute|change|alter|vary)[^.]{0,140}?"
    r"(?:material|specification|finish|plan|design|feature)|"
    r"substitute[^.]{0,120}?(?:equal|similar|comparable)\s+(?:quality|value)")
_SPEC_LIMIT_RE = re.compile(
    r"(?:substitut\w+|change)[^.]{0,160}?(?:equal\s+or\s+better|"
    r"buyer'?s\s+(?:prior\s+)?(?:written\s+)?consent|no\s+material\s+"
    r"(?:reduction|diminution))")


def _precon_unilateral_spec_change(text_lower: str):
    """Builders reserve substitution rights, which is normal. An
    unrestricted one is not: without an equal-or-better floor the
    buyer has no recourse on downgraded finishes."""
    if not _SPEC_CHANGE_RE.search(text_lower):
        return None
    if _SPEC_LIMIT_RE.search(text_lower):
        return None
    return ("The builder reserves a right to substitute or change materials, "
            "finishes or plans with no stated quality floor. Substitution "
            "rights are ordinary in a builder agreement; an unrestricted one "
            "is not. Require that substitutions be of equal or better quality "
            "and value, and that material changes require the buyer's "
            "consent.")




# ══════════════════════════════════════════════════════════════
# 8. THE RISK BUYERS UNDERSTAND LEAST
# ══════════════════════════════════════════════════════════════
_FINANCING_CONDITION_RE = re.compile(
    r"conditional\s+upon[^.]{0,200}?(?:financing|mortgage)|"
    r"(?:financing|mortgage)\s+condition|subject\s+to[^.]{0,120}?"
    r"(?:financing|mortgage\s+approval)", re.I)
_LONG_HORIZON_RE = re.compile(
    r"tentative\s+occupancy|outside\s+occupancy|firm\s+occupancy|"
    r"interim\s+occupancy|anticipated\s+(?:occupancy|completion)|"
    r"20\d{2}", re.I)


def _precon_unconditional_financing(text_lower: str):
    """A builder agreement almost never contains a financing condition.

    The buyer signs today and closes in two or three years, on rates
    and lending rules that do not yet exist, with an approval that
    will have long expired. Nothing about that is unlawful and
    nothing in the agreement warns of it — it is the risk
    pre-construction buyers understand least, and the one that costs
    them the deposit and a claim for the shortfall on resale.
    """
    if _FINANCING_CONDITION_RE.search(text_lower):
        return None
    if not _LONG_HORIZON_RE.search(text_lower):
        return None
    return ("Advisory, not a defect: this agreement is not conditional on "
            "the Purchaser obtaining financing, which is usual for a builder "
            "agreement. Closing is years away, and the approval, rates and "
            "lending rules that apply then are not the ones that apply now. "
            "If financing is unavailable on closing the Purchaser must "
            "complete regardless, or default and face loss of the deposit "
            "plus a claim for any shortfall on resale. Confirm the Purchaser "
            "understands the agreement is unconditional in this respect.")


# ══════════════════════════════════════════════════════════════
# Registration
# ══════════════════════════════════════════════════════════════
ONTARIO_PRECON_RULES = {
    "Tarion Addendum (missing)": {
        "checker": _precon_addendum_missing,
        "severity": "CRITICAL",
        "redline": ("The Tarion Addendum, including a completed Statement of "
                    "Critical Dates, is attached to and forms part of this "
                    "Agreement."),
    },
    "Tarion Addendum precedence reversed": {
        "checker": _precon_addendum_precedence_reversed,
        "severity": "CRITICAL",
        "redline": ("In the event of any conflict or inconsistency between "
                    "this Agreement and the Tarion Addendum, the Addendum "
                    "shall prevail."),
    },
    "Tarion Addendum precedence (not stated)": {
        "checker": _precon_no_precedence_clause,
        "severity": "MEDIUM",
        "redline": ("In the event of any conflict or inconsistency between "
                    "this Agreement and the Tarion Addendum, the Addendum "
                    "shall prevail."),
    },
    "Statement of Critical Dates (missing)": {
        "checker": _precon_no_critical_dates,
        "severity": "HIGH",
    },
    "Unilateral extension of closing": {
        "checker": _precon_unilateral_extension,
        "severity": "CRITICAL",
    },
    "Delayed closing compensation waived": {
        "checker": _precon_compensation_waived,
        "severity": "CRITICAL",
    },
    "Deposit protection not stated": {
        "checker": _precon_deposit_no_protection,
        "severity": "CRITICAL",
        "redline": ("Deposits paid under this Agreement are protected under "
                    "the Ontario New Home Warranties Plan Act to the "
                    "statutory limits, and any amount in excess of those "
                    "limits shall be held in trust or covered by excess "
                    "deposit insurance, particulars of which shall be "
                    "delivered to the Buyer."),
    },
    "Deposit released to builder": {
        "checker": _precon_deposit_released_to_builder,
        "severity": "HIGH",
    },
    "Condominium Act s.73 (10-day rescission)": {
        "checker": _precon_condo_no_cooling_off,
        "severity": "CRITICAL",
        "redline": ("The Buyer may rescind this Agreement within ten (10) "
                    "days of receiving the executed Agreement or the "
                    "disclosure statement, whichever is later, in accordance "
                    "with section 73 of the Condominium Act, 1998, and the "
                    "deposit shall be returned in full without deduction."),
    },
    "Disclosure statement (condominium)": {
        "checker": _precon_condo_no_disclosure_statement,
        "severity": "HIGH",
    },
    "Interim occupancy terms (condominium)": {
        "checker": _precon_condo_no_occupancy_terms,
        "severity": "HIGH",
    },
    "HST new housing rebate": {
        "checker": _precon_hst_rebate_not_addressed,
        "severity": "HIGH",
        "redline": ("The Purchase Price includes the federal and provincial "
                    "new housing rebates, which the Buyer assigns to the "
                    "Vendor on closing. If the Buyer does not qualify for the "
                    "rebates, the Buyer shall pay the rebate amount on "
                    "closing as an adjustment."),
    },
    "Uncapped closing adjustments and levies": {
        "checker": _precon_uncapped_adjustments,
        "severity": "HIGH",
        "redline": ("The aggregate of development charges, education and "
                    "other municipal levies, utility connection charges and "
                    "Tarion enrolment fees charged to the Buyer on closing "
                    "shall not exceed $[AMOUNT]."),
    },
    "Assignment terms": {
        "checker": _precon_assignment_terms,
        "severity": "HIGH",
    },
    "Financing risk (agreement is unconditional)": {
        "checker": _precon_unconditional_financing,
        # MEDIUM deliberately. Almost every builder agreement is
        # unconditional as to financing, so this is a standing
        # characteristic of the class rather than a defect in one
        # document. Flagged as CRITICAL it would put a red banner on
        # every pre-construction review, which is how a reviewer
        # learns to ignore red banners.
        "severity": "MEDIUM",
    },
    "Unilateral change of materials or plans": {
        "checker": _precon_unilateral_spec_change,
        "severity": "HIGH",
        "redline": ("The Vendor may substitute materials and finishes only "
                    "with items of equal or better quality and value, and no "
                    "material change to the plans, square footage or layout "
                    "shall be made without the Buyer's prior written "
                    "consent."),
    },
}


def register():
    """Add the pack to the engine, gated to Ontario pre-construction."""
    for name, rule in ONTARIO_PRECON_RULES.items():
        entry = dict(rule)
        entry["contract_types"] = list(PRECON_TYPES)
        entry["provinces"] = list(PRECON_PROVINCES)
        rules_engine.STATUTORY_REDLINES[name] = entry
    return sorted(ONTARIO_PRECON_RULES)


register()
