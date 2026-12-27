# Run in a disposable Windows CI account. No installation of external tools via WinGet.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne "true" -or $env:RUNNER_ENVIRONMENT -ne "github-hosted") { throw "Use GitHub-hosted CI." }
$setup = (Resolve-Path $args[0]).Path
$destino = Join-Path $env:RUNNER_TEMP 'Teste Unisul RPA'
$grupo = Join-Path ([Environment]::GetFolderPath('Programs')) 'Unisul RPA'
function Invoke-TestSetup($installer, $arguments) {
    $proc = Start-Process -Wait -PassThru -FilePath $installer -ArgumentList $arguments
    if ($proc.ExitCode -ne 0) { throw "Setup exit $($proc.ExitCode)" }
}
if ((Test-Path $destino) -or (Test-Path $grupo)) { throw 'Use a clean test profile.' }
Invoke-TestSetup $setup "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=`"atalhos`" /DIR=`"$destino`""
$wsh = New-Object -ComObject WScript.Shell
foreach ($nome in 'Studio','Robot') {
    $exe = Join-Path $destino "Unisul.$nome.exe"
    foreach ($pasta in $grupo,([Environment]::GetFolderPath('DesktopDirectory'))) {
        $link = $wsh.CreateShortcut((Join-Path $pasta "Unisul $nome.lnk"))
        if ($link.TargetPath -ne $exe -or $link.Arguments) { throw "Shortcut $nome" }
    }
    if ((Get-Item $exe).VersionInfo.FileDescription -ne "Unisul $nome") { throw "Product $nome" }
    $pe = [IO.File]::ReadAllBytes($exe)
    $offset = [BitConverter]::ToInt32($pe,60)
    if ([BitConverter]::ToUInt16($pe,$offset+92) -ne 2) { throw "Console $nome" }
    Add-Type -AssemblyName System.Drawing
    $ico = [System.Drawing.Icon]::ExtractAssociatedIcon($exe)
    if (!$ico) { throw "Icon $nome" }
    $ico.Dispose()
}
Push-Location $destino
try {
    # Exercise the same interpreter as the reported installation.
    python -c "import sys; assert sys.version_info[:3] == (3,15,2); print(sys.version)"
    if ($LASTEXITCODE) { throw 'Use Python 3.15.2 for this test' }
    python -m venv .venv
    if ($LASTEXITCODE) { throw 'venv' }
    cmd.exe /d /c 'iniciar.bat --preparar <nul'
    if ($LASTEXITCODE) { throw 'Environment setup' }
    foreach ($nome in 'Studio','Robot') {
        $exe = Join-Path $destino "Unisul.$nome.exe"
        $proc = Start-Process -FilePath $exe -ArgumentList '--verificar' -PassThru -WorkingDirectory $env:RUNNER_TEMP
        if (!$proc.WaitForExit(60000)) { throw "Timeout $nome" }
        $log = Join-Path $env:LOCALAPPDATA "Unisul RPA\Logs\$nome-inicio.log"
        Get-Content $log -Tail 18
        if ($proc.ExitCode -ne 0 -or !(Select-String -Path $log -Pattern '^OK ')) { throw "Window $nome ($($proc.ExitCode))" }
    }
    $env:QT_QPA_PLATFORM = 'offscreen'
    $env:PYTHONUTF8 = '1'
    $python = '.venv\Scripts\python.exe'
    # Restrict only the disposable test directory. Preserve the original ACL.
    $pasta = Join-Path $destino '.atualizacoes'
    $antes = Get-Acl -LiteralPath $pasta
    $negada = Get-Acl -LiteralPath $pasta
    $sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
    $regra = [System.Security.AccessControl.FileSystemAccessRule]::new(
        $sid, [System.Security.AccessControl.FileSystemRights]::CreateFiles,
        [System.Security.AccessControl.AccessControlType]::Deny)
    $negada.AddAccessRule($regra)
    try {
        Set-Acl -LiteralPath $pasta -AclObject $negada
        & $python -E -B -c @'
from atualizar import RAIZ, sessao, AcessoAtualizacao
try:
    sessao(RAIZ)
except AcessoAtualizacao as erro:
    print('OK - acesso negado', erro)
else:
    raise AssertionError('Permissao negada nao detectada')
'@
        if ($LASTEXITCODE) { throw 'Denied write access' }
    } finally {
        Set-Acl -LiteralPath $pasta -AclObject $antes
    }
    & $python -E -B -c "from atualizar import RAIZ, sessao; sessao(RAIZ).unlock()"
    if ($LASTEXITCODE) { throw 'Access after restore' }
    & $python -B -m unittest testes.unitarios.test_travas
    if ($LASTEXITCODE) { throw 'Update locks' }
    $env:UNISUL_TESTE_ISOLADO = '1'
    foreach ($script in 'testes.graficos.teste_arquivo','testes.graficos.teste_robot','testes.graficos.teste_reabrir_robot') {
        & $python -B -m $script
        if ($LASTEXITCODE) { throw $script }
    }
    & $python -B -m unittest testes.unitarios.test_acesso_robot
    if ($LASTEXITCODE) { throw 'Robot data permissions test' }
    & $python -B -m unisul.robot executar exemplos/robot024/conferencia.json --confirmar --sem-log
    if ($LASTEXITCODE) { throw 'Execution' }
    Set-Content 'meu fluxo.json' 'preservar'
    Set-Content 'exemplos/robot024/pedidos.csv' 'preservar'
} finally {
    Pop-Location
}
Invoke-TestSetup (Join-Path $destino 'unins000.exe') '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
if ((Test-Path "$grupo\Unisul Studio.lnk") -or (Test-Path "$destino\iniciar.bat")) { throw 'Uninstall' }
foreach ($file in 'meu fluxo.json','exemplos/robot024/pedidos.csv') {
    if ((Get-Content (Join-Path $destino $file)) -ne 'preservar') { throw 'User data' }
}
Write-Host 'OK - setup, shortcuts, Studio, Robot, uninstall and data preservation'
