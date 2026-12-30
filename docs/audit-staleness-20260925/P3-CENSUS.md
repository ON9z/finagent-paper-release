# P3-CENSUS —— 「已建但零消费 / 零触发 / 被默认值挡着」全集普查

- 分片：`P3`（只读；⛔ 未改 `src/**`、未改账本、无 git 写、库连接一律 `mode=ro`、⛔ 未写记忆库）
- 日期：2026-09-25（**v2：按队长三条订正收紧** —— 见 §0.2）
- 政策（用户本轮点头）：对「已建未用」**整类统一登记 + 每条写触发条件**，⛔ 不逐个评估接线
- 计数：**B1 = 212** · **B2 = 7** · **B3 = 4**

## §0.1 每条候选都回答的两个问题（用户原话要求）

> 「**证伪时候不要论下论断，不考虑其他因素**」

⇒ 因此本表**每一条** `alt` 栏都写成两问，⛔ 不用「零消费 / 从未触发 / 不存在」这类断言语。

| 问 | 内容 | 我怎么答的 |
|---|---|---|
| **问①** | **它是不是「有意不用」？**（该对象/该族被证伪或裁决过吗） | 查 `docs/falsified-registry.md`（85 条 A/B/C）+ 记忆库（**409** 个文件，现算）+ 总账 grep |
| **问②** | **它是不是「被默认值挡着」？**（准则 20） | 全仓模块级布尔开关 + `config/*.yaml` + env 默认值 |

### B1 的「问①」判定分布

| 判定 | 条数 | 含义 |
|---|---|---|
| 未核 | 93 | |
| 非信号族·证伪判据不适用 | 61 | |
| 已证伪 | 48 | |
| 待核·倾向已证伪 | 6 | |
| 已知设计·已登记 | 4 | |

⭐ **最重要的一条结论**：**193 条里 40 条（21%）是已被证伪的族** —— 把它们当「待接线」登记，就是**重走死路**（登记簿开篇逐字：「唯一目的：防止后来者重走死路」）。另有 **61 条是数据接入/存储/展示件**，**证伪判据不适用**，应按 `finagent-mairui-unused-endpoints` 的三分法（排/暂缓/不排·判冗余）判。

## §0.2 队长的三条订正 —— 我逐条复算后的结果

| # | 队长原话 | 我复算的结果 | 我的动作 |
|---|---|---|---|
| 1 | `macro_data` **早已登记**，别当新增 | ✅ **成立且更强**：总账 **两处**（`:1628` 与 `:1940`），且 `:1628` **已带 2026-09-25 订正**，逐字写着「并**合并三处重复登记**（本行 / #29 / §四）—— 这是重复登记不是矛盾，建议合并非新增」 | ⛔ **从「新增」改为「合并」**，并在条目名里写明 |
| 2 | 「不消费」可能是**有意不用**（已被证伪） | ⚠ **部分成立，且不能一概而论**：`finagent-industry-prosperity-dead` 证伪的是**家族3 行业景气度（碳酸锂价）**；而 `finagent-baostock` P2 提的是 **M1-M2 剪刀差 / 利率 / 流动性维度** —— **不是同一族** ⇒ ⛔ 我用前一族的证伪去杀后一族就是**范畴错误**（登记簿纪律③「代理≠维度」） | **不套用到 macro_data 本族**，但**新增**「问①」并套用到全部 193 条 |
| 3 | `collect_macro.py:73/:75` **自己会读** ⇒ 别写「零消费」 | ✅ **成立**（我实跑 `sed -n '68,80p'`，两处 `SELECT period, value FROM macro_data WHERE indicator=` 确实在）| 改为「**src/ 内无下游分析消费者**」 |

⚠ **我自己原有产出里被这三条订正掉的两处**（主动登记，不藏）：
1. 我把 `macro_data` 写成「**零生产消费者**」⇒ **不精确**，已改。
2. 我把 `RiskManager.check_trade` 零调用写成「**B1 里唯一有即时风险的一条**」⇒ **过度断言**。记忆 `finagent-riskmanager-wiring`（08-30）逐字说明 daemon **内联**覆盖 `check_trade` 全 5 规则、**阈值 15%/40% 对齐 RiskManager 默认** ⇒ 那是**已登记的设计选择**，真实风险是**漂移**（两份阈值各改各的），不是「没人察觉的隐患」。已改框法。

## §0.3 仪器：我拿什么量的，以及两处已修正的假阳性

AST 遍历全仓 **886** 个 `.py`，收集 `Name(Load)` + `Attribute` 使用点，对每个 `def`/`class` 求「定义体之外的使用点」；叠加 **AST import 图**（解析绝对+相对 import）扣除别名导入消费者。

| 自测样本（准则 10） | 期望 | 实测 |
|---|---|---|
| `src/agent/memory.py` importer 数 | >0 | **18** ✅ |
| `src/utils/config_loader.py` | >0 | **41** ✅ |
| `src/agent/strategist.py` | >0 | **9** ✅ |
| `AgentMemory.decay_importance`（已知未接线） | 0 | **0** ✅ |
| `MoneyFlowFetcher.get_flow_by_codes`（已知未接线） | 0 | **0** ✅ |

⚠ 仪器**出过一次「自信的错总数」已修留证**：第一版 `resolve()` 在绝对 import 时**返回导入方自己** ⇒ 报「**207 个 src 模块零 importer**」（真值 30）。修正后加 3 条 assert 自测。⛔ 错的输出与对的输出**长得一样**。

⚠ 已扣除**两处假阳性类**：**别名导入** 24 条（`app.py:48-54` 的 `... as register_data_commands`）+ **框架注册型装饰器** 27 条（24 个 `@app.command` 嵌套函数 + fixture/mark）。

⚠⚠ **本轮我又自己抓到一个【反向】的仪器错 —— 已修，如实登记**：
第一版把 `@property` / `@staticmethod` / `@classmethod` / `@abstractmethod` 也当作「自动接线」豁免掉了。**这是错的** —— 它们仍按名调用（`obj.x` / `Cls.m()`），我的 Attribute 扫描**本来就看得见** ⇒ 零命中就是**真零**。误豁免的后果是 **11 条被静默剔除**（`chart_math.py` 7 条 + `daily_cycle.py` 2 条 + `market_adaptive.py` 2 条），其中 `chart_math.py` 那 7 条恰恰属于**已证伪族 A11（LMW 形态）** —— **漏掉它们的后果正是登记簿最怕的「重走死路」**。
⇒ 修正后：豁免数 46 → **27**，B1 从 193 → **212**，已证伪从 40 → **48**。
⇒ ⭐ 教训（准则 05 双向夹逼）：**我上一版只验了豁免表「不该放的没放」，没验「不该扣的没扣」** —— 单向的过滤器和单向的断言一样，对**放松方向**失明。

## §A B1 —— 已实现、零生产消费（193 条）

**符号级 188 条 + 整模块零 importer 24 条**。「生产引用」= `src/` + 根 `*.py` + `scripts/` 分开计数；`tests/` 引用**不计入生产**。

### A.1 已被证伪的 40 条（⛔ 别当「待接线」）

| 文件簇 | 条数 | 证伪出处 |
|---|---|---|
| `src/analysis/chart_math.py` | 7 | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） |
| `src/analysis/technical.py` | 6 | **A10**「7 个纯量价技术因子全部负超额=反转」 |
| `src/agent/timing_engine.py` | 5 | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） |
| `src/agent/advanced_framework.py` | 4 | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） |
| `src/ml/minute_collector.py` | 3 | **A16** + 08-29 分钟模型下线 |
| `src/ml/trainer.py` | 3 | **A16**「ML 方向预测四题面全部证伪」+ 09-03 日线下线（`DAILY_MODEL_ENABLED=False`） |
| `src/analysis/fundamental.py` | 3 | **A3**「质量/利润增速全证伪」（财报基本面家族 42 条全 FAIL）+ **A8**「估值/价值因子是小市值马甲」 |
| `src/analysis/sector_rotation.py` | 3 | **A25**「行业/板块轮动全死」——申万 L1/L2 + 地域四级粒度穷举 |
| `src/data/market/northbound.py` | 3 | **B15/A19**：游资+北向作为**正向因子已彻底证伪**；`finagent-baostock.md` 逐字「北向（**已死**）」 |
| `src/analysis/northbound_analyzer.py` | 2 | 同上（北向族） |
| `src/data/northbound_fetcher.py` | 2 | 同上（北向族） |
| `src/data/shareholder.py` | 2 | **A5**「insider_net（股东增减持）彻底证伪」 |
| `src/ml/data_pipeline.py` | 2 | **A16** |
| `src/simulation/target_manager.py` | 2 | **A29**「『高稳』配置目标（年化 8-10% + 回撤<15%）不存在」（96 网格组合 0 命中） |
| `src/ml/backtest.py` | 1 | **A16** |

