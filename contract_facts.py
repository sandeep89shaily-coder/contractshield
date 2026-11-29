# ══════════════════════════════════════════════════════════════
# CONTRACT FACTS — the layer under every rule
#
# WHY THIS EXISTS
#
# Fifty-eight rules each did their own regex against raw document
# text. That guarantees a specific, repeating failure: a rule
# looking for one written form of a thing, and failing on a
# different written form of the same thing. On one real Ontario
# purchase agreement, four of six findings were wrong for exactly
# that reason:
#
#   • a deposit due "within 24 hours" was reported as having no
#     deadline, because the rule only knew days
#   • a condition with "five (5) business days" was reported as
#     having no deadline, because the digits sat inside brackets
#   • a purchase price of $1,250,000.00 was reported blank,
#     because a signature rule sat near the clause
#   • a completion date of September 30 was reported blank,
#     because the phrase appears again as a defined-term
#     reference with no date beside it
#
# Every one of those is the same bug wearing a different hat, and
# fixing them one at a time means finding the next four on the next
# document. The same two bugs had already been found and fixed
# separately in the employment pack, which is the proof that
# patching does not converge.
#
# WHAT THIS DOES INSTEAD
#
# The document is read ONCE into facts: money, dates attributed to
# their labels, durations normalised to a common unit, defined
# terms and their referents, clause boundaries, blanks, signature
# blocks. Rules then ask questions of the facts —
# "does the deposit have a delivery deadline?" — and get an answer,
# instead of matching seventeen patterns and hoping.
#
# The pattern is taken from BookKeepAI, where a frozen fact contract
# plus reconciliation against the document's own printed figures is
# what finally made the ledger correct. The analogue here is that a
# contract declares its own terms: (the "Completion Date") tells you
# a date was stated, and clause numbering tells you where a clause
# begins and ends.
#
# DESIGN RULES
#
#   1. Facts are DESCRIPTIVE. This module never decides whether
#      something is a problem. It reports what the document says.
#   2. Facts carry POSITION. Every fact knows where it came from, so
#      a finding built on it can quote and locate itself.
#   3. Extraction NEVER raises. A document that defeats a parser
#      yields fewer facts, not an exception.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

SCHEMA_VERSION = "1.0"


# ══════════════════════════════════════════════════════════════
# Normalisation — applied ONCE, before anything is read
# ══════════════════════════════════════════════════════════════
# Legal drafting spells a number and repeats it in brackets:
# "five (5) business days", "twenty-one (21) days". Read literally
# the digits sit inside parentheses a pattern does not expect. This
# defeated numeric rules in two separate packs before it was
# understood as one problem.
# ONE word before the bracket, hyphens allowed for "twenty-one (21)".
# Allowing a run of words was a real bug caught by the first fixture:
# the greedy form swallowed "this offer is conditional upon the
# Purchaser obtaining financing within five (5)" and replaced the
# whole phrase with "5", destroying the label the duration belonged
# to. Normalisation must change how a number is written and nothing
# else.
_WORD_PAREN_RE = re.compile(r"\b[a-z]+(?:-[a-z]+)*\s*\((\d{1,4})\)", re.I)

_WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "fourteen": 14, "fifteen": 15, "twenty": 20,
    "twenty-one": 21, "twenty-four": 24, "twenty-eight": 28,
    "thirty": 30, "forty": 40, "forty-five": 45, "sixty": 60,
    "ninety": 90, "hundred": 100, "one hundred": 100,
    "one hundred and twenty": 120, "three hundred and sixty-five": 365,
}
_WORD_NUM_RE = re.compile(
    r"\b(" + "|".join(sorted(_WORD_NUMBERS, key=len, reverse=True)) + r")\b",
    re.I)


def normalise(text: str) -> str:
    """Canonical form of the document, for reading only.

    Positions in the normalised text do not map back to the
    original, so facts keep their own quotes rather than offsets
    into this. Used where a rule needs to read a number.
    """
    if not text:
        return ""
    t = _WORD_PAREN_RE.sub(lambda m: m.group(1), text)
    t = _WORD_NUM_RE.sub(lambda m: str(_WORD_NUMBERS[m.group(1).lower()]), t)
    return t


# ══════════════════════════════════════════════════════════════
# Fact types
# ══════════════════════════════════════════════════════════════
@dataclass
class Span:
    start: int = 0
    end: int = 0
    quote: str = ""
    # The host's own pointer to this position: paragraph index, or
    # table/row/cell. Empty when the document did not come from Word.
    locator: dict = field(default_factory=dict)

    def to_dict(self):
        return {"start": self.start, "end": self.end, "quote": self.quote,
                "locator": self.locator}


@dataclass
class MoneyFact:
    amount: float = 0.0
    currency: str = "CAD"
    label: str = ""          # what the figure appears to be for
    span: Span = field(default_factory=Span)

    def to_dict(self):
        return {"amount": self.amount, "currency": self.currency,
                "label": self.label, "span": self.span.to_dict()}


