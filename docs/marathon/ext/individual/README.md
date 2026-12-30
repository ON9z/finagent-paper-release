# D13 · 个体差异面（`docs/marathon/ext/individual/`）

> 本包与 `docs/marathon/ext/recovery/` **同形**（同四件套、同退出码语义、同三层自检）。
> ⛔ 本包**不改** A2/A4/A5，⛔ 不改 `ext/recovery/`。
> ⛔ 代码文件**纯 ASCII** ⇒ 所有 ASCII 键的中文名见 §1 的映射表。

---

## 0. 这一份在做什么

A2 的域清单把「个体差异」当成**一句形容词**（「有的人涨得多有的人涨得少」）而不是一个**域**。
本包把它落成三样可跑的东西：

1. **控制量（CTRL）/ 观测量（OBS）的名字普查** —— 先列名字，再谈模型（§1）。
2. **算子** —— 每一条是方程或单调性约束，⛔ 不是形容词（§2）。
3. **最小有效剂量** —— 分段线性 + **方向**字段（§3），⛔ 不是 sigmoid（sigmoid ⛔ 没有真阈值）。

⭐ **本包的专业性硬失败点**（A2 的，⛔ 不是文献的）：
A2 `:206` 的 `CHO_ox_rate` **自己一行里就分了男女**（「男 5.1±0.5 / 女 4.4±0.5 g/h」），
而 A2 的分类面**根本没有性别维度**。
⇒ 这不是「一个细节」，是**一条缺失的轴**。本包把它变成一个**可跑的缺陷**（§6，事实 I1/I2/I3）。

⭐ **动力学选层**：A4 的 L8（Bayesian / 分层；部分池化；收缩因子 `n/(n+tau^2)`）——
本包把它从**散文**变成**两个数**（§4 的 I5/I6/I7/I8）。

---

## 1. 名字普查（准则 24：进任何域之前先**列出它的名字**）

`INDIVIDUAL_VOCAB`：**54 条 / 8 组**（`kind` 凡四：CTRL 25 · OBS 18 · STATE 5 · DERIV 6；
其中 17 条带 `proxy_of` + `err_mode`）。

### 1.1 八组（任务逐字要求的那八项 ⇔ 本包的组名）

| 组名（ASCII） | 中文名（任务逐字） | 条数 |
|---|---|---|
| `sex` | **性别差异** | 6 |
| `cycle` | **月经周期**（卵泡/黄体期、训练与体温反应） | 10 |
| `pregnancy` | **妊娠/产后** | 8 |
| `masters` | **年龄 / 大师组** | 7 |
| `youth` | **青年 / 发育** | 6 |
| `genetics` | **遗传 / 可训练性** | 5 |
| `responders` | **应答者 / 非应答者** | 6 |
| `measurement` | 测量与估计（分层那条动力学所在的组） | 6 |

⭐ 这八组由 `VOCAB_REQUIRED_GROUPS` **钉住**，事实 I18 会断言「无一组为空」。

### 1.2 键 ⇔ 中文名（逐条，供人读；`en` 字段是包内自带的英文名）

**sex**
| 键 | kind | 中文名 |
|---|---|---|
| `SEX_strat` | CTRL | 处方是否按性别分层 |
| `SEX_ox_src` | CTRL | 喂给模型的**用哪一性的底物常数** |
| `SEX_bio` | OBS | 生理性别 |
| `OCP_use` | CTRL | 是否用激素类避孕药 |
| `OCP_type` | CTRL | 避孕药类别 |
| `HORMONE_MILIEU` | STATE | 当前卵巢激素环境 |

**cycle**
| 键 | kind | 中文名 |
|---|---|---|
| `CYCLE_phase_plan` | CTRL | 关键课/比赛落在**哪一期** |
| `CYCLE_track_mode` | CTRL | 分期识别方法 |
| `CYCLE_len_plan` | CTRL | 用于排期的周期长度（day） |
| `MENSES_suppress` | CTRL | 是否抑制/操纵周期 |
| `E2` | OBS | 血清雌二醇（pmol/L） |
| `P4` | OBS | 血清孕酮（nmol/L） |
| `LH_urine` | OBS | 尿 LH 峰 |
| `T_core_rest` | OBS | 静息核心体温（degC） |
| `T_core_shifts` | DERIV | 归因于周期的核心体温偏移（degC） |
| `PHASE_day` | CTRL | 周期日 |

**pregnancy**
| 键 | kind | 中文名 |
|---|---|---|
| `PREG_train` | CTRL | 妊娠期运动处方 |
| `PREG_clearance` | CTRL | 产科放行状态 |
| `POSTPARTUM_rest_wk` | CTRL | 产后**计划的**休息恢复周数 |
| `POSTPARTUM_prog` | CTRL | 重返跑量进度 |
| `PELVIC_SCREEN` | CTRL | 盆底/肌骨筛查 |
| `PARITY` | OBS | 产次 |
| `LACTATION` | OBS | 哺乳状态 |
| `MONTHS_PP` | OBS | 产后月数 |

**masters**
| 键 | kind | 中文名 |
|---|---|---|
| `AGE_plan` | CTRL | 按年龄的排期决策 |
| `MASTERS_group` | CTRL | 大师组年龄带 |
| `AGE_yr` | OBS | 实足年龄 |
| `AGE_phys` | STATE | 生理年龄 |
| `VO2max_abs` | OBS | 绝对最大摄氧量（L/min） |
| `VO2max_rel` | OBS | 相对最大摄氧量（mL/kg/min） |
| `DECADE_RATE` | DERIV | 每十年下降率（%/decade） |

