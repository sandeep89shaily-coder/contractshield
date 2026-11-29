# ══════════════════════════════════════════════════════════════
# THE BUILD
#
# The installer is the last place a mistake is cheap. These tests
# check the two files that produce it, because the failures they
# prevent all look the same from outside: an installer that
# completes, launches, and then does not work.
# ══════════════════════════════════════════════════════════════
import os
import pathlib
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import launcher                                               # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = (ROOT / "contractshield.spec").read_text(encoding="utf-8")
ISS = (ROOT / "installer" / "ContractShield.iss").read_text(encoding="utf-8")


# ── The launcher ─────────────────────────────────────────────
def test_one_exe_serves_both_modes():
    """Two separate binaries would need a MERGE across two Analysis
    passes to avoid shipping Python and every library twice."""
    src = (ROOT / "launcher.py").read_text(encoding="utf-8")
    assert '"--service" in argv' in src
    assert "def run_service" in src and "def run_app" in src


def test_the_launcher_finds_its_files_frozen_or_not():
    src = (ROOT / "launcher.py").read_text(encoding="utf-8")
    assert "_MEIPASS" in src
    assert launcher.app_dir()


def test_a_windowed_exe_that_dies_says_so():
    """A windowed build that fails silently is indistinguishable
    from one that never started."""
    src = (ROOT / "launcher.py").read_text(encoding="utf-8")
    assert "MessageBoxW" in src
    assert "_fatal(" in src


def test_the_app_also_brings_the_service_up():
    """A user who opens the app first must not be left with a dead
    Word pane."""
    src = (ROOT / "launcher.py").read_text(encoding="utf-8")
    run_app = src[src.index("def run_app"):src.index("def _fatal")]
    assert "acquire_single_instance" in run_app
    assert "start_service" in run_app


def test_the_app_is_not_started_as_a_subprocess():
    """A frozen exe re-invoking itself ends up with two interpreters
    running and a console window nobody asked for."""
    src = (ROOT / "launcher.py").read_text(encoding="utf-8")
    run_app = src[src.index("def run_app"):src.index("def _fatal")]
    body = run_app.split('"""')
    code = body[2] if len(body) > 2 else run_app   # drop the docstring
    assert "subprocess" not in code, (
        "the docstring may explain why a subprocess is wrong; the code "
        "must not use one")
    assert "stcli.main()" in run_app


# ── The spec ─────────────────────────────────────────────────
def test_local_modules_are_derived_not_listed():
    """The old spec hard-coded eight local modules. The app now has
    thirty-five, and every one missing from that list was declared as
    a hidden third-party import that does not exist. PyInstaller
    warns rather than fails, so it was silent."""
    assert "_local_modules = {" in SPEC
    assert "glob" in SPEC
    assert '"clause_benchmarks"' not in SPEC, (
        "a hard-coded local module list goes stale the moment a file "
        "is added")


def test_the_pane_and_scripts_ship_at_the_top_of_the_bundle():
    """register_word_addin.ps1 looks for {app}\\word_addin\\manifest.xml
    and register_autostart.ps1 for {app}\\installer\\*.ps1. One level
    of nesting breaks both, and the result is an add-in that installs
    and then serves nothing."""
    assert 'for _folder in ("word_addin", "installer")' in SPEC


def test_optional_heavy_packages_do_not_fail_the_build():
    """PaddleOCR is large and optional: without it the OCR ladder
    falls back to Tesseract."""
    block = SPEC[SPEC.index('for pkg in ["paddleocr", "paddle"]'):]
    assert "except Exception" in block[:400]


def test_the_spec_imports_os_before_using_it():
    """It was used forty lines above its import, which worked only
    because PyInstaller happens to provide it in the spec namespace."""
    first_import = SPEC.index("import os")
    first_use = SPEC.index("os.environ")
    assert first_import < first_use


def test_the_build_stops_when_a_required_file_is_missing():
    """A missing module produces an installer that launches and then
    fails on the first review, which is the worst place to find out."""
    assert "_REQUIRED" in SPEC
    assert "raise SystemExit" in SPEC
    for required in ("core_service.py", "contractshield_service.py",
                     "fact_extraction.py", "launcher.py"):
        assert f'"{required}"' in SPEC


