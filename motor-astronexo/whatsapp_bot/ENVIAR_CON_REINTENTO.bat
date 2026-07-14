@echo off
REM ============================================================
REM   ENVIAR WHATSAPP CON REINTENTO AUTOMATICO
REM   El arranque de WhatsApp Web es intermitente; este script
REM   relanza el envio hasta 6 veces hasta que una conexion agarre
REM   y mande los mensajes. Tu solo lo dejas corriendo.
REM
REM   Si es la PRIMERA vez (sesion nueva), ejecuta antes
REM   VINCULAR_WHATSAPP.bat para escanear el QR.
REM ============================================================
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"
title AstroNexo - Enviar WhatsApp (reintento)
color 0A

REM El orquestador Python prepara el payload y llama a send_batch.js.
REM Lo invocamos a traves del orquestador para respetar cupos/registro.
set "PYDIR=%~dp0.."

set INTENTOS=6
for /L %%i in (1,1,%INTENTOS%) do (
    echo.
    echo ============================================================
    echo  Intento %%i de %INTENTOS% ...
    echo ============================================================

    REM Matar restos de chromium de automatizacion entre intentos (no tu navegador).
    powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -in @('chrome.exe','brave.exe','headless_shell.exe','chrome-headless-shell.exe') -and $_.CommandLine -match 'wwebjs|--headless|session-|enable-automation' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1

    REM Llamar al orquestador (detecta Python real, respeta cupo y registro).
    call "%PYDIR%\_PY_ENVIAR_WHATSAPP.bat"
    if !errorlevel! equ 0 (
        echo.
        echo  ENVIO COMPLETADO en el intento %%i.
        goto :fin
    )
    echo  Intento %%i no conecto. Reintentando en 5s...
    timeout /t 5 >nul
)

echo.
echo  No se logro conectar tras %INTENTOS% intentos.
echo  WhatsApp Web puede estar inestable ahora. Reintenta en unos minutos
echo  o usa el panel manual. Los correos no se ven afectados.

:fin
echo.
pause
endlocal
