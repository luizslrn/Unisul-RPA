@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "VENV=.venv"
set "CHECK=import sys,sysconfig; sys.exit(0 if sys.implementation.name=='cpython' and (3,10) <= sys.version_info[:2] <= (3,15) and sys.maxsize > 2**32 and not sysconfig.get_config_var('Py_GIL_DISABLED') else 1)"

if not exist ".venv\Scripts\python.exe" goto escolher
".venv\Scripts\python.exe" -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto deps
echo O ambiente anterior sera preservado.
set "VENV=.venv-unisul"
if not exist ".venv-unisul\Scripts\python.exe" goto escolher
".venv-unisul\Scripts\python.exe" -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto deps
echo Extraia o pacote em uma pasta nova para criar um ambiente compativel.
goto erro

:escolher
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" (
  "%LocalAppData%\Programs\Python\Python312\python.exe" -c "%CHECK%" >nul 2>nul
  if not errorlevel 1 (
    "%LocalAppData%\Programs\Python\Python312\python.exe" -m venv "%VENV%"
    if errorlevel 1 goto erro
    goto deps
  )
)
where py >nul 2>nul
if errorlevel 1 goto usarpython
py -3 -c "%CHECK%" >nul 2>&1
if errorlevel 1 goto outras
py -3 -m venv "%VENV%"
if errorlevel 1 goto erro
goto deps

:outras
for %%V in (3.12 3.13 3.15 3.14 3.11 3.10) do (
    py -%%V -c "%CHECK%" >nul 2>&1
    if not errorlevel 1 (
        py -%%V -m venv "%VENV%"
        if errorlevel 1 goto erro
        goto deps
    )
)
:usarpython
python -c "%CHECK%" >nul 2>&1
if errorlevel 1 goto versao
python -m venv "%VENV%"
if errorlevel 1 goto erro

:deps
set "PY=%VENV%\Scripts\python.exe"
"%PY%" -V
fc /b requirements.txt "%VENV%\instalado.txt" >nul 2>nul
if not errorlevel 1 goto abrir
echo O pip ignora normalmente os pacotes destinados a outro sistema ou versao.
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto erro
copy /y requirements.txt "%VENV%\instalado.txt" >nul

:abrir
if /i "%~1"=="--preparar" (
  if /i "%~2"=="--nativo" (
    "%PY%" -I -B "instalador\windows\runtime.py"
    if errorlevel 1 goto erro
  )
  exit /b 0
)
if /i "%~1"=="--robot" (
  "%PY%" -E -B -m unisul.robot
) else (
  "%PY%" unisul_rpa.py
)
if errorlevel 1 goto erro
exit /b 0
:versao
echo Instale o Python padrao de 64 bits, versao 3.10 a 3.15.
echo Exemplo: winget install --id Python.Python.3.12 --exact
:erro
echo Confira a mensagem acima e o guia README.md.
if /i "%~1"=="--preparar" exit /b 1
pause
exit /b 1
