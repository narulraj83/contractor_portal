# Starts the FastAPI backend (applies pending migrations first). Default port 8010.
param([int]$Port = 8010, [switch]$Reload)
$ErrorActionPreference = 'Stop'
$backend = Join-Path $PSScriptRoot '..\backend' | Resolve-Path
Set-Location $backend
& .\.venv\Scripts\python.exe -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw 'migration failed' }
$uvArgs = @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', $Port)
if ($Reload) { $uvArgs += '--reload' }
Write-Host "API: http://127.0.0.1:$Port/api/v1/health   docs: http://127.0.0.1:$Port/api/v1/docs"
& .\.venv\Scripts\python.exe @args