**youth**
| 键 | kind | 中文名 |
|---|---|---|
| `YOUTH_phase_plan` | CTRL | 按发育阶段的训练侧重 |
| `PHV_track` | CTRL | 是否追踪生长速率峰 |
| `YOUTH_load_cap` | CTRL | 青年负荷上限 |
| `PHV_age` | OBS | 生长速率峰年龄（year） |
| `MATURITY_off` | DERIV | 成熟度偏移（year） |
| `STATURE` | OBS | 身高（cm） |

**genetics**
| 键 | kind | 中文名 |
|---|---|---|
| `TRAIN_expect` | CTRL | 该个体可训练性的**先验** |
| `GENE_PANEL` | CTRL | 用哪个基因面板（若测） |
| `H2_RESP` | DERIV | 训练反应的遗传度 |
| `GENE_SCORE` | OBS | 多基因评分 |
| `FAMILY_RESP` | OBS | 一级亲属的反应 |

**responders**
| 键 | kind | 中文名 |
|---|---|---|
| `RESP_classify_plan` | CTRL | 是否下「分类应答者」这个决定 |
| `RESP_n_min` | CTRL | 分类前的最少观测量 |
| `RESP_kappa` | STATE | 个体适应增益（**潜变量**） |
| `RESP_class` | OBS | 应答者类别 |
| `DELTA_VO2` | OBS | 训练块后 VO2max 变化 |
| `TE_TRAIT` | OBS | 测量的技术误差 |

**measurement**
| 键 | kind | 中文名 |
|---|---|---|
| `SHRINK_LAMBDA` | DERIV | 收缩因子 |
| `MSE_RATIO` | DERIV | 期望平方误差比（部分池化 / 不池化） |
| `TAU2_BETW` | STATE | 个体间方差 |
| `SIGMA2_WITHIN` | STATE | 个体内测量方差 |
| `N_OBS` | CTRL | 每人观测量 |
| `PANEL_N` | CTRL | 队伍人数 |

⭐ **17 条 proxy 每一条都带 `err_mode`**（该 proxy **朝哪个方向骗人**），
由事实 I18 断言「有 proxy 无 err_mode ⇒ 红」。
⚠ 例：`VO2max_rel` 的 err_mode 逐字记着 HERITAGE 家族研究的反例 ——
「女性**初值更低**而**相对(%)增幅更大**」⇒ 归一化轴与绝对轴**对「谁进步了」可以给出相反答案**。
⚠ **出处订正（WebSearch 2026-10-16）**：这条改口的**一手**是
Skinner JS, Jaskólski A, Jaskólska A, Krasnoff J, Gagnon J, Leon AS, Rao DC, Wilmore JH, Bouchard C —
*J Appl Physiol* 2001;90(5):1770-1776 — doi:10.1152/jappl.2001.90.5.1770 — PMID 11299267
（HERITAGE Family Study；**Bouchard 是末位作者，⛔ 不是第一作者** ——
本轮取回逐字：女性初始 VO2max 更低、相对增幅更大，而**绝对变化量上无性别差异**）。
⚠ 那条 **47% 遗传度**则是**另一篇**：Bouchard C, et al. — *J Appl Physiol* 1999;87(3):1003-1008 —
doi:10.1152/jappl.1999.87.3.1003。（⛔ 别把两篇缩成一个「Bouchard 2001」。）

---

## 2. 算子（⛔ 不是形容词，是方程或单调性约束）

全部只读复用 A3（`docs/marathon/sim/model.py`），**⛔ 不抄它的方程**。

| 算子 | 形式 | 作用在 A3 的哪个量上 |
|---|---|---|
| `op_trait_gain` | `CTL_κ(t) = CTL_1(t) · κ` | `M.impulse_response` 的整条轨迹 |
| `op_trait_tau` | `κ ~ N(1, tau2)` | A3 的 CTL 增益 |
| `core_temp` / `drift_fraction_with_offset` | 任给核心体温 ⇒ 反解 `rise/plateau` **穿过 A3 自己的** `cardiac_drift_fraction` | A3 的心率漂移 |
| `luteal_pace_penalty` | 漂移增量 ⇒ 配速惩罚（%），`drift_pace_transfer` 声明 | 上面那一步的输出 |
| `age_vdot_factor` | **积分速率**形式：`35` 前 `=1`；`35→60` `exp(-r(age-35)²/2s)`；`>60` `exp(-r(s/2+age-60))` | A3 的 `daniels_*` / `riegel_time` |
| `age_slowdown_min` | 用 A3 的 Daniels 求解器把因子换成**分钟** | `M.daniels_time_for_vdot` |
| `sex_ox` / `sex_depletion_minutes` | 用 A3 的 `glycogen_time_to_depletion` | A3 的糖原耗尽时间 |
| `intake_needed_g_per_min` | 二分反解 A3 的 `glucose_available_g` | A3 的可用葡萄糖 |
| `est_partial` / `shrinkage_lambda` | `λ(n)=n/(n+σ²/τ²)`；`MSE_PP/MSE_NP ≡ λ` | 本包自己的估计器（面板跑 A3） |

⭐ **算子律 15 条**（`check_operator_laws`，本轮 **15/15 PASS**）。
其中 ⭐ **L6** 是本包「**真的锚在 A3 上**」的证据：
A3 的 `impulse_response` 对负荷序列**线性** ⇒ `CTL(κ)/CTL(1) == κ` 在**全部 196 天**上成立
（最大偏差 `6.66e-16`）⇒ 所以估计器估的是 A3 的一个**真参数**，⛔ 不是我另写的一套账。
⭐ **L13** 是一条**记录下来的 LIMIT**：它**故意 PASS**（=那条链确实推出非平凡效应），
文本里逐字写着「IF THIS EVER GOES GREEN the chain was fixed and fact I12 must be rewritten」
⇒ 这条律**绿 = 缺陷仍在**，是本包少见的**反向读数**，⛔ 别把它当成功。

