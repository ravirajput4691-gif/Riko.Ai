; Riko installer script — for Inno Setup (free): https://jrsoftware.org/isdl.php
;
; HOW TO USE
;   1. Run build_installer.bat first (produces dist\Riko\Riko.exe + all its deps).
;   2. Install Inno Setup if you haven't already.
;   3. Open THIS FILE in the Inno Setup Compiler (right-click > "Open with
;      Inno Setup Compiler", or File > Open inside the app).
;   4. Click Build > Compile (or press Ctrl+F9).
;   5. installer\Output\Riko-Setup.exe is produced — that's the single file
;      you upload for download on riko.in.
;
; Uninstalling never touches %APPDATA%\Riko — that's where a user's .env,
; saved notes, and conversation history live, and an uninstall shouldn't
; silently delete someone's data.

#define MyAppName "Riko"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Your Name"
#define MyAppURL "https://riko.in"
#define MyAppExeName "Riko.exe"

[Setup]
; Generate your own GUID in the Inno Setup IDE via Tools > Generate GUID,
; and keep it the same across future versions — Windows uses it to
; recognize "this is an update to the same app" vs "a different app".
AppId={{B6C2E1E4-6F2A-4E7B-9E7B-3B7E7B1B7B7B}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; Lets a user without admin rights install anyway (installs to their own
; profile instead of Program Files). Set to "admin" if you'd rather always
; require Program Files + a UAC prompt.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=Output
OutputBaseFilename=Riko-Setup
SetupIconFile=assets\icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Everything PyInstaller produced (Riko.exe, its bundled deps, and frontend/).
Source: "..\dist\Riko\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Removes the installed program files/folder itself on uninstall.
; %APPDATA%\Riko (user data — .env, notes, conversation history) is
; intentionally NOT listed here and is left alone.
Type: filesandordirs; Name: "{app}"
