@echo off
:: ==============================================================
::  MAKE THE SETUP.EXE
::
::  Double-click this file. Nothing else to set up, nothing to
::  type, no folders to find.
::
::  Named MAKE_SETUP_EXE and not BUILD_INSTALLER on purpose. A file
::  called build_installer.bat used to sit beside INSTALL.bat and
::  got double-clicked three times in a row instead of it. Two
::  files whose names both contain "install" is a trap regardless
::  of what the comments say.
::
::  It checks what is needed, says plainly what is missing, runs
::  the tests, freezes the application, and compiles the Windows
::  installer. If any step fails it STOPS there and tells you
::  which one, because a broken installer that completes is worse
::  than one that refuses.
::
::  What comes out:  Output\ContractShieldSetup.exe
::
::  That single file installs ContractShield with the Word add-in,
::  the right-click menu and the background service, on a computer
::  that has never had Python.
:: ==============================================================
setlocal EnableDelayedExpansion
title ContractShield - build the installer
color 0F

cd /d "%~dp0"

echo.
echo  ============================================================
echo    ContractShield - building the installer
echo  ============================================================
echo.
echo    This takes a few minutes. Leave the window open.
echo.

set "FAILED="

:: ==============================================================
::  1. Python
:: ==============================================================
echo  [1/7] Looking for Python...
set "PY="
for %%C in (python.exe py.exe) do (
  if not defined PY (
    where %%C >nul 2>&1 && set "PY=%%C"
  )
)
if not defined PY (
  echo.
  echo  [X] Python was not found.
  echo.
  echo      Install it from https://www.python.org/downloads/
  echo      IMPORTANT: tick "Add Python to PATH" on the first screen.
  echo      Then run this file again.
  goto :fail
)
for /f "tokens=2" %%V in ('%PY% --version 2^>^&1') do set "PYVER=%%V"
echo       Found Python !PYVER!

:: ==============================================================
::  2. Inno Setup
:: ==============================================================
echo  [2/7] Looking for Inno Setup...
set "ISCC="
for %%P in (
  "%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe"
  "%ProgramFiles%\Inno Setup 7\ISCC.exe"
  "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
  "%ProgramFiles%\Inno Setup 6\ISCC.exe"
  "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe"
  "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
) do (
  if not defined ISCC if exist %%P set "ISCC=%%~P"
)
if not defined ISCC (
  echo.
  echo  [X] Inno Setup was not found.
  echo.
  echo      Download it from https://jrsoftware.org/isdl.php
  echo      Install it with the default options, then run this
  echo      file again.
  goto :fail
)
echo       Found !ISCC!

:: ==============================================================
::  3. The application's own files
::
::  Checked by name. A missing module produces an installer that
::  launches and then fails on the first review, which is the
::  worst possible place to discover it.
:: ==============================================================
echo  [3/7] Checking the application files...
set "MISSING="
for %%F in (
  app.py launcher.py core_service.py core_schema.py
  contract_facts.py fact_extraction.py aps_facts.py
  doc_structure.py deal_failures.py contractshield_service.py
  rules_engine.py ai_provider.py matter_store.py
  contractshield.spec LICENSE.txt
) do (
  if not exist "%%F" set "MISSING=!MISSING! %%F"
)
if not exist "word_addin\manifest.xml" set "MISSING=!MISSING! word_addin\manifest.xml"
if not exist "installer\ContractShield.iss" set "MISSING=!MISSING! installer\ContractShield.iss"
if defined MISSING (
  echo.
  echo  [X] These files are missing from this folder:
  echo     !MISSING!
  echo.
  echo      You are probably running this from the wrong place, or
  echo      from an incomplete copy. Extract the full zip and run
  echo      this file from inside the extracted folder.
  goto :fail
)
echo       All present

