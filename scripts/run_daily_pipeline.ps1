param(
    [string]$RepoRoot = "",
    [int]$WindowDays = 4
)

$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    if (-not [string]::IsNullOrWhiteSpace($PSScriptRoot)) {
        $RepoRoot = Split-Path -Parent $PSScriptRoot
    } else {
        $RepoRoot = (Get-Location).Path
    }
}
$scriptDir = if (-not [string]::IsNullOrWhiteSpace($PSScriptRoot)) { $PSScriptRoot } else { Join-Path $RepoRoot 'scripts' }
. (Join-Path $scriptDir "publish_guard.ps1")
Assert-PublicationAllowed $RepoRoot
$startedUtc = [datetime]::UtcNow
if ((Get-PSDrive C).Free -le 20GB) { throw "C: must have more than 20 GB free" }
if (Test-Path -LiteralPath (Join-Path $RepoRoot 'data/cfb.sqlite3-journal')) { throw 'Database transaction lock present' }
Set-Location $RepoRoot

$tz = [System.TimeZoneInfo]::FindSystemTimeZoneById("Eastern Standard Time")
$nowEt = [System.TimeZoneInfo]::ConvertTimeFromUtc((Get-Date).ToUniversalTime(), $tz)
$todayStr = $nowEt.ToString("yyyy-MM-dd")
$yesterdayStr = $nowEt.AddDays(-1).ToString("yyyy-MM-dd")
$tomorrowStr = $nowEt.AddDays(1).ToString("yyyy-MM-dd")

$reportDir = Join-Path $RepoRoot "data\reports\$todayStr"
New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
$logFile = Join-Path $reportDir "$todayStr-scheduled-run.log"

function Write-Log($msg) {
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    "$ts | $msg" | Out-File -FilePath $logFile -Append -Encoding utf8
}

function Get-CfbGameCount([string]$DbPath, [string]$SlateDate) {
    if (-not (Test-Path -LiteralPath $DbPath)) { return 0 }
    try {
        $out = & $pythonExe -c "import sqlite3, sys; c=sqlite3.connect(sys.argv[1]); print(c.execute('SELECT COUNT(*) FROM games WHERE football_date=?', (sys.argv[2],)).fetchone()[0])" $DbPath $SlateDate
        if ($LASTEXITCODE -eq 0 -and ($out | Out-String).Trim() -match '^\d+$') { return [int](($out | Out-String).Trim()) }
    } catch {}
    return 0
}

# Runs one step and stops the whole run on a non-zero exit code, so a failed
# fetch (e.g. Outlier HTTP 403) never flows into the board, sims, or Drive sync.
Write-Log "=== Starting NCAA Football Master Pipeline V2.0 Daily Run ($todayStr) ==="

$pythonExe = "C:\Users\dasil\AppData\Local\Programs\Python\Python313\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "doctor")
Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "schedule")

Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "daily", "--with-props", "--with-scoring")

Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "settle", "--date", $yesterdayStr)

$dbPath = Join-Path $RepoRoot "data\cfb.sqlite3"
$targetStr = $todayStr
$todayCount = Get-CfbGameCount -DbPath $dbPath -SlateDate $todayStr
if ($todayCount -eq 0) {
    $targetStr = $tomorrowStr
    Write-Log "No CFB games scheduled for $todayStr; falling back to next day's slate ($targetStr)."
}
$targetReportDir = Join-Path $RepoRoot "data\reports\$targetStr"
New-Item -ItemType Directory -Force -Path $targetReportDir | Out-Null

Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "board", "--date", $targetStr, "--with-reasoning") -OutputPath (Join-Path $targetReportDir "$targetStr-board-reasoning.txt")
Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "mispriced", "--date", $targetStr, "--min-edge", "0.01") -OutputPath (Join-Path $targetReportDir "$targetStr-mispriced.txt")
Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "over-board", "--date", $targetStr) -OutputPath (Join-Path $targetReportDir "$targetStr-over-board-preview.txt")

Invoke-CheckedNative -Executable $pythonExe -Arguments @("scripts\run_master_v2_pipeline.py", "--date", $targetStr, "--window-days", $WindowDays)

Assert-CfbSimulation (Join-Path $targetReportDir "$targetStr-master-v2-sim.json") $targetStr $startedUtc

$targetCount = Get-CfbGameCount -DbPath $dbPath -SlateDate $targetStr
if ($targetCount -gt 0) {
    Invoke-CheckedNative -Executable "powershell.exe" -Arguments @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $RepoRoot "scripts/sync_to_drive.ps1"), "-RepoRoot", $RepoRoot, "-SlateDate", $targetStr, "-RunStartedUtc", $startedUtc.ToString("o"))
} else {
    Write-Log "No CFB games scheduled for $targetStr either; skipping Drive sync."
}

Write-Log "=== Completed NCAA Football Master Pipeline V2.0 Daily Run ($todayStr, slate=$targetStr) ==="
exit 0
