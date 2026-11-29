# ══════════════════════════════════════════════════════════════
# RULES ENGINE — ContractShield
# Extracted from app.py (first slice of the modular restructuring)
# so the statutory checks are importable and unit-testable without
# starting the Streamlit UI. app.py imports from this module.
# ══════════════════════════════════════════════════════════════
import re
import logging

_audit = logging.getLogger("contractshield.rules")

MANDATORY_CLAUSES = [
    "indemnity", "limitation_of_liability", "termination", "ip_ownership",
    "assignment", "confidentiality", "payment_terms", "interest_and_late_fees",
    "auto_renewal", "governing_law", "dispute_resolution", "force_majeure",
    "notice", "warranties_and_representations", "data_protection",
]
MANDATORY_CLAUSE_LABELS = {
    "indemnity":                    "Indemnity",
    "limitation_of_liability":      "Limitation of Liability",
    "termination":                  "Termination",
    "ip_ownership":                 "IP Ownership",
    "assignment":                   "Assignment",
    "confidentiality":              "Confidentiality",
    "payment_terms":                "Payment Terms",
    "interest_and_late_fees":       "Interest / Late Fees",
    "auto_renewal":                 "Auto-Renewal",
    "governing_law":                "Governing Law",
    "dispute_resolution":           "Dispute Resolution",
    "force_majeure":                "Force Majeure",
    "notice":                       "Notice Provisions",
    "warranties_and_representations":"Warranties & Representations",
    "data_protection":              "Data Protection / Privacy",
}

# ══════════════════════════════════════════════════════════════
# PROVINCE RULES
# ══════════════════════════════════════════════════════════════
PROVINCE_RULES = {
    "Ontario": "ONTARIO: Bill 27 non-compete ban for employees (except C-suite sale of business). ESA 2000: statutory minimums for notice/severance/overtime cannot be contracted out. Common law reasonable notice per Bardal factors (~1 month per year of service). Construction Act: 10% statutory holdback, 60-day lien period, prompt payment (28-day owner payment, 7-day sub payment). Arthur Wishart Act: franchise disclosure 14-day cooling-off. Consumer Protection Act 2002: unconscionable terms void. Limitation Act 2002: 2-year discovery, 15-year ultimate. Mandatory mediation in Ottawa/Toronto/Windsor.",
    "British Columbia": "BRITISH COLUMBIA: No statutory non-compete ban (courts apply strict reasonableness). PIPA (stricter than PIPEDA for private sector). Franchises Act 2017: disclosure requirements. Builders Lien Act. BPCPA consumer protection. Limitation Act: 2-year basic limitation.",
    "Alberta": "ALBERTA: Employment Standards Code (different notice structure, no statutory severance). No non-compete ban (common law reasonableness). PIPA Alberta. Franchises Act. Builders' Lien Act. Limitations Act: 2-year discoverable, 10-year ultimate.",
    "Quebec": "QUEBEC (CIVIL LAW JURISDICTION): Civil Code of Quebec governs. CCQ 1375: good faith mandatory in all contracts. CCQ 1437: abusive clauses in adhesion contracts are null. CCQ 2089: non-compete clauses strictly scrutinised (must be limited in time, territory, and activity). Labour Standards Act (not ESA). Charter of the French Language (Bill 96): consumer contracts must be in French. CCQ 1474: cannot exclude liability for bodily injury or gross fault. CCQ 1623: courts may reduce excessive penalty clauses. Law 25 (privacy). Prescription: 3 years.",
    "Manitoba": "MANITOBA: Employment Standards Code. Consumer Protection Act. Builders' Liens Act. Limitation of Actions Act: 2-year general limitation.",
    "Saskatchewan": "SASKATCHEWAN: Saskatchewan Employment Act. Consumer Protection and Business Practices Act. Builders' Lien Act. Franchise Disclosure Act. Limitations Act: 2-year general.",
    "Nova Scotia": "NOVA SCOTIA: Labour Standards Code. Consumer Protection Act. Builders' Lien Act. Limitation of Actions Act: 2-year general.",
    "New Brunswick": "NEW BRUNSWICK: Employment Standards Act. Consumer Product Warranty and Liability Act. Mechanics' Lien Act. Limitation of Actions Act.",
    "Federal": "FEDERAL (federally regulated industries — banking, telecommunications, interprovincial transport, airlines): Canada Labour Code (not provincial ESA). PIPEDA for privacy. Bank Act. Canada Business Corporations Act. Competition Act 2024 amendments.",
    "Prince Edward Island": "PRINCE EDWARD ISLAND: Employment Standards Act. Consumer Protection Act. Mechanics' Lien Act. Statute of Limitations: 6-year general limitation for contract claims (no modern 2-year reform). PIPEDA applies (no provincial private-sector privacy statute).",
    "Newfoundland and Labrador": "NEWFOUNDLAND AND LABRADOR: Labour Standards Act. Consumer Protection and Business Practices Act. Mechanics' Lien Act. Limitations Act: 2-year general, 10-year ultimate. PIPEDA applies.",
    "Yukon": "YUKON: Employment Standards Act (Yukon). Consumers Protection Act. Builders Lien Act. Limitation of Actions Act: 6-year contract limitation. PIPEDA applies.",
    "Northwest Territories": "NORTHWEST TERRITORIES: Employment Standards Act (NWT). Consumer Protection Act. Mechanics Lien Act. Limitation of Actions Act: 6-year contract limitation. PIPEDA applies.",
    "Nunavut": "NUNAVUT: Labour Standards Act (Nunavut). Consumer Protection Act. Mechanics Lien Act. Limitation of Actions Act: 6-year contract limitation. PIPEDA applies.",
    "Other / Multi-Province": "Apply general Canadian common law. Flag jurisdiction as a risk factor if the contract does not specify governing law. Note potential conflict-of-laws issues for multi-province transactions.",
}

