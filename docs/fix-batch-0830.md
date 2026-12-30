# 08:30 修复批次 —— 4 项 diff（2026-09-18，**未应用**）

> 目的：把 08:30 从「写代码」降为「**应用 + 测试**」。
> **所有 diff 均已核实落点**，但**尚未写入源文件**。
> 应用顺序建议：**#61 → #84 → #140 → #142**（由易到难，且 #140/#142 在交易路径需更小心）。

---

## ① #61 归因把「被闸门拦」误报成「无信号」（**1 行**）

**根因（已核实)**：`attribution.py` 的 `_signaled_symbols` 读 `pre_gate_signals`（**闸门之后**才落库的表），
被闸门拦掉的 BUY 永不进入 `signaled` ⇒ 落入 `else: dim="signal"/"无信号"`。`dim="gate"` 分支是死代码。

**影响**：学习层连续 3 周给操作员**相反结论**（建议「放松买入阈值」，实际应查闸门），并被喂给 LLM。

**落点**：`src/agent/attribution.py` — `_signaled_symbols` / 归因主循环

**Diff（草案 —— 应用前须按实际代码微调）**：
```diff
-            if code in signaled:
-                # ... 查 gate_rejections
-            else:
-                dim, reason = "signal", "无信号"
+            # #61: **先判闸门** —— `signaled` 取自 pre_gate_signals(闸门之后才落库),
+            # 被生死簿拦掉的 BUY 永不进入 signaled。若先判 `code in signaled`,
+            # 这些单会落进 `else: 无信号`, 把「被闸门拦」误报成「没信号」。
+            if code in rejected:
+                dim, reason = "gate", rejected[code]
+            elif code in signaled:
+                ...
+            else:
+                dim, reason = "signal", "无信号"
```

**验收**：`gate_rejections` 里 09-07~09-16 猎豹 BUY×`factor_graveyard` = **836 条**，
归因应把它们算作 `dim="gate"`，而**不是** `无信号`。

---

## ② #84 `take_snapshot()` 抛异常 → 连带吞掉成交记忆（**2 列 + 移位置**）

**根因（已复现）**：`portfolio.py:825` 的 INSERT 列清单**缺 `cumulative_pnl` 与 `num_trades_today`**，
而这两列在 `sim_daily_snapshots` 里是 **NOT NULL 且无默认值**。
临时库同 DDL 复现：`IntegrityError: NOT NULL constraint failed: sim_daily_snapshots.cumulative_pnl` ✓

**真实影响面（活跃路径）**：`trading_daemon.py:1699` 的 `portfolio.take_snapshot(today)` 处于
`with PaperPortfolio(use_sqlite3=True, ...)` 体内 ⇒ **每次必抛**，被上层 `except` 吞掉。
**🚨 要害**：它在 **L1703 `_record_trade_memory` 之前** ⇒ 异常抛出 ⇒ **猎豹盘中每笔成交的成交记忆全丢**。

**落点**：`src/sim/simulation/portfolio.py:825` + `src/agent/trading_daemon.py:1699-1703`

