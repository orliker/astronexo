@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   ASTRONEXO - Crear demo para un cliente
echo ============================================
echo.
echo Escribe parte del nombre del negocio (tal como aparece en el panel).
set /p NEG="Negocio: "
echo.
python 3_generar_demo.py "%NEG%"
echo.
if exist "demos" start "" "demos"
pause
exit /b 0
