# ══════════════════════════════════════════════════════════════
# PRIVACY AND DATA RESIDENCY
#
# These are the two claims most likely to be relied on by a lawyer,
# and both were wrong.
#
# REDACTION lived only in the Streamlit app. The Word pane and the
# right-click path called the service directly and sent documents
# unredacted — while the site said personal information was removed
# before any AI analysis. A privacy control that exists on one
# surface is not a privacy control.
#
# Three of the four categories the site named did not work: date of
# birth was not detected, bank and card numbers were not detected,
# and names came back as regex tuples that matched nothing. On
# health information it removed the word "diagnosis" and left
# "diabetes" — the signal of sensitivity gone, the sensitive fact
# still there, and the output looking redacted.
#
# RESIDENCY was asserted rather than determined. The region a
# request enters does not decide where it is inferred; the model
# identifier's prefix does, and it is invisible unless you look.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import data_residency as dr                                   # noqa: E402
import pipeda_compliance as pipeda                            # noqa: E402
from core_service import CoreService                           # noqa: E402

SENSITIVE = (
    "RESIDENTIAL TENANCY AGREEMENT. Tenant: John Smith, "
    "SIN 046 454 286, born 1985-03-12, card 5412 7512 3412 3456, "
    "diagnosis of type 2 diabetes. per: Sarah A. Jenkins. "
    "The Landlord shall collect a damage deposit of $2,000. "
) * 3


def _detect(text=SENSITIVE):
    return pipeda.detect_personal_information(text)


def _categories(findings):
    return {f.category for f in findings}


# ── The three detectors that did not work ────────────────────
def test_date_of_birth_is_detected_in_the_forms_documents_use():
    """The original matched only 12/03/1985. It missed ISO and every
    written month, both ordinary in Canadian documents — so the
    claim was false most of the time."""
    for text in ("born 1985-03-12", "DOB March 4, 1990",
                 "date of birth: 12/03/1985", "birth date 4 Mar 1990"):
        found = _detect(text)
        assert any("birth" in c.lower() for c in _categories(found)), text


def test_a_bare_card_number_is_detected():
    """The original needed the word "account" against the digits. A
    card number, which is how they actually appear, went through."""
    found = _detect("Payment by card 5412 7512 3412 3456.")
    assert any("financial" in c.lower() for c in _categories(found))


def test_names_are_detected_beyond_signed_by():
    """Real documents name individuals in party lines, witness
    blocks and printed-name lines."""
    for text in ("Tenant: John Smith", "per: Sarah A. Jenkins",
                 "signed by Michael Edward Ross"):
        assert any("named" in c.lower() for c in _categories(_detect(text))), text


def test_matches_are_strings_not_regex_tuples():
    """findall returns a TUPLE for any pattern with more than one
    group, and those tuples were used as the text to redact. A name
    came back as "('', 'John Smith', '')", which matches nothing in
    the document — so it was never removed."""
    for f in _detect():
        for m in f.matches:
            assert isinstance(m, str)
            assert not m.startswith("("), m


# ── The redaction that made things worse ─────────────────────
def test_health_redaction_removes_the_condition_not_just_the_label():
    """It removed "diagnosis" and left "diabetes". Removing the word
    that signals sensitivity while keeping the sensitive fact is
    worse than doing nothing, because the output looks redacted."""
    text = "The tenant has a diagnosis of type 2 diabetes."
    redacted, _ = pipeda.redact_personal_information(text, _detect(text))
    assert "diabetes" not in redacted.lower()
    assert "diagnosis" not in redacted.lower()


def test_high_risk_information_is_actually_removed():
    redacted, _ = pipeda.redact_personal_information(SENSITIVE, _detect())
    assert "046 454 286" not in redacted
    assert "1985-03-12" not in redacted
    assert "5412 7512 3412 3456" not in redacted


# ── What is NOT removed is stated ────────────────────────────
def test_the_report_says_what_was_left_in():
    """Skipping party names is a real trade — the rules reason about
    who owes what to whom. Doing it silently while claiming personal
    information is removed is not."""
    report = pipeda.redaction_report(_detect())
    assert report["kept"], "names are kept and the report must say so"
    assert not report["complete"]


def test_the_disclosure_names_both_sides():
    disclosure = pipeda.redaction_disclosure(_detect())
    assert "Removed before sending" in disclosure
    assert "NOT removed" in disclosure
    assert "not a guarantee" in disclosure


