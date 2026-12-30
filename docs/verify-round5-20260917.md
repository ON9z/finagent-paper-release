# 第五轮钉死（2026-09-17 深夜）— 用户对第四轮的 7 处追问

> **本轮再次推翻我自己的结论**：第四轮的 **#140「L716 缺守卫」是错的** —— L716 在非交易时段**不可达**。
> 真根因统一了全部 7 笔非交易时段成交。

---

## ① `market_open` 定义 —— **仅连续竞价，不含集合竞价**

```python
CALL_AUCTION_START   = dt_time(9, 15)
CALL_AUCTION_END     = dt_time(9, 25)
MORNING_OPEN         = dt_time(9, 30)
MORNING_CLOSE        = dt_time(11, 30)
AFTERNOON_OPEN       = dt_time(13, 0)
AFTERNOON_CLOSE      = dt_time(15, 0)
CLOSING_AUCTION_START= dt_time(14, 57)
```
`market_open = (9:30 ≤ t ≤ 11:30) or (13:00 ≤ t ≤ 14:57)`
**⇒ 不含集合竞价**：09:15–09:25（开盘集合竞价）与 14:57–15:00（收盘集合竞价）**都在 `market_open=False` 内**。

## ② L432 逻辑 —— **有 `return`，是设计，不是遗漏**

```
432  if not market_open:
433      if in_auction:            status = "call_auction"
435      elif t < MORNING_OPEN:    status = "pre_market_waking" / "pre_market"
440      elif 11:30 < t < 13:00:   status = "lunch_break"
442      elif t > 15:00:           status = "market_closed"
445      else:                     status = "out_of_hours"
446      return          ← ★ 有 return
```

**⇒ `market_open=False` 时 `_tick` 在 L446 返回，`_execute_trading_cycle`(712/716) 与 L474 之后的一切都不可达。**

**⇒ 第四轮 #140「L716 缺守卫」的根因判断错误**：该行在非交易时段**永远不会被执行**；
**L432 也不是修点**（设计正确）。

---

## ③ #140 真根因 —— **全部 7 笔统一到「`executed_at` 取 wall-clock」**

### 决定性证据链（08-13 00:05 三笔）

| 事实 | 值 |
|---|---|
| 订单 `placed_at` | **08-12 14:30:09 / 14:45:43**（**交易时段内，`_redeploy_cash` 正常下单** ✔） |
| 订单 `filled_at` / 成交 `executed_at` | **08-13 00:05:01** |
| 08-12 快照 `cash` | **4,948.22**（极低） |
| 08-13 三笔成交金额 | **153,173.28** |
| **08-12 单日残差** | **−153,173.28** ← **数字完全相等** |

**⇒ 逻辑闭环**：
1. `radar_redeploy` 于 **08-12 盘中**（14:30/14:45）下单 → 订单 **PENDING**
2. **08-12 的 post_market 跨午夜运行到 08-13 00:05**，期间 `process_pending_orders(target_date=08-12, ...)` 撮合了这些挂单
3. 撮合写 `executed_at = datetime.now()` = **08-13 00:05**（wall-clock），**而账务归属是 `target_date` = 08-12**
4. 08-12 的快照在 00:05 **之后**写入 ⇒ **现金已扣（4,948.22）**，但**成交行时间戳是 08-13**
5. ⇒ **日频对账错配 −153,173.28**（"移回 00:05 三笔后 08-12 残差精确归零"）

### 全部 7 笔**同一根因**（A/B/C 分类作废）

| 类 | 明细 | 真身 |
|---|---|---|
| **A** | 07-28 15:05 / 16:10 / 16:13 / 16:40（main_paper） | **post_market 时段撮合**（15:05 起 = post_market 开始）；notes 是 LLM 措辞是因为 `place_order(notes=信号 reason)` |
| **B** | 08-13 00:05（portfolio_2） | **post_market 跨午夜** |
| **C** | 08-25 19:21 "SAFE MODE Day3: 20% gradual reduction" | **`orchestrator.py:1445` 的 notes 格式完全匹配** → **SAFE MODE 减仓在 post_market 内跑** |

**⇒ 三类都是「post_market 在非交易时段运行」的同一现象，`executed_at = now()` 让它显形。**
**⇒ post_market 实测最晚到 19:21，甚至跨午夜到次日 00:05**（呼应记忆 `finagent-restart-window-unbounded`「post_market 时长无上界」）。