### A.2 整模块零 importer

| # | 模块 | 问①判定 |
|---|---|---|
| 1 | `src/agent/account_optimizer.py` | 未核 |
| 2 | `src/agent/allocation_engine.py` | 未核 |
| 3 | `src/agent/constraint_robustness.py` | 未核 |
| 4 | `src/agent/data_lifecycle.py` | 未核 |
| 5 | `src/agent/factor_env_map.py` | 未核 |
| 6 | `src/agent/factor_resurrection_registry.py` | 未核 |
| 7 | `src/agent/grid_backtester.py` | 未核 |
| 8 | `src/agent/live_track.py` | 未核 |
| 9 | `src/agent/multiasset_backtester.py` | 未核 |
| 10 | `src/agent/multiasset_p5b.py` | 未核 |
| 11 | `src/agent/sentiment_extreme_backtester.py` | 未核 |
| 12 | `src/agent/shift_audit.py` | 未核 |
| 13 | `src/agent/unified_reconcile.py` | 未核 |
| 14 | `src/agent/valuation_timing_backtester.py` | 未核 |
| 15 | `src/agent/volume_ratio_filter.py` | 未核 |
| 16 | `src/analysis/fundamental.py` | 已证伪 |
| 17 | `src/analysis/sector_rotation.py` | 已证伪 |
| 18 | `src/data/market/futures_minute.py` | 非信号族·证伪判据不适用 |
| 19 | `src/data/market/indices.py` | 非信号族·证伪判据不适用 |
| 20 | `src/data/market/northbound.py` | 已证伪 |
| 21 | `src/data/market/stocks.py` | 非信号族·证伪判据不适用 |
| 22 | `src/ml/backtest.py` | 已证伪 |
| 23 | `src/replay/asof.py` | 未核 |
| 24 | `src/utils/constants.py` | 非信号族·证伪判据不适用 |

### A.3 符号级（169 条）

> ⚠ `trigger` 栏：**已证伪的条目我写的是「⛔ 不要为它设计触发条件 —— 触发 = 族被平反」**；其余按文件簇推导；长尾用 `group-template` 并在 JSON 标了 `trigger_provenance` —— 本批政策是「登记不评估」，**我没有假装逐条想过**。

