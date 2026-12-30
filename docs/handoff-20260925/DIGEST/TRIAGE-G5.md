# TRIAGE G5 —— 未收口 30 条（SEC32 · SEC33 · SEC34 · SEC35）

> 取数：`logs/tmp_handoff/open_by_section.md` §SEC32/33/34/35（6+4+11+9 = 30）
> → 逐条按 ID 读 `docs/backlog-master-20260917.md` 的**状态格 + 正文**（含 §九 专项表 D/T 行）
> → 逐条对**当前代码/库**复核（⛔ 不信任何「某报告说已修」）。
> ⛔ 本轮只读：库一律 `mode=ro`，未改账本/代码/记忆，无 git 写。

## A. 汇总（与 §B 逐条表逐项相加一致）

```
T-闭 0 · T-幽 7 · T-设 1 · T-真 21 · T-裁 1 · T-核 0   合计 = 30
```

逐节分布（= §F 的逐条清单，可逐项相加核对）：

- SEC32（6）：T-幽 **3**（66,68,69）· T-真 **3**（67,70,71）
- SEC33（4）：T-真 4（72,77,79,82）
- SEC34（11）：T-幽 2（85,86）· T-裁 1（125）· T-真 8（87,89,91,95,126,127,128,129）
- SEC35（9）：T-幽 2（96,105）· T-设 1（100）· T-真 6（98,99,101,102,103,106）

合计：幽 3+2+2 = **7** · 真 3+4+8+6 = **21** · 设 1 · 裁 1 = **30** ✓

---

## B. 建议状态变更表（供队长机械应用）

> ⚠ 表格内不出现竖线字符。⚠ 首标记只用账本已在用的符号。

