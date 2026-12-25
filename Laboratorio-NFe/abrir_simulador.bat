@echo off
setlocal
cd /d "%~dp0" || exit /b 1
for %%V in (..\.venv ..\.venv-unisul) do (
  if exist "%%V\Scripts\python.exe" (
    "%%V\Scripts\python.exe" -I -c "import PySide6, openpyxl, defusedxml" >nul 2>&1
    if not errorlevel 1 (
      "%%V\Scripts\python.exe" -I simulador.py
      if errorlevel 1 pause
      exit /b
    )
  )
)
echo Extraia Laboratorio-NFe dentro da pasta do Unisul 0.15 e rode iniciar.bat primeiro.
pause
exit /b 1
