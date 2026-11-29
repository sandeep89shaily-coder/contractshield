# ══════════════════════════════════════════════════════════════
# ENOUGH DOCUMENT TO REVIEW?
#
# A PDF opened in Word can arrive with almost nothing in it: the
# page is an image, or the converter left the text in shapes an
# add-in cannot reach. Word reported three pages and twelve words —
# four party names and nothing else.
#
# The model answered honestly: no consideration clause, no subject
# matter, no execution block, fundamentally incomplete. Every one of
# those findings is a correct description of twelve words. But the
# user paid for them, and the result looks like a broken product
# rather than an empty input.
#
# So the check runs BEFORE the paid call, and points at the path
# that works.
# ══════════════════════════════════════════════════════════════
import os
import pathlib
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core_service import CoreService                           # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Exactly what Word handed the pane.
TWELVE_WORDS = "David A. Miller Karen L. Miller Michael E. Ross Sarah J. Ross"


def _svc():
    return CoreService()


# ── The gate ─────────────────────────────────────────────────
def test_twelve_words_over_three_pages_is_refused():
    r = _svc().readability(TWELVE_WORDS, page_count=3)
    assert not r["ok"]
    assert "12 words" in r["reason"]
    assert "3 pages" in r["reason"]


def test_the_advice_names_the_path_that_works():
    """Telling a user their document is empty is half an answer. The
    original PDF is read here with OCR, and that is the route."""
    r = _svc().readability(TWELVE_WORDS, page_count=3)
    assert "Review with ContractShield" in r["advice"]
    assert "OCR" in r["advice"]
    assert "right-click" in r["advice"]


def test_an_empty_document_says_so_plainly():
    r = _svc().readability("", page_count=2)
    assert not r["ok"]
    assert "No text could be read" in r["reason"]


def test_a_real_contract_passes():
    text = ("AGREEMENT OF PURCHASE AND SALE between the parties. " * 40)
    assert _svc().readability(text, page_count=4)["ok"]


def test_a_short_but_complete_clause_review_is_not_blocked():
    """Review selection sends one clause. The gate must not stand in
    the way of reviewing a paragraph."""
    clause = ("The Supplier accepts unlimited liability for all losses "
              "arising under this Agreement, without cap or exclusion, "
              "and shall indemnify the Client against every claim however "
              "arising, including claims by third parties and regulators, "
              "for the full duration of the Agreement and thereafter.")
    assert _svc().readability(clause, page_count=0,
                              whole_document=False)["ok"]


def test_page_count_is_optional():
    """The app's upload path has no page count. Word words per page
    is a stronger signal, but its absence must not block a review."""
    assert _svc().readability("word " * 200, page_count=0)["ok"]


# ── Through the service ──────────────────────────────────────
def test_no_paid_call_is_made_on_an_empty_document():
    spent = {"called": False}

    def _caller(system, user, max_tokens=8000):
        spent["called"] = True
        return "{}"

    svc = CoreService(ai_caller=_caller)
    out = svc.analyze_json({"text": TWELVE_WORDS, "page_count": 3,
                            "province": "Ontario"})
    assert out["ai_skipped"] is True
    assert not spent["called"], "the user was charged for reviewing nothing"


def test_the_local_review_still_runs():
    """The deterministic layer costs nothing, so there is no reason
    to withhold it. What little is there should still be checked."""
    out = _svc().analyze_json({"text": TWELVE_WORDS, "page_count": 3,
                               "province": "Ontario"})
    assert "findings" in out
    assert out["readability"]["reason"]


def test_a_normal_document_still_reaches_the_model():
    seen = {"called": False}

    def _caller(system, user, max_tokens=8000):
        seen["called"] = True
        return '{"executive_summary": "ok", "mandatory_clause_review": []}'

    svc = CoreService(ai_caller=_caller)
    text = ("AGREEMENT OF PURCHASE AND SALE. The Buyer agrees to purchase "
            "the property for $850,000. " * 20)
    out = svc.analyze_json({"text": text, "page_count": 4,
                            "province": "Ontario"})
    assert not out.get("ai_skipped")
    assert seen["called"]


# ── The pane ─────────────────────────────────────────────────
def _pane():
    return (ROOT / "word_addin" / "taskpane.html").read_text(encoding="utf-8")


def test_the_pane_sends_the_page_count():
    s = _pane()
    assert 'props.load("pages")' in s
    assert "page_count: lastPages" in s


def test_the_refusal_is_shown_at_the_top_not_buried():
    s = _pane()
    assert "This document could not be read" in s
    assert "result.ai_skipped" in s


def test_the_user_is_told_they_were_not_charged():
    """Silence about cost after a refused review invites the
    assumption that money was spent anyway."""
    s = _pane()
    assert "you were not charged" in s
