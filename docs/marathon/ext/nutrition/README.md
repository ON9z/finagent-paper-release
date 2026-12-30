# D7 · 营养补全面（`docs/marathon/ext/nutrition/`）

> 本包与 `docs/marathon/ext/recovery/`、`docs/marathon/ext/individual/` **同形**
> （同四件套、同退出码语义、同自检分层 —— 本包**多一层**，见 §7）。
> ⛔ 本包**不改** A2/A4/A5，⛔ 不改 `ext/recovery/`、`ext/individual/`。
> ⛔ 代码文件**纯 ASCII** ⇒ 所有 ASCII 键的中文名见 §1 的映射表。

---

## 0. 这一份在做什么

A2 把「营养」列成 **7 行数字**（`CHO_race` / `CHO_day` / `PRO_day` / `FLUID_rate` /
`Na_rate` / `CAF` / `CHO_ox_rate`），**没有**一个**域的形状**：没有剂量-反应、
没有方向、没有副作用那一半、没有出处分级。本包把它落成四样可跑的东西：

1. **控制量（CTRL）/ 观测量（OBS）的名字普查** —— 先列名字，再谈模型（§1）。
2. **算子** —— 每一条是方程或单调性约束，⛔ 不是形容词（§2）。
3. **最小有效剂量** —— 分段线性 + **方向** + **效应窗口**（§3），⛔ 不是 sigmoid。
4. **主张纪律** —— 11 条 `CLAIM_LEDGER`：**区间跨零 / 零结果 / 无试验**一律记
   **恰好 0.0**，**只有方向**的一律记 **NaN**（§4 的 N8 断言这一条）。

⭐ **本包的专业性硬失败点**（A2 的，⛔ 不是文献的）：
A2 `:206-212` 的 `CHO_ox_rate` **自己的单位框里标签自相矛盾** ——
写成 `g·h⁻¹` 而**数值 5.1 只有在按 g/min 读时才与它自己的算例自洽**
（`5.1 × 84 = 428.4 g`，逼近它自己写的 450 g 储量）。
按 g/h 读只剩 `7.14 g`，**差 60 倍**。
⇒ 本包把它变成一个**可跑的缺陷**（§6，事实 N17），**两侧读法都算出来**，
⛔ **不单方面选一侧**。

⭐ **动力学选层**：A4 的 **L3**（热力学 / 底物氧化）——
本包把它从散文变成**一个可算的拐点问题**（§6.1，事实 N7）。

---

## 1. 名字普查（准则 24：进任何域之前先**列出它的名字**）

`NUTRITION_VOCAB`：**64 条 / 13 组**（`kind` 凡四：CTRL 29 · OBS 29 · STATE 3 · DERIV 3；
其中 **19 条带 `proxy_of` + `err_mode`**）。

⭐ **本包比 `ext/individual/` 多一个 `landing` 字段** ∈ `{A3, SESSION, NONE}`
（实测 **A3 3 · SESSION 27 · NONE 34**）。
它存在的理由：A3 **没有**缓冲状态、**没有**铁储量、**没有**维生素 D 状态
⇒ 「本包不接 A3 的那几个量」必须是**一条声明**（`landing="NONE"`），
⛔ **不是一句散文**。事实 N18 会断言这张表**恰好**与声明集合相等。

### 1.1 十三组（任务逐字要求的那十二项 + 一条 A2 链）

| 组名（ASCII） | 中文名 | 条数 |
|---|---|---|
| `nitrate` | **硝酸盐** | 6 |
| `beta_ala` | **β-丙氨酸** | 5 |
| `bicarb` | **碳酸氢钠** | 5 |
| `creatine` | **肌酸** | 4 |
| `iron` | **铁** | 7 |
| `vitd` | **维生素 D** | 4 |
| `magnesium` | **镁** | 3 |
| `antiox` | **抗氧化剂** | 4 |
| `fat` | **脂肪摄入** | 4 |
| `prot_timing` | **蛋白时机** | 5 |
| `gut` | **肠训练** | 4 |
| `ea` | **能量可用性 / RED-S** | 6 |
| `a2_link` | **A2 链**（⛔ A2 那 7 行的**引用位**，⛔ 不是第 13 个域） | 7 |

⭐ 前 12 组由 `VOCAB_REQUIRED_GROUPS` **钉住**，事实 N18 断言「无一组为空」。

### 1.2 键 ⇔ 中文名（逐条，供人读；`en` 字段是包内自带的英文名）

**nitrate**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `NO3_dose` | CTRL | SESSION | 硝酸盐日剂量（mmol/day） |
| `NO3_vehicle` | CTRL | SESSION | 硝酸盐载体（甜菜根汁 / 胶囊） |
| `PLASMA_NO2` | OBS | NONE | 血浆亚硝酸盐（µmol/L） |
| `NO3_effect_TTE` | OBS | NONE | 硝酸盐对**力竭时间**的效果（Cohen d） |
| `NO3_effect_TT` | OBS | NONE | 硝酸盐对**计时赛成绩**的效果（Cohen d） |
| `NO3_responder_frac` | OBS | NONE | 硝酸盐应答者比例 |

**beta_ala**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `BA_dose` | CTRL | SESSION | β-丙氨酸日剂量（g/day） |
| `BA_duration` | CTRL | SESSION | β-丙氨酸补充时程（week） |
| `MUSCLE_CARNOSINE` | OBS | NONE | 肌肉肌肽含量（mmol/kg dm） |
| `BA_paraesthesia` | OBS | NONE | 感觉异常（刺痛）严重度 |
| `BA_task_window` | DERIV | SESSION | 可能受益的任务时长区间（min） |

**bicarb**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `BICARB_dose` | CTRL | SESSION | 碳酸氢钠剂量（g/kg） |
| `BICARB_timing` | CTRL | SESSION | 碳酸氢钠摄入时机（min before） |
| `BLOOD_HCO3` | OBS | NONE | 血碳酸氢根浓度（mmol/L） |
| `GI_DISTRESS` | OBS | NONE | 胃肠道不适 |
| `BICARB_TOLERANCE` | STATE | SESSION | 碳酸氢钠耐受 |

**creatine**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `CREA_dose` | CTRL | SESSION | 肌酸维持剂量（g/kg/day） |
| `CREA_load` | CTRL | SESSION | 肌酸负荷剂量（g/kg/day） |
| `MUSCLE_PCR` | OBS | NONE | 肌肉磷酸肌酸（mmol/kg dm） |
| `BODY_MASS` | OBS | SESSION | 体重（kg） |

**iron**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `IRON_dose` | CTRL | SESSION | 元素铁日剂量（mg/day） |
| `IRON_SCHEDULE` | CTRL | SESSION | 补铁给药日程（隔日 / 每日） |
| `SFER` | OBS | NONE | 血清铁蛋白（µg/L） |
| `HB` | OBS | NONE | 血红蛋白浓度（g/L） |
| `ID_PREVALENCE` | DERIV | NONE | 铁缺乏患病率 |
| `HEPCIDIN` | STATE | SESSION | 铁调素浓度（nmol/L） |
| `IRON_ABSORB_MULT` | STATE | SESSION | 铁吸收分数倍数 |

**vitd**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `VITD_dose` | CTRL | SESSION | 维生素 D 剂量（IU/day） |
| `S25OHD` | OBS | NONE | 血清 25-羟基维生素 D（ng/mL） |
| `SUN_SEASON` | OBS | NONE | 季节与日照暴露 |
| `VITD_PERF` | OBS | NONE | 体能表现对维生素 D 的反应 |

**magnesium**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `MG_dose` | CTRL | NONE | 镁剂量（mg/day） |
| `SERUM_MG` | OBS | NONE | 血清镁（mmol/L） |
| `CRAMP_INCIDENCE` | OBS | NONE | 运动相关肌肉痉挛发生率 |

**antiox**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `VITC_DOSE` | CTRL | SESSION | 维生素 C 剂量（mg/day） |
| `VITE_DOSE` | CTRL | SESSION | 维生素 E 剂量（mg/day） |
| `MOLECULAR_ADAPT` | OBS | NONE | 训练诱导的分子适应 |
| `PERF_OUTCOME` | OBS | NONE | 表现结果（抗氧化轴） |

**fat**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `FAT_ENERGY_PCT` | CTRL | SESSION | 脂肪供能占比（percent） |
| `FAT_CHO_JOINT` | CTRL | SESSION | 脂肪与碳水作为**联合操纵** |
| `PEAK_FAT_OX` | OBS | NONE | 峰值脂肪氧化速率（g/min） |
| `RACE_ECONOMY` | OBS | SESSION | 比赛配速下的氧耗 |

**prot_timing**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `PROT_per_dose` | CTRL | SESSION | 每次摄入蛋白量（g） |
| `PROT_interval` | CTRL | SESSION | 两次摄入间隔（h） |
| `PROT_TOTAL` | CTRL | NONE | 每日蛋白总量（g） |
| `MPS` | OBS | NONE | 肌肉蛋白合成速率（%/h） |
| `AMINO_OX` | OBS | SESSION | 氨基酸氧化与尿素生成 |

**gut**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `GUT_TRAIN_DOSE` | CTRL | **A3** | 肠训练期碳水摄入量（g/h） |
| `GUT_TRAIN_DURATION` | CTRL | SESSION | 肠训练时程（week） |
| `GI_SYMPTOM_SCORE` | OBS | NONE | 胃肠道症状评分 |
| `BREATH_H2` | OBS | NONE | 呼气末氢（ppm） |

