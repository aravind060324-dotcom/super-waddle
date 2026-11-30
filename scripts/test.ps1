# Run backend tests from project root: .\scripts\test.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".\.venv\Scripts\Activate.ps1")) {
    python -m venv .venv
}
& .\.venv\Scripts\Activate.ps1
# pip writes upgrade notices to stderr; don't treat that as a fatal error
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
pip install -q -r backend\requirements.txt
$pipExit = $LASTEXITCODE
$ErrorActionPreference = $prevEap
if ($pipExit -ne 0) {
    throw "pip install failed with exit code $pipExit"
}

$env:PYTHONPATH = "$Root\backend"
# Keep ingest smoke offline even when .env has an OpenAI embedding key
$env:EMBEDDING_BACKEND = "hashing_local"
Set-Location "$Root\backend"
python -m pytest -q
if ($LASTEXITCODE -eq 0) {
    Write-Host "Running ruff..."
    python -m ruff check app tests
}
