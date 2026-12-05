; installer.iss - Browsbot Phase 5, Step A5: builds Browsbot-Setup-1.0.0.exe (Inno Setup)
;
; - Installs for the current user only: no admin password needed
; - Adds Start menu + Desktop shortcuts and an entry in appwiz.cpl / Settings > Apps (with Uninstall)
; - Packs ONLY the finished release\Browsbot folder (no keys, no .env, no logs, no backups)
; - Uninstall keeps your results in Documents\Browsbot; it can also forget your keys + login if you ask

#define AppName "Browsbot"
#define AppVersion "1.0.0"
#define AppPublisher "Sasikumar Rajendran"
#define AppExe "Browsbot.exe"

[Setup]
AppId={{487FCFE3-0C41-4CC2-832B-536985CE58DB}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppCopyright=Copyright (c) 2026 {#AppPublisher}
VersionInfoVersion={#AppVersion}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} Setup
VersionInfoProductName={#AppName}
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
SetupIconFile=browsbot.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
OutputDir=release
OutputBaseFilename=Browsbot-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "release\Browsbot\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Open Browsbot now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Python cache files Browsbot creates inside its own folder
Type: filesandordirs; Name: "{app}\_internal\__pycache__"

[Code]
procedure StopBrowsbot();
var
  ResultCode: Integer;
begin
  { Close Browsbot (window, tray, web app and API) so its files can be replaced or removed }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /T /IM {#AppExe}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopBrowsbot();
  Result := '';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
  Params: String;
begin
  if CurUninstallStep = usUninstall then
  begin
    StopBrowsbot();
    Params := '--cleanup';
    if not UninstallSilent then
      if MsgBox('Also delete your saved AI keys, Browsbot key and login from this PC?' + #13#10 + #13#10 +
                'Choose No to keep them for a future reinstall.' + #13#10 +
                'Your results in Documents\Browsbot are always kept.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        Params := Params + ' --forget';
    { Removes Browsbot from Claude Desktop (and forgets keys if chosen) before the files are deleted }
    Exec(ExpandConstant('{app}\{#AppExe}'), Params, '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  end;
end;
