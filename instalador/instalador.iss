; Instalador para Windows (Inno Setup 7). No se usa a mano: lo llama construir.py con /DVersion=…
#define Nombre "Gestor documental"
#define Programa "GestorDocumental.exe"
#define Pagina "https://github.com/DVG050682/Gestor_Documental"

[Setup]
; El identificador no debe cambiar nunca: con él se reconoce la versión anterior y se actualiza en su sitio.
AppId={{6E2C1B0A-7E57-4B7B-9C55-4F0D3A1C8D21}
AppName={#Nombre}
AppVersion={#Version}
AppVerName={#Nombre} {#Version}
AppPublisher=DAVIDVG2K
AppPublisherURL={#Pagina}
VersionInfoVersion={#Version}
; Solo para el usuario actual: no pide permisos de administrador.
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\Gestor documental
DisableProgramGroupPage=yes
DisableDirPage=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
AppMutex=GestorDocumentalInteligente
ShowLanguageDialog=yes
LanguageDetectionMethod=uilanguage
SourceDir=..
OutputDir=dist
OutputBaseFilename=GestorDocumental-{#Version}-instalador
SetupIconFile=build\icono.ico
UninstallDisplayIcon={app}\{#Programa}
UninstallDisplayName={#Nombre}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "zh"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[CustomMessages]
es.Conservado=Se ha quitado el programa.%n%nTus documentos siguen en su carpeta. También se conservan tu configuración, el índice y las copias, por si vuelves a instalarlo, en:%n%1
en.Conservado=The program has been removed.%n%nYour documents are still in their folder. Your settings, index and backups are also kept, in case you install it again, in:%n%1
zh.Conservado=程序已移除。%n%n您的文档仍在原文件夹中。您的设置、索引和备份也已保留，以便日后重新安装，位置：%n%1

[Tasks]
Name: "escritorio"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Al actualizar, que no queden piezas de la versión anterior. Aquí solo hay archivos del programa.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\licencias"

[UninstallDelete]
; Copia de los archivos de lectura de imágenes, que solo se crea si la ruta del programa lleva tildes o letras chinas.
Type: filesandordirs; Name: "{commonappdata}\GestorDocumental\tessdata"
Type: dirifempty; Name: "{commonappdata}\GestorDocumental"

[Files]
Source: "build\programa\GestorDocumental\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#Nombre}"; Filename: "{app}\{#Programa}"; AppUserModelID: "GestorDocumentalInteligente"
Name: "{autodesktop}\{#Nombre}"; Filename: "{app}\{#Programa}"; AppUserModelID: "GestorDocumentalInteligente"; Tasks: escritorio

[Run]
Filename: "{app}\{#Programa}"; Description: "{cm:LaunchProgram,{#Nombre}}"; Flags: nowait postinstall skipifsilent

[Code]
const
  Inicio = 'Software\Microsoft\Windows\CurrentVersion\Run';
  Avisos = 'GestorDocumentalAvisos';

procedure CurUninstallStepChanged(Paso: TUninstallStep);
var
  Orden: String;
begin
  { La entrada de avisos solo se quita si abre esta copia del programa. }
  if (Paso = usUninstall) and RegQueryStringValue(HKCU, Inicio, Avisos, Orden) then
    if Pos(Lowercase(ExpandConstant('{app}\')), Lowercase(Orden)) > 0 then
      RegDeleteValue(HKCU, Inicio, Avisos);
  if (Paso = usPostUninstall) and not UninstallSilent then
    MsgBox(FmtMessage(CustomMessage('Conservado'), [ExpandConstant('{localappdata}\GestorDocumental')]), mbInformation, MB_OK);
end;
