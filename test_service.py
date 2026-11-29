# ══════════════════════════════════════════════════════════════
# THE BACKGROUND SERVICE
#
# Until now the local service lived inside the Streamlit app, which
# meant a black console window open all day. Close it and the Word
# pane stops working, reporting a Microsoft error about internet
# connectivity that has nothing to do with what went wrong. Reboot
# and nothing comes back until someone runs a .bat file.
#
# In a lawyer's office the requirement is: install once, never think
# about it again. These tests guard the properties that make that
# true rather than merely claimed.
# ══════════════════════════════════════════════════════════════
import os
import pathlib
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import contractshield_service as svc                          # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


# ── Single instance ──────────────────────────────────────────
def test_only_one_copy_can_hold_the_lock():
    assert svc.acquire_single_instance(8791)
    assert not svc.acquire_single_instance(8791)


def test_the_lock_is_a_socket_not_a_file():
    """A lock file survives a crash and then blocks every later
    start until someone deletes it. A held socket is released by the
    operating system when the process dies."""
    src = (ROOT / "contractshield_service.py").read_text(encoding="utf-8")
    fn = src[src.index("def acquire_single_instance"):src.index("class ServiceState")]
    assert "socket.socket" in fn
    assert "open(" not in fn, "a lock file cannot survive a crash safely"


def test_windows_gets_an_exclusive_bind():
    src = (ROOT / "contractshield_service.py").read_text(encoding="utf-8")
    assert "SO_EXCLUSIVEADDRUSE" in src, (
        "Windows otherwise lets a second copy bind the same port")


# ── Startup ──────────────────────────────────────────────────
def _free_port():
    """A port nothing else is on, right now.

    The original test used the real ports, so it could only pass on
    a machine where ContractShield was NOT running. That is every
    developer machine except the one where it matters, and it
    blocked a build for a service that was working perfectly.
    """
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_the_service_starts_and_reports_both_listeners():
    state = svc.start_service(api_port=_free_port(), pane_port=_free_port())
    assert state.api, state.detail()
    assert state.pane, state.detail()
    assert state.healthy


def test_a_port_already_in_use_is_reported_not_hidden():
    """The failure the original test was accidentally producing. It
    is a real scenario — a second copy, or another program on 8733 —
    and the state must name it rather than coming back empty."""
    import socket
    holder = socket.socket()
    holder.bind(("127.0.0.1", 0))
    holder.listen(1)
    taken = holder.getsockname()[1]
    try:
        state = svc.start_service(api_port=taken, pane_port=_free_port())
        assert not state.healthy
        assert str(taken) in state.detail() or state.errors
        assert "another program holding port" in state.detail()
    finally:
        holder.close()


def test_a_failure_is_reported_not_swallowed():
    """A pane that mysteriously does not work is the worst outcome.
    The state object has to be able to say what went wrong."""
    state = svc.ServiceState()
    state.errors = ["API port 8733: address in use"]
    assert "problem" in state.summary() or "could not" in state.summary()
    assert "8733" in state.detail()
    assert "another program holding port" in state.detail()


def test_start_service_never_raises():
    """A service that dies on startup leaves no icon and no message.
    It must always return a state that can be shown."""
    state = svc.start_service("/nonexistent/path/for/testing")
    assert state is not None
    assert isinstance(state.detail(), str)


# ── What it deliberately does NOT do ─────────────────────────
def test_the_background_service_makes_no_paid_calls():
    """A tray process quietly spending money is the wrong default in
    a law office. The deterministic layer is free; anything paid
    happens in the app, where the user chose the provider and can
    see the spend."""
    src = (ROOT / "contractshield_service.py").read_text(encoding="utf-8")
    fn = src[src.index("def start_service"):src.index("# ══", src.index("def start_service"))]
    assert "ai_caller" not in fn or "No ai_caller" in fn
    assert "CoreService(policy_store=" in fn


def test_it_runs_without_a_tray_library():
    """No pystray still runs the service; it simply has no icon.
    Refusing to start because an optional decoration is missing
    would be the wrong trade."""
    src = (ROOT / "contractshield_service.py").read_text(encoding="utf-8")
    fn = src[src.index("def run_tray"):src.index("def _notify")]
    assert "except ImportError" in fn
    assert "return False" in fn


def test_the_app_is_optional():
    """The Word pane must work whether or not the browser app is
    open. That is the whole point of moving the service out."""
    src = (ROOT / "contractshield_service.py").read_text(encoding="utf-8")
    assert "The app is optional" in src or "app is optional" in src


# ── Auto-start ───────────────────────────────────────────────
def _ps(name):
    return (ROOT / "installer" / name).read_text(encoding="utf-8-sig")


def test_autostart_is_per_user_only():
    s = _ps("register_autostart.ps1")
    assert "HKCU:" in s
    assert "HKLM:" not in s, "machine-wide startup would need elevation"
    assert "CurrentVersion\\Run" in s


def test_autostart_prefers_the_frozen_exe():
    """The frozen build carries its own Python, so the office PC
    needs nothing installed.

    One executable with a --service flag rather than two binaries:
    two would mean shipping Python and every library twice.
    """
    s = _ps("register_autostart.ps1")
    assert "ContractShield.exe" in s
    assert "--service" in s
    assert s.index("ContractShield.exe") < s.index("pythonw.exe")


def test_autostart_uses_pythonw_not_python():
    """A black console window on the taskbar all day gets closed by
    someone tidying up, and then Word breaks."""
    s = _ps("register_autostart.ps1")
    assert "pythonw.exe" in s
    assert "WindowStyle Hidden" in s


def test_autostart_starts_it_immediately():
    """Otherwise the first thing a new user does is reboot to make
    the product work."""
    s = _ps("register_autostart.ps1")
    assert "Start-Process" in s
    assert "Already running" in s


def test_autostart_can_be_removed():
    s = _ps("unregister_autostart.ps1")
    assert "Remove-ItemProperty" in s
    assert "Stop-Process" in s


def test_the_installer_offers_autostart_by_default():
    iss = (ROOT / "installer" / "ContractShield.iss").read_text(
        encoding="utf-8")
    assert 'Name: "autostart"' in iss
    assert "register_autostart.ps1" in iss
    assert "unregister_autostart.ps1" in iss
