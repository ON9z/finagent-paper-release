# A? · 负荷与强度分布（D1）+ 监测与数据（D14）（`docs/marathon/ext/load-monitor/`）

> 建目录时刻：**2026-10-16 13:58**（从 `date` 读，⛔ 非手写）。
> 归属：本目录 = 本域（D1 ∪ D14）的**唯一**写入面。⛔ 本目录**没有**改动 `docs/marathon/sim/**`（属 A3）。

## 0. 这一份在做什么

A2 的外部名表（`docs/marathon/A2-DOMAINS-EXTERNAL-20261016.md` §D1 / §D14）跑量 6 条 + 强度 7 条，
观测量含 HRV / HR / 睡眠。**缺的正是「控制侧」那一半**：

- **D1 缺**：`sRPE_load`（= 时长 × RPE）· `monotony` · `strain` · `ACWR`（且「**ACWR 口径**」本身是一个待钉的**控制量**）· CTL/ATL/TSB。
- **D14 缺**：`sRPE` · `wellness` · `TQR` · `ACWR` · `数据质量`，以及它们与 HRV/HR/睡眠的**关系**。

「训练负荷高」这类话**算不出数**。故本目录把每一条写成

> **作用在 A3 状态向量上、或由观测派生的一个算子**，形如 `x_t = F(观测, 控制; θ)`，`θ` = 被口径/阈值改变的那个参数。

并且**只 import、只读复用** A3 的 `docs/marathon/sim/model.py`（`import model as M`）：本目录里
`impulse_response`（CTL/ATL/TSB）· `acwr_rolling_coupled` · `acwr_rolling_uncoupled` · `ewma` ·
`acwr_ewma` · `acwr_flag_rate` · `DayState` · `Params` **全部落到 A3 的函数上**，⛔ 本目录**不复制**这些方程。
只有 D1/D14 特有的「外部负荷 → 内部负荷」那一段（TRIMP / sRPE / monotony / strain / 单次课尖峰 / 主观量表）
是本目录新写的，因为它们**不在** A3 的 `sim/model.py` 里。

**本目录遵守的硬约束**：⛔ 不占 GPU / 不起训练 · ⛔ 不碰任何冻结件 · ⛔ 不写生产库 ·
⛔ 不提交 git · ⛔ 不碰期货域 · ⛔ 只写本目录。

---

## 1. 名字普查（准则 24：进任何域之前先**列出它的名字**）

`LOADMON_VOCAB` = **59** 条，**6** 组。分类 `CTRL 15 · OBS 18 · DERIV 26`；
其中 **10 条是代理量**（`proxy_of` 非空 ⇒ **必须**带 `err_mode`，说明它往哪个方向骗你）。
标 `NEW` 的 = **D1/D14 新增**（⭐ 本字段 `a2` 自己的口径，逐字见 `model_loadmon.py:65`：`NEW=D1/D14 新增 · EXISTING=A2 已有 · PARTIAL=A2 有粗版、本包细化`）—— 共 **51** 条，含 CTRL 13 / OBS 16 / DERIV 22 与全部代理量。**另注（⚠ 另一个面，⛔ 不是同一个口径、⛔ 不折进上面那个 51）**：这 51 条里，有 **31** 条的名字在 `A2-DOMAINS-EXTERNAL-20261016.md` 的**外部名表**里已有对应项（D1 名表覆盖 11 条 / D14 名表覆盖 21 条，`sRPE_load` 两面共有 ⇒ 并集 **31**）。

| 组 | n | 名字 |
|---|---|---|
| 外部负荷 | 11 | `duration_min`(min) · `distance_km`(km) · `elev_gain_m`(m NEW) · `surface`(NEW) · `zones_min`(min×5 NEW) · `HRmax`(bpm NEW) · `hr_avg`(OBS/proxy) · `hr_max_obs`(OBS/proxy NEW) · `HR_rest`(OBS/proxy NEW) · `HRR_pct`(DERIV NEW) · `RPE_session`(OBS/proxy NEW) |
| 内部负荷 | 6 | `TRIMP_banister` · `TRIMP_edwards` · `TRIMP_lucia` · `sRPE_load` · `TSS`/`rTSS` · `internal_load_au`（**全部 DERIV；NEW 5 / PARTIAL 1**（`internal_load_au`）） |
| 派生与口径 | 20 | `weekly_load` · `acute_load` · `chronic_load` · `ACWR_coupled` · `ACWR_uncoupled` · `ACWR_ewma` · `acwr_caliber`(CTRL) · `monotony` · `strain` · `single_session_spike` · `CTL` · `ATL` · `TSB` · `tau1`(CTRL) · `tau2`(CTRL) · `acwr_window_acute`(CTRL) · `acwr_window_chronic`(CTRL) · `acwr_danger`(CTRL) · `monotony_flag`(CTRL) · `strain_flag`(CTRL)（**NEW 17 / PARTIAL 3**（`CTL`/`ATL`/`TSB`）） |
| 主观监测 | 9 | `wellness_HI`(OBS/proxy) · `wellness_sleep`(OBS/proxy) · `wellness_fatigue` · `wellness_stress` · `wellness_soreness` · `TQR`(OBS/proxy) · `RPE_CR10` · `mood_BRUMS` · `perceived_recovery`（**全部 NEW**） |
| 客观监测 | 7 | `HRV_lnRMSSD`(OBS/proxy NEW) · `HRV_baseline`(NEW) · `HRV_CV`(NEW) · `HR_rest_am`(OBS/proxy NEW) · `sleep_dur`(OBS) · `sleep_eff`(OBS) · `sRPE_daily`(DERIV NEW) |
| 数据质量 | 6 | `n_valid_days` · `missing_rate` · `adherence_rate` · `unit_consistency`(CTRL) · `device_agreement`(OBS/proxy) · `ewma_warmup`（**全部 NEW**） |

