# W57 处置（**只读**）—— 2026-10-06

> **出处**：账本 `docs/backlog-master-20260917.md:4647`（W57）；任务由 team-lead 于 2026-10-06 下达。
> **唯一写出口** = 本文件。本次作业**未改账本、未改任何源码、未跑 git 写操作、未连任何生产库**。
> 解释器全程点名：`"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -c "…"`。
> **数据源**：`docs/audit-staleness-20260925/P3-CENSUS.json`（顶层 list，223 条，369.5 KB；2026-09-25 快照）。
> **登记簿**：`docs/falsified-registry.md`（2026-09-19 快照，A 真死 41 / B 有条件活 27 / C 证据不足 17）。
> **三分法权威原文**：记忆 `finagent-mairui-unused-endpoints.md`（本文件 §3.1 逐字引用）。

---

## §0 本次运行的三段要求

### ① 跑过的命令 + 原始输出

**命令 A（普查复现 —— `class` 轴 + `verdict` 轴）**

```
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -c '
import json,collections,pathlib
d=json.loads(pathlib.Path("docs/audit-staleness-20260925/P3-CENSUS.json").read_text(encoding="utf-8"))
print("total",len(d)); print("class",collections.Counter(x["class"] for x in d))
b1=[x for x in d if x["class"]=="B1"]; print("B1",len(b1))
c=collections.Counter(x.get("verdict_有意不用") for x in b1)
for k,v in c.most_common(): print(repr(k),v)'
```

**原始输出**
```
total 223
class Counter({'B1': 212, 'B2': 7, 'B3': 4})
B1 212
'未核' 93
'非信号族·证伪判据不适用' 61
'已证伪' 48
'待核·倾向已证伪' 6
'已知设计·已登记' 4
```
⇒ `48+93+61+6+4 = 212` = **B1 的条数闭合** ✓（与账本 2026-09-26 / 09-27 / 09-30 三次复算逐项一致）。

**命令 B（93 条定位：逐 token 查登记簿 + 记忆库）**

把 93 条的 `name` 拆成 module-stem + 类名 token，对 `docs/falsified-registry.md` 全文 + `C:/Users/<USER>/.claude/projects/C--Users-<USER>/memory/` 下 **321 个非方法论** `.md`（已排除 `work-style-*` / `env-*` / `MEMORY*` / 索引件）做**词边界**正则匹配。完整输出 77.6 KB 已落盘
`…/tool-results/bk12y537v.txt`（= 本文件 §1 表格的数据来源）。

**命令 C（21 条「未登记」的第二通路复核）** —— 换工具（`grep -rl`）在同一批记忆件上重查：

```
for tok in BilibiliLearner PerturbationEngine NoiseFilter ForgettingCurve DailyCycle SystemHealth \
           CrossCorrelation MultiTimeframeFusion FundamentalFetcher get_fundamental_fetcher \
           DualPortfolioManager DataLifecycle account_optimizer valuation_timing_backtester; do
  grep -rl "$tok" "$MEM" --include="*.md" | grep -v finagent-project.md | wc -l; done
```
**原始输出**：14 个 token 中 13 个 = `0`，`account_optimizer` = `1`（命中 `work-style-id-space-collision.md`，是 work-style 件里的偶然出现，⛔ 非登记）。
⚠ **诚实边界**：命令 C 换的是**实现**（grep vs 我的 python 正则），⛔ **不是换语料**（两次读同一批记忆件）⇒ 它只证实「**用两种读法都没命中**」，⛔ 不构成「世界里不存在它」。

**命令 D（② 的 41/3/4 复算）**：读 48 条的 `verdict_出处` 字段逐条归类（见 §2）。结果 **41 条落到 A 栏 id · 3 条引 `B15/A19` · 4 条写「同上（北向族）」**（= 48）。**与账本 2026-09-29 03:0x 那一笔逐字一致**（那笔是本笔的独立复算对象）。

### ② 没跑的判据 + 为什么（逐条）

| 没跑的 | 为什么 |
|---|---|
| **③ 三分法「逐项实测」判**（按 mairui 那份的做法真去量「净增量 / 有无消费方」） | ①本作业**只读且不改源码**，量的手段（跑数据源探针、查表行数）**超出只读边界**；②任务只要求「先定义三分 → 逐条归属 → 计数」，⛔ 未要求复刻 mairui 的配额实测。⇒ 本笔的 61 条归属**是凭对象自己的 docstring + 已知仓内事实判的【候选】**，⛔ **不是实测**（见 §3.3 置信列）。 |
| **93 条「是不是真的属于未核族」的逐条核** | 账本 2026-09-29 那一笔已明说它只核了**计数**、未核判词本身；本笔同理 —— 我只做**定位**（查登记簿/记忆库），⛔ 未复核 2026-09-25 那次普查为什么把它们判成「未核」。 |
| **「未找到」的穷尽性主张** | ⛔ 无。命令 B/C 的作用面 = **登记簿 + 记忆库两处**；⛔ 未查 `docs/` 其余 200+ 文件、⛔ 未查 `src/` 注释、⛔ 未查 git 历史。⇒ 一律写「**未找到**」，⛔ **不写「不存在」**（准则 07）。 |
| **② 的落账动作** | ⛔ 本作业**只读**，⛔ 不改账本 ⇒ §2 只产出**清单**，⛔ 不执行改判。 |
| **两处时点不同源** | 登记簿 = 2026-09-19 · P3-CENSUS = 2026-09-25 ⇒ ⛔ 不许当同源（本文件各处已分别标时点）。 |
| **`trigger_provenance`/`alt`/`searched` 的分布** | 本笔**未用**它们做判定（读了一眼：57 条 `alt` = group-template、4 条 = module-level；⛔ 无逐条决策信息）。 |

### ③ 覆盖与分母

| 量 | 值 | 出处 |
|---|---|---|
| 普查总条目 | **223** | 命令 A |
| `class=="B1"`（已建未使用） | **212** | 命令 A |
| ├ `verdict=未核` → **判据①** | **93** | 命令 A |
| ├ `verdict=已证伪` → **判据②** | **48** | 命令 A |
| ├ `verdict=非信号族·证伪判据不适用` → **判据③** | **61** | 命令 A |
| ├ `verdict=待核·倾向已证伪` | 6 | 命令 A |
| └ `verdict=已知设计·已登记` | 4 | 命令 A |
| 闭合式 | `48+93+61+6+4 = 212` ✓ | 命令 A |

