# 第三轮钉死验证（2026-09-17 深夜）— 用户 7 处评审的执行结果

> 执行顺序：P0（重跑期间只读取证）→ P1（重跑后）→ P2（明天）。
> 本文只记**实测**，不含推断。凡订正我自己此前结论的，标 **【订正】**。

---

## ① #64 账本 —— **结论反转：08-14 干净，回滚从未执行**

### 方法
不再只看 08-14 单日，改用**全序列逐日现金对账**：
`Δcash(快照) − Σ(SELL total_cost − BUY total_cost)`，34 个快照全覆盖。
脚本：`scripts/_recon_cash.py`（只读）。

### 结果（portfolio_2）

| 日期 | Δcash | 净成交流 | 残差 | 判定 |
|---|---|---|---|---|
| 08-03 / 08-04 | | | **+0.00** | ✓ |
| **08-05** | −291,257.69 | −158,886.03 | **−132,371.66** | ⚠ 断裂 |
| 08-06 | +5,180.01 | +5,180.01 | +0.00 | ✓ |
| **08-07** | +9,033.34 | −73,796.87 | **+82,830.21** | ⚠ 断裂 |
| **08-10** | −108,666.84 | **无成交行** | — | 🚨 **已被删证** |
| 08-11 | +115,138.86 | +115,138.86 | +0.00 | ✓ |
| **08-12** | −173,492.90 | −20,319.62 | **−153,173.28** | ⚠ 断裂 |
| **08-13** | +152,637.95 | −157,229.51 | **+309,867.46** | ⚠ 断裂(与 08-12 镜像) |
| **08-14** | **+60,634.81** | **+60,639.81** | **−5.00** | ✅ **干净** |
| 08-17 ~ 08-27 | | | **全 +0.00** | ✓ |
| 08-31 | +1,519.11 | 无成交 | — | ⚠ 小 |
| 09-11 / 09-14 | | | +0.00 | ✓ |

### 三条结论

1. **08-14 残差 −5.00 元（纯费用）** → **08-14 无污染**。
   （BUY 9 笔 203,997.90 + SELL 13 笔 264,901.90 ⇒ 净 +60,639.81，与 Δcash 差 5.00 元）
2. **全序列 34 个快照中没有任何一天的残差 ≈ +19,832.67**。
   `rollback_300438.py` 的退款是**无条件**的 —— 若执行过必留痕。**⇒ 该脚本从未被运行过。**
3. **【订正】** 「账本可能被污染」→ **「未污染；#64 从『已发生』降级为『潜在缺陷（未触发）』」**。

### 🚨 顺手挖出的**真断裂**（新条目）

| 日 | 证据 |
|---|---|
| **08-10** | 现金 −108,666.84，**`sim_trades` 该日零行**。根因已定位：`clean_trades.py:7` `DELETE FROM sim_trades WHERE executed_at LIKE '2026-08-10 15:14%'` —— **删了成交行、未回滚现金** ⇒ 该日账本**永久不可对账** |
| **08-12/08-13** | 镜像残差 −153,173.28 / +309,867.46。与 **`2026-08-13 00:05:01`**（**非交易时段**）三笔 `000063` 买入合计 **153,172.28** 吻合，且其中**两笔 1700 股完全相同（疑似重复下单）** |
| 08-05 / 08-07 | 大残差，成因未定（需另查） |

**⇒ 新开条目 #139「sim_trades 账本断裂 5 天（08-05/07/10/12/13）」**，其中 08-10 已确证为 `clean_trades.py` 后果。

---

## ② 重跑是否每因子重新载入 —— **是，但被 memo 降到 7 次（非 12 次）**

### 实测
- `factor_pnl_tracker.py:82-89` `_BT_MEMO`，键 `(name, direction, h)`，**docstring L80-81 明示**：
  「…各自 refresh=True 全量重算 = 5 次冗余横截面重算(每次 ~107s)。**memo 化后 rebuild 只做 7 次重算覆盖 12 条**」
- `param_tuner.py:184` `bt = FactorBacktester(horizon=h)` —— **每次调用新建实例**
- `factor_backtester.py:1012-1028` `FactorBacktester._data()` 把 df 缓存在 `self._cache`（**实例级**）

