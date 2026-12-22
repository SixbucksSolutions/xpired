#Requires -Version 7
<#
.SYNOPSIS
Start the engine and the viewer, and open a battle in the browser. Ctrl+C stops both.
#>
$ErrorActionPreference = 'Stop'
# A UV_PYTHON setting elsewhere would override this project's .python-version.
$env:UV_PYTHON = (Get-Content (Join-Path $PSScriptRoot '.python-version')).Trim()
$viewer = Join-Path $PSScriptRoot 'viewer'

uv sync --quiet --project $PSScriptRoot
if ($LASTEXITCODE) { throw 'Could not set up the engine.' }
if (-not (Test-Path (Join-Path $viewer 'node_modules'))) {
    npm ci --prefix $viewer
    if ($LASTEXITCODE) { throw 'Could not set up the viewer.' }
}

$python = Join-Path $PSScriptRoot '.venv' 'Scripts' 'python.exe'
$serve = @{ ArgumentList = '-m', 'xpired', 'serve'; WorkingDirectory = $PSScriptRoot }
$engine = Start-Process $python @serve -NoNewWindow -PassThru
Push-Location $viewer
try {
    # Started without npm, whose PowerShell wrapper drops the "--" that --open needs.
    node node_modules/vite/bin/vite.js --open
    if ($LASTEXITCODE) { throw 'The viewer stopped with an error.' }
}
finally {
    Pop-Location
    Stop-Process -InputObject $engine -ErrorAction Ignore
}
