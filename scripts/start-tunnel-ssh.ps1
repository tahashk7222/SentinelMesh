# BACKUP public link (use when start-tunnel.ps1 / Cloudflare times out).
# Uses localhost.run through the SSH program built into Windows 10/11: nothing to install,
# no account. The link works only while this window stays open; Ctrl+C stops sharing.
#
# WARNING: anyone who has the link can reach your SentinelMesh sign-in page.
# Share it only with people you trust and give them VIEW-ONLY accounts.
$ErrorActionPreference = "Stop"

if (-not (Get-Command ssh -ErrorAction SilentlyContinue)) {
    throw "The ssh program was not found. In Windows Settings > System > Optional features, add 'OpenSSH Client'."
}
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 5 | Out-Null
} catch {
    throw "The backend is not running. Start it first in another window:  .\scripts\start-backend.ps1"
}

Write-Host ""
Write-Host "=================================================================" -ForegroundColor Yellow
Write-Host " Starting a PUBLIC link to your SentinelMesh backend (localhost.run)." -ForegroundColor Yellow
Write-Host " Look below for a line ending in .lhr.life or similar, starting https://" -ForegroundColor Yellow
Write-Host " Paste that link into the app's Backend address. Ctrl+C stops sharing."  -ForegroundColor Yellow
Write-Host " Free links change every few hours and each time you restart this."     -ForegroundColor Yellow
Write-Host "=================================================================" -ForegroundColor Yellow
Write-Host ""

$ErrorActionPreference = "Continue"
ssh -o ServerAliveInterval=60 -o StrictHostKeyChecking=accept-new -R 80:127.0.0.1:8000 nokey@localhost.run
