# Starts PostgreSQL and Redis (if not already running) and the Flask API, then opens the console.
# Usage:  powershell -ExecutionPolicy Bypass -File .\start_demo.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# --- PostgreSQL ---
$PgHome = if ($env:PG_HOME) { $env:PG_HOME } else { "$env:USERPROFILE\pgsql-portable" }
$PgCtl  = "$PgHome\pgsql\bin\pg_ctl.exe"
& $PgCtl -D "$PgHome\data" status *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Starting PostgreSQL..."
    # Own hidden console: PostgreSQL must not depend on this terminal staying open
    # (if its console closes, new backend processes fail with 0xC0000142).
    Start-Process -FilePath $PgCtl -WindowStyle Hidden -ArgumentList @(
        "-D", "`"$PgHome\data`"", "-l", "`"$PgHome\server.log`"", "-o", "`"-p 5432 -c listen_addresses=localhost`"", "start")
    foreach ($i in 1..30) {
        Start-Sleep 1
        & $PgCtl -D "$PgHome\data" status *> $null
        if ($LASTEXITCODE -eq 0) { break }
    }
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL did not start - see $PgHome\server.log" }
    Write-Host "PostgreSQL started."
} else { Write-Host "PostgreSQL already running." }

# --- Redis ---
$RedisDir = if ($env:REDIS_HOME) { $env:REDIS_HOME } else { "$env:USERPROFILE\redis-portable\Redis-8.10.2-Windows-x64-msys2" }
if (-not (Get-NetTCPConnection -LocalPort 6379 -State Listen -ErrorAction SilentlyContinue)) {
    Write-Host "Starting Redis..."
    Start-Process -FilePath "$RedisDir\redis-server.exe" -ArgumentList "redis.conf" -WorkingDirectory $RedisDir -WindowStyle Hidden
    Start-Sleep 2
} else { Write-Host "Redis already running." }

# --- Flask API ---
Start-Job { Start-Sleep 15; Start-Process "http://localhost:8000" } | Out-Null
Write-Host "Starting Flask API on http://localhost:8000 (Ctrl+C to stop)..."
& .\venv\Scripts\python.exe -m backend.api.app
