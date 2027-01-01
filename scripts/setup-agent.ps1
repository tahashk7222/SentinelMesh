# One-time agent setup: separate virtual environment and pinned dependencies.
$ErrorActionPreference = "Stop"
$agentDir = Join-Path (Split-Path -Parent $PSScriptRoot) "windows-agent"
Push-Location $agentDir
try {
$py = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
if (-not (Test-Path ".venv")) { & $py -m venv .venv }
$python = Join-Path $agentDir ".venv\Scripts\python.exe"
& $python -m pip install --upgrade pip --quiet
& $python -m pip install -r requirements-dev.txt --quiet
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
Write-Host "Agent ready. With the backend running: .\scripts\start-agent.ps1"
} finally {
    Pop-Location  # always return to the folder you started in
}
