# ══════════════════════════════════════════════════════════════
# CONTRACT INTELLIGENCE CORE — schema
#
# One result shape. Every surface (X-Ray, redline, Word, drafting,
# negotiation, French, reports) reads Finding objects and nothing
# else. Before this module existed, category logic was duplicated
# in four places (heatmap, DOCX renderer, AI schema, checklist) and
# they disagreed the first time a residential lease arrived.
#
# The field the generic contract-AI playbook omits is PROVENANCE.
# A finding produced by the deterministic statutory engine is a
# different kind of claim than one inferred by a model, and that
# distinction is the product's defensible position. It is a first
# class field here, not a presentation detail.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, asdict
from typing import Optional

SCHEMA_VERSION = "1.0"

# ── Enumerations ─────────────────────────────────────────────
RISK_CRITICAL = "CRITICAL"
RISK_HIGH     = "HIGH"
RISK_MODERATE = "MODERATE"
RISK_LOW      = "LOW"
RISK_NONE     = "NONE"

RISK_ORDER = {RISK_CRITICAL: 4, RISK_HIGH: 3, RISK_MODERATE: 2,
              RISK_LOW: 1, RISK_NONE: 0}

# Provenance — how this finding came to exist.
PROV_DETERMINISTIC = "DETERMINISTIC"   # statutory rule engine, reproducible
PROV_INFERRED      = "INFERRED"        # model judgement
PROV_HYBRID        = "HYBRID"          # rule found it, model explained it
PROV_POLICY        = "POLICY"          # deviation from the firm's own position

CONF_HIGH   = "HIGH"
CONF_MEDIUM = "MEDIUM"
CONF_REVIEW = "REQUIRES_REVIEW"

# Negotiation ladder
NEG_MUST     = "MUST_CHANGE"
NEG_STRONG   = "STRONGLY_PREFER"
NEG_ACCEPT   = "CAN_ACCEPT"
NEG_NONE     = "NO_ACTION"

# What kind of problem this is
KIND_STATUTORY = "STATUTORY"     # contravenes non-waivable law
KIND_RISK      = "RISK"          # present but unfavourable
KIND_MISSING   = "MISSING"       # protection absent entirely
KIND_INFO      = "INFO"          # present and acceptable


@dataclass
class Evidence:
    """Where in the document this finding came from.

    `locator` carries the host's own structure — paragraph index,
    table/row/cell — when the document came from Word. That lets the
    pane SELECT the clause instead of searching for the quote, which
    is the difference between "Find in document" usually working and
    always working.
    """
    quote: str = ""
    page: Optional[int] = None
    char_start: Optional[int] = None
    char_end: Optional[int] = None
    section_ref: str = ""
    locator: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)

    @property
    def is_locatable(self) -> bool:
        return bool(self.quote) or self.char_start is not None