### 1.1 ⭐ 10 条代理量：它往哪个方向骗你（`err_mode` 逐条，⛔ 不是形容词）

| 代理量 | 代理的是 | `err_mode`（方向） |
|---|---|---|
| `hr_avg` | `internal_load_au` | **滞后单向**：光电对 30 s 间歇响应跟不上 ⇒ 把高强间歇读成中低强 |
| `hr_max_obs` | `HRmax` | **单向下限**：没跑过最大努力的人拿到的是下限，不是 HRmax |
| `HR_rest` | `HR_rest_true` | **双向**：睡前/晨起/日间可差 10 bpm |
| `RPE_session` | `internal_load_au` | **双向**：受期望/情绪/人群影响；⛔ 与 %HRR 不可互换（不同轴上的量） |
| `wellness_HI` | `readiness` | **单向乐观**：与客观指标不相关（Saw 2016: 56 研究）⇒ 把 HI 好转读成身体好转 |
| `wellness_sleep` | `sleep_quality` | **双向**：锚点是**感觉**不是**时长** —— 睡 9 h 仍觉没睡好（真低）与睡 5 h 但自觉还行（假高）两个方向都会出现 |
| `TQR` | `readiness` | **双向**，但 ⭐ Saw 2016 实测它比多数**客观**量更灵敏 ⇒ 不是「因为主观所以更差」 |
| `HRV_lnRMSSD` | `vagal_tone` | **双向**：受体位/呼吸频率/前一晚饮酒影响 |
| `HR_rest_am` | `HR_rest_true` | **假一致**：与 HRV 同步漂移时**看起来**一致；⛔ 两者相关弱（Manresa-Rocamora 2021: SMD 0.04） |
| `device_agreement` | `measurement_truth` | **假一致**：两台都错成一样时**看起来**一致 ⇒ 一致性 ≠ 正确性 |

**不变式（`run_loadmon.py --coverage` 会红）**：任一条 `proxy_of` 非空的 `OBS` 若 `err_mode` 为空 ⇒ `VOCAB` 不变式破 ⇒ `rc=2`。
（✅ 此闸**已自证**：建目录过程中它**真的红过一次** —— `wellness_sleep` 起初缺 `err_mode`，
`--coverage` 报 `wellness_sleep:proxy-without-err_mode`、`rc=2`；补上后 `rc=0`。见 §7.4。）

---

## 2. 算子与算子律（⛔ 不是形容词，是方程或单调性约束）

三族。每族只改 `θ` 的**一个位置**，故三族给出**可区分的**预测。

| 族 | 方程 | 改的是 | 症状 |
|---|---|---|---|
| **Ω_TRIMP** 外部→内部 | `TRIMP_banister = D · ΔHR · y(ΔHR, sex)`，`y = 0.64e^{1.92ΔHR}`(男)/`0.86e^{1.67ΔHR}`(女) | 强度**加权曲线** | 同一课时长，强度分布不同 ⇒ 负荷不同 |
| **Ω_RPE** 主观→内部 | `sRPE_load = duration_min × RPE`（Foster 1998） | RPE 那一路的**双线性** | 时长减半 = 负荷减半（**尺度不变**） |
| **Ω_SPIKE** 单次课尖峰 | `spike = L_本课 / max(L_{前 30 d})` | 参考窗是**最长课**不是均值 | 一次长课就能触发，即使周总量不变 |

### 2.1 十条算子律（`check_operator_laws`，每条都能被喂坏样本打红）

| 律 | 命题 |
|---|---|
| **L1** | Banister TRIMP 在时长上严格递增 |
| **L2** | Banister TRIMP 在强度上严格递增 |
| **L3** | ⭐ 女性权重 ≥ 男性权重，且**在生理域内某处严格大于**（两曲线交点 `ΔHR* = ln(0.64/0.86)/(1.67−1.92) = 1.1819`，**在 [0,1] 之外 ⇒ 不可达**） |
| **L4** | Edwards TRIMP 在强度**重分布**下递增，且区间权重严格递增 |
| **L5** | sRPE 对时长与 RPE **一次齐次**，且零时长为 0 |
| **L6** | monotony **尺度不变**（`mon(week) == mon(c·week)`） |
| **L7** | strain 在负荷上**一次齐次**（`strain(3·week) == 3·strain(week)`） |
| **L8** | ⭐⭐ **ACWR 耦合符号律**：`sign(coupled − uncoupled) == sign(chronic_excl_mean − acute_mean)` |
| **L9** | 单次课尖峰：`prior_max ≤ 0` 时**未定义**（抛 `ValueError`），相等时 == 1.0 |
| **L10** | ACWR 在恒定历史上 == 1.0（两条口径都给 1.0） |

### 2.2 ⭐ L8 是本包自己的**推导**（一条参数自由的代数恒等式）

出处 = **Lolli 2019 指出耦合**，而**符号**是本包给的。等价说法：

> **急性高于基线时 `uncoupled` 更大**（更灵敏）；**急性低于基线（减量周）时 `coupled` 更大**（会说减量更危险）。

⇒ 这正是 Impellizzeri 2019/2020 说 ACWR「把**减量周**读成高风险」的**代数根**。
⇒ 它的价值：符号律**恒真**，而与三条互相矛盾的文献**都不冲突**。

**每条律的区分力已自证**（`--laws-selftest`）：9 个已知坏算子**各自恰好**打红**预期的**律，其余全部保持绿。
⛔ 若一个坏算子打红了**多条**、或一条都没红，本层会红。

| 坏算子 | 预期的红 | 实际的红 |
|---|---|---|
| `no_duration` | L1 | L1 |
| `no_intensity` | L2 | L2 |
| `sex_ignored` | L3 | L3 |
| `edwards_nonmonotone` | L4 | L4 |
| `srpe_additive` | L5 | L5 |
| `monotony_scaled` | L6 | L6 |
| `strain_additive` | L7 | L7 |
| `acwr_swapped` | L8 | L8 |
| `spike_returns_one` | L9 | L9 |

