# ══════════════════════════════════════════════════════════════
# ONTARIO EMPLOYMENT — RULE PACK
#
# The engine shipped with two employment rules: the Bill 27
# non-compete ban and a check that the ESA is mentioned at all.
# Employment is the highest-volume review category in the country
# and Ontario employment law is unusually bright-line, so two rules
# was leaving the strongest deterministic ground uncovered.
#
# The organising principle is s.5(1) of the Employment Standards
# Act, 2000: no employer or employee may contract out of an
# employment standard. A term that gives less than the statutory
# floor is void, and — critically — under Waksdale the courts read
# the termination provisions as a whole, so ONE invalid termination
# clause voids ALL of them and the employee gets common law
# reasonable notice. That single doctrine is why termination
# drafting is the most consequential thing in an Ontario employment
# agreement, and it is exactly the kind of all-or-nothing rule a
# deterministic engine should carry.
#
# SCOPE: Ontario, provincially regulated employment. Federally
# regulated employers (banks, telecom, interprovincial transport,
# airlines) are under the Canada Labour Code and most of these
# rules do not apply — the pack is gated to Ontario and says so.
#
# NOT LEGAL ADVICE. First pass for a licensed reviewer.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import re

import rules_engine

EMPLOYMENT_TYPES = ["Employment Contract", "Employment Agreement",
                    "Executive Employment Agreement"]
EMPLOYMENT_PROVINCES = ["Ontario"]


# Legal drafting spells numbers and then repeats them in brackets:
# "six (6) months", "two (2) weeks". Read literally the digits are
# inside parentheses that the surrounding pattern does not expect,
# so every numeric rule silently failed to match on exactly the
# style these agreements are written in. Normalising first is far
# safer than complicating every pattern.
_WORD_PAREN_RE = re.compile(r"\b[a-z]+[\s-]*\((\d{1,3})\)")
_WORD_NUMBERS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
    "eleven": "11", "twelve": "12", "fifteen": "15", "eighteen": "18",
    "twenty": "20", "twenty-four": "24", "thirty": "30", "forty": "40",
    "fifty": "50", "sixty": "60", "ninety": "90",
}
_WORD_NUM_RE = re.compile(
    r"\b(" + "|".join(sorted(_WORD_NUMBERS, key=len, reverse=True)) + r")\b")


def _norm(text_lower: str) -> str:
    """Normalise legal number style before any numeric rule reads it."""
    t = _WORD_PAREN_RE.sub(lambda m: m.group(1), text_lower)
    return _WORD_NUM_RE.sub(lambda m: _WORD_NUMBERS[m.group(1)], t)


# ══════════════════════════════════════════════════════════════
# 1. TERMINATION — the Waksdale problem
# ══════════════════════════════════════════════════════════════
_TERMINATION_RE = re.compile(
    r"terminat\w+|end\s+the\s+employment|dismiss\w*|severance")

# Just cause at common law is a higher bar than the ESA's "wilful
# misconduct" standard. A clause denying all entitlements for
# "cause" is the single most common reason Ontario termination
# provisions fail: it purports to remove the statutory minimum in
# circumstances where the ESA still requires it.
_JUST_CAUSE_RE = re.compile(
    r"(?:for\s+cause|just\s+cause|with\s+cause)[^.]{0,200}?"
    r"(?:without\s+(?:any\s+)?(?:notice|pay|compensation)|no\s+(?:notice|pay|"
    r"entitlement|compensation)|forfeit)")
_WILFUL_RE = re.compile(
    r"wil?lful\s+misconduct|disobedience|wil?lful\s+neglect")


def _emp_just_cause_below_esa(text_lower: str):
    """A clause denying notice and pay for "cause" without carving out
    the ESA standard is void, and under Waksdale it voids every
    termination provision in the agreement, not only itself."""
    if not _JUST_CAUSE_RE.search(text_lower):
        return None
    if _WILFUL_RE.search(text_lower):
        return None
    return ("Termination for cause denies all entitlements without preserving "
            "the ESA standard. Common law just cause is a lower bar than the "
            "Act's wilful misconduct standard, so this clause purports to "
            "remove statutory minimums in circumstances where they are still "
            "owed. Under Waksdale v Swegon an invalid termination provision "
            "voids the termination provisions as a whole, and the employee "
            "becomes entitled to common law reasonable notice.")


