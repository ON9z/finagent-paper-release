# Re-register FinAgent_Backup so it wakes the PC from sleep to run.
#
# WHY: the existing task has WakeToRun=False + StartWhenAvailable=False, so when
#      the PC was asleep at 15:30, Backup was skipped entirely (missed 08-19/08-20).
#      This adds wake-from-sleep + run-when-missed + battery flags.
#
# REQUIRES ADMIN (elevated). Keep this file pure ASCII (PowerShell 5.1 reads
# .ps1 without BOM as ANSI/GBK, so UTF-8 Chinese here would garble).
#
# Run from an ELEVATED PowerShell:
#   powershell -ExecutionPolicy Bypass -File C:/Users/<USER>\finagent\fix_backup_task.ps1

$ErrorActionPreference = "Stop"

$TaskName = "FinAgent_Backup"
$BatPath  = "C:/Users/<USER>\finagent\backup_task.bat"
$WorkDir  = "C:/Users/<USER>\finagent"
$At       = "15:30"
$User     = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

# 1) Remove the old task (WakeToRun=False) before re-registering
if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host ("[OK] removed old " + $TaskName)
}

# 2) Build the task: Daily 15:30, wakes from sleep, runs if a run was missed,
#    and tolerates running on battery.
$action    = New-ScheduledTaskAction -Execute "cmd.exe" -Argument ('/c "' + $BatPath + '"') -WorkingDirectory $WorkDir
$trigger   = New-ScheduledTaskTrigger -Daily -At $At
$settings  = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    # NOTE (2026-09-25): this used to be -Hours 2. The LIVE task is currently PT12H,
    #   i.e. someone raised it outside this script -- which means re-running this file
    #   would have silently LOWERED it back to 2h and revived the very failure this
    #   file was written to fix. Evidence for needing more than 2h: the weekly full
    #   backup copies market_data.db, measured 4h11m on 09-21, and at a 2h limit the
    #   task was killed mid-copy at 17:30 (LastTaskResult=267014 = SCHED_S_TASK_TERMINATED).
    #   Keep this value in sync with the live task. Changing the live task itself
    #   requires an ELEVATED shell (Set-ScheduledTask is denied otherwise) -- see the
    #   memory note on task-scheduler elevation.
    -ExecutionTimeLimit (New-TimeSpan -Hours 12) `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 15)
$principal = New-ScheduledTaskPrincipal -UserId $User -LogonType Interactive -RunLevel Limited

# 3) Register
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal `
    -Description "FinAgent daily backup 15:30 (WakeToRun: runs even from sleep)"

Write-Host ("[OK] " + $TaskName + " re-registered with WakeToRun + StartWhenAvailable")

# 4) Verify the new flags
(Get-ScheduledTask -TaskName $TaskName).Settings | Select-Object WakeToRun,StartWhenAvailable,AllowStartIfOnBatteries,DontStopIfGoingOnBatteries | Format-List
