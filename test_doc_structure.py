# ══════════════════════════════════════════════════════════════
# DOCUMENT STRUCTURE
#
# Word knows where every paragraph, table, row and cell begins,
# because it reads that from the file. The pane used to flatten all
# of it into one string, and the fact layer then re-derived clause
# boundaries by regex on numbering — inferring, from text, something
# the host had already told us.
#
# Two places that hurt most, and both are tested here: a converted
# PDF whose frames arrive out of reading order, and any contract
# that puts its liability cap or payment schedule in a table.
# ══════════════════════════════════════════════════════════════
import os
import pathlib
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import doc_structure as ds                                    # noqa: E402
import fact_extraction as fx                                  # noqa: E402
from core_service import CoreService                           # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _para(text, i, style=""):
    return {"text": text, "paragraph_index": i, "style": style,
            "table_index": -1, "row_index": -1, "cell_index": -1}


def _cell(text, t, r, c):
    return {"text": text, "paragraph_index": -1,
            "table_index": t, "row_index": r, "cell_index": c}


MSA_BLOCKS = [
    _para("MASTER SERVICES AGREEMENT", 0, "Title"),
    _para("12. LIMITATION OF LIABILITY", 1, "Heading 2"),
    _para("The following caps apply to this Agreement:", 2),
    _cell("Category", 0, 0, 0), _cell("Cap", 0, 0, 1),
    _cell("Aggregate liability", 0, 1, 0), _cell("$500", 0, 1, 1),
    _para("13. TERM", 3, "Heading 2"),
    _para("This Agreement runs for 12 months from the commencement date.", 4),
]


# ── Structure ────────────────────────────────────────────────
def test_paragraphs_and_cells_are_both_captured():
    doc = ds.from_blocks(MSA_BLOCKS)
    counts = doc.counts()
    assert counts["paragraphs"] == 5
    assert counts["cells"] == 4
    assert counts["tables"] == 1
    assert counts["source"] == "word"


def test_a_row_reads_as_one_line():
    """Cells joined by newlines make a schedule unreadable: a rule
    looking backward for a label finds whichever cell happened to
    serialise before it. Joined by tabs, the label cell of the same
    row is where it should be."""
    doc = ds.from_blocks(MSA_BLOCKS)
    assert "Aggregate liability\t$500" in doc.text


def test_clause_spans_come_from_the_host_not_from_regex():
    doc = ds.from_blocks(MSA_BLOCKS)
    numbers = [(c.number, c.heading) for c in doc.clauses]
    assert numbers == [("12", "LIMITATION OF LIABILITY"), ("13", "TERM")]


def test_a_table_cell_never_starts_a_clause():
    """A cell beginning "12.5" is a figure in a schedule, not a new
    section. Treating it as one fragments every table."""
    blocks = [_para("5. PAYMENT", 0),
              _cell("12.5", 0, 0, 0), _cell("Monthly fee", 0, 0, 1),
              _para("6. TERM", 1)]
    doc = ds.from_blocks(blocks)
    assert [c.number for c in doc.clauses] == ["5", "6"]


def test_a_value_in_a_table_resolves_to_its_clause():
    """The whole point. A liability cap in a schedule is part of
    clause 12, and before this it belonged to nothing."""
    doc = ds.from_blocks(MSA_BLOCKS)
    position = doc.text.index("$500")
    loc = doc.locate(position)
    assert loc["kind"] == "cell"
    assert loc["table_index"] == 0 and loc["row_index"] == 1
    assert loc["clause_number"] == "12"


def test_a_paragraph_resolves_to_its_own_index():
    doc = ds.from_blocks(MSA_BLOCKS)
    position = doc.text.index("runs for 12 months")
    loc = doc.locate(position)
    assert loc["kind"] == "paragraph"
    assert loc["paragraph_index"] == 4
    assert loc["clause_number"] == "13"


def test_empty_paragraphs_do_not_shift_offsets():
    blocks = [_para("1. FIRST", 0), _para("", 1), _para("2. SECOND", 2)]
    doc = ds.from_blocks(blocks)
    assert doc.locate(doc.text.index("SECOND"))["paragraph_index"] == 2


# ── Fallback ─────────────────────────────────────────────────
def test_text_without_a_host_still_produces_structure():
    doc = ds.from_text("1. FIRST\nSome text.\n2. SECOND\nMore text.")
    assert doc.source == "text"
    assert [c.number for c in doc.clauses] == ["1", "2"]


