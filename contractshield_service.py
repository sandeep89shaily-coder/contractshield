# ══════════════════════════════════════════════════════════════
# CONTRACTSHIELD SERVICE — the thing nobody should have to think
# about
#
# Until now the local service lived inside the Streamlit app, which
# meant a black console window open all day. Close it and the Word
# pane stops working, reporting a Microsoft error about internet
# connectivity that has nothing to do with what went wrong. Reboot
# and nothing comes back until someone runs a .bat file.
#
# That is a demo setup. In a lawyer's office the requirement is:
# install once, never think about it again.
#
# So the service runs on its own, starts with Windows, and puts a
# small icon in the tray so a user can see it is alive and stop it
# if they want to. The Streamlit app becomes optional — something
# you open to review a document in the browser, not something the
# Word add-in depends on.
#
# DESIGN CONSTRAINTS
#
#   • No console window. A black box on the taskbar all day gets
#     closed by someone tidying up, and then Word breaks.
#   • Fails visibly, not silently. If a port is taken the tray icon
#     and its menu say so, because the alternative is a pane that
#     mysteriously does not work.
#   • Degrades rather than refusing. No tray library installed
#     still runs the service; it just has no icon.
#   • Single instance. Two copies fighting over a port is the
#     Windows-specific bug already fixed at the socket level, and
#     this is the layer that stops it happening at all.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import logging
import os
import socket
import sys
import threading
import time
import webbrowser

APP_URL = "http://localhost:8501"
LOCK_PORT = 8735          # held open purely to mark "already running"

_log = logging.getLogger("contractshield.service")


# ══════════════════════════════════════════════════════════════
# Single instance
# ══════════════════════════════════════════════════════════════
_lock_socket = None


def acquire_single_instance(port: int = LOCK_PORT) -> bool:
    """Hold a loopback port for as long as this process lives.

    A lock FILE survives a crash and then blocks every later start
    until someone deletes it. A held socket cannot: when the process
    dies the port is released by the operating system.
    """
    global _lock_socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if os.name == "nt":
        try:
            s.setsockopt(socket.SOL_SOCKET,
                         getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
        except OSError:
            pass
    try:
        s.bind(("127.0.0.1", port))
        s.listen(1)
    except OSError:
        s.close()
        return False
    _lock_socket = s
    return True


# ══════════════════════════════════════════════════════════════
# The service itself
# ══════════════════════════════════════════════════════════════
class ServiceState:
    def __init__(self):
        self.api = None
        self.pane = None
        self.errors = []
        self.started_at = None

    @property
    def healthy(self) -> bool:
        return bool(self.api and self.pane)

    def summary(self) -> str:
        if self.healthy:
            return "ContractShield is running"
        if self.api or self.pane:
            return "ContractShield is running with a problem"
        return "ContractShield could not start"

    def detail(self) -> str:
        lines = [
            f"Review service: {self.api or 'not running'}",
            f"Word pane host: {self.pane or 'not running'}",
        ]
        lines.extend(self.errors)
        if not self.healthy:
            lines.append("")
            lines.append("The usual cause is another program holding port "
                         "8733 or 8734, or a second copy of ContractShield "
                         "already running.")
        return "\n".join(lines)


def start_service(app_dir: str = None, api_port: int = None,
                  pane_port: int = None) -> ServiceState:
    """Bring up both listeners. Never raises.

    The ports are settable so a test can use free ones. Without
    that, the suite could only pass on a machine where
    ContractShield was NOT running — which is every developer
    machine except the one where it matters, and it blocked a build
    for a service that was working perfectly.
    """
    app_dir = app_dir or os.path.dirname(os.path.abspath(__file__))
    if app_dir not in sys.path:
        sys.path.insert(0, app_dir)

    state = ServiceState()
    try:
        import core_service
        import policy_store

        try:
            policy_store.seed_defaults()
        except Exception as e:
            _log.info("Policy store unavailable: %s", e)

        # No ai_caller here. The background service runs the free
        # deterministic layer; anything that costs money happens in
        # the app, where the user chose the provider and can see the
        # spend. A tray process quietly making paid calls would be
        # the wrong default in a law office.
        kwargs = {"asset_root": app_dir}
        if api_port:
            kwargs["api_port"] = api_port
        if pane_port:
            kwargs["pane_port"] = pane_port
        status = core_service.serve_all(
            core_service.CoreService(policy_store=policy_store.PolicyStore()),
            **kwargs)
        state.api = status.get("api")
        state.pane = status.get("pane")
        state.errors = list(status.get("errors", []))
    except Exception as e:
        state.errors.append(str(e))

    state.started_at = time.time()
    return state


# ══════════════════════════════════════════════════════════════
# Tray icon
# ══════════════════════════════════════════════════════════════
def _icon_image(healthy: bool):
    """The shield, green when healthy and amber when not.

    Drawn rather than loaded so the tray works from a frozen build
    with no image file on disk.
    """
    from PIL import Image, ImageDraw

    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    colour = (22, 96, 60, 255) if healthy else (201, 80, 10, 255)
    m = size * 0.10
    w = size - 2 * m
    top = m
    d.polygon([(m + w * 0.5, top), (size - m, top + w * 0.18),
               (size - m, top + w * 0.52), (m + w * 0.5, size - m),
               (m, top + w * 0.52), (m, top + w * 0.18)], fill=colour)
    lw = max(2, int(size * 0.075))
    if healthy:
        d.line([(size * .34, size * .50), (size * .46, size * .62),
                (size * .68, size * .36)], fill=(255, 255, 255, 255),
               width=lw, joint="curve")
    else:
        d.line([(size * .5, size * .30), (size * .5, size * .56)],
               fill=(255, 255, 255, 255), width=lw)
        d.ellipse([size * .46, size * .62, size * .54, size * .70],
                  fill=(255, 255, 255, 255))
    return img


def run_tray(state: ServiceState, app_dir: str):
    """Show a tray icon. Returns False if pystray is unavailable."""
    try:
        import pystray
    except ImportError:
        return False

    def open_app(icon=None, item=None):
        _launch_app(app_dir)

    def show_status(icon=None, item=None):
        _notify(icon, state.summary(), state.detail())

    def quit_service(icon=None, item=None):
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("Open ContractShield", open_app, default=True),
        pystray.MenuItem("Status", show_status),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", quit_service),
    )
    icon = pystray.Icon(
        "ContractShield",
        _icon_image(state.healthy),
        state.summary(),
        menu,
    )
    icon.run()
    return True


