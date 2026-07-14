@echo off
REM ===== ASTRONEXO - AGENCIA 24/7 AUTORREPARABLE =====
REM Arranca el orquestador y lo RELANZA solo si se cae (crash, corte, etc.)
REM Doble clic para arrancar. Cierra esta ventana para parar.
chcp 65001 >nul
cd /d "%~dp0"
title AstroNexo - Agencia 24/7

REM Python local del proyecto restaurado en este computador.
set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\Users\orlai\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"
set "ASTRONEXO_USE_GEMINI_COPY=1"
set "ASTRONEXO_EMAILS_DIA=60"
set "ASTRONEXO_EMAIL_LOCAL_DIA=35"
set "ASTRONEXO_EMAIL_INTL_DIA=25"
REM WhatsApp: el tope diario lo decide la rampa automatica (wa_rampa.py: 8 -> 15 -> 20).
REM Para forzar un tope manual (p.ej. frenar si WA avisa): set "ASTRONEXO_WA_DIA=5"
set "ASTRONEXO_IG=1"
set "ASTRONEXO_IG_TOPE=50"
set "ASTRONEXO_IG_POR_CICLO=10"
set "ASTRONEXO_IG_LOCAL_RATIO=0.6"

echo ============================================
echo   ASTRONEXO - Agencia 24/7 en marcha
echo   (esta ventana se reinicia sola si falla)
echo ============================================

:loop
echo.
echo [%date% %time%] Arrancando orquestador...
"%PY%" orquestador.py
echo.
echo [%date% %time%] El orquestador se detuvo. Reiniciando en 30s...
timeout /t 30 /nobreak >nul
goto loop
