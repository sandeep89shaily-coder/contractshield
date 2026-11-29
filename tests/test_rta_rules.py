# ══════════════════════════════════════════════════════════════
# ONTARIO RTA RULE PACK TESTS + type-aware architecture tests
# Trigger clauses are drawn from the live-test lease's actual bad
# provisions, so the engine now deterministically catches what the
# AI previously had to catch alone.
# ══════════════════════════════════════════════════════════════
import pytest
from rules_engine import (check_statutory_redlines, detect_clauses_present,
                          get_profile, MANDATORY_CLAUSES,
                          RESIDENTIAL_TENANCY_CLAUSES)

RT = "Residential Tenancy Agreement"
ON = "Ontario"


def rta_flags(text, ctype=RT, province=ON):
    return {f["statute"] for f in check_statutory_redlines(text, ctype, province)}


class TestDeposits:
    @pytest.mark.parametrize("clause", [
        "The Tenant shall provide a $500 security deposit before moving in.",
        "A damage deposit of one month's rent is required.",
        "The deposit will be returned at the end of the tenancy provided there is no damage to the property.",
    ])
    def test_illegal_deposits_flag(self, clause):
        assert "RTA s.105 (deposits)" in rta_flags(clause)

    @pytest.mark.parametrize("clause", [
        "The Tenant shall pay a rent deposit equal to one month's rent, applied to the last rental period.",
        "A last month's rent deposit of $2,400 bearing interest at the prescribed rate.",
        "",
    ])
    def test_lawful_deposit_silent(self, clause):
        assert "RTA s.105 (deposits)" not in rta_flags(clause)


class TestLateFees:
    @pytest.mark.parametrize("clause", [
        "A late payment fee of $100 will be charged if rent is not received within three days.",
        "If rent is late, a charge of $50 applies.",
        "A penalty applies to late rent.",
    ])
    def test_late_fees_flag(self, clause):
        assert "RTA s.134 (late fees)" in rta_flags(clause)

    def test_n4_language_silent(self):
        clause = ("If rent is unpaid, the Landlord may serve an N4 Notice "
                  "to End a Tenancy Early for Non-payment of Rent.")
        assert "RTA s.134 (late fees)" not in rta_flags(clause)


class TestEntry:
    @pytest.mark.parametrize("clause", [
        "The Landlord may enter the rental unit at any time between 8 a.m. and 8 p.m.",
        "The Landlord may enter without notice for inspections.",
        "The Landlord will attempt to provide the Tenant with advance notice whenever possible before it may enter.",
    ])
    def test_entry_violations_flag(self, clause):
        assert "RTA s.26-27 (entry)" in rta_flags(clause)

    def test_compliant_entry_silent(self):
        clause = ("The Landlord may enter only after providing at least 24 "
                  "hours' written notice stating the reason and time of entry.")
        assert "RTA s.26-27 (entry)" not in rta_flags(clause)


class TestLeaseBreakAndTermination:
    def test_remaining_rent_penalty_flags(self):
        clause = ("If the Tenant terminates early, the Tenant must pay the "
                  "remaining rent for the entire fixed term.")
        assert "RTA s.3 (lease-break penalty)" in rta_flags(clause)

    def test_mitigation_language_silent(self):
        clause = ("The Tenant remains responsible for rent until the unit "
                  "is re-let; the Landlord shall mitigate its losses.")
        assert "RTA s.3 (lease-break penalty)" not in rta_flags(clause)

    def test_thirty_day_termination_flags(self):
        clause = "Either party may terminate this Agreement on 30 days' written notice."
        assert "RTA ss.44,47-69 (termination)" in rta_flags(clause)

    def test_statute_deferring_termination_silent(self):
        clause = ("This tenancy may be terminated only in accordance with "
                  "the Residential Tenancies Act, 2006.")
        assert "RTA ss.44,47-69 (termination)" not in rta_flags(clause)


class TestPetsRepairsPostdated:
    @pytest.mark.parametrize("clause", [
        "No pets are permitted in the rental unit.",
        "Pets are prohibited without exception.",
        "If the Tenant keeps a pet without written permission, a $1,000 penalty applies.",
    ])
    def test_pet_bans_flag(self, clause):
        assert "RTA s.14 (pets)" in rta_flags(clause)

    def test_wear_and_tear_shift_flags(self):
        clause = ("The Tenant is responsible for all repairs under $300, "
                  "including repairs caused by normal wear and tear.")
        assert "RTA s.20/s.33 (repairs)" in rta_flags(clause)

    def test_negligence_damage_silent(self):
        clause = ("The Tenant is responsible for damage caused by the "
                  "wilful or negligent conduct of the Tenant or guests.")
        assert "RTA s.20/s.33 (repairs)" not in rta_flags(clause)

    def test_postdated_requirement_flags(self):
        clause = "The Tenant shall provide twelve post-dated cheques at signing."
        assert "RTA s.108 (post-dated cheques)" in rta_flags(clause)

    def test_voluntary_payment_silent(self):
        clause = "The Tenant may, at their option, pay by pre-authorized debit."
        assert "RTA s.108 (post-dated cheques)" not in rta_flags(clause)


