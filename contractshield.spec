# ══════════════════════════════════════════════════════════════
# ContractShield PyInstaller spec
#
# Build (Windows):  pyinstaller contractshield.spec --noconfirm
# Produces:         dist/ContractShield/ContractShield.exe  (onedir)
#
# The application's own .py files ship as DATA under app/ because
# Streamlit executes its script from a file path rather than
# importing it. PyInstaller therefore never analyses them, which is
# why the import scan below exists: it reads every .py in APP_SRC
# and declares each third-party import as hidden, so nothing the app
# needs is left out.
#
# CHANGES FOR v10.6
#
#   • The local module list is DERIVED from the files in APP_SRC
#     rather than hard-coded. The old list named eight modules; the
#     app now has thirty-five, and every one missing from that list
#     was being declared as a hidden third-party import that does
#     not exist. PyInstaller warns rather than fails, so this was
#     silent.
#   • The Word pane and the installer scripts ship at the TOP of the
#     bundle, not inside app/. The PowerShell scripts look for
#     {app}\word_addin\manifest.xml and {app}\installer\*.ps1, and
#     one level of nesting breaks both.
#   • One exe, two modes. ContractShield.exe --service runs the
#     background service. Two separate exes would need a MERGE
#     across two Analysis passes to avoid shipping Python and every
#     library twice.
#   • `import os` moved to the top. It was used forty lines above
#     its import, which worked only because PyInstaller happens to
#     provide it in the spec namespace.
# ══════════════════════════════════════════════════════════════
import glob as _glob
import os
import re as _re

from PyInstaller.utils.hooks import (collect_all, collect_submodules,
                                     copy_metadata)

datas, binaries, hiddenimports = [], [], []

# BUILD_INSTALLER.bat sets this to the project root. The fallback
# is "." rather than "app_src", because a wrong default sends the
# import scanner at an empty folder and it finds nothing to declare
# — a build that succeeds and produces an exe missing every library
# the app imports.
APP_SRC = os.environ.get("APP_SRC") or os.path.abspath(".")

# ── Streamlit needs its full static frontend and metadata ────
for pkg in ["streamlit", "altair", "pydeck"]:
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

# ── Metadata read at runtime by importlib.metadata ───────────
for pkg in ["streamlit", "anthropic", "boto3", "botocore", "keyring",
            "cryptography", "pdfplumber", "python-docx", "reportlab",
            "lxml", "numpy", "pandas", "pillow", "opencv-python",
            "pytesseract", "pdf2image", "httpx", "pydantic",
            # v10.6 additions
            "pystray", "pywin32", "paddleocr", "paddlepaddle"]:
    try:
        datas += copy_metadata(pkg)
    except Exception:
        pass

# ── Libraries whose subpackages are imported directly ────────
for pkg in ["reportlab", "docx", "pdfplumber", "PIL", "pytesseract",
            "pdf2image", "keyring", "cryptography",
            # The tray icon. Optional at runtime — the service runs
            # without it and simply has no icon — so a missing
            # package must not fail the build.
            "pystray"]:
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

hiddenimports += collect_submodules("anthropic")
hiddenimports += collect_submodules("keyring.backends")
hiddenimports += ["cv2", "boto3", "botocore", "dotenv"]

# Word automation for PDF conversion, and the tray backend.
for optional in ["win32com.client", "pythoncom", "pywintypes",
                 "pystray._win32"]:
    hiddenimports.append(optional)

# PaddleOCR is large and optional: without it the OCR ladder falls
# back to Tesseract. Collected when present so a scanned document is
# read locally, skipped when absent so the build still works.
for pkg in ["paddleocr", "paddle"]:
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

