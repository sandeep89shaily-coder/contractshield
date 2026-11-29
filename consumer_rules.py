# ══════════════════════════════════════════════════════════════
# ONTARIO CONSUMER PROTECTION — RULE PACK
#
# The Consumer Protection Act, 2002 and O. Reg. 17/05 are among the
# most encodable law in the province: prescribed content, fixed
# cooling-off periods, hard dollar thresholds, and a one-year
# cancellation right when required terms are missing. All
# non-waivable under s.7.
#
# This pack matters commercially for two reasons. Home renovation
# contracts signed at the consumer's home are DIRECT AGREEMENTS,
# which carries a ten-day cooling-off period whether or not the
# contractor knows it. And a consumer agreement missing prescribed
# content can be cancelled within one year, which is a remedy most
# people on both sides of these contracts do not know exists.
#
# The categories the Act treats separately, and this pack follows:
#   • Direct agreement      — negotiated away from the supplier's
#                             place of business, over $50. Renovation
#                             contracts signed at the kitchen table.
#   • Future performance    — delivery or performance after signing,
#                             over $50. Most trades work.
#   • Remote agreement      — not in the parties' presence, over $50.
#   • Internet agreement    — a remote agreement formed online.
#
# SCOPE: Ontario. Consumer transactions only — the Act does not
# apply where the purchaser is acting for business purposes, so the
# pack is gated to consumer contract types.
#
# NOT LEGAL ADVICE. First pass for a licensed reviewer.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import re

import rules_engine

CONSUMER_TYPES = ["Consumer Agreement", "Home Renovation Contract"]
CONSUMER_PROVINCES = ["Ontario"]


# ── Shared detectors ─────────────────────────────────────────
_DIRECT_AGREEMENT_RE = re.compile(
    r"at\s+the\s+(?:consumer|customer|purchaser)'?s?\s+(?:home|residence|"
    r"premises)|door-?to-?door|in-?home\s+(?:visit|consultation|"
    r"presentation)|signed\s+at\s+the\s+(?:home|residence)|direct\s+agreement")
_RENOVATION_RE = re.compile(
    r"renovat\w+|home\s+improvement|remodel\w*|kitchen\s+and\s+bath|"
    r"basement\s+finish\w*|roof\w*\s+replacement|windows?\s+and\s+doors?|"
    r"hvac\s+(?:install|replacement)")
_CONSUMER_RE = re.compile(
    r"\bconsumer\b|homeowner|the\s+purchaser'?s?\s+(?:home|residence)|"
    r"personal,?\s+family\s+or\s+household")


def _is_direct(text_lower: str) -> bool:
    return bool(_DIRECT_AGREEMENT_RE.search(text_lower)
                or (_RENOVATION_RE.search(text_lower)
                    and _CONSUMER_RE.search(text_lower)))


# ══════════════════════════════════════════════════════════════
# 1. COOLING-OFF AND CANCELLATION
# ══════════════════════════════════════════════════════════════
_COOLING_OFF_RE = re.compile(
    r"cool\w*[\s-]?off|cancel[^.]{0,80}?(?:within\s+)?ten\s*\(?10\)?\s*days?|"
    r"10[\s-]?day[^.]{0,60}?cancel|right\s+to\s+cancel|rescind")


def _cpa_direct_no_cooling_off(text_lower: str):
    """A direct agreement may be cancelled within ten days for any
    reason. The right exists whether or not the agreement mentions it,
    and a contractor who does not disclose it is usually also missing
    the prescribed cancellation statement."""
    if not _is_direct(text_lower):
        return None
    if _COOLING_OFF_RE.search(text_lower):
        return None
    return ("This appears to be a direct agreement — negotiated or signed away "
            "from the supplier's place of business — with no cancellation "
            "notice. Under the Consumer Protection Act, 2002 the consumer may "
            "cancel a direct agreement over $50 within ten days for any "
            "reason, and the agreement must set that right out. The right "
            "exists whether or not it is disclosed.")


