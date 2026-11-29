# ══════════════════════════════════════════════════════════════
# EMPLOYMENT AND CONSUMER PACKS
#
# These two cover the highest-volume review categories in Canada
# and they are the strongest deterministic ground in the product,
# because Ontario employment and consumer law is unusually
# bright-line: fixed percentages, fixed day counts, express
# non-waivability.
#
# As with every pack, half these tests assert silence. A rule that
# fires on a compliant agreement costs the reviewer time on every
# clean file and teaches them to skim.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import consumer_rules                                        # noqa: E402
import core_schema as cs                                     # noqa: E402
import employment_rules                                      # noqa: E402
from core_service import CoreService, detect_contract_type    # noqa: E402
from policy_store import PolicyStore, DEFAULT_POLICY          # noqa: E402


def _service():
    return CoreService(policy_store=PolicyStore(items=DEFAULT_POLICY))


def _authorities(a):
    return " | ".join(f.authority for f in a.statutory())


BAD_EMPLOYMENT = """EMPLOYMENT AGREEMENT
1. The Employee is employed as Operations Manager at an annual salary of
   $85,000 per year.
2. The Employer may terminate the Employee for cause at any time without notice
   or pay in lieu of notice, and the Employee shall forfeit all entitlements.
3. On termination without cause the Employee shall receive two (2) weeks
   notice.
4. Benefits shall cease on the date of termination.
5. The Employee shall receive 2% vacation pay.
6. The Employee is not entitled to overtime pay.
7. The Employee shall not solicit any client of the Employer, whether or not
   the Employee dealt with that client.
8. Probationary period of six (6) months during which the Employer may
   terminate at any time without notice.
"""

GOOD_EMPLOYMENT = """EMPLOYMENT AGREEMENT
1. The Employee is employed as Operations Manager at an annual salary of
   $85,000 per year.
2. The Employer may terminate the Employee's employment without notice or pay
   in lieu only where the Employee is guilty of wilful misconduct, disobedience
   or wilful neglect of duty that is not trivial and has not been condoned, as
   applied under the Employment Standards Act, 2000.
3. On termination without cause the Employee shall receive the greater of
   (a) the notice, pay in lieu, benefit continuation and severance pay required
   by the Employment Standards Act, 2000, and (b) four weeks of base salary.
4. The Employer shall continue benefit plan contributions throughout the
   statutory notice period.
5. The Employee is entitled to vacation and vacation pay in accordance with the
   Employment Standards Act, 2000, being not less than two weeks and 4% of
   gross wages.
6. The Employee shall be paid overtime in accordance with the Employment
   Standards Act, 2000.
7. For twelve months following the end of employment the Employee shall not
   solicit any client of the Employer with whom the Employee had material
   dealings during the last twelve months of employment.
8. The first three months of employment are probationary.
"""

BAD_RENOVATION = """HOME RENOVATION CONTRACT
This agreement is signed at the homeowner's residence.
Scope of work: kitchen renovation including cabinets and flooring.
Total price: $48,000. A deposit of 50% is payable on signing.
The price may be increased if additional costs are incurred.
All sales final. No refunds under any circumstances.
Any dispute shall be resolved by binding arbitration.
"""

GOOD_RENOVATION = """HOME RENOVATION CONTRACT
Supplier: Example Renovations Inc., 100 Main Street, Brampton, Ontario.
Telephone: 905-555-0100. This agreement is signed at the homeowner's residence.
Scope of work: kitchen renovation including cabinets and flooring.
Total price: $48,000, payable in stages against milestones of completion, with
a deposit of 10% on signing.
Work shall commence on or about May 1, 2026 and be completed by June 15, 2026.
You may cancel this agreement at any time during the period that ends ten (10)
days after the day you receive a written copy of the agreement. To cancel, give
notice of cancellation to the supplier at the address above by any method that
allows you to prove the date you gave notice.
No amount exceeding the estimate by more than 10% shall be charged, and any
additional work requires a written change order signed by the homeowner.
The owner shall retain a 10% statutory holdback from each payment in accordance
with the Construction Act.
Example Renovations Inc. carries liability insurance and a WSIB clearance
certificate.
"""