### 结论
**12 个 key → 7 次唯一回测 → 7 次 `_load_qfq`（每次约 11M 行 qfq）**。
用户担心的「12 × 4.3min = 51.6min」**部分成立：实为 7 次载入，非 12 次、也非 1 次**。

**优化点确认（下次改）**：把 `FactorBacktester` 提为**按 horizon 的模块级单例**，或给 `_load_qfq` 加模块级 cache
→ 载入从 7 次降到 **3 次（h10/h20/h60 各一）或 1 次**。⚠ 待 rebuild 结束后实测 `_load_qfq` 单次耗时再定收益。

---

## ③ `net=None` 下游处理 —— **已处理，选 A（跳过）安全**

### 实测（消费者穷举）
`observation_factor_pnl` 全仓只被 `factor_pnl_tracker.py` 读，消费者三个：
`status()` / `deadzone()` / `deadzone_env()`，全部经 `_oos_stats`。

**`factor_pnl_tracker.py:326`**：
```python
w = np.array([r[3] for r in frows
              if freeze and r[1] > freeze and r[2] is not None and r[4] > 0], dtype=float)
```
**`r[2] is not None` 显式排除 NULL**；`status()` L244 同样有 `r[2] is not None`。

### 结论
**下游已正确处理**：None 行不参与 OOS 统计（与 `status()` docstring「尾部 net=NULL 不参与 OOS」一致）。
**⇒ 09-17 的 None 行入库安全，不需先修下游。** 选 **A（跳过）**。

---

## ④ #138 `FINAGENT_SCHEDULED` 完整面 —— **7 处是我数错，实为 6 处；且真正答案更简单**

### 全库 subprocess 实测
- **`src/web_server.py`：6 处**（1556 / 1621 / 2357 / 2372 / 2390 / 2479）—— **【订正】我上轮说 7 处，实数 6**
- `src/agent/factor_generator.py`：227(taskkill) / 342(Popen)
- `weekend_pipeline.py`：67 / 95 / 104(taskkill) / 124
- `scripts/run_factor_evolution_weekly.py:41`
- `launch_*.py` / `backfill_*.py` / `ic_eval_weekly.py` 等
- `scheduler.py`：**0 处**（不起子进程）✓

### 但决定性的一条
**`clean_test_orders` / `clean_trades` / `rollback_300438` 三个脚本在全仓 `*.py` 中零引用**
（`grep` 只命中 `docs/backlog-master-20260917.md` 与 `docs/write-path-audit.snapshot.json`）。

**`FINAGENT_SCHEDULED` 的唯一出现处就是这 3 个脚本自己的守卫**（L3-4），**全仓无任何 setter**。

### 结论
**没有任何代码路径能启动这 3 个脚本** ⇒ #138 的守卫是**纯前瞻性防御**，不是「已知路径失效」。
**修法（比逐处注入更稳）**：在**调度入口**统一设 `os.environ["FINAGENT_SCHEDULED"]="1"`
（`web_server.py` 事件 handler 起子进程前 + `weekend_pipeline.py` + `run_factor_evolution_weekly.py`），
子进程继承。**无需**逐处改 6/7 个调用点。

---

## ⑤ mairui 收敛判据 —— **采纳，补 1 条时序约束**

采纳你的四分支。补一条：**脚本是 T+1 设计**（`end = now − 1day`），
所以 **09:00 有当日数据本身就不成立** —— 「09:00 有」只能指**前一日**。

订正后判据：

| 09:00 | 17:00 | 动作 |
|---|---|---|
| 有(前一日) | 有 | **改 09:00**（更早暴露失败） |
| 无 | 有(前一日) | **改 17:00** |
| 无 | 无 | 查文档/查限额/查授权 |
| 有(前一日) | 无 | 改 09:00 |

**观察起点 = 明天（09-18）09:00 与 17:00 各跑一次只读查询**：
`SELECT MAX(trade_date) FROM limitup_pool_mairui`（应为 09-17）。

---

## ⑥ #83 / #84 影响范围 —— **#84 描述订正，严重度不变但性质变了**