---

## 3. 事实表（18 条：每条 = 一手出处 · 容差 · 具名坏输入）

**五个 tier 的语义**（⛔ 不是装饰，`run_loadmon.py` 逐条打出）：

- **REPRO** 复现：模型输出 vs 发表值，有数值容差，**承重**。
- **CONFORM** 符合：断言的是一条**发表的闭式/阈值/序关系**，不是数值复现。
- **CALIB** 标定：拿文献数值对齐**我自己的参数** ⇒ ⛔ **不承重**（可能是循环的，逐条披露）。
- **PRED** 预测：模型给出、文献**未**给的量 ⇒ 待外部核。
- **LIMIT** 局限：**自退役**的断言 —— 缺机制被补上时它**应变红**。

| id | tier | 断言 | 一手出处 | 容差 |
|---|---|---|---|---|
| **M1** | CONFORM | Banister 两曲线在生理域 `ΔHR∈[0,1]` 内 **F ≥ M**，且某处严格 F > M | Banister & Hamilton 1985（题录级，经综述转述） | `min(F−M) ≥ 0` 且 `max(F−M) > 0` 且交点 > 1.0 |
| **M2** | CALIB | 90 min / HRmax 200 / HRrest 60 / HRavg 150 → TRIMP | Banister & Hamilton 1985（工作例，教学源转述） | ±2 AU ⚠ **已披露循环** |
| **M3** | CONFORM | Edwards 区间权重 1,2,3,4,5 **严格递增** + 单区闭式 | Edwards 1993（题录级） | exact |
| **M4** | CONFORM | Banister 与 Edwards 共享**结构**（同序、同零点） | Banister 1985 || Edwards 1993 || Haddad 2012 JSC 26(1):206-209 | 6/6 布尔 |
| **M5** | REPRO | sRPE 对时长/RPE **一次齐次**（双线性） | Foster 1998 MSSE 30(7):1164-1168 doi:10.1097/00005768-199807000-00023 | 1e-9 |
| **M6** | CONFORM | monotony 切点 2.0；**全平周 ⇒ +inf** | Foster 1998（同上） | 阈值 2.0 |
| **M7** | **LIMIT** | strain 6000 AU **不可搬运**（单位依赖） | Foster 1998（同上） | 结构断言 |
| **M8** | REPRO | ⭐ **ACWR 耦合符号律**（代数恒等式，0 违例） | Lolli 2019 BJSM 53(15):921-922 || Windt & Gabbett 2019 || Coyne 2019 IJSPP | 0 违例 |
| **M9** | CONFORM | 恒定历史上 ACWR（两口径）== 1.0 | Lolli 2019 || Coyne 2019 | 1e-12 |
| **M10** | CALIB | ACWR 分带 0.8/1.3/1.5/2.0 + **U 形低端腿 RR=3.57** | Gabbett 2016 BJSM 50(5):273-280 || Maupin 2020（系统综述） | exact |
| **M11** | REPRO | ⭐ **单次课尖峰报警而周 ACWR 不报**（结构分歧） | Frandsen 2025 BJSM 59(17):1203-1210 doi:10.1136/bjsports-2024-109380 | 结构断言 |
| **M12** | CONFORM | PROV 角色锁死 + 两处差异**记而不改** | Frandsen 2025 || A2 §D1/§D14 || 题录级 | 结构断言 |
| **M13** | **LIMIT** | IR 的 tau（42/12 d）是**约定非标定**，输出对它敏感 | Hellard 2006（经 PLoS ONE 2025 综述转述） | sens>5% 且 n_obs<60 且未当标定 |
| **M14** | CONFORM | 历史 < chronic 窗时 ACWR **未定义**（None，⛔ 不许填 1.0） | Gabbett 2016 | 结构断言 |
| **M15** | CONFORM | Hooper Index 定义域 **[4,28]** | Hooper 1995 MSSE 27:106-112 | exact |
| **M16** | CONFORM | TQR 量表 6–20，切点 ≥13（⛔ 不许取到 20） | Kentta & Hassmen 1998 Sports Med 26(1):1-16 | 阈值 ∈ [13,20) |
| **M17** | CONFORM | HRV 引导的效力**是一个 CI 问题**（只有迷走 HRV 的 CI 不跨 0） | Manresa-Rocamora 2021 IJERPH 18(19):10299 | CI vs 0 + 基线窗锁死 |
| **M18** | CONFORM | 主观与客观**不可互推**（\|r\|≤0.30，且无跨路代理） | Saw 2016 BJSM 50(5):281-291 doi:10.1136/bjsports-2015-094758 | \|r\|≤0.30 且无 crossed proxy |

### 3.1 两条 **LIMIT**（自退役）：它们**故意**是红的种子

- **M7**：同一份训练，只因负荷的「单位尺度」不同（`load_scale=1` vs `1000`），strain 就从
  27.20 AU（阈下）变成 27196.53 AU（阈上）。⇒ 6000 AU 只有在**该文献自己的 AU 定义**下才有意义；
  跨口径（sRPE ↔ TRIMP ↔ TSS）搬运它是一个**静默**的错。
  `self_retires_when`：若本包把所有内部负荷统一到一条**有量纲标定**的量（由 VO2 或 HR 定义、单位不再任意），
  使 6000 AU 变成可搬运的阈值 ⇒ **本 fact 应变红** ⇒ 改写成 REPRO。
