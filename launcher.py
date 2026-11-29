# ══════════════════════════════════════════════════════════════
# CONTRACTSHIELD LAUNCHER
#
# One executable, two jobs, chosen by a flag:
#
#     ContractShield.exe            open the app
#     ContractShield.exe --service  run the background service
#
# One exe rather than two because PyInstaller would otherwise need
# a MERGE across two Analysis passes to avoid shipping Python and
# every library twice — several hundred megabytes of duplication,
# and a build that fails in ways that are hard to read. A flag costs
# nothing and keeps the bundle honest.
#
# The frozen layout puts the application's own .py files under
# app/ as DATA, because Streamlit executes its script from a file
# path rather than importing it. So the first job here is to make
# that directory importable before anything else runs.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import os
import sys


def app_dir() -> str:
    """Where the application's own files live.

    Frozen: sys._MEIPASS/app. Source: this directory. Written so the
    same launcher works either way, which is what lets the build be
    tested without freezing it first.
    """
    base = getattr(sys, "_MEIPASS", None)
    if base:
        packed = os.path.join(base, "app")
        if os.path.isdir(packed):
            return packed
        return base
    return os.path.dirname(os.path.abspath(__file__))


def _prepare_path() -> str:
    here = app_dir()
    if here not in sys.path:
        sys.path.insert(0, here)
    # Streamlit and several libraries resolve relative paths against
    # the working directory. A frozen exe launched from the Start
    # menu inherits whatever directory Windows felt like.
    try:
        os.chdir(here)
    except OSError:
        pass
    return here


def run_service(argv) -> int:
    _prepare_path()
    import contractshield_service
    return contractshield_service.main(argv)


def run_app() -> int:
    """Start Streamlit against app.py, in-process.

    Not a subprocess: a frozen exe re-invoking itself is how a
    PyInstaller build ends up with two copies of the interpreter
    running and a console window nobody asked for.
    """
    here = _prepare_path()
    script = os.path.join(here, "app.py")
    if not os.path.exists(script):
        _fatal(f"app.py was not found at {script}")
        return 1

    # The service is what the Word add-in talks to, so it should be
    # up whether or not anyone opened the app. Starting it here too
    # means a user who launches the app first is not left with a
    # dead pane.
    try:
        import contractshield_service
        if contractshield_service.acquire_single_instance():
            contractshield_service.start_service(here)
    except Exception:
        pass

    sys.argv = [
        "streamlit", "run", script,
        "--global.developmentMode=false",
        "--server.headless=false",
        "--browser.gatherUsageStats=false",
        "--server.fileWatcherType=none",
    ]
    from streamlit.web import cli as stcli
    return stcli.main()


def _fatal(message: str):
    """Say something visible. A windowed exe that dies silently is
    indistinguishable from one that never started."""
    sys.stderr.write(message + "\n")
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            0, message, "ContractShield", 0x10)
    except Exception:
        pass


def main(argv=None) -> int:
    argv = list(argv if argv is not None else sys.argv[1:])
    try:
        if "--service" in argv:
            return run_service([a for a in argv if a != "--service"])
        return run_app()
    except Exception as e:
        _fatal(f"ContractShield could not start.\n\n{type(e).__name__}: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
