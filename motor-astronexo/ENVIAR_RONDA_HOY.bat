@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ================================================
echo   ASTRONEXO - Enviar la ronda de hoy
echo ================================================
echo.
echo Paso 1/3: buscando leads frescos del dia...
python 1_buscar_leads.py
echo.
echo Paso 2/3: escribiendo mensajes personalizados (IA)...
python 2_generar_mensajes_y_panel.py
echo.
echo Paso 3/3: enviando los emails...
python enviar_emails.py
echo.
echo ================================================
echo   EMAILS ENVIADOS. Para enviar WhatsApp:
echo   abre la carpeta whatsapp_bot y ejecuta INICIAR_WHATSAPP.bat
echo ================================================
start "" "panel.html"
timeout /t 3 >nul
