@echo off
REM ============================================================
REM   ASTRONEXO - MODO PRUEBA (NO ENVIA NADA)
REM   Hace el ciclo completo pero los emails van en modo --dry:
REM   solo te MUESTRA lo que enviaria, sin mandar ni un correo
REM   ni un WhatsApp. Para confirmar que todo funciona antes de
REM   lanzar de verdad con INICIAR_ASTRONEXO.bat
REM ============================================================
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"
title AstroNexo - MODO PRUEBA (no envia)
color 0E

echo ============================================================
echo            ASTRONEXO - MODO PRUEBA (NO ENVIA NADA)
echo ============================================================
echo.

REM --- Detectar el Python correcto (saltar el stub de Microsoft Store) ---
set "PY="
if exist "%LOCALAPPDATA%\Python\bin\python.exe" set "PY=%LOCALAPPDATA%\Python\bin\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "PY=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if not defined PY ( py -3 --version >nul 2>&1 && set "PY=py -3" )
if not defined PY (
    for /f "delims=" %%i in ('where python 2^>nul') do (
        echo %%i | find /i "WindowsApps" >nul || set "PY=%%i"
    )
)
if not defined PY (
    color 0C
    echo [ERROR] No encontre Python. Instala desde python.org y reintenta.
    pause & exit /b 1
)
echo Usando Python: !PY!
echo.

echo [1/3] Buscando clientes (igual que en real)...
!PY! 1_buscar_leads.py
echo.
echo [2/3] Escribiendo mensajes (igual que en real)...
!PY! 2_generar_mensajes_y_panel.py
echo.
echo [3/3] PRUEBA de envio de emails (--dry: NO envia, solo muestra)...
!PY! enviar_emails.py --dry
echo.

if exist "panel.html" start "" "panel.html"

echo ============================================================
echo  PRUEBA COMPLETADA. No se envio NINGUN correo ni WhatsApp.
echo  Revisa arriba los mensajes que se enviarian y panel.html.
echo  Si todo se ve bien, usa INICIAR_ASTRONEXO.bat para enviar de verdad.
echo ============================================================
echo.
pause
endlocal
