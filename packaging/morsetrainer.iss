; Setup für Windows (Inno Setup 6.3 oder neuer), gebaut in
; .github/workflows/release.yml: iscc /DAppVersion=X.Y packaging\morsetrainer.iss
; Installiert nur für den angemeldeten Benutzer, ohne Administratorrechte: Das
; Programm tauscht beim Update seine exe selbst aus und braucht dafür
; Schreibrecht in seinem Ordner (morsetrainer/net/update.py).
; Die Übungsdaten in %APPDATA%\Morsetrainer fasst das Setup nicht an.
#ifndef AppVersion
  #error AppVersion fehlt (/DAppVersion=X.Y)
#endif

[Setup]
; Nie ändern: Daran erkennt Windows die vorhandene Installation, und
; morsetrainer/net/update.py (UNINSTALL_KEY) trägt darunter die Version nach.
AppId={{947B6DF0-8710-4EFE-AAC4-10FC53A7B68D}
AppName=Morsetrainer
AppVersion={#AppVersion}
AppPublisher=DL4YM
AppPublisherURL=https://github.com/tilde1970/Morsetrainer
UninstallDisplayName=Morsetrainer
UninstallDisplayIcon={app}\Morsetrainer.exe
PrivilegesRequired=lowest
; Bei PrivilegesRequired=lowest: %LOCALAPPDATA%\Programs\Morsetrainer
DefaultDirName={autopf}\Morsetrainer
DisableDirPage=yes
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=morsetrainer.ico
OutputDir=..\dist
OutputBaseFilename=Morsetrainer-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
; Vorausgewählt (ohne Flag "unchecked").
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Morsetrainer.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Morsetrainer"; Filename: "{app}\Morsetrainer.exe"
Name: "{autodesktop}\Morsetrainer"; Filename: "{app}\Morsetrainer.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Morsetrainer.exe"; Description: "{cm:LaunchProgram,Morsetrainer}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Reste eines Updates im Programm
Type: files; Name: "{app}\Morsetrainer.old.exe"
Type: files; Name: "{app}\Morsetrainer.exe.new"
