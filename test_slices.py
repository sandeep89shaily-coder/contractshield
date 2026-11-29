# ══════════════════════════════════════════════════════════════
# VERTICAL SLICE TESTS
#
# Two documents run end to end through the same core: an Ontario
# residential lease (deterministic statutory findings) and a
# commercial MSA (model findings plus firm policy). If one schema
# genuinely carries both, every surface downstream works for both.
# These are the tests that justified building the core first.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core_schema as cs                                     # noqa: E402
import drafting                                              # noqa: E402
import negotiation as neg                                    # noqa: E402
import xray as xr                                            # noqa: E402
from core_service import CoreService                          # noqa: E402
from policy_store import PolicyStore, DEFAULT_POLICY          # noqa: E402

LEASE = """RESIDENTIAL TENANCY AGREEMENT
1. The Tenant shall pay a damage deposit of $2,000 plus first and last month rent.
2. A late fee of 15% per month applies to any overdue rent.
3. The Landlord may enter the unit at any time without notice.
4. No pets are permitted. Any pet results in immediate termination.
5. The Tenant may not break the lease. Early termination incurs a penalty of two months rent.
"""

MSA = """MASTER SERVICES AGREEMENT
5. LIABILITY. The Supplier accepts unlimited liability for all losses arising
   from this Agreement.
6. INDEMNITY. The Supplier shall indemnify and hold harmless the Client.
7. PAYMENT. The Client shall pay each proper invoice within sixty (60) days.
8. TERM. This Agreement shall automatically renew for successive one-year terms.
"""

MSA_AI = {
    "executive_summary": "Risk allocation is one-sided against the Supplier.",
    "verdict": "Do not sign as drafted.",
    "mandatory_clause_review": [
        {"clause": "Limitation of Liability",
         "clause_key": "limitation_of_liability", "status": "PRESENT",
         "risk": "CRITICAL", "issue": "Liability is uncapped and one-sided.",
         "consequence": "Exposure can exceed contract value many times over.",
         "recommendation": "Mutual cap at 12 months of fees.",
         "suggested_language": "Each party's aggregate liability is limited to "
                               "the fees paid in the 12 months preceding the claim.",
         "quote": "The Supplier accepts unlimited liability",
         "confidence": "HIGH"},
        {"clause": "Confidentiality", "clause_key": "confidentiality",
         "status": "MISSING", "risk": "HIGH",
         "issue": "No confidentiality obligations.", "confidence": "HIGH"},
    ],
    "high_exposure_issues": [
        {"title": "Auto-renewal without confirmation", "clause_key": "auto_renewal",
         "severity": "MODERATE", "issue": "Renews silently.",
         "recommendation": "Require positive written renewal."},
    ],
}


def _service():
    return CoreService(policy_store=PolicyStore(items=DEFAULT_POLICY))


# ══════════════════════════════════════════════════════════════
# Slice 1 — Ontario residential tenancy, deterministic only
# ══════════════════════════════════════════════════════════════
def test_lease_scan_needs_no_model_and_no_network():
    a = _service().scan(LEASE, "Residential Tenancy Agreement", "Ontario")
    assert a.statutory(), "The RTA pack must fire with no model configured"
    assert all(f.provenance in (cs.PROV_DETERMINISTIC, cs.PROV_POLICY)
               for f in a.findings)


def test_lease_fires_the_expected_rta_rules():
    a = _service().scan(LEASE, "Residential Tenancy Agreement", "Ontario")
    authorities = " ".join(f.authority for f in a.statutory())
    for expected in ("s.105", "s.134", "s.26-27", "s.14"):
        assert expected in authorities, f"Expected an RTA {expected} flag"


def test_every_lease_statutory_finding_carries_evidence_and_a_fix():
    a = _service().scan(LEASE, "Residential Tenancy Agreement", "Ontario")
    for f in a.statutory():
        assert f.authority_url, f"{f.authority} is not citable"
        assert f.alternative_language, f"{f.authority} has no replacement text"
        assert f.negotiation_priority == cs.NEG_MUST


