; Installer of BDStyler for Windows, compiled by Inno Setup 6.3 or newer (ISCC).
; tools/package_app.py compiles it with these definitions (ISCC /DName=value):
;
;   AppVersion      version of BDStyler, as shown (0.3.0)
;   VersionNumbers  the four numbers of the installer's version resource (0.3.0.0)
;   SourceDir       the BDStyler folder built by tools/build_app.py
;   OutputDir       folder that receives the installer
;   OutputName      name of the installer, without ".exe"
;   Architecture    Inno Setup architecture: x64compatible or arm64
;   IconFile        icon of the installer (BDStyler.ico)
;
; The user chooses an installation for themselves (no administrator rights, in
; %LOCALAPPDATA%\Programs) or for all users (Program Files). This file stays in ASCII.

#ifndef AppVersion
  #error Compile this script with tools/package_app.py, which defines AppVersion and the rest.
#endif

[Setup]
; Identifies BDStyler for upgrades and uninstallation: never change it.
AppId={{6F1C9E0A-2B57-4D3C-9A8E-5B0D7C41E2F3}
AppName=BDStyler
AppVersion={#AppVersion}
AppVerName=BDStyler {#AppVersion}
AppPublisher=The BDStyler authors
AppPublisherURL=https://github.com/pprriieeuurr/BDStyler
AppSupportURL=https://github.com/pprriieeuurr/BDStyler/issues
AppUpdatesURL=https://github.com/pprriieeuurr/BDStyler/releases
AppCopyright=Copyright 2026 the BDStyler authors. GNU GPL v3 or later.
VersionInfoVersion={#VersionNumbers}
VersionInfoDescription=BDStyler installer
DefaultDirName={autopf}\BDStyler
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed={#Architecture}
ArchitecturesInstallIn64BitMode={#Architecture}
; Windows 10 version 1809: the oldest that Qt 6 supports.
MinVersion=10.0.17763
OutputDir={#OutputDir}
OutputBaseFilename={#OutputName}
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\BDStyler.exe
UninstallDisplayName=BDStyler {#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"

[CustomMessages]
english.AssociateProjects=Open BDStyler files (projects and templates) with BDStyler
french.AssociateProjects=Ouvrir les fichiers BDStyler (projets et modèles) avec BDStyler
german.AssociateProjects=BDStyler-Dateien (Projekte und Vorlagen) BDStyler zuordnen
spanish.AssociateProjects=Abrir los archivos de BDStyler (proyectos y plantillas) con BDStyler
italian.AssociateProjects=Apri i file di BDStyler (progetti e modelli) con BDStyler
polish.AssociateProjects=Otwieraj pliki BDStyler (projekty i szablony) w programie BDStyler
english.ProjectFile=BDStyler project
french.ProjectFile=Projet BDStyler
german.ProjectFile=BDStyler-Projekt
spanish.ProjectFile=Proyecto de BDStyler
italian.ProjectFile=Progetto BDStyler
polish.ProjectFile=Projekt BDStyler
english.TemplateFile=BDStyler template
french.TemplateFile=Modèle BDStyler
german.TemplateFile=BDStyler-Vorlage
spanish.TemplateFile=Plantilla de BDStyler
italian.TemplateFile=Modello BDStyler
polish.TemplateFile=Szablon BDStyler

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "associate"; Description: "{cm:AssociateProjects}"

[InstallDelete]
; Files of a previous version that this one no longer has.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\licences"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\BDStyler"; Filename: "{app}\BDStyler.exe"
Name: "{autodesktop}\BDStyler"; Filename: "{app}\BDStyler.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.bdstyler\OpenWithProgids"; ValueType: string; ValueName: "BDStyler.Project"; ValueData: ""; Flags: uninsdeletevalue; Tasks: associate
Root: HKA; Subkey: "Software\Classes\BDStyler.Project"; ValueType: string; ValueName: ""; ValueData: "{cm:ProjectFile}"; Flags: uninsdeletekey; Tasks: associate
Root: HKA; Subkey: "Software\Classes\BDStyler.Project\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\BDStyler.exe,0"; Tasks: associate
Root: HKA; Subkey: "Software\Classes\BDStyler.Project\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\BDStyler.exe"" ""%1"""; Tasks: associate
Root: HKA; Subkey: "Software\Classes\Applications\BDStyler.exe\SupportedTypes"; ValueType: string; ValueName: ".bdstyler"; ValueData: ""; Flags: uninsdeletekey; Tasks: associate
; A template received from someone else: opened, it is added to those of the user.
Root: HKA; Subkey: "Software\Classes\.bdtemplate\OpenWithProgids"; ValueType: string; ValueName: "BDStyler.Template"; ValueData: ""; Flags: uninsdeletevalue; Tasks: associate
Root: HKA; Subkey: "Software\Classes\BDStyler.Template"; ValueType: string; ValueName: ""; ValueData: "{cm:TemplateFile}"; Flags: uninsdeletekey; Tasks: associate
Root: HKA; Subkey: "Software\Classes\BDStyler.Template\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\BDStyler.exe,0"; Tasks: associate
Root: HKA; Subkey: "Software\Classes\BDStyler.Template\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\BDStyler.exe"" ""%1"""; Tasks: associate
Root: HKA; Subkey: "Software\Classes\Applications\BDStyler.exe\SupportedTypes"; ValueType: string; ValueName: ".bdtemplate"; ValueData: ""; Flags: uninsdeletekey; Tasks: associate

[Run]
Filename: "{app}\BDStyler.exe"; Description: "{cm:LaunchProgram,BDStyler}"; Flags: nowait postinstall skipifsilent
