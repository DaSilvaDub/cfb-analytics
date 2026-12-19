$ErrorActionPreference = 'Stop'

function Assert-PublicationAllowed([string]$Root) {
    $holds = @((Join-Path $Root 'docs/remediation/publication_hold.json'),
        'C:/Users/dasil/outlier-quarantine/2026-11-05/publication_hold.json')
    foreach ($path in $holds) {
        if (Test-Path -LiteralPath $path) {
            $hold = Get-Content -Raw -LiteralPath $path | ConvertFrom-Json
            if ($hold.active -isnot [bool]) { throw "Invalid publication hold: $path" }
            if ($hold.active) { throw "Publication withheld: $($hold.reason) [$path]" }
        }
    }
}

function Invoke-CheckedNative {
    param([string]$Executable, [string[]]$Arguments, [string]$OutputPath = '')
    # Process redirection avoids PowerShell 5.1 treating native stderr logging as
    # a terminating NativeCommandError, while all PowerShell errors remain Stop.
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $Executable
    $info.WorkingDirectory = (Get-Location).ProviderPath
    $quoted = foreach ($arg in $Arguments) {
        '"' + ([regex]::Replace([regex]::Replace($arg, '(\\*)"', '$1$1\"'), '(\\+)$', '$1$1')) + '"'
    }
    $info.Arguments = $quoted -join ' '
    $info.UseShellExecute = $false
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.CreateNoWindow = $true
    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $info
    try {
        if (-not $process.Start()) { throw "Could not start $Executable" }
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        $process.WaitForExit()
        $out = $stdout.Result
        $err = $stderr.Result
        if ($process.ExitCode -ne 0) { throw "$Executable exited $($process.ExitCode): $err $out" }
        if (($err + "`n" + $out) -match '(?i)(HTTP\s*403|ENOSPC|Errno\s*28|database is locked|database.*malformed|slate.date.mismatch|\b0 (?:matches|matched games)\b)') {
            throw "Producer reported fatal health failure: $err $out"
        }
        if ($OutputPath) { $out | Set-Content -LiteralPath $OutputPath -Encoding UTF8 }
        else { Write-Output $out }
        if ($err) { [Console]::Error.WriteLine($err) }
    }
    finally { $process.Dispose() }
}

# Read-only canonical schedule count. Zero is valid only when the schedule has
# games in the surrounding week, matching the existing settlement off-day rule.
function Get-CfbGameCount([string]$DbPath, [string]$SlateDate, [string]$PythonExe) {
    if (-not (Test-Path -LiteralPath $DbPath -PathType Leaf)) { throw "Missing schedule database: $DbPath" }
    $query = "import sqlite3,sys; from pathlib import Path; from cfb_analytics.backtest.settle import is_off_day; c=sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+'?mode=ro',uri=True); c.row_factory=sqlite3.Row; n=c.execute('SELECT COUNT(*) FROM games WHERE football_date=?',(sys.argv[2],)).fetchone()[0]; print(n) if n or is_off_day(c,sys.argv[2]) else sys.exit('Schedule coverage unavailable')"
    $count = & $PythonExe -c $query $DbPath $SlateDate
    if ($LASTEXITCODE -ne 0 -or ($count | Out-String).Trim() -notmatch '^\d+$') { throw "Could not verify schedule count for $SlateDate" }
    return [int](($count | Out-String).Trim())
}

# Require a successful provider response as well as canonical DB coverage before
# publishing an empty slate. A blank, unparseable, or inconsistent feed is unknown.
function Assert-CfbEmptySchedule([string]$ScheduleText, [string]$Date) {
    if ($ScheduleText -match '(?im)events skipped: unparseable schema') { throw 'Schedule has unparseable events' }
    $header = [regex]::Match($ScheduleText, '(?m)^\s*(\d+) scheduled events across (\d+) slate dates\s*$')
    if (-not $header.Success -or [int]$header.Groups[1].Value -eq 0) { throw 'Schedule feed has no verified event coverage' }
    $dates = [regex]::Matches($ScheduleText, '(?m)^\s*(\d{4}-\d{2}-\d{2})\s+\w{3}\s+(\d+)\s*$')
    $count = 0
    $nearby = $false
    foreach ($item in $dates) {
        $count += [int]$item.Groups[2].Value
        $eventDate = $item.Groups[1].Value
        if ($eventDate -eq $Date) { throw "Schedule feed lists games for $Date despite empty canonical store" }
        if ([Math]::Abs(([datetime]$eventDate - [datetime]$Date).TotalDays) -le 7) { $nearby = $true }
    }
    if (-not $nearby -or $dates.Count -ne [int]$header.Groups[2].Value -or $count -ne [int]$header.Groups[1].Value) { throw 'Incomplete nearby schedule coverage' }
}

