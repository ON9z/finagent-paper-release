# FinAgent 架构总图（从上至下 · 启动到结束）

> 中国A股 AI 量化交易系统（纸面交易，合规优先）。本文是「一张图看懂全系统」的总图：
> 从启动到结束的生命周期、每日时间线、三账户、数据流、以及 10 层 **~230** 模块的完整清单（⚠ 2026-09-26 实测；原文写 ~170）。
> 与 `.claude/skills/finagent.md`（模块逐条注释）互补；本文补全生命周期/时间线 + 重放引擎 + 复盘归因 三块。
>
> ⚠️ **2026-09-26 订正**：本文原写「盘中两账户跑信号/**下单**」等 —— ⚠ **与代码相反**（`src/simulation/paper_broker.py` `FAST_TRACK_READ_ONLY = True`，自 09-05 起**研究轨只产信号、不下单、不改持仓**）⇒ 已就地改正。⛔ 别把「0 笔成交」读成「通路坏了」。

---

## 1. 系统概览（一句话 + 三层栈）

**一句话**：盘前抓数据 + 执行轨打新 → 盘中两只「脑」分别用不同风格跑信号（⚠ **不下单** —— 见文首订正；生死簿挡死因子 BUY）→ 盘后深度分析 + 执行轨(逆回购/红利调仓/恐慌逆向/中签卖) + 复盘归因 + 学习 → 每天落库、每周/每月合成，全程纸面闭环验证。

```
数据层:     Sina/Baostock/Tencent/AKShare/东财/问财 → SQLite (market_data.db **~106 表**（⚠ 2026-09-26 实测用户表数；原文写 ~70） + minute_bars.db + agent_memory.db + replay.db)
分析层:     regime(市场状态) / technical(指标) / sector(板块) / chase_filters(追涨过滤) / limit_up(涨停) / sentiment(情绪) / panic_extreme(恐慌极值)
智能体:     SignalEngine(4层信号,全已证伪) → Strategist(13策略投票) → RiskManager(Kelly) → factor_graveyard(生死簿) → TradingDaemon(盘中) / AgentOrchestrator(盘后)
研究层:     factor_library(25因子) + factor_backtester(10闸门) + factor_researcher(研究员化) — 唯一活 alpha 杠杆
模拟层:     PaperPortfolio + PaperBroker(T+1/涨跌停/印花税/滑点) + DualPortfolioManager(5铁律) + Backtester ‖ ExecutionLedger(执行轨 exec_*)
记忆层:     AgentMemory(SQLite向量嵌入) + ForgettingCurve + 复盘归因(attribution) + 学习官(learning_officer) + 记忆审计
```

---

## 2. 三账户（核心概念，最易混淆）

| | **猎豹 Hunter**（盘中脑） | **鳄鱼 Validator**（盘后脑） | **执行轨 Execution**（日历脑） |
|---|---|---|---|
| DB 名 | `main_paper`（sim_* 表） | `portfolio_2`（sim_* 表） | `execution_track`（exec_* 表） |
| 资金 | 5万 | 50万 | 50万 |
| 触发 | 信号（盘中扫描） | 信号（盘后分析，act 跳过） | **日历**（确定性，无因子/无 LLM） |
| 风格 | 即时 MARKET、追动量 | 延迟 LIMIT、确认趋势 | 打新/逆回购/红利底仓/恐慌逆向 |
| 引擎 | **TradingDaemon**（45-60s 扫描） | **AgentOrchestrator**（run_daily_cycle） | **ExecutionLedger** + `execution_pipeline` |

- **猎豹/鳄鱼 = 研究轨**（signal-triggered，PaperPortfolio，sim_* 表）。盘中两账户都走 daemon **跑到下单入口**，但该入口**被代码闸死**（只产信号）；盘后鳄鱼由 orchestrator 深度分析。
- **执行轨 = 平行轨**（calendar-triggered，ExecutionLedger，exec_* 表），自述「不需要因子/策略/投票/LLM」，产出人工复制的真金指令日报。09-05 起接 scheduler 事件（pre_market 打新 / post_market 逆回购+红利调仓+恐慌逆向+中签卖出+结算）。

> ⚠️ **研究轨两脑互不相连**：盘中两账户都走 daemon（`_execute_trading_cycle` main_paper + portfolio_2），⚠ **但下单入口被 `FAST_TRACK_READ_ONLY` 闸死**；盘后鳄鱼由 orchestrator 深度分析。执行轨走独立 ExecutionLedger（exec_* 表），与研究轨两本账互不连通。
> orchestrator 的 `act` 阶段在非交易时段**自动跳过**（`orchestrator.py:318`），所以它产出的 5 条 BUY 建议**在自动化路径里永不执行**。
> ⚠️ **注意**：act 代码其实开**两个**账户（`main_paper[:5]` + `portfolio_2[:3]` "Second pass"，`orchestrator.py:1292/1492`），并非只开 main_paper——只是整段在盘后被跳过，所以是「休眠路径」。若人工在交易时段手动跑 `schedule run-daily`，act 会复活成第二条交易路径，可能与 daemon 打架（虽有 anti-hedging/资金约束挡一部分）。
> 详见记忆 `finagent-crocodile-trade-path`。

**5 铁律**（DualPortfolioManager）：统一风险%（单笔损失=总资金×1.5%）/ 分账户跟踪（猎豹看回撤%、鳄鱼看绝对亏损）/ 流动性冲击（鳄鱼模拟滑点、猎豹忽略）/ 独立决策（不跨账户对冲）/ 每周对比。

---

## 3. 生命周期：启动到结束

### 3.1 进程角色

| 进程 | 启动方式 | 职责 |
|---|---|---|
| `web_server` | `python -m src.web_server`（或 `Desktop/FinAgent.bat`） | 主进程：HTTP:8888 仪表盘 + 内嵌 TradingDaemon + Scheduler + 健康监控 |
| `watchdog` | `watchdog.bat`（60s 轮询） | 检测 8888 端口，web_server 死了就重启 |
| Windows 计划任务 | **20 个** schtasks（⚠ 2026-09-26 用 `Get-ScheduledTask` 实测；原文写 12。⛔ **别用 `schtasks /query \| grep` 去数** —— ⚠ 实测它对本机这批任务返回 **0 命中**（编码/通路问题）⇒ ⭐ 一个瞎的通路会把「有 20 个」答成「0 个」）| 到点拉起盘前/盘后/采集/备份/学习等一次性脚本 |

### 3.2 启动序列（`web_server.run_server()`）

1. 初始化 logging（structlog + RotatingFileHandler 50MB×10）
2. 加载 ConfigLoader（default→strategy→risk→env 合并，`${}` 变量解析）
3. 建 DB engine（SQLAlchemy NullPool + WAL + 5s busy timeout）
4. 启动 **TradingDaemon**（盘中猎豹，45-60s 扫描线程）
5. 启动 **Scheduler**（TradingScheduler，4 事件，NTP 校时 30min 缓存，睡眠恢复）
6. 启动 **健康监控**（`_health_monitor` 后台线程每 30s：daemon 30 + 数据新鲜度 30 + 错误 20 + uptime 20）
7. 起 HTTP server 绑 8888，进入 serve_forever 主循环

### 3.3 每日时间线（交易日）

| 时间 | 事件 | 谁触发 | 干什么 |
|---|---|---|---|
| 02:00 周日 | DB-Optimize | schtasks | SQLite 优化 |
| 03:30 周六 | IC_Eval | schtasks | 信息系数评估 |
| 03:40 | FundHoldings | schtasks | 基金季报重仓采集 |
| 08:50 | keep-awake 开始 | Scheduler | 防休眠，保到 16:30 |
| 09:15–09:25 | 集合竞价 | daemon | CALL_AUCTION 窗口 |
| **09:20/09:25** | **pre_market** | Scheduler | 盘前简报（隔夜外盘/昨收指数/盘前新闻）+ **执行轨打新 run_premarket** |
| 09:30 | 开盘 | daemon | MORNING_OPEN，盘中扫描正式开始 |
| 11:30 | 午盘收 | daemon | MORNING_CLOSE |
| **11:35** | **mid_day** | Scheduler | 午间检查（状态快照） |
| 13:00 | 午后开 | daemon | AFTERNOON_OPEN |
| 14:57 | 收盘集合竞价 | daemon | CLOSING_AUCTION_START |
| 15:00 | 收盘 | daemon | AFTERNOON_CLOSE，扫描停 |
| **15:05** | **post_market** | Scheduler | 收盘全流程：orchestrator run_daily_cycle（7 阶段）+ **执行轨 run_daily**（逆回购/红利调仓/恐慌/中签卖/结算） |
| 15:30 | Backup | schtasks | 数据库备份 |
| 16:30 | keep-awake 结束 | Scheduler | — |
| 18:30 | EveningCollect | schtasks | 大宗交易 + 资金流 18:30 兜底回补 |
| **20:00** | **evening** | Scheduler | 晚间复盘（Reflector 深度反思 + 复盘归因） |
| 23:00 | NightLearn | schtasks | 夜间学习 |
| 23:50 | LogArchive | schtasks | 按日归档 web_server.stdout 日志（存 3 天） |

### 3.4 盘中 daemon 扫描循环（⚠ 猎豹**跑到下单入口**的地方 —— 该入口自 09-05 起被闸死）

daemon 动态间隔：**45s**（活跃）/ **60s**（常规）/ 10s / 120s，全宇宙每 10 tick 扫一遍，每 tick 批量 50 只。

每 tick 流程：拉行情 → 过滤（ST/涨停次日不追/北向/隔夜/浮亏禁补/is_over/panic）→ 信号生成（规则+ML+异常+图形+新闻+智能卖/死资金）→ 冲突解决（`_resolved`）→ **top-3 执行上限截断** → 执行闸门（ST/仓位/费用/追涨/行业/黑名单/Goal账本）→ **下单入口**（⚠ 研究轨该入口被 `FAST_TRACK_READ_ONLY` 闸死）（PaperPortfolio 撮合）。

> 实测 08-28：猎豹 `by_gate`（真闸门拒绝）为**空**，`execution`（top-3 截断）= 67 —— **top-3 执行上限才是真实瓶颈**，不是 reject 闸门。

### 3.5 盘后 orchestrator 七阶段（`run_daily_cycle`）

`observe → analyze → think → decide → act → reflect → brief`
（`act` 在非交易时段跳过 → 盘后 BUY 永不执行）

---

## 4. 数据流

```
Sina(实时行情/GBK) ┐
Baostock(日线/分钟/估值) ├→ 6源降级链(sina→baostock→tencent→akshare→iwencai→mootdx)
Tencent(估值/涨跌停价) ├→ FileCache/SQLiteCache → SQLite
AKShare(基金/龙虎榜)  ┘
东财 datacenter(资金流/龙虎榜/大宗/融券/解禁)

→ 分析层(regime/technical/sector/…) → 信号(4层) → 策略(13投票) → 风控(Kelly) 
→ **下单入口**(daemon 盘中 / orchestrator 盘后；⚠ 研究轨该入口被闸死) → PaperPortfolio 撮合 → sim_trades/positions 落库
→ 盘后: 复盘归因(attribution) + 学习(learning_officer) → agent_memory.db
```

分钟线：`minute_collector.py` 每 5 分钟后台线程采全宇宙（~6847 只）→ `minute_bars.db`（⛔永不删除 = ML 训练数据）。

执行轨（平行，绕开信号层）：scheduler 事件 → `execution_pipeline`(打新/逆回购/红利/恐慌/中签卖) → `ExecutionLedger`(exec_* 表) → 真金指令日报。

---

## 5. 模块清单（10 层 **~230** 模块；⚠ 2026-09-26 实测，原文写 ~170）

> 逐条用途注释见 `.claude/skills/finagent.md`「Complete Module Reference」（2.0 版 = 模块逐条注释 + 研究定论）。此处给结构全貌。

### 5.1 入口与启动
- `src/main.py` → `src.cli.app:main`（Typer）
- `src/cli/app.py` — 根命令 + `schedule run-daily`（8 阶段流水线主入口）
- `src/web_server.py` — 主进程（HTTP + daemon + scheduler + 健康监控）
- 根脚本 **238** 个 `.py`（⚠ 2026-09-26 实测；原文写 166 —— 见文末「数的重算命令」）（回补/回测/诊断/采集器）+ `.bat/.ps1`（`FinAgent.bat`/`watchdog.bat`/`setup_scheduler.ps1`）

### 5.2 数据层 `src/data/`（**~58 模块**（递归）/ 18（顶层）；⚠ 2026-09-26 实测，原文写 ~44）
- **sources/**：`sina_client`(主源) `baostock_client` `tencent_client` `akshare_client` `iwencai_client` `miaoxiang_client`(东财妙想) `mootdx_client`(⚠️已失效) `source_chain`(降级链)
- **market/**：`stocks` `indices` `funds` `dragon_tiger` `margin` `northbound` `etf_scanner` `block_trade` `fund_holdings` `_helpers`
- **news/**：`scraper` `nlp_pipeline`(jieba) `sentiment`(规则) `policy_extractor`
- **storage/**：`database`(engine) `models`(28 ORM) `repositories`(13 repos)
- 顶层 fetcher：`money_flow`(东财主力) `margin_fetcher`(融券) `northbound_fetcher`/`northbound_deal`(北向, 24/8停披露) `fundamentals` `control` `futures`(基差) `macro` `overnight`(隔夜外盘) `shareholder`(质押) `unlock_fetcher`(解禁) `reduction_fetcher`(减持公告) `universe`(宇宙同步) `pipeline`(编排)

### 5.3 分析引擎 `src/analysis/`（**17 模块**；⚠ 2026-09-26 实测，原文写 15）
`regime`(市场状态机) `technical`(指标库+ATR止损) `sector_rotation` `fundamental` `sentiment` `screening` `chart_math` `ai_advantage` `northbound_analyzer` `market_signals` `short_term_sentiment`(情绪周期) `chase_filters`(6道追涨过滤) `limit_up`(涨停次日不追) `panic_extreme`(恐慌极值) `attribution`(收益归因 alpha/beta)
> 注：复盘归因系统是 `src/agent/attribution.py`（4块），与 `analysis/attribution.py`（收益归因）不同。

### 5.4 AI Agent 脑 `src/agent/`（**98 模块**（递归）/ 91（顶层）+ 7 tools；⚠ 2026-09-26 实测，原文写 52）
**核心决策**：`orchestrator`(7阶段) `trading_daemon`(盘中信号→下单入口，⚠ 研究轨被闸死) `strategist`(13策略) `signal_engine`(4层信号) `risk_manager` `timing_engine` `frequency_engine` `intelligent_sell` `deep_thinker` `radar_engine` `advanced_framework` `fact_checker` `account_optimizer`(⚠️死代码) `goal_ledger` `hunter_strategy`(猎豹策略) `t3_band`(T+3波段) `market_adaptive` `system_health`

**因子研究（唯一活 alpha 杠杆）**：`factor_library`(25因子) `factor_backtester`(10闸门) `factor_researcher`(研究员化) `factor_graveyard`(生死簿闸门) `volume_ratio_filter` `sentiment_extreme_backtester` `grid_backtester` `execution_rule_backtester`

**执行轨**：`execution_pipeline`(流水线) `ipo_reminder`(打新) `ipo_exit`(中签卖) `cash_manager`(逆回购) `dividend_lowvol_selector`(红利选股) `panic_rebalance`(恐慌逆向C2) `unified_reconcile`(统一对账) `red_flag_guard`(排雷)

**反思/学习/记忆**：`reflector`(每日反思) `briefing`(简报) `memory`(向量记忆) `memory_auditor`(记忆审计) `learning_officer`(学习官) `daily_cycle` `review_system`(三层复盘) `attribution`(复盘归因) `news_event_gate`(新闻闸门) `data_lifecycle`(⚠️死代码)

**学习器**：`trade_learner`(龙虎榜/北向) `sina_learner` `web_learner` `ant_learner`(基金) `bilibili_learner`

> ⚠ **2026-10-06 账本 `216` 加注 —— ⛔ 只加注、⛔ 不改写上面「龙虎榜」三个字（改写会消灭证据）**：
> `trade_learner` 的「龙虎榜」**名实不符**。`src/agent/trade_learner.py::learn_from_dragon_tiger` 的
> docstring（`:4` 与 `:41`）逐字写 `Dragon Tiger Board (龙虎榜)`，而它实际 GET
> `push2.eastmoney.com/api/qt/clist/get` · `fid=f3` · `fs=m:0+t:6+f:!2,m:0+t:13+f:!2`（**深市 `m:0`**）
> ⇒ 实取 **深市主板涨幅榜前 20**（2026-09-30 与库内 `change_pct desc` 前 8 **逐位同序**：
> 001246 / 002226 / 000692 / 001318 / 002242 / 002388 / 002164 / 002866）。
> ⭐ 本仓**真正的**龙虎榜写者是 `src/data/market/dragon_tiger.py`（**另一个端点** `RPT_DAILYBILLBOARD_DETAILSNEW`）；
> `fid` 与 `fs` 在整个 `src/`+`scripts/` 里**只**出现在 `trade_learner.py:50`。
> ⚠ **边界**：同序比对只在**有数据的那一天**（09-30）做过 ⇒ ⛔ 未证该 `fs` 在每个交易日都等于涨幅榜。
> ⚠ 消费方 `learn_and_store()` 把「主力资金今日买入: A, B, C」以 importance 0.55 写进记忆 ⇒
> 真实语义 = 「**深市主板涨幅榜前 20 里主力买入额最高的 5 只**」（选择偏差 + 名实不符）。

**知识**：`knowledge_graph`(申万图谱) `llm_client`(8 provider) `scheduler`(4事件)

**tools/**：`registry`(13工具) `market_query` `portfolio_query` `news_query` `iwencai_query` `knowledge_query`

### 5.5 ML 引擎 `src/ml/`（7 模块）⛔ 方向预测已关闭
`trainer`(FeatureEngineer+LSTM/MLP) `predictor`(推理, 权重0.9→0.0) `minute_collector`(全宇宙分钟采集) `data_pipeline`(训练数据) `backtest`(纸面回测报盈亏) `evaluation`(balanced_metrics/MCC)
- 日线 GBDT AUC 0.496 / LSTM 0.503 / 分钟 0.588 = 全判死。落盘 `ml_model_real.pt`(39特征) + `ml_model_minute.pt` + `.meta.json`(M2归一化)。

### 5.6 模拟/撮合 `src/simulation/`（**15 模块**；⚠ 2026-09-26 实测，原文写 14）
`portfolio`(纸账户) `paper_broker`(订单生命周期) `async_orders`(异步限价/分批) `constraints`(T+1/涨跌停/ST) `fee_calculator`(佣金/印花税/过户费) `backtester`(向量化) `dual_portfolio`(5铁律) `dynamic_adjuster`(⚠️死代码) `target_manager` `metrics` `matching`(撮合纯函数) `corporate_action`(分红送转) `execution_ledger`(执行账本 exec_* 表)

### 5.7 重放引擎 `src/replay/`（8 模块）
`replay_db`(隔离库) `asof`(AsOf时点, ⚠️预留未接线) `historical_quotes`(历史行情) `universe`(逐tick宇宙复刻) `driver`(replay_daily_cycle) `crocodile`(鳄鱼重放) `reconcile`(三层对账)
- 详见 `docs/replay-engine.md`

### 5.8 工具层 `src/utils/`（**15 模块**；⚠ 2026-09-26 实测，原文写 10）
`config_loader` `calendar`(交易日历) `cache`(FileCache) `sqlite_cache`(SQLiteCache) `logging_config` `errors`(5级异常) `global_state`(safe/panic_mode) `constants` `module_state`(防对冲黑名单) `notify`(飞书/钉钉/企微/Server酱)

### 5.9 Web 服务 `src/web_server.py` + `src/web/static/`
20+ API 端点（health/daemon/scheduler/trades/portfolio×2/briefing/dashboard/pipeline/search/memory_audit/miaoxiang 等）

---

## 6. 关键约束（铁律，勿破）

- ⛔ 一切交易以 A 股规则和法律法规为前提（最高优先级）
- ⛔ 分钟线永不删除（**1,782 万条** = ML 训练数据；⚠ 2026-09-26 实测 `minute_bars`；原文写 329 万 —— ⚠ 那是很久以前的快照）
- ⛔ 北向/融资数据一旦补拉，**追加而非覆盖**
- ⛔ 反爬红线：>5 req/s、≥10 并发、≥200 req/min、≥300 req/5min 会触发封禁
- 均回测驱动（改信号/策略前先回测）
- bare `python` = 3.14（错）；必须用 `C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe`
- stdout 是 GBK；脚本里 `sys.stdout.reconfigure(encoding='utf-8')`
- 绩效分析前必先对账 成交↔现金↔持仓（结构健康≠内容正确）
- 改 schema 必同步所有写表脚本；单次回补窗口勿超 2 年（超线性分块 750 天）
- 因子生死簿闸门：⚠ **2026-09-26 订正 —— 原写 `RECORD_ONLY=True` / 09-14 生效，值与日期【都与代码相反】**。代码实测：`FACTOR_GRAVEYARD_RECORD_ONLY = False` （`src/agent/factor_graveyard.py`）· `FACTOR_GRAVEYARD_ACTIVATE_DATE = "2026-09-06"`；而该文件 `:29` 注释逐字写「`RECORD_ONLY = True` 只记录不真挡(observe-first, **已弃用**)」⇒ ⭐ **值反了（True→False）、日期差 8 天（09-14→09-06）**，且**「已弃用」本文原先没写**。
- ⛔ 数据本体严格：前向收益序列消费必须 `shift(h)` 对齐（见 6.1 对齐契约），`.shift(1)` 是 look-ahead

### 6.1 前向收益对齐契约（数据本体严格，2026-09-10 立案）

`factor_backtester` 的 `excess_net[t]` = **前向 h 日超额收益**（`fwd_ret = close[t+h]/open[t+1] - 1`），
按**建仓日 t** 索引——收益要到窗口 [t+1, t+h] 走完才实现，在 t 时点**尚未发生**。

因此这条序列有两种合法对齐（数据本体不同，不可混用）：

| 序列 | 本体 | 消费方对齐 |
|---|---|---|
| 已实现 P&L（盘后跑完的净值/收益） | 每期值在当期期末已确定 | `.shift(1)`（用昨日的值） |
| `excess_net[t]`（前向 h 日收益，按建仓日索引） | 每期值要到 t+h 才确定 | `.shift(h)`（用 t-h 的值，其窗口 [t-h+1, t] 恰在 t 收盘走完） |

**根因（为什么会出现这个 bug）：** `param_tuner._prep_inputs` 给「因子自身态」5 个干预
（kelly / own_vol_target / own_dd_off / own_ma / shrink_kelly）算滚动统计时，机械套用了
「用昨日信息」的 `.shift(1)` 惯用法——但这套惯用法只对**已实现 P&L** 成立；对 `net`（前向收益）
用 `.shift(1)` 等于用 `net[t-1]`（其实现在 t-1+h）算 t 时权重 = **偷看未来**。又因 look-ahead 只会
**抬高**回测分（死因子被翻成 +0.3~+0.6），所有校验（sharpe/t/置换/PBO）都只会「看起来更好」而不会报错，
所以它静默存活了很久，直到对照「尺度翻转/死因子不应被救活」才被反证抓到。

**教训（数据本体严格 > 统计严格）：** 任何消费方拿到一个时间序列，先问「这序列每个值是在哪个时点
确定的」再选 shift 量；不要默认 `.shift(1)`。已排查范围：`factor_pnl_tracker.py:126` 曾遗漏 `h`
（live 观察账本，h=60 的 kelly 若叠加会中招，现已传 h）；其余 `src/` 内 `.shift(1)` 均为信号侧（盘后
披露因子用昨日值）或市场/价格侧（指数过去），正确。残留限制：`roll_sum` 对重叠前向收益求和是「平滑
NAV 代理」非严格 bug；sharpe 在重叠日收益上算属每-horizon 约定口径。

---

## ⚠ 本文里那些「N 个模块 / N 条」的数 —— **重算命令**（2026-09-26 加）

⭐ 本仓规矩（仓根 `CLAUDE.md` 逐字）：**任何「N 个因子 / N 条 / N 行 / N 万」都不许写死** ——
「要么给**一行派生命令**，要么显式标**日期快照**」。⚠ 本文原先**一个命令都没给**，全是写死的数
⇒ ⭐ 上面每处已就地改成 **2026-09-26 实测值**，并把命令列在这里（⛔ 别照抄数字，跑一遍）。

```
# 根部脚本数 / src 总模块数
ls *.py | wc -l                                   # 238（2026-09-26）
find src -name '*.py' | wc -l                     # 230

# 各子目录（⚠ 顶层与递归是【两个口径】，别混）
for d in agent simulation utils data analysis replay ml; do
  printf "src/%-12s 顶层=%s 递归=%s
" "$d" "$(ls src/$d/*.py 2>/dev/null | wc -l)" "$(find src/$d -name '*.py' | wc -l)"
done

# 表数（⚠ 只读）
python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print('用户表',c.execute(\"select count(*) from sqlite_master where type='table' and name not like 'sqlite_%'\").fetchone()[0])"

# 计划任务数（⚠ 必须用 PowerShell；schtasks | grep 在本机是瞎的，实测返回 0）
powershell -NoProfile -Command "(Get-ScheduledTask | Where-Object {$_.TaskName -match 'FinAgent'}).Count"

# 分钟线条数（⚠ 只读）
python -c "import sqlite3;print(sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro',uri=True).execute('select count(*) from minute_bars').fetchone()[0])"
```

⭐ **判据**：引用本文任何 N 之前，**先跑上面那行**；⚠ 若数对不上 ⇒ 是**本文旧了**，⛔ 不是你的测量错。
⚠ 与本文 §6「关键约束」同族：那条也写着「⛔ 分钟线永不删除」，而**它引的那个数原先小了 5.4×** ——
⭐ **一条正确的规矩，配一个错的数，读起来仍然像对的。**