# ══════════════════════════════════════════════════════════════
# CLAUSE DETECTION ENGINE
# ══════════════════════════════════════════════════════════════
CLAUSE_KEYWORDS = {
    "indemnity": [
        "indemnif", "hold harmless", "defend and indemnify", "save harmless",
        "indemnity obligations", "defend, indemnify",
    ],
    "limitation_of_liability": [
        "limitation of liability", "aggregate liability", "cap on liability",
        "consequential damages", "liability shall not exceed", "in no event shall",
        "liability is limited", "maximum liability", "total liability",
        "liability of either party", "shall not be liable for any",
        # "fees paid hereunder" style caps — liability-specific phrasing
        "fees paid hereunder", "fees paid under this", "amounts paid hereunder",
        # Note: "greater of" removed — too many false positives in other contexts
    ],
    "termination": [
        "terminat", "cancel", "expir", "wind down", "right to terminate",
        "termination for cause", "termination for convenience", "notice of termination",
        "effective date of termination", "survive termination",
    ],
    "ip_ownership": [
        "intellectual property", "copyright", "patent", "trademark", "work product",
        "moral rights", "pre-existing", "background ip", "foreground ip",
        "license grant", "work for hire", "work-for-hire", "assigns all right",
        "hereby assigns", "waive all moral", "moral rights waiver",
        "creator retains", "ownership of deliverable",
    ],
    "assignment": [
        "assign", "transfer", "novation", "successors and assigns",
        "may not assign", "without prior written consent", "change of control",
    ],
    "confidentiality": [
        "confidential", "non-disclosure", "nda", "proprietary information",
        "trade secret", "confidential information", "duty of confidentiality",
        "disclose to third", "obligation of confidence",
    ],
    "payment_terms": [
        "payment", "compensation", "fee", "invoice", "price", "rate", "billing",
        "remuneration", "net 30", "net 60", "net 45", "net-30", "net-60",
        "due and payable", "payment schedule", "payment due",
    ],
    "interest_and_late_fees": [
        "interest", "late fee", "late payment", "overdue", "penalty", "per month",
        "per annum", "per year", "compounded", "interest rate", "% per month",
        "% monthly", "1.5%", "18% per annum",
    ],
    "auto_renewal": [
        "auto-renew", "automatic renewal", "automatically renew", "evergreen",
        "successive term", "automatically extend", "unless notice",
        "shall renew", "deemed renewed", "tacit renewal",
    ],
    "governing_law": [
        "governing law", "governed by", "jurisdiction", "applicable law", "laws of",
        "laws of the province", "ontario law", "courts of ontario",
        "exclusive jurisdiction", "submit to jurisdiction",
    ],
    "dispute_resolution": [
        "dispute resolution", "arbitration", "mediation", "litigation",
        "binding arbitration", "dispute shall be", "settle any dispute",
        "submit to arbitration", "adr institute", "mandatory mediation",
    ],
    "force_majeure": [
        "force majeure", "act of god", "unforeseeable", "pandemic",
        "beyond the control", "beyond reasonable control", "unforeseeable circumstances",
        "natural disaster", "government action", "civil unrest",
    ],
    "notice": [
        "notice", "written notice", "notice shall be", "deemed received",
        "notice period", "delivery of notice", "notice by email",
        "notice to the other party",
    ],
    "warranties_and_representations": [
        "represent", "warrant", "guarantee", "covenant", "as is",
        "disclaimer of warranties", "no warranties", "as-is basis",
        "representations and warranties", "makes no representation",
    ],
    "data_protection": [
        "privacy", "personal information", "pipeda", "data protection",
        "data breach", "personal data", "consent to collect",
        "law 25", "pipa", "phipa", "privacy policy", "data processor",
        "data controller", "privacy commissioner",
    ],
}

