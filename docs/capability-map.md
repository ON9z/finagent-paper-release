# FinAgent 能力测绘 —— 有什么 / 没什么

> **产出时刻**：2026-09-19 11:50–12:15（周六，非交易日）
> **修订 12:15**：并入两路独立分身（调度链审计 / 账户下单链审计）的交叉核对结果 —— 新增 §B0（CLI 流水线休眠）、§A2.1b（handler 链）、§D1b（20 道闸门链）、§D1c（潜在绕闸口）、附表二（交叉核对记录）。
> **唯一目的**：让下一个人（或下一次的我）不必凭印象猜「FinAgent 有什么、没什么」。
> **红线**：本次测绘**只读** —— 不改代码、不写库、不做 git 写、不杀进程。

---

## 0. 证据基础与核验方法（先读这段，否则下面的数字没有意义）

| 证据源 | 取的什么 | 时刻 |
|---|---|---|
| `http://localhost:8888/api/health` | 进程/守护/调度器的**活体**状态 | 2026-09-19 11:58:29 |
| `<EXCLUDED_DATA_ROOT>/database/scheduler_state.json` | 10 个调度事件的**实际执行结果** | 最后交易日 2026-09-18 |
| `Get-ScheduledTask`（Windows 真值） | 20 个 schtasks 的 LastRunTime / LastTaskResult | 2026-09-19 11:57 |
| `market_data.db` 逐表 `MAX(date类列)` + `COUNT(*)` | 表的**新鲜度**与**是否有数据** | 2026-09-19 11:50 |
| `web_server.stdout.2026-09-*.log` | daemon 实际行为（READ_ONLY_SKIPPED 计数） | 09-15 ~ 09-19 |
| 源码 `grep` / 逐模块 importers 扫描 | 是否存在调用者（205 个 src 模块 × 全仓 .py） | 2026-09-19 |
| 记忆目录 323 个文件 | 点状历史结论（**凡引用必核代码**） | 2026-09-19 |

### ⚠️ 三条方法论警告（本次测绘踩到的）

1. **记忆大面积过期。** 例：记忆 `finagent-coverage-report`（09-01）称「无任何表覆盖 2018/2020、qfq 起点 2022-07、北交所 342 只整板缺席」。
   **实测（09-19）**：`stock_daily_qfq` = **2016-01-04 ~ 2026-09-18，7484 只，含北交所 344 只**。
   ⇒ 10 年回补 + 北交所回补都已落地，**09-01 的覆盖率结论整段作废**。本测绘凡遇此类一律写「记忆说 X / 库实测 Y」。
2. **「grep 无输出」≠「不存在」。** 本测绘对每个「零调用者」结论都先 `ls` 确认文件存在，再报「零外部引用」。
3. **注释说「故意/设计」⇒ 改口径为「设计如此」，不报缺陷。** 本文所有「设计如此」标注均附注释原文行号。

---

# A. 有什么（**已接线且在跑**）

**一句话**：数据层 98 张表、10 个调度事件、20 个 Windows 计划任务**全部活着**；因子层 35 个登记因子里 **28 死 / 5 观察 / 2 接线**；**唯一真在下单的只有执行轨**。

## A0. 系统活体证据（最强判据）

```
GET /api/health → 2026-09-19T11:58:29
  status=ok  score=100  issues=[]
  daemon.status = "non_trading_day"   daemon.last_tick = "2026-09-19 11:58:01"   ← 在滴答
  scheduler.running = true   next_event = post_market 15:05 (in 11190s)
  health = {daemon: non_trading_day, scheduler: running, last_check: 11:58:03}

scheduler_state.json（09-18 全部 ok）:
  pre_market 09:25:17 · auction_collect 09:30:54 · mid_day 11:35:05 · futures_daily 16:00:13
  post_market 17:48:48 · factor_pnl 18:44:25 · zzshare_semantic 18:31:34 · qfq_daily 21:37:13
  evening 20:00:36 · itick_daily 09:20:19     → 10/10 ok, 0 fail
```
> 判据强度：这是**运行时自报**，非日志推断。memory `finagent-observability-gap` 已警告「16 个 skill 只问跑没跑、不问算没算对」—— 本文 A 节只回答「跑没跑」，**「算没算对」不在本文范围**。

## A1. 数据层（`src/data/`，17 + market 17 + news 5 + sources 12 + storage 4 = 55 模块 / 98 表）

| # | 模块/表 | 落地表 | 在跑判据 | 备注 |
|---|---|---|---|---|
| 1 | `market/stocks` `sources/sina_client` | `stock_daily` | MAX(date)=**2026-09-18** | 7207 只，2016-01-04 起 |
| 2 | `backfill_qfq_daily.py`（scheduler `qfq_daily` 16:30） | `stock_daily_qfq` | MAX(date)=**2026-09-18** | **7484 只，2016-01-04 起，含北交所 344** |
| 3 | `sources/baostock_client` `valuation_fetcher` | `valuation_baostock_daily` | MAX=**20260915**（滞后 3 交易日） | 937 行；`date` 是 `YYYYMMDD` 字符串 |
| 4 | `market/indices` | `index_daily` | MAX(date)=**2026-09-18** | **1990-12-19 起**，12 个指数 |
| 5 | `money_flow.py`（东财主力） | `money_flow_daily` | MAX(date)=**2026-09-18** | **11,333,498 行**，2016 起 |
| 6 | `market/dragon_tiger.py` | `dragon_tiger` / `dragon_tiger_seat` | MAX(created_at)=**2026-09-18T18:30** | 席位表 **1,556,933 行** |
| 7 | `market/block_trade.py` | `block_trades` | MAX(created_at)=**2026-09-18T18:30:07** | 由 `FinAgent_EveningCollect`(18:30) 驱动，LastResult=0 |
| 8 | `market/limitup_pool*` + `limitup_pool_ths` | `limitup_pool_ths` | MAX(trade_date)=**2026-09-18** | **88,029 行**，2020-07-03 起 |
| 9 | `src/agent/auction_collector.py`（scheduler `auction_collect` 09:30） | `observation_auction` | MAX(collected_at)=**2026-09-18T09:30:04** | forward-only |
| 10 | `market/futures_daily.py`（scheduler `futures_daily` 16:00） | `futures_daily` | MAX(collected_at)=**2026-09-18T16:00:13** | **175,116 行**，含 IC/IF/IH/IM 股指 + 商品 |
| 11 | `market/itick_daily.py`（scheduler `itick_daily` 09:20） | `itick_daily` | MAX(collected_at)=**2026-09-19T11:29** | **103,837 行**：外汇 17 + 贵金属 XAU/XAG + 全球股指 |
| 12 | `macro.py` / `collect_macro.py` | `macro_data` | MAX(period)=**2026-08** | **1774 行**，15 指标（M0/M1/M2 及剪刀差/存贷利率/存准率） |
| 13 | `fund_holdings.py` + `launch_fh_hybrid.py` | `fund_holdings` | MAX(created_at)=**2026-09-15T21:34:47** | 混合型基金全量，`_fund_holdings_progress` 表在 |
| 14 | `collect_concept_boards*.py`（`FinAgent_ConceptBoard` 23:30） | `concept_member_snapshot` | MAX(snapshot_date)=**2026-09-18** | PIT 快照累积 |
| 15 | `overseas_macro.py` | `observation_overseas_macro` | MAX(collected_at)=**2026-09-12** | ⚠ 仅 **1 行** |
| 16 | `ml/minute_collector.py` | `minute_bars.db` | 文件 **5.69 GB**，mtime 09-18 17:42 | ⛔ 永不删除 |
| 17 | `shareholder.py` | `holder_number` | **559,767 行** | `end_date` 列有 `nan` 字符串（见 §E） |
| 18 | `tushare` 基金分红 | `fund_daily` | **0 行** | ⚠ 建表未填，见 §B |

