@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   ASTRONEXO - Buscando nuevos clientes...
echo ============================================
echo.
python 1_buscar_leads.py
if errorlevel 1 goto :error
echo.
python 2_generar_mensajes_y_panel.py
if errorlevel 1 goto :error
echo.
echo Listo. Abriendo tu panel de control...
start "" "panel.html"
echo.
timeout /t 3 >nul
exit /b 0

:error
echo.
echo Hubo un problema. Asegurate de tener Python instalado.
echo Si el error menciona conexion, revisa tu internet y vuelve a intentar.
timeout /t 5 >nul
exit /b 1
