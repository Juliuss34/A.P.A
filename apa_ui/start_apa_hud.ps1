$ErrorActionPreference = 'Stop'
$log    = 'C:\A.P.A\apa_ui\hud_launch.log'
$outLog = 'C:\A.P.A\apa_ui\bridge_out.log'
$errLog = 'C:\A.P.A\apa_ui\bridge_err.log'
$url    = 'http://127.0.0.1:8765'
$prof   = 'C:\A.P.A\apa_ui\edge_profile'

function Write-Log($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg
    Add-Content -Path $log -Value $line -Encoding ASCII
}

Set-Content -Path $log -Value '' -Encoding ASCII
Write-Log 'START start_apa_hud.ps1'

try {
    Set-Location 'C:\A.P.A'
    $env:APA_BASE_DIR       = 'C:\A.P.A'
    $env:APA_MODEL          = 'apa-ctx:latest'
    $env:APA_HUD_PORT       = '8765'
    $env:APA_OLLAMA_TIMEOUT = '180'
    $env:APA_NUM_CTX        = '4096'
    $env:APA_MAX_TOKENS     = '768'
    $env:APA_MAX_CHARS      = '1200'
    $env:PYTHONUTF8         = '1'

    $old = Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like '*apa_bridge.py*' }
    foreach ($p in $old) {
        Write-Log "Killing old python PID $($p.ProcessId)"
        Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    }
    if ($old) { Start-Sleep -Milliseconds 600 }

    $py = 'C:\Users\USER\AppData\Local\Programs\Python\Python312\python.exe'
    if (-not (Test-Path $py)) { $py = (Get-Command python.exe).Source }
    Write-Log "Launching bridge: $py"

    $proc = Start-Process -FilePath $py `
        -ArgumentList '-u', '-X', 'utf8', 'C:\A.P.A\apa_ui\apa_bridge.py' `
        -WorkingDirectory 'C:\A.P.A' `
        -RedirectStandardOutput $outLog `
        -RedirectStandardError $errLog `
        -WindowStyle Hidden `
        -PassThru
    Write-Log "Bridge started PID=$($proc.Id)"

    $ok = $false
    for ($i = 0; $i -lt 30; $i++) {
        if ($proc.HasExited) {
            Write-Log "Bridge exited early with code $($proc.ExitCode)"
            break
        }
        try {
            $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
            if ($r.StatusCode -eq 200) {
                $ok = $true
                Write-Log "HTTP 200 OK (len=$($r.RawContentLength))"
                break
            }
        } catch {}
        Start-Sleep -Milliseconds 500
    }

    if (-not $ok) {
        Write-Log 'FAILED waiting for HTTP 200'
        Write-Host 'ERREUR: apa_bridge.py ne repond pas sur 127.0.0.1:8765.' -ForegroundColor Red
        if (Test-Path $errLog) { Get-Content $errLog -Tail 30 | Write-Host -ForegroundColor Yellow }
        if (Test-Path $outLog) { Get-Content $outLog -Tail 30 | Write-Host }
        Read-Host 'Appuie sur Entree pour fermer'
        exit 1
    }

    $edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
    if (-not (Test-Path $edge)) { $edge = "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe" }
    if (Test-Path $edge) {
        New-Item -ItemType Directory -Path $prof -Force | Out-Null
        $edgeArgs = @("--app=$url", '--new-window', "--user-data-dir=$prof")
        Write-Log "Launching Edge: $edge $($edgeArgs -join ' ')"
        Start-Process -FilePath $edge -ArgumentList $edgeArgs
    } else {
        Write-Log "Edge not found, fallback Start-Process $url"
        Start-Process $url
    }

    Write-Log 'DONE OK'
    exit 0
}
catch {
    Write-Log "EXCEPTION: $($_.Exception.Message)"
    Write-Host "ERREUR: $($_.Exception.Message)" -ForegroundColor Red
    Read-Host 'Appuie sur Entree pour fermer'
    exit 1
}