# Register FinAgent_MairuiZTGC -- daily mairui limitup-pool pull (ALTERNATE PATH).
#
# *** DO NOT RUN THIS UNLESS THE PRIMARY SCHEDULE HAS FAILED. ***
#   Primary = in-process scheduler event `mairui_ztgc` @18:40
#   (src/agent/scheduler.py SCHEDULE + handler in src/web_server.py).
#   Flip criterion: GET /api/health -> events_status.mairui_ztgc is
#   failed/skipped on 2 or more CONSECUTIVE trading days.
#   Running both does NOT double-fetch (the collector's 30-min lock and the
#   already-collected date set both suppress it), but if a real gap backfill is
#   ever needed the two processes can race on the same dates and burn the
#   500/day quota twice -- and a 429 has no Retry-After, so the day is gone.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File register_mairui_task.ps1
#   powershell -ExecutionPolicy Bypass -File register_mairui_task.ps1 -Remove
#
# Design notes (no Chinese text on purpose -- keeps this file encoding-agnostic;
# Chinese rationale lives in docs/evidence-20260919-mairui-liveness.md):
#   - Daily at 18:40, i.e. the same slot the scheduler event uses. Data is T+1
#     finalised, so one run per trading day is exactly right; the collector
#     filters non-trading days itself (0 HTTP requests).
#   - StartWhenAvailable = a missed 18:40 (machine off/asleep) runs on next boot.
#   - WakeToRun is NOT set: this is a record-only observation table, not worth
#     waking the machine for.
#   - ExecutionTimeLimit 30 min: steady state is seconds; a 400-day gap backfill
#     is ~7-10 min. The collector is idempotent and resumable, so a kill at the
#     limit only means "not finished today", never corruption.
#   - Pure ASCII (no BOM needed). Compare backup_task.bat for the GBK incident.

param(
    [switch]$Remove
)

$ErrorActionPreference = "Stop"

$Repo = "C:/Users/<USER>\finagent"
$Bat  = Join-Path $Repo "mairui_task.bat"
$Task = "FinAgent_MairuiZTGC"

if ($Remove) {
    Unregister-ScheduledTask -TaskName $Task -Confirm:$false
    Write-Host ("unregistered: " + $Task)
    exit 0
}

if (-not (Test-Path $Bat)) {
    throw "missing launcher: $Bat"
}

$Action = New-ScheduledTaskAction -Execute $Bat -WorkingDirectory $Repo

$Trigger = New-ScheduledTaskTrigger -Daily -At "18:40"

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName $Task -Action $Action -Trigger $Trigger `
    -Settings $Settings -Force | Out-Null

# Verify (do not trust Register-ScheduledTask's silence)
$t = Get-ScheduledTask -TaskName $Task
Write-Host ("registered: " + $t.TaskName + " state=" + $t.State + " nextrun=" + $t.Triggers[0].StartBoundary)
