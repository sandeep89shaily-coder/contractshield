# ==============================================================
#  ContractShield - remove the Word add-in
#
#  Run by the uninstaller. Anything the install added is taken back
#  out, including the trusted certificate. An uninstaller that
#  leaves a trusted certificate behind on someone's machine is not
#  an uninstaller.
#
#  Usage:
#    powershell -ExecutionPolicy Bypass -File unregister_word_addin.ps1 -Quiet
# ==============================================================
[CmdletBinding()]
param([switch]$Quiet, [switch]$KeepData)

$ErrorActionPreference = 'SilentlyContinue'

function Say([string]$msg, [string]$colour = 'Gray') {
    if (-not $Quiet) { Write-Host $msg -ForegroundColor $colour }
}

Say ""
Say "Removing the ContractShield Word add-in" 'White'

# -- 1. Unregister the manifest --------------------------------
foreach ($ver in @('16.0', '15.0')) {
    $key = "HKCU:\Software\Microsoft\Office\$ver\WEF\Developer"
    if (Test-Path $key) {
        Remove-ItemProperty -Path $key -Name 'ContractShield' -Force
        Say "[OK] Unregistered from Office $ver." 'Green'
    }
}

# -- 2. Untrust and delete the certificate ---------------------
$store = New-Object System.Security.Cryptography.X509Certificates.X509Store 'Root', 'CurrentUser'
$store.Open('ReadWrite')
$removed = 0
foreach ($c in @($store.Certificates)) {
    if ($c.Subject -like '*ContractShield Local*') {
        $store.Remove($c)
        $removed++
    }
}
$store.Close()
if ($removed -gt 0) {
    Say "[OK] Removed $removed trusted certificate(s)." 'Green'
} else {
    Say "[OK] No ContractShield certificate was trusted." 'Green'
}

$certDir = Join-Path $env:APPDATA 'ContractShield\certs'
if (Test-Path $certDir) {
    Remove-Item $certDir -Recurse -Force
    Say "[OK] Deleted the local certificate and its private key." 'Green'
}

# -- 3. Word's own cached copy of the add-in -------------------
$wef = Join-Path $env:LOCALAPPDATA 'Microsoft\Office\16.0\Wef'
if (Test-Path $wef) {
    Get-ChildItem $wef -Recurse -Filter '*ContractShield*' |
        Remove-Item -Recurse -Force
    Say "[OK] Cleared Word's add-in cache." 'Green'
}

# -- 4. Data is left alone unless asked ------------------------
# The matter database and the firm policy library are the user's
# own work product and their client's information. Removing them
# on uninstall would be destroying records a lawyer may be
# required to keep, so it never happens by default.
if (-not $KeepData) {
    Say ""
    Say "Your matter history and firm policy library have been left in" 'Yellow'
    Say "  $env:APPDATA\ContractShield" 'Yellow'
    Say "Delete that folder yourself if you want the records gone." 'Yellow'
}

Say ""
Say "Done. Restart Word to clear the ribbon button." 'White'
exit 0