_NOTICE_WEEKS_RE = re.compile(
    r"(?:terminat\w+|notice)[^.]{0,220}?(\d{1,3})\s*(?:\(\d+\)\s*)?"
    r"(week|month|day)s?\s*(?:'|\u2019)?\s*(?:of\s+)?(?:written\s+)?notice")
_ESA_FLOOR_RE = re.compile(
    r"employment\s+standards\s+act|esa|statutory\s+minim\w+|greater\s+of|"
    r"minimum\s+(?:notice|entitlement|standard)|at\s+least\s+the\s+minimum")


def _emp_fixed_notice_no_esa_floor(text_lower: str):
    text_lower = _norm(text_lower)
    """A fixed notice figure with no "greater of the ESA minimum"
    language fails as soon as service passes the point where the Act
    requires more. Eight weeks is the ESA notice ceiling, so any fixed
    figure below that is a live problem for a long-service employee."""
    m = _NOTICE_WEEKS_RE.search(text_lower)
    if not m:
        return None
    if _ESA_FLOOR_RE.search(text_lower):
        return None
    try:
        amount, unit = int(m.group(1)), m.group(2)
    except (TypeError, ValueError):
        return None
    weeks = amount if unit == "week" else amount * 4 if unit == "month" else amount / 7
    if weeks >= 8:
        return None
    return (f"Termination notice is fixed at {amount} {unit}(s) with no "
            f"reference to the statutory minimum. ESA notice rises with "
            f"service to eight weeks, so this clause gives less than the Act "
            f"requires once the employee passes that length of service. Add "
            f"an express floor of the greater of this amount and the ESA "
            f"entitlement, or the provision fails.")


def _emp_severance_not_addressed(text_lower: str):
    """ESA severance pay is a separate entitlement from notice, owed
    where the employer's payroll is $2.5 million or more or 50 or more
    employees are severed. A termination clause that speaks only to
    notice silently omits it."""
    if not _TERMINATION_RE.search(text_lower):
        return None
    if re.search(r"severance", text_lower):
        return None
    if not re.search(r"notice|pay\s+in\s+lieu", text_lower):
        return None
    return ("The termination provision addresses notice but not severance pay. "
            "Under the ESA severance is a separate entitlement, owed where the "
            "employer's payroll is $2.5 million or more or fifty or more "
            "employees are severed in a six-month period, and it can reach 26 "
            "weeks. A clause silent on severance risks failing to satisfy the "
            "Act.")


_BENEFITS_CONTINUATION_RE = re.compile(
    r"benefit[^.]{0,180}?(?:cease|end|terminate|discontinu)[^.]{0,120}?"
    r"(?:last\s+day|date\s+of\s+termination|immediately)")


def _emp_benefits_cut_at_termination(text_lower: str):
    """s.61 ESA requires benefit contributions to continue through the
    statutory notice period. Ending them on the last day worked is a
    contravention and, on the Waksdale reasoning, taints the
    termination provisions."""
    if not _BENEFITS_CONTINUATION_RE.search(text_lower):
        return None
    return ("Benefits appear to end on the date of termination. Section 61 of "
            "the ESA requires the employer to continue benefit plan "
            "contributions throughout the statutory notice period. Ending "
            "them on the last day worked contravenes the Act and puts the "
            "whole termination provision at risk.")


# ══════════════════════════════════════════════════════════════
# 2. LAYOFF
# ══════════════════════════════════════════════════════════════
_LAYOFF_RE = re.compile(r"temporary\s+layoff|lay\s?off|laid\s+off")
_LAYOFF_CONSENT_RE = re.compile(
    r"(?:employee\s+)?(?:agrees|consents|acknowledges)[^.]{0,160}?lay\s?off|"
    r"lay\s?off[^.]{0,160}?(?:shall\s+not\s+constitute|not\s+a\s+"
    r"constructive\s+dismissal)")


def _emp_layoff_without_authority(text_lower: str):
    """A temporary layoff with no contractual right to impose one is a
    constructive dismissal at common law, however the ESA treats it.
    Agreements routinely assume the ESA permits what the contract has
    not authorised."""
    if not _LAYOFF_RE.search(text_lower):
        return None
    if _LAYOFF_CONSENT_RE.search(text_lower):
        return None
    return ("Temporary layoff is referred to without an express contractual "
            "right to impose one. The ESA permits a layoff of defined length "
            "but does not by itself give the employer the right: absent a "
            "clear contractual term, imposing a layoff is a constructive "
            "dismissal at common law. State the right expressly or remove the "
            "reference.")