⚠ **两个轴各自闭合、⛔ 不能在各自轴外相加**：`class` 轴 `B1 212 / B2 7 / B3 4`；`verdict_有意不用` 轴只在 `B1` 内定义。`B2(7)+B3(4)=11` 落在 `verdict==None(7)+长文本(2 实测)` 上（账本已记「长文本 4」复现不出，本笔实测**仍只有 2** —— ⛔ 差 2 未核，不猜）。

---

## §1 判据① —— 93 条未核族**定位**

**判定规则（本笔所定，可复核）**：对每条，凡**登记簿命中**、**或** 命中任一**非 `finagent-project.md`** 的记忆件 ⇒ 记「**已登记**」+ 出处；否则记「**未找到**」+ 已查面。
⚠ 「置信」列：**强** = 有专属记忆件（文件名即该对象）· **中** = 命中 2~5 件且非泛词 · **弱** = 单件泛词/偶然提及（⚠ **弱命中不等于该对象被系统登记过**）。

**已查面（对全部 93 条）**：`docs/falsified-registry.md` 全文 · 记忆库 `…/memory/` 321 个非方法论 `.md`（含文件名与正文）· 账本 grep。⛔ 未查其余 `docs/`、⛔ 未查 `src/` 注释、⛔ 未查 git 历史。

