# web_server 重启回滚路径（#327 方案A 落地用）

> 一句话：web_server 里同时跑 daemon + scheduler，杀掉即杀调度器。**16:00 前必须拉起**，
> 否则 futures_daily(16:00)/factor_pnl(16:05)/qfq_daily(16:30) 全丢。

## ⚠️ 窗口计算已更正（09-15 实测推翻「15:40 干净窗口」）

原以为 post_market 15:05-15:30 结束、15:40 落在「post_market 结束与 16:00 之间」是干净窗口。
**这是错的。** post_market 的 stock_daily 全市场串行采集**时长无上界**：

- 正常路径（Sina 主源全命中）≈ 15:25 结束 stock_daily，再跑 ~15:30 资金流/估值，整体 ~15:30 收；
- **Sina 主源失效时**回退 tencent/akshare，159xxx ETF 逐只 ~7s 超时（tencent DNS/read timeout
  + akshare `stock_zh_a_daily` "No value to decode"），09-15 实测 **15:40:44 仍在采**（被重启误杀，
  只采到 stock_daily 2573/6881、index_daily 0），历史 09-03 曾到 19:22。
- **结论：15:05-16:00 之间没有干净窗口**，任何这个时段的重启都可能误杀 post_market。

## 什么时候重启（更正后）

| 方案 | 时机 | 取舍 |
|---|---|---|
| A. 盘前/非交易时段 | 15:05 之前 | 当日 post_market 用新代码，但盘中(9:30-15:00)重启会杀盘中事件 |
| B. 盘后（**推荐**） | 16:30 之后 | 当日 post_market 已用旧代码跑完，新代码次日生效，零风险 |
| C. 15:05-16:00 重启 + 立即回补 | 任意 | 误杀 post_market 后**必须立即**重跑 fetch_market_data 自愈补缺口（见下） |

**默认 B**（代码不急于当日生效）；**必须当日生效走 C** 并在重启后立即回补。

## 重启后回补（走 C 时必做）

`fetch_market_data` 自愈（`_need = all − 已采`），幂等只补缺口：

```bash
python -X utf8 scripts/_backfill_0915_market_data.py   # 或 DailyPipeline().fetch_market_data(today)
```

09-15 已用此路径回补 stock_daily 2573→6881、index_daily 0→10（见 #336）。

## watchdog 行为（回滚路径的依据）

`watchdog.bat` 是 keep-alive 循环（单实例锁、heartbeat<180s），由 Windows 计划任务每 5 分钟
拉起一次（`fix_watchdog_task.ps1`）。三类分支：

| 状态 | 动作 |
|---|---|
| port 8888 未监听 | `start python -m src.web_server`，等 10s |
| daemon 冻结（last_tick 停更） | kill PID → 重启 |
| web 卡死（liveness 超时） | kill PID → 重启 |

**关键缺陷**：watchdog 无「崩溃环检测」、无「新代码加载失败」检测。若新代码有 import/syntax
错误，web_server 秒崩，watchdog 会**每 ~60s 无限重启**（端口反复 UP/DOWN）。所以回滚必须由人
在 15:55 前介入，不能指望 watchdog。

## 步骤（15:40 起）

1. **kill 旧进程**：
   ```bash
   netstat -ano | findstr ":8888.*LISTENING"   # 记 PID
   taskkill /F /PID <pid>
   ```
2. **watchdog 自动拉起**：~10s 后端口恢复 LISTENING（watchdog 的 `:down` 分支）。若 5 分钟没
   起（watchdog 本身死了），Windows 任务下一 tick 会拉起 watchdog，或手动：
   ```bash
   cmd /c "C:/Users/<USER>\finagent\watchdog.bat"
   ```
3. **验证新代码加载成功**（三重）：
   - `netstat -ano | findstr ":8888.*LISTENING"` 端口在；
   - `type C:/Users/<USER>\finagent\watchdog.log` 最近一条是 UP 而非「Server DOWN - restarting...」循环；
   - `curl http://localhost:8888/health`（或对应健康端点）返回 200。
4. **确认 #327 三项活了**：baostock/tushare 独立进程独立熔断 + 停滞检测 20 分钟 + 新告警文案
   （看 web_server 启动日志 / 对应模块 import 无报错）。

## 回滚（任一步失败）

- **加载失败**（import/syntax 崩）：`git stash` 或 checkout 回改前版本 → kill PID → watchdog 自动
  拉起旧代码 → 飞书/日志告警「web_server 新代码加载失败已回滚」。
- **5 分钟未拉起**：手动 `watchdog.bat`；再不行手动 `python -m src.web_server`。
- **15:55 仍未完成**：回滚旧版保底，确保 16:00 前 web_server 在跑（futures_daily/factor_pnl
  不能丢）；#327 顺延下一交易日盘前再试。

## 校验清单（重启后 1 分钟内）

- [ ] 端口 8888 LISTENING
- [ ] watchdog.log 无「DOWN - restarting」循环
- [ ] health 端点 200
- [ ] 无 import/syntax 报错
- [ ] 时间在 16:00 之前（否则 futures_daily 已错过）
