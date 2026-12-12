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
. (Join-Path $scriptDir 'publish_guard.ps1')
Assert-PublicationAllowed $RepoRoot
$startedUtc = [datetime]::UtcNow
Set-Location $RepoRoot

$tz = [System.TimeZoneInfo]::FindSystemTimeZoneById("Eastern Standard Time")
$nowEt = [System.TimeZoneInfo]::ConvertTimeFromUtc((Get-Date).ToUniversalTime(), $tz)
$todayStr = $nowEt.ToString("yyyy-MM-dd")
$tomorrowStr = $nowEt.AddDays(1).ToString("yyyy-MM-dd")
$stampHHMM = $nowEt.ToString("HHmm")

$reportDir = Join-Path $RepoRoot "data\reports\$todayStr"
$snapDir = Join-Path $reportDir "snapshots"
New-Item -ItemType Directory -Force -Path $snapDir | Out-Null
$logFile = Join-Path $reportDir "$todayStr-pack-refresh.log"

function Write-Log($msg) {
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    "$ts | [$stampHHMM] $msg" | Out-File -FilePath $logFile -Append -Encoding utf8
}

function Get-CfbGameCount([string]$DbPath, [string]$SlateDate) {
    if (-not (Test-Path -LiteralPath $DbPath)) { return 0 }
    try {
        $out = & $pythonExe -c "import sqlite3, sys; c=sqlite3.connect(sys.argv[1]); print(c.execute('SELECT COUNT(*) FROM games WHERE football_date=?', (sys.argv[2],)).fetchone()[0])" $DbPath $SlateDate
        if ($LASTEXITCODE -eq 0 -and ($out | Out-String).Trim() -match '^\d+$') { return [int](($out | Out-String).Trim()) }
    } catch {}
    return 0
}

# Runs one step and stops the whole refresh on a non-zero exit code, so a failed
# ingest (e.g. Outlier HTTP 403) never flows into the board, sims, or Drive sync.
Write-Log "=== Starting Intraday CFB Pack Refresh ($todayStr @ $stampHHMM ET) ==="

$pythonExe = "C:\Users\dasil\AppData\Local\Programs\Python\Python313\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "daily", "--with-props")

$dbPath = Join-Path $RepoRoot "data\cfb.sqlite3"
$targetStr = $todayStr
$todayCount = Get-CfbGameCount -DbPath $dbPath -SlateDate $todayStr
if ($todayCount -eq 0) {
    $targetStr = $tomorrowStr
    Write-Log "No CFB games scheduled for $todayStr; falling back to next day's slate ($targetStr)."
}
$targetReportDir = Join-Path $RepoRoot "data\reports\$targetStr"
$targetSnapDir = Join-Path $targetReportDir "snapshots"
New-Item -ItemType Directory -Force -Path $targetSnapDir | Out-Null

$boardPath = Join-Path $targetReportDir "$targetStr-board-reasoning.txt"
$mispricedPath = Join-Path $targetReportDir "$targetStr-mispriced.txt"
$overBoardPath = Join-Path $targetReportDir "$targetStr-over-board-preview.txt"

Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "board", "--date", $targetStr, "--with-reasoning") -OutputPath $boardPath
Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "mispriced", "--date", $targetStr, "--min-edge", "0.01") -OutputPath $mispricedPath
Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "over-board", "--date", $targetStr) -OutputPath $overBoardPath

Invoke-CheckedNative -Executable $pythonExe -Arguments @("scripts\run_master_v2_pipeline.py", "--date", $targetStr, "--window-days", $WindowDays)

# Archive timestamped snapshots so intraday line/prop movement can be diffed against 04:00 AM.
# -ErrorAction Stop: a failed snapshot copy ends the script with exit 1 instead of being skipped.
$simJsonPath = Join-Path $targetReportDir "$targetStr-master-v2-sim.json"
$slateTxtPath = Join-Path $targetReportDir "$targetStr-slate.txt"

if (Test-Path $simJsonPath) {
    Copy-Item -Path $simJsonPath -Destination (Join-Path $targetSnapDir "$stampHHMM-master-v2-sim.json") -Force -ErrorAction Stop
}
if (Test-Path $slateTxtPath) {
    Copy-Item -Path $slateTxtPath -Destination (Join-Path $targetSnapDir "$stampHHMM-slate.txt") -Force -ErrorAction Stop
}
if (Test-Path $overBoardPath) {
    Copy-Item -Path $overBoardPath -Destination (Join-Path $targetSnapDir "$stampHHMM-over-board-preview.txt") -Force -ErrorAction Stop
}

$targetCount = Get-CfbGameCount -DbPath $dbPath -SlateDate $targetStr
if ($targetCount -gt 0) {
    Invoke-CheckedNative -Executable "powershell.exe" -Arguments @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $RepoRoot "scripts/sync_to_drive.ps1"), "-RepoRoot", $RepoRoot, "-SlateDate", $targetStr, "-RunStartedUtc", $startedUtc.ToString("o"))
} else {
    Write-Log "No CFB games scheduled for $targetStr either; skipping Drive sync."
}

Write-Log "=== Completed Intraday CFB Pack Refresh ($todayStr @ $stampHHMM ET, slate=$targetStr) ==="
exit 0
