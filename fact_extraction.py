# ══════════════════════════════════════════════════════════════
# FACT EXTRACTION
#
# Reads a contract ONCE and produces the facts every rule consumes.
# See contract_facts.py for why this layer exists.
#
# The labelling is where the value is. A bare date is useless; a
# date attributed to "completion" is an answer. Attribution is done
# by looking BACKWARD from the value to the nearest label, because
# contracts are written "the completion date shall be June 1", with
# the label before the value. Looking forward, which is what
# proximity windows did, is how a signature rule ended up
# attributed to the purchase price.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import re
from datetime import date

from contract_facts import (
    BlankFact, Clause, ContractFacts, DateFact, DefinedTerm, DurationFact,
    MoneyFact, Span, normalise,
)

# ══════════════════════════════════════════════════════════════
# Labels — the vocabulary that turns a value into an answer
#
# Each label lists the phrases that introduce it. Order matters
# only in that longer phrases are tried first, so "completion date"
# beats a bare "date".
# ══════════════════════════════════════════════════════════════
LABELS = {
    "purchase_price": ("purchase price", "the price of", "contract price",
                       "total price", "total amount payable",
                       "sale price"),
    "deposit": ("deposit",),
    "balance": ("balance due", "balance of the purchase price"),
    "rent": ("monthly rent", "base rent", "rent of", "rent shall be",
             "annual rent"),
    "salary": ("annual salary", "base salary", "salary of",
               "compensation of"),
    # A vocabulary gap is now a one-line fix in one place. Before the
    # fact layer, "completed on or before" versus "shall be completed"
    # would have been a separate miss in every rule that cared about
    # the completion date.
    "completion": ("completion date", "closing date", "date of completion",
                   "shall be completed", "completed on or before",
                   "to be completed", "completion of this transaction",
                   "transaction shall be completed"),
    "irrevocable": ("irrevocable", "open for acceptance"),
    "requisition": ("requisition date", "requisition", "title search"),
    "occupancy": ("occupancy date", "interim occupancy", "date of occupancy"),
    "commencement": ("commencement date", "commencing on", "shall commence",
                     "start date", "tenancy begins"),
    "expiry": ("expiry date", "expires on", "ending on", "terminates on"),
    "condition_deadline": ("conditional upon", "condition precedent",
                           "subject to the buyer", "subject to the purchaser",
                           "waive this condition", "fulfil this condition",
                           "fulfill this condition"),
    "notice_period": ("notice of termination", "days notice", "days' notice",
                      "written notice", "notice period"),
    "interest_rate": ("interest rate", "interest at", "per annum"),
    "liability_cap": ("aggregate liability", "liability shall not exceed",
                      "limitation of liability", "cap on liability"),
    "agreement_date": ("agreement dated", "dated this", "made as of",
                       "this agreement is dated"),
    "cooling_off": ("rescind", "rescission", "cooling-off", "cancel this"),
    "holdback": ("holdback",),
    "vacation": ("vacation pay", "vacation entitlement", "weeks of vacation"),
    "probation": ("probation", "probationary period"),
    "term_length": ("term of this agreement", "for a period of",
                    "initial term"),
}

# How far back from a value to look for a label.
_LABEL_LOOKBACK = 160
# And a shorter forward reach, for "the deposit is $50,000" style
# and for printed forms that put the label after the field.
_LABEL_LOOKAHEAD = 90
# Backward matches are preferred, but only by this much. A label 100
# characters behind should not beat one 40 characters ahead.
_BACKWARD_BIAS = 0.6

# A real sentence end, for confining a forward label to its own
# sentence. Deliberately NOT a bare newline — that is line wrapping,
# and cutting there loses "being the requisition date" written on
# the following line. Deliberately NOT a bare period either: a
# printed form's dotted leader ("20..........") is full of them, and
# cutting there loses the "(Requisition Date)" label that follows.
_SENTENCE_END_RE = re.compile(r"(?<!\.)\.\s+(?=[a-z0-9\(])", re.I)