**Diff**：
```diff
-            self._conn.execute("INSERT OR REPLACE INTO sim_daily_snapshots(portfolio_id,date,total_value,cash,positions_value,daily_pnl,daily_return,cumulative_return,num_positions) VALUES(?,?,?,?,?,?,?,?,?)",
-                (self._pf_id, str(snapshot_date), round(total,2), round(self.cash,2), round(pos_val,2), round(daily_pnl,2), round(daily_ret,6), round(total/self._pf_initial-1,6), 0))
+            # #84: 原列清单漏了 `cumulative_pnl` / `num_trades_today`, 二者是 NOT NULL 且无默认值
+            # ⇒ 本 INSERT 必抛 IntegrityError(已用同 DDL 复现) ⇒ 连带吞掉调用方后续的成交记忆落库。
+            self._conn.execute(
+                "INSERT OR REPLACE INTO sim_daily_snapshots(portfolio_id,date,total_value,cash,"
+                "positions_value,daily_pnl,cumulative_pnl,daily_return,cumulative_return,num_positions) "
+                "VALUES(?,?,?,?,?,?,?,?,?,?)",
+                (self._pf_id, str(snapshot_date), round(total,2), round(self.cash,2), round(pos_val,2),
+                 round(daily_pnl,2), round(total - self._pf_initial, 2),
+                 round(daily_ret,6), round(total/self._pf_initial-1,6), 0))
```
```diff
-                        portfolio.take_snapshot(today)
-                        # 成交记忆: 每笔成交都写 trade_decision ...
-                        self._record_trade_memory(...)
+                        # #84: 先写成交记忆, 再拍快照 —— take_snapshot 曾因 NOT NULL 缺失而抛异常,
+                        # 把**后面的** _record_trade_memory 一起吞掉(成交记忆全丢)。
+                        # 次序解耦后, 即使快照再出问题也不会丢记忆。
+                        self._record_trade_memory(...)
+                        portfolio.take_snapshot(today)
```

**验收**：构造一个 `use_sqlite3=True` 的 portfolio ⇒ `take_snapshot` **不抛异常**；
`_record_trade_memory` 被调用（用 mock 断言）。

---

## ③ #140 `executed_at` 取 wall-clock ⇒ 归属日错位（**4 行**）

**根因（已核实）**：`sim_trades.executed_at` 取 `datetime.now()`，而账务归属日是 `target_date`。
post_market 跨午夜运行时（实测 08-13 00:05）成交时间戳落在**次日** ⇒ 日频现金对账错配。

**订正**：`paper_broker` ↔ `portfolio` 的 **`trade_date` 参数链路已完整**
（`_execute_order(trade_date)` → `execute_buy/sell(trade_date)`）—— **不需要加参数**，
只是 `portfolio.py` **收到了却没用**。

**落点**：`src/simulation/portfolio.py` **:423 / :502 / :644 / :718**

**Diff**（4 处同款）：
```diff
-            now = _dt.datetime.now().isoformat()
+            # #140: executed_at 的**日期部分**钉为 trade_date —— 撮合可能发生在 post_market
+            # 时段(实测最晚 19:21, 跨午夜至次日 00:05), 用 wall-clock 会让成交日期落到次日,
+            # 导致 num_trades_today 归属错位 + 日频现金对账错配。时刻部分仍取 now()。
+            now = _dt.datetime.combine(trade_date, _dt.datetime.now().time()).isoformat()
```
```diff
-        now = datetime.now()
+        now = datetime.combine(trade_date, datetime.now().time())
```
（`:423`/`:644` 用 `_dt.` 前缀；`:502`/`:718` 用 `datetime.`）

**验收**：`tests/test_executed_at_date_pinning.py`（**待写**）——
构造 `trade_date=D`、`now()` 落在 D+1 凌晨 ⇒ 断言落库 `executed_at` 的**日期 == D**（旧代码为 D+1 ⇒ 该测试须**先在旧代码上失败**）。

---

## ④ #142 同一 session 内对同一 symbol 重复 BUY（**两路径各加去重**）

**已核实的两个实例**：
| 例 | 路径 | 详情 |
|---|---|---|
| 08-05 `300290` | **信号路径** | 11:14:24 + 11:22:17，各 5000 股，同 `morning_close` session |
| 08-13 `000063` | **`radar_redeploy`** | 14:30:09 + 14:45:43，各 1700 股（`_auto_prune_positions` 每 15min 触发两次 → `_redeploy_cash` 两次）|

**定性**：**bug**（不是「分批建仓」设计）——`_redeploy_cash` 成功后 `return` 只买 1 只，但**无 session 级去重**。

**落点**：`src/agent/trading_daemon.py` — `_execute_trading_cycle`（信号 BUY 分支）+ `_redeploy_cash():1850`

