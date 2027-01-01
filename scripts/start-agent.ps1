# Starts monitoring in THIS visible terminal. Shows a notice and asks for YES first.
# Nothing is installed or auto-started. Stop with Ctrl+C.
$ErrorActionPreference = "Stop"
$agentDir = Join-Path (Split-Path -Parent $PSScriptRoot) "windows-agent"
Push-Location $agentDir
try {
& (Join-Path $agentDir ".venv\Scripts\python.exe") -m agent run
} finally {
    Pop-Location  # always return to the folder you started in
}
