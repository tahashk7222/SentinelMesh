# Starts the backend on loopback only (127.0.0.1). It is never exposed to your network.
# Stop with Ctrl+C.
$ErrorActionPreference = "Stop"
$backend = Join-Path (Split-Path -Parent $PSScriptRoot) "backend"
Push-Location $backend
try {
Write-Host "SentinelMesh backend: http://127.0.0.1:8000  (API docs: http://127.0.0.1:8000/docs)"
& (Join-Path $backend ".venv\Scripts\python.exe") -m uvicorn app.main:build --factory --host 127.0.0.1 --port 8000
} finally {
    Pop-Location  # always return to the folder you started in
}
