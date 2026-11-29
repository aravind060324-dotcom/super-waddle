# Build production frontend (Vite → frontend/dist). Run from project root:
#   .\scripts\build.ps1
# Optional: .\scripts\build.ps1 -ApiBase "https://api.example.com"

param(
    [string]$ApiBase = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location "$Root\frontend"

if (-not (Test-Path ".\node_modules")) {
    Write-Host "Installing frontend dependencies (npm ci)..."
    if (Test-Path ".\package-lock.json") {
        npm ci
    } else {
        npm install
    }
}

if ($ApiBase -ne "") {
    $env:VITE_API_BASE = $ApiBase
    Write-Host "VITE_API_BASE=$ApiBase"
} else {
    # Same-origin / Vite proxy — empty base
    Remove-Item Env:VITE_API_BASE -ErrorAction SilentlyContinue
    Write-Host "VITE_API_BASE unset (same-origin relative /ask)"
}

Write-Host "Building frontend..."
npm run build

if (-not (Test-Path ".\dist\index.html")) {
    throw "Build failed: frontend/dist/index.html missing"
}
Write-Host "OK — frontend/dist ready"
