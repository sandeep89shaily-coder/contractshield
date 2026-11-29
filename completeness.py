# ══════════════════════════════════════════════════════════════
# DOCUMENT COMPLETENESS
#
# Contracts arrive half-finished more often than anyone admits: a
# template with blank lines, a draft still carrying [SQUARE BRACKET]
# placeholders, a date left as TBD. Every rule pack in this product
# reasons about what a clause SAYS, so a blank says nothing and
# every rule stays silent. The document then reads as clean when it
# is simply unfilled, which is the most dangerous possible output.
#
# This runs on every contract type, before the type-specific rules,
# and it is deterministic: a blank is a fact about the text.
#
# The distinction that matters is WHERE the blank is. A blank in a
# notice address is untidy. A blank in the purchase price, the
# completion date or the deposit amount means there is no agreement
# on the term at all, and that is reported as its own finding.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import re

from core_schema import (
    Finding, KIND_RISK, PROV_DETERMINISTIC, CONF_HIGH,
    RISK_CRITICAL, RISK_HIGH, RISK_MODERATE,
)

# Ways a blank is written in practice. Underscore runs are the most
# common in Word templates; the others come from drafting styles and
# from PDFs converted to text.
_BLANK_PATTERNS = (
    re.compile(r"_{3,}"),                       # ______
    re.compile(r"\.{5,}"),                      # ......
    re.compile(r"\[\s*(?:insert|tbd|to be (?:determined|advised|confirmed))"
               r"[^\]]{0,60}\]", re.I),
    re.compile(r"\[[A-Z][A-Z \t/&'()-]{2,60}\]"),   # [SELLER NAME(S)]
    re.compile(r"\bTBD\b|\bT\.B\.D\.", re.I),
    re.compile(r"\bto be (?:determined|advised|confirmed|agreed)\b", re.I),
    re.compile(r"<[^>]{2,40}>"),                # <insert name>
)

# Terms where a blank means there is no agreement, not a typo. The
# label is what the user sees; the patterns locate the sentence.
_MATERIAL_TERMS = (
    ("the purchase price", RISK_CRITICAL, "money",
     (r"purchase\s+price", r"the\s+price\s+of", r"contract\s+price",
      r"total\s+(?:price|amount\s+payable)")),
    ("the deposit amount", RISK_CRITICAL, "money",
     (r"\bdeposit\b",)),
    ("the completion or closing date", RISK_CRITICAL, "date",
     (r"completion\s+date", r"closing\s+date", r"shall\s+be\s+completed")),
    ("the irrevocable date", RISK_HIGH, "date",
     (r"irrevocable", r"open\s+for\s+acceptance")),
    ("the requisition date", RISK_HIGH, "date",
     (r"requisition",)),
    ("a condition deadline", RISK_HIGH, "date",
     (r"conditional\s+upon", r"condition\s+precedent",
      r"subject\s+to\s+the\s+(?:buyer|purchaser)")),
    ("the parties' names", RISK_HIGH, "name",
     (r"between\b", r"\bthe\s+(?:vendor|seller)\b",
      r"\bthe\s+(?:buyer|purchaser)\b",
      r"\bthe\s+(?:landlord|tenant)\b", r"\bthe\s+(?:employer|employee)\b")),
    ("the property or premises", RISK_HIGH, "text",
     (r"municipally\s+known", r"the\s+property", r"the\s+premises",
      r"rental\s+unit")),
    ("the rent", RISK_CRITICAL, "money",
     (r"monthly\s+rent", r"\brent\s+of\b", r"base\s+rent")),
    ("the salary or compensation", RISK_HIGH, "money",
     (r"annual\s+salary", r"base\s+salary", r"compensation\s+of")),
    ("the term or duration", RISK_HIGH, "date",
     (r"term\s+of\s+(?:this|the)", r"commenc\w+\s+on",
      r"for\s+a\s+period\s+of")),
    ("the interest rate", RISK_HIGH, "number",
     (r"interest\s+(?:rate|at)", r"per\s+annum")),
    ("the governing law", RISK_MODERATE, "text",
     (r"governed\s+by\s+the\s+laws", r"governing\s+law")),
)

