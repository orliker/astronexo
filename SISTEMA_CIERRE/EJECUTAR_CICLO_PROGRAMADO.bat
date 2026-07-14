@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\Users\orlai\AppData\Local\Programs\Python\Python312\python.exe"
set "ASTRONEXO_USE_GEMINI_COPY=1"
REM Tanda canario tras limpiar rebotes. Si hay 2 rebotes nuevos se pausa sola.
set "ASTRONEXO_EMAILS_DIA=10"
set "ASTRONEXO_EMAIL_LOCAL_DIA=35"
set "ASTRONEXO_EMAIL_INTL_DIA=25"
REM WhatsApp: tope diario por rampa automatica (wa_rampa.py: 8 -> 15 -> 20). ASTRONEXO_WA_DIA lo anula.
set "ASTRONEXO_IG=1"
set "ASTRONEXO_IG_TOPE=50"
set "ASTRONEXO_IG_POR_CICLO=10"
set "ASTRONEXO_IG_LOCAL_RATIO=0.6"
"%PY%" email_bounce_sync.py >> tarea_programada.log 2>&1
"%PY%" orquestador.py --una-vez >> tarea_programada.log 2>&1
