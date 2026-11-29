# ══════════════════════════════════════════════════════════════
# DRAFTING ENGINE
#
# Draft from instructions, then run the draft straight back through
# the same intelligence core that reviews third-party contracts.
# The closed loop is the point: a drafting tool that cannot catch
# its own illegal deposit clause is a liability, and the statutory
# engine already knows how to catch it.
#
# The self-review is deterministic-first, so it works even with no
# model available, and its verdict is the same verdict the X-Ray
# would give the document if it arrived from the other side.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

from dataclasses import dataclass, field

from core_schema import ContractAnalysis, KIND_STATUTORY, KIND_MISSING
import precedent_clauses
import xray as xray_mod


@dataclass
class DraftSpec:
    """What the user asked for, in structured form."""
    contract_type: str = ""
    province: str = "Ontario"
    client_role: str = ""
    parties: str = ""
    value: str = ""
    term: str = ""
    requirements: list = field(default_factory=list)   # plain-language musts
    language: str = "en"
    notes: str = ""

    def as_prompt_block(self) -> str:
        reqs = "\n".join(f"  - {r}" for r in self.requirements) or "  - none stated"
        return (
            f"Contract type: {self.contract_type}\n"
            f"Jurisdiction: {self.province}\n"
            f"Drafting for: {self.client_role or 'unspecified party'}\n"
            f"Parties: {self.parties or 'to be inserted as [PARTY A] / [PARTY B]'}\n"
            f"Value: {self.value or 'not stated'}\n"
            f"Term: {self.term or 'not stated'}\n"
            f"Stated requirements:\n{reqs}\n"
            + (f"Notes: {self.notes}\n" if self.notes else "")
        )


@dataclass
class DraftResult:
    text: str = ""
    review: ContractAnalysis = None
    xray: object = None
    requirement_conflicts: list = field(default_factory=list)
    passed: bool = False
    iterations: int = 1

    def to_dict(self):
        return {
            "text": self.text,
            "passed": self.passed,
            "iterations": self.iterations,
            "requirement_conflicts": self.requirement_conflicts,
            "xray": self.xray.to_dict() if self.xray else None,
        }


def build_draft_prompt(spec: DraftSpec, policy_block: str = "") -> tuple:
    precedents = ""
    try:
        precedents = precedent_clauses.format_precedents_for_prompt(
            spec.contract_type, {})
    except Exception:
        pass

    system = (
        "You are a senior Canadian contract drafter. Produce a complete, "
        "signable agreement in plain professional drafting style. Number the "
        "clauses. Use [SQUARE BRACKETS] for anything the user must supply. "
        "Do not include commentary, explanation, or markdown formatting — "
        "return the agreement text only. Comply with the law of the stated "
        "jurisdiction; where a statute makes a term non-waivable, draft to the "
        "statute rather than to the instruction."
        + (" Draft in French." if spec.language == "fr" else "")
    )
    user = (
        spec.as_prompt_block()
        + (f"\nFIRM STANDARD POSITIONS (follow unless the instruction "
           f"overrides):\n{policy_block}\n" if policy_block else "")
        + (f"\nPRECEDENT LANGUAGE AVAILABLE:\n{precedents}\n" if precedents else "")
    )
    return system, user


def self_review(draft_text: str, spec: DraftSpec, service) -> ContractAnalysis:
    """Run our own draft through the same core used on third-party paper."""
    return service.scan(draft_text, contract_type=spec.contract_type,
                        province=spec.province, client_role=spec.client_role)