**ea**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `EA` | DERIV | SESSION | 能量可用性（kcal/kg FFM/day） |
| `ENERGY_INTAKE` | CTRL | SESSION | 能量摄入（kcal/day） |
| `EX_ENERGY` | OBS | NONE | 运动能量消耗（kcal/day） |
| `FFM` | OBS | NONE | 去脂体重（kg） |
| `MENSTRUAL_DISTURB` | OBS | NONE | 月经紊乱 |
| `RMR_RATIO` | OBS | NONE | 静息代谢率比 |

**a2_link**
| 键 | kind | landing | 中文名 |
|---|---|---|---|
| `A2_CHO_race` | CTRL | **A3** | A2 行：比赛日碳水摄入（g/h） |
| `A2_CHO_day` | CTRL | NONE | A2 行：每日碳水摄入（g/kg/day） |
| `A2_PRO_day` | CTRL | NONE | A2 行：每日蛋白摄入（g/kg/day） |
| `A2_FLUID_rate` | CTRL | NONE | A2 行：液体摄入速率（mL/h） |
| `A2_Na_rate` | CTRL | NONE | A2 行：钠摄入速率（mg/h） |
| `A2_CAF` | CTRL | NONE | A2 行：咖啡因剂量（mg/kg） |
| `A2_CHO_ox_rate` | CTRL | **A3** | A2 行：外源碳水氧化速率（⚠ 标签自相矛盾） |

⭐ **19 条 proxy 每一条都带 `err_mode`**（该 proxy **朝哪个方向骗人**），
由 `proxies_missing_err_mode()` + 事实 N18 断言「有 proxy 无 err_mode ⇒ 红」。
⚠ 举三个**方向相反**的例子（⚠ 它们**不是**同一类错误）：

- `SFER`（铁蛋白）—— **朝上骗**：它是急性期蛋白，**炎症 / 感染 / 刚练完**都会把它推高
  ⇒ **缺铁的高炎症运动员可以读成充足**；它还随月经周期与激素避孕药移动（与 D13 交叉）。
- `HB`（血红蛋白）—— **朝下骗**，且**方向与造成它的原因相反**：
  训练引起的血浆容量扩张会**稀释**它 ⇒ 训练有素的缺铁者可以血红蛋白正常。
- `MENSTRUAL_DISTURB` —— **两个方向都骗**：出处**自己**写着
  紊乱在提议的阈值**之上和之下都被观察到**，而激素避孕药会把信号**整个抹掉**
  ⇒ 一个低能量可用性的**避孕**运动员在这个 proxy 上是**不可见的**。

---

## 2. 算子（⛔ 不是形容词，是方程或单调性约束）

全部只读复用 A3（`docs/marathon/sim/model.py`），**⛔ 不抄它的方程**。

| 算子 | 形式 | 作用在哪 |
|---|---|---|
| `cho_availability_g` | `store − max(0, ox − intake)·t`（**直接调 A3 的** `glucose_available_g`） | A3 的可用葡萄糖 |
| `a3_cho_saturation_intake_g_h` | 二分反解「可用量不再增长」的摄入率 | 上面那一步 |
| `cho_ox_two_readings` | 同一条 A2 记录**两侧读法**都算出来 | A2 的 `CHO_ox_rate` 行 |
| `nitrate_claimed` | 按**任务类型**取已发表的效应量 | `CLAIM_LEDGER` |
| `ba_dose_duration_ok` / `ba_window_effect` | **范围判定**（⛔ 不是效应判定，见下） | 本包的 `EffectWindow` |
| `bicarb_benefit` / `bicarb_cost` / `bicarb_net` | 净 = 益 − 权重·代价 | 本包自己的两条 LIT 曲线 |
| `bicarb_optimal_dose` | 在 `BICARB_GRID`（0.05..1.00，步 0.05）上取 argmax | 上面那一步 |
| `creatine_net` | 窗口内 益 − 体重代价 | `EffectWindow` |
| `iron_absorption_multiplier` | 分段（峰 / 边 / 谷） | A3 的量 **⛔ 不存在** ⇒ 本包自建 |
| `iron_effective_dose_mg` / `iron_predicted_gain` | 有效剂量 = 剂量 × 倍数 | 上面那一步 |
| `vitd_amd_ng_ml` | 分段 `(0,0) (3000,15.2) (5000,27.8)`，之上**平** | `DoseResponse` |
| `antiox_cost` / `antiox_performance_claim` | 代价在、**表现主张 = 0.0** | 两条分开的通道 |
| `prot_per_dose_response` / `prot_interval_score` / `prot_distribution_score` | `1/(1+|h−ref|)` × 每剂响应 | 三臂对照 |
| `gut_train_adapted_intake_g_h` | 向**训练过的**剂量收敛，封顶 | A3 的 `GUT_TRAIN_DOSE` |
| `cho_net_benefit` / `cho_optimal_intake_g_h` / `cho_optimum_sensitivity_to_weight` | 在 `CHO_GRID`（30..210，步 5）上取 argmax | A3 的可用量 |
| `ea_score` / `ea_risk_ratio` | `(intake − ex)/ffm` ⇒ 连续风险比，**1.5 恰好在参考值上** | 本包自建 |
| `fat_economy_cost` | 只在被操纵的区间内非零 | A2 的 `FAT_ENERGY_PCT` 邻域 |

⚠ **`ba_dose_duration_ok` 故意**只做**范围判定**：阈值核的 `e()` 在**它的阈值上恰好等于 0**
⇒ 拿它当「有没有效」的判据会**恒假**。事实 N3 因此分两半断言：
协议**落进**已发表范围 ∧ 任务窗口**外**的效应**逐位等于 0**。

⭐ **算子律 15 条**（`check_operator_laws`，本轮 **15/15 PASS**）。
其中 ⭐ **N-L5** 是本包「**真的锚在 A3 上**」的证据，也是 §6.1 那条发现本身：
A3 的可用量对摄入**线性** ⇒ 它在 `60 × cho_ox_rate = 180 g/h` 处**饱和**，
是已发表的 GI 上限（90 g/h）的**两倍**。

---

## 3. 最小有效剂量（分段线性 + **方向** + **效应窗口**）

`DoseResponse`（frozen）带 `direction ∈ {"up","down"}` **和** `polarity ∈ {+1,−1}`：
`direction="up"` ⇒ 要求 `d_min < d_sat`；`"down"` ⇒ 要求 `d_sat < d_min`。

⭐ **加 `direction` 的理由**：**上界型**的已发表切点（耐受、毒性、「只在此之下有益」）
在只有「阈值-饱和」两点的形状里**表达不出来**，而它会被**静默写成方向相反**的一条。

| key | 剂量单位 | d_min | d_sat | e_max | thr_prov | sat_prov | direction | polarity |
|---|---|---|---|---|---|---|---|---|
| `nitrate_dose` | mmol/day | 3.0 | 6.0 | 1.0 | **PRED** | **PRED** | up | +1 |
| `beta_ala_dose` | g/day | 4.0 | 6.0 | 1.0 | **LIT** | PRED | up | +1 |
| `beta_ala_duration` | week | 2.0 | 4.0 | 1.0 | PRED | **LIT** | up | +1 |
| `bicarb_benefit` | g/kg | 0.2 | 0.3 | 1.0 | **LIT** | **LIT** | up | +1 |
| `bicarb_tolerance` | g/kg | 0.5 | 0.3 | 1.0 | **LIT** | PRED | **down** | **−1** |
| `creatine_dose` | g/kg/day | 0.03 | 0.3 | 1.0 | **LIT** | **LIT** | up | +1 |
| `creatine_mass_cost` | g/kg/day | 0.03 | 0.3 | 1.0 | PRED | PRED | up | **−1** |
| `iron_dose` | mg/day | 16.0 | 100.0 | 1.0 | **LIT** | **LIT** | up | +1 |
| `iron_duration` | day | 36.0 | 126.0 | 1.0 | **LIT** | **LIT** | up | +1 |
| `vitd_dose_biomarker` | IU/day | 0.0 | 5000.0 | 27.8 | PRED | **LIT** | up | +1 |
| `antiox_cost` | g/day | 1.0 | 2.0 | 1.0 | **LIT** | PRED | up | **−1** |
| `prot_per_dose` | g | 10.0 | 20.0 | 1.0 | PRED | **LIT** | up | +1 |
| `gut_train_dose` | g/h | 90.0 | 120.0 | 1.0 | **LIT** | PRED | up | +1 |
| `gut_cost_ceiling` | g/h | 90.0 | 150.0 | 1.0 | **LIT** | PRED | up | **−1** |
| `fat_economy_cost` | percent energy | 78.0 | 90.0 | 1.0 | **LIT** | PRED | up | **−1** |
| `ea_reference` | kcal/kg FFM | 30.0 | 45.0 | 1.0 | **PRED** | PRED | up | +1 |

`EffectWindow(d_lo, d_hi, e_max, prov, src)` —— **只在带内非零**（本包三条）：

| key | 单位 | d_lo | d_hi | e_max | prov |
|---|---|---|---|---|---|
| `ba_task_window` | min | 1.0 | 4.0 | 1.0 | **LIT** |
| `bicarb_task_window` | min | 0.5 | 12.0 | 1.0 | **LIT** |
| `creatine_task_window` | min | 0.0 | 3.0 | 1.0 | PRED |