# ── Statutory red-line patterns ──────────────────────────────
# These are non-waivable rules under Canadian law.
# Detected in Python BEFORE the AI call — injected as verified facts
# the AI cannot contradict.  Keyed by statute reference.

def _is_numeric(s: str) -> bool:
    """Return True if s can be converted to float. Guards against empty/None matches."""
    try:
        float(s); return True
    except (TypeError, ValueError):
        return False




# ── Item 7: rate-parsing helpers ─────────────────────────────
_WORD_NUM = {
    "one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,
    "nine":9,"ten":10,"eleven":11,"twelve":12,"thirteen":13,"fourteen":14,
    "fifteen":15,"sixteen":16,"seventeen":17,"eighteen":18,"nineteen":19,
    "twenty":20,"thirty":30,"forty":40,"fifty":50,"sixty":60,"seventy":70,
    "eighty":80,"ninety":90,"hundred":100,
}
# Longest-first so "sixty" wins over "six" in alternation
_WORD_NUM_RE = "|".join(sorted(_WORD_NUM, key=len, reverse=True))

def _words_to_number(phrase: str):
    """'sixty' -> 60, 'forty five' / 'forty-five' -> 45, 'one hundred' -> 100."""
    total, valid = 0, False
    for w in re.split(r"[\s-]+", phrase.strip().lower()):
        if w in _WORD_NUM:
            n = _WORD_NUM[w]
            total = total * 100 if n == 100 and total else total + n
            valid = True
        elif w:
            return None
    return total if valid else None

# Annualization: periods per year for each unit keyword
_PERIODS = {"annum":1, "year":1, "annually":1, "p.a.":1, "pa":1,
            "month":12, "monthly":12, "week":52, "weekly":52,
            "day":365, "daily":365}

# Context words that indicate the percentage is an interest/finance rate
_INTEREST_CONTEXT = re.compile(
    r"interest|finance|apr\b|accru|arrears|overdue|late\s+payment|"
    r"default\s+rate|charge|borrow|loan|credit|unpaid|per\s+annum|p\.a\.")

_RATE_RE = re.compile(
    r"(?:(\d+(?:\.\d+)?)|((?:(?:" + _WORD_NUM_RE + r")[\s-]?)+))"
    r"\s*(?:%|percent|per\s+cent)\s*"
    r"(?:per\s+(annum|year|month|week|day)|(annually|monthly|weekly|daily)|"
    r"(p\.a\.))", re.IGNORECASE)

S347_CAP = 35.0  # % APR — Criminal Code s.347.1 as amended by Bill C-46

