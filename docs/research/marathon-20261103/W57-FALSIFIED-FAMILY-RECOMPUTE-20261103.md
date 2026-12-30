# W57 独立复算：「48 条属已证伪族」正向 48/48 成立；反向**确认漏归 1 条** ⇒ 实为 **49**（2026-11-03）

> 生成器：`logs/tmp/_mc4/_w57_recompute48_20261103.py --emit`（零 API · 零 GPU · 只读）。
> 族清单现读 `docs/falsified-registry.md` §1 A 栏（解析出 **40** 条）；⛔ 不用普查自己的 `verdict_出处`。
> 归属判据 = **模块路径关键词规则**（见脚本 `RULES`，每条都带出处）⇒ 路径级**代理量**，⛔ 不判语义。

## 1 · 正向：那 48 条落不落在 A 栏

| # | 符号 | 命中族 | 判据 | 在 A 栏？ |
|---:|---|---|---|---|
| 1 | `src/agent/advanced_framework.py::MultiArmedBandit.select_strategy` | A9 | `src/agent/advanced_framework\.py$` | ✅ 在 A 栏 |
| 2 | `src/agent/advanced_framework.py::CoreSatellite.allocate_risk` | A9 | `src/agent/advanced_framework\.py$` | ✅ 在 A 栏 |
| 3 | `src/agent/advanced_framework.py::CoreSatellite.filter_for_account` | A9 | `src/agent/advanced_framework\.py$` | ✅ 在 A 栏 |
| 4 | `src/agent/advanced_framework.py::MultiArmedBandit.get_stats` | A9 | `src/agent/advanced_framework\.py$` | ✅ 在 A 栏 |
| 5 | `src/agent/timing_engine.py::TimingEngine.can_add` | A30 | `src/agent/timing_engine\.py$` | ✅ 在 A 栏 |
| 6 | `src/agent/timing_engine.py::TimingEngine.exit_strategy` | A30 | `src/agent/timing_engine\.py$` | ✅ 在 A 栏 |
| 7 | `src/agent/timing_engine.py::TimingEngine.record_trade_outcome` | A30 | `src/agent/timing_engine\.py$` | ✅ 在 A 栏 |
| 8 | `src/agent/timing_engine.py::TimingEngine.check_full_position` | A30 | `src/agent/timing_engine\.py$` | ✅ 在 A 栏 |
| 9 | `src/agent/timing_engine.py::TimingEngine.set_target_achieved` | A30 | `src/agent/timing_engine\.py$` | ✅ 在 A 栏 |
| 10 | `src/analysis/chart_math.py::FractalAnalyzer.curvature_at_pivot` | A11 | `src/analysis/chart_math\.py$` | ✅ 在 A 栏 |
| 11 | `src/analysis/chart_math.py::TopologicalValidator.pattern_lifetime` | A11 | `src/analysis/chart_math\.py$` | ✅ 在 A 栏 |
| 12 | `src/analysis/chart_math.py::TopologicalValidator.filter_by_lifetime` | A11 | `src/analysis/chart_math\.py$` | ✅ 在 A 栏 |
| 13 | `src/analysis/chart_math.py::PatternQuality.score_volume` | A11 | `src/analysis/chart_math\.py$` | ✅ 在 A 栏 |
| 14 | `src/analysis/chart_math.py::PatternQuality.score_symmetry` | A11 | `src/analysis/chart_math\.py$` | ✅ 在 A 栏 |
| 15 | `src/analysis/chart_math.py::PatternQuality.failure_probability` | A11 | `src/analysis/chart_math\.py$` | ✅ 在 A 栏 |
| 16 | `src/analysis/chart_math.py::ShuffleValidator.shuffle_test` | A11 | `src/analysis/chart_math\.py$` | ✅ 在 A 栏 |
| 17 | `src/analysis/northbound_analyzer.py::analyze_northbound_stocks` | A19 | `src/(analysis/|data/).*northbound` | ✅ 在 A 栏 |
| 18 | `src/analysis/northbound_analyzer.py::detect_northbound_anomaly` | A19 | `src/(analysis/|data/).*northbound` | ✅ 在 A 栏 |
| 19 | `src/analysis/technical.py::compute_ema` | A10 | `src/analysis/technical\.py$` | ✅ 在 A 栏 |
| 20 | `src/analysis/technical.py::compute_kdj` | A10 | `src/analysis/technical\.py$` | ✅ 在 A 栏 |
| 21 | `src/analysis/technical.py::compute_bollinger` | A10 | `src/analysis/technical\.py$` | ✅ 在 A 栏 |
| 22 | `src/analysis/technical.py::compute_volume_indicators` | A10 | `src/analysis/technical\.py$` | ✅ 在 A 栏 |
| 23 | `src/analysis/technical.py::get_indicator_summary` | A10 | `src/analysis/technical\.py$` | ✅ 在 A 栏 |
| 24 | `src/analysis/technical.py::detect_divergence` | A10 | `src/analysis/technical\.py$` | ✅ 在 A 栏 |
| 25 | `src/data/northbound_fetcher.py::get_consecutive_inflow_days` | A19 | `src/(analysis/|data/).*northbound` | ✅ 在 A 栏 |
| 26 | `src/data/northbound_fetcher.py::store_northbound_flow` | A19 | `src/(analysis/|data/).*northbound` | ✅ 在 A 栏 |
| 27 | `src/data/shareholder.py::ShareholderMonitor.batch_check` | A5 | `src/data/shareholder\.py$` | ✅ 在 A 栏 |
| 28 | `src/data/shareholder.py::get_shareholder_monitor` | A5 | `src/data/shareholder\.py$` | ✅ 在 A 栏 |
| 29 | `src/ml/data_pipeline.py::MLDataPipeline.fetch_all` | A16 | `src/ml/` | ✅ 在 A 栏 |
| 30 | `src/ml/data_pipeline.py::MLDataPipeline.load_training_data` | A16 | `src/ml/` | ✅ 在 A 栏 |
| 31 | `src/ml/minute_collector.py::MinuteBarCollector.compact_old_data` | A16 | `src/ml/` | ✅ 在 A 栏 |
| 32 | `src/ml/minute_collector.py::MinuteBarCollector.build_daily_bars` | A16 | `src/ml/` | ✅ 在 A 栏 |
| 33 | `src/ml/minute_collector.py::MinuteBarCollector.get_stats` | A16 | `src/ml/` | ✅ 在 A 栏 |
| 34 | `src/ml/trainer.py::FeatureEngineer.compute_time_weights` | A16 | `src/ml/` | ✅ 在 A 栏 |
| 35 | `src/ml/trainer.py::ModelTrainer.predict` | A16 | `src/ml/` | ✅ 在 A 栏 |
| 36 | `src/ml/trainer.py::TrainingDataPipeline.run_training` | A16 | `src/ml/` | ✅ 在 A 栏 |
| 37 | `src/simulation/target_manager.py::TargetManager.quarterly_elastic` | A29 | `src/simulation/target_manager\.py$` | ✅ 在 A 栏 |
| 38 | `src/simulation/target_manager.py::TargetManager.check_capability_upgrade` | A29 | `src/simulation/target_manager\.py$` | ✅ 在 A 栏 |
| 39 | `src/analysis/fundamental.py::compute_valuation_score` | A3/A8 | `src/analysis/fundamental\.py$` | ✅ 在 A 栏 |
| 40 | `src/analysis/fundamental.py::compute_quality_score` | A3/A8 | `src/analysis/fundamental\.py$` | ✅ 在 A 栏 |
| 41 | `src/analysis/sector_rotation.py::detect_sector_rotation` | A25 | `src/analysis/sector_rotation\.py$` | ✅ 在 A 栏 |
| 42 | `src/analysis/sector_rotation.py::get_sector_momentum_rank` | A25 | `src/analysis/sector_rotation\.py$` | ✅ 在 A 栏 |
| 43 | `src/data/market/northbound.py::fetch_northbound_flow` | A19 | `src/(analysis/|data/).*northbound` | ✅ 在 A 栏 |
| 44 | `src/data/market/northbound.py::fetch_northbound_stocks` | A19 | `src/(analysis/|data/).*northbound` | ✅ 在 A 栏 |
| 45 | `src/analysis/fundamental.py` | A3/A8 | `src/analysis/fundamental\.py$` | ✅ 在 A 栏 |
| 46 | `src/analysis/sector_rotation.py` | A25 | `src/analysis/sector_rotation\.py$` | ✅ 在 A 栏 |
| 47 | `src/data/market/northbound.py` | A19 | `src/(analysis/|data/).*northbound` | ✅ 在 A 栏 |
| 48 | `src/ml/backtest.py` | A16 | `src/ml/` | ✅ 在 A 栏 |