**Diff（草案）**：
```diff
+    def _session_bought(self, symbol: str, cooldown_s: int = 1800) -> bool:
+        """#142: 本 session 内该 symbol 是否已买过(默认 30min 冷却)。
+        两例实测: 08-05 300290 信号路径 8min 内买两次 / 08-13 000063 radar 路径 15min 内买两次。
+        """
+        d = getattr(self, "_recent_buys", {})
+        last = d.get(symbol)
+        return last is not None and (time.time() - last) < cooldown_s
+
+    def _mark_bought(self, symbol: str) -> None:
+        d = getattr(self, "_recent_buys", {})
+        d[symbol] = time.time()
+        self._recent_buys = d
```
在 BUY 落单前加：
```diff
+                if direction == "BUY" and self._session_bought(symbol):
+                    logger.info("跳过重复 BUY %s: 30min 内已买过 (#142)", symbol)
+                    continue
```
落单成功后 `self._mark_bought(symbol)`。

**⚠ 底层统一去重的风险**：会**影响合法的分批建仓** ⇒ **两路径各自加**，不动共享的 `place_order`。

**验收**：`tests/test_rebuy_dedup.py`（**待写**）——
① 同 symbol 连买两次 ⇒ 第二次被拦；② 超过冷却期 ⇒ 放行；③ 不同 symbol ⇒ 不受影响。

---

## 执行者

| 项 | 谁 |
|---|---|
| **08:30 应用 + 测试** | **Claude（若会话活跃）**；否则 **用户**按本文逐条应用 |
| 判据 | 每项「测试红 → 应用 diff → 测试绿」；**全量见下方 §判据订正** |
| 顺序 | #61 → #84 → #140 → #142 |

### ⚠ §判据订正（09-18 01:0x，用户要求核实测试数后发现）

**我先前写的「≥369 passed」是**错的**。实测：**
```
全量 collect = **401**  ·  运行 = **386 passed / 15 failed**  ·  0 skipped
构成:
  ① **10 个 = 我今晚新写的三项测试草案**（预期红，修复后转绿）
     · test_source_no_bare_datetime_now[execute_buy/execute_sell]  (2)
     · test_helpers_exist / test_first_buy_not_blocked / ...        (7)
     · test_insert_covers_all_notnull_columns                       (1)
  ② **5 个 = `tests/test_stuck_events.py` —— 既有失败，与本批次无关**（见下）
⇒ **基线（扣除我的 15 个新用例）= 381 passed / 5 failed**
```

**⇒ 正确的 08:30 判据（**两次订正后的实测值**）：**
| 时点 | 期望 |
|---|---|
| **应用前** | **`passed=396, failed=14`**<br>（14 = 我的三项草案 **10** 红 + `test_stuck_events_crossmidnight` **4** 红）|
| **应用 4 项后** | **`passed=406, failed=4`**<br>（4 个全是 **#156** 的专门测试 —— **非本批次范围**）|

**⚠ 若应用后 `failed > 4` ⇒ 有回归，需回滚。**

**⚠ 基线变更记录（用户要求）**：
| 时刻 | passed/failed | 变化原因 |
|---|---|---|
| 09-17 20:50 | 348 / 0 | — |
| 09-17 23:13 | 356 / 0 | +8（**未追溯**）|
| 09-18 01:0x | 386 / 15 | +30（parser 17 + itick 13）；15 = 草案 10 + stuck 5 —— ⚠ **不可复核（见下）** |
| 09-18 01:3x | 391 / 10 | #157 修复 ⇒ stuck 5 转绿 |
| 09-18 01:4x | 393 / 14 | +6（#156 专门测试 4 红 2 绿）|
| **09-18 01:4x** | **396 / 14** | **+3（跨午夜绿对照 1 + #161 去重测试 2）** ← **新冻结点** |

**❗ 诚实标注**：我说过「从此刻起冻结基线」，**随后又加了 3 个测试 ⇒ 违反了自己的冻结**。
**⇒ 新冻结点 = `396/14`。若再变更，必须在此表追加一行（不得静默更新）。**

