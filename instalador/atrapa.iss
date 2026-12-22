; Instalador de Atrapa (Inno Setup 6). Lo compila GitHub Actions: .github/workflows/compilar.yml
; Espera la carpeta ..\build\Atrapa ya preparada (Python + librerías + ffmpeg + QuickJS + código).
#ifndef AppVersion
  #define AppVersion "2.10"
#endif

[Setup]
AppId=Atrapa
AppName=Atrapa
AppVersion={#AppVersion}
AppVerName=Atrapa {#AppVersion}
AppPublisher=Adam
AppPublisherURL=https://github.com/aratio-nipido/Atrapa
DefaultDirName={localappdata}\Programs\Atrapa
DisableDirPage=yes
DefaultGroupName=Atrapa
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Instalar-Atrapa
SetupIconFile=..\atrapa.ico
UninstallDisplayIcon={app}\atrapa.ico
UninstallDisplayName=Atrapa
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Messages]
; Lo último que se lee antes de instalar: que Atrapa puede contar equipos y que se puede decir que no.
es.ReadyLabel2a=Haz clic en Instalar para continuar.%n%nLa primera vez que lo abras, Atrapa te preguntará si quieres contar este equipo de forma anónima. Si dices que no, no se cuenta. Se puede cambiar en Ajustes.
en.ReadyLabel2a=Click Install to continue.%n%nThe first time you open it, Atrapa will ask whether to count this computer anonymously. If you say no, it is not counted. You can change this in Settings.
es.ReadyLabel2b=Haz clic en Instalar para continuar.%n%nLa primera vez que lo abras, Atrapa te preguntará si quieres contar este equipo de forma anónima. Si dices que no, no se cuenta. Se puede cambiar en Ajustes.
en.ReadyLabel2b=Click Install to continue.%n%nThe first time you open it, Atrapa will ask whether to count this computer anonymously. If you say no, it is not counted. You can change this in Settings.

[CustomMessages]
es.Escritorio=Crear un acceso directo en el escritorio
en.Escritorio=Create a desktop shortcut
es.InstalandoMotor=Instalando el motor del navegador (Microsoft Edge WebView2)...
en.InstalandoMotor=Installing the browser engine (Microsoft Edge WebView2)...

[Tasks]
Name: "escritorio"; Description: "{cm:Escritorio}"

[InstallDelete]
; Lo de antes se borra entero antes de copiar lo nuevo: así no quedan piezas viejas ocupando sitio
; (el instalador de la 2.6 y anteriores dejaba un ffmpeg de 196 MB, Deno de 100 MB y Qt completo).
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\bin"
Type: filesandordirs; Name: "{app}\atrapa"
Type: filesandordirs; Name: "{app}\atrapa.anterior"
Type: filesandordirs; Name: "{app}\atrapa.nueva"
Type: filesandordirs; Name: "{app}\atrapa.fallida"
Type: filesandordirs; Name: "{app}\licencias"
Type: files; Name: "{app}\Desinstalar.exe"

[Files]
Source: "..\build\Atrapa\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
; El motor de Edge (WebView2) para el navegador integrado. Windows 10 y 11 ya lo traen; solo se instala si falta.
Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: FaltaWebView2

[Icons]
Name: "{autoprograms}\Atrapa"; Filename: "{app}\python\pythonw.exe"; Parameters: "-s ""{app}\Atrapa.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\atrapa.ico"; AppUserModelID: "Atrapa.Escritorio"
Name: "{autodesktop}\Atrapa"; Filename: "{app}\python\pythonw.exe"; Parameters: "-s ""{app}\Atrapa.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\atrapa.ico"; AppUserModelID: "Atrapa.Escritorio"; Tasks: escritorio

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "{cm:InstalandoMotor}"; Flags: waituntilterminated; Check: FaltaWebView2
Filename: "{app}\python\pythonw.exe"; Parameters: "-s ""{app}\Atrapa.pyw"""; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,Atrapa}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Incluye lo que Python va creando. Tus vídeos y ajustes no se tocan.
Type: filesandordirs; Name: "{app}"

[Code]
const
  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\';
  // Dónde apunta Windows la versión instalada del motor WebView2 (para todos los usuarios o solo para este).
  WebView2Key = 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function TieneVersion(Root: Integer; Key: String): Boolean;
var
  V: String;
begin
  Result := RegQueryStringValue(Root, Key, 'pv', V) and (V <> '') and (V <> '0.0.0.0');
end;

function FaltaWebView2: Boolean;
begin
  Result := not (TieneVersion(HKLM32, WebView2Key) or TieneVersion(HKLM64, WebView2Key) or TieneVersion(HKCU, WebView2Key));
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  // El instalador de la 2.6 y anteriores se registraba como "Atrapa"; este, como "Atrapa_is1".
  // Se quita la entrada vieja para que en Aplicaciones no salga Atrapa dos veces.
  if CurStep = ssPostInstall then
    RegDeleteKeyIncludingSubkeys(HKCU, UninstallKey + 'Atrapa');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  // "Abrir Atrapa al iniciar Windows" (Ajustes) apunta a esta carpeta: sin Atrapa no tiene sentido.
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Atrapa');
end;
