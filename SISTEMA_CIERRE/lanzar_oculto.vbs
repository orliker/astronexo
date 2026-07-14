' Lanza EJECUTAR_CICLO_PROGRAMADO.bat sin mostrar ventana de consola.
' El "0" = ventana oculta; el "False" = no espera (la tarea continua de inmediato).
Dim sh, here
Set sh = CreateObject("WScript.Shell")
here = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = here
sh.Run "cmd /c """ & here & "\EJECUTAR_CICLO_PROGRAMADO.bat""", 0, False
