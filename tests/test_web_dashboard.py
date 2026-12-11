"""Offline UI smoke tests; no external API calls."""
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP=str(Path(__file__).resolve().parents[1]/"web_app.py")

def test_locked_preview(monkeypatch):
    monkeypatch.delenv("CONTRACTSHIELD_LOCAL_NO_PASSWORD", raising=False)
    monkeypatch.setenv("CONTRACTSHIELD_PREVIEW_PASSWORD","synthetic-preview-password")
    app=AppTest.from_file(APP).run()
    assert not app.exception
    assert any(b.label=="Unlock preview" for b in app.button)
    assert not app.radio

def test_dashboard_navigation(monkeypatch):
    monkeypatch.delenv("CONTRACTSHIELD_LOCAL_NO_PASSWORD", raising=False)
    monkeypatch.setenv("CONTRACTSHIELD_PREVIEW_PASSWORD","synthetic-preview-password")
    monkeypatch.setenv("DEEPSEEK_API_KEY","offline-test-key")
    app=AppTest.from_file(APP).run()
    app.text_input[0].set_value("synthetic-preview-password")
    app.button[0].click().run()
    assert not app.exception
    app.checkbox(key="preview_consent").check().run()
    assert not app.exception
    assert not app.radio
    assert any(h.value == "Upload your contract" for h in app.header)
    assert any(h.value == "Additional tools" for h in app.header)
    assert {"Compare versions", "Generate preliminary draft", "Prepare redacted preview"} <= {b.label for b in app.button}
    assert next(b for b in app.button if b.label == "Analyze my contract").disabled
    next(b for b in app.button if b.label=="Sign out").click().run()
    assert not app.exception
    assert any(b.label=="Unlock preview" for b in app.button)


def test_explicit_password_free_local_preview(monkeypatch):
    monkeypatch.setenv("CONTRACTSHIELD_LOCAL_NO_PASSWORD", "1")
    monkeypatch.delenv("CONTRACTSHIELD_PREVIEW_PASSWORD", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "offline-test-key")
    app = AppTest.from_file(APP).run()
    assert not app.exception
    assert not any(b.label == "Unlock preview" for b in app.button)
    app.checkbox(key="preview_consent").check().run()
    assert not app.exception
    assert not app.radio
    assert any(h.value == "Upload your contract" for h in app.header)
    assert any(h.value == "Additional tools" for h in app.header)
    next(b for b in app.button if b.label == "Clear session").click().run()
    assert not app.exception
    assert not app.radio

def test_missing_password_fails_closed_by_default(monkeypatch):
    monkeypatch.delenv("CONTRACTSHIELD_LOCAL_NO_PASSWORD", raising=False)
    monkeypatch.delenv("CONTRACTSHIELD_PREVIEW_PASSWORD", raising=False)
    app = AppTest.from_file(APP).run()
    assert not app.exception
    assert any("Preview is not configured" in e.value for e in app.error)
    assert not app.radio


def test_review_sections_share_one_analysis(monkeypatch):
    import streamlit as st
    import web_review
    import ai_provider
    from types import SimpleNamespace
    monkeypatch.setenv("CONTRACTSHIELD_LOCAL_NO_PASSWORD", "1")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "offline-test-key")
    source = ("SERVICE AGREEMENT. The Supplier accepts unlimited liability for all losses. "
              "Payment is due within thirty days. This Agreement is governed by Ontario law.")
    upload = SimpleNamespace(name="synthetic.txt", getvalue=lambda: source.encode())
    monkeypatch.setattr(st, "file_uploader", lambda *args, **kw: upload if kw.get("key") == "active_contract" else None)
    client = SimpleNamespace(with_options=lambda **kw: object())
    monkeypatch.setattr(ai_provider, "build_client", lambda *args: client)
    calls = []
    def review(text, province, role, caller, contract_type):
        calls.append(text)
        return {
            "summary": "Synthetic supplier agreement.",
            "issues": [{"title": "Liability", "quote": "unlimited liability", "risk": "high",
                        "priority": "essential", "explanation": "Uncapped exposure.",
                        "replacement": "Liability is limited to fees paid.", "rationale": "Limit exposure.",
                        "fallback": "Liability is limited to twice the fees paid.",
                        "release_status": "draft_for_review", "quality_warnings": []}],
            "rule_findings": [], "questions": ["Which cap is acceptable?"],
            "risk_indicator": 35, "disclaimer": "Synthetic test; not legal advice.",
            "review_context": {"contract_type": "Supply Agreement", "role": role, "province": province},
        }
    monkeypatch.setattr(web_review, "review", review)
    app = AppTest.from_file(APP).run()
    app.checkbox(key="preview_consent").check().run()
    next(s for s in app.selectbox if s.label == "Which party are you?").set_value("Seller / supplier").run()
    next(b for b in app.button if b.label == "Analyze my contract").click().run()
    assert not app.exception
    assert len(calls) == 1
    headings = {h.value for h in app.header}
    assert {"Your contract review", "Risks and suggested amendments", "Deadlines and obligations",
            "Both parties", "Financial intelligence", "Negotiation strategy", "Ask your contract",
            "Additional exports", "Additional tools"} <= headings
    assert not app.radio
    assert any(d.proto.label == "Download complete PDF report" for d in app.get("download_button"))
    app.run()
    assert not app.exception
    assert len(calls) == 1
    assert "Your contract review" in {h.value for h in app.header}
    upload.name = "different.txt"
    app.run()
    assert not app.exception
    assert "Your contract review" not in {h.value for h in app.header}
    assert len(calls) == 1
