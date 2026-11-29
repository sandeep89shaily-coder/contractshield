# ══════════════════════════════════════════════════════════════
# STATIC ANALYSIS GATE
# Runs pyflakes across every module and fails the suite on any
# undefined name — the exact bug class that shipped in v8
# (PROVINCE_RULES / redact_personal_information missing from
# app.py's imports, crashing at startup and on the PI-redaction
# path). Compilation checks syntax; this checks that every name
# used actually exists. No zip ships without this passing.
# ══════════════════════════════════════════════════════════════
import subprocess
import sys
import pathlib

MODULES = [
    "app.py", "rules_engine.py", "ai_provider.py", "matter_store.py",
    "pipeda_compliance.py", "deal_context.py", "precedent_clauses.py",
    "clause_benchmarks.py",
    # Contract Intelligence Core (v9)
    "core_schema.py", "core_service.py", "xray.py", "negotiation.py",
    "drafting.py", "bilingual.py", "policy_store.py", "ocr_engine.py",
    "surfaces.py", "local_tls.py", "contract_profiles.py", "aps_rules.py", "precon_rules.py",
    "precon_profile.py", "employment_rules.py", "consumer_rules.py",
    "commercial_profiles.py", "completeness.py", "file_intake.py",
    "shell_open.py", "pdf_to_word.py", "contract_facts.py",
    "fact_extraction.py", "aps_facts.py", "doc_structure.py",
    "deal_failures.py", "contractshield_service.py", "launcher.py",
    "pilot_credentials.py", "data_residency.py",
]


def test_no_undefined_names():
    root = pathlib.Path(__file__).resolve().parent.parent
    targets = [str(root / m) for m in MODULES if (root / m).exists()]
    proc = subprocess.run(
        [sys.executable, "-m", "pyflakes", *targets],
        capture_output=True, text=True)
    undefined = [ln for ln in proc.stdout.splitlines()
                 if "undefined name" in ln]
    assert not undefined, (
        "Undefined names found — a missing import would crash at "
        "runtime:\n" + "\n".join(undefined))
