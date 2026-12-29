param([string]$DatabasePath = 'data/sqlite/phase3_collection.db')
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$resolvedPath = if ([System.IO.Path]::IsPathRooted($DatabasePath)) { [System.IO.Path]::GetFullPath($DatabasePath) } else { [System.IO.Path]::GetFullPath((Join-Path $projectRoot $DatabasePath)) }
if (Test-Path -LiteralPath $resolvedPath) { throw "Database already exists; this script creates a new empty database only: $resolvedPath" }
New-Item -ItemType Directory -Path (Split-Path -Parent $resolvedPath) -Force | Out-Null
$previousDatabaseUrl = $env:ULCS_DATABASE_URL
Push-Location $projectRoot
try {
    $env:ULCS_DATABASE_URL = 'sqlite:///' + $resolvedPath.Replace('\', '/')
    & (Join-Path $projectRoot '.venv311/Scripts/python.exe') -m alembic -c backend/alembic.ini upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Collection database migration failed; inspect the new file before retrying.' }
    Write-Output "Created an empty database at $resolvedPath. No measurements or historical rows were copied."
    Write-Output "Use ULCS_DATABASE_URL=$env:ULCS_DATABASE_URL when starting the backend."
} finally {
    Pop-Location
    if ($null -eq $previousDatabaseUrl) { Remove-Item Env:ULCS_DATABASE_URL -ErrorAction SilentlyContinue } else { $env:ULCS_DATABASE_URL = $previousDatabaseUrl }
}