✅ **48/48 全部落在 A 栏（真死）** ⇒ 普查的判词**方向成立**。

## 2 · ⚠ 但这 48 条里有一个**必须拆开的区别**

- **族本身被证伪**（39 条）：A3/A5/A8/A9/A10/A11/A19/A25/A29/A30 —— 换谁来接都不会有 α。
- **只是消费者族死了**（9 条，全在 `src/ml/`）：A16 证伪的是「ML 方向预测」，**不是**「分钟线聚合」「训练管线的 IO」这些基础设施。
  ⇒ 它们的复活条件**不是**「A16 被平反」，而是「有人重新需要一个 ML 训练管线」。
  ⚠ 结论（处置）**一样**：⛔ 不当待接线。⭐ 但**理由**必须写对 —— 写错会让下一个人以为「ML 复活就能接」。

## 3 · 反向夹逼：同一套规则扫 93 未核 + 6 待核

⚠ 下面 **3 条**用**同一套规则**也命中 A 栏族，而普查把它们放在「未核/待核」：

| # | 普查判词 | 符号 | 命中族 | 逐条裁决 | 依据 |
|---:|---|---|---|---|---|
| 1 | 未核 | `src/agent/composite_definer.py::CompositeDefiner.drop_one_marginal` | A9 | **✅ 归入 A9** | `what` = 「组合里每个分量的『去掉它』**边际贡献**」—— 这正是 A9 用来判死的那个量（原结论逐字：『3/4 净增量为负』）⇒ 同一族、同一判据对象 |
| 2 | 未核 | `src/data/fundamentals.py::FundamentalFetcher.get_batch_fundamentals` | A2/A3 | **⛔ 不归本族** | `what` = 「Fetch fundamentals for multiple stocks」= **数据获取**，⛔ 不是基本面**因子**。A2/A3 证伪的是因子族；按普查自己的三分法它属「数据接入/存储/展示件 ⇒ 证伪判据不适用」那一桶 |
| 3 | 未核 | `src/data/fundamentals.py::get_fundamental_fetcher` | A2/A3 | **⛔ 不归本族** | 同上：取 fetcher 单例的工厂函数，属数据接入层 |