def _check_criminal_interest(text_lower: str):
    """Return a flag string if any rate mention exceeds the 35% APR cap.

    - Recognizes numeric and spelled-out rates ("forty percent per annum")
    - Annualizes monthly/weekly/daily rates
    - Uses EFFECTIVE annual rate ((1+r)^n - 1) when compounding language
      appears near the rate, matching s.347's effective-rate case law;
      simple annualization otherwise
    - Requires interest/finance context near the match, so "prices
      adjusted 100% annually" stays silent
    """
    worst = None
    for m in _RATE_RE.finditer(text_lower):
        num = float(m.group(1)) if m.group(1) else _words_to_number(m.group(2) or "")
        if num is None:
            continue
        unit = (m.group(3) or m.group(4) or m.group(5) or "annum").lower()
        unit = {"annually":"annum","monthly":"month","weekly":"week",
                "daily":"day","p.a.":"annum","year":"annum"}.get(unit, unit)
        n_per_year = _PERIODS.get(unit, 1)
        ctx = text_lower[max(0, m.start()-80): m.end()+80]
        if not _INTEREST_CONTEXT.search(ctx):
            continue
        simple = num * n_per_year
        if n_per_year > 1 and "compound" in ctx:
            apr = ((1 + num/100.0) ** n_per_year - 1) * 100.0
            basis = "effective (compounded)"
        else:
            apr = simple
            basis = "annualized" if n_per_year > 1 else "stated"
        if apr > S347_CAP and (worst is None or apr > worst[0]):
            worst = (apr, num, unit, basis)
    if not worst:
        return None
    apr, num, unit, basis = worst
    return (
        f"Interest rate of {num:g}% per {unit} — {basis} annual rate "
        f"~{apr:.1f}% APR — may exceed the 35% APR commercial lending cap "
        "under Criminal Code s.347.1 (as amended by Bill C-46, effective "
        "Jan 1 2025). Rates above 35% APR are potentially criminal for "
        "commercial lending; the original 60% criminal threshold under "
        "s.347 (an effective annual rate, including compounding) also "
        "remains in force. Urgently review this clause.")

_EXEC_RE = re.compile(
    r"chief\s+(?:executive|administrative|corporate|financial|information|"
    r"legal|marketing|operating|technology)\s+officer|\bceo\b|\bcoo\b|"
    r"\bcfo\b|\bcto\b|president\b")

def _check_bill27(text_lower: str):
    """Non-compete detection with paraphrase patterns and the s.67.2(4)
    executive carve-out nuance."""
    pats = [
        r"non.compet", r"noncompete", r"not\s+(?:to\s+)?compete",
        r"competing\s+business",
        r"(?:business(?:es)?|activities|enterprise)\s+(?:that\s+(?:is|are)\s+)?"
        r"(?:the\s+same\s+(?:as\s+)?or\s+)?similar\s+to",
        r"similar\s+(?:business|activities|enterprise)",
        r"engage\s+in\s+any\s+(?:competitive|similar|comparable)",
        r"restraint\s+of\s+trade",
    ]
    if not any(re.search(p, text_lower) for p in pats):
        return None
    base = ("Non-compete (or equivalent restraint) detected in employment "
            "context. Void for employees under the Working for Workers Act, "
            "2021 (Ontario), ESA s.67.2. Review immediately.")
    if _EXEC_RE.search(text_lower):
        base += (" NOTE: the statutory ban does not apply to executives "
                 "(chief executive tier, ESA s.67.2(4)) or genuine sale-of-"
                 "business scenarios — verify whether this individual falls "
                 "within the executive exception before concluding the "
                 "clause is void.")
    return base

_DAYS_RE = re.compile(
    r"(?:net[\s-]+|(?:payment|payable|paid)[^.]{0,40}?within\s+)"
    r"(?:(\d+)|((?:(?:" + _WORD_NUM_RE + r")[\s-]?)+))\s*(?:days?)?",
    re.IGNORECASE)

def _check_prompt_payment(text_lower: str):
    """Construction Act 28-day prompt payment — numeric and spelled-out."""
    for m in _DAYS_RE.finditer(text_lower):
        n = int(m.group(1)) if m.group(1) else _words_to_number(m.group(2) or "")
        if n is not None and n > 28:
            return ("Payment terms of {}+ days may exceed the Construction "
                    "Act (Ontario) 28-day prompt payment requirement for "
                    "proper invoices (7 days downstream to subcontractors)."
                    .format(n))
    return None