# Sentence window around a material term to search for a blank.
_WINDOW = 320

# Signature blocks are drawn with underscore rules. They are not
# unfilled terms, and counting them made a fully completed agreement
# report four blanks and two critical findings.
_SIGNATURE_CONTEXT = re.compile(
    r"signature|signed|witness|vendor\)|purchaser\)|per:|name\s*&|"
    r"solicitor|initial", re.I)
_SIGNATURE_WINDOW = 60

# What a filled value looks like. If one of these sits in the same
# window as the term, the term is filled and no blank elsewhere in
# the window changes that.
_VALUE_PATTERNS = {
    "money": re.compile(r"\$\s?\d[\d,]*(?:\.\d{2})?"),
    "date": re.compile(
        r"\b\d{1,2}(?:st|nd|rd|th)?\s+day\s+of\s+[a-z]+|"
        r"\b(?:january|february|march|april|may|june|july|august|september|"
        r"october|november|december)\s+\d{1,2}|\b\d{4}-\d{2}-\d{2}\b|"
        r"\b20\d{2}\b", re.I),
    "number": re.compile(r"\b\d+\b"),
    "name": re.compile(r"\b[A-Z][a-z]+\s+(?:[A-Z]\.\s*)?[A-Z][a-z]+\b"),
    "text": re.compile(r"[A-Za-z]{4,}"),
}

# Below this many blanks the document is being edited; above it, the
# document is a blank template and saying so once beats reporting
# forty separate gaps.
_TEMPLATE_THRESHOLD = 12


def _is_signature_rule(text: str, start: int, end: int) -> bool:
    """Is this underscore run a drawn rule rather than a gap?

    Two signals, and the first is the reliable one: a line containing
    nothing but underscores and spaces is a rule someone drew, and a
    genuine blank sits mid-sentence with words either side. Keying on
    nearby words alone was asymmetric — the second of two signature
    lines was skipped and the first was not, because only one of them
    had the word "Vendor" within reach.

    Counting these made a fully completed agreement report four
    blanks, two of them critical.
    """
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line = text[line_start:line_end if line_end != -1 else len(text)]
    if line.strip() and not line.strip("_ \t|"):
        return True

    left = text[max(0, start - _SIGNATURE_WINDOW):start]
    right = text[end:end + _SIGNATURE_WINDOW]
    return bool(_SIGNATURE_CONTEXT.search(left)
                or _SIGNATURE_CONTEXT.search(right))


def _blank_spans(text: str, skip_signatures: bool = True) -> list:
    spans = []
    for pattern in _BLANK_PATTERNS:
        for m in pattern.finditer(text):
            if skip_signatures and _is_signature_rule(text, m.start(), m.end()):
                continue
            spans.append((m.start(), m.end()))
    return sorted(set(spans))


def _has_value(window: str, value_kind: str) -> bool:
    """Does this window already contain a filled value for the term?"""
    pattern = _VALUE_PATTERNS.get(value_kind)
    if pattern is None:
        return False
    return bool(pattern.search(window))


def _sentence_around(text: str, index: int, width: int = 200) -> str:
    start = max(0, index - width)
    end = min(len(text), index + width)
    return " ".join(text[start:end].split())


# Terms the fact layer knows about, mapped to the labels it uses.
# Where it has found a value, that settles the question: two
# components disagreeing about whether a purchase price was stated
# is precisely what the fact layer exists to prevent.
_FACT_LABELS = {
    "the purchase price": "purchase_price",
    "the deposit amount": "deposit",
    "the completion or closing date": "completion",
    "the irrevocable date": "irrevocable",
    "the requisition date": "requisition",
    "the rent": "rent",
    "the salary or compensation": "salary",
    "the interest rate": "interest_rate",
}


