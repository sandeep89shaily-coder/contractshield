# ══════════════════════════════════════════════════════════════
# CONTRACT INTELLIGENCE CORE — schema, merge, X-Ray, negotiation
#
# The core exists to stop the same clause being described four
# different ways by four surfaces. Most of these tests are about
# exactly that: one clause in, one finding out, no contradictions.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core_schema as cs                                    # noqa: E402
import negotiation as neg                                   # noqa: E402
import xray as xr                                           # noqa: E402
from core_schema import Finding, ContractAnalysis            # noqa: E402


# ── Finding basics ───────────────────────────────────────────
def test_finding_id_is_stable_and_unique():
    a = Finding(clause_key="liability", finding="Uncapped.")
    b = Finding(clause_key="liability", finding="Uncapped.")
    c = Finding(clause_key="liability", finding="Something else.")
    assert a.finding_id == b.finding_id
    assert a.finding_id != c.finding_id


def test_statutory_finding_is_always_must_change():
    f = Finding(clause_key="deposit", kind=cs.KIND_STATUTORY,
                risk=cs.RISK_LOW, provenance=cs.PROV_DETERMINISTIC)
    assert f.negotiation_priority == cs.NEG_MUST, (
        "A void term is not a negotiating position regardless of how "
        "minor the drafting looks")


def test_deterministic_outranks_inferred_at_equal_severity():
    d = Finding(clause_key="a", risk=cs.RISK_HIGH,
                provenance=cs.PROV_DETERMINISTIC)
    i = Finding(clause_key="b", risk=cs.RISK_HIGH,
                provenance=cs.PROV_INFERRED)
    assert d.rank > i.rank


def test_roundtrip_through_dict_preserves_evidence_and_provenance():
    f = Finding(clause_key="entry", provenance=cs.PROV_DETERMINISTIC,
                authority="RTA s.27").add_evidence(quote="may enter at any time",
                                                   char_start=10, char_end=30)
    back = Finding.from_dict(f.to_dict())
    assert back.provenance == cs.PROV_DETERMINISTIC
    assert back.authority == "RTA s.27"
    assert back.evidence[0].quote == "may enter at any time"
    assert back.finding_id == f.finding_id


# ── Statutory normalisation ──────────────────────────────────
def test_statutory_flags_become_findings_with_authority_and_fix():
    flags = [{"statute": "RTA s.105 (deposits)",
              "flag": "Damage deposit detected.", "severity": "CRITICAL"}]
    text = "The Tenant shall pay a damage deposit of $2,000 on signing."
    out = cs.findings_from_statutory_flags(flags, text)
    assert len(out) == 1
    f = out[0]
    assert f.provenance == cs.PROV_DETERMINISTIC
    assert f.kind == cs.KIND_STATUTORY
    assert f.authority == "RTA s.105 (deposits)"
    assert f.authority_url, "Deterministic findings must be citable"
    assert f.alternative_language, "Statutory findings ship with a fix"
    assert "deposit" in f.primary_quote.lower(), (
        "Evidence must be located in the document, not asserted")


def test_medium_severity_maps_to_moderate_not_high():
    flags = [{"statute": "RTA s.108 (post-dated cheques)",
              "flag": "Post-dated cheques required.", "severity": "MEDIUM"}]
    f = cs.findings_from_statutory_flags(flags, "post-dated cheques required")[0]
    assert f.risk == cs.RISK_MODERATE


# ── Merge behaviour ──────────────────────────────────────────
def test_two_statutes_on_one_clause_stay_two_findings():
    """A probationary-period rule and a notice-period rule both touch
    the termination clause. Keying on clause_key alone dropped one of
    them silently, which is the worst way to lose a finding."""
    a = Finding(clause_key="termination", kind=cs.KIND_STATUTORY,
                provenance=cs.PROV_DETERMINISTIC, authority="ESA s.57-58",
                finding="Notice below the statutory minimum.")
    b = Finding(clause_key="termination", kind=cs.KIND_STATUTORY,
                provenance=cs.PROV_DETERMINISTIC, authority="ESA probation",
                finding="Probation denies notice past three months.")
    assert len(cs.merge_findings([a], [b])) == 2