# ══════════════════════════════════════════════════════════════
# 3. WAGES, VACATION AND HOURS
# ══════════════════════════════════════════════════════════════
_VACATION_RE = re.compile(
    r"vacation[^.]{0,200}?(\d{1,2})\s*(%|per\s?cent|percent|weeks?)"
    r"|(\d{1,2})\s*(%|per\s?cent|percent|weeks?)[^.]{0,60}?vacation")
_VACATION_PAY_RE = re.compile(r"vacation\s+pay|(\d{1,2})\s*%\s*(?:of\s+)?"
                              r"(?:gross\s+)?(?:wages|earnings)")


def _emp_vacation_below_minimum(text_lower: str):
    text_lower = _norm(text_lower)
    """ESA: two weeks' vacation and 4% vacation pay under five years,
    three weeks and 6% at five years or more. A figure below either is
    void."""
    m = _VACATION_RE.search(text_lower)
    if not m:
        return None
    raw = m.group(1) or m.group(3)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return None
    fragment = m.group(0)
    if "%" in fragment or "per cent" in fragment or "percent" in fragment:
        if value >= 4:
            return None
        return (f"Vacation pay is stated at {value}%. The ESA minimum is 4% of "
                f"gross wages, rising to 6% after five years of service. A "
                f"lower rate is void and the statutory rate applies.")
    if "week" in fragment:
        if value >= 2:
            return None
        return (f"Vacation entitlement is stated at {value} week(s). The ESA "
                f"minimum is two weeks, rising to three weeks after five "
                f"years of service.")
    return None


_OVERTIME_WAIVER_RE = re.compile(
    r"(?:no|not\s+entitled\s+to|waives?|excluded\s+from)[^.]{0,140}?overtime|"
    r"overtime[^.]{0,140}?(?:not\s+payable|no\s+additional|included\s+in\s+"
    r"(?:the\s+)?salary)")
_OVERTIME_EXEMPT_RE = re.compile(
    r"managerial|supervisory\s+capacity|exempt\s+under\s+the\s+esa|"
    r"o\.\s?reg\.?\s?285|exempt\s+profession")


def _emp_overtime_waived(text_lower: str):
    """Overtime cannot be waived by agreement. Salaried does not mean
    exempt: exemption depends on the duties actually performed, not on
    how the employee is paid."""
    if not _OVERTIME_WAIVER_RE.search(text_lower):
        return None
    if _OVERTIME_EXEMPT_RE.search(text_lower):
        return None
    return ("The agreement appears to exclude overtime pay. Overtime is a "
            "non-waivable employment standard: being paid a salary does not "
            "make an employee exempt, and exemption turns on the duties "
            "actually performed under O. Reg. 285/01. If an exemption is "
            "relied on, name it.")


_HOURS_AVERAGING_RE = re.compile(
    r"average[d]?\s+over[^.]{0,80}?weeks?|averaging\s+agreement|"
    r"hours[^.]{0,120}?averaged")
_APPROVAL_RE = re.compile(r"director\s+of\s+employment\s+standards|"
                          r"ministry\s+approval|approved\s+averaging")


def _emp_hours_averaging_without_agreement(text_lower: str):
    """Overtime averaging requires a written agreement in the
    prescribed form and, in some cases, approval. Averaging imposed by
    a contract term alone does not meet the requirement."""
    if not _HOURS_AVERAGING_RE.search(text_lower):
        return None
    if _APPROVAL_RE.search(text_lower):
        return None
    return ("Hours averaging for overtime purposes is referred to without the "
            "required agreement. Averaging depends on a written averaging "
            "agreement in the prescribed form; a term in the employment "
            "contract alone does not satisfy the requirement and the "
            "averaging is ineffective.")


# ══════════════════════════════════════════════════════════════
# 4. RESTRICTIVE COVENANTS BEYOND THE NON-COMPETE BAN
# ══════════════════════════════════════════════════════════════
_NON_SOLICIT_RE = re.compile(
    r"non-?solicit\w*|shall\s+not\s+solicit|will\s+not\s+solicit")
