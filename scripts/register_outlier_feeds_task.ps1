<#
.SYNOPSIS
  Register (or remove) a daily Windows scheduled task that records the Outlier feeds.

.DESCRIPTION
  Runs `python -m cfb_analytics.cli capture-outlier-feeds` from the repo each day. CI never
  captures the Outlier feeds (the token lives 24h and refreshing it needs an email code), so
  this local task is what builds the shadow history a later calibration will read.

  The task is quiet when the session has expired (exit 0, one line in the log) and exits 1 when
  the capture itself fails. Output is appended to data\logs\outlier-feeds.log.

  Pick a time AFTER you normally refresh the Outlier session in the `outlier` project. The task
  only runs while you are logged on, and StartWhenAvailable catches a run missed while the
  machine was asleep.

.PARAMETER Time
  Local time of day to run, HH:mm. Default 09:00.

.PARAMETER RepoPath
  The cfb-analytics checkout whose data\cfb.sqlite3 holds the stored slates. Defaults to the
  checkout this script lives in.

.PARAMETER DataDir
  Directory holding cfb.sqlite3 (sets CFB_DATA_DIR for the task). Use this when the code runs
  from a different checkout than the one whose data\ folder holds the stored slates; without
  it the task reads <RepoPath>\data, which is empty in a fresh worktree.

.PARAMETER Python
  Python executable. Default `python` (must have this repo installed: `pip install -e .`).

.PARAMETER Unregister
  Remove the task instead of registering it.

.EXAMPLE
  .\scripts\register_outlier_feeds_task.ps1 -WhatIf
  .\scripts\register_outlier_feeds_task.ps1 -Time 09:30
  .\scripts\register_outlier_feeds_task.ps1 -Unregister
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidatePattern('^([01]\d|2[0-3]):[0-5]\d$')]
    [string]$Time = '09:00',
    [string]$RepoPath = (Split-Path -Parent $PSScriptRoot),
    [string]$DataDir = '',
    [string]$Python = 'python',
    [string]$TaskName = 'cfb-outlier-feeds',
    [switch]$Unregister
)

$ErrorActionPreference = 'Stop'

if ($Unregister) {
    if ($PSCmdlet.ShouldProcess($TaskName, 'Unregister scheduled task')) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Removed scheduled task '$TaskName'."
    }
    return
}

$RepoPath = (Resolve-Path -LiteralPath $RepoPath).Path
if (-not (Test-Path -LiteralPath (Join-Path $RepoPath 'cfb_analytics'))) {
    throw "RepoPath '$RepoPath' does not look like a cfb-analytics checkout."
}

if ($DataDir) {
    $DataDir = (Resolve-Path -LiteralPath $DataDir).Path
    if (-not (Test-Path -LiteralPath (Join-Path $DataDir 'cfb.sqlite3'))) {
        throw "DataDir '$DataDir' has no cfb.sqlite3; point it at the folder that holds the stored slates."
    }
}
$effectiveData = if ($DataDir) { $DataDir } else { Join-Path $RepoPath 'data' }
$logDir = Join-Path $effectiveData 'logs'
$log = Join-Path $logDir 'outlier-feeds.log'
# cmd.exe so stdout and stderr are appended to a log; Task Scheduler discards console output.
$setData = if ($DataDir) { 'set "CFB_DATA_DIR={0}" && ' -f $DataDir } else { '' }
$command = '/c "{0}"{1}" -m cfb_analytics.cli capture-outlier-feeds >> "{2}" 2>&1"' -f $setData, $Python, $log

$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument $command -WorkingDirectory $RepoPath
$trigger = New-ScheduledTaskTrigger -Daily -At $Time
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries

Write-Host "Task      : $TaskName"
Write-Host "Runs      : daily at $Time, only while you are logged on"
Write-Host "Repo      : $RepoPath"
Write-Host "Data      : $effectiveData"
Write-Host "Command   : $Python -m cfb_analytics.cli capture-outlier-feeds"
Write-Host "cmd args  : $command"
Write-Host "Log       : $log"

if ($PSCmdlet.ShouldProcess($TaskName, "Register daily scheduled task at $Time")) {
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
        -Settings $settings -Description 'Record Outlier feeds for NCAAF (shadow only)' -Force | Out-Null
    Write-Host "Registered. Run it now with: Start-ScheduledTask -TaskName '$TaskName'"
}
