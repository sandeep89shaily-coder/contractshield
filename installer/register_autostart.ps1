# ==============================================================
#  ContractShield - start with Windows
#
#  A lawyer's office cannot be asked to run a batch file every
#  morning. Without this, the Word pane stops working after every
#  reboot and reports a Microsoft error about internet connectivity
#  that has nothing to do with what actually went wrong.
#
#  Registers the background service to start at sign-in. Per-user
#  under HKCU, so no elevation and no effect on other accounts.
#
#  Usage:
#    powershell -ExecutionPolicy Bypass -File register_autostart.ps1
# ==============================================================
[CmdletBinding()]
param(
    [string]$InstallDir = '',
    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'

# Resolved in the body, not as a parameter default: Windows
# PowerShell 5.1 does not populate $PSScriptRoot during parameter
# binding, so a default built from it comes out empty.
if ([string]::IsNullOrWhiteSpace($InstallDir)) {
    $here = $PSScriptRoot
    if ([string]::IsNullOrWhiteSpace($here)) {
        $here = Split-Path -Parent $MyInvocation.MyCommand.Path
    }
    if ([string]::IsNullOrWhiteSpace($here)) {
        $here = (Get-Location).Path
    }
    $InstallDir = Split-Path -Parent $here
}
if ([string]::IsNullOrWhiteSpace($InstallDir)) {
    Write-Host "[ERROR] Could not work out where ContractShield is installed." -ForegroundColor Red
    exit 1
}

function Say([string]$msg, [string]$colour = 'Gray') {
    if (-not $Quiet) { Write-Host $msg -ForegroundColor $colour }
}

Say ""
Say "ContractShield - start with Windows" 'White'
Say "-----------------------------------"

# -- 1. What are we starting? ---------------------------------
# The frozen exe is preferred: it carries its own Python, so the
# office PC needs nothing installed.
# One executable, two modes. Two separate binaries would mean
# shipping Python and every library twice.
$exe = Join-Path $InstallDir 'ContractShield.exe'
$script = Join-Path $InstallDir 'app\contractshield_service.py'
if (-not (Test-Path $script)) {
    $script = Join-Path $InstallDir 'contractshield_service.py'
}

if (Test-Path $exe) {
    $command = "`"$exe`" --service"
    Say "[OK] Service: $exe --service" 'Green'
} elseif (Test-Path $script) {
    # pythonw runs without a console window. A black box on the
    # taskbar all day gets closed by someone tidying up, and then
    # Word breaks.
    $python = $null
    foreach ($c in @(
        (Join-Path $InstallDir '.venv\Scripts\pythonw.exe'),
        (Join-Path $InstallDir '.venv\Scripts\python.exe')
    )) {
        if (Test-Path $c) { $python = $c; break }
    }
    if (-not $python) {
        $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
        if (-not $cmd) { $cmd = Get-Command python.exe -ErrorAction SilentlyContinue }
        if ($cmd) { $python = $cmd.Source }
    }
    if (-not $python) {
        Write-Host "[ERROR] Python was not found and no frozen service exists." -ForegroundColor Red
        exit 1
    }
    $command = "`"$python`" `"$script`""
    Say "[OK] Service: $script" 'Green'
    Say "[OK] Python:  $python" 'Green'
} else {
    Write-Host "[ERROR] No ContractShield service found in $InstallDir" -ForegroundColor Red
    exit 1
}

# -- 2. Register it -------------------------------------------
$runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
New-ItemProperty -Path $runKey -Name 'ContractShield' -Value $command `
                 -PropertyType String -Force | Out-Null
Say "[OK] Registered to start at sign-in." 'Green'

# -- 3. Start it now ------------------------------------------
# Otherwise the first thing a new user does is reboot to make the
# product work, which is not the impression to leave.
$already = $false
try {
    $probe = New-Object System.Net.Sockets.TcpClient
    $probe.Connect('127.0.0.1', 8735)
    $probe.Close()
    $already = $true
} catch { }

if ($already) {
    Say "[OK] Already running." 'Green'
} else {
    Say "[..] Starting it now..."
    if (Test-Path $exe) {
        Start-Process -FilePath $exe -ArgumentList '--service' `
                      -WindowStyle Hidden | Out-Null
    } else {
        Start-Process -FilePath $python -ArgumentList "`"$script`"" `
                      -WindowStyle Hidden | Out-Null
    }
    Start-Sleep -Seconds 3
    Say "[OK] Started." 'Green'
}

Say ""
Say "Done. ContractShield now starts with Windows." 'White'
Say "Look for the shield icon near the clock."
Say ""
exit 0
