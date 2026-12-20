$ErrorActionPreference = 'Stop'
$demoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $demoRoot

# Process-scoped settings override any ignored root .env without printing or editing it.
$env:SENTINEL_ENVIRONMENT = 'local'
$env:SENTINEL_BUILD_ID = 'sentinel-local-demo'
$env:SENTINEL_DATABASE_PATH = Join-Path $demoRoot 'data\sentinel-demo.sqlite3'
$env:SENTINEL_AGENT_ENABLED = 'false'
$env:SENTINEL_MAX_SESSIONS = '10'
$env:SENTINEL_API_REQUESTS_PER_MINUTE = '60'
$env:SENTINEL_AGENT_REQUESTS_PER_MINUTE = '3'
$env:SENTINEL_RATE_LIMIT_MAX_CLIENTS = '256'

& (Join-Path $demoRoot '.venv\Scripts\python.exe') -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
if ($LASTEXITCODE -ne 0) { throw "Sentinel demo backend exited with code $LASTEXITCODE" }
