# ══════════════════════════════════════════════════════════════
# BILINGUAL LAYER — English / French
#
# Two distinct capabilities, kept separate on purpose:
#
#   1. FRENCH OUTPUT. Analysis, advisories and drafting rendered in
#      French. Useful for federally regulated work and bilingual
#      practices anywhere in Canada.
#
#   2. BILINGUAL EQUIVALENCE CHECKING. Given the English and French
#      versions of the same agreement, find clauses where the two
#      say substantively different things. Nobody in this market
#      sells this and it is a genuine Canadian capability.
#
# WHAT THIS IS NOT: Quebec statutory coverage. Quebec is a civil law
# jurisdiction and the rule engine has no Civil Code pack. Rendering
# output in French does not make the analysis Quebec-competent, and
# the disclosure below must be surfaced wherever French is offered
# so we do not repeat the overselling this product was cleaned up
# from. Remove it only when a CCQ rule pack exists and is tested.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from core_schema import (
    ContractAnalysis, Finding, KIND_RISK,
    RISK_CRITICAL, RISK_HIGH, RISK_MODERATE,
    PROV_INFERRED, PROV_DETERMINISTIC, CONF_HIGH, CONF_MEDIUM,
)

SUPPORTED = ("en", "fr")

QUEBEC_DISCLOSURE_EN = (
    "French output is a language capability, not a jurisdictional one. "
    "ContractShield's statutory engine covers Ontario and federal law. "
    "It does not analyse the Civil Code of Québec or Quebec consumer "
    "legislation. Do not rely on this output for Quebec-governed contracts."
)

QUEBEC_DISCLOSURE_FR = (
    "La sortie en français est une capacité linguistique et non "
    "juridictionnelle. Le moteur légal de ContractShield couvre le droit de "
    "l'Ontario et le droit fédéral canadien. Il n'analyse pas le Code civil "
    "du Québec ni la "
    "législation québécoise sur la protection du consommateur. Ne vous fiez "
    "pas à cette analyse pour un contrat régi par le droit québécois."
)


def disclosure(language: str = "en") -> str:
    return QUEBEC_DISCLOSURE_FR if language == "fr" else QUEBEC_DISCLOSURE_EN


# ══════════════════════════════════════════════════════════════
# 1. French output
# ══════════════════════════════════════════════════════════════
# Fields worth translating. Identifiers, authorities and statute
# citations stay in their canonical form so nothing downstream
# breaks on a translated key and so "RTA s.105" stays citable.
_TRANSLATABLE = ("finding", "rationale", "business_consequence",
                 "recommended_position", "alternative_language",
                 "fallback_position", "clause_label")


def build_translation_prompt(analysis: ContractAnalysis,
                             target: str = "fr") -> tuple:
    import json
    payload = []
    for f in analysis.sorted_findings():
        payload.append({"id": f.finding_id,
                        **{k: getattr(f, k) for k in _TRANSLATABLE
                           if getattr(f, k)}})
    system = (
        "You are a Canadian legal translator. Translate the supplied contract "
        "analysis fields into French using Canadian legal French, not European "
        "French. Keep statute names, section numbers and defined terms in their "
        "original form. Return ONLY a JSON array of objects with the same 'id' "
        "and the same keys, values translated. No commentary."
    )
    user = json.dumps(payload, ensure_ascii=False)[:100000]
    return system, user


def apply_translations(analysis: ContractAnalysis, translated: list,
                       target: str = "fr") -> ContractAnalysis:
    """Attach translations without destroying the source language.

    Both versions are kept on the finding so a bilingual practice can
    render either, and so equivalence checking has something to
    compare against later.
    """
    index = {t.get("id"): t for t in (translated or []) if isinstance(t, dict)}
    for f in analysis.findings:
        t = index.get(f.finding_id)
        if not t:
            continue
        f.translations[target] = {k: v for k, v in t.items()
                                  if k in _TRANSLATABLE and v}
    analysis.meta["translated_to"] = target
    analysis.meta["quebec_disclosure"] = disclosure(target)
    return analysis


def view(f: Finding, language: str = "en") -> dict:
    """Render a finding in the requested language, falling back to source."""
    base = {k: getattr(f, k) for k in _TRANSLATABLE}
    if language != f.language and language in f.translations:
        base.update({k: v for k, v in f.translations[language].items() if v})
    base["authority"] = f.authority
    base["provenance"] = f.provenance
    base["risk"] = f.risk
    return base


