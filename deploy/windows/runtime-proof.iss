#ifndef StageDir
  #error StageDir missing
#endif
#ifndef ArtifactDir
  #error ArtifactDir missing
#endif
#ifdef WindowsApplication
  #define SetupGuid "EB3E087A-7BFC-45EB-A1B1-59154D55431B"
  #define DisplayName "Notenarchiv"
  #define CodeFolder "Notenarchiv"
  #define Artifact "Notenarchiv-0.1.0-win-x64-Setup"
#else
  #define SetupGuid "8E9325D4-09F7-4BA2-9398-39BD0E2E5391"
  #define DisplayName "Notenarchiv – Technikvorschau"
  #define CodeFolder "Notenarchiv-Technikvorschau"
  #define Artifact "Notenarchiv-0.1.0-win-x64-Runtime-Proof-Setup"
#endif

[Setup]
AppId={{{#SetupGuid}}
AppName={#DisplayName}
AppVersion=0.1.0
AppVerName={#DisplayName} 0.1.0
AppPublisher=Notenarchiv
DefaultDirName={localappdata}\Programs\{#CodeFolder}
DefaultGroupName={#CodeFolder}
PrivilegesRequired=lowest
AllowUNCPath=no
AllowNetworkDrive=no
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
OutputDir={#ArtifactDir}
OutputBaseFilename={#Artifact}
SetupLogging=yes
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
AllowNoIcons=yes
#ifdef WindowsApplication
AppMutex=Local\Notenarchiv.Application
#endif

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Files]
Source: "{#StageDir}\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\app\*"; DestDir: "{app}\app"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\build-record.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\wheel-inventory.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\components.json"; DestDir: "{app}"; Flags: ignoreversion
#ifdef WindowsApplication
Source: "{#StageDir}\distribution.json"; DestDir: "{app}"; Flags: ignoreversion
#endif
#ifdef BundledOCR
Source: "{#StageDir}\ocr\*"; DestDir: "{app}\ocr"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\ocr-notices\*"; DestDir: "{app}\ocr-notices"; Flags: ignoreversion
Source: "{#StageDir}\ocr-build-record.json"; DestDir: "{app}"; Flags: ignoreversion
#endif

[Icons]
#ifdef WindowsApplication
Name: "{group}\Notenarchiv"; Filename: "{app}\runtime\python.exe"; Parameters: "-I -B ""{app}\app\scripts\windows_launcher.py"""; WorkingDir: "{app}\app"
Name: "{group}\Notenarchiv deinstallieren"; Filename: "{uninstallexe}"
#else
Name: "{group}\Notenarchiv-Laufzeit prüfen"; Filename: "{app}\runtime\python.exe"; Parameters: "-I -B ""{app}\app\scripts\windows_runtime_proof.py"" --interactive"; WorkingDir: "{app}\app"
Name: "{group}\Technikvorschau deinstallieren"; Filename: "{uninstallexe}"
#endif

[Messages]
#ifdef WindowsApplication
de.WelcomeLabel2=Diese Installationsdatei richtet Notenarchiv und seine private Laufzeit für den aktuellen Windows-Benutzer ein. Die Anwendung legt Daten getrennt vom Programm ab.
#else
de.WelcomeLabel2=Diese Technikvorschau installiert die Notenarchiv-Anwendung und ihre private Laufzeit für einen synthetischen Test. Sie ist für die Archivnutzung noch nicht freigegeben.
#endif

[Code]
const
  SetupRegistration = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#SetupGuid}}_is1';
  FixedDrive = 3;

function GetDriveType(RootPath: String): LongWord;
  external 'GetDriveTypeW@kernel32.dll stdcall';

function GetFileAttributes(Name: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';

function HasEntries(Directory: String): Boolean;
var
  Item: TFindRec;
begin
  Result := False;
  if FindFirst(AddBackslash(Directory) + '*', Item) then
  begin
    try
      repeat
        Result := (Item.Name <> '.') and (Item.Name <> '..');
      until Result or not FindNext(Item);
    finally
      FindClose(Item);
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Target, Drive, Ancestor, Parent: String;
  Attributes: LongWord;
begin
  if RegKeyExists(HKCU, SetupRegistration) then
  begin
    Result := 'Bitte deinstallieren Sie zuerst das bereits registrierte Programm. Daten bleiben im getrennten Benutzerordner.';
    Exit;
  end;
  Target := ExpandConstant('{app}');
  Result := 'Bitte wählen Sie einen neuen, leeren lokalen Installationsordner.';
#ifdef WindowsApplication
  Parent := Lowercase(AddBackslash(ExpandConstant('{localappdata}\Notenarchiv')));
  Ancestor := Lowercase(AddBackslash(Target));
  if (Pos(Parent, Ancestor) = 1) or (Pos(Ancestor, Parent) = 1) then
    Exit;
#endif
  Drive := ExtractFileDrive(Target);
  if (Length(Drive) <> 2) or (Copy(Drive, 2, 1) <> ':') then
    Exit;
  if GetDriveType(AddBackslash(Drive)) <> FixedDrive then
    Exit;
  if FileExists(Target) or (DirExists(Target) and HasEntries(Target)) then
    Exit;
  Ancestor := Target;
  repeat
    Attributes := GetFileAttributes(Ancestor);
    if (Attributes <> $FFFFFFFF) and (Attributes and $400 <> 0) then
      Exit;
    Parent := ExtractFileDir(Ancestor);
    if Parent = Ancestor then
      Break;
    Ancestor := Parent;
  until Ancestor = '';
  Result := '';
end;