_CANCELLATION_STATEMENT_RE = re.compile(
    r"you\s+may\s+cancel|notice\s+of\s+cancellation|how\s+to\s+cancel|"
    r"cancellation\s+(?:rights?|statement|notice)")


def _cpa_no_cancellation_procedure(text_lower: str):
    """Disclosing that a right exists is not the same as saying how to
    exercise it. The Act requires a statement of the consumer's
    cancellation rights and the manner of giving notice."""
    if not _is_direct(text_lower):
        return None
    if not _COOLING_OFF_RE.search(text_lower):
        return None            # already reported above
    if _CANCELLATION_STATEMENT_RE.search(text_lower):
        return None
    return ("A cancellation right is referred to but the agreement does not "
            "state how the consumer exercises it. The Act requires a statement "
            "of cancellation rights including how, and to whom, notice of "
            "cancellation is given.")


# ══════════════════════════════════════════════════════════════
# 2. PRESCRIBED CONTENT — the one-year cancellation exposure
# ══════════════════════════════════════════════════════════════
_SUPPLIER_DETAILS_RE = re.compile(
    r"(?:supplier|contractor|company)[^.]{0,200}?(?:address|telephone|phone|"
    r"e-?mail)|business\s+address|\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b")
_DELIVERY_DATE_RE = re.compile(
    r"(?:deliver\w*|complet\w*|perform\w*|commence\w*|start)[^.]{0,140}?"
    r"(?:date|on\s+or\s+(?:about|before)|within\s+\d+\s+(?:days?|weeks?))")
_TOTAL_PRICE_RE = re.compile(
    r"total\s+(?:price|cost|amount)|contract\s+price|\$\s?[\d,]+(?:\.\d{2})?")
_PAYMENT_TERMS_RE = re.compile(
    r"payment\s+(?:terms|schedule)|deposit|instal?ments?|payable")


def _cpa_missing_prescribed_content(text_lower: str):
    """A consumer agreement that omits prescribed content may be
    cancelled within one year. That is a remedy most parties on both
    sides do not know exists, and it sits open for twelve months."""
    if not (_is_direct(text_lower) or _CONSUMER_RE.search(text_lower)):
        return None
    missing = []
    if not _SUPPLIER_DETAILS_RE.search(text_lower):
        missing.append("the supplier's name, business address and contact "
                       "details")
    if not _DELIVERY_DATE_RE.search(text_lower):
        missing.append("the delivery, commencement or completion date")
    if not _TOTAL_PRICE_RE.search(text_lower):
        missing.append("the total amount payable")
    if not _PAYMENT_TERMS_RE.search(text_lower):
        missing.append("the terms of payment")
    if not missing:
        return None
    return ("Prescribed content appears to be missing: "
            + "; ".join(missing) + ". A consumer agreement that omits content "
            "required by the Consumer Protection Act, 2002 and O. Reg. 17/05 "
            "may be cancelled by the consumer within one year of entering it. "
            "The exposure runs for twelve months and applies whether or not "
            "the consumer was harmed.")


# ══════════════════════════════════════════════════════════════
# 3. PRICE ESCALATION AND EXTRAS
# ══════════════════════════════════════════════════════════════
_PRICE_INCREASE_RE = re.compile(
    r"price[^.]{0,180}?(?:may\s+(?:be\s+)?(?:increase|change|vary|adjust)|"
    r"subject\s+to\s+(?:change|increase))|"
    r"(?:additional|extra)\s+(?:charges?|costs?)[^.]{0,140}?"
    r"(?:as\s+(?:incurred|required)|sole\s+discretion|without\s+notice)")
_TEN_PERCENT_RE = re.compile(
    r"10\s*%|ten\s+per\s?cent|written\s+(?:consent|approval)[^.]{0,120}?"
    r"(?:increase|extra|additional)|change\s+order[^.]{0,140}?"
    r"(?:signed|written|approved)")