**分析层**（`src/analysis/`，17 模块）：`regime.py`（`get_current_regime`）· `market_breadth.py` · `technical.py` · `chase_filters.py`（6 道追涨）· `limit_up.py` · `panic_extreme.py` · `sentiment.py` · `short_term_sentiment.py` · `sector_rotation.py` · `fundamental.py` · `screening.py` · `chart_math.py` · `attribution.py` · `ai_advantage.py` · `northbound_analyzer.py` · `market_signals.py`

> ⚠ `market_regimes` / `sector_performances` / `market_indices` 三张表 **row 数 = 0 / 0 / 7** → regime 是**算后即用不落库**，不是有表没接。

## A2. 调度与守护（**这是"在跑"的最硬判据**）

### A2.1 进程内调度器 —— 10 个事件（`src/agent/scheduler.py:35-64`）

**接线点**：`web_server.py:2658-2660` — `_scheduler_instance = TradingScheduler()` / `.on_event = on_schedule_event` / `.start()`；
handler = `web_server.py:1680 def on_schedule_event(event_name, description)`；逐事件独立线程派发 `scheduler.py:442-445`。

| 事件 | 时刻 | 交易日专属 | 实测完成后落点 |
|---|---|---|---|
| `itick_daily` | 09:20 | ✗（**故意**：全球市场节假日仍交易，`scheduler.py:39`） | `itick_daily` 表 |
| `pre_market` | 09:25 | ✓ | `daily_briefings` + `exec_events`(打新) |
| `auction_collect` | 09:30 | ✓ | `observation_auction` |
| `mid_day` | 11:35 | ✓ | 状态快照 |
| `post_market` | 15:05 | ✓ | 主流水线（见 A3） |
| `futures_daily` | 16:00 | ✓ | `futures_daily` |
| `factor_pnl` | 16:05 | ✓ | `observation_factor_pnl`（**31,185 行 / 12 key**） |
| `qfq_daily` | 16:30 | ✓ | `stock_daily_qfq` |
| `zzshare_semantic` | 18:30 | ✓ | 语义采集 |
| `evening` | 20:00 | ✗ | T+N 前瞻回填 + 晚间复盘 |

- 每个事件有**独立超时预算** `EVENT_BUDGET_MIN`（`scheduler.py:84-94`）：post_market 240 / qfq_daily 300 / factor_pnl 120 / 其余 60。
- 状态持久化 `scheduler_state.json`；独立线程派发（`scheduler.py:429-433` 注释：08-28 post_market 卡 6.5h 导致 evening 未跑）。

### A2.1b 每个事件的 handler 链（`web_server.py:1680 def on_schedule_event`；绑定在 `web_server.py:2658-2660`）

| 事件 | handler 行 | 调用的模块（`web_server.py` 行号） |
|---|---|---|
| `itick_daily` | `:1829-1839` | `data.market.itick_daily.increment` (`:1834`) |
| `pre_market` | `:1695-1765` | `SinaClient.get_index_quotes`(`:1700`) → `data.overseas_macro`(`:1704`) → `news.scraper.scrape_all_sources`(`:1714`) → `route_model("briefing")`(`:1730`) → `BriefingGenerator.generate_morning_briefing`(`:1733`) → `get_notifier().send`(`:1740`) → **`execution_pipeline.run_premarket`(`:1756`)** |
| `auction_collect` | `:1767-1784` | `agent.auction_collector.collect`(`:1773`) |
| `mid_day` | `:1841-1884` | `get_index_quotes`(`:1846`) → `SinaLearner.learn_market_movers`(`:1856`) → `get_margin_fetcher().get_margin_change(5)`(`:1864`) → `fetch_overnight_sentiment`(`:1871`) → `generate_midday_briefing`(`:1880`) |
| `post_market` | `:1886-2333` | 见 A3 |
| `futures_daily` | `:1817-1827` | `data.market.futures_daily.update`(`:1822`) |
| `factor_pnl` | `:2335-2427` | `subprocess src.agent.factor_pnl_tracker rebuild`(`:2358`) → `deadzone`(`:2373`) → `deadzone-env`(`:2391`)，前置 `while _post_market_running: sleep(30)`(`:2348`) |
| `qfq_daily` | `:2429-2501` | `_qfq_baostock_run`(`:2445`) → `backfill_qfq_daily.py`(`:1557`)，4h 超时 + 20min 停滞杀 → 失败走 `backfill_qfq_tushare.py`(`:1622`) → `scripts/backfill_market_cap.py`(`:2480`) |
| `zzshare_semantic` | `:1786-1815` | `agent.zzshare_semantic_collector.collect`(`:1792`) → `short_term_sentiment.record_{sentiment,seal_quality,daban_opportunity}_observation`(`:1797-1804`) |
| `evening` | `:2503-2645` | `memory.backfill_tn_outcomes(h=3)`(`:2510`) → `detect_patterns`(`:2521`) → `TradeLearner.learn_and_store`(`:2545`) → `DailyPipeline.fetch_and_analyze_news`(`:2565`) → `LearningOfficer.run_evening_session`(`:2612`) → `memory_auditor.run_daily_audit`(`:2626`) → `cash_manager.report`(`:2641`) |

### A2.2 Windows 计划任务 —— 20 个（**真值实测**，2026-09-19 11:57）

| 任务 | 状态 | LastRun | LastResult | 判读 |
|---|---|---|---|---|
| `FinAgent_Watchdog` | Ready | **09-19 11:56:56** | 0 | ✅ 活着，5 分钟一跳 |
| `FinAgent_Weekend` | **Running** | 09-19 09:00 | 267009 | ✅ 今天周六 09:00 起跑中（`weekend_pipeline.log` 11:03 STEP 1/3 全模型重训） |
| `FinAgent_PreMarket` | **Disabled** | 09-09 | 0 | ✅ **设计如此**：已由进程内 scheduler 接管 |
| `FinAgent_PostMarket` | **Disabled** | 09-09 | 0 | ✅ 同上 |
| `FinAgent_NightLearn` | **Disabled** | 09-09 | 0 | ⚠ 未核 |
| `FinAgent_EveningCollect` | Ready | 09-18 18:30 | 0 | ✅ 大宗+资金流兜底 |
| `FinAgent_BackfillIdle` | Ready | 09-18 19:30 | 0 | ✅ |
| `FinAgent_ConceptBoard` | Ready | 09-18 23:30 | 0 | ✅ |
| `FinAgent_LogArchive` | Ready | 09-18 23:50 | 0 | ✅ |
| `FinAgent_Replay` | Ready | 09-18 19:15 | 0 | ✅ 重放引擎 |
| `FinAgent_0730_preflight` | Ready | 09-18 07:30 | 0 | ✅ |
| `FinAgent_0805_itick` | Ready | 09-18 08:05 | 0 | ✅ |
| `FinAgent_1456_e1verify` | Ready | 09-18 14:56 | 0 | ✅ |
| `FinAgent_0800_restart` | Ready | 09-18 08:00 | **2147943467** | 🔴 非零（= **0x8007042B**，手算校验） |
| `FinAgent_0830_fixverify` | Ready | 09-18 08:30 | **1** | 🔴 非零 |
| `FinAgent_Backup` | Ready | 09-18 15:30 | **255** | 🔴 非零（见 §B / backlog #A2 备份备错文件） |
| `FinAgent_IC_Eval` | Ready | 09-19 03:30 | **1** | 🔴 非零 |
| `FinAgent-DB-Optimize` | Ready | **09-13** 02:00 | 0 | ⚠ 周日任务，09-13 后未再跑（09-20 才是下一个周日，正常） |
| `FinAgent_FundHoldings` | Ready | **08-28** 03:40 | 0 | ⚠ 任务在、3 周未动（全量已 09-15 完成，见 A1#13） |