STATUTORY_REDLINES = {
    "Criminal Code s.347 / Bill C-46 (interest cap)": {
        "checker": _check_criminal_interest,
        "severity": "CRITICAL",
    },
    "Ontario ESA s.5 (non-waivable minimums)": {
        "patterns": [r'employment\s+standards|esa\s+minimum|minimum\s+notice'],
        "check": lambda matches: len(matches) == 0,  # absence is the issue
        "flag": "Employment contract does not reference ESA minimums — ensure statutory floors are preserved.",
        "severity": "HIGH",
        "contract_types": ["Employment Contract", "Employment Agreement"],
        "provinces": ["Ontario"],
    },
    "Ontario Bill 27 (non-compete ban)": {
        "checker": _check_bill27,
        "severity": "CRITICAL",
        "contract_types": ["Employment Contract", "Employment Agreement"],
        "provinces": ["Ontario"],
    },
    "Construction Act prompt payment (Ontario)": {
        "checker": _check_prompt_payment,
        "severity": "HIGH",
        "contract_types": ["Construction Contract"],
        "provinces": ["Ontario"],
    },
}




# ══════════════════════════════════════════════════════════════
# ONTARIO RTA RULE PACK — deterministic residential tenancy checks
# Residential Tenancies Act, 2006 (Ontario). Each checker returns
# None (silent) or the flag text. Gated to Ontario + Residential
# Tenancy via the rule registry entries below.
# ══════════════════════════════════════════════════════════════

def _rta_deposit(text_lower: str):
    """s.105 RTA: only a last-month's-rent deposit is lawful; security/
    damage deposits (and key deposits beyond actual cost) are prohibited."""
    if re.search(r"security\s+deposit|damage\s+deposit", text_lower):
        return ("Security/damage deposit detected. Under RTA s.105, the only "
                "permissible deposit is a rent deposit of up to one month's "
                "rent applied to the last rental period; security and damage "
                "deposits are prohibited and collecting one is an offence "
                "(s.134, s.234). Replace with a last month's rent deposit "
                "bearing interest at the prescribed rate (s.106).")
    if re.search(r"deposit[^.]{0,80}(?:returned|refunded)[^.]{0,80}"
                 r"(?:no\s+damage|condition|clean)", text_lower):
        return ("Deposit conditioned on property condition detected. RTA "
                "s.105 requires any rent deposit to be applied to the last "
                "rental period regardless of damage claims, which must be "
                "pursued separately at the LTB.")
    return None

def _rta_late_fees(text_lower: str):
    """s.134 RTA: no fee/charge/penalty for late payment of rent."""
    if re.search(r"late\s+(?:payment\s+)?(?:fee|charge|penalty)|"
                 r"(?:fee|charge|penalty)[^.]{0,40}late\s+(?:payment|rent)|"
                 r"if\s+rent\s+is\s+(?:not\s+received|late|unpaid)[^.]{0,60}"
                 r"(?:fee|charge|penalty)", text_lower):
        return ("Late-payment fee/charge detected. RTA s.134(1) prohibits "
                "any fee for late payment of rent; the clause is void and "
                "charging it is an offence (s.234). The lawful remedy is an "
                "N4 Notice for non-payment through the LTB. Delete the "
                "provision entirely.")
    return None

def _rta_entry(text_lower: str):
    """s.26-27 RTA: 24 hours' WRITTEN notice required for entry (with
    emergency and consent exceptions)."""
    if re.search(r"(?:may\s+)?enter[^.]{0,80}(?:at\s+any\s+time|without\s+"
                 r"(?:prior\s+)?(?:written\s+)?notice)", text_lower):
        return ("Entry-without-notice provision detected. RTA s.27 requires "
                "at least 24 hours' written notice stating the reason and "
                "time of entry (8 a.m.-8 p.m.), except emergencies (s.26) "
                "or tenant consent at the time of entry. Amend to the "
                "statutory notice standard.")
    if re.search(r"(?:attempt|endeavou?r)\s+to\s+(?:provide|give)[^.]{0,40}"
                 r"notice", text_lower) and "enter" in text_lower:
        return ("Best-efforts entry notice ('will attempt to provide "
                "notice') falls short of RTA s.27's mandatory 24-hour "
                "written notice requirement and is void under s.3 RTA.")
    return None