⭐ **五级出处**：`REPRO / CONFORM / CALIB / PRED / LIMIT`（+ LIMIT 事实带 `self_retires_when`）。
⭐ **`thr_prov="LIT"` 与 `sat_prov="LIT"` 都只给在「有逐字已发表数值」的地方**：
`bicarb_benefit` 0.2/0.3 · `iron_dose` 16/100 · `iron_duration` 36/126 · `creatine_dose` 0.03/0.3。
其余一律 PRED，由算子律 **N-L1** 逐条断言（`19` 条剂量-反应 / 窗口：
「形状按构造成立 ∧ ⛔ 没有一条没被逐字引用就被标成 LIT」）。

### 3.1 形状：⛔ 不是 sigmoid

sigmoid **没有真阈值**（它在 0 处就已经非零）⇒ 「最小有效剂量」这个词**不可表达**。
本包用分段线性：`d ≤ d_min ⇒ e=0`（**真等于 0**，事实 N4/N5/N10/N20 逐位断言 `== 0.0`）。

---

## 4. 事实表（21 条，各带 一手出处 · 容差 · **具名坏输入**）

⭐ 逐字实跑值见 §7.3。**分母 = 21**。

| id | tier | 被测命题 | 实跑（`sim=` 侧） | 容差 |
|---|---|---|---|---|
| **N1** | REPRO | 硝酸盐的效应**按任务类型**记，⛔ 不按补剂记 | TT=0.0 · TTE=0.33 · GXT=0.0 | 跨零的区间**恰好 0.0** ∧ 显著那条**保留点估计** |
| **N2** | LIMIT | 硝酸盐的**起效剂量是声明的、⛔ 不是发表的** | prov PRED/PRED · `e(4.5)=0.5` | 必须 PRED ∧ 中点**恰** 0.5 ∧ 发表端**恰** 1.0 |
| **N3** | REPRO | β-丙氨酸是**一条带**，马拉松**拿到 0** | 带内 1.0 · 马拉松 0.0 · `gate(4,4)=True` | 带**两侧**逐位 0 ∧ 已发表协议那点闸开 ∧ 常数落在发表区间内 |
| **N4** | CONFORM | 碳酸氢钠的**最小**与**最优**都被复现 | `e(0.2)=0 e(0.25)=0.5 e(0.3)=1` | 0.25 处**内部**点 = 0.5 |
| **N5** | CONFORM | 耐受是**上界**型 | `tol(0.3)=1 tol(0.4)=0.5 tol(0.5)=0` | 方向向下 ∧ polarity<0 ∧ 代价与它互补 |
| **N6** | REPRO | 最优剂量从**两条独立发表曲线**掉出来 | argmax=0.3 @ 权重 0.5；0.1..2.0 **全平** | `abs(opt − 0.3) ≤ 1e-9`，**含事实自己的权重** |
| **N7** | PRED | CHO 最优**从 A3 不可识别** | argmax ∈ {90,180}，**只在拐点**，随权重移动 90 g/h | 饱和/起效 = 2.0 ∧ 从不内部 ∧ 随权重移动 |
| **N8** | CONFORM | 主张纪律**逐条**应用到 11 条账目 | 5 条归零 · 3 条 NaN · 11 条 | 归零集合 **==** 独立算出的必须归零集合 |
| **N9** | REPRO | 维生素 D **动生物标志物、⛔ 不动结果** | 标志物 0→27.8 ng/mL · 表现主张 0.0 | 锚点 15.2/27.8 ∧ 5000 之上平 ∧ 主张 == 声明 |
| **N10** | LIMIT | 镁的**缺席是被记录的、⛔ 不是被假设的** | basis=`no_trial` · 无曲线 · 主张 0.0 | 无曲线 ∧ 无假设（`mg_assume_effect=False`）∧ 自退役 |
| **N11** | REPRO | 蛋白分配**需要 3 小时间隔** | INT=1.0000 > PULSE=0.0000 · BOLUS=0.2500 | INT 胜两臂 ∧ 总量固定 ∧ `ref_arm == INT` |
| **N12** | CONFORM | 蛋白平台带**那条与它冲突的出处** | `e(20)=1 e(40)=1`；15 g 处 0.5000 | 10 g 以下 0 ∧ 20 g 满 ∧ 之上平 ∧ **冲突对记着⛔ 不抹** |
| **N13** | CONFORM | 铁剂量与时程**两条区间 + 内点** | `e(50mg)=0.4048 e(56d)=0.2222` | 两条区间复现 ∧ **两个内点都线性** ∧ 10 天疗程**无增益** |
| **N14** | REPRO | 铁吸收**窗口**与**运动后低谷** | 峰 1.0 @0h · 0.9333 @0.7h · 谷 0.5 @2h→120h | 半宽内外 ∧ 从发表 2 h 起持谷 ∧ 2 h 处有效剂量**更低** |
| **N15** | LIMIT | 能量可用性是**连续风险、⛔ 不是切点** | `risk(30)=1.5000`，跨它连续，两侧单调 | 参考值恰 1.50 ∧ 无台阶 ∧ 两侧严格单调 ∧ **出处那句否认逐字引用** |
| **N16** | REPRO | 抗氧化剂的害**对表现测试不可见** | 试验剂量代价 0.5 · 表现主张 0.0 | 剂量内非零 ∧ 之下逐位 0 ∧ 主张 == 0 ∧ 适应值 **NaN** |
| **N17** | LIMIT | A2 的**单位框**与**第二个数值分歧** | 侧别 `unresolved` · 60× 差 · A2/A3 = 1.70 | 侧别仍待定 ∧ 框算术 5% 内 ∧ 数值分歧**仍在** ∧ 自退役 |
| **N18** | CONFORM | A2 那 7 行是**补充**，⛔ 不是重定义 | 64 条 / 13 组 · A2 行已链 · 无重定义 | 7 行全在 ∧ 无一行被给出剂量-反应 ∧ 出处两类都在用 ∧ A3 符号真的能解析 |
| **N19** | PRED | 肌酸是**任务依赖的交换** | 窗口内 gross 1.0 → net 0.500；马拉松 **−0.500** | 窗口 0–3 min ∧ 代价在窗口内咬 ∧ 马拉松净 = 代价的**负值** |
| **N20** | REPRO | 肠训练**只朝训练过的剂量**适应 | 0 周→60 · 半程 75.0 · 全程 90.0 · 4× 仍 90.0 | 不训练不变 ∧ 半程 < 90 ∧ 全程 == 90 ∧ **4× 不超调** |
| **N21** | LIMIT | 脂肪轴是**联合操纵、⛔ 不是剂量** | 85% 脂肪处代价 0.583 · 60% 处 0.0 · 主张 NaN | 区间内非零 ∧ 之下逐位 0 ∧ 主张 NaN ∧ **被共操纵的碳水在行里点名** |

### 4.1 ⭐ 具名坏输入（每条事实**各自**，全 48 条注入，**全部变红**）

⚠ **实测的两种红**（2026-10-16 当场数过）：**46 条 `FAIL` + 2 条构造层 `ERROR`**，
⛔ **不是**「48 条全 FAIL」。那两条 `ERROR` 是**故意留的**，因为它们是**两个真结论**：

| 谁 | 注入 | 逐字 | 它证明了什么 |
|---|---|---|---|
| N5 | `bicarb_tolerance.direction='up'` | `ValueError: bicarb_tolerance: need d_min < d_sat` | 模型**表达不出**「耐受随剂量上升」这种形状（0.5 与 0.3 会违反 `up` 的要求）⇒ 它**只能**是一条上界。⭐ 同时另有一条真 FAIL（`d_sat=0.4`）打同一半 |
| N20 | `gut_train_dose.d_min=120.0` | `ValueError: gut_train_dose: need d_min < d_sat` | 训练剂量**不能**与它的饱和点重合 ⇒ 「肠训练到 120 g/h」这个点在模型里不是一个合法的剂量-反应

| id | 坏输入（逐字） | 它打的是哪一半 |
|---|---|---|
| N1 | `require_sig=False` | 让「跨零记 0」**整条失效** |
| N2 | `nitrate_dose.thr_prov=LIT` · `nitrate_dose.d_min=1.0` | 出处那半 + 插值那半 |
| N3 | `ba_effect_scale=0` · `ba_task_window.d_hi=60` · `beta_ala_dose.d_min=5` | 带外零 / 带 / 协议点 |
| N4 | `bicarb_benefit.d_min=0.05` | 内部点不再等于 0.5 |
| N5 | `bicarb_tolerance.d_min=0.6` · `.d_sat=0.4`（**FAIL**）· `.direction='up'`（**构造层 ERROR**） | 上界那半（**双向**） |
| N6 | `bicarb_benefit.d_sat=0.5` · `bicarb_cost_weight=-1.0` | 最优位置 + **权重符号** |
| N7 | `base.cho_ox_rate_g_per_min=1.0` · `gut_cost_weight=0` · `=-1.0` | A3 那条腿 + 权重 |
| N8 | `require_sig=False` | 纪律整体 |
| N9 | `vitd_perf_effect=0.4` · `vitd_biomarker_scale=2.0` | 「不动结果」那半 + 标志物 |
| N10 | `mg_assume_effect=True` | 把缺席**假装**成有曲线 |
| N11 | `prot_ref_interval=6.0` · `prot_ref_per_dose=10.0` · `prot_total_g=100.0` | 间隔 / 每剂 / 总量 |
| N12 | `prot_mps_scale=0.0` · `prot_per_dose.d_sat=40.0` | 平台位置 |
| N13 | `iron_course_days=10.0` · `iron_dose.d_min=50.0` | 时程 + 内点 |
| N14 | `iron_abs_peak=0.4` · `iron_abs_trough=1.6` · `iron_window_h=4.0` · `iron_trough_lo=8.0` · `iron_trough_hi=1.0` | 峰 / 谷 / 窗（**五条**） |
| N15 | `ea_is_cutoff=True` · `ea_risk_scale=0.0` · `ea_cutoff_kcal=25.0` | 把它**做成台阶** |
| N16 | `antiox_cost.d_min=1.5` · `antiox_perf_effect=0.3` | 剂量内 + 让它**可见** |
| N17 | `a2_cho_ox_unit_side='g_per_min'` · `base.cho_ox_rate_g_per_min=5.1` · `base.glycogen_store_g=100.0` | **逼它选侧** + 数值分歧 |
| N18 | `phantom_a3_symbols=('iron_store',)` · `nitrate_dose.thr_prov='GUESS'` | 幻影接线 + 出处枚举 |
| N19 | `creatine_mass_weight=-1.0` · `=0.0` | 代价符号 / 归零 |
| N20 | `gut_train_weeks=1.0` · `gut_adapt_gain=0.0`（**FAIL**）· `gut_train_dose.d_min=120.0`（**构造层 ERROR**） | 时程 / 增益 / 训练点 |
| N21 | `fat_joint_weight=0.0` · `fat_economy_cost.d_min=30.0` | 联合操纵那半 |

