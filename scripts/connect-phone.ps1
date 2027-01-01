# Lets the phone reach the laptop's backend over the USB cable only:
# the phone's 127.0.0.1:8000 is forwarded to the laptop's 127.0.0.1:8000.
# Requires USB debugging enabled on the phone (you consent on the phone screen).
$ErrorActionPreference = "Stop"
$adb = Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools\adb.exe"
if (-not (Test-Path $adb)) {
    $cmd = Get-Command adb -ErrorAction SilentlyContinue
    if ($cmd) { $adb = $cmd.Source } else { throw "adb not found. Install Android Studio (it includes platform-tools)." }
}
& $adb devices
& $adb reverse tcp:8000 tcp:8000
if ($LASTEXITCODE -ne 0) { throw "adb reverse failed. Is the phone connected and USB debugging allowed?" }
Write-Host "Phone connected. In the app, keep the backend address as http://127.0.0.1:8000"
Write-Host "When finished: .\scripts\disconnect-phone.ps1 and turn off USB debugging on the phone."
