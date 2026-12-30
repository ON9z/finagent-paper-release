# 注册 FinAgent_BackfillIdle 计划任务 — 收盘后空闲时段串行回补
# 用法: powershell -ExecutionPolicy Bypass -File register_backfill_idle_task.ps1
# 设计: 19:30 周一~五 (EveningCollect 18:30 结束后、NightLearn 23:00 前)
#   wake=False  不因回补唤醒电脑(回补非时间敏感, 错过就下次开机补跑)
#   start=True  错过 19:30(关机/休眠)后开机补跑

$ErrorActionPreference = "Stop"

$Python = "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
$Repo   = "C:/Users/<USER>\finagent"
$Task   = "FinAgent_BackfillIdle"

$Action  = New-ScheduledTaskAction -Execute $Python `
           -Argument "backfill_idle.py" `
           -WorkingDirectory $Repo

# 周一~五 19:30
$Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "19:30"

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 5)

Register-ScheduledTask -TaskName $Task -Action $Action -Trigger $Trigger -Settings $Settings -Force

# 复核
$t = Get-ScheduledTask -TaskName $Task
Write-Host ("registered: " + $t.TaskName + " state=" + $t.State + " nextrun=" + $t.Triggers[0].StartBoundary)