def check(text: str, facts=None) -> list:
    """Findings for unfilled blanks. Deterministic and type-agnostic.

    `facts` is the document's ContractFacts. Where the fact layer has
    already read a value for a term, no blank is reported for it
    whatever else sits nearby.
    """
    if not text or not text.strip():
        return []

    spans = _blank_spans(text)
    if not spans:
        return []

    low = text.lower()
    out = []
    reported_positions = set()

    # ── Terms that have a gap and no value ───────────────────
    # The rule is "this term has no value", not "a blank is nearby".
    # A signature rule sitting inside the window used to be enough to
    # report a purchase price of $1,250,000.00 as blank, and text
    # recovered from a converted PDF's frames arrives out of reading
    # order, so proximity alone proves nothing at all.
    for label, risk, value_kind, patterns in _MATERIAL_TERMS:
        # The fact layer's answer wins where it has one.
        fact_label = _FACT_LABELS.get(label)
        if facts is not None and fact_label and facts.has_value_for(fact_label):
            continue

        hit = None
        filled_somewhere = False
        candidates = []

        for pat in patterns:
            for m in re.finditer(pat, low):
                window_start = m.start()
                window_end = min(len(text), m.end() + _WINDOW)
                window = text[window_start:window_end]

                if _has_value(window, value_kind):
                    filled_somewhere = True
                    continue

                for (bs, be) in spans:
                    if window_start <= bs < window_end:
                        candidates.append((m.start(), bs, be))
                        break

        # A term mentioned more than once only has to be filled ONCE.
        # "the Completion Date" appears again as a defined-term
        # reference with no date beside it, and that second mention
        # was being read as the term being blank.
        if filled_somewhere or not candidates:
            continue
        hit = candidates[0]

        _term_at, bs, be = hit
        reported_positions.add(bs)
        f = Finding(
            clause_key=f"blank_{re.sub(r'[^a-z]+', '_', label).strip('_')}"[:40],
            clause_label=f"Blank: {label}",
            kind=KIND_RISK,
            risk=risk,
            provenance=PROV_DETERMINISTIC,
            confidence=CONF_HIGH,
            finding=(f"{label.capitalize()} is left blank. Until it is filled "
                     f"in there is no agreement on this term, and no rule in "
                     f"the engine can assess a term that has not been "
                     f"stated."),
            rationale=("A blank is not a drafting preference. An agreement "
                       "silent on a material term may be unenforceable for "
                       "uncertainty, and every automated check of that term "
                       "will report nothing rather than reporting a problem."),
            business_consequence=("The document may read as clean simply "
                                  "because the term is missing."),
            recommended_position=f"Complete {label} before signature or review.",
            source_module="completeness",
        )
        f.add_evidence(quote=_sentence_around(text, bs), char_start=bs,
                       char_end=be)
        out.append(f)

    # ── Whole-document template state ────────────────────────
    if len(spans) >= _TEMPLATE_THRESHOLD:
        first = spans[0]
        out.append(Finding(
            clause_key="document_is_a_template",
            clause_label="Unexecuted template",
            kind=KIND_RISK,
            risk=RISK_HIGH,
            provenance=PROV_DETERMINISTIC,
            confidence=CONF_HIGH,
            finding=(f"{len(spans)} blanks or placeholders found. This appears "
                     f"to be a blank or partially completed template rather "
                     f"than an executed agreement."),
            rationale=("Every rule in this product reasons about what a clause "
                       "says. A blank says nothing, so the rules stay silent "
                       "and the document can read as clean when it is only "
                       "unfilled."),
            business_consequence=("Treat this review as a check of the "
                                  "template's structure, not of the deal."),
            recommended_position=("Review again once the document is "
                                  "completed."),
            source_module="completeness",
        ).add_evidence(quote=_sentence_around(text, first[0]),
                       char_start=first[0], char_end=first[1]))

    return out


def summary(text: str) -> dict:
    """Counts for the coverage panel. Signature rules excluded."""
    spans = _blank_spans(text or "")
    return {
        "blank_count": len(spans),
        "is_template": len(spans) >= _TEMPLATE_THRESHOLD,
    }
