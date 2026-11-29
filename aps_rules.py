# ══════════════════════════════════════════════════════════════
# ONTARIO AGREEMENT OF PURCHASE AND SALE — RULE PACK
#
# Deterministic checks for Ontario residential resale transactions.
# Same contract as the RTA pack: every checker returns None (silent)
# or the flag text, is gated to Ontario and to purchase agreements,
# and produces a finding a lawyer can verify against the provision
# rather than an opinion they have to re-derive.
#
# These are built around what actually kills deals rather than the
# statute's table of contents. Three categories:
#
#   1. TRUST MONEY. Deposits are trust funds under the Trust in
#      Real Estate Services Act, 2002 (TRESA, formerly REBBA) and
#      O. Reg. 536/23. Getting this wrong is a regulatory matter for
#      the brokerage, not just a contractual one.
#
#   2. DATE COHERENCE. An irrevocable date after closing, or a
#      requisition date after the completion date, makes the
#      agreement internally impossible. These are arithmetic, which
#      is exactly what a deterministic engine should catch and
#      exactly what a language model reads past.
#
#   3. CONDITIONS THAT CANNOT BE SATISFIED. A condition with no
#      deadline, or no mechanism to waive or fulfil it, is the
#      single most common source of litigation on these agreements.
#
# SCOPE: Ontario residential resale. Not new construction (Tarion
# addendum rules differ), not commercial. Anything outside that is
# left to the AI layer, which is told so plainly.
#
# NOT LEGAL ADVICE. Every finding is a first pass for a licensed
# reviewer, and the product says so on every surface.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import re
from datetime import date

import rules_engine

# Contract type labels this pack applies to. Both spellings are
# registered because the detector and the UI use different names for
# the same document.
APS_TYPES = ["Purchase Agreement", "Agreement of Purchase and Sale"]
APS_PROVINCES = ["Ontario"]


# Legal drafting spells a number and repeats it in brackets: "five
# (5) business days", "twenty-one (21) days". Read literally the
# digits sit inside parentheses the surrounding patterns do not
# expect, so a condition WITH a deadline was reported as having
# none. Normalising first beats complicating every pattern.
_WORD_PAREN_RE = re.compile(r"\b[a-z]+(?:-[a-z]+)*[\s-]*\((\d{1,3})\)")
_WORD_NUMBERS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
    "fourteen": "14", "fifteen": "15", "twenty": "20",
    "twenty-one": "21", "thirty": "30", "sixty": "60", "ninety": "90",
}
_WORD_NUM_RE = re.compile(
    r"\b(" + "|".join(sorted(_WORD_NUMBERS, key=len, reverse=True)) + r")\b")


def _norm(text_lower: str) -> str:
    t = _WORD_PAREN_RE.sub(lambda m: m.group(1), text_lower)
    return _WORD_NUM_RE.sub(lambda m: _WORD_NUMBERS[m.group(1)], t)


# ══════════════════════════════════════════════════════════════
# Date handling
#
# Date coherence is the highest-value deterministic check in this
# pack, so the parser has to handle the way these agreements are
# actually typed: OREA forms, lawyer redlines and hand-edited Word
# documents all differ.
# ══════════════════════════════════════════════════════════════
_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
    "june": 6, "july": 7, "august": 8, "september": 9, "october": 10,
    "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7,
    "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}

_MONTH_RE = "|".join(sorted(_MONTHS, key=len, reverse=True))

# "March 12, 2026" / "12 March 2026" / "12th day of March, 2026"
_DATE_PATTERNS = (
    re.compile(rf"\b({_MONTH_RE})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b"),
    re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?({_MONTH_RE}),?\s+(\d{{4}})\b"),
)
_ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def _parse_dates(fragment: str) -> list:
    """Every date in a fragment of text, in order of appearance."""
    out = []
    for m in _ISO_RE.finditer(fragment):
        try:
            out.append((m.start(), date(int(m.group(1)), int(m.group(2)),
                                        int(m.group(3)))))
        except ValueError:
            pass
    for i, pattern in enumerate(_DATE_PATTERNS):
        for m in pattern.finditer(fragment):
            try:
                if i == 0:
                    month, day, year = m.group(1), m.group(2), m.group(3)
                else:
                    day, month, year = m.group(1), m.group(2), m.group(3)
                out.append((m.start(),
                            date(int(year), _MONTHS[month.lower()], int(day))))
            except (ValueError, KeyError):
                pass
    return [d for _, d in sorted(out)]


