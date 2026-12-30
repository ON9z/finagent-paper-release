$ErrorActionPreference = "Stop"
$result = "C:/Users/<USER>\finagent\_replay_task_result.txt"
Set-Content -Path $result -Value "start" -Encoding ASCII

try {
    $action = New-ScheduledTaskAction -Execute "C:/Users/<USER>\finagent\replay_task.bat" -WorkingDirectory "C:/Users/<USER>\finagent"
    $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 7:15pm
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
    Register-ScheduledTask -TaskName "FinAgent_Replay" -Action $action -Trigger $trigger -Settings $settings -Description "Daily historical replay: crocodile (post-market) + hunter (intraday) + 3-layer reconciliation" -Force | Out-Null

    $t = Get-ScheduledTask -TaskName "FinAgent_Replay"
    $info = $t | Get-ScheduledTaskInfo
    $line = "OK name=" + $t.TaskName + " state=" + $t.State + " nextrun=" + $info.NextRunTime
    Add-Content -Path $result -Value $line
} catch {
    Add-Content -Path $result -Value ("FAIL " + $_.Exception.Message)
}