⚠ **只准动模型输入**：已发表的**期望值**（`PUB_*`）**不在** `NutParams` 里
⇒ 喂靶动不了期望 ⇒ 每一次红都是真的（否则把期望一起动掉 = **假红**）。

⚠ **动 A2/A3 的底参数走 `base`，⛔ 不是 `params=`**：
`check_operator_laws(params=...)` 会**重建** `NutParams` 而**静默丢掉每一个营养旋钮**
（律会跑在默认值上，而报告看起来完全正常）⇒ 本包一律走 `ip=`。

---

## 5. 模型预测 vs 文献值：**在数据结构上分开**，⛔ 不是靠散文标注

| 层 | 住在哪 | 能不能被喂靶动 |
|---|---|---|
| **模型输入** | `NutParams` / `M.Params` 的字段 | ✅ 能（这就是喂靶面） |
| **已发表期望** | `facts_nutrition.PUB_*`（模块常量） | ❌ 不能（**故意**） |
| **降级 / 自退役声明** | `FactResult.self_retires_when` | ❌ 不能（是人读的） |

⇒ 事实里 `sim` 与 `published` 是**两个字段**，⛔ 不是一句话里的两个数。
⭐ **另有第三个东西**：`CLAIM_LEDGER` —— 一条**主张**带 `basis ∈ {ci, null_report, no_trial,
direction_only}`；`claim_value(c, require_sig)` 对**跨零区间 / 零结果 / 无试验**返回**恰好 0.0**，
对**只有方向**的返回 **NaN**（⇒ 它**结构上**不可能混进任何数值求和）。

⚠ **`require_sig=False` 不是一个开关，是一条判据的反证**：
事实 N1/N8 都拿它当坏输入 —— 一按下去，**每一条被压成 0 的主张同时复活**
（TT 从 0.0 变 −0.1，GXT 从 0.0 变 0.25，归零数从 5 变 0）。

---

## 6. ⭐ 三条实打实的发现

### 6.1 A3 里**没有 GI 项** ⇒ CHO 最优**不可识别**（事实 N7）

A3 的 `glucose_available_g` 对摄入量是**线性**的（`store − max(0, ox − intake)·t`），
**没有任何吸收上限**。后果是一个**可以算出来的**事实：

1. 可用量在 `60 × cho_ox_rate = 180 g/h` 处**饱和** ——
   而**已发表的 GI 上限是 90 g/h**。**因子 2.00×**（N-L5 逐字打印这个比）。
2. 于是**收益**是线性的、**代价**只在一个**声明的起效点**以上才出现
   ⇒ 净收益只可能有一个**拐点**，**⛔ 永远没有内部极大值**。
3. 实测 argmax：权重 `{0.1, 0.2, 0.25, 0.3} → 180`，`{0.5, 1.0} → 90`。
   **只在两个拐点上跳**（⛔ 从不落在中间），**随那个声明的权重移动 90 g/h**。

⇒ **结论写成一个否定**：在这个模型里，**最优碳水摄入量不是被数据定的，是被权重定的**
⇒ 「从 A3 单独**不可识别**」。这是 A4 L3 层落在实处的形状：
热力学的**上限**不在模型里，所以它能给出的**只能是拐点**。

### 6.2 ⭐ 对照：碳酸氢钠的**同一个问题**有答案（事实 N6）

把**同样的** argmax 机器用在碳酸氢钠上：它的两条曲线（收益、耐受）**都是已发表的 LIT**
⇒ 算出的最优剂量 **`abs(opt − 0.3) ≤ 1e-9`，对 `0.1 .. 2.0` 的**每一个**权重都成立**
（含事实**自己**的权重 0.5）—— 两条独立发表的曲线**在 0.3 g/kg 上会合**。

⚠ **本包记下这个对照，⛔ 不把它写成「CHO 应该也有一个」**：
两者差别**不在**「有没有文献」，**在**「**模型里有没有那个上限**」。

⭐ **并且这个事实在自查中抓到过一条真 bug**（留在 §7.6）：
最早的 N6 写的是「最优落在 `0.2 .. 0.5` 这条带内」—— 而把代价权重**取负**后
净收益在 0.5 以上**平坦最大**，平局里的 `-d` 打破规则取到**最小的那个平局点 0.5**，
**仍在带内** ⇒ 那条坏输入**没有变红**。改成 `abs(opt − 0.3) ≤ 1e-9` 后
「事实自己的权重也必须落在发表最优点上」才真正可判。

### 6.3 A2 与 A3 的**两处**不一致（事实 N17，**两个独立的缺陷**）

1. **单位框（A2 自己那一行）**：`CHO_ox_rate` 标 `g·h⁻¹` 而数值 5.1
   —— 按 **g/min** 读 ⇒ `5.1 × 84 = 428.4 g` 储量（距 A3 的 450 g **4.8%**，
   复现了 **A2 自己的算例**）；按 **g/h** 读 ⇒ 只剩 `7.14 g`。**比 60×**。
   ⇒ 本包的 `a2_cho_ox_unit_side` 默认值**就是字符串 `"unresolved"`**，
   事实 N17 断言它**必须仍然**是 `unresolved`。（N14 那条律会打印两侧读数。）
2. ⭐ **第二个、分开的数值分歧**：A2 的行值是 **5.1**，A3 的参数
   `cho_ox_rate_g_per_min` 是 **3.0** ⇒ **1.70×**。
   ⇒ 这条是**本包自己的 smoke test 抓到的**（⛔ 不是从 A2 读来的），
   **报告，⛔ 不调和** —— 调和它要改 A2 或 A3，而两者对本包都是只读。

---

## 7. 可跑的判据（一条命令 + 期望输出 + 实跑输出）

### 命令

```bash
cd docs/marathon/ext/nutrition
python -X utf8 run_nutrition.py              # facts + 算子律 + 律的反证
python -X utf8 run_nutrition.py --selftest   # 每条具名坏输入（必须变红）+ 覆盖面闸
python -X utf8 run_nutrition.py --meta       # 负控的负控（无关扰动必须仍绿）
python -X utf8 run_nutrition.py --laws       # 只跑算子律
python -X utf8 run_nutrition.py --falsifiers # 只跑律的反证（第 4 层）
```

### 退出码语义（与 A3 的 `sim/run_all.py` 同形）

```
0 : 每条 fact 都 PASS，且没有 SKIP/ERROR，且所有算子律成立，
    且 21/21 条过双向负控，且 15/15 条律都被自己的反证打红过
1 : 至少一条 fact FAIL（或算子律 FAIL），或某条 fact 没过双向负控（=未被自证）
2 : 至少一条 SKIP/ERROR（「没跑」⛔ 不等于「通过」），或自检契约被违反，
    或覆盖面闸失败，或某条律喂了自己的反证仍然绿
```

### 实跑输出（2026-10-16 15:14，逐字；时刻与那次运行**同一个命令**里读的）

```
21/21 facts PASS   (fail=0 skip=0 error=0 ; floor=21)
operator laws rc=0 ; law falsifiers rc=0
```
```
facts passing all three conditions: 21/21  (not passing = [])
```
```
15/15 laws PASS
```
```
  law-falsifier rc=0  (0=every law shown able to fail / 1=counted red / 2=a law stayed green under its own falsifier)
```

逐条实跑值（`sim=` 侧，逐字）：

```
N1  TT=0.0 TTE=0.33 GXT=0.0
N2  prov PRED/PRED, e(4.5)=0.5
N3  in-band 1.0, marathon 0.0, gate(4,4)=True
N4  e(0.2)=0 e(0.25)=0.5 e(0.3)=1
N5  tol(0.3)=1 tol(0.4)=0.4999999999999999 tol(0.5)=0
N6  argmax=0.3 at weight 0.5; flat over 0.1..2.0
N7  argmax [90.0, 180.0] -- only kinks, moves by 90 g/h; at weight 0.5 the argmax is 90.0
N8  5 zeroed, 3 NaN, 11 entries
N9  biomarker 0->27.8 ng/mL, performance claim 0.0
N10 basis=no_trial, no dose-response, claimed=0.0
N11 INT=1.0000 > PULSE=0.0000 and BOLUS=0.2500; ref arm 20.0x3.0=1.0000
N12 e(20)=1 e(40)=1 (plateau); response at 15 g=0.5000 (scale 1.0)
N13 e(50 mg)=0.4048 e(56 d)=0.2222, gain over the course=0.2222
N14 peak 1.0 at 0 h, 0.9333 at 0.7 h, trough 0.5 at 2 h persisting to 120 h
N15 risk(30)=1.5000, continuous across it, monotone above and below
N16 cost at the trial dose 0.5, performance claim 0.0
N17 unit side 'unresolved', 60x gap, A2/A3 value ratio 1.70
N18 64 entries / 13 groups, A2 rows linked, none redefined
N19 gross 1.0 -> net 0.500 inside the window, -0.500 for a marathon
N20 60 -> 75.0 at half a course, 90.0 at the course, 90.0 at four times it
N21 cost 0.583 at 85% fat, 0.0 at 60%; claim is NaN
```