---

## 3. 最小有效剂量（分段线性 + **方向**）

`DoseResponse`（frozen）带 `direction ∈ {"up","down"}`：
`direction="up"` ⇒ 要求 `d_min < d_sat`；`"down"` ⇒ 要求 `d_sat < d_min`。
⭐ 加这个字段的理由：**上界型**的已发表切点（毒性阈值、「只在此之下有益」）
在只有「阈值-饱和」两点的形状里**表达不出来**，而它会被静默写成方向相反的一条。

| key | 剂量单位 | d_min | d_sat | e_max | thr_prov | sat_prov | direction | polarity |
|---|---|---|---|---|---|---|---|---|
| `masters_age` | year | 35 | 60 | 1.0 | **LIT** | **LIT** | up | −1 |
| `postpartum_rest` | week | 3 | 12 | 1.0 | **LIT** | PRED | up | +1 |
| `phv_window` | year-from-PHV | 1 | 3 | 1.0 | PRED | PRED | up | +1 |
| `luteal_dT` | degC | 0.3 | 0.7 | 1.0 | **LIT** | **LIT** | up | −1 |
| `resp_obs_n` | count | 1 | 4 | 1.0 | PRED | PRED | up | +1 |
| `sex_ox_gap` | g/min | PRED | **LIT** | 1.0 | PRED | **LIT** | up | −1 |

⭐ **五级出处**：`REPRO / CONFORM / CALIB / PRED / LIMIT`（+ LIMIT 事实带 `self_retires_when`）。
⭐ **`thr_prov="LIT"` 只给了两处**（`masters_age` 35 岁、`postpartum_rest` 3 周 ——
两处都有**逐字**的已发表切点）。其余一律 PRED。
⇒ 事实 I16 **双向**断言这一点：把**没依据的**那行改标 LIT **红**，
把**有依据的**那行改标 PRED **也红**。

### 3.1 形状：⛔ 不是 sigmoid

sigmoid **没有真阈值**（它在 0 处就已经非零）⇒ 「最小有效剂量」这个词**不可表达**。
本包用分段线性：`d ≤ d_min ⇒ e=0`（**真等于 0**，I17 断言逐位 `== 0.0`）。

---

## 4. 事实表（19 条，各带 一手出处 · 容差 · **具名坏输入**）

⭐ 逐字实跑值见 §7.3。**分母 = 19**。

| id | tier | 被测命题 | 实跑 | 容差 |
|---|---|---|---|---|
| **I1** | REPRO | **一个共享储量常数不能同时服务两条已发表的性别臂** | 男 88.24（in）· 女 102.27（off，gap 31.27） | 两臂**各自**落在自己的容差内 |
| **I2** | REPRO | **由「耗尽臂」反推的储量能预测「摄入臂」** | M 91.80 / F 107.80 g/h | 两臂都在发表容差内，**且**共享储量必须在外 |
| **I3** | LIMIT | 反推储量之比 = **缺失轴的量级** | 0.7292 | `0.50 ≤ ratio ≤ 0.90`（双向） |
| **I4** | CONFORM | 性别轴**只到代谢、⛔ 不到适应** | sex 名 8 · 适应轴名 0 | 交为空 ∧ 两个 ox 常数都被点名 ∧ 缺口行 PROV=LIT/PRED |
| **I5** | REPRO | 从面板**量回**遗传度 | h²=0.4552 | `0.47 ± 0.05` |
| **I6** | PRED | **部分池化的增益 = λ(n)（在计划自己的 n 上）** | ratio=0.7950 vs λ(4)=0.7801 | n 对得上 ∧ 差 ≤0.05 ∧ PP 严格优于不池化 |
| **I7** | LIMIT | 支配性**有条件**：τ̂² 错时的**不对称** | scale 0.1 → 2.0767（**反转**）· scale 10 → 0.9501 | 配置的 scale 下排序仍成立 |
| **I8** | PRED | 信/不信的边界**可达且非平凡** | δ*(4)=1.4225 σ | `0.5 < δ* < 3.0 σ`（双向） |
| **I9** | CALIB | 单对测量的分类**就是抛硬币** | 抛硬币 0.4917 · 离散比 0.9827 | `±0.05` ∧ `±10%` ∧ z<2 |
| **I10** | PRED | **计划自己的 n 不够**（要非零阈值） | FP=0.1587 @n=4；n_needed=10.82 | `0.10 ≤ FP ≤ 0.25`（**双向**） |
| **I11** | CONFORM | 黄体偏移落在已发表带内 | dt0=0.5000 degC | 在带内 ∧ 模型的带 = 发表的带 ∧ 两端 LIT |
| **I12** | LIMIT | cycle→漂移→配速 链**超调**且**符号反** | d=0.6875（band<0.2）；符号与 meta 相反 | 必须**超过**平凡带 ∧ 两方对「哪一期更差」不一致 |
| **I13** | CONFORM | 大师组末段十年率在发表带内 | 7.3000 %/decade | 在 (6.8, 8.7) 内 ∧ 等于 active 列 |
| **I14** | REPRO | 年龄曲线的**形状** + 马拉松后果 | 35 岁**精确**拐点；35→60 = 13.70 min | 拐点精确 ∧ 单调 ∧ 分钟落在 8–20 |
| **I14b** | LIMIT | **拐点与样本平均斜率不能同时成立** | 模型均值 4.0834 vs 发表 7.3；补齐需 9.0402（> 8.7） | 两个方向都断言 |
| **I15** | CONFORM | 成熟锚点在已发表区间内 | PHV=13.1000 y | 在 90% CrI 内 ∧ 在项目范围 12.4–13.5 内 |
| **I16** | LIMIT | 发育窗口是 **PRED**，且必须保持 PRED | PRED/PRED，对照 masters_age=LIT | 两端 PRED ∧ 效应非零 ∧ 有依据的那行仍 LIT |
| **I17** | CONFORM | 产后闸在已发布的**最小**处 | e(≤3wk)=0 逐位；e(4wk)=0.1111 | `== 0` ∧ 之上 >0 ∧ 阈值=3wk ∧ 只有发表端 LIT |
| **I18** | CONFORM | 词表与出处**不变量** | 54 条 / 8 组 | 无缺组 ∧ 无无 err_mode 的 proxy ∧ 两种 PROV 都在用 |