| ID | 现首标记 | 判类 | 建议新首标记 | 一句话依据 | 出处（我实跑的路径 / 符号名 / sha） |
|---|---|---|---|---|---|
| 66 | 开 | T-幽 | ✅ | 三个 fail-open 洞全部已反向为 fail-loud，且已扩到 `.yaml/.toml/.ini/.conf` | `3f1a328` ∈ HEAD（`git merge-base --is-ancestor` 实跑）；`.githooks/pre-commit:230-244`（`if [ $rc -eq 3 ]` → `exit 1`）· `:193-200`（扩展名正则） |
| 67 | 开 | T-真 | 开（不变） | 两种格式**实测仍在**（`sim_trades.executed_at` 213 个 T / 129 个空格；`sim_orders.placed_at` 213 / 711）；⚠ 但「≈38% 被漏掉」**被我实测收窄**，见 §G① | 实测 SQL：`select count(*), sum(instr(executed_at,'T')>0), sum(instr(executed_at,' ')>0) from sim_trades`；消费者 `clean_trades.py:10,12`（`LIKE '2026-08-10 15:14%'`＝空格字面量 ⇒ 漏 T 行） |
| 68 | 开 | T-幽 | ✅ | 用项目**自己的**判据器实测 648 文件 0 offender，且已知坏样本仍被标记（非空转） | `tests/test_no_import_time_db_writes.py` 的 `_module_level_writes` + `_has_main_guard` 实跑：`scanned files: 648 · offenders: 0 · known-bad flagged: ['DELETE','UPDATE','commit']`（`3f1a328` 引入） |
| 69 | 开 | T-幽 | ✅ | `DROP TABLE/VIEW` + `ALTER TABLE` 已进 `WRITE_RE`，`to_sql` / f-string 表名已走 AST 第 ⑧ 步，且带 14 条自证测试 | `scripts/audit_write_paths.py:70-75`（DROP/ALTER）· `:82-90`（`TO_SQL_METHOD`/`FSTRING_HOLE`）· `:17`（⑧ 步）· `tests/test_write_path_guard.py`（14 test） |
| 70 | 开 | T-真 | 开（不变） | 三处「构造性真」**逐条读码确认仍在**：`realized_vol` 跨 5000 行不同股票算（恒 high）；`advance_ratio` 分母只有 `index_quotes`；无「未执行样本」判据 | `src/agent/review_system.py` 的 `MarketEcology.analyze` `:62-70`（`SELECT close FROM minute_bars ... LIMIT 5000` → `np.std(np.diff(np.log(prices)))`）· `:46-53`（`index_quotes` 分子分母） |
| 71 | 开 | T-真 | 开（不变） | 9 个 `_record_trade_memory` **调用点里 7 个不传 `portfolio_name`**（默认 `""`）⇒ 账户盲；存量侧已部分好转（库内 `portfolio_2` 命中 17 行，⛔ 但那是 2 个传参点写的） | `src/agent/trading_daemon.py:2394`（`portfolio_name=""` 默认）· 实跑 AST/文本扫描 9 个调用点：`:1899`/`:2255` 传，`781/1991/2764/2794/2825/2898/3131` 不传 · 库实测 `agent_memories` 656 行、`content LIKE '%portfolio_2%'`=17 |
| 72 | 🚧 | T-真 | 🚧（不变） | **纯接线缺口确认**：`watchdog.bat` 对 `watchdog_ctl` 的引用实测 = 0，四处 `timeout.exe` 原样还在 | 实跑 `grep -n -E "watchdog_ctl" watchdog.bat`（0 命中）+ `grep -n -E "timeout.exe" watchdog.bat` → 只有 `:52/82/84/87` 四处 timeout，无 ctl；`scripts/watchdog_ctl.py`(9469 B) 与 `tests/test_watchdog_budget.py` 在位 |
| 77 | 开 | T-真 | 开（不变） | 三条重启分支里 `crashed`/`frozen` **两条不判** `_post_market_active()`，只有 `stopped_stale` 判 | `src/web_server.py:1536-1549`（`stopped_stale` 带 `and not _post_market_active()`；`crashed or frozen` 直接 `force_restart()/start()`）· `:1401-1411`（`_post_market_active` 上界＝`_post_market_running` 为真即真，无上界） |
| 79 | 开 | T-真 | 开（不变） | `days_old > 2` 无交易日历/周内感知 ⇒ 周一（与长假后首日）恒定 −20 | `src/web_server.py:1230-1235`（`MAX(date) FROM stock_daily WHERE close>0` + `days_old > 2`）；`src/agent/fact_checker.py:245-246` 同一形状 |
| 82 | 开 | T-真 | 开（不变） | 代际校验**只在一处**（采集块后）：`:564` 之后到 `_execute_trading_cycle` 内的 `place_order`（`:1871/1974/2102`）之间**再无** gen 校验 | `src/agent/trading_daemon.py:439`（`gen_at_entry`）· `:564-576`（唯一校验点）· `:788/792` 进 cycle · `:995/:2140` 其内仍有 `get_stock_quotes` 阻塞 I/O |
| 85 | 开 | T-幽 | ✅ | 它是 `T2`（`take_snapshot` 抛 IntegrityError）的**连带后果**——因已修、果亦消 | §九 T2′ 行状态列逐字「✅ 已修（幽灵，随 `T2` 关闭，2026-09-24 23:4x）」· 我复核 `src/simulation/portfolio.py:832-839` 逐字「`#84` 修(09-18)：原列清单漏了 `cumulative_pnl` 与 `num_trades_today`」 |
| 86 | 开 | T-幽 | ✅（附「前提证伪 ⇒ 条目作废」） | 前提**实测不成立**：`cash_div` 与 `cash_div_tax` 在「实施」行完全相等（tax/div 恒 = 1.0000）⇒ 不存在「双重扣税」 | §九 T3 行状态列逐字「✅ 关闭（前提不成立，2026-09-24 23:5x）—— 实测：`cash_div` 不是税后」；`src/simulation/corporate_action.py:8/11/73` docstring 自述「税前」＝有意设计 |
| 87 | 开 | T-真 | 开（不变） | `_session` 在 sqlite3 路径**确实从未赋值**（`__init__` 在 `:131` 提前 `return`）⇒ `pf._session.commit()` 必抛 `AttributeError` ⇒ `_redeploy_cash` 不可达 | `src/simulation/portfolio.py:131`（`return` 早于 `:133` 的 `self._session = ...`）· `src/agent/trading_daemon.py:1996`（`pf._session.commit()`）· `:2001`（`self._redeploy_cash`）· `:2002-2003`（`except Exception` → `logger.debug` 吞掉） |
| 89 | 开 | T-真 | 开（不变） | 日期口径不匹配**实测**（`%Y%m%d` 查得 0 行，而 `stock_daily.date` 是 ISO）⇒ `ratio=0` ⇒ `days_below=3` ⇒ `panic=True` 且**无复位路径** | `src/agent/risk_manager.py:369-388`（`strftime("%Y%m%d")` + `global_state.panic_mode = True`）· 实跑 SQL：`20260925/20260924/20260923` 各 0 行，样本 `date` = `2016-01-04`（ISO）· 消费点 `src/agent/trading_daemon.py:729-732`（`return` ⇒ 整 tick 阻断） |
| 91 | 开 | T-真 | 开（不变） | daemon 侧 T+0 豁免**在**（`:1631`），但 `portfolio.execute_sell` 仍**无条件**用 `available_qty` 卡 ⇒ SELL 被拒，豁免是死的 | `src/agent/trading_daemon.py:1629-1634`（`is_t0_etf` 跳过 T+1 闸）· `src/simulation/portfolio.py:638-644`（sqlite3 路径，`available_qty < quantity` → `Insufficient shares`，全文件 grep `511/513/518` = 0 命中） |
| 95 | 开 | T-真 | 开（不变） | 7 项里 **1 项已修、6 项仍在**（逐项读码，见 §C-95） | 逐项见 §C 表；`redeem_repos` 已带 `AND redeemed=0`（`execution_ledger.py:478`）⇒ 该项转为已完成 |
| 125 | ⏳ | T-裁 | ⏳（不变，等裁） | 判据改动会**整体移动头条数**（`⚠` 不在任何名单里）⇒ ⛔ 不许先改判据再量 | `docs/backlog-master-20260917.md` §十 125 行逐字「判据应为「读**首标记** + 无标记默认拒绝」，但 `⚠` 不在任何一份名单里，改它会整体移动头条数 226」 |
| 126 | ⏳ | T-真 | ⏳（不变） | `failed` 终态**仍无任何清理路径**：`clean_test_orders.py:10` 只删 `status='pending'`；`get_pending_stats` 只数 `pending` ⇒ 计数器看不见它 | `clean_test_orders.py:10` 逐字 `DELETE FROM pending_orders WHERE status='pending'` · `src/simulation/async_orders.py:562-566`（`get_pending_stats` → `WHERE status='pending'`）· 实跑库：`pending_orders` 状态分布 = `[('cancelled',68),('filled',81)]`（今天 `failed` 尚为 0 ⇒ 是「尚未开始累积」，⛔ 不是「不会累积」） |
| 127 | ⏳ | T-真 | ⏳（不变） | 类别法实例**仍在**：我按更严的类别判据实跑仍得 **13** 处（⛔ 不是账本的 22 —— 口径不同，见 §G②），且账本点名的那几处逐个 sed 出来**原样在** | 实跑 AST 类别扫描（`json.load` 所在 `Try` 的 handler 直接 `return {}`/`[]`/`None`/`0`）→ 13 处 · 逐点读码：`account_optimizer.py:210`（`except: return {}`）· `constraint_judge.py:265-267`（`except: return []`）· `sqlite_cache.py:59`（`return None`） |
| 128 | ⏳ | T-真 | ⏳（不变） | 8 个行位点**一处未改**（本轮只登记+上闸），`abs(价 − 涨跌停) < 0.01` 原样在；闸门测试已落地 | 实跑 grep：`orchestrator.py:1661/1662/1784/1785` · `paper_broker.py:395/396`（共 6 行，另 2 行在 `backtester.py:187/188`）· `src/agent/constraints.py:200` 用的是正确的 `>=`/`<=` · `tests/test_t10_check_price_eq_order_price.py`（含「已知坏形状必须报违规」+「集合恰好等于 3 个函数键」双向） |
| 129 | 🚧 | T-真 | 🚧（不变） | 本处已修（`row_factory` + 按列名），但**该类未普查**：`src/` 仍有 **18 处** `SELECT *` | 实跑 `grep -rn "SELECT \*" src/ --include=*.py` → 18 行 · `execution_ledger.py:225` / `portfolio.py:92` 已设 `row_factory` ⇒ 安全；`ml/data_pipeline.py:201` / `ml/minute_collector.py:351` / `web_server.py:2431` 走 pandas 取名 ⇒ 低危；**同族另一形**在 `scripts/backup_factor_pnl_table.py:47`（`INSERT INTO nb.T SELECT * FROM main.T`，配**硬编码** DDL） |
| 96 | 开 | T-幽 | ✅ | 消费侧已改读 `stock_daily_qfq`（全市场有值），并补了技术指标与「非交易日回退」；⛔ 旧表 `stock_daily` 的四列**仍是 100% NULL**（那是另一个存量问题） | `src/cli/analyze_commands.py:205-281`（`repo.latest_qfq_date(date.today())` + `get_daily_qfq_by_date` + 不写 `or 0`）· 实跑库：`stock_daily_qfq @2026-09-24` 2234 行 / `total_mv` 非空 1491 / `pe_ttm` 1025；同日 `stock_daily` 7069 行 / `total_mv` **0**、`pe_ttm` **0** |
| 98 | 开 | T-真 | 开（不变） | 「可观测」那半**已做**（`first_success` 标 `attrs["source"]` + 口径切换 WARNING + 取不到标 `unknown`）；**「混用」本身仍在**：主源 akshare `adjust="qfq"` 与兜底 Sina 不复权**写进同一张 `stock_daily`** | `src/data/sources/source_chain.py:45/71`（`result.attrs["source"] = name`）· `src/data/sources/sina_client.py:1536-1550` · `src/data/market/stocks.py:118-142`（主源 `adjust="qfq"`，兜底 `SinaClient` 不复权，两者都 upsert 进 `stock_daily`）· `src/agent/factor_backtester.py:459` 把 `stock_daily.close` 当 `close_nom`（不复权）用 |
| 99 | 开 | T-真 | 开（不变） | 限流**仍是 per-instance**：`_last_request_time = 0.0` + 每个 symbol 新建 client ⇒ 首次调用 `elapsed` 巨大 ⇒ 不 sleep | `src/data/sources/sina_client.py:448` · `:455-469`（`elapsed = monotonic() - 0.0`）· `src/data/market/stocks.py:140-141`（`SinaClient(cache_enabled=False, rate_limit_per_minute=300)` 建在 `fetch_stock_daily` 内）· 全仓 `SinaClient(` 新建点 ≥20 处（含循环内） |
| 100 | 开 | T-设 | 开（不变） | 方法被**有意保留**，docstring 逐字声明保留理由与「不要用它做估值筛选」 | `src/data/storage/repositories.py:96-104` 逐字「⚠ **不要用它做估值/市值类筛选**（#96）… 本方法默认 `limit=5000` 会**截断**掉 6,879 的宇宙 … 全市场有值的日线在 `stock_daily_qfq` ⇒ 用 `get_daily_qfq_by_date()`。（保留本方法：`stock_daily` 仍是其他域的合法来源；见 work-style-tier-not-delete。）」· 生产消费者实测 = 0（只有 `scripts/_selfproof_fix96.py:37`） |
| 101 | 开 | T-真 | 开（不变） | `while remaining > 0` **无上界**，而 `is_trading_day` 对越界日期恒 `False` ⇒ 永久热循环（无 sleep） | `src/utils/calendar.py:180-184`（无界的 `while`）· `:132-135`（`self._calendar.get(d, False)`）· 实跑读缓存 `<EXCLUDED_DATA_ROOT>\trading_calendar.json`：**8797 个日期，max = 2026-12-31** · ⚠ 放大器：`:54-71` `_load_cache` **只判 dates 非空**、⛔ 无「horizon 过期」判据 ⇒ 该缓存**永不自愈** |
| 102 | 开 | T-真 | 开（不变） | `abs(v) > 1` 启发式原样在：原始值 `1`（应为 0.01%）被返回成 `1.0`（100×） | `src/data/money_flow.py:445-454`（`return round(v / 100, 2) if abs(v) > 1 else round(v, 2)`）· 5 个调用点 `:129-133`（main_net / super_large / large / medium / small） |
| 103 | 开 | T-真 | 开（不变） | `fund_holdings` **确实无公告日**：schema 是 `quarter + created_at`（采集时间），实测 217 万行 | 实跑 `PRAGMA table_info(fund_holdings)` → `['id','fund_code','fund_name','manager','stock_code','stock_name','ratio','shares','market_value','quarter','created_at']`，`rows = 2,172,948` · `src/data/market/fund_holdings.py:58-69`（幂等 CREATE，同样无 ann_date）· ⚠ 本条 `fundamentals` 那半 **未核**（`market_data.db` 无该表；见 §E） |
| 105 | 开 | T-幽 | ✅ | 两个半都补了：①`turnover` 检查由「OBS + base=None ⇒ 永不告警」升为 **INV**；②新增 `--full-history` 无日期窗口全表扫描，并已接进 `backup_task.bat` | `scripts/data_integrity_sentinel.py:226`（`FULL_HISTORY_INV`）· `:237`（`evaluate_full_history`）· `:343/373-377`（`--full-history` CLI）· `backup_task.bat:47` 有注释接线 · 出处提交 `f1ea685` ∈ HEAD |
| 106 | 开 | T-真 | 开（不变） | 6 项里 **1 项已修、5 项仍在**（逐项读码，见 §C-106） | 逐项见 §C 表 |

