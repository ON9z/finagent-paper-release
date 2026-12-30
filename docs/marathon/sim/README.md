# marathon/sim —— 马拉松训练动力学的【可计算形式化】+ 模拟器

**建立**：2026-10-14 · A3（定律与模拟器）· 归属 `docs/marathon/sim/**`（A3 独占）
**团队 `/goal`**：`docs/marathon/GOAL.md` —— 判据只有一条：**算得出数、并被实测证伪**。

本目录不是文档，是**一个能跑的模拟器**。它把马拉松训练学写成 5 组动力学 + 4 种
ACWR 算法，然后用它们**复现 10 条已发表的定量事实**（每条带容差）。

---

## 可执行判据

```bash
python -X utf8 docs/marathon/sim/run_all.py
```

**期望输出**（末尾两行）：`10/10 PASS   (fail=0 skip=0 error=0)` · 进程退出码 `0`

逐条输出形态：

```
[PASS ] F1  riegel_daniels_marathon: sim=191.8min published=190.7min tol=+/-3%
[PASS ] F2  riegel_exponent_from_daniels_table: sim=1.0594 published=1.06 tol=+/-0.035
[PASS ] F3  marathon_pct_vo2max: sim=0.8166 published=[0.75,0.90] tol=band [0.75,0.9]
[PASS ] F4  glycogen_wall_distance: sim=30.0km published=[28,36]km tol=band [28.0,36.0]
[PASS ] F5  glycogen_supercompensation: sim=2.00x published=[1.5,3.0]x tol=band [1.5,3.0]
[PASS ] F6  acwr_four_method_spread: sim=spread=5.03x published=spread>=1.5x & uncoupled>coupled tol=>=1.5x
[PASS ] F7  w_prime_reconstitution: sim=tau=6.0min t95=18.0min wbal_min=6.27kJ published=tau in [5.0,10.0]min & t95<=30min tol=band+30min
[PASS ] F8  cardiac_drift_marathon: sim=6.9% published=[5%,10%] tol=band [0.05,0.1]
[PASS ] F9  taper_form_positive: sim=16.2 published=[+5,+25] tol=[+5,+25]
[PASS ] F10 acwr_sweet_spot_band: sim=steady_mean=0.98 overload_peak=2.05 published=steady in [0.8,1.3] & overload peak in [1.5,3.0] tol=[0.8,1.3]
------------------------------------------------------------------------------
10/10 PASS   (fail=0 skip=0 error=0)
```

**负控（自证，准则 10）**：

```bash
python -X utf8 docs/marathon/sim/run_all.py --selftest
```

期望输出（末尾）：`SELFTEST: OK -- all 10 facts each went red on their own named bad input, and the control stayed green.`（详见 §3）

退出码语义：`0` 全 PASS · `1` 有 FAIL · `2` 有 SKIP/ERROR（**「没跑」⛔ 不等于「通过」**）。

---

## 1. 模型说明

`model.py` —— 纯 Python（仅标准库），⛔ 无 GPU、⛔ 不依赖本仓其它模块。

