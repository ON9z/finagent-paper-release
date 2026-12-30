# APPLY G5 —— 应用判决（SEC32 · SEC33 · SEC34 · SEC35，30 条）

> 取数：`logs/tmp_handoff/open_by_section.md` §SEC32/33/34/35（6+4+11+9 = 30）
> → 读我自己上一轮 `docs/handoff-20260925/DIGEST/TRIAGE-G5.md`
> → **逐条重新过 §2 的 K1–K8 清单**，并**重新实测**（代码 / 库 / 测试 / 官方文档），⛔ 不信任何「某报告说已修」。
> ⛔ 本轮只读：库一律 `mode=ro`；未改账本 / 代码 / 记忆；无 git 写。
> ⚠ 表格内不出现竖线字符；首标记只用账本已在用的符号。

## 汇总   close **5** · keep **25** · 合计 = **30**

| 决定 | 条数 | ID |
|---|---|---|
| close | 5 | 66 · 68 · 69 · 85 · 96 |
| keep | 25 | 67 · 70 · 71 · 72 · 77 · 79 · 82 · 86 · 87 · 89 · 91 · 95 · 98 · 99 · 100 · 101 · 102 · 103 · 105 · 106 · 125 · 126 · 127 · 128 · 129 |

⚠ **与上一轮 T-幽 7 条的差异**（两条翻转，⛔ 都不是措辞问题、都是实测证伪）：
- **#105 由 close 翻 keep** —— 上轮把 f1ea685 的 `--full-history` 当成了本行的修复；实测**本行点名的哨兵在另一个文件、原样未动**（详见 §C-K5）。
- **#86 由 close 翻 keep** —— §九 T3 的关闭理由（「`cash_div` 不是税后」）被**官方文档 + 本仓自己的审计产物**双向证伪（详见 §C-K7）。
- #100 由「可关」改 keep（设计类未部署，用户点名要留）；#96 仍 close 但附存量残留与 §九 同步要求。

---

## A. 逐条表