function Write-CfbNoSlateReceipt([string]$Root, [string]$Date, [string]$Producer, [datetime]$StartedUtc) {
    $receipt = [ordered]@{
        slate_date = $Date
        status = 'empty_slate'
        games = 0
        actionable_rows = 0
        schedule_source = 'canonical stored schedule corroborated by current provider schedule, surrounding-week coverage verified'
        producer = $Producer
        run_started_utc = $StartedUtc.ToUniversalTime().ToString('o')
        generated_utc = [datetime]::UtcNow.ToString('o')
    } | ConvertTo-Json
    $name = "$Date-slate-coverage.json"
    $reportDir = Join-Path $Root "data/reports/$Date"
    New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
    $source = Join-Path $reportDir $name
    $receipt | Set-Content -LiteralPath $source -Encoding UTF8
    $desktop = Join-Path $env:USERPROFILE 'Desktop/Today/Fresh_Data/NCAA/02_Full_Pipeline'
    if (Test-Path -LiteralPath $desktop -PathType Container) {
        $dest = Join-Path $desktop $name
        Copy-Item -LiteralPath $source -Destination $dest -Force -ErrorAction Stop
        if ((Get-FileHash -LiteralPath $dest).Hash -ne (Get-FileHash -LiteralPath $source).Hash) { throw "Schedule receipt hash mismatch: $dest" }
    }
}
function Assert-CfbSimulation([string]$Path, [string]$Date, [datetime]$StartedUtc) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Missing simulation: $Path" }
    $sim = Get-Content -Raw -LiteralPath $Path | ConvertFrom-Json
    if ($sim.base_date -ne $Date) { throw 'Simulation slate-date mismatch' }
    if (-not $sim.generated_utc -or ([datetime]$sim.generated_utc).ToUniversalTime() -lt $StartedUtc.ToUniversalTime()) { throw 'Stale simulation' }
    if (@($sim.games).Count -eq 0) { throw '0 matched games in simulation' }
    $matched = @($sim.games | Where-Object { $_.football_date -eq $Date })
    if ($matched.Count -eq 0) {
        $windowMatched = @($sim.games | Where-Object { $_.football_date -in $sim.target_dates })
        if ($windowMatched.Count -eq 0) { throw '0 matched games for requested slate date or forward window' }
    }
    foreach ($game in $sim.games) { if (-not $game.football_date) { throw 'Simulation game lacks slate identity' } }
}

function Assert-CfbCsv([string]$Path, [string]$Date, [datetime]$StartedUtc) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Missing export: $Path" }
    if ((Get-Item -LiteralPath $Path).LastWriteTimeUtc -lt $StartedUtc.ToUniversalTime()) { throw 'Stale export' }
    $rows = @(Import-Csv -LiteralPath $Path)
    if ($rows.Count -eq 0) { throw '0 matches in export' }
    foreach ($row in $rows) {
        if (-not $row.kickoff_et -or $row.kickoff_utc -notmatch 'T\d{2}:\d{2}.*(?:Z|[+-]\d{2}:\d{2})$') { throw 'Export lacks offset-bearing kickoff timestamp' }
        $rowDateEt = [System.TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([datetimeoffset]$row.kickoff_utc, 'Eastern Standard Time').ToString('yyyy-MM-dd')
        if ($rowDateEt -ne $Date) { throw 'Export slate-date mismatch' }
        if (-not $row.game_id -or $row.game_id -notmatch '^cfbd:') { throw 'Export lacks canonical game identity' }
    }
}
