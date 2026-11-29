# ══════════════════════════════════════════════════════════════
# STATUTORY RULE TEST SUITE — ContractShield
#
# Verifies the deterministic Canadian-law checks in rules_engine.py.
# Categories per rule:
#   - triggers:      must flag
#   - non-triggers:  must stay silent
#   - near-misses:   just inside/outside the statutory line
#   - xfail gaps:    known limitations, documented here so roadmap
#                    item 7 (rule-engine upgrades) has an executable
#                    definition of done. When item 7 lands, these
#                    flip to passing and the xfail marks come off.
#
# Run:  pytest tests/ -v
# ══════════════════════════════════════════════════════════════
import pytest
from rules_engine import check_statutory_redlines, detect_clauses_present

S347 = "Criminal Code s.347 / Bill C-46 (interest cap)"
ESA5 = "Ontario ESA s.5 (non-waivable minimums)"
B27  = "Ontario Bill 27 (non-compete ban)"
CAPP = "Construction Act prompt payment (Ontario)"


def flagged(text, ctype=""):
    return {f["statute"] for f in check_statutory_redlines(text, ctype, "Ontario")}


# ──────────────────────────────────────────────────────────────
# Criminal Code s.347 / Bill C-46 — 35% APR cap
# ──────────────────────────────────────────────────────────────
class TestS347Triggers:
    @pytest.mark.parametrize("clause", [
        "The outstanding balance bears interest at 36% per annum.",
        "Interest shall accrue at a rate of 40% per year on overdue amounts.",
        "A finance charge of 48% annually applies to unpaid invoices.",
        "Late amounts bear interest at 59% p.a. until paid.",
        "Default interest of 60% per annum applies.",
        "The Borrower shall pay interest of 120% per annum on default.",
        # monthly rates that annualize above 35%
        "Overdue accounts are charged 3% per month.",              # 36%
        "Interest of 3.5% per month applies to arrears.",           # 42%
        "A service charge of 5% per month is payable on balances.", # 60%
        "10% per month shall accrue on all unpaid sums.",           # 120%
        # decimals
        "Interest accrues at 35.5% per annum.",
        "2.95% per month applies to overdue balances.",             # 35.4%
    ])
    def test_rates_above_cap_flag(self, clause):
        assert S347 in flagged(clause)


class TestS347NonTriggers:
    @pytest.mark.parametrize("clause", [
        "Interest at 24% per annum applies to overdue amounts.",
        "Late payments bear interest at 18% per year.",
        "A rate of 35% per annum applies.",                # exactly at cap — not above
        "Overdue accounts are charged 2% per month.",      # 24%
        "1.5% per month applies to unpaid balances.",      # 18%
        "Interest of 2.9% per month accrues on arrears.",  # 34.8% — just under
        "The prime rate plus 2% per annum applies.",
        "No interest is payable on late amounts.",
        "The Contractor shall complete 100% of the Work.",         # % without rate context
        "Liquidated damages equal 10% of the Contract Price.",
        "",
    ])
    def test_rates_at_or_below_cap_silent(self, clause):
        assert S347 not in flagged(clause)


class TestS347NearMisses:
    def test_just_over_cap_flags(self):
        assert S347 in flagged("Interest at 35.01% per annum applies.")

    def test_monthly_just_under_silent(self):
        # 2.91% * 12 = 34.92
        assert S347 not in flagged("Charges of 2.91% per month apply.")

    def test_monthly_just_over_flags(self):
        # 2.93% * 12 = 35.16
        assert S347 in flagged("Charges of 2.93% per month apply.")


class TestS347KnownGaps:
    """Executable definition-of-done for roadmap item 7 (APR engine)."""

    def test_compounded_monthly_effective_apr(self):
        clause = ("Interest at 2.6% per month, compounded monthly, "
                  "applies to all overdue amounts.")
        assert S347 in flagged(clause)

    def test_weekly_rate(self):
        assert S347 in flagged("A charge of 1% per week applies to arrears.")

    def test_spelled_out_rate(self):
        assert S347 in flagged(
            "Interest at forty percent per annum applies to overdue sums.")

    def test_non_adjacent_percentage_stays_silent(self):
        # Words between the % and the period keyword defeat the pattern —
        # verified precise, so this is a plain passing test.
        clause = "The Supplier shall review pricing at 100% list annually."
        assert S347 not in flagged(clause)

    def test_adjacent_non_interest_percentage_false_positive(self):
        clause = "Fees shall be reviewed and adjusted 100% annually."
        assert S347 not in flagged(clause)


