# Demarre le backend et le frontend en arriere-plan (processus detaches),
# attend qu'ils soient prets, puis ouvre l'application dans le navigateur.
#
# Usage :  powershell -ExecutionPolicy Bypass -File .\scripts\start_local.ps1

$ErrorActionPreference = "SilentlyContinue"

$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$python = Join-Path $root ".venv\Scripts\python.exe"
$node = Join-Path $root ".tools\node\node.exe"
$standalone = Join-Path $frontend ".next\standalone"

function Test-Health {
    try { (Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false }
}

function Test-Front {
    try { (Invoke-WebRequest -Uri "http://localhost:3000/login" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false }
}

if (-not (Test-Health)) {
    $bcmd = "Set-Location '$backend'; `$env:PYTHONPATH='$backend'; `$env:CORS_ORIGINS='*'; & '$python' scripts\serve.py"
    Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-WindowStyle", "Hidden", "-Command", $bcmd) -WindowStyle Hidden
}

if (-not (Test-Front)) {
    if (-not (Test-Path (Join-Path $standalone "server.js"))) {
        Write-Host "Build frontend absent. Lancez d'abord : cd frontend ; npm.cmd run build"
    } else {
        $fcmd = "Set-Location '$standalone'; `$env:PORT='3000'; `$env:HOSTNAME='127.0.0.1'; `$env:NEXT_PUBLIC_API_URL='http://localhost:8000/api/v1'; & '$node' server.js"
        Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-WindowStyle", "Hidden", "-Command", $fcmd) -WindowStyle Hidden
    }
}

for ($i = 0; $i -lt 45; $i++) {
    if ((Test-Health) -and (Test-Front)) { break }
    Start-Sleep -Milliseconds 1000
}

Write-Host ("Backend  : " + $(if (Test-Health) { "OK  http://127.0.0.1:8000" } else { "DOWN" }))
Write-Host ("Frontend : " + $(if (Test-Front) { "OK  http://localhost:3000" } else { "DOWN" }))

if (Test-Front) { Start-Process "http://localhost:3000/jobs" }
