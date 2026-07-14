@echo off
setlocal
cd /d "%~dp0"

set "ASTRONEXO_USE_GEMINI_COPY=1"
set "ASTRONEXO_IG_TOPE=50"
set "ASTRONEXO_IG_LOCAL_RATIO=0.6"

echo Preparando cola manual de Instagram, sin enviar...
"..\.venv\Scripts\python.exe" prepare_instagram_40.py --cap 50 --build
if errorlevel 1 (
  echo.
  echo No se pudo preparar la cola de Instagram.
  pause
  exit /b 1
)

if not exist "..\auramarketer\server\send_dms.js" (
  echo.
  echo Cola preparada, pero falta el enviador real de Instagram:
  echo ..\auramarketer\server\send_dms.js
  echo Por seguridad NO se envio nada. Recupera AuraMarketer antes de activar Instagram.
  pause
  exit /b 0
)

echo.
echo Cola preparada. Para probar sin enviar:
echo   cd ..\auramarketer\server
echo   node send_dms.js --dry 5
echo.
echo Para enviar real en rampa segura usa ENVIAR_INSTAGRAM_RAMPA_5.bat.
echo Recomendacion de rampa: 5 el primer dia, 10 despues, 15-20 si no hay avisos.
pause
