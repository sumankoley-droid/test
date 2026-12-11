<#
.SYNOPSIS
    Start TutorNest for local development without Docker (for example with XAMPP's MySQL).

.DESCRIPTION
    Checks the prerequisites, then opens three PowerShell windows:
      TutorNest - API   applies database migrations, then runs FastAPI with auto-reload
      TutorNest - Jobs  the background scheduler (reminders, fee dues, email/SMS)
      TutorNest - Web   the Next.js dev server
    Close a window (or press Ctrl+C in it) to stop that part.

.EXAMPLE
    .\start-dev.ps1                              # API on 8001, web app on 3005
    .\start-dev.ps1 -ApiPort 8000 -WebPort 3000
    .\start-dev.ps1 -CheckOnly                   # only check the prerequisites
#>
param(
    [int]$ApiPort = 8001,
    [int]$WebPort = 3005,
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
$backend = Join-Path $PSScriptRoot "backend"
$frontend = Join-Path $PSScriptRoot "frontend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
$envFile = Join-Path $backend ".env"
$problems = @()

function Test-PortInUse([int]$Port) {
    [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

# A terminal or IDE opened before Node.js was installed has a stale PATH: reload it from the
# system so npm is found (the windows opened below inherit it).
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    $env:Path = @(
        [Environment]::GetEnvironmentVariable("Path", "Machine"),
        [Environment]::GetEnvironmentVariable("Path", "User"),
        $env:Path
    ) -join ";"
}

if (-not (Test-Path $python)) {
    $problems += "backend\.venv is missing. Run: cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements-dev.txt"
}
if (-not (Test-Path $envFile)) {
    $problems += "backend\.env is missing. Copy backend\.env.example to backend\.env and set the MYSQL_* values."
} else {
    # Check the database port when the database is on this machine.
    $settings = @{}
    Get-Content $envFile | Where-Object { $_ -match '^\s*(MYSQL_HOST|MYSQL_PORT|DATABASE_URL)\s*=\s*(.*)$' } |
        ForEach-Object { $settings[$Matches[1]] = $Matches[2].Trim() }
    $dbHost = if ($settings.MYSQL_HOST) { $settings.MYSQL_HOST } else { "localhost" }
    $dbPort = if ($settings.MYSQL_PORT) { [int]$settings.MYSQL_PORT } else { 3306 }
    if (-not $settings.DATABASE_URL -and $dbHost -in @("localhost", "127.0.0.1") -and -not (Test-PortInUse $dbPort)) {
        $problems += "No database is listening on port $dbPort. Start MySQL in the XAMPP Control Panel."
    }
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    $problems += "Node.js is not on PATH. Install Node.js 20.9 or newer from https://nodejs.org and open a new terminal."
} elseif (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    $problems += "frontend\node_modules is missing. Run: cd frontend; npm ci"
}
foreach ($port in @($ApiPort, $WebPort)) {
    if (Test-PortInUse $port) {
        $problems += "Port $port is already in use. Pick another with -ApiPort / -WebPort."
    }
}

if ($problems.Count -gt 0) {
    Write-Host "Cannot start TutorNest:" -ForegroundColor Red
    $problems | ForEach-Object { Write-Host "  - $_" }
    exit 1
}
Write-Host "Prerequisites OK." -ForegroundColor Green
if ($CheckOnly) { exit 0 }

function Start-Window([string]$Title, [string]$Directory, [string]$Command) {
    # Encoded, so paths and quotes survive being passed to the new window unchanged.
    $script = "`$Host.UI.RawUI.WindowTitle = '$Title'; Set-Location -LiteralPath '$Directory'; $Command"
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script))
    Start-Process powershell.exe -ArgumentList "-NoExit", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", $encoded
}

$appUrl = "http://localhost:$WebPort"
Start-Window "TutorNest - API" $backend ("`$env:PUBLIC_APP_URL = '$appUrl'; & '$python' -m alembic upgrade head; " +
    "& '$python' -m uvicorn app.main:app --host 127.0.0.1 --port $ApiPort --reload --reload-dir app")
Start-Window "TutorNest - Jobs" $backend "`$env:PUBLIC_APP_URL = '$appUrl'; & '$python' -m app.jobs"
Start-Window "TutorNest - Web" $frontend "`$env:BACKEND_URL = 'http://127.0.0.1:$ApiPort'; npm run dev -- -p $WebPort"

Write-Host ""
Write-Host "TutorNest is starting:"
Write-Host "  Web app   $appUrl"
Write-Host "  API docs  http://127.0.0.1:$ApiPort/api/docs"
Write-Host "The first page load compiles the app and can take a few seconds."
