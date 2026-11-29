# ══════════════════════════════════════════════════════════════
# CONTRACT X-RAY — the decision surface
#
# The answer to "should I sign this" in one screen, computed
# entirely from Finding objects. No model call, no second opinion,
# no separate logic: if the X-Ray and the report disagree, that is
# a bug in the core, not a difference of view.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

from dataclasses import dataclass, field

from core_schema import (
    ContractAnalysis, KIND_STATUTORY, KIND_MISSING, KIND_INFO,
    RISK_CRITICAL, RISK_HIGH, RISK_MODERATE,
    NEG_MUST, NEG_STRONG, NEG_ACCEPT,
    PROV_DETERMINISTIC, PROV_HYBRID,
)

# Signing recommendations, worst first.
SIGN_DO_NOT      = "DO NOT SIGN AS DRAFTED"
SIGN_REVIEW      = "REVIEW BEFORE SIGNING"
SIGN_NEGOTIATE   = "NEGOTIABLE — CHANGES RECOMMENDED"
SIGN_ACCEPTABLE  = "ACCEPTABLE AS DRAFTED"

_BANNER = {
    SIGN_DO_NOT:     "🔴",
    SIGN_REVIEW:     "🔴",
    SIGN_NEGOTIATE:  "🟠",
    SIGN_ACCEPTABLE: "🟢",
}


@dataclass
class XRay:
    signing_recommendation: str = SIGN_REVIEW
    banner: str = "🔴"
    risk_score: int = 0
    risk_level: str = RISK_MODERATE
    headline: str = ""

    critical: list = field(default_factory=list)     # list[Finding]
    negotiable: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    acceptable: list = field(default_factory=list)

    statutory_count: int = 0
    deterministic_count: int = 0
    inferred_count: int = 0

    def counts(self) -> dict:
        return {
            "critical": len(self.critical),
            "negotiable": len(self.negotiable),
            "missing": len(self.missing),
            "acceptable": len(self.acceptable),
            "statutory": self.statutory_count,
        }

    def to_dict(self) -> dict:
        return {
            "signing_recommendation": self.signing_recommendation,
            "banner": self.banner,
            "risk_score": self.risk_score,
            "risk_level": self.risk_level,
            "headline": self.headline,
            "counts": self.counts(),
            "provenance": {"deterministic": self.deterministic_count,
                           "inferred": self.inferred_count},
            "critical": [f.to_dict() for f in self.critical],
            "negotiable": [f.to_dict() for f in self.negotiable],
            "missing": [f.to_dict() for f in self.missing],
        }


def build_xray(analysis: ContractAnalysis) -> XRay:
    x = XRay()
    x.risk_score = analysis.risk_score()
    x.risk_level = analysis.risk_level()

    statutory = analysis.statutory()
    x.statutory_count = len(statutory)
    x.deterministic_count = sum(
        1 for f in analysis.findings
        if f.provenance in (PROV_DETERMINISTIC, PROV_HYBRID))
    x.inferred_count = len(analysis.findings) - x.deterministic_count

    seen = set()

    def _take(f):
        if f.finding_id in seen:
            return False
        seen.add(f.finding_id)
        return True

    # Critical: anything void by statute, plus critical/high risk.
    for f in analysis.sorted_findings():
        if f.kind == KIND_INFO:
            continue
        if f.kind == KIND_STATUTORY or f.risk == RISK_CRITICAL:
            if _take(f):
                x.critical.append(f)
    for f in analysis.sorted_findings():
        if f.kind in (KIND_INFO, KIND_MISSING):
            continue
        if f.risk == RISK_HIGH and _take(f):
            x.critical.append(f)

    # Missing protections get their own column: a gap reads
    # differently from a bad clause and is fixed differently.
    for f in analysis.by_kind(KIND_MISSING):
        if _take(f):
            x.missing.append(f)

    # Negotiable: present, unfavourable, not fatal.
    for f in analysis.sorted_findings():
        if f.kind == KIND_INFO:
            continue
        if f.risk == RISK_MODERATE and _take(f):
            x.negotiable.append(f)

    # Everything else that was checked and is fine.
    for f in analysis.sorted_findings():
        if f.finding_id not in seen:
            x.acceptable.append(f)

    x.signing_recommendation = _recommend(analysis, x)
    x.banner = _BANNER.get(x.signing_recommendation, "🟠")
    x.headline = _headline(analysis, x)
    return x


def _clip(s: str, n: int = 160) -> str:
    """Trim to a sentence boundary. Full text is one click away in the
    finding itself, so the dashboard stays scannable."""
    s = (s or "").strip()
    if len(s) <= n:
        return s
    cut = s[:n]
    dot = cut.rfind(". ")
    return (cut[:dot + 1] if dot > n * 0.5 else cut.rstrip() + "...")


def _recommend(analysis: ContractAnalysis, x: XRay) -> str:
    """The signing call.

    A deterministic statutory contravention is decisive on its own.
    Everything else is a matter of degree, and degree is what the
    risk score measures.
    """
    if any(f.kind == KIND_STATUTORY and f.is_deterministic
           for f in analysis.findings):
        return SIGN_DO_NOT
    if x.risk_score >= 70 or any(f.risk == RISK_CRITICAL
                                 for f in analysis.findings):
        return SIGN_REVIEW
    if x.risk_score >= 25 or x.critical or x.missing:
        return SIGN_NEGOTIATE
    return SIGN_ACCEPTABLE


def _headline(analysis: ContractAnalysis, x: XRay) -> str:
    statutory = analysis.statutory()
    if statutory:
        first = statutory[0]
        n = len(statutory)
        more = f" and {n - 1} other statutory problem{'s' if n > 2 else ''}" if n > 1 else ""
        return (f"{first.authority or first.clause_label}: "
                f"{_clip(first.finding, 200)}{more}. Terms contrary to "
                f"non-waivable law are void whether or not both parties sign.")
    if x.critical:
        f = x.critical[0]
        return f"{f.clause_label}: {_clip(f.finding, 200)}"
    if x.missing:
        names = ", ".join(f.clause_label for f in x.missing[:3])
        return f"No material contraventions found. Missing protections: {names}."
    return "No material issues identified in the clauses checked."


# ── ladder view, used by the negotiation surface and by Word ──
def priority_buckets(analysis: ContractAnalysis) -> dict:
    return {
        NEG_MUST:   analysis.by_priority(NEG_MUST),
        NEG_STRONG: analysis.by_priority(NEG_STRONG),
        NEG_ACCEPT: analysis.by_priority(NEG_ACCEPT),
    }


def render_text(x: XRay) -> str:
    """Plain-text X-Ray. Used in Word, email, and console output."""
    lines = [f"{x.banner} SIGNING RECOMMENDATION: {x.signing_recommendation}",
             f"Overall risk: {x.risk_score}/100 ({x.risk_level})",
             "", x.headline, ""]
    if x.critical:
        lines.append("CRITICAL")
        for f in x.critical:
            tag = (f" [{f.authority}]"
                   if f.authority and f.authority != f.clause_label else "")
            lines.append(f"  • {f.clause_label}{tag} — {_clip(f.finding)}")
        lines.append("")
    if x.negotiable:
        lines.append("NEGOTIABLE")
        for f in x.negotiable:
            lines.append(f"  • {f.clause_label} — {_clip(f.finding)}")
        lines.append("")
    if x.missing:
        lines.append("MISSING")
        for f in x.missing:
            lines.append(f"  • {f.clause_label}")
        lines.append("")
    lines.append(f"Findings: {x.deterministic_count} verified against statute, "
                 f"{x.inferred_count} from AI analysis.")
    return "\n".join(lines)