def test_lease_xray_refuses_signature_and_explains_why():
    x = xr.build_xray(_service().scan(LEASE, "Residential Tenancy Agreement",
                                      "Ontario"))
    assert x.signing_recommendation == xr.SIGN_DO_NOT
    assert x.statutory_count >= 4
    assert "void" in x.headline.lower()
    text = xr.render_text(x)
    assert "verified against statute" in text.lower()


def test_commercial_benchmarks_do_not_leak_into_a_lease():
    a = _service().scan(LEASE, "Residential Tenancy Agreement", "Ontario")
    labels = " ".join(f.clause_label.lower() for f in a.findings)
    for commercial_only in ("intellectual property", "force majeure",
                            "limitation of liability"):
        assert commercial_only not in labels, (
            f"'{commercial_only}' is a commercial checklist item and has no "
            f"business being demanded of a residential tenancy")


def test_province_gate_holds_outside_ontario():
    a = _service().scan(LEASE, "Residential Tenancy Agreement", "Alberta")
    rta = [f for f in a.statutory() if "RTA" in f.authority]
    assert not rta, "Ontario RTA rules must not fire on an Alberta tenancy"


# ══════════════════════════════════════════════════════════════
# Slice 2 — commercial MSA, model findings plus firm policy
# ══════════════════════════════════════════════════════════════
def test_msa_policy_rules_fire_without_a_model():
    a = _service().scan(MSA, "Master Services Agreement", "Ontario", "Supplier")
    policy = [f for f in a.findings if f.provenance == cs.PROV_POLICY]
    assert policy, "Firm policy deviations must be detected locally"
    assert any(f.clause_key == "limitation_of_liability" for f in policy)


def test_msa_full_analysis_produces_one_finding_per_clause():
    a = _service().analyze(MSA, "Master Services Agreement", "Ontario",
                           "Supplier", ai_json=MSA_AI)
    keys = [f.clause_key for f in a.findings]
    assert keys.count("limitation_of_liability") == 1, (
        "Policy, checklist and model all touched this clause; the reviewer "
        "must see one finding")


def test_msa_liability_finding_carries_every_contributor():
    a = _service().analyze(MSA, "Master Services Agreement", "Ontario",
                           "Supplier", ai_json=MSA_AI)
    f = next(x for x in a.findings if x.clause_key == "limitation_of_liability")
    assert f.risk == cs.RISK_CRITICAL          # from the model
    assert f.fallback_position                  # from firm policy
    assert f.policy_deviation                   # from firm policy
    assert f.alternative_language               # drop-in replacement
    assert f.primary_quote                      # located in the document


def test_msa_negotiation_ladder_is_ordered_and_has_fallbacks():
    a = _service().analyze(MSA, "Master Services Agreement", "Ontario",
                           "Supplier", ai_json=MSA_AI)
    pos = neg.build_position(a)
    assert pos.must_change
    assert all(f.fallback_position for f in pos.must_change), (
        "Nothing statutory here, so every must-change item should have a "
        "position we can retreat to")
    assert not pos.non_negotiable_note


def test_msa_survives_a_failed_model_call():
    a = _service().analyze(MSA, "Master Services Agreement", "Ontario",
                           "Supplier", ai_json={})
    assert a.meta.get("ai_unavailable")
    assert a.findings, "The deterministic layer must still deliver findings"


# ══════════════════════════════════════════════════════════════
# One schema, both documents
# ══════════════════════════════════════════════════════════════
def test_both_slices_serialise_through_the_same_shape():
    svc = _service()
    lease = svc.scan(LEASE, "Residential Tenancy Agreement", "Ontario").to_dict()
    msa = svc.analyze(MSA, "Master Services Agreement", "Ontario", "Supplier",
                      ai_json=MSA_AI).to_dict()
    assert lease.keys() == msa.keys()
    for d in (lease, msa):
        for f in d["findings"]:
            assert {"clause_key", "kind", "risk", "provenance", "evidence",
                    "finding_id"} <= set(f.keys())


