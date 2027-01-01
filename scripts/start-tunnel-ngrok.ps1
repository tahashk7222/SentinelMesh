# PUBLIC LINK WITH NGROK: fast, works from any network, and the link stays the same.
# Free plan: one fixed *.ngrok-free.* address, 20,000 requests and 1 GB per month.
#
# One-time setup (about 5 minutes):
#   1. Install:   winget install --id Ngrok.Ngrok
#      (or download from https://ngrok.com/download and put ngrok.exe in the project's "tools" folder)
#   2. Sign up free at https://dashboard.ngrok.com and copy your authtoken.
#   3. Run once:  ngrok config add-authtoken YOUR_TOKEN
#
# Then, with the backend running:  .\scripts\start-tunnel-ngrok.ps1
# WARNING: anyone with the link can reach your sign-in page; share view-only accounts only.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

$exe = $null
$cmd = Get-Command ngrok -ErrorAction SilentlyContinue
if ($cmd) { $exe = $cmd.Source }
elseif (Test-Path (Join-Path $root "tools\ngrok.exe")) { $exe = Join-Path $root "tools\ngrok.exe" }
else {
    throw "ngrok is not installed. Run:  winget install --id Ngrok.Ngrok   then open a NEW terminal and try again."
}

try {
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 5 | Out-Null
} catch {
    throw "The backend is not running. Start it first in another window:  .\scripts\start-backend.ps1"
}

Write-Host ""
Write-Host "=================================================================" -ForegroundColor Yellow
Write-Host " Starting your ngrok link. Look for the 'Forwarding' line:"          -ForegroundColor Yellow
Write-Host "     https://<your-name>.ngrok-free.app  ->  http://127.0.0.1:8000"  -ForegroundColor Yellow
Write-Host " Paste the https address into the app's Backend address."            -ForegroundColor Yellow
Write-Host " If it says 'authentication failed', do step 3 at the top of this file." -ForegroundColor Yellow
Write-Host " Press Ctrl+C to stop sharing."                                       -ForegroundColor Yellow
Write-Host "=================================================================" -ForegroundColor Yellow
Write-Host ""

$ErrorActionPreference = "Continue"
& $exe http 127.0.0.1:8000
