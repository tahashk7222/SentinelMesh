# Enrolls this computer and writes the one-time agent token straight into
# windows-agent\agent.local.json (git-ignored), so you never have to copy it by hand.
# Usage:  .\scripts\enroll-device.ps1 "Atta-Laptop"
param([Parameter(Mandatory = $true)][string]$Name)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$agentDir = Join-Path $root "windows-agent"

Push-Location $backend
try {
$os = (Get-CimInstance Win32_OperatingSystem).Caption
$output = & (Join-Path $backend ".venv\Scripts\python.exe") -m app.cli enroll-device $Name --os $os
if ($LASTEXITCODE -ne 0) { throw "Enrollment failed" }
$token = ($output | Where-Object { $_ -like "smagent_*" } | Select-Object -First 1).Trim()
if (-not $token) { throw "No token found in enrollment output" }

$config = Get-Content (Join-Path $agentDir "agent.example.json") -Raw | ConvertFrom-Json
$config.agent_token = $token
$json = $config | ConvertTo-Json
[System.IO.File]::WriteAllText((Join-Path $agentDir "agent.local.json"), $json)

($output | Where-Object { $_ -notlike "smagent_*" -and $_ -notlike "Agent token*" }) | ForEach-Object { Write-Host $_ }
Write-Host "Agent token saved to windows-agent\agent.local.json (not tracked by Git; not shown again)."
} finally {
    Pop-Location  # always return to the folder you started in
}