# ── Employment: fires where it should ────────────────────────
def test_just_cause_clause_below_the_esa_standard_is_critical():
    """The most consequential finding in Ontario employment drafting:
    under Waksdale one invalid termination provision voids them all."""
    a = _service().scan(BAD_EMPLOYMENT, province="Ontario")
    assert "Waksdale" in _authorities(a)
    f = next(x for x in a.statutory() if "Waksdale" in x.authority)
    assert f.risk == cs.RISK_CRITICAL
    assert f.alternative_language


def test_fixed_notice_with_no_statutory_floor_is_caught():
    a = _service().scan(BAD_EMPLOYMENT, province="Ontario")
    assert "s.57-58" in _authorities(a)


def test_benefits_ending_at_termination_is_caught():
    a = _service().scan(BAD_EMPLOYMENT, province="Ontario")
    assert "s.61" in _authorities(a)


def test_vacation_pay_below_four_percent_is_caught():
    a = _service().scan(BAD_EMPLOYMENT, province="Ontario")
    assert "s.33-35.2" in _authorities(a)


def test_overtime_exclusion_is_caught():
    a = _service().scan(BAD_EMPLOYMENT, province="Ontario")
    assert "s.22" in _authorities(a)


def test_probation_beyond_three_months_without_notice_is_caught():
    a = _service().scan(BAD_EMPLOYMENT, province="Ontario")
    assert "Probationary period" in _authorities(a)


def test_overbroad_non_solicit_is_caught():
    a = _service().scan(BAD_EMPLOYMENT, province="Ontario")
    assert "Non-solicitation scope" in _authorities(a)


def test_legal_number_style_is_read_correctly():
    """Legal drafting writes "six (6) months". Read literally the
    digits sit inside brackets the pattern does not expect, which
    silently defeated every numeric rule."""
    assert employment_rules._norm("six (6) months") == "6 months"
    assert employment_rules._norm("two (2) weeks notice") == "2 weeks notice"
    assert employment_rules._norm("twelve months") == "12 months"


def test_two_statutes_on_the_termination_clause_both_survive():
    """Notice and probation both attach to termination. Losing one to
    a key collision is the worst way to lose a finding."""
    a = _service().scan(BAD_EMPLOYMENT, province="Ontario")
    termination = [f for f in a.statutory() if f.clause_key == "termination"]
    assert len(termination) >= 2


# ── Employment: silent where it should be ────────────────────
def test_a_compliant_employment_agreement_produces_no_findings():
    a = _service().scan(GOOD_EMPLOYMENT, province="Ontario")
    assert not a.statutory(), (
        "False positives on a compliant agreement: " + _authorities(a))


def test_employment_pack_does_not_fire_outside_ontario():
    a = _service().scan(BAD_EMPLOYMENT, province="Alberta")
    assert not [f for f in a.statutory() if "ESA" in f.authority], (
        "The ESA is Ontario legislation; Alberta has no statutory severance "
        "regime at all")


# ── Consumer: fires where it should ──────────────────────────
def test_renovation_at_the_home_is_a_direct_agreement():
    a = _service().scan(BAD_RENOVATION, province="Ontario")
    assert "s.43" in _authorities(a), (
        "A renovation contract signed at the consumer's home is a direct "
        "agreement and carries a ten-day cooling-off period whether or not "
        "the contractor knows it")


def test_missing_prescribed_content_is_critical():
    """The exposure most parties do not know exists: a consumer
    agreement missing prescribed content is cancellable for a year."""
    a = _service().scan(BAD_RENOVATION, province="Ontario")
    f = next(x for x in a.statutory() if "prescribed content" in x.authority)
    assert f.risk == cs.RISK_CRITICAL
    assert "one year" in f.finding


def test_waiver_of_consumer_rights_is_caught():
    a = _service().scan(BAD_RENOVATION, province="Ontario")
    assert "s.7 (non-waivable" in _authorities(a)


def test_consumer_arbitration_clause_is_caught():
    a = _service().scan(BAD_RENOVATION, province="Ontario")
    assert "arbitration" in _authorities(a).lower()


def test_uncapped_price_escalation_is_caught():
    a = _service().scan(BAD_RENOVATION, province="Ontario")
    assert "s.42" in _authorities(a)


