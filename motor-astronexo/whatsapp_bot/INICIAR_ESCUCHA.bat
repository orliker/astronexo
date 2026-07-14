@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "PAUSA_ENVIOS" type nul > PAUSA_ENVIOS
echo Bot AstroNexo en MODO ESCUCHA: responde a quien te escriba y te avisa por Gmail.
echo No envia mensajes nuevos (seguro para tu numero). Deja esta ventana abierta.
echo.
node bot.js
pause