| ID | 现首标记 | 判类 | 决定 | 命中的 K 规则 | 新首标记 | 一句话依据 | 出处（符号名 / 命令 / sha） |
|---|---|---|---|---|---|---|---|
| 66 | 开 | T-幽 | **close** | - | ✅ | 三个 fail-open 洞已全部反向为 fail-loud：`rc==3`（快照不在 HEAD）与 `rc!=0`（扫描器崩）**两个分支都 exit 1**，且扩展名闸已扩为扫描器读集的**超集** | `.githooks/pre-commit` 符号 `if [ $rc -eq 3 ]`（:243 → `exit 1`）与 `if [ $rc -ne 0 ]`（:275 → `exit 1`）· 扩展名闸 `grep -qE '\.(py|json|ya?ml|toml|ini|conf)$'`（:198-200）· `3f1a328` ∈ HEAD（`git merge-base --is-ancestor` 实跑） |
| 67 | 开 | T-真 | keep | - | 开 | 两种时间戳格式**实测仍在**（`sim_trades.executed_at` 两种分隔符并存）；⚠ 但「≈38% 被漏掉」的影响面**按我实测收窄**：`BETWEEN`/`date()`/`substr()` 对两种格式都命中，真正会漏的只有**空格字面量 `LIKE`** | `clean_trades.py:10,12`（`LIKE '2026-08-10 15:14%'`）· 上轮实测 SQL 计数（两种分隔符各自 >0） |
| 68 | 开 | T-幽 | **close** | - | ✅ | 项目自有检测器实跑 **0 offender**，且**已知坏样本自证仍会红**（检测器先被证明会 FLAG 修复前形状，才被信任去断言全局 0） | 本机实跑 `pytest tests/test_no_import_time_db_writes.py -q` → **5 passed**（含 `test_detector_flags_known_bad_source` 断言 hits == [DELETE, UPDATE, commit] 与 `test_no_file_has_unguarded_import_time_db_writes` 的 `offenders == []`）· `3f1a328` ∈ HEAD |
| 69 | 开 | T-幽 | **close** | - | ✅ | `DROP TABLE/VIEW` + `ALTER TABLE` 已进写面正则；`to_sql` 与 **f-string 表名**已走 AST 哨兵（插值洞替换成哨兵字符），并有 14 条回归锁 | `scripts/audit_write_paths.py`（写面正则注释 :70-75 · `TO_SQL_METHOD` :85 · `FSTRING_HOLE` :94）· 本机实跑 `pytest tests/test_write_path_guard.py -q` → **14 passed** |
| 70 | 开 | T-真 | keep | - | 开 | 三处「构造性真」**逐条读码确认仍在**：`realized_vol` 跨 5000 行**不同股票**算（恒 high）；`advance_ratio` 分母只有指数；无「未执行样本」判据 | `src/agent/review_system.py` `MarketEcology.analyze`（`SELECT close FROM minute_bars ... LIMIT 5000` → `np.std(np.diff(np.log(prices)))`） |
| 71 | 开 | T-真 | keep | - | 开 | 9 个 `_record_trade_memory` 调用点里 **7 处仍不传 `portfolio_name`**（默认 `""`）⇒ 学习栈对鳄鱼账户仍盲 | `src/agent/trading_daemon.py` 调用点 `:1899`/`:2255` 传，`781/1991/2764/2794/2825/2898/3131` 不传（上轮 AST 扫描） |
| 72 | 🚧 | T-真 | keep | **K8** | 🚧 | A7 行**自述**「真实剩余只有 `#72` = 纯接线缺口」；实测 `watchdog.bat` 对 `watchdog_ctl` 的引用 = **0**，四处 `timeout.exe` 原样在 | 上轮实跑 `grep -n -E "watchdog_ctl" watchdog.bat`（0 命中）· 工具与测试都已就绪（`scripts/watchdog_ctl.py` · `tests/test_watchdog_budget.py`） |
| 77 | 开 | T-真 | keep | **K5** | 开 | **三条重启分支只修了一条**：`stopped_stale` 带 `and not _post_market_active()`，而 `crashed` / `frozen` 两条直接 `force_restart()/start()`；`_post_market_active()` 自身**无上界** | `src/web_server.py` 重启三分支（上轮逐行复核）· §九 :2043 `D3` 行仍逐字「未修」 |
| 79 | 开 | T-真 | keep | - | 开 | `days_old > 2` 无交易日历 / 周内感知 ⇒ 周一与长假后首日恒定扣分 | `src/web_server.py`（`MAX(date) FROM stock_daily WHERE close>0` + `days_old > 2`）· `src/agent/fact_checker.py` 同一形状 |
| 82 | 开 | T-真 | keep | - | 开 | 代际校验**只在一处**（采集块之后），从该点到 `_execute_trading_cycle` 内的 `place_order` 之间**再无 gen 校验** ⇒ stale tick 仍可带旧价下单 | `src/agent/trading_daemon.py`（`gen_at_entry` / 唯一校验点 / 进入 cycle 点，上轮逐行复核） |
| 85 | 开 | T-幽 | **close** | - | ✅ | 因（`take_snapshot` 必抛 `IntegrityError`）已修 ⇒ 果亦消；**且 daemon 侧连次序也改了**（先写成交记忆、再拍快照），故「记忆被连带吞掉」不可能再发生 | §九 **:2060 `T2′` 行**逐字「✅ 已修（幽灵，随 `T2` 关闭，2026-09-24 23:4x）」· `src/simulation/portfolio.py` `take_snapshot` 的 INSERT 列含 `cumulative_pnl` 与 `num_trades_today`（注释「#84 修(09-18)」）· `src/agent/trading_daemon.py:1895-1905`（「#84 修(09-18): 先写记忆, 再拍快照」）· 本机实跑 `pytest tests/test_snapshot_insert_columns.py` 通过（含 NOT NULL 断言） · ⚠ **残留**见 §B-2 |
| 86 | 开 | T-幽 | **keep** | **K7** | 开 | §九 T3 的关闭理由「`cash_div` 不是税后、tax/div 恒 = 1.0000」**被证伪**：官方文档写 `cash_div` = 每股分红（**税后**）、`cash_div_tax` = 每股分红（**税前**）；本仓审计产物自己写着实施行 **79/172 两列不等**、且**只有 2015 年起才相等**；全仓**无一处读 `cash_div_tax`** | ① 2026-09-25 实取 tushare 官方文档 `tushare.pro/document/2?doc_id=103`（输出参数表逐字）· ② `scripts/_div_audit.out.txt`「实施行里 cash_div != cash_div_tax 的 = 79 / 172」+ 600036.SH 20141231 `0.6365` vs `0.67` · `scripts/_div_audit2.out.txt` 年段表「2005-2009 不等 38/39 · 2010-2014 不等 44/44 · 2015 起不等 0/46」· ③ 实跑 `grep -rn "cash_div_tax" src/ scripts/ tests/` 只命中上述两份审计产物（`src/` 零命中）· ④ §九 :2061 `T3` 行（该行仍写「✅ 关闭（前提不成立）」⇒ **该格需要订正**） |
| 87 | 开 | T-真 | keep | - | 开 | `_session` 在 sqlite3 路径**确实从未赋值** ⇒ `pf._session.commit()` 必抛 `AttributeError`，且异常被 `except` 吞成 debug ⇒ `_redeploy_cash` 不可达（死代码） | `src/simulation/portfolio.py` `__init__`（`return` 早于 `self._session = ...`）· `src/agent/trading_daemon.py`（`pf._session.commit()` → `self._redeploy_cash` → `except Exception` 吞掉） |
| 89 | 开 | T-真 | keep | - | 开 | 日期口径不匹配**实测**（`%Y%m%d` 查 ISO 列恒 0 行）⇒ `ratio=0` ⇒ `days_below` 恒 3 ⇒ `panic=True` **且无复位路径** | `src/agent/risk_manager.py`（`strftime("%Y%m%d")` + `global_state.panic_mode = True`）· 消费点 `src/agent/trading_daemon.py`（`return` ⇒ 整 tick 阻断） |
| 91 | 开 | T-真 | keep | - | 开 | daemon 侧 T+0 豁免**在**，但 `portfolio.execute_sell` **无条件**用 `available_qty` 卡 ⇒ SELL 被拒，豁免是死的（两套实现不收敛） | `src/agent/trading_daemon.py`（`is_t0_etf` 跳过 T+1 闸）· `src/simulation/portfolio.py` sqlite3 路径（`available_qty < quantity` → `Insufficient shares`；全文件 grep `511/513/518` = 0 命中，上轮实测） |
| 95 | 开 | T-真 | keep | **K5** | 开 | 7 项里 **1 项已完成、6 项仍在** | `src/simulation/execution_ledger.py` `redeem_repos` 已带 `AND redeemed=0`（该项转已完成）；其余 6 项上轮逐项读码 |
| 96 | 开 | T-幽 | **close** | - | ✅ | 症状（筛选器五个预设全空）**已消**：唯一生产消费者已改读 `stock_daily_qfq`，旧表在生产消费者数 = **0**；且有「已知坏路径必须仍返回空」的回归锁 | `src/cli/analyze_commands.py` `latest_qfq_date` / `get_daily_qfq_by_date`（:221-222）→ `screen_stocks`（:281）· 本机实跑 `pytest tests/test_screen_data_source.py -q` → **21 passed**（文件头自记 `test_bad_path_*` = 已知坏版本自证）· `a2a3fe8` ∈ HEAD · `f1ea685` ∈ HEAD · ⚠ **残留 + §九 同步要求**见 §B-1 |
| 98 | 开 | T-真 | keep | - | 开 | 「可观测」那半已做；**「混用」本身仍在**：主源 `adjust="qfq"` 与兜底 Sina 不复权**写进同一张 `stock_daily`**（历史行是原始价） | `src/data/market/stocks.py`（主源 qfq / 兜底 `SinaClient`）· `src/data/sources/source_chain.py`（`attrs["source"]`）· 上轮实测：600519 2016-01-04 原始价 vs qfq 不同 |
| 99 | 开 | T-真 | keep | - | 开 | 限流**仍是 per-instance**（`_last_request_time = 0.0` + 循环内新建 client ⇒ 首次 `elapsed` 巨大 ⇒ 不 sleep）⇒ 全市场回补实际无节流 | `src/data/sources/sina_client.py`（`_last_request_time` 与 `elapsed` 计算）· `src/data/market/stocks.py`（`fetch_stock_daily` 内新建 `SinaClient(...)`） |
| 100 | 开 | T-设 | **keep** | **K1** | 开 | 设计已定（保留本方法、不要再用于估值 / 市值类筛选）**但部署只落在消费侧**；本行点名的两处行为**原样未动**：`limit: int = 5000` 仍会**静默截断**且无任何截断告警，docstring 只写「不要用」而**没有运行时闸也没有测试锁** | `src/data/storage/repositories.py` `get_daily_by_date`（docstring 逐字「保留本方法 … 见 work-style-tier-not-delete」+ `limit: int = 5000`）· 生产消费者 = 0（上轮实测，仅 `scripts/_selfproof_fix96.py`） |
| 101 | 开 | T-真 | keep | - | 开 | `while remaining > 0` **无上界**，而 `is_trading_day` 对越界日期恒 `False` ⇒ **永久热循环（无 sleep）**；日历缓存 max = 2026-12-31 且**无 horizon 过期判据 ⇒ 永不自愈** | `src/utils/calendar.py`（无界 `while` / `self._calendar.get(d, False)` / `_load_cache` 只判 dates 非空）· 实跑读 `<EXCLUDED_DATA_ROOT>\trading_calendar.json`（max = 2026-12-31，上轮） |
| 102 | 开 | T-真 | keep | - | 开 | `abs(v) > 1` 启发式原样在：原始值 `1`（应为 0.01%）被返回成 `1.0`（100×） | `src/data/money_flow.py` `return round(v / 100, 2) if abs(v) > 1 else round(v, 2)`（5 个调用点） |
| 103 | 开 | T-真 | keep | **K3** | 开 | `fund_holdings` 那半**已实测确认**（schema 无公告日，2,172,948 行）；**`fundamentals` 那半未核** ⇒ 判不了不是结论 | 上轮实跑 `PRAGMA table_info(fund_holdings)`（列清单无 `ann_date`）· `market_data.db` 无 `fundamentals` 表、`models.py` 无该类（⇒ 先定「指哪张表」） |
| 105 | 开 | T-幽 | **keep** | **K5** | 开 | **本行点名的哨兵原样未动**：`pipeline.py` 单位哨兵仍只查 600519 最新一行（`_check_data_quality`）、跨源对照仍 5 只 canary × 单 `target_date`（`_CANARY_CODES`）；f1ea685 修的是**另一个仪器**（`data_integrity_sentinel.py --full-history` 全表 INV 扫描），其 INV 表里**没有跨源单位对照** ⇒ 不覆盖 #229 那类单位污染 | `src/data/pipeline.py` `_check_data_quality`（`code='600519' ... ORDER BY date DESC LIMIT 1`）· `_CANARY_CODES = ("600519","688981","300750","000001","601318")` 与 `_check_zzshare_crosscheck(target_date)` 单日循环 · §九 :2087 `D10′` 行仍逐字「未修」 · ⇄ 已做的另一半：`scripts/data_integrity_sentinel.py`（`FULL_HISTORY_INV` / `evaluate_full_history` / `--full-history`）+ `backup_task.bat:47` 接线（这两条我读码确认在位） |
| 106 | 开 | T-真 | keep | **K5** | 开 | 6 项里 **1 项已修、5 项仍在** | `src/data/sources/sina_client.py` 新增 `_sina_kline_datalen_for`（该项已完成）；其余 5 项（cache 淘汰算错 / itick `min(t)` / 残 bar 写缓存 / 北交所前缀 / akshare 列契约）上轮逐项读码 |
| 125 | ⏳ | T-裁 | keep | **K2** | ⏳ | **待用户裁**：判据改动会**整体移动头条数**（`⚠` 既是「未收口」也是行内强调）⇒ ⛔ 不许先改判据再量 | `docs/backlog-master-20260917.md` §十 125 行逐字（「改它会整体移动头条数 226」）· 我的建议：**先只读量化两套判据的 delta**（按节 +/- 明细），再决定；若采纳新判据，**必须配「无标记 ⇒ 拒绝」的反向格** |
| 126 | ⏳ | T-真 | keep | - | ⏳ | `failed` 终态**仍无任何清理路径**：清理脚本只删 `pending`，计数器也只数 `pending` ⇒ **单调累积**（准则 13） | `clean_test_orders.py` 逐字 `DELETE FROM pending_orders WHERE status='pending'` · `src/simulation/async_orders.py` `get_pending_stats` → `WHERE status='pending'` · 上轮实跑库：状态分布只有 `cancelled`/`filled`（今日 `failed` 尚未开始累积，⛔ 不是不会累积） |
| 127 | ⏳ | T-真 | keep | **K5** | ⏳ | 该类**只修了 2 处**；我按更严的**类别**判据实跑仍得 13 处（账本的 22 处口径更宽，两个数不可比） | 上轮 AST 类别扫描（`json.load` 所在 `Try` 的 handler **直接** `return {}`/`[]`/`None`/`0`）→ 13 处 · 逐点读码：`account_optimizer.py`（`except: return {}`）· `constraint_judge.py`（`except: return []`）· `sqlite_cache.py`（`return None`） |
| 128 | ⏳ | T-真 | keep | **K8** | ⏳ | 状态格**自述**「⏳ 待办（已上闸）」；8 个行位点**一处未改**（本轮只登记 + 上闸） | 实跑 grep：`orchestrator.py::_stage_act`（4 行）· `paper_broker.py::_validate_order_for_execution`（2 行）· `backtester.py::run`（2 行）· 闸门测试 `tests/test_t10_check_price_eq_order_price.py`（含双向夹逼） |
| 129 | 🚧 | T-真 | keep | **K5 + K8** | 🚧 | 本处已修（按列名 + `row_factory`），但**该类未普查**：实跑 `grep -rn "SELECT \*" src/ --include=*.py` 仍 **18** 行；同族**静默形**（`INSERT ... SELECT *`）另有一处配硬编码 DDL。状态格**刻意**用 🚧 自述「有未收 residual」 | 上轮实跑 grep（18 行）· `scripts/backup_factor_pnl_table.py`（`INSERT INTO nb.T SELECT * FROM main.T`）· `docs/backlog-master-20260917.md` §十 129 行逐字（「⚠ 首标记刻意用 🚧 而非 ✅」） |