| # | 动力学 | 核心方程 | 关键参数（默认） |
|---|---|---|---|
| 1 | Riegel 成绩幂律 | `T2 = T1·(d2/d1)^k` | `k = 1.06` |
| 2 | Daniels VDOT | `VO2(v) = -4.60 + 0.182258·v + 0.000104·v²`；`%VO2max(T) = 0.8 + 0.1894·e^{-0.012778T} + 0.2990·e^{-0.19326T}` | 二分求解 |
| 3 | Banister / Coggan 冲量-响应 | `CTL_t = CTL_{t-1} + (w_t - CTL_{t-1})/tau1`；`ATL_t = ATL_{t-1} + (w_t - ATL_{t-1})/tau2`；`TSB_t = CTL_{t-1} - ATL_{t-1}` | `tau1=42 d`，`tau2=12 d` |
| 4 | 临界功率 / W'bal（Skiba） | 高于 CP：`W'bal -= (P - CP)·dt`；低于 CP：`W'bal += (W' - W'bal)·(1 - e^{-dt/tau_W'})` | `CP=250 W`，`W'=20 kJ`，`tau_W'=6 min` |
| 5 | 糖原动力学 | 耗竭：`t_dep = G0 / ox_rate`；超量补偿：`G_ss = G0 · factor` | `G0=450 g`，`ox=3.0 g/min`，`factor=2.0` |
| 6 | 累积结构损伤（非线性） | `D_t = D_{t-1} + k·max(0, w-cap)^p - r·D_{t-1}` | `k=0.02`，`cap=100`，`p=1.5`，`r=0.08` |
| 7 | ACWR（**四法**） | 见 §3 | 急性 7 d / 慢性 28 d，阈值 1.5 |
| 8 | 心血管漂移 | `drift = bpm_per_degC · min(rise·h, plateau) / HR_base` | `11 bpm/°C`，`0.45 °C/h`，平台 `1.0 °C` |

### ACWR 四法（派生量口径主导结论 = 前作 M5 的展示位）

| 法 | 定义 |
|---|---|
| `rolling_coupled` | `acute_mean / chronic_mean`，**慢性窗含急性窗** |
| `rolling_uncoupled` | `acute_mean / chronic_mean`，**慢性窗剔除急性窗** |
| `ewma` | `EWMA7 / EWMA28`，λ = `2/(N+1)`（Williams 2017 口径） |
| `weekly` | 周负荷环比增长 ≥ 30% |

触发规则（与四法配对）：`ACWR ≥ 1.5` 或 `周增长 ≥ 30%`。

---

## 2. 复现的 10 条事实

| id | 事实 | 层 | 模拟值 | 已发表值 | 容差 |
|---|---|---|---|---|---|
| F1 | Riegel(k=1.06) 由 5K 20:00 推马拉松 ≈ Daniels VDOT-50 | REPRO | 191.8 min | 190.7 min | ±3% |
| F2 | 用 Daniels 表拟合幂指 k | REPRO | 1.0594 | 1.06 | ±0.035 |
| F3 | 马拉松配速处的 %VO2max | REPRO | 0.8166 | [0.75, 0.90] | 区间 |
| F4 | 糖原耗竭点（撞墙）距离 | REPRO | 30.0 km | [28, 36] km | 区间 |
| F5 | 糖原超量补偿倍数 | CONFORM | 2.00× | [1.5, 3.0]× | 区间 |
| F6 | ACWR 四法触发率离散度 | REPRO | 5.03× | 区间 [1.5, 8.0]（原文 2.06×） | 双边区间 |
| F7 | W' 低强度重建 | CONFORM | tau=6 min，t95=18 min | tau∈[5,10] min，t95≤30 min | 区间 |
| F8 | 马拉松全程心血管漂移 | CALIB | 6.9% | [5%, 10%] | 区间 |
| F9 | 减量后形态（TSB）转正 | REPRO | +16.2 | [+5, +25] | 区间 |
| F10 | ACWR 甜区与冲刺峰值 | REPRO | 稳态 0.98；冲刺峰 2.05 | [0.8,1.3]；>1.5 | 区间 |

**层（tier）语义**
- `REPRO` —— 模拟器输出与一条**独立**已发表关系相符（F1/F2 互相独立：Riegel 幂律 ⟷ Daniels 摄氧方程）。
- `CONFORM` —— 模型遵守一条已发表的**参数区间**（F5/F7：这里的"值"是区间不是数，只做一致性检验）。
- `CALIB` —— 已发表值是**标定锚点**（F8）。⚠ **这一层结构上不能证伪"映射系数选得对不对"**，只做自洽。

⚠ **F6 的可失败性只压在【一条】判据上**：`spread_ok`（双边区间 `1.5 ≤ spread ≤ 8.0`）。
F6 里另一半 `struct_ok = uncoupled > coupled` 是**恒真 by construction**（把急性窗从慢性分母里剔除
只会把比值抬高，它**不可能**为假）⇒ 它**不承重**，只是一条 sanity echo（见 `facts.py:200-207` 注释）。
⇒ 要打红 F6，只有一条路：把 spread 打出区间。

⭐ **最硬的三条**（非循环、双向夹逼）
- **F1**：Riegel 幂律与 Daniels 摄氧方程是**两套独立**的已发表关系，二者由 5K 20:00 → 马拉松在 **0.61%** 内一致。
- **F2**：`k` 不是抄来的常数，是从 Daniels 方程**生成的距离-成绩表**上做 log-log OLS 拟合出来的（1.0594 vs 1.06，误差 6e-4）。
- **F4**：撞墙距离是**涌现量** —— 输入是"肌糖原 450 g + 马拉松配速下 CHO 氧化 3.0 g/min"，输出 30.0 km，**没有把 30 km 写进任何参数**。

---

## 3. 自证（准则 10）：**逐条**喂靶 —— 每条事实都有自己的指名坏输入

`--selftest` 先跑**对照**（好参数，应全绿），再跑**负控**。⚠ 负控**不是**一个全局坏配置：
它对 **F1–F10 每一条**都喂一组**指名**的坏输入（`facts.py` 的 `BAD_INPUTS` 矩阵），
并逐条断言"这条真的红了"。**一个全局坏配置证明不了任何事** —— 在某一个坏配置下保持绿的事实，
同样可能是**恒真**（永远绿）。只有"被指名输入打红过"才叫**可失败**。

**实测输出**（`python -X utf8 docs/marathon/sim/run_all.py --selftest`，2026-10-14，`rc=0`）：

```
PER-FACT NEGATIVE CONTROL  (every injection below MUST go red)
------------------------------------------------------------------------------
  F1: {'riegel_k': 1.5} -> status=FAIL  RED (as required)
  F1: {'riegel_k': 0.5} -> status=FAIL  RED (as required)
  F1: {'daniels_enabled': False} -> status=ERROR RED (as required)
  F10: {'acwr_acute': 1, 'acwr_chronic': 2} -> status=FAIL  RED (as required)
  F10: {'acwr_acute': 28, 'acwr_chronic': 56} -> status=FAIL  RED (as required)
  F10: {'acwr_acute': 7, 'acwr_chronic': 14} -> status=FAIL  RED (as required)
  F2: {'daniels_dists_km': (1.5, 3.0)} -> status=FAIL  RED (as required)
  F2: {'daniels_enabled': False} -> status=ERROR RED (as required)
  F3: {'fault_pctmax_scale': 0.5} -> status=FAIL  RED (as required)
  F3: {'fault_pctmax_scale': 2.0} -> status=FAIL  RED (as required)
  F3: {'daniels_enabled': False} -> status=ERROR RED (as required)
  F4: {'cho_ox_rate_g_per_min': 0.75} -> status=FAIL  RED (as required)
  F4: {'cho_ox_rate_g_per_min': 8.0} -> status=FAIL  RED (as required)
  F5: {'supercomp_factor': 1.0} -> status=FAIL  RED (as required)
  F5: {'supercomp_factor': 9.0} -> status=FAIL  RED (as required)
  F6: {'acwr_threshold': 0.01} -> status=FAIL  RED (as required)
  F7: {'tau_wprime_min': 200.0} -> status=FAIL  RED (as required)
  F7: {'tau_wprime_min': 1.0} -> status=FAIL  RED (as required)
  F8: {'drift_bpm_per_degc': 0.0} -> status=FAIL  RED (as required)
  F8: {'drift_bpm_per_degc': 60.0} -> status=FAIL  RED (as required)
  F9: {'tau2': 200.0} -> status=FAIL  RED (as required)
  F9: {'tau2': 1.0} -> status=FAIL  RED (as required)
