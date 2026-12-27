# Compilar somente em uma pasta limpa, com MSVC x64 e o Windows SDK.
$ErrorActionPreference = 'Stop'
$raiz = (Resolve-Path "$PSScriptRoot\..\..").Path
if ($env:UNISUL_VERSAO -notmatch '^(\d+)\.(\d+)(?:-pre\.(\d+))?$') { throw 'UNISUL_VERSAO' }
$versao = "$($Matches[1]),$($Matches[2]),0,$([int]$Matches[3])"
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'MSVC x64' }
$vc = Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'
cmd.exe /d /c "call `"$vc`" >nul && set" | ForEach-Object {
    if ($_ -match '^([^=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2]) }
}
$temp = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
Push-Location $temp.FullName
try {
    Set-Content -Encoding ascii versao.h "#define VERSAO $versao`n#define ROTULO `"$env:UNISUL_VERSAO`""
    foreach ($app in 'Studio','Robot') {
        $defs = @()
        if ($app -eq 'Robot') { $defs = @('/DROBOT') }
        & rc.exe /nologo @defs /i . /i "$raiz\recursos\icones" /fo app.res "$PSScriptRoot\app.rc"
        if ($LASTEXITCODE) { throw 'rc' }
        & cl.exe /nologo /utf-8 /MT /O2 /EHsc /std:c++17 /DUNICODE /D_UNICODE @defs "$PSScriptRoot\host.cpp" app.res "/Fe:$raiz\Unisul.$app.exe" /link /SUBSYSTEM:WINDOWS user32.lib shell32.lib
        if ($LASTEXITCODE) { throw 'cl' }
    }
} finally {
    Pop-Location
}