---

## C. T-真 的「做完判据」清单（一条命令 + 期望）

> 通用口径：⛔ 每条都要**双向**（改对/改错各有一格会红），且拿**已知坏样本**喂一遍证明判据非空转。

- **67**：`python -c` 扫 `sim_trades/executed_at`、`sim_orders/placed_at/filled_at` 两种分隔符计数；期望**两个计数之一为 0**（统一口径）。另加一条：`grep -rn "LIKE '20..-..-.. ..:" src scripts` 期望 0 命中（今日实测 `clean_trades.py:10,12` 命中 2）。
- **70**：新增断言测试「同一 symbol 的时间序列才可算 realized_vol」：喂 5000 行**混合 symbol** 的分钟线 ⇒ 期望**不产出** `realized_vol`；喂单 symbol ⇒ 产出。`advance_ratio`：期望分母可追溯到 `market_breadth.up_down_ratio`（全市场家数），不是 3 个指数。
- **71**：`grep -c "portfolio_name=" src/agent/trading_daemon.py` 与 `_record_trade_memory(` 调用点数**相等**；期望 9/9（今日实测 2/9）。
- **72**：`grep -c watchdog_ctl watchdog.bat` 期望 ≥1 且 `grep -c "timeout.exe" watchdog.bat` **= 0**（⚠ 该文件头自声明 **pure ASCII** ⇒ 只能加 ASCII 行）。运行判据：连续 3 个"秒退"周期内 `watchdog.log` 新增 DOWN 行 ≤ 1。
- **77**：把 `crashed`/`frozen` 两条也串上 `and not _post_market_active()`；判据 = 单测：`_post_market_running=True` 时三条分支**都不调** `start()/force_restart()`（期望 0 次调用）。
- **79**：`/api/health` 在「最近交易日 = 上一交易日且差 ≤ 4 天」时**不扣分**；判据 = 单测喂 `latest=上周五`、`today=本周一` ⇒ 期望 `score == 100`。
- **82**：把 gen 校验**下移到**每个 `place_order` 之前（或 `_execute_trading_cycle` 内每个阻塞 I/O 之后）。判据 = AST 不变式测试：`_execute_trading_cycle` 内「最后一次 `get_stock_quotes`」到「第一次 `place_order`」之间**必须**存在一次 `self._generation` 比较。
- **87**：删掉/改写不可达路径（`pf._session.commit()` 与 `_redeploy_cash` 二选一）。判据 = 新测：sqlite3 路径下 `_auto_prune_positions` 全程**不抛** `AttributeError`，且 `_redeploy_cash` 真被调用（用 mock 计数 ≥1）；worktree 旧代码该测必红。
- **89**：日期口径改为 `strftime("%Y-%m-%d")`（或 `date()`）；判据 = 新测喂真库 3 个交易日 ⇒ 期望 `up_ratio > 0` 且 `days_below_20` 不因"0 行"而恒 3；反向：喂 3 天真跌市 ⇒ 期望仍能置 `panic`。另需一条「谁负责复位 `panic_mode`」的判据（当前无复位路径）。
- **91**：`portfolio.execute_sell` 加 T+0 ETF 豁免（与 `trading_daemon.py:1631` **共用同一份**判定，⛔ 不许造第二套）。判据 = 新测：`511/513/518` 当日买入当日 `sell` 期望成交；`510/512/588/159` 同日卖出期望仍被拒（双向）。
- **95**（逐项）：
  1. `trading_daemon.py:2237` 期望是**同源可卖数**，不出现 `available_qty or total_qty`；判据 = grep 计数 0 + 一条「造 T+1 违规单」的反向测试保持红。
  2. `_get_stop_loss_pct` 判据 = 单测：`_ATR_CACHE[sym]` 使 `atr*1.5 < floor` 时期望返回 **floor**（更紧），现在返回 `max(floor, ...)` ⇒ 必红。
  3. `goal_ledger` 追高闸判据 = 单测：`signal` 的 reason **不含** `%` 但 `signal["chg"]=9.0` ⇒ 期望**否决**；今日代码取 `chg=0.0` ⇒ 必放行（必红）。
  4. 判据 = 单测：控盘 `cscore>0.7` 后 `sig["confidence"]` **变大**（今日只改局部 `conf`）。
  5. `pending_orders` 判据 = 单测：`created_at` 早于 N 天的 `pending` 买单纯 `_has_pending_buy` 期望 **False**（今日恒 `True`）；并给清理策略配上计数告警。
  6. ✅ 已完成：`execution_ledger.py:478` 已带 `AND redeemed=0`。
  7. 判据 = 单测：`688xxx` 买 **201** 股期望**通过**（`get_board_lot_rule` 返 `(200,1)`）；今日 `_lot_size`=200 + `qty % lot != 0` ⇒ 抛 `LedgerValidationError`（必红）。两套实现须收敛成一份。