def _date_near(text_lower: str, keywords, window: int = 260):
    """The first date appearing near any of these keywords.

    Windowed rather than global because these agreements are full of
    dates and the only safe way to attribute one is proximity to the
    label that names it.
    """
    for kw in keywords:
        for m in re.finditer(re.escape(kw), text_lower):
            fragment = text_lower[m.start():m.start() + window]
            dates = _parse_dates(fragment)
            if dates:
                return dates[0]
    return None


def _fmt(d: date) -> str:
    return d.strftime("%B %-d, %Y") if hasattr(d, "strftime") else str(d)


def _safe_fmt(d: date) -> str:
    try:
        return _fmt(d)
    except ValueError:                       # Windows strftime lacks %-d
        return d.strftime("%B %d, %Y").replace(" 0", " ")


# ══════════════════════════════════════════════════════════════
# 1. TRUST MONEY
# ══════════════════════════════════════════════════════════════
_DEPOSIT_RE = re.compile(r"\bdeposit\b")
_TRUST_RE = re.compile(r"in\s+trust|trust\s+account|deposit\s+holder|"
                       r"real\s+estate\s+trust")


def _aps_deposit_trust(text_lower: str):
    text_lower = _norm(text_lower)
    """TRESA / O. Reg. 536/23: a deposit received by a brokerage is
    trust money and must be deposited into the brokerage's real
    estate trust account. An agreement that names a deposit but no
    trust holder leaves who holds it, and on what terms, undefined."""
    if not _DEPOSIT_RE.search(text_lower):
        return None
    if _TRUST_RE.search(text_lower):
        return None
    return ("Deposit referred to with no trust-holder provision. Under the "
            "Trust in Real Estate Services Act, 2002 and O. Reg. 536/23, a "
            "deposit received by a brokerage is trust money that must be held "
            "in the brokerage's real estate trust account. Name the deposit "
            "holder and state that the deposit is held in trust pending "
            "completion or other termination of this Agreement.")


# Deliberately not [^.] bounded. The brokerage name in a deposit
# clause almost always contains a period ("King Kay Realty Inc.,
# to be held in trust..."), which cut the match short and made the
# rule fire on correctly drafted agreements. A character window is
# the right bound here; these clauses are short.
# Hours are a deadline too. A deposit due "within 24 hours of
# acceptance" is tighter than any of the day-based forms, and it was
# being reported as having no deadline at all.
_DEPOSIT_TIMING_RE = re.compile(
    r"deposit[\s\S]{0,240}?(?:"
    r"within\s+(\d{1,3})\s+(?:business\s+|banking\s+)?days"
    r"|within\s+(\d{1,3})\s+hours"
    r"|(?:up)?on\s+acceptance|herewith|with\s+this\s+offer|"
    r"on\s+or\s+before|immediately\s+(?:up)?on)")


def _aps_deposit_timing(text_lower: str):
    """Deposit delivery has to be pinned to a deadline. "Upon
    acceptance" and a stated number of days are both fine; silence is
    not, because it is the most common reason a deposit dispute has
    no clear answer."""
    if not _DEPOSIT_RE.search(text_lower):
        return None
    text_lower = _norm(text_lower)
    m = _DEPOSIT_TIMING_RE.search(text_lower)
    if not m:
        return ("Deposit has no delivery deadline. State when the deposit is "
                "due — on acceptance, or within a fixed number of banking "
                "days — so that failure to deliver is a breach with a "
                "identifiable date rather than a matter of argument.")
    if m.group(2):
        return None           # an hours deadline is always tight enough
    if m.group(1):
        days = int(m.group(1))
        if days > 5:
            return (f"Deposit delivery window is {days} days. Longer windows "
                    f"leave the seller unsecured for a material period and "
                    f"are outside the usual practice of delivery within five "
                    f"banking days. Confirm this was negotiated deliberately.")
    return None