- **M13**：`tau1=42 d / tau2=12 d` 是 **Coggan PMC 的约定**，⛔ 不是标定值；输出对它敏感
  （`tau2` +20% ⇒ 10 日 ATL 变 **11.70%**）。本包**不拟合 tau** ⇒ 不受 Hellard 2006 病态性影响。
  ⚠ **喂靶诚实说明**：本条「敏感度那一臂」（sens>5%）在 `tau2` 的**整个定义域**上都成立
  （`ATL ≈ 100·t/τ2` 的小 t 极限下相对敏感度恒 ≈ 16.7%）⇒ **无法**用扰动 `tau2` 打红；
  故两条坏输入打的是**前提的两臂**（拟合观测数 / 是否把 tau 当已标定）。
  ⛔ 这不是「喂不红」，是**长度量不同**。

---

## 4. ⭐ ACWR 口径钉死（交付要求：⛔ 不是扔一个 ACWR 数）

### 4.1 四种口径（`ACWR_CALIBERS`，`acwr_caliber` 是 **CTRL**）

| 口径 | 定义 | 备注 |
|---|---|---|
| `coupled` | 急性均 / 慢性均，⭐ **慢性窗含急性窗** | Lolli 2019 的原始耦合形态 |
| `uncoupled` | 急性均 / 慢性均，⭐ **慢性窗扣除急性窗** | Lolli 2019 建议 |
| `ewma` | `EWMA_7 / EWMA_28`，`λ = 2/(N+1)` | Williams 2017 / Murray 2017 |
| `single_session_spike` | 本课负荷 / 前 30 d 最长课 | Frandsen 2025 |

⛔ **本包不在「未声明口径」下输出任何 ACWR 数**：默认 `caliber="coupled"` 写进 `LoadParams` 并**打印在 banner 上**；
`acwr_pair_calib(loads, acute, chronic, misreading)` 还额外提供**三种误读**（`swap` / `no_uncouple` / `sum_ratio`），
供坏输入打红用。

### 4.2 ⭐ 两种外部观点**都记**（⛔ 不许只引一边）

- **① Lolli 2019 BJSM 53(15):921-922 doi:10.1136/bjsports-2017-098110 (PMID 29101104)**
  —— 急性窗被**含在**慢性窗内（部分-整体）⇒ 两条口径之间出现**虚假相关**（r ~ 0.50，模拟 n=1000）；
  建议用 **uncoupled**。同一作者的第二篇 **Lolli 2019 BJSM 53(24):1510-1512** 进一步主张 ACWR 是
  **不正确的标度指数** / 不必要的归一化。
- **② 反驳侧（同议题的相反意见，必须并记）**：
  - **Windt & Gabbett 2019 BJSM 53(16):988**「Is it all for naught?」—— **承认** r~0.50 的虚假相关，
    但**仍为 ACWR 辩护**。
  - **Coyne 2019 IJSPP 14(10):1447-1454 doi:10.1123/ijspp.2018-0874** —— 实测 coupled 与 uncoupled 之间
    `g = 0.04–0.21`（近乎可忽略）、`r = .88–.99`（近乎完全相同）⇒ 主张耦合的**实际**风险**低**。

⚠ **本包的表述边界**：**M8 断的是 coupled 与 uncoupled 的「符号」关系（一条纯代数恒等式），
⛔ 不是它们的「效应量」大小** —— 故这条律与上面**三条互相矛盾的文献都不冲突**：
符号律恒真，而「差多少」才是 Coyne 与 Lolli 的分歧所在。

### 4.3 ⭐ 单次课尖峰 > 周 ACWR（Frandsen 2025，交付要求逐字记录）

**Frandsen 2025 BJSM 59(17):1203-1210 doi:10.1136/bjsports-2024-109380（题录级，Garmin-RUNSAFE）**：

- 单次课**距离**尖峰 >100% → **HRR 2.28 (1.50–3.48)**；>30–100% → **1.52 (1.16–2.00)**；>10–30% → **1.64 (1.31–2.05)**；
- **ACWR 呈负/看似保护**的剂量-反应；**周比无显著关系**。

**本包在同一批自造输入上把这个结构分歧算了出来（⛔ 不是复现 HRR 的数值）**：

| 场景 | 单次课 | spike | coupled ACWR | uncoupled ACWR |
|---|---|---|---|---|
| **A** | 180 AU（= 3.0 × 前 30 d 最长 60） | **3.0000**（>1 告警） | 1.2000 | 1.2857（都 < danger 1.5） |
| **B** | 108 AU（= 1.8 × 60，正落在 Frandsen 的 >30–100% 档） | **1.8000**（已告警） | **1.0833**（＜ danger 1.5，不报警） | — |

⭐ 反解：要让 **coupled ACWR 达 1.5**，**急性周 7 天必须全升到 108.00 AU/d（1.80× 基线）**。
⇒ **同一次课**上，尖峰比与周 ACWR 给出**相反**的判决 —— 这正是 Frandsen 说「单次课尖峰 > 周 ACWR」的**结构**。

---

## 5. STOP-3 交叉核对：与 A2 §D1 / §D14 的**逐名**对照

> 读的是 `docs/marathon/A2-DOMAINS-EXTERNAL-20261016.md` 的 D1/D14 两节（逐字）。

### 5.1 §D1 外部名表对照