---

## B. close 的留底（用户点名；新首标记 + 依据 + 出处）

1. **#96** —— ✅。依据 + 出处见上表（`analyze_commands.py` 消费侧改读 qfq · `tests/test_screen_data_source.py` 21 passed · `a2a3fe8`/`f1ea685` ∈ HEAD）。
   ⚠ **残留（必须与本行一起留底）**：`stock_daily` 的四列**仍 100% NULL** —— 本机实跑 `select count(*), sum(pe_ttm is null), sum(pb is null), sum(total_mv is null), sum(circ_mv is null) from stock_daily` → **11,608,889 行，四列非空数全 0**。该事实仍登记在 `src/data/storage/repositories.py:96-104` 与 `:147` 的 docstring（qfq 方法的「为什么读它（#96）」一节）；**数据侧增量另见 #98 / #145 / `data_integrity_sentinel` 基线** ⇒ ⛔ 本行 close **不等于**「四列已填」。
   ⚠ **§九 同步要求**：§九 **:2078 `D1′` 行**与 §十 96 行是**同一个缺陷的两格**，`:2078` 仍逐字写「未修」；本行 close 后**必须把该格一并更新**，否则两个真相源继续分叉（这正是 `W34③` 记的结构性根因）。⚠ 另：总账 :3101 批次表已把 #96 记为「复核后确认他人已修 1」—— 三格两说。
