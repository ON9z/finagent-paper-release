# 因子系统架构（详细版 · 2026-09-18）

> 用途：**为「深挖因子」提供完整导航** —— 缺陷 / 漏洞 / 优化 / 提升 / 干预 / 学习 / 进化 分别落在哪一层、动哪里。
> 方法：Explore 分身读 14 模块（~500KB）+ 主线逐条抽验。
> **可靠性标注**：✅ 主线已核实 · ⚠ **分身报称、未抽验**（引用前先核）

---

# 第一部分 · 分层架构（8 层 + 2 个横切）

```
┌─ 横切 A：配置层 ────────────────────────────────────────────────────────┐
│  docs/observation-tracker-config.json   12 个观察 key 的事实源            │
│  docs/effective-factor-wiring.json      wired 因子(09-07 冻结快照)        │
│  docs/factor-resurrection-registry.json 死因分类簿                        │
│  docs/factor-environment-map.json       环境分解产物                      │
│  ⚠ 与代码内硬编码并存: DZ_DEFAULTS / MECHANISM_FAMILY / DEAD_BUY_SOURCES  │
└──────────────────────────────────────────────────────────────────────────┘
┌─ 横切 B：数据源层(src/data/**) ─────────────────────────────────────────┐
│  stock_daily_qfq(11.4M) · stock_daily · dragon_tiger_seat · block_trades  │
│  money_flow_daily · analyst_rating · fundamental_indicators · holder_number│
│  valuation_baostock_hist · itick_daily · index_daily · minute_bars.db     │
│  ⚠ 本图不展开（另有 daily-source-pull-plan.md）                           │
└──────────────────────────────────────────────────────────────────────────┘

L0a 生成   factor_generator.py (23.7KB)
           入口: FactorGenerator.generate() :381
           产物: generated_factors/generation_audit.jsonl(:312,:366)
                 rejected/<sha>.py(:370) · survived/<name>_<ts>.json(:374) · df.parquet(:327)
           消费者: **只有人**（scripts/run_factor_generation.py:57「人审入口」）
           闸门: novelty():191 (|spearman| vs 28 因子, 子采样 100k)
                 NOVELTY_HARD=0.95 :35 · NOVELTY_GRAY=0.80 :36
                 NAN_RATIO_MAX=0.99 :37 · ast_scan_*:92/:119（A1-A5 抗作弊）
           ⚠ 沙箱子进程 TIMEOUT_S=120 :34

L0b 研究员  factor_researcher.py (42.6KB) ← **唯一的 LLM alpha 杠杆**
           入口: run():559 → propose():497
           产物: **factor_hypotheses 表**(SCHEMA :63)  状态枚举 pending/approved/rejected :72
           消费者: report():645 · dead_factors():750 · scripts/run_factor_evolution_weekly.py:16
           闸门: validate():180 · _screening():266
                 NOVELTY_CORR_THRESHOLD=0.95 :46 ✅**确认被使用**(:318/:324)
                 MIN_HORIZON=3 :58（次日方向已证伪）
                 _screening 做**两类**: 结构级(重复提交/horizon cherry-pick/方向翻转/组合重提)
                                       + 相关系数 |r|>=0.95
           ⚠ **_screening 比 generator.novelty() 多做了结构级检查** ⇒ 两者**不是同一量**

───────────── ❌ 断点 D1：L0a 与 L0b **不连通** ─────────────
  scripts/run_factor_generation.py:59 明文「**手动**接入 factor_hypotheses(那是 P3 人审动作)」
  scripts/migrate_357_bridge.py = **一次性**搬运(硬编码路径 :32/:33, **无幂等标记**)
  ⇒ generator 的 survived/ 与 researcher 的 factor_hypotheses **无程序化桥**

L1 库      factor_library.py (55.6KB)
           入口: FACTORS :378（**33 条**, 代码内 dict）
                 单因子字段: name/direction/horizon/overlay/compute/inputs/params/unit/available_since
                 方向单一事实源: FACTOR_DIRECTION :723（有自检 check_direction_complete():752）
                 计算总入口: compute_factor():873 · compute_all_factors():944
           ✅ 可用性起点: 25 条 2016-01 · 6 条 2016-04 · 2 条 2025-08
           ✅ **`src/analysis/factor_library.py` 不存在**（无同名双胞胎）

L1 登记    factor_registry.py (18.8KB)
           入口: register():152 / seed():235（**唯一调用方是 CLI :348**）
           产物: factor_registry + factor_interventions 表(:114 SCHEMA)
           四态: live/observing/wired/dead :34-38  · DEAD_EVIDENCE :55-100（28 条）
           ⚠ **D2: 新增因子必须手工 `seed`**（09-16 实锤 dead 数 28 vs 23 失真）

───────────── ❌ 断点 D3：L3 判决 → L1 登记 **无映射** ─────────────
  回测产 PASS/FAIL/**NARROW**，登记簿用 live/observing/wired/dead
  ⇒ **NARROW 从未落库**（backlog #33）

L2 数据    factor_backtester.py:357 _load_qfq()
           产物: 进程内 DataFrame（_data():1014 **实例级**缓存）
           源: stock_daily_qfq(13列) + stock_daily(close_nom) + valuation_baostock_hist
               + dragon_tiger_seat + block_trades + money_flow_daily + insider_trades.db(attach)
               + fundamental_indicators + analyst_rating + holder_number + stocks.industry_sw_l1
           ✅ 送转断点守卫 :364-378（|ret|>30% 置 NaN）

L3 回测    入口: backtest():1316 / backtest_generated():1347 / backtest_composite():1375
           骨架: _backtest_series():1041 → 汇总 _summarize_rows():1248 → 判决 _verdict():854
           产物: **内存 dict**（_finalize():1275 组装）—— **不落盘**；持久化全靠调用方
           ⚠ **同一份判决两个消费者两种 schema**（researcher 塞 metrics JSON / generator 塞 jsonl）
           ✅ 判决是**纯函数、无副作用**

L4 调参     param_tuner.py (36KB)
           入口: run():668 → tune():450 / greedy_stack():525 / coord_descent():623
           产物: scripts/_rawseries_{f}_{dir}_h{h}_r{recipe}.npz :176
           ⚠ 缓存**只存净值序列，不存因子值** ⇒ 每次 refresh 重算

L5 观察     factor_pnl_tracker.py (28.9KB)
           入口: rebuild():156 / status():208 / deadzone():408 / deadzone_env():513
           产物: observation_factor_pnl(:112) / _deadzone_state(:300) / _deadzone_env_state(:484)
                 + docs/observation-deadzone-deaths.json(:289)
           配置: docs/observation-tracker-config.json（12 key）
           ✅ **12 个 key**（已实测落库）:
              analyst_upside:h20 · dt_inst_net:{h10,h20,h60} · dt_inst_net:ma_filter:{h10,h20,h60}
              · dt_inst_net:ma_filter_kelly:h20 · insider_net:h20 · size:h20
              · smart_analyst:h20 · smart_analyst:ma_filter:h20
           ✅ 只 **4 条带 expected** ⇒ 死区只对 4 条生效
           ✅ 死区参数 **DZ_DEFAULTS(:291) 硬编码**，JSON **无 deadzone 键**（与「单一事实源」声明矛盾）
              floor=0.10 · k_exit=2.5 · k_reenter=1.0 · min_bets=20 · k_confirm=2
           状态机: _transition():346-376（OBSERVING/ON_TRACK/DRIFTING/BROKEN）

L6 环境     factor_env_map.py (28.3KB) + regime_invariance.py + environment_encoder.py
           入口: run():117 / panel():195 / secular():402
           产物: docs/factor-environment-map.json(:38) + .md(:39)
           ✅ **5 条轴** regime_invariance.ENV_AXES:247 = trend/drawdown/volatility/breadth/leverage
              trend=MA200 shift(1) · drawdown=250d峰回撤 · volatility=60d年化(扩展三分位)
              breadth=上涨家数比(← src/analysis/market_breadth.py) · leverage=融资余额/总市值
           ⚠ **注释通篇写「4 干预轴」**（leverage 是后加的，注释未同步）
           ⚠ record-only, **不 gate**（:9 明写）

L7 约束/审判 constraint.py(15KB) + constraint_judge.py(41.1KB) + constraint_robustness.py(13KB)
             + constraint_experience.py(16.1KB)
           入口: build_registry():122（12 干预 + 6 静态）· judge():462（六关）
                 robustness():190（四层）· survival_summary():191
           产物: constraint_trials.json(:55) / constraint_approval_log.json(:220)
                 / constraint_preregistration.json(:246) / docs/observation-experience.json(:36)
           ✅ **六关审判里第四关恒 PASS**（_gate4_pbo:388/:390 两处 pass:True）
           ✅ **P1: _UTIL_TOL=0.02 当收益容差用**（:60 注释自认是 sharpe 容差；:342 用在 net_f 上）
              ⇒ net_f 是**每期**均值(**实测中位 0.00433**) ⇒ 容差是它的 **约 4.6 倍** ⇒ **对 30/32 因子实质恒真** ⇒ 关 2 对 94% 因子形同虚设

L8 执行     factor_graveyard.py(5.3KB) ← trading_daemon.py:1140
           入口: block_dead_buys():74
           ✅ **DEAD_BUY_SOURCES 硬编码 6 源名**(:44): momentum/anomaly/chart_math/ml_minute/ml_daily/ml_model
           ✅ **不读 factor_registry / observation_deadzone_state**
           ✅ **定性: 设计如此** —— observation-tracker-config.json `isolation_rule` 明文
              「本配置是观察层日频追踪规格, 不是实盘接线…**与执行轨完全隔离**」
```