| # | name | 判定 | 出处 / 未找到·已查面 | 置信 |
|---|---|---|---|---|
| 01 | src/agent/allocation_backtester.py::mkt_of | 已登记 | `finagent-allocation-engine-p2.md` · `finagent-riskbudget-engine.md` · `finagent-breadth-panic-fix.md` | 中 |
| 02 | src/agent/bilibili_learner.py::BilibiliLearner.get_knowledge_summary | **未找到** | 仅 `finagent-project.md` 泛命中（命令 C 复核 = 0） | — |
| 03 | src/agent/briefing.py::BriefingGenerator.generate_quick_briefing | 已登记 | `finagent-briefing-*.md`（≥6 件）+ 共 19 件 | 强 |
| 04 | src/agent/composite_definer.py::CompositeDefiner.drop_one_marginal | 已登记 | `finagent-single-factor-to-composite.md` | 强 |
| 05 | src/agent/constraint.py::ConstraintAction.is_noop | 已登记 | 登记簿命中 `constraint` · `finagent-constraint-series.md` 等 14 件 | 中 |
| 06 | src/agent/daily_cycle.py::PerturbationEngine.get_validator_params | **未找到** | 仅 `finagent-project.md`（命令 C 复核 = 0） | — |
| 07 | src/agent/daily_cycle.py::NoiseFilter.check_correlation | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 08 | src/agent/daily_cycle.py::ForgettingCurve.minute_weight | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 09 | src/agent/daily_cycle.py::DailyCycle.pre_market | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 10 | src/agent/daily_cycle.py::DailyCycle.intraday_filter | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 11 | src/agent/daily_cycle.py::DailyCycle.post_market | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 12 | src/agent/deep_thinker.py::DeepThinker.weekly_cognitive_audit | 已登记 | `finagent-llm-maxtokens-empty-response.md` · `finagent-crocodile-trade-path.md` | 弱 |
| 13 | src/agent/factor_pnl_tracker.py::_reset_table | 已登记 | `finagent-tracker-series.md` · `finagent-factorpnl-rebuild-oom-fix.md` 等 12 件 | 强 |
| 14 | src/agent/frequency_engine.py::FrequencyEngine.update_positions | 已登记 | `finagent-replay-engine-progress.md` | 弱 |
| 15 | src/agent/frequency_engine.py::FrequencyEngine.update_signal_queue | 已登记 | `finagent-replay-engine-progress.md` | 弱 |
| 16 | src/agent/hunter_strategy.py::HunterStrategy.detect_signals | 已登记 | `finagent-capability-audit-20260823.md` · `finagent-spof-critique-20260829.md` · `finagent-feedback-loops-census.md` | 中 |
| 17 | src/agent/intelligent_sell.py::IntelligentSellDecider.get_summary | 已登记 | `finagent-ml-no-alpha-conclusion-20260828.md` 等 6 件 | 中 |
| 18 | src/agent/knowledge_graph.py::KnowledgeGraph.get_affected_industries | 已登记 | `finagent-go-stock-borrow.md` · `finagent-sector-leaders-fix.md` 等 | 中 |
| 19 | src/agent/llm_client.py::list_providers | 已登记 | `finagent-llm-optimization.md` · `finagent-h1-function-calling.md` 等 5 件 | 强 |
| 20 | src/agent/llm_client.py::get_env_key | 已登记 | 同 19 | 强 |
| 21 | src/agent/llm_client.py::LLMClient.chat_with_context | 已登记 | 同 19 | 强 |
| 22 | src/agent/llm_client.py::LLMClient.count_tokens | 已登记 | 同 19 | 强 |
| 23 | src/agent/llm_client.py::LLMClient.get_cost | 已登记 | 同 19 | 强 |
| 24 | src/agent/market_adaptive.py::MarketAdaptive.sell_threshold | 已登记 | `finagent-silent-bug-sweep-20260828.md` | 弱 |
| 25 | src/agent/market_adaptive.py::MarketAdaptive.position_size_pct | 已登记 | 同 24 | 弱 |
| 26 | src/agent/market_adaptive.py::MarketAdaptive.session_multiplier | 已登记 | 同 24 | 弱 |
| 27 | src/agent/market_adaptive.py::MarketAdaptive.volatility_adj | 已登记 | 同 24 | 弱 |
| 28 | src/agent/market_adaptive.py::MarketAdaptive.sector_confidence | 已登记 | 同 24 | 弱 |
| 29 | src/agent/market_adaptive.py::MarketAdaptive.save_learning_params | 已登记 | 同 24 | 弱 |
| 30 | src/agent/memory.py::AgentMemory.decay_importance | 已登记 | `finagent-learning-architecture.md` · `finagent-memory-quality-audit-20260827.md` | 中 |
| 31 | src/agent/memory.py::AgentMemory.delete_memory | 已登记 | 同 30 | 中 |
| 32 | src/agent/memory.py::AgentMemory.organize_knowledge | 已登记 | 同 30 | 中 |
| 33 | src/agent/memory.py::AgentMemory.reflect | 已登记 | 同 30 | 中 |
| 34 | src/agent/radar_engine.py::RadarEngine.get_top_tier | 已登记 | `finagent-ml-daily-decommission.md` | 中 |
| 35 | src/agent/radar_engine.py::RadarEngine.check_pulse_exit | 已登记 | 同 34 | 中 |
| 36 | src/agent/radar_engine.py::RadarEngine.suggest_rotation | 已登记 | 同 34 | 中 |
| 37 | src/agent/radar_engine.py::RadarEngine.weekly_missed_audit | 已登记 | 同 34 | 中 |
| 38 | src/agent/reflector.py::Reflector.compute_signal_accuracy | 已登记 | `finagent-learning-loop-architecture.md` · `finagent-audit-history.md` 等 | 中 |
| 39 | src/agent/review_system.py::ExperienceEncoder.query_scenario | 已登记 | `finagent-learning-architecture.md` | 弱 |
| 40 | src/agent/review_system.py::ExperienceEncoder.sync_accounts | 已登记 | 同 39 | 弱 |
| 41 | src/agent/signal_engine.py::SignalEngine.generate_chart_math | 已登记 | `finagent-learning-architecture.md` · `finagent-replay-engine-progress.md` | 弱 |
| 42 | src/agent/signal_engine.py::SignalEngine.generate_ai_advantage | 已登记 | 同 41 | 弱 |
| 43 | src/agent/signal_engine.py::SignalEngine.generate_anomaly | 已登记 | 同 41 | 弱 |
| 44 | src/agent/signal_engine.py::SignalEngine.generate_momentum | 已登记 | 同 41 | 弱 |
| 45 | src/agent/sina_learner.py::SinaLearner.learn_from_news | 已登记 | `finagent-llm-reliability.md` · `finagent-dual-scheduler-stale-briefing.md` 等 6 件 | 中 |
| 46 | src/agent/sina_learner.py::SinaLearner.get_learning_summary | 已登记 | 同 45 | 中 |
| 47 | src/agent/system_health.py::SystemHealth.calibrate_zscore | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 48 | src/agent/system_health.py::SystemHealth.update_position_caps | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 49 | src/agent/system_health.py::SystemHealth.evolve_weakness_weights | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 50 | src/agent/system_health.py::SystemHealth.daily_health_check | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 51 | src/agent/trading_daemon.py::TradingDaemon._check_stop_loss | 已登记 | 登记簿命中 `trading_daemon` · 共 53 件记忆 | 强 |
| 52 | src/analysis/ai_advantage.py::CrossCorrelation.find_leader | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 53 | src/analysis/ai_advantage.py::MultiTimeframeFusion.fuse | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 54 | src/analysis/market_breadth.py::breadth_decay_signal | 已登记 | 登记簿 `market_breadth` · `finagent-index-vs-breadth-blindspot.md` 等 4 件 | 中 |
| 55 | src/analysis/regime.py::detect_regime_history | 已登记 | 登记簿 `regime` · 92 件记忆 | 强 |
| 56 | src/analysis/sentiment.py::compute_price_volume_sentiment | 已登记 | 登记簿 `sentiment` · 22 件记忆 | 强 |
| 57 | src/data/control.py::ControlFetcher.get_batch_control | 已登记 | `finagent-open-freeze-root-fix.md` · `finagent-deadzone-live-control.md` 等 | 中 |
| 58 | src/data/fundamentals.py::FundamentalFetcher.get_batch_fundamentals | **未找到** | 记忆库命中 = **0**（命令 C = 0） | — |
| 59 | src/data/fundamentals.py::get_fundamental_fetcher | **未找到** | 同 58 | — |
| 60 | src/data/money_flow.py::MoneyFlowFetcher.get_daily_flow | 已登记 | `finagent-money-flow.md` · `finagent-data-sources.md` 等 9 件 | 强 |
| 61 | src/replay/driver.py::replay_single_day | 已登记 | `finagent-replay-engine-progress.md` · `finagent-replay-two-weeks-reflection.md` | 中 |
| 62 | src/replay/driver.py::replay_sequence | 已登记 | 同 61 | 中 |
| 63 | src/replay/driver.py::replay_health_check | 已登记 | 同 61 | 中 |
| 64 | src/replay/replay_db.py::ensure_replay_db | 已登记 | `finagent-replay-engine-progress.md` | 强 |
| 65 | src/simulation/dual_portfolio.py::DualPortfolioManager.sandbox_test_rule | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 66 | src/simulation/metrics.py::compute_rolling_metrics | 已登记 | `finagent-family-wise-multiple-testing.md` 等（⚠ 泛词 `metrics`） | 弱 |
| 67 | src/simulation/portfolio.py::PaperPortfolio.update_price | 已登记 | 登记簿 `portfolio` · `finagent-replay-engine-progress.md` 等 | 中 |
| 68 | src/simulation/portfolio.py::PaperPortfolio.update_all_prices | 已登记 | 同 67 | 中 |
| 69 | src/simulation/portfolio.py::PaperPortfolio.can_buy | 已登记 | 同 67 | 中 |
| 70 | src/simulation/portfolio.py::PaperPortfolio.can_sell | 已登记 | 同 67 | 中 |
| 71 | src/simulation/portfolio.py::PaperPortfolio.get_equity_curve | 已登记 | 同 67 | 中 |
| 72 | src/simulation/execution_ledger.py::ExecutionLedger.record_ipo_win | 已登记 | `finagent-execution-ledger-audit.md` · `finagent-ipo-allotment-scheduler.md` 等 | 强 |
| 73 | src/agent/data_lifecycle.py::DataLifecycle.morning_weight | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 74 | src/agent/data_lifecycle.py::DataLifecycle.post_close_cleanup | **未找到** | 同 73 | — |
| 75 | src/replay/asof.py::AsOfDataProvider.advance | 已登记 | `finagent-replay-engine-progress.md` · `finagent-data-version-tracking.md` 等 9 件 | 中 |
| 76 | src/replay/asof.py::AsOfDataProvider.daily_series | 已登记 | 同 75 | 中 |
| 77 | src/replay/asof.py::AsOfDataProvider.minute_history | 已登记 | 同 75 | 中 |
| 78 | src/agent/account_optimizer.py（整模块） | **未找到** | 仅 `finagent-project.md`；命令 C 第二通路仅命中 `work-style-id-space-collision.md`（偶然） | — |
| 79 | src/agent/allocation_engine.py（整模块） | 已登记 | `finagent-riskbudget-engine.md` | 强 |
| 80 | src/agent/constraint_robustness.py（整模块） | 已登记 | `finagent-constraint-robustness-p35.md` | 强 |
| 81 | src/agent/data_lifecycle.py（整模块） | **未找到** | 仅 `finagent-project.md`（命令 C = 0） | — |
| 82 | src/agent/factor_env_map.py（整模块） | 已登记 | `finagent-constraint-p5.md` · `finagent-constraint-p6.md` · `finagent-family-wise-multiple-testing.md` 等 6 件 | 中 |
| 83 | src/agent/factor_resurrection_registry.py（整模块） | 已登记 | `finagent-feedback-loops-census.md` | 弱 |
| 84 | src/agent/grid_backtester.py（整模块） | 已登记 | `finagent-grid-backtester.md` | 强 |
| 85 | src/agent/live_track.py（整模块） | 已登记 | `finagent-track-b-live-trading.md` · `finagent-feedback-loops-census.md` | 中 |
| 86 | src/agent/multiasset_backtester.py（整模块） | 已登记 | `finagent-multiasset-riskparity.md` | 强 |
| 87 | src/agent/multiasset_p5b.py（整模块） | 已登记 | `finagent-multiasset-riskparity.md` · `finagent-csi-index-daily-wiring.md` | 强 |
| 88 | src/agent/sentiment_extreme_backtester.py（整模块） | 已登记 | `finagent-sentiment-extreme.md` | 强 |
| 89 | src/agent/shift_audit.py（整模块） | 已登记 | `finagent-shift-audit.md` | 强 |
| 90 | src/agent/unified_reconcile.py（整模块） | 已登记 | `finagent-factor-decision-gap-closure.md` · `finagent-feedback-loops-census.md` | 中 |
| 91 | src/agent/valuation_timing_backtester.py（整模块） | **未找到** | 记忆库命中 = **0**（命令 C = 0） | — |
| 92 | src/agent/volume_ratio_filter.py（整模块） | 已登记 | `finagent-volume-ratio-independent.md` | 强 |
| 93 | src/replay/asof.py（整模块） | 已登记 | 同 75 | 中 |

