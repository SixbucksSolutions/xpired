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

When a host has no such disk, the folder is an ordinary one on the data disk. So nobody has to know
which of the two it is, and it only takes longer.

A mistake here could delete the installed Unreal. So this formats a disk only when its model is the
one of the disks inside of a host, and when there is nothing on it at all, not even a table of its
partitions.

.PARAMETER Data
The disk that stays when the host stops. The folder is on it.

.PARAMETER AtEveryStart
Also let Windows run this at every start, and tell Unreal to keep its cache in the folder.
#>
param([string]$Data = 'D:', [switch]$AtEveryStart)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Stop-Setup([string]$Why) {
    Write-Output $Why
    exit 1
}

if (-not (Test-Path "$Data\")) { Stop-Setup "There is no disk $Data. Nothing was changed." }

$Folder = Join-Path $Data 'fast'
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
        Stop-Setup "Something is on disk $($Disk.Number), and it is not from here. Nothing was changed."
    }
    $Disk | Initialize-Disk -PartitionStyle GPT
    $partition = New-Partition -DiskNumber $Disk.Number -UseMaximumSize
    $partition | Format-Volume -FileSystem NTFS -NewFileSystemLabel $Label | Out-Null
    return $partition
}

function Remove-OldLink {
    # After a stop, the folder still points to the disk that is gone. This deletes only the pointer,
    # and Windows refuses when it is an ordinary folder with something in it.
    $there = Get-Item $Folder -Force -ErrorAction SilentlyContinue
    if ($there -and ($there.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        [IO.Directory]::Delete($Folder)
    }
}

if ($AtEveryStart) {
    # Windows runs a copy, because the one in a worktree goes away with it.
    $copy = Join-Path $Data 'host\fast_disk.ps1'
    New-Item (Split-Path $copy) -ItemType Directory -Force | Out-Null
    Copy-Item $PSCommandPath $copy
    $pwsh = (Get-Command pwsh).Source
    $action = New-ScheduledTaskAction -Execute $pwsh -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$copy`" -Data $Data"
    $trigger = New-ScheduledTaskTrigger -AtStartup
    Register-ScheduledTask $TaskName -Action $action -Trigger $trigger -User 'SYSTEM' -RunLevel Highest -Force | Out-Null
    Write-Output "Windows runs $copy at every start."
    # Unreal reads this name, hyphen included, and programs that run already do not see it.
    $cache = Join-Path $Folder 'unreal-cache'
    [Environment]::SetEnvironmentVariable('UE-LocalDataCachePath', $cache, 'User')
    Write-Output "Unreal keeps its cache in $cache."
}

# A large host has several of them, and one is enough for us.
$disk = Get-Disk | Where-Object { $_.FriendlyName -like $Model -and -not $_.IsBoot -and -not $_.IsSystem } |
    Sort-Object Number | Select-Object -First 1
if (-not $disk) {
    Remove-OldLink
    New-Item $Folder -ItemType Directory -Force | Out-Null
    Write-Output "This host has no fast disk, so $Folder is on the data disk."
    exit 0
}

$partition = Get-FastPartition $disk
if ($partition -and $partition.AccessPaths -contains "$Folder\") {
    Write-Output "$Folder is on the fast disk already."
    exit 0
}
# Before the disk is changed, because the folder could be one that somebody uses.
Remove-OldLink
New-Item $Folder -ItemType Directory -Force | Out-Null
if (Get-ChildItem $Folder -Force) { Stop-Setup "There is something in $Folder. Nothing was changed." }
if (-not $partition) { $partition = New-FastPartition $disk }
$partition | Add-PartitionAccessPath -AccessPath $Folder
# Everybody who works on the host may write there, and not only an administrator.
icacls $Folder /grant '*S-1-5-32-545:(OI)(CI)M' /Q | Out-Null
Write-Output "$Folder is on the fast disk, $([math]::Round($disk.Size / 1GB)) GiB."
