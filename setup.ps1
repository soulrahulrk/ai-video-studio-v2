# One-command Windows setup for AI Video Studio V2
$ErrorActionPreference = "Stop"
Write-Host "=== AI Video Studio V2 — Windows Setup ===" -ForegroundColor Yellow

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}
& ".venv\Scripts\python.exe" -m pip install --upgrade pip
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example (all keys optional for free mode!)" -ForegroundColor Green
}

Write-Host "`nRunning system check..." -ForegroundColor Cyan
& ".venv\Scripts\python.exe" -m studio_v2.cli doctor
Write-Host "`nSetup complete! Try your first video:" -ForegroundColor Green
Write-Host "  .venv\Scripts\python.exe quickstart.py"