# ──────────────────────────────────────────────────────────────
# Ontario Bill 27 — employee non-compete ban
# ──────────────────────────────────────────────────────────────
class TestBill27Triggers:
    @pytest.mark.parametrize("clause", [
        "The Employee shall not engage in any non-compete restricted business.",
        "This non-compete covenant survives termination for two years.",
        "A noncompete restriction applies for 12 months post-employment.",
        "The Employee agrees not to compete with the Employer in Ontario.",
        "The Employee shall not operate any competing business within 50 km.",
        "Non-competition: the Employee will not compete during employment.",
    ])
    def test_noncompete_in_employment_flags(self, clause):
        assert B27 in flagged(clause, "Employment Contract")


class TestBill27NonTriggers:
    def test_wrong_contract_type_silent(self):
        clause = "The Contractor shall not operate a competing business."
        assert B27 not in flagged(clause, "Service Agreement")
        assert B27 not in flagged(clause, "")

    @pytest.mark.parametrize("clause", [
        "The Employee shall not solicit clients of the Employer for 12 months.",
        "A non-solicitation covenant applies post-termination.",
        "The Employee shall maintain the confidentiality of trade secrets.",
        "Salary is competitive with market rates.",  # 'competitive' != 'competing business'
        "",
    ])
    def test_adjacent_covenants_silent(self, clause):
        assert B27 not in flagged(clause, "Employment Contract")


class TestBill27KnownGaps:
    def test_paraphrased_noncompete(self):
        clause = ("Following termination, the Employee shall not engage in "
                  "any business activities similar to those of the Employer "
                  "within the Greater Toronto Area for eighteen months.")
        assert B27 in flagged(clause, "Employment Contract")

    def test_executive_carveout_awareness(self):
        clause = ("The Chief Executive Officer shall not compete with the "
                  "Company for two years after termination.")
        flags = [f for f in check_statutory_redlines(clause, "Employment Contract", "Ontario")
                 if f["statute"] == B27]
        assert flags and "executive" in flags[0]["flag"].lower()


# ──────────────────────────────────────────────────────────────
# Ontario ESA s.5 — non-waivable minimums (absence check)
# ──────────────────────────────────────────────────────────────
class TestESA5:
    def test_absence_flags(self):
        clause = "The Employee may be terminated on two weeks' notice."
        assert ESA5 in flagged(clause, "Employment Contract")

    @pytest.mark.parametrize("clause", [
        "Notice shall not be less than the Employment Standards Act minimums.",
        "Termination entitlements comply with ESA minimum requirements.",
        "The greater of contractual notice or minimum notice under statute.",
    ])
    def test_esa_reference_silent(self, clause):
        assert ESA5 not in flagged(clause, "Employment Contract")

    def test_wrong_contract_type_silent(self):
        assert ESA5 not in flagged("Terminable on 30 days notice.", "Service Agreement")


# ──────────────────────────────────────────────────────────────
# Construction Act (Ontario) — 28-day prompt payment
# ──────────────────────────────────────────────────────────────
class TestConstructionPromptPayment:
    @pytest.mark.parametrize("clause", [
        "Invoices are payable net 60 from receipt.",
        "Payment terms: net 45.",
        "The Owner shall make payment within 60 days of a proper invoice.",
        "Payment within 90 days of invoice approval.",
        "net 30 payment terms apply to all invoices.",  # 30 > 28
    ])
    def test_terms_beyond_28_days_flag(self, clause):
        assert CAPP in flagged(clause, "Construction Contract")

    @pytest.mark.parametrize("clause", [
        "Invoices are payable net 28 from receipt of a proper invoice.",
        "Payment within 28 days of a proper invoice.",
        "Payment within 14 days of certification.",
        "net 21 payment terms apply.",
        "The Contractor shall submit invoices monthly.",
        "",
    ])
    def test_compliant_terms_silent(self, clause):
        assert CAPP not in flagged(clause, "Construction Contract")

    def test_wrong_contract_type_silent(self):
        assert CAPP not in flagged("Invoices payable net 90.", "Service Agreement")

    def test_spelled_out_days(self):
        assert CAPP in flagged(
            "Payment within sixty days of a proper invoice.",
            "Construction Contract")