@dataclass
class DateFact:
    value: date = None
    label: str = ""          # the term this date belongs to
    raw: str = ""
    span: Span = field(default_factory=Span)

    def to_dict(self):
        return {"value": self.value.isoformat() if self.value else None,
                "label": self.label, "raw": self.raw,
                "span": self.span.to_dict()}


@dataclass
class DurationFact:
    """A period, normalised to hours so forms are comparable.

    "24 hours", "5 business days" and "one week" are the same kind of
    thing and were three unrelated patterns before this existed.
    """
    hours: float = 0.0
    unit: str = ""           # as written: hours, days, business days...
    quantity: float = 0.0
    business_days: bool = False
    label: str = ""
    span: Span = field(default_factory=Span)

    @property
    def days(self) -> float:
        return self.hours / 24.0

    def to_dict(self):
        return {"hours": self.hours, "days": round(self.days, 2),
                "unit": self.unit, "quantity": self.quantity,
                "business_days": self.business_days, "label": self.label,
                "span": self.span.to_dict()}


@dataclass
class DefinedTerm:
    """A term the document defines, e.g. (the "Completion Date").

    Knowing which mentions are DEFINITIONS and which are REFERENCES
    is what stops a later reference being read as the term appearing
    a second time with no value beside it — the bug that reported a
    stated completion date as blank.
    """
    name: str = ""
    definition_span: Span = field(default_factory=Span)
    reference_spans: list = field(default_factory=list)

    def to_dict(self):
        return {"name": self.name,
                "definition": self.definition_span.to_dict(),
                "references": len(self.reference_spans)}


@dataclass
class Clause:
    number: str = ""
    heading: str = ""
    text: str = ""
    span: Span = field(default_factory=Span)

    def to_dict(self):
        return {"number": self.number, "heading": self.heading,
                "chars": len(self.text), "span": self.span.to_dict()}


@dataclass
class BlankFact:
    kind: str = ""           # underscore | placeholder | tbd
    in_signature_block: bool = False
    span: Span = field(default_factory=Span)

    def to_dict(self):
        return {"kind": self.kind,
                "in_signature_block": self.in_signature_block,
                "span": self.span.to_dict()}


# ══════════════════════════════════════════════════════════════
# The document's facts
# ══════════════════════════════════════════════════════════════
@dataclass
class ContractFacts:
    text: str = ""
    normalised: str = ""
    money: list = field(default_factory=list)
    dates: list = field(default_factory=list)
    # Date fields with the day written and the month or year left
    # blank. Carried separately because they are neither a date nor
    # simply a blank: the field exists and is unusable.
    partial_dates: list = field(default_factory=list)
    durations: list = field(default_factory=list)
    defined_terms: list = field(default_factory=list)
    clauses: list = field(default_factory=list)
    blanks: list = field(default_factory=list)
    signature_zone: int = -1     # char offset where signatures begin
    schema_version: str = SCHEMA_VERSION

    # ── the questions rules actually ask ─────────────────────
    def money_for(self, *labels) -> list:
        want = {l.lower() for l in labels}
        return [m for m in self.money if m.label.lower() in want]

    def partial_date_for(self, *labels):
        want = {l.lower() for l in labels}
        for d in self.partial_dates:
            if d.label.lower() in want:
                return d
        return None

    def date_for(self, *labels):
        want = {l.lower() for l in labels}
        for d in self.dates:
            if d.label.lower() in want:
                return d
        return None

    def duration_near(self, *labels):
        want = {l.lower() for l in labels}
        for d in self.durations:
            if d.label.lower() in want:
                return d
        return None

    def has_value_for(self, label: str) -> bool:
        """Is this term stated anywhere with an actual value?

        A term filled at ANY mention is filled. Judging it on the
        mention that happened to have nothing beside it is what
        reported a stated purchase price as blank.
        """
        label = label.lower()
        if any(m.label.lower() == label for m in self.money):
            return True
        if any(d.label.lower() == label for d in self.dates):
            return True
        return any(t.name.lower() == label for t in self.defined_terms)

    def is_defined(self, name: str) -> bool:
        name = name.lower()
        return any(t.name.lower() == name for t in self.defined_terms)

    def real_blanks(self) -> list:
        """Blanks that are gaps, not drawn signature rules."""
        return [b for b in self.blanks if not b.in_signature_block]

    def clause_containing(self, position: int):
        for c in self.clauses:
            if c.span.start <= position < c.span.end:
                return c
        return None

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "chars": len(self.text),
            "money": [m.to_dict() for m in self.money],
            "dates": [d.to_dict() for d in self.dates],
            "durations": [d.to_dict() for d in self.durations],
            "defined_terms": [t.to_dict() for t in self.defined_terms],
            "clauses": [c.to_dict() for c in self.clauses],
            "blanks": [b.to_dict() for b in self.real_blanks()],
            "counts": self.counts(),
        }

    def counts(self) -> dict:
        return {"money": len(self.money), "dates": len(self.dates),
                "partial_dates": len(self.partial_dates),
                "durations": len(self.durations),
                "defined_terms": len(self.defined_terms),
                "clauses": len(self.clauses),
                "blanks": len(self.real_blanks())}