- **98**：判据 = ①`stock_daily` 的写入口**只有一个**且口径写进列（或拆表）；②一条「同一 symbol 跨日取到不同复权口径」的测试期望**报错而非静默写入**。⚠ 实测补充：`stock_daily` 历史行**是原始价**（600519 2016-01-04 = 210.02 vs qfq 166.56；000333 = 29.72 vs 13.46）⇒ 今日主源 `adjust="qfq"` 一旦对历史窗口重跑，**会就地覆盖原始价**，这条正是污染入口。
- **99**：判据 = `_last_request_time` 改为**模块级/类级共享**（或 client 单例复用）；单测：连续两个**不同** client 各发一次请求，期望第二次被限流（今日必不 sleep）。
- **101**：判据 = ①缓存 horizon 判据（`max(dates) < today + 90d` ⇒ 视为过期并重取）；②`add_trading_days` 越过 `_trading_dates[-1]` 时**抛异常**而非自旋。单测：喂 `d=date(2026,12,31), n=1` 期望抛/快速返回（今日会**挂死** ⇒ 用 `timeout` 包装跑）。
- **102**：判据 = 单测：`_parse_pct("1")` 期望 `0.01`（今日返 `1.0`）；`_parse_pct("-350")` 期望 `-3.5`；并补一条「源真的给 1（=1%）」与「源给 100（=1%）」的歧义处置（要么显式单位列，要么拒绝落库）。
- **103**：判据 = `fund_holdings` 增列 `ann_date`（或 `report_date`）来源明确为**公告/报告期**，`created_at` 降为元数据；单测：回补 2016 时该列**不得**被写成采集日。
- **106**（逐项）：
  1. ✅ 已修：`sina_client.py:228-241` 新增 `_sina_kline_datalen_for`（按区间推算，夹 [10,5000]）。
  2. 判据 = 单测：造 `db_size=300MB / max_mb=200` ⇒ 期望删除 ≈33%（今日删 67%）；`sqlite_cache.py:115-121` 的 `target_rows` 被当 `LIMIT` 用错。
  3. 判据 = 单测：bar 缺 `t` 时期望**跳过该 bar**而非整 symbol 中断（`itick_client.py:181` `min(b["t"] for b in bars)`）。
  4. 判据 = 单测：取当日**未收盘**的日线时期望**不写 24h 缓存**（`sina_client.py:1552-1555` 只判 `close>0`）。
  5. 判据 = 单测：`4xx/8xx/920x` 期望前缀为**北交所**而非 `sz`（`sina_client.py:1163` `prefix = "sh" if code[0] in ("5","6") else "sz"`，同形还有多处）。
  6. 判据 = 列契约测试：`_fetch_daily_akshare` 期望 `date` 是**字符串**、含 `pre_close`、`turnover` **不填 `0.0`**（`sina_client.py:1177-1180` 目前对缺失列一律 `df[col] = 0.0`）。

