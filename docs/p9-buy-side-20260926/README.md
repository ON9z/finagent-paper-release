# `P9`「买入侧结构性为空」的证伪（2026-09-26 夜，只读分片 `p9buy`）

**任务**（决定单 `P9`，用户授权「按推荐」）：本仓准则要求**先证伪负面结论** ——
「`n_buy=0 ⇒ 买入侧学不到东西`」是**推断**，⛔ 不是实测。

## ⭐ 结论：**前提被证伪**（本仓自己的权威量具，队长独立复跑）

`src/agent/memory.py::AgentMemory.compute_tn_signal_accuracy(30)`（队长在**副本**上跑，⛔ 未写活库
—— 活库 mtime 前后同为 `13:28:29`）：

```
{'n': 20, 'n_buy': 5, 'n_sell': 15, 'overall_accuracy': 0.3,
 'buy_accuracy': 0.2, 'sell_accuracy': 0.333, 'window_days': 30}
```

⇒ ⭐ **`n_buy = 5`，⛔ 不是 0**；且 `n_buy=5 >= _MIN_N_REPORT=5` 与 `n=20 >= _MIN_N_WEIGHT=20`
（`src/agent/orchestrator.py:1943-1944`）⇒ **下一次运行就会写 `perf["momentum"]` 并调
`update_strategy_weights`**（⚠ 推断：momentum 1.25 → 0.85；⛔ 未执行、只是代码路径推断）。

## ⭐ 真正的机械原因：**两条互不相见的口径**

学习环只读 `context.direction`；而**成交侧写者不带 `context=`**（`trading_daemon.py:2445-2452`
与 `async_orders.py:512-519`）⇒ `memory.py:1046` 的 `if not isinstance(ctx, dict): continue`
**在第一道检查就丢掉它们** ⇒ ⛔ **永不可回填**。实测：62 行缺 `ctx.direction`，**21 行是 BUY**（15 在 30 天窗口内）。

## 队长复核过的两条（⛔ 非转述）

1. ⭐ **`A110`（新立）**：`_scan_signals` 的三个 BUY 分支**都没有 `source`** ⇒ `:1231-1232` 的
   `sig.get("source", "momentum")` **兜成 `momentum`** ⇒ 被生死簿**按【名字的默认值】**挡掉。
2. ⭐ **`A111`（新立）**：上面那条 `context` 缺口 —— 三条全中（两个写者无 `context=`、
   `memory.py:1046` 的 `isinstance` 检查更早）。

## ⚠ 分片自报的诚实边界（⛔ 未被队长逐条复核）

- 09-23 的 2 条 BUY（`check_date=2026-09-26`）在 23:40 仍未回填；今天 evening 的回填**没有痕迹** ⇒
  「没跑」还是「跑了但 `skipped_no_data`」**未核**。
- 09-25 是**非交易日**却有 1 条 `chase_tail_filter` rejection ⇒ daemon 在假日跑过某条路 **未核**。
- 「`_scan_signals` 的 BUY 100% 被挡」**只对该函数成立**（另有 82 条 `chase_tail_filter` 的 momentum BUY
  **越过了** `:1243`）⇒ ⛔ 别读成全称。
- 未做任何**运行中进程**的观察（所有运行期主张都来自**写者产出的表**）。