| A2 §D1 逐字名字 | 本包 | 状态 |
|---|---|---|
| TRIMP（Banister/Edwards/Lucia 三版） | `TRIMP_banister` / `TRIMP_edwards` / `TRIMP_lucia` | ✅ 三名全在（⛔ `TRIMP_lucia` **只有名字，无算子/无 fact** ⇒ 见 §5.3） |
| TSS / rTSS | `TSS` | ✅ 在（VOCAB-only，⛔ 无算子/无 fact） |
| **sRPE**（= 时长 × RPE） | `sRPE_load` | ✅ 在，**且是算子 Ω_RPE + fact M5** |
| **ACWR**（coupled/uncoupled） | `ACWR_coupled` / `ACWR_uncoupled`（+ `ACWR_ewma`） | ✅ 在，**且 4 口径钉死（§4.1）** |
| EWMA | `ACWR_ewma` + A3 的 `M.ewma/acwr_ewma` | ✅ 在（复用 A3） |
| monotony | `monotony` | ✅ 在，算子 + M6 |
| strain（Foster） | `strain` | ✅ 在，算子 + M7 |
| **CTL/ATL/TSB**（Banister 冲激-响应） | `CTL` / `ATL` / `TSB` + `tau1/tau2` | ✅ 在（复用 A3 `M.impulse_response`），M13 钉住 tau 未标定 |
| 单次课尖峰（vs 前 30 d 最长课） | `single_session_spike` | ✅ 在，算子 + M11 |
| （A2 未点名，本包自填） | `weekly_load` · `acute_load` · `chronic_load` · `HRR_pct` · `internal_load_au` · `acwr_caliber` · `acwr_window_acute/chronic` | ⭐ **自填**（ACWR 中间量，A2 名表未列） |

### 5.2 §D14 外部名表对照

| A2 §D14 逐字名字 | 本包 | 状态 |
|---|---|---|
| HRV | `HRV_lnRMSSD` / `HRV_baseline` / `HRV_CV` | ✅ 在（M17） |
| HR | `hr_avg` / `hr_max_obs` / `HR_rest` / `HR_rest_am` | ✅ 在 |
| 睡眠 | `sleep_dur` / `sleep_eff` / `wellness_sleep` | ✅ 在 |
| **sRPE** | `sRPE_load` / `sRPE_daily` | ✅ 在（⭐ D1 与 D14 的**共用**量，M5 覆盖） |
| **wellness** | `wellness_HI` + 4 单题（sleep/fatigue/stress/soreness） | ✅ 在（M15） |
| **TQR** | `TQR` | ✅ 在（M16） |
| **ACWR** | 同 §D1（4 口径） | ✅ 在 |
| **数据质量** | `n_valid_days` / `missing_rate` / `adherence_rate` / `unit_consistency` / `device_agreement` / `ewma_warmup` | ✅ 在（M14 是其中最硬的一条） |
| TRIMP | 同 §D1 | ✅ 在 |

### 5.3 ⛔ 诚实缺口（VOCAB 有名字，**本包未给算子/未给 fact**）

- **`TSS` / `rTSS`**：需 FTP / 阈值配速**在先**（骑车/跑步两套），本包拿不到个体阈值 ⇒ ⛔ 只登记名与协议，
  **不造算子**（否则就是拿模型记忆当出处）。
- **`TRIMP_lucia`**：以**通气阈(VT)/呼吸补偿点(RCP)**切 3 区，**需气体交换测量**，日常不可得 ⇒ 同上。
- **`mood_BRUMS` / `perceived_recovery` / `surface` / `elev_gain_m`**：名与协议在，**无断言**（无一手阈值可锚）。

### 5.4 ⭐ 两处 STOP-3 差异：**记进字段，⛔ 不擅自选一个**（M12 断言它俩都还活着）

| # | A2 逐字 | 题录级来源 | 处置 |
|---|---|---|---|
| ① | 「Garmin-RUNSAFE **7605 人**」 | Frandsen 2025：**5,205 runners**（588,071 sessions，1,820 injuries） | ⚠ **未和解**：相差 2400。⛔ 本包**不**改用哪个；记为未和解，待一手全文 |
| ② | 「极端马拉松样本见 U 形（ACWR<0.8 与 **>1.1** 都高）」 | Maupin 2020 分带的高端起点是 **>1.30**（sweet spot 0.80–1.30） | ⚠ **未和解**：两个数出自**不同的源**（A2 那行没有点名具体研究）。⛔ 本包不把 1.1 改成 1.3、也不把 1.3 改成 1.1 |

⭐ **M12 的机制**：`PROV` 每条有 `role ∈ {ANCHOR, EXPECT, THRESH}` 且**被锁死** —— 把一条标定锚/阈值
**提升**成承重期望（EXPECT）是**静默**的错（文本里读起来一样正常）。`role promotions=[]` 是断言。
M12 的坏输入之一正是 `{'prov_override': {'gabbett_danger': 'EXPECT'}}`（伪造提升）与 `{'prov_reconciled': 'collapse'}`（把差异抹平）。

---

## 6. 可跑的判据（交付要求：一条命令 + 期望输出 + **实跑输出 + rc**）

### 6.1 命令

```bash
python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py              # 全部 facts + 算子律
python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --selftest   # 每条的具名坏输入（必须变红）
python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --meta       # ⭐ 负控的负控（无关扰动必须仍绿）
python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --laws-selftest  # ⭐ 喂已知坏算子给算子律
python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --coverage   # 喂靶面覆盖 + 名字表不变式
```

### 6.2 退出码语义（与 A3 的 `sim/run_all.py` 同形）

| rc | 含义 |
|---|---|
| **0** | 每条 fact 都 PASS，且**没有** SKIP/ERROR，且所有算子律成立，且所有 fact 过**双向**负控 |
| **1** | 至少一条 fact FAIL（或其算子律 FAIL），或**某条 fact 的双向负控没过**（⇒ 该事实**未被自证**） |
| **2** | 至少一条是 SKIP/ERROR（"没跑" ⛔ 不等于 "通过"），或自检契约被违反，或**计数闸下界被破坏**（`len(FACTS) < FACTS_FLOOR`） |

### 6.3 四条自检层（准则 10 的「负控的负控」）

1. **第 1 层 control**：好参数 ⇒ 全绿（证它**能**绿）。
2. **第 2 层 selftest**：每条喂**具名坏输入** ⇒ 必须变红（证它**能**红）。
3. **第 3 层 meta-selftest**：每条喂**无关扰动** ⇒ 必须**仍绿**（证第 2 层的红**不是自动的**）。
   ⚠ 只有第 2 层时，一个「永远打印 RED」的坏 harness 也会全绿通过 —— 第 3 层拦的就是它。
