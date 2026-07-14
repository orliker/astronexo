@echo off
setlocal
cd /d "%~dp0..\auramarketer\server"

echo Abriendo Instagram para iniciar sesion...
echo Inicia sesion, confirma cualquier aviso y espera a ver tu bandeja.
echo La ventana se cerrara sola despues de unos minutos, o puedes cerrarla manualmente.
npm.cmd run login
pause
