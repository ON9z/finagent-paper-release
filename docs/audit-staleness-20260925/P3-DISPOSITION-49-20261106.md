# W57 判据②：49 条已证伪族的处置件（42 条「记录·不再跟踪」+ 7 条「记录·保留」）

**生成于**：2026-11-06 02:41:09 +0800 · **生成器**：`logs/tmp/_mc4/_w57_disposition49_20261106.py --emit`
**机器可读件**：`docs/audit-staleness-20260925/P3-DISPOSITION-49-20261106.json`

## 0 · 一句话

账本 `W57` 判据② 要求把 **49 条已证伪族**改判为「记录·不再跟踪」。本件逐条落定，
⚠ 但按 **42 + 7** 分两档：**42 条不再跟踪**；**7 条北向族保留在 B 档「有条件活·规避过滤器」**——
依据是**用户 2026-10-06 的裁决 乙**，比「49 条一起改判」更早、更具体，⛔ 不该被一次计数订正覆盖掉。

## 1 · 两档的来源与依据

| 档 | 条数 | 处置 | 依据 |
|---|---:|---|---|
| A 栏·真死 | **42** | `记录·不再跟踪` | `falsified-registry.md` §1 A 栏（真死）逐条命中；用户 2026-11-05 批准本条判据②（经 team-lead 转达） |
| B 栏·有条件活 | **7** | `记录·保留（B 栏：有条件活·规避过滤器）` | 用户 2026-10-06 裁决 乙（账本 W57 格内逐字）：北向 7 条留作 B 档「有条件活·规避过滤器」，⛔ 不随其余条目改判为「记录·不再跟踪」；`falsified-registry.md` B15 逐字：hot_north 作为正向因子已彻底证伪 → 可作拥挤规避（做多时排除被游资+北向追高的股票） |

⚠ **为什么不是一刀切 49**：2026-11-03 的复算判据是**模块路径关键词规则**（路径级代理量），
它能判「符号住在哪个族的模块里」，⛔ **判不了**「这个用法是不是仍有用途」。
北向 7 条的出处正是 `falsified-registry.md` B15 那一行，而 B15 的结论是
**「作为正向因子死了、作为拥挤规避过滤器仍活」**⇒ 把它们并进「不再跟踪」= 把那个仍活的用途一起关掉。

## 2 · 42 条「记录·不再跟踪」

| # | 符号 | 族 | 规则 |
|---:|---|---|---|
| 1 | `src/agent/advanced_framework.py::MultiArmedBandit.select_strategy` | A9 | `src/agent/advanced_framework\.py$` |
| 2 | `src/agent/advanced_framework.py::CoreSatellite.allocate_risk` | A9 | `src/agent/advanced_framework\.py$` |
| 3 | `src/agent/advanced_framework.py::CoreSatellite.filter_for_account` | A9 | `src/agent/advanced_framework\.py$` |
| 4 | `src/agent/advanced_framework.py::MultiArmedBandit.get_stats` | A9 | `src/agent/advanced_framework\.py$` |
| 5 | `src/agent/timing_engine.py::TimingEngine.can_add` | A30 | `src/agent/timing_engine\.py$` |
| 6 | `src/agent/timing_engine.py::TimingEngine.exit_strategy` | A30 | `src/agent/timing_engine\.py$` |
| 7 | `src/agent/timing_engine.py::TimingEngine.record_trade_outcome` | A30 | `src/agent/timing_engine\.py$` |
| 8 | `src/agent/timing_engine.py::TimingEngine.check_full_position` | A30 | `src/agent/timing_engine\.py$` |
| 9 | `src/agent/timing_engine.py::TimingEngine.set_target_achieved` | A30 | `src/agent/timing_engine\.py$` |
| 10 | `src/analysis/chart_math.py::FractalAnalyzer.curvature_at_pivot` | A11 | `src/analysis/chart_math\.py$` |
| 11 | `src/analysis/chart_math.py::TopologicalValidator.pattern_lifetime` | A11 | `src/analysis/chart_math\.py$` |
| 12 | `src/analysis/chart_math.py::TopologicalValidator.filter_by_lifetime` | A11 | `src/analysis/chart_math\.py$` |
| 13 | `src/analysis/chart_math.py::PatternQuality.score_volume` | A11 | `src/analysis/chart_math\.py$` |
| 14 | `src/analysis/chart_math.py::PatternQuality.score_symmetry` | A11 | `src/analysis/chart_math\.py$` |
| 15 | `src/analysis/chart_math.py::PatternQuality.failure_probability` | A11 | `src/analysis/chart_math\.py$` |
| 16 | `src/analysis/chart_math.py::ShuffleValidator.shuffle_test` | A11 | `src/analysis/chart_math\.py$` |
| 17 | `src/analysis/technical.py::compute_ema` | A10 | `src/analysis/technical\.py$` |
| 18 | `src/analysis/technical.py::compute_kdj` | A10 | `src/analysis/technical\.py$` |
| 19 | `src/analysis/technical.py::compute_bollinger` | A10 | `src/analysis/technical\.py$` |
| 20 | `src/analysis/technical.py::compute_volume_indicators` | A10 | `src/analysis/technical\.py$` |
| 21 | `src/analysis/technical.py::get_indicator_summary` | A10 | `src/analysis/technical\.py$` |
| 22 | `src/analysis/technical.py::detect_divergence` | A10 | `src/analysis/technical\.py$` |
| 23 | `src/data/shareholder.py::ShareholderMonitor.batch_check` | A5 | `src/data/shareholder\.py$` |
| 24 | `src/data/shareholder.py::get_shareholder_monitor` | A5 | `src/data/shareholder\.py$` |
| 25 | `src/ml/data_pipeline.py::MLDataPipeline.fetch_all` | A16 | `src/ml/` |
| 26 | `src/ml/data_pipeline.py::MLDataPipeline.load_training_data` | A16 | `src/ml/` |
| 27 | `src/ml/minute_collector.py::MinuteBarCollector.compact_old_data` | A16 | `src/ml/` |
| 28 | `src/ml/minute_collector.py::MinuteBarCollector.build_daily_bars` | A16 | `src/ml/` |
| 29 | `src/ml/minute_collector.py::MinuteBarCollector.get_stats` | A16 | `src/ml/` |
| 30 | `src/ml/trainer.py::FeatureEngineer.compute_time_weights` | A16 | `src/ml/` |
| 31 | `src/ml/trainer.py::ModelTrainer.predict` | A16 | `src/ml/` |
| 32 | `src/ml/trainer.py::TrainingDataPipeline.run_training` | A16 | `src/ml/` |
| 33 | `src/simulation/target_manager.py::TargetManager.quarterly_elastic` | A29 | `src/simulation/target_manager\.py$` |
| 34 | `src/simulation/target_manager.py::TargetManager.check_capability_upgrade` | A29 | `src/simulation/target_manager\.py$` |
| 35 | `src/analysis/fundamental.py::compute_valuation_score` | A3/A8 | `src/analysis/fundamental\.py$` |
| 36 | `src/analysis/fundamental.py::compute_quality_score` | A3/A8 | `src/analysis/fundamental\.py$` |
| 37 | `src/analysis/sector_rotation.py::detect_sector_rotation` | A25 | `src/analysis/sector_rotation\.py$` |
| 38 | `src/analysis/sector_rotation.py::get_sector_momentum_rank` | A25 | `src/analysis/sector_rotation\.py$` |
| 39 | `src/analysis/fundamental.py` | A3/A8 | `src/analysis/fundamental\.py$` |
| 40 | `src/analysis/sector_rotation.py` | A25 | `src/analysis/sector_rotation\.py$` |
| 41 | `src/ml/backtest.py` | A16 | `src/ml/` |
| 42 | `src/agent/composite_definer.py::CompositeDefiner.drop_one_marginal` | A9 | `src/agent/composite_definer\.py$` |

