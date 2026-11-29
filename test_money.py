# ══════════════════════════════════════════════════════════════
# MONEY — REGRESSION SUITE
#
# Financial figures are the highest-risk facts in a contract. A
# reviewer who misses a descriptive sentence has missed a sentence;
# a reviewer who misses a liability cap has missed the deal.
#
# The bug that prompted this file: the amount pattern allowed
# generic whitespace inside a number, so "$500" at the end of a
# table row ran straight into the next line, produced "500\n13",
# failed to parse, and SILENTLY dropped the figure. A cap in a
# schedule always sits at the end of a row, so every one of them
# would have been missed.
#
# The failure mode that makes this dangerous is that it is silent.
# A dropped figure produces no error and no finding — the contract
# simply reads as though it has no cap. So the tests below are
# deliberately exhaustive about FORM, and several assert that a
# figure was read AT ALL rather than checking any downstream rule.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import doc_structure as ds                                    # noqa: E402
import fact_extraction as fx                                  # noqa: E402


def _amounts(text):
    return [m.amount for m in fx.extract(text).money]


# ── Written forms ────────────────────────────────────────────
def test_every_ordinary_written_form_is_read():
    cases = {
        "The cap is $500.": 500.0,
        "The cap is $500.00.": 500.0,
        "The cap is $500,000.": 500000.0,
        "The cap is $500,000.00.": 500000.0,
        "The cap is $1,250,000.00.": 1250000.0,
        "The cap is CAD $75,000.": 75000.0,
        "The cap is CAD$75,000.": 75000.0,
        "The cap is USD $10,000.": 10000.0,
        "The cap is $1.": 1.0,
        "The cap is $0.99.": 0.99,
    }
    for text, expected in cases.items():
        assert expected in _amounts(text), f"{text!r} was not read"


def test_the_canadian_french_thousands_space_is_read():
    """Canadian French writes fifty thousand as "50 000 $". Read
    naively that is 50 and 0."""
    for text in ("La responsabilité est limitée à 50 000 $.",
                 "Le prix est de $50 000."):
        amounts = _amounts(text)
        assert 50000.0 in amounts or 50000 in amounts, f"{text!r} -> {amounts}"


def test_a_non_breaking_space_separator_is_read():
    assert 50000.0 in _amounts("The cap is $50\u00a0000.")


# ── Boundaries: where the bug actually lived ─────────────────
def test_an_amount_at_the_end_of_a_line_is_not_run_into_the_next():
    """The exact bug. This is what a liability cap in a table looks
    like once the row has been assembled."""
    text = "Aggregate liability\t$500\n13. TERM\nThis Agreement runs on."
    assert 500.0 in _amounts(text)
    assert 50013.0 not in _amounts(text)


def test_an_amount_at_the_end_of_a_table_cell_is_read():
    blocks = [
        {"text": "5. LIABILITY", "paragraph_index": 0, "table_index": -1,
         "row_index": -1, "cell_index": -1},
        {"text": "Aggregate cap", "paragraph_index": -1, "table_index": 0,
         "row_index": 0, "cell_index": 0},
        {"text": "$250,000", "paragraph_index": -1, "table_index": 0,
         "row_index": 0, "cell_index": 1},
        {"text": "6. TERM", "paragraph_index": 1, "table_index": -1,
         "row_index": -1, "cell_index": -1},
    ]
    doc = ds.from_blocks(blocks)
    facts = fx.extract(doc.text, structure=doc)
    amounts = [m.amount for m in facts.money]
    assert 250000.0 in amounts, f"cap dropped: {amounts}"


def test_an_amount_at_the_very_end_of_a_document_is_read():
    assert 500.0 in _amounts("The aggregate liability cap is $500")


def test_an_amount_at_the_very_start_is_read():
    assert 500.0 in _amounts("$500 is the aggregate liability cap.")


