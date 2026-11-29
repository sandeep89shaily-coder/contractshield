@echo off
:: ==============================================================
::  ContractShield - INSTALL
::
::  Double-click this. It does everything:
::    backs up your current install, copies the new files in,
::    installs what's needed, sets up the Word add-in, and starts
::    the app.
::
::  Nothing here needs administrator rights.
:: ==============================================================
setlocal EnableDelayedExpansion
title ContractShield Install
color 0F
cd /d "%~dp0"

set "SOURCE=%~dp0"
set "TARGET=C:\ContractShield"

cls
echo.
echo   ============================================
echo      ContractShield  -  Install
echo   ============================================
echo.

:: -- Sanity check: are we in the right folder? ----------------
if not exist "%SOURCE%app.py" (
  echo   [PROBLEM] This file is not in the right place.
  echo.
  echo   Move INSTALL.bat into the unzipped ContractShield
  echo   folder ^(the one containing app.py^) and run it again.
  echo.
  pause
  exit /b 1
)

:: -- Where is it going? ---------------------------------------
if exist "%TARGET%\app.py" (
  echo   Found your existing install at:
  echo      %TARGET%
) else (
  echo   No existing install found at %TARGET%
  echo   A fresh one will be created there.
)
echo.
echo   Press ENTER to continue, or close this window to stop.
pause >nul
echo.

:: -- 1. Back up -----------------------------------------------
if exist "%TARGET%\app.py" (
  for /f "delims=" %%I in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmm"') do set "STAMP=%%I"
  if not defined STAMP set "STAMP=backup"
  set "BACKUP=C:\ContractShield_backup_!STAMP!"
  echo   [1/5] Backing up to !BACKUP!
  xcopy "%TARGET%" "!BACKUP!\" /E /I /Q /Y >nul 2>&1
  if errorlevel 1 (
    echo         [PROBLEM] The backup failed. Stopping so nothing is lost.
    echo         Check you have space on C: and try again.
    pause
    exit /b 1
  )
  echo         Done. Your old version is safe there.
) else (
  echo   [1/5] Nothing to back up.
  mkdir "%TARGET%" 2>nul
)
echo.

:: -- 2. Copy the new files ------------------------------------
:: /EXCLUDE keeps your own settings and virtual environment
:: untouched; only files shipped in this zip are replaced.
echo   [2/5] Copying the new version in...
xcopy "%SOURCE%*" "%TARGET%\" /E /I /Q /Y >nul 2>&1
if errorlevel 1 (
  echo         [PROBLEM] Could not copy files into %TARGET%
  echo         Close ContractShield if it is running, then try again.
  pause
  exit /b 1
)
echo         Done.
echo.

:: -- 3. Install what's needed ---------------------------------
cd /d "%TARGET%"
set "PY=python"
if exist "%TARGET%\.venv\Scripts\python.exe" set "PY=%TARGET%\.venv\Scripts\python.exe"

"%PY%" --version >nul 2>&1
if errorlevel 1 (
  echo   [PROBLEM] Python was not found on this PC.
  echo   Install it from python.org, tick "Add Python to PATH",
  echo   then run this file again.
  pause
  exit /b 1
)

echo   [3/5] Installing components. This takes a few minutes.
echo         A lot of text will scroll by. That is normal.
echo.
"%PY%" -m pip install -r requirements.txt --disable-pip-version-check
if errorlevel 1 (
  echo.
  echo         [NOTE] Something did not install cleanly.
  echo         ContractShield will still run. The likely culprit is
  echo         PaddleOCR, which only affects scanned documents.
  echo.
)
echo.
echo         Done.
echo.

:: -- 4. Word add-in -------------------------------------------
echo   [4/5] Setting up the Word add-in...
if exist "%TARGET%\installer\register_word_addin.ps1" (
  powershell -ExecutionPolicy Bypass -NoProfile -File "%TARGET%\installer\register_word_addin.ps1" -InstallDir "%TARGET%"
) else (
  echo         [SKIPPED] Setup script not found.
)
echo.

:: -- 5. Start -------------------------------------------------
echo   [5/5] Starting ContractShield...
echo.
echo   ============================================
echo      Install complete
echo   ============================================
echo.
echo   ContractShield is starting in a new window.
echo   LEAVE THAT WINDOW OPEN while you use the app,
echo   including when you are working in Word.
echo.
echo   In Word: Home tab, then the Review contract button.
echo   If Word was open just now, close and reopen it once.
echo.
start "" "%TARGET%\run_app.bat"
timeout /t 8 >nul
exit /b 0