def test_merge_collapses_duplicate_clause_and_upgrades_to_hybrid():
    det = Finding(clause_key="deposit", kind=cs.KIND_STATUTORY,
                  provenance=cs.PROV_DETERMINISTIC, risk=cs.RISK_CRITICAL,
                  finding="Illegal deposit.", authority="RTA s.105")
    inf = Finding(clause_key="deposit", kind=cs.KIND_STATUTORY,
                  provenance=cs.PROV_INFERRED, risk=cs.RISK_HIGH,
                  finding="Deposit may be a problem.",
                  authority="RTA s.105",       # same statute, two layers
                  business_consequence="Tenant can recover it at the LTB.")
    merged = cs.merge_findings([det], [inf])
    assert len(merged) == 1
    assert merged[0].provenance == cs.PROV_HYBRID
    assert merged[0].authority == "RTA s.105"
    assert merged[0].business_consequence, (
        "Merging must not lose the explanation from the absorbed finding")


def test_merge_keeps_firm_fallback_when_model_finding_outranks_policy():
    pol = Finding(clause_key="limitation_of_liability", risk=cs.RISK_HIGH,
                  provenance=cs.PROV_POLICY,
                  fallback_position="24 months of fees",
                  policy_deviation="Preferred: 12 months of fees")
    ai = Finding(clause_key="limitation_of_liability", risk=cs.RISK_CRITICAL,
                 provenance=cs.PROV_INFERRED, finding="Uncapped.")
    merged = cs.merge_findings([pol], [ai])
    assert len(merged) == 1
    assert merged[0].risk == cs.RISK_CRITICAL
    assert merged[0].fallback_position == "24 months of fees"
    assert merged[0].policy_deviation


def test_presence_beats_absence_for_the_same_clause():
    missing = Finding(clause_key="limitation_of_liability",
                      kind=cs.KIND_MISSING, provenance=cs.PROV_DETERMINISTIC,
                      risk=cs.RISK_HIGH, finding="No liability cap found.")
    present = Finding(clause_key="limitation_of_liability", kind=cs.KIND_RISK,
                      provenance=cs.PROV_INFERRED, risk=cs.RISK_CRITICAL,
                      finding="Liability is uncapped.")
    present.add_evidence(quote="The Supplier accepts unlimited liability")
    merged = cs.merge_findings([missing], [present])
    keys = [f.clause_key for f in merged]
    assert keys.count("limitation_of_liability") == 1, (
        "Showing 'missing' and 'present but bad' for one clause is the "
        "most confusing thing a reviewer can be given")
    assert "No liability cap found." in merged[0].rationale, (
        "The gap must be folded in, not discarded")


def test_merge_without_evidence_does_not_drop_the_missing_finding():
    missing = Finding(clause_key="confidentiality", kind=cs.KIND_MISSING,
                      provenance=cs.PROV_DETERMINISTIC, risk=cs.RISK_HIGH)
    unrelated = Finding(clause_key="confidentiality", kind=cs.KIND_RISK,
                        provenance=cs.PROV_INFERRED, risk=cs.RISK_LOW)
    merged = cs.merge_findings([missing], [unrelated])
    assert len(merged) == 2, (
        "Absence is only disproved by a quote, not by an unsupported "
        "model assertion")


# ── Scoring ──────────────────────────────────────────────────
def test_any_statutory_finding_forces_a_critical_score():
    a = ContractAnalysis()
    a.add(Finding(clause_key="pets", kind=cs.KIND_STATUTORY,
                  provenance=cs.PROV_DETERMINISTIC, risk=cs.RISK_LOW))
    assert a.risk_score() >= 70
    assert a.risk_level() == cs.RISK_CRITICAL


