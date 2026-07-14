@echo off
REM ============================================================
REM   Lanzador antiguo. Ahora redirige al ejecutable maestro
REM   nuevo y robusto: INICIAR_ASTRONEXO.bat
REM   (detecta el Python correcto e instala dependencias solo).
REM ============================================================
cd /d "%~dp0"
call "INICIAR_ASTRONEXO.bat"
