# Removes the USB port forwarding created by connect-phone.ps1.
$adb = Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools\adb.exe"
if (-not (Test-Path $adb)) { $adb = "adb" }
& $adb reverse --remove tcp:8000
Write-Host "Port forwarding removed. You can now turn off USB debugging on the phone (Developer options)."