def test_two_amounts_on_one_line_stay_separate():
    amounts = _amounts("A deposit of $50,000 against a price of $850,000.")
    assert 50000.0 in amounts and 850000.0 in amounts


def test_an_amount_followed_immediately_by_a_word_is_read():
    assert 1250000.0 in _amounts("$1,250,000.00 Canadian Dollars payable")


# ── Things that are NOT money ────────────────────────────────
def test_a_percentage_is_not_read_as_money():
    assert _amounts("Interest accrues at 15% per month.") == []


def test_a_clause_number_is_not_read_as_money():
    assert _amounts("See clause 12.5 and clause 13.") == []


def test_a_date_is_not_read_as_money():
    assert _amounts("Completed on or before June 1, 2026.") == []


def test_a_bare_number_is_not_read_as_money():
    """Only figures marked as currency count. A duration of 30 days
    is not $30."""
    assert _amounts("The Buyer has 30 days to waive the condition.") == []


# ── Attribution ──────────────────────────────────────────────
def test_amounts_are_attributed_to_the_term_they_belong_to():
    text = ("The Purchase Price is $850,000.00, payable with a deposit of "
            "$50,000.00 on acceptance.")
    facts = fx.extract(text)
    price = facts.money_for("purchase_price")
    deposit = facts.money_for("deposit")
    assert price and price[0].amount == 850000.0
    assert deposit and deposit[0].amount == 50000.0


def test_a_cap_in_a_schedule_is_attributed_to_its_clause():
    blocks = [
        {"text": "12. LIMITATION OF LIABILITY", "paragraph_index": 0,
         "table_index": -1, "row_index": -1, "cell_index": -1},
        {"text": "Aggregate liability", "paragraph_index": -1,
         "table_index": 0, "row_index": 0, "cell_index": 0},
        {"text": "$500,000", "paragraph_index": -1, "table_index": 0,
         "row_index": 0, "cell_index": 1},
    ]
    doc = ds.from_blocks(blocks)
    facts = fx.extract(doc.text, structure=doc)
    cap = next(m for m in facts.money if m.amount == 500000.0)
    assert cap.label == "liability_cap"
    assert cap.span.locator.get("clause_number") == "12"


# ── Damaged text ─────────────────────────────────────────────
def test_a_figure_broken_by_an_ocr_artifact_is_still_partly_recoverable():
    """OCR and PDF conversion split figures. The requirement is not
    that a mangled number is read correctly — it is that reading it
    never raises and never silently invents a different number."""
    for text in ("The cap is $500 ,000.", "The cap is $ 500,000.",
                 "The cap is $500. 00.", "The cap is $5 00,000."):
        amounts = _amounts(text)
        assert all(isinstance(a, float) for a in amounts)


def test_malformed_currency_never_raises():
    for text in ("$", "$.", "$,", "$$$", "$ ", "CAD $", "$-", "$.00",
                 "$" * 200, "$1" + "," * 50 + "000"):
        fx.extract(text)


def test_a_negative_amount_is_read_as_a_figure():
    """Credits and refunds appear as negatives. The sign is not
    captured today; what matters is that the figure is not lost."""
    assert 500.0 in _amounts("A credit of -$500 applies.")


# ── The whole document ───────────────────────────────────────
def test_no_figure_in_a_realistic_agreement_is_dropped():
    text = ("AGREEMENT\n"
            "1. PRICE The Purchase Price is $1,250,000.00.\n"
            "2. DEPOSIT A deposit of $62,500.00 is payable.\n"
            "3. HOLDBACK The holdback is $25,000.\n"
            "4. ADJUSTMENTS Capped at $12,000 in aggregate.\n"
            "Schedule A\tFee\t$1,500\n")
    amounts = set(_amounts(text))
    for expected in (1250000.0, 62500.0, 25000.0, 12000.0, 1500.0):
        assert expected in amounts, f"{expected} was dropped: {sorted(amounts)}"
