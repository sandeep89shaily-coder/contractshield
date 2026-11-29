# Building the installer

Two tools do two jobs. **PyInstaller** packs the Python files into
`ContractShield.exe` with Python itself inside, so the machine you install on
needs nothing. **Inno Setup** wraps that into `ContractShieldSetup.exe`, the
familiar Windows installer with a licence page and tick boxes.

Both are Windows tools, so this has to run on Windows.

## Once, on the build machine

1. Python 3.12 from python.org, with "Add Python to PATH" ticked
2. Inno Setup 6 or 7 from https://jrsoftware.org/isdl.php
3. In the ContractShield folder: `pip install -r requirements.txt`
4. `pip install pyinstaller`

## Every build

Double-click **MAKE_SETUP_EXE.bat** in the application folder. That is the
whole procedure: nothing to type, no environment variable to set, no folder to
find.

It checks for Python and Inno Setup and tells you where to get either one if
it is missing. It installs PyInstaller and the application's libraries if they
are not there. It runs the tests BEFORE building, because shipping a build and
then discovering it was broken is how a bad installer reaches someone else's
machine. Then it freezes, normalises the `.iss` to CRLF — Inno mis-parses the
LF version and the error does not say so — and compiles.

The result is `Output\ContractShieldSetup.exe`, and the folder opens when it
finishes.

If anything fails it stops there and names the step. Nothing is produced. That
is deliberate: a broken installer that completes is worse than one that
refuses, because the failure then happens on someone else's computer.

It is called MAKE_SETUP_EXE and not BUILD_INSTALLER on purpose. A file called
build_installer.bat used to sit beside INSTALL.bat and got double-clicked three
times in a row instead of it.

## What the installer does on the target machine

Per-user throughout. No administrator rights, nothing written machine-wide, no
effect on other accounts.

- installs to Program Files, or the user's own folder without admin
- registers the background service to start at sign-in
- registers the Word add-in and trusts the loopback certificate
- adds "Review with ContractShield" to the right-click menu for contracts

Uninstalling removes all of it, including the certificate. The matter database
and firm policy library are deliberately left in `%APPDATA%\ContractShield`,
because they are the user's work product and a lawyer may be required to retain
them.

## The licence

`LICENSE.txt` ships with the application and Inno shows it during install. It
says what the product is and is not, what the two kinds of finding mean, that a
clean review does not mean a sound contract, and exactly where documents go
under each provider. Read it before shipping — it makes claims on your behalf.

## Testing the result

Install on a PC that has never had Python. That is the only test that proves
the bundle is complete, because a machine with Python can silently supply a
module the bundle forgot.
