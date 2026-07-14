$WshShell = New-Object -comObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut("C:\Users\orlai\Desktop\AstroNexo_OneClick.lnk")
$Shortcut.TargetPath = "C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo\AstroNexo_Autopilot.bat"
$Shortcut.WorkingDirectory = "C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo"
$Shortcut.IconLocation = "C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo\AstroNexo_Autopilot.bat"
$Shortcut.Save()
