# 因子系统架构测绘（2026-09-18）

> 缘起：用户要求「深度分析目前因子有关架构、层面等，准备深挖因子」。
> 方法：派 Explore 分身读 14 个因子模块（~500KB），**主线逐条抽验**。
>
> **可靠性标注（重要）**：本文每条都标了验证状态。规则 ——
> ✅ = 主线已亲自核实源码/实测 · ⚠ = **分身报称、主线未抽验**（引用时按此折扣）· ❌ = 已证伪

---

## 一、八层架构

```
L0 挖掘/生成  factor_generator.generate():381  ∥  factor_researcher.run():559 (→propose():497)
              → generated_factors/*.jsonl|json + survived/*.json  ∥  factor_hypotheses 表
L1 登记       factor_library.FACTORS (33条, 代码内 dict :378)  ∥  factor_registry.seed():235
L2 数据       factor_backtester._load_qfq():357 → 进程内 DataFrame (_data() :1014 实例级缓存)
L3 回测       backtest():1316 / backtest_generated():1347 / backtest_composite():1375
              → 骨架 _backtest_series():1041 → 汇总 _summarize_rows():1248 → 判决 _verdict():854
L4 调参       param_tuner.run():668 → _rawseries_{f}_{dir}_h{h}_r{recipe}.npz :176
L5 观察       factor_pnl_tracker.rebuild():156 / status():208 / deadzone():408 / deadzone_env():513
              → observation_factor_pnl / _deadzone_state / _deadzone_env_state
L6 环境       factor_env_map.run():117 → factor-environment-map.json（**record-only, 不 gate**）
L7 约束/审判   constraint.build_registry():122 / constraint_judge.judge():462（六关）
              / constraint_robustness.robustness():190 / constraint_experience.survival_summary():191
L8 执行       factor_graveyard.block_dead_buys():74 ← trading_daemon.py:1140
```

**⚠ 本图不覆盖**：数据源层（`src/data/**`）、配置层（`docs/*.json`）、执行轨（`execution_ledger`）。
用户评审指出这点正确 —— **L0 的输入来自数据源层，L1/L5 的事实源在配置层**，两张图应分开。

**载体高度异质**：代码 dict / SQLite / jsonl / npz / 内存 dict —— **无统一因子 ID 主键贯穿全链**（⚠）。

---

## 二、五个断点 —— 「深挖因子」的可执行清单

### 🔴 D5｜L0 挖掘 → **无作用对象**（最致命）
`live=0 / observing=5 / dead=28`（35 行登记）。LLM 只能在 **33 个已证伪因子**里重排组合。（⚠）

### ✅ D4｜L5 观察 → L8 执行：**不阻断 —— 这是设计如此**
```python
factor_graveyard.py:44  DEAD_BUY_SOURCES = frozenset({
    "momentum","anomaly","chart_math","ml_minute","ml_daily","ml_model"})   # 硬编码 6 源名
```
**已核实**：`DEAD_BUY_SOURCES` **硬编码**，不读 `factor_registry`、不读 `observation_deadzone_state` ✓

**但「不阻断」= 设计**：`docs/observation-tracker-config.json` 的 `isolation_rule` 明文 ——
> 「本配置是『观察层日频追踪』规格,**不是实盘接线**…**与执行轨完全隔离**」

**⇒ 定性：**不是缺陷**（观察层与执行轨**故意隔离**）。但「死区判死不会自动停交易」作为**已知缺口**成立。
**⇒ 修复方向**：若要闭环，需新增一条「observation→execution」桥，**而不是**把 graveyard 改成读死区表。

### ⚠ D1｜L0a→L0b 断裂（**未修复，只是记录在案**）
`scripts/run_factor_generation.py:59` 明文「**手动**接入 factor_hypotheses」。
**两个「新颖性」事实源**：`factor_generator.NOVELTY_HARD=0.95` vs `factor_researcher.NOVELTY_CORR_THRESHOLD=0.95`
⇒ **阈值同、实现不同源**（**是否给出不同结果未验**）。

### ⚠ D2 / D3
- **D2**：`factor_registry.seed()` 唯一调用方是 CLI ⇒ 新增因子必须**手工同步**（09-16 实锤 dead 数 28 vs 23）
- **D3**：回测产 `PASS/FAIL/**NARROW**`，登记簿用 `live/observing/wired/dead` ⇒ **`NARROW` 无映射**

---

## 三、口径问题