def test_structure_from_blocks_beats_structure_from_text():
    """A converted PDF's frames arrive out of reading order, so
    splitting a string invents boundaries. The host's topology does
    not have that failure mode."""
    scrambled = "\n".join(b["text"] for b in reversed(MSA_BLOCKS) if b["text"])
    from_string = ds.from_text(scrambled)
    from_host = ds.from_blocks(MSA_BLOCKS)
    assert len(from_host.clauses) == 2
    assert [c.number for c in from_host.clauses] == ["12", "13"]
    # The scrambled string cannot recover the same grouping.
    assert [c.number for c in from_string.clauses] != ["12", "13"]


# ── Facts carry locators ─────────────────────────────────────
def test_facts_gain_a_locator_when_structure_is_supplied():
    doc = ds.from_blocks(MSA_BLOCKS)
    facts = fx.extract(doc.text, structure=doc)
    money = [m for m in facts.money if m.amount == 500]
    assert money, "the cap in the table was not read at all"
    assert money[0].span.locator.get("table_index") == 0


def test_clause_spans_are_replaced_by_the_hosts():
    doc = ds.from_blocks(MSA_BLOCKS)
    facts = fx.extract(doc.text, structure=doc)
    assert [c.number for c in facts.clauses] == ["12", "13"]


def test_facts_without_structure_still_work():
    facts = fx.extract("The deposit of $50,000 is payable on acceptance.")
    assert facts.money
    assert facts.money[0].span.locator == {}


# ── Through the service ──────────────────────────────────────
APS_BLOCKS = [
    _para("AGREEMENT OF PURCHASE AND SALE", 0),
    _para("1. The Buyer agrees to purchase for a purchase price of $850,000.", 1),
    _para("2. The Buyer submits a deposit of $50,000.", 2),
    _para("3. The completion date shall be June 1, 2026.", 3),
    _para("4. The Buyer is allowed until the requisition date of June 15, "
          "2026 to examine the title.", 4),
]


def test_the_service_accepts_blocks_and_reports_the_source():
    a = CoreService().scan("", contract_type="Purchase Agreement",
                           province="Ontario", blocks=APS_BLOCKS)
    assert a.meta["structure"]["source"] == "word"
    assert a.meta["structure"]["clauses"] == 4


def test_findings_carry_a_pointer_the_pane_can_select():
    a = CoreService().scan("", contract_type="Purchase Agreement",
                           province="Ontario", blocks=APS_BLOCKS)
    requisition = next(f for f in a.statutory()
                       if "Requisition date after" in f.authority)
    locator = requisition.evidence[0].locator
    assert locator["paragraph_index"] == 4
    assert locator["clause_number"] == "4"


def test_a_text_only_caller_is_unaffected():
    text = "\n".join(b["text"] for b in APS_BLOCKS)
    a = CoreService().scan(text, contract_type="Purchase Agreement",
                           province="Ontario")
    assert a.meta["structure"]["source"] == "text"
    assert a.statutory()


# ── The pane ─────────────────────────────────────────────────
def _pane():
    return (ROOT / "word_addin" / "taskpane.html").read_text(encoding="utf-8")


def test_the_pane_sends_paragraphs_and_tables():
    s = _pane()
    assert 'paras.load("items/text,items/style")' in s
    assert 'tables.load("items")' in s
    assert 't.load("values")' in s, "tables must be read, not only counted"
    assert "blocks.push" in s


def test_the_pane_stands_aside_when_blocks_are_empty():
    """A converted PDF hides its text in frames, so the paragraph
    list comes back empty. Sending empty blocks would be worse than
    sending the OOXML string."""
    s = _pane()
    assert "blockChars > text.length * 0.6" in s


def test_the_pane_selects_a_known_range_instead_of_searching():
    s = _pane()
    assert 'act === "goto"' in s
    assert "p.select()" in s
    assert "cell.body.select()" in s, "a finding inside a table must be reachable"


def test_replacement_prefers_the_paragraph_the_finding_came_from():
    """Search silently replaced the wrong text whenever the same
    words appeared twice in the document."""
    s = _pane()
    fix = s[s.index('if (act === "fix"'):]
    assert "paras.items[ev0.locator.paragraph_index]" in fix
    assert (fix.index("paras.items[ev0.locator.paragraph_index]")
            < fix.index("body.search")), (
        "The locator must be tried before a text search, or the same words "
        "appearing twice replaces the wrong one")
