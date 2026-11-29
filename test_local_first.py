# ══════════════════════════════════════════════════════════════
# LOCAL-FIRST GUARANTEES
#
# Two claims on the website depend on this file staying green:
# that scanned documents are read on the user's machine, and that
# firm policy and negotiation history never leave it. The tests
# below are the ones that would fail if either claim stopped being
# true, which is why they assert on network behaviour rather than
# on output quality.
# ══════════════════════════════════════════════════════════════
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ocr_engine as ocr                                     # noqa: E402


class _Spy:
    """Stands in for Claude Vision and records whether it was called."""

    def __init__(self, text="text from the network"):
        self.called = False
        self.text = text

    def __call__(self, images):
        self.called = True
        return self.text


LEGAL_TEXT = ("RESIDENTIAL TENANCY AGREEMENT between the Landlord and the "
              "Tenant. The Tenant shall pay rent monthly. The parties agree "
              "that this Agreement is governed by the laws of Ontario and "
              "that each clause of the term shall survive. " * 3)


# ── The ladder ───────────────────────────────────────────────
def test_embedded_text_layer_short_circuits_everything():
    spy = _Spy()
    r = ocr.read_document(text_layer=LEGAL_TEXT, images=[object()],
                          page_count=1, allow_network_fallback=True,
                          vision_reader=spy)
    assert r.engine == ocr.ENGINE_TEXT_LAYER
    assert r.local_only
    assert not spy.called, "A readable text layer must never trigger OCR"
    assert "No OCR" in r.disclosure()


def test_network_fallback_is_off_by_default():
    spy = _Spy()
    r = ocr.read_document(text_layer="", images=[object()], page_count=1,
                          vision_reader=spy)
    assert not spy.called, (
        "Sending page images off the machine without asking is exactly the "
        "behaviour the privacy claim was cleaned up from")
    assert r.local_only
    assert r.engine == ocr.ENGINE_NONE


def test_failed_local_read_explains_how_to_fix_it_locally():
    r = ocr.read_document(text_layer="", images=[object()], page_count=1)
    note = " ".join(r.notes)
    assert "paddleocr" in note.lower(), (
        "The remedy offered first should be the local one")


def test_network_fallback_runs_only_on_explicit_consent():
    spy = _Spy()
    r = ocr.read_document(text_layer="", images=[object()], page_count=1,
                          allow_network_fallback=True, vision_reader=spy)
    assert spy.called
    assert r.engine == ocr.ENGINE_VISION
    assert not r.local_only
    assert "left this machine" in r.disclosure()


def test_disclosure_never_claims_local_when_the_network_was_used():
    r = ocr.OCRResult(text="x", engine=ocr.ENGINE_VISION, local_only=False)
    d = r.disclosure()
    assert "not transmitted" not in d
    assert "left this machine" in d


def test_sparse_text_layer_is_treated_as_no_text_layer():
    spy = _Spy()
    r = ocr.read_document(text_layer="Page 1", images=[object()], page_count=1,
                          allow_network_fallback=True, vision_reader=spy)
    assert r.engine != ocr.ENGINE_TEXT_LAYER
    assert spy.called


def test_readability_check_rejects_ocr_noise():
    assert not ocr._looks_readable("|||~~^^ 3 4 |||| ~~ 88 ^^^ ||| 22 ~~" * 20)
    assert ocr._looks_readable(LEGAL_TEXT)


def test_available_engines_always_includes_the_text_layer():
    assert ocr.ENGINE_TEXT_LAYER in ocr.available_engines()


# ── Firm policy stays local ──────────────────────────────────
def _policy_module():
    tmp = tempfile.mkdtemp()
    os.environ["POLICY_DB_PATH"] = os.path.join(tmp, "policy.db")
    for m in list(sys.modules):
        if m == "policy_store":
            del sys.modules[m]
    import policy_store
    return policy_store


def test_policy_deviation_is_detected_without_a_model():
    ps = _policy_module()
    store = ps.PolicyStore(items=ps.DEFAULT_POLICY)
    findings = store.evaluate(
        "The Supplier accepts unlimited liability for all losses.", "MSA")
    assert findings
    f = findings[0]
    assert f.provenance == "POLICY"
    assert f.recommended_position
    assert f.fallback_position
    assert f.primary_quote


def test_policy_prompt_block_contains_only_firm_positions():
    ps = _policy_module()
    block = ps.PolicyStore(items=ps.DEFAULT_POLICY).prompt_block()
    assert "Liability cap" in block
    assert "counterparty" not in block.lower()


def test_outcomes_are_encrypted_at_rest():
    ps = _policy_module()
    ps.init_db()
    ps.record_outcome("limitation_of_liability", "12 months of fees",
                      "18 months of fees", accepted=False,
                      contract_type="MSA")
    raw = open(ps.DB_PATH, "rb").read()
    assert b"18 months of fees" not in raw, (
        "Negotiation history is client information and must not sit in the "
        "database in plaintext")
    hist = ps.outcome_history("limitation_of_liability")
    assert hist[0]["final_accepted"] == "18 months of fees"


def test_outcome_summary_refuses_to_generalise_from_a_tiny_sample():
    ps = _policy_module()
    ps.init_db()
    ps.record_outcome("indemnity", "mutual", "one-way", False)
    summary = ps.outcome_summary("indemnity")
    assert "Not enough" in summary
    assert "%" not in summary, (
        "Reporting a percentage off one data point is worse than reporting "
        "nothing")