def _label_at(text_low: str, position: int) -> str:
    """Which term does the value at this position belong to?

    Labels usually precede values — "the completion date shall be
    June 1" — so a backward match is preferred. But not
    unconditionally: on a printed form the label often follows, as in
    "the 27 day of ......., 20...... (Requisition Date)", and
    backward-always picked up whatever clause happened to end nearby.
    So both directions are measured and the nearest wins, with a
    modest bias toward backward to keep the ordinary case right.
    """
    back_from = max(0, position - _LABEL_LOOKBACK)
    behind = text_low[back_from:position]

    # A forward label only counts inside the SAME sentence. "being
    # the requisition date" describes the value in front of it; the
    # heading of the NEXT clause does not. Without this the
    # irrevocable date in one clause was labelled from the
    # completion clause that followed it, and the arithmetic then
    # compared the wrong two dates.
    ahead = text_low[position:position + _LABEL_LOOKAHEAD]
    cut = _SENTENCE_END_RE.search(ahead)
    if cut:
        ahead = ahead[:cut.start()]

    best_label, best_score = "", float("inf")

    for label, phrases in LABELS.items():
        for phrase in phrases:
            idx = behind.rfind(phrase)
            if idx >= 0:
                score = (len(behind) - idx) * _BACKWARD_BIAS
                if score < best_score:
                    best_label, best_score = label, score

    for label, phrases in LABELS.items():
        for phrase in phrases:
            idx = ahead.find(phrase)
            if idx >= 0 and idx < best_score:
                best_label, best_score = label, float(idx)

    return best_label


def _quote(text: str, start: int, end: int, pad: int = 90) -> str:
    a = max(0, start - pad)
    b = min(len(text), end + pad)
    return " ".join(text[a:b].split())


# ══════════════════════════════════════════════════════════════
# Money
# ══════════════════════════════════════════════════════════════
# The amount may contain digits, commas, and the space or
# non-breaking space Canadian French uses as a thousands separator —
# but NOT a newline or tab. Allowing generic \s let the pattern run
# "$500" straight into the next line and produce "500\n13", which
# then failed to parse and silently dropped the figure. Found by the
# first table fixture: a liability cap in a schedule sits at the end
# of a row, so the character after it is always a line break.
_MONEY_RE = re.compile(
    r"(?:\(\s*(?:cdn|cad|usd)?\s*\$\s*\)|\$|cdn\s*\$?|cad\s*\$?|"
    r"usd\s*\$?)[ \u00a0]{0,3}"
    r"([\d][\d,\u00a0 ]{0,15}(?:\.\d{2})?)", re.I)


# Canadian French puts the currency marker AFTER the figure:
# "50 000 $". A pattern that only looks for a leading marker reads
# nothing at all there, which would have quietly hollowed out the
# bilingual feature — a French lease would have had no amounts.
_MONEY_TRAILING_RE = re.compile(
    r"\b([\d][\d,\u00a0 ]{0,15}(?:[.,]\d{2})?)\s?(?:\$|cad\b|usd\b)", re.I)


