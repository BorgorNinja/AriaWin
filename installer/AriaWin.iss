#ifndef MyAppVersion
  #define MyAppVersion "1.0.2"
#endif

[Setup]
AppId={{8E9A7C41-3B5F-4D8E-9C12-6F0A4B7D2E19}
AppName=AriaWin
AppVersion={#MyAppVersion}
AppVerName=AriaWin {#MyAppVersion}
AppPublisher=BorgorNinja
AppPublisherURL=https://github.com/BorgorNinja/AriaWin
AppSupportURL=https://github.com/BorgorNinja/AriaWin/issues
AppUpdatesURL=https://github.com/BorgorNinja/AriaWin/releases
DefaultDirName={autopf}\AriaWin
DefaultGroupName=AriaWin
AllowNoIcons=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=AriaWin-Setup
SetupIconFile=..\assets\ariawin.ico
UninstallDisplayIcon={app}\AriaWin.exe
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startupicon"; Description: "Start AriaWin automatically when Windows starts"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\AriaWin\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AriaWin"; Filename: "{app}\AriaWin.exe"
Name: "{group}\Uninstall AriaWin"; Filename: "{uninstallexe}"
Name: "{autodesktop}\AriaWin"; Filename: "{app}\AriaWin.exe"; Tasks: desktopicon
Name: "{userstartup}\AriaWin"; Filename: "{app}\AriaWin.exe"; Tasks: startupicon

[Run]
Filename: "{app}\AriaWin.exe"; Description: "{cm:LaunchProgram,AriaWin}"; Flags: nowait postinstall skipifsilent
