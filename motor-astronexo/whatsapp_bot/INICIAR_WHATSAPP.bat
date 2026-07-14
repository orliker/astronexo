@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "PAUSA_ENVIOS" del /q "PAUSA_ENVIOS"
if not exist node_modules (
  echo Instalando dependencias del bot de WhatsApp (solo la primera vez)...
  call npm install
)
echo.
echo Iniciando bot de WhatsApp. Escanea el QR la primera vez.
echo Deja esta ventana ABIERTA para que envie y responda durante el dia.
echo.
node bot.js
pause