## D. T-裁 清单（要用户决定什么 + 我的建议）

- **#125 `backlog_status._is_done` 子串匹配**（⏳ 待裁）
  - 要用户决定：**要不要改判据**、以及**先量后改还是先改**。
  - 现状证据：`⏳ 待裁` 行逐字写「判据应为「读**首标记** + 无标记默认拒绝」，但 `⚠` 不在任何一份名单里，改它会**整体移动头条数 226**」。
  - ⚠ 这里有一个**顺序陷阱**：`⚠` 这个符号在本账本里**既是"未收口"也是"注意"**（大量正文用它作行内强调）⇒ 先改判据会**同时**改变「未收口总数」与「已收口总数」，而当前 `233` 这个数字是**旧判据下的**。⇒ 我建议：**先只读量化**（把两套判据各跑一遍、输出按节的 +/- 明细表），**看到 delta 再决定**；⛔ 不要在没量 delta 的总体上改。
  - 我的倾向：**采纳**新判据（读首标记 + 无标记默认拒绝），因为「子串匹配」会让正文里的「仍留」把条目洗成已完成（方向是**漏报**），比多报更贵；但**必须**配一条「无标记 ⇒ 拒绝」的反向格，否则又变成单向守卫（准则 18）。

## E. T-核 清单（缺什么 + 卡点）—— ⛔ 不写成结论