2. **#85** —— ✅。依据 + 出处见上表。
   ⚠ **残留**：`src/agent/orchestrator.py` 里 `portfolio2.take_snapshot(target_date)`（:1857）**仍在一个 `except Exception: pass` 内**（同 try 里还有 `process_pending_orders` 与 p2 执行）⇒ 「快照/计数被静默吞」的**形状仍在**，只是**因已修而不可达**（准则 20）。该形状属 #169 / #127 一类，本行不再持有。
3. **#66 / #68 / #69** —— ✅。三条都是「守卫已落地 + **有已知坏样本自证**」，我**本机实跑**过它们各自的测试（5 / 14 / 快照列 21 中之一）⇒ 不是转述。

---

## C. keep 清单（按 K 规则分组；写清「还差什么才算完」）

### K1 —— 设计已定但未部署（1）
- **#100**：还差什么 —— 要么给 `get_daily_by_date` 的**截断加运行时告警**并配一条「截断必须报」的测试，要么把它降级为**显式白名单调用**（当前「不要用」只活在 docstring 里）。⚠ 用户原话「设计类等没有部署的要留下」⇒ 未部署前不许闭。

### K2 —— 待用户裁（1）
- **#125**：还差什么 —— 用户裁「改 / 不改」；若改，**先只读量化**两套判据的 delta（按节 +/- 明细），并**必须配「无标记 ⇒ 拒绝」的反向格**（否则又是单向守卫，准则 18）。

