# Start API (and optionally frontend). Run from project root:
#   .\scripts\dev.ps1
#   .\scripts\dev.ps1 -Frontend

param(
    [switch]$Frontend
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".\.venv\Scripts\Activate.ps1")) {
    Write-Host "Creating venv..."
    python -m venv .venv
}

& .\.venv\Scripts\Activate.ps1
pip install -q -r backend\requirements.txt

if (-not (Test-Path ".\.env")) {
    Copy-Item .\.env.example .\.env
    Write-Host "Created .env from .env.example (add API keys when needed)."
}

$env:PYTHONPATH = "$Root\backend"
Write-Host "Starting API at http://127.0.0.1:8000 ..."
if ($Frontend) {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\frontend'; if (-not (Test-Path node_modules)) { npm install }; npm run dev"
}

Set-Location "$Root\backend"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