## A3. 盘后主流水线 `post_market`（`src/web_server.py:1886-2335`，按源码顺序）

| 序 | 动作 | 源码行 | 落点 |
|---|---|---|---|
| 1 | `DailyPipeline` 数据摄取 | `:1906` | `stock_daily` 等 |
| 2 | 分钟采集 | `:1929` `:2039` | `minute_bars.db` |
| 3 | 公司行为 `apply_all_active` | `:1952` | ⚠ `corporate_actions` **0 行** |
| 4 | **执行轨 `execution_pipeline.run_daily(today)`** | `:1967-1968` | `exec_events` / `exec_repos` |
| 5 | **`AgentOrchestrator.run_daily_cycle`** | `:2010` `:2014` | 7 阶段 |
| 6 | `SinaLearner` + `AgentMemory` | `:2024-2025` | `agent_memory.db` |
| 7 | ML 重训门 `DAILY_MODEL_ENABLED` | `:2051-2052` | **=False，跳过** |
| 8 | 学习收敛 / 语义去重 | `:2095-2097` | memory |
| 9 | `WebLearner` | `:2106` | 知识种子 |
| 10 | `DualPortfolioManager`（5 铁律） | `:2114` `:2209` `:2277` `:2314` | 快照 |
| 11 | `RadarEngine` 全市场扫描 | `:2129` | 状态 |
| 12 | `DynamicAdjuster` 周度调参 | `:2170-2171` | ⚠ ARCHITECTURE 标它「死代码」，**实测在跑** |
| 13 | `compute_all_metrics` | `:2211` | 指标 |
| 14 | `ReviewSystem` + `TargetManager` | `:2225` `:2297` | 复盘 |
| 15 | `llm_router.require_off_peak` | `:2253` | 错峰守卫 |

## A4. 因子层（**唯一活 alpha 杠杆** —— 也是结论最冷的一层）

| 环节 | 载体 | 实测状态 |
|---|---|---|
| 因子定义 | `src/agent/factor_library.py:378` `FACTORS` | 文档称 33 |
| 因子登记 | `factor_registry` 表 | **35 行：`dead` 28 / `observing` 5 / `wired` 2** |
| 回测/判决 | `factor_backtester.py` `_verdict` | 多闸门（源码见 gate1/2/7/8/9 标记） |
| 观察层 | `factor_pnl_tracker`（scheduler 16:05） | `observation_factor_pnl` **31,185 行 / 12 key**（dt_inst_net ×7 · analyst_upside · size · insider_net · smart_analyst ×2） |
| 生死簿闸门 | `factor_graveyard.py:33` `FACTOR_GRAVEYARD_RECORD_ONLY = False` | **已在真挡**（09-18 实测 589 次拒绝，见 §D） |
| 约束/环境轴 | `constraint.py` `constraint_judge.py` `environment_encoder.py` `regime_invariance.py` | 记忆 `finagent-constraint-series`：**放大器/条件化器，非 alpha 发生器** |
| 预注册 | `preregistry.py` | 4 处引用（scripts） |
| 多重检验 | `family_wise.py` `backtest_overfit.py` | BH 三档 + PBO |

**`factor_registry` 全 35 行的分层（这是"因子到底还剩什么"的直接答案）**：

- **`wired` = 2**：`dividend_lowvol`（红利低波防御底仓）· `panic_extreme`（恐慌极值反向）
  ⇒ **两者都接在执行轨，不在因子驱动的研究轨。**
- **`observing` = 5**：`dt_inst_net` · `size` · `analyst_upside` · `insider_net` · `smart_analyst`（后四是 `dt_inst_net` 的窄表亲/对照基线）
- **`dead` = 28**：量价技术 21 · 估值 4 · 基本面 5 · 资金流 3 · 板块 2 · 大宗 2 · 事件 2 …（每条附证据注释）

## A5. 模拟 / 执行 / 复盘 / 学习 / Web

| 层 | 载体 | 在跑判据 |
|---|---|---|
| 模拟撮合 | `simulation/`（14 模块：`paper_broker` `portfolio` `fee_calculator` `matching` `constraints` `corporate_action` `dual_portfolio` …） | 代码在，但**被 §D 硬闸关掉** |
| 执行轨 | `execution_pipeline.py` → `ExecutionLedger`（`exec_*` 8 表） | ✅ **唯一真下单路径**，见 §D |
| 重放 | `src/replay/`（8 模块）+ `FinAgent_Replay` 19:15 | LastResult=0，`replay/replay.db` 有 `sim_*` 表 |
| 复盘归因 | `agent/attribution.py`（四级） | `attribution_stats` MAX(date)=**2026-09-18**；`weakness_ranking_history` **90 行**，MAX=**2026-09-18** |
| 简报 | `briefing.py` + `Feishu` | `daily_briefings` MAX(generated_at)=**2026-09-18 17:35:19** |
| LLM 台账 | `llm_call_log` | MAX(created_at)=**2026-09-18 17:35:21** |
| LLM function-calling | `agent/tools/registry.py`（13 工具）+ `llm_client.chat_with_tools` | `config/default.yaml:148-149` `agent.tools.enabled: true` |
| 学习/记忆 | `agent_memory.db` | **605 条**，最新 2026-09-18（`reflection` id 2604 = 学习官 09-18） |
| 学习官 | `learning_officer.py` | 09-18 有产出记录 |
| Web | `src/web_server.py` | **27 个 API 端点**：`/api/{health,liveness,scheduler,daemon,portfolio,trades,pnl,goals,deadzone,briefing,dashboard,market,quote,search,memories,memory_audit,ml,cashflow,compare,run_daily,trading_day,miaoxiang/research,sina_learn,ant_fortune,bilibili}` |

**规模实测（2026-09-19）**：`src/` **219 个 .py**（`agent` 87 · `analysis` 17 · `data` 55 · `ml` 7 · `replay` 8 · `simulation` 14 · `utils` 12 · `cli` 9）· `market_data.db` **98 表 + 3 视图** + 若干 `sqlite_*`。
> ⚠ `docs/ARCHITECTURE.md:126` 称「10 层 ~170 模块」「`src/agent/` 52 模块」—— **实测 219 / 87，文档已明显过时**。

