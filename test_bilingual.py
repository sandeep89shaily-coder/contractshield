# ══════════════════════════════════════════════════════════════
# BILINGUAL LAYER
#
# The equivalence checker is the capability nobody else in this
# market sells, and the tests that matter most are the ones proving
# it catches a number that changed in translation without a model
# call. The last test guards the boundary that keeps the product
# honest: French output is not Quebec coverage.
# ══════════════════════════════════════════════════════════════
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bilingual as bi                                       # noqa: E402
import core_schema as cs                                     # noqa: E402
from core_schema import ContractAnalysis, Finding             # noqa: E402

EN = """1. The Client shall pay each invoice within thirty (30) days of receipt.
2. Either party may terminate this Agreement on 60 days written notice.
3. The Supplier's total liability is limited to $50,000.
"""

FR_GOOD = """1. Le Client paie chaque facture dans les trente (30) jours de sa réception.
2. Chaque partie peut résilier la présente entente moyennant un préavis écrit de 60 jours.
3. La responsabilité totale du Fournisseur est limitée à 50 000 $.
"""

FR_BAD = """1. Le Client paie chaque facture dans les soixante (60) jours de sa réception.
2. Chaque partie peut résilier la présente entente moyennant un préavis écrit de 60 jours.
3. La responsabilité totale du Fournisseur est limitée à 50 000 $.
"""


def test_clause_splitting_finds_numbered_clauses():
    assert len(bi.split_clauses(EN)) == 3


def test_matching_versions_report_no_numeric_divergence():
    rep = bi.check_equivalence(EN, FR_GOOD)
    numeric = [d for d in rep.divergences if d.kind == "NUMERIC"]
    assert not numeric, [d.detail for d in numeric]


def test_changed_number_is_caught_locally_with_no_model():
    rep = bi.check_equivalence(EN, FR_BAD)
    numeric = [d for d in rep.divergences if d.kind == "NUMERIC"]
    assert numeric, "Thirty days in English and sixty in French must be caught"
    assert numeric[0].clause_index == 1
    assert numeric[0].severity == cs.RISK_CRITICAL


def test_french_number_words_are_understood():
    profile = bi._numeric_profile("dans les trente jours", "fr")
    assert 30.0 in profile


def test_missing_clause_in_one_version_is_critical():
    rep = bi.check_equivalence(EN, "1. Le Client paie chaque facture.")
    missing = [d for d in rep.divergences if d.kind == "MISSING"]
    assert missing and missing[0].severity == cs.RISK_CRITICAL


def test_divergences_become_ordinary_findings():
    rep = bi.check_equivalence(EN, FR_BAD)
    findings = bi.divergences_to_findings(rep)
    assert findings
    f = findings[0]
    assert f.provenance == cs.PROV_DETERMINISTIC
    assert f.recommended_position
    assert len(f.evidence) == 2, "Both language versions are the evidence"


def test_translation_keeps_the_source_language_intact():
    a = ContractAnalysis()
    a.add(Finding(clause_key="deposit", clause_label="Deposit",
                  finding="Damage deposit is prohibited.",
                  authority="RTA s.105"))
    fid = a.findings[0].finding_id
    bi.apply_translations(a, [{"id": fid, "finding": "Le dépôt est interdit.",
                               "clause_label": "Dépôt"}])
    f = a.findings[0]
    assert f.finding == "Damage deposit is prohibited."
    assert f.translations["fr"]["finding"] == "Le dépôt est interdit."
    assert bi.view(f, "fr")["finding"] == "Le dépôt est interdit."
    assert bi.view(f, "en")["finding"] == "Damage deposit is prohibited."


def test_authority_is_never_translated():
    a = ContractAnalysis()
    a.add(Finding(clause_key="deposit", authority="RTA s.105",
                  finding="Prohibited."))
    fid = a.findings[0].finding_id
    bi.apply_translations(a, [{"id": fid, "authority": "LLL art. 105",
                               "finding": "Interdit."}])
    assert bi.view(a.findings[0], "fr")["authority"] == "RTA s.105", (
        "A citation must stay citable in both languages")


def test_quebec_disclosure_is_attached_and_says_what_it_must():
    a = ContractAnalysis()
    a.add(Finding(clause_key="x", finding="y"))
    bi.apply_translations(a, [])
    note = a.meta["quebec_disclosure"]
    assert "Civil Code" in note or "Code civil" in note
    assert "Ontario" in note
    assert bi.disclosure("fr") != bi.disclosure("en")
