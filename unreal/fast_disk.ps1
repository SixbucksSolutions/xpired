#Requires -Version 7
#Requires -RunAsAdministrator
<#
.SYNOPSIS
Put the fast disk inside of a leased Windows host at a folder that always has the same name.

.DESCRIPTION
    pwsh -File unreal/fast_disk.ps1
    pwsh -File unreal/fast_disk.ps1 -AtEveryStart

That disk is empty, and has no file system, after every stop of the host. So this has to run after
every start, and with -AtEveryStart Windows does that from now on. Unreal keeps its cache on this
disk. Whatever cannot be made again MUST NOT be there, worktrees included.

The folder is only a link. When a host has no such disk, it leads to an ordinary folder on the data
disk. So nobody has to know which of the two it is, and it only takes longer.

A mistake here could delete the installed Unreal. So this formats a disk only when its model is the
one of the disks inside of a host, and when there is nothing on it at all, not even a table of its
partitions.

Whatever it says is also in C:\ProgramData\xpired\fast_disk.log, because nobody sees what a program
prints while Windows starts.

.PARAMETER Data
The disk that stays when the host stops. The link is on it.

.PARAMETER AtEveryStart
Also let Windows run this at every start, and tell Unreal to keep its cache in the folder.
#>
param([string]$Data = 'D:', [switch]$AtEveryStart)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# On the disk of Windows, so that the log can also say that the data disk is missing
$Place = Join-Path $env:ProgramData 'xpired'
$Log = Join-Path $Place 'fast_disk.log'
New-Item $Place -ItemType Directory -Force | Out-Null

function Write-Line([string]$Text) {
    Write-Output $Text
    Add-Content $Log "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Text"
}

function Stop-Setup([string]$Why) {
    Write-Line $Why
    exit 1
}

# Mistakes that nobody expected belong into the log too.
trap { Stop-Setup "It stopped with an error: $_" }

# While Windows starts, the data disk can come later than this script.
for ($second = 0; $second -lt 60 -and -not (Test-Path "$Data\"); $second++) { Start-Sleep 1 }
if (-not (Test-Path "$Data\")) { Stop-Setup "There is no disk $Data. Nothing was changed." }

$Folder = Join-Path $Data 'fast'
$Slow = Join-Path $Data 'fast-on-data'
$Label = 'xpired-fast'
# The disks that stay are called "Amazon Elastic B". Both names are from a g6.4xlarge.
$Model = '*Amazon EC2 NVMe*'
$TaskName = 'xpired-fast-disk'

function Get-FastPartition($Disk) {
    # The partition that an earlier run has made on this disk, or nothing
    Get-Partition -DiskNumber $Disk.Number -ErrorAction SilentlyContinue |
        Where-Object {
            $_ | Get-Volume -ErrorAction SilentlyContinue | Where-Object FileSystemLabel -EQ $Label
        }
}

function New-FastPartition($Disk) {
    if ($Disk.PartitionStyle -ne 'RAW') {
        Stop-Setup ("Something is on disk $($Disk.Number), or an earlier run was interrupted. Nothing" +
            ' was changed. After a stop and a start of the host, that disk is empty again.')
    }
    $Disk | Initialize-Disk -PartitionStyle GPT
    $partition = New-Partition -DiskNumber $Disk.Number -UseMaximumSize
    $partition | Format-Volume -FileSystem NTFS -NewFileSystemLabel $Label | Out-Null
    return $partition
}

function Remove-OldLink {
    # After a stop, the link leads to a disk that is gone, or Windows has made an ordinary folder of it.
    # A program can have written something into that folder before this script runs. So whatever is in
    # there is only moved aside, or this would fail at every start from then on.
    $there = Get-Item $Folder -Force -ErrorAction SilentlyContinue
    if (-not $there) { return }
    $isLink = $there.Attributes -band [IO.FileAttributes]::ReparsePoint
    if (-not $isLink -and (Get-ChildItem $Folder -Force)) {
        $aside = "$Folder-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
        Move-Item $Folder $aside
        Write-Line "$Folder was an ordinary folder. What was in it is in $aside now, and nobody uses it."
        return
    }
    # This deletes only the link, or an empty folder, and nothing that is behind it.
    [IO.Directory]::Delete($Folder)
}

if ($AtEveryStart) {
    # Windows runs a copy, because the one in a worktree goes away with it.
    $copy = Join-Path $Place 'fast_disk.ps1'
    Copy-Item $PSCommandPath $copy
    $pwsh = (Get-Command pwsh).Source
    $action = New-ScheduledTaskAction -Execute $pwsh -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$copy`" -Data $Data"
    $trigger = New-ScheduledTaskTrigger -AtStartup
    Register-ScheduledTask $TaskName -Action $action -Trigger $trigger -User 'SYSTEM' -RunLevel Highest -Force | Out-Null
    Write-Line "Windows runs $copy at every start."
    # Unreal reads this name, hyphen included, and programs that run already do not see it.
    $cache = Join-Path $Folder 'unreal-cache'
    [Environment]::SetEnvironmentVariable('UE-LocalDataCachePath', $cache, 'User')
    Write-Line "Unreal keeps its cache in $cache."
}

# A large host has several of them, and one is enough for us.
$disk = Get-Disk | Where-Object { $_.FriendlyName -like $Model -and -not $_.IsBoot -and -not $_.IsSystem } |
    Sort-Object Number | Select-Object -First 1
if (-not $disk) {
    Remove-OldLink
    New-Item $Slow -ItemType Directory -Force | Out-Null
    New-Item $Folder -ItemType Junction -Target $Slow | Out-Null
    Write-Line "This host has no fast disk, so $Folder leads to $Slow."
    exit 0
}

$partition = Get-FastPartition $disk
if ($partition -and $partition.AccessPaths -contains "$Folder\") {
    Write-Line "$Folder leads to the fast disk already."
    exit 0
}
if (-not $partition) { $partition = New-FastPartition $disk }
Remove-OldLink
# Windows wants an empty folder, and turns it into the link.
New-Item $Folder -ItemType Directory | Out-Null
$partition | Add-PartitionAccessPath -AccessPath $Folder
# Everybody who works on the host may write there, and not only an administrator.
icacls $Folder /grant '*S-1-5-32-545:(OI)(CI)M' /Q | Out-Null
Write-Line "$Folder leads to the fast disk, $([math]::Round($disk.Size / 1GB)) GiB."