def test_service_http_payload_roundtrips():
    svc = _service()
    payload = svc.scan_json({"text": LEASE,
                             "contract_type": "Residential Tenancy Agreement",
                             "province": "Ontario"})
    import json
    restored = cs.ContractAnalysis.from_dict(json.loads(json.dumps(payload)))
    assert len(restored.findings) == len(payload["findings"])
    assert restored.statutory()


# ══════════════════════════════════════════════════════════════
# Drafting self-review closes the loop on our own output
# ══════════════════════════════════════════════════════════════
def test_self_review_catches_an_illegal_clause_in_our_own_draft():
    bad_draft = ("RESIDENTIAL TENANCY AGREEMENT\n"
                 "1. The Tenant shall pay a damage deposit of $1,500.\n"
                 "2. A late fee of $50 applies to overdue rent.\n")
    spec = drafting.DraftSpec(contract_type="Residential Tenancy Agreement",
                              province="Ontario")
    review = drafting.self_review(bad_draft, spec, _service())
    assert review.statutory(), (
        "A drafting tool that cannot catch its own illegal deposit clause "
        "is a liability")


def test_requirement_check_flags_an_ignored_instruction():
    spec = drafting.DraftSpec(
        contract_type="Consulting Agreement", province="Ontario",
        requirements=["intellectual property transfers after final payment"])
    conflicts = drafting.check_requirements(
        "1. The Consultant shall provide services for a fee.", spec)
    assert conflicts and conflicts[0]["severity"] == "HIGH"


def test_requirement_check_passes_when_the_draft_addresses_it():
    spec = drafting.DraftSpec(
        contract_type="Consulting Agreement", province="Ontario",
        requirements=["intellectual property transfers after final payment"])
    draft = ("3. INTELLECTUAL PROPERTY. All intellectual property in the "
             "deliverables transfers to the Client upon final payment.")
    assert not [c for c in drafting.check_requirements(draft, spec)
                if c["severity"] == "HIGH"]


def test_drafting_without_a_model_fails_honestly():
    spec = drafting.DraftSpec(contract_type="Consulting Agreement")
    result = drafting.draft_and_review(spec, _service(), ai_caller=None)
    assert not result.passed
    assert not result.text
    assert "model access" in result.requirement_conflicts[0]["requirement"]


# ══════════════════════════════════════════════════════════════
# CONTRACT TYPE DETECTION
#
# Every rule in the engine is gated on contract type. The Word pane
# hands over text with no context, so when it passed an empty type
# the service fell through to the commercial checklist: a
# residential lease was told it was missing an IP ownership clause,
# and its illegal deposit, illegal late fee and no-notice entry
# clause were never checked at all. Zero statutory findings on a
# lease full of them.
#
# That is the v8 failure mode returning through a new surface, and
# it is the reason detection now runs before any rule does.
# ══════════════════════════════════════════════════════════════
from core_service import detect_contract_type                  # noqa: E402

REAL_LEASE = """RESIDENTIAL TENANCY AGREEMENT
Parties. Landlord: Michael Brown. Tenant: David Wilson.
Rental Property: 123 Example Street, Brampton, Ontario
1. Term. The tenancy begins September 1, 2026 for one year.
2. Rent. Monthly rent of $2,400 payable on the first day of each month.
3. Deposit. The Tenant shall pay a damage deposit of $2,400.
4. Late payment. A late fee of $75 applies to rent not paid on time.
5. Entry. The Landlord may enter the rental unit at any time.
6. Pets. No pets are permitted in the rental unit.
"""


def test_a_lease_is_recognised_as_a_lease():
    ctype, confidence, _ = detect_contract_type(REAL_LEASE)
    assert ctype == "Residential Tenancy Agreement"
    assert confidence >= 8