### 4.1 ⭐ 具名坏输入（每条事实**各自**，全 42 条注入，**全部 FAIL**）

| id | 坏输入 | 它打的是哪一半 |
|---|---|---|
| I1 | `ox_female=6.34` → 女臂拟合上了 ⇒ 那条「一常数不服务两臂」不再成立 · `ox_male=3.0` → 男臂被打坏 | **双向** |
| I2 | `sub2h_dur=60` → 跨臂预测塌掉 · `ox_male=8.0` → 男臂摄入 144 vs 93±26 | 双向 |
| I3 | `ox_female=6.0`（比 0.90 大）· `ox_female=3.0`（比 0.50 小） | 双向 |
| I4 | `sat_prov=PRED` · `thr_prov=LIT` | 出处两半 |
| I5 | `tau2=3` · `sigma2=4` · `panel_n=16` | 方差分解 |
| I6 | `obs_n=2` · `tau2=0.1` · `panel_n=8` | 计划 n 与 λ |
| I7 | `tau2_hat_scale=0.1` · `=0.02` | 收缩不足那半 |
| I8 | `sigma2=64`（δ*=4.22 越上界）· `tau2=1e-6,sigma2=1e-6`（δ*=0.0015 越下界） | **双向** |
| I9 | `te_scale=0`（噪声被静默置零）· `te_scale=2`（噪声比声明模型大一倍） | **双向** |
| I10 | `swe_sigma=0.1` · `swe_sigma=2.0` · `obs_n=1` | 双向 |
| I11 | `luteal_dt_ref=1.5` · `=0.1` | 双向 |
| I12 | `drift_pace_transfer=0` · `perf_sd_pct=20` · `luteal_dt_ref=0.05` | 超调那半 |
| I13 | `masters_decade_rate=0.12` · `=0.19` | 双向 |
| I14 | `marathon_km=10` · `vdot_ref=30` | 距离与配速旋钮 |
| I14b | `masters_decade_rate=0.35` · `masters_age.d_min=25` | 双向 |
| I15 | `phv_age=15` · `phv_age=11` | 双向 |
| I16 | `phv_window.thr_prov=LIT` · `masters_age.thr_prov=PRED` | 双向 |
| I17 | `postpartum_rest.d_min=0` · `sat_prov=LIT` | 闸与出处 |
| I18 | 把 LIT 全部降为 PRED ⇒ 「两种都有」不成立 · `thr_prov=GUESS` | 出处面 |

⚠ **只准动模型输入**：已发表的**期望值**（`PUB_*`）**不在** `IndParams` 里
⇒ 喂靶动不了期望 ⇒ 每一次红都是真的（否则把期望一起动掉 = **假红**）。

---

## 5. 模型预测 vs 文献值：**在数据结构上分开**，⛔ 不是靠散文标注

| 层 | 住在哪 | 能不能被喂靶动 |
|---|---|---|
| **模型输入** | `IndParams` / `M.Params` 的字段 | ✅ 能（这就是喂靶面） |
| **已发表期望** | `facts_individual.PUB_*`（模块常量） | ❌ 不能（**故意**） |
| **降级/自退役声明** | `FactResult.self_retires_when` | ❌ 不能（是人读的） |

⇒ 事实里 `sim` 与 `published` 是**两个字段**，⛔ 不是一句话里的两个数。

---

## 6. ⭐ 一条实打实的发现：A2 缺了一条**性别轴**（由它的**自己那一行**证）

**A2 自己的表**（`:206`）把 `CHO_ox_rate` 分成
「男 5.1±0.5 / 女 4.4±0.5 g/h」，而 **A2 的分类面没有性别维度**。
本包把它变成三个**可跑**的断言（I1/I2/I3），实测：

1. A3 的**单个** `glycogen_store_g=450` **复现了男臂**（88.24 vs 84±7）
   而**在女臂上失败**（102.27 vs 71±5，gap 31.27 ≫ tol 5）。（I1）
2. ⭐ **跨臂传递**：由**女臂**（一个已发表量）反推出的储量 312.4 g，
   喂进 **A3 自己的** `glucose_available_g` 后**预测出男臂之外的另一个已发表量** ——
   女臂摄入 **107.80 vs 108±22 g/h（gap 0.20）**；而**共享**储量会预测 **39.00**（gap 69）。
   男臂同理：反推 428.4 g ⇒ 预测 **91.80 vs 93±26（gap 1.20）**。（I2）
   ⇒ 两个**独立发表**的量，**一旦**允许储量分性别就互相吻合到约 1 g/h。
