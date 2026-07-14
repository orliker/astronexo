@echo off
REM ============================================================
REM   ASTRONEXO - EJECUTABLE MAESTRO
REM   Doble clic y corre TODO el ciclo: buscar -> mensajes ->
REM   enviar emails -> enviar WhatsApp. Sin tocar nada mas.
REM ============================================================
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"
title AstroNexo - Motor de Ventas
color 0A

echo ============================================================
echo                  ASTRONEXO - MOTOR DE VENTAS
echo ============================================================
echo.

REM ---- 1) Detectar el Python CORRECTO --------------------------------
REM El "python" del PATH suele ser el stub roto de Microsoft Store
REM (da "Permission denied"). Buscamos el Python real por orden.
set "PY="

REM Candidato 1: instalacion del usuario (la que tiene las dependencias)
if exist "%LOCALAPPDATA%\Python\bin\python.exe" set "PY=%LOCALAPPDATA%\Python\bin\python.exe"

REM Candidato 2: pythoncore directo
if not defined PY if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "PY=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"

REM Candidato 3: el lanzador 'py' (evita el stub de la Store)
if not defined PY (
    py -3 --version >nul 2>&1 && set "PY=py -3"
)

REM Candidato 4: python del PATH, solo si NO es el stub de WindowsApps
if not defined PY (
    for /f "delims=" %%i in ('where python 2^>nul') do (
        echo %%i | find /i "WindowsApps" >nul || set "PY=%%i"
    )
)

if not defined PY (
    color 0C
    echo [ERROR] No encontre Python instalado.
    echo Instala Python desde https://www.python.org/downloads/
    echo y marca "Add Python to PATH" durante la instalacion.
    echo.
    pause
    exit /b 1
)

echo Usando Python: %PY%
echo.

REM ---- 2) Verificar dependencias (instala la 1a vez) -----------------
%PY% -c "import dotenv, scrapling, dns.resolver" >nul 2>&1
if errorlevel 1 (
    echo Primera vez: instalando dependencias necesarias...
    echo Esto puede tardar unos minutos. Solo ocurre una vez.
    echo.
    %PY% -m pip install -r requirements.txt
    echo.
)

REM ---- 3) Ejecutar el ciclo completo --------------------------------
echo ============================================================
echo  [1/4] Buscando clientes nuevos (scraper + embudo de calidad)
echo ============================================================
%PY% 1_buscar_leads.py
if errorlevel 1 echo [AVISO] El paso 1 termino con avisos. Continuo.
echo.

echo ============================================================
echo  [2/4] Escribiendo mensajes personalizados (uno por negocio)
echo ============================================================
%PY% 2_generar_mensajes_y_panel.py
if errorlevel 1 echo [AVISO] El paso 2 termino con avisos. Continuo.
echo.

echo ============================================================
echo  [3/4] Enviando correos (con limites de seguridad)
echo ============================================================
%PY% enviar_emails.py
if errorlevel 1 echo [AVISO] El paso 3 termino con avisos. Continuo.
echo.

echo ============================================================
echo  [4/4] Enviando WhatsApp (humanizado, tope diario)
echo ============================================================
%PY% 3_enviar_automatico.py
if errorlevel 1 echo [AVISO] El paso 4 termino con avisos. Continuo.
echo.

REM ---- 4) Abrir el panel y la bandeja para ti -----------------------
if exist "panel.html" start "" "panel.html"
if exist "bandeja.html" start "" "bandeja.html"

echo ============================================================
echo  CICLO COMPLETADO.
echo  - panel.html: tus leads de hoy y los mensajes.
echo  - bandeja.html: clientes que respondieron interesados.
echo  - REPORTE_TRABAJADOR.md: acciones manuales (si las hay).
echo ============================================================
echo.
echo Puedes cerrar esta ventana.
timeout /t 3 >nul
endlocal