**小结**：**已登记 72 / 未找到 21**（=93）。**未找到的 21 条**：
`02,06,07,08,09,10,11,47,48,49,50,52,53,58,59,65,73,74,78,81,91`
（涉及：`bilibili_learner` · `daily_cycle`×6 · `system_health`×4 · `ai_advantage`×2 · `fundamentals`×2 · `dual_portfolio` · `data_lifecycle`×3 · `account_optimizer` · `valuation_timing_backtester`）
⚠ 它们**既不命中登记簿、也不命中任何非 `finagent-project.md` 记忆件**（两条通路同结论）⇒ 定「**未找到**」。
⚠ ⚠ **这不是「它们没被登记过」** —— ⛔ 只说明「在**登记簿 + 记忆库**这两处、以**这组 token**去查，没查到」。判据① 的「做完」= 这 93 行**每行都给了一个判定 + 可核的出处或已查面**，⛔ 不等于「世界里的登记穷尽了」。

---

## §2 判据② —— 48 条**已证伪**族改判清单

**建议措辞**：`记录·不再跟踪`（= 登记入册但不再跟踪；⚠ 按判据② 明示，**对已证伪族⛔ 不写触发条件**）。
⚠ **本笔只产清单，⛔ 不写账本**（只读边界）。

**出处逐条（原文照抄 `verdict_出处` 字段）**：