⭐ **裁决结果**：归入 **1** 条 · 不归本族 **2** 条 ⇒ 本族的条数是 **49**（普查写 48）。

⚠ 那个「不归本族」的裁决**不是**在替普查开脱：它落在普查自己的三分法里（`verdict_有意不用` 的 `非信号族·证伪判据不适用` 那一桶，61 条）⇒ ⛔ 也不该被当成「待接线」。

⛔ **这条 +1 的作用域**：它只说明普查漏归了 **1 个符号**，⛔ 不改 A9 的结论、⛔ 不改任何代码。

## 4 · 与账本原话的对账

账本 `W57` 2026-09-26 追加的原话：「我只复算了**计数**，⛔ 没有**逐条核**那 48 条是不是真的属于已证伪族 —— 那个仍是**未核**。」

本件：
- ✅ **逐条核了**（48 行逐条给族 + 判据），**48/48 落在 A 栏**。
- ✅ 顺带**双向**做了一次：**3 条候选**落在同一批族里而普查未归 ⇒ 读代码后**确认归入 1 条、驳回 2 条**。
- ⭐ **因此该族的条数 = 49**（48 + 1），⛔ 而不是 48。⚠ 普查的 48 **不是错的**，是**漏了一条**。
- ⚠ 仍然**未核**的：其余 90 条「未核」+ 6 条「待核·倾向已证伪」的族归属 —— 本件的规则**只覆盖** A 栏点名过的 9 个模块名，⛔ 不等于那 90 条都无关（准则 24：规则覆盖不到 ≠ 不存在）。

## 5 · 复算

```
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
    logs/tmp/_mc4/_w57_recompute48_20261103.py
```
