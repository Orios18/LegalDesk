# Starts the database, applies migrations and seeds the three demo users.
# Run from anywhere:  powershell -File LegalDesk\backend\scripts\dev.ps1
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$backend = Join-Path $root "backend"

if (-not (Test-Path (Join-Path $root ".env"))) {
    Copy-Item (Join-Path $root ".env.example") (Join-Path $root ".env")
    Write-Host "Created .env from .env.example (demo values)."
}

Push-Location $root
try {
    docker compose up -d db
    Write-Host "Waiting for PostgreSQL..."
    for ($i = 0; $i -lt 60; $i++) {
        $state = docker inspect -f "{{.State.Health.Status}}" (docker compose ps -q db)
        if ($state -eq "healthy") { break }
        Start-Sleep -Seconds 1
    }
    if ($state -ne "healthy") { throw "PostgreSQL did not become healthy (state: $state)" }
} finally {
    Pop-Location
}

Push-Location $backend
try {
    # This machine's Application Control policy blocks SQLAlchemy's compiled modules and the
    # .exe launchers in the venv: use the pure-Python mode and "python -m".
    $env:DISABLE_SQLALCHEMY_CEXT_RUNTIME = "1"
    uv sync
    uv run python -m alembic upgrade head
    uv run python -m app.seed
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "Ready. Next, in two terminals:"
Write-Host "  cd backend;  `$env:DISABLE_SQLALCHEMY_CEXT_RUNTIME='1'; uv run python -m uvicorn app.main:app --reload"
Write-Host "  cd frontend; npm install; npm run dev    # http://localhost:5173"