# ══════════════════════════════════════════════════════════════
# 2. Bilingual equivalence checking
# ══════════════════════════════════════════════════════════════
_CLAUSE_SPLIT = re.compile(r"(?m)^\s*(?:\d+(?:\.\d+)*)[.)]?\s+")

# Numbers, money and durations must survive translation unchanged.
# A French clause saying "soixante jours" where the English says
# thirty is the exact failure this checker exists to catch, and it
# is found locally with no model call.
_NUM_RE   = re.compile(r"\b\d[\d,]*(?:\.\d+)?\b")
_MONEY_RE = re.compile(r"[$€]\s?\d[\d,]*(?:\.\d+)?|\b\d[\d,]*\s?(?:CAD|USD|\$)")
_PCT_RE   = re.compile(r"\b\d+(?:\.\d+)?\s?%")

# "un"/"une" and "one" are omitted deliberately: they are articles far
# more often than numbers, and a false NUMERIC divergence on every
# clause containing "un préavis" would train the user to ignore the
# checker entirely.
_FR_NUM_WORDS = {
    "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
    "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "quinze": 15, "vingt": 20,
    "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60,
    "quatre-vingt-dix": 90, "cent": 100, "trois cent soixante-cinq": 365,
}
_EN_NUM_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fifteen": 15,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "ninety": 90, "hundred": 100,
}


def split_clauses(text: str) -> list:
    """Split an agreement into numbered clauses. Falls back to paragraphs."""
    parts = _CLAUSE_SPLIT.split(text or "")
    parts = [p.strip() for p in parts if p and p.strip()]
    if len(parts) < 2:
        parts = [p.strip() for p in re.split(r"\n\s*\n", text or "")
                 if p.strip()]
    return parts


def _canonical_numbers(text: str) -> str:
    """Normalise number formatting before comparing across languages.

    Canadian French writes fifty thousand as "50 000 $" with a space
    (often non-breaking) as the thousands separator and a comma as the
    decimal mark. Read naively that becomes 50 and 0, which then
    disagrees with the English 50,000 on every single money clause.
    """
    t = (text or "").replace("\u00a0", " ").replace("\u202f", " ")
    # digit-space-digitgroup → join (50 000 → 50000)
    prev = None
    while prev != t:
        prev = t
        t = re.sub(r"(?<=\d) (?=\d{3}\b)", "", t)
    # French decimal comma between digits → point
    t = re.sub(r"(?<=\d),(?=\d{1,2}\b)", ".", t)
    return t


def _numeric_profile(text: str, language: str) -> set:
    low = _canonical_numbers(text).lower()
    vals = set()
    for m in _NUM_RE.findall(low):
        try:
            vals.add(float(m.replace(",", "")))
        except ValueError:
            pass
    words = _FR_NUM_WORDS if language == "fr" else _EN_NUM_WORDS
    for w, v in words.items():
        if re.search(r"\b" + re.escape(w) + r"\b", low):
            vals.add(float(v))
    return vals


@dataclass
class Divergence:
    clause_index: int = 0
    en_text: str = ""
    fr_text: str = ""
    kind: str = ""          # NUMERIC | LENGTH | MISSING | SEMANTIC
    detail: str = ""
    severity: str = RISK_HIGH

    def to_dict(self):
        return {"clause_index": self.clause_index, "kind": self.kind,
                "detail": self.detail, "severity": self.severity,
                "en": self.en_text[:400], "fr": self.fr_text[:400]}


@dataclass
class EquivalenceReport:
    divergences: list = field(default_factory=list)
    en_clause_count: int = 0
    fr_clause_count: int = 0
    checked: int = 0

    def to_dict(self):
        return {"en_clause_count": self.en_clause_count,
                "fr_clause_count": self.fr_clause_count,
                "checked": self.checked,
                "divergences": [d.to_dict() for d in self.divergences]}


