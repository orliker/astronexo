@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\Users\orlai\AppData\Local\Programs\Python\Python312\python.exe"
title AstroNexo - Iniciar sesion WhatsApp
echo Abriendo WhatsApp Web para vincular la sesion de AstroNexo.
echo Escanea el QR y deja que termine el login.
echo.
"%PY%" enviar_whatsapp_directo.py --login
pause