------------------------------------------------------------------------------
  facts with a named bad input : 10/10 -> F1,F10,F2,F3,F4,F5,F6,F7,F8,F9
  control rc=0 (expect 0)
  SELFTEST: OK -- all 10 facts each went red on their own named bad input,
  and the control stayed green.
```

⭐ **两条【分开】的结论（⛔ 不许合成一句）**

1. **被指名喂过靶的条目 = 已证可失败**：上表这 **10/10** 条，每条都有一个**指名**输入把它打红
   （`SELFTEST_MUST_FAIL = {F1..F10}`）。这是**实测**，不是推理。多数条目还喂了**两个方向**
   （band 的双边都越一次，↔ 准则 05 双向夹逼），并且 **F1/F2/F3 的 `daniels_enabled=False`** 走的是
   **入口条件不成立**那条路 ⇒ 报 **ERROR**（不是 SKIP、更不是 PASS），总判定 `rc=2`
   —— 这就是准则 10 的「**没跑 ≠ 通过**」。
2. ⚠ **未被指名喂靶的条目 = 只能说「未证可失败」，⛔ 不许说「可失败」**：
   截至本次 `BAD_INPUTS` 矩阵，**没有**这样的条目（10/10 全在矩阵里）。
   ⚠ 但这句是**时点量**：一旦有人**新增**一条事实却**没**往 `BAD_INPUTS` 里加它的坏输入，
   那条事实就落回**未证**状态 —— **「矩阵里没有它」⛔ 不等于「它恒真」，也⛔ 不等于「它可失败」**。
   ⇒ 判据：`selftest` 自己打印 `facts with a named bad input : N/len(FACTS)`，
   **N < 总数或任一条没红 ⇒ 报 `SELFTEST: FAILED` 并 `rc=2`**（见下）。

⚠ **负控的负控（三阶）**：这套 selftest **自己也是可失败的**。实测：把 `BAD_INPUTS['F5']` 换成
一个**不动 F5 结果**的 no-op 覆盖（`{'tau1': 42.0}`）⇒ F5 保持 PASS ⇒ 报
`SELFTEST: FAILED -- some fact was NOT shown to go red`、`rc=2`。
⇒ 「喂靶机制真的会红」，不是一条恒真的旁注。

---

## 4. 符号对照表（P1.5 与 A2 对账用）

⚠ A2（`docs/marathon/A2-ontology-units.md` / `a2_ontology.py`）**尚未交付**（2026-10-14 本目录建立时）。下表 A3 符号为本模拟器**自己定的**，第三列是**可能的 A2 符号**（待对账，⛔ 不各留一套）。

### 4.1 状态量（模型内部演化）

| A3 符号 | 含义 | 单位 | 可能的 A2 符号 |
|---|---|---|---|
| `CTL` | 慢性训练负荷 / 能力（fitness） | AU（任意单位，TRIMP/TSS 同形） | `chronic_load` / `fitness` |
| `ATL` | 急性训练负荷 / 疲劳（fatigue） | AU | `acute_load` / `fatigue` |
| `TSB` | 形态 / 准备度 = `CTL_{t-1} - ATL_{t-1}` | AU | `form` / `readiness` |
| `W'bal` | W' 余额 | kJ | `W_prime_balance` |
| `G_mus` | 肌糖原储备 | g | `glycogen_store_muscle` |
| `D` | 累积结构损伤 | AU（无量纲） | `structural_damage` |
| `ACWR` | 急慢性负荷比（见 §1 四法） | 无量纲 | `acwr` |
| `%VO2max` | 可持续摄氧分数 | 无量纲 | `fractional_utilization` |

