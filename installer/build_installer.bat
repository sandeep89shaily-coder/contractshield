@echo off
:: ==============================================================
::  ContractShield - installer build
::
::  This file is for BUILDING the .exe installer. It is not how
::  you install ContractShield. To install, run INSTALL.bat.
::
::  Fixes from the Aug 11 build session:
::    * Inno Setup 7 is now detected. The old script looked only
::      in the Inno Setup 6 folders, so it reported "Inno not
::      found" on a machine that had 7.0.2 installed and working.
::    * The .iss is normalised to CRLF before compiling. Inno's
::      compiler mis-parsed the LF version.
::    * Compiles by explicit file path, so it cannot silently
::      compile an empty Untitled document the way the GUI
::      right-click did.
::    * The v9 modules and the Word add-in files are audited.
:: ==============================================================
setlocal EnableDelayedExpansion
title ContractShield installer build

:: This file lives in installer\, so step up to the project root
:: where app.py and tests\ are before doing anything.
cd /d "%~dp0.."

echo.
echo ============================================
echo   ContractShield installer build
echo ============================================
echo.

:: -- 1. Locate Inno Setup (7 first, then 6) --------------------
set "ISCC="
for %%P in (
  "%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe"
  "%ProgramFiles%\Inno Setup 7\ISCC.exe"
  "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
  "%ProgramFiles%\Inno Setup 6\ISCC.exe"
  "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe"
  "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
) do (
  if exist %%P set "ISCC=%%~P"
)

if not defined ISCC (
  where iscc >nul 2>&1 && for /f "delims=" %%I in ('where iscc') do set "ISCC=%%I"
)

if not defined ISCC (
  echo [ERROR] Inno Setup was not found.
  echo         Looked for versions 7 and 6 in Program Files and
  echo         in %%LOCALAPPDATA%%\Programs.
  echo         Install it from https://jrsoftware.org/isdl.php
  goto :fail
)
echo [OK] Inno Setup: !ISCC!

:: -- 2. Check Python and PyInstaller ---------------------------
python --version >nul 2>&1 || (
  echo [ERROR] Python is not on PATH.
  goto :fail
)
python -m PyInstaller --version >nul 2>&1 || (
  echo [INFO] Installing PyInstaller...
  python -m pip install pyinstaller || goto :fail
)
echo [OK] Python and PyInstaller ready

:: -- 3. Test gates BEFORE building -----------------------------
::    No zip ships without these passing. This is the gate that
::    would have caught the v8 missing imports.
echo.
echo [1/5] Running test gates...
python -m pytest tests -q
if errorlevel 1 (
  echo.
  echo [ERROR] Tests failed. The build is stopped on purpose.
  goto :fail
)
echo [OK] All gates passed

:: -- 4. Freeze -------------------------------------------------
echo.
echo [2/5] Freezing the application...
if exist build rmdir /s /q build
if exist dist  rmdir /s /q dist
python -m PyInstaller ContractShield.spec --noconfirm || goto :fail
if not exist "dist\ContractShield\ContractShield.exe" (
  echo [ERROR] The frozen exe was not produced.
  goto :fail
)
echo [OK] Frozen build in dist\ContractShield

:: -- 5. Bundle audit -------------------------------------------
echo.
echo [3/5] Auditing the bundle...
set MISSING=0
for %%F in (
  app.py surfaces.py core_schema.py core_service.py xray.py
  negotiation.py drafting.py bilingual.py policy_store.py
  ocr_engine.py local_tls.py file_intake.py shell_open.py
  contractshield_service.py contract_facts.py fact_extraction.py
  aps_facts.py doc_structure.py deal_failures.py
  completeness.py rules_engine.py ai_provider.py
  matter_store.py precedent_clauses.py deal_context.py
  clause_benchmarks.py pipeda_compliance.py
) do (
  if not exist "dist\ContractShield\_internal\%%F" (
    echo    [MISSING] %%F
    set /a MISSING+=1
  )
)
if !MISSING! GTR 0 (
  echo [ERROR] !MISSING! module^(s^) missing from the bundle.
  goto :fail
)
echo [OK] All modules present in the bundle

:: The pane and the installer scripts are data files, not modules,
:: so PyInstaller will not pull them in on its own. Without them
:: the Word integration installs and then serves nothing.
for %%F in (
  "word_addin\taskpane.html" "word_addin\manifest.xml"
  "word_addin\assets\icon-16.png" "word_addin\assets\icon-32.png"
  "word_addin\assets\icon-64.png" "word_addin\assets\icon-80.png"
  "installer\register_word_addin.ps1"
  "installer\unregister_word_addin.ps1"
  "installer\register_shell_menu.ps1"
  "installer\unregister_shell_menu.ps1"
  "installer\register_autostart.ps1"
  "installer\unregister_autostart.ps1"
) do (
  if not exist "dist\ContractShield\_internal\%%~F" (
    if not exist "dist\ContractShield\%%~F" (
      echo    [MISSING] %%~F
      set /a MISSING+=1
    )
  )
)
if !MISSING! GTR 0 (
  echo [ERROR] Word add-in files are missing from the bundle.
  echo         Add them to the datas list in ContractShield.spec.
  goto :fail
)
echo [OK] Word add-in files present

:: Inno needs a licence file beside the .iss or the compile fails
:: with a message about a missing file rather than a missing licence.
if not exist "LICENSE.txt" (
  echo [ERROR] LICENSE.txt not found in the build folder.
  echo         Inno Setup will not compile without it.
  goto :fail
)
echo [OK] LICENSE.txt present

:: -- 6. Normalise the .iss to CRLF, then compile ----------------
echo.
echo [4/5] Normalising installer script line endings...
powershell -NoProfile -Command ^
  "$p='installer\ContractShield.iss';" ^
  "$t=[IO.File]::ReadAllText($p) -replace \"`r`n\",\"`n\" -replace \"`n\",\"`r`n\";" ^
  "[IO.File]::WriteAllText($p,$t,[Text.Encoding]::UTF8)" || goto :fail
echo [OK] installer\ContractShield.iss is CRLF

echo.
echo [5/5] Compiling the installer...
"!ISCC!" "installer\ContractShield.iss" || goto :fail

if not exist "Output\ContractShieldSetup.exe" (
  echo [ERROR] The compiler reported success but no Setup.exe exists.
  goto :fail
)

echo.
echo ============================================
echo   BUILD COMPLETE
echo   Output\ContractShieldSetup.exe
echo ============================================
echo.
echo Next: install it on a PC that has never had Python.
echo That is the test that proves it ships.
echo.
pause
exit /b 0

:fail
echo.
echo Build stopped. Nothing was shipped.
echo.
pause
exit /b 1
