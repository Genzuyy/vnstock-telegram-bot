# Dang ky Windows Task Scheduler gui bao cao HOSE luc 16:00 thu 2 - thu 6 hang tuan
$TaskName = "VNStockTelegramDaily16h"
$PythonExe = "C:\Users\ACER\AppData\Local\Python\pythoncore-3.15-64\python.exe"
$WorkDir = "C:\Users\ACER\.gemini\antigravity\scratch\vnstock-telegram-bot"
$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument "bot.py --send-now" -WorkingDirectory $WorkDir
$Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 16:00
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force
Write-Host "Da cai dat lich tu dong gui bao cao luc 16:00 (Thu 2 - Thu 6): $TaskName"
