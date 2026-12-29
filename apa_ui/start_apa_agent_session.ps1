$ErrorActionPreference = 'Stop'
$py         = 'C:\Users\USER\AppData\Local\Programs\Python\Python312\python.exe'
$bridge     = 'C:\A.P.A\apa_ui\apa_bridge.py'
$edge       = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
if (-not (Test-Path $edge)) { $edge = 'C:\Program Files\Microsoft\Edge\Application\msedge.exe' }
$profileDir = 'C:\A.P.A\apa_ui\edge_profile'
$outLog     = 'C:\A.P.A\apa_ui\bridge_out.log'
$errLog     = 'C:\A.P.A\apa_ui\bridge_err.log'
$url        = 'http://127.0.0.1:8765'

$alreadyListening = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
$bridgeProc = $null
$startedByUs = $false

try {
    if (-not $alreadyListening) {
        $bridgeProc = Start-Process -FilePath $py `
            -ArgumentList @('-u', '-X', 'utf8', $bridge) `
            -WorkingDirectory 'C:\A.P.A' `
            -RedirectStandardOutput $outLog `
            -RedirectStandardError $errLog `
            -WindowStyle Hidden `
            -PassThru
        $startedByUs = $true

        $deadline = (Get-Date).AddSeconds(5)
        $ready = $false
        while ((Get-Date) -lt $deadline) {
            Start-Sleep -Milliseconds 300
            if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) {
                $ready = $true
                break
            }
        }
        if (-not $ready) {
            Add-Type -AssemblyName PresentationFramework
            [System.Windows.MessageBox]::Show("Bridge 127.0.0.1:8765 non pret apres 5s.`nVoir: $errLog", "A.P.A HUD") | Out-Null
            exit 1
        }
    }

    $edgeProc = Start-Process -FilePath $edge `
        -ArgumentList @("--app=$url", '--new-window', "--user-data-dir=$profileDir") `
        -PassThru

    Wait-Process -Id $edgeProc.Id
}
finally {
    if ($startedByUs -and $bridgeProc -and (-not $bridgeProc.HasExited)) {
        Stop-Process -Id $bridgeProc.Id -Force -ErrorAction SilentlyContinue
    }
}
