@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto usarpython
py -3 -m venv .venv
if errorlevel 1 goto erro
goto deps
:usarpython
python -m venv .venv
if errorlevel 1 goto erro
:deps
fc /b requirements.txt .venv\instalado.txt >nul 2>nul
if not errorlevel 1 goto abrir
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto erro
copy /y requirements.txt .venv\instalado.txt >nul
:abrir
.venv\Scripts\python.exe trilha.py
if errorlevel 1 goto erro
exit /b 0
:erro
echo Confira o Python, o Tesseract e as instrucoes do README.md.
pause
exit /b 1
