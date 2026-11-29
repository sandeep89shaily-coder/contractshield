# ══════════════════════════════════════════════════════════════
# ONE GAP, ONE FINDING
#
# A .docx purchase agreement produced three entries for a single
# missing residency clause: one from the statutory rule and two more
# from the model, under different headings and at a higher severity.
# The irrevocable date appeared twice.
#
# Three entries for one gap is worse than two, and two is worse than
# one. A reviewer working down a list cannot tell whether the third
# item is a new problem or the first one wearing a hat.
#
# The prompt has told the model not to repeat the findings it is
# given since the beginning. It repeats them anyway. That is the
# argument for handling this in code.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core_schema as cs                                      # noqa: E402
from core_service import dedupe_across_layers                  # noqa: E402


def _f(label, provenance, risk, consequence="", authority="",
       replacement=""):
    return cs.Finding(clause_key="k", clause_label=label,
                      kind=cs.KIND_STATUTORY, risk=risk,
                      provenance=provenance, finding=label,
                      business_consequence=consequence,
                      alternative_language=replacement,
                      authority=authority)


REAL_DUPLICATES = [
    _f("Residency", cs.PROV_DETERMINISTIC, cs.RISK_HIGH,
       "The exposure falls on the buyer.",
       authority="Income Tax Act s.116 (residency)"),
    _f("Income Tax Act s.116 - Residency Representation",
       cs.PROV_INFERRED, cs.RISK_CRITICAL,
       "The Purchaser is personally liable to remit 25% of the gross "
       "purchase price ($312,500) to the Canada Revenue Agency."),
    _f("ITA s.116 Non-Residency Withholding", cs.PROV_INFERRED,
       cs.RISK_CRITICAL, "Exposure of up to $312,500."),
    _f("Irrevocable date", cs.PROV_DETERMINISTIC, cs.RISK_HIGH,
       authority="Irrevocable date (missing)"),
    _f("Irrevocable Date", cs.PROV_INFERRED, cs.RISK_CRITICAL),
    _f("Title & Permitted Encumbrances", cs.PROV_INFERRED,
       cs.RISK_CRITICAL),
]


def test_three_entries_for_one_gap_become_one():
    out = dedupe_across_layers(REAL_DUPLICATES)
    residency = [f for f in out
                 if "residen" in f.clause_label.lower()
                 or "s.116" in f.clause_label.lower()]
    assert len(residency) == 1, [f.clause_label for f in residency]


def test_the_citable_finding_is_the_one_kept():
    """A deterministic finding can be cited to a client. An inferred
    one cannot, however well written."""
    out = dedupe_across_layers(REAL_DUPLICATES)
    residency = next(f for f in out if "residen" in f.clause_label.lower())
    assert residency.provenance == cs.PROV_DETERMINISTIC
    assert residency.authority


def test_the_model_s_figure_survives_the_merge():
    """The rule says a residency representation is missing and cites
    s.116. The model works out that the exposure is 25% of
    $1,250,000 and names it. That is the sentence a lawyer repeats
    to a client, and dropping the model finding would lose it."""
    out = dedupe_across_layers(REAL_DUPLICATES)
    residency = next(f for f in out if "residen" in f.clause_label.lower())
    assert "$312,500" in residency.business_consequence


def test_agreement_between_the_two_methods_is_recorded():
    """Two different methods reaching the same conclusion is worth
    showing. Two entries for one conclusion is not."""
    out = dedupe_across_layers(REAL_DUPLICATES)
    residency = next(f for f in out if "residen" in f.clause_label.lower())
    assert residency.corroborated_by_ai


def test_what_only_the_model_found_survives_untouched():
    """This is the half of the product the rule engine cannot do."""
    out = dedupe_across_layers(REAL_DUPLICATES)
    titles = [f for f in out if "Title" in f.clause_label]
    assert len(titles) == 1
    assert titles[0].provenance == cs.PROV_INFERRED


def test_six_findings_become_three():
    assert len(dedupe_across_layers(REAL_DUPLICATES)) == 3


# ── Boundaries ───────────────────────────────────────────────
def test_different_subjects_are_never_merged():
    findings = [
        _f("Deposit not held in trust", cs.PROV_DETERMINISTIC, cs.RISK_HIGH,
           authority="TRESA / O. Reg. 536/23 (deposit trust)"),
        _f("Status certificate missing", cs.PROV_DETERMINISTIC,
           cs.RISK_HIGH, authority="Status certificate (condominium)"),
        _f("Planning Act consent", cs.PROV_DETERMINISTIC, cs.RISK_CRITICAL,
           authority="Planning Act s.50 (consent to sever)"),
    ]
    assert len(dedupe_across_layers(findings)) == 3


def test_a_finding_about_nothing_recognised_passes_through():
    """The matcher knows a fixed set of subjects. Anything outside it
    must survive rather than being silently grouped."""
    findings = [
        _f("Some unusual commercial term", cs.PROV_INFERRED, cs.RISK_HIGH),
        _f("Another unusual term", cs.PROV_INFERRED, cs.RISK_MODERATE),
    ]
    assert len(dedupe_across_layers(findings)) == 2


def test_two_model_findings_on_one_subject_keep_the_more_severe():
    findings = [
        _f("HST unclear", cs.PROV_INFERRED, cs.RISK_MODERATE),
        _f("HST not addressed at all", cs.PROV_INFERRED, cs.RISK_HIGH),
    ]
    out = dedupe_across_layers(findings)
    assert len(out) == 1
    assert out[0].risk == cs.RISK_HIGH


def test_order_does_not_change_the_outcome():
    forward = dedupe_across_layers(list(REAL_DUPLICATES))
    backward = dedupe_across_layers(list(reversed(REAL_DUPLICATES)))
    assert len(forward) == len(backward)
    assert all(f.provenance == cs.PROV_DETERMINISTIC for f in forward
               if "residen" in f.clause_label.lower())
    assert all(f.provenance == cs.PROV_DETERMINISTIC for f in backward
               if "residen" in f.clause_label.lower())


def test_an_empty_list_is_handled():
    assert dedupe_across_layers([]) == []


# ── The prompt and the pane ──────────────────────────────────
def test_the_prompt_still_asks_and_the_code_still_guarantees():
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    src = (root / "core_service.py").read_text(encoding="utf-8")
    assert "repeat them as your own findings" in src
    assert "dedupe_across_layers() on the way out" in src, (
        "the prompt has asked from the beginning and the model repeats "
        "them anyway; the comment should say so")


def test_the_pane_shows_when_both_methods_agree():
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    pane = (root / "word_addin" / "taskpane.html").read_text(encoding="utf-8")
    assert "corroborated_by_ai" in pane
    assert "AI agrees" in pane
