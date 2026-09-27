# Opens pgAdmin 4 with the "Enterprise RAG (local)" server pre-registered.
# Starts PostgreSQL first if it isn't running.
#   powershell -ExecutionPolicy Bypass -File .\open_pgadmin.ps1
$ErrorActionPreference = "Stop"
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
}

$env:PATH = "$PgHome\pgsql\bin;$env:PATH"   # pgAdmin needs libpq from the PostgreSQL bin folder
# VS Code terminals set these; they make Electron apps (pgAdmin's desktop shell) exit immediately.
Remove-Item Env:ELECTRON_RUN_AS_NODE, Env:ELECTRON_NO_ATTACH_CONSOLE -ErrorAction SilentlyContinue
Start-Process "$PgHome\pgsql\pgAdmin 4\runtime\pgAdmin4.exe"
Write-Host "pgAdmin is opening. In the left panel: Servers > Enterprise RAG (local) > Databases > enterprise_rag > Schemas > public > Tables"
