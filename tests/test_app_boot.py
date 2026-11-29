# ══════════════════════════════════════════════════════════════
# WHOLE-APP BOOT TEST
# Runs the entire Streamlit app headlessly via Streamlit's official
# AppTest harness. This executes app.py for real — imports, module-
# level code, sidebar construction — and fails on any exception.
# It is the runtime complement to the pyflakes static gate: pyflakes
# catches names that don't exist; this catches everything else that
# only explodes when the script actually runs.
# Skipped automatically where streamlit isn't installed (CI-light).
# ══════════════════════════════════════════════════════════════
import pathlib
import pytest

streamlit = pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(pathlib.Path(__file__).resolve().parent.parent / "app.py")


def test_app_boots_without_exceptions():
    at = AppTest.from_file(APP, default_timeout=90)
    at.run()
    errs = [e.value for e in at.exception]
    assert not errs, f"App raised during boot: {errs}"


def test_app_renders_credential_gate():
    # Without credentials the app must stop at the configuration gate,
    # not crash — and must have rendered sidebar controls up to it.
    at = AppTest.from_file(APP, default_timeout=90)
    at.run()
    assert len(at.sidebar.children) >= 1, "Sidebar rendered nothing"