@dataclass
class Finding:
    """The single unit of contract intelligence.

    Every downstream surface consumes this and only this.
    """
    clause_key: str = ""
    clause_label: str = ""
    kind: str = KIND_RISK
    risk: str = RISK_MODERATE
    provenance: str = PROV_INFERRED
    confidence: str = CONF_MEDIUM

    # What is wrong and why it matters
    finding: str = ""              # one-line statement of the problem
    rationale: str = ""            # legal reasoning
    business_consequence: str = "" # what it costs the client in practice

    # Where it came from in the document
    evidence: list = field(default_factory=list)   # list[Evidence]

    # What to do about it
    recommended_position: str = ""
    alternative_language: str = ""   # drop-in replacement clause text
    fallback_position: str = ""      # what we can live with if they refuse

    # Authority (deterministic findings must carry this)
    authority: str = ""              # e.g. "RTA s.105"
    authority_url: str = ""

    # Firm policy
    policy_deviation: str = ""

    # Negotiation ladder — derived unless explicitly set
    negotiation_priority: str = ""

    # Bilingual
    language: str = "en"
    translations: dict = field(default_factory=dict)   # {"fr": {...}}

    # Bookkeeping
    finding_id: str = ""
    source_module: str = ""
    # Set when a model finding said the same thing as this one. Two
    # methods agreeing on a gap is worth showing; two entries for one
    # gap is not.
    corroborated_by_ai: bool = False

    def __post_init__(self):
        if self.risk not in RISK_ORDER:
            self.risk = RISK_MODERATE
        if not self.negotiation_priority:
            self.negotiation_priority = derive_priority(self)
        if not self.finding_id:
            self.finding_id = self._make_id()

    def _make_id(self) -> str:
        raw = f"{self.clause_key}|{self.kind}|{self.finding[:120]}|{self.provenance}"
        return hashlib.sha1(raw.encode("utf-8", "ignore")).hexdigest()[:12]

    # ── convenience ──────────────────────────────────────────
    @property
    def is_deterministic(self) -> bool:
        return self.provenance in (PROV_DETERMINISTIC, PROV_HYBRID)

    @property
    def rank(self) -> int:
        """Sort weight. Deterministic statutory findings outrank
        inferred findings of the same severity, because they are the
        ones a lawyer can rely on without re-reading the contract."""
        base = RISK_ORDER.get(self.risk, 0) * 10
        if self.provenance == PROV_DETERMINISTIC:
            base += 3
        elif self.provenance == PROV_HYBRID:
            base += 2
        elif self.provenance == PROV_POLICY:
            base += 1
        return base

    @property
    def primary_quote(self) -> str:
        for ev in self.evidence:
            if ev.quote:
                return ev.quote
        return ""

    def add_evidence(self, quote="", page=None, char_start=None,
                     char_end=None, section_ref="", locator=None):
        self.evidence.append(Evidence(quote=quote, page=page,
                                      char_start=char_start,
                                      char_end=char_end,
                                      section_ref=section_ref,
                                      locator=locator or {}))
        return self

    def to_dict(self):
        d = asdict(self)
        d["evidence"] = [e.to_dict() if isinstance(e, Evidence) else e
                         for e in self.evidence]
        d["negotiation_priority"] = self.negotiation_priority
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Finding":
        d = dict(d)
        evs = d.pop("evidence", []) or []
        obj = cls(**{k: v for k, v in d.items()
                     if k in cls.__dataclass_fields__})
        obj.evidence = [Evidence(**e) if isinstance(e, dict) else e
                        for e in evs]
        return obj


def derive_priority(f: Finding) -> str:
    """Negotiation ladder from risk + provenance.

    A statutory contravention is never negotiable — it is void
    regardless of what the parties agree — so it is always
    MUST_CHANGE even when the drafting looks minor.
    """
    if f.kind == KIND_INFO:
        return NEG_NONE
    if f.provenance == PROV_DETERMINISTIC and f.kind == KIND_STATUTORY:
        return NEG_MUST
    if f.risk == RISK_CRITICAL:
        return NEG_MUST
    if f.risk == RISK_HIGH:
        return NEG_STRONG
    if f.risk == RISK_MODERATE:
        return NEG_ACCEPT
    return NEG_NONE


# ══════════════════════════════════════════════════════════════
# ContractAnalysis — the container every surface receives
# ══════════════════════════════════════════════════════════════
@dataclass
class ContractAnalysis:
    findings: list = field(default_factory=list)     # list[Finding]
    contract_type: str = ""
    province: str = ""
    client_role: str = ""
    language: str = "en"
    contract_title: str = ""
    executive_summary: str = ""
    verdict: str = ""
    raw_ai: dict = field(default_factory=dict)       # untouched model output
    meta: dict = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    # ── selectors used by every surface ──────────────────────
    def sorted_findings(self) -> list:
        return sorted(self.findings, key=lambda f: -f.rank)

    def by_kind(self, kind: str) -> list:
        return [f for f in self.sorted_findings() if f.kind == kind]

    def by_priority(self, priority: str) -> list:
        return [f for f in self.sorted_findings()
                if f.negotiation_priority == priority]

    def deterministic(self) -> list:
        return [f for f in self.sorted_findings() if f.is_deterministic]

    def critical(self) -> list:
        return [f for f in self.sorted_findings()
                if f.risk in (RISK_CRITICAL, RISK_HIGH)
                or (f.kind == KIND_STATUTORY and f.is_deterministic)]

    def missing(self) -> list:
        return self.by_kind(KIND_MISSING)

    def statutory(self) -> list:
        return self.by_kind(KIND_STATUTORY)

    def find(self, finding_id: str):
        for f in self.findings:
            if f.finding_id == finding_id:
                return f
        return None

    def add(self, f: Finding):
        self.findings.append(f)
        return self

    # ── scoring ──────────────────────────────────────────────
    def risk_score(self) -> int:
        """0-100, higher = more dangerous. Statutory contraventions
        carry a floor because a void clause is not a matter of degree."""
        if not self.findings:
            return 0
        weights = {RISK_CRITICAL: 25, RISK_HIGH: 15,
                   RISK_MODERATE: 7, RISK_LOW: 2, RISK_NONE: 0}
        score = 0
        for f in self.findings:
            if f.kind == KIND_INFO:
                continue
            w = weights.get(f.risk, 0)
            if f.kind == KIND_MISSING:
                w = max(w, 8)
            score += w
        if self.statutory():
            score = max(score, 70)
        return min(100, score)

    def risk_level(self) -> str:
        s = self.risk_score()
        if s >= 70:
            return RISK_CRITICAL
        if s >= 45:
            return RISK_HIGH
        if s >= 20:
            return RISK_MODERATE
        return RISK_LOW

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "contract_type": self.contract_type,
            "province": self.province,
            "client_role": self.client_role,
            "language": self.language,
            "contract_title": self.contract_title,
            "executive_summary": self.executive_summary,
            "verdict": self.verdict,
            "risk_score": self.risk_score(),
            "risk_level": self.risk_level(),
            "findings": [f.to_dict() for f in self.sorted_findings()],
            "meta": self.meta,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ContractAnalysis":
        obj = cls(
            contract_type=d.get("contract_type", ""),
            province=d.get("province", ""),
            client_role=d.get("client_role", ""),
            language=d.get("language", "en"),
            contract_title=d.get("contract_title", ""),
            executive_summary=d.get("executive_summary", ""),
            verdict=d.get("verdict", ""),
            meta=d.get("meta", {}) or {},
        )
        obj.findings = [Finding.from_dict(f) for f in d.get("findings", [])]
        return obj