4. ⭐ **第 4 层 laws-selftest**：把**已知坏算子**喂给算子律 ⇒ 该红的红、**其余必须仍绿**（证每条律**有区分力**）。

⭐ **第 3 层还要求「那条无关扰动是**真的**」**：⛔ 空扰动 `{}` 或恰好恒等的扰动 ⇒ 那条绿**不算证据**。
本包对每条 fact 的 no-op 都记一个 **`witness`** = 「这条扰动**确实动过**的**别的** fact 的 id」。

### 6.4 实跑输出（2026-10-16 13:5x 实跑，逐字；rc 逐条标）

#### ① `run_loadmon.py` —— **rc=0**

```
==============================================================================
LOAD-MONITOR  DOMAIN PACK  --  D1 负荷与强度分布 + D14 监测与数据
==============================================================================
VOCAB            : 59 个名字 / 6 组 (floor 6) / CTRL=15 OBS=18 / A2-NEW=51
                     外部负荷    : 11
                     内部负荷    :  6
                     派生与口径   : 20
                     主观监测    :  9
                     客观监测    :  7
                     数据质量    :  6
FACTS            : 18 (floor 18)
BAD INPUTS       : 40 (覆盖 18/18 条 fact)
NO-OP PERTURB.   : 18
OPERATOR LAWS    : 10
BAD IMPLS        : 9 (喂给算子律的已知坏算子)
PROV registry    : 30 格 / 未和解 2 格
------------------------------------------------------------------------------
[... 此处省略的 = 18 条 fact 的逐条 [PASS] 三行块与 10 条算子律的逐条块，共 ~100 行；
     ⛔ 上面与下面每一行都是实跑逐字复制，"[...]" 标记我删掉的那段，⛔ 不是原文里的字符 ...]
------------------------------------------------------------------------------
10/10 laws PASS
------------------------------------------------------------------------------
CONTROL TABLE -- 每条事实的双向负控（⭐ 落成字段，⛔ 不是散文）
  id   bad red FAIL noop green reddened noop_ok pert_real  witness
  M1     2   2    2    1     1     True    True      True  M3
  M2     2   2    2    1     1     True    True      True  M6
  M3     2   2    2    1     1     True    True      True  M1,M2
  M4     2   2    2    1     1     True    True      True  M10
  M5     1   1    1    1     1     True    True      True  M15
  M6     2   2    2    1     1     True    True      True  M16
  M7     2   2    2    1     1     True    True      True  M10
  M8     3   3    3    1     1     True    True      True  M17
  M9     1   1    1    1     1     True    True      True  M16
  M10    4   4    4    1     1     True    True      True  M7
  M11    2   2    2    1     1     True    True      True  M15
  M12    2   2    2    1     1     True    True      True  M7
  M13    2   2    2    1     1     True    True      True  M1
  M14    3   3    3    1     1     True    True      True  M6
  M15    3   3    3    1     1     True    True      True  M10
  M16    3   3    3    1     1     True    True      True  M15
  M17    2   2    2    1     1     True    True      True  M10
  M18    2   2    2    1     1     True    True      True  M6
  ⭐ 三条件全过的事实: 18/18  (⛔ 未全过 = [])
    ⭐ reddened=False ⇒ ⛔ 不许写成 PASS（喂不红的判据没有区分力）
------------------------------------------------------------------------------
18/18 facts PASS   (fail=0 skip=0 error=0)
  ^ denominator = 18 = len(FACTS), floor 18; VOCAB groups = 6, floor 6
operator laws rc=0
==============================================================================
```

⭐ **读数（逐条读上表，⛔ 非另写尺子）**：

- **facts：18/18 PASS**（`fail=0 skip=0 error=0`）· **算子律 10/10 PASS**。
- **坏输入 40 个，覆盖 18/18 条 fact**，**每一个都真的把对应 fact 打红了**
  （`bad == red`，且 `FAIL == red`，即**没有哪条只靠 ERROR 变红** —— 见 §6.6）。
- **no-op 18 条，全部保持绿**（`noop=1 green=1` 每条）。
- **每条 no-op 的 `witness` 都非空**（最右列），即那条扰动**确实动过别的量**
  ⇒ 「保持绿」**⛔ 不是**空喂换来的恒真。
- **三条件全过 18/18**（`reddened ∧ noop_ok ∧ perturbation_real`）。

#### ② `run_loadmon.py --selftest` —— **rc=0**

```
DOUBLE-SIDED CONTROL -- 每条事实的三个条件（能红 / 无关下能绿 / 扰动是真的）
  id   bad red FAIL noop green reddened noop_ok pert_real     ok  witness
  M1     2   2    2    1     1     True    True      True   True  M3
  [... 中间 16 行逐字省略，内容与上面 §6.4① 的控制表逐字相同；18 行全 True / 全部 witness 非空 ...]
  M18    2   2    2    1     1     True    True      True   True  M6
------------------------------------------------------------------------------
  control rc=0 (expect 0) ; coverage rc=0 (expect 0)
  SELFTEST: OK -- 18 条 fact 全部过**双向**负控（坏输入下变红 · 无关扰动下保持绿 · 且那条扰动确实动过别的量）。
```

#### ③ `run_loadmon.py --meta` —— **rc=0**

```
  M1: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=M3]
  [... 中间 16 行逐字省略 ...]
  M18: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=M6]
------------------------------------------------------------------------------
  META-SELFTEST: OK -- 18/18 条事实各有 ≥1 条无关扰动，全部保持 PASS，
  **且每条扰动都真的动过至少一条别的事实**⇒ 第 2 层的红是**输入驱动**的，不是 harness 无条件打印的。
```

