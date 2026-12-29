@echo off
set APA_BASE_DIR=C:\A.P.A
set APA_MODEL=apa-ctx:latest
set APA_HUD_PORT=8765
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\A.P.A\apa_ui\start_apa_hud.ps1"
