# ==============================================================
#  ContractShield - remove the right-click menu
#
#  Takes out everything register_shell_menu.ps1 added. Per-user
#  keys only, so nothing is left behind for other accounts.
# ==============================================================
[CmdletBinding()]
param([switch]$Quiet)

$ErrorActionPreference = 'SilentlyContinue'

function Say([string]$msg, [string]$colour = 'Gray') {
    if (-not $Quiet) { Write-Host $msg -ForegroundColor $colour }
}

Say ""
Say "Removing the ContractShield right-click menu" 'White'

foreach ($ext in @('.pdf', '.docx', '.doc', '.txt', '.rtf')) {
    foreach ($key in @(
        "HKCU:\Software\Classes\SystemFileAssociations\$ext\shell\ContractShield",
        "HKCU:\Software\Classes\$ext\shell\ContractShield"
    )) {
        if (Test-Path $key) {
            Remove-Item -Path $key -Recurse -Force
        }
    }
    Say "[OK] $ext" 'Green'
}

foreach ($pdfWordKey in @(
    "HKCU:\Software\Classes\SystemFileAssociations\.pdf\shell\ContractShieldWord",
    "HKCU:\Software\Classes\.pdf\shell\ContractShieldWord"
)) {
    if (Test-Path $pdfWordKey) {
        Remove-Item -Path $pdfWordKey -Recurse -Force
    }
}
Say "[OK] Word conversion verb removed." 'Green'

$progId = "HKCU:\Software\Classes\ContractShield.Review"
if (Test-Path $progId) {
    Remove-Item -Path $progId -Recurse -Force
    Say "[OK] Handler unregistered." 'Green'
}

try {
    $sig = @'
using System;
using System.Runtime.InteropServices;
public static class ShellNotifyRemove {
    [DllImport("shell32.dll")]
    public static extern void SHChangeNotify(int e, uint f, IntPtr a, IntPtr b);
}
'@
    Add-Type -TypeDefinition $sig -ErrorAction SilentlyContinue
    [ShellNotifyRemove]::SHChangeNotify(0x08000000, 0x0000, [IntPtr]::Zero, [IntPtr]::Zero)
} catch { }

Say ""
Say "Done." 'White'
exit 0
