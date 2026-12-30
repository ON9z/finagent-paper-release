# `P3-CENSUS` 跨域继承 31 条的改判与 `trigger` 拆句（2026-10-17 · 用户授权）

> **本件是那次改动在【仓内】的权威记录**（准则 31 的另一面）：被改的 JSON 在
> `logs/tmp_handoff/P3-CENSUS.json` —— **`logs/` 被 `.gitignore` 忽略** ⇒ 只改那份，
> 等于「看着已交付、实则不在库里」。故本件把**改了哪 31 条 · 改成什么 · 原值是什么 · 怎么核的**落进 `docs/`。

## §1 一句话

`P3-CENSUS.json` 的 48 条「已证伪」里，**31 条的对象根本不在被证伪的那个域里**
（计算子 / 摄入 / 存储 / 检验器 / 状态件被按「族死」标死）⇒ 它们的
`verdict_有意不用` 由 `已证伪` 改为 **`无消费者·上游族已死`**，同一句 `trigger`
由「只留族平反、显式排除有人接管」拆成 **「族平反 / 有人接管」两句**。

**A 栏条目的判决一条都没改**（A3/A5/A9/A10/A11/A16/A30/A25/B15… 全部原样）。
改的是**继承**那一层，⛔ 不是判据。

## §2 判据 K（先写死 · 逐字引自 `docs/goal1-negverdict-audit-20261016.md §4.15`）

> 一条 `已证伪` **合法继承** ⟺ **该符号自己产出的量**就是被引 A 栏条目**实测并判死**的那个量。
> ⚠ 两种读法都要求同一件事：①**认识论读法**（「它算出来的东西是假的」）—— 一个计算子/存取器
> 算不出「假命题」；②**政策读法**（「所以别接线」）—— 被引条目的**影响面**若明确保留了某用法，
> 则该用法不在禁令内。

**最强的一条（⛔ 不需要我的判断，被引条目自己就写着）**：`A9` ×
`CoreSatellite.allocate_risk`（`what` 逐字 "Split **risk budget** between core and satellite."），
而 `docs/falsified-registry.md:55` 的**影响面**格逐字：「P0 路线(维度复用→合成)定案为死;
**组合是降噪/风险预算工具不是 alpha 发生器**」 ⇒ **被引条目亲自把「风险预算」列为存活用法**。

## §3 改判的 31 条（`name` / 原 `verdict_出处` / `what` 均为 JSON 逐字）

