@echo off
setlocal EnableExtensions
chcp 65001 >nul

set "APP_DIR=C:\A.P.A\apa_ui"
set "BRIDGE=%APP_DIR%\apa_bridge.py"
set "DESKTOP=%APP_DIR%\apa_desktop.py"
set "URL=http://127.0.0.1:8765"

if not exist "%APP_DIR%" (
  echo [ERREUR] Dossier introuvable: %APP_DIR%
  pause
  exit /b 1
)

set "APA_NUM_CTX=16384"
set "APA_MAX_TOKENS=2048"
set "APA_MAX_TOOL_PASSES=3"

REM Detecter Python
set "PY_CMD="
where py >nul 2>&1 && py -3 -c "import sys" >nul 2>&1 && set "PY_CMD=py -3"
if not defined PY_CMD (
  where python >nul 2>&1 && python -c "import sys" >nul 2>&1 && set "PY_CMD=python"
)
if not defined PY_CMD (
  for %%P in (
    "%LocalAppData%\Programs\Python\Python312\python.exe"
    "%LocalAppData%\Programs\Python\Python311\python.exe"
    "%ProgramFiles%\Python312\python.exe"
  ) do (
    if exist "%%~P" (
      set "PY_CMD="%%~P""
      goto :py_ok
    )
  )
)
:py_ok
if not defined PY_CMD (
  echo [ERREUR] Python introuvable dans le PATH.
  pause
  exit /b 1
)

REM Demarrer Ollama si le port 11434 est ferme
powershell -NoProfile -Command "$ok = Test-NetConnection -ComputerName 127.0.0.1 -Port 11434 -InformationLevel Quiet; if (-not $ok) { Start-Process ollama -ArgumentList 'serve' -WindowStyle Minimized }" >nul 2>&1

REM Verifier pywebview; sinon repli navigateur
%PY_CMD% -c "import webview" >nul 2>&1
if errorlevel 1 (
  echo [INFO] pywebview non detecte, tentative d'installation...
  %PY_CMD% -m pip install --quiet pywebview >nul 2>&1
)

%PY_CMD% -c "import webview" >nul 2>&1
if errorlevel 1 (
  echo [INFO] Repli sur le navigateur: %URL%
  if exist "%BRIDGE%" start "A.P.A Bridge" /min %PY_CMD% "%BRIDGE%"
  timeout /t 2 /nobreak >nul
  start "" "%URL%"
  exit /b 0
)

if exist "%DESKTOP%" (
  %PY_CMD% "%DESKTOP%"
) else (
  if exist "%BRIDGE%" start "A.P.A Bridge" /min %PY_CMD% "%BRIDGE%"
  timeout /t 2 /nobreak >nul
  start "" "%URL%"
)
endlocal