# 分片报告：eval-honesty

> 队：session-36378bd5
> 描述：Audit backtest honesty gates
> 分身文件：`agent-aeval-honesty-ac843d63c61cfcbd.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

以下为被截断部分的**续报**。不复述 §0 / §1.1–1.4(b) / gate 6 的构造过程。

---

## 1. 补 §1.4(c)：真实生产序列的七档 embargo

`[我实测]` 序列 = `/C:/Users/<USER>/finagent/scripts/_rawseries_dt_inst_net_h20.npz` 的 `net`（len=**2570**，mean=**0.027985**，std=**0.074738**，信噪比 μ=**0.3744**）。逐档运行 `pbo_single(net, embargo=e)`：

```
embargo=0   -> {'pbo': 0.0, 'n_paths': 15, 'oos_mean_excess': 0.027987, 'oos_pos_frac': 1.0}
embargo=5   -> {'pbo': 0.0, 'n_paths': 15, 'oos_mean_excess': 0.027987, 'oos_pos_frac': 1.0}
embargo=19  -> {'pbo': 0.0, 'n_paths': 15, 'oos_mean_excess': 0.027987, 'oos_pos_frac': 1.0}
embargo=20  -> {'pbo': 0.0, 'n_paths': 15, 'oos_mean_excess': 0.027987, 'oos_pos_frac': 1.0}
embargo=25  -> {'pbo': 0.0, 'n_paths': 15, 'oos_mean_excess': 0.027987, 'oos_pos_frac': 1.0}
embargo=40  -> {'pbo': 0.0, 'n_paths': 15, 'oos_mean_excess': 0.027987, 'oos_pos_frac': 1.0}
embargo=60  -> {'pbo': 0.0, 'n_paths': 15, 'oos_mean_excess': 0.027987, 'oos_pos_frac': 1.0}
```

七个 dict **逐字段相同**（含 `oos_mean_excess` 到 6 位小数）。`embargo=0` 在 h=20 上是 19 天泄漏、`embargo=60` 是零泄漏 —— **跨整个泄漏区间，输出一个 bit 都不变**。这比 (b) 的 1500 次抽样更硬：真序列上没有抽样噪声可掩盖。

---

## 2. §1 剩余条目

### 2.1 n=2554 的来源（已核，补出处）

| 来源 | 值 | 内容 |
|---|---|---|
| `/C:/Users/<USER>/finagent/scripts/_combo_pbo.json` | `"n": 2554, "h": 20, "asof": "2026-09-08"` | 显式落盘 |
| `scripts/_rawseries_dt_inst_net_h20.npz` | `net.shape = (2570,)` | `dates` 也 2570 |
| `scripts/_rawseries_dt_inst_net_h60.npz` | `net.shape = (2532,)` | h 越高 n 略小（尾部未走完的行被丢） |
| 默认 embargo | `max(1, int(2554*0.01))` = **25** | `[我实测]` |

⇒ n 量级正确；不同 (因子, h) 有 ±1.5% 浮动；**默认 embargo 在 n∈[2532, 2570] 恒为 25**。

### 2.2 口径边界（补两条）

**(i) 索引距 ≥ 日历距 ⇒ 我枚举的 leak 是真实 leak 的上界。** `r` 在 `_backtest_series` 末尾经 `sort_values("date").reset_index(drop=True)` **压缩**（`len(g)<30` / `n_cov<30` / `len(sel)<5` 的天被整行丢掉）。有覆盖空洞的因子，「索引距 h」> 「日历距 h」⇒ 按索引算的窗口重叠是**保守（偏大）**方向。对 `dt_inst_net`/`size`/`pe_ttm` 等不触发丢弃的因子，索引≈日历。`[我推断]`（依据是压缩规则的代码读解；未对具体因子量压缩率）

**(ii) 🔴 `pbo_single` 有一条**无告警的静默降级路径**。** `[我实测]` `backtest_overfit.py:91`：

```python
if len(tr) < 10 or len(te) < 10:
    continue          # ← 静默丢路径, 无日志、无标记
