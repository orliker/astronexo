@echo off
setlocal
cd /d "%~dp0"

set "ASTRONEXO_IG_TOPE=50"
set "ASTRONEXO_IG_LOCAL_RATIO=0.6"

echo Preparando cola de Instagram...
"..\.venv\Scripts\python.exe" prepare_instagram_40.py --cap 50 --build
if errorlevel 1 (
  echo No se pudo preparar la cola.
  pause
  exit /b 1
)

cd /d "%~dp0..\auramarketer\server"
echo Enviando solo 5 DMs para rampa segura...
node send_dms.js 5
pause
