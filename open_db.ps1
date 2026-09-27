# Opens a psql session on the project database (credentials read from .env).
#   .\open_db.ps1         -> interactive SQL prompt
#   .\open_db.ps1 -Demo   -> runs the guided tour in sql\demo_queries.sql
param([switch]$Demo)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$PgHome = if ($env:PG_HOME) { $env:PG_HOME } else { "$env:USERPROFILE\pgsql-portable" }
$Psql = "$PgHome\pgsql\bin\psql.exe"
$Url = ((Select-String -Path .env -Pattern '^DATABASE_URL=').Line -replace '^DATABASE_URL=', '')

chcp 65001 > $null                 # UTF-8 console so table borders render
$env:PGCLIENTENCODING = "UTF8"

if ($Demo) {
    & $Psql $Url -P pager=off -f sql\demo_queries.sql
} else {
    Write-Host "Connected to enterprise_rag. Try: \dt   \d chunks   \i sql/demo_queries.sql   \q to quit" -ForegroundColor Cyan
    & $Psql $Url -P pager=off
}
