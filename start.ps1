param(
    [switch]$RebuildFrontend,
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

if ($RebuildFrontend -or -not (Test-Path "$Root\frontend\AuraRupee\dist\index.html")) {
    Write-Host "Building AuraRupee frontend..." -ForegroundColor Cyan
    Push-Location "$Root\frontend\AuraRupee"
    npm run build
    Pop-Location
}

$PythonExe = "$Root\backend\.venv311\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

Write-Host "Starting unified AuraRupee server at http://127.0.0.1:$Port ..." -ForegroundColor Green
Push-Location "$Root\backend"
& $PythonExe -m uvicorn app.main:app --host 0.0.0.0 --port $Port
Pop-Location
