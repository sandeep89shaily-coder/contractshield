; ============================================================
;  ContractShield - Inno Setup script
;  Compiled by installer\build_installer.bat via ISCC.
;
;  CHANGES FOR v10.6
;
;    * The background service starts with Windows. Without it the
;      Word pane stops working after every reboot and reports a
;      Microsoft error about internet connectivity that has nothing
;      to do with what went wrong.
;    * The Word add-in registers itself, so a lawyer does not need
;      npm, a dev certificate tool and a Trust Center visit.
;    * "Review with ContractShield" is added to the right-click
;      menu, because most contracts arrive as PDFs and a Word add-in
;      cannot touch one.
;
;  Everything is PER-USER. PrivilegesRequired=lowest, HKCU only, no
;  elevation prompt, no effect on other accounts on the same PC.
;  That also keeps the privacy claim true: each person's contract
;  text stays on their own machine.
; ============================================================

[Setup]
; Inno resolves every relative Source path against the folder the
; .iss lives in, which is installer\. The build output is at the
; project root, so without this it looks for installer\dist\ and
; aborts with "No files found matching" — a message that names the
; path it invented rather than the assumption it made.
SourceDir=..

AppName=ContractShield
AppVersion=10.6
AppPublisher=ContractShield
AppPublisherURL=https://contractshield.ca
DefaultDirName={autopf}\ContractShield
DefaultGroupName=ContractShield
OutputBaseFilename=ContractShieldSetup
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=LICENSE.txt
DisableProgramGroupPage=yes
UninstallDisplayName=ContractShield
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Files]
Source: "dist\ContractShield\*"; DestDir: "{app}"; \
    Flags: recursesubdirs createallsubdirs

[Icons]
Name: "{group}\ContractShield"; Filename: "{app}\ContractShield.exe"
Name: "{autodesktop}\ContractShield"; Filename: "{app}\ContractShield.exe"; \
    Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; \
    GroupDescription: "Shortcuts:"

; On by default and deliberately so. The Word pane is served by this
; service; without it the pane breaks after every reboot.
Name: "autostart"; \
    Description: "Run ContractShield in the background (recommended)"; \
    GroupDescription: "Integration:"

Name: "wordaddin"; \
    Description: "Add ContractShield to Microsoft Word"; \
    GroupDescription: "Integration:"; \
    Check: WordIsInstalled

; Most contracts arrive as PDFs, and a Word add-in cannot open one.
Name: "shellmenu"; \
    Description: "Add ""Review with ContractShield"" to the right-click menu (recommended for PDFs)"; \
    GroupDescription: "Integration:"

[Run]
; Order matters. The service first, so the pane host is already
; answering when the Word registration checks it — registering a
; manifest that points at a dead endpoint produces a ribbon button
; that fails silently inside Word.
Filename: "powershell.exe"; \
    Parameters: "-ExecutionPolicy Bypass -NoProfile -File ""{app}\installer\register_autostart.ps1"" -InstallDir ""{app}"" -Quiet"; \
    StatusMsg: "Setting ContractShield to run in the background..."; \
    Flags: runhidden waituntilterminated; \
    Tasks: autostart

Filename: "powershell.exe"; \
    Parameters: "-ExecutionPolicy Bypass -NoProfile -File ""{app}\installer\register_word_addin.ps1"" -InstallDir ""{app}"" -Quiet"; \
    StatusMsg: "Setting up the Word add-in..."; \
    Flags: runhidden waituntilterminated; \
    Tasks: wordaddin

Filename: "powershell.exe"; \
    Parameters: "-ExecutionPolicy Bypass -NoProfile -File ""{app}\installer\register_shell_menu.ps1"" -InstallDir ""{app}"" -Quiet"; \
    StatusMsg: "Adding the right-click menu..."; \
    Flags: runhidden waituntilterminated; \
    Tasks: shellmenu

Filename: "{app}\ContractShield.exe"; \
    Description: "Open ContractShield"; \
    Flags: nowait postinstall skipifsilent

[UninstallRun]
; These run BEFORE files are removed, so the scripts are still on
; disk. An uninstaller that leaves a trusted certificate or a
; startup entry behind is not an uninstaller.
Filename: "powershell.exe"; \
    Parameters: "-ExecutionPolicy Bypass -NoProfile -File ""{app}\installer\unregister_autostart.ps1"" -Quiet"; \
    Flags: runhidden waituntilterminated; \
    RunOnceId: "RemoveAutostart"

Filename: "powershell.exe"; \
    Parameters: "-ExecutionPolicy Bypass -NoProfile -File ""{app}\installer\unregister_word_addin.ps1"" -Quiet"; \
    Flags: runhidden waituntilterminated; \
    RunOnceId: "RemoveWordAddin"

Filename: "powershell.exe"; \
    Parameters: "-ExecutionPolicy Bypass -NoProfile -File ""{app}\installer\unregister_shell_menu.ps1"" -Quiet"; \
    Flags: runhidden waituntilterminated; \
    RunOnceId: "RemoveShellMenu"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
function WordIsInstalled(): Boolean;
var
  Dummy: String;
begin
  // Offering a Word integration to someone without Word is noise.
  Result :=
    RegQueryStringValue(HKCU, 'Software\Microsoft\Office\16.0\Word\InstallRoot',
                        'Path', Dummy) or
    RegQueryStringValue(HKLM, 'Software\Microsoft\Office\16.0\Word\InstallRoot',
                        'Path', Dummy) or
    RegQueryStringValue(HKLM, 'Software\Microsoft\Windows\CurrentVersion\App Paths\winword.exe',
                        '', Dummy);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  // The matter database and the firm policy library are the user's
  // own work product and their clients' information. A lawyer may be
  // required to retain them, so they are never removed on uninstall.
  if CurUninstallStep = usPostUninstall then
    MsgBox('Your matter history and firm policy library have been left in' + #13#10 +
           ExpandConstant('{userappdata}\ContractShield') + #13#10 + #13#10 +
           'Delete that folder yourself if you want the records gone.',
           mbInformation, MB_OK);
end;
