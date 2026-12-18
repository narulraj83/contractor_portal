# Starts the Vite dev server (default http://127.0.0.1:5180, proxies /api to the backend).
$ErrorActionPreference = 'Stop'
# Resolve-Path keeps the drive letter's real case; a lowercase "d:" can make Vite/Vitest load modules twice.
$frontend = (Join-Path $PSScriptRoot '..\frontend' | Resolve-Path).Path
Set-Location $frontend
npx vite --host 127.0.0.1