3. 反推储量之比 **0.7292** = 那条缺失轴在**量级**上值多少（≈27%）。（I3）

⚠ 同时记着 A2 `:206-212` 的那个 ⚠ 框：`CHO_ox_rate` 的 `g·h⁻¹` 标签**自相矛盾**
（按 g/h 读得 7.14 g，而需要 450 g，差 60×）。本包**引那个 ⚠ 框**，
⛔ **不单方面选一侧** —— 本包只用「男女**之比**」与「耗尽/摄入**分钟与 g/h**」这些
**两侧读法都成立**的量。（I3 的 `src` 字段里逐字挂着那个 ⚠ 框。）

### 6.1 ⭐ 第二类发现（A4 的 L8 从散文变成两个数）

A4 L8 逐字说「低数据下分层（部分池化）**严格优于**逐任务微调，增益是收缩因子 `n/(n+tau²)` 的函数」。
本包把它变成：`MSE_PP/MSE_NP ≡ λ(n) = n/(n+σ²/τ²)`（σ²=1 归一后**就是**那个式子）；
`λ(1) = h²` **恰好**把先验宽度接到已发表的 47% 上；面板实跑 **0.7950 vs λ(4)=0.7801**。
⭐ 并且**量出了逃逸**（A4 没写的）：τ̂² **低估**（收缩不足）会**反转**排序
（scale=0.1 ⇒ ratio **2.0767 > 1**），τ̂² **高估**只**优雅退化**向不池化那个估计器
（因为 λ=1 **就是**它）⇒ ⛔ **不是对称脆弱**。（I7）

---

## 7. 可跑的判据（一条命令 + 期望输出 + 实跑输出）

### 命令

```bash
cd docs/marathon/ext/individual
python -X utf8 run_individual.py            # facts + 算子律
python -X utf8 run_individual.py --selftest # 每条具名坏输入（必须变红）+ 覆盖面闸
python -X utf8 run_individual.py --meta     # 负控的负控（无关扰动必须仍绿）
python -X utf8 run_individual.py --laws     # 只跑算子律
```

### 退出码语义（与 A3 的 `sim/run_all.py` 同形）

```
0 : 每条 fact 都 PASS，且没有 SKIP/ERROR，且所有算子律成立，且 19/19 条过双向负控
1 : 至少一条 fact FAIL（或算子律 FAIL），或某条 fact 没过双向负控（=未被自证）
2 : 至少一条 SKIP/ERROR（「没跑」⛔ 不等于「通过」），或自检契约被违反，或覆盖面闸失败
```

### 实跑输出（2026-10-16 14:55，逐字）

```
19/19 facts PASS   (fail=0 skip=0 error=0 ; floor=19)
operator laws rc=0
```
```
facts passing all three conditions: 19/19  (not passing = [])
```
```
15/15 laws PASS
```

逐条实跑值（`sim=` 侧，逐字）：

```
I1  male 88.24min OK / female 102.27min OFF
I2  M 91.80 / F 107.80 g/h
I3  ratio=0.7292
I4  sex names=8 adaptation names=0
I5  h2=0.4552
I6  ratio=0.7950 (lambda=0.7801)
I7  ratio=0.7950 < 1
I8  delta*=1.4225 sigma
I9  coin flip=0.4917 spread ratio=0.9827
I10 FP=0.1587 at n=4, n_needed=10.82
I11 dt0=0.5000 degC
I12 chain d=0.6875 vs published |d| <= 0.2
I13 7.3000 %/decade
I14 exact knee at 35; slowdown 35->60 = 13.70 min
I14b average 4.0834 vs published 7.3 ; required 9.0402 > 8.7
I15 PHV age=13.1000
I16 phv_window PRED/PRED, masters_age LIT
I17 e(<=3.0wk)=0, e(4wk)=0.1111
I18 54 entries / 8 groups
```

### 自检输出（实跑）

```
  control rc=0 (expect 0) ; coverage rc=0 (expect 0)
  SELFTEST: OK -- all 19 facts pass the DOUBLE-SIDED control
```
覆盖面闸（实跑逐字）：
```
  facts               : 19  (floor 19)
  facts with bad input: 19/19
  IndParams knobs     : 18 -> [...]
  knobs exercised     : (同一张清单，18/18)
  drs_override targets: all resolve to real DoseResponse fields
  coverage rc=0
```
⭐ **计数下界（`FACTS_FLOOR = 19`）**：上面的 `19/19 facts PASS` 里那个 **19 = `len(FACTS)`，是【相对量】**——
⚠ 若某条 fact **因条件性注册被静默移除**（⛔ 不是构造失败，那种会抛、走 rc=2），
输出会从 `19/19` 变成 `18/18` 而**仍然全绿**。
⇒ 故在 `run_suite` 与 `check_coverage` **两处**各加一道下界（`< 19` ⇒ 报红，`rc=2`），
并在**两处输出里都打出 `floor`**（准则：数出来的闸必须断言下界、且报告须同时打出分母）。
⚠ **作用域（⛔ 别当大缺陷）**：它只覆盖「**条件性静默移除**」——
构造失败会抛 ⇒ 走 rc=2（「没跑」）⇒ 那条路本来就已被覆盖。
✅ **喂靶实测（已知坏样本，`C:\tmp\probe_floor_two_surfaces.py`，⛔ 不改本包文件 —— 只在内存里 patch 模块对象、逐例复原）**：

三面登记（`FACTS` 运行面 · `FACT_ID` 查表面 · `BAD_INPUTS` 具名坏输入面）**逐个喂**：