def test_every_required_file_actually_exists():
    block = SPEC[SPEC.index("_REQUIRED = ["):SPEC.index("]", SPEC.index("_REQUIRED = ["))]
    for name in re.findall(r'"([^"]+\.py)"', block):
        assert (ROOT / name).exists(), f"{name} is required but not present"


# ── The installer script ─────────────────────────────────────
def test_the_installer_is_per_user():
    """No elevation prompt, no effect on other accounts, and the
    privacy claim stays true: each person's contract text stays on
    their own machine."""
    assert "PrivilegesRequired=lowest" in ISS


def test_all_three_integrations_are_offered():
    for task in ('Name: "autostart"', 'Name: "wordaddin"',
                 'Name: "shellmenu"'):
        assert task in ISS


def test_the_service_is_registered_before_the_word_addin():
    """Registering a manifest that points at a dead endpoint produces
    a ribbon button that fails silently inside Word."""
    assert ISS.index("register_autostart.ps1") < ISS.index("register_word_addin.ps1")


def test_the_word_task_only_appears_when_word_is_installed():
    assert "Check: WordIsInstalled" in ISS
    assert "function WordIsInstalled" in ISS


def test_everything_registered_is_also_unregistered():
    for script in ("autostart", "word_addin", "shell_menu"):
        assert f"register_{script}.ps1" in ISS
        assert f"unregister_{script}.ps1" in ISS


def test_uninstall_leaves_client_records_alone():
    """A lawyer may be required to retain them."""
    assert "matter history" in ISS
    assert "usPostUninstall" in ISS


def test_the_version_is_current():
    assert "AppVersion=10.6" in ISS


# ══════════════════════════════════════════════════════════════
# ONE DOUBLE-CLICK
#
# Step lists have failed repeatedly on the target machine and .bat
# files have worked. So the build is one file with nothing to type,
# no environment variable to set and no folder to find.
#
# What it must never do is produce something. A broken installer
# that completes is worse than one that refuses, because the
# failure then happens on someone else's computer.
# ══════════════════════════════════════════════════════════════
BAT = (ROOT / "MAKE_SETUP_EXE.bat").read_bytes().decode("ascii")


def test_the_build_script_is_pure_ascii_crlf():
    """A .bat with a non-ASCII character decodes under the ANSI
    codepage into something Windows will not run — the failure that
    shipped a zero-byte build script once already."""
    raw = (ROOT / "MAKE_SETUP_EXE.bat").read_bytes()
    assert b"\r\n" in raw
    assert not [b for b in raw if b > 127]


def test_it_checks_prerequisites_before_doing_anything():
    for needed in ("Looking for Python", "Looking for Inno Setup"):
        assert needed in BAT
    assert BAT.index("Looking for Python") < BAT.index("Running the tests")


def test_a_missing_prerequisite_says_where_to_get_it():
    assert "python.org/downloads" in BAT
    assert "jrsoftware.org/isdl" in BAT
    assert "Add Python to PATH" in BAT


def test_the_tests_run_before_the_build_not_after():
    """Shipping a build and then discovering it was broken is how a
    bad installer reaches someone else's machine."""
    assert BAT.index("Running the tests") < BAT.index("Building the program")
    assert "Tests failed. Nothing has been built." in BAT


def test_every_failure_stops_the_build():
    assert BAT.count("goto :fail") >= 8
    assert "STOPPED - nothing was shipped" in BAT


def test_it_verifies_the_output_actually_exists():
    """A compiler that reports success and produces nothing is a
    real outcome, and it must not be reported as done."""
    assert "reported success but produced no installer" in BAT
    assert "finished but produced no program" in BAT


def test_it_sets_app_src_itself():
    """Nothing to type. The one environment variable the spec needs
    is set by the script."""
    assert "set \"APP_SRC=%CD%\"" in BAT


