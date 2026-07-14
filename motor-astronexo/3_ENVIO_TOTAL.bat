@echo off
title AstroNexo - Envio Automatico Multi-Canal
color 0B
echo ========================================================
echo         MOTOR ASTRO NEXO - ENVIO TOTAL 
echo ========================================================
echo.
echo Iniciando automatizacion en WhatsApp, Instagram y LinkedIn...
echo Por favor, no uses el teclado ni el raton si se abre WhatsApp Web.
echo.

python 3_enviar_automatico.py
timeout /t 3 >nul