---

# 第二部分 · 33 因子 × 数据依赖（⚠ 来自分身，未逐条抽验）

| 源表 / 加载处 | 提供的列 | 消费因子 |
|---|---|---|
| **stock_daily_qfq** `_load_qfq:358-361` | close, open, high, low, pre_close, change_pct, turnover, volume, amount, total_mv, circ_mv, pe_ttm, pb | ret, rel_ret, sector_ret, sector_rel_ret, turnover_avg, turnover_zscore, vol_ratio, close_pos, ret_vol, gap, pe_ttm, pb, size, dt_inst_net, block_inst_net, smart_analyst |
| stock_daily `:381` | close_nom | analyst_upside |
| valuation_baostock_hist `:386` | ps_ttm, pcf_ncf | ps_ttm, pcf_ncf |
| dragon_tiger_seat `:392` | inst_net | dt_inst_net, smart_analyst |
| block_trades `:403-422` | block_wp, block_amt, block_inst_net | block_premium, block_inst_net |
| money_flow_daily `:425` | main_net, super_large, large | main_net_flow, super_large_flow, moneyflow_surge |
| insider_trades.db(attach) `:435-448` | insider_net | insider_net |
| fundamental_indicators `:454` | roe_avg, roa, net_margin, revenue_growth, profit_growth, debt_to_asset | roe, roa, net_margin, revenue_growth, profit_growth, debt_to_asset |
| analyst_rating `:472` | analyst_score, analyst_tp, upgrade | analyst_rating, analyst_upside, rating_upgrade, smart_analyst |
| holder_number `:504` | holder_change | holder_change |
| **stocks.industry_sw_l1** `_load_industry:541` | industry | sector_ret, sector_rel_ret |

