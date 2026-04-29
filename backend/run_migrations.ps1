Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Write-Host "Running database migrations..." -ForegroundColor Cyan

python -m alembic -c "migrations/alembic.ini" upgrade head

Write-Host "Done. Database schema is up to date." -ForegroundColor Green
