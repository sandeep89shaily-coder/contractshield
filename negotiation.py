# ══════════════════════════════════════════════════════════════
# NEGOTIATION INTELLIGENCE
#
# Turns findings into a position: what must change, what we push
# for, what we can live with, and what we take if they refuse.
# Reads the core and adds no analysis of its own, so the ladder
# can never disagree with the X-Ray.
#
# One rule is hard-coded rather than inferred: a deterministic
# statutory contravention has no fallback position. There is no
# negotiated version of a void term, and offering one would be
# advice a lawyer could not give.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

from dataclasses import dataclass, field

from core_schema import (
    ContractAnalysis, Finding, KIND_STATUTORY,
    NEG_MUST, NEG_STRONG, NEG_ACCEPT,
)

_LADDER_LABEL = {
    NEG_MUST:   "MUST CHANGE",
    NEG_STRONG: "STRONGLY PREFER",
    NEG_ACCEPT: "CAN ACCEPT",
}

# Generic fallbacks by clause family, used when the model has not
# supplied one. Deliberately conservative.
_DEFAULT_FALLBACKS = {
    "limitation_of_liability": "Cap at 12 months of fees paid, with carve-outs "
                               "for IP infringement, confidentiality breach and "
                               "gross negligence.",
    "indemnification":         "Mutual indemnity, each party for its own acts, "
                               "capped at the liability cap.",
    "termination":             "Either party on 30 days' written notice, plus "
                               "termination for cause on 15 days' cure.",
    "ip_ownership":            "Client owns paid deliverables on payment; "
                               "supplier retains pre-existing and generic tools.",
    "payment_terms":           "Net 30 from invoice, interest on late payment at "
                               "a lawful rate.",
    "confidentiality":         "Mutual, 3 years post-termination, standard "
                               "carve-outs.",
    "non_compete":             "Replace with a non-solicitation of named clients "
                               "for 12 months.",
    "auto_renewal":            "Renewal only on positive written confirmation, "
                               "or 60 days' notice of non-renewal.",
}


@dataclass
class NegotiationPosition:
    must_change: list = field(default_factory=list)
    strongly_prefer: list = field(default_factory=list)
    can_accept: list = field(default_factory=list)
    non_negotiable_note: str = ""

    def to_dict(self):
        return {
            "must_change": [_row(f) for f in self.must_change],
            "strongly_prefer": [_row(f) for f in self.strongly_prefer],
            "can_accept": [_row(f) for f in self.can_accept],
            "non_negotiable_note": self.non_negotiable_note,
        }


def _row(f: Finding) -> dict:
    return {
        "finding_id": f.finding_id,
        "clause": f.clause_label,
        "issue": f.finding,
        "ask": f.recommended_position,
        "fallback": f.fallback_position,
        "authority": f.authority,
        "provenance": f.provenance,
        "negotiable": f.kind != KIND_STATUTORY,
    }


def build_position(analysis: ContractAnalysis) -> NegotiationPosition:
    pos = NegotiationPosition()
    for f in analysis.sorted_findings():
        if not f.fallback_position:
            f.fallback_position = _fallback_for(f)
        if f.negotiation_priority == NEG_MUST:
            pos.must_change.append(f)
        elif f.negotiation_priority == NEG_STRONG:
            pos.strongly_prefer.append(f)
        elif f.negotiation_priority == NEG_ACCEPT:
            pos.can_accept.append(f)

    statutory = [f for f in analysis.findings if f.kind == KIND_STATUTORY]
    if statutory:
        pos.non_negotiable_note = (
            f"{len(statutory)} item{'s' if len(statutory) > 1 else ''} on the "
            "must-change list contravene non-waivable law. These are not "
            "negotiating positions. The counterparty agreeing to them does not "
            "make them enforceable, so there is no fallback to offer."
        )
    return pos


def _fallback_for(f: Finding) -> str:
    if f.kind == KIND_STATUTORY:
        return ""   # deliberately empty: see module docstring
    return _DEFAULT_FALLBACKS.get(f.clause_key, "")


