# ==============================================================
#  ContractShield - add the right-click menu
#
#  Adds "Review with ContractShield" to the context menu for PDF,
#  DOCX, DOC, TXT and RTF files, so a contract can be reviewed
#  straight from File Explorer without opening Word first.
#
#  This is the point of difference. The market leader is a Word
#  add-in that works only on .docx files; a PDF in a lawyer's inbox
#  is outside what it can touch. Most contracts arrive as PDFs.
#
#  Everything is written under HKCU\Software\Classes, which is the
#  per-user half of the file association tree. No elevation, no
#  effect on other accounts, removed cleanly on uninstall.
#
#  Usage:
#    powershell -ExecutionPolicy Bypass -File register_shell_menu.ps1
#    powershell -ExecutionPolicy Bypass -File register_shell_menu.ps1 -Quiet
# ==============================================================
[CmdletBinding()]
param(
    [string]$InstallDir = '',
    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'

# Resolve the install directory HERE rather than as a parameter
# default. Windows PowerShell 5.1 does not populate $PSScriptRoot
# while parameter defaults are being bound, so the default came out
# empty and Split-Path refused it before the script ran at all.
if ([string]::IsNullOrWhiteSpace($InstallDir)) {
    $here = $PSScriptRoot
    if ([string]::IsNullOrWhiteSpace($here)) {
        $here = Split-Path -Parent $MyInvocation.MyCommand.Path
    }
    if ([string]::IsNullOrWhiteSpace($here)) {
        $here = (Get-Location).Path
    }
    # This script lives in installer\, so the app is one level up.
    $InstallDir = Split-Path -Parent $here
}
if ([string]::IsNullOrWhiteSpace($InstallDir)) {
    Write-Host "[ERROR] Could not work out where ContractShield is installed." -ForegroundColor Red
    Write-Host "        Re-run with the folder named explicitly, for example:" -ForegroundColor Red
    Write-Host "        -InstallDir ""C:\ContractShield""" -ForegroundColor Red
    exit 1
}

function Say([string]$msg, [string]$colour = 'Gray') {
    if (-not $Quiet) { Write-Host $msg -ForegroundColor $colour }
}

function Fail([string]$msg) {
    Write-Host "[ERROR] $msg" -ForegroundColor Red
    exit 1
}

Say ""
Say "ContractShield - right-click menu setup" 'White'
Say "---------------------------------------"

# -- 1. Locate the handler and a Python to run it with -------
$handler = Join-Path $InstallDir 'shell_open.py'
if (-not (Test-Path $handler)) {
    Fail "shell_open.py not found at $handler. Reinstall ContractShield."
}
Say "[OK] Handler: $handler" 'Green'

# pythonw runs without a console window, which is what we want for
# a menu item. Prefer the app's own virtual environment so the menu
# uses the same interpreter the app does.
$candidates = @(
    (Join-Path $InstallDir '.venv\Scripts\pythonw.exe'),
    (Join-Path $InstallDir '.venv\Scripts\python.exe')
)
$python = $null
foreach ($c in $candidates) {
    if (Test-Path $c) { $python = $c; break }
}
if (-not $python) {
    $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if (-not $cmd) { $cmd = Get-Command python.exe -ErrorAction SilentlyContinue }
    if ($cmd) { $python = $cmd.Source }
}
if (-not $python) {
    Fail "Python was not found. Install it from python.org, tick 'Add Python to PATH', then run this again."
}
Say "[OK] Python: $python" 'Green'

# -- 2. Register the verb for each contract file type ---------
# The ProgID indirection is deliberate: writing the command once and
# pointing every extension at it means an upgrade that changes the
# path updates one key rather than five.
$progId  = 'ContractShield.Review'
$command = "`"$python`" `"$handler`" `"%1`""
# The Word route. A text-layer PDF is converted and opened in Word so
# the pane can review it in place; a SCAN is never converted, because
# Word's converter would produce a document containing a picture and
# no text, which every rule would then read as a clean contract.
$commandWord = "`"$python`" `"$handler`" --word `"%1`""

$base = "HKCU:\Software\Classes\$progId"
New-Item -Path "$base\shell\open\command" -Force | Out-Null
Set-ItemProperty -Path $base -Name '(default)' -Value 'ContractShield review'
Set-ItemProperty -Path "$base\shell\open\command" -Name '(default)' -Value $command

$extensions = @('.pdf', '.docx', '.doc', '.txt', '.rtf')
$registered = 0

# WHERE the verb goes decides whether it ever appears.
#
# HKCU\Software\Classes\.pdf\shell looks like the obvious home and
# is not. Explorer resolves a file through the program associated
# with it - Adobe for a PDF, Word for a .docx - and reads the verbs
# from THAT program's key. The extension's own shell subkey is
# skipped whenever an association exists, which is always.
#
# SystemFileAssociations exists precisely for verbs that should
# appear for a file type no matter which program opens it. Writing
# there is the difference between a registry key that exists and a
# menu item the user can see.
#
# Both are written: the extension key is harmless, and on the rare
# unassociated type it is the one that works.
foreach ($ext in $extensions) {
    $targets = @(
        "HKCU:\Software\Classes\SystemFileAssociations\$ext\shell\ContractShield",
        "HKCU:\Software\Classes\$ext\shell\ContractShield"
    )
    $ok = $false
    foreach ($key in $targets) {
        try {
            New-Item -Path "$key\command" -Force | Out-Null
            Set-ItemProperty -Path $key -Name '(default)' -Value 'Review with ContractShield'
            Set-ItemProperty -Path $key -Name 'Icon' -Value "`"$python`""
            Set-ItemProperty -Path "$key\command" -Name '(default)' -Value $command
            $ok = $true
        } catch {
            Say "[..] $key : $_" 'Yellow'
        }
    }
    if ($ok) {
        $registered++
        Say "[OK] $ext" 'Green'
    }
}

# PDFs get the second verb as well, so a text-layer PDF can go
# straight into Word without a Save As detour.
foreach ($pdfWordKey in @(
    "HKCU:\Software\Classes\SystemFileAssociations\.pdf\shell\ContractShieldWord",
    "HKCU:\Software\Classes\.pdf\shell\ContractShieldWord"
)) {
    try {
        New-Item -Path "$pdfWordKey\command" -Force | Out-Null
        Set-ItemProperty -Path $pdfWordKey -Name '(default)' -Value 'Convert and review in Word'
        Set-ItemProperty -Path $pdfWordKey -Name 'Icon' -Value "`"$python`""
        Set-ItemProperty -Path "$pdfWordKey\command" -Name '(default)' -Value $commandWord
    } catch {
        Say "[..] The Word conversion verb could not be registered: $_" 'Yellow'
    }
}
Say "[OK] .pdf (Convert and review in Word)" 'Green'

if ($registered -eq 0) {
    Fail "No file types could be registered."
}

# -- 3. Tell Explorer to reload its associations --------------
# Without this the menu item does not appear until the next sign-in,
# which reads as the setup having failed.
try {
    $sig = @'
using System;
using System.Runtime.InteropServices;
public static class ShellNotify {
    [DllImport("shell32.dll")]
    public static extern void SHChangeNotify(int e, uint f, IntPtr a, IntPtr b);
}
'@
    Add-Type -TypeDefinition $sig -ErrorAction SilentlyContinue
    [ShellNotify]::SHChangeNotify(0x08000000, 0x0000, [IntPtr]::Zero, [IntPtr]::Zero)
    Say "[OK] Explorer notified." 'Green'
} catch {
    Say "[..] Explorer will pick this up shortly." 'Yellow'
}

Say ""
Say "Done." 'White'
Say "Right-click any PDF or Word contract and choose"
Say "  Review with ContractShield   - read it here, scans included"
Say "  Convert and review in Word   - PDFs containing real text only"
Say ""
Say "A scanned PDF is never converted. Word would produce a document" 'Yellow'
Say "holding a picture and no text, which every rule reads as clean." 'Yellow'

Say ""
Say "On Windows 11 it may sit under 'Show more options'." 'Yellow'
Say ""
exit 0
