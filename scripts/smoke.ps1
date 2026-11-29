# Go-live smoke (deploymentplan §6.5). Run with API already up:
#   .\scripts\smoke.ps1
#   .\scripts\smoke.ps1 -BaseUrl http://127.0.0.1:8000

param(
    [string]$BaseUrl = "http://127.0.0.1:8000"
)

$ErrorActionPreference = "Stop"
$BaseUrl = $BaseUrl.TrimEnd("/")

function Assert-True($cond, $msg) {
    if (-not $cond) { throw "FAIL: $msg" }
    Write-Host "OK  $msg"
}

Write-Host "Smoke against $BaseUrl"

$health = Invoke-RestMethod -Uri "$BaseUrl/health" -Method Get
Assert-True ($null -ne $health.status) "health returns status=$($health.status)"
Assert-True ($health.services.api -eq "ok") "health.services.api=ok"
Assert-True ($health.services.index -eq "ready") "health.services.index=ready (got $($health.services.index))"
if ($health.status -eq "unavailable") {
    throw "FAIL: health unavailable (HTTP should be 503 in prod) — check index"
}

$factual = Invoke-RestMethod -Uri "$BaseUrl/ask" -Method Post -ContentType "application/json" -Body (@{
    text = "What is the expense ratio of HDFC Large Cap Fund Direct Growth?"
    thread_id = "smoke"
} | ConvertTo-Json)
Assert-True ($factual.response.type -eq "answer") "factual → answer"
Assert-True ($null -ne $factual.response.citation.url) "factual has citation"
Assert-True ($factual.response.text -match "Last updated from sources:") "factual has footer"

$advisory = Invoke-RestMethod -Uri "$BaseUrl/ask" -Method Post -ContentType "application/json" -Body (@{
    text = "Should I invest in HDFC Mid Cap?"
} | ConvertTo-Json)
Assert-True ($advisory.response.type -eq "refusal") "advisory → refusal"
Assert-True ($null -ne $advisory.response.citation.url) "advisory has educational link"

$perf = Invoke-RestMethod -Uri "$BaseUrl/ask" -Method Post -ContentType "application/json" -Body (@{
    text = "What were 5-year returns of HDFC Large Cap?"
} | ConvertTo-Json)
Assert-True ($perf.response.type -eq "performance_link") "performance → performance_link"

Write-Host "All smoke checks passed."