### 自检输出（实跑）

```
  control rc=0 (expect 0) ; coverage rc=0 (expect 0) ; law falsifiers rc=0 (expect 0)
  SELFTEST: OK -- all 21 facts pass the DOUBLE-SIDED control (red under their bad input,
  green under an irrelevant perturbation, and that perturbation really moved something else),
  and all 15 operator laws redden under their own named falsifier.
```
```
  META-SELFTEST: OK -- 21/21 facts each have >= 1 irrelevant perturbation, all stay PASS,
  and every perturbation really moved at least one OTHER fact
```

覆盖面闸（实跑逐字）：
```
  facts               : 21  (floor 21)
  facts with bad input: 21/21 -> N1,N2,...,N21
  NutParams knobs     : 28
  knobs exercised     : 28/28
  drs_override targets: all resolve to real fields
  laws                : 15 ; laws with a named falsifier: 15
  coverage rc=0  (0=full / 1=uncovered knob / 2=a fact or a law has no bad input, or a key points at nothing)
```

⭐ **计数下界（`FACTS_FLOOR = 21`）**：上面那条 `21/21 facts PASS` 里的 **21 = `len(FACTS)`，是【相对量】**——
⚠ 静默少登记一条，它就变成 `20/20` 而**照样全绿**（`fail=0 skip=0`，看什么都正常）。
⇒ `run_suite` 与 `check_coverage` **两处**各加下界（`< 21` ⇒ 报红、**`rc=2`**），
且**两处输出都打出 `floor`**（准则：数出来的闸必须断言下界、报告须同时打出分母）。
⭐ **下界取「当前条数」的精确值，⛔ 不是「条数 − 余量」**：判据是「**摘掉任意一条，它必须红**」；
留余量 ⇒ 摘 1..k 条仍绿 ⇒ 洞**没堵上，只是变窄**。要故意减条目就得改这个常数，而它会出现在 diff 里——**这份可见性就是目的**。
⚠ **作用域**：只覆盖「**静默注销**」。构造失败会抛 ⇒ 走「没跑」（rc=2），那条路本来就另有覆盖。