**共享输入**：`close`×6 · `amount`×3 · `inst_net`×2 · `main_net`×2 · `analyst_score`×2 · `turnover`×2 · `industry`×2

**⚠ R1 重复计算**：`_ret()` 被 **5 个因子函数各自重算**（`_rel_ret:62`/`_sector_ret:72`/`_sector_rel_ret:86`/`_ret_vol:129`）；
`compute_all_factors():944` 全量跑 33 因子被 **4 处调用**（`factor_units.audit:138`/`factor_generator.generate:390`/
`FactorBacktester.default_factor_frame:1442`/`factor_corr_pairs:954`）

---

# 第三部分 · 11 闸门（`_verdict():854-972`）—— ✅ 全部**硬否决**

| # | 行 | 闸门 | 判据 |
|---|---|---|---|
| 1 | :877 | test 超额>0 且 \|t\|>=2 | `te_ex>0 and abs(te_t)>=2` |
| 2 | :882 | **净**超额 t>=2 | `te_net>0 and te_net_t>=2`（动态成本后）|
| 3 | :885 | train/test 同号 | `sign(te_ex)==sign(tr_ex)` |
| 4 | :888 | 子区间符号一致>=0.75 | `_stability():k=4` 分块 |
| 5 | :890 | 置换 p<0.05 | `N_PERM=1000`, `PERM_SEED=20260911`, 门槛 `PERM_T_THRESHOLD=1.5` |
| 6 | :893 | vs 最强单分量有增量 | **仅组合路径**（`vs is not None`）|
| 7 | :900 | DSR>=0.95 | `DSR_N_TRIALS=33`(:150), `_DSR_MIN_PROB=0.95`(:132) |
| 8 | :903 | 覆盖>=20% | `COVERAGE_MIN=0.20`(:81) |
| 9 | :906 | 缺失机制随机 | `_missing_mechanism_ok():718` |
| 10 | :909 | 数据契约 | `_data_contract():808` |
| 11 | :913 | 容量闸门 | `CAPACITY_MIN_AMOUNT=1.0e7`(:109) |