#### ④ `run_loadmon.py --laws-selftest` —— **rc=0**

```
  基线（好算子）: 10/10 律绿
  [ok ] no_duration          expected_red=['L1'] actually_red=['L1']
  [ok ] no_intensity         expected_red=['L2'] actually_red=['L2']
  [ok ] sex_ignored          expected_red=['L3'] actually_red=['L3']
  [ok ] edwards_nonmonotone  expected_red=['L4'] actually_red=['L4']
  [ok ] srpe_additive        expected_red=['L5'] actually_red=['L5']
  [ok ] monotony_scaled      expected_red=['L6'] actually_red=['L6']
  [ok ] strain_additive      expected_red=['L7'] actually_red=['L7']
  [ok ] acwr_swapped         expected_red=['L8'] actually_red=['L8']
  [ok ] spike_returns_one    expected_red=['L9'] actually_red=['L9']
------------------------------------------------------------------------------
  LAWS-SELFTEST: OK -- 9 个已知坏算子**各自恰好**打红预期的律，其余全部保持绿 ⇒ 每一条算子律都有**区分力**。
```

#### ⑤ `run_loadmon.py --coverage` —— **rc=0**

```
COVERAGE -- 喂靶面覆盖检查 + 名字表不变式
  facts               : 18  (floor 18)
  facts with bad input: 18/18
  facts with no-op    : 18/18
  LoadParams knobs    : 29
  knobs exercised     : 29/29 -> [...29 个全列...]
  override targets    : all keys resolve to real LoadParams / M.Params fields
  VOCAB 不变式        : 59 条全过（6 组齐 / 字段非空 / kind 合法 / OBS 代理量都带 err_mode）
  代理量              : 10 条 -> ['hr_avg', 'hr_max_obs', 'HR_rest', 'RPE_session', 'wellness_HI',
                        'wellness_sleep', 'TQR', 'HRV_lnRMSSD', 'HR_rest_am', 'device_agreement']
  代理量已披露方向    : 10/10  (⛔ 未披露方向的: [])
------------------------------------------------------------------------------
  coverage rc=0  (0=满覆盖 / 1=有未覆盖旋钮 / 2=有 fact 无坏输入或键名打空)
```

### 6.5 五条命令的 rc 汇总（本轮实跑）

| 命令 | rc |
|---|---|
| `run_loadmon.py` | **0** |
| `run_loadmon.py --selftest` | **0** |
| `run_loadmon.py --meta` | **0** |
| `run_loadmon.py --laws-selftest` | **0** |
| `run_loadmon.py --coverage` | **0** |

### 6.6 ⚠ 红有两种形态，强度**不同**，必须分开读（照 A8 的教训）

- `status=FAIL`：喂进去的输入**结构合法**，而**被断言的那条命题**不成立 ⇒ **强证据**（断言真的有区分力）。
- `status=ERROR`：喂进去的输入**违反算子自己的不变量**（如 `acwr_caliber='rolling_mean'` 不是四种之一、
  `single_session_spike` 的 `prior_max ≤ 0`），于是在**构造层**抛异常 ⇒ ⛔ 它证明的是**校验器在工作**，
  **不是**断言会红。**一条只靠 ERROR 变红的断言 = 从未被证明会红。**
- **本包的逐条计数（读 §6.4 控制表，⛔ 非另写尺子）**：
  `M1 2/2 · M2 2/2 · M3 2/2 · M4 2/2 · M5 1/1 · M6 2/2 · M7 2/2 · M8 3/3 · M9 1/1 · M10 4/4 ·
  M11 2/2 · M12 2/2 · M13 2/2 · M14 3/3 · M15 3/3 · M16 3/3 · M17 2/2 · M18 2/2`，
  每条的 `FAIL` 列 == `red` 列 ⇒ **无 FAIL 的 fact：无**（没有哪条只靠 ERROR 变红）。

### 6.7 自检**真的红过一次**（三处，留作闸**有区分力**的证据，⛔ 不抹掉）

1. ⭐ **`--coverage` 抓到我自己的名字表漏洞**：最初 `wellness_sleep` 是 `proxy_of='sleep_quality'`
   而 `err_mode` 为空 ⇒ `--coverage` 报 `wellness_sleep:proxy-without-err_mode`、`rc=2`。
   补上 `err_mode`（见 §1.1 那行）后 `rc=0` ⇒ **名字表不变式这道闸不是恒真的**。
2. ⭐ **`run_loadmon.py` 抓到 M7 自 FAIL**：`load_scale` 默认原为 `1.0`，于是
   `strain(week×1.0)` 与「低尺度那一臂」**相等**，`lo < thr ≤ hi` 被破坏 ⇒ M7 变 FAIL。
   把默认改成 `1000.0`（并在代码里写明为什么）后 M7 PASS。
   ⇒ **LIMIT 的那条断言在它的前提不成立时，会自己变红**（这正是 LIMIT「自退役」想要的）。
3. ⭐ **计数闸的【下界】`FACTS_FLOOR=18` / `GROUPS_FLOOR=6`**（照 `medicine/run_medicine.py` 的形状）：
   `18/18 facts PASS` 里的 **18 = `len(FACTS)` 是相对量** ⇒ 若某条 fact 因**条件性注册**被静默移除，
   会打成 `17/17 PASS` 而**仍然全绿**。**双向喂靶实测**（⛔ 不是读代码推理）：

   | 喂进去的样本 | `run_suite` rc | `check_coverage` rc |
   |---|---|---|
   | `len(FACTS)=17`（**移除**最后一条 = 已知坏样本） | **2** ✓（`!! 计数闸下界被破坏: ['facts 17 < floor 18']`） | **2** ✓ |
   | `len(FACTS)=19`（**多于** floor = 已知该绿） | 0 ✓ | 0 ✓ |

   ⇒ **两个方向都夹住了**（准则 05）：下界**不是等式**（合法增长 19 不误刹），
   而**塌到下界以下必红**（17 ⇒ rc=2，⛔ 不是 `17/17 PASS` 的绿）。
   ⚠ **覆盖面边界**：构造期失败会**抛异常** ⇒ 走 rc=2（"没跑" ≠ "通过"）
   ⇒ 本下界覆盖的是「**条件性静默移除**」，⛔ 不是构造失败。
   ⚠ **两处调用**：`floor_violations()` 一处定义、`run_suite` 与 `check_coverage` **两处**调用 ——
   ⛔ 只改一处会让另一条路静默（准则 23：我枚举了「该用在哪几处」并全用上）。