| 喂靶 | rc(run_suite) | rc(check_coverage) | floor 行 |
|---|---|---|---|
| 原样 | 0 | 0 | 无 |
| **三个面同时摘掉 1 条**（= 真·静默注销的形状） | **2** | **2** | 有 |
| **只摘 `FACTS` 1 条**（面间不一致） | **2** | **2** | 有 |
| **只摘 `FACT_ID` 1 条** | **抛 `KeyError`**（`control_audit` 迭代 `BAD_INPUTS` 时查 `FACT_ID`） | **2** | 有 |
| 复原后 | 0 | 0 | 无 |

⭐ **判别性对照（证「红是 floor 造成的」，⛔ 不是隔壁某道闸顺手红）**：
同一条 18 条登记，把 `FACTS_FLOOR` 在内存里 patch 成 1（**盘上文件 ⛔ 没动**）⇒
`18/18 facts PASS (fail=0 skip=0 error=0 ; floor=1)`、**rc=0** —— **全绿**。
⇒ 那个 `18/18` 真的会读成全绿；把它变红的**就是** floor。

⚠ **一条如实记下的边界**：`FACT_ID` 那一面在本包**不是静默的** —— 摘掉它会让
`control_audit` 抛 `KeyError`（**响**），而 `check_coverage` 的 `len(F.FACT_ID)` 项同时把它判红
（rc=2）。⇒ 闸读两个面的**收益**在此处是「**多一道非静默的登记**」，
⛔ **不是**「不加它就全绿」（那句我没有实测到，故不写）。
⭐ **红只有一种形态**：**42 条注入全部 `status=FAIL`**，⛔ **没有一条是 ERROR**。
⇒ 本包**没有**「靠构造层抛异常冒充断言会红」的事实。
（✎ 这一条是本包在自查中**修掉**的：I8 原有两个坏输入**都不红**（δ\* 落在 0.5040 与 2.4028，
**仍在带内**）；已换成 `sigma2=64`（4.2159）与 `{"tau2":1e-6,"sigma2":1e-6}`（0.0015）**双向**越界。）

### ⭐ 三层自检 + 每条事实的**双向**负控

```
第 1 层 control      : 好参数 ⇒ 19/19 全绿            （证它**能**绿）
第 2 层 selftest     : 每条喂具名坏输入 ⇒ 42/42 变红   （证它**能**红）
第 3 层 meta-selftest: 每条喂**无关**扰动 ⇒ 19/19 仍绿 （证第 2 层的红**不是自动的**）
```
⭐ 第 3 层还带一条**物证**（`perturbation_real`）：那条「无关」扰动必须**真的动过别的量**
（逐条 `witness` 非空，如 `I14: witness=I10,I5,I6,I7,I9`）
⇒ ⛔ 否则「保持绿」是**空喂**换来的**恒真话**。
⚠ 空喂曾**真的**造成过失败：修 I14b/I18 之前，这两条的 `noop_green=0`
（因为它们当时**本来就红**）⇒ 被控制表当场抓住，⛔ 不是靠我读代码看出来的。

### ⭐ 自检抓到的真 bug（留在文件注释里，⛔ 不抹掉）

1. **`_reference_ctl` 用错日子**（`model_individual.py` 的 `observe_kappa` 注释处）：
   原先除以**块末**的 CTL 而不是**同一天**的 ⇒ 每一次观测都被静默缩放。
   ⇒ 被「面板实测 vs 闭式解」那条对照抓住（比值差 **7.8%**），修后差 **1.9%**。
2. **手搓 LCG 的 σ̂² = 0.8366**（⛔ 不是 1.0）⇒ 换成 `random.Random(seed).normalvariate`。
   ⭐ 这条差点被漏掉：面板比对的偏差**同时**来自上面两条，只修一条会留下**半个修复**。
3. **年龄核与 Tanaka & Seals 2008 自己的逐字矛盾**：乘积形式 `(1-r·e(age))^decades` 让
   35–60 的**每年**降幅（0.6905 %/yr 绝对；相对 0.7554 %/yr）**不小于** 60 岁之后的 0.73 %/yr，
   而 Tanaka & Seals 2008 逐字说「progressively steeper declines thereafter」。
   ⇒ 改写为**积分速率**形式（§2 表），末段比例**精确**等于发表的十年比。

---

## 8. ⛔ 未核 / 未取得 / 退役（⛔ 不许把「判不了」写成结论）

| 项 | 状态 | 逐字 |
|---|---|---|
| **LTAD 敏感期窗口** | ⛔ **无一手证据**（已核） | Ford 2011 逐字：`there is a lack of empirical evidence upon which the model is based, and interpretations of the model are restricted because the data on which it is based rely on questionable assumptions and erroneous methodologies` ⇒ 本包把 `phv_window` 标 **PRED**，并用 I16 **双向**断言它必须保持 PRED |
| **月经周期对成绩的影响** | ⚠ **文献本身没结论** | McNulty 2020 逐字：一般指南 `cannot be formed; rather, it is recommended that a personalised approach should be taken` ⇒ 本包**⛔ 不给**「按周期排课」的副作用承诺，只记 I11/I12 |
| **`OCP_*` / `HORMONE_MILIEU` 的定量效应** | ⛔ **未核**（本轮未检索 → ⛔ 不写成「文献里没有」） | 见 §8.1 |
| **基因面板 / 多基因评分对训练反应的可操作效应** | ⛔ **未核** | `GENE_PANEL`/`GENE_SCORE` 只作为 CTRL/OBS **存在**，⛔ 无定量算子 |
| **A2 的 `:206-212` ⚠ 框** | ⚠ **矛盾未裁** | 本包**引**它，⛔ 不选边（§6） |
| **I3 / I7 / I12 / I14b / I16** | ⭐ **LIMIT，自带 `self_retires_when`** | 一旦补上缺的机制，它们**会变红** —— 那是设计，⛔ 不是故障 |