_NON_REFUNDABLE_RE = re.compile(
    r"deposit[^.]{0,160}?non-?refundable|non-?refundable[^.]{0,120}?deposit")


def _aps_deposit_non_refundable(text_lower: str):
    """A deposit described as non-refundable while conditions remain
    outstanding is a contradiction: if a condition fails the agreement
    ends and the deposit is returnable. It is also a term a court may
    treat as an unenforceable penalty."""
    if not _NON_REFUNDABLE_RE.search(text_lower):
        return None
    if not re.search(r"conditional\s+upon|condition\s+precedent|subject\s+to",
                     text_lower):
        return None
    return ("Deposit described as non-refundable while the agreement remains "
            "conditional. If a condition is not satisfied the agreement is at "
            "an end and the deposit is ordinarily returnable; a blanket "
            "non-refundable term also risks being treated as an unenforceable "
            "penalty. Make the deposit refundable on failure of any condition.")


# ══════════════════════════════════════════════════════════════
# 2. DATE COHERENCE
# ══════════════════════════════════════════════════════════════
_IRREVOCABLE_KWS = ("irrevocable", "open for acceptance")
_COMPLETION_KWS = ("completion date", "closing date", "date of completion",
                   "shall be completed")
_REQUISITION_KWS = ("requisition date", "requisition")


def _aps_irrevocable_present(text_lower: str):
    text_lower = _norm(text_lower)
    """An offer with no irrevocable date can be withdrawn at any time
    before acceptance, which is rarely what either side intends and is
    almost always a drafting omission rather than a choice."""
    if any(k in text_lower for k in _IRREVOCABLE_KWS):
        return None
    return ("No irrevocable date found. Without one the offer may be revoked "
            "at any time before acceptance. State the date and time until "
            "which the offer is irrevocable.")


def _aps_irrevocable_after_completion(text_lower: str):
    """Arithmetic, not judgement: an offer that stays open past the day
    it is supposed to close cannot be performed as written."""
    irrevocable = _date_near(text_lower, _IRREVOCABLE_KWS)
    completion = _date_near(text_lower, _COMPLETION_KWS)
    if not irrevocable or not completion:
        return None
    if irrevocable >= completion:
        return (f"Irrevocable date ({_safe_fmt(irrevocable)}) falls on or "
                f"after the completion date ({_safe_fmt(completion)}). The "
                f"offer would still be open for acceptance on the day the "
                f"transaction is required to close. One of the two dates is "
                f"wrong.")
    return None


def _aps_requisition_after_completion(text_lower: str):
    """The requisition date is the buyer's deadline to raise title
    objections and must precede closing. A requisition date on or after
    the completion date leaves no time to answer requisitions and is
    one of the most common date errors on these agreements."""
    requisition = _date_near(text_lower, _REQUISITION_KWS)
    completion = _date_near(text_lower, _COMPLETION_KWS)
    if not requisition or not completion:
        return None
    if requisition >= completion:
        return (f"Requisition date ({_safe_fmt(requisition)}) falls on or "
                f"after the completion date ({_safe_fmt(completion)}). Title "
                f"requisitions must be raised in time for the seller to "
                f"answer them before closing. Move the requisition date to a "
                f"date meaningfully before completion.")
    return None


def _aps_requisition_missing(text_lower: str):
    """No requisition date means the buyer's title objection period is
    undefined, and the seller has no fixed point after which title is
    accepted."""
    if any(k in text_lower for k in _REQUISITION_KWS):
        return None
    if "title" not in text_lower:
        return None
    return ("No requisition date found. Without one, the period for the buyer "
            "to examine title and raise objections is undefined and the "
            "seller has no point at which title is deemed accepted.")


# ══════════════════════════════════════════════════════════════
# 3. CONDITIONS
# ══════════════════════════════════════════════════════════════
_CONDITION_RE = re.compile(
    r"conditional\s+upon|condition\s+precedent|subject\s+to\s+the\s+buyer|"
    r"subject\s+to\s+the\s+purchaser")