# ══════════════════════════════════════════════════════════════
# Normalisers — everything upstream becomes Findings here
# ══════════════════════════════════════════════════════════════
def _locate(text: str, needle_words: list, window: int = 240):
    """Best-effort locate of a statutory trigger inside the contract.

    The rule engine matches on lowercased text and does not report a
    position, so we recover one here to give every deterministic
    finding real evidence rather than an assertion.
    """
    if not text:
        return None
    low = text.lower()
    for w in needle_words:
        w = (w or "").strip().lower()
        if len(w) < 4:
            continue
        i = low.find(w)
        if i >= 0:
            start = max(0, i - window // 3)
            end = min(len(text), i + window)
            return (start, end, text[start:end].strip())
    return None


# Keywords used to locate each statutory rule's trigger in the text.
# Keys MUST match rules_engine.STATUTORY_REDLINES exactly.
_STATUTE_LOCATORS = {
    "Criminal Code s.347 / Bill C-46 (interest cap)":
        ["per month", "per annum", "interest"],
    "Ontario ESA s.5 (non-waivable minimums)":
        ["waive", "overtime", "vacation pay", "minimum"],
    "Ontario Bill 27 (non-compete ban)":
        ["non-compete", "not compete", "shall not compete", "restrictive covenant"],
    "Construction Act prompt payment (Ontario)":
        ["proper invoice", "days of", "payment"],
    "RTA s.105 (deposits)":
        ["damage deposit", "security deposit", "deposit"],
    "RTA s.134 (late fees)":
        ["late fee", "late payment", "late charge", "overdue"],
    "RTA s.26-27 (entry)":
        ["may enter", "entry", "enter the unit"],
    "RTA s.3 (lease-break penalty)":
        ["break the lease", "early termination", "terminate early"],
    "RTA ss.44,47-69 (termination)":
        ["notice to terminate", "days notice", "days' notice", "terminate"],
    "RTA s.14 (pets)":
        ["no pets", "pet", "animals"],
    "RTA s.20/s.33 (repairs)":
        ["repair", "maintenance", "good repair"],
    "RTA s.108 (post-dated cheques)":
        ["post-dated", "postdated", "cheques"],
    "O.Reg 9/18 (Standard Lease)":
        ["standard lease", "standard form", "tenancy agreement"],
    # Ontario agreement of purchase and sale pack
    "TRESA / O. Reg. 536/23 (deposit trust)":
        ["deposit", "deposit of", "submits a deposit"],
    "Deposit delivery deadline":
        ["deposit", "upon acceptance", "banking days"],
    "Deposit refundability on failed condition":
        ["non-refundable", "deposit"],
    "Irrevocable date (missing)":
        ["offer", "acceptance", "agreement of purchase and sale"],
    "Irrevocable date after completion":
        ["irrevocable", "open for acceptance"],
    "Requisition date after completion":
        ["requisition", "requisition date"],
    "Requisition date (missing)":
        ["title", "good and marketable"],
    "Condition without waiver mechanism":
        ["conditional upon", "condition precedent", "subject to"],
    "Condition without deadline":
        ["conditional upon", "condition precedent", "subject to"],
    "Status certificate (condominium)":
        ["condominium", "common elements", "condo"],
    "HST treatment (silent)":
        ["purchase price", "the price of"],
    "Income Tax Act s.116 (residency)":
        ["seller", "vendor", "completion"],
    # Ontario pre-construction pack
    "Tarion Addendum (missing)":
        ["vendor", "purchaser", "agreement of purchase"],
    "Tarion Addendum precedence reversed":
        ["conflict", "prevail", "addendum"],
    "Tarion Addendum precedence (not stated)":
        ["addendum", "tarion"],
    "Statement of Critical Dates (missing)":
        ["occupancy", "closing", "tarion"],
    "Unilateral extension of closing":
        ["sole discretion", "extend", "occupancy date"],
    "Delayed closing compensation waived":
        ["compensation", "delay", "waive"],
    "Deposit protection not stated":
        ["deposit", "deposit of", "on signing"],
    "Deposit released to builder":
        ["deposit", "released to", "construction"],
    "Condominium Act s.73 (10-day rescission)":
        ["condominium", "unit", "purchaser"],
    "Disclosure statement (condominium)":
        ["condominium", "declaration", "unit"],
    "Interim occupancy terms (condominium)":
        ["occupancy", "condominium", "registration"],
    "HST new housing rebate":
        ["hst", "purchase price", "rebate"],
    "Uncapped closing adjustments and levies":
        ["development charge", "levies", "levy", "adjustment"],
    "Assignment terms":
        ["assign", "assignment"],
    "Unilateral change of materials or plans":
        ["substitute", "materials", "finishes"],
    "Financing risk (agreement is unconditional)":
        ["purchase price", "purchaser", "deposit"],
    # Ontario employment pack
    "ESA s.5 / Waksdale (just cause below statutory standard)":
        ["for cause", "just cause", "without notice"],
    "ESA s.57-58 (notice below statutory minimum)":
        ["notice", "weeks notice", "pay in lieu"],
    "ESA s.64-65 (severance pay not addressed)":
        ["terminat", "notice", "employment"],
    "ESA s.61 (benefits during notice period)":
        ["benefit", "cease", "termination"],
    "Temporary layoff without contractual right":
        ["layoff", "lay off", "laid off"],
    "ESA s.33-35.2 (vacation below minimum)":
        ["vacation", "vacation pay"],
    "ESA s.22 (overtime waived)":
        ["overtime", "not entitled"],
    "ESA s.22(2) (hours averaging without agreement)":
        ["averaged", "averaging", "hours"],
    "Non-solicitation scope":
        ["solicit", "non-solicit"],
    "ESA Part XI.1 (electronic monitoring policy)":
        ["monitor", "electronic monitoring"],
    "Probationary period beyond ESA notice threshold":
        ["probation", "probationary"],
    # Ontario consumer protection pack
    "CPA s.43 (direct agreement cooling-off)":
        ["residence", "home", "signed at"],
    "CPA (cancellation procedure not stated)":
        ["cancel", "cooling-off"],
    "CPA s.93 / O. Reg. 17/05 (prescribed content)":
        ["scope of work", "total price", "the work"],
    "CPA s.42 (price exceeding estimate by more than 10%)":
        ["price", "additional costs", "increase"],
    "CPA s.7 (non-waivable rights)":
        ["all sales final", "no refunds", "waive"],
    "CPA s.7(2), s.8 (arbitration / class action waiver)":
        ["arbitration", "class action"],
    "Renovation deposit structure":
        ["deposit", "on signing"],
    "Construction Act holdback (renovation)":
        ["payment", "total price", "scope of work"],
}

# Compliant replacement language, keyed by the same statute names.
# This is what the redline engine inserts and what the Word add-in
# offers as a one-click fix. Deterministic findings arrive with a
# drafted answer rather than only a complaint.
STATUTORY_REPLACEMENTS = {
    "Criminal Code s.347 / Bill C-46 (interest cap)":
        "Interest on overdue amounts accrues at 2% per month (24% per annum), "
        "which is below the criminal rate under s.347 of the Criminal Code.",
    "Ontario Bill 27 (non-compete ban)":
        "The Employee shall not, for twelve (12) months following termination, "
        "solicit any client of the Employer with whom the Employee dealt in the "
        "twelve (12) months before termination. No non-competition obligation "
        "applies, consistent with s.67.2 of the Employment Standards Act, 2000.",
    "Ontario ESA s.5 (non-waivable minimums)":
        "Nothing in this Agreement operates to waive or contract out of any "
        "minimum standard under the Employment Standards Act, 2000, and where "
        "any term provides less than that standard, the statutory standard "
        "applies.",
    "Construction Act prompt payment (Ontario)":
        "The Owner shall pay a proper invoice within twenty-eight (28) days of "
        "receipt, and the Contractor shall pay each subcontractor within seven "
        "(7) days of receiving payment, in accordance with the prompt payment "
        "provisions of the Construction Act.",
    "RTA s.105 (deposits)":
        "The Tenant shall pay a rent deposit equal to one (1) month's rent, to "
        "be applied to the last rental period of the tenancy. No damage, "
        "security, key or cleaning deposit is charged. Interest on the rent "
        "deposit is payable annually at the guideline rate.",
    "RTA s.134 (late fees)":
        "No fee, penalty or charge is payable for late payment of rent. The "
        "Landlord's remedies for non-payment are those set out in the "
        "Residential Tenancies Act, 2006.",
    "RTA s.26-27 (entry)":
        "The Landlord may enter the rental unit only in the circumstances "
        "permitted by ss.26 and 27 of the Residential Tenancies Act, 2006, and "
        "otherwise only on at least twenty-four (24) hours' written notice "
        "stating the reason and a time between 8 a.m. and 8 p.m.",
    "RTA s.3 (lease-break penalty)":
        "No penalty, charge or liquidated amount is payable for early "
        "termination. Termination and assignment rights are governed by the "
        "Residential Tenancies Act, 2006, and this Agreement does not limit "
        "them.",
    "RTA ss.44,47-69 (termination)":
        "Termination of this tenancy is governed by ss.44 and 47 to 69 of the "
        "Residential Tenancies Act, 2006. The Tenant may end the tenancy on "
        "sixty (60) days' notice effective the last day of a rental period.",
    "RTA s.14 (pets)":
        "Any provision prohibiting the keeping of animals is void under s.14 of "
        "the Residential Tenancies Act, 2006. The Tenant remains responsible "
        "for damage caused by an animal and for compliance with municipal "
        "animal by-laws.",
    "RTA s.20/s.33 (repairs)":
        "The Landlord is responsible for maintaining the rental unit and "
        "residential complex in a good state of repair and fit for habitation "
        "under s.20 of the Residential Tenancies Act, 2006. The Tenant is "
        "responsible for ordinary cleanliness and for repair of damage under "
        "s.33 and s.34.",
    "RTA s.108 (post-dated cheques)":
        "Post-dated cheques and automatic payment arrangements are optional. "
        "The Tenant may choose any lawful method of paying rent, consistent "
        "with s.108 of the Residential Tenancies Act, 2006.",
    "O.Reg 9/18 (Standard Lease)":
        "This tenancy uses the Residential Tenancy Agreement (Standard Form of "
        "Lease) required by O. Reg. 9/18. Any additional term in this Agreement "
        "that conflicts with the Residential Tenancies Act, 2006 or the "
        "standard form is void.",
}

# Every deterministic finding must be citable, so this map has to
# cover every key in rules_engine.STATUTORY_REDLINES. A finding the
# lawyer cannot look up is just an assertion with a section number
# attached, which is the opposite of what the engine is for.
_STATUTE_AUTHORITY_URLS = {
    "TRESA":           "https://www.ontario.ca/laws/statute/02r30",
    "O. Reg. 536/23":  "https://www.ontario.ca/laws/regulation/230536",
    "Deposit":         "https://www.ontario.ca/laws/statute/02r30",
    "Irrevocable":     "https://www.ontario.ca/laws/statute/90c34",
    "Requisition":     "https://www.ontario.ca/laws/statute/90c34",
    "Condition":       "https://www.ontario.ca/laws/statute/90c34",
    "Status certificate": "https://www.ontario.ca/laws/statute/98c19",
    "HST":             "https://laws-lois.justice.gc.ca/eng/acts/E-15/",
    "s.116":           "https://laws-lois.justice.gc.ca/eng/acts/I-3.3/section-116.html",
    "Tarion":          "https://www.ontario.ca/laws/statute/90o31",
    "Critical Dates":  "https://www.tarion.com/builders/tarion-addendum",
    "Delayed closing": "https://www.tarion.com/homeowners/delayed-closing-coverage",
    "Deposit protection": "https://www.ontario.ca/laws/statute/90o31",
    "Deposit released": "https://www.ontario.ca/laws/statute/90o31",
    "Condominium Act": "https://www.ontario.ca/laws/statute/98c19#BK99",
    "Disclosure statement": "https://www.ontario.ca/laws/statute/98c19#BK99",
    "Interim occupancy": "https://www.ontario.ca/laws/statute/98c19",
    "new housing rebate": "https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/rc4028.html",
    "Uncapped closing": "https://www.ontario.ca/laws/statute/90d09",
    "Unilateral change": "https://www.ontario.ca/laws/statute/17n33",
    "Financing risk": "https://www.tarion.com/homeowners",
    "Unilateral extension": "https://www.tarion.com/homeowners/delayed-closing-coverage",
    "Assignment terms": "https://www.ontario.ca/laws/statute/02r30",
    "ESA":             "https://www.ontario.ca/laws/statute/00e41",
    "Waksdale":        "https://www.ontario.ca/laws/statute/00e41",
    "Temporary layoff": "https://www.ontario.ca/laws/statute/00e41",
    "Non-solicitation": "https://www.ontario.ca/laws/statute/00e41",
    "Probationary":    "https://www.ontario.ca/laws/statute/00e41",
    "CPA":             "https://www.ontario.ca/laws/statute/02c30",
    "O. Reg. 17/05":   "https://www.ontario.ca/laws/regulation/050017",
    "Renovation deposit": "https://www.ontario.ca/laws/statute/02c30",
    "Construction Act holdback": "https://www.ontario.ca/laws/statute/90c30",
    "Criminal Code":  "https://laws-lois.justice.gc.ca/eng/acts/C-46/section-347.html",
    "Bill 27":        "https://www.ontario.ca/laws/statute/00e41#BK96",
    "ESA":            "https://www.ontario.ca/laws/statute/00e41",
    "Construction":   "https://www.ontario.ca/laws/statute/90c30",
    "O.Reg 9/18":     "https://www.ontario.ca/laws/regulation/180009",
    "Standard Lease": "https://www.ontario.ca/page/guide-ontarios-standard-lease",
    "RTA":            "https://www.ontario.ca/laws/statute/06r17",
}


def _authority_url_for(statute: str) -> str:
    for key, url in _STATUTE_AUTHORITY_URLS.items():
        if key.lower() in statute.lower():
            return url
    return ""


def _clause_key_for_statute(statute: str) -> str:
    s = statute.lower()
    if "347" in s or "interest" in s:
        return "interest_rate"
    if "bill 27" in s or "non-compete" in s:
        return "non_compete"
    if "construction" in s or "prompt payment" in s:
        return "payment_terms"
    if "deposit" in s:
        return "deposit"
    if "late fee" in s:
        return "rent_payment"
    if "entry" in s:
        return "entry_notice"
    if "lease break" in s or "s.37" in s:
        return "term"
    if "notice" in s:
        return "termination"
    if "pet" in s:
        return "pets"
    if "repair" in s:
        return "maintenance"
    if "post-dated" in s or "postdated" in s:
        return "rent_payment"
    if "standard lease" in s:
        return "standard_lease"
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:40] or "statutory"