def _to_amount(raw: str):
    """Parse a figure written in either convention.

    English: 1,250,000.00   French: 1 250 000,00
    The last separator decides which is the decimal mark.
    """
    raw = raw.strip().rstrip(",\u00a0 ")
    if not raw:
        return None
    if re.search(r",\d{2}$", raw) and "." not in raw:
        raw = raw[:-3] + "." + raw[-2:]          # French decimal comma
    raw = re.sub(r"[,\u00a0 ]", "", raw).rstrip(".")
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def extract_money(text: str) -> list:
    out = []
    seen = set()
    low = text.lower()

    for pattern in (_MONEY_RE, _MONEY_TRAILING_RE):
        for m in pattern.finditer(text):
            amount = _to_amount(m.group(1))
            if not amount:
                continue
            key = (round(amount, 2), m.start() // 4)
            if key in seen:
                continue
            seen.add(key)
            out.append(MoneyFact(
                amount=amount,
                currency="USD" if "usd" in m.group(0).lower() else "CAD",
                label=_label_at(low, m.start()),
                span=Span(m.start(), m.end(),
                          _quote(text, m.start(), m.end())),
            ))
    out.sort(key=lambda f: f.span.start)
    return out


# ══════════════════════════════════════════════════════════════
# Dates
# ══════════════════════════════════════════════════════════════
_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
    "june": 6, "july": 7, "august": 8, "september": 9, "october": 10,
    "november": 11, "december": 12, "jan": 1, "feb": 2, "mar": 3,
    "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9,
    "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_ALT = "|".join(sorted(_MONTHS, key=len, reverse=True))

_DATE_PATTERNS = (
    # 30th day of September, 2026 — and the OREA split-year form,
    # where the form prints "20" and the year is written after it:
    # "25th day of April 20 17".
    re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+day\s+of\s+({_MONTH_ALT})"
               rf",?\s+20\s+(\d{{2}})\b", re.I),
    re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+day\s+of\s+({_MONTH_ALT})"
               rf",?\s+(\d{{4}})\b", re.I),
    # September 30, 2026
    re.compile(rf"\b({_MONTH_ALT})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})",
               re.I),
    # 30 September 2026
    re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_ALT}),?\s+(\d{{4}})",
               re.I),
    # 2026-09-30
    re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"),
)


def _build_date(kind: int, groups) -> date:
    try:
        if kind in (0, 1):
            day, month, year = groups
            year = int(year)
            year = year + 2000 if year < 100 else year
            return date(year, _MONTHS[month.lower()], int(day))
        if kind == 2:
            month, day, year = groups
            return date(int(year), _MONTHS[month.lower()], int(day))
        if kind == 3:
            day, month, year = groups
            return date(int(year), _MONTHS[month.lower()], int(day))
        y, m, d = groups
        return date(int(y), int(m), int(d))
    except (ValueError, KeyError):
        return None


# "the 27 day of .........., 20........" — day written, month and
# year left blank. On a printed form this is the commonest way a
# date goes wrong, and it is invisible to both a date parser (which
# finds no date) and a blank checker (which finds one dotted line
# among forty).
_PARTIAL_DATE_RE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+day\s+of\s*"
    r"(?:\.{2,}|_{2,}|\s)*[,]?\s*"
    r"(?:20\s*(?:\.{2,}|_{2,})|\.{2,}|_{2,})", re.I)


def extract_partial_dates(text: str) -> list:
    """Date fields left half-filled. Returns DateFacts with no value,
    which is what tells a rule the field exists but is incomplete."""
    out = []
    low = text.lower()
    for m in _PARTIAL_DATE_RE.finditer(text):
        out.append(DateFact(
            value=None,
            label=_label_at(low, m.start()),
            raw=" ".join(m.group(0).split())[:80],
            span=Span(m.start(), m.end(), _quote(text, m.start(), m.end())),
        ))
    return out


def extract_dates(text: str) -> list:
    out = []
    low = text.lower()
    seen = set()
    for kind, pattern in enumerate(_DATE_PATTERNS):
        for m in pattern.finditer(text):
            value = _build_date(kind, m.groups())
            if value is None or m.start() in seen:
                continue
            seen.add(m.start())
            out.append(DateFact(
                value=value,
                label=_label_at(low, m.start()),
                raw=m.group(0),
                span=Span(m.start(), m.end(), _quote(text, m.start(), m.end())),
            ))
    out.sort(key=lambda d: d.span.start)
    return out


# ══════════════════════════════════════════════════════════════
# Durations — the fix for "24 hours" versus "5 days"
# ══════════════════════════════════════════════════════════════
_DURATION_RE = re.compile(
    r"\b(\d{1,4})\s*(?:\(\d{1,4}\)\s*)?"
    r"(business\s+|banking\s+|calendar\s+|working\s+)?"
    r"(hours?|days?|weeks?|months?|years?)\b", re.I)