def test_a_clean_document_is_not_told_it_is_safe():
    """Detection is pattern based. "Nothing found" is not "nothing
    there"."""
    disclosure = pipeda.redaction_disclosure([])
    assert "pattern based" in disclosure
    assert "check the document yourself" in disclosure


# ── Every surface, not just one ──────────────────────────────
def test_the_service_redacts_before_the_model_sees_anything():
    """The Word pane and the right-click path call the service
    directly. Redaction in the app only was not a privacy control."""
    seen = {}

    def caller(system, user, max_tokens=8000):
        seen["user"] = user
        return '{"executive_summary": "ok", "mandatory_clause_review": []}'

    svc = CoreService(ai_caller=caller)
    svc.analyze(SENSITIVE, province="Ontario")
    assert "046 454 286" not in seen["user"]
    assert "1985-03-12" not in seen["user"]


def test_the_report_reaches_the_surface():
    def caller(system, user, max_tokens=8000):
        return '{"executive_summary": "ok", "mandatory_clause_review": []}'

    svc = CoreService(ai_caller=caller)
    result = svc.analyze(SENSITIVE, province="Ontario")
    privacy = result.meta.get("privacy", {})
    assert privacy.get("applied") is True
    assert privacy.get("disclosure")


def test_a_detection_failure_does_not_silently_send_the_document(monkeypatch):
    def _explode(text):
        raise RuntimeError("boom")

    import pipeda_compliance
    monkeypatch.setattr(pipeda_compliance, "detect_personal_information",
                        _explode)
    _text, report = CoreService().prepare_for_ai(SENSITIVE)
    assert report["ok"] is False
    assert "unredacted" in report["disclosure"]


def test_the_pane_shows_the_privacy_position():
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    pane = (root / "word_addin" / "taskpane.html").read_text(encoding="utf-8")
    assert "meta || {}).privacy" in pane
    assert "was NOT removed" in pane


# ── Residency is determined, never assumed ───────────────────
def test_the_prefix_decides_not_the_region():
    """A request can enter AWS at ca-central-1 and be inferred in
    Virginia. The model identifier carries the routing."""
    assert dr.classify_model_id("us.anthropic.claude-sonnet-4-6"
                                )["residency"] == dr.RESIDENCY_CROSS_BORDER
    assert dr.classify_model_id("ca.anthropic.claude-sonnet-4-6"
                                )["residency"] == dr.RESIDENCY_CANADA
    assert dr.classify_model_id("global.anthropic.claude-opus-5"
                                )["residency"] == dr.RESIDENCY_CROSS_BORDER


def test_an_in_region_model_follows_its_region():
    canadian = dr.classify_model_id("anthropic.claude-sonnet-4-5-20250929-v1:0",
                                    "ca-central-1")
    american = dr.classify_model_id("anthropic.claude-sonnet-4-5-20250929-v1:0",
                                    "us-east-1")
    assert canadian["residency"] == dr.RESIDENCY_CANADA
    assert american["residency"] == dr.RESIDENCY_CROSS_BORDER


def test_unknown_never_becomes_the_reassuring_answer():
    """Three states, not two. "We do not know" must not collapse
    into "yes"."""
    verdict = dr.classify_model_id("")
    assert verdict["residency"] == dr.RESIDENCY_UNKNOWN
    text = dr.disclosure("")
    assert "could not be determined" in text
    assert "Treat it as cross-border" in text


def test_the_cross_border_disclosure_says_to_tell_the_client():
    text = dr.disclosure("us.anthropic.claude-sonnet-4-6")
    assert "outside Canada" in text
    assert "disclosed to your client" in text


def test_the_canadian_equivalent_is_found_across_versions():
    """Version suffixes differ between geos, so an exact match would
    find nothing."""
    assert dr.canadian_equivalent(
        "us.anthropic.claude-sonnet-4-6",
        ["ca.anthropic.claude-sonnet-4-6"]) == "ca.anthropic.claude-sonnet-4-6"


def test_discovery_asks_the_account_rather_than_assuming():
    """Profile availability changes. A hard-coded answer is wrong in
    one direction or the other within months."""
    result = dr.discover_profiles(region="ca-central-1")
    assert "ok" in result and "canada" in result
    assert isinstance(result["canada"], list)


def test_the_badge_warns_on_anything_but_canada():
    for model in ("us.anthropic.claude-sonnet-4-6", ""):
        assert dr.badge(model)["tone"] == "warn"
    assert dr.badge("ca.anthropic.claude-sonnet-4-6")["tone"] == "ok"