def _rta_lease_break(text_lower: str):
    """s.3 RTA + mitigation duty: penalties requiring remaining-term rent
    on early termination are unenforceable."""
    if re.search(r"(?:pay|liable\s+for|responsible\s+for)[^.]{0,60}"
                 r"(?:remaining|balance\s+of|rest\s+of)[^.]{0,30}"
                 r"(?:rent|term)", text_lower):
        return ("Lease-break penalty requiring payment of remaining-term "
                "rent detected. Void under RTA s.3: the tenant's liability "
                "runs only until re-letting, and the landlord has a duty to "
                "mitigate. Replace with an early-vacation clause tied to "
                "actual loss and LTB process.")
    return None

def _rta_termination_notice(text_lower: str):
    """s.44/47-69 RTA: landlord cannot terminate on bare contractual
    notice; tenant end-of-term notice is 60 days, not 30."""
    m = re.search(r"(?:either\s+party|landlord)[^.]{0,60}terminat[^.]{0,60}"
                  r"(\d+)\s*days?", text_lower)
    if m:
        return ("Contractual termination-on-notice provision detected "
                f"({m.group(1)} days). Under the RTA a landlord may "
                "terminate only on statutory grounds with prescribed "
                "N-forms and, generally, an LTB order (ss.47-69); a tenant "
                "requires 60 days' notice to the end of term (s.44). A "
                "bare notice clause is void under s.3 and risks bad-faith "
                "eviction exposure.")
    return None

def _rta_pets(text_lower: str):
    """s.14 RTA: no-pet provisions are void (condo-rule exception)."""
    if re.search(r"no\s+pets|pets?\s+(?:are\s+)?(?:not\s+permitted|"
                 r"prohibited)|pet[^.]{0,60}without[^.]{0,40}"
                 r"(?:consent|permission)|without[^.]{0,40}"
                 r"(?:consent|permission)[^.]{0,20}pet|"
                 r"pet[^.]{0,90}(?:penalty|charge|fee)",
                 text_lower):
        return ("Pet prohibition/penalty detected. RTA s.14 voids lease "
                "provisions prohibiting animals (exception: valid "
                "condominium declarations). A landlord's remedy for pet-"
                "related interference or damage is the N5 process at the "
                "LTB — not blanket bans or penalties. Any fixed pet "
                "penalty is also an unenforceable penalty clause.")
    return None

def _rta_repairs(text_lower: str):
    """s.20/s.33 RTA: landlord maintains; tenant not liable for normal
    wear and tear."""
    if re.search(r"tenant[^.]{0,80}(?:responsible|liable)[^.]{0,80}"
                 r"(?:wear\s+and\s+tear|all\s+repairs)", text_lower) or        re.search(r"wear\s+and\s+tear[^.]{0,60}tenant", text_lower):
        return ("Clause shifting normal wear-and-tear or general repair "
                "responsibility to the tenant detected. RTA s.20 places "
                "maintenance on the landlord and s.33 limits tenant "
                "liability to damage from wilful/negligent conduct; the "
                "clause is void under s.3.")
    return None

def _rta_postdated(text_lower: str):
    """s.108 RTA: cannot require post-dated cheques or automatic payments."""
    if re.search(r"post.?dated\s+cheques?|"
                 r"(?:must|shall|required\s+to)[^.]{0,60}(?:automatic|"
                 r"pre.?authoriz)[^.]{0,20}(?:payment|debit|withdrawal)",
                 text_lower):
        return ("Requirement for post-dated cheques or automatic payments "
                "detected. RTA s.108 prohibits requiring either as a "
                "condition of tenancy; they may only be accepted if the "
                "tenant offers voluntarily. Amend to permissive language.")
    return None

def _rta_standard_lease(text_lower: str):
    """O.Reg 9/18: most Ontario residential tenancies must use the
    Standard Lease; absence check."""
    if re.search(r"standard\s+(?:form\s+of\s+)?lease|o\.?\s*reg\.?\s*9/18|"
                 r"residential\s+tenancy\s+agreement\s*\(standard", text_lower):
        return None
    return ("No reference to the Ontario Standard Lease (O.Reg 9/18) "
            "found. Most residential tenancies entered since April 2018 "
            "must use the prescribed Standard Lease; a non-compliant "
            "lease entitles the tenant to demand it and, on refusal, "
            "withhold one month's rent (s.12.1 RTA). Incorporate the "
            "Standard Lease and attach bespoke terms as an addendum "
            "(conflicting additional terms are void).")