def test_empty_analysis_scores_zero():
    assert ContractAnalysis().risk_score() == 0


# ── X-Ray ────────────────────────────────────────────────────
def _lease_analysis():
    a = ContractAnalysis(contract_type="Residential Tenancy Agreement",
                         province="Ontario")
    a.add(Finding(clause_key="deposit", clause_label="Deposit",
                  kind=cs.KIND_STATUTORY, provenance=cs.PROV_DETERMINISTIC,
                  risk=cs.RISK_CRITICAL, authority="RTA s.105",
                  finding="Damage deposit is prohibited."))
    a.add(Finding(clause_key="maintenance", clause_label="Maintenance",
                  kind=cs.KIND_MISSING, provenance=cs.PROV_DETERMINISTIC,
                  risk=cs.RISK_HIGH, finding="No maintenance clause."))
    a.add(Finding(clause_key="parking", clause_label="Parking",
                  kind=cs.KIND_RISK, provenance=cs.PROV_INFERRED,
                  risk=cs.RISK_MODERATE, finding="Parking fee is unclear."))
    return a


def test_xray_puts_statutory_first_and_refuses_signature():
    x = xr.build_xray(_lease_analysis())
    assert x.signing_recommendation == xr.SIGN_DO_NOT
    assert x.critical and x.critical[0].authority == "RTA s.105"
    assert len(x.missing) == 1
    assert len(x.negotiable) == 1


def test_xray_never_lists_a_finding_in_two_columns():
    x = xr.build_xray(_lease_analysis())
    ids = ([f.finding_id for f in x.critical] +
           [f.finding_id for f in x.negotiable] +
           [f.finding_id for f in x.missing] +
           [f.finding_id for f in x.acceptable])
    assert len(ids) == len(set(ids))


def test_xray_counts_provenance_honestly():
    x = xr.build_xray(_lease_analysis())
    assert x.deterministic_count == 2
    assert x.inferred_count == 1


def test_clean_contract_reads_as_acceptable():
    a = ContractAnalysis()
    a.add(Finding(clause_key="notice", kind=cs.KIND_INFO, risk=cs.RISK_NONE))
    x = xr.build_xray(a)
    assert x.signing_recommendation == xr.SIGN_ACCEPTABLE


# ── Negotiation ──────────────────────────────────────────────
def test_statutory_items_get_no_fallback_position():
    a = _lease_analysis()
    pos = neg.build_position(a)
    statutory = [f for f in pos.must_change if f.kind == cs.KIND_STATUTORY]
    assert statutory
    assert all(not f.fallback_position for f in statutory), (
        "There is no negotiated version of a void term")
    assert "not negotiating positions" in pos.non_negotiable_note


def test_commercial_findings_receive_a_default_fallback():
    a = ContractAnalysis()
    a.add(Finding(clause_key="limitation_of_liability", risk=cs.RISK_HIGH,
                  provenance=cs.PROV_INFERRED, finding="Uncapped."))
    pos = neg.build_position(a)
    assert pos.strongly_prefer[0].fallback_position


def test_counteroffer_analysis_reports_what_actually_moved():
    ours = ContractAnalysis()
    ours.add(Finding(clause_key="limitation_of_liability", risk=cs.RISK_CRITICAL,
                     provenance=cs.PROV_INFERRED, finding="Uncapped."))
    ours.add(Finding(clause_key="indemnity", risk=cs.RISK_HIGH,
                     provenance=cs.PROV_INFERRED, finding="One-sided."))
    theirs = ContractAnalysis()
    theirs.add(Finding(clause_key="indemnity", risk=cs.RISK_MODERATE,
                       provenance=cs.PROV_INFERRED, finding="Still one-sided."))
    ra = neg.analyse_counteroffer(ours, theirs)
    assert [f.clause_key for f in ra.accepted] == ["limitation_of_liability"]
    assert [f.clause_key for f in ra.partial] == ["indemnity"]
    assert "accepted 1 of 2" in ra.summary
