; This file is part of Telewhite, a fork of Telegram Desktop.
;
; For license and copyright information please follow this link:
; https://github.com/telegramdesktop/tdesktop/blob/master/LEGAL
;
; The installer of Telewhite (Inno Setup 6). Installs for the current user
; without administrator rights to %LOCALAPPDATA%\Programs\Telewhite, the
; folder the old install.ps1 used, so the chats in tdata stay. Adds a Start
; menu shortcut, an optional desktop one and an entry in "Apps & features"
; with an uninstaller. Shows the GNU GPL before the install.
;
; Updating an install of an older Telewhite (Telegram.exe in the folder):
; the running copies from the folder are closed, Telegram.exe is removed
; and the Startup, Send To, desktop and taskbar shortcuts that pointed to
; it are moved to Telewhite.exe.
;
; Built by the CI of lucudar/telewhite-build:
;   iscc /DMyAppVersion=7.4.1 /DMySourceSha=0123456789 ^
;     /DReleasePath=<folder with Telewhite.exe> /DOutputDir=<folder> ^
;     Telegram\build\telewhite_setup.iss

#define MyAppName "Telewhite"
#define MyAppPublisher "Telewhite (unofficial fork of Telegram Desktop)"
#define MyAppURL "https://github.com/lucudar/telewhite-build"
#define MySourceURL "https://github.com/lucudar/tdesktop"
#define MyAppExeName "Telewhite.exe"
#define MyOldExeName "Telegram.exe"
; The same id as AppId in Telegram/SourceFiles/core/version.h.
#define MyAppId "1073B41B-AA4D-4B0F-BE6D-B20BB2EE0FB6"
#define RepoRoot SourcePath + "..\..\"

#ifndef MyAppVersion
  #define MyAppVersion "7.4.1"
#endif
#ifndef MySourceSha
  #define MySourceSha "local"
#endif
#ifndef ReleasePath
  #define ReleasePath RepoRoot + "out\Release"
#endif
#ifndef OutputDir
  #define OutputDir ReleasePath
#endif