_SOLICIT_SCOPE_RE = re.compile(
    r"solicit[^.]{0,220}?(?:any\s+(?:person|client|customer)|all\s+"
    r"(?:clients|customers)|whether\s+or\s+not)")
_SOLICIT_LIMIT_RE = re.compile(
    r"solicit[^.]{0,260}?(?:with\s+whom\s+the\s+employee\s+(?:dealt|had)|"
    r"during\s+the\s+(?:last|final|preceding)\s+\w+\s+months?)")


def _emp_non_solicit_overbroad(text_lower: str):
    """Non-solicitation survives Bill 27, but only if reasonable. One
    covering clients the employee never dealt with, or with no time
    limit, tends to fail as a restraint of trade."""
    if not _NON_SOLICIT_RE.search(text_lower):
        return None
    if _SOLICIT_LIMIT_RE.search(text_lower):
        return None
    if not _SOLICIT_SCOPE_RE.search(text_lower):
        return None
    return ("The non-solicitation covenant appears unlimited as to which "
            "clients it covers. Non-solicitation remains lawful after Bill 27, "
            "but a covenant reaching clients the employee never dealt with, or "
            "with no temporal limit, is vulnerable as an unreasonable "
            "restraint of trade. Limit it to clients the employee dealt with "
            "in a defined period before departure.")


# ══════════════════════════════════════════════════════════════
# 5. REQUIRED POLICIES AND STATEMENTS
# ══════════════════════════════════════════════════════════════
_ELECTRONIC_MONITORING_RE = re.compile(
    r"electronic\s+monitoring|monitor\w*[^.]{0,120}?(?:computer|email|"
    r"electronic|device|gps)")
_MONITORING_POLICY_RE = re.compile(
    r"electronic\s+monitoring\s+policy|written\s+policy[^.]{0,100}?monitor")


def _emp_monitoring_without_policy(text_lower: str):
    """Employers with 25 or more employees must have a written
    electronic monitoring policy and give a copy to employees. An
    agreement asserting a monitoring right without one leaves the
    obligation unmet."""
    if not _ELECTRONIC_MONITORING_RE.search(text_lower):
        return None
    if _MONITORING_POLICY_RE.search(text_lower):
        return None
    return ("The agreement asserts a right to monitor employees electronically "
            "with no reference to a written electronic monitoring policy. "
            "Employers with 25 or more employees must have such a policy and "
            "provide a copy to each employee. Reference the policy and the "
            "date it was provided.")


_PROBATION_RE = re.compile(
    r"probation\w*[^.]{0,200}?(\d{1,2})\s*(month|week)s?"
    r"|(\d{1,2})\s*(month|week)s?[^.]{0,60}?probation")
_PROBATION_NO_NOTICE_RE = re.compile(
    r"probation\w*[^.]{0,240}?(?:without\s+notice|no\s+notice|"
    r"no\s+(?:pay|compensation)|at\s+any\s+time\s+without)")


def _emp_probation_exceeds_esa(text_lower: str):
    text_lower = _norm(text_lower)
    """ESA notice begins at three months of service. A probationary
    period longer than three months that denies notice throughout
    contracts out of the Act for the period after month three."""
    if not _PROBATION_NO_NOTICE_RE.search(text_lower):
        return None
    m = _PROBATION_RE.search(text_lower)
    if not m:
        return ("A probationary period allows termination without notice, but "
                "its length is not stated. ESA notice begins at three months "
                "of service, so any probationary period extending beyond "
                "three months must still provide statutory notice.")
    try:
        amount = int(m.group(1) or m.group(3))
        unit = m.group(2) or m.group(4)
    except (TypeError, ValueError):
        return None
    months = amount if unit == "month" else amount / 4.0
    if months <= 3:
        return None
    return (f"Probationary period of {amount} {unit}(s) permits termination "
            f"without notice. ESA notice entitlement begins at three months "
            f"of service, so denying notice beyond month three contracts out "
            f"of the Act and, under Waksdale, endangers the whole termination "
            f"provision.")