def test_an_msa_is_not_mistaken_for_a_lease():
    ctype, _, _ = detect_contract_type(MSA)
    assert ctype != "Residential Tenancy Agreement"


def test_detection_declines_rather_than_guessing_on_thin_text():
    ctype, _, _ = detect_contract_type("This agreement is made between A and B.")
    assert ctype == "", "A weak signal must not become a confident wrong answer"


def test_word_style_call_with_no_type_still_fires_the_rta_pack():
    """The exact call the Word pane makes: text and province only."""
    a = _service().scan(REAL_LEASE, province="Ontario")
    assert a.contract_type == "Residential Tenancy Agreement"
    authorities = " ".join(f.authority for f in a.statutory())
    for expected in ("s.105", "s.134", "s.26-27", "s.14"):
        assert expected in authorities, (
            f"RTA {expected} did not fire on a lease submitted the way Word "
            f"submits it")


def test_word_style_call_does_not_demand_commercial_clauses_of_a_lease():
    a = _service().scan(REAL_LEASE, province="Ontario")
    labels = " ".join(f.clause_label.lower() for f in a.findings)
    for wrong in ("ip ownership", "intellectual property",
                  "limitation of liability", "indemnity", "auto-renewal"):
        assert wrong not in labels, (
            f"'{wrong}' was demanded of a residential tenancy — the commercial "
            f"checklist leaked in because the type was not detected")


def test_an_explicit_type_always_beats_detection():
    a = _service().scan(REAL_LEASE, contract_type="Master Services Agreement",
                        province="Ontario")
    assert a.contract_type == "Master Services Agreement", (
        "A user correcting the type in the pane must be obeyed")


def test_uncertain_detection_is_reported_not_hidden():
    a = _service().scan("This agreement is made between A and B.",
                        province="Ontario")
    assert a.meta.get("type_uncertain"), (
        "The pane needs to know detection was weak so it can ask the user")


# ══════════════════════════════════════════════════════════════
# GENERAL-PURPOSE COVERAGE
#
# The product must review any contract, not only the ones with a
# rule pack. Two failures are being guarded against here:
#
#   1. Measuring a document against a checklist written for a
#      different kind of document. An Agreement of Purchase and Sale
#      told it lacks an indemnity clause is worse than no output,
#      because it trains the reviewer to ignore the tool.
#   2. Reporting "0 statutory findings" without saying whether that
#      means the contract is clean or nobody has written the rules.
#      Those are different facts and only one of them is reassuring.
# ══════════════════════════════════════════════════════════════
import contract_profiles                                       # noqa: E402

APS = """AGREEMENT OF PURCHASE AND SALE
(Residential - Ontario)
This Agreement of Purchase and Sale dated this 10th day of March, 2026.
BETWEEN: John Smith (the "Buyer") AND Michael Brown (the "Seller")
1. The Buyer agrees to purchase the property for a purchase price of $850,000.
2. The Buyer submits a deposit of $50,000 to be held in trust by the brokerage.
3. This offer is irrevocable until 11:59 p.m. on March 12, 2026.
4. The completion date shall be June 1, 2026.
5. Title shall be good and marketable, free from all encumbrances.
"""


def test_an_aps_is_recognised():
    assert detect_contract_type(APS)[0] in (
        "Purchase Agreement", "Agreement of Purchase and Sale")


def test_an_aps_is_never_asked_for_commercial_clauses():
    a = _service().scan(APS, province="Ontario")
    labels = " ".join(f.clause_label.lower() for f in a.findings)
    for wrong in ("indemnity", "limitation of liability", "ip ownership",
                  "force majeure", "auto-renewal"):
        assert wrong not in labels, (
            f"'{wrong}' has no place in an agreement of purchase and sale")


