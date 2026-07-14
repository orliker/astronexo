@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\Users\orlai\AppData\Local\Programs\Python\Python312\python.exe"
title AstroNexo - Prueba sin enviar
echo Probando correos, WhatsApp y salud de tanda sin enviar nada.
echo.
"%PY%" health_check.py
echo.
"%PY%" enviar_email_directo.py --dry 3
echo.
"%PY%" enviar_whatsapp_directo.py --dry 3
pause