_WAIVER_RE = re.compile(
    r"\bwaive|waiver|notice\s+of\s+fulfilment|notice\s+of\s+fulfillment|"
    r"true\s+condition|deemed\s+(?:to\s+be\s+)?(?:waived|fulfilled)")


def _aps_condition_no_waiver(text_lower: str):
    text_lower = _norm(text_lower)
    """A condition with no waiver or fulfilment mechanism cannot be
    removed, so the agreement cannot become firm. This is the single
    most litigated defect in residential purchase agreements."""
    if not _CONDITION_RE.search(text_lower):
        return None
    if _WAIVER_RE.search(text_lower):
        return None
    return ("The agreement contains conditions but no waiver or notice of "
            "fulfilment mechanism. Without one there is no way to remove the "
            "condition and make the agreement firm. Add the standard waiver "
            "and notice of fulfilment provision, and state to whom and how "
            "notice is delivered.")


def _aps_condition_no_deadline(text_lower: str):
    text_lower = _norm(text_lower)
    """A condition with no date is a condition that never expires."""
    if not _CONDITION_RE.search(text_lower):
        return None
    for m in _CONDITION_RE.finditer(text_lower):
        fragment = text_lower[m.start():m.start() + 400]
        if _parse_dates(fragment):
            return None
        if re.search(r"within\s+\d{1,3}\s+(?:business\s+|banking\s+)?"
                     r"(?:days|hours)", fragment):
            return None
    return ("A condition appears with no deadline for its satisfaction. State "
            "the date and time by which each condition must be satisfied or "
            "waived, failing which the agreement is at an end.")


# ══════════════════════════════════════════════════════════════
# 4. DISCLOSURES THAT MUST BE ADDRESSED
# ══════════════════════════════════════════════════════════════
_CONDO_RE = re.compile(r"condominium|condo\s+corporation|common\s+elements|"
                       r"unit\s+\d+,\s*level")
_STATUS_CERT_RE = re.compile(r"status\s+certificate|estoppel\s+certificate")


def _aps_condo_no_status_certificate(text_lower: str):
    """On a condominium purchase the status certificate is how the
    buyer learns about reserve fund adequacy, special assessments and
    litigation. An agreement that never mentions it leaves the buyer
    bound with no way to see any of that."""
    if not _CONDO_RE.search(text_lower):
        return None
    if _STATUS_CERT_RE.search(text_lower):
        return None
    return ("This appears to be a condominium purchase with no status "
            "certificate provision. The status certificate discloses reserve "
            "fund adequacy, special assessments, arrears and litigation. Add a "
            "condition on the buyer's review of the status certificate and "
            "attached declaration, by-laws and rules.")


_HST_RE = re.compile(r"\bhst\b|harmonized\s+sales\s+tax|goods\s+and\s+services")


def _aps_hst_silent(text_lower: str):
    """HST is either included in the price or in addition to it, and
    silence means the parties find out at closing which one the other
    assumed. On resale residential it is usually not exigible, but the
    agreement should say so rather than leave it open."""
    if _HST_RE.search(text_lower):
        return None
    return ("The agreement is silent on HST. State whether the purchase price "
            "includes HST or whether HST is in addition to it, and where the "
            "property is exempt resale residential, say so. Silence leaves the "
            "point to be discovered on closing.")


_RESIDENCY_RE = re.compile(
    r"non-?resident|residency|section\s+116|s\.\s?116|income\s+tax\s+act")


def _aps_residency_declaration(text_lower: str):
    """Income Tax Act s.116: a buyer purchasing from a non-resident
    seller can be personally liable for the seller's tax unless a
    clearance certificate is obtained or the price is withheld. The
    protection is a seller declaration of residency, and its absence
    puts the exposure on the buyer."""
    if _RESIDENCY_RE.search(text_lower):
        return None
    return ("No residency representation found. Under s.116 of the Income Tax "
            "Act a purchaser buying from a non-resident may be liable for the "
            "vendor's tax unless a clearance certificate is delivered or funds "
            "are withheld. Add the seller's declaration that it is not a "
            "non-resident of Canada, with a holdback if it cannot be given.")


