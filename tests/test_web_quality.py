import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from web_quality import risk_indicator, normalize_draft, inspect_draft, consistency_warnings, risk_band

def issue(quote="Unlimited liability", risk="high", title="Liability", replacement="Liability is capped.", fallback="Liability is capped at twice fees."):
    return dict(quote=quote, risk=risk, title=title, replacement=replacement, fallback=fallback)

def test_diminishing_returns():
    risks = [issue(quote=str(i)) for i in range(4)]
    assert risk_indicator(risks) == 72
    assert risk_indicator(risks * 10) == 72

def test_missing_protection_weight():
    assert risk_indicator([issue(quote="")]) < risk_indicator([issue()])

def test_statutory_floor():
    assert risk_indicator([], [{"kind":"statutory","risk":"high"}]) == 70

def test_no_clearance():
    assert "not a safety clearance" in risk_band(0, [], [])

def test_numeric_artifacts():
    assert normalize_draft("[30] ([30]) days") == "30 days"
    assert normalize_draft("[25,000] and [Effective Date]") == "[25,000] and [Effective Date]"

def test_placeholder_warning():
    assert inspect_draft(issue(replacement="Pay [amount]."))

def test_ambiguous_ip():
    assert any("ambiguous" in x for x in inspect_draft(issue(replacement="Assign upon creation and upon full payment.")))

def test_identical_fallback():
    assert any("identical" in x for x in inspect_draft(issue(replacement="Same.", fallback="Same.")))

def test_cross_clause_reference():
    assert consistency_warnings([issue(replacement="Subject to the limitation of liability, indemnify the buyer.")])

def test_no_arbitrary_saturation():
    assert risk_indicator([issue(quote=str(i), risk="low") for i in range(10)]) == 30


def test_selected_party_scores_differ_for_same_clause():
    direct = dict(issue(), party_impact="direct")
    indirect = dict(issue(), party_impact="indirect")
    other = dict(issue(), party_impact="counterparty")
    assert risk_indicator([direct], party_specific=True) > risk_indicator([indirect], party_specific=True) > risk_indicator([other], party_specific=True)
    assert risk_indicator([direct]) == risk_indicator([other])
    assert risk_indicator([issue()], party_specific=True) == risk_indicator([direct], party_specific=True)
    assert risk_indicator([other], [{"kind":"statutory","risk":"high"}], party_specific=True) >= 70

def test_duplicate_proposed_section_numbers_are_flagged():
    rows = [issue(replacement="7. Intellectual Property"), issue(replacement="7. Confidentiality")]
    assert any("duplicate proposed section 7" in warning for warning in consistency_warnings(rows))
