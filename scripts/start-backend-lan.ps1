# SAME WI-FI MODE: the fastest way to use the app without a cable, with no outside service.
# The phone and laptop must be on the same network: your home Wi-Fi, or (best) your phone's
# hotspot with the laptop connected to it. University/public Wi-Fi often blocks this.
#
# Traffic on that network is plain HTTP (not encrypted), so use it only on networks you trust.
# Windows Firewall may ask to allow Python: tick "Private networks" and click Allow.
# Stop with Ctrl+C. Use this INSTEAD of start-backend.ps1 (not both at once).
$ErrorActionPreference = "Stop"
$backend = Join-Path (Split-Path -Parent $PSScriptRoot) "backend"

$ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
    Select-Object -ExpandProperty IPAddress

Write-Host ""
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host " SentinelMesh backend in SAME WI-FI mode" -ForegroundColor Cyan
Write-Host " In the app, set Backend address to one of these:" -ForegroundColor Cyan
foreach ($ip in $ips) { Write-Host "     http://$($ip):8000" -ForegroundColor Green }
Write-Host " (Usually the one starting 192.168. or 10.)" -ForegroundColor Cyan
Write-Host " The agent on this laptop keeps working as normal." -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host ""

Push-Location $backend
try {
    & (Join-Path $backend ".venv\Scripts\python.exe") -m uvicorn app.main:build --factory --host 0.0.0.0 --port 8000
} finally {
    Pop-Location
}