def findings_from_statutory_flags(flags: list, contract_text: str = "",
                                  redline_map: dict = None) -> list:
    """Rule engine output → Findings, provenance DETERMINISTIC.

    flags: [{"statute", "flag", "severity"}, ...] from
    rules_engine.check_statutory_redlines()
    """
    redline_map = redline_map or {}
    out = []
    for fl in flags or []:
        statute = fl.get("statute", "")
        text    = fl.get("flag", "")
        sev     = (fl.get("severity") or RISK_HIGH).upper()
        # The engine uses MEDIUM; the core uses MODERATE. Mapping this
        # rather than defaulting stops a s.108 flag being reported as
        # more serious than it is.
        sev = {"MEDIUM": RISK_MODERATE, "MED": RISK_MODERATE}.get(sev, sev)
        if sev not in RISK_ORDER:
            sev = RISK_HIGH
        fix = redline_map.get(statute) or STATUTORY_REPLACEMENTS.get(statute, "")

        f = Finding(
            clause_key=_clause_key_for_statute(statute),
            clause_label=statute,
            kind=KIND_STATUTORY,
            risk=sev,
            provenance=PROV_DETERMINISTIC,
            confidence=CONF_HIGH,
            finding=text,
            rationale=(f"{statute} is not waivable by agreement. A term "
                       f"contrary to it is void or unenforceable regardless "
                       f"of the parties' consent."),
            business_consequence=("The clause cannot be relied on. Enforcing "
                                  "it exposes the client to a remedy or "
                                  "penalty rather than the protection the "
                                  "clause appears to give."),
            authority=statute,
            authority_url=_authority_url_for(statute),
            recommended_position=fix,
            alternative_language=fix,
            negotiation_priority=NEG_MUST,
            source_module="rules_engine",
        )
        loc = _locate(contract_text, _STATUTE_LOCATORS.get(statute, []))
        if loc:
            f.add_evidence(quote=loc[2], char_start=loc[0], char_end=loc[1])
        else:
            f.add_evidence(quote="", section_ref="statutory scan")
        out.append(f)
    return out