# "the 28 day of April" is a date, not a period of 28 days. Every
# executed OREA form is written that way, and read as a duration it
# invents deadlines that are not in the document — the worst kind of
# false fact, because a rule looking for a missing deadline then
# finds one.
_DAY_OF_MONTH_RE = re.compile(
    rf"\bdays?\s+of\s+(?:{_MONTH_ALT}|\.{{2,}}|_{{2,}}|\s*20)", re.I)

_UNIT_HOURS = {"hour": 1, "day": 24, "week": 168, "month": 730,
               "year": 8760}


def extract_durations(text: str) -> list:
    """Every period, converted to hours.

    A deposit due in 24 hours and one due in 5 days are the same kind
    of fact. Before this, they were two unrelated patterns and one of
    them was missing, so a deposit with a tight deadline was reported
    as having none.
    """
    out = []
    normalised = normalise(text)
    low = normalised.lower()
    for m in _DURATION_RE.finditer(normalised):
        try:
            quantity = float(m.group(1))
        except (TypeError, ValueError):
            continue
        # Reject a day-of-month before it becomes a duration.
        if _DAY_OF_MONTH_RE.match(normalised[m.end() - len(m.group(3)):]):
            continue
        modifier = (m.group(2) or "").strip().lower()
        unit_word = m.group(3).lower().rstrip("s")
        hours = quantity * _UNIT_HOURS.get(unit_word, 0)
        if not hours:
            continue
        out.append(DurationFact(
            hours=hours,
            unit=f"{modifier} {unit_word}s".strip(),
            quantity=quantity,
            business_days=modifier in ("business", "banking", "working"),
            label=_label_at(low, m.start()),
            span=Span(m.start(), m.end(),
                      _quote(normalised, m.start(), m.end())),
        ))
    return out


# ══════════════════════════════════════════════════════════════
# Defined terms
# ══════════════════════════════════════════════════════════════
_DEFINITION_RE = re.compile(
    r'\((?:the|a|an)?\s*"([^"]{2,60})"\)|'
    r"\((?:the|a|an)?\s*\u201c([^\u201d]{2,60})\u201d\)")


def extract_defined_terms(text: str) -> list:
    """Terms the document defines, and where they are referred to again.

    This is the fact that stops a later reference being read as the
    term appearing again with nothing beside it. A stated completion
    date was reported blank because `(the "Completion Date")` was
    counted as a second, empty mention.
    """
    terms = {}
    for m in _DEFINITION_RE.finditer(text):
        name = (m.group(1) or m.group(2) or "").strip()
        if not name:
            continue
        key = name.lower()
        if key in terms:
            continue
        terms[key] = DefinedTerm(
            name=name,
            definition_span=Span(m.start(), m.end(),
                                 _quote(text, m.start(), m.end())),
        )

    low = text.lower()
    for key, term in terms.items():
        for m in re.finditer(re.escape(key), low):
            if m.start() == term.definition_span.start:
                continue
            if abs(m.start() - term.definition_span.start) < 5:
                continue
            term.reference_spans.append(Span(m.start(), m.end()))
    return list(terms.values())


# ══════════════════════════════════════════════════════════════
# Clauses
# ══════════════════════════════════════════════════════════════
_CLAUSE_RE = re.compile(
    r"(?m)^\s*(\d{1,2}(?:\.\d{1,2})*)[.)]?\s+([A-Z][^\n]{0,80})")


def extract_clauses(text: str) -> list:
    out = []
    matches = list(_CLAUSE_RE.finditer(text))
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        heading = m.group(2).strip()
        out.append(Clause(
            number=m.group(1),
            heading=heading[:80],
            text=text[start:end],
            span=Span(start, end),
        ))
    return out


