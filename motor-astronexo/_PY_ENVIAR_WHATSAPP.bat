@echo off
REM Helper interno: detecta el Python real y corre el orquestador de WhatsApp.
REM Devuelve el exit code del orquestador (0 = envio ok / nada que enviar, 1 = no conecto).
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "PY="
if exist "%LOCALAPPDATA%\Python\bin\python.exe" set "PY=%LOCALAPPDATA%\Python\bin\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "PY=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if not defined PY ( py -3 --version >nul 2>&1 && set "PY=py -3" )
if not defined PY (
    for /f "delims=" %%i in ('where python 2^>nul') do (
        echo %%i | find /i "WindowsApps" >nul || set "PY=%%i"
    )
)
if not defined PY ( echo [ERROR] No encontre Python. & exit /b 2 )

!PY! 3_enviar_automatico.py --ignore-horario
exit /b !errorlevel!
