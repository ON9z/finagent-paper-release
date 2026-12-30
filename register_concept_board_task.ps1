# 注册 FinAgent_ConceptBoard 计划任务 — 概念板块成分每日慢速回补(每天抓一点)
# 用法: powershell -ExecutionPolicy Bypass -File register_concept_board_task.ps1
# 设计: 每天 23:30 跑 concept_board_daily.bat(小批 20 概念 + 限页 5)
#   chameleon 墙稳定只放行每概念前 ~5 页, 限页避开 p6+ 重试浪费; 小批避免顶墙封 IP。
#   跨 ~19 天覆盖全量 375 概念。全量硬拉不可行(已多轮实测), 只做每天一点。
#   wake=False  不因回补唤醒电脑(回补非时间敏感)
#   start=True  错过 23:30(关机/休眠)后开机补跑

$ErrorActionPreference = "Stop"

$Bat    = "C:/Users/<USER>\finagent\concept_board_daily.bat"
$Task   = "FinAgent_ConceptBoard"

$Action  = New-ScheduledTaskAction -Execute $Bat

# 每天 23:30 (BackfillIdle 22:45 停点之后, NightLearn 已停用)
$Trigger = New-ScheduledTaskTrigger -Daily -At "23:30"

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 4)

Register-ScheduledTask -TaskName $Task -Action $Action -Trigger $Trigger -Settings $Settings -Force

# 复核
$t = Get-ScheduledTask -TaskName $Task
Write-Host ("registered: " + $t.TaskName + " state=" + $t.State + " nextrun=" + $t.Triggers[0].StartBoundary)