# ══════════════════════════════════════════════════════════════
# Registration
# ══════════════════════════════════════════════════════════════
ONTARIO_APS_RULES = {
    "TRESA / O. Reg. 536/23 (deposit trust)": {
        "checker": _aps_deposit_trust,
        "severity": "CRITICAL",
        "redline": ("The Buyer shall deliver a deposit of $[AMOUNT] to "
                    "[BROKERAGE], to be held in trust in the Brokerage's real "
                    "estate trust account pending completion or other "
                    "termination of this Agreement and credited toward the "
                    "Purchase Price on completion."),
    },
    "Deposit delivery deadline": {
        "checker": _aps_deposit_timing,
        "severity": "HIGH",
        "redline": ("The deposit shall be delivered upon acceptance of this "
                    "Agreement, or within five (5) banking days of "
                    "acceptance, failing which the Seller may at its option "
                    "terminate this Agreement."),
    },
    "Deposit refundability on failed condition": {
        "checker": _aps_deposit_non_refundable,
        "severity": "HIGH",
        "redline": ("If any condition in this Agreement is not satisfied or "
                    "waived within the time provided, this Agreement shall be "
                    "at an end and the deposit shall be returned to the Buyer "
                    "in full without deduction."),
    },
    "Irrevocable date (missing)": {
        "checker": _aps_irrevocable_present,
        "severity": "HIGH",
        "redline": ("This offer shall be irrevocable by the Buyer until "
                    "11:59 p.m. on [DATE], after which time, if not accepted, "
                    "this offer shall be null and void and the deposit "
                    "returned to the Buyer without interest or deduction."),
    },
    "Irrevocable date after completion": {
        "checker": _aps_irrevocable_after_completion,
        "severity": "CRITICAL",
    },
    "Requisition date after completion": {
        "checker": _aps_requisition_after_completion,
        "severity": "CRITICAL",
    },
    "Requisition date (missing)": {
        "checker": _aps_requisition_missing,
        "severity": "HIGH",
        "redline": ("The Buyer shall be allowed until 6:00 p.m. on [DATE] "
                    "(the Requisition Date) to examine the title to the "
                    "property at the Buyer's own expense."),
    },
    "Condition without waiver mechanism": {
        "checker": _aps_condition_no_waiver,
        "severity": "CRITICAL",
        "redline": ("The Buyer may waive this condition, or give notice of "
                    "its fulfilment, by notice in writing delivered to the "
                    "Seller within the time stated, failing which this "
                    "Agreement shall be at an end and the deposit returned to "
                    "the Buyer in full without deduction."),
    },
    "Condition without deadline": {
        "checker": _aps_condition_no_deadline,
        "severity": "HIGH",
    },
    "Status certificate (condominium)": {
        "checker": _aps_condo_no_status_certificate,
        "severity": "HIGH",
        "redline": ("This Agreement is conditional upon the Buyer's review of "
                    "the status certificate and attached declaration, by-laws "
                    "and rules of the condominium corporation, at the Seller's "
                    "expense, within [N] days of receipt, and finding them "
                    "satisfactory in the Buyer's sole and absolute "
                    "discretion."),
    },
    "HST treatment (silent)": {
        "checker": _aps_hst_silent,
        "severity": "MEDIUM",
        "redline": ("The Purchase Price includes any applicable Harmonized "
                    "Sales Tax. If the transaction is subject to HST, the "
                    "Seller represents that the Purchase Price is inclusive "
                    "of HST."),
    },
    "Income Tax Act s.116 (residency)": {
        "checker": _aps_residency_declaration,
        "severity": "HIGH",
        "redline": ("The Seller represents and warrants that the Seller is "
                    "not, and on completion will not be, a non-resident of "
                    "Canada within the meaning of the Income Tax Act "
                    "(Canada), and shall deliver a statutory declaration to "
                    "that effect on closing."),
    },
}


def register():
    """Add the pack to the engine, gated to Ontario purchase agreements."""
    for name, rule in ONTARIO_APS_RULES.items():
        entry = dict(rule)
        entry["contract_types"] = list(APS_TYPES)
        entry["provinces"] = list(APS_PROVINCES)
        rules_engine.STATUTORY_REDLINES[name] = entry
    return sorted(ONTARIO_APS_RULES)


register()