- **#103 的 `fundamentals` 那一半**：卡点 = `market_data.db` 里**没有 `fundamentals` 表**（实跑 `PRAGMA table_info(fundamentals)` → 空；`sqlite_master` 里也无），`src/data/storage/models.py` 的 `__tablename__` 清单里也没有。**缺**：它到底指哪张表（`finance_pit`？某个 `scripts/` 自建表？还是仅存在于 ORM/文档）。⇒ 我这半边**未核**，⛔ 不判它真/假。`fund_holdings` 那半边已实测确认（见 §B）。

## F. 覆盖自查：分配 SEC 逐节条数 → 已读 → 已判（三数必须相等）

| SEC | 分配 | 已读 | 已判 | 一致 |
|---|---|---|---|---|
| SEC32 | 6 | 6 | 6 | ✓ |
| SEC33 | 4 | 4 | 4 | ✓ |
| SEC34 | 11 | 11 | 11 | ✓ |
| SEC35 | 9 | 9 | 9 | ✓ |
| **合计** | **30** | **30** | **30** | ✓ |

逐条已读清单（一个未跳）：
- SEC32：66 · 67 · 68 · 69 · 70 · 71
- SEC33：72 · 77 · 79 · 82
- SEC34：85 · 86 · 87 · 89 · 91 · 95 · 125 · 126 · 127 · 128 · 129
- SEC35：96 · 98 · 99 · 100 · 101 · 102 · 103 · 105 · 106