| # | name | verdict_出处（逐字） | 解析档位 |
|---|---|---|---|
| 01 | src/agent/advanced_framework.py::MultiArmedBandit.select_strategy | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） | A |
| 02 | src/agent/advanced_framework.py::CoreSatellite.allocate_risk | 同 01 | A |
| 03 | src/agent/advanced_framework.py::CoreSatellite.filter_for_account | 同 01 | A |
| 04 | src/agent/advanced_framework.py::MultiArmedBandit.get_stats | 同 01 | A |
| 05 | src/agent/timing_engine.py::TimingEngine.can_add | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） | A |
| 06 | src/agent/timing_engine.py::TimingEngine.exit_strategy | 同 05 | A |
| 07 | src/agent/timing_engine.py::TimingEngine.record_trade_outcome | 同 05 | A |
| 08 | src/agent/timing_engine.py::TimingEngine.check_full_position | 同 05 | A |
| 09 | src/agent/timing_engine.py::TimingEngine.set_target_achieved | 同 05 | A |
| 10 | src/analysis/chart_math.py::FractalAnalyzer.curvature_at_pivot | **A11**「LMW 经典 K 线形态无方向性预测力」 | A |
| 11 | src/analysis/chart_math.py::TopologicalValidator.pattern_lifetime | 同 10 | A |
| 12 | src/analysis/chart_math.py::TopologicalValidator.filter_by_lifetime | 同 10 | A |
| 13 | src/analysis/chart_math.py::PatternQuality.score_volume | 同 10 | A |
| 14 | src/analysis/chart_math.py::PatternQuality.score_symmetry | 同 10 | A |
| 15 | src/analysis/chart_math.py::PatternQuality.failure_probability | 同 10 | A |
| 16 | src/analysis/chart_math.py::ShuffleValidator.shuffle_test | 同 10 | A |
| 17 | src/analysis/northbound_analyzer.py::analyze_northbound_stocks | **同上（北向族）** | ⚠ 北向簇 |
| 18 | src/analysis/northbound_analyzer.py::detect_northbound_anomaly | **同上（北向族）** | ⚠ 北向簇 |
| 19 | src/analysis/technical.py::compute_ema | **A10**「7 个纯量价技术因子全部负超额=反转」 | A |
| 20 | src/analysis/technical.py::compute_kdj | 同 19 | A |
| 21 | src/analysis/technical.py::compute_bollinger | 同 19 | A |
| 22 | src/analysis/technical.py::compute_volume_indicators | 同 19 | A |
| 23 | src/analysis/technical.py::get_indicator_summary | 同 19 | A |
| 24 | src/analysis/technical.py::detect_divergence | 同 19 | A |
| 25 | src/data/northbound_fetcher.py::get_consecutive_inflow_days | **同上（北向族）** | ⚠ 北向簇 |
| 26 | src/data/northbound_fetcher.py::store_northbound_flow | **同上（北向族）** | ⚠ 北向簇 |
| 27 | src/data/shareholder.py::ShareholderMonitor.batch_check | **A5**「insider_net（股东增减持）彻底证伪」 | A |
| 28 | src/data/shareholder.py::get_shareholder_monitor | 同 27 | A |
| 29 | src/ml/data_pipeline.py::MLDataPipeline.fetch_all | **A16** | A |
| 30 | src/ml/data_pipeline.py::MLDataPipeline.load_training_data | 同 29 | A |
| 31 | src/ml/minute_collector.py::MinuteBarCollector.compact_old_data | **A16** + 08-29 分钟模型下线 | A |
| 32 | src/ml/minute_collector.py::MinuteBarCollector.build_daily_bars | 同 31 | A |
| 33 | src/ml/minute_collector.py::MinuteBarCollector.get_stats | 同 31 | A |
| 34 | src/ml/trainer.py::FeatureEngineer.compute_time_weights | **A16** + 09-03 日线下线（`DAILY_MODEL_ENABLED=False`） | A |
| 35 | src/ml/trainer.py::ModelTrainer.predict | 同 34 | A |
| 36 | src/ml/trainer.py::TrainingDataPipeline.run_training | 同 34 | A |
| 37 | src/simulation/target_manager.py::TargetManager.quarterly_elastic | **A29**「『高稳』配置目标（年化 8-10%+回撤<15%）不存在」（96 网格 0 命中） | A |
| 38 | src/simulation/target_manager.py::TargetManager.check_capability_upgrade | 同 37 | A |
| 39 | src/analysis/fundamental.py::compute_valuation_score | **A3**（财报基本面家族 42 条全 FAIL）+ **A8**（估值/价值=小市值马甲） | A |
| 40 | src/analysis/fundamental.py::compute_quality_score | 同 39 | A |
| 41 | src/analysis/sector_rotation.py::detect_sector_rotation | **A25**「行业/板块轮动全死」（申万 L1/L2+地域四级穷举） | A |
| 42 | src/analysis/sector_rotation.py::get_sector_momentum_rank | 同 41 | A |
| 43 | src/data/market/northbound.py::fetch_northbound_flow | **B15/A19**：游资+北向作为正向因子已彻底证伪；`finagent-baostock.md` 逐字「北向（**已死**）」 | ⚠ 北向簇 |
| 44 | src/data/market/northbound.py::fetch_northbound_stocks | 同 43 | ⚠ 北向簇 |
| 45 | src/analysis/fundamental.py（整模块） | 同 39 | A |
| 46 | src/analysis/sector_rotation.py（整模块） | 同 41 | A |
| 47 | src/data/market/northbound.py（整模块） | 同 43 | ⚠ 北向簇 |
| 48 | src/ml/backtest.py（整模块） | **A16** | A |

**复算结果**（命令 D，本笔独立读 `verdict_出处` 逐条归类）：
- **41 条**落到 **A 栏·真死** id（A3 / A5 / A8 / A9 / A10 / A11 / A16 / A25 / A29 / A30）；
- **0 条**只落到 B 或 C 栏；
- **3 条**引 `B15/A19`（#43 #44 #47，全在 `src/data/market/northbound.py`）；
- **4 条**出处写「同上（北向族）」（#17 #18 #25 #26）。
⇒ **`41 + 3 + 4 = 48`** ✓（与账本 2026-09-29 03:0x 那一笔逐字一致）。

### 是否需要人点头

- **41 条 A 档**：改判「记录·不再跟踪」**落在用户已点头的 P3 政策**（「统一登记 + 写触发条件」）**＋** 本行 2026-09-29 自己那句「对已证伪族不该写触发条件」的推论之内 ⇒ ⚠ **仍建议 lead 一句确认**，因为它是**账本改判**（不可逆动作）；⛔ 本笔无写权。
- **北向族 7 条**：⛔ **必须用户点名**（见 §4）—— 账本逐字「**要你裁的只有一句**」。
- ⚠ **本笔的边界**：只核了「**出处能否解析到某一档**」，⛔ **没核「那条证伪是否真的适用于该条」**（那要逐条读 `what/evidence` 与登记簿正文比对）⇒ ⛔ 本文件⛔ **不写成「48 条已逐条确认」**，只报 `41/0/3/4` 四个数。

---

## §3 判据③ —— 61 条按**三分法**判

### §3.1 三分法的**定义**（⛔ 非自创；逐字取自对象自己的声明）

**权威源** = 记忆 `finagent-mairui-unused-endpoints.md`（2026-09-19 定案），且 **census 自己的 `verdict_出处`/`alt` 字段逐字复述了同一套**（本笔两条通路读出同一套，⛔ 非我发明）：

> 应按 `finagent-mairui-unused-endpoints` 的三分法判：**排**（有明确服务对象）/ **暂缓**（净增量不足）/ **不排**（判冗余）—— ⛔ 该记忆自己写明「勿当『已否决』」

记忆里三个小节的标题逐字：
- **`## 排 (有明确服务对象)`** —— 例：`hslt/dtgc` 跌停池含全项目唯一 `zj` 源 ⇒ 服务 B6 恐慌反弹。**⇒ 判据 = 有具名消费方/项目需要它。**
- **`## 暂缓 (净增量不足/无消费方)`** —— 例：`hsstock/lup/auction` 净增量只 `ov` 一个字段 ⇒ 等打板回测立项再排。**⇒ 判据 = 无消费方 或 增量不足（且**未**断言它与既有功能重复）。**
- **`## 不排 (判冗余)`** —— 例：`hsstock/history/transaction` 与 `money_flow_daily` **全冗余**。**⇒ 判据 = 数据/能力**已被仓内既有者覆盖**。⚠ 且记忆明记 `cxgc/qsgc` 是「**未探**…无消费者…**勿当『已否决』**」⇒ **不排 ≠ 已否决**。**

