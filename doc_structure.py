# ══════════════════════════════════════════════════════════════
# DOCUMENT STRUCTURE
#
# Word already knows where every paragraph, table, row and cell
# begins and ends. It gets that from the file. Until now the pane
# flattened all of it into one string and the fact layer re-derived
# clause boundaries by regex on numbering — inferring, from text,
# something the host had already told us.
#
# That inference is the weakest part of the fact layer, and it is
# worst exactly where documents are hardest: a converted PDF whose
# frames arrive out of reading order, and any contract that puts its
# commercial terms in a table.
#
# TABLES MATTER MORE THAN THEY LOOK
#
# Liability caps, payment schedules, service levels, insurance
# requirements and definitions are routinely in tables. Flattened to
# a string, a table becomes a run of fragments with no relationship
# to each other, and a rule reading "backward to the nearest label"
# finds whatever cell happened to serialise before it. Structure
# turns that from a guess into a lookup.
#
# WHAT THIS BUYS BEYOND ACCURACY
#
# A finding that knows its paragraph index can be pointed at. The
# pane can select the actual clause in the document rather than
# searching for a quoted sentence and hoping the quote survived
# extraction. That is the difference between "Find in document"
# usually working and always working.
#
# PRECEDENCE, deliberately:
#   1. Word structure      — authoritative, comes from the file
#   2. Numbering / regex   — semantic grouping within that structure
#   3. Text search         — fallback only, for text with no host
#
# The numbering parser is NOT discarded. Word tells us where a
# paragraph ends; it does not tell us that paragraphs 17 to 23 are
# all clause 12. Numbering still supplies that, but now it groups
# real blocks instead of inventing boundaries.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import re
from dataclasses import dataclass, field

SCHEMA_VERSION = "1.0"

BLOCK_PARAGRAPH = "paragraph"
BLOCK_CELL = "cell"


@dataclass
class Block:
    """One paragraph, or one table cell, as Word reports it."""
    index: int = 0                 # position in the flattened order
    kind: str = BLOCK_PARAGRAPH
    text: str = ""
    style: str = ""

    # Where it sits in the document, for pointing at it later.
    paragraph_index: int = -1
    table_index: int = -1
    row_index: int = -1
    cell_index: int = -1

    # Offsets into the assembled text, so a fact's position resolves
    # back to the block it came from.
    start: int = 0
    end: int = 0

    @property
    def is_table(self) -> bool:
        return self.kind == BLOCK_CELL

    def locator(self) -> dict:
        """Everything the pane needs to select this in Word."""
        return {"kind": self.kind, "index": self.index,
                "paragraph_index": self.paragraph_index,
                "table_index": self.table_index,
                "row_index": self.row_index, "cell_index": self.cell_index}

    def to_dict(self):
        d = self.locator()
        d.update({"text": self.text, "style": self.style,
                  "start": self.start, "end": self.end})
        return d


@dataclass
class StructuredClause:
    """A run of blocks that together form one numbered clause."""
    number: str = ""
    heading: str = ""
    first_block: int = 0
    last_block: int = 0
    start: int = 0
    end: int = 0

    def to_dict(self):
        return {"number": self.number, "heading": self.heading,
                "blocks": [self.first_block, self.last_block],
                "start": self.start, "end": self.end}


@dataclass
class DocumentStructure:
    blocks: list = field(default_factory=list)
    clauses: list = field(default_factory=list)
    text: str = ""
    source: str = "text"           # "word" when the host supplied it
    schema_version: str = SCHEMA_VERSION

    # ── lookups ──────────────────────────────────────────────
    def block_at(self, position: int):
        """Which block does this character offset belong to?"""
        for b in self.blocks:
            if b.start <= position < b.end:
                return b
        return None

    def clause_at(self, position: int):
        for c in self.clauses:
            if c.start <= position < c.end:
                return c
        return None

    def locate(self, position: int) -> dict:
        """The pointer a finding carries so the pane can select it."""
        block = self.block_at(position)
        clause = self.clause_at(position)
        out = {"source": self.source}
        if block is not None:
            out.update(block.locator())
        if clause is not None:
            out["clause_number"] = clause.number
            out["clause_heading"] = clause.heading
        return out

    def table_blocks(self) -> list:
        return [b for b in self.blocks if b.is_table]

    def counts(self) -> dict:
        tables = {b.table_index for b in self.blocks if b.table_index >= 0}
        return {"blocks": len(self.blocks),
                "paragraphs": len([b for b in self.blocks if not b.is_table]),
                "cells": len(self.table_blocks()),
                "tables": len(tables),
                "clauses": len(self.clauses),
                "source": self.source}

    def to_dict(self):
        return {"schema_version": self.schema_version,
                "source": self.source,
                "counts": self.counts(),
                "clauses": [c.to_dict() for c in self.clauses]}


