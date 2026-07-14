@echo off
REM ============================================================
REM   AUTOPILOTO DIARIO (para el Programador de tareas Windows).
REM   Corre el ciclo completo en silencio y lo registra en
REM   autopiloto.log. Programalo a las 10:00 y a las 16:30.
REM ============================================================
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"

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
    echo [%date% %time%] ERROR: no encontre Python. >> autopiloto.log
    exit /b 1
)

echo ================================================== >> autopiloto.log
echo [%date% %time%] AUTOPILOTO DIARIO (Python: !PY!) >> autopiloto.log
!PY! 1_buscar_leads.py >> autopiloto.log 2>&1
!PY! 2_generar_mensajes_y_panel.py >> autopiloto.log 2>&1
!PY! enviar_emails.py >> autopiloto.log 2>&1
!PY! 3_enviar_automatico.py >> autopiloto.log 2>&1
!PY! auto_responder.py >> autopiloto.log 2>&1
echo [%date% %time%] Hecho. >> autopiloto.log
endlocal
exit /b 0