| # | 符号 | 原 `verdict_出处`（逐字） | `what`（逐字） |
|---|---|---|---|
| 01 | `src/agent/advanced_framework.py::CoreSatellite.allocate_risk` | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） | Split risk budget between core and satellite. |
| 02 | `src/agent/advanced_framework.py::CoreSatellite.filter_for_account` | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） | Filter signals based on account risk profile. |
| 03 | `src/agent/advanced_framework.py::MultiArmedBandit.get_stats` | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） | func MultiArmedBandit.get_stats |
| 04 | `src/agent/advanced_framework.py::MultiArmedBandit.select_strategy` | **A9**「组合/因子族合成不造 α」（4/4 族 net 全 FAIL，3/4 净增量为负） | Select best strategy using UCB formula. |
| 05 | `src/agent/timing_engine.py::TimingEngine.check_full_position` | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） | Full-position rhythm: explorer→cool 1d, validator→cool 3d. |
| 06 | `src/agent/timing_engine.py::TimingEngine.exit_strategy` | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） | Generate exit execution plan based on account profile. |
| 07 | `src/agent/timing_engine.py::TimingEngine.record_trade_outcome` | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） | Track consecutive losses for cooldown triggering. |
| 08 | `src/agent/timing_engine.py::TimingEngine.set_target_achieved` | **A30**「择时防御三路全证伪」（MA200 / 红利 MA200 / 估值择时） | Mark monthly target as achieved → enter protection mode. |
| 09 | `src/analysis/chart_math.py::FractalAnalyzer.curvature_at_pivot` | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） | Second derivative proxy at a pivot point. |
| 10 | `src/analysis/chart_math.py::PatternQuality.score_volume` | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） | Check if breakout volume > 1.5x 20-bar average. |
| 11 | `src/analysis/chart_math.py::ShuffleValidator.shuffle_test` | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） | Shuffle the price series and re-run model. |
| 12 | `src/analysis/chart_math.py::TopologicalValidator.pattern_lifetime` | **A11**「LMW 经典 K 线形态无方向性预测力」（记忆 `finagent-lmw-candlestick-dead`） | Calculate how many timeframes each pattern type survives. |
| 13 | `src/analysis/technical.py::compute_bollinger` | **A10**「7 个纯量价技术因子全部负超额=反转」 | 计算布林带 (Bollinger Bands)。 |
| 14 | `src/analysis/technical.py::compute_ema` | **A10**「7 个纯量价技术因子全部负超额=反转」 | 计算指数移动平均线 (EMA)。 |
| 15 | `src/analysis/technical.py::compute_kdj` | **A10**「7 个纯量价技术因子全部负超额=反转」 | 计算KDJ随机指标 (Stochastic Oscillator)。 |
| 16 | `src/analysis/technical.py::compute_volume_indicators` | **A10**「7 个纯量价技术因子全部负超额=反转」 | 计算成交量指标。 |
| 17 | `src/analysis/technical.py::detect_divergence` | **A10**「7 个纯量价技术因子全部负超额=反转」 | 检测价格与指标之间的背离（改进版：基于局部极值点而非粗糙对半切分）。 |
| 18 | `src/analysis/technical.py::get_indicator_summary` | **A10**「7 个纯量价技术因子全部负超额=反转」 | 获取最近一个交易日所有指标的快照值。 |
| 19 | `src/data/market/northbound.py` | **B15/A19**：游资+北向作为**正向因子已彻底证伪**；`finagent-baostock.md` 逐字「北向（**已死**）」 | 整模块零 importer：src.data.market.northbound |
| 20 | `src/data/market/northbound.py::fetch_northbound_flow` | **B15/A19**：游资+北向作为**正向因子已彻底证伪**；`finagent-baostock.md` 逐字「北向（**已死**）」 | Fetch daily northbound net capital flow and upsert into ``northbound_flow``. |
| 21 | `src/data/market/northbound.py::fetch_northbound_stocks` | **B15/A19**：游资+北向作为**正向因子已彻底证伪**；`finagent-baostock.md` 逐字「北向（**已死**）」 | Fetch top stocks with northbound capital flow for a single date. |
| 22 | `src/data/northbound_fetcher.py::store_northbound_flow` | 同上（北向族） | Store daily northbound flow into market_data DB. |
| 23 | `src/data/shareholder.py::ShareholderMonitor.batch_check` | **A5**「insider_net（股东增减持）彻底证伪」 | Check multiple stocks for risk flags. |
| 24 | `src/data/shareholder.py::get_shareholder_monitor` | **A5**「insider_net（股东增减持）彻底证伪」 | func get_shareholder_monitor |
| 25 | `src/ml/backtest.py` | **A16** | 整模块零 importer：src.ml.backtest |
| 26 | `src/ml/data_pipeline.py::MLDataPipeline.fetch_all` | **A16** | Fetch historical data for all stocks. |
| 27 | `src/ml/data_pipeline.py::MLDataPipeline.load_training_data` | **A16** | Load data from SQLite for ML training. |
| 28 | `src/ml/minute_collector.py::MinuteBarCollector.build_daily_bars` | **A16** + 08-29 分钟模型下线 | Aggregate minute bars into daily OHLCV bars. |
| 29 | `src/ml/minute_collector.py::MinuteBarCollector.compact_old_data` | **A16** + 08-29 分钟模型下线 | Aggregate minute bars older than N days into daily summaries. |
| 30 | `src/ml/minute_collector.py::MinuteBarCollector.get_stats` | **A16** + 08-29 分钟模型下线 | Get collection statistics. |
| 31 | `src/ml/trainer.py::FeatureEngineer.compute_time_weights` | **A16**「ML 方向预测四题面全部证伪」+ 09-03 日线下线（`DAILY_MODEL_ENABLED=False`） | Dynamic time decay: recent data weight=1.0, 1-month=0.5, 3-month=0.2. |

## §4 改了什么（逐字段）

每条只动 **5 个字段**（其余字段一个字节不改，见 §6 的漂移检查）：