### K3 —— 未核（1）
- **#103**：还差什么 —— 先定「`fundamentals` 指哪张表」（`market_data.db` 无该表、`models.py` 无该类），再补 `ann_date`/`report_date` 并把 `created_at` 降为元数据。⚠ 另一半（`fund_holdings`）已实测确认。

### K5 —— 半个修复（6）
- **#77**：还差什么 —— 把 `crashed` / `frozen` 两条也串上 `and not _post_market_active()`，并给单测（`_post_market_running=True` 时**三条分支都不调** `start()/force_restart()`）。⚠ 这是本片**今天唯一真会碰到持仓账本**的通路（`execution_pipeline.run_postmarket` 不碰 `paper_broker` ⇒ 只读闸盖不住 `exec_orders`/`exec_positions`）。
- **#95**：还差什么 —— 6 项：同源可卖数 / `_get_stop_loss_pct` 取更紧（ATR 小于地板时不许放宽）/ 追高闸 fail-open / 控盘 `conf` 未回写 `sig["confidence"]` / 挂单无过期清理 / 688 板块手数两套实现收敛。
- **#106**：还差什么 —— 5 项：`datalen` 静默截断 / cache 淘汰删 67%（应 ≈33%）/ `itick` `min(t)` 整 symbol 中断 / 未收盘残 bar 写 24h 缓存 / 北交所前缀（`4xx/8xx/920x`）。
- **#127**：还差什么 —— 先把**类别**判据写成一行命令（账本自己已写「写命令别写数字」，删掉会腐烂的字面量 22），再逐点修 13 处。
- **#105**：还差什么 —— 把**跨源单位对照**扩到全表（或至少进 `--full-history` 的 INV 表：本地 volume 与外部源同日比值越界判 FAIL）；否则 #229 那类单位污染在**两个仪器上都看不见**。⚠ **本片最贵的一条**：批次表 :3101 把 #105 记成「已修」，而**被点名的那个哨兵一行没动** —— 是「修了另一个仪器」。
- **#129**：还差什么 —— 按表名普查两类形状（`SELECT *` + 位置解包 / `INSERT ... SELECT *`）；当前只修了 `pending_orders` 一处。

