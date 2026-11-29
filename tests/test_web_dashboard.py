"""Offline UI smoke tests; no external API calls."""
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP=str(Path(__file__).resolve().parents[1]/"web_app.py")

def test_locked_preview(monkeypatch):
    monkeypatch.setenv("CONTRACTSHIELD_PREVIEW_PASSWORD","synthetic-preview-password")
    app=AppTest.from_file(APP).run()
    assert not app.exception
    assert any(b.label=="Unlock preview" for b in app.button)
    assert not app.radio

def test_dashboard_navigation(monkeypatch):
    monkeypatch.setenv("CONTRACTSHIELD_PREVIEW_PASSWORD","synthetic-preview-password")
    monkeypatch.setenv("DEEPSEEK_API_KEY","offline-test-key")
    app=AppTest.from_file(APP).run()
    app.text_input[0].set_value("synthetic-preview-password")
    app.button[0].click().run()
    assert not app.exception
    app.checkbox(key="preview_consent").check().run()
    assert not app.exception
    nav=next(r for r in app.radio if r.label=="Workspace")
    for workspace in nav.options:
        app.radio[0].set_value(workspace).run()
        assert not app.exception,workspace
        assert any(h.value==workspace for h in app.header),workspace
    next(b for b in app.button if b.label=="Sign out").click().run()
    assert not app.exception
    assert any(b.label=="Unlock preview" for b in app.button)
