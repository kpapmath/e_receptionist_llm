; Inno Setup 6 script for the Windows installer. Built by packaging/build.py, which passes:
;   /DAppVersion=<version> /DSourceDir=<PyInstaller folder> /DIconFile=<icon.ico> /DOutputDir=<dist>
; Installs for the current user without admin rights by default (the setup offers "all users").

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Camping Louisa Guide"
#define AppExe "camping-louisa-guide.exe"

[Setup]
AppId={{6C1F4E0B-3D52-4B7A-9A61-5E2B8C7D4F10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename=Camping-Louisa-Guide-{#AppVersion}-setup
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "greek"; MessagesFile: "compiler:Languages\Greek.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "kioskstartup"; Description: "Start the guide full screen (kiosk) when this user signs in"; GroupDescription: "Guest screen:"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{#AppName} (kiosk)"; Filename: "{app}\{#AppExe}"; Parameters: "--fullscreen"
Name: "{group}\Set admin password"; Filename: "{app}\{#AppExe}"; Parameters: "--set-admin-password"
Name: "{group}\Guide data folder"; Filename: "{localappdata}\{#AppName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{userstartup}\{#AppName} (kiosk)"; Filename: "{app}\{#AppExe}"; Parameters: "--fullscreen"; Tasks: kioskstartup

[Dirs]
Name: "{localappdata}\{#AppName}"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

; Models, admin password and logs in %LOCALAPPDATA%\Camping Louisa Guide are kept on uninstall.