---

# B. 有什么但**没接线**（建了不跑）

> 判据：**全仓 .py 的 importer 扫描**（205 个 src 模块 × 521 个非 src .py，含 scripts/ 根目录/tests）。
> `src_refs = 0` = 生产树内无引用者（可能被 scripts/ 手工脚本调，那些也不算"接线"）。
> 凡「零引用」结论均已 `ls` 确认文件存在。

## B0. 🔴 **最重的一条：整条 CLI 8 阶段流水线是休眠的**

`src/cli/app.py:68 schedule_run_daily()` —— 8 阶段（快照/摘要/学习/AI决策/周合并/成交学习/新闻学习/金融学习）。
**唯一调用者是 `auto_run.bat:23`（`python -m src.main schedule run-daily`）**，而调用 `auto_run.bat` 的**三个计划任务全部 Disabled**：

| 任务 | 目标 | 状态 |
|---|---|---|
| `FinAgent_PreMarket` MON-FRI 09:20 | `auto_run.bat` | **Disabled** |
| `FinAgent_PostMarket` MON-FRI 15:05 | `auto_run.bat` | **Disabled** |
| `FinAgent_NightLearn` MON-FRI 23:00 | `auto_run.bat` | **Disabled** |
| `FinAgent_Evening` 20:00 | `auto_run.bat` | **已删除**（`setup_scheduler.ps1:8` 删了，`:18` 建了却又被删，从未重建 → 未注册） |

⇒ **`auto_run.bat` 的启用调用者数 = 0**，故 `schedule run-daily` 整条 8 阶段链在无人手动跑时**永不执行**。
⇒ 其功能已**迁移进 `post_market`**（`web_server.py:1967/2010/2024/2084`）与 `evening`（`:2543/:2560`），源码注释自述见 `:2539-2541` / `:2557-2558`。
⇒ 注意 `/api/run_daily` 端点走的是**另一条** pipeline（`web_server.py:384 FinAgentAPI.run_daily_pipeline → DailyPipeline.run()`），**不是**这个 8 阶段链。
⇒ 结论：**"两条调度系统"** —— (A) `web_server` 进程内 `TradingScheduler`（10 事件，唯一活自动化）；(B) schtasks CLI 链（**已停用**）。

## B1. 生产树内**零 importer 且全仓零引用**（= 完全死代码）

| # | 模块 | src_refs | all_refs | 判读 |
|---|---|---|---|---|
| B1-1 | `src/agent/account_optimizer.py` | 0 | **0** | 完全死代码（ARCHITECTURE:147 也标「⚠️死代码」） |
| B1-2 | `src/agent/data_lifecycle.py` | 0 | **0** | **设计如此**：`data_lifecycle.py:3` 自述 `PERMANENTLY DISABLED`（分钟线删除永久关闭，保护 `minute_bars.db`） |
| B1-3 | `src/agent/multiasset_backtester.py` | 0 | **0** | 完全死代码 |
| B1-4 | `src/agent/shift_audit.py` | 0 | **0** | 审计工具，设计为手工跑 |
| B1-5 | `src/agent/valuation_timing_backtester.py` | 0 | **0** | 探针（结论已落记忆：估值择时证伪） |
| B1-6 | `src/agent/unified_reconcile.py` | 0 | **0** | 自带 CLI（`python -m src.agent.unified_reconcile`），**无调度器/流水线调用** |
| B1-7 | `src/agent/grid_backtester.py` | 0 | **0** | 自带 CLI，**零调用者** |
| B1-8 | `src/agent/volume_ratio_filter.py` | 0 | **0** | 自带 CLI，**零调用者** |
| B1-9 | `src/agent/live_track.py` | 0 | **0** | **设计如此**：Track B 人肉记账 CLI（`docs/live-trading-manual.md`） |
| B1-10 | `src/replay/asof.py` | 0 | **0** | 零外部引用。唯一命中是 `replay_daily.py:50` 的**字符串字面量**（`REPLAY_SOURCE_FILES` 指纹清单），非 import。ARCHITECTURE:169 标「预留未接线」——**实测确认仍未接线** |
| B1-11 | `src/cli/app.py`（8 阶段链） | — | 1（`auto_run.bat`） | **见 §B0**：唯一调用者的三个计划任务全 Disabled ⇒ 实际休眠 |

## B2. 生产树内**零 importer，仅被 scripts/ 手工脚本调用**（建了但不在自动路径）

| # | 模块 | 唯一调用者 | 判读 |
|---|---|---|---|
| B2-1 | `src/agent/factor_generator.py` | `scripts/run_factor_generation.py` | **手工跑**，不在任何调度器/计划任务 |
| B2-2 | `src/agent/factor_registry.py` | `scripts/check_summary_consistency.py` | 只被"对账脚本"读 |
| B2-3 | `src/agent/preregistry.py` | scripts ×2 | 手工 |
| B2-4 | `src/agent/consensus_pool.py` | `scripts/spike_consensus_pool.py` | spike 脚本，未进生产 |
| B2-5 | `src/agent/factor_resurrection_registry.py` | scripts | 手工 |
| B2-6 | `src/agent/daily_cycle.py` | `check_hunter2.py`（诊断） | **生产树零引用** |
| B2-7 | `src/agent/timing_engine.py` | `check_hunter2.py` + `scripts/_full_audit.py` | **生产树零引用** |
| B2-8 | `src/agent/proxy_family.py` | scripts ×2 | 手工 |
| B2-9 | `src/data/market/block_trade.py` | 手工回补脚本 ×3 | 采集器在，**不在调度链** |
| B2-10 | `src/data/market/limitup_pool_mairui.py` | 自带 CLI | 手工 |
| B2-11 | `src/data/market/futures_minute.py` | `scripts/pull_all_futures_minute.py` | **699 万根 30min 已抢，下游用途待确认** |
| B2-12 | `src/data/northbound_fetcher.py` / `northbound_deal.py` | 诊断脚本 | 北向 2024-08 停披露 |
| B2-13 | `src/analysis/market_signals.py` | 1 处 | ⚠ 未核 |
| B2-14 | `src/agent/factor_generator.py` → `generated_factors/*.jsonl` | — | ⚠ 记忆 `finagent-factor-generator-researcher-disjoint`：首跑 5 候选 0 存活，**全在 JSON 不在表** |

## B3. 有函数/表但**零调用者 / 零数据**（更隐蔽的一类）