# ══════════════════════════════════════════════════════════════
# Blanks and the signature zone
# ══════════════════════════════════════════════════════════════
_BLANK_PATTERNS = (
    ("underscore", re.compile(r"_{3,}")),
    ("dots", re.compile(r"\.{5,}")),
    ("placeholder", re.compile(r"\[[A-Z][A-Z \t/&'()-]{2,60}\]")),
    ("placeholder", re.compile(r"<[^>]{2,40}>")),
    ("tbd", re.compile(r"\bTBD\b|\bT\.B\.D\.", re.I)),
    ("tbd", re.compile(r"\bto be (?:determined|advised|confirmed|agreed)\b",
                       re.I)),
)

_SIGNATURE_MARKERS = re.compile(
    r"in\s+witness\s+whereof|signature|signed\s+(?:by|this)|per:|"
    r"vendor\s*\)|purchaser\s*\)|witness|solicitor", re.I)


def find_signature_zone(text: str) -> int:
    """Where the operative document ends and signatures begin.

    Everything after this point is execution apparatus. Underscore
    rules there are drawn lines, not unfilled terms — counting them
    made a completed agreement report four blanks.
    """
    if not text:
        return -1
    tail_start = int(len(text) * 0.55)
    m = _SIGNATURE_MARKERS.search(text, tail_start)
    if m:
        line_start = text.rfind("\n", 0, m.start())
        return line_start if line_start != -1 else m.start()
    return -1


def extract_blanks(text: str, signature_zone: int = -1) -> list:
    out = []
    for kind, pattern in _BLANK_PATTERNS:
        for m in pattern.finditer(text):
            in_sig = signature_zone != -1 and m.start() >= signature_zone
            if not in_sig and kind == "underscore":
                # A line of nothing but underscores is a drawn rule
                # wherever it appears. A genuine blank sits
                # mid-sentence with words either side.
                line_start = text.rfind("\n", 0, m.start()) + 1
                line_end = text.find("\n", m.end())
                line = text[line_start:line_end if line_end != -1 else len(text)]
                if line.strip() and not line.strip("_ \t|"):
                    in_sig = True
            out.append(BlankFact(
                kind=kind, in_signature_block=in_sig,
                span=Span(m.start(), m.end(),
                          _quote(text, m.start(), m.end(), pad=60)),
            ))
    out.sort(key=lambda b: b.span.start)
    return out


# ══════════════════════════════════════════════════════════════
# One pass
# ══════════════════════════════════════════════════════════════
def extract(text: str, structure=None) -> ContractFacts:
    """Read the document once. Never raises.

    `structure` is the host's own topology when Word supplied it.
    Where present it is authoritative for clause boundaries, and
    every fact gains a locator so the pane can select the clause
    rather than search for a quote.
    """
    text = text or ""
    facts = ContractFacts(text=text, normalised=normalise(text))
    if not text.strip():
        return facts

    for name, fn in (("money", extract_money),
                     ("dates", extract_dates),
                     ("partial_dates", extract_partial_dates),
                     ("durations", extract_durations),
                     ("defined_terms", extract_defined_terms),
                     ("clauses", extract_clauses)):
        try:
            setattr(facts, name, fn(text))
        except Exception:                 # a defeated parser yields
            setattr(facts, name, [])      # fewer facts, not a crash

    try:
        facts.signature_zone = find_signature_zone(text)
        facts.blanks = extract_blanks(text, facts.signature_zone)
    except Exception:
        facts.signature_zone = -1
        facts.blanks = []

    # Word's structure wins over the numbering parser. The parser is
    # kept for grouping, but it no longer decides where a clause
    # begins in a document the host has already described.
    if structure is not None:
        try:
            _apply_structure(facts, structure)
        except Exception:
            pass

    return facts


def _apply_structure(facts, structure):
    """Replace inferred clause spans with the host's, and give every
    fact a locator."""
    from contract_facts import Clause, Span

    if structure.clauses:
        facts.clauses = [
            Clause(number=c.number, heading=c.heading,
                   text=structure.text[c.start:c.end],
                   span=Span(c.start, c.end))
            for c in structure.clauses
        ]

    for group in (facts.money, facts.dates, facts.durations, facts.blanks):
        for fact in group:
            fact.span.locator = structure.locate(fact.span.start)
