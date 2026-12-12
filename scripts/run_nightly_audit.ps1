param(
    [string]$RepoRoot = "",
    [string]$AuditDate = ""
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
# Publication hold is enforced at Step 4 (sync_to_drive.ps1) per Invariant 28 / R-38
$startedUtc = [datetime]::UtcNow
Set-Location $RepoRoot

$tz = [System.TimeZoneInfo]::FindSystemTimeZoneById("Eastern Standard Time")
$nowEt = [System.TimeZoneInfo]::ConvertTimeFromUtc((Get-Date).ToUniversalTime(), $tz)

if ([string]::IsNullOrWhiteSpace($AuditDate)) {
    if ($nowEt.Hour -lt 12) {
        $AuditDate = $nowEt.AddDays(-1).ToString("yyyy-MM-dd")
    } else {
        $AuditDate = $nowEt.ToString("yyyy-MM-dd")
    }
}

$reportDir = Join-Path $RepoRoot "data\reports\$AuditDate"
New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
$logFile = Join-Path $reportDir "$AuditDate-nightly-audit.log"

function Write-Log($msg) {
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    "$ts | $msg" | Out-File -FilePath $logFile -Append -Encoding utf8
}

Write-Log "=== Starting Nightly Postgame Audit & Settlement for Slate $AuditDate ==="

$pythonExe = "C:\Users\dasil\AppData\Local\Programs\Python\Python313\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

Write-Log "Step 1: Ingesting final scores, team_game_box, and player_game_passing (daily --with-scoring)..."
Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "daily", "--with-scoring")

Write-Log "Step 2: Settling over-board snapshots for $AuditDate (settle --date $AuditDate)..."
try {
    Invoke-CheckedNative -Executable $pythonExe -Arguments @("-m", "cfb_analytics.cli", "settle", "--date", $AuditDate)
} catch {
    Write-Log "Step 2 notice (no completed games to settle for $AuditDate): $_"
}

Write-Log "Step 3: Running Master Pipeline V2.0 Nightly Postgame Audit Engine (run_nightly_audit.py --date $AuditDate)..."
Invoke-CheckedNative -Executable $pythonExe -Arguments @("scripts\run_nightly_audit.py", "--date", $AuditDate)

$auditLoggerPy = "C:\Users\dasil\Dev\GitHub\outlier\scripts\analysis_audit_logger.py"
if (Test-Path -LiteralPath $auditLoggerPy) {
    Write-Log "Step 3b: Auditing logged NCAA reports in analysis_audit_log.jsonl for $AuditDate..."
    Invoke-CheckedNative -Executable $pythonExe -Arguments @($auditLoggerPy, "audit", "--date", $AuditDate, "--sport", "NCAA")
}

Write-Log "Step 4: Syncing audit digest to Google Drive..."
try {
    Invoke-CheckedNative -Executable "powershell.exe" -Arguments @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $RepoRoot "scripts/sync_to_drive.ps1"), "-RepoRoot", $RepoRoot, "-SlateDate", $AuditDate, "-RunStartedUtc", $startedUtc.ToString("o"))
} catch {
    Write-Log "Step 4 Drive publication withheld per publication hold: $_"
}

Write-Log "=== Completed Nightly Postgame Audit & Settlement for Slate $AuditDate ==="