| # | 项 | 证据 | 判读 |
|---|---|---|---|
| B3-1 | `AgentMemory.decay_importance()` | `src/agent/memory.py:936` 定义，**全仓零调用** | **忘记曲线未接线**（backlog #32 同） |
| B3-2 | `macro_data` 的**流动性维度** | `src/analysis/regime.py` 全文 **0 处** `macro` | 记忆 backlog #29「regime.py 从不消费」**成立**；⚠ 但 `trading_daemon.py:589-591` **确实消费**（`macro_multiplier` → 仓位），所以「macro 完全没接」是**错的** |
| B3-3 | `check_multiaxis` | 已接 `constraint_judge.py:407` / `factor_env_map.py:82`，**未接 `factor_backtester`** | backlog #30 成立（范围精确） |
| B3-4 | `NARROW` verdict | 无映射进 `factor_registry.state` | backlog #33，从未落库 |
| B3-5 | `corporate_actions` 表 | **0 行** | 分红送转**永不自动执行**（backlog T1） |
| B3-6 | `fund_daily` 表 | **0 行** | 建表未填 |
| B3-7 | `bonds` / `bond_daily`(主库) | **0 行 / 0 行** | ⚠ 但**独立库** `convertible_bond.db` 的 `bond_daily` 有 **292,220 行**（2016 起）——**数据在，只是隔离在另一个库且零 src 消费者** |
| B3-8 | `northbound_stock` 表 | **0 行** | 北向个股持仓缺失 |
| B3-9 | `backtest_runs` / `sector_performances` / `market_regimes` / `observation_policy_events` / `trading_calendar` / `agent_decisions` / `agent_memories`(主库) | **各 0 行** | 建表未填（`agent_memories` 真实库在 `agent_memory.db`，605 行 → 主库那张是**空壳**） |
| B3-10 | `scripts/run_factor_evolution_weekly.py` | 全仓 **0 处** ps1/bat 注册 | **周度因子进化 = 手工跑 report-only**（v3 文档 §11 同） |
| B3-11 | `exec_fills` / `exec_positions` / `exec_nav` | **各 0 行** | 执行轨只写 `exec_orders`（21 行）；持仓/成交/Nav 三表空 |
| B3-12 | `sim_positions` | **0 行**（两账户） | 见 §D |
| B3-13 | ML 日线/分钟模型 | `predictor.py:31,38` `MINUTE_MODEL_ENABLED=False` / `DAILY_MODEL_ENABLED=False` | **设计如此**（有意下线）。启动日志实测 `ml_minute: 0.0, ml_daily: 0.0` |
| B3-14 | `MultiArmedBandit` + `MoneyFlowMonitor` | `advanced_framework.py` 内两个类**零调用者** | ⚠ 同文件第三个类 `CrowdingMonitor` **是活的**（`orchestrator.py:1201,1203` + `signal_engine.py:279-280`）⇒ `advanced_framework` 整体不算死，但**2/3 是其内部死件** |
| B3-15 | 第二个 `TradingScheduler` | `orchestrator.py:299-303` 有个 `scheduler` property 造了第二个调度器；`self._scheduler` 只在 `:127`（赋 None）和 `:302` 赋值，**从未被读** | 死路径 |
| B3-16 | `_check_stop_loss` | `trading_daemon.py:2799` 定义，**无调用者** | 死代码（其余止损路径在 `:2835/:2857`） |
| B3-17 | 数据源降级链 | `sina_client`/`akshare_client`/`baostock_client`/`overseas_macro`/`policy_position`/`chase_filters`/`notify` 内的 fallback | **设计如此**：优雅降级，非缺陷 |

---

# C. **没什么**（真空缺）

> 每条注明：**真没有**（无模块无表无源）vs **有源未接**（源/表在，不进生产链）。

## C1. 真没有（无模块 · 无表 · 无数据源）

| # | 缺口 | 证据 |
|---|---|---|
| C1-1 | **期权** | 全文 grep：`src/` 内「期权」仅出现在 `scripts/data_source_registry.py:95,99`，且是**写在"缺口清单"里**（「高价值缺口(现有源真空)：期货DeepView / 期权 / 宏观50+ / 因子库 / 港美股 / 公司行为」，需另购 PandaAI 模块）。**零模块、零表、零采集。** |
| C1-2 | **A股 L2 / 五档盘口 / 逐笔 tick** | 无表、无采集器。记忆 `finagent-tqsdk-source`：「A股五档tick无历史」 |
| C1-3 | **真实券商 API 下单** | 无。`docs/live-trading-manual.md` + 记忆 `finagent-track-b-live-trading`：「券商不对散户开实盘 API，半自动是唯一现实形态」。执行轨产出的是**给人复制的日报** |
| C1-4 | **做空 / 融券交易路径** | `margin_trading` 表有余额数据（2601 行，2016 起），但**无任何做空下单代码**。`short_balance` 曾有"写 0 当占位"的伪造值 bug（`margin_fetcher.py:69` 注：09-17 修 #97） |
| C1-5 | **分钟级封单序列** | 记忆 `finagent-limitup-pool-collector`：「分钟级封单序列仍硬墙」。`limitup_seal` 表**17,688 行但只到 2026-08-28**（滞后 3 周） |
| C1-6 | **海外宏观高频传感器** | 记忆 `finagent-macro-gold-blindspot`：09-11 CPI 金价崩无动作。`observation_overseas_macro` **仅 1 行** |
| C1-7 | **可转债溢价率 / 转股价历史** | `backtest_cb_double_low.py` 自述：「免费接口只给**当前**溢价率快照，历史溢价率拿不到 → 这一半被数据墙卡死」。**仅有 OHLCV**（`convertible_bond.db` 292,220 行） |

## C2. 有源未接（源/表在，但不进生产链）

| # | 项 | 现状 |
|---|---|---|
| C2-1 | **港美股个股** | `src/data/sources/itick_client.py:5` 注释称覆盖「港美股/外汇/贵金属/加密」；`itick_daily` 实测 103,837 行，但落库的是**指数/FX/贵金属**（`.DJI` `CHN50` `ATMX` `XAUUSD` `USDJPY` …），**无港美股个股行情**、无交易 |
| C2-2 | **可转债日线** | 292,220 行在 `<EXCLUDED_DATA_ROOT>/database/convertible_bond.db`，**零 `src/` 消费者**（唯一读者 `convertible_bond_limitup.py` 在仓库根，是一次性探针） |
| C2-3 | **个人/机构持券、债券基本信息** | 主库 `bonds` 0 行 |
| C2-4 | **行业 PIT（point-in-time）** | 记忆 v3 §3 列为**关键路径第 1 项 #148**：行业分类是**当前快照当 PIT 用**。`stocks.industry_sw_l1` 覆盖 6754/7676（88%），但无历史版本 |
| C2-5 | **tqsdk 期货分钟线** | 已抢 699 万根 30min（记忆 `finagent-tqsdk-minute-line-feasibility`），**下游用途未确认**，零生产消费者 |
| C2-6 | **zzshare 40+ 接口** | 记忆 `finagent-zzshare-source`：「几乎未开发」；`zzshare_semantic_collector.py` 在跑但只用了很窄的一角 |
| C2-7 | **mairui 500/天** | 记忆 `finagent-mairui-source`：「仅接了涨停池，其余端点闲置」；`limitup_pool_mairui` MAX=**2026-09-17** |
| C2-8 | **PandaAI 期货大赛** | CLI 存在（记忆 `finagent-pandaai-futures-cli`），但「`panda_data` 登录 OK 但 **0 模块（需购）**」 |
| C2-9 | **财务三表 PIT** | 可用（妙想 MCP `mx_ashare_finance_data`），PIT 版 `finance_pit(table, as_of)` 在 `docs/finance-pit-probe.md`，**未接进因子链** |
| C2-10 | **`rating_change` 事件因子** | backlog #28 未接线：现 `factor_backtester` 只有横截面 rank，无 event-study 回测器 |

