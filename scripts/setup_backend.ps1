# One-time backend setup: virtual environment, dependencies, .env with generated secrets, database.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\setup_backend.ps1 [-Sample]
param([switch]$Sample)
$ErrorActionPreference = 'Stop'
$backend = Join-Path $PSScriptRoot '..\backend' | Resolve-Path
Set-Location $backend

if (-not (Test-Path '.venv')) {
    Write-Host 'Creating virtual environment (.venv)...'
    py -3.11 -m venv .venv 2>$null
    if (-not $?) { python -m venv .venv }
}
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }

& .\.venv\Scripts\python.exe scripts\init_env.py
if ($Sample) {
    Write-Host ''
    Write-Host 'Sample data: demo users get the password in SEED_USER_PASSWORD (backend\.env).'
    Write-Host 'If it is empty, a random password is generated and printed once.'
    & .\.venv\Scripts\python.exe scripts\init_db.py --sample
} else {
    & .\.venv\Scripts\python.exe scripts\init_db.py
}
if ($LASTEXITCODE -ne 0) { throw 'database initialisation failed' }
Write-Host 'Backend ready. Start it with scripts\start_backend.ps1'
