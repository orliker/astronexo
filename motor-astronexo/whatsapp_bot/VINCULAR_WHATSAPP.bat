@echo off
REM ============================================================
REM   VINCULAR WHATSAPP (escanear QR una vez)
REM   Arranca el bot, abre un QR. Escanealo con tu telefono:
REM   WhatsApp > Ajustes > Dispositivos vinculados > Vincular.
REM   Cuando diga "CONECTADO", ya puedes cerrar y usar el motor.
REM ============================================================
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title AstroNexo - Vincular WhatsApp
color 0B

echo ============================================================
echo   VINCULAR WHATSAPP - escanea el QR que aparecera
echo ============================================================
echo.
echo 1) Espera unos segundos a que salga el codigo QR (texto e imagen).
echo 2) En tu movil: WhatsApp ^> Ajustes ^> Dispositivos vinculados ^> Vincular un dispositivo.
echo 3) Escanea el QR. Cuando veas "CONECTADO", cierra esta ventana.
echo.

REM Lanza el bot con un lote VACIO: solo sirve para vincular, no envia nada.
echo []> _vincular_vacio.json
node send_batch.js --payload _vincular_vacio.json --pause-min 0 --pause-max 0 --ver-qr
del _vincular_vacio.json >nul 2>&1

echo.
echo ============================================================
echo  Si viste "WhatsApp conectado" / "ready", quedo vinculado.
echo  Ya puedes usar INICIAR_ASTRONEXO.bat para enviar.
echo ============================================================
pause
endlocal