## C3. 覆盖/口径缺口（数据域层面）

| # | 缺口 | 09-01 记忆说 | **09-19 实测** |
|---|---|---|---|
| C3-1 | 2018/2020 数据域 | 「无任何表覆盖 2018/2020」 | ❌ **已作废**：`stock_daily_qfq` 起 2016-01-04；`money_flow_daily` 2016 起（1133 万行）；`margin_trading` 2016 起；`fundamental_indicators` 2016-04 起；`analyst_rating` 2016 起（94 万行） |
| C3-2 | 北交所 | 「342 只整板缺席」 | ❌ **已作废**：`stock_daily_qfq` 含北交所 **344 只** |
| C3-3 | 退市股幸存者偏差 | 「99 只已知退市票里 96 只不在 qfq」 | ⚠ 部分改善：`stocks.delist_date` **439 只**（非 99）。**是否已回补进 qfq 未核** |
| C3-4 | 上市日覆盖 | 「537/7300 (7.4%)」 | ❌ **已作废**：`stocks.list_date` **6452/7676 (84%)** |
| C3-5 | analyst 覆盖稀疏 | 目标价 ~46% / 评级 ~65% | ⚠ 未重测 |
| C3-6 | 估值列 | `valuation_daily` 仅 **1219 行**（2026-08-14~09-17）；`valuation_baostock_daily` **937 行**，滞后到 20260915 | 🔴 **窄** |
| C3-7 | `stock_daily` 估值列 | 记忆 backlog D1′：「四个估值列 100% NULL 致筛选器全空」 | ⚠ 未重测 |

---

# D. 双账户现状（**以代码为准**）

## D0. 一句话

> **猎豹与鳄鱼从 2026-09-05 起被硬编码降级为「研究轨」——不下单、不改持仓。执行轨是唯一活的下单路径。**
> 截至 2026-09-19，**两个纸面账户都是满仓现金、零持仓**。

## D1. 全局开关（**设计如此，非缺陷**）

```python
# src/simulation/paper_broker.py:22-28   ← 注释原文
# ---- 研究轨硬闸 (09-05) ----
# 快轨(猎豹 main_paper / 鳄鱼 portfolio_2)自 09-05 起永久降级为「研究轨」:
# 只产信号、不下单、不改持仓。place_order 入口在此闸死, 信号只写结构化日志供回测复盘。
# 故意不放 config, 要恢复快轨交易须改代码(把 FAST_TRACK_READ_ONLY 设回 False)。
# 注意: replay_* 账户(replay/driver.py 回放引擎)不受此闸, 回测照常成交。
FAST_TRACK_READ_ONLY = True
FAST_TRACK_ACCOUNTS = {"main_paper", "portfolio_2"}

# src/simulation/paper_broker.py:167   ← 闸门本身
if FAST_TRACK_READ_ONLY and self._portfolio_name() in FAST_TRACK_ACCOUNTS:
    logger.info("READ_ONLY_SKIPPED (研究轨: 只产信号不下单)", ...)
    return {"success": False, "order_id": 0, "status": "SKIPPED", ...}
```

| 开关 | 位置 | 当前值 | 语义 |
|---|---|---|---|
| `FAST_TRACK_READ_ONLY` | `paper_broker.py:27` | **True** | 快轨下单入口全闸 |
| `FAST_TRACK_ACCOUNTS` | `paper_broker.py:28` | `{main_paper, portfolio_2}` | 闸住哪两个账户 |
| `FACTOR_GRAVEYARD_RECORD_ONLY` | `factor_graveyard.py:33` | **False** | ⇒ 生死簿**已在真挡**（`factor_graveyard.py:39`：`if not RECORD_ONLY:` 才记录；False = 生效） |
| `FACTOR_GRAVEYARD_ACTIVATE_DATE` | `factor_graveyard.py:34` | `"2026-09-06"` | **惰性**：仅被 `_record_only()`(`:41`) 读，RECORD_ONLY=False 时短路，此值不再生效 |
| `RECORD_ONLY_AGGRESSIVE` | `hunter_strategy.py:84` | True | 猎豹**不切进攻模式**，只落观测态（`:165`）；`_set_aggressive` 成死代码。**影响 sizing 不影响是否下单** |
| `DISABLED_STRATEGIES` | `strategist.py:32` | `frozenset({"ml_minute","ml_daily"})` | `:28` 注「**永久钉在 0.0**」，执行处 `:67,:96,:289` |
| `DAILY_MODEL_ENABLED` | `predictor.py:38` | **False** | ML 日线方向预测**有意下线** |
| `MINUTE_MODEL_ENABLED` | `predictor.py:31` | **False** | 同上 |
| `PERMANENTLY DISABLED` | `data_lifecycle.py:3,9,10` | — | **设计如此**：分钟线 DELETE 永久关闭 |
| `agent.tools.enabled` | `config/default.yaml:148-149` | **true** | H1 function-calling 开 |
| `BUY_MOMENTUM_CAUSAL_MIN` | `trading_daemon.py:187` | **0.0** | ⇒ 闸门 `:1568`（动量因果）**被此值关掉**（0.0 = 不过滤） |
| `MAX_DRAWDOWN_HALT` / `MAX_SECTOR_PCT` | `trading_daemon.py:179,180` | 0.15 / 0.40 | 峰值回撤熔断 + 行业集中度，均在挡 BUY |
| `dry_run` | `cli/agent_commands.py:98,107` 默认 False；`corporate_action.py:224,260,332,347` 默认 dry | — | 手工 CLI 开关 |
| observe-first（**软**，只报不挡） | `backtest_overfit.py:15` · `constraint.py:123` · `constraint_judge.py:378-381` · `factor_backtester.py:936-966,1303-1308` · `family_wise.py:20,189,234` · `structural_validator.py:313` · `execution_pipeline.py:555` | — | **均不触下单路径** |

> 全仓开关 grep 共 **171 处命中**（READ_ONLY 29 · 降级 65 · 永久 33 · SKIP 22 · RECORD_ONLY 16 · DISABLED 8 · 故意 8），其中绝大多数是优雅降级路径（数据源 fallback / orchestrator TIER3 SKIP / replay 稀疏日降级），**不构成缺陷**。

`FAST_TRACK_READ_ONLY` 的 **5 个闸位全部生效**（无 config/env 覆盖，全仓仅一处赋值）：

| # | 位置 | 拦什么 |
|---|---|---|
| 1 | `paper_broker.py:167` | `place_order` 入口 —— **覆盖全仓所有 place_order 调用**（daemon ×9 · orchestrator ×3 · async_orders ×2），返回 `status="SKIPPED"` |
| 2 | `trading_daemon.py:1681` | BUY async 挂单（在 `place_limit_order`/`place_batch_orders` **之前** `continue`）⇒ 连 `pending_orders` 行都不写 |
| 3 | `trading_daemon.py:2417` | 隔夜跳空止损 SELL |
| 4 | `trading_daemon.py:2547` | T+3 到期退出 SELL |
| 5 | `trading_daemon.py:2677` | 组合止损 `_check_stop_loss_portfolio_sqlite` |

