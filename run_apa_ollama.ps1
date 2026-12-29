Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
Set-Location "C:\A.P.A"
$env:OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
$env:APA_MODEL  = "apa-ctx:latest"
ollama list
python -m py_compile .\apa_agent.py
$promptPath = Join-Path "C:\A.P.A" "tour_controle_prompt.txt"
if (Test-Path $promptPath) {
    Get-Content $promptPath -Raw | Set-Clipboard
    Write-Host "[PRET] Prompt copie dans le presse-papiers (Ctrl+V dans Toi >)."
}
python .\apa_agent.py