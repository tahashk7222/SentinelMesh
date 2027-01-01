# Runs the backend and agent test suites.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $root "backend")
try {
& .\.venv\Scripts\python.exe -m pytest -q
$backendResult = $LASTEXITCODE
Set-Location (Join-Path $root "windows-agent")
& .\.venv\Scripts\python.exe -m pytest -q
$agentResult = $LASTEXITCODE
if ($backendResult -ne 0 -or $agentResult -ne 0) { Write-Host "Some tests FAILED" -ForegroundColor Red; exit 1 }
Write-Host "All backend and agent tests passed." -ForegroundColor Green
} finally {
    Pop-Location  # always return to the folder you started in
}