**豁免**：`replay_*` 账户（`paper_broker.py:26`；`_portfolio_name()` 产出 `replay_hunter_x`，不在 `FAST_TRACK_ACCOUNTS` 内）—— 实测 `src/replay/driver.py:263,273,431,444` 照常成交。

⇒ 只读账户现在**既不买也不卖**（记忆 `finagent-crocodile-zero-buy-rootcause` round-10 的修复已落地）。

### D1b. BUY 完整闸门链（猎豹，**20 道，全部 BLOCKING**）

`trading_daemon.py` 行号；`→` 后为拒因：

```
 1 FrequencyEngine.should_trade        777   整轮频率闸
 2 block_dead_buys                    1157   ★生死簿（RECORD_ONLY=False = 真挡）
 3 top-3 截断 signals[:3]             1396   ★静默丢弃（SELL 排在前，1355）
 4 ST                                 1404
 5 峰值回撤 >15%                      1410   MAX_DRAWDOWN_HALT
 6 板块集中度 >40%                    1416   MAX_SECTOR_PCT
 7 手数校验                           1444
 8 DeepThinker 蒙特卡洛               1451   conf>0.65 且 approved=False 则挡
 9 MIN_TRADE_VALUE                    1464   (=1100)
10 涨跌停 / 熔断                     1523-1527
11 apply_chase_filters_hunter         1554   追涨 6 道
12 position_saturated                 1592
13 min_trade_value_shrink             1600
14 现金不足                           1612
15 已投上限                           1620
16 行业集中度 >40%                    1630
17 黑名单/冲突/pending/重复买         1641,1644,1648,1658
18 validate_buy_intent（goal 账本）   1666
19 FAST_TRACK_READ_ONLY               1681   ← 终端
20 FAST_TRACK_READ_ONLY (broker)      paper_broker.py:167  ← 终端
```

SELL 侧同样双终端：`1707 → paper_broker.py:167`，另加 `2417`/`2547`/`2677` 三处显式闸。
> 链条**几乎全是 blocking，无 record-only 兜底**。唯一被值关掉的闸 = `:1568`（`BUY_MOMENTUM_CAUSAL_MIN=0.0`）。

### D1c. ⚠️ **潜在绕闸口（今日无泄漏，但是结构性风险）**

`src/simulation/portfolio.py` 的 `PaperPortfolio.execute_buy:398` / `execute_sell:618` **自身不带 READ_ONLY 检查** ——
硬闸只存在于 `PaperBroker.place_order` 及其调用方。今日无实害（`portfolio.py:16` 之外无直接调用者），
**但未来任何直接调用快轨 `PaperPortfolio` 的新代码都会绕过硬闸**。同类暴露点：`trading_daemon.py:1938`（`_redeploy_cash` BUY，无显式检查，仅靠 broker 闸兜住）。

## D2. 三个账户能不能下单（**代码判定**）

| 账户 | ID | 初始资金 | 能下 BUY？ | 能下 SELL？ | 判据 |
|---|---|---|---|---|---|
| **猎豹** `main_paper` | `sim_portfolios.id=1` | 50,000 | 🔴 **不能** | 🔴 **不能** | `paper_broker.py:167` 硬闸 + 3 处直写闸 |
| **鳄鱼** `portfolio_2` | `sim_portfolios.id=2` | 500,000 | 🔴 **不能**（且上游被生死簿先挡） | 🔴 **不能** | 同上 + `factor_graveyard` 先挡 |
| **执行轨** `execution_track` | `exec_account.id=1` | 500,000 | 🟢 **是**（唯一） | 🟢 **是** | 走 `ExecutionLedger`，**不经 `paper_broker.place_order`** |
| Track B `live_track` | `exec_account.id=7` | 50,000 | ⚪ 人肉 | ⚪ 人肉 | 独立账本，`exec_orders` **0 行**（尚未记过实盘成交） |

## D3. 账户实测状态（**库为准**，2026-09-19）

```
sim_portfolios:  (1,'main_paper',50000, cash=46651.96)     (2,'portfolio_2',500000, cash=509954.59)
sim_positions:   0 行（两账户都是空仓）
sim_trades:      portfolio 1 → BUY 85 / SELL 53, 最后成交 2026-09-04
                 portfolio 2 → BUY 82 / SELL 122, 最后成交 2026-09-14
sim_orders:      portfolio 1 → 441 笔（末 09-04）；portfolio 2 → 483 笔（末 09-14）
sim_daily_snapshots: 09-14 起 num_positions=0，total_value == cash（完全空仓）
pending_orders:  149 行，最新 execute_at = 2026-09-14（status=cancelled）
```
⇒ **09-15 / 09-16 / 09-17 / 09-18 四个交易日 0 成交。** 与 D1 硬闸时间线吻合。

## D4. 最后交易日（2026-09-18）完整取证 —— **"为什么零成交"的精确分解**

| 阶段 | 数量 | 证据 |
|---|---|---|
| daemon 产生 **BUY 候选** | **589** | `gate_rejections` WHERE date=09-18 AND gate='factor_graveyard' AND signal_type='BUY' |
| ↳ 全部被 **生死簿** 拒绝 | 589 | 理由分 `已证伪因子[anomaly]` / `[momentum]` / `[chart_math]` |
| daemon 产生 **SELL 候选** | **40** | `pre_gate_signals` 09-18（main_paper 25 + portfolio_2 15） |
| ↳ 被 `t1_no_position` 拒 | 11 | 空仓 → 无可卖持仓 |
| ↳ 被 `ST` 拒 | 3 | |
| ↳ 被 `board_lot` 拒 | 1 | |
| ↳ **到达 `place_order`** | **11** | `web_server.stdout.2026-09-18.log`：`READ_ONLY_SKIPPED` × 11，**全部 `portfolio=main_paper` `direction=SELL`** |
| **最终成交** | **0** | `sim_trades` 无 09-18 行 |

> **结论**：09-18 的零成交是**两道设计闸串联**的结果 —— BUY 全部止于**生死簿**（`FACTOR_GRAVEYARD_RECORD_ONLY=False`，09-06 起生效），SELL 全部止于 **READ_ONLY 硬闸**。
> ⚠ 这与记忆 `finagent-crocodile-zero-buy-rootcause`（09-15）的**分账户**结论一致：鳄鱼的零 BUY 一级闸是生死簿/分级（早于 READ_ONLY）。
> ⚠ 但 09-15 记的「猎豹 1923 BUY SKIPPED」**在 09-18 已不成立**（09-18 BUY 根本没走到 place_order）—— 数字随口径逐日变，本文只对 **09-18** 负责。

**逐日 `READ_ONLY_SKIPPED` 计数**（daemon 日志实测）：
| 日期 | 次数 |
|---|---|
| 09-15 | 474 |
| 09-16 | 21 |
| 09-17 | 0 |
| 09-18 | **11**（全 main_paper / 全 SELL） |
| 09-19(六) | 0 |

## D5. 执行轨实测（**唯一活的下单路径**）