# ══════════════════════════════════════════════════════════════
# Scan the app's own source for every import it makes
#
# The local module list is derived from the directory rather than
# written down. Hard-coding it meant that every module added after
# the list was written got declared as a hidden third-party import
# that does not exist — PyInstaller warns and carries on, so the
# mistake was invisible until something failed at runtime.
# ══════════════════════════════════════════════════════════════
_local_modules = {
    os.path.splitext(os.path.basename(p))[0]
    for p in _glob.glob(os.path.join(APP_SRC, "*.py"))
}
_local_modules |= {"app", "launcher", "tests"}

# A "from" line only counts when it is actually an import. Prose in
# a docstring — "used by its members and licensees only" — matched
# the loose pattern and declared a package called "its" as a hidden
# import. PyInstaller warns about the missing module and carries on,
# so it is noise rather than breakage, but noise in a build log is
# how a real warning gets skimmed past.
_app_imports = set()
for _f in _glob.glob(os.path.join(APP_SRC, "*.py")):
    for _line in open(_f, encoding="utf-8", errors="ignore"):
        m = _re.match(r"[ \t]{0,8}from\s+([A-Za-z_][\w\.]*)\s+import\s",
                      _line)
        if not m:
            m = _re.match(r"[ \t]{0,8}import\s+([A-Za-z_][\w\.]*)", _line)
        if m:
            _app_imports.add(m.group(1).split(".")[0])

hiddenimports += sorted(_app_imports - _local_modules)

# ══════════════════════════════════════════════════════════════
# Data
# ══════════════════════════════════════════════════════════════
# The application, as files Streamlit can execute.
datas += [(APP_SRC, "app")]

# The Word pane and the installer scripts sit at the TOP of the
# bundle. register_word_addin.ps1 looks for
# {app}\word_addin\manifest.xml and register_autostart.ps1 looks for
# {app}\installer\*.ps1 — one level of nesting breaks both, and the
# failure is a Word add-in that installs and then serves nothing.
for _folder in ("word_addin", "installer"):
    _src = os.path.join(APP_SRC, _folder)
    if os.path.isdir(_src):
        datas += [(_src, _folder)]

# Pilot credentials, if this build has any. Absent by default: an
# ordinary build must never carry a key by accident, so the file has
# to be created deliberately by SET_PILOT_KEY.bat.
_pilot = os.path.join(APP_SRC, "pilot_credentials.json")
if os.path.exists(_pilot):
    datas += [(_pilot, ".")]
    print("*** BUILD CARRIES PILOT CREDENTIALS ***")
    print("*** Anyone with this installer can extract the key. ***")

# ══════════════════════════════════════════════════════════════
# Build
# ══════════════════════════════════════════════════════════════
a = Analysis(
    [os.path.join(APP_SRC, "launcher.py")
     if os.path.exists(os.path.join(APP_SRC, "launcher.py"))
     else "launcher.py"],
    pathex=[APP_SRC],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest", "pyflakes"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="ContractShield",
    icon=os.environ.get("APP_ICON") or None,
    console=False,          # no black window; set True while debugging
    disable_windowed_traceback=False,
)

coll = COLLECT(exe, a.binaries, a.datas, name="ContractShield")

# ══════════════════════════════════════════════════════════════
# A build-time check, because the alternative is a runtime surprise
#
# Every module the app imports from its own directory must actually
# be in APP_SRC. A missing one produces an installer that launches
# and then fails on the first review, which is the worst place to
# find out.
# ══════════════════════════════════════════════════════════════
_REQUIRED = [
    "app.py", "launcher.py", "core_service.py", "core_schema.py",
    "contract_facts.py", "fact_extraction.py", "aps_facts.py",
    "doc_structure.py", "deal_failures.py", "contractshield_service.py",
    "rules_engine.py", "ai_provider.py", "matter_store.py",
]
_missing = [f for f in _REQUIRED
            if not os.path.exists(os.path.join(APP_SRC, f))]
if _missing:
    raise SystemExit(
        "ContractShield build stopped: these files are missing from "
        f"APP_SRC ({APP_SRC}): {', '.join(_missing)}. "
        "Copy the full application folder into the build directory.")
