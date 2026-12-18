# Runs backend (pytest) and frontend (tsc + vitest) test suites.
$ErrorActionPreference = 'Stop'
$root = (Join-Path $PSScriptRoot '..' | Resolve-Path).Path
Set-Location (Join-Path $root 'backend')
& .\.venv\Scripts\python.exe -m pytest -q
$backendExit = $LASTEXITCODE
Set-Location (Join-Path $root 'frontend')
npx tsc -b
$typeExit = $LASTEXITCODE
npx vitest run
$frontExit = $LASTEXITCODE
if ($backendExit -or $typeExit -or $frontExit) { Write-Host 'Some tests FAILED' -ForegroundColor Red; exit 1 }
Write-Host 'All tests passed' -ForegroundColor Green