```
exec_orders:  21 行，全部 status=FILLED，最新 2026-09-18
  09-18 REPO_REDEEM GC001 500000 FILLED / 09-18 REPO GC001 500000 FILLED
  09-17 IPO 601091 65000 FILLED / 09-16 IPO 688837 10000 FILLED / 09-10 IPO 301689 12000 FILLED
exec_events:  4 行（IPO：09-09 301699 / 09-10 301689 / 09-16 688837 / 09-17 601091）
exec_repos:   9 行，GC001 逐日滚转 09-07 → 09-18，rate=1.8%，最新 maturity=2026-09-21
exec_account: execution_track cash=246.59 frozen=500000（逆回购全额锁定）
exec_dividend_state: 1 行（601006, 20251231, 13500 股, dividend_done=1）
```
**证据**：`web_server.py:1967-1968` `from src.agent.execution_pipeline import run_daily; exec_report = run_daily(today)`，在 `post_market` 内。
**性质**：**不是券商**——是"生成真金指令日报供人肉复制"（`docs/live-trading-manual.md`）。
⚠ `exec_fills` / `exec_positions` / `exec_nav` **三表 0 行**：成交/持仓/Nav 都靠 `live_track` CLI 手工录入，尚未录过。

---

# E. 我没能核实的（**诚实清单**）

| # | 项 | 为什么没核 |
|---|---|---|
| E1 | `FinAgent_NightLearn` 为何 Disabled；09-09 后是否由进程内 scheduler 接管 | 无对应 scheduler 事件名，未追 |
| E2 | `FinAgent_Backup` LastResult=255 / `FinAgent_0800_restart`=2147943467 / `FinAgent_IC_Eval`=1 的**根因** | 只取了返回码，未读脚本日志 |
| E3 | `stock_daily` 四个估值列是否仍 100% NULL（backlog D1′） | 未重测 |
| E4 | 退市股（439 只）**是否已回补进 `stock_daily_qfq`** | 未做 code 集合比对 |
| E5 | `holder_number.end_date` 出现字符串 `nan` | 只看到 `MAX='nan'`，未查影响面 |
| E6 | `margin_trading.short_balance` 现状（2601 行 **0 个 NULL**） | 与记忆「#97 修成 NULL」不符，未定位是修复未生效还是已改成真值 |
| E7 | 270 个根目录 .py + 398 个 `scripts/*.py` 里哪些是**仍在用**的运维工具 | 只扫了"是否引用 src 模块"，未做反向活跃度判定 |
| E8 | `src/web/static/` 前端功能面 | 本次只数后端端点 |
| E9 | `docs/ARCHITECTURE.md` 里「~170 模块 / agent 52」等数字的**其他**漂移处 | 只抽验了三处（模块数、dynamic_adjuster、act 跳过），未做全文 diff |
| E10 | `AgentOrchestrator.act` 阶段在**手动交易时段**跑 `schedule run-daily` 时是否会与 daemon 打架 | ARCHITECTURE:39 已标此为休眠路径风险，未实测 |
| E11 | 当前运行的 daemon 是否与磁盘上的 `paper_broker.py` 同一版本 | 只读约束下未做进程检查 |
| E12 | `FinAgent_FHHybrid`（每 3h×5 天重复）是否已过 5 天窗口而失效 | 在 `register_fh_hybrid_task.ps1` 里注册过，但 **`Get-ScheduledTask` 里查不到** —— 是过期注销还是从未注册成功，未定位 |
| E13 | `portfolio.py:398/618` 无 READ_ONLY 检查的**真实可利用性** | 今日无直接调用者（见 §D1c），未做调用图穷举 |

---

## 附一、交叉核对记录（**审计器说错 ≠ 事实错**）

本测绘的调度/账户两路曾由独立分身并行审计，其报告与本人直接核验**结论一致**，但**一处数值有误**，按记忆
`finagent-memory-auditor-false-positive` 的铁律记录在此：

| 项 | 分身报告 | 本人直接核验 | 裁定 |
|---|---|---|---|
| `FinAgent_0800_restart` LastTaskResult 的十六进制 | `0x800710AB` | `2147943467` 手算 = **`0x8007042B`** | **本人正确**（逐位除 16 还原：`8,0,0,7,0,4,2,B`） |
| `auto_run.bat` 三个调用任务全 Disabled | ✅ 报出 | ✅ 同 | 一致 —— **这条是分身先发现的，价值最高** |
| `replay/asof.py` 零外部引用 | ✅ 报出（唯一命中是 `replay_daily.py:50` 字符串） | ✅ 复核同 | 一致 |
| `MultiArmedBandit`/`MoneyFlowMonitor` 死件、`CrowdingMonitor` 活 | ✅ 报出 | 未独立复核，采信并标注 | 采信（低风险） |
| `portfolio.py:398/618` 无 READ_ONLY 检查 | ✅ 报出 | 未独立复核，采信并标注 | 采信（见 §D1c） |
| 六路 `place_order` 调用点覆盖 | 报告称 daemon ×9 / orchestrator ×3 / async_orders ×2 | 未逐点复核 | **未抽验**（按记忆 `work-style-subagent-citation-format` 显式标注） |

---

## 附二、一页速查

```
有什么在跑:  98 表 · 10 调度事件 · 20 Windows 任务 · 605 条记忆 · 27 API · 219 个 src 模块
             post_market 15 阶段全链 · 执行轨(打新/逆回购/红利/恐慌/中签卖) · 观察层 12 key
             因子 35：wired 2 · observing 5 · dead 28
             ⚠ 只有【进程内 TradingScheduler】在跑; schtasks 的 CLI 链已停用

没什么:      期权(真没有) · L2/tick(真没有) · 券商API(真没有) · 做空路径(真没有)
             可转债溢价率(数据墙) · 港美股个股(仅指数快照) · 行业PIT(关键路径#148)
             2018/2020 数据域 ✅09-19 已不缺 · 北交所 ✅已补 344 只

建了不跑:    ★B0 整条 CLI 8 阶段流水线休眠(auto_run.bat 零启用调用者)
             完全死代码 10 个(B1) · 仅脚本调用 14 个(B2) · 有函数/表零消费者 17 类(B3)
             最刺眼的: CLI 8 阶段链 / decay_importance 零调用 / 周度因子进化未注册 /
                       3 张 exec_* 空表 / replay/asof.py 仍未接线 / 生死簿外无第二活闸

双账户:      猎豹 main_paper  → 不能买 不能卖(设计如此, 09-05 起)
             鳄鱼 portfolio_2  → 不能买 不能卖(设计如此, 09-05 起)
             执行轨 execution_track → ✅ 唯一活路径, 09-18 还在滚 GC001
             两账户实测: 0 持仓, 09-15~09-18 四日 0 成交
             ⚠ 潜在口子: portfolio.py:398/618 无 READ_ONLY 检查(今日无调用者)
```

**核验口令**（复现本文关键结论）：
```bash
curl -s localhost:8888/api/health                      # 活体
cat <EXCLUDED_DATA_ROOT>/database/scheduler_state.json      # 10 事件
grep -n "FAST_TRACK_READ_ONLY" src/simulation/paper_broker.py   # :27 =27 True / :167 闸
python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute(\"SELECT gate,signal_type,COUNT(*) FROM gate_rejections WHERE created_at>='2026-09-18' GROUP BY 1,2\").fetchall())"
```