| 字段 | 改后 | 说明 |
|---|---|---|
| `verdict_有意不用` | `无消费者·上游族已死` | 原 `已证伪` |
| `verdict_前值`（**新增**） | `已证伪` | ⭐ 原值留档：谁要复核「原来是怎么标的」不必去翻备份 |
| `trigger` | 拆成「**族被平反** / **有人接管**」两句（见下） | 原句只留「族被平反」并显式排除「有人来接它」 |
| `trigger_前值`（**新增**） | 原逐字触发句 | 同上 |
| `trigger_provenance` | 原值 + `+20261017-split` | 标记这条 provenance 已被 2026-10-17 的拆句改写 |

**新 `trigger` 逐字**（31 条同一句）：

> 触发条件 = **族被平反**（需新证据推翻对应 A 栏条目）**或** **有人接管**（出现消费者/接线，
> 且其用途落在该 A 栏条目**影响面保留**的用法之内）。⚠ 2026-10-17 拆句：本条对象**不在**
> 被证伪的那个域里（判据与逐条表见 `docs/marathon/_audit-20261017/P3-CENSUS-cross-domain-31.md`）
> ——原句只留「族被平反」并**显式排除**「有人接管」，对跨域条目那是最便宜的复开路径被写死，已订正。

**原 `trigger` 逐字**（48 条原本同值，已存入 `trigger_前值`）：

> ⛔ **不要为它设计触发条件** —— 该族已被证伪（见 verdict_出处）。触发条件 = **族被平反**（需新证据推翻对应 A 栏条目），而非「有人来接它」

## §5 没动的（⛔ 别把本件读成「48 条全改」）

- **17 条保持「已证伪」** = `§4.15` 的 **9 条在域**（`ModelTrainer.predict` · `TargetManager.*` ×2 ·
  `compute_valuation_score`/`compute_quality_score` · `detect_sector_rotation`/`get_sector_momentum_rank` ·
  `fundamental.py`/`sector_rotation.py` 整模块）+ **8 条可辩**（`can_add` · `filter_by_lifetime` ·
  `score_symmetry` · `failure_probability` · `analyze_northbound_stocks` · `detect_northbound_anomaly` ·
  `get_consecutive_inflow_days` · `run_training`）。⚠ **可辩 ≠ 已证伪成立**，本笔**不下结论**。
- **其余 175 条**（未核 93 · 非信号族·证伪判据不适用 61 · 待核·倾向已证伪 6 · 已知设计 4 ·
  无 `verdict_有意不用` 键的 7 · 带 `Q1:` 前缀的 4）**一个字节未动**。
- **A 栏条目（`docs/falsified-registry.md`）本身未动。**

## §6 怎么核的（可复跑）

```bash
# ① 改动前的备份（改前唯一一次 `cp`，sha256 = e60923c9…aa2fc）
ls -l logs/tmp/_p3census/P3-CENSUS.before.json
# ② 现件
sha256sum logs/tmp_handoff/P3-CENSUS.json    # = 94555a2e…d33dd3
# ③ 计数：31 / 17 分界（读现件）
python -X utf8 -c "import json,collections;d=json.load(open('logs/tmp_handoff/P3-CENSUS.json',encoding='utf-8'));print(collections.Counter(r.get('verdict_有意不用') for r in d))"
```

**读回核（基准取自【改动前】那一刻的备份，⛔ 不取自改后的对象）** —— 实测输出：

- `verdict changed: 31` · `trigger changed: 31`（两者**同一集合**，且 = §3 的 31 条）
- 新增 `verdict_前值` = **31** 条 · 新增 `trigger_前值` = **31** 条
- **预期外字段漂移 = 0**（逐字段比对 `back` vs `now`；`trigger_provenance` 只多 `+20261017-split` 后缀）
- `verdict` 计数：`已证伪 48 → 17` · `无消费者·上游族已死 0 → 31` · 其余桶**逐一相等**

⚠ **射程**：`P3-CENSUS.json` 在 `src/ scripts/ tests/` **零消费者** ⇒ 本笔**活影响 = 0**，全部落在记录面。
⚠ **传导未核**：`w57-disposition-20261006.md:207-254` 与 `OPEN-111-TERMINAL-STATE-20261006.md` 等件
引用了同一批 48 条，**它们是否也继承了这 31 条的旧标签 —— 未核**（⛔ 不推断；本笔未改那些件）。