---

### ⚠ 定案：`386` 那一行**不可复核**（用户 09-18 追问「386 vs 388」，已查清并停止追）

**证据（实测）**：
```
tests/test_itick_symbol_filter.py   mtime = 09-18 01:24:33   ← 晚于 386 记录时刻 01:0x
该文件今天 collect = 15 个用例（386 行记的是 13）
```
⇒ 记 386 时该文件与今天**不是同一版本**（当时按 13 算，之后被改）。

**为什么不能定论**：
- 386 若按今天的 13→15 重算，得 `356 + 17 + 15 = 388 ≠ 386`（差 2）；
- 但若按「386 时确实是 13」解释，则 388 只是「今天的重算值」，**386 本身在其时刻是自洽的**；
- **三种可能（13→15 被改过 / 17 或 15 记错 / 386 本身错）无法区分** —— 因为
  **这些测试文件全部未被 git 跟踪**（`git status` 全是 `??`），**没有可 checkout 的历史版本**。

**⇒ 结论**：这不是「一个待修的 bug」，是「**一条证据等级为『低』的历史记录**」。
**⇒ 处置**：该行标注「不可复核」，**不再追**；本表其余各行（391/393/396）算术**自洽已验**：
```
386→391  +5 且 failed 15→10：同一集合 5 个红转绿 ✓
391→393  +6（4红2绿）：391+2=393 ✓  10+4=14 ✓
393→396  +3（全绿）：393+3=396 ✓  14 不变 ✓
```

**⇒ 顺带暴露的**「**348→396 整段不可独立复现**」（子智能体独立核实）：
这些数字**只存在于本表**（本文件未入 git，`*.log`/`*.txt` 全文搜索无任何 pytest passed 数记录）。
**⇒ 引用时应保留此保留意见。**

**⚠ 且该判据**现已时间无关**（#157 已修，`test_stuck_events` 注入固定 `_NOW`）⇒ 任何时刻跑都成立。**

### 🔴 §判据**依赖运行时刻**（第二次订正 —— 用户 09-18 指出）

**`test_stuck_events` 的 5 个用例是**时间依赖**的：**
```
_entry(mins_ago) 生成 ts = (now - mins_ago).strftime("%H:%M:%S")   ← 只有时分秒
_stuck_events 拼成 datetime(today, ts) 与 now 比
⇒ 若 now 的**当日分钟数 > mins_ago** ⇒ (now-mins_ago) 仍在**同日** ⇒ ts 正确 ⇒ 通过
⇒ 若 now 的当日分钟数 < mins_ago ⇒ 跨到**前一日** ⇒ ts 拼成「今天的那个时刻」= **未来** ⇒ 不报 ⇒ **失败**
```
**实测三档：**
| 时刻 | 当日分钟数 | 5 个 stuck 用例 | 全量结果 |
|---|---|---|---|
| 09-17 20:50 | 1250 | 通过（1250>301）| 348 passed / 0 failed |
| 09-17 23:13 | 1393 | 通过 | **356 passed / 0 failed** ← 我此前引用的 |
| **09-18 01:0x** | **60** | **失败**（60<301）| 386 passed / **15 failed** |
| **09-18 08:30** | **510** | **通过**（510>301）| **391 passed / 10 failed** |

**⇒ 失败窗口 = `00:00 ~ 05:01`**（当日分钟数 < 301）。**08:30 安全 ✓**
**⇒ 所以「356 passed」**没写错** —— 它测于 23:13，那时 5 个用例是通过的。**
**⇒ 但这也说明：**同一个测试套件，不同时刻跑出不同结果** ⇒ 判据必须绑定时刻（或让测试时间无关）。**

