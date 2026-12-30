$ErrorActionPreference = "Stop"
$result = "C:/Users/<USER>\finagent\_weekend_task_result.txt"
Set-Content -Path $result -Value "start" -Encoding ASCII

try {
    $action = New-ScheduledTaskAction -Execute "C:/Users/<USER>\finagent\weekend_task.bat" -WorkingDirectory "C:/Users/<USER>\finagent"
    $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday -At 9:00am
    # WakeToRun: laptop uses ModernStandby and is often asleep at 09:00 Sat.
    # StartWhenAvailable alone only catches up AFTER the user powers on, which
    # delays the weekly retrain by days. WakeToRun makes the box wake itself.
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 6)
    Register-ScheduledTask -TaskName "FinAgent_Weekend" -Action $action -Trigger $trigger -Settings $settings -Description "Weekend offline pipeline: full retrain + data health check (non-trading days)" -Force | Out-Null

    $t = Get-ScheduledTask -TaskName "FinAgent_Weekend"
    $info = $t | Get-ScheduledTaskInfo
    # Verify WakeToRun read-back: Set-ScheduledTask can fail silently (non-terminating
    # AccessDenied) and this task file is Administrators-only, so always re-read.
    $line = "OK name=" + $t.TaskName + " state=" + $t.State + " nextrun=" + $info.NextRunTime + " waketorun=" + $t.Settings.WakeToRun
    Add-Content -Path $result -Value $line
} catch {
    Add-Content -Path $result -Value ("FAIL " + $_.Exception.Message)
}