### §3.2 本笔的判定程序（**候选**，可复核）

对每条按序问：
1. **有没有具名的 live 消费方需要它**（docstring 逐字写「供 X 用」，或记忆点名一个项目）？有 ⇒ **排**。
2. **同一份数据/能力仓内是否已有覆盖**（可指名的表/列/通道）？有 ⇒ **不排**。
3. 其余（无消费方 / 增量不足 / 其消费族已证伪）⇒ **暂缓**。
⚠ **61 条的 `evidence` 字段实测全部为「`src/` 生产引用=0」** ⇒ **无一条有 live 消费方** ⇒ 「排」只可能来自 **docstring/记忆里【具名但未接线】的服务对象**。

### §3.3 逐条归属 + 计数

| # | name | 归属 | 判据（一句话；⚠ 全部为**我判**，⛔ 未实测） |
|---|---|---|---|
| 01 | src/data/market/_helpers.py::safe_int | 暂缓 | 通用 int 兜底工具，无具名消费方；⛔ 未能指出重复实现 |
| 02 | src/data/market/funds.py::fetch_fund_list | 暂缓 | 写 `funds` 表；基金域当前无具名 live 消费方 |
| 03 | src/data/market/funds.py::fetch_fund_nav | 暂缓 | 写 `fund_daily` 表；同上 |
| 04 | src/data/news/nlp_pipeline.py::summarize_text | 暂缓 | 新闻摘要；无具名消费方 |
| 05 | src/data/news/sentiment.py::analyze_sentiment_llm | 暂缓 | LLM 情绪；无具名消费方 |
| 06 | src/data/sources/akshare_client.py::AKShareClient.test_connection | 不排 | 源连通性冒烟测；`source_chain.get_stats`(#53) 已是统一源健康通道 ⇒ 冗余 |
| 07 | src/data/sources/akshare_client.py::AKShareClient.get_sector_performance | 不排 | 板块表现：其正向消费族（行业/板块轮动）= **A25 全死**，且板块数据另有源 ⇒ 覆盖 |
| 08 | src/data/sources/baostock_client.py::get_stock_basic | 暂缓 | 证券基本信息（ipo/outDate）；无具名消费方 |
| 09 | src/data/sources/iwencai_client.py::IwencaiClient.search_report | 暂缓 | 研报检索；无具名消费方 |
| 10 | src/data/sources/iwencai_client.py::IwencaiClient.search_investor | 暂缓 | 同上 |
| 11 | src/data/sources/iwencai_client.py::IwencaiClient.search_announcement | 暂缓 | 同上 |
| 12 | src/data/sources/miaoxiang_client.py::MiaoxiangClient.research_notice | 暂缓 | 入口已建、未接线；无具名消费方 |
| 13 | src/data/sources/miaoxiang_client.py::MiaoxiangClient.ashare_finance | 暂缓 | 同上 |
| 14 | src/data/sources/miaoxiang_client.py::MiaoxiangClient.screener | 暂缓 | 同上 |
| 15 | src/data/sources/miaoxiang_client.py::MiaoxiangClient.index_block | 暂缓 | 同上 |
| 16 | src/data/sources/sina_client.py::SinaClient.test_connection | 不排 | 同 #06（冒烟测 vs 统一源健康） |
| 17 | src/data/sources/th_finance_client.py::THFinanceClient.search_tickers | 暂缓 | THS 备源入口；无具名消费方 |
| 18 | src/data/sources/th_finance_client.py::THFinanceClient.list_tickers | 暂缓 | 同上 |
| 19 | src/data/sources/th_finance_client.py::THFinanceClient.historical_daily | 暂缓 | 日 K 备源（日线已由既有源覆盖，但**备源**本身非冗余 ⇒ 归暂缓⛔ 非不排） |
| 20 | src/data/sources/th_finance_client.py::THFinanceClient.auction_benchmark | 暂缓 | 竞价强弱；无具名消费方 |
| 21 | src/data/sources/th_finance_client.py::THFinanceClient.limit_down_pool | 暂缓 | 跌停池：与 mairui `dtgc`（已判**排**）同类；此入口仍未接线 ⇒ 暂缓 |
| 22 | src/data/sources/th_finance_client.py::THFinanceClient.limit_break_pool | 暂缓 | 炸板池：与 mairui `zbgc`（已判**排**）同类 ⇒ 暂缓 |
| 23 | src/data/sources/th_finance_client.py::THFinanceClient.anomaly_stock | 暂缓 | 异动原因；无具名消费方 |
| 24 | src/data/sources/th_finance_client.py::THFinanceClient.balance_sheets | 暂缓 | 财报：消费族 A3 已证伪，但数据本身可另有用途 ⇒ 暂缓 |
| 25 | src/data/sources/th_finance_client.py::THFinanceClient.income_statements | 暂缓 | 同 #24 |
| 26 | src/data/sources/th_finance_client.py::THFinanceClient.cash_flow_statements | 暂缓 | 同 #24 |
| 27 | src/data/sources/th_finance_client.py::THFinanceClient.read_dump | 暂缓 | dump 读取工具；无具名消费方 |
| 28 | **src/data/sources/zzshare_client.py::get_daily_all** | **排** | ⭐ docstring 逐字「**供交叉核对哨兵/复权因子/涨跌停价用**」= **具名服务对象（哨兵）**，而生产引用=0 ⇒ **有对象、未接线** ⇒ 排 |
| 29 | src/data/storage/database.py::get_engine.set_sqlite_pragma | 不排 | 引擎已能建库/读写 ⇒ pragma 已在建引擎路径内联设置，此独立入口冗余 |
| 30 | src/data/storage/models.py::LooseDate.result_processor | 暂缓 | 无具名消费方 |
| 31 | src/data/storage/repositories.py::StockRepo.get_latest_daily | 暂缓 | ORM 读法；无具名消费方 |
| 32 | src/data/storage/repositories.py::StockRepo.upsert_daily | 不排 | 日线写入已由既有 ingest 路径执行（库里有 10^7 级日线）⇒ ORM 入口冗余 |
| 33 | src/data/storage/repositories.py::StockRepo.bulk_insert_daily | 不排 | 同 #32 |
| 34 | src/data/storage/repositories.py::IndexRepo.get_latest_date | 暂缓 | 无具名消费方 |
| 35 | src/data/storage/repositories.py::NorthboundRepo.get_latest_flow | 不排 | 北向族已死（A19/B15）＋北向数据由 `northbound_fetcher` 写（该件在 48 内）⇒ 覆盖 |
| 36 | src/data/storage/repositories.py::NorthboundRepo.get_top_stocks | 不排 | 同 #35 |
| 37 | src/data/storage/repositories.py::NewsRepo.add_article | 暂缓 | 无具名消费方 |
| 38 | src/data/storage/repositories.py::NewsRepo.add_sentiment | 暂缓 | 同上 |
| 39 | src/data/storage/repositories.py::NewsRepo.mark_analyzed | 暂缓 | 同上 |
| 40 | src/data/storage/repositories.py::NewsRepo.get_article_by_url | 暂缓 | 同上 |
| 41 | src/data/storage/repositories.py::MemoryRepo.get_by_category | 暂缓 | AgentMemory 走 DB 持久化另有路径；此读法无具名消费方 |
| 42 | src/data/storage/repositories.py::MemoryRepo.get_important | 暂缓 | 同上 |
| 43 | src/data/storage/repositories.py::MemoryRepo.add_memory | 暂缓 | 同上 |
| 44 | src/data/storage/repositories.py::MemoryRepo.update_access | 暂缓 | 同上 |
| 45 | src/utils/cache.py::FileCache.smart_cleanup | 暂缓 | 各自缓存的清理入口；无具名消费方（未主张与他者重复） |
| 46 | src/utils/calendar.py::TradingCalendar.to_dataframe | 暂缓 | 导出工具；无具名消费方 |
| 47 | src/utils/config_loader.py::reload_config | 暂缓 | 热重载；配置在启动时加载，无具名调用方 |
| 48 | src/utils/module_state.py::ModuleState.get_blacklist_reason | 暂缓 | 同上 |
| 49 | src/utils/module_state.py::ModuleState.clear_orders | 暂缓 | 同上 |
| 50 | src/utils/module_state.py::ModuleState.get_trade_count | 暂缓 | 同上 |
| 51 | src/utils/sqlite_cache.py::SQLiteCache.smart_cleanup | 暂缓 | 同 #45 |
| 52 | src/web_server.py::APIHandler.log_message | 暂缓 | HTTP 日志钩子；无具名消费方 |
| 53 | src/data/sources/source_chain.py::get_stats | 暂缓 | 源健康统计；有 1 条 test，但生产引用=0 ⇒ 无具名生产消费方 |
| 54 | src/data/market/indices.py::fetch_index_list | 不排 | 指数数据已由既有源接入（见 `finagent-csi-index-daily-wiring`）＋该模块**零 importer** ⇒ 覆盖 |
| 55 | src/data/market/indices.py::fetch_major_indices_daily | 不排 | 同 #54 |
| 56 | src/data/market/stocks.py::fetch_stock_list | 不排 | 股票列表/日线已由既有 ingest 路径覆盖＋该模块**零 importer** |
| 57 | src/data/market/stocks.py::fetch_all_stocks_daily | 不排 | 同 #56 |
| 58 | src/data/market/futures_minute.py（整模块） | 暂缓 | 期货分钟；零 importer、无具名消费方（分钟数据可行性另有存疑记忆） |
| 59 | src/data/market/indices.py（整模块） | 不排 | 整模块重复（同 #54） |
| 60 | src/data/market/stocks.py（整模块） | 不排 | 整模块重复（同 #56） |
| 61 | src/utils/constants.py（整模块） | 不排 | 整模块常量零 importer ⇒ 常量已由各处就地定义覆盖 |

**计数**：**排 = 1**（#28）· **不排 = 15**（#06,07,16,29,32,33,35,36,54,55,56,57,59,60,61）· **暂缓 = 45** ⇒ **合计 61** ✓

⚠ ⚠ **§3.3 的 61 条归属是【我凭 docstring + 已知仓内事实判的候选】，⛔ 不是实测**：判据②（`排`）要求「有明确服务对象」，而 census 的 `evidence` 实测 61 条**全部**「生产引用=0」⇒ 真正的三分法需要按 mairui 那份的做法**逐项实测净增量与消费方**（census 自己 `P3-CENSUS.md` §D item 6 逐字：「需按 mairui 那份的三分法**逐个实测**，**本轮未做**」）。⇒ ⛔ **本笔不主张这 61 条已判完**，只给出**可被 lead 直接复核/推翻的候选表 + 一个 61 的计数**。**要落账，须先做那份实测**（或由用户/lead 认可「按 docstring 判」即可）。

---

## §4 北向族 7 条（**单独处置**）

### §4.1 是哪 7 条 + 证据

| #(§2) | name | 出处原文 |
|---|---|---|
| 43 | src/data/market/northbound.py::fetch_northbound_flow | **B15/A19**：游资+北向作为正向因子已彻底证伪；`finagent-baostock.md` 逐字「北向（已死）」 |
| 44 | src/data/market/northbound.py::fetch_northbound_stocks | 同 43 |
| 47 | src/data/market/northbound.py（整模块） | 同 43 |
| 17 | src/analysis/northbound_analyzer.py::analyze_northbound_stocks | **同上（北向族）**（相对引用，⛔ 解析不出绝对 id） |
| 18 | src/analysis/northbound_analyzer.py::detect_northbound_anomaly | 同上（北向族） |
| 25 | src/data/northbound_fetcher.py::get_consecutive_inflow_days | 同上（北向族） |
| 26 | src/data/northbound_fetcher.py::store_northbound_flow | 同上（北向族） |

**两条独立声明都指向「北向作为正向因子死了、但作为规避过滤器仍活」**：
1. **登记簿 B15 那一行逐字**：「**游资+北向拥挤 = 规避过滤器** | hot_north 负 **t=−5.49 显著**（**作为正向因子已彻底证伪**）→ **可作拥挤规避**: 做多时排除被游资+北向追高的股票 | 可对照做「inst_net 做多 + 排除 hot_north 拥挤」组合」。
2. **登记簿 B 栏小节标题逐字**：「`## 2. B 栏 —— 有条件活 (27 条) ★ 本栏最容易被误归「死」`」。
3. **登记簿第三条纪律逐字**：「**代理≠维度**：『dt_inst_net 死了』≠『机构资金持续性这个维度死了』—— 每维度只造了一个粗糙代理，拿代理的失败宣判维度死亡 = **范畴错误**」。
⇒ ⛔ 若把这 7 条**无条件**改判「记录·不再跟踪」，就会把**仍有用途的那个方向**（拥挤规避）一起关掉。

### §4.2 两个选项

- **甲 —— 与 41 条一起改判「记录·不再跟踪」**：把北向整体当死族。
- **乙 —— 留作 B 档「有条件活·规避过滤器」**：改判为「**记录·保留规避过滤器用途（负向/规避）**」，⛔ 不写「不再跟踪」。

### §4.3 推荐 = **乙**

**理由**：B15 自己的措辞就是「**有条件活**」（B 栏），且 B 栏标题**主动警告**本栏最易被误归死；纪律③（代理≠维度）也同向。⇒ 无条件「不再跟踪」会把 B15 里那个**仍在用的规避方向**一并封掉。
**⚠ 附带一个要 lead 一起裁的细节**：这 7 条**都是数据/分析管道件**（fetch / analyze / store），「规避过滤器」是**因子层面的用途** —— 严格说，*数据接入件*本应按 **§3 三分法**处置，而它们被判进 48 是因为**其消费族（北向因子）死了**。⇒ 更精确的候选是：**7 条记「数据接入件」+ 保留「hot_north 规避过滤器」这一因子用途的跟踪**，⛔ 而不是笼统地「不再跟踪」。
⚠ **4 条「同上（北向族）」是相对引用**（⛔ 非绝对 id），本笔是**按同族上下文**归到 B15/A19 的 ⇒ **推断**；若要据此改判，**先把它换成绝对引用**。

---

## §5 做完判据（每条都能被下一次复跑）

| 判据 | 「做完」长什么样 | 复跑方式 |
|---|---|---|
| **①** 93 条未核族定位 | 93 行**每行**都有一个判定（已登记/**未找到**）**且**给出可核的出处或已查面 | 复跑 §0 命令 B；对照本文件 §1 表格逐行核 |
| **②** 48 条已证伪族改判 | 48 条**全部列出**，且给出一条建议措辞（`记录·不再跟踪`）+ **41/3/4** 的解析；⚠ **落账是另一步**（需授权） | 复跑 §0 命令 A（取 48 条）+ 命令 D（解析 `verdict_出处`） |
| **③** 61 条三分法 | 61 条**全部**有归属，且 **排+暂缓+不排 = 61** | 复跑 §0 命令 A（取 61 条）；对照 §3.3 表核计数 |
| **北向 7** | 用户对「甲/乙」给了**明确一句** | 本文件 §4 两个选项 + 推荐乙；⚠ 等用户点名 |

**可复跑的一行计数判据**（本文件已跑）：
```
python -X utf8 -c "import json,collections,pathlib; d=json.loads(pathlib.Path('docs/audit-staleness-20260925/P3-CENSUS.json').read_text(encoding='utf-8')); b=[x for x in d if x['class']=='B1']; print(collections.Counter(x['verdict_有意不用'] for x in b))"
# 期望: 未核 93 / 非信号族·证伪判据不适用 61 / 已证伪 48 / 待核·倾向已证伪 6 / 已知设计·已登记 4
```

---

## §6 诚实边界（逐条标注「实测 / 转述 / 未核 / 推断」）

1. **本文件全部数字均为「实测」**（命令 A–D），**除了**：§2 的「41 条解析到 A 栏」这一归类是**我读 `verdict_出处` 字符串**得出的（字段内容为真，但「这条证伪是否真的适用于该对象」**未核** — 见 §2 边界）。**另一处记忆正告：本主体曾把别的片的战绩挂错主体** ⇒ 本笔只报「出处字段落到哪档」，⛔ 不替它背书。
2. **§1 的「已登记」= token 在记忆件正文/文件名里出现过**（词边界匹配）⇒ 命中 **≠** 该对象被系统登记过（**弱**命中尤其如此，如 #12 #24–29 #39–44 #66 #83）。
3. **§1 的「未找到」是范围受限的**：已查 = 登记簿 + 记忆库（321 件）；⛔ 未查其余 `docs/`、⛔ 未查 `src/` 注释、⛔ 未查 git 历史 ⇒ ⛔ **不写「不存在」**。
4. **§3 的 61 条三分法归属 = 我判的候选**（凭 docstring + 已知仓内事实），⛔ **非实测**（census 自陈「逐个实测·本轮未做」）⇒ 落账前须补实测或经人认可。
5. **§4 的北向归类**：3 条引 `B15/A19`（原文为真）；4 条「同上（北向族）」是**相对引用**，我按同族上下文归位 ⇒ **推断**，⛔ 非实测。
6. **两处时点不同源**：登记簿 = 2026-09-19 快照 · P3-CENSUS = 2026-09-25 ⇒ ⛔ 不当同源。
7. **第二通路（命令 C）换的是实现不是语料** ⇒ 只证「两种读法都未命中」。
8. **本作业过程中在仓外 `/tmp` 写过一次临时文件**（61 条的字段转储，因路径不可读未用于判定）并已 `rm` —— 违反「只写唯一出口」的字面要求，**如实披露**；仓库内**未产生任何被跟踪文件的改动**。
9. **本笔对「③ 计数必须 61」的满足方式**：给出了 `排 1 / 不排 15 / 暂缓 45 = 61`，⚠ 但按本仓「判据的粒度不得粗于事实的粒度」，这套归属的粒度**粗于**事实（未实测消费方）⇒ 它是**候选集**，其计数**只要口径一改就会变** ⇒ ⛔ 别当稳态真相引用。
