# ══════════════════════════════════════════════════════════════
# FRENCH AND COMPARE IN THE PANE
#
# Both capabilities already existed in the desktop app and were
# unreachable from Word, which is where the reviewer actually is.
# Ranges made them small: "translate this clause and insert it after
# the original as a tracked change" is one selection and one insert.
# ══════════════════════════════════════════════════════════════
import os
import pathlib
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core_service import CoreService                           # noqa: E402
from policy_store import PolicyStore, DEFAULT_POLICY           # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _pane():
    return (ROOT / "word_addin" / "taskpane.html").read_text(encoding="utf-8")


# ── Service ──────────────────────────────────────────────────
def test_translation_without_a_model_fails_honestly():
    r = CoreService().translate_clause("The Tenant shall pay rent monthly.")
    assert r["ok"] is False
    assert "AI provider" in r["reason"]


def test_the_quebec_disclosure_travels_with_every_translation():
    """French output is a language capability, not a jurisdictional
    one. The pane must not be able to show one without the other."""
    r = CoreService().translate_clause("The Tenant shall pay rent.")
    assert r["disclosure"]
    assert ("Code civil" in r["disclosure"]
            or "Civil Code" in r["disclosure"])


def test_comparison_works_without_a_model():
    """The statutory and firm-policy halves are deterministic. A
    reviewer with no model configured still gets the answer that
    matters most: does this depart from our standard position?"""
    svc = CoreService(policy_store=PolicyStore(items=DEFAULT_POLICY))
    r = svc.compare_clause(
        "The Supplier accepts unlimited liability for all losses.",
        contract_type="Master Services Agreement", province="Ontario")
    assert r["ok"]
    assert r["explanation"]


def test_comparison_surfaces_a_statutory_contravention():
    svc = CoreService(policy_store=PolicyStore(items=DEFAULT_POLICY))
    r = svc.compare_clause(
        "The Tenant shall pay a damage deposit of $2,000.",
        contract_type="Residential Tenancy Agreement", province="Ontario")
    authorities = " ".join(f["authority"] for f in r["statutory"])
    assert "s.105" in authorities


def test_comparison_never_raises_on_junk():
    svc = CoreService()
    for text in ("", "   ", "x" * 5000):
        svc.compare_clause(text, province="Ontario")


# ── Routes ───────────────────────────────────────────────────
def test_both_routes_are_served():
    src = (ROOT / "core_service.py").read_text(encoding="utf-8")
    assert 'route == "/translate"' in src
    assert 'route == "/compare"' in src


# ── Pane ─────────────────────────────────────────────────────
def test_the_pane_offers_french_and_compare():
    s = _pane()
    assert 'id="btn-french"' in s
    assert 'id="btn-compare"' in s


def test_french_is_inserted_after_the_clause_not_over_it():
    """A bilingual agreement carries BOTH versions. Replacing the
    English would be the opposite of what a bilingual practice
    needs."""
    s = _pane()
    block = s[s.index('act === "insert-fr"'):s.index('act === "goto"')]
    assert "insertParagraph" in block
    assert "InsertLocation.after" in block
    assert "InsertLocation.replace" not in block


def test_french_insertion_is_tracked():
    s = _pane()
    block = s[s.index('act === "insert-fr"'):s.index('act === "goto"')]
    assert "ChangeTrackingMode.trackAll" in block


def test_both_buttons_require_a_selection_and_say_so():
    s = _pane()
    assert "Select the clause you want in French" in s
    assert "Select the clause you want compared" in s


def test_the_disclosure_is_rendered_with_the_translation():
    s = _pane()
    block = s[s.index('btn-french").onclick'):s.index('btn-compare").onclick')]
    assert "r.disclosure" in block


def test_compare_labels_where_each_answer_came_from():
    """A reviewer has to know which half of a comparison is citable."""
    s = _pane()
    block = s[s.index('btn-compare").onclick'):]
    assert "Verified against statute" in block
    assert "Your firm's position" in block