### 4.2 控制量（外部施加）

| A3 符号 | 含义 | 单位 | 可能的 A2 符号 |
|---|---|---|---|
| `w_t` | 当日训练负荷 | AU/day | `stimulus` / `daily_load` |
| `P` | 瞬时功率 | W | `power` |
| `pace` | 配速 | min/km | `pace` |
| `CHO_intake` | 碳水摄入率 | g/h | `carb_intake_rate` |

### 4.3 观测量（可测、含代理误差）

| A3 符号 | 含义 | 单位 | 可能的 A2 符号 |
|---|---|---|---|
| `HR` | 心率 | bpm | `heart_rate` |
| `drift` | 心血管漂移 | 无量纲 | `cardiac_drift` |
| `RPE` | 主观用力 | 6-20 | `rpe` |
| `split` | 分段计时 | s | `split_time` |
| `lactate` | 血乳酸 | mmol/L | `blood_lactate` |

⚠ **已知对账风险**：`CTL/ATL/TSB` 是 **Coggan/Peaksware 系的派生量**，不是原始观测量 ——
若 A2 的本体把"状态量"定义为**可直接测量**的量，则 `CTL/ATL/TSB` 应落在 **A2 的"派生量"类**而非"状态量"类。
**这一条留给 P1.5 裁决。**

