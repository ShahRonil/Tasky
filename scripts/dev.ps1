# Local development startup (Windows) — no Docker required
Write-Host "Starting Tasky..." -ForegroundColor Cyan

Set-Location "$PSScriptRoot\..\backend"

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Write-Host "Created backend/.env — add your GEMINI_API_KEY" -ForegroundColor Yellow
}

Write-Host "Using SQLite database (tasky.db) — no Postgres/Docker needed" -ForegroundColor Green
uvicorn app.main:app --reload --port 8000
