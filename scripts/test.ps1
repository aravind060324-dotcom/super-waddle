# Run backend tests from project root: .\scripts\test.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".\.venv\Scripts\Activate.ps1")) {
    python -m venv .venv
}
& .\.venv\Scripts\Activate.ps1
pip install -q -r backend\requirements.txt

$env:PYTHONPATH = "$Root\backend"
Set-Location "$Root\backend"
python -m pytest -q
if ($LASTEXITCODE -eq 0) {
    Write-Host "Running ruff..."
    python -m ruff check app tests
}
