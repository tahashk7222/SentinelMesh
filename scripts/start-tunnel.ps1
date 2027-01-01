# Creates a TEMPORARY public https link to your local backend using a free Cloudflare
# Quick Tunnel (no account needed). The link works only while this window stays open.
#
# WARNING: anyone who has the link can reach your SentinelMesh sign-in page.
#   - Share it only with people you trust, and give them VIEW-ONLY accounts:
#       .\scripts\create-user.ps1 friend -Viewer
#   - Use demo data only, and press Ctrl+C here to stop sharing.
#   - The link changes every time you start this script.
#
# Usage (backend must already be running):  .\scripts\start-tunnel.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$toolsDir = Join-Path $root "tools"
$exe = $null

$cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
if ($cmd) {
    $exe = $cmd.Source
} elseif (Test-Path (Join-Path $toolsDir "cloudflared.exe")) {
    $exe = Join-Path $toolsDir "cloudflared.exe"
} else {
    Write-Host "cloudflared is not installed. It is Cloudflare's free tunnel program (about 50 MB)."
    $answer = Read-Host "Download it now from github.com/cloudflare/cloudflared into the 'tools' folder? (Y/N)"
    if ($answer -ne "Y" -and $answer -ne "y") { Write-Host "Cancelled. Nothing was downloaded."; exit 1 }
    New-Item -ItemType Directory -Force -Path $toolsDir | Out-Null
    $exe = Join-Path $toolsDir "cloudflared.exe"
    $url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = "SilentlyContinue"   # much faster downloads in Windows PowerShell
    Write-Host "Downloading cloudflared... (this can take several minutes on a slow connection)"
    try {
        Invoke-WebRequest -Uri $url -OutFile $exe -UseBasicParsing
    } catch {
        Remove-Item $exe -ErrorAction SilentlyContinue
        throw "Download failed. Check your internet, or install it with:  winget install --id Cloudflare.cloudflared"
    }
}

# The tunnel only forwards to the backend; make sure it is running first.
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 5 | Out-Null
} catch {
    throw "The backend is not running. Start it first in another window:  .\scripts\start-backend.ps1"
}

Write-Host ""
Write-Host "=================================================================" -ForegroundColor Yellow
Write-Host " Starting a PUBLIC link to your SentinelMesh backend."               -ForegroundColor Yellow
Write-Host " Look below for a line like:  https://something.trycloudflare.com"   -ForegroundColor Yellow
Write-Host " Give people: that link + the APK + a VIEW-ONLY username/password."  -ForegroundColor Yellow
Write-Host " Anyone with the link can reach the sign-in page."                   -ForegroundColor Yellow
Write-Host " Press Ctrl+C to stop sharing. Keep this window open while sharing." -ForegroundColor Yellow
Write-Host "=================================================================" -ForegroundColor Yellow
Write-Host ""

# cloudflared writes its log (including the link) to the error stream; that is normal.
$ErrorActionPreference = "Continue"
& $exe tunnel --url http://127.0.0.1:8000
