@echo off
REM ============================================================
REM   ¿Ya desbloqueo Groq la IA? Ejecuta esto para saberlo.
REM   Hace 3 llamadas de prueba. Si responde "FUNCIONA" varias
REM   veces, ya puedes generar mensajes con IA.
REM ============================================================
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"
title AstroNexo - Probar IA

set "PY="
if exist "%LOCALAPPDATA%\Python\bin\python.exe" set "PY=%LOCALAPPDATA%\Python\bin\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "PY=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if not defined PY ( py -3 --version >nul 2>&1 && set "PY=py -3" )
if not defined PY ( echo No encontre Python & pause & exit /b 1 )

echo Probando la IA de Groq (3 intentos)...
echo.
!PY! probar_ia.py
echo.
pause
endlocal
