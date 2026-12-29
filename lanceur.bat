@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

set "APA_DIR=C:\A.P.A"
set "NOTES_DIR=%APA_DIR%\users\default\notes"
set "BACKLOG_FILE=%APA_DIR%\shared\capabilities-backlog.md"
set "MODEL_NAME=apa-ctx:16k"

title A.P.A - Lanceur

echo ==================================================
echo        A.P.A - Chargement du systeme et memoires
echo ==================================================
echo.

:: Resume rapide des memoires (sans ouvrir tout le contenu)
set /a NOTE_COUNT=0
if exist "%NOTES_DIR%\*.md" (
    for %%F in ("%NOTES_DIR%\*.md") do set /a NOTE_COUNT+=1
)

set "BACKLOG_STATUS=Absent"
if exist "%BACKLOG_FILE%" set "BACKLOG_STATUS=OK"

echo [Memoires] Fiches actives : %NOTE_COUNT% ^| Backlog partage : %BACKLOG_STATUS%
echo [Modele  ] Cible : %MODEL_NAME%
echo.

:: Barre de chargement simple pendant la verification Ollama
set "BAR="
set /a STEP=0

:WAIT_LOOP
set /a STEP+=1
if %STEP% gtr 20 set /a STEP=20

set "BAR="
for /L %%i in (1,1,%STEP%) do set "BAR=!BAR!#"
for /L %%i in (%STEP%,1,19) do set "BAR=!BAR!."

<nul set /p "=Modele en cours de chargement... [!BAR!]   "

curl -s --max-time 2 http://127.0.0.1:11434/api/tags | findstr /i "apa-ctx" >nul 2>&1
if %errorlevel% EQU 0 goto MODEL_READY

timeout /t 1 /nobreak >nul
echo.
if %STEP% GEQ 20 goto MODEL_TIMEOUT
goto WAIT_LOOP

:MODEL_READY
echo.
echo [OK] Modele charge (%MODEL_NAME%).
echo.
goto LAUNCH_APA

:MODEL_TIMEOUT
echo.
echo [!] Ollama n'a pas repondu a temps (ou le modele n'est pas encore visible).
echo     Tentative de lancement direct de A.P.A...
echo.

:LAUNCH_APA
cd /d "%APA_DIR%"
python -m py_compile apa_agent.py
if %errorlevel% NEQ 0 (
    echo [ERREUR] py_compile a echoue sur apa_agent.py.
    pause
    exit /b 1
)

python apa_agent.py
pause