⛔ 无跳过。⚠ 异常两项（不属于跳过，已单列）：①`#103` 的 `fundamentals` 半**未核**（§E）；②`#67` 的「38% 漏掉」**被实测收窄**（§G①）。

## G. 我认为队长/账本错的地方（附实测）

**① ⚠ 账本对 `#67` 的影响断言**「任何 `LIKE`/`BETWEEN`/`substr` 查询静默漏掉一个群体（≈38% 成交）」—— **方向对、范围被夸大**。
- 实测（本机 sqlite3）：`'2026-07-28T11:57:35' BETWEEN '2026-07-01' AND '2026-07-31'` → **1**（命中）；`BETWEEN '2026-07-01 00:00:00' AND ...` → **1**（命中）；`date('...T11:57:35')` → `2026-07-28`（两种格式都对）；`substr(x,1,10)` → 两种格式都得同一个日期。
- ⇒ **`BETWEEN` / `date()` / `substr()` 对两种格式是格式无关的**，账本这三类里有两类半不成立。
- ⇒ 真正会漏的**只有空格字面量 `LIKE`**。这类在本仓**确实存在**且我找到了实例：`clean_trades.py:10` `LIKE '2026-08-10 15:14%'`、`:12` 同形。
- ⭐ 建议队长把该行影响改成「**空格字面量 `LIKE` 会漏**（实例：`clean_trades.py:10,12`）」，⛔ 不要留「任何 LIKE/BETWEEN/substr 都漏」——否则下一轮会有人按错判据去改一堆本来没坏的查询（准则 18 的「按见过的形状造守卫」）。