### ✅ P1｜`_UTIL_TOL` 把 **Sharpe 容差当收益容差** ⇒ 闸门永不触发
```python
constraint_judge.py:60   _UTIL_TOL = 0.02   # 注释：「sharpe 平台容差, 同 param_tuner.TOL」
constraint_judge.py:342  pass_ = net_fc >= net_f - _UTIL_TOL
                         # net_f = float(f.mean())  ← **每期**超额收益均值
```
**已核实单位**：`net_f` 是**每期**（日频）均值。典型值 ≈ 年化 10% ÷ 250 ≈ **0.0004/期**；
容差 **0.02 大于 30/32 个因子各自的每期超额**（实测中位 **0.00433**，约 **4.6 倍**） ⇒ **`pass_` 对 30/32 因子实质恒真**（实测中位 0.00433；例外 dt_inst_net net_f=0.0277）
**⇒ 方向是**宽松**（不误杀），但「六关审判」的**关 2 对 30/32（94%）的因子形同虚设**（例外：`dt_inst_net`）。**

### ✅ P5｜`sector_*` 的行业分类**无 PIT** ⇒ look-ahead
```python
factor_backtester._load_industry():543   SELECT code, industry_sw_l1 FROM stocks   # 当前快照
```
**已核实**：全库 **0 张** industry 历史表；`stocks` 无行业日期列 ✓
**⇒ 用**当前**行业分类算 2016-2026 的横截面 ⇒ 真 look-ahead。**
**⚠ 幅度需定量**：`industry_sw_l1` 是**申万一级**（31 个），变更频率低（申万 2014/2021 两次大改）
⇒ 泄漏幅度小于「每日变动」，但**足以污染 `sector_ret`/`sector_rel_ret` 的 DEAD 证据**。
**⇒ 优先级**：**高于 D1/D2/D3**（它动摇的是**已有结论的可信度**）。

### ✅ R3｜`MECHANISM_FAMILY` 缺 `holder_change` 且**静默**
```
实测: 因子数=33  机制家族登记数=32  缺登记=['holder_change']
env_map_one 用 MECHANISM_FAMILY.get(factor, "") 返回空串, **不报警**
```
**⇒ 对照**：同文件的**方向**漏登记有 `direction_defaulted` 标记会报警 ⇒ **一个会报警、一个不会**

### ⚠ 其余（分身报称，未抽验）
- **P2**：`_gate4_pbo():388/390` 两处 `pass:True` ⇒ **第四关恒 PASS**（另：`_gate5_signflip` except 静默 pass **已修**）
- **P4**：`factor_trial_count.json` 僵尸文件（`_read/_increment_trial_count` 仍在跑 I/O 但**没人读**）
- **P6**：`_verdict` docstring 列 **10** 条闸门，代码 **11** 条，第 2 条描述旧口径
- **R4**：死区参数 `DZ_DEFAULTS` **硬编码在代码**，JSON 里**无 `deadzone` 键** —— 与「单一事实源读 JSON」**矛盾**

---

## 四、重复与不一致

| # | 发现 | 状态 |
|---|---|---|
| **R1** | `_ret()` 被 **5 个因子函数各自重算**；`compute_all_factors():944` 全量跑 33 因子被 **4 处调用**；`param_tuner` npz **只缓存净值、不缓存因子值** | ⚠ 性能非正确性 |
| **R2** | 新颖性闸门**两份实现**（见 D1） | ⚠ |
| **R5** | wired 因子**两处登记**（`factor_registry.py:246` 硬编码 + `effective-factor-wiring.json`） | ⚠ |
| **死因子三处** | `factor_registry.DEAD_EVIDENCE`(**28**条) / `factor_graveyard.DEAD_BUY_SOURCES`(**6**源名) / `factor_resurrection_registry`(**6**类, JSON **3**条) —— **语义层级不同、无同步、无一致性校验** | ✅ **已核实不一致** |
| **三段切分实为两段** | `(0.50,0.70)` 这 20% tune 段**无任何消费者** | ⚠ 已知项（并入 #22） |
| **ENV_AXES 5 轴 vs 注释「4 干预轴」** | `leverage` 是后加的，**注释未同步** | ⚠ |
| **★ 闸门 docstring** | `_verdict` 列出 10 条，**容量闸门（第 11 条）根本没进 docstring** | ⚠ |

---

## 五、对「深挖因子」的行动顺序（建议）

| 优先 | 项 | 理由 |
|---|---|---|
| **1** | **P5 重验 `sector_ret`/`sector_rel_ret`** | 它动摇**已证伪结论**的可信度；不修则后续一切「换行业分类」的结论都不可比 |
| **2** | **D5 扩输入** | 现库只有 33 个已证伪因子 ⇒ 挖因子**没有作用对象** |
| **3** | **D1 统一新颖性闸门** | 新因子走哪条闸门不确定 ⇒ 先统一再扩 |
| **4** | **P1 修 `_UTIL_TOL`** | 关 2 对 94% 因子形同虚设 ⇒ 审判强度被高估 |
| **5** | **死因子三处统一** | 三份记录不一致 ⇒ 「哪些死了」这个基本事实不可靠 |
| **6** | R1/R4/R5/三段切分 | 性能与单一事实源 |