[Setup]
AppId={{{#MyAppId}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion} ({#MySourceSha})
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MySourceURL}
AppUpdatesURL={#MyAppURL}/releases
AppCopyright=GNU GPL v3, based on Telegram Desktop
AppComments=Unofficial Telegram client. Source: {#MySourceURL}/tree/{#MySourceSha}
DefaultDirName={autopf}\{#MyAppName}
DisableDirPage=auto
UsePreviousAppDir=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile={#RepoRoot}LICENSE
OutputDir={#OutputDir}
OutputBaseFilename=Telewhite-setup-x64
SetupIconFile={#SourcePath}..\Resources\art\icon256.ico
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=auto
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
ru.DeleteData=Удалить и данные Telewhite из папки%n%1?%n%nЭто вход в аккаунты, кэш, настройки, журналы удалённых и изменённых сообщений. Нажмите «Нет», чтобы оставить их: после повторной установки Telewhite откроется сразу с вашими чатами.
en.DeleteData=Also delete the data of Telewhite in%n%1?%n%nThis is the login to the accounts, the cache, the settings, the journals of deleted and edited messages. Press "No" to keep them: after a new install Telewhite opens with your chats.
ru.SourceInfo=Telewhite — неофициальный клиент Telegram, свободная программа под GNU GPL v3. Исходный код этой сборки: {#MySourceURL}/tree/{#MySourceSha}
en.SourceInfo=Telewhite is an unofficial Telegram client, free software under the GNU GPL v3. Source code of this build: {#MySourceURL}/tree/{#MySourceSha}

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; The exe of Telewhite before batch 43 and the backups of the updates.
Type: files; Name: "{app}\{#MyOldExeName}"
Type: files; Name: "{app}\{#MyOldExeName}.old"
Type: files; Name: "{app}\{#MyAppExeName}.old"

[Files]
Source: "{#ReleasePath}\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#ReleasePath}\modules\x64\d3d\d3dcompiler_47.dll"; DestDir: "{app}\modules\x64\d3d"; Flags: ignoreversion skipifsourcedoesntexist
Source: "{#RepoRoot}LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "{#RepoRoot}LEGAL"; DestDir: "{app}"; DestName: "LEGAL.txt"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
; Exactly the path AppUserModelId::ValidateShortcut() of the app checks,
; so the app adds its notification properties to it and makes no copy.
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\log*.txt"
Type: files; Name: "{app}\*.old"
Type: files; Name: "{app}\{#MyOldExeName}"
Type: filesandordirs; Name: "{app}\DebugLogs"
Type: filesandordirs; Name: "{app}\tupdates"
Type: filesandordirs; Name: "{app}\tdumps"
Type: filesandordirs; Name: "{app}\modules"
Type: dirifempty; Name: "{app}"

[Code]
var
  DeleteData: Boolean;

function PowerShellQuote(Value: String): String;
begin
  StringChangeEx(Value, '''', '''''', True);
  Result := '''' + Value + '''';
end;

// Closes Telewhite and the old Telegram.exe of Telewhite, but only the
// copies started from the install folder: the official Telegram and the
// portable copies elsewhere are not touched.
procedure StopRunningCopies;
var
  Command: String;
  ResultCode: Integer;
begin
  Command := '-NoProfile -NonInteractive -WindowStyle Hidden -Command "'
    + '$dir = [IO.Path]::GetFullPath(' + PowerShellQuote(ExpandConstant('{app}')) + ').TrimEnd([char]92) + [char]92; '
    + 'Get-Process -Name Telewhite,Telegram -ErrorAction SilentlyContinue | '
    + 'Where-Object { $_.Path -and $_.Path.StartsWith($dir, [StringComparison]::OrdinalIgnoreCase) } | '
    + 'ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue; $_.WaitForExit(10000) | Out-Null }"';
  if not Exec('powershell.exe', Command, '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
    Log('Could not run PowerShell to close the running copies.');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopRunningCopies;
  Result := '';
end;

function SamePath(const A, B: String): Boolean;
begin
  Result := CompareText(ExpandFileName(A), ExpandFileName(B)) = 0;
end;

// Moves a shortcut that starts the old Telegram.exe of the install folder
// to Telewhite.exe, under the new name when it is given.
procedure MoveShortcut(const Path, NewPath: String);
var
  Shell, Link, Created: Variant;
  OldExe, NewExe, Target, Arguments: String;
begin
  if not FileExists(Path) then
    Exit;
  OldExe := ExpandConstant('{app}\{#MyOldExeName}');
  NewExe := ExpandConstant('{app}\{#MyAppExeName}');
  try
    Shell := CreateOleObject('WScript.Shell');
    Link := Shell.CreateShortcut(Path);
    Target := Link.TargetPath;
    if (Target = '') or not SamePath(Target, OldExe) then
      Exit;
    Arguments := Link.Arguments;
    if (NewPath <> '') and not SamePath(NewPath, Path) then
    begin
      DeleteFile(Path);
      Created := Shell.CreateShortcut(NewPath);
    end else
      Created := Link;
    Created.TargetPath := NewExe;
    Created.Arguments := Arguments;
    Created.WorkingDirectory := ExpandConstant('{app}');
    Created.IconLocation := NewExe + ',0';
    Created.Save;
    Log('Shortcut moved to ' + NewExe + ': ' + Path);
  except
    Log('Could not move the shortcut ' + Path + ': ' + GetExceptionMessage);
  end;
end;

procedure MoveTaskbarPins;
var
  Folder: String;
  FindRec: TFindRec;
begin
  Folder := ExpandConstant('{userappdata}\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar');
  if FindFirst(Folder + '\*.lnk', FindRec) then
  begin
    try
      repeat
        MoveShortcut(Folder + '\' + FindRec.Name, '');
      until not FindNext(FindRec);
    finally
      FindClose(FindRec);
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    MoveShortcut(ExpandConstant('{userstartup}\Telegram.lnk'), ExpandConstant('{userstartup}\{#MyAppName}.lnk'));
    MoveShortcut(ExpandConstant('{userstartup}\{#MyAppName}.lnk'), '');
    MoveShortcut(ExpandConstant('{usersendto}\Telegram.lnk'), ExpandConstant('{usersendto}\{#MyAppName}.lnk'));
    MoveShortcut(ExpandConstant('{usersendto}\{#MyAppName}.lnk'), '');
    MoveShortcut(ExpandConstant('{userdesktop}\Telegram.lnk'), ExpandConstant('{userdesktop}\{#MyAppName}.lnk'));
    MoveShortcut(ExpandConstant('{userdesktop}\{#MyAppName}.lnk'), '');
    MoveShortcut(ExpandConstant('{userprograms}\Telegram.lnk'), ExpandConstant('{userprograms}\{#MyAppName}.lnk'));
    MoveTaskbarPins;
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
    WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 + CustomMessage('SourceInfo');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    StopRunningCopies;
    // Removes the autostart and Send To shortcuts, the notification source.
    Exec(ExpandConstant('{app}\{#MyAppExeName}'), '-cleanup', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, ResultCode);
    DeleteData := (not UninstallSilent)
      and DirExists(ExpandConstant('{app}\tdata'))
      and (MsgBox(FmtMessage(CustomMessage('DeleteData'), [ExpandConstant('{app}')]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES);
  end else if CurUninstallStep = usPostUninstall then
  begin
    if DeleteData then
    begin
      DelTree(ExpandConstant('{app}\tdata'), True, True, True);
      DelTree(ExpandConstant('{app}\tcache'), True, True, True);
      DeleteFile(ExpandConstant('{app}\data'));
      DeleteFile(ExpandConstant('{app}\data_config'));
      RemoveDir(ExpandConstant('{app}'));
    end;
  end;
end;
