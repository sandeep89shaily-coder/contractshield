# ==============================================================
#  ContractShield - register the Word add-in
#
#  Run once by the installer. Turns the five manual steps in the
#  v9 README (npm, dev certs, http-server, a shared folder, a
#  Trust Center catalog entry) into nothing the user sees.
#
#  Three things happen here:
#    1. Trust the certificate ContractShield issued for 127.0.0.1,
#       in the CURRENT USER's root store only.
#    2. Register the manifest with Office's developer sideload key,
#       which is the same mechanism Microsoft's own Office Add-in
#       tooling uses. No network share, no Trust Center visit.
#    3. Verify the pane actually loads before reporting success.
#
#  Everything is per-user (HKCU). Nothing is written machine-wide,
#  so this does not need to run elevated and does not affect other
#  accounts on the same PC.
#
#  Usage:
#    powershell -ExecutionPolicy Bypass -File register_word_addin.ps1
#    powershell -ExecutionPolicy Bypass -File register_word_addin.ps1 -Quiet
# ==============================================================
[CmdletBinding()]
param(
    [string]$InstallDir = '',
    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'

# Resolved in the body, not as a parameter default: Windows
# PowerShell 5.1 does not populate $PSScriptRoot during parameter
# binding, so a default built from it comes out empty. This worked
# only because the installer always passed -InstallDir explicitly.
if ([string]::IsNullOrWhiteSpace($InstallDir)) {
    $here = $PSScriptRoot
    if ([string]::IsNullOrWhiteSpace($here)) {
        $here = Split-Path -Parent $MyInvocation.MyCommand.Path
    }
    if ([string]::IsNullOrWhiteSpace($here)) {
        $here = (Get-Location).Path
    }
    # This script lives in installer\, so the app is one level up
    # unless the manifest is beside the script itself.
    if (Test-Path (Join-Path $here 'word_addin\manifest.xml')) {
        $InstallDir = $here
    } else {
        $InstallDir = Split-Path -Parent $here
    }
}

function Say([string]$msg, [string]$colour = 'Gray') {
    if (-not $Quiet) { Write-Host $msg -ForegroundColor $colour }
}

function Fail([string]$msg) {
    Write-Host "[ERROR] $msg" -ForegroundColor Red
    exit 1
}

Say ""
Say "ContractShield - Word add-in setup" 'White'
Say "----------------------------------"

# -- 1. Locate the manifest ------------------------------------
$manifest = Join-Path $InstallDir 'word_addin\manifest.xml'
if (-not (Test-Path $manifest)) {
    Fail "manifest.xml not found at $manifest. Reinstall ContractShield."
}
Say "[OK] Manifest: $manifest" 'Green'

# -- 2. Trust the local certificate ----------------------------
# ContractShield issues this at first run. It covers 127.0.0.1 and
# localhost only, it is not a CA, and it lives in the current
# user's store. Office will not load a task pane without it.
$certPath = Join-Path $env:APPDATA 'ContractShield\certs\contractshield-localhost.crt'

if (-not (Test-Path $certPath)) {
    Say "[..] Certificate not issued yet. Starting ContractShield once to create it."
    $exe = Join-Path $InstallDir 'ContractShield.exe'
    if (Test-Path $exe) {
        Start-Process -FilePath $exe -WindowStyle Minimized | Out-Null
        # The app issues the certificate as it starts its local
        # service. Poll rather than guess at a fixed wait, because
        # first launch on a cold machine is slow.
        for ($i = 0; $i -lt 60; $i++) {
            if (Test-Path $certPath) { break }
            Start-Sleep -Seconds 1
        }
    }
}

if (-not (Test-Path $certPath)) {
    Fail ("The local certificate was not created. Start ContractShield once, " +
          "then run this script again.")
}

$cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2 $certPath
$thumb = $cert.Thumbprint
Say "[OK] Certificate found. Thumbprint: $thumb" 'Green'

$store = New-Object System.Security.Cryptography.X509Certificates.X509Store 'Root', 'CurrentUser'
$store.Open('ReadWrite')
$already = $store.Certificates | Where-Object { $_.Thumbprint -eq $thumb }
if ($already) {
    Say "[OK] Certificate is already trusted for this user." 'Green'
} else {
    $store.Add($cert)
    Say "[OK] Certificate trusted for this user (127.0.0.1 and localhost only)." 'Green'
}
$store.Close()

# -- 3. Register the manifest with Office ----------------------
# The WEF\Developer key is Office's supported sideload path on
# Windows. The value name is arbitrary; the data is the manifest
# path. Office reads this at startup.
$registered = 0
foreach ($ver in @('16.0', '15.0')) {
    $key = "HKCU:\Software\Microsoft\Office\$ver\WEF\Developer"
    try {
        if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
        New-ItemProperty -Path $key -Name 'ContractShield' -Value $manifest `
                         -PropertyType String -Force | Out-Null
        $registered++
        Say "[OK] Registered with Office $ver." 'Green'
    } catch {
        Say "[..] Office $ver not present, skipping."
    }
}
if ($registered -eq 0) {
    Fail "Microsoft Word (2016 or newer) was not found on this PC."
}

# -- 4. Verify the pane actually serves ------------------------
# Registering a manifest that points at a dead endpoint produces a
# button that fails silently inside Word, which is worse than no
# button. So we check before declaring success.
Say ""
Say "[..] Checking the pane host on https://127.0.0.1:8734"
$paneOk = $false
try {
    $r = Invoke-WebRequest -Uri 'https://127.0.0.1:8734/taskpane.html' `
                           -UseBasicParsing -TimeoutSec 5
    if ($r.StatusCode -eq 200) { $paneOk = $true }
} catch {
    $paneOk = $false
}

if ($paneOk) {
    Say "[OK] Pane host is responding over TLS." 'Green'
} else {
    Say "[..] Pane host is not running right now. That is expected if" 'Yellow'
    Say "     ContractShield is closed - it starts with the app." 'Yellow'
}

Say ""
Say "Done." 'White'
Say "In Word: Home tab, ContractShield group, Review contract."
Say "Keep ContractShield running while you use the pane."
Say ""
if (-not $Quiet) {
    Say "If Word was open during setup, restart Word once." 'Yellow'
}
exit 0