---

## 5. 出处与通路状态（⚠ 必读）

### 5.1 ⚠ R3：本次外网通路【部分失效】（2026-10-14 实测）

在写本目录时，取一手文献的通路**大面积不通**，实测记录：

| 通路 | 结果 |
|---|---|
| `wigolo search`（core 引擎池） | **池塌陷**（`pool_collapsed` / `degraded_recovery`）；5 引擎仅 bing 存活，且返回**无关中文结果**（与查询无关的词典/百科/电视剧页） |
| `en.wikipedia.org`（fetch） | `ERR_CONNECTION_TIMED_OUT`（不可达） |
| `europepmc.org`（fetch） | `blocked_by_challenge`（机器人挑战页，未通过） |
| `pubmed.ncbi.nlm.nih.gov`（fetch） | `Request timed out` |
| `wigolo research`（quick） | 返回**无关来源** + `gaps: Limited coverage` |

⇒ ⭐ **本条与准则 08 一致**：「查不到」写「查不到」，⛔ 不许写成「不存在」；
且**不许**把下面任何一条的**二手断言**冒充成「上网核过」。下文每条另标**核验状态**。

可用的国内通路 = 本仓**前作**单文档 `docs/research-20260928/marathon-training-methodology.md`（2026-09-28 建立，当时通路可用，附 DOI）。

### 5.2 逐条出处 + 核验状态

| 事实 | 出处 | 核验状态 |
|---|---|---|
| F1 | Riegel, P.S. (1981) *Athletic Records and Human Endurance*, American Scientist 69:285-291；Daniels, *Daniels' Running Formula*（4e, 2014）VO2 / %VO2max 方程 | **canonical，本次未在线复核**（通路失效）—— 方程取自经典型公式，非本次抓取 |
| F2 | 同上（Riegel k=1.06 ⟷ Daniels 表） | **canonical，未在线复核** |
| F3 | 同上；「马拉松配速 ≈80-85% VO2max」为教科书共识 | **canonical，未在线复核** |
| F4 | 肌糖原 300-500 g、马拉松配速 CHO 氧化 ~180 g/h —— 运动生理教科书量级；撞墙 ~30-32 km | **canonical（生理量级）**；撞墙定义出自 前作所引 *Sci Rep 2026* `doi:10.1038/s41598-026-56334-7`（**二手，未在线复核**） |
| F5 | Bergström & Hultman (1967)（耗竭 + 高碳水 ⇒ 糖原翻倍）；**30 项研究 meta** 见 前作所引 *Front Physiol 2025* `doi:10.3389/fphys.2025.1620943` | **canonical**；meta 为**二手，未在线复核** |
| F6 | **J Athl Train 2024**，430 人 / 22,839 次训练（四法触发率 16.2 / 18.9 / 25.8 / 33.4%）`doi:10.4085/1062-6050-0430.23` | **二手（前作），未在线复核** —— ⚠ 四个百分数是**转述**，我**未能**独立复算（原文数据集不可得）；F6 只断言"四法离散 ≥1.5× 且 uncoupled>coupled"这条**结构**性质 |
| F7 | Skiba et al. (2012) W'bal 模型；低强度 W' 重建时间常数 ~5-10 min | **canonical，未在线复核** |
| F8 | 心血管漂移文献（HR 升 ~5-10%）+ 核心温每升 1°C 心率升 ~10-15 bpm | **canonical（量级），未在线复核** —— ⚠ 映射系数是**标定**，见 §2 tier=CALIB |
| F9 | Coggan / Peaksware TSB 口径（TSB>+5 = 比赛准备）；「2-4 周大负荷 + 1-3 周减量」配方出自 **SJMSS 2019** `doi:10.1111/sms.13536` | 配方为**二手（前作）；口径为 canonical** |
| F10 | Gabbett (2016) BJSM ACWR「甜区 0.8-1.3，>1.5 风险升高」 | **canonical，未在线复核** |