def check_equivalence(en_text: str, fr_text: str) -> EquivalenceReport:
    """Local, zero-token comparison of the two language versions.

    Catches the divergences that actually cause litigation: a number
    that changed, a clause present in one version and absent from the
    other, a materially shorter clause. Semantic drift needs a model
    and is handled by build_semantic_check_prompt below.
    """
    en_clauses = split_clauses(en_text)
    fr_clauses = split_clauses(fr_text)
    rep = EquivalenceReport(en_clause_count=len(en_clauses),
                            fr_clause_count=len(fr_clauses))

    if len(en_clauses) != len(fr_clauses):
        rep.divergences.append(Divergence(
            clause_index=-1, kind="MISSING",
            detail=(f"The English version has {len(en_clauses)} clauses and "
                    f"the French version has {len(fr_clauses)}. One version "
                    f"contains material the other does not."),
            severity=RISK_CRITICAL))

    for i, (en_c, fr_c) in enumerate(zip(en_clauses, fr_clauses), start=1):
        rep.checked += 1
        en_nums = _numeric_profile(en_c, "en")
        fr_nums = _numeric_profile(fr_c, "fr")
        only_en = en_nums - fr_nums
        only_fr = fr_nums - en_nums
        if only_en or only_fr:
            rep.divergences.append(Divergence(
                clause_index=i, en_text=en_c, fr_text=fr_c, kind="NUMERIC",
                detail=(f"Numbers do not match. English only: "
                        f"{sorted(only_en) or 'none'}. French only: "
                        f"{sorted(only_fr) or 'none'}. Amounts, durations and "
                        f"rates must be identical in both versions."),
                severity=RISK_CRITICAL))

        # Length ratio catches wholesale omission inside a clause.
        le, lf = len(en_c), len(fr_c)
        if le > 120 and lf > 0:
            # French runs ~15-20% longer than English as a rule, so we
            # only flag ratios well outside that band.
            ratio = lf / le
            if ratio < 0.65 or ratio > 1.9:
                rep.divergences.append(Divergence(
                    clause_index=i, en_text=en_c, fr_text=fr_c, kind="LENGTH",
                    detail=(f"Clause lengths differ by more than expected "
                            f"translation expansion (ratio {ratio:.2f}). One "
                            f"version may be missing a sentence."),
                    severity=RISK_MODERATE))
    return rep


def build_semantic_check_prompt(en_clauses: list, fr_clauses: list) -> tuple:
    import json
    pairs = [{"i": i + 1, "en": e[:2000], "fr": f[:2000]}
             for i, (e, f) in enumerate(zip(en_clauses, fr_clauses))]
    system = (
        "You are a bilingual Canadian legal reviewer. For each numbered pair, "
        "decide whether the English and French clauses create the same legal "
        "obligation. Ignore stylistic differences. Report only substantive "
        "divergence: different obligations, different parties bearing them, "
        "different conditions, different remedies. Return ONLY a JSON array of "
        "{\"i\": int, \"divergent\": bool, \"detail\": string}."
    )
    return system, json.dumps(pairs, ensure_ascii=False)[:100000]


def divergences_to_findings(rep: EquivalenceReport) -> list:
    """Equivalence problems become normal Findings, so they flow into
    the X-Ray, the report and the negotiation ladder like anything else."""
    out = []
    for d in rep.divergences:
        out.append(Finding(
            clause_key=f"bilingual_divergence_{d.clause_index}",
            clause_label=(f"Bilingual divergence, clause {d.clause_index}"
                          if d.clause_index > 0 else "Bilingual version mismatch"),
            kind=KIND_RISK,
            risk=d.severity,
            provenance=PROV_DETERMINISTIC if d.kind in ("NUMERIC", "LENGTH", "MISSING")
            else PROV_INFERRED,
            confidence=CONF_HIGH if d.kind == "NUMERIC" else CONF_MEDIUM,
            finding=d.detail,
            rationale=("Where an agreement exists in two language versions "
                       "without a governing-language clause, a substantive "
                       "difference between them is a live ambiguity that a "
                       "court may resolve against the drafter."),
            business_consequence=("The counterparty may rely on whichever "
                                  "version favours them."),
            recommended_position=("Align the two versions, and add a "
                                  "governing-language clause naming which "
                                  "version prevails."),
            source_module="bilingual",
        ).add_evidence(quote=(d.en_text or "")[:300],
                       section_ref=f"clause {d.clause_index} (EN)")
          .add_evidence(quote=(d.fr_text or "")[:300],
                        section_ref=f"clause {d.clause_index} (FR)"))
    return out


def diff_preview(en_clause: str, fr_clause: str, width: int = 100) -> str:
    """Human-readable side-by-side hint for the UI."""
    sm = difflib.SequenceMatcher(None, en_clause.split(), fr_clause.split())
    return (f"EN ({len(en_clause)} chars): {en_clause[:width]}...\n"
            f"FR ({len(fr_clause)} chars): {fr_clause[:width]}...\n"
            f"Token overlap: {sm.ratio():.0%}")
