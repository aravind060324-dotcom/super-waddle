# Production / staging API start (no --reload). Run from project root:
#   .\scripts\start.ps1
#   .\scripts\start.ps1 -ServeFrontend
#
# Expects: venv, .env, data/index/active (or run ingest first).
# See docs/deploymentplan.md

param(
    [switch]$ServeFrontend,
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".\.venv\Scripts\Activate.ps1")) {
    Write-Host "Creating venv..."
    python -m venv .venv
}

& .\.venv\Scripts\Activate.ps1

if (-not $SkipInstall) {
    pip install -q -r backend\requirements.txt
}

if (-not (Test-Path ".\.env")) {
    throw ".env missing — copy .env.example and set production values (see docs/deploymentplan.md)"
}

# Load simple KEY=VALUE lines into process env (does not handle all dotenv edge cases)
Get-Content ".\.env" | ForEach-Object {
    $line = $_.Trim()
    if ($line -eq "" -or $line.StartsWith("#")) { return }
    $idx = $line.IndexOf("=")
    if ($idx -lt 1) { return }
    $key = $line.Substring(0, $idx).Trim()
    $val = $line.Substring($idx + 1).Trim()
    if ($val.StartsWith('"') -and $val.EndsWith('"')) {
        $val = $val.Substring(1, $val.Length - 2)
    }
    Set-Item -Path "Env:$key" -Value $val
}

if ($ServeFrontend) {
    $env:SERVE_FRONTEND = "true"
    if (-not (Test-Path ".\frontend\dist\index.html")) {
        Write-Host "frontend/dist missing — building (same-origin)..."
        & "$Root\scripts\build.ps1"
    }
}

$hostName = if ($env:API_HOST) { $env:API_HOST } else { "0.0.0.0" }
$port = if ($env:API_PORT) { $env:API_PORT } else { "8000" }

$env:PYTHONPATH = "$Root\backend"
Write-Host "Starting API (APP_ENV=$($env:APP_ENV)) at http://${hostName}:${port} ..."
Set-Location "$Root\backend"
python -m uvicorn app.main:app --host $hostName --port $port --proxy-headers