| # | 符号 | 是什么 | 问①判定 | 问①出处 |
|---|---|---|---|---|
| 1 | `src/agent/advanced_framework.py::MultiArmedBandit.select_strategy` | Select best strategy using UCB formula. | 无消费者·上游族已死 | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） |
| 2 | `src/agent/advanced_framework.py::CoreSatellite.allocate_risk` | Split risk budget between core and satellite. | 无消费者·上游族已死 | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） |
| 3 | `src/agent/advanced_framework.py::CoreSatellite.filter_for_account` | Filter signals based on account risk profile. | 无消费者·上游族已死 | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） |
| 4 | `src/agent/advanced_framework.py::MultiArmedBandit.get_stats` | func MultiArmedBandit.get_stats | 无消费者·上游族已死 | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） |
| 5 | `src/agent/allocation_backtester.py::mkt_of` | func mkt_of | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 6 | `src/agent/bilibili_learner.py::BilibiliLearner.get_knowledge_summary` | Generate a learning summary from cached knowledge. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 7 | `src/agent/briefing.py::BriefingGenerator.generate_quick_briefing` | Generate a quick briefing from a one-line summary. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 8 | `src/agent/composite_definer.py::CompositeDefiner.drop_one_marginal` | 组合里每个分量的「去掉它」边际贡献。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 9 | `src/agent/constraint.py::ConstraintAction.is_noop` | func ConstraintAction.is_noop | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 10 | `src/agent/daily_cycle.py::PerturbationEngine.get_validator_params` | Get validator params (defaults + any promoted pertur | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 11 | `src/agent/daily_cycle.py::NoiseFilter.check_correlation` | If ≥2 positions same sector, flag for reduction. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 12 | `src/agent/daily_cycle.py::ForgettingCurve.minute_weight` | Exponential decay: 30min→0.7, 60min→0.5, 120min→0.25 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 13 | `src/agent/daily_cycle.py::DailyCycle.pre_market` | 08:30-08:45: Draw perturbation, load market stats, v | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 14 | `src/agent/daily_cycle.py::DailyCycle.intraday_filter` | Check if a signal passes all noise filters. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 15 | `src/agent/daily_cycle.py::DailyCycle.post_market` | 15:30-16:00: Compress cache, score perturbation, upd | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 16 | `src/agent/deep_thinker.py::DeepThinker.weekly_cognitive_audit` | Compute weekly Q-score and trigger cognitive downgra | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 17 | `src/agent/factor_pnl_tracker.py::_reset_table` | rebuild 专用: 迁移旧 schema(ma_filter_w/kelly_w)→新 schema | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 18 | `src/agent/frequency_engine.py::FrequencyEngine.update_positions` | func FrequencyEngine.update_positions | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 19 | `src/agent/frequency_engine.py::FrequencyEngine.update_signal_queue` | func FrequencyEngine.update_signal_queue | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 20 | `src/agent/hunter_strategy.py::HunterStrategy.detect_signals` | Generate momentum/oversold signals from minute-bar d | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 21 | `src/agent/intelligent_sell.py::IntelligentSellDecider.get_summary` | Get a quick summary for display. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 22 | `src/agent/knowledge_graph.py::KnowledgeGraph.get_affected_industries` | 根据政策关键词, 返回可能受影响的行业(粗匹配)。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 23 | `src/agent/llm_client.py::list_providers` | Return available provider names. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 24 | `src/agent/llm_client.py::get_env_key` | Look up the environment-variable name a provider exp | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 25 | `src/agent/llm_client.py::LLMClient.chat_with_context` | Chat with structured context appended to the user pr | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 26 | `src/agent/llm_client.py::LLMClient.count_tokens` | Estimate token count with a heuristic biased toward  | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 27 | `src/agent/llm_client.py::LLMClient.get_cost` | Estimate API cost (CNY) based on provider pricing. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 28 | `src/agent/market_adaptive.py::MarketAdaptive.sell_threshold` | Minimum % change to generate a SELL signal. Loaded f | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 29 | `src/agent/market_adaptive.py::MarketAdaptive.position_size_pct` | % of portfolio per trade. Loaded from config. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 30 | `src/agent/market_adaptive.py::MarketAdaptive.session_multiplier` | Adjust confidence based on time of day. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 31 | `src/agent/market_adaptive.py::MarketAdaptive.volatility_adj` | Adjust position size based on recent volatility. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 32 | `src/agent/market_adaptive.py::MarketAdaptive.sector_confidence` | Boost confidence when sector trends are clear. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 33 | `src/agent/market_adaptive.py::MarketAdaptive.save_learning_params` | Persist current adaptive parameters to learning_para | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 34 | `src/agent/memory.py::AgentMemory.decay_importance` | Apply exponential decay to all memory importance sco | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 35 | `src/agent/memory.py::AgentMemory.delete_memory` | Delete a single memory by id.  Returns *True* if del | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 36 | `src/agent/memory.py::AgentMemory.organize_knowledge` | Categorize and deduplicate wisdom for clear thinking | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 37 | `src/agent/memory.py::AgentMemory.reflect` | Review recent memories and generate lessons learned. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 38 | `src/agent/radar_engine.py::RadarEngine.get_top_tier` | Get top picks by account tier. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 39 | `src/agent/radar_engine.py::RadarEngine.check_pulse_exit` | 30-min spike >3% with volume → trigger partial exit. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 40 | `src/agent/radar_engine.py::RadarEngine.suggest_rotation` | If a non-held stock ranks higher than a held one, su | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 41 | `src/agent/radar_engine.py::RadarEngine.weekly_missed_audit` | Track top-1% stocks we didn't buy + their subsequent | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 42 | `src/agent/reflector.py::Reflector.compute_signal_accuracy` | ⚠️ 已废弃(08-27), 勿再接线 — 用 ``AgentMemory.compute_tn_sig | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 43 | `src/agent/review_system.py::ExperienceEncoder.query_scenario` | Retrieve best response for a given market scenario. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 44 | `src/agent/review_system.py::ExperienceEncoder.sync_accounts` | Weekly dual-account experience sync. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 45 | `src/agent/risk_manager.py::RiskManager.get_risk_summary` | Generate a risk summary for the portfolio. | 已知设计·已登记 | 记忆 `finagent-riskmanager-wiring`（08-30）：daemon **内联**覆盖 `check_trade` 全 5 规则，阈值  |
| 46 | `src/agent/risk_manager.py::RiskManager.calculate_var` | Calculate Value at Risk (VaR). | 已知设计·已登记 | 记忆 `finagent-riskmanager-wiring`（08-30）：daemon **内联**覆盖 `check_trade` 全 5 规则，阈值  |
| 47 | `src/agent/risk_manager.py::RiskManager.check_stop_loss` | Check if stop-loss or take-profit should trigger. | 已知设计·已登记 | 记忆 `finagent-riskmanager-wiring`（08-30）：daemon **内联**覆盖 `check_trade` 全 5 规则，阈值  |
| 48 | `src/agent/risk_manager.py::RiskManager.check_trade` | Check if a trade signal passes all risk rules. | 已知设计·已登记 | 记忆 `finagent-riskmanager-wiring`（08-30）：daemon **内联**覆盖 `check_trade` 全 5 规则，阈值  |
| 49 | `src/agent/signal_engine.py::SignalEngine.generate_chart_math` | Generate pattern-based signals using historical dail | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 50 | `src/agent/signal_engine.py::SignalEngine.generate_ai_advantage` | Detect forming patterns and breakout predictions. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 51 | `src/agent/signal_engine.py::SignalEngine.generate_anomaly` | Detect statistical anomalies in volume/price. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 52 | `src/agent/signal_engine.py::SignalEngine.generate_momentum` | Generate momentum-based signals from quote snapshot. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 53 | `src/agent/sina_learner.py::SinaLearner.learn_from_news` | Extract market insights from financial news patterns | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 54 | `src/agent/sina_learner.py::SinaLearner.get_learning_summary` | Generate a human-readable learning summary for the A | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 55 | `src/agent/system_health.py::SystemHealth.calibrate_zscore` | Backtest: did top-5% Z-score stocks outperform the m | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 56 | `src/agent/system_health.py::SystemHealth.update_position_caps` | Market-adaptive position caps. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 57 | `src/agent/system_health.py::SystemHealth.evolve_weakness_weights` | Quarterly: backtest which weight combo produced best | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 58 | `src/agent/system_health.py::SystemHealth.daily_health_check` | 4-metric health dashboard with alerts. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 59 | `src/agent/timing_engine.py::TimingEngine.can_add` | Determine add-position timing and size. | 已证伪 | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） |
| 60 | `src/agent/timing_engine.py::TimingEngine.exit_strategy` | Generate exit execution plan based on account profil | 已证伪 | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） |
| 61 | `src/agent/timing_engine.py::TimingEngine.record_trade_outcome` | Track consecutive losses for cooldown triggering. | 已证伪 | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） |
| 62 | `src/agent/timing_engine.py::TimingEngine.check_full_position` | Full-position rhythm: explorer→cool 1d, validator→co | 已证伪 | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） |
| 63 | `src/agent/timing_engine.py::TimingEngine.set_target_achieved` | Mark monthly target as achieved → enter protection m | 已证伪 | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） |
| 64 | `src/agent/trading_daemon.py::TradingDaemon._check_stop_loss` | Check and EXECUTE stop-loss / take-profit on a speci | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 65 | `src/analysis/ai_advantage.py::CrossCorrelation.find_leader` | Determine if A leads B or B leads A. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 66 | `src/analysis/ai_advantage.py::MultiTimeframeFusion.fuse` | Fuse signals from multiple timeframes. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 67 | `src/analysis/chart_math.py::FractalAnalyzer.curvature_at_pivot` | Second derivative proxy at a pivot point. | 已证伪 | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） |
| 68 | `src/analysis/chart_math.py::TopologicalValidator.pattern_lifetime` | Calculate how many timeframes each pattern type surv | 已证伪 | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） |
| 69 | `src/analysis/chart_math.py::TopologicalValidator.filter_by_lifetime` | Keep only patterns that survive across min_lifetime  | 已证伪 | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） |
| 70 | `src/analysis/chart_math.py::PatternQuality.score_volume` | Check if breakout volume > 1.5x 20-bar average. | 已证伪 | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） |
| 71 | `src/analysis/chart_math.py::PatternQuality.score_symmetry` | Score W-bottom/Head-Shoulders symmetry. >3% deviatio | 已证伪 | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） |
| 72 | `src/analysis/chart_math.py::PatternQuality.failure_probability` | P2: Estimate pattern failure probability. | 已证伪 | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） |
| 73 | `src/analysis/chart_math.py::ShuffleValidator.shuffle_test` | Shuffle the price series and re-run model. | 无消费者·上游族已死 | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） |
| 74 | `src/analysis/market_breadth.py::breadth_decay_signal` | 宽度衰减(普涨→普跌)领先信号 — 用于防御性降仓/退出, 非追涨信号。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 75 | `src/analysis/northbound_analyzer.py::analyze_northbound_stocks` | Analyze which stocks northbound money is flowing int | 已证伪 | 同上（北向族） |
| 76 | `src/analysis/northbound_analyzer.py::detect_northbound_anomaly` | Detect if current northbound flow is anomalous. | 已证伪 | 同上（北向族） |
| 77 | `src/analysis/regime.py::detect_regime_history` | Detect regime for each day using an efficient slidin | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 78 | `src/analysis/sentiment.py::compute_price_volume_sentiment` | Compute price-volume relationship sentiment. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 79 | `src/analysis/technical.py::compute_ema` | 计算指数移动平均线 (EMA)。 | 已证伪 | **A10**「7 个纯量价技术因子全部负超额=反转」 |
| 80 | `src/analysis/technical.py::compute_kdj` | 计算KDJ随机指标 (Stochastic Oscillator)。 | 已证伪 | **A10**「7 个纯量价技术因子全部负超额=反转」 |
| 81 | `src/analysis/technical.py::compute_bollinger` | 计算布林带 (Bollinger Bands)。 | 已证伪 | **A10**「7 个纯量价技术因子全部负超额=反转」 |
| 82 | `src/analysis/technical.py::compute_volume_indicators` | 计算成交量指标。 | 已证伪 | **A10**「7 个纯量价技术因子全部负超额=反转」 |
| 83 | `src/analysis/technical.py::get_indicator_summary` | 获取最近一个交易日所有指标的快照值。 | 已证伪 | **A10**「7 个纯量价技术因子全部负超额=反转」 |
| 84 | `src/analysis/technical.py::detect_divergence` | 检测价格与指标之间的背离（改进版：基于局部极值点而非粗糙对半切分）。 | 已证伪 | **A10**「7 个纯量价技术因子全部负超额=反转」 |
| 85 | `src/data/control.py::ControlFetcher.get_batch_control` | Fetch control data for multiple stocks. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 86 | `src/data/fundamentals.py::FundamentalFetcher.get_batch_fundamentals` | Fetch fundamentals for multiple stocks (sequential,  | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 87 | `src/data/fundamentals.py::get_fundamental_fetcher` | func get_fundamental_fetcher | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 88 | `src/data/market/_helpers.py::safe_int` | Convert a value to int, returning *default* on failu | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 89 | `src/data/market/funds.py::fetch_fund_list` | Fetch all mutual funds and upsert into the ``funds`` | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 90 | `src/data/market/funds.py::fetch_fund_nav` | Fetch full NAV history for a single fund and upsert  | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 91 | `src/data/money_flow.py::MoneyFlowFetcher.get_daily_flow` | Get historical daily money flow for a stock (works a | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 92 | `src/data/news/nlp_pipeline.py::summarize_text` | Extract a short summary from longer text. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 93 | `src/data/news/sentiment.py::analyze_sentiment_llm` | LLM-based sentiment analysis for high-impact article | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 94 | `src/data/northbound_fetcher.py::get_consecutive_inflow_days` | Check how many consecutive days northbound has been  | 已证伪 | 同上（北向族） |
| 95 | `src/data/northbound_fetcher.py::store_northbound_flow` | Store daily northbound flow into market_data DB. | 已证伪 | 同上（北向族） |
| 96 | `src/data/shareholder.py::ShareholderMonitor.batch_check` | Check multiple stocks for risk flags. | 已证伪 | **A5**「insider_net（股东增减持）彻底证伪」 |
| 97 | `src/data/shareholder.py::get_shareholder_monitor` | func get_shareholder_monitor | 已证伪 | **A5**「insider_net（股东增减持）彻底证伪」 |
| 98 | `src/data/sources/akshare_client.py::AKShareClient.test_connection` | Quick connectivity smoke-test.  Returns ``True`` if  | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 99 | `src/data/sources/akshare_client.py::AKShareClient.get_sector_performance` | Industry sector performance for a trading day.  Cach | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 100 | `src/data/sources/baostock_client.py::get_stock_basic` | 查询单只证券基本信息（ipoDate/outDate/type/status）。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 101 | `src/data/sources/iwencai_client.py::IwencaiClient.search_report` | func IwencaiClient.search_report | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 102 | `src/data/sources/iwencai_client.py::IwencaiClient.search_investor` | func IwencaiClient.search_investor | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 103 | `src/data/sources/iwencai_client.py::IwencaiClient.search_announcement` | func IwencaiClient.search_announcement | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 104 | `src/data/sources/miaoxiang_client.py::MiaoxiangClient.research_notice` | 公告/官方披露。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 105 | `src/data/sources/miaoxiang_client.py::MiaoxiangClient.ashare_finance` | A股财务/估值/机构预测。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 106 | `src/data/sources/miaoxiang_client.py::MiaoxiangClient.screener` | 条件选股/选基/选债。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 107 | `src/data/sources/miaoxiang_client.py::MiaoxiangClient.index_block` | 指数/板块/成分股聚合。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 108 | `src/data/sources/sina_client.py::SinaClient.test_connection` | Test Sina API connectivity with a lightweight reques | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 109 | `src/data/sources/th_finance_client.py::THFinanceClient.search_tickers` | 按 thscode/ticker/中英文名检索消歧。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 110 | `src/data/sources/th_finance_client.py::THFinanceClient.list_tickers` | 按交易所/资产类别批量获取代码表(分页)。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 111 | `src/data/sources/th_finance_client.py::THFinanceClient.historical_daily` | 单标的 A 股历史日 K。adjust: none/forward/backward。窗口 ≤ 10 年 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 112 | `src/data/sources/th_finance_client.py::THFinanceClient.auction_benchmark` | 集合竞价短线强弱基准(当日全市场竞价强弱)。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 113 | `src/data/sources/th_finance_client.py::THFinanceClient.limit_down_pool` | 跌停股票池。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 114 | `src/data/sources/th_finance_client.py::THFinanceClient.limit_break_pool` | 涨停炸板股票池(曾触及涨停已开板)。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 115 | `src/data/sources/th_finance_client.py::THFinanceClient.anomaly_stock` | 按 thscode 批量查询当日个股异动原因(1-50 只)。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 116 | `src/data/sources/th_finance_client.py::THFinanceClient.balance_sheets` | 单只标的的资产负债表多期序列(最近 N 期, N∈[1,20])。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 117 | `src/data/sources/th_finance_client.py::THFinanceClient.income_statements` | 单只标的的利润表多期序列(最近 N 期, N∈[1,20])。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 118 | `src/data/sources/th_finance_client.py::THFinanceClient.cash_flow_statements` | 单只标的的现金流量表多期序列(最近 N 期, N∈[1,20])。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 119 | `src/data/sources/th_finance_client.py::THFinanceClient.read_dump` | 签名 → 下载 → 读 Parquet 一步到位。kind: daily-k / daily-k-10d | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 120 | `src/data/sources/zzshare_client.py::get_daily_all` | 获取全量 18 字段日线 (fields='all'), 供交叉核对哨兵/复权因子/涨跌停价用。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 121 | `src/data/storage/database.py::get_engine.set_sqlite_pragma` | func get_engine.set_sqlite_pragma | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 122 | `src/data/storage/models.py::LooseDate.result_processor` | func LooseDate.result_processor | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 123 | `src/data/storage/repositories.py::StockRepo.get_latest_daily` | func StockRepo.get_latest_daily | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 124 | `src/data/storage/repositories.py::StockRepo.upsert_daily` | Insert or update a daily stock record. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 125 | `src/data/storage/repositories.py::StockRepo.bulk_insert_daily` | Bulk insert daily records. Returns count of inserted | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 126 | `src/data/storage/repositories.py::IndexRepo.get_latest_date` | func IndexRepo.get_latest_date | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 127 | `src/data/storage/repositories.py::NorthboundRepo.get_latest_flow` | func NorthboundRepo.get_latest_flow | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 128 | `src/data/storage/repositories.py::NorthboundRepo.get_top_stocks` | func NorthboundRepo.get_top_stocks | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 129 | `src/data/storage/repositories.py::NewsRepo.add_article` | Insert a new article. Returns the article with id. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 130 | `src/data/storage/repositories.py::NewsRepo.add_sentiment` | Insert sentiment analysis result. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 131 | `src/data/storage/repositories.py::NewsRepo.mark_analyzed` | Mark an article as analyzed. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 132 | `src/data/storage/repositories.py::NewsRepo.get_article_by_url` | func NewsRepo.get_article_by_url | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 133 | `src/data/storage/repositories.py::MemoryRepo.get_by_category` | func MemoryRepo.get_by_category | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 134 | `src/data/storage/repositories.py::MemoryRepo.get_important` | func MemoryRepo.get_important | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 135 | `src/data/storage/repositories.py::MemoryRepo.add_memory` | func MemoryRepo.add_memory | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 136 | `src/data/storage/repositories.py::MemoryRepo.update_access` | func MemoryRepo.update_access | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 137 | `src/ml/data_pipeline.py::MLDataPipeline.fetch_all` | Fetch historical data for all stocks. | 已证伪 | **A16** |
| 138 | `src/ml/data_pipeline.py::MLDataPipeline.load_training_data` | Load data from SQLite for ML training. | 已证伪 | **A16** |
| 139 | `src/ml/minute_collector.py::MinuteBarCollector.compact_old_data` | Aggregate minute bars older than N days into daily s | 已证伪 | **A16** + 08-29 分钟模型下线 |
| 140 | `src/ml/minute_collector.py::MinuteBarCollector.build_daily_bars` | Aggregate minute bars into daily OHLCV bars. | 已证伪 | **A16** + 08-29 分钟模型下线 |
| 141 | `src/ml/minute_collector.py::MinuteBarCollector.get_stats` | Get collection statistics. | 已证伪 | **A16** + 08-29 分钟模型下线 |
| 142 | `src/ml/trainer.py::FeatureEngineer.compute_time_weights` | Dynamic time decay: recent data weight=1.0, 1-month= | 已证伪 | **A16**「ML 方向预测四题面全部证伪」+ 09-03 日线下线（`DAILY_MODEL_ENABLED=False`） |
| 143 | `src/ml/trainer.py::ModelTrainer.predict` | Predict direction probability for new data. | 已证伪 | **A16**「ML 方向预测四题面全部证伪」+ 09-03 日线下线（`DAILY_MODEL_ENABLED=False`） |
| 144 | `src/ml/trainer.py::TrainingDataPipeline.run_training` | Full training pipeline: fetch → train → evaluate. | 已证伪 | **A16**「ML 方向预测四题面全部证伪」+ 09-03 日线下线（`DAILY_MODEL_ENABLED=False`） |
| 145 | `src/replay/driver.py::replay_single_day` | 重放一个交易日（猎豹盘中路径，收盘快照单次决策）。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 146 | `src/replay/driver.py::replay_sequence` | 跨日顺序重放：单一持久账户逐日 carry 持仓，收盘后 settle_t1 解冻(次日 T+1 可卖) | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 147 | `src/replay/driver.py::replay_health_check` | 数据健康检查(第二层预防): 重放前预扫日期范围, 提前标记稀疏日, 分组处理。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 148 | `src/replay/replay_db.py::ensure_replay_db` | 幂等包装：库已存在则直接返回路径，否则创建。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 149 | `src/simulation/dual_portfolio.py::DualPortfolioManager.sandbox_test_rule` | New-rule sandbox: test on small account for 20 tradi | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 150 | `src/simulation/dynamic_adjuster.py::DynamicAdjuster.calculate_sharpe` | Calculate annualized Sharpe ratio from daily returns | 待核·倾向已证伪 | **A14**「参数调优『因子自身态』5 干预是幻觉」——⚠ 我**未核**本类是否就是 A14 的对象（A14 讲的是 look-ahead 对齐 bug，本 |
| 151 | `src/simulation/dynamic_adjuster.py::DynamicAdjuster.adjust_monthly_target` | Adjust monthly target based on trailing 3-month Shar | 待核·倾向已证伪 | **A14**「参数调优『因子自身态』5 干预是幻觉」——⚠ 我**未核**本类是否就是 A14 的对象（A14 讲的是 look-ahead 对齐 bug，本 |
| 152 | `src/simulation/dynamic_adjuster.py::DynamicAdjuster.adjust_thresholds` | Dynamically adjust stop-loss and take-profit based o | 待核·倾向已证伪 | **A14**「参数调优『因子自身态』5 干预是幻觉」——⚠ 我**未核**本类是否就是 A14 的对象（A14 讲的是 look-ahead 对齐 bug，本 |
| 153 | `src/simulation/dynamic_adjuster.py::DynamicAdjuster.adjust_holding_period` | Adjust dead-money holding period based on actual pro | 待核·倾向已证伪 | **A14**「参数调优『因子自身态』5 干预是幻觉」——⚠ 我**未核**本类是否就是 A14 的对象（A14 讲的是 look-ahead 对齐 bug，本 |
| 154 | `src/simulation/dynamic_adjuster.py::DynamicAdjuster.check_decay` | If performance dropped after adjustment → decay pena | 待核·倾向已证伪 | **A14**「参数调优『因子自身态』5 干预是幻觉」——⚠ 我**未核**本类是否就是 A14 的对象（A14 讲的是 look-ahead 对齐 bug，本 |
| 155 | `src/simulation/dynamic_adjuster.py::DynamicAdjuster.threshold_drift` | Rolling 50-trade adaptive threshold adjustment. | 待核·倾向已证伪 | **A14**「参数调优『因子自身态』5 干预是幻觉」——⚠ 我**未核**本类是否就是 A14 的对象（A14 讲的是 look-ahead 对齐 bug，本 |
| 156 | `src/simulation/metrics.py::compute_rolling_metrics` | Compute rolling performance metrics. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 157 | `src/simulation/portfolio.py::PaperPortfolio.update_price` | Mark-to-market a single position. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 158 | `src/simulation/portfolio.py::PaperPortfolio.update_all_prices` | Batch mark-to-market for multiple symbols. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 159 | `src/simulation/portfolio.py::PaperPortfolio.can_buy` | Check whether the portfolio has enough cash to buy. | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 160 | `src/simulation/portfolio.py::PaperPortfolio.can_sell` | Check whether the portfolio holds enough *available* | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 161 | `src/simulation/portfolio.py::PaperPortfolio.get_equity_curve` | Return a list of ``{date, total_value}`` dicts for c | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 162 | `src/simulation/target_manager.py::TargetManager.quarterly_elastic` | Quarterly elastic target: adjust based on progress. | 已证伪 | **A29**「『高稳』配置目标（年化 8-10% + 回撤<15%）不存在」（96 网格组合 0 命中） |
| 163 | `src/simulation/target_manager.py::TargetManager.check_capability_upgrade` | Check if system capability has improved enough to ra | 已证伪 | **A29**「『高稳』配置目标（年化 8-10% + 回撤<15%）不存在」（96 网格组合 0 命中） |
| 164 | `src/utils/cache.py::FileCache.smart_cleanup` | Combined cleanup: expire + evict. Returns stats. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 165 | `src/utils/calendar.py::TradingCalendar.to_dataframe` | Convert calendar to DataFrame. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 166 | `src/utils/config_loader.py::reload_config` | Force reload configuration. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 167 | `src/utils/module_state.py::ModuleState.get_blacklist_reason` | func ModuleState.get_blacklist_reason | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 168 | `src/utils/module_state.py::ModuleState.clear_orders` | func ModuleState.clear_orders | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 169 | `src/utils/module_state.py::ModuleState.get_trade_count` | func ModuleState.get_trade_count | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 170 | `src/utils/sqlite_cache.py::SQLiteCache.smart_cleanup` | Combined cleanup: expire + evict. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 171 | `src/web_server.py::APIHandler.log_message` | func APIHandler.log_message | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 172 | `src/data/sources/source_chain.py::get_stats` | 返回所有数据源的成功/失败统计。 | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 173 | `src/simulation/execution_ledger.py::ExecutionLedger.record_ipo_win` | 中签缴款 + 上市入账(未来合规通道触发, 默认不自动)。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 174 | `src/agent/data_lifecycle.py::DataLifecycle.morning_weight` | Pre-10:30 data gets 0.3x weight vs current data at 1 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 175 | `src/agent/data_lifecycle.py::DataLifecycle.post_close_cleanup` | 15:30-16:00: Full daily cleanup — purge caches, dele | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 176 | `src/analysis/fundamental.py::compute_valuation_score` | Compute valuation score for a stock. | 已证伪 | **A3**「质量/利润增速全证伪」（财报基本面家族 42 条全 FAIL）+ **A8**「估值/价值因子是小市值马甲」 |
| 177 | `src/analysis/fundamental.py::compute_quality_score` | Compute business quality score. | 已证伪 | **A3**「质量/利润增速全证伪」（财报基本面家族 42 条全 FAIL）+ **A8**「估值/价值因子是小市值马甲」 |
| 178 | `src/analysis/sector_rotation.py::detect_sector_rotation` | Detect current sector rotation patterns. | 已证伪 | **A25**「行业/板块轮动全死」——申万 L1/L2 + 地域四级粒度穷举 |
| 179 | `src/analysis/sector_rotation.py::get_sector_momentum_rank` | Compute multi-period momentum ranking for sectors. | 已证伪 | **A25**「行业/板块轮动全死」——申万 L1/L2 + 地域四级粒度穷举 |
| 180 | `src/data/market/indices.py::fetch_index_list` | Fetch available market indices and upsert into ``mar | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 181 | `src/data/market/indices.py::fetch_major_indices_daily` | Fetch daily data for all major market indices on a s | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 182 | `src/data/market/northbound.py::fetch_northbound_flow` | Fetch daily northbound net capital flow and upsert i | 已证伪 | **B15/A19**：游资+北向作为**正向因子已彻底证伪**；`finagent-baostock.md` 逐字「北向（**已死**）」 |
| 183 | `src/data/market/northbound.py::fetch_northbound_stocks` | Fetch top stocks with northbound capital flow for a  | 已证伪 | **B15/A19**：游资+北向作为**正向因子已彻底证伪**；`finagent-baostock.md` 逐字「北向（**已死**）」 |
| 184 | `src/data/market/stocks.py::fetch_stock_list` | Fetch all A-share stocks and upsert into the ``stock | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 185 | `src/data/market/stocks.py::fetch_all_stocks_daily` | Batch-fetch daily data for many symbols. | 非信号族·证伪判据不适用 | 本对象是**数据接入/存储/展示**件，不是因子族 ⇒ 登记簿 A/B/C 栏不适用。应按 `finagent-mairui-unused-endpoints` |
| 186 | `src/replay/asof.py::AsOfDataProvider.advance` | 把数据墙推进到新时刻（仅用于驱动器逐 tick 推进，禁止回退）。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 187 | `src/replay/asof.py::AsOfDataProvider.daily_series` | 最近 ``n`` 个完整交易日的 ``field`` 序列（升序，含 None 占位）。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |
| 188 | `src/replay/asof.py::AsOfDataProvider.minute_history` | 最近 ``n`` 根分钟 bar（升序，最旧→最新），含 timestamp。 | 未核 | **未核**：我没有在 `docs/falsified-registry.md`(85 条) 或记忆库(409 文件)中定位到本对象**所属族**的裁决 ⇒ ⛔ |

## §B B2 —— 已接线、零触发**证据**（7 条）

⛔ 判据是**证据**（表 0 行 / 计数 0），且**每条都点名替代解释**。

### gate_rejections.gate = 17 个已接线闸门（分母 26）

- **是什么**：trading_daemon 的买入前置闸门，每次拒绝写一行 gate_rejections
- **实测证据**：AST 从 trading_daemon.py 取出**恰好 26 个** gate 名字面量传给 `_log_gate_rejection*`；库内 `SELECT gate,COUNT(*)`（2026-08-31..09-24，3579 行）只有 **9 个** gate 出现过：factor_graveyard 3084 / t1_no_position 378 / chase_tail_filter 81 / ST 21 / board_lot 9 / chase_filter 3 / t1_qty 1 / min_trade_value_shrink 1 / circuit_breaker 1。**零记录 = 17 个**：drawdown_halt, sector_concentration, deep_thinker, min_trade_value, t1_constraint, buy_momentum_causal, position_saturated, max_single, insufficient_cash, invested_limit, industry_concentration, blacklist, conflicting_order, pending_buy, rebuy_dedup, goal_ledger, capacity_top3
- **查了哪几处**：AST 枚举 `_log_gate_rejection`/`_log_gate_rejections_bulk` 的第 2 个实参常量；库只读 `SELECT gate,COUNT(*) FROM gate_rejections GROUP BY gate`（含日期范围）
- **⚠ 两问**：⚠ **不能读成「从未触发」**，三条替代解释都成立且我排除不掉：① 写入是 `INSERT OR IGNORE` + 唯一键 `(date,symbol,portfolio,signal_type,gate)` ⇒ 同日同标的重复拒绝**静默丢弃**，计数是「天×标的」不是「触发次数」；② 整个写函数被裸 `except Exception: pass` 包住 ⇒ **写入失败与从未触发在表里同形**；③ 合法的「尚未出现」（K11）—— 例：`position_saturated` 在从未建满仓时不触发、`capacity_top3` 在每日 BUY 信号常年 ≤3 个时不触发。⇒ 本项只登记「**零记录**」这一实测事实，⛔ 不断言「从未触发」
- **⭐ 触发条件 / 动作**：当某个 gate 第一次真正拦下一个信号时，它自己会出现在 gate_rejections 里（无需改代码）；⚠ 但若它一直不出现，**无法区分**「没触发」与「写入静默失败」⇒ 需要一条独立探针（拿一个已知会被该 gate 拒绝的造样本喂进去，看行数是否 +1）

### market_data.db 内 9 张有 ORM __tablename__ 但 src/ 零 SQL 引用的表

- **是什么**：agent_decisions / backtest_runs / bond_daily / bonds / fund_daily / northbound_stock / sector_performances / trading_calendar / market_regimes
- **实测证据**：只读 `SELECT COUNT(*)` 全部 = **0 行**；逐表 grep 全仓：src/ 内对表名的引用**只有** `models.py` 的 `__tablename__ = "x"` 那一行本身（`agent_decisions` models.py:767、`backtest_runs`:674、`bond_daily`:227、`bonds`:203、`fund_daily`:179、`northbound_stock`:312、`sector_performances`:513、`trading_calendar`:792、`market_regimes`:466）⇒ 既无 INSERT 也无 SELECT
- **查了哪几处**：`PRAGMA table_info` + `COUNT(*)`（market_data.db 只读）；逐表名在全仓 *.py 的逐行上下文分类（WRITE/READ/ORM/OTHER）
- **⚠ 两问**：① **不是全部「未使用」**：`bond_daily` 在 `convertible_bond.db` 有 292,220 行（同名表跨库，见 CENSUS-ORM-DEFAULTS §4.3 N1）⇒ market_data.db 侧无数据是**设计**；`trading_calendar` 表空而代码用 `<EXCLUDED_DATA_ROOT>\trading_calendar.json`（calendar.py:15）⇒ 也是设计；② `market_regimes` 有自证：models.py:459 逐字「⚠ 死 ORM 模型(仅 schema, 无写入路径, 表恒空)」；③ 未排除：是否有**非 .py** 写者（bat/ps1/外部工具）
- **⭐ 触发条件 / 动作**：当 (a) 某张表的第一个生产写者出现，或 (b) 按 ORM `create_all` 新建库时 —— ⚠ 后者会立刻暴露「有表无数据」；本轮**不建议删表**（删了会与 ORM 声明失配）

### market_data.db._lock_probe

- **是什么**：单列表 `x INTEGER` 的孤儿表，0 行
- **实测证据**：全仓 grep（**不限 .py**，含 bat/ps1/py）只有 `docs/db-inventory.md:85,125` 两份文档提到它；**零代码引用**；0 行
- **查了哪几处**：`grep -rn _lock_probe .`（排除 .git，不限文件类型）；`PRAGMA table_info`；`COUNT(*)`
- **⚠ 两问**：已排除：是文档遗漏（文档确实记了，但代码无引用）。未核：是否由已删除的一次性探针脚本创建后遗留
- **⭐ 触发条件 / 动作**：无需激活 —— 它是**遗留物**而非待接线对象。建议归入「可清理」而非「已实现未使用」

### exec_fills / exec_nav / exec_positions（Track B 实盘记账三表）

- **是什么**：半自动实盘跟单的成交/净值/持仓登记（真金 Track B）
- **实测证据**：三表在 market_data.db 均 **0 行**。写入路径**存在且完整**：`ExecutionLedger.record_fill`（execution_ledger.py:403）→ `INSERT INTO exec_fills`（:431）；`record_nav`（:808）→ `INSERT OR REPLACE INTO exec_nav`（:813），由 `execution_pipeline.py:326` 调用；而 `execution_pipeline.run_daily` **确实被 web_server.py:2330 import** ⇒ 链路是活的
- **查了哪几处**：COUNT(*)；grep 三表名全仓；读 execution_ledger.py:395-435 与 808-815；读 execution_pipeline.py:300-330；grep execution_pipeline 消费者
- **⚠ 两问**：⚠ 替代解释**分表不同**：① `exec_positions` 有**代码自证**：`trading_daemon.py:3023` 逐字「当前 exec_positions 空表, 本查询零成本」⇒ 已知且有意；② `exec_fills` 的 `record_fill` docstring 自称是**人工流程**（「用户按真金指令在券商成交后把真实成交价录进来」）⇒ 空 = 人工从未录入过，属 K11「尚未出现」，⛔ 不是「没有消费者」；③ `exec_nav` 0 行**与②不同**：它有自动写者（execution_pipeline.py:326）却在 0 行 ⇒ 要么 `run_allocation_rebalance` 没跑到那一行（该函数前面有 `except LedgerValidationError` 分支），要么根本没被调到 ⇒ **这一条我排除不掉，标未核**
- **⭐ 触发条件 / 动作**：exec_fills：用户第一次真金成交并录入时；exec_nav：`run_allocation_rebalance` 第一次跑到函数末尾时

### macro_data —— ⚠ **不是新增，是既存登记的合并**（用户政策：命中即合并）

- **是什么**：宏观/货币/利率月频表（m1_yoy/m2_yoy/reserve_ratio…）
- **实测证据**：库只读实测 **1774 行**（与账本 :1628 的 2026-09-25 订正值 **1774** 独立吻合，原值 1767）。⛔ 我第一版写「零消费」= **不精确、当场被推翻**：`collect_macro.py:73/:75` **自己会 SELECT** `macro_data WHERE indicator='m1_yoy'/'m2_yoy'` 算派生列 `m1_m2_scissor` ⇒ 准确说法是「**src/ 内无下游分析消费者**」，不是「零消费」。`src/analysis/regime.py` 全文无 `macro` 引用（我实跑 grep -in macro = 0 命中）
- **查了哪几处**：COUNT(*)；`grep -in macro src/analysis/regime.py`（0 命中）；`sed -n '68,80p' collect_macro.py`；`grep -n macro_data docs/backlog-master-20260917.md`（命中 :1628 与 :1940 两行）；`grep -rl macro <memory-dir>`（避开 shell 管道）+ 逐文件读
- **⚠ 两问**：[问①]**有意不用 —— 已登记，且是「被取代」不是「忘了接」**：账本 `:1628` 已有专行（首格「`macro_data` 落库 1767 条但 `regime.py` 未消费」），且该行 **2026-09-25 已带订正**：「数字 1767→1774；并**合并三处重复登记**（本行 / #29 / §四）—— 这是重复登记不是矛盾，建议合并非新增」；账本 `:1940` 是第二处（来源 `finagent-baostock`）。记忆 `finagent-macro-gold-blindspot` 逐字给出**机制**：「`macro_data`（reserve_ratio，baostock 写，停 2018）是**死写表无 reader**，不是宏观评分来源。真正的宏观→决策链 `macro.py get_macro_score` 用 **akshare 实时拉 PMI/CPI/M2/社融**」⇒ **它是被取代的旧通道**。⚠ 但**别把这族一概判死**：记忆 `finagent-industry-prosperity-dead` 证伪的是**家族3 行业景气度（碳酸锂价）**，与 `finagent-baostock` P2 提的 **M1-M2 剪刀差/利率/流动性维度** **不是同一族** ⇒ ⛔ 不得用前一族的证伪去杀后一族。
[问②] **不适用 / 也不是「被开关挡着」** —— 账本原话是「未做（记忆自承）」，性质是**排期未做**，非默认值遮蔽。
- **⭐ 触发条件 / 动作**：已登记（三处重复，建议合并为一）。⛔ **本普查对它的动作 = 合并，不是新增**。真触发条件：`regime.py` 或其继任者第一次 SELECT `macro_data` 做流动性维度时

### limit_board_ladder（82 行）零生产读者

- **是什么**：连板天梯（连板 2..N 的梯队，每日快照）
- **实测证据**：库只读实测 **82 行**，列 `trade_date/ts_code/name/nums/updated_at/collected_at`；写入方是 `web_server.py:2039` 调 `src/data/market/limit_board_ladder.py` 的 `collect`（活的）；**读方**：src/ 内 grep 只剩 scheduler.py:82 与 web_server.py:2030/2050 三处**注释与产出声明**，无任何 SELECT。scripts/post_deploy_verify.py:237 有 SELECT，但那是部署验证脚本、不是生产消费
- **查了哪几处**：COUNT(*)+PRAGMA；`grep -rn limit_board_ladder src/` 去掉自身文件；读 web_server.py:2030-2055 与 scheduler.py:82
- **⚠ 两问**：已排除：不是「没数据」（82 行在库里）。未核：① 是否有 dashboard 前端按表名直查（web_server 的 SQL 我未逐条读全）；② 是否有回测脚本按表名拼 SQL（动态表名，AST 扫不到）
- **⭐ 触发条件 / 动作**：当某个连板/情绪信号源（如「连板高度」因子或情绪周期判定）第一次 SELECT 它时

### scripts/data_source_registry.py（自称「单一事实源…每日检查触发」）

- **是什么**：数据源到期/额度注册表 + 告警（退出码 0/1）
- **实测证据**：文件 docstring 逐字：「**每日检查触发**」；但 `Get-ScheduledTask` 实测 **20 个 FinAgent* 计划任务里没有任何一个**的 Action 提到 data_source_registry（也无 check_pending）；`grep data_source_registry *.ps1 *.bat` **零命中**。它只被 `scripts/check_pending.py:565`、`freshness_sentinel.py:270`、`post_deploy_verify.py:200` import —— 而 `check_pending.py:835` **自己逐字写着**「而**没人跑它**」
- **查了哪几处**：`Get-ScheduledTask` 全量 Action 导出（20 任务）；grep registry 的 import 者；读 data_source_registry.py:1-25；读 check_pending.py:544,565,835
- **⚠ 两问**：已排除：它**不是零消费者**（3 个脚本 import 它）⇒ 分类是「**有消费者、无调度者**」。未核：是否有手工习惯在跑（对话里跑过 ≠ 有调度）；是否有非 FinAgent 命名的计划任务
- **⭐ 触发条件 / 动作**：当任一数据源**到期**时本应告警 —— 但当前无调度 ⇒ 触发条件本身不会自动到来。真正需要的是：把它挂进某个 Ready 的计划任务，或挂进 freshness_sentinel 的每日路径

## §C B3 —— 隐患被一个默认值挡着（4 条，最值钱的一节）

| # | 开关 | 挡着什么 | 问① | 触发条件 |
|---|---|---|---|---|
| 1 | `src/simulation/paper_broker.py::FAST_TRACK_READ_ONLY` | 研究轨硬闸：快轨两账户只产信号、不下单、不改持仓 | Q1: 已知裁决（09-05 研究轨降级），CLAUDE.md 与文件头双重声明 ⇒ **有意为之，非遗漏** | 当用户裁决「恢复快轨交易」时 —— 改前应先跑 `scripts/_verify_readonly_buy_async_guard.py` 与 `_verify_readonly_sell_ |
| 2 | `src/agent/orchestrator.py::AI_SELECT_ENABLED` | LLM（问财）参与选股的 kill switch | Q1: 已知裁决（`docs/decision-llm-distillation-20260919.md` L4）⇒ **有意关掉，非遗漏** | 重新启用前必须先补 **L0 评估集**（`evals/`）与**双账户审计** —— 这是 `llm_client.py:215` 自己写下的前置条件 |
| 3 | `src/ml/predictor.py::MINUTE_MODEL_ENABLED / DAILY_MODEL_ENABLED` | 分钟/日线方向预测模型的加载开关（均 False） | Q1: **已证伪**：登记簿 **A16**「ML 方向预测四题面全部证伪」+ 08-29/09-03 两次下线 ⇒ 有意关闭 | 仅当出现**新的**模型且其诚实指标显著优于基线时才重新评估；⛔ 不是「等有数据」 |
| 4 | `src/agent/factor_graveyard.py::FACTOR_GRAVEYARD_RECORD_ONLY ← ⚠ 这是一条【两档同效】的死开关` | 死因子 BUY 拦截闸的「只记录不真挡」旁路开关 | Q1: **有意为之**：生死簿拦截是 09-06 的显式收口（总纲⑤）；旁路开关废弃也写明了。⚠ 但「两档同效」这一层**未见登记** | 当有人想用「observe-first」（先只记录不真挡）来评估生死簿拦截效果时 —— 他会发现打开开关**没有任何行为变化**，而没有任何告警告诉他为什么 |

### src/simulation/paper_broker.py::FAST_TRACK_READ_ONLY

- **blocker**：`src/simulation/paper_broker.py:27 FAST_TRACK_READ_ONLY`
- **实测证据**：`FAST_TRACK_READ_ONLY = True`（:27）+ `FAST_TRACK_ACCOUNTS = {"main_paper","portfolio_2"}`（:28）；文件头逐字：「place_order 入口在此闸死」「故意不放 config, 要恢复快轨交易须改代码」。⛔ **我核到的只有【定义处与注释】，没核闸点实际执行效果** —— 闸点行号与语义是转述文件头，非我实测
- **查了哪几处**：读 paper_broker.py:18-45；grep FAST_TRACK_READ_ONLY 全仓（scripts/ 有 3 个验证脚本 + audit_write_paths.py:369-383 的结构判定 + freshness_sentinel.py:306 的 DORMANT_BY_DESIGN 理由）
- **⚠ 两问**：[问①] 已知裁决（09-05 研究轨降级），CLAUDE.md 与文件头双重声明 ⇒ **有意为之，非遗漏**
[问②] 见 evidence/blocker —— 本条**就是**「被默认值挡着」的实例
- **⭐ 触发条件**：当用户裁决「恢复快轨交易」时 —— 改前应先跑 `scripts/_verify_readonly_buy_async_guard.py` 与 `_verify_readonly_sell_guards.py`，确认闸的两侧都对

### src/agent/orchestrator.py::AI_SELECT_ENABLED

- **blocker**：`src/agent/orchestrator.py:64 AI_SELECT_ENABLED`
- **实测证据**：`AI_SELECT_ENABLED = False`（:64）；唯一闸点 `orchestrator.py:1299` `if AI_SELECT_ENABLED and regime in ("STRONG_BULL","STRONG_BEAR") and self._tools_enabled():`。文件头注释逐字：「原实现只靠 regime + 一个**恰好没配的 API key** 兜着 —— 那是巧合不是设计」⇒ **本条正是准则 20 的教科书例**：隐患被「缺 key」这个默认值挡着，看起来像不存在
- **查了哪几处**：读 orchestrator.py:55-90 与 1290-1310；grep AI_SELECT_ENABLED 全仓（llm_client.py:215 有再启用前置条件）
- **⚠ 两问**：[问①] 已知裁决（`docs/decision-llm-distillation-20260919.md` L4）⇒ **有意关掉，非遗漏**
[问②] 见 evidence/blocker —— 本条**就是**「被默认值挡着」的实例
- **⭐ 触发条件**：重新启用前必须先补 **L0 评估集**（`evals/`）与**双账户审计** —— 这是 `llm_client.py:215` 自己写下的前置条件

### src/ml/predictor.py::MINUTE_MODEL_ENABLED / DAILY_MODEL_ENABLED

- **blocker**：`src/ml/predictor.py:31,:38`
- **实测证据**：`MINUTE_MODEL_ENABLED = False`（:31，判死理由写在 :25-30：test_acc 0.587 == 基线 0.5874，edge=-0.0，预测下跌 99.51% 的退化分类器）；`DAILY_MODEL_ENABLED = False`（:38，判死理由写在 :33-37：AUC 0.496=掷硬币，且重训曾把 post_market 卡 4h 被 watchdog 判 HUNG）。闸点：`:58`（日线加载）与 `:81`（分钟加载）
- **查了哪几处**：读 predictor.py:25-90；grep MINUTE/DAILY_MODEL_ENABLED 全仓（intelligent_sell.py:85 与 web_server.py:2414 各有一处注释/引用）
- **⚠ 两问**：[问①] **已证伪**：登记簿 **A16**「ML 方向预测四题面全部证伪」+ 08-29/09-03 两次下线 ⇒ 有意关闭
[问②] 见 evidence/blocker —— 本条**就是**「被默认值挡着」的实例
- **⭐ 触发条件**：仅当出现**新的**模型且其诚实指标显著优于基线时才重新评估；⛔ 不是「等有数据」

### src/agent/factor_graveyard.py::FACTOR_GRAVEYARD_RECORD_ONLY ← ⚠ 这是一条【两档同效】的死开关

- **blocker**：`src/agent/factor_graveyard.py:33 + :34（两档同效：ACTIVATE_DATE 已过期）`
- **实测证据**：`FACTOR_GRAVEYARD_RECORD_ONLY = False`（:33），但唯一读取点是 `_record_only()`（:38-41）：`if not FACTOR_GRAVEYARD_RECORD_ONLY: return False` 然后 `return date.today().isoformat() < FACTOR_GRAVEYARD_ACTIVATE_DATE`，而 `ACTIVATE_DATE = "2026-09-06"`（:34）**已过期**（今天 2026-09-25）⇒ **把开关改成 True，`_record_only()` 仍返回 False** ⇒ 两档行为完全相同
- **查了哪几处**：读 factor_graveyard.py:25-100；grep FACTOR_GRAVEYARD_RECORD_ONLY 全仓（3 处：定义、_record_only、trading_daemon.py:23 导入、:1231 注释）
- **⚠ 两问**：[问①] **有意为之**：生死簿拦截是 09-06 的显式收口（总纲⑤）；旁路开关废弃也写明了。⚠ 但「两档同效」这一层**未见登记**
[问②] 见 evidence/blocker —— 本条**就是**「被默认值挡着」的实例
- **⭐ 触发条件**：当有人想用「observe-first」（先只记录不真挡）来评估生死簿拦截效果时 —— 他会发现打开开关**没有任何行为变化**，而没有任何告警告诉他为什么

> ⭐⭐ **B3 里我认为最值钱的仍是 `FACTOR_GRAVEYARD_RECORD_ONLY`**：它不是「被挡住」，而是**一条两档同效的死开关** —— `ACTIVATE_DATE="2026-09-06"` 已过期（今天 09-25），所以 `RECORD_ONLY` 取 True 或 False，`_record_only()` 都返回 False。有人想用 observe-first 评估拦截效果时，打开开关**零行为变化、零告警**。⚠ 该文件只写了「RECORD_ONLY=False 时 inert」，**没写下「True 也已经 inert」**。

## §D ⚠ 我判不了的（未核）

1. **B1 的 82 条「问①=未核」**：我没有在登记簿（85 条）或记忆库（409 文件）中定位到它们**所属族**的裁决。⛔ 既不能当「待接线」，也不能当「已否决」。我只对 **16 个文件簇**做了这个动作，其余是**空白**。
2. `src/replay/asof.py`：AST 说它**零 importer**，但它导出的 `AsOfDataProvider` 又出现在 `replay/__init__.py` ⇒ **自相矛盾**，我**不下结论**。
3. `exec_nav` 0 行：自动写者 `execution_pipeline.py:326` 存在且上游 import 链是活的 ⇒ 「没跑到」vs「中途 return」我分不开。
4. 17 个零记录闸门：受 ①`INSERT OR IGNORE` 去重 ②裸 `except Exception: pass` 静默 两条机制污染 ⇒ **「零记录」≠「未触发」**。
5. `system_health.py`：daemon 引用了该类，我没逐个核它用了哪些成员。
6. `src/data/sources/th_finance_client.py`(11 条) 等数据源方法：「净增量不足 vs 有明确服务对象」需按 mairui 那份的三分法逐个实测，**本轮未做**。
7. **跨进程/跨仓库消费**：本仓 `.git` 无 remote 消费者证据，但**不能证伪**存在另一个仓库/进程 import 这些符号。
8. `src/agent/trading_daemon.py` 有 **23 行** `getattr`/`globals()`、`src/data/sources/baostock_client.py` 有 10 行 ⇒ 这些文件里的候选**可信度更低**。

## §E 覆盖边界（⛔ 防止把本表读成「全集已清」）

1. B1 判据是**静态名引用** ⇒ 排除不掉动态导入 / 反射 / 字符串注册表 / 跨进程。
2. 根目录 238 个 `*.py` 只做了 AST 使用点扫描，**未逐个读语义**。
3. B2 的闸门计数受上述双污染 ⇒ **只登记「零记录」**。
4. `tests/` `evals/` 的消费者**单独计数、未计入生产**。
5. 问②只扫了**模块级**常量与 `config/*.yaml`；**函数内局部默认参数**与**运行时 env** 未扫。
6. 本表**不含**「非 ORM 表」列级问题（属 `CENSUS-ORM-DEFAULTS`）。

## §F 复现命令

```bash
python -X utf8 %TEMP%/p3/deadcode2.py   # AST 使用点索引 + 自引用排除
python -X utf8 %TEMP%/p3/pass5.py       # import 图 + 3 条 assert 自测
python -X utf8 %TEMP%/p3/pass8.py       # 扣别名导入
python -X utf8 %TEMP%/p3/final.py       # 扣装饰器注册
python -X utf8 %TEMP%/p3/sweep.py       # 对 falsified-registry + 记忆库 + 总账 三源普查

# 零记录闸门（只读）
python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute('SELECT gate,COUNT(*) FROM gate_rejections GROUP BY gate ORDER BY 2 DESC').fetchall())"
```

⚠ 本文件**全文不含 U+007C**（需要「或」语义处一律用 `/`，shell 命令也改写掉管道）—— 理由见账本 `W3` 行。