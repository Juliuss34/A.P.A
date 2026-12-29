$ErrorActionPreference = "SilentlyContinue"
$apaUiDir   = "C:\A.P.A\apa_ui"
$statusUrl  = "http://127.0.0.1:8765/api/status"
$ollamaUrl  = "http://127.0.0.1:11434/api/tags"

# 1. Vérifier / démarrer Ollama
$ollamaUp = $false
try {
    $null = Invoke-RestMethod -Uri $ollamaUrl -TimeoutSec 2
    $ollamaUp = $true
} catch {}

if (-not $ollamaUp) {
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Minimized
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Milliseconds 600
        try {
            $null = Invoke-RestMethod -Uri $ollamaUrl -TimeoutSec 2
            $ollamaUp = $true
            break
        } catch {}
    }
}

# 2. Vérifier / démarrer le bridge A.P.A.
$bridgeUp = $false
try {
    $st = Invoke-RestMethod -Uri $statusUrl -TimeoutSec 2
    if ($st.ok) { $bridgeUp = $true }
} catch {}

if (-not $bridgeUp) {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$apaUiDir'; python .\apa_bridge.py" -WindowStyle Minimized
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            $st = Invoke-RestMethod -Uri $statusUrl -TimeoutSec 2
            if ($st.ok) { $bridgeUp = $true; break }
        } catch {}
    }
}

# 3. Ouvrir l'UI A.P.A.
$uiScript = Join-Path $apaUiDir "apa_ui.py"
if (Test-Path $uiScript) {
    Start-Process python -WorkingDirectory $apaUiDir -ArgumentList ".\apa_ui.py"
} else {
    Start-Process "http://127.0.0.1:8765"
}