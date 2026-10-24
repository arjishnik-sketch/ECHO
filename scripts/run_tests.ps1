# ECHO Intelligence - Automated Verification Suite
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

Write-Host "=================================================" -ForegroundColor Cyan
Write-Host "     ECHO Intelligence - Verification Suite      " -ForegroundColor Cyan
Write-Host "=================================================" -ForegroundColor Cyan

# 1. Backend Pytest
Write-Host "`n[1/3] Executing Backend Pytest Suite..." -ForegroundColor Yellow
Set-Location "$ProjectRoot"
& "$ProjectRoot\backend\.venv\Scripts\pytest.exe" -v
if ($LASTEXITCODE -ne 0) {
    Write-Host "Backend tests failed!" -ForegroundColor Red
    exit 1
}

# 2. Frontend Type-Check
Write-Host "`n[2/3] Executing Frontend Type-Check..." -ForegroundColor Yellow
Set-Location "$ProjectRoot\apps\web"
npm run type-check
if ($LASTEXITCODE -ne 0) {
    Write-Host "Frontend type check failed!" -ForegroundColor Red
    exit 1
}

# 3. Frontend Lint
Write-Host "`n[3/3] Executing Frontend ESLint..." -ForegroundColor Yellow
npm run lint
if ($LASTEXITCODE -ne 0) {
    Write-Host "Frontend lint failed!" -ForegroundColor Red
    exit 1
}

Write-Host "`n=================================================" -ForegroundColor Green
Write-Host "  ALL VERIFICATION CHECKS PASSED SUCCESSFULLY!   " -ForegroundColor Green
Write-Host "=================================================" -ForegroundColor Green