# ──────────────────────────────────────────────────────────────
# Engine robustness
# ──────────────────────────────────────────────────────────────
class TestEngineRobustness:
    def test_multiple_rules_fire_together(self):
        clause = ("The Employee shall not compete with the Employer. "
                  "Overdue wages bear interest at 40% per annum.")
        got = flagged(clause, "Employment Contract")
        assert S347 in got and B27 in got and ESA5 in got

    def test_broken_rule_does_not_crash_engine(self, monkeypatch):
        import rules_engine
        broken = dict(rules_engine.STATUTORY_REDLINES)
        broken["_test_broken_rule"] = {
            "patterns": [r'contract'],
            "check": lambda m: (_ for _ in ()).throw(ValueError("boom")),
            "flag": "x", "severity": "LOW",
        }
        monkeypatch.setattr(rules_engine, "STATUTORY_REDLINES", broken)
        # Must not raise, and healthy rules must still fire
        out = rules_engine.check_statutory_redlines(
            "This contract bears interest at 50% per annum.")
        assert any(f["statute"] == S347 for f in out)

    def test_case_insensitive(self):
        assert S347 in flagged("INTEREST AT 40% PER ANNUM APPLIES.")


# ──────────────────────────────────────────────────────────────
# Clause detection sanity (boundary keywords)
# ──────────────────────────────────────────────────────────────
class TestClauseDetection:
    def test_detects_common_clauses(self):
        text = ("Governing Law: Ontario. Each party shall indemnify the "
                "other. Confidentiality obligations survive termination. "
                "Payment terms are net 28.")
        found = detect_clauses_present(text)
        assert "governing_law" in found
        assert "indemnity" in found
        assert "confidentiality" in found

    def test_boundary_keyword_no_substring_false_positive(self):
        # 'rate' must not match inside 'pirate'; 'fee' not inside 'coffee'
        found = detect_clauses_present(
            "The pirate served coffee to the crew.")
        assert "payment_terms" not in found
        assert "interest_late_fees" not in found


# ──────────────────────────────────────────────────────────────
# Item 7 upgrade lock-in: new capabilities get their own coverage
# ──────────────────────────────────────────────────────────────
class TestItem7Upgrades:
    def test_daily_rate_annualizes(self):
        # 0.15%/day ≈ 54.75% simple APR
        assert S347 in flagged("A charge of 0.15% per day accrues on overdue amounts.")

    def test_compounded_flag_reports_effective_rate(self):
        flags = check_statutory_redlines(
            "Interest at 2.6% per month, compounded monthly, on overdue amounts.")
        f = next(f for f in flags if f["statute"] == S347)
        assert "compounded" in f["flag"] and "36." in f["flag"]

    def test_spelled_rate_with_per_cent(self):
        assert S347 in flagged("Interest of forty per cent per annum applies to the loan.")

    def test_low_compounded_rate_stays_silent(self):
        # 1.5%/mo compounded = 19.6% — under the cap either way
        assert S347 not in flagged(
            "Interest at 1.5% per month, compounded monthly, on arrears.")

    def test_paraphrase_variants(self):
        for clause in [
            "shall not engage in any enterprise similar to the Employer's",
            "shall not carry on activities similar to those of the Company",
            "agrees to a restraint of trade for twelve months",
        ]:
            assert B27 in flagged(clause, "Employment Contract"), clause

    def test_executive_note_only_when_executive_present(self):
        flags = check_statutory_redlines(
            "The Employee shall not compete for one year.",
            "Employment Contract", "Ontario")
        f = next(f for f in flags if f["statute"] == B27)
        assert "executive" not in f["flag"].lower()

    def test_spelled_days_variants(self):
        assert CAPP in flagged("Invoices payable within forty five days.",
                               "Construction Contract")
        assert CAPP not in flagged("Payment within twenty one days.",
                                   "Construction Contract")

    def test_all_fourteen_jurisdictions_present(self):
        from rules_engine import PROVINCE_RULES
        expected = {"Ontario", "British Columbia", "Alberta", "Quebec",
                    "Manitoba", "Saskatchewan", "Nova Scotia", "New Brunswick",
                    "Prince Edward Island", "Newfoundland and Labrador",
                    "Yukon", "Northwest Territories", "Nunavut", "Federal"}
        assert expected.issubset(set(PROVINCE_RULES))