_AI_RISK_MAP = {
    "CRITICAL": RISK_CRITICAL, "HIGH": RISK_HIGH, "MEDIUM": RISK_MODERATE,
    "MODERATE": RISK_MODERATE, "LOW": RISK_LOW, "NONE": RISK_NONE,
    "OK": RISK_NONE, "ACCEPTABLE": RISK_NONE,
}

_AI_CONF_MAP = {
    "HIGH": CONF_HIGH, "MEDIUM": CONF_MEDIUM,
    "REQUIRES_REVIEW": CONF_REVIEW, "REQUIRES REVIEW": CONF_REVIEW,
}


def _norm(v, mapping, default):
    return mapping.get(str(v or "").strip().upper(), default)


def findings_from_ai(data: dict, contract_text: str = "") -> list:
    """Model JSON → Findings, provenance INFERRED.

    Reads the existing v8 analysis shape (mandatory_clause_review +
    high_exposure_issues) so nothing upstream has to change on day one.
    """
    out = []
    if not isinstance(data, dict):
        return out

    for row in data.get("mandatory_clause_review", []) or []:
        if not isinstance(row, dict):
            continue
        status = str(row.get("status", "")).upper()
        present = "MISSING" not in status and "ABSENT" not in status
        risk = _norm(row.get("risk") or row.get("severity"), _AI_RISK_MAP,
                     RISK_MODERATE if present else RISK_HIGH)
        kind = KIND_RISK if present else KIND_MISSING
        if present and risk in (RISK_NONE, RISK_LOW) and not row.get("issue"):
            kind = KIND_INFO

        f = Finding(
            clause_key=str(row.get("clause_key") or row.get("clause") or "").lower().replace(" ", "_")[:40],
            clause_label=str(row.get("clause") or row.get("clause_key") or "Clause"),
            kind=kind,
            risk=risk,
            provenance=PROV_INFERRED,
            confidence=_norm(row.get("confidence"), _AI_CONF_MAP, CONF_MEDIUM),
            finding=str(row.get("issue") or row.get("finding") or row.get("status") or ""),
            rationale=str(row.get("analysis") or row.get("rationale") or ""),
            business_consequence=str(row.get("consequence")
                                     or row.get("business_impact") or ""),
            recommended_position=str(row.get("recommendation")
                                     or row.get("recommended") or ""),
            alternative_language=str(row.get("suggested_language")
                                     or row.get("redline") or ""),
            source_module="ai_analysis",
        )
        quote = str(row.get("quote") or row.get("clause_text") or "")
        if quote:
            idx = contract_text.find(quote[:60]) if contract_text else -1
            f.add_evidence(quote=quote,
                           char_start=idx if idx >= 0 else None,
                           char_end=(idx + len(quote)) if idx >= 0 else None,
                           section_ref=str(row.get("section") or ""))
        out.append(f)

    for row in data.get("high_exposure_issues", []) or []:
        if not isinstance(row, dict):
            continue
        f = Finding(
            clause_key=str(row.get("clause_key") or row.get("category")
                           or "exposure").lower().replace(" ", "_")[:40],
            clause_label=str(row.get("title") or row.get("category")
                             or "High exposure issue"),
            kind=KIND_RISK,
            risk=_norm(row.get("severity") or row.get("risk"),
                       _AI_RISK_MAP, RISK_HIGH),
            provenance=PROV_INFERRED,
            confidence=_norm(row.get("confidence"), _AI_CONF_MAP, CONF_MEDIUM),
            finding=str(row.get("issue") or row.get("description") or ""),
            rationale=str(row.get("analysis") or row.get("why") or ""),
            business_consequence=str(row.get("exposure")
                                     or row.get("consequence") or ""),
            recommended_position=str(row.get("recommendation") or ""),
            alternative_language=str(row.get("suggested_language")
                                     or row.get("redline") or ""),
            source_module="ai_analysis",
        )
        quote = str(row.get("quote") or row.get("clause_text") or "")
        if quote:
            idx = contract_text.find(quote[:60]) if contract_text else -1
            f.add_evidence(quote=quote,
                           char_start=idx if idx >= 0 else None,
                           char_end=(idx + len(quote)) if idx >= 0 else None)
        out.append(f)

    return out