def test_it_normalises_the_iss_before_compiling():
    """Inno's compiler mis-parses the LF version, and the error it
    gives does not say so."""
    assert "ContractShield.iss" in BAT
    compile_at = BAT.index('/O"%CD%\\Output"')
    assert BAT.index("replace('\\r\\n'") < compile_at, (
        "the .iss must be normalised BEFORE it is compiled")


def test_it_names_the_only_test_that_proves_the_bundle():
    """A machine with Python can quietly supply anything the bundle
    forgot."""
    assert "never had Python" in BAT


def test_the_licence_exists_and_says_what_matters():
    licence = (ROOT / "LICENSE.txt").read_text(encoding="ascii")
    assert "nothing it produces is legal advice" in licence.lower()
    assert "VERIFIED AGAINST STATUTE" in licence
    assert "AI ANALYSIS" in licence
    assert "law society" in licence.lower()
    assert "Ontario" in licence


def test_the_licence_is_honest_about_what_a_clean_review_means():
    """A review that reports nothing is the most misleading output
    this product can produce."""
    licence = (ROOT / "LICENSE.txt").read_text(encoding="ascii")
    assert "does not mean a" in licence
    assert "Coverage is stated" in licence


def test_the_licence_is_honest_about_where_documents_go():
    licence = (ROOT / "LICENSE.txt").read_text(encoding="ascii")
    assert "runs entirely on this computer" in licence
    assert "transmits contract text to the model provider" in licence


def test_the_import_scanner_ignores_prose():
    """"used by its members and licensees only" matched the loose
    pattern and declared a package called "its"."""
    assert 'from\\s+([A-Za-z_][\\w\\.]*)\\s+import\\s' in SPEC


def test_app_src_defaults_to_the_current_folder():
    """A wrong default sends the import scanner at an empty folder,
    and it finds nothing to declare — a build that succeeds and
    produces an exe missing every library the app imports."""
    assert 'os.environ.get("APP_SRC") or os.path.abspath(".")' in SPEC


def test_the_iss_tells_inno_where_the_build_output_is():
    """Inno resolves every relative Source path against the folder
    the .iss lives in, which is installer\\. The build output is at
    the project root, so without SourceDir it looks for
    installer\\dist\\ and aborts with "No files found matching" — a
    message that names the path it invented rather than the
    assumption it made."""
    assert "SourceDir=.." in ISS


def test_every_source_path_resolves_from_that_root():
    import os
    import re
    base = ROOT
    for src in re.findall(r'^Source: "([^"]+)"', ISS, re.M):
        head = src.split("*")[0].rstrip("\\").replace("\\", "/")
        if head.startswith("dist"):
            continue          # produced by the build, not in the repo
        assert (base / head).exists(), f"{src} does not exist under {base}"


def test_the_licence_resolves_too():
    import re
    licence = re.search(r"^LicenseFile=(.+)$", ISS, re.M).group(1).strip()
    assert (ROOT / licence).exists()


def test_the_build_script_does_not_duplicate_the_licence():
    """It used to copy LICENSE.txt beside the .iss to work around
    the path problem. With SourceDir set, a second copy is just a
    file that can drift out of date."""
    assert "copy /y LICENSE.txt" not in BAT


def test_every_script_the_installer_runs_actually_exists():
    """The Word add-in's removal script was called uninstall_ while
    every other one was called unregister_. The .iss asked for the
    name that matched the pattern, so Inno would have shipped an
    uninstaller that silently left a trusted certificate and a
    registered add-in behind — a failure nobody would notice for
    months.

    Reading the .iss was not enough to catch it. The paths have to
    be resolved."""
    import re
    for ref in re.findall(r'File ""\{app\}\\([^"]+)""', ISS):
        assert (ROOT / ref.replace("\\", "/")).exists(), (
            f"the installer runs {ref}, which does not exist")


def test_the_removal_scripts_are_named_consistently():
    """Consistency is what stops the mistake recurring."""
    import glob
    import pathlib
    names = {pathlib.Path(p).name
             for p in glob.glob(str(ROOT / "installer" / "*.ps1"))}
    removers = {n for n in names if "unregister" in n or "uninstall" in n}
    assert all(n.startswith("unregister_") for n in removers), sorted(removers)
    assert len(removers) == 3, sorted(removers)
