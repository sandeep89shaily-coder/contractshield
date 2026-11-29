# ══════════════════════════════════════════════════════════════
# SHELL HANDLER
#
# Invoked by the Windows right-click menu:
#     Review with ContractShield
#
# Its whole job is to queue the file path and put the app in front
# of the user. Deliberately tiny and dependency-free, because it
# runs on a double-click with no console: anything that raises here
# looks to the user like the menu item did nothing.
#
#     pythonw shell_open.py "C:\path\to\contract.pdf"
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import os
import sys
import time
import urllib.error
import urllib.request

APP_URL = "http://localhost:8501"
HEALTH_URL = "http://127.0.0.1:8733/health"


def _app_is_running(timeout: float = 1.5) -> bool:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout):
            return True
    except Exception:
        return False


def _start_app(app_dir: str):
    """Launch run_app.bat detached, then wait for it to answer.

    A user who right-clicks a contract has not necessarily started
    ContractShield first, and telling them to go and start it would
    defeat the point of the menu item.
    """
    import subprocess
    bat = os.path.join(app_dir, "run_app.bat")
    if not os.path.exists(bat):
        return False
    try:
        creationflags = 0
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        subprocess.Popen([bat], cwd=app_dir, shell=True,
                         creationflags=creationflags)
    except Exception:
        return False

    for _ in range(60):            # first launch on a cold machine is slow
        if _app_is_running():
            return True
        time.sleep(1)
    return False


def _try_word_route(pdf_path: str, app_dir: str):
    """Convert a text-layer PDF and open it in Word.

    Returns the converted path when the document was genuinely
    converted, or None to fall through to the ordinary review path.
    A scan always falls through: see the module docstring in
    pdf_to_word.py for why converting one is worse than not.
    """
    try:
        import pdf_to_word
    except Exception:
        return None

    try:
        decision = pdf_to_word.route(pdf_path, want_word=True)
    except Exception:
        return None

    if decision.get("action") != "convert":
        return None

    result = pdf_to_word.convert_with_word(pdf_path)
    if not result.get("ok"):
        return None

    pdf_to_word.open_in_word(result["path"])
    return result["path"]


def _open_browser(marker: str = ""):
    """Open the app, forcing a reload if the tab is already open.

    Streamlit reads the intake queue when its script RUNS, and the
    script only runs on a page load. Opening a URL the browser
    already has open just focuses that tab — no navigation, no
    reload, no script run — so the queued file sat there and the
    user saw the upload box as though nothing had happened.

    A changing query string makes it a different URL, so the browser
    navigates and Streamlit runs.
    """
    import webbrowser
    url = f"{APP_URL}/?intake={marker}" if marker else APP_URL
    try:
        webbrowser.open(url, new=0, autoraise=True)
    except Exception:
        pass


def main(argv=None) -> int:
    """Queue the files and show the app.

    --word asks for the Word route: a text-layer PDF is converted and
    opened in Word so the pane can review it in place. A SCAN is never
    converted no matter what was asked for, because Word's converter
    would produce a document containing a picture of the contract and
    no text, which every rule would then read as clean.
    """
    argv = list(argv if argv is not None else sys.argv[1:])
    want_word = "--word" in argv
    argv = [a for a in argv if not a.startswith("--")]
    if not argv:
        return 2

    app_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, app_dir)
    import file_intake

    queued = []
    for path in argv:
        try:
            if want_word and path.lower().endswith(".pdf"):
                path = _try_word_route(path, app_dir) or path
            queued.append(file_intake.enqueue(path))
        except Exception:
            continue

    if not queued:
        return 1

    if not _app_is_running():
        _start_app(app_dir)

    _open_browser(queued[-1].get("id", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
