; Instalador de Atrapa (Inno Setup 6). Lo compila GitHub Actions: .github/workflows/compilar.yml
; Espera la carpeta ..\build\Atrapa ya preparada (Python + librerías + ffmpeg + QuickJS + código).
#ifndef AppVersion
  #define AppVersion "2.7"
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

[CustomMessages]
es.Escritorio=Crear un acceso directo en el escritorio
en.Escritorio=Create a desktop shortcut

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

[Icons]
Name: "{autoprograms}\Atrapa"; Filename: "{app}\python\pythonw.exe"; Parameters: "-s ""{app}\Atrapa.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\atrapa.ico"; AppUserModelID: "Atrapa.Escritorio"
Name: "{autodesktop}\Atrapa"; Filename: "{app}\python\pythonw.exe"; Parameters: "-s ""{app}\Atrapa.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\atrapa.ico"; AppUserModelID: "Atrapa.Escritorio"; Tasks: escritorio

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-s ""{app}\Atrapa.pyw"""; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,Atrapa}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Incluye el navegador, que Atrapa descarga aparte, y lo que Python va creando. Tus vídeos y ajustes no se tocan.
Type: filesandordirs; Name: "{app}"

[Code]
const
  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\';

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