def _cpa_uncapped_price_escalation(text_lower: str):
    """s.42 CPA: the amount charged cannot exceed the estimate by more
    than ten per cent. A clause allowing open-ended increases
    contradicts that and is unenforceable to the extent of the excess."""
    if not (_is_direct(text_lower) or _RENOVATION_RE.search(text_lower)):
        return None
    if not _PRICE_INCREASE_RE.search(text_lower):
        return None
    if _TEN_PERCENT_RE.search(text_lower):
        return None
    return ("The agreement permits the price to increase with no stated limit. "
            "Under section 42 of the Consumer Protection Act, 2002 a supplier "
            "may not charge more than ten per cent above the estimate. Amounts "
            "beyond that are not payable and the consumer may require the "
            "supplier to provide the goods or services at the estimated price.")


# ══════════════════════════════════════════════════════════════
# 4. NON-WAIVABLE RIGHTS
# ══════════════════════════════════════════════════════════════
_WAIVER_RE = re.compile(
    r"(?:waives?|waiver\s+of|gives?\s+up)[^.]{0,180}?(?:all\s+)?"
    r"(?:rights?|claims?|remedies)|"
    r"no\s+(?:refund|cancellation|return)s?\s+(?:under\s+any\s+"
    r"circumstances|whatsoever|permitted)|all\s+sales\s+final")


def _cpa_rights_waived(text_lower: str):
    """s.7 CPA: substantive and procedural rights under the Act cannot
    be waived, and a term purporting to waive them is void. "All sales
    final" against a consumer is the common form."""
    if not (_is_direct(text_lower) or _CONSUMER_RE.search(text_lower)):
        return None
    if not _WAIVER_RE.search(text_lower):
        return None
    return ("The agreement appears to require the consumer to waive rights or "
            "remedies. Section 7 of the Consumer Protection Act, 2002 makes "
            "the substantive and procedural rights under the Act "
            "non-waivable, and any term purporting to waive them is void.")


_ARBITRATION_RE = re.compile(
    r"arbitrat\w+|binding\s+arbitration|waive[^.]{0,140}?class\s+action|"
    r"class\s+action\s+waiver")


def _cpa_arbitration_or_class_waiver(text_lower: str):
    """s.7(2) and s.8 CPA: a consumer keeps the right to go to court
    and to participate in a class proceeding despite an arbitration
    clause. These clauses are routinely inserted and routinely
    unenforceable against consumers in Ontario."""
    if not (_is_direct(text_lower) or _CONSUMER_RE.search(text_lower)):
        return None
    if not _ARBITRATION_RE.search(text_lower):
        return None
    return ("A mandatory arbitration or class action waiver appears in a "
            "consumer agreement. Under sections 7 and 8 of the Consumer "
            "Protection Act, 2002 a consumer retains the right to commence an "
            "action in court and to participate in a class proceeding, and "
            "these terms are unenforceable against the consumer to that "
            "extent.")


# ══════════════════════════════════════════════════════════════
# 5. DEPOSITS AND LIENS ON RENOVATION WORK
# ══════════════════════════════════════════════════════════════
_LARGE_DEPOSIT_RE = re.compile(
    r"deposit[^.]{0,160}?(\d{2,3})\s*%|"
    r"(\d{2,3})\s*%[^.]{0,80}?(?:deposit|on\s+signing|upon\s+execution)")


def _cpa_large_upfront_deposit(text_lower: str):
    """Not prohibited, but a large deposit before work starts is the
    structure behind most renovation complaints, and it interacts with
    the ten-day cancellation right where refunds must be made within
    fifteen days."""
    if not _RENOVATION_RE.search(text_lower):
        return None
    m = _LARGE_DEPOSIT_RE.search(text_lower)
    if not m:
        return None
    try:
        pct = int(m.group(1) or m.group(2))
    except (TypeError, ValueError):
        return None
    if pct <= 30:
        return None
    return (f"A deposit of {pct}% is payable before work begins. This is not "
            f"prohibited, but a large upfront deposit is the structure behind "
            f"most renovation disputes, and where the consumer cancels a "
            f"direct agreement within the ten-day period the supplier must "
            f"refund within fifteen days. Consider tying payments to defined "
            f"stages of completion.")