**② ⚠ `#127` 的「22 处」与我实跑的「13 处」不可比 ⇒ 我没写成「实测订正」。**
- 我按**更严**的类别判据（`json.load` 所在 `Try` 的 handler **直接** `return` 一个裸 `{}`/`[]`/`None`/`0`）实跑得 **13 处**；账本的 22 处口径更宽（含嵌套/非裸返回，如 `pd.DataFrame(...)`）。
- ⭐ 两个数**都不假**，是**口径不同**——正如本仓已有的教训「**无法区分『变了』与『口径不同』**」。⇒ 建议账本把 `#127` 行改成**附上那条命令**（账本自己已写「写命令别写数字」），并删掉会腐烂的字面量 22。

**③ ⚠⭐ 「同一缺陷多处编号、三处已关而自动汇总读的那处没关」在我这片**确实存在**，且**方向比预想的更常见**：
- 自动汇总（`open_by_section.md` / `backlog_status`）**只读 §十 的状态格**；§九 的专项表（`D1′/D3′/T3/T4/…`）有**自己的一列状态**，是**第二个真相源**，且**从未与 §十 回写同步**。
- 本片实例：`#85`＝§九 `T2′`（§九 逐字「✅ 已修（幽灵，随 `T2` 关闭）」）而 §十 `85`＝「开」；`#86`＝§九 `T3`（§九 逐字「✅ 关闭（前提不成立）」）而 §十 `86`＝「开」。
- `#96` 更典型：同一缺陷在 **3 个位置**（`:2078` §九 `D1′`「未修」· `:2112` 总览引用 `D1′` · `:2347` §十 `96`「开」），而**代码早在 `a2a3fe8` 就改了**、`f1ea685` 的提交信息逐字写着「总账行 767 状态过期」。
- ⇒ 建议：自动汇总**加一条 §九/§十 状态一致性检查**（同一缺陷的 §九 行状态与 §十 行状态不一致就报告），否则「一个缺陷多处编号」会持续产生**双份未收口**（或双份已收口）。

**④ ⚠ 一条对全片有用的**环境事实**（供其它分片复用）**：
- 跑着的 `web_server` = PID 46072，起始 **2026-09-25 13:06:30**（`Get-CimInstance Win32_Process` 实跑）。我扫了 `src/` + `scripts/`（全部 `.py`）**mtime > 13:06:30 的文件 = 0** ⇒ 今天 00:xx–12:54 的所有修复**都在跑着的那份里**（准则 14 的活体核对，⛔ 不是拿文件系统当证据）。
- ⇒ ⇒ 本片任何「已修」结论都是**对跑着的那份成立**的，不是「只在磁盘上成立」。
- ⇄ 但**反向**也有一条：`pending_orders` **至今没有 `retry_count` 列** ⇒ `AsyncOrderManager._init_table()` 的迁移**从未在生产库上跑过**；原因 = 今天 `/api/health` 报 `daemon.status = "non_trading_day"`（实跑）⇒ `_tick` 在 `trading_daemon.py:454-457` **提前 return**，`AsyncOrderManager()`（`:635`）今天**从未被构造**。⇒ ⛔ 「`#129` 加列即崩」的那条路**今天没被触发**，不是因为它不存在。