def check_requirements(draft_text: str, spec: DraftSpec) -> list:
    """Cheap local check that stated requirements actually appear.

    Keyword presence, not comprehension. It catches the common and
    embarrassing failure where the user says "IP transfers on payment"
    and the draft silently omits it. Anything subtler is the model's
    job in the review pass.
    """
    conflicts = []
    low = draft_text.lower()
    for req in spec.requirements:
        words = [w for w in _keywords(req) if len(w) > 4]
        if not words:
            continue
        hits = sum(1 for w in words if w in low)
        if hits == 0:
            conflicts.append({
                "requirement": req,
                "issue": "No language in the draft appears to address this.",
                "severity": "HIGH",
            })
        elif hits < max(1, len(words) // 3):
            conflicts.append({
                "requirement": req,
                "issue": "Only partly addressed — verify the draft covers this.",
                "severity": "MODERATE",
            })
    return conflicts


_STOP = frozenset("""the a an and or of to for with in on at by is are be
shall will must should that this which as from into it its our their""".split())


def _keywords(s: str) -> list:
    import re
    return [w for w in re.findall(r"[a-z]+", s.lower()) if w not in _STOP]


def draft_and_review(spec: DraftSpec, service, ai_caller=None,
                     policy_block: str = "", max_fix_rounds: int = 1) -> DraftResult:
    """The closed loop: draft, review, fix, re-review.

    Returns a DraftResult even when no model is available, in which
    case text is empty and the caller can still see what the review
    layer would have demanded.
    """
    caller = ai_caller or getattr(service, "ai_caller", None)
    result = DraftResult()
    if caller is None:
        result.passed = False
        result.requirement_conflicts = [{
            "requirement": "model access",
            "issue": "Drafting requires a configured AI provider. The review "
                     "layer is available offline; drafting is not.",
            "severity": "HIGH"}]
        return result

    system, user = build_draft_prompt(spec, policy_block)
    result.text = (caller(system, user, 16000) or "").strip()

    for round_no in range(max_fix_rounds + 1):
        result.iterations = round_no + 1
        review = self_review(result.text, spec, service)
        result.review = review
        result.xray = xray_mod.build_xray(review)
        result.requirement_conflicts = check_requirements(result.text, spec)

        blocking = [f for f in review.findings if f.kind == KIND_STATUTORY]
        hard_conflicts = [c for c in result.requirement_conflicts
                          if c["severity"] == "HIGH"]
        if not blocking and not hard_conflicts:
            result.passed = True
            return result
        if round_no >= max_fix_rounds:
            result.passed = False
            return result

        # One automatic repair pass, with the problems named.
        problems = "\n".join(
            f"- [{f.authority or 'statutory'}] {f.finding} "
            f"Required position: {f.alternative_language or f.recommended_position}"
            for f in blocking)
        missing = "\n".join(f"- Stated requirement not addressed: {c['requirement']}"
                            for c in hard_conflicts)
        fix_system = (
            "You are revising a draft agreement you produced. Fix only the "
            "problems listed. Return the complete corrected agreement text "
            "with no commentary."
            + (" Draft in French." if spec.language == "fr" else "")
        )
        fix_user = (
            f"PROBLEMS FOUND BY THE STATUTORY REVIEW ENGINE (these are "
            f"non-waivable, fix them exactly):\n{problems or 'none'}\n\n"
            f"REQUIREMENT GAPS:\n{missing or 'none'}\n\n"
            f"CURRENT DRAFT:\n{result.text}"
        )
        result.text = (caller(fix_system, fix_user, 16000) or result.text).strip()

    return result


def render_review_summary(result: DraftResult) -> str:
    """Plain text summary of the self-review, for chat or Word."""
    if not result.review:
        return "Draft not reviewed."
    lines = []
    if result.passed:
        lines.append("✅ Self-review passed: no statutory contraventions and "
                     "all stated requirements addressed.")
    else:
        lines.append("⚠️ Self-review found problems in the generated draft:")
    for f in result.review.by_kind(KIND_STATUTORY):
        lines.append(f"  🔴 {f.authority or f.clause_label}: {f.finding}")
    for c in result.requirement_conflicts:
        icon = "🔴" if c["severity"] == "HIGH" else "🟠"
        lines.append(f"  {icon} {c['requirement']} — {c['issue']}")
    for f in result.review.by_kind(KIND_MISSING)[:6]:
        lines.append(f"  ⚪ No {f.clause_label} clause in the draft.")
    lines.append(f"  (Review rounds run: {result.iterations})")
    return "\n".join(lines)