### 检索通道状态 + 一手出处（⚠ 分开记，⛔ 不把「搜不到」写成「没有」）

⚠ **本轮（2026-10-16）的通路**：`wigolo` **整个网络层不通**（`fetch` 超时、搜索池 `healthy 1/5`）
⇒ 本包的出处一律走**内置 `WebSearch`** 逐条取回并**与本包代码里的 DOI/PMID 逐条对拍**，
**每条都标 `WebSearch 2026-10-16`**。（⚠ 与 D7 是同一次通路更正。）

⭐ **本包的 5 条承重出处**，逐条给作者 · 期刊 · 年 · 卷期页 · DOI · PMID：

| 常量 / 位置 | 一手出处（作者 —— 期刊 年;卷(期):页 —— DOI —— PMID） |
|---|---|
| `PUB_TANAKA`（`facts_individual.py`）· `model_individual.py:357,364,368` 的 `thr_src` | Tanaka H, Seals DR — *The Journal of Physiology* 2008 Jan 1;586(1):55-63 — doi:10.1113/jphysiol.2007.141879 — PMID 17717011 ✔WebSearch 2026-10-16（⭐ **摘要逐字**："Peak endurance performance is maintained until ~35 years of age, followed by modest declines until 50–60 years, then **progressively steeper declines**" ⇒ 与本包引的那句**逐字对上**，且**拐点 35** 与 `age_knee` 对上） |
| `PUB_WILSON`（`facts_individual.py:158`）· `model_individual.py:492` | Wilson TM, Tanaka H — *Am J Physiol Heart Circ Physiol* 2000 Mar;278(3):H829-834 — doi:10.1152/ajpheart.2000.278.3.H829 — PMID 10710351 ✔WebSearch 2026-10-16（**meta 分析**，相对降幅逐十年：**−8.7 久坐 / −7.3 活动 / −6.8 耐力训练** %/decade ⇒ 与 `masters_decade_rate=0.073` **逐数对上**） |
| §1.2 的 err_mode 反例（`VO2max_rel`） | Skinner JS, Jaskólski A, Jaskólska A, Krasnoff J, Gagnon J, Leon AS, Rao DC, Wilmore JH, Bouchard C — *J Appl Physiol* 2001;90(5):1770-1776 — doi:10.1152/jappl.2001.90.5.1770 — PMID 11299267 ✔WebSearch 2026-10-16（HERITAGE；⚠ **Bouchard 是末位作者**，⛔ 不是「Bouchard 2001」。取回逐字：**绝对 ΔVO2max 无性别差异，而女性初值更低、相对增幅更大** ⇒ 与本包 err_mode 记的那句**逐字对上**） |
| §1.2 提到的 **47% 遗传度** | Bouchard C, An P, Rice T, Skinner JS, Wilmore JH, Gagnon J, Pérusse L, Leon AS, Rao DC — *J Appl Physiol* 1999;87(3):1003-1008 — doi:10.1152/jappl.1999.87.3.1003 — PMID 10484570 ✔WebSearch 2026-10-16（⚠ **与上一行是两篇**，⛔ 不许缩成一条；取回逐字：**最大遗传度估计 47%**，家系间方差为家系内的 2.5 倍 ⇒ 与 `HERITABILITY` 那个值**对上**） |
| **LTAD 敏感期窗口**（`phv_window` 的 PRED 依据） | Ford P, De Ste Croix M, Lloyd R, Meyers R, Moosavi M, Oliver J, Till K, Williams C — *Journal of Sports Sciences* 2011;29(4):389-402 — doi:10.1080/02640414.2010.536849 — PMID 21259156 ✔WebSearch 2026-10-16（⚠ **DOI 与 PMID 两条都经第二轮订正**，见 §8.2；该长发育模型被批评为缺少实证依据；本包引的逐字句**取自该文对 LTAD 的批评**） |
| **月经周期对成绩的影响** | McNulty KL, Elliott-Sale KJ, Dolan E, Swinton PA, Ansdell P, Goodall S, Thomas K, Hicks KM — *Sports Medicine* 2020;50(10):1813-1827 — doi:10.1007/s40279-020-01319-3 — PMID 32661839 ✔WebSearch 2026-10-16（系统综述与 meta 分析：总体效应很小且证据质量偏低 ⇒「一般指南无法形成」） |
| ⭐ **本包轴上的一条立场声明**（⚠ 本轮普查才发现，⛔ 第一轮漏了） | Sims ST, Kerksick CM, Smith-Ryan AE, Janse de Jonge XAK, Hirsch KR, Arent SM, Hewlings SJ, Kleiner SM, Bustillo E, Tartar JL, Starratt VG, Kreider RB 等 — *JISSN* 2023;20(1):2204066 — doi:10.1080/15502783.2023.2204066 — PMID 37221858 ✔（**ISSN position stand: nutritional concerns of the female athlete**；⚠ **只核到它的存在与元数据，⛔ 全文未读** ⇒ ⛔ 不许说它支持/否证本包任何一条事实） |

⚠ **一处须点名的措辞**：D13 的 §8 表把出处简写成「Ford 2011」「McNulty 2020」++
⇒ 本轮已把**作者列表 / 卷期页 / DOI / PMID**补全在**上表**；⛔ 但**正文里的简写保留**
（它是**引用标签**，⛔ 不是出处本身，两者**同时在场**才不误导）。

