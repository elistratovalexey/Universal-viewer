#define AppName "Universal Viewer"
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
; НЕ МЕНЯТЬ AppId — именно он обеспечивает обновление поверх старой версии!
AppId={{7C3A5E91-2B4D-4F6A-9E8C-1D2F3A4B5C6D}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=elistratovalexey
DefaultDirName={autopf}\UniversalViewer
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=UniversalViewer-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
UninstallDisplayIcon={app}\UniversalViewer.exe

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "..\dist\UniversalViewer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\UniversalViewer.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\UniversalViewer.exe"; Tasks: desktopicon
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\UniversalViewer.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