ONTARIO_RTA_RULES = {
    "RTA s.105 (deposits)":            {"checker": _rta_deposit,            "severity": "CRITICAL"},
    "RTA s.134 (late fees)":           {"checker": _rta_late_fees,          "severity": "CRITICAL"},
    "RTA s.26-27 (entry)":             {"checker": _rta_entry,              "severity": "CRITICAL"},
    "RTA s.3 (lease-break penalty)":   {"checker": _rta_lease_break,        "severity": "CRITICAL"},
    "RTA ss.44,47-69 (termination)":   {"checker": _rta_termination_notice, "severity": "CRITICAL"},
    "RTA s.14 (pets)":                 {"checker": _rta_pets,               "severity": "HIGH"},
    "RTA s.20/s.33 (repairs)":         {"checker": _rta_repairs,            "severity": "HIGH"},
    "RTA s.108 (post-dated cheques)":  {"checker": _rta_postdated,          "severity": "MEDIUM"},
    "O.Reg 9/18 (Standard Lease)":     {"checker": _rta_standard_lease,     "severity": "HIGH"},
}
for _name, _rule in ONTARIO_RTA_RULES.items():
    _rule["contract_types"] = ["Residential Tenancy Agreement"]
    _rule["provinces"]      = ["Ontario"]

STATUTORY_REDLINES.update(ONTARIO_RTA_RULES)


# Short keywords that risk false positives when used as substrings.
# These are checked with word boundaries instead of simple 'in' test.
_BOUNDARY_KEYWORDS = frozenset({"fee", "rate", "price", "pay", "assign"})



# ══════════════════════════════════════════════════════════════
# CONTRACT-TYPE PROFILES — Contract Type → checklist + rule pack
# The commercial 15-clause checklist stays the default; specialized
# contract types get their own mandatory checklist so the heatmap
# and AI instructions stop demanding IP-ownership clauses in a
# residential lease.
# ══════════════════════════════════════════════════════════════
RESIDENTIAL_TENANCY_CLAUSES = [
    "rent_and_deposit", "entry_rights", "maintenance_repair",
    "occupancy_guests", "assignment_subletting", "termination_notice",
    "pets", "rent_increases", "utilities_services", "tenant_insurance",
    "illegal_fees", "standard_lease_compliance", "dispute_ltb",
    "smoking_rules", "condition_inspection",
]

RESIDENTIAL_TENANCY_LABELS = {
    "rent_and_deposit":          "Rent & Deposit (s.105-106 RTA)",
    "entry_rights":              "Landlord Entry (s.26-27 RTA)",
    "maintenance_repair":        "Maintenance & Repair (s.20, s.33 RTA)",
    "occupancy_guests":          "Occupancy & Guests (s.22 RTA)",
    "assignment_subletting":     "Assignment & Subletting (s.95-97 RTA)",
    "termination_notice":        "Termination & Notice (s.44, 47-69 RTA)",
    "pets":                      "Pets (s.14 RTA)",
    "rent_increases":            "Rent Increases (s.116-126 RTA)",
    "utilities_services":        "Utilities & Vital Services (s.21 RTA)",
    "tenant_insurance":          "Tenant Insurance",
    "illegal_fees":              "Fees & Charges (s.134 RTA)",
    "standard_lease_compliance": "Ontario Standard Lease (O.Reg 9/18)",
    "dispute_ltb":               "Disputes & LTB Jurisdiction",
    "smoking_rules":             "Smoking Rules",
    "condition_inspection":      "Condition Inspection",
}