# ══════════════════════════════════════════════════════════════
# Building structure from what the host sent
# ══════════════════════════════════════════════════════════════
# A table cell is joined to its neighbours with a tab rather than a
# newline, so a row reads as one line. Rules that look backward for
# a label then find the label cell of the same row, which is how a
# payment schedule is meant to be read.
_CELL_JOIN = "\t"
_BLOCK_JOIN = "\n"

_NUMBER_RE = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2})*)[.)]?\s*(.{0,80})")
# A heading is a numbered block that is short, or is styled as one.
_HEADING_MAX_CHARS = 120


def from_blocks(raw_blocks) -> DocumentStructure:
    """Build structure from the pane's payload.

    Each raw block is a dict with at least "text". Word supplies the
    indices; anything missing simply degrades the locator, never the
    reading.
    """
    doc = DocumentStructure(source="word")
    position = 0
    pieces = []

    for i, raw in enumerate(raw_blocks or []):
        if not isinstance(raw, dict):
            continue
        text = (raw.get("text") or "").strip()
        kind = BLOCK_CELL if raw.get("table_index", -1) >= 0 else BLOCK_PARAGRAPH

        block = Block(
            index=i,
            kind=kind,
            text=text,
            style=raw.get("style", "") or "",
            paragraph_index=int(raw.get("paragraph_index", -1)),
            table_index=int(raw.get("table_index", -1)),
            row_index=int(raw.get("row_index", -1)),
            cell_index=int(raw.get("cell_index", -1)),
        )

        if not text:
            # Empty paragraphs still occupy a position, so the next
            # block's offsets stay aligned with the assembled text.
            block.start = block.end = position
            doc.blocks.append(block)
            continue

        joiner = _CELL_JOIN if (kind == BLOCK_CELL and pieces
                                and doc.blocks
                                and doc.blocks[-1].kind == BLOCK_CELL
                                and doc.blocks[-1].row_index == block.row_index
                                and doc.blocks[-1].table_index == block.table_index
                                ) else _BLOCK_JOIN
        if pieces:
            pieces.append(joiner)
            position += len(joiner)

        block.start = position
        pieces.append(text)
        position += len(text)
        block.end = position
        doc.blocks.append(block)

    doc.text = "".join(pieces)
    doc.clauses = group_clauses(doc)
    return doc


def from_text(text: str) -> DocumentStructure:
    """Fallback for text with no host structure: the app's upload
    path, a PDF, anything not open in Word.

    Blocks become paragraphs split on blank lines. Worse than Word's
    own topology, which is the point of preferring Word's.
    """
    doc = DocumentStructure(source="text", text=text or "")
    position = 0
    for i, chunk in enumerate((text or "").split("\n")):
        stripped = chunk.strip()
        block = Block(index=i, kind=BLOCK_PARAGRAPH, text=stripped,
                      paragraph_index=i, start=position,
                      end=position + len(chunk))
        doc.blocks.append(block)
        position += len(chunk) + 1
    doc.clauses = group_clauses(doc)
    return doc


def group_clauses(doc: DocumentStructure) -> list:
    """Group blocks into numbered clauses.

    Word says where a block ends. It does not say that blocks 17 to
    23 are all clause 12. Numbering supplies that, but it is now
    grouping real blocks rather than inventing boundaries in a
    string — which is why a converted PDF with out-of-order frames
    no longer produces nonsense clause spans.

    Table cells never start a clause. A cell beginning "12.5" is a
    figure in a schedule, not a new section, and treating it as one
    fragments every table in the document.
    """
    clauses = []
    current = None

    for block in doc.blocks:
        if not block.text:
            continue

        starts_clause = False
        number = heading = ""
        if not block.is_table:
            m = _NUMBER_RE.match(block.text)
            if m:
                number = m.group(1)
                rest = (m.group(2) or "").strip()
                # A numbered block that runs on for a page is a
                # paragraph that happens to begin with a number, not
                # a heading. Both still open a clause; the heading is
                # only recorded when it reads like one.
                heading = rest if len(block.text) <= _HEADING_MAX_CHARS else rest[:80]
                starts_clause = True

        if starts_clause:
            if current is not None:
                current.end = block.start
                current.last_block = block.index - 1
                clauses.append(current)
            current = StructuredClause(number=number, heading=heading,
                                       first_block=block.index,
                                       start=block.start, end=block.end)
        elif current is not None:
            current.end = block.end
            current.last_block = block.index

    if current is not None:
        clauses.append(current)
    return clauses
