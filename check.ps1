#Requires -Version 7
<#
.SYNOPSIS
Run every linter, type checker and test. All of them have to pass before a push (ADR0001).
#>
$ErrorActionPreference = 'Stop'
# A UV_PYTHON setting elsewhere would override this project's .python-version.
$env:UV_PYTHON = (Get-Content (Join-Path $PSScriptRoot '.python-version')).Trim()
$viewer = Join-Path $PSScriptRoot 'viewer'
$engine = Join-Path $PSScriptRoot 'engine'

uv sync --quiet --project $PSScriptRoot
if ($LASTEXITCODE) { throw 'Could not set up the engine.' }
if (-not (Test-Path (Join-Path $viewer 'node_modules'))) {
    npm ci --prefix $viewer
    if ($LASTEXITCODE) { throw 'Could not set up the viewer.' }
}

$checks = @(
    @{ Name = 'Python lint'; Folder = $PSScriptRoot; Command = 'uv run ruff check .' }
    @{ Name = 'Python format'; Folder = $PSScriptRoot; Command = 'uv run ruff format --check .' }
    @{ Name = 'Python types'; Folder = $PSScriptRoot; Command = 'uv run pyright --warnings' }
    @{ Name = 'Python tests'; Folder = $PSScriptRoot; Command = 'uv run pytest -q -n 6 -m "not timing"' }
    @{ Name = 'Rust format'; Folder = $engine; Command = 'cargo fmt --check' }
    @{ Name = 'Rust lint'; Folder = $engine; Command = 'cargo clippy --quiet --locked --all-targets -- -D warnings' }
    @{ Name = 'Rust tests'; Folder = $engine; Command = 'cargo test --quiet --locked' }
    @{ Name = 'Same answers in Python and Rust'; Folder = $PSScriptRoot; Command = 'uv run python tests/compare_engines.py --seeds 4 --every 9 --rough 30' }
    @{ Name = 'Viewer lint'; Folder = $viewer; Command = 'npm run --silent lint' }
    @{ Name = 'Viewer format'; Folder = $viewer; Command = 'npm run --silent format:check' }
    @{ Name = 'Viewer types'; Folder = $viewer; Command = 'npm run --silent typecheck' }
    @{ Name = 'Viewer tests'; Folder = $viewer; Command = 'npm run --silent test' }
)
$results = $checks | ForEach-Object -ThrottleLimit 8 -Parallel {
    Set-Location $_.Folder
    $global:LASTEXITCODE = 0
    $output = Invoke-Expression $_.Command 2>&1 | Out-String
    [pscustomobject]@{ Name = $_.Name; Passed = $LASTEXITCODE -eq 0; Output = $output }
}
# How long loading takes can only be measured when nothing else is running.
Push-Location $PSScriptRoot
$output = uv run pytest -q -m timing 2>&1 | Out-String
$results = @($results) + [pscustomobject]@{ Name = 'Python timing'; Passed = $LASTEXITCODE -eq 0; Output = $output }
Pop-Location
foreach ($result in $results | Sort-Object Name) {
    Write-Host "$($result.Name): $($result.Passed ? 'Passed' : 'Failed')"
    if (-not $result.Passed) { Write-Host $result.Output }
}
if ($results.Passed -contains $false) { exit 1 }