### #83 分红永不执行
- **实测**：`corporate_actions` 表 **0 行** ✓（与 T1 判断一致）
- **调用方**：`web_server.py:1953` `apply_all_active(today, dry_run=False)` —— **每日 15:0x 已接线**，外面 `try/except` 只 `print` 失败 → **静默**
- **影响范围**：**仅研究轨 `sim_*` 账本**。后果 = 红利股现金流**从未入账** ⇒ 权益曲线**低估**（对持有高股息标的的组合尤甚）。
- **不碰实盘、不碰执行轨** ⇒ **本周修，不阻塞**。

### #84 take_snapshot —— **【订正】不是「死分支」，但也不是「每日快照漏记」**
- **缺陷为真（已复现）**：`portfolio.py:825` 的 INSERT 缺 `cumulative_pnl` / `num_trades_today`
  （PRAGMA 实测**两列均 `notnull=1, default=None`**）。
  用同样 DDL 建临时库实测 → `IntegrityError: NOT NULL constraint failed: sim_daily_snapshots.cumulative_pnl` ✓
- **但它不是日频快照的来源**：`sim_daily_snapshots` **71/71 行两列均非 NULL**，且 `num_trades_today` 有**非零值**（09-11=1、09-14=2）——
  而 sqlite3 分支**硬编码 0 且不写该列** ⇒ **写出者是 SQLAlchemy 路径**（`_use_sqlite3=False`，即 `__init__` 默认值 L84）。
  `web_server.py:1989` / `orchestrator.py` 均用默认值 → **日频快照正常** ✓
- **真实影响面（活跃，非死代码）**：
  `trading_daemon.py:1699` `portfolio.take_snapshot(today)` —— 实测 indent=24，
  **处于 L1189 `with PaperPortfolio(use_sqlite3=True, ...) as portfolio:` 的 with 体内**（1189~1699 间无同级 def）
  ⇒ **每次必抛**，被上层 `except Exception` 吞掉。
- **🚨 连带后果（这才是要害）**：`take_snapshot` 在 **L1703 `_record_trade_memory` 之前** ——
  异常抛出 ⇒ **`_record_trade_memory` 永不执行** ⇒ **猎豹盘中每一笔成交都没有成交记忆落库**。
  这正是 backlog 里「成交记忆漏记」的**根因**。

**⇒ #84 定级保持 🔴，描述订正为：**
**「`use_sqlite3=True` 路径的 `take_snapshot` 抛异常 → 连带吞掉 `_record_trade_memory`（成交记忆全丢）；日频快照由 SQLAlchemy 路径兜住，未断更。」**
**修法**：补两列进 INSERT 列清单（1 行），**并**把 `_record_trade_memory` 移到 `take_snapshot` **之前**（消除次序耦合）。

---

## ⑦ 明天时间线 —— **采纳，补 2 处依赖**

```
08:00  盘前重启 web_server        → A7(#75) 生效
08:05  重启 itick                  → #135 生效；#137 需先落「动态 symbol 校验」否则不生效（未写）
08:30  #61 修复 + 跨账户验证
09:00  mairui 观察点 1（只读 SELECT）
09:20  itick 调度（scheduler 自带）
盘中   A8 2b/2c（需内存允许 ≥9GB）
17:00  mairui 观察点 2 → 按 §⑤ 表定 09:00/17:00
```

**补的依赖**：
- **#137 未实现** → 08:05 只激活 #135；#137（`_IDX_PRIORITY` 9 个不存在的代码）需先写「从 `symbol_list()` 动态校验」才谈生效
- **#84 修复应排在 #61 同一批**（都在交易路径，且 #84 的 `_record_trade_memory` 次序问题影响学习系统）

---

## 本轮订正汇总（我自己此前说错的）

| # | 我此前说 | 实测 |
|---|---|---|
| 1 | #64「账本可能被污染」 | **未污染**；08-14 残差 −5.00，全序列无 19,832 痕迹 ⇒ **回滚从未执行** |
| 2 | #138「web_server 7 处」 | **6 处**；且真正答案是「3 个脚本零引用 ⇒ 守卫是前瞻防御」 |
| 3 | #84「每日快照 + 成交记忆漏记」 | 日频快照**未漏**（SQLAlchemy 兜住）；**成交记忆确实全丢**（连带异常） |
| 4 | #64 的 dry-INSERT 验证 | **无效**（RO 连接写不了）→ 改用临时库复现才成立 |
