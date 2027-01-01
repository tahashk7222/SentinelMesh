# One-time backend setup: virtual environment, pinned dependencies, backend\.env with a random secret.
# Usage (from the project folder):  .\scripts\setup-backend.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
Push-Location $backend
try {

$py = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment in backend\.venv ..."
    & $py -m venv .venv
}
$python = Join-Path $backend ".venv\Scripts\python.exe"
& $python -m pip install --upgrade pip --quiet
& $python -m pip install -r requirements-dev.txt --quiet
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

if (-not (Test-Path ".env")) {
    $secret = & $python -c "import secrets; print(secrets.token_urlsafe(48))"
    $lines = Get-Content (Join-Path $root ".env.example") | ForEach-Object {
        if ($_ -like "SM_JWT_SECRET=*") { "SM_JWT_SECRET=$secret" } else { $_ }
    }
    [System.IO.File]::WriteAllLines((Join-Path $backend ".env"), $lines)
    Write-Host "Created backend\.env with a random secret (not tracked by Git)."
}

Write-Host ""
Write-Host "Backend ready. Next:"
Write-Host "  1) Create your login:   .\scripts\create-user.ps1 atta"
Write-Host "  2) Enroll this laptop:  .\scripts\enroll-device.ps1 'Atta-Laptop'"
Write-Host "  3) Start the backend:   .\scripts\start-backend.ps1"
} finally {
    Pop-Location  # always return to the folder you started in
}