RESIDENTIAL_TENANCY_KEYWORDS = {
    "rent_and_deposit": ["rent", "deposit", "last month", "monthly payment"],
    "entry_rights": ["enter", "entry", "access to the", "inspection"],
    "maintenance_repair": ["repair", "maintain", "maintenance", "good state"],
    "occupancy_guests": ["occupant", "guest", "reside", "persons named"],
    "assignment_subletting": ["assign", "sublet", "sublease", "subletting"],
    "termination_notice": ["terminat", "notice to end", "vacate", "end of the term"],
    "pets": ["pet", "animal"],
    "rent_increases": ["rent increase", "increase the rent", "guideline"],
    "utilities_services": ["utilities", "hydro", "heat", "water", "electricity", "gas"],
    "tenant_insurance": ["insurance", "insure", "liability coverage"],
    "illegal_fees": ["fee", "charge", "penalty", "nsf"],
    "standard_lease_compliance": ["standard lease", "o. reg", "o.reg", "prescribed form"],
    "dispute_ltb": ["landlord and tenant board", "ltb", "dispute"],
    "smoking_rules": ["smoking", "smoke", "cannabis", "vaping"],
    "condition_inspection": ["condition", "inspection report", "move-in", "walkthrough"],
}

CONTRACT_TYPE_PROFILES = {
    "Residential Tenancy Agreement": {
        "clauses":  RESIDENTIAL_TENANCY_CLAUSES,
        "labels":   RESIDENTIAL_TENANCY_LABELS,
        "keywords": RESIDENTIAL_TENANCY_KEYWORDS,
    },
    # Commercial default is implicit: MANDATORY_CLAUSES / _LABELS / CLAUSE_KEYWORDS
}

def get_profile(contract_type: str):
    """Return (clauses, labels, keywords) for the contract type.
    Unknown/commercial types get the default 15-clause commercial set."""
    p = CONTRACT_TYPE_PROFILES.get(contract_type)
    if p:
        return p["clauses"], p["labels"], p["keywords"]
    return MANDATORY_CLAUSES, MANDATORY_CLAUSE_LABELS, CLAUSE_KEYWORDS


def detect_clauses_present(text: str, contract_type: str = "") -> dict:
    """Detect which mandatory clauses are present in the contract.

    The checklist is contract-type aware: a residential tenancy is
    checked for deposits/entry/maintenance, not IP ownership. Unknown
    or commercial types use the default 15-clause commercial set.
    Short keywords (fee, rate, price) are matched at word boundaries to
    prevent false positives from substrings like "feesimple" or "pirate".
    Returns a dict of {clause_key: True} for each clause detected.
    """
    _clauses, _labels, keyword_map = get_profile(contract_type)
    text_lower = text.lower()
    found = {}
    for clause_key, keywords in keyword_map.items():
        for kw in keywords:
            if kw in _BOUNDARY_KEYWORDS:
                # Word-boundary match for short ambiguous keywords
                if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
                    found[clause_key] = True
                    break
            elif kw in text_lower:
                found[clause_key] = True
                break
    return found


def check_statutory_redlines(text: str, contract_type: str = "",
                             province: str = "") -> list:
    """Run Python-layer statutory red-line checks against the contract text.

    These check for non-waivable Canadian law violations that the AI should
    always flag but might miss. Results are injected into the user prompt as
    verified ground truth the AI cannot contradict.

    Returns a list of dicts: [{statute, flag, severity}, ...]
    """
    flags = []
    text_lower = text.lower()
    for statute, rule in STATUTORY_REDLINES.items():
        # Skip contract-type-specific rules if they don't apply
        if "contract_types" in rule and contract_type not in rule["contract_types"]:
            continue
        # Province-gated rules run only for their jurisdiction (empty
        # province means unspecified — skip jurisdiction-specific rules)
        if "provinces" in rule and province not in rule["provinces"]:
            continue
        try:
            if "checker" in rule:
                # Smart checker: returns None (silent) or the flag text
                result = rule["checker"](text_lower)
                triggered, flag_text = bool(result), (result or "")
            else:
                all_matches = []
                for pattern in rule["patterns"]:
                    matches = re.findall(pattern, text_lower)
                    all_matches.extend([(pattern, m) for m in matches])
                triggered, flag_text = rule["check"](all_matches), rule.get("flag", "")
        except Exception as _check_err:
            _audit.warning(f"Statutory check '{statute}' failed: {_check_err}")
            triggered, flag_text = False, ""
        if triggered:
            flags.append({
                "statute":  statute,
                "flag":     flag_text or rule.get("flag", ""),
                "severity": rule["severity"],
            })
    return flags