# ══════════════════════════════════════════════════════════════
# Registration
# ══════════════════════════════════════════════════════════════
ONTARIO_EMPLOYMENT_RULES = {
    "ESA s.5 / Waksdale (just cause below statutory standard)": {
        "checker": _emp_just_cause_below_esa,
        "severity": "CRITICAL",
        "redline": ("The Employer may terminate the Employee's employment "
                    "without notice or pay in lieu only where the Employee has "
                    "been guilty of wilful misconduct, disobedience or wilful "
                    "neglect of duty that is not trivial and has not been "
                    "condoned, as those terms are applied under the "
                    "Employment Standards Act, 2000. In all other cases the "
                    "Employee shall receive the entitlements set out below, "
                    "which shall in no case be less than the Employee's "
                    "entitlements under the Act."),
    },
    "ESA s.57-58 (notice below statutory minimum)": {
        "checker": _emp_fixed_notice_no_esa_floor,
        "severity": "CRITICAL",
        "redline": ("On termination without cause the Employee shall receive "
                    "the greater of (a) the notice, pay in lieu, benefit "
                    "continuation and severance pay required by the "
                    "Employment Standards Act, 2000, and (b) [CONTRACTUAL "
                    "AMOUNT]."),
    },
    "ESA s.64-65 (severance pay not addressed)": {
        "checker": _emp_severance_not_addressed,
        "severity": "HIGH",
        "redline": ("Where the Employee is entitled to severance pay under "
                    "sections 64 and 65 of the Employment Standards Act, "
                    "2000, such severance pay shall be paid in addition to "
                    "any notice or pay in lieu of notice."),
    },
    "ESA s.61 (benefits during notice period)": {
        "checker": _emp_benefits_cut_at_termination,
        "severity": "CRITICAL",
        "redline": ("The Employer shall continue to make its contributions to "
                    "all benefit plans in which the Employee participates "
                    "throughout the notice period required by the Employment "
                    "Standards Act, 2000."),
    },
    "Temporary layoff without contractual right": {
        "checker": _emp_layoff_without_authority,
        "severity": "HIGH",
        "redline": ("The Employee agrees that the Employer may place the "
                    "Employee on temporary layoff in accordance with the "
                    "Employment Standards Act, 2000, and that such a layoff "
                    "shall not constitute a termination or constructive "
                    "dismissal."),
    },
    "ESA s.33-35.2 (vacation below minimum)": {
        "checker": _emp_vacation_below_minimum,
        "severity": "CRITICAL",
        "redline": ("The Employee is entitled to vacation and vacation pay in "
                    "accordance with the Employment Standards Act, 2000, being "
                    "not less than two weeks and 4% of gross wages, rising to "
                    "three weeks and 6% after five years of service."),
    },
    "ESA s.22 (overtime waived)": {
        "checker": _emp_overtime_waived,
        "severity": "CRITICAL",
        "redline": ("The Employee shall be paid overtime in accordance with "
                    "the Employment Standards Act, 2000 for all hours worked "
                    "in excess of 44 in a work week."),
    },
    "ESA s.22(2) (hours averaging without agreement)": {
        "checker": _emp_hours_averaging_without_agreement,
        "severity": "HIGH",
    },
    "Non-solicitation scope": {
        "checker": _emp_non_solicit_overbroad,
        "severity": "HIGH",
        "redline": ("For twelve (12) months following the end of employment "
                    "the Employee shall not solicit any client of the Employer "
                    "with whom the Employee had material dealings in the "
                    "twelve (12) months before that date."),
    },
    "ESA Part XI.1 (electronic monitoring policy)": {
        "checker": _emp_monitoring_without_policy,
        "severity": "MEDIUM",
    },
    "Probationary period beyond ESA notice threshold": {
        "checker": _emp_probation_exceeds_esa,
        "severity": "HIGH",
        "redline": ("The first three (3) months of employment are "
                    "probationary. After three months of service the Employee "
                    "is entitled to notice of termination in accordance with "
                    "the Employment Standards Act, 2000."),
    },
}


def register():
    for name, rule in ONTARIO_EMPLOYMENT_RULES.items():
        entry = dict(rule)
        entry["contract_types"] = list(EMPLOYMENT_TYPES)
        entry["provinces"] = list(EMPLOYMENT_PROVINCES)
        rules_engine.STATUTORY_REDLINES[name] = entry
    return sorted(ONTARIO_EMPLOYMENT_RULES)


register()
