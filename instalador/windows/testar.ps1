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
    $link = $wsh.CreateShortcut((Join-Path $grupo "Unisul $nome.lnk"))
    if ($link.TargetPath -ne (Join-Path $destino 'iniciar.bat')) { throw "Shortcut $nome" }
    if (($nome -eq 'Robot') -ne ($link.Arguments -eq '--robot')) { throw 'Shortcut arguments' }
}
Push-Location $destino
try {
    cmd.exe /d /c 'iniciar.bat --preparar <nul'
    if ($LASTEXITCODE) { throw 'Environment setup' }
    $env:QT_QPA_PLATFORM = 'offscreen'
    $env:PYTHONUTF8 = '1'
    $python = '.venv\Scripts\python.exe'
    foreach ($script in 'testes.graficos.teste_arquivo','testes.graficos.teste_robot') {
        & $python -B -m $script
        if ($LASTEXITCODE) { throw $script }
    }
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
