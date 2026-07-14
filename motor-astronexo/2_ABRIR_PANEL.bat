@echo off
cd /d "%~dp0"
if not exist "panel.html" (
  echo Aun no hay panel. Ejecuta primero 1_ACTUALIZAR_LEADS.bat
  pause
  exit /b 1
)
start "" "panel.html"
exit /b 0