**⚠ 区分「修复前规律」与「修复后状态」（用户 09-18 指出，我先前混讲了）：**
```
修复前(#157 未修): 失败窗口 00:00~05:01 —— 这是**历史规律**
修复后(#157 已修): 注入固定 _NOW=14:00 ⇒ **任何时刻结果一致** ⇒ 窗口**消失**
⇒ 所以「01:0x 跑稳定」是**修复后**的现象；我把它与「修复前规律」并列是错的。
```

### ⚠ §测试计数算术（用户要求追溯 356 → 391）

```
09-17 20:50  全量 = **348 passed / 0 failed**
09-17 23:13  全量 = **356 passed / 0 failed**   ← 我此前引用的
  └ 中间 +8: 新增了什么（未逐条追溯，列为待办）
之后新增测试文件:
  + tests/test_backlog_status_parser.py   17 用例
  + tests/test_itick_symbol_filter.py     13 用例
  ⇒ 356 + 30 = **386**
09-18 01:0x（#157 修复前）= **386 passed / 15 failed**
  └ 15 = 我三项草案 10 红 + `test_stuck_events` 5 红（当时在失败窗口内）
修复 #157（注入固定 _NOW）⇒ stuck 5 个转绿
09-18 01:3x = **391 passed / 10 failed** ✓ 与算术吻合（386 + 5 = 391）
  └ 10 = 全是我的三项草案预期红
新增 #156 专门测试（6 用例: 4 红 + 2 绿对照）⇒ 现在 = **393 passed / 14 failed** ✓ 实测
```
**⇒ ⚠ 348→356 的 +8 未追溯（列为待办）；356→386→391 已对上。**

### 🔴 顺带发现 #156：`test_stuck_events` 的 5 个失败是**生产缺陷**，不是测试错

**现象**：这 5 个**只在午夜后失败**（白天跑会绿）。
**根因（已核实生产代码同款）**：
```python
scheduler.py:267-270
  self._last_status[event] = {"date": today_str,                     # 事件**启动日**
                              "ts": datetime.now().strftime("%H:%M:%S")}   # **只有时分秒**
scheduler.py:497
  if v.get("date") != str(date.today()) ... : continue               # ← 跳过非今日
```
⇒ **跨午夜运行的事件**（如 `qfq_daily` 23:00 启动、预算 300min），若卡死在次日 ⇒
   `date` 是启动日 ⇒ `!= today` ⇒ **被跳过 ⇒ 永不被报为卡死**。
**⇒ 这是真实缺陷（与 #80「scheduler 缺存活探针」同族）；那 5 个测试正是把它抓出来了。**
**⇒ 另一个后果：该测试文件**每晚红、白天绿** ⇒ **不可复现的 CI**（本身也是缺陷）。**

### ✅ 测试草案**已写好并确认红**（09-18 01:4x）

| 测试文件 | 对应 | 现状（修复前）|
|---|---|---|
| `tests/test_executed_at_date_pinning.py` | **#140** | **2 failed / 3 passed** ✓ 红 |
| `tests/test_snapshot_insert_columns.py` | **#84** | **1 failed / 2 passed** ✓ 红（精确报出缺 `cumulative_pnl`/`num_trades_today`）|
| `tests/test_rebuy_dedup.py` | **#142** | **7 failed / 0 passed** ✓ 红 |
| （#61 无独立测试 —— 靠 836 条 `gate_rejections` 实测对账）| **#61** | 见下 |

**⇒ 08:30 只需：跑测试（确认红）→ 应用 diff → 跑测试（转绿）。**

**#61 的验收说明**：`gate_rejections` 表**仍在**（不在已删的 baseline 里 —— 那是整库备份，`gate_rejections` 在主库）。
判据 = 归因结果里 09-07~09-16 猎豹 BUY×`factor_graveyard` 的 **836 条**应计入 `dim="gate"`，
**而非** `dim="signal"/"无信号"`。**操作**：改前跑一次归因并存档 → 改后再跑 → 对比这 836 条的去向。

**⚠ 未决**：**08:30 时 Clade 是否在会话中** —— 若不在，需用户按本文手工应用（每项 diff 都是 1-4 行级，可手工）。