:: ==============================================================
::  4. Build tools
:: ==============================================================
echo  [4/7] Checking the build tools...
%PY% -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
  echo       Installing PyInstaller, this takes a minute...
  %PY% -m pip install --quiet --disable-pip-version-check pyinstaller
  if errorlevel 1 (
    echo.
    echo  [X] PyInstaller would not install.
    echo      Check your internet connection and try again.
    goto :fail
  )
)
%PY% -c "import streamlit" >nul 2>&1
if errorlevel 1 (
  echo       Installing the application's libraries, this takes several minutes...
  %PY% -m pip install --quiet --disable-pip-version-check -r requirements.txt
  if errorlevel 1 (
    echo.
    echo  [X] The libraries would not install.
    echo      Check your internet connection and try again.
    goto :fail
  )
)
echo       Ready

:: ==============================================================
::  5. The tests
::
::  Run BEFORE building, not after. Shipping a build and then
::  discovering it was broken is how a bad installer reaches
::  someone else's machine.
:: ==============================================================
echo  [5/7] Running the tests...
%PY% -m pytest tests -q >build_tests.log 2>&1
if errorlevel 1 (
  echo.
  echo  [X] Tests failed. Nothing has been built.
  echo.
  echo      The details are in build_tests.log in this folder.
  echo      Send that file for a fix.
  goto :fail
)
for /f "tokens=1" %%N in ('findstr /r "[0-9]* passed" build_tests.log') do set "PASSED=%%N"
echo       All tests passed
del build_tests.log >nul 2>&1

:: ==============================================================
::  6. Freeze the application
:: ==============================================================
if exist "pilot_credentials.json" (
  echo.
  echo  [!] This build will CARRY YOUR AWS KEY inside the installer.
  echo      Anyone who has the installer can extract it. A spend cap
  echo      is enforced inside the product, but the key itself is
  echo      readable. Delete pilot_credentials.json to build without.
  echo.
)
echo  [6/7] Building the program, this takes a few minutes...
set "APP_SRC=%CD%"
if exist "dist\ContractShield" rmdir /s /q "dist\ContractShield" >nul 2>&1
%PY% -m PyInstaller contractshield.spec --noconfirm --log-level WARN >build_freeze.log 2>&1
if errorlevel 1 (
  echo.
  echo  [X] The program would not build.
  echo      The details are in build_freeze.log in this folder.
  goto :fail
)
if not exist "dist\ContractShield\ContractShield.exe" (
  echo.
  echo  [X] The build finished but produced no program.
  echo      The details are in build_freeze.log in this folder.
  goto :fail
)
echo       Program built
del build_freeze.log >nul 2>&1

:: ==============================================================
::  7. Compile the installer
::
::  The .iss is normalised to CRLF first: Inno's compiler
::  mis-parses the LF version, and the error it gives does not
::  say so.
:: ==============================================================
echo  [7/7] Compiling the installer...
%PY% -c "p=r'installer\ContractShield.iss';s=open(p,encoding='utf-8').read().replace('\r\n','\n').replace('\n','\r\n');open(p,'w',encoding='utf-8',newline='').write(s)"
"!ISCC!" /Q "installer\ContractShield.iss" /O"%CD%\Output"
if errorlevel 1 (
  echo.
  echo  [X] The installer would not compile.
  echo      Run this file again and send the last few lines above.
  goto :fail
)
if not exist "Output\ContractShieldSetup.exe" (
  echo.
  echo  [X] The compile reported success but produced no installer.
  goto :fail
)

:: ==============================================================
::  Done
:: ==============================================================
echo.
echo  ============================================================
echo    DONE
echo  ============================================================
echo.
echo    Your installer is:
echo.
echo       %CD%\Output\ContractShieldSetup.exe
echo.
echo    Give that one file to anyone. On their computer it
echo    installs ContractShield with the Word add-in, the
echo    right-click menu and the background service. They do not
echo    need Python or anything else.
echo.
echo    Test it on a computer that has never had Python. That is
echo    the only test that proves nothing was left out, because
echo    this machine can quietly supply anything the bundle
echo    forgot.
echo.
start "" "%CD%\Output"
pause
exit /b 0

:fail
echo.
echo  ============================================================
echo    STOPPED - nothing was shipped
echo  ============================================================
echo.
pause
exit /b 1