**关键常量**：
```
SPLIT_TRAIN = 0.50 (:100)   SPLIT_TUNE = 0.70 (:101)    ← 单一事实源
别名链: param_tuner:156-157 → fb.*  ·  constraint_judge:64 `_SPLIT_FRAC = pt.SPLIT_TUNE`
       ·  constraint_robustness:204 复用 cj._SPLIT_FRAC
ROUNDTRIP_COST=0.0015(:60) · STAMP_DUTY_CUTOFF="2023-08-28"(:71) · BASE_COST=0.001(:72)
BASE_COST_PRE=0.0015(:73) · ILLIQ_COST=0.001(:74) · COST_CAP=0.0075(:75)
DEFAULT_NEUTRALIZE="sector,size"(:113)  ← **全部 33 因子都做市值中性化**（关键！）
```

**⚠ 已知问题**：
- **docstring(:857-867) 列 10 条，代码 11 条**；第 2 条描述的是旧口径（「>ROUNDTRIP_COST」），容量闸门**根本没进 docstring**
- **gate 6 只在组合路径存在** ⇒ 单因子实为 **10 道**硬闸
- **缓存键 `_recipe_suffix():138` 只哈希 5 个常量**，**漏 `BASE_COST_PRE` + `STAMP_DUTY_CUTOFF`**（#107）
- **`(0.50,0.70)` 这 20% tune 段无任何消费者** ⇒ 「三段切分」**实为两段**（并入 #22）

---

# 第四部分 · 按**行动类型**分类（你要的「缺陷/漏洞/优化/提升/干预/学习/进化」）

## A. 缺陷（Defect）—— 已确认，需修

| 优先 | 项 | 落点 | 影响 |
|---|---|---|---|
| **P0** | **#148 P5 行业无 PIT** | `_load_industry:541` | **动摇 `sector_*` DEAD 结论** |
| **P0** | #149 `_UTIL_TOL` 单位错 | `constraint_judge:60/:342` | 关 2 对 94% 因子形同虚设 |
| **P1** | #152 死因子三处不一致 | registry / graveyard / resurrection | 「哪些死了」不可靠 |
| **P1** | #151 `MECHANISM_FAMILY` 静默缺失 | `factor_env_map:47-58` | 缺 `holder_change` 不报警 |
| **P1** | #150 纯标志无超时 | `web_server:1317/:1321` | 卡 True 则观察层永不更新 |
| **P2** | #107 缓存键漏常数 | `param_tuner:138` | 改成本后读 stale npz |
| **P2** | P6 `_verdict` docstring 过时 | `:857-867` | **假事实源** |
| **P2** | P4 `factor_trial_count.json` 僵尸 | `:1330/:1360` | dead code 仍在 I/O |

## B. 漏洞（Gap）—— 结构缺失

| 项 | 说明 |
|---|---|
| **D1** | L0a↔L0b **无程序化桥**（generator 的 survived/ 与 researcher 的表不连通）|
| **D2** | L1 库↔登记 **无自动同步**（须手工 `seed`）|
| **D3** | L3 判决 `NARROW` **无映射进 registry** |
| **D4** | L5 观察→L8 执行 **无桥**（设计如此，但闭环缺口成立）|
| **D5** | L0 挖掘 → **无作用对象**（33 因子全已证伪，`live=0`）|
| **R4** | 死区参数**硬编码** vs 配置层「单一事实源」声明 |
| **R5** | wired 因子**两处登记**（`factor_registry:246` + `effective-factor-wiring.json`）|

## C. 优化（Optimization）

