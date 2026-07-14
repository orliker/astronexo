@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo   ASTRONEXO - Instalar automatizacion diaria (Windows)
echo ============================================================
echo.
echo Esto crea 2 tareas programadas:
echo   1) Cada manana a las 09:00 -> busca leads, escribe mensajes y envia emails
echo   2) Cada 15 minutos        -> lee respuestas, contesta con IA y filtra calientes
echo.
schtasks /Create /TN "AstroNexo_Manana" /TR "'%~dp0autopiloto_diario.bat'" /SC DAILY /ST 09:00 /F
schtasks /Create /TN "AstroNexo_Tarde" /TR "'%~dp0autopiloto_diario.bat'" /SC DAILY /ST 16:30 /F
schtasks /Create /TN "AstroNexo_Respuestas" /TR "'%~dp0responder.bat'" /SC MINUTE /MO 15 /F
echo.
echo Listo. Puedes cambiar la hora en el Programador de tareas de Windows.
echo Para el WhatsApp, abre la carpeta whatsapp_bot y ejecuta INICIAR_WHATSAPP.bat
echo (dejalo abierto). El email ya corre solo con las tareas de arriba.
echo.