✅ **喂靶实测（`C:\tmp\` 下的三个探针，⛔ 不改本包文件 —— 只在内存里 patch、逐例复原）**

三面登记**逐个喂**（`FACTS` 运行面 · `FACT_ID` 查表面 · `BAD_INPUTS` 具名坏输入面）：

| 喂靶 | rc(run_suite) | rc(check_coverage) | floor 行 |
|---|---|---|---|
| 原样 | 0 | 0 | 无 |
| **三个面同时摘 1 条**（= 真·静默注销的形状） | **2** | **2** | 有 |
| **只摘 `FACTS` 1 条** | **2** | **2** | 有 |
| **只摘 `FACT_ID` 1 条** | **抛 `KeyError`**（`control_audit` 迭代 `BAD_INPUTS` 时查 `FACT_ID`） | **2** | 有 |
| 复原后 | 0 | 0 | 无 |

红的那两行（逐字）：
```
run_suite    : !! fact registration 20 / ran 20 < floor 21 (FACTS=20 FACT_ID=21) -- a fact was silently deregistered, and '20/20 facts PASS' would still have read as all-green
check_coverage: !! fact registration 20 (FACTS) / 21 (FACT_ID) < floor 21 -- a fact was silently deregistered; the '20/20 PASS' line is a relative quantity and would still read as all-green
```

⭐⭐ **判别性对照 —— 证「红是 floor 造成的」，⛔ 不是隔壁某道闸顺手红**

⚠ 先说一个**如实记下的坑**：本包**摘掉 N21 后，floor 就算关掉也仍然红** —— 而**红来自别的闸**。
逐条实测（**floor 全程关掉**，`C:\tmp\why_rc1.py`）：

| 摘法 | rc(`run_suite`) | 谁让它红的 | rc(`check_coverage`) | 谁让它红的 |
|---|---|---|---|---|
| 三面同摘 `N21` | **1** | 双向控制：`N6`/`N19`/`N20` 三条的 noop **EMPTY FEED**（`N21` 是它们的见证人） | **1** | 旋钮覆盖面：`fat_joint_weight` **无人动**（28 → 27） |
| 只摘 `FACTS` 的 `N21` | **1** | 同上（`N6`/`N19`/`N20` EMPTY FEED） | 0 | ——（旋钮面没动） |

⇒ **拿这条红当 floor 的证据是错的**（它测的是隔壁那两道闸）。

故先**枚举**「摘掉它对另外两道闸不可见」的事实（`NutParams` 旋钮的唯一动因 = **16/21 条**；
被别人引为 noop 见证人的 = **10 个 id**）⇒ 剩下 **`N1 N2 N4 N5 N8`** 这 5 条。
取 `N8` 做对照（**同一份 20 条登记，只切 floor**）：

| | rc(run_suite) | 打印 |
|---|---|---|
| floor **关**（内存 patch 成 1，盘上文件 ⛔ 没动） | **0** | `20/20 facts PASS (fail=0 skip=0 error=0 ; floor=1)` —— **全绿** |
| floor **开**（`= 21`） | **2** | `20/20 facts PASS (fail=0 skip=0 error=1 ; floor=21)` + 上面那两行红 |

⇒ **floor 是唯一注意到这次摘除的闸** ⇒ 它是**承重的**，⛔ 不是摆设。
（副产品：16/21 条事实的摘除**另有**旋钮覆盖面闸/双向控制闸同时报红 ⇒ 对这个包，floor 是**第三张网**；
剩下那 5 条，floor 是**唯一**一张网。）

⭐ **红有两种形态，都记下来**：**48 条注入全部变红** = **46 条 `FAIL` + 2 条构造层 `ERROR`**
（那 2 条是**故意留的**，逐字见 §4.1 —— 它们证明模型**表达不出**那两个形状，
⛔ 不是「靠抛异常冒充断言会红」）。
**且 15 条律全部被自己的具名反证打红**（`N-L2` 顺带打红 7 条邻居、`N-L5`/`N-L16` 各 1 条
—— **打印出来，⛔ 不藏**）。

⭐ **控制表逐条实跑**（21/21 三个条件都成立）：
`N1 bad=1 red=1 FAIL=1 noop=1 green=1` … `N14 bad=5 red=5 FAIL=5 noop=1 green=1`
（全表由 `run_nutrition.py` 逐行打印，⛔ 不是这里的摘要）。

### ⭐ 四层自检 + 每条事实的**双向**负控

```
第 1 层 control      : 好参数 ⇒ 21/21 全绿            （证它**能**绿）
第 2 层 selftest     : 每条喂具名坏输入 ⇒ 48/48 变红   （证它**能**红）
第 3 层 meta-selftest: 每条喂**无关**扰动 ⇒ 21/21 仍绿 （证第 2 层的红**不是自动的**）
第 4 层 falsifiers   : 每条律喂具名反证 ⇒ 15/15 变红   （证**律**也能红，⛔ 不只 fact）
```

⭐ **第 4 层是本包比 `ext/individual/` 多出来的那一层**。
理由：第 2 层只证明了**事实**能红，⛔ 没有证明**律**能红 ——
一条**恒真**的律（`return True`）在第 1/2/3 层里**看起来完全正常**。
`LAW_FALSIFIERS` 是对 15 条律**各自**的一句「把它打红的最小改动」。

⭐ 第 3 层还带一条**物证**（`perturbation_real`）：那条「无关」扰动必须**真的动过别的量**，
且 `control_audit` 的 `witness` **排除被测事实自己**
（`changed = [k for k in base if k != fid and ...]`）
⇒ ⛔ 否则「保持绿」是**空喂**换来的**恒真话**。

### ⭐ 自检抓到的真 bug（留在文件注释里，⛔ 不抹掉）

1. **N6 的带内判据抓不住一个符号错误**（§6.2）：`bicarb_cost_weight=-1.0`
   曾让最优**平坦**地落在 0.5 而**仍在带内** ⇒ 那条坏输入**没红**。
   ⇒ 改成 `abs(opt − PUB_BICARB_OPT) ≤ 1e-9`。
   ⭐ 教训写进文件：**「落在带内」不是一条判据，是一条许愿**。
2. **`iron_absorption_multiplier` 里有一个死三元**：
   `if h >= hi: return trough if h < hi + 1.0 else trough` —— **两个分支完全相同**。
   ⇒ 后果：`iron_trough_hi` 一旦 `lo < hi` 就**不动任何值**（N18 的一个「无关」扰动曾因此**空转**）。
   ⭐ 本包**不改它的语义**（没有出处发表过恢复形状），而是
   **把这条限制逐字写进 N14 的 detail**，并在 N14 的判据里加上 `persist = mult(hi + 100.0)`
   把「低谷持续」**断言**下来 ⇒ 它从「一个不动的旋钮」变成「一条被钉住的语义」。
   **N18 的无关扰动已换成 `iron_abs_trough=0.6`。**
3. **有 8 条事实的 `witness` 曾经是空的**：
   witness 比的是**别的**事实的 `sim` 字段，而当时那些 `sim` 是**粗散文**、数字全在 `detail` 里
   ⇒ 别人被推动时它们的 `sim` 字符串**一个字都不变** ⇒ 物证为空。
   ⇒ 把 `sim` 改成**内嵌判别性数值**（N6 内嵌权重、N7 内嵌权重与 argmax、
   N11 内嵌 reference 对、N12 内嵌 15 g 处的响应、N14 内嵌 0.7 h 处的倍数）
   ⇒ 今日实测 **21/21 条 `witness` 非空**（逐条见控制表，如 `N2: witness=N14`）。

---

## 8. ⛔ 未核 / 未取得 / 退役（⛔ 不许把「判不了」写成结论）

| 项 | 状态 | 逐字 |
|---|---|---|
| **镁的补充效应** | ⛔ **无 RCT**（已核） | `CLAIM_LEDGER` 里它的 `basis="no_trial"` ⇒ 主张**恰好 0.0**，**⛔ 不给曲线**；`mg_assume_effect=False`，事实 N10 + 律 N-L13 **双向**断言这一点（把它打开 ⇒ 红） |
| **隔日补铁**（`IRON_SCHEDULE`） | ⛔ **建模不了** | McCormick 2020 给了**方向**（隔日优于每日，因铁调素）而**⛔ 没给量级** ⇒ 键在词表里**存在**、`landing="SESSION"`，但**⛔ 没有算子**（一个字都不许编） |
| **`iron_trough_hi` 是一个不动值的旋钮** | ⚠ **已定位，⛔ 不修** | 见 §7.6 第 2 条：它不是缺陷，是「没有出处发表恢复形状」的**记录**。它在 `NutParams` 里存在是作为**一致性界**与**已发表窗口终点**，⛔ **不是**一个价值移动器 —— 这句限制写在 N14 的 `detail` 里，⛔ 不粉饰成别的东西 |
| **A2 的 `:206-212` ⚠ 框** | ⚠ **矛盾未裁** | 本包**引**它、**两侧都算**，⛔ 不选边（§6.3）。`a2_cho_ox_unit_side` 默认 `"unresolved"`，事实 N17 断言它**保持着** |
| **A2 的 5.1 vs A3 的 3.0** | ⚠ **报告、不调和** | 见 §6.3 第 2 条。调和要改 A2 或 A3，两者对本包**只读** |
| **N2 / N10 / N15 / N17 / N21** | ⭐ **LIMIT，自带 `self_retires_when`** | 一旦补上缺的机制（硝酸盐有剂量-反应了 / 镁有 RCT 了 / EA 有切点了 / A2 订正了单位了 / 脂肪有独立剂量了），它们**会变红** —— 那是设计，⛔ 不是故障 |
| **硝酸盐的「起效剂量」3 mmol** | ⛔ **是声明不是发表** | 两条端点都标 `PRED`（`thr_prov`/`sat_prov`），N2 断言「标成 LIT ⇒ 红」**且**「插值中点被人动 ⇒ 也红」（**双向**） |

### 检索通道状态（⚠ 分开记，⛔ 不把「搜不到」写成「没有」）

⚠ **本轮（2026-10-16）的通路**：`wigolo` 的网络层**不通**（`fetch` 超时、搜索池 `healthy 1/5`）
⇒ 本包的出处一律走**内置 `WebSearch`** 逐条取回并核对，**每条都标 `WebSearch 2026-10-16`**。
（⚠ 与本包代码里的 DOI/PMID 逐条对拍过 —— 它们**不是**转述，是**当轮取回并核对**的。）

⭐ **第二条通路（本轮新增，用来夹逼 DOI↔PMID↔卷期页）**：**Europe PMC REST，按 DOI 反查**
```
https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:"<doi>"&format=json&resultType=core&pageSize=1
```
它**一次返回** `pmid` + `journalInfo{volume,issue}` + `pageInfo` + `authorString` + `title`
⇒ ⭐ **DOI、PMID、卷期页是同一行里的同一份**（准则 32），⛔ 不是我分三处拼的。
⚠ **同轮实测**：`eutils.ncbi.nlm.nih.gov`（PubMed E-utilities）**不通**（`http=000` / 61 s 超时）
⇒ ⭐ 若只试那一条，我就会得出「PMID 无法核」而**把未核的值留在盘上**。
⚠ 本包 **19 条 DOI 全部**过了这条通路，**逐条对上**（含 §8.1 里 `ANTOX_SRC` 的**作者列表补齐**）。
⚠ **一处通道差异（⛔ 不静默挑一个）**：`BICARB_SRC` 的 `authorString` 在 Europe PMC 里
把首作者 `Grgic J` **重复了两次**（`Grgic J, Grgic J, Pedisic Z, …`）——
本表按**一次**写（与期刊页一致），并把这条差异**记在这里**。

⭐ **18 条出处常量**，逐条给作者 · 期刊 · 年 · 卷期页 · DOI · PMID：

| 常量 | 一手出处（作者 —— 期刊 年;卷(期):页 —— DOI —— PMID） |
|---|---|
| `NITRATE_SRC` | McMahon NF, Leveritt MD, Pavey TG — *Sports Medicine* 2017;47(4):735-756 — doi:10.1007/s40279-016-0617-7 — PMID 27600147 ✔WebSearch 2026-10-16（**meta 分析**：TT ES −0.10 跨零；TTE 0.33 显著；GXT 0.25 跨零） |
| `BA_SRC` | Trexler ET, Smith-Ryan AE, Stout JR, Hoffman JR, Wilborn CD, Sale C, Kreider RB, Jäger R, Earnest CP, Bannock L, Campbell B, Kalman D, Ziegenfuss TN, Antonio J — *JISSN* 2015;12:30 — doi:10.1186/s12970-015-0090-y — PMID 26175657 ✔（**ISSN 立场声明**：4–6 g/day、2–4 周、1–4 min 任务带 —— 与本包 `beta_ala_dose`(4,6) / `beta_ala_duration`(2,4) / `ba_task_window`(1,4) **逐数对上**） |
| `BICARB_SRC` | Grgic J, Pedisic Z, Saunders B, Artioli GG, Schoenfeld BJ, McKenna MJ, Bishop DJ, Kreider RB, Stout JR, Kalman DS, Arent SM, VanDusseldorp TA, Lopez HL, Ziegenfuss TN, Burke LM, Antonio J, Campbell BI — *JISSN* 2021;18(1):61 — doi:10.1186/s12970-021-00458-w — PMID 34503527 ✔（**ISSN 立场声明**：最小 ≈0.2、最优 ≈0.3 g/kg、更高剂量**无额外收益而副作用更多**、任务 ~30 s–12 min —— 与本包 `bicarb_benefit`(0.2,0.3) / `bicarb_task_window`(0.5,12) **逐数对上**） |
| `CREA_SRC` | Kreider RB, Kalman DS, Antonio J, Ziegenfuss TN, Wildman R, Collins R, Candow DG, Kleiner SM, Almada AL, Lopez HL — *JISSN* 2017;14(1):18 — doi:10.1186/s12970-017-0173-z — PMID 28615996 ✔（**ISSN 立场声明**：0.3–0.8 g/kg/day 安全谱） |
| `IRON_SRC` | Pengelly M, Pumpa K, Pyne DB, Etxebarria N — *J Sport Health Sci* 2025;14:101009 — doi:10.1016/j.jshs.2024.101009 — PMID 39536912 ✔（23 研究 / 669 女运动员；**16–100 mg/day 用 36–126 天**、**100 mg 用至 56 天** —— 与本包 `iron_dose`(16,100) / `iron_duration`(36,126) / `iron_course_days=56` **逐数对上**） |
| `IRON_TIME_SRC` | Peeling P, McKay A — *Curr Opin Clin Nutr Metab Care* 2023;26(6):551-556 — doi:10.1097/MCO.0000000000000966 — PMID 37421382 ✔（**铁调素在运动后 3–6 h 升高**、**运动后 ~2 h 吸收下降**、**运动前后各 ~30 min 的增强窗** —— 与本包 `iron_window_h=0.5` 与谷 2–6 h **对上**） |
| `IRON_TIME2_SRC` | McCormick R, Sim M, Dawson B, Peeling P — *Sports Medicine* 2020;50(12):2111-2123 — doi:10.1007/s40279-020-01360-2 — PMID 33057935 ✔（⚠ **是综述，⛔ 不是原始吸收试验** —— 见下 §8.1） |
| `VITD_SRC` | Farrokhyar F, Sivakumar G, Savage K, Koziarz A, Jamshidi S, Ayeni OR, Peterson D, Bhandari M — *Sports Medicine* 2017;47(11):2323-2339 — doi:10.1007/s40279-017-0749-4 — PMID 28577257 ✔（13 RCT；**3000 IU → +15.2 ng/mL**、**5000 IU → +27.8 ng/mL**；**测了表现的那 7 项试验无一显著** —— 与本包 N9 的两个锚点 **逐数对上**） |
| `MG_SRC` | Garrison SR, Korownyk CS, Kolber MR, Allan GM, Musini VM, Sekhon RK, Dugré N — *Cochrane Database Syst Rev* 2020;(9):CD009402 — doi:10.1002/14651858.CD009402.pub3 — PMID 32956536 ✔（⚠ **11 RCT / 735 人，但人群是妊娠相关与特发性（夜间）腿痉挛，⛔ 不含运动相关肌痉挛** —— 见下 §8.1） |
| `ANTOX_SRC` | Rothschild JA, Bishop DJ — *Sports Medicine* 2020;50(1):25-53 — doi:10.1007/s40279-019-01185-8 — PMID 31531769 ✔WebSearch 2026-10-16（⭐ **作者列表第一轮未取回，本轮由 Europe PMC 按 DOI 反查补齐**；标题逐字 "Effects of Dietary Supplements on Adaptations to Endurance Training" ✓；取回内容：抗氧化剂**可能**通过钝化细胞信号而损害适应，**而对表现结果影响很小**） |
| `ANTOX2_SRC` | Wyckelsma VL, Murgia M, Kamandulis S, et al. — *The Journal of Physiology* 2025 — doi:10.1113/JP288638 — PMID 40433923 ✔（维 C 1 g/day + 维 E 235 mg/day；**钝化了 SIT 诱导的蛋白质组适应**；**⛔ 未影响最大骑行表现的改善**，但作者提出会钝化**次最大**耐力表现 —— 与本包 N16「害对表现测试不可见」**对上**） |
| `FAT_SRC` | Burke LM, Ross ML, Garvican-Lewis LA, Welvaert M, Heikura IA, Forbes SG, Mirtschin JG, Cato LE, Strobel N, Sharma AP, Hawley JA — *The Journal of Physiology* 2017;595(9):2785-2807 — doi:10.1113/JP273230 — PMID 28012184 ✔（LCHF **<50 g/day CHO、78% 能量来自脂肪**、峰值脂肪氧化 **1.57 g/min**、10 km 成绩 HCHO +6.6% / PCHO +5.3% 而 **LCHF −1.6%**） |
| `PROT_SRC` | Areta JL, et al. — *The Journal of Physiology* 2013;591(9):2319-2331 — doi:10.1113/jphysiol.2012.244897 — PMID 23459753 ✔（80 g 分三臂：**PULSE 8×10 g/1.5 h · INT 4×20 g/3 h · BOLUS 2×40 g/6 h**，INT 高 31–48% —— 与本包 `prot_arms` **逐条对上**） |
| `PROT2_SRC` | Moore DR, Robinson MJ, Fry JL, Tang JE, Glover EI, Wilkinson SB, Prior T, Tarnopolsky MA, Phillips SM — *Am J Clin Nutr* 2009;89(1):161-168 — doi:10.3945/ajcn.2008.26401 — PMID 19056590 ✔（0/5/10/20/40 g 蛋蛋白；**20 g 处最大**、再高只增加氧化） |
| `PROT3_SRC` | Witard OC, Jackman SR, Breen L, Smith K, Selby A, Tipton KD — *Am J Clin Nutr* 2014;99(1):86-95 — doi:10.3945/ajcn.112.055517 — PMID 24257722 ✔（**40 g 使 MPS 再升（+56% vs +49%）**、10 g 无显著刺激、40 g 增加苯丙氨酸氧化与尿素生成 —— 与本包 N12 记的那对冲突 **逐数对上**） |
| `GUT_SRC` | Miall A, Khoo A, Rauch C, Snipe RMJ, Camões-Costa VL, Gibson PR, Costa RJS — *Scand J Med Sci Sports* 2018;28(2):630-640 — doi:10.1111/sms.12912 — PMID 28508559 ✔（⚠ 人群是 **18 名耐力跑者，⛔ 不是「精英铁三」**；**90 g CHO/h × 2 周**；呼气氢峰 13±6 → 6±3 ppm，1 h 距离 11.7 → 12.3 km —— 与本包 `gut_train_dose=90` / `gut_train_weeks=2` **对上**） |
| `EA_SRC` | Salamunes ACC, Williams NI, De Souza MJ — *Appl Physiol Nutr Metab* 2024;49(5):584-598 — doi:10.1139/apnm-2023-0418 — PMID 38194640 ✔（⭐ **逐字取回**：该阈值「is **not a cut-off**… disturbances were observed **both above and below** it」—— 与本包 N15 的 `ea_is_cutoff=False` 与「两侧都能观察到的紊乱」**对上**） |
| `A2_UNITBOX_SRC` | `docs/marathon/A2-ontology-units.md:206-212`（⚠ A2 自己的 ⚠ 框，**引**它，⛔ 不选边） |

⭐ **⚠ 覆盖缺口（须点名）**：主任务列的补剂域里，**咖啡因**在本包**没有独立建模** ——
它是 **A2 自己的行**（`A2_CAF`，落在词表的 `a2_link` 组、`landing="NONE"`），
本包**引用而不重定义**它（事实 N18 断言 7 行全在且无一行被给出剂量-反应）。
⇒ 若需要一个咖啡因的一手锚点，它是：
Guest NS, VanDusseldorp TA, Nelson MT, Grgic J, Schoenfeld BJ, Jenkins NDM, Arent SM, Antonio J,
Stout JR, Trexler ET, Smith-Ryan AE, Goldstein ER, Kalman DS, Campbell BI —
*JISSN* 2021;18(1):1 — doi:10.1186/s12970-020-00383-4 — PMID 33388079 ✔WebSearch 2026-10-16
（**ISSN 立场声明**：3–6 mg/kg，最低可能 2 mg/kg，赛前约 60 min）。
⚠ 这条**只写在这里**，⛔ **不写进 `*_SRC` 常量** —— 因为本包⛔ 不对咖啡因下任何断言。

### 8.1 ⭐ 本轮取回的一手内容**订正了本包两处措辞**（⛔ 不抹掉）

| 位置 | 原写法 | 取回后**订正为** | 依据 |
|---|---|---|---|
| §8 表 `IRON_TIME2_SRC` | 「**McCormick 2020 给了方向**（隔日优于每日，因铁调素）」 | 「McCormick 2020 是**综述**，把隔日/更低剂量作为**肠道敏感者的选项**推荐；**铁调素那半的机理来自别的原始试验**」 | WebSearch 2026-10-16 取回：该文结论是「morning supplementation, ideally within 30 min following morning exercise；对肠道敏感者可用隔日或更低剂量」⇒ ⛔ **不是**一条普适的「隔日优于每日」 |
| §8 表 `MG_SRC` | 「镁的补充效应 — 无 RCT（已核）」 | 「**无 RCT**（已核），**且本轮取回把「无」的形状钉死了**：Cochrane 那 11 项 RCT 的人群是**妊娠相关腿痉挛与特发性夜间腿痉挛**，**⛔ 一项都不是运动相关肌痉挛**」 | WebSearch 2026-10-16 取回逐字：the review "does **not** provide direct evidence on exercise-associated muscle cramps" |

⭐ 第 2 条**加强**了事实 N10 的 `basis="no_trial"`：它不是「我没找到」，是
「**那个人群里确实没有试验**」—— 两句话**强度不同**，⛔ 不许混写。

### 8.2 ⭐ 本轮取回的**两条张力**（⛔ 不藏，也⛔ 不改模型）

| 轴 | 本包用的那条 | 取回时撞见的另一条（**结论相反**） | 本包的处理 |
|---|---|---|---|
| 抗氧化剂是否钝化适应 | `ANTOX_SRC`（Sports Med，PMID 31531769）+ `ANTOX2_SRC`（J Physiol 2025，PMID 40433923）：**钝化分子适应而表现测试看不见** | Clifford T, Jeffries O, Stevenson EJ, Bowden Davies KA — *Crit Rev Food Sci Nutr* 2020;60(21):3669-3679 — doi:10.1080/10408398.2019.1703642 — PMID 31851538 ✔（标题逐字 "The effects of vitamin C and E on exercise-induced physiological adaptations: a systematic review and meta-analysis"；结论：维 C/E **没有**削弱 VO2max / 耐力表现 / 瘦体重 / 力量） | ⛔ **不选边**。本包 N16 断言的是「**代价在分子层、表现主张 = 0.0**」这个**形状**，而**两条文献正好在这两半上各站一边** ⇒ 形状**更强**了，不是更弱 |
| RED-S 这个病是否成立 | `EA_SRC`（APNM 2024）：阈值**不是切点**、是**风险升高** | Jeukendrup 等 — *Sports Med* 2024：质疑 RED-S 是否存在、并批评 EA 测量的准确性/可靠性 ✔WebSearch 2026-10-16（⚠ 只取到**评论的存在与主旨**，⛔ 未取到全文逐字） | ⛔ **不改模型**。本包 N15 只断言语义（连续风险、无台阶、出处那句否认逐字引用），⛔ **不对「RED-S 是否成立」下断言** |

⇒ ⛔ **不得**把本包标着「未核」的条目读成「文献里不存在」——
那条是**我这一侧没查到**，⛔ 不是**世界的事实**。（准则 08：未核就写未核。）

### 8.3 本轮 WebSearch 的原始 query（⚠ 供复核，⛔ 不转述为结论）

```
1) nitrate supplementation exercise performance meta-analysis Sports Medicine 2017 doi 10.1007/s40279-016-0617-7
2) International Society of Sports Nutrition position stand beta-alanine 2015 10.1186/s12970-015-0090-y
3) ISSN position stand sodium bicarbonate 2021 10.1186/s12970-021-00458-w
4) International Society of Sports Nutrition position stand creatine 2017 10.1186/s12970-017-0173-z
5) iron supplementation athletes iron deficiency 2025 Journal of Sport and Health Science doi 10.1016/j.jshs.2024.101009 PMID 39536912
6) Peeling McKay 2023 hepcidin iron supplementation timing athletes doi 10.1097/MCO.0000000000000966
7) vitamin D supplementation physical performance athletes meta-analysis Sports Medicine 2017 doi 10.1007/s40279-017-0749-4
8) magnesium supplementation exercise associated muscle cramps Cochrane review 2020 doi 10.1002/14651858.CD009402.pub3
9) vitamin C vitamin E supplementation blunts training adaptations meta-analysis Sports Medicine 2020 10.1007/s40279-019-01185-8
10) Burke 2017 low carbohydrate high fat diet endurance training performance Journal of Physiology 10.1113/JP273230
11) Areta 2013 protein distribution 20g 4 times muscle protein synthesis 10g 80g Journal of Physiology 10.1113/jphysiol.2012.244897
12) gut training carbohydrate intake 90 g/h gastrointestinal symptoms adaptation elite triathletes Scandinavian Journal of Medicine Science Sports 2018 10.1111/sms.12912
13) vitamin C vitamin E skeletal muscle proteome adaptation training 2025 Journal of Physiology 10.1113/JP288638
14) Moore 2009 protein dose response 20g 40g muscle protein synthesis American Journal of Clinical Nutrition 10.3945/ajcn.2008.26401
15) Witard 2014 protein dose 40g whole body anabolism American Journal of Clinical Nutrition 10.3945/ajcn.112.055517
16) energy availability RED-S low energy availability threshold 30 kcal/kg fat free mass 2024 Applied Physiology Nutrition Metabolism 10.1139/apnm-2023-0418
17) McCormick 2020 iron supplementation alternate day dosing hepcidin absorption Sports Medicine 10.1007/s40279-020-01360-2
18) International Society of Sports Nutrition position stand caffeine 2021 (⛔ 只为 §8 那条覆盖缺口取证；本包不建模咖啡因)
```

⚠ 第 12 条 query 里我把人群写成了「elite triathletes」而**实际人群是 18 名耐力跑者**
⇒ 这是**我的 query 措辞**错了，⛔ **不是**文献的问题。已按取回内容记在 §8.1。

### 8.4 ⭐⭐ **出处四件套必须同源** —— 本包与 D13 同轮各踩一次，故立成规矩

⚠ **同轮（2026-10-16）我在 D13 那份上实伤**：填表时我**从取回结果里拿 DOI、
凭印象补 PMID / 页码** ⇒ 写下三个错值（Ford 2011 的 DOI 与 PMID、McNulty 2020 的 PMID），
⚠ 而它们**长得和对的完全一样**、**没有任何校验会红**。**是上面那条 Europe PMC 通路当场抓住的。**
（详见 `ext/individual/README.md` §8.2 —— ⛔ 两处都留着，⛔ 不删。）

⇒ ⭐ **规矩（本包与 D13 共用）**：
> **凡写下 DOI / PMID / 卷期页 / 作者列表，必须是【同一次返回里的同一行】。**
> ⛔ 不许「A 处取 DOI、B 处补 PMID、凭印象补页码」—— 那正是错值的成因。

⭐ **判据（可机械执行）**：写完一行出处后，把那行的 **DOI 原样喂回** Europe PMC 那条通路，
看**同一行**是否给出我写下的 PMID / 卷 / 期 / 页；**四件任一不符 ⇒ 该行降级为「未核」**。
⚠ **本包 19 行全部跑过这一遍**，结果是**逐条对上**（⛔ 没有第二个错值）——
⚠ 但**这是本轮的时点量，⛔ 不是「以后都对」**（准则：一个「刚做完」的测量是时点量）。

### 8.5 ⭐ 任务点名的那六个补剂，**逐项对上立场声明这一档**

任务逐字要求：补剂域（**硝酸盐 / β-丙氨酸 / 碳酸氢钠 / 咖啡因 / 铁 / 维 D**）
「**务必带 ISSN 或同类立场声明出处**」。⇒ ⛔ 不许凭印象说「有 / 没有」，**先做全量普查**：

```
Europe PMC REST:
  JOURNAL:"Journal of the International Society of Sports Nutrition" AND TITLE:"position stand"
  ⇒ hitCount=27 · 返回 27（pageSize=100 ⇒ 全量取回，无截断）· 2007–2026
