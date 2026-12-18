; Inno Setup 6 Installer Script for Sreenil Pixel

#define MyAppName "Sreenil Pixel"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Sreenil Pixel"
#define MyAppExeName "SreenilPixel.exe"
#define MyProgId "SreenilPixel.ImageFile"

[Setup]
AppId={{8D7B2B14-6C4A-4E9B-9A2F-5A41C1F20B10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=..\dist\installer
OutputBaseFilename=SreenilPixel-Setup-{#MyAppVersion}-win64
SetupIconFile=..\assets\app_icon.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "openwith"; Description: "Register in Windows 'Open with' and Default Apps for supported image formats"; GroupDescription: "Windows Integration"

[Files]
Source: "..\dist\SreenilPixel\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; ProgID
Root: HKCU; Subkey: "Software\Classes\{#MyProgId}"; ValueType: string; ValueData: "{#MyAppName} Image"; Flags: uninsdeletekey; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\{#MyProgId}\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\{#MyProgId}\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: openwith

; Applications\<exe> for Explorer "Open with" menu
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#MyAppName}"; Flags: uninsdeletekey; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\shell\open"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#MyAppName}"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: openwith

; Direct right-click menu entry for Windows-recognized image files
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\image\shell\SreenilPixel"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Open with {#MyAppName}"; Flags: uninsdeletekey; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\image\shell\SreenilPixel"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\image\shell\SreenilPixel\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: openwith

; SupportedTypes & Capabilities
#define AddExt(str Ext) \
  "Root: HKCU; Subkey: ""Software\Classes\Applications\" + MyAppExeName + "\SupportedTypes""; ValueType: string; ValueName: """ + Ext + """; ValueData: """"; Tasks: openwith" + NewLine + \
  "Root: HKCU; Subkey: ""Software\Classes\" + Ext + "\OpenWithProgids""; ValueType: none; ValueName: """ + MyProgId + """; ValueData: """"; Flags: uninsdeletevalue; Tasks: openwith" + NewLine + \
  "Root: HKCU; Subkey: ""Software\SreenilPixel\Capabilities\FileAssociations""; ValueType: string; ValueName: """ + Ext + """; ValueData: """ + MyProgId + """; Tasks: openwith"

Root: HKCU; Subkey: "Software\SreenilPixel\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"; Flags: uninsdeletekey; Tasks: openwith
Root: HKCU; Subkey: "Software\SreenilPixel\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "Fast image viewer, format converter, and compressor."; Tasks: openwith
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "{#MyAppName}"; ValueData: "Software\SreenilPixel\Capabilities"; Flags: uninsdeletevalue; Tasks: openwith

#emit AddExt(".png")
#emit AddExt(".apng")
#emit AddExt(".jpg")
#emit AddExt(".jpeg")
#emit AddExt(".jpe")
#emit AddExt(".jfif")
#emit AddExt(".webp")
#emit AddExt(".avif")
#emit AddExt(".avifs")
#emit AddExt(".heic")
#emit AddExt(".heif")
#emit AddExt(".hif")
#emit AddExt(".jxl")
#emit AddExt(".jp2")
#emit AddExt(".j2k")
#emit AddExt(".j2c")
#emit AddExt(".jpf")
#emit AddExt(".jpx")
#emit AddExt(".tif")
#emit AddExt(".tiff")
#emit AddExt(".gif")
#emit AddExt(".bmp")
#emit AddExt(".ico")
#emit AddExt(".cur")
#emit AddExt(".svg")
#emit AddExt(".svgz")
#emit AddExt(".exr")
#emit AddExt(".hdr")
#emit AddExt(".tga")
#emit AddExt(".psd")
#emit AddExt(".dng")
#emit AddExt(".cr2")
#emit AddExt(".cr3")
#emit AddExt(".nef")
#emit AddExt(".arw")
#emit AddExt(".raf")
#emit AddExt(".orf")
#emit AddExt(".rw2")
#emit AddExt(".pef")
#emit AddExt(".srw")
#emit AddExt(".ppm")
#emit AddExt(".pgm")
#emit AddExt(".pbm")

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
