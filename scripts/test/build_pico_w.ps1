param([string]$OutputDirectory = (Join-Path $env:TEMP 'ulcs-phase3-pico-w-bytecode'))
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$pythonPath = Join-Path $projectRoot '.venv311/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Install the project Python environment first.' }
$version = & $pythonPath -m mpy_cross --version
if ($LASTEXITCODE -ne 0 -or $version -notmatch 'v1\.29\.0') { throw 'Install requirements/pico_w.txt (MicroPython 1.29 compiler).' }
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
foreach ($module in @('acquisition', 'telemetry', 'transport', 'latency', 'edge_features', 'edge_model', 'main', 'config.example')) {
    & $pythonPath -m mpy_cross -o (Join-Path $OutputDirectory "$module.mpy") (Join-Path $projectRoot "firmware/pico_w/$module.py")
    if ($LASTEXITCODE -ne 0) { throw "MicroPython bytecode compilation failed: $module" }
}
Write-Output "$version"
Write-Output "Compiled eight Pico 2 W application modules to $OutputDirectory. This is not a UF2 build or physical verification."