### #140 定稿（v2，取代 v1）
> **`sim_trades.executed_at` 取 wall-clock `datetime.now()`，而交易的账务归属日是 `target_date`。**
> **post_market 在收盘后运行（实测 15:05–19:21，最晚跨午夜至次日 00:05）⇒ 成交时间戳落在非交易时段或次日。**
> **后果**：(a) `num_trades_today` 按 `executed_at` 的日期统计 → **归属日错位**；
> (b) **日频现金对账错配**（本轮的 08-05/07/12/13 残差全部由此产生）。
> **修法**：撮合时 `executed_at` 的**日期部分钉为 `target_date`**（保留时刻）；
> 落点 `paper_broker.process_pending_orders` + `orchestrator` 的 3 处调用。
> **❌ 不是** L716 加守卫（该分支非交易时段不可达）。

---

## ④ 08-05 的 300290 —— **不是 #140，是新缺陷 #142「同 session 重复下单」**

| order_id | 时间 | 数量 | 价格 | notes |
|---|---|---|---|---|
| 326 | **08-05 11:14:24** | 5000 | 6.76 | `强势+10.8%放量 \| 费¥8.4(0.0%) \| morning_close` |
| 332 | **08-05 11:22:17** | 5000 | 6.78 | `强势+11.2%放量 \| 费¥8.5(0.0%) \| morning_close` |
| 334 | 08-05 14:17:36 | −10000 | 6.43 | `portfolio_2 止损-5.0%(成本6.77→6.43)` |

- **两笔均在 `morning_close` session 内、交易时段内** ⇒ **与 #140 无关**
- 同标的、同 session、**8 分钟内重复 BUY 各 5000 股** ⇒ **下单去重/冷却缺失**
- **08-13 的 `radar_redeploy`（000063，14:30:09 + 14:45:43，各 1700 股）是同一模式**
- **⇒ 🆕 #142「同一 session 内对同一 symbol 重复 BUY（无去重/冷却）」**，两例可复现

---

## ⑤ 08-12 / 08-13 「镜像」精确分解 —— **08-12 已定位，08-13 未分解**

```
08-12: BUY 79,960.08 / SELL 59,640.46 → 净 −20,319.62 ; Δcash −173,492.90 → 残差 −153,173.28
08-13: BUY 302,346.23 / SELL 145,116.72 → 净 −157,229.51 ; Δcash +152,637.95 → 残差 +309,867.46

两日残差和 = +156,694.18 ≠ 0          ← 你的判断正确，非镜像
```

**把 00:05 三笔（−153,173.28）从 08-13 移回 08-12**：
- 08-12 → −20,319.62 − 153,173.28 = **−173,492.90 = Δcash** ⇒ **残差精确归零** ✅
- 08-13 → −157,229.51 + 153,173.28 = **−4,056.23**；Δcash +152,637.95 ⇒ **残差仍 +156,694.18**

**⇒ 08-12 的错配已**完全定位**到 00:05 三笔；**08-13 的 +156,694.18 无法干净分解**
（≈ 2 × 153,173.28 = 306,346.56，差 3,520.90；非精确倍数）。
**⇒ 按你的要求标注：「08-13 的 +156,694.18 来源未完全分解」，不强行归因。**

---

## ⑥ A / C 类定性 —— **已并入 ③（同一根因），三类分类作废**

原 A 类（07-28 main_paper）与 C 类（08-25 SAFE MODE）**不是独立问题**，
而是 `executed_at = now()` 在 post_market 时段的两处显形。
**⇒ 修 ③ 的 `executed_at` 归属即可一并消除，无需单独修。**

---

## ⑦ 重跑进度 —— **⚠ 不是卡住，是「无声被杀」，只完成 8/12**

> 🚨 **【本节整段作废 · 09-17 22:15 更正】**
> **rebuild 根本没有被杀 —— 它跑完了。** `_rebuild0917.log` 尾部为 **`rebuilt observation_factor_pnl: 31185 rows`**，
> 库内 **31,185 行 / 09-17 = 12/12**，完成时间 **22:10**。
> 我 22:03 检查时看到的 8/12 是**真实的中间态**（进行中），`tasklist` 返回空是**误报**。
> **⇒ 下面「死因判断」「混合态」「重启需求」全部作废；watchdog 排查、OOM 排查、SIGTERM 推断均无对象。**
> **教训：把「进行中」误判为「已死」，再去论证死因 —— 这是在没有确认进程存活的前提下做的整套推理。**
> 正确做法：**先看日志尾部有没有完成标记（`rebuilt ... rows`），再谈死活。**

