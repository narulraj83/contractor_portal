# Opens the backend and frontend in two new PowerShell windows.
$here = $PSScriptRoot
Start-Process powershell -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $here 'start_backend.ps1')
Start-Process powershell -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $here 'start_frontend.ps1')
Write-Host 'Starting... open http://127.0.0.1:5180 once both windows report ready.'