def findings_from_missing_clauses(present: dict, all_clauses: list,
                                  labels: dict) -> list:
    """Checklist gaps → Findings, provenance DETERMINISTIC.

    Absence is a fact about the text, not an opinion, so it is
    deterministic even though the significance of the gap is not.
    """
    out = []
    for key in all_clauses or []:
        if present.get(key):
            continue
        out.append(Finding(
            clause_key=key,
            clause_label=labels.get(key, key.replace("_", " ").title()),
            kind=KIND_MISSING,
            risk=RISK_HIGH,
            provenance=PROV_DETERMINISTIC,
            confidence=CONF_HIGH,
            finding=f"No {labels.get(key, key)} clause found in the document.",
            rationale=("This protection is standard for this contract type "
                       "and its absence leaves the position governed by "
                       "default law rather than by agreement."),
            business_consequence=("Any dispute on this point falls back to "
                                  "the common law or statute, which may be "
                                  "less favourable than a negotiated term."),
            source_module="clause_checklist",
        ).add_evidence(section_ref="not present in document"))
    return out


def merge_findings(*groups) -> list:
    """Combine finding sets, letting deterministic evidence win.

    When the rule engine and the model both flag the same clause, we
    keep one finding: the deterministic one, upgraded to HYBRID and
    enriched with whatever explanation the model added. This is the
    de-duplication that stops the X-Ray showing the same illegal
    deposit twice with two different severities.
    """
    merged = {}
    order = []
    for group in groups:
        for f in group or []:
            # Two different statutes are two different findings even
            # when they touch the same clause. Keying statutory
            # findings on clause_key alone silently dropped one of
            # them: a probationary-period rule and a notice-period
            # rule both map to the termination clause, and the second
            # to arrive vanished without trace.
            key = ((f.clause_key, f.kind, f.authority)
                   if f.kind == KIND_STATUTORY else (f.clause_key, f.kind))
            if key not in merged:
                merged[key] = f
                order.append(key)
                continue
            existing = merged[key]
            if existing.is_deterministic and not f.is_deterministic:
                keep, other = existing, f
            elif f.is_deterministic and not existing.is_deterministic:
                keep, other = f, existing
            else:
                keep, other = ((existing, f)
                               if existing.rank >= f.rank else (f, existing))
            # A merge loses a finding, so it must never lose information.
            # Every empty field on the survivor is filled from the one it
            # absorbs, whatever their provenances were. This is how the
            # firm's fallback position survives being outranked by a
            # more severe model finding on the same clause.
            for attr in ("rationale", "business_consequence",
                         "recommended_position", "alternative_language",
                         "fallback_position", "policy_deviation",
                         "authority", "authority_url"):
                if not getattr(keep, attr) and getattr(other, attr):
                    setattr(keep, attr, getattr(other, attr))
            if keep.is_deterministic and not other.is_deterministic:
                keep.provenance = PROV_HYBRID
            for ev in other.evidence:
                if ev.is_locatable and not any(
                        e.quote == ev.quote for e in keep.evidence):
                    keep.evidence.append(ev)
            keep.negotiation_priority = derive_priority(keep)
            merged[key] = keep

    return _reconcile_presence([merged[k] for k in order])