---

## 7. ⛔ 未核 / 未取得（⛔ 不许把「判不了」写成结论）

### 7.1 全部来源都是**题录级**（`SOURCE_TIER`，逐字）

> **题录级(BIBLIOGRAPHIC)：作者·期刊·年·DOI 取自 WebSearch 命中，⛔ 未读全文
> ⇒ 数值型断言只用可唯一确定的闭式/阈值**

`wigolo` MCP 整个网络层当前**不通**，本轮改用**内置 `WebSearch`**（已验证可用）取题录。
⇒ **本包没有任何一条来源读过全文**。下列各条**尤其**是「题录级 + 二手转述」，⛔ 不许当作已核：

| 来源 | 未核的部分 |
|---|---|
| **Banister & Hamilton 1985** | 原始 TRIMP 方程**经多篇综述转述**，未读原文；`y` 的系数 (0.64/1.92/0.86/1.67) 只见于转述 |
| **Edwards 1993** | 原始区间权重表 **1,2,3,4,5** 经转述，未读原文 |
| **Haddad 2012 JSC 26(1):206-209** | 「Banister 与 Edwards 收敛效度 r=0.80–0.99」为**转述**；原始课表数据未取得 ⇒ M4 只断**结构**，⛔ 不复现 r |
| **Hellard 2006** | 「4 参冲激-响应需 **>60 观测**才稳定」为**经 PLoS ONE 2025 综述转述**，未读原文 |
| **Frandsen 2025 BJSM 59(17):1203-1210** | HRR 数值 (2.28 / 1.52 / 1.64) 与 n（5205/588071/1820）在 WebSearch 命中层面确认，**未读全文**；DOI `10.1136/bjsports-2024-109380` |
| **Maupin 2020（系统综述）** | OR (4.00/1.69/0.59) 与 RR (3.57) 见命中摘要，**卷/页未取得** ⇒ §3 表里只写「Maupin 2020（系统综述）」 |
| **Williams 2017 BJSM 51(3):209-210** | 「Menaspa 例：EWMA 给 1.25/1.41/1.55，滚动全给 1.43」为转述 |
| **Murray 2017 BJSM 51(9):749-754** | 「EWMA 比滚动平均更灵敏」为转述；⚠ 常被**误引为 Williams 2017**（已在 `PROV` 里标注） |
| **Hooper 1995 MSSE 27:106-112** | 4 题定义域（4–28）见转述 |
| **Kentta & Hassmen 1998** | 「TQR ≥ 13–15」是**实用转述（二手）**，`PROV['tqr_practical']` 已标 ⚠ 二手 |
| **Manresa-Rocamora 2021 IJERPH 18(19):10299** | 三条 SMD 见命中摘要，未读全文 |
| **Saw 2016 BJSM 50(5):281-291** | 「56 项研究，主观与客观基本不相关」见转述 |

⭐ **本包对「未核」的处置**：凡是**数值型**断言，只用**可唯一确定的闭式或阈值**（如 `ΔHR* = 1.1819`、
TQR 定义域 [6,20]、Hooper 定义域 [4,28]、ACWR 分带 0.8/1.3/1.5/2.0）；
凡需要**原始数据**才能复现的量（Haddad 的 r、Frandsen 的 HRR、Maupin 的 OR/RR），
**只断结构/序关系，⛔ 不复现数值**，并在 fact 的 `detail` 里**逐条写明**。

### 7.2 检索通道状态（一手 vs 二手，分开记）

| 通道 | 状态 |
|---|---|
| `wigolo` MCP（`search`/`fetch`/`crawl`） | ⛔ **整个网络层不通**（本轮） |
| 内置 `WebSearch` | ✅ 可用（本轮**全部**题录来源走此路） |
| 任何一手全文（期刊 HTML/PDF） | ⛔ 未取（本轮无此通道） |

---

## 8. 文件清单

| 文件 | 字节 | 行 | 作用 |
|---|---|---|---|
| `README.md` | 37274 | 519 | 名字普查 · 算子律 · 事实表 · ACWR 口径 · STOP-3 对照 · 实跑输出 · 未核 |
| `model_loadmon.py` | 47336 | 833 | `LOADMON_VOCAB`(59) · `CTRL`(15) · `OBS`(18) · `PROV`(30) · 算子族 Ω_TRIMP/Ω_RPE/Ω_SPIKE · `check_operator_laws`(L1–L10) · `LoadParams`(29 旋钮) · `BAD_IMPLS`(9) |
| `facts_loadmon.py` | 56393 | 921 | 18 条 fact · `BAD_INPUTS`(40) · `NOOP_INPUTS`(18) · `FactControl`(双向负控) · `control_audit()` |
| `run_loadmon.py` | 23053 | 477 | 入口：打印**分母 + 下界** · `FACTS_FLOOR=18` / `GROUPS_FLOOR=6` · `--selftest` / `--meta` / `--laws-selftest` / `--coverage` · 退出码 0/1/2 |

⛔ 本目录**没有**改动 `docs/marathon/sim/**`（属 A3）；本目录对 A3 只**只读复用**（`import model as M`）。