# ══════════════════════════════════════════════════════════════
# Counterparty response analysis
# ══════════════════════════════════════════════════════════════
@dataclass
class ResponseAnalysis:
    accepted: list = field(default_factory=list)     # list[Finding]
    rejected: list = field(default_factory=list)
    partial: list = field(default_factory=list)
    summary: str = ""
    still_unsafe: list = field(default_factory=list)

    def to_dict(self):
        return {
            "accepted": [f.clause_label for f in self.accepted],
            "rejected": [f.clause_label for f in self.rejected],
            "partial": [f.clause_label for f in self.partial],
            "still_unsafe": [_row(f) for f in self.still_unsafe],
            "summary": self.summary,
        }


def analyse_counteroffer(original: ContractAnalysis,
                         revised: ContractAnalysis) -> ResponseAnalysis:
    """Compare our position against what came back.

    Matching is on clause_key + kind, which is exactly the identity
    the core already uses for de-duplication, so a clause that moved
    in the document still matches.
    """
    ra = ResponseAnalysis()
    revised_index = {(f.clause_key, f.kind): f for f in revised.findings}

    for f in original.sorted_findings():
        if f.negotiation_priority not in (NEG_MUST, NEG_STRONG, NEG_ACCEPT):
            continue
        match = revised_index.get((f.clause_key, f.kind))
        if match is None:
            ra.accepted.append(f)
        elif _severity_of(match) < _severity_of(f):
            ra.partial.append(f)
        else:
            ra.rejected.append(f)

    ra.still_unsafe = [f for f in revised.findings
                       if f.kind == KIND_STATUTORY or
                       f.negotiation_priority == NEG_MUST]

    n_must = len([f for f in original.findings
                  if f.negotiation_priority == NEG_MUST])
    n_must_fixed = len([f for f in ra.accepted
                        if f.negotiation_priority == NEG_MUST])
    ra.summary = (
        f"They accepted {len(ra.accepted)} of "
        f"{len(ra.accepted) + len(ra.partial) + len(ra.rejected)} requested "
        f"changes, moved partway on {len(ra.partial)}, and rejected "
        f"{len(ra.rejected)}. Of {n_must} must-change items, {n_must_fixed} "
        f"are resolved."
    )
    if ra.still_unsafe:
        ra.summary += (f" {len(ra.still_unsafe)} item"
                       f"{'s' if len(ra.still_unsafe) > 1 else ''} still "
                       f"blocks signature.")
    return ra


def _severity_of(f: Finding) -> int:
    from core_schema import RISK_ORDER
    return RISK_ORDER.get(f.risk, 0)


# ══════════════════════════════════════════════════════════════
# Negotiation email
# ══════════════════════════════════════════════════════════════
def build_email_prompt(pos: NegotiationPosition, analysis: ContractAnalysis,
                       tone: str = "firm but collaborative",
                       language: str = "en") -> tuple:
    must = "\n".join(f"- {f.clause_label}: {f.finding}. Ask: "
                     f"{f.recommended_position or 'see attached redline'}"
                     + (f" (Authority: {f.authority})" if f.authority else "")
                     for f in pos.must_change)
    strong = "\n".join(f"- {f.clause_label}: {f.finding}. Ask: "
                       f"{f.recommended_position}. Fallback: "
                       f"{f.fallback_position or 'none stated'}"
                       for f in pos.strongly_prefer)
    system = (
        "You are drafting a negotiation email from one party's counsel to the "
        "other side. Be concise and professional. State the required changes "
        "first, then the preferred ones. Do not disclose fallback positions in "
        "the email itself. Do not threaten. Return the email body only."
        + (" Write in French." if language == "fr" else "")
    )
    user = (
        f"Contract type: {analysis.contract_type}. Jurisdiction: "
        f"{analysis.province}. Our client acts as: {analysis.client_role}.\n"
        f"Tone: {tone}\n\n"
        f"REQUIRED CHANGES (non-negotiable, cite the statute where given):\n"
        f"{must or 'none'}\n\n"
        f"PREFERRED CHANGES:\n{strong or 'none'}\n"
    )
    return system, user
