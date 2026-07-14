@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Comprobando que la IA responde...
echo.
python -c "import ia, secreto; d=secreto.cargar(); loc=ia.local_disponible(d); print('LM Studio local:', loc or 'apagado'); r=ia.generar('Responde en una palabra: funciona', temperature=0, d=d); print('Respuesta IA:', r or 'NINGUNA (conecta LM Studio o pon una clave en secreto.env)'); print(); print('RESULTADO:', 'IA LISTA' if r else 'IA NO disponible todavia')"
echo.
pause