⚠ **统一声明**：上表凡标「未在线复核」者，本次**没能**打开一手续出处；其数值按**经典型文献 / 教科书量级**取值。
**这不是"已核"**。凡标「二手」者，出处来自本仓前作单文档，⚠ **前作本身正在被 A1 逐条判死**（`docs/marathon/A1-prior-audit.md`），故**不可当作一手**。

### 5.3 ⭐ 最站不住的一条

**F8（心血管漂移，tier=CALIB）。** 理由（三条，任一都足以降级）：
1. **它结构上不可能证伪"映射系数对不对"** —— 漂移值由 `bpm_per_degC` 与 `core_rise_per_h` 直接算出，而这两个系数正是照着"5-10%"选的 ⇒ 命中区间**近乎恒真**（准则 06 的"判据恒真"风险）。
2. **它没有涌现成分** —— 不像 F4（撞墙距离从糖原/氧化率涌现，⛔ 未把 30 km 写进参数），F8 的 6.9% 是标定出来的。
3. **它是模型自洽，不是事实复现** —— 因此**本目录只把它算作 0.5 条**：真正承重的 ≥5 条由 F1/F2/F3/F4/F5/F6/F7/F9/F10 提供。

**次站不住的 = F5/F7（tier=CONFORM）** —— 它们的"已发表值"是**参数区间**，模型只是"落在区间内"，
判据作用在**参数**上而非**输出**上（F5 的 `supercomp_factor` 本身就是锚；F7 的 `tau` 同为输入）。
⇒ 若要它们升格为 REAL 事实，需要**独立的实测数据**做外推检验（本次通路失效，无法取得）。

---

## 6. 与 A2 / 后续（P1.5 → P2）的接口

- ⭐ **P1.5 对账**：§4 的三张表是 A2 的输入；⚠ **对账点 = `CTL/ATL/TSB` 归「状态量」还是「派生量」**（见 §4.3 风险条）。
- ⭐ **P2（A5 实例化）可用量**：本模拟器已能对**任一段 `w_t` 序列**输出 `CTL/ATL/TSB/ACWR/D` 轨迹
  —— 这正是把"训练负荷调度"映射到"大模型训练课程/数据配比调度"所缺的那个**可计算对象**。
- ⛔ **本目录不产生对大模型的预测**（那是 A5 的活）；本目录只负责"**这层形式化能算出数、且被已发表值证伪**"（S1）。

---

## 7. 文件清单

行数为 **2026-10-14 快照**（`wc -l`，随改动会漂；要当前的数就 `wc -l docs/marathon/sim/*.py`）。

| 文件 | 作用 | 行数（2026-10-14） |
|---|---|---|
| `model.py` | 5 组动力学 + 4 种 ACWR + 辅助（含 `fault_pctmax_scale` 等喂靶旋钮） | 446 |
| `facts.py` | 10 条事实断言 + 容差 + 出处 + `BAD_INPUTS` 逐条喂靶矩阵 | 398 |
| `run_all.py` | 入口（`--selftest` 逐条负控） | 124 |
| `README.md` | 本文件 | 292 |

### 附：负控的负控（第三阶，实测）

"负控会不会**自己**恒过？" —— 把 `BAD_INPUTS['F5']` 换成一个**不动 F5 结果**的 no-op 覆盖
（`{'tau1': 42.0}`）⇒ F5 保持 PASS ⇒ 负控**必须**报红。实测：

```
  F5: {'tau1': 42.0} -> status=PASS (!!) GREEN
  SELFTEST: FAILED -- some fact was NOT shown to go red
                      (unfed == unproven, not 'proven failable').
  selftest rc = 2
```

⇒ 负控本身**可证伪**（准则 10：守卫要能拿已知坏样本喂红，且**负控不能恒过**）。
