#ifndef StageDir
  #error StageDir missing
#endif
#ifndef ArtifactDir
  #error ArtifactDir missing
#endif
#define PreviewGuid "8E9325D4-09F7-4BA2-9398-39BD0E2E5391"

[Setup]
AppId={{{#PreviewGuid}}
AppName=Notenarchiv – Technikvorschau
AppVersion=0.1.0
AppVerName=Notenarchiv – Technikvorschau 0.1.0
AppPublisher=Notenarchiv
DefaultDirName={localappdata}\Programs\Notenarchiv-Technikvorschau
DefaultGroupName=Notenarchiv-Technikvorschau
PrivilegesRequired=lowest
AllowUNCPath=no
AllowNetworkDrive=no
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
OutputDir={#ArtifactDir}
OutputBaseFilename=Notenarchiv-0.1.0-win-x64-Runtime-Proof-Setup
SetupLogging=yes
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
AllowNoIcons=yes

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Files]
Source: "{#StageDir}\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\app\*"; DestDir: "{app}\app"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\build-record.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\wheel-inventory.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\components.json"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Notenarchiv-Laufzeit prüfen"; Filename: "{app}\runtime\python.exe"; Parameters: "-I -B ""{app}\app\scripts\windows_runtime_proof.py"" --interactive"; WorkingDir: "{app}\app"
Name: "{group}\Technikvorschau deinstallieren"; Filename: "{uninstallexe}"

[Messages]
de.WelcomeLabel2=Diese Technikvorschau installiert die Notenarchiv-Anwendung und ihre private Laufzeit für einen synthetischen Test. Sie ist für die Archivnutzung noch nicht freigegeben.

[Code]
const
  PreviewRegistration = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#PreviewGuid}}_is1';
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
  if RegKeyExists(HKCU, PreviewRegistration) then
  begin
    Result := 'Bitte deinstallieren Sie zuerst die bereits registrierte Notenarchiv-Technikvorschau.';
    Exit;
  end;
  Target := ExpandConstant('{app}');
  Result := 'Bitte wählen Sie einen neuen, leeren lokalen Installationsordner.';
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
