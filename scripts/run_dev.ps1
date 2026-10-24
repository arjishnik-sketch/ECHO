# ECHO Intelligence - Launch Local Development Services
param(
    [switch]$BackendOnly,
    [switch]$FrontendOnly
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

Write-Host "=================================================" -ForegroundColor Cyan
Write-Host "  ECHO Intelligence - Local Development Server   " -ForegroundColor Cyan
Write-Host "=================================================" -ForegroundColor Cyan

if (-not $FrontendOnly) {
    Write-Host "[1/3] Ensuring Database Migrations are Applied..." -ForegroundColor Yellow
    & "$ProjectRoot\backend\.venv\Scripts\alembic.exe" -c "$ProjectRoot\backend\alembic.ini" upgrade head
}

if ($BackendOnly) {
    Write-Host "[2/2] Starting FastAPI Backend on http://127.0.0.1:8000..." -ForegroundColor Green
    Set-Location "$ProjectRoot"
    & "$ProjectRoot\backend\.venv\Scripts\uvicorn.exe" backend.app.main:app --host 127.0.0.1 --port 8000 --reload
    exit 0
}

if ($FrontendOnly) {
    Write-Host "[2/2] Starting Next.js Frontend on http://127.0.0.1:3000..." -ForegroundColor Green
    Set-Location "$ProjectRoot\apps\web"
    npm run dev
    exit 0
}

Write-Host "Starting Backend and Frontend in separate windows..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$ProjectRoot'; & '$ProjectRoot\backend\.venv\Scripts\uvicorn.exe' backend.app.main:app --host 127.0.0.1 --port 8000 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$ProjectRoot\apps\web'; npm run dev"
Write-Host "Both services initiated." -ForegroundColor Cyan
