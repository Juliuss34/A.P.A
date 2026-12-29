@echo off
cd /d C:\A.P.A
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\A.P.A\apa_ui\start_apa_hud.ps1"
if errorlevel 1 pause