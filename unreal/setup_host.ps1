#Requires -Version 7
<#
.SYNOPSIS
Set up a new Windows host, so that it can build our game and check it.

.DESCRIPTION
    pwsh -File unreal/setup_host.ps1

It installs what README.md asks for, apart from Unreal: Rust, the Microsoft C++ compiler, the
Windows SDK, the .NET Framework SDK and the Epic Games Launcher. Whatever is there already stays as
it is, so it can run as often as you like. Somebody has to log in at Epic afterwards, and choose
Unreal in the launcher, because only a person may do that.

It never formats, erases or removes a disk. The fast disk of a leased host needs that, so
fast_disk.ps1 does it, and only there. Git and uv have to be there before.

.PARAMETER Data
The disk that stays when the host is thrown away or changed: Rust, the caches of Cargo and uv, and
Unreal go there.
#>
param([string]$Data = 'D:')

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# The bar that shows how far a download is makes it many times slower.
$ProgressPreference = 'SilentlyContinue'

function Stop-Setup([string]$Why) {
    Write-Output $Why
    exit 1
}

if (-not (Test-Path "$Data\")) { Stop-Setup "There is no disk $Data. Nothing was changed." }

$Repository = Split-Path $PSScriptRoot
$Downloads = Join-Path $Data 'downloads'

# Unreal 5.9 refuses the compiler from 14.50.0 to 14.50.35722.
$OldestCompiler = [version]'14.50.35723'
$Components = @(
    'Microsoft.VisualStudio.Workload.VCTools'
    # Two compilers. Unreal 5.9 does not support the newest one yet, and takes the one with a number.
    # Rust finds the linker of Microsoft only when the newest one is there. Without it, Rust can
    # start a program of Git that is called `link` too, and stops with an error that does not help.
    'Microsoft.VisualStudio.Component.VC.14.50.18.0.x86.x64'
    'Microsoft.VisualStudio.Component.VC.Tools.x86.x64'
    'Microsoft.VisualStudio.Component.Windows11SDK.26100'
    'Microsoft.Net.Component.4.8.1.SDK'
    'Microsoft.Net.Component.4.8.1.TargetingPack'
)

function Show-Host {
    # The model tells the fast disk inside of the host from those that stay. Its number does not,
    # because Windows can count the disks in another order after the next start.
    Get-Disk | Sort-Object Number | ForEach-Object {
        # A new disk has no partitions, and most partitions of Windows have no letter.
        $letters = Get-Partition -DiskNumber $_.Number -ErrorAction SilentlyContinue |
            Where-Object DriveLetter | ForEach-Object DriveLetter
        $size = [math]::Round($_.Size / 1GB)
        Write-Output "Disk $($_.Number): $($_.FriendlyName), $size GiB, letters: $($letters -join ' ')"
    }
    Get-Volume | Where-Object DriveLetter | Sort-Object DriveLetter | ForEach-Object {
        Write-Output "Free on $($_.DriveLetter): $([math]::Round($_.SizeRemaining / 1GB)) GiB"
    }
    if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
        Write-Output "Graphics: $(nvidia-smi --query-gpu=name,driver_version --format=csv,noheader)"
    } else {
        Write-Output 'Graphics: No driver of NVIDIA is installed.'
    }
}

function Set-ForUser([string]$Name, [string]$Value) {
    # The first line is for every program that starts later, and the second one for this script.
    [Environment]::SetEnvironmentVariable($Name, $Value, 'User')
    Set-Item "Env:$Name" $Value
}

function Install-Rust {
    Set-ForUser 'RUSTUP_HOME' (Join-Path $Data 'rust\rustup')
    Set-ForUser 'CARGO_HOME' (Join-Path $Data 'rust\cargo')
    $programs = Join-Path $env:CARGO_HOME 'bin'
    if (-not (Test-Path (Join-Path $programs 'rustup.exe'))) {
        $from = 'https://static.rust-lang.org/rustup/dist/x86_64-pc-windows-msvc/rustup-init.exe'
        $installer = Join-Path $Downloads 'rustup-init.exe'
        Invoke-WebRequest $from -OutFile $installer
        Invoke-WebRequest "$from.sha256" -OutFile "$installer.sha256"
        $expected = (Get-Content "$installer.sha256" -Raw).Split()[0]
        if ((Get-FileHash $installer).Hash -ne $expected) {
            Stop-Setup 'The installer of Rust is not the one that its makers have published.'
        }
        # No version here, because rust-toolchain.toml has it.
        & $installer -y --quiet --default-toolchain none
        if ($LASTEXITCODE) { Stop-Setup "The installer of Rust ended with $LASTEXITCODE." }
    }
    $env:PATH = "$programs;$env:PATH"
    Push-Location $Repository
    try {
        rustup toolchain install
        if ($LASTEXITCODE) { Stop-Setup "rustup ended with $LASTEXITCODE." }
        Write-Output "Rust: $(rustc --version)"
    } finally {
        Pop-Location
    }
}

function Find-BuildTool {
    # The folder of the Build Tools that have everything in the list, or nothing
    $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (Test-Path $vswhere) {
        & $vswhere -products * -version '[18.0,19.0)' -requires $Components -property installationPath
    }
}

function Install-Compiler {
    if (-not (Find-BuildTool)) {
        $installer = Join-Path $Downloads 'vs_buildtools.exe'
        Invoke-WebRequest 'https://aka.ms/vs/18/stable/vs_buildtools.exe' -OutFile $installer
        $signature = Get-AuthenticodeSignature $installer
        if ($signature.Status -ne 'Valid' -or
            $signature.SignerCertificate.Subject -notlike 'CN=Microsoft Corporation,*') {
            Stop-Setup 'The installer of the Build Tools is not signed by Microsoft.'
        }
        $options = @('--quiet', '--wait', '--norestart', '--nocache')
        $options += $Components | ForEach-Object { '--add', $_ }
        $done = Start-Process $installer $options -Wait -PassThru
        # 3010 means that all is well, and that Windows wants to start again at some point.
        if ($done.ExitCode -notin 0, 3010) {
            Stop-Setup "The installer of the Build Tools ended with $($done.ExitCode). Its logs are in $env:TEMP."
        }
        if ($done.ExitCode -eq 3010) { Write-Output 'Windows wants to be started again.' }
    }
    $folder = Find-BuildTool
    if (-not $folder) { Stop-Setup 'The Build Tools are not complete.' }
    # The name of its folder has a version too, but not always that of the compiler: 14.50.35741 is in
    # a folder called 14.50.35717, which Unreal would refuse.
    $compilers = @(Get-Item "$folder\VC\Tools\MSVC\*\bin\Hostx64\x64\cl.exe" |
            ForEach-Object { $_.VersionInfo.ProductVersionRaw })
    $usable = $compilers | Where-Object { $_ -ge $OldestCompiler -and $_.Minor -eq 50 }
    Write-Output "Compilers: $($compilers -join ', ')"
    if (-not $usable) { Stop-Setup "Unreal needs a compiler 14.50 from $OldestCompiler on." }
}

function Install-Launcher {
    winget list --id EpicGames.EpicGamesLauncher --exact --source winget --accept-source-agreements --disable-interactivity | Out-Null
    if ($LASTEXITCODE) {
        winget install --id EpicGames.EpicGamesLauncher --exact --source winget --silent --accept-source-agreements --accept-package-agreements --disable-interactivity
        if ($LASTEXITCODE) { Stop-Setup "winget ended with $LASTEXITCODE." }
    }
    Write-Output 'The Epic Games Launcher is installed.'
}

foreach ($program in 'git', 'uv', 'winget') {
    if (-not (Get-Command $program -ErrorAction SilentlyContinue)) {
        Stop-Setup "$program is missing."
    }
}

Show-Host
New-Item $Downloads -ItemType Directory -Force | Out-Null
# uv copies packages from its cache into a project. It would rather link to them, which does not work
# from one disk to another.
Set-ForUser 'UV_CACHE_DIR' (Join-Path $Data 'uv-cache')
Set-ForUser 'UV_LINK_MODE' 'copy'
Install-Rust
Install-Compiler
Install-Launcher
Write-Output "On a leased host, run unreal/fast_disk.ps1 -AtEveryStart too."
Write-Output "Next, a person logs in at Epic in the launcher, and installs Unreal Engine 5.9 in $Data\Epic."