def test_an_aps_is_checked_against_the_things_that_actually_go_wrong():
    """Each gap must be reported — by EITHER layer.

    A statutory rule and a checklist item can name the same clause.
    Where the rule has already reported it, the checklist entry is
    suppressed, because one gap shown twice at two severities
    teaches a reviewer that the list repeats itself. So this asserts
    coverage across both, not membership of one.
    """
    a = _service().scan(APS, province="Ontario")
    labels = " ".join(f.clause_label.lower() for f in a.findings)
    for expected in ("requisition", "condition", "hst", "chattels",
                     "adjustments"):
        assert expected in labels, f"nothing reported {expected} at all"


def test_no_gap_is_reported_by_both_layers():
    a = _service().scan(APS, province="Ontario")
    seen = [f.clause_label.lower() for f in a.findings]
    for term in ("requisition", "residency", "hst"):
        hits = [l for l in seen if term in l]
        assert len(hits) <= 1, f"{term} reported twice: {hits}"


def test_present_aps_clauses_are_not_reported_missing():
    a = _service().scan(APS, province="Ontario")
    labels = " ".join(f.clause_label.lower() for f in a.missing())
    for present in ("purchase price", "irrevocable", "completion date"):
        assert present not in labels, (
            f"'{present}' is in the document but was reported missing")


def test_an_unknown_document_type_gets_no_checklist_at_all():
    odd = ("SETTLEMENT AND MUTUAL RELEASE. The parties resolve all claims "
           "between them arising from the incident of 4 May 2025 and each "
           "releases the other from further liability in respect of it.")
    a = _service().scan(odd, province="Ontario")
    assert not a.missing(), (
        "Better to say nothing than to measure a release against a checklist "
        "written for a services agreement")
    assert a.meta.get("checklist_note"), (
        "And the user must be told why the list is empty")


def test_every_profile_is_internally_consistent():
    """Labels and keywords must cover every clause in the list.

    A profile may carry EXTRA labels for conditional clauses — a
    status certificate is required of a condominium sale and of
    nothing else, so it keeps its label and keywords but stays out
    of the default list. What must never happen is a clause in the
    list with no label or no keywords, because that clause can then
    be reported missing with no name and no way to be found present.
    """
    conditional = set(getattr(contract_profiles,
                              "APS_CONDITIONAL_CLAUSES", {}))
    for name, profile in contract_profiles.PROFILES.items():
        clauses = set(profile["clauses"])
        assert clauses <= set(profile["labels"]), (
            f"{name}: a clause in the list has no label")
        assert clauses <= set(profile["keywords"]), (
            f"{name}: a clause in the list has no keywords")
        extra = set(profile["labels"]) - clauses
        assert extra <= conditional, (
            f"{name}: labels for clauses that are neither required nor "
            f"conditional: {sorted(extra - conditional)}")
        for key, words in profile["keywords"].items():
            assert words, f"{name}.{key} has no keywords, so it can never match"


def test_a_conditional_clause_is_demanded_only_when_it_applies():
    svc = _service()
    condo = svc.scan(
        "AGREEMENT OF PURCHASE AND SALE for Unit 1204, Level 12, together "
        "with its appurtenant interest in the common elements of the "
        "condominium. The Buyer agrees to purchase for $500,000.",
        contract_type="Purchase Agreement", province="Ontario")
    land = svc.scan(
        "AGREEMENT OF PURCHASE AND SALE for vacant land being part of the "
        "Road Allowance. The Buyer agrees to purchase for $20,471.71.",
        contract_type="Purchase Agreement", province="Ontario")
    # Reported by whichever layer gets there first: the statutory
    # rule covers it where the document names a condominium, and the
    # checklist covers it otherwise. What matters is that it is
    # raised for the condo and not for the land.
    assert any("status certificate" in f.clause_label.lower()
               for f in condo.findings)
    assert not any("status certificate" in f.clause_label.lower()
                   for f in land.findings), (
        "A road allowance is not a condominium")


