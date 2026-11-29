# ══════════════════════════════════════════════════════════════
# FILE INTAKE — right-click a PDF, review it
#
# Most contracts arrive as PDFs. Spellbook, the market leader, only
# works on .docx inside Word: a PDF in a lawyer's inbox is outside
# what it can touch at all. That is a deliberate choice for their
# buyer, who drafts in Word. It is the wrong choice for a solo or a
# paralegal, who receives a signed lease as a scan.
#
# So the PDF becomes the primary path here rather than the
# workaround. Right-click any contract in File Explorer, choose
# "Review with ContractShield", and it is read and queued. No Word,
# no conversion, no upload box.
#
# The file is read on this machine. Nothing about this path sends a
# document anywhere: the queue is a local directory, the extraction
# is local, and any model call downstream happens under the
# provider and redaction settings already configured.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import json
import os
import time
import uuid

QUEUE_DIRNAME = "intake"
MAX_QUEUE_AGE_SECONDS = 60 * 60 * 6      # stale entries are dropped
SUPPORTED_EXTENSIONS = frozenset({".pdf", ".docx", ".doc", ".txt", ".rtf"})


def data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.local/share")
    d = os.path.join(base, "ContractShield", QUEUE_DIRNAME)
    os.makedirs(d, exist_ok=True)
    return d


def queue_path(directory: str = None) -> str:
    return directory or data_dir()


# ══════════════════════════════════════════════════════════════
# Writing to the queue (called by the shell handler)
# ══════════════════════════════════════════════════════════════
def enqueue(file_path: str, directory: str = None) -> dict:
    """Record a file for the running app to pick up.

    Only the PATH is written, never the contents. The queue lives in
    the user's own AppData and holds nothing a stray backup could
    leak; the document itself stays where the user put it.
    """
    d = queue_path(directory)
    abs_path = os.path.abspath(file_path)
    ext = os.path.splitext(abs_path)[1].lower()

    entry = {
        "id": uuid.uuid4().hex[:12],
        "path": abs_path,
        "name": os.path.basename(abs_path),
        "ext": ext,
        "queued_at": time.time(),
        "exists": os.path.exists(abs_path),
        "supported": ext in SUPPORTED_EXTENSIONS,
    }
    out = os.path.join(d, f"{entry['queued_at']:.6f}_{entry['id']}.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(entry, fh)
    try:
        os.chmod(out, 0o600)
    except Exception:
        pass
    entry["queue_file"] = out
    return entry


# ══════════════════════════════════════════════════════════════
# Reading the queue (called by the app on every rerun)
# ══════════════════════════════════════════════════════════════
def pending(directory: str = None, consume: bool = False) -> list:
    """Queued files, oldest first. Stale and vanished entries dropped."""
    d = queue_path(directory)
    now = time.time()
    out = []
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return out

    for name in names:
        if not name.endswith(".json"):
            continue
        path = os.path.join(d, name)
        try:
            with open(path, encoding="utf-8") as fh:
                entry = json.load(fh)
        except Exception:
            _remove(path)
            continue

        # A queue entry that outlived its usefulness, or points at a
        # file the user has since moved, is noise rather than work.
        if now - entry.get("queued_at", 0) > MAX_QUEUE_AGE_SECONDS:
            _remove(path)
            continue
        if not os.path.exists(entry.get("path", "")):
            _remove(path)
            continue

        entry["queue_file"] = path
        out.append(entry)
        if consume:
            _remove(path)

    # Sorted on the recorded time rather than the filename. Two files
    # queued in the same second sorted by their random id, which put
    # them in front of the user in the wrong order.
    out.sort(key=lambda e: e.get("queued_at", 0))
    return out


def clear(directory: str = None) -> int:
    d = queue_path(directory)
    n = 0
    try:
        for name in os.listdir(d):
            if name.endswith(".json"):
                _remove(os.path.join(d, name))
                n += 1
    except OSError:
        pass
    return n


def _remove(path: str):
    try:
        os.remove(path)
    except OSError:
        pass


# ══════════════════════════════════════════════════════════════
# Reading a file from disk the way the uploader reads an upload
# ══════════════════════════════════════════════════════════════
class DiskFile:
    """Adapter presenting a file on disk with the interface the app's
    extractor expects from a Streamlit upload: .name, .read(), .seek().

    Written so the PDF path and the upload path share one extractor.
    Two extraction routines would drift, and the OCR ladder and the
    privacy disclosure that goes with it live in only one of them.
    """

    def __init__(self, path: str):
        self.path = path
        self.name = os.path.basename(path)
        self._fh = None

    def _open(self):
        if self._fh is None:
            self._fh = open(self.path, "rb")
        return self._fh

    def read(self, n: int = -1):
        return self._open().read(n) if n != -1 else self._open().read()

    def seek(self, pos: int, whence: int = 0):
        return self._open().seek(pos, whence)

    def tell(self):
        return self._open().tell()

    def getvalue(self):
        self.seek(0)
        return self.read()

    def close(self):
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    @property
    def size(self) -> int:
        try:
            return os.path.getsize(self.path)
        except OSError:
            return 0


def describe(entry: dict) -> str:
    """One line for the UI about what was picked up."""
    if not entry.get("exists", True):
        return f"{entry.get('name', 'file')} could not be found."
    if not entry.get("supported", True):
        return (f"{entry.get('name')} is not a supported document type. "
                f"PDF, DOCX and TXT are supported.")
    return f"{entry.get('name')} is ready to review."