def test_missing_holdback_on_renovation_is_caught():
    a = _service().scan(BAD_RENOVATION, province="Ontario")
    assert "holdback" in _authorities(a).lower()


def test_large_upfront_deposit_is_flagged_but_only_moderately():
    a = _service().scan(BAD_RENOVATION, province="Ontario")
    f = next(x for x in a.statutory() if "deposit structure" in x.authority)
    assert f.risk == cs.RISK_MODERATE, (
        "A large deposit is a risk signal, not an illegal term")


# ── Consumer: silent where it should be ──────────────────────
def test_a_compliant_renovation_contract_produces_no_findings():
    a = _service().scan(GOOD_RENOVATION, province="Ontario")
    assert not a.statutory(), (
        "False positives on a compliant contract: " + _authorities(a))


def test_consumer_pack_does_not_fire_on_a_commercial_agreement():
    msa = ("MASTER SERVICES AGREEMENT between two corporations. The Supplier "
           "shall provide the services. All sales final. Any dispute shall be "
           "resolved by binding arbitration.")
    a = _service().scan(msa, province="Ontario")
    assert "CPA" not in _authorities(a), (
        "The Consumer Protection Act does not apply where the purchaser acts "
        "for business purposes")


# ── Detection across the new families ────────────────────────
def test_the_new_contract_families_are_recognised():
    samples = {
        "Shareholder Agreement":
            "UNANIMOUS SHAREHOLDER AGREEMENT. The Shareholders agree. Shotgun "
            "buy-sell provisions apply. Drag-along and tag-along rights.",
        "Franchise Agreement":
            "FRANCHISE AGREEMENT. The Franchisee shall pay a royalty to the "
            "Franchisor and comply with the operations manual. Disclosure "
            "document delivered under the Wishart Act.",
        "SaaS Agreement":
            "SOFTWARE AS A SERVICE AGREEMENT. Subscription term and uptime "
            "commitments. Customer data remains the customer's. Service level "
            "agreement attached. Access to the platform.",
        "Loan Agreement":
            "LOAN AGREEMENT. The Lender advances the principal amount to the "
            "Borrower. Events of default. Security interest granted.",
        "Asset Purchase Agreement":
            "ASSET PURCHASE AGREEMENT. The Purchased Assets and the Excluded "
            "Assets are listed. Assumed Liabilities are set out in Schedule B.",
        "Home Renovation Contract":
            "HOME RENOVATION CONTRACT for a kitchen remodel at the "
            "homeowner's residence. Building permit required. Scope of work "
            "attached.",
    }
    for expected, text in samples.items():
        got, _, _ = detect_contract_type(text)
        assert got == expected, f"{expected!r} was detected as {got!r}"


def test_every_detectable_family_has_a_checklist():
    import contract_profiles
    import core_service
    import rules_engine
    known = (set(contract_profiles.PROFILES)
             | set(contract_profiles.COMMERCIAL_TYPES)
             | set(rules_engine.CONTRACT_TYPE_PROFILES))
    for t in core_service.TYPE_SIGNALS:
        assert t in known, f"{t} can be detected but has no checklist"


# ── Registration integrity ───────────────────────────────────
def test_no_checker_raises_on_empty_or_junk_input():
    packs = (employment_rules.ONTARIO_EMPLOYMENT_RULES,
             consumer_rules.ONTARIO_CONSUMER_RULES)
    for pack in packs:
        for name, rule in pack.items():
            for text in ("", "   ", "notice " * 300, "deposit", "%"):
                rule["checker"](text.lower())


def test_all_new_rules_are_registered_and_gated():
    import rules_engine
    for name in employment_rules.ONTARIO_EMPLOYMENT_RULES:
        entry = rules_engine.STATUTORY_REDLINES[name]
        assert entry["provinces"] == ["Ontario"]
        assert "Employment Agreement" in entry["contract_types"]
    for name in consumer_rules.ONTARIO_CONSUMER_RULES:
        entry = rules_engine.STATUTORY_REDLINES[name]
        assert entry["provinces"] == ["Ontario"]
        assert "Home Renovation Contract" in entry["contract_types"]
