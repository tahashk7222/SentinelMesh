# Creates a user (asks for the password; nothing is stored in plain text).
#   Administrator:            .\scripts\create-user.ps1 atta
#   View-only (for sharing):  .\scripts\create-user.ps1 friend -Viewer
param(
    [Parameter(Mandatory = $true)][string]$Username,
    [switch]$Viewer
)
$ErrorActionPreference = "Stop"
$backend = Join-Path (Split-Path -Parent $PSScriptRoot) "backend"
Push-Location $backend
try {
    Write-Host "Password rules: at least 10 characters, upper- and lower-case letters, and a digit."
    $python = Join-Path $backend ".venv\Scripts\python.exe"
    if ($Viewer) {
        & $python -m app.cli create-user $Username --viewer
    } else {
        & $python -m app.cli create-user $Username
    }
} finally {
    Pop-Location  # always return to the folder you started in
}