## 3 · 7 条「记录·保留（B 栏）」

| # | 符号 | 族 | 说明 |
|---:|---|---|---|
| 1 | `src/analysis/northbound_analyzer.py::analyze_northbound_stocks` | A19 | 作为正向因子已证伪；作为**拥挤规避过滤器**仍活（B15） |
| 2 | `src/analysis/northbound_analyzer.py::detect_northbound_anomaly` | A19 | 作为正向因子已证伪；作为**拥挤规避过滤器**仍活（B15） |
| 3 | `src/data/northbound_fetcher.py::get_consecutive_inflow_days` | A19 | 作为正向因子已证伪；作为**拥挤规避过滤器**仍活（B15） |
| 4 | `src/data/northbound_fetcher.py::store_northbound_flow` | A19 | 作为正向因子已证伪；作为**拥挤规避过滤器**仍活（B15） |
| 5 | `src/data/market/northbound.py::fetch_northbound_flow` | A19 | 作为正向因子已证伪；作为**拥挤规避过滤器**仍活（B15） |
| 6 | `src/data/market/northbound.py::fetch_northbound_stocks` | A19 | 作为正向因子已证伪；作为**拥挤规避过滤器**仍活（B15） |
| 7 | `src/data/market/northbound.py` | A19 | 作为正向因子已证伪；作为**拥挤规避过滤器**仍活（B15） |

## 4 · 自证（五条不变量；C 是 B 的反面喂靶）

| # | 不变量 | 结果 | 实测 |
|---|---|---|---|
| A | 条数 = 48(普查) + 1(补漏) = 49 | ✅ | `普查已证伪 48 / 补漏 1 / 合计 49` |
| B | 北向 7 条全部落在「保留」桶、其余 42 条在「不再跟踪」桶 | ✅ | `keep=7 no_track=42` |
| C | 反面喂靶：挪 1 条北向项进「不再跟踪」⇒ B 必须变红 | ✅ | `原样=True 污染后=False` |
| D | 49 条各有出处且无重复符号 | ✅ | `unique=49` |
| E | 登记簿 B 栏与 B15 行都存在（引用不是编的） | ✅ | `B栏标题=True B15行=True` |

## 5 · 复跑

```bash
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_w57_disposition49_20261106.py
```

判据：五条不变量全 ✅，且落盘 JSON 的 `counts` = `{total:49, no_track:42, keep_b15:7}`。

## 6 · 边界（照实）

1. ⛔ **不改** `P3-CENSUS.json`（2026-09-25 的历史快照）与 `falsified-registry.md` —— 本件是**派生的处置表**，
   两份原件逐字不动。
2. ⛔ **不改任何代码**：这 42 条仍住在仓库里；「不再跟踪」= 审计/台账层面不再当待接线，
   ⛔ 不是「删掉它们」。⚠ 删除是另一件事，未做、也未裁。
3. ⚠ **A16 那 9 条的理由要写对**：A16 证伪的是「ML 方向预测」，⛔ 不是「分钟线聚合/训练管线 IO」
   这些基础设施本身。处置一样（不再跟踪），但**复活条件**不是「A16 被平反」。
4. ⚠ 本件只覆盖判据②；`W57` 的 ①（93 条族定位）与 ③（61 条三分法）**仍未做** ⇒ 账本行仍开。