def test_coverage_report_distinguishes_clean_from_unchecked():
    """Both leases and purchase agreements now have statutory packs;
    a document type with none must report zero so the pane can say
    "not checked" rather than implying "nothing wrong"."""
    svc = _service()
    for covered in ("Residential Tenancy Agreement", "Purchase Agreement"):
        cov = svc.coverage(covered, "Ontario")
        assert cov["has_dedicated_pack"], f"{covered} has no dedicated pack"
        assert not cov["checklist_is_generic"]

    uncovered = svc.coverage("Non-Disclosure Agreement", "Ontario")
    assert not uncovered["has_dedicated_pack"], (
        "An NDA has no pack of its own. The general interest-rate rule "
        "applies to every contract and must not be counted as coverage, or "
        "an unchecked document reads as a clean bill of health")


def test_coverage_is_attached_to_every_scan():
    a = _service().scan(APS, province="Ontario")
    assert "coverage" in a.meta
    assert a.meta["coverage"]["contract_type"]


def test_full_review_reports_whether_ai_was_available():
    payload = _service().analyze_json({"text": APS, "province": "Ontario"})
    assert "ai_available" in payload, (
        "The pane needs to know whether the AI half of the review ran")


# ══════════════════════════════════════════════════════════════
# DOCUMENT COMPLETENESS
#
# The most dangerous output this product can produce is silence on a
# document that is simply unfilled. Every rule reasons about what a
# clause says; a blank says nothing, so every rule stays quiet and
# the template reads as a clean contract.
# ══════════════════════════════════════════════════════════════
import completeness                                            # noqa: E402

BLANK_APS = """ONTARIO RESIDENTIAL PURCHASE AND SALE AGREEMENT
1. THE PARTIES AND PROPERTY This Agreement of Purchase and Sale dated this ____
day of ______________, 20___, between [SELLER NAME(S)] (the "Vendor") and
[BUYER NAME(S)] (the "Purchaser"), who agree to buy and sell the real property
municipally known as: [Street Address, City, Ontario, Postal Code]
2. PURCHASE PRICE The Purchase Price is $__________________ Canadian Dollars,
payable by the Purchaser as follows: a deposit of $______________ submitted via
wire transfer to the Listing Brokerage within 24 hours of acceptance, to be held
in trust pending completion.
3. SCHEDULING & COMPLETION DATE This Agreement shall be completed on or before
the ____ day of __________, 20___ (the "Completion Date").
"""


def test_blank_price_deposit_and_closing_date_are_all_critical():
    a = _service().scan(BLANK_APS, province="Ontario")
    blanks = {f.clause_label: f for f in a.findings
              if f.source_module == "completeness"}
    for expected in ("Blank: the purchase price", "Blank: the deposit amount",
                     "Blank: the completion or closing date"):
        assert expected in blanks, f"{expected} not reported"
        assert blanks[expected].risk == cs.RISK_CRITICAL


def test_blank_findings_are_deterministic_and_evidenced():
    a = _service().scan(BLANK_APS, province="Ontario")
    for f in a.findings:
        if f.source_module == "completeness":
            assert f.provenance == cs.PROV_DETERMINISTIC
            assert f.primary_quote, f"{f.clause_label} has no evidence"


def test_placeholder_brackets_count_as_blanks():
    findings = completeness.check(
        "between [SELLER NAME(S)] and [BUYER NAME(S)] for the property.")
    assert findings


def test_tbd_and_angle_placeholders_are_recognised():
    for text in ("The completion date shall be TBD.",
                 "The purchase price is <insert amount>.",
                 "The deposit is [TO BE DETERMINED]."):
        assert completeness.check(text), f"missed a placeholder in {text!r}"


def test_a_completed_agreement_reports_no_blanks():
    complete = ("AGREEMENT OF PURCHASE AND SALE between John Smith and Michael "
                "Brown. The purchase price is $850,000. A deposit of $50,000 "
                "is held in trust by the brokerage. The completion date shall "
                "be June 1, 2026.")
    assert not completeness.check(complete), (
        "A finished agreement must produce no blank findings")