```

n=150 / h=60 / embargo=60 时，purge 吞掉大半样本 ⇒ `n_paths` 从 **15 掉到 6**，而返回 dict 里 `n_paths` 只是个数，**没有任何字段说「我丢了 9 条」**。⇒ 报告读到的 `pbo` 是 6 条路径的比例，却与 15 条路径的值**同名同形**。这与记忆 `work-style-count-claims`（静默丢弃）同型，且**与 embargo 修复方向相反**：`embargo=2h` 会把这条路径踩得更深 —— 这是我建议 `embargo=h` 而非 `2h` 的第二个理由（第一个是 §2 的样本浪费）。

---

## 3. ⭐ §2 全库诚实性闸门普查（完整）

### 3.0 两套普查的**总体范围**（先声明口径，否则数不可比）

| 普查 | 单元 | 来源 | 状态 |
|---|---|---|---|
| **甲**：`constraint_judge` 六关 | **1152** 个 (约束 × 因子 × 方向 × 参数) | `/C:/Users/<USER>/finagent/scripts/_probe_gate_pass_rates.json` | 我只读了产物 json；**未重跑**（重跑 ~11.7min 且写审判登记簿）`[我实测，读文件]` |
| **乙**：`factor_backtester._verdict` 11 闸 | **42** 条 (14 因子 × 3 horizon) | `reverify_factors.json` 的 `failed` 字段 | 我复算了失败频次 `[我实测]` |
| **丙**：`_verdict` 11 闸的**双向可假性** | 11 闸 × 1 个「全绿基准」+ 各闸的假值 | 我构造 `res` dict 直调 `_verdict` | **本次新做，全部实测** `[我实测]` |

---

### 3.1 甲：`constraint_judge` 六关通过率（n=1152）

| 闸 | 通过 | 失败 | 通过率 |
|---|---|---|---|
| `1_incremental` | 45 | 1107 | **3.9%** |
| `2_aux` | 916 | 236 | 79.5% |
| `3_keep` | 424 | 728 | 36.8% |
| `4_pbo` | **1152** | **0** | **100.0%** |
| `5_signflip` | 1143 | 9 | 99.2% |
| `6_mechanism` | **1152** | **0** | **100.0%** |

### 3.2 乙：`_verdict` 11 闸在 42 条真实结论上的失败频次

```
net_t>=2         失败 42/42    DSR 失败 42/42      容量 失败 42/42
test超额>0&|t|>=2  失败 37/42    置换p 失败 27/42    train/test同号 失败 23/42
子区间符号一致      失败 20/42    覆盖>=20% 失败 0/42
缺失机制 / 数据契约 / vs最强单分量 : 该批中 0 次失败
```
⇒ **FAIL 是过度决定的**；DSR 从不是唯一失败门（0/42）⇒ `T=33→44` 漂移不翻判决。

### 3.3 丙：`_verdict` 11 闸**逐个喂假值**（本次实测，双向）

全绿基准 `-> PASS, failed=[], DSR=0.9999999984`。逐闸注入假值：

| 注入 | 结果 |
|---|---|
| `test超额<=0` | FAIL（并连带 `train/test同号`、`DSR`） |
| `|test t|<2` | FAIL ✅ |
| `net_t<2` | FAIL ✅ |
| `net 字段=None` | FAIL ✅（**fail-closed**） |
| `train/test 反号` | FAIL ✅ |
| `子区间一致<0.75` | FAIL ✅ |
| `sfc=None` | FAIL ✅（**fail-closed**） |
| `置换p=None` | FAIL ✅（**fail-closed**） |
| `置换p=0.2` | FAIL ✅ |
| `DSR<0.95` | FAIL ✅ |
| `覆盖=0.10` | **NARROW**（不是 FAIL —— `narrow_note` 生效） |
| `缺失偏市值(size_ratio=0.3)` | FAIL ✅ |
| **`审计={}`（空 dict）** | **PASS** 🔴 |
| **`审计`键缺失** | **PASS** 🔴 |
| `all_pass=False` | FAIL ✅ |
| **`契约={}`（空 dict）** | **PASS** 🔴 |
| `容量<1000万` | FAIL ✅ |
| `容量`字段缺失 | FAIL ✅（**fail-closed**） |

⇒ **同一个 `_verdict` 里两套相反的默认**：覆盖率 / 置换p / 容量 / sfc / net **缺失即拒**；而**缺失机制审计 / 数据契约 缺失即过**。这是**同一文件内的口径不一致**，不是设计选择。

---

### 3.4 ⭐ 候选恒真清单（按你要的三分类）

我加第三类，因为你点的两分法漏掉了本项目记忆里记过最多的那一类（`work-style-vacuous-criterion-census`「判据可被空满足」）。

#### ① 真恒真（数学/构造上**任何**输入都不可假）—— 处置：**改判据 或 从「关数」里除名**

| # | 闸 | 位置 | 我为假试了什么 | 为什么没能为假 | 是否声明不判 | 处置 |
|---|---|---|---|---|---|---|
| ①-1 | `6_mechanism` | `/C:/Users/<USER>/finagent/src/agent/constraint_judge.py:571` | `replace(c, mechanism='')` / `replace(c, anti_self_reference=False)` | **两次都 `AssertionError`**（`constraint.py:89` / `:92` 两条 `assert`）⇒ 坏对象**构造不出来**；唯一可假分支 `c is None`（`:569`）在 `judge():592-594` 已被提前 return 拦掉 | ❌ **没声明**，反而被摆在硬闸清单里（`judge():625`，失败即 `status=T0`） | 🔴 **缺陷**。它的 helper docstring（`constraint.py:225-228`「供 P3 对新约束做硬断言」）与 `_gate6_mechanism` docstring（「反自参照成立（**登记簿硬断言**）」）**互相矛盾** —— 与 gate5 当年被判缺陷的形状同构 |
| ①-2 | `4_pbo` | `/C:/Users/<USER>/finagent/src/agent/constraint_judge.py:499-519` | 异常 / `res is None` / `pbo=0.83` | 三条路径**全部 `pass:True`**（`always pass`） | ✅ **明确声明**：docstring「降级理由(#218)」+ `tests/test_gate_fail_closed.py:98-130` 把它**锁死为设计** | ⚠️ **不是缺陷**。但**必须从「六关」的分母里减去**，否则 `status=T1` 被读成「六关全过」= 假保证 |

> **①类共 2 条**（不是 1 条）：gate 6（未声明 ⇒ 缺陷）+ gate 4（已声明 ⇒ 记账问题）。`[我实测]`

#### ② 条件恒真 / 可被空满足（**有**输入类使其真，而那类输入 =「不知道」）—— 处置：**改默认值为 fail-closed**

| # | 判据 | 位置 | 我为假试了什么 | 为什么它「沉默地真」 |
|---|---|---|---|---|
| ②-1 | 缺失机制随机（gate 9） | `/C:/Users/<USER>/finagent/src/agent/factor_backtester.py:809-810` | `_verdict({"missing_audit":{}})` → **PASS**；`_verdict({} 去掉该键)` → **PASS** | `if not audit: return True, "无审计数据"` —— **「没审计」被当成「审计通过」** |
| ②-2 | 数据契约（gate 10） | `/C:/Users/<USER>/finagent/src/agent/factor_backtester.py:993` | `_verdict({"data_contract":{}})` → **PASS** | `bool(dc.get("all_pass", True))` —— **default-allow** |

> ⚠️ **可达性**：`[我推断]` 当前**从出货调用点不可达** —— `_finalize` 的 3 个调用点（`factor_backtester.py:1431/:1457/:1488`）都从 `_backtest_series` 拿 `contract`，而 `:1138` 必建 `_data_contract`（含 `all_pass`）。⇒ 属**潜伏 fail-open**：任何新调用点写 `_finalize(..., contract=None)` 就白拿一个闸。**这正是「隐患被一个默认值挡着，看起来像不存在」（记忆 `work-style-guard-shape-default-deny` / `[20]`）**。
> 处置：**改默认值为 `False`**（`dc.get("all_pass", False)` / `if not audit: return False, "无审计数据"`），改动 2 行，风险为零（现有路径都传真值）。

#### ③ 可假且**已见过假**（正常闸，无需处置）

甲乙两表里除 ①②外全部：`1_incremental`(3.9%)、`2_aux`(79.5%)、`3_keep`(36.8%)、`5_signflip`(99.2%)，以及 `_verdict` 的 test超额 / net_t / train-test同号 / 子区间 / 置换p / DSR / 覆盖 / 容量。
⭐ **`5_signflip` 是本仓最像样的一个闸**：`tests/test_gate_fail_closed.py:71-77` 喂真 `sign_flip` 判负、`:155-168` 喂**修前逐字复刻的坏实现**证明核心断言会红。**这个模板应当被 ①-1 照抄**。

#### ④ 可假但**我没见过假**（需「喂已知坏样本」才能定谳，不能靠通过率）

| 判据 | 状态 |
|---|---|
| `pit_lint.py` 的 `side="left"` ERROR 判据 | 复跑 `ERROR=0 WARN=0`，**但我没构造跨行坏样本喂它**（`searchsorted(` 与 `side="left"` 分行时会漏 —— 判据是行内正则）。⚠️ 记忆 `work-style-guard-must-fail-on-known-bad` 要求未满足 |
| `bh_adjust` | ✅ 非恒真：`tests/test_bh_stepup.py` 有 `p=[0.03,0.04]` 反例（n=2 时正确 BH 拒 2 个、`break` 版拒 0 个）+ 与参考实现比对 + `alpha=0.0` 边界。我在 `pytest` 里跑过 **72 passed** |
| `DSR_N_TRIALS` 守卫 | ✅ 非恒真：喂坏值 99 与 45 到同一条断言，**两次都变红** `[我实测]` |
| `N_PERM=1000` + 固定 `PERM_SEED` | ✅ 非恒真（p 粒度 1/1001，可复现） |
| `family_wise` BH 三档 | ✅ 非恒真；消费者存在（`/C:/Users/<USER>/finagent/src/agent/factor_2researcher.py:746-749` `family_wise.render(family_wise.adjust())`）⇒ **不是死代码**；`_load_records`（`:46-73`）`metrics IS NOT NULL` + `p_value_permuted is not None` 是**对的**（FWER 必须计入失败假设） |

---

### 3.5 附：`_verdict` 里**设计如此的软项**（不是闸、不进 `failed`）—— 一并点名，便于你从「关数」里除名

`factor_backtester.py` 的 `_finalize`/`_verdict` 返回里，以下字段**只报告、永不进 `failed_gates`**（`[我实测，逐个读过 `_verdict` 返回块]`）：

| 软项 | 位置 | 性质 |
|---|---|---|
| `regime_warning` | `:1021-1022`（`rs.get("warning")`） | observe-first 软告警 |
| `overfit_warning` | `:1026-1030`（`pbo>0.5` 才触发） | observe-first；⚠ 受 §1.4(e) 影响，阈值几乎恒触发/恒不触发 |
| `neutralize_warning` | `:1033-1040` | observe-first |
| `claim_note` | `:1042-1046` | 负面结论提醒（`FAIL≠已死`） |
| `narrow_note` | `:1008-1010` | ⚠ 但它**会改 verdict**（FAIL→NARROW）⇒ **它不是软项，是第二档判决** —— 我实测 `覆盖=0.10` → `NARROW` 而不是 `FAIL` |
| `constraint_judge` 的 observe-first | `docs/capability-map.md:368` 列了一整行（`backtest_overfit.py:15`、`constraint.py:123`、`constraint_judge.py:378-381`、`family_wise.py:20,189,234`、`structural_validator.py:313`、`execution_pipeline.py:555`） | `[我转述，未逐条核]` 该页声称「均不触下单路径」 |

---

## 4. §3 `A42` / `N2` 裁决输入可信度

### 4.1 你改的两个行号：**都改对了** `[我实测，逐条 sed]`

| 引用 | 你的改动 | 现文件该行实际内容 | 判定 |
|---|---|---|---|
| `:89` | → `:137` | `/C:/Users/<USER>/finagent/src/agent/factor_backtester.py:137` = `COVERAGE_SPARSE_MIN = 0.05` | ✅ |
| `:947` | → `:1012` | `:1012` = `if (cov is not None and 0.03 <= cov < COVERAGE_SPARSE_MIN` | ✅ |
| `:939` | → `:1003-1008` | `:1003` = `narrow_note = None` … `:1008` = `narrow_note = (f"窄通道候选…` | ✅ **边界精确** |
| 诊断「`:89` 是一句 `_caliber_key()` 注释」 | — | `:89` = `· reverify_split_0.7._caliber_key() 自述「与 reverify_nw_t 同构」⇒ 同漏。` | ✅ |
| 诊断「`:947` 是闸门清单第 6 条」 | — | `:947` = `6. (仅组合)vs 最强单分量增量 > 0…` | ✅ |
| `tests/test_dsr_trial_count.py:23` | — | `:23` = `assert fb.DSR_N_TRIALS == len(FACTORS)` | ✅ |

### 4.2 🔴 但你的修复**漏了同一段紧邻的三处**，且**免责声明没覆盖它们**

`/C:/Users/<USER>/finagent/docs/decision-coverage-floor-20260919.md:220`（**就在你改的那张表的下一行**）：

> `- **DSR_N_TRIALS 与本决策正交**：它定义在 `:150`（`= 33`），消费者 `:916`（`n_trials = DSR_N_TRIALS`）`

`[我实测]` **三处全错**：

| 声明 | 真值 | `:150` / `:916` 现在实际是什么 |
|---|---|---|
| `:150` | **`:215`** | `:150` = `return max(int(round(n_eff)), 1)`（`_n_eff` 的返回行，**不相干**） |
| `= 33` | **`= 44`** | `:215` = `DSR_N_TRIALS = 44` |
| `:916` | **`:981`** | `:916` = `bad_px = int((sub & ((close_a < 0) \| ...`（`_data_contract` 的**价格健全检查**，不相干） |

且同页 `:223` 写「不产生 A13 那类「**33→37** 连带改全局多重检验分母」的问题」—— **33** 在同页出现两次，都是旧值。

你的免责声明是「本页其余行号（`:939` / `:945-952`）我【未逐条复核】」—— **`:150`/`:916` 既不在你已改的三处里，也不在你点名的两段里**。⇒ 形状是记忆 `work-style-fix-class-then-regrep`（修一类要全文复查）+ `work-style-authority-source-bypassed`：**免责声明会造成「除已声明的两段外都核过」的误读**。

**最小补丁（文本给你，我不写文件）** —— 把 `:220` 改成：

```
- **`DSR_N_TRIALS` 与本决策正交**：它定义在 `factor_backtester.py:215`（`= 44`；⚠ 原写 `:150`/`=33`，
  均为漂移值），消费者 `:981`（`n_trials = DSR_N_TRIALS`；⚠ 原写 `:916`，该行实为
  `_data_contract` 的价格健全检查），守它的测试是 `tests/test_dsr_trial_count.py:23`
  （断言 `== len(FACTORS)`，实测 `len(FACTORS) = 44`）。
  ⚠ 实测：`reverify_factors.json` 42 条里 DSR 出现 42/42、**但从不唯一（0/42）** ⇒
  33→44 的漂移未翻任何判决。改这个常量仍会连带改全局多重检验分母。
```
并把 `:223` 的「33→37」改成「`len(FACTORS)` 变动（当前 44）」。

### 4.3 `N2`：`smart_analyst high h=5` 覆盖率 3.0818% —— **还算得出吗？**

**算得出；需一次重活；我没跑。** `[我实测 + 我推断]`

| 项 | 实测 |
|---|---|
| 因子定义 | `factor_library.py:910-919`，`compute=_smart_analyst`，`inputs=["inst_net","amount","analyst_score"]` |
| 唯一数据源 | `analyst_rating` 表（`factor_backtester.py:537-541` `SELECT code, report_date, rating_score, max_price, min_price FROM analyst_rating`） |
| **源现状** | `analyst_rating`: **941,623 行**，`report_date ∈ [2016-01-01, **2026-09-08**]` |
| 面板现状 | `stock_daily_qfq`: **11,446,928 行**，`max_date = 2026-09-23`（DB 15.6 GB） |
| 现成工具 | `/C:/Users/<USER>/finagent/scripts/_probe_coverage_readonly.py`（忠实版 + 3 锚点标定闸）；`_probe_coverage_distribution.py`（优化版，6 锚点验证等价，36 次重活） |

- **数据源没变**：`max(report_date) = 2026-09-08` **早于**决策页日期 09-19 ⇒ 分析师数据自那次复算以来**没有新增行**。
- **面板长了 ~3 个交易日**（09-19 → 09-23）。`[我推断]`（算术我算的）：`coverage` 是 2594 天 `n_cov/n_uni` 的均值（doc `:96` `n_dates=2594`），加 3 天对均值的影响 ≤ `3/2597 × |x_new − 3.0818%|`，**即使新 3 天覆盖 0% 也只挪 −0.0037pp**，相对 0.082pp 的余量小 **22 倍**。
- ⛔ **没跑的原因**：探针必须 `FactorBacktester._data()` 载入 11.4M 行面板（本仓有 `factor_pnl` OOM 前科）。它**是只读的、不写 trial_count、不写文件**（脚本 docstring `:8-12` 明写）⇒ **可以跑，请你点头**，预计数分钟 + 数 GB 内存。

### 4.4 🔴 但这个数**不该拿去裁决** —— 余量落在仪器自身误差内

`/C:/Users/<USER>/finagent/scripts/_probe_coverage_readonly.py:122` 的标定闸判据：

```python
rel = abs(v - doc) / doc
good = rel < 0.25          # ← 探针自称的仪器接受阈 = 25%
```
doc `:85-88` 实测标定偏差 = **3%~4%**（`dt_inst_net` 4%、`smart_analyst h10` 3%）。
**决策余量** = `(3.0818 − 3.0)/3.0` = **2.73%**。
⇒ **余量（2.73%）< 探针自身实测标定偏差（3~4%）**，更远小于其接受阈（25%）。「3.0818% ≥ 3% ⇒ 降地板多放行 1 个对象」这个结论**在仪器分辨率内不可判定**。

⚠️ **信用**：doc **§7 诚实边界已经自己指出了这一点**（「覆盖率对宇宙/复权口径的敏感性 | **未测** —— §3c 的 0.082pp 余量意味着这是真风险」）。我的补充只是**把它量化**：不是「可能有风险」，而是**余量比分位仪误差小一个量级**。`[我推断]`（算术我算；锚点偏差值转述自 doc `:85-88`，未复跑探针）

**建议**：要么**扩标定**（3 锚点 → 6+ 个并报**偏差分布**，而不只是 Yes/No 绿灯），要么**换判据**（不用点值「≥3%」，改看探针自报的 `coverage_min`=**1.20%** / `coverage_max`=**12.20%** 落在分布第几分位）。而 doc §3d 自己实测的「**双峰、10~80% 近乎空**」已说明这个阈值本来就不该精调。

---

## 5. §4 未核清单 + 卡点

| 项 | 状态 | 为什么 |
|---|---|---|
| N2 覆盖率**真复算** | **未核** | 需 11.4M 行面板（15.6GB DB）；脚本只读且不写 trial_count，**可跑，等你点头** |
| `pbo_single` 在**其余因子**序列上的 embargo 敏感性 | **未核** | 只有 `dt_inst_net` 有 npz 缓存；其余因子需重跑回测（写 trial_count） |
| `_probe_gate_pass_rates.py` **重跑**（1152 单元） | **未核（只读了产物 json）** | 重跑 ~11.7min（`:65` 注释）+ 写审判登记簿；我改做 gate6 的独立自证替代 |
| `pit_lint.py` 对**跨行** `searchsorted(\n side="left")` 的召回 | **未核** | 未构造跨行坏样本喂它 ⇒ `work-style-guard-must-fail-on-known-bad` 未满足 |
| 决策页其余行号（`:933` / `:1119-1122` / `:1192` / `:945-952`） | **半核** | 我核了**行号是否指向声称的内容**（✅ 都指到位），未判「引用该行的**论断**是否仍成立」 |
| `_probe_coverage_distribution.py` 优化版 ≡ 忠实版 | **未核（转述 doc §7「经 6 锚点验证」）** | 重活 |
| `constraint_judge._gate2_aux` / `_gate3_keep` 判据细节 | **未核** | 优先级后；普查显示有真实红/绿比（79.5% / 36.8%），无恒真嫌疑 |
| `docs/capability-map.md:368` 的 observe-first 长清单 | **转述** | 8 个位置我只核了 `backtest_overfit.py:15` 与 `family_wise.py:20` |

**卡点**：本仓 pbo / 覆盖率这类复算都要求「载入全 qfq 面板」，在 `⛔长跑不真跑` 下我只能读码 + 小样本演算；上面两条真复算都停在「**可跑但待批**」。

---

## 6. §5 我认为总账或你判错的地方

1. **你的验收判据（「h=60 应变、h=5/h=20 应不变」）两个方向都不成立** —— h=5（**泄漏恒为 0**）在 emb25→emb5 下有 **24.5%** 的抽样 PBO 会变（`ΔPBO=+0.00102, t=+0.82`，纯 purge 宽度噪声）；h=60（**真有泄漏**）`ΔPBO=-0.00030, t=-0.24`（M=1500）。⇒ 这条判据**会挡住正确改动**（因为 h=5 也变了）**且放行错误改动**。**必须改判**，否则下一轮会按一条会误报的判据把正确修复回退掉 —— 这是记忆 `work-style-one-sided-assertion-blind-to-loosening` 的**反向**版本：**双向断言写错方向，比单向断言更坏，因为它看起来是双向的**。
2. **`A55` 的定性应从「缺陷」降为「口径不严 + 影响为零」** —— 泄漏在**结构上成立**（必须修，因为它让 `pbo_single` 违反它自己 docstring 的 CPCV 契约），但**不会**导致现状结论错误。**修它的理由是可辩护性（代码自洽），不是「结果会变」**。若写成「h=60 泄漏 ⇒ PBO 被高估」，下一轮会去找一个**不存在的数值差异**。
3. 🔴 **真正该记一笔的是 `pbo_single` 的判别力，而不是 embargo** —— 它基本在测「序列有没有漂移」：μ≤0.02 → PBO=1.000；μ=0.05 → 0.333；μ=0.10 → 0.000；模块自测 `real=0.0 / noise=0.667 / overfit=0.733`（**真过拟合与纯噪声只差 1/15 一条路径**）。而 `constraint_judge:508` 的 `pbo>0.5` 软阈值、`factor_backtester:1029` 的 `overfit_warning` 都坐在这上面。**这个事实写在 `backtest_overfit.py:63-64` 自己的 docstring 里**（「IS均值与OOS均值天然负相关，该数字是机械伪相关」）—— 作者知道，只是没往「那这个 PBO 还剩多少信息」再推一步。`[我实测]`
4. **「六关审判」实测只有 4 关含信息**（gate4 恒真=已声明设计、gate6 恒真=未声明结构）。若 `status=T1` 被读成「六关全过」，那是**假保证**。而 `tests/test_gate_fail_closed.py` 的图表把 gate4 判「设计如此，不动」是**对的**，但**「不动」之后没人把它的关数从分母里减掉**。
5. **决策页 §4「无连带」的结论方向对、依据已失效** —— `:220` 的 `:150`/`=33`/`:916` 三处全错，而 §4 的结论正是靠它撑的。**结论我独立复核仍成立**（42/42 里 DSR 非唯一失败门 = **0 条**），但**依据必须在页面上换成新的**。
6. **`N2` 的裁决我不建议现在做** —— 余量 2.73% < 仪器实测标定偏差 3~4%。
7. **`_verdict` 内部有两套相反的默认（新增发现）** —— 覆盖率/置换p/容量/sfc/net **缺失即拒**；缺失机制审计/数据契约 **缺失即过**。这是**同一函数内的口径不一致**，不是设计选择。改动 2 行、零风险。
8. **我对 gate 6 的定性已按你们自己的铁律收窄** —— `tests/test_gate_fail_closed.py:13` 要求查四处（代码注释/docstring/设计文档/记忆库）。`check_anti_self_reference` 的 docstring 确实写着「**供 P3 对新约束做硬断言**」⇒ 它是**未接线的新闸**，不是「谎称已接线」。但 `_gate6_mechanism` 的 docstring 写「反自参照成立（**登记簿硬断言**）」并把它摆进硬闸清单 —— **两处口径互相矛盾**，与 gate5 当年被判缺陷的形状**完全同构**。⇒ 按你们的判据**该判缺陷**。这个定谳我交给你。

---

## 7. ⭐ 可复用判据形状：什么样的 PBO 类验收判据才是双向的

（可直接落记忆库）

### 7.1 反面：为什么「改前值=A，改后值应=B」这种断言必坏

三个独立成因，**任一成立就坏**：

1. **分辨率不匹配** —— 输出是离散量 `round(k/N_paths, 3)`，最小步长 `1/15 = 0.0667`；而参数改动的效应可能小 2 个量级（本例 0.0003）。⇒ 断言在**放松**方向**恒真**（永远过），在**收紧**方向也**恒真**（永远不过）—— **双向同时失明**，且看起来像一个正经的双向断言。
2. **无对照臂** —— 任何参数改动都同时改了**多个量**（embargo 既改泄漏、又改 train 集大小），值差**归因不到目标量**。⇒ 必须先控住非目标量，或干脆改用**结构量**。
3. **无处女样本** —— 判据必须能喂「已知坏版本」。没有这一步，绿灯是**无法区分**「判据有区分度」与「判据恒真」的。

### 7.2 正面：三层，缺一不可

**L1 结构判据（主闸，确定性、零随机）—— 判「机制的不变量」，不判「输出值」。**
本例不变量：`max |W(train_j) ∩ W(test_k)| == 0`，闭式 `leak = max(0, h-1-embargo)`。
**必须四向**（缺任一即失明）：

| 向 | 断言 | 为什么不能省 |
|---|---|---|
| **红** | 现版本必须红（`leak(2554,60,25)=34>0`） | 否则判据不覆盖已知缺陷 |
| **绿** | 修后必须绿（`leak(2554,60,59)=0`） | 否则修复未被确认 |
| **不得误报** | 本来就合规的档不许红（`leak(2554,5,25)=0`、`leak(2554,20,25)=0`） | ⭐ **这一向就是本条判据当时缺的那一向** —— 它保证改动不会被无关噪声误判 |
| **边界** | 最小充分量绿、再少一格红（`h-1` 绿 / `h-2` 红） | 否则「参数取多少」没有依据 |

**L2 自证（区分度证明）—— 把已知坏版本喂进 L1 的「同一条断言」，必须红。**
本例：`embargo=0` ⇒ `leak=59>0` 必须红。不红 ⇒ L1 无区分度，上面所有绿灯是假的。
（本仓最好的范例：`tests/test_gate_fail_closed.py:155-168` —— 逐字复刻修前实现，喂进同一个 `_core_assertion`。）

**L3 数值判据（只在有功效的尺度上用，且必须报功效）** —— 若一定要给数值断言：

- (a) 先量**同参数重跑**的 null 带宽（本例：同 embargo 换 seed 的 PBO 抖动量 = **24.5% 抽样 ±1/15**，h=5 与 h=60 **都**是这个数）；
- (b) 断言写成 **「效应 ≥ 该带宽」才算「应变」**，否则必须写 **inconclusive**，**不许**把「没测出差异」写成 PASS；
- (c) 若必须在**应力尺度**上才有效（本例 n=300：泄漏版均值 0.798 vs 修正版 0.814，21/30 次不同），**必须显式标注「这不是生产尺度」** —— 否则该断言在生产尺度（n=2554）上**恒真**（Δ=0.0003 落进任何容差）。

### 7.3 落地纪律

- **L1 写成就该是常驻守卫**，且要**枚举调用点、不白名单**（记忆 `work-style-guard-shape-default-deny`：白名单守卫对外永远沉默）。
- **L3 只做一次性证据，不进 CI** —— 它是「有功效的尺度」上的实验，不是回归闸。
- **通过率不是证据**：`1152/1152` 既可能是「数据恰好都合规」，也可能是「判据恒真」（本例 gate 4 是后者之一、gate 6 是后者之二）。**唯一能分开这两者的动作是「构造一个坏对象喂进去」** —— 而 gate 6 的坏对象**构造不出来**，这本身就是结论。

### 7.4 一句话判据（落记忆用）

> **凡验收「改一个参数应/不应改变输出」的判据，先问三件事：① 这个输出是不是离散量、步长多大（我断言的效应比步长大吗？）② 改参数时我控制住了其它被同时改动的量吗（有对照臂吗？）③ 这条断言能被我已知的坏版本弄红吗？三问答不出 ⇒ 换成「结构不变量 + 四向（红/绿/不得误报/边界）+ 坏版本自证」，值型断言降级为带功效标注的 inconclusive 报告项。**

---

### 附：本次续报的全部实测命令要点

- **§3.3 双向闸普查**：`python -X utf8 -c` 内联，构造 `res` dict 直调 `fb._verdict(copy.deepcopy(base))`，逐例注入假值。`_verdict` 是纯函数（不写 trial_count、不碰 DB）。
- **§1.4(c) 真实序列**：`np.load('scripts/_rawseries_dt_inst_net_h20.npz', allow_pickle=True)` + `pbo_single`，**不触 DB**。
- **§4.1 行号**：`sed -n` 逐条 + 正则抽全页 `:NNN` 引用后用程序比对该行实际内容（两条独立通路）。
- 全程未 Edit/Write、未 git 写、未跑 `bt.backtest()`；DB 查询一律 `mode=ro`+`uri=True`。
