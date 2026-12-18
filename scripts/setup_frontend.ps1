# One-time frontend setup: installs npm dependencies and creates frontend\.env from the example.
$ErrorActionPreference = 'Stop'
$frontend = Join-Path $PSScriptRoot '..\frontend' | Resolve-Path
Set-Location $frontend
if (-not (Test-Path '.env')) { Copy-Item '.env.example' '.env' }
npm install
if ($LASTEXITCODE -ne 0) { throw 'npm install failed' }
Write-Host 'Frontend ready. Start it with scripts\start_frontend.ps1'