_LIEN_HOLDBACK_RE = re.compile(
    r"holdback|construction\s+lien|lien\s+act|10\s*%\s*(?:statutory\s+)?"
    r"holdback")


def _cpa_renovation_no_holdback(text_lower: str):
    """A homeowner who pays in full without holding back the statutory
    holdback can end up paying twice if the contractor does not pay
    subtrades. The Construction Act holdback protects them and
    renovation contracts rarely mention it."""
    if not _RENOVATION_RE.search(text_lower):
        return None
    if _LIEN_HOLDBACK_RE.search(text_lower):
        return None
    return ("No holdback provision found in a renovation contract. Under the "
            "Construction Act the owner must retain a ten per cent holdback "
            "from each payment. A homeowner who pays in full without holding "
            "back can be liable a second time if subtrades are unpaid and "
            "register liens against the home.")


# ══════════════════════════════════════════════════════════════
# Registration
# ══════════════════════════════════════════════════════════════
ONTARIO_CONSUMER_RULES = {
    "CPA s.43 (direct agreement cooling-off)": {
        "checker": _cpa_direct_no_cooling_off,
        "severity": "CRITICAL",
        "redline": ("You may cancel this agreement at any time during the "
                    "period that ends ten (10) days after the day you receive "
                    "a written copy of the agreement. You do not need to give "
                    "the supplier a reason for cancelling. To cancel, give "
                    "notice of cancellation to the supplier at the address "
                    "set out in this agreement, by any method that allows you "
                    "to prove the date you gave notice."),
    },
    "CPA (cancellation procedure not stated)": {
        "checker": _cpa_no_cancellation_procedure,
        "severity": "HIGH",
    },
    "CPA s.93 / O. Reg. 17/05 (prescribed content)": {
        "checker": _cpa_missing_prescribed_content,
        "severity": "CRITICAL",
    },
    "CPA s.42 (price exceeding estimate by more than 10%)": {
        "checker": _cpa_uncapped_price_escalation,
        "severity": "HIGH",
        "redline": ("The supplier shall not charge the consumer an amount "
                    "that exceeds the estimate set out in this agreement by "
                    "more than ten per cent. Any additional work shall be "
                    "authorised by a written change order signed by the "
                    "consumer before the work is performed."),
    },
    "CPA s.7 (non-waivable rights)": {
        "checker": _cpa_rights_waived,
        "severity": "CRITICAL",
    },
    "CPA s.7(2), s.8 (arbitration / class action waiver)": {
        "checker": _cpa_arbitration_or_class_waiver,
        "severity": "HIGH",
    },
    "Renovation deposit structure": {
        "checker": _cpa_large_upfront_deposit,
        "severity": "MEDIUM",
        "redline": ("Payments shall be made in stages against defined "
                    "milestones of completion, with no single payment "
                    "exceeding the value of work completed at that stage."),
    },
    "Construction Act holdback (renovation)": {
        "checker": _cpa_renovation_no_holdback,
        "severity": "HIGH",
        "redline": ("The owner shall retain a holdback of ten per cent (10%) "
                    "of the value of the work from each payment, to be "
                    "released in accordance with the Construction Act."),
    },
}


def register():
    for name, rule in ONTARIO_CONSUMER_RULES.items():
        entry = dict(rule)
        entry["contract_types"] = list(CONSUMER_TYPES)
        entry["provinces"] = list(CONSUMER_PROVINCES)
        rules_engine.STATUTORY_REDLINES[name] = entry
    return sorted(ONTARIO_CONSUMER_RULES)


register()
