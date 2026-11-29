# ==============================================================
#  ContractShield - stop starting with Windows
# ==============================================================
[CmdletBinding()]
param([switch]$Quiet)

$ErrorActionPreference = 'SilentlyContinue'

function Say([string]$msg, [string]$colour = 'Gray') {
    if (-not $Quiet) { Write-Host $msg -ForegroundColor $colour }
}

Say ""
Say "Removing ContractShield from startup" 'White'

$runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
if (Get-ItemProperty -Path $runKey -Name 'ContractShield' -ErrorAction SilentlyContinue) {
    Remove-ItemProperty -Path $runKey -Name 'ContractShield' -Force
    Say "[OK] Removed from startup." 'Green'
} else {
    Say "[OK] Was not registered." 'Green'
}

foreach ($name in @('ContractShield', 'ContractShieldService', 'pythonw')) {
    Get-Process -Name $name -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -like '*ContractShield*' } |
        Stop-Process -Force
}
Say "[OK] Service stopped." 'Green'
Say ""
exit 0