### 实测
```
_rebuild0917.log      6 行, 最后写入 22:00（全部是 `_load_qfq: 2639 行…置 NaN`）
_rebuild0917.err.log  0 字节（无 traceback）
全盘 python 进程       无（tasklist 为空）
库内: 8 个 key 有 09-17 / 4 个 key 的 MAX(date) = 09-16
```

**未更新的 4 个 key**：`dt_inst_net:h10` · `dt_inst_net:h60` · `dt_inst_net:ma_filter:h10` · `dt_inst_net:ma_filter:h60`

### 为什么「6 行日志 = 8 个 key」不自相矛盾
`_backtest_cached` 的键是 **`(name, direction, h)`**，**不含 overlay** ⇒ 多个 ledger key 共享一次回测：

| ledger key | 共享的唯一回测 |
|---|---|
| `dt_inst_net:h20` / `:ma_filter:h20` / `:ma_filter_kelly:h20` | `(dt_inst_net, dir, 20)` = **1 次** |
| `smart_analyst:h20` / `:ma_filter:h20` | `(smart_analyst, dir, 20)` = **1 次** |
| `analyst_upside:h20` / `insider_net:h20` / `size:h20` | 各 1 次 |

**⇒ 8 个已更新 key = 5 次回测** ✅ 与 web_server 日志的「**5 因子全量重算**」完全吻合。
**⇒ 剩余 4 个 key = h10 ×2 + h60 ×2 = 2 次回测 ⇒ 重启后约 8-10 分钟即可完成。**

### 基线 31,173 的出处（重要）
`web_server.stdout.2026-09-17.log`：
```
16:05:07  Scheduler firing event=factor_pnl
          [Scheduler] 因子P&L追踪: 子进程 rebuild (5 因子全量重算)
          [Scheduler] 因子P&L追踪完成: rebuilt observation_factor_pnl: 31173 rows
```
**⇒ 备份基线 31,173 = web_server 16:05 那次 rebuild 的结果（不含 09-17）** —— 与我的对比脚本口径一致 ✅

### 死因判断
- **无 traceback、无 OOM 痕迹、进程凭空消失** ⇒ 符合记忆 `finagent-bg-task-kill-gotcha`
  的「**非 OOM 被 harness 守卫杀（SIGTERM）**」
- `web_server`（PID 27036）**仍在运行**，其 factor_pnl 子进程 16:0x 已结束 ⇒ **不是并发冲突**
- **⇒ 重启时必须用更彻底的分离**（`schtasks` 一次性任务 / `Start-Process -WindowStyle Hidden` + 独立日志 + **完成哨兵文件**）

### ⚠ 当前库状态 = **混合态（部分 rebuild）**
8 个 key 已是新值（含 09-17），4 个 key 仍是 16:05 的旧值。
`rebuild()` 对每个 key 是 **独立 DELETE+INSERT**、幂等 ⇒ **重启一遍即可收敛，无污染风险。**

---

## 本轮订正（第三次自我推翻）

| 轮次 | 我说 | 实测 |
|---|---|---|
| R4 | #140 = `L716` 缺时段守卫 | **错**。L446 有 `return` ⇒ L716 非交易时段**不可达** |
| R4 | #140 链路「L432 只设 status 不 return」 | **错**。L446 有 `return`，L432 分支设计正确 |
| R4 | 08-13 = 「非交易时段撮合」 | **部分对**（确在非交易时段撮合），但**根因是 `executed_at` 用 wall-clock**，不是守卫缺失 |
| R4 | A/B/C 三类 | **作废**，同一根因 |

## 新增条目

| # | 条目 | 状态 |
|---|---|---|
| **#140** | `sim_trades.executed_at` 取 wall-clock ⇒ post_market 跨时段/跨午夜时归属日错位（7笔/4天，统一根因） | 🔴 **定稿 v2** |
| **#142** | 同一 session 内对同一 symbol 重复 BUY（08-05 300290 / 08-13 000063） | 🟠 新 |
| **#141** | 08-31 无成交流入 +1,519.11 | 🟡 **今晚已查：不在 exec_*、不在 sim_orders/trades、`sim_positions` 现为空无法查 `total_dividend`；`corporate_action.py:311` 的 `BEGIN` 在 `INSERT OR IGNORE`(L274) 之后 ⇒ 按 T1 必 ROLLBACK ⇒ 分红确实不入账。来源仍未定** |
