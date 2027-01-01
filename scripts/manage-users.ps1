# Lists users, or turns a user's access off/on (takes effect immediately).
#   .\scripts\manage-users.ps1 list
#   .\scripts\manage-users.ps1 disable friend
#   .\scripts\manage-users.ps1 enable friend
param(
    [Parameter(Mandatory = $true)][ValidateSet("list", "disable", "enable")][string]$Action,
    [string]$Username
)
$ErrorActionPreference = "Stop"
$backend = Join-Path (Split-Path -Parent $PSScriptRoot) "backend"
Push-Location $backend
try {
    $python = Join-Path $backend ".venv\Scripts\python.exe"
    if ($Action -eq "list") {
        & $python -m app.cli list-users
    } else {
        if (-not $Username) { throw "Give a username, e.g.  .\scripts\manage-users.ps1 $Action friend" }
        & $python -m app.cli "$Action-user" $Username
    }
} finally {
    Pop-Location
}