def _notify(icon, title, message):
    try:
        icon.notify(message[:200], title)
    except Exception:
        _log.info("%s: %s", title, message)


def _launch_app(app_dir: str, marker: str = ""):
    """Open the Streamlit app, starting it if it is not up.

    The app is optional: the Word pane works without it. This is the
    door for someone who wants to review a document in the browser.
    """
    import urllib.request
    url = f"{APP_URL}/?intake={marker}" if marker else APP_URL
    try:
        urllib.request.urlopen(APP_URL, timeout=1.5)
        webbrowser.open(url)
        return
    except Exception:
        pass

    import subprocess
    bat = os.path.join(app_dir, "run_app.bat")
    if os.path.exists(bat):
        try:
            subprocess.Popen([bat], cwd=app_dir, shell=True)
        except Exception as e:
            _log.warning("Could not start the app: %s", e)

    def _open_when_ready():
        for _ in range(60):
            try:
                urllib.request.urlopen(APP_URL, timeout=1.5)
                webbrowser.open(url)
                return
            except Exception:
                time.sleep(1)

    threading.Thread(target=_open_when_ready, daemon=True).start()


# ══════════════════════════════════════════════════════════════
# Entry point
# ══════════════════════════════════════════════════════════════
def main(argv=None) -> int:
    argv = list(argv if argv is not None else sys.argv[1:])
    app_dir = os.path.dirname(os.path.abspath(__file__))

    log_dir = os.path.join(
        os.environ.get("APPDATA") or os.path.expanduser("~"),
        "ContractShield")
    try:
        os.makedirs(log_dir, exist_ok=True)
        logging.basicConfig(
            filename=os.path.join(log_dir, "service.log"),
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s")
    except Exception:
        logging.basicConfig(level=logging.INFO)

    if not acquire_single_instance():
        _log.info("Already running; exiting.")
        if "--quiet" not in argv:
            _launch_app(app_dir)
        return 0

    state = start_service(app_dir)
    _log.info("%s | %s", state.summary(),
              state.detail().replace("\n", " | "))

    if "--no-tray" in argv:
        while True:                       # service only, for testing
            time.sleep(3600)

    if not run_tray(state, app_dir):
        _log.info("pystray unavailable; running without a tray icon.")
        while True:
            time.sleep(3600)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