def test_a_mostly_blank_document_is_called_a_template_once():
    """Forty separate gap findings would bury everything else; one
    statement of the document's condition is more useful."""
    template = "Name: ____ Address: ____ Date: ____ " * 8
    findings = completeness.check(template)
    template_findings = [f for f in findings
                         if f.clause_key == "document_is_a_template"]
    assert len(template_findings) == 1


def test_completeness_summary_is_attached_for_the_pane():
    a = _service().scan(BLANK_APS, province="Ontario")
    assert a.meta["completeness"]["blank_count"] > 0


def test_completeness_runs_on_every_contract_type():
    lease = ("RESIDENTIAL TENANCY AGREEMENT. The monthly rent is $______ "
             "payable to the Landlord.")
    a = _service().scan(lease, province="Ontario")
    assert any(f.source_module == "completeness" for f in a.findings), (
        "Blanks matter on every contract type, not only purchase agreements")


def test_completeness_never_raises_on_odd_input():
    for text in ("", "   ", "_" * 5000, "[" * 200, "<>" * 100):
        completeness.check(text)
        completeness.summary(text)


# ══════════════════════════════════════════════════════════════
# BLANK DETECTION ON A COMPLETED AGREEMENT
#
# The first real filled-in purchase agreement reported its
# $1,250,000.00 purchase price as blank. Two causes, both worth
# guarding: signature rules were counted as gaps, and a term
# mentioned twice was judged on the mention that had no value beside
# it rather than the one that did.
# ══════════════════════════════════════════════════════════════
FILLED_FOR_BLANKS = """ONTARIO RESIDENTIAL PURCHASE AND SALE AGREEMENT
1. THE PARTIES This Agreement dated this 17th day of August, 2026, between
Jonathan D. Miller (the "Vendor") and Sarah A. Jenkins (the "Purchaser"), for
the real property municipally known as: 124 Maplewood Drive, Brampton, Ontario.
2. PURCHASE PRICE The Purchase Price is $1,250,000.00 Canadian Dollars, payable
as follows: a deposit of $62,500.00 submitted via wire transfer within 24 hours.
3. COMPLETION DATE This Agreement shall be completed on or before the 30th day
of September, 2026 (the "Completion Date").

_______________________          _______________________
Jonathan D. Miller (Vendor)      Sarah A. Jenkins (Purchaser)
"""


def test_a_filled_agreement_reports_no_blanks_at_all():
    assert not completeness.check(FILLED_FOR_BLANKS), (
        "False blanks on a completed agreement: "
        + str([f.clause_label for f in completeness.check(FILLED_FOR_BLANKS)]))


def test_signature_rules_are_not_counted_as_blanks():
    """A line of nothing but underscores is a rule someone drew. A
    genuine blank sits mid-sentence with words either side."""
    assert completeness.summary(FILLED_FOR_BLANKS)["blank_count"] == 0


def test_a_term_filled_at_one_mention_is_not_blank_at_another():
    """"the Completion Date" appears again as a defined-term
    reference with no date beside it. That second mention was being
    read as the term being blank."""
    text = ('This Agreement shall be completed on or before the 30th day of '
            'September, 2026 (the "Completion Date"). Notice of the Completion '
            'Date shall be given in writing. _______________')
    labels = [f.clause_label for f in completeness.check(text)]
    assert "Blank: the completion or closing date" not in labels


def test_a_genuinely_blank_template_still_reports_everything():
    """The fixes must not have bought silence at the cost of the
    finding that matters."""
    labels = [f.clause_label for f in completeness.check(BLANK_APS)]
    for expected in ("Blank: the purchase price", "Blank: the deposit amount",
                     "Blank: the completion or closing date"):
        assert expected in labels