class TestStandardLease:
    def test_absence_flags(self):
        clause = "This lease sets out the full agreement between the parties."
        assert "O.Reg 9/18 (Standard Lease)" in rta_flags(clause)

    def test_reference_silent(self):
        clause = ("This agreement supplements the Ontario Standard Lease "
                  "prescribed under O. Reg. 9/18.")
        assert "O.Reg 9/18 (Standard Lease)" not in rta_flags(clause)


class TestGating:
    """RTA rules must not leak into other contract types or provinces."""
    BAD_LEASE = ("A $500 security deposit and a $100 late payment fee apply. "
                 "The Landlord may enter at any time. No pets.")

    def test_ontario_residential_fires_fully(self):
        got = rta_flags(self.BAD_LEASE)
        assert {"RTA s.105 (deposits)", "RTA s.134 (late fees)",
                "RTA s.26-27 (entry)", "RTA s.14 (pets)"} <= got

    def test_commercial_lease_silent(self):
        assert not any("RTA" in s for s in
                       rta_flags(self.BAD_LEASE, "Commercial Lease", ON))

    def test_bc_residential_silent(self):
        # BC has its own RTA — Ontario pack must not fire
        assert not any("RTA" in s for s in
                       rta_flags(self.BAD_LEASE, RT, "British Columbia"))

    def test_unspecified_province_silent(self):
        assert not any("RTA" in s for s in rta_flags(self.BAD_LEASE, RT, ""))

    def test_commercial_rules_unaffected(self):
        # s.347 still fires regardless of the new pack
        got = check_statutory_redlines(
            "Interest at 40% per annum on overdue amounts.", RT, ON)
        assert any("s.347" in f["statute"] for f in got)


class TestTypeAwareChecklist:
    def test_residential_profile_differs_from_commercial(self):
        res, _, _ = get_profile(RT)
        com, _, _ = get_profile("Service Agreement")
        assert "pets" in res and "pets" not in com
        assert "ip_ownership" in com and "ip_ownership" not in res

    def test_residential_detection_uses_residential_keywords(self):
        text = ("Rent is $2,400 monthly. The Landlord may enter for "
                "inspection. No pets. The Tenant shall not sublet.")
        found = detect_clauses_present(text, RT)
        assert {"rent_and_deposit", "entry_rights", "pets",
                "assignment_subletting"} <= set(found)
        assert "ip_ownership" not in found

    def test_default_unchanged_for_commercial(self):
        # An UNRECOGNISED type must still fall back to the default
        # commercial set. Named types now carry their own checklists,
        # which is the point of the profile registry, so the guard is
        # on the fallback rather than on any particular named type.
        text = "Each party shall indemnify the other. Governing Law: Ontario."
        assert detect_clauses_present(text) == detect_clauses_present(
            text, "Some Unrecognised Contract Type")

    def test_live_test_lease_scenario(self):
        """The exact failure from the live test: the deterministic layer
        now catches what only the AI caught before."""
        lease = ("The Tenant shall provide a $500 security deposit. "
                 "A late payment fee of $100 will be charged if rent is "
                 "not received within three days. Either party may "
                 "terminate this Agreement by providing 30 days' written "
                 "notice. The Landlord may enter the rental unit at any "
                 "time between 8:00 a.m. and 8:00 p.m. The Tenant is "
                 "responsible for all repairs costing less than $300, "
                 "including normal wear and tear. If the Tenant keeps a "
                 "pet without written permission, the Tenant will be "
                 "charged a $1,000 penalty.")
        got = rta_flags(lease)
        expected = {"RTA s.105 (deposits)", "RTA s.134 (late fees)",
                    "RTA ss.44,47-69 (termination)", "RTA s.26-27 (entry)",
                    "RTA s.20/s.33 (repairs)", "RTA s.14 (pets)",
                    "O.Reg 9/18 (Standard Lease)"}
        assert expected <= got, expected - got
