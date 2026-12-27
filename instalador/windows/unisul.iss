; Compilar com Inno Setup 6 a partir de uma extração limpa do ZIP da release.
#define Base GetEnv("UNISUL_FONTE")
#define Versao GetEnv("UNISUL_VERSAO")
#if Base == "" || Versao == ""
  #error Defina UNISUL_FONTE e UNISUL_VERSAO.
#endif

[Setup]
AppId=Unisul-RPA
SetupIconFile={#Base}\recursos\icones\instalador.ico
UninstallDisplayIcon={app}\Unisul.Studio.exe
AppName=Unisul RPA
AppVersion={#Versao}
AppPublisher=Unisul RPA
AppPublisherURL=https://github.com/luizslrn/Unisul-RPA
DefaultDirName={localappdata}\Programs\Unisul RPA\{#Versao}
DefaultGroupName=Unisul RPA
DisableProgramGroupPage=yes
DisableDirPage=no
UsePreviousAppDir=no
UsePreviousTasks=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputBaseFilename=Unisul-RPA-{#Versao}-Windows-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=Unisul RPA {#Versao}
CloseApplications=no
ChangesEnvironment=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "atalhos"; Description: "Criar atalhos do Studio e do Robot na área de trabalho"
Name: "python"; Description: "Instalar Python 3.12 pelo WinGet se necessário"; Check: PrecisaPython
Name: "ocr"; Description: "Instalar Tesseract OCR pelo WinGet (pode solicitar permissão de administrador)"; Check: PrecisaOCR

[Files]
Source: "{#Base}\*"; DestDir: "{app}"; Excludes: "\exemplos\*,\Laboratorio-NFe\*"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#Base}\exemplos\*"; DestDir: "{app}\exemplos"; Flags: recursesubdirs createallsubdirs onlyifdoesntexist uninsneveruninstall
Source: "{#Base}\Laboratorio-NFe\*"; DestDir: "{app}\Laboratorio-NFe"; Flags: recursesubdirs createallsubdirs onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{group}\Unisul Studio"; Filename: "{app}\Unisul.Studio.exe"; WorkingDir: "{app}"; AppUserModelID: "Unisul.RPA.Studio"
Name: "{group}\Unisul Robot"; Filename: "{app}\Unisul.Robot.exe"; WorkingDir: "{app}"; AppUserModelID: "Unisul.RPA.Robot"
Name: "{userdesktop}\Unisul Studio"; Filename: "{app}\Unisul.Studio.exe"; WorkingDir: "{app}"; AppUserModelID: "Unisul.RPA.Studio"; Tasks: atalhos
Name: "{userdesktop}\Unisul Robot"; Filename: "{app}\Unisul.Robot.exe"; WorkingDir: "{app}"; AppUserModelID: "Unisul.RPA.Robot"; Tasks: atalhos

[Run]
Filename: "{app}\Unisul.Studio.exe"; WorkingDir: "{app}"; Description: "Abrir o Studio e preparar os componentes pela internet"; Flags: postinstall nowait skipifsilent

[Code]
function PrecisaPython: Boolean;
begin
  Result := not (FileExists(ExpandConstant('{localappdata}\Programs\Python\Python312\python.exe')) or
           (FileSearch('py.exe', GetEnv('PATH')) <> ''));
end;

function PrecisaOCR: Boolean;
begin
  Result := not (FileExists(ExpandConstant('{pf64}\Tesseract-OCR\tesseract.exe')) or
          FileExists(ExpandConstant('{localappdata}\Tesseract-OCR\tesseract.exe')) or
          (FileSearch('tesseract.exe', GetEnv('PATH')) <> ''));
end;

function InstalarPacote(Pacote, Extra: String): Boolean;
var
  Codigo: Integer;
  Gestor: String;
begin
  Gestor := ExpandConstant('{localappdata}\Microsoft\WindowsApps\winget.exe');
  Result := Exec(Gestor, 'install --source winget --exact --id ' + Pacote + Extra,
                 '', SW_SHOW, ewWaitUntilTerminated, Codigo) and (Codigo = 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if FileExists(ExpandConstant('{app}\unisul_rpa.py')) or
     DirExists(ExpandConstant('{app}\unisul')) then
  begin
    Result := 'Já existe uma instalação nesta pasta. Escolha outra pasta ou use Procurar atualizações no Studio.';
    exit;
  end;
  if WizardIsTaskSelected('python') and PrecisaPython then
    if not InstalarPacote('Python.Python.3.12', ' --scope user') then
    begin
      Result := 'O WinGet não concluiu a instalação do Python. Instale Python 3.12 de 64 bits com o inicializador py e tente novamente.';
      exit;
    end;
  if WizardIsTaskSelected('ocr') and PrecisaOCR then
    if not InstalarPacote('tesseract-ocr.tesseract', '') then
      Result := 'O WinGet não concluiu a instalação do Tesseract. Instale o OCR separadamente ou desmarque essa opção para usar os demais recursos.';
end;