| 项 | 收益 |
|---|---|
| **R1** `_ret` 5 倍重算 + `compute_all_factors` 4 处调用 | 挖因子要**大批量回测**，当前单因子成本高 |
| **npz 只缓存净值不缓存因子值** | 每次 refresh 重算因子值 |
| `FactorBacktester._data()` 是**实例级**缓存 ⇒ 每次 `_backtest_factor` 新建实例就重载 11M 行（记忆 `finagent-factorpnl-rebuild-oom-fix` 相关；**改动前须先测 RSS 峰值**）|

## D. 提升（Enhancement）

| 项 | 说明 |
|---|---|
| `_verdict` docstring 与代码同步 | 它是 LLM/人审读判决的**第一入口** |
| 5 轴 vs 注释「4 轴」同步 | 或补第 6 轴 |
| `(0.50,0.70)` tune 段接消费者 | 或明确废弃并改称两段 |
| `MECHANISM_FAMILY` 补 `holder_change` + **加缺失告警**（对齐 `direction_defaulted` 的做法）|

## E. 干预（Intervention）—— 现有能力

```
param_tuner.INTERVENTIONS :53-82  → **12 个干预**, dim 覆盖 market(trend/drawdown/volatility) + own
constraint.Constraint.axis :80    → 只允许 trend/drawdown/volatility/breadth/own
                                    ⚠ **leverage 轴没有对应约束**
观察层叠加: dt_inst_net 的 ma_filter / ma_filter_kelly（`docs/observation-tracker-config.json`）
```

## F. 学习（Learning）

```
L0b factor_researcher（LLM 研究员化）: propose → backtest → review 闭环
  抗作弊 A1-A5 闸门 · DEAD_CONCLUSIONS 黑名单(:49-55)喂给 LLM · MIN_HORIZON=3
L7 constraint_experience: survival_summary():191 → docs/observation-experience.json
  （Beta 先验 + 遗忘；record-only，**非 gate**）
attribution_stats / weakness_ranking_history ← src/agent/attribution.py（**幂等 DELETE+INSERT**）
  ⚠ **全量 12 天 × 16 行/天 ≈ 204 行**；id 空间 130..629 有 296 空洞（批量重算指纹）
```

## G. 进化（Evolution）

```
三件套（记忆 finagent-factor-evolution-4items）:
  gate11 容量闸门 · 登记簿 · 中性化默认 · ledger
weekly: scripts/run_factor_evolution_weekly.py（**四步 report-only, 人手动跑, 不自动 promote**）
坟场+复活: factor_graveyard(执行层硬拦) / factor_resurrection_registry(6 类死因, 4 类可复活)
  ⚠ **两者不互通**，且与 factor_registry.DEAD_EVIDENCE 构成**三份无同步的死亡记录**
```

---

# 第五部分 · 深挖因子的**行动顺序**（依赖决定）

| 序 | 动作 | 理由 | 依赖 |
|---|---|---|---|
| **1** | **修 #148（行业 PIT）** | 不修则 `sector_*` 的「已死」不可信，**后续换行业口径的结论全不可比** | 需行业历史数据源（申万官网/tushare）|
| **2** | **扩 L0 输入（D5）** | 33 因子全已证伪 ⇒ 不扩输入，挖什么都是重排 | 依赖 1（否则新因子也用旧行业）|
| **3** | **通 D1 桥** | 新因子走 generator 还是 researcher 不确定 | — |
| **4** | 修 #149（`_UTIL_TOL`） | 关 2 对 94% 因子形同虚设 ⇒ 审判强度被高估 | — |
| **5** | 统一死因子三处（#152） | 「哪些死了」是基本事实 | — |
| **6** | 优化 R1（`_ret` 重算） | 大批量回测需要 | 可在任意时点 |

**⚠ 第 1 项是关键路径**：它同时影响「已证伪结论的可信度」和「新因子的行业口径」。

---

# 第六部分 · 不在本图覆盖范围（避免误以为覆盖全）

- **数据源层细节** → `docs/daily-source-pull-plan.md`
- **执行轨**（`execution_ledger` / `exec_*`）→ 与因子系统**物理同库但表级隔离**
- **账户/组合层**（`sim_*` / `portfolio_2` / `main_paper`）
- **守护/自愈** → `docs/selfheal-audit.md`
- **总账** → `docs/backlog-master-20260917.md`
