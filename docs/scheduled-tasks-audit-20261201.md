# 计划任务审计（2026-12-01）

范围：`Get-ScheduledTask` 中 TaskName 以 `FinAgent` 开头的全部任务（审计时 206 个：Ready 121 / Running 5 / Disabled 80；删除 5 个僵尸后为 201 个：Ready 116 / Running 5 / Disabled 80）。
方式：PowerShell 只读查询（`Get-ScheduledTask` / `Get-ScheduledTaskInfo`），修改仅通过 `Set-ScheduledTask -Settings` 改三项设置；不删除、不禁用任何任务。

## 已修复（14 个活动任务）

问题：这些任务在笔记本上带 `DisallowStartIfOnBatteries=true`（电池上不跑）且多数 `StartWhenAvailable=false`（错过不补跑）；日志归档任务还缺补跑。全部改为 `false/false` + `StartWhenAvailable=true`：

| 任务 | 修复前 batt/stop/swa | 修复后 |
|---|---|---|
| `FinAgent-DB-Optimize` | true/true/true | false/false/true |
| `FinAgent_EveningCollect` | true/true/true | false/false/true |
| `FinAgent_FundHoldings` | true/true/true | false/false/true |
| `FinAgent_FuyaoDaily` | true/true/true | false/false/true |
| `FinAgent_IC_Eval` | true/true/true | false/false/true |
| `FinAgent_LogArchive` | true/true/false | false/false/true |
| `FinAgent_FuturesM2AlphaPaperShortWinnersDaily` | true/true/false | false/false/true |
| `FinAgent_FuturesM2BackOfficePrevDaily` | true/true/false | false/false/true |
| `FinAgent_FuturesM2PreflightDaily` | true/true/false | false/false/true |
| `FinAgent_FuturesM2PretradeDecisionDaily` | true/true/false | false/false/true |
| `FinAgent_FuturesM2RealtimePaperDaily`（运行中） | true/true/false | false/false/true |
| `FinAgent_FuturesM2ResourceGuardDaily` | true/true/false | false/false/true |
| `FinAgent_FuturesM2RiskLimitDaily` | true/true/false | false/false/true |
| `FinAgent_FuturesM2RoleVetoDaily` | true/true/false | false/false/true |

`FinAgent_Org_*`（本次新注册的五个）已由 XML 注册直接带正确设置（见 `docs/agent-org-runbook.md`），无需再改。

## 已删除（用户 2026-12-01 裁决）

1. **5 个僵尸一次性任务**（Ready、`NextRunTime` 为空、最后运行停在 2026-09-18），已于 2026-12-01 通过 `schtasks /Delete /F` 删除并复核不存在：`FinAgent_0730_preflight`、`FinAgent_0800_restart`（最后 rc=2147943467）、`FinAgent_0805_itick`、`FinAgent_0830_fixverify`（rc=1）、`FinAgent_1456_e1verify`。它们指向的 `.vbs` 文件未删除（仅删任务）。

## 发现但未处理（需人裁决；均无未来触发或已停用）
2. **已过期提醒**（无未来触发）：`FinAgent_FuturesExpiryReminder_20261120/20261125`、`FinAgent_FuturesTokenRefreshReminder_20261115`。
3. **停用任务**：`FinAgent_FuturesO2ExecRetry`（Disabled）。
4. **CLI 旧调度三件套**：`FinAgent_PreMarket`（09:20）、`FinAgent_PostMarket`（15:05）、`FinAgent_NightLearn`（23:00）全部 `Disabled`，最后运行 2026-09-09。真正的日常调度在进程内 `TradingScheduler`（`web_server`）。**不要重新启用**，否则会与进程内调度重复执行。已确认保留停用状态。
5. 其余 80 个 Disabled 任务（Futures/M2 早期待办）未动；属于相邻窗口的子系统。

## 复核命令（只读）

```powershell
# 状态统计
powershell -NoProfile -Command "Get-ScheduledTask | ? {$_.TaskName -like 'FinAgent*'} | Group-Object State | ft Name,Count"
# 仍被电池挡住的
powershell -NoProfile -Command "(Get-ScheduledTask | ? {$_.TaskName -like 'FinAgent*' -and $_.Settings.DisallowStartIfOnBatteries -eq $true}).TaskName"
# 单个任务完整定义
schtasks /Query /TN FinAgent_EveningCollect /XML
```

## 失败扫描（2026-12-01 12:2x 北京时间，启用任务）

`LastTaskResult` 非 0 的启用任务：

- `FinAgent_FuturesM2PreopenCheckDaily` **rc=1**（今日 08:52）、`FinAgent_FuturesM2PermissionCheckDaily` **rc=2**（今日 08:59）——真实失败，属期货子系统，需该子系统负责人排查。
- rc=267009（0x41301）= 正在运行（`FuturesL2SnapDay`、`FuturesM2OppScanDaily/RealtimePaper/S1StopWatch/Shadow` 今日均在跑）。
- rc=267011（0x41303）= 尚未运行（`FinAgent_Org_*` 五个新任务在注册前已过 08:00/12:05 触发点，属正常；今天仍会跑 14:45 / 18:05 / 20:05，PreOpen 首跑在 12-02 08:00）。
- 两个僵尸任务的失败（`0800_restart` rc=2147943467、`0830_fixverify` rc=1）见上节第 1 条。
