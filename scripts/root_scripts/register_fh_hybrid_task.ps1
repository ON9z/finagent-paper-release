# 注册 FinAgent_FHHybrid 计划任务 — fund_holdings 混合型全量回补自动续跑
# 用法: powershell -ExecutionPolicy Bypass -File register_fh_hybrid_task.ps1
# 设计: 每 3h 触发 launch_fh_hybrid.py(每批 400 只 ≈3h), 回补脚本内 PID 锁防并发双跑;
#   StartWhenAvailable = 关机/休眠错过则下次开机补跑, 不主动 wake 电脑(回补非时间敏感);
#   回补收满 9573 后 launch 自然 no-op(待补 0 只), 重复触发无害, 5 天后 repetition 自动到期。
# 注意: 本 .ps1 须 UTF-8 带 BOM(否则 PowerShell 按 GBK 读, 「混合型」乱码)。

$ErrorActionPreference = "Stop"

$Python = "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
$Repo   = "C:/Users/<USER>\finagent"
$Task   = "FinAgent_FHHybrid"

$Action  = New-ScheduledTaskAction -Execute $Python `
           -Argument "-X utf8 launch_fh_hybrid.py --limit 400 --resume --types 混合型 --no-wait" `
           -WorkingDirectory $Repo

# 立即起跑(3 分钟后), 之后每 3h 重复, 持续 5 天(回补约 2 天收满, 余量 no-op)
$Trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(3) `
           -RepetitionInterval (New-TimeSpan -Hours 3) `
           -RepetitionDuration (New-TimeSpan -Days 5)

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 4)

Register-ScheduledTask -TaskName $Task -Action $Action -Trigger $Trigger -Settings $Settings -Force

$t = Get-ScheduledTask -TaskName $Task
Write-Host ("registered: " + $t.TaskName + " state=" + $t.State)
