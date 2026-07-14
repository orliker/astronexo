@echo off
chcp 65001 >nul
cd /d "%~dp0"
python auto_responder.py >> autopiloto.log 2>&1
exit /b 0