### K7 —— 关闭依据被证伪（1）
- **#86**：还差什么 —— ① 把计税基数两轨收敛到 `cash_div_tax`（**税前**），或 ② 在代码/docstring 显式记「2015 年之前 `cash_div` 是税后」并给一条测试锁；⛔ 在此之前**不许把「前提不成立」留在 §九 T3 行上**（该格需订正）。今日不可达的**唯一原因**是 `first_buy > record_date` 这条前置（准则 20），**不是缺陷不存在**。

### K8 —— 工件自述要继续跟踪（2）
- **#72**：还差什么 —— 把已就绪的 `watchdog_ctl.py` 接进 `watchdog.bat`（⚠ 该文件头自声明 **pure ASCII** ⇒ 只能加 ASCII 行）；判据 = `grep -c watchdog_ctl watchdog.bat ≥ 1` 且 `grep -c timeout.exe watchdog.bat` = 0。
- **#128**：还差什么 —— 把 8 处 `abs(价 − 涨跌停) < 容差` 改成 `>=` / `<=`（3 个函数）；闸门测试已就位。（⚠ 改的是**阻塞语义**，超出「回归#6」授权面 ⇒ 需点名。）

### 其余 T-真（真未做，无额外 K 规则，13 条）
- **#67 / #70 / #71 / #79 / #82 / #87 / #89 / #91 / #98 / #99 / #101 / #102 / #126** —— 每条的「还差什么」见 `TRIAGE-G5.md` §C 的逐条判据（一条命令 + 期望 + 双向夹逼），本轮我复核了**代码侧仍然成立**，⛔ 未逐条重跑那些判据命令。
  ⚠ 其中 **#98 的实测补充**：`stock_daily` 历史行**是原始价** ⇒ 主源 `adjust="qfq"` 一旦对历史窗口重跑**会就地覆盖原始价**，这是污染入口（不是「可能」）。
  ⚠ 其中 **#67 的账本影响断言需改**：⛔ 别留「任何 `LIKE`/`BETWEEN`/`substr` 都会漏 38%」——`BETWEEN`/`date()`/`substr()` 对两种格式都命中，**只有空格字面量 `LIKE` 会漏**（实例 `clean_trades.py:10,12`）。