def _reconcile_presence(findings: list) -> list:
    """Resolve "this clause is missing" against "this clause is bad".

    The checklist reports absence from keyword evidence; the model
    reports the clause as present and unfavourable. Both can fire on
    one clause_key and they contradict each other on screen, which is
    the single most confusing thing a reviewer can be shown.

    Presence with a locatable quote wins, because a quote is proof.
    The absence is not discarded, it is folded into the surviving
    finding as the protection that is missing from the clause.
    """
    present_keys = {}
    for f in findings:
        if f.kind in (KIND_RISK, KIND_STATUTORY) and f.primary_quote:
            present_keys.setdefault(f.clause_key, f)

    out = []
    for f in findings:
        if f.kind == KIND_MISSING and f.clause_key in present_keys:
            survivor = present_keys[f.clause_key]
            gap = f.finding.strip()
            if gap and gap not in survivor.rationale:
                survivor.rationale = (
                    (survivor.rationale + " ") if survivor.rationale else ""
                ) + f"Checklist also reports: {gap}"
            if survivor.risk != RISK_CRITICAL and RISK_ORDER.get(f.risk, 0) > \
                    RISK_ORDER.get(survivor.risk, 0):
                survivor.risk = f.risk
                survivor.negotiation_priority = derive_priority(survivor)
            continue
        out.append(f)
    return out
