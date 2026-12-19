; Windows-installatieprogramma (Inno Setup). Wordt gebouwd door GitHub Actions.
; KEUZE: installatie per gebruiker (geen beheerdersrechten nodig) in
; %LOCALAPPDATA%\Programs\Prijscheck. Gegevens staan apart in C:\Users\<naam>\Prijscheck
; en blijven staan bij bijwerken of verwijderen.
#ifndef Versie
  #define Versie "0.0.0"
#endif

[Setup]
AppId={{7B1F3C52-6A4E-4C1B-9E52-5D2A8F0C9A11}
AppName=Prijscheck
AppVersion={#Versie}
AppPublisher=Prijscheck
DefaultDirName={localappdata}\Programs\Prijscheck
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=..\uit
OutputBaseFilename=Prijscheck-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\Prijscheck.exe
CloseApplications=yes

[Languages]
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"

[Files]
Source: "..\dist\Prijscheck\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\HANDLEIDING.md"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
; oude programmabestanden weg vóór het bijwerken (gegevens staan elders)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autodesktop}\Prijscheck"; Filename: "{app}\Prijscheck.exe"
Name: "{userprograms}\Prijscheck"; Filename: "{app}\Prijscheck.exe"

[Run]
Filename: "{app}\Prijscheck.exe"; Description: "Prijscheck nu starten"; Flags: nowait postinstall skipifsilent