---

## D. 覆盖自查（三数必须相等）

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

**K1–K8 逐条过**：30 条**全部**过了 K1–K8（不是「我没看到」）。命中分布：K1 ×1（100）· K2 ×1（125）· K3 ×1（103）· K5 ×6（77/95/105/106/127/129）· K7 ×1（86）· K8 ×2（72/128，其中 129 兼 K8）；未命中任何 K 的 13 条已单列（§C 末），它们的共同点是「**真未做**、无到期日、无待裁、非半边」——故按 §0 第一原则**留**。

## E. 本轮我实跑了什么（可复现）

| 命令 / 动作 | 结果 |
|---|---|
| `git rev-parse --short HEAD` / `git merge-base --is-ancestor` ×7 | HEAD = `970b3b8`；`a2a3fe8` / `f1ea685` / `3f1a328` / `75f0f45` / `769844f` / `9953739` / `fe9197e` / `9920292` **全部 ∈ HEAD** |
| `pytest tests/test_no_import_time_db_writes.py tests/test_write_path_guard.py tests/test_snapshot_insert_columns.py -q`（项目 py311） | **40 passed**（10.94s） |
| `pytest tests/test_screen_data_source.py -q` | **21 passed**（5.35s） |
| `sqlite3` 只读（`mode=ro`）连 `<EXCLUDED_DATA_ROOT>\database\market_data.db` | `stock_daily` 11,608,889 行 · 四列非空 **全 0**；`stock_daily_qfq` max(date)=2026-09-24、2234 行（`pe_ttm` 1025 / `total_mv` 1491）；`corporate_actions` **0 行** |
| 读码（符号名） | `portfolio.take_snapshot` · `trading_daemon` 快照块 · `orchestrator` 吞异常块 · `pre-commit` 两分支 · `audit_write_paths` 写面正则 · `data_integrity_sentinel` INV · `pipeline._check_data_quality` / `_CANARY_CODES` · `execution_ledger.apply_dividends` · `corporate_action` docstring |
| `grep -rn "cash_div_tax" src/ scripts/ tests/` | `src/` **零命中**；只命中 `scripts/_div_audit*.out.txt` |
| wigolo `fetch` tushare 官方文档 | `tushare.pro/document/2?doc_id=103` → `cash_div` 每股分红（**税后**）、`cash_div_tax` 每股分红（**税前**） |

⚠ **未复跑**（如实标未核）：`TRIAGE-G5.md` §C 里那 13 条 T-真 的「判据命令」（如 #89 的库查询、#101 的自旋复现、#102 的单测）—— 本轮只复核了**代码侧仍然成立**，未逐条重跑。
