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
DefaultDirName={localappdata}\Programs\Unisul RPA\Aplicativo
DefaultGroupName=Unisul RPA
DisableProgramGroupPage=yes
DisableDirPage=auto
DirExistsWarning=no
UsePreviousAppDir=yes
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
var
  Trava: THandle;
  Anterior, Padrao: String;
  Movido: Boolean;

procedure InitializeWizard;
var
  Raiz, Login: String;
begin
  if ExpandConstant('{param:PADRONIZAR|0}') <> '1' then exit;
  Raiz := ExpandConstant('{localappdata}\Programs\Unisul RPA');
  Padrao := Raiz + '\Aplicativo';
  Anterior := RemoveBackslashUnlessRoot(WizardDirValue);
  if CompareText(Anterior, Padrao) = 0 then
  begin
    Anterior := '';
    exit;
  end;
  if (CompareText(ExtractFileDir(Anterior), Raiz) <> 0) or
     (Pos('0.24-pre.', ExtractFileName(Anterior)) <> 1) or DirExists(Padrao) or
     not FileExists(Anterior + '\unins000.exe') or DirExists(Anterior + '\.git') then
    RaiseException('Migração indisponível. Confira a pasta anterior e o destino.');
  if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Unisul Robot', Login) and
     (Pos(Lowercase(Anterior), Lowercase(Login)) > 0) then
    RaiseException('Desative a abertura no login do Robot antes da migração.');
  WizardForm.DirEdit.Text := Padrao;
end;

function AbrirTrava(Nome: String; Acesso, Compartilhar: Cardinal; Seguranca: LongWord;
  Disposicao, Flags: Cardinal; Modelo: THandle): THandle;
  external 'CreateFileW@kernel32.dll stdcall';
function FecharTrava(Arquivo: THandle): Boolean;
  external 'CloseHandle@kernel32.dll stdcall';

procedure Liberar;
begin
  if Trava <> 0 then
  begin
    FecharTrava(Trava);
    Trava := 0;
  end;
end;

procedure DeinitializeSetup;
begin
  Liberar;
  if Movido and not RenameFile(Padrao, Anterior) then
    Log('Não foi possível restaurar a pasta anterior. Confira ' + Padrao);
end;

procedure CurStepChanged(Etapa: TSetupStep);
begin
  if Etapa = ssPostInstall then
  begin
    Movido := False;
    Liberar;
  end;
end;

function Ordem(Versao: String; var Valor: Int64): Boolean;
var
  P, Previa, Serie: Integer;
begin
  Result := False;
  Previa := 10000;
  P := Pos('-pre.', Versao);
  if P > 0 then
  begin
    Previa := StrToIntDef(Copy(Versao, P+5, Length(Versao)), -1);
    if (Previa < 1) or (Previa > 9999) then exit;
    Versao := Copy(Versao, 1, P-1);
  end;
  Valor := 0;
  for Serie := 1 to 3 do
  begin
    P := Pos('.', Versao);
    if P = 0 then P := Length(Versao)+1;
    if (P < 2) or (P > 5) then exit;
    if StrToIntDef(Copy(Versao, 1, P-1), -1) < 0 then exit;
    Valor := Valor * 10000 + StrToInt(Copy(Versao, 1, P-1));
    if (P > Length(Versao)) and (Serie = 2) then Versao := '0'
    else Delete(Versao, 1, P);
  end;
  Valor := Valor * 10001 + Previa;
  Result := Versao = '';
end;

function VersaoCompativel(Raiz: String): Boolean;
var
  Dados: AnsiString;
  Texto, Marca: String;
  P: Integer;
  Atual, Nova: Int64;
begin
  Result := False;
  if not LoadStringFromFile(Raiz + '\unisul\sistema\versoes.py', Dados) then exit;
  Texto := String(Dados);
  Marca := 'ATUAL = identificar("Unisul-RPA-';
  P := Pos(Marca, Texto);
  if P = 0 then exit;
  Delete(Texto, 1, P + Length(Marca) - 1);
  P := Pos('.zip"', Texto);
  if P = 0 then exit;
  if not Ordem(Copy(Texto, 1, P-1), Atual) then exit;
  if not Ordem('{#Versao}', Nova) then exit;
  Result := Atual <= Nova;
end;

function ConferirDestino: String;
var
  Raiz, Pasta: String;
  Arquivo: TFindRec;
  Alca: THandle;
begin
  Liberar;
  Result := '';
  Raiz := ExpandConstant('{app}');
  if DirExists(Raiz + '\.git') then
  begin
    Result := 'Esta é uma pasta Git. Use uma instalação do Unisul RPA.';
    exit;
  end;
  if not FileExists(Raiz + '\unisul_rpa.py') and not FileExists(Raiz + '\unisul\motor\executar.py') and
     not FileExists(Raiz + '\unisul\__init__.py') and not FileExists(Raiz + '\iniciar.bat') then exit;
  if not FileExists(Raiz + '\unins000.exe') or
     not FileExists(Raiz + '\iniciar.bat') or not VersaoCompativel(Raiz) then
  begin
    Result := 'Instalação mais recente ou pasta sem instalador reconhecido. Verifique a versão e o destino.';
    exit;
  end;
  Pasta := Raiz + '\.atualizacoes';
  if not ForceDirectories(Pasta) then
  begin
    Result := 'Confira a permissão de gravação em ' + Pasta;
    exit;
  end;
  { CREATE_NEW e DELETE_ON_CLOSE. Nunca substitua uma trava já existente. }
  Alca := AbrirTrava(Pasta + '\troca.lock', $40000000, 0, 0, 1, $04000000, 0);
  if Alca = THandle(-1) then
  begin
    Result := 'Não foi possível reservar a instalação. Aguarde outras atualizações e confira a permissão em ' + Pasta;
    exit;
  end;
  Trava := Alca;
  if FindFirst(Pasta + '\studio-*.lock', Arquivo) then
  begin
    FindClose(Arquivo);
    Liberar;
    Result := 'Feche o Studio e escolha Sair no Robot, inclusive na bandeja. Se persistir, abra e feche o Studio e tente novamente.';
  end;
end;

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
var
  Sessao: TFindRec;
begin
  if (Anterior <> '') and not Movido then
  begin
    Result := 'Feche o Studio e o Robot e confira o destino da migração.';
    if (CompareText(ExpandConstant('{app}'), Padrao) <> 0) or
       DirExists(Padrao) or not VersaoCompativel(Anterior) or
       FileExists(Anterior + '\.atualizacoes\troca.lock') then exit;
    if FindFirst(Anterior + '\.atualizacoes\studio-*.lock', Sessao) then
    begin
      FindClose(Sessao);
      exit;
    end;
    if not RenameFile(Anterior, Padrao) then exit;
    Movido := True;
  end;
  Result := ConferirDestino;
  if Result <> '' then exit;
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
