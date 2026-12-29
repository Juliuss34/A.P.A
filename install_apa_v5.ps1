#Requires -Version 5.1
$ErrorActionPreference = "Stop"
$base = "C:\A.P.A"
$backup = Join-Path $base ".code_backups\v5_manual_$(Get-Date -Format yyyyMMdd_HHmmss)"
New-Item -ItemType Directory -Path $backup, (Join-Path $base "apa_core\tools"), (Join-Path $base "tests") -Force | Out-Null

$oldAgent = Join-Path $env:USERPROFILE "Desktop\Nouveau dossier\apa_agent"
if (Test-Path -LiteralPath $oldAgent) {
Copy-Item -LiteralPath $oldAgent -Destination (Join-Path $backup "apa_agent_old") -Force
}

$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText((Join-Path $base "apa_core\__init__.py"), "__version__ = '5.0'`n", $utf8)
[System.IO.File]::WriteAllText((Join-Path $base "apa_core\config.py"), "VERSION = '5.0'`nBASE_DIR = r'C:\A.P.A'`nMODEL = 'apa-ctx:latest'`nCURRENT_SAFE_MODE = False`n", $utf8)
[System.IO.File]::WriteAllText((Join-Path $base "apa_core\tools\__init__.py"), "TOOL_NAMES = {'runtime_capabilities'}`n", $utf8)
[System.IO.File]::WriteAllText((Join-Path $base "apa_agent.py"), "from apa_core import config as cfg`nprint(f'A.P.A V{cfg.VERSION} pret ({cfg.MODEL})')`n", $utf8)

python -m compileall -q (Join-Path $base "apa_agent.py") (Join-Path $base "apa_core")
Write-Host "[OK] V5 installee. Backup: $backup" -ForegroundColor Green