```
⭐ **普查结论（判据 = 那 27 条的标题全集）**：

| 补剂 | ISSN 立场声明？ | 本包实际用的出处 |
|---|---|---|
| **β-丙氨酸** | ✅ **有** —— ISSN 2015 · Trexler ET 等 · JISSN 12:30 · PMID 26175657 | 就是它（`BA_SRC`） |
| **碳酸氢钠** | ✅ **有** —— ISSN 2021 · Grgic J 等 · JISSN 18(1):61 · PMID 34503527 | 就是它（`BICARB_SRC`） |
| **咖啡因** | ✅ **有** —— ISSN 2021 · Guest NS 等 · JISSN 18(1):1 · PMID 33388079 | ⚠ **本包不建模咖啡因**（它是 A2 的 `A2_CAF` 行）⇒ 该声明只记在 §8 的覆盖缺口里 |
| **硝酸盐** | ⛔ **无**（27 条里没有） | McMahon NF 等 · *Sports Med* 2017;47(4):735-756 · PMID 27600147 —— **meta 分析**（同类：一级证据） |
| **铁** | ⛔ **无**（27 条里没有） | Pengelly M 等 · *J Sport Health Sci* 2025;14:101009 · PMID 39536912 —— **系统综述**（同类） |
| **维 D** | ⛔ **无**（27 条里没有） | Farrokhyar F 等 · *Sports Med* 2017;47(11):2323-2339 · PMID 28577257 —— **meta 分析**（同类） |

⚠ **上面三个「无」的措辞边界（准则 08 + `negative-claim-gate`）**：
准确的话是「**ISSN 这个学会自己的 27 条立场声明里，没有这三项**」——
⛔ **不是**「这三项没有立场声明」：别的学会（如 ACSM / IOC）可能有，**本轮未普查**。

⭐⭐ **这次普查的副产品（⛔ 不许埋掉）**：那 27 条里**真有两条正好砸在本包的轴上**，
而**我第一轮漏了它们**：

| 立场声明 | 出处 | 为何相关 |
|---|---|---|
| **ISSN position stand: effects of dietary antioxidants on exercise and sports performance** | Gonzalez DE, Dickerson BL, Roberts BM, Kurtz JA, Waldman HS, Gonzalez AM, McAllister MJ, Heileson JL, Bloomer RJ, Arent SM, Candow DG, Stout JR, Hecht 等 · **JISSN 2026;23(1):2629828** · doi:10.1080/15502783.2026.2629828 · **PMID 41701327** | ⭐ 本包 `ANTOX` 轴**现在有了立场声明级出处**（§8.2 那两条张力之外的第 3 条）⚠ **仅核到它的存在与元数据，⛔ 全文未读** ⇒ ⛔ **不许**说它支持/否证哪一侧 |
| **ISSN position stand: nutritional concerns of the female athlete** | Sims ST, Kerksick CM, Smith-Ryan AE, Janse de Jonge XAK, Hirsch KR, Arent SM, Hewlings SJ, Kleiner SM, Bustillo E, Tartar JL, Starratt VG, Kreider RB 等 · **JISSN 2023;20(1):2204066** · doi:10.1080/15502783.2023.2204066 · **PMID 37221858** | ⭐ **横跨本包与 D13**（能量可用性 / 铁 / 维 D 与女性运动员）⚠ 同上：**只核到存在与元数据** |

⇒ ⭐ **一条规矩**（本轮第三次同形状）：**任务点名「务必带某档出处」时，
第一件事是【把那个档枚举出来】，⛔ 不是逐条去搜** ——
⚠ 我第一轮就是逐条搜，于是**漏掉了那两条**（逐条搜只能找到我**想到要搜**的那一条）。

---

## 9. 文件清单

```
docs/marathon/ext/nutrition/
  README.md                 ← 本文件（VOCAB 64/13 + 键⇔中文名 + 一手出处 + 实跑输出）
  model_nutrition.py        ← VOCAB / DoseResponse×16 / EffectWindow×3 / CLAIM_LEDGER×11
                              / NutParams(28) / 算子 / 15 条算子律 + LAW_FALSIFIERS
  facts_nutrition.py        ← 21 条 fact + BAD_INPUTS(48) + NOOP_INPUTS(21) + control_audit
  run_nutrition.py          ← 入口（--selftest / --meta / --laws / --falsifiers）+ check_coverage
                                + FACTS_FLOOR=21（计数下界；run_suite 与 check_coverage 两处报红、
                                  两处输出都打出 floor）
```

一次性依赖：`docs/marathon/sim/model.py`（**A3，只读**，⛔ 不抄它的方程）。
本包只调它的 **4 个符号**：`Params` · `glucose_available_g` · `glycogen_time_to_depletion` ·
`supercompensated_store`（由律 **N-L12** 断言「这四个真的能解析 ∧ 幻影寄存器为空」——
`buffering` / `iron-store` / `vitamin` 状态在 A3 里**不存在**，⛔ 不许去够）。

⭐ **本包对 A2 的关系**：**补充**，⛔ **不编辑** A2。
§6.3 那条发现是**读 A2 自己那一行**读出来的（它自己的单位框 + 它自己的算例），
⛔ 不是我改 A2 改出来的。A2 的 7 个营养行在本包的词表里**只作为引用位存在**
（`a2_link` 组，`landing` 标 A3 或 NONE），事实 N18 断言
「7 行全在 ∧ **无一行**被本包给出剂量-反应」。