⚠ **一条与取回内容相关的限定**：Wilson & Tanaka 2000 自己的**结论**是
「no support for the hypothesis that the rate of decline is related to training status」
（训练状态**不解释**降幅差）⇒ 本包**只用它发表的那三个十年率当区间**，
⛔ **不倒过来**断言「耐力训练能减缓衰退」。（事实 I13 断言末段速率落在发表带内，
⛔ 不解释**为什么**。）

⇒ ⛔ **不得**把本包标着「未核」的条目读成「文献里不存在」——
那条是**我的通路坏了**（`OCP_*` / 基因面板两行**本轮确实未检索**），
⛔ 不是**世界的事实**。（准则 08：未核就写未核。）

### 8.1 本轮 WebSearch 的原始 query（⚠ 供复核，⛔ 不转述为结论）

```
1) Tanaka Seals 2008 endurance performance masters athletes age associated changes Journal of Physiology 10.1113/jphysiol.2007.141879
2) Wilson Tanaka 2000 meta-analysis age-associated decline maximal aerobic capacity men training status 10.1152/ajpheart.2000.278.3.H829
3) Bouchard 2001 HERITAGE family study VO2max sex differences training response Journal of Applied Physiology 90 1770
4) Bouchard 1999 47% heritability VO2max training response Journal of Applied Physiology 87 1003
5) Ford 2011 long term athlete development model critical review Journal of Sports Sciences 10.1080/02640414.2010.534803
6) McNulty 2020 menstrual cycle exercise performance meta-analysis Sports Medicine 10.1007/s40279-020-01319-3
```

⚠ 第 3 条 query 里我先写了「Bouchard 2001」—— ⚠ WebSearch 当场**纠正了这条**：
J Appl Physiol 2001;90(5) 那篇的**第一作者是 Skinner**（**Bouchard 是末位**）
⇒ ⭐ **是「我的 query 措辞」错了**（我照抄了本包 README 里的简写），⛔ 不是文献的问题。
已按取回内容改在 §1.2 与上表。

### 8.2 ⚠⚠ **我写的出处里有三个值是错的**（分属两篇）—— 被第二条通路当场抓住（⛔ 不许静默改掉）

⚠ **事发**：我按 WebSearch 取回的内容往上表填**卷期页 / DOI / PMID** 时，
**有三处是我「顺手补全」的，而没有出现在那一次取回的结果里**。它们**都是错的**：

| 条目 | 我写下的 | **实测（Europe PMC，按 DOI 反查）** | 差 |
|---|---|---|---|
| **Ford 2011 的 DOI** | `10.1080/02640414.2010.534803` | **`10.1080/02640414.2010.536849`** | 尾号 `534803`→`536849` |
| **Ford 2011 的 PMID** | `21259134` | **`21259156`** | `…134`→`…156` |
| **McNulty 2020 的 PMID** | `32720387` | **`32661839`** | 完全不同的一条 |

⭐ **为什么这比一般笔误贵**：⚠ **一个错的 DOI/PMID 长得和一个对的完全一样** ——
它随条目一起被复制、被引用、被当成「有人核过」的证据；⛔ 而**没有任何校验会红**
（准则 21 的孪生：**错误的形状不触发检查**）。

⭐ **抓到它的那条通路（= 本轮新增的第六条）**：
```
https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:"<doi>"&format=json&resultType=core&pageSize=1
```
它**按 DOI 反查**，一次给出 `pmid / journalInfo{volume,issue} / pageInfo / authorString / title`
⇒ ⭐ **DOI↔PMID↔卷期页 是它【同一次返回】里的同一行**，⛔ 不是我从两处各自拼的
（准则 32：**量到的那一份必须就是写下的那一份**）。
⚠ **同轮实测**：`eutils.ncbi.nlm.nih.gov`（PubMed E-utilities）**这条通路不通**（`http=000`，61 s 超时）
⇒ ⭐ 若只试那一条，我会得出「PMID 无法核」并**把三个错值留在盘上**。

⭐ **本包因此新增一条规矩（写在文件里，⛔ 不是「下次注意」）**：
> **凡写下 DOI / PMID / 卷期页，必须是【同一次返回里的同一行】。**
> ⛔ 不许「从 A 处取 DOI、从 B 处补 PMID、凭印象补页码」——
> ⚠ 那正是本次三个错值的**成因**，而它们**看起来完全正常**。
> ⭐ 判据：写完一行出处后，把那行的 DOI **原样喂回去**重取一次，
> 看**同一行**是否给出我写下的 PMID / 卷 / 期 / 页。

---

## 9. 文件清单

```
docs/marathon/ext/individual/
  README.md                 ← 本文件（VOCAB 54/8 + 键⇔中文名 + 一手出处 + 实跑输出）
  model_individual.py       ← VOCAB / DoseResponse×6 / IndParams / 算子 / 15 条算子律
  facts_individual.py       ← 19 条 fact + BAD_INPUTS(42) + NOOP_INPUTS + control_audit
  run_individual.py         ← 入口（--selftest / --meta / --laws）+ check_coverage
                                + FACTS_FLOOR=19（计数下界，run_suite 与 check_coverage 两处报红）
```
一次性依赖：`docs/marathon/sim/model.py`（**A3，只读**，⛔ 不抄它的方程）。

⭐ **本包对 A2 的关系**：**补充**，⛔ **不编辑** A2。§6 那条发现是**读 A2 自己那一行**读出来的
（A2 表里的男女两值 + 它的分类面没有性别维度），⛔ 不是我改 A2 改出来的。
