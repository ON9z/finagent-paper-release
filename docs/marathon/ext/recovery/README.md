# A8 · 恢复 / 营养 / 保养面（`docs/marathon/ext/recovery/`）

> 建目录时刻：**2026-10-16 13:13**（从 `date` 读，⛔ 非手写）。
> 归属：本目录 = A8 的**唯一**写入面。⛔ 本目录**没有**改动 `docs/marathon/sim/**`（属 A3）。

## 0. 这一份在做什么

用户逐字点名的域：「后期…跑前跑后分别热身、缓和、拉伸、按摩、保养、饮食、运动健康等等」。
「睡眠好」「按摩有效」这类话**算不出数**（GOAL §0 的收线判据）。故本目录把每条干预写成

> **作用在 A3 状态向量 `ATL`(疲劳) / `D`(累积损伤) / `G`(糖原) 上的一个算子**，
> 形如 `x_t = F(x_{t-1}, w_t; θ(d))`，`θ` = 被**剂量 d** 改变的那个参数。

并且**只 import、只读复用** A3 的 `sim/model.py`：本目录里每一个算子最终都落到 A3 的某个函数上
（`impulse_response` / `damage_series` / `glycogen_time_to_depletion` / `supercompensated_store` /
`glucose_available_g`），⛔ 本目录**不复制** A3 的方程。复用面由断言 L4a 逐位钉住。

**本目录遵守的硬约束**：⛔ 不占 GPU / 不起训练 · ⛔ 不碰 `b0bg06qzt` · ⛔ 不碰冻结件 ·
⛔ 不写生产库 · ⛔ 不提交 git · ⛔ 不新增守卫/钩子/告警 · ⛔ 不改机制/权限/schema ·
⛔ 只写本目录。

---

## 1. 名字普查（准则 24：进任何域之前先**列出它的名字**）

`RECOVERY_VOCAB` = **63** 条，11 组。⛔ 这张表是**先列出来的清单**，不是 grep 搜出来的
（grep 只在你猜对了词时有效；搜不到会被读成「不存在」）。

`kind` 四值：`CTRL` 控制量（教练/运动员能下）· `OBS` 观测量（只能测）· `STATE` 状态量 · `DERIV` 派生量。
`proxy_of` 非空 ⇒ 它是**代理量**，**必须**给 `err_mode`（说明它往哪个方向骗你）。
实测分类：`CTRL 45 · OBS 14 · STATE 2 · DERIV 2`；其中 **14 条是代理量**。

| 组 | n | 控制量（CTRL） | 观测/代理量（OBS，含 err_mode） |
|---|---|---|---|
| 睡眠 | 9 | `t_sleep`(h) · `t_nap`(min) · `t_nap_gap`(h) · `n_rest`(day/wk) | `Sleep_h`(↔`t_sleep`：自报双向偏) · `SE_sleep`(卧床≠睡眠) · `Sleep_q`(与客观参数相关弱) |
| 按摩 | 5 | `t_massage`(min) · `MAS_type` · `p_massage`(N·cm⁻²) · `t_massage_delay`(h) | `DOMS`(1-10 主观；与 CK 相关弱 ⇒ 把"感觉好了"读成"修好了") |
| 拉伸 | 5 | `t_stretch`(s/肌群) · `STR_mode` · `T_str_time` | `ROM`(deg；变大≠损伤变小，**单向骗你**) · `Stiff_passive`(N·m⁻¹；测量完整率崩塌，缺失**无告警**) |
| 热身 | 5 | `t_warmup`(min) · `I_warmup`(%HRmax) · `t_gap_wu`(min) | `T_body`(degC；**滞后**于肌温) · `T_muscle`(有创 ⇒ 实际几乎不测) |
| 缓和 | 3 | `t_cooldown`(min) · `I_cooldown`(%HRmax) | `La_clear`(mmol·L⁻¹·min⁻¹；**清得快≠恢复好**) |
| 冷疗 | 6 | `T_water`(degC) · `t_immerse`(min) · `d_immerse` · `t_cold_delay`(min) · `T_cryo`(degC) | `T_skin`(degC；**不反映**肌温) |
| 加压 | 4 | `p_comp`(mmHg) · `t_comp`(h) · `COMP_site` · `IPC_cycle` | — |
| 营养 | 10 | `CHO_day`(g·kg⁻¹·d⁻¹) · `CHO_race`(g·h⁻¹) · `CHO_mix` · `CHO_timing`(h) · `PRO_day`(g·kg⁻¹·d⁻¹) · `PRO_timing`(h) · `LEU`(g/meal) · `CAF`(mg·kg⁻¹) | `G_refill`(mmol·kg⁻¹·h⁻¹；**单次**活检给不出速率) |
| 水合 | 6 | `FLUID_rate`(mL·h⁻¹) · `Na_rate`(mg·h⁻¹) | `Sweat_rate`(L·h⁻¹；个体内变异可达 2×) · `BM_loss_pct`(%；把**总质量**当**水**⇒双向) · `USG`(饮水后即回假正常) |
| 减量 | 6 | `T_taper`(day) · `f_taper_vol` · `f_taper_int` · `f_taper_freq` · `taper_mode` · `T_actrec`(min) | — |
| 保养 | 4 | `t_sauna`(min) · `T_sauna`(degC) · `t_contrast`(min) · `sleep_hygiene` | — |

⚠ **它与 A2 §3.5 的关系**：A2 的 `t_sleep / n_rest / T_actrec / T_taper / f_taper_vol / f_taper_int /
CHO_race / CHO_day / PRO_day / FLUID_rate / Na_rate / CAF` 是控制量，本表**沿用**；
本表**新增**的是每个量的 `protocol`（怎么测/怎么下）与每条 `OBS` 的 `err_mode`。
⛔ 本文件**没有**改 A2。

---

## 2. 算子（任务 2：⛔ 不是形容词，是方程或单调性约束）

四族。每族只改 `θ` 的**一个位置**，故四族给出**可区分的**预测（L7 把这条变成了会红的断言）。

| 族 | 方程 | 改的是 | 症状 |
|---|---|---|---|
| **Ω_T** 时间常数 | `ATL_t = ATL_{t-1} + (w_t − ATL_{t-1})/τ2_eff`，`τ2_eff = τ2·(1 − e(d))` | 响应**速度** | 疲劳消散快慢 |
| **Ω_R** 恢复通量 | `ATL_t = max(0, ATL_{t-1} + (w_t − ATL_{t-1})/τ2 − R(d))` | 每天的**汇** | 把疲劳整体压低 |
| **Ω_G** 增益 | `CTL_t = CTL_{t-1} + (κ(d)·w_t − CTL_{t-1})/τ1`，`κ = 1 − e(d)` | 刺激→适应**比例** | 同样训练量，适应少 |
| **Ω_C** 上限 | `D_t = D_{t-1} + k·max(0, w − cap·ψ)^p − r·(1+e(d))·D_{t-1}` | 耐受限 / 修复率 | 累积损伤高低 |

**干预 → 算子** 的落点（节选）：
- 睡眠亏欠 ⇒ Ω_T（`τ2_eff` 降 ⇒ 疲劳消散慢）**且** Ω_C（修复率降）；⭐ 两条通道**阈值不同**（§3）
- 冷水浸泡 ⇒ **Ω_R + Ω_G 双算子**：既压 `ATL`，又钝化适应增益（R10/R11/R15）
- 赛后按摩 / 加压 / 缓和 ⇒ Ω_R（加入非负恢复通量）
- 赛中碳水 ⇒ 糖原算子（落到 A3 的 `glucose_available_g`）：把耗竭时刻沿时间轴后移
- 减量 ⇒ **不是**一个算子，而是一条**参数自由的时长轨迹**（§3.3）

**单调性约束**（`check_operator_laws`，**14** 条，逐条会红）：

| 律 | 内容 |
|---|---|
| L1 | `e(d)` 单调不减、`0 ≤ e ≤ e_max`、`e(d≤d_min)=0`、`e(d≥d_sat)=e_max`（7 条剂量-响应全覆盖） |
| L2 / L3 | Ω_T 的**阈值恒等**（`d≤d_min` ⇒ 轨迹与基线**逐位**相等）与**饱和恒等**（`d≥d_sat` ⇒ 与 `d=d_sat` 逐位相等） |
| L4a | ⭐ `R=0` 时 Ω_R 的积分器与 A3 的 `impulse_response` **逐位**相同（196 天，ATL/CTL/TSB 三项） |
| L4b / L5 / L6 | Ω_R / Ω_G / Ω_C 各自在剂量上**逐点单调**（更强的一侧：ATL/CTL/D 逐点不增/不减） |
| L7 | ⭐ **三族可区分**：同剂量下 Ω_T ≢ Ω_R 的轨迹；且 Ω_R 被 0 下界截断（Ω_T 不需要截断） |
| L8a–c | 减量最优时长的解析解 vs A3 前向积分（见 §3.3） |
| L7b | ⭐ ATL 下界**真的会咬住**（大 R 下钳到恰好 0；去掉钳位给 −546.98）—— 见 §7 类②命中 1 |
| L9 / L9b | 水合阈值在场；量的最优是**角点**（见 §3.3） |

---

## 3. 最小有效剂量（任务 3）

### 3.1 形状：分段线性，⛔ 不是 sigmoid

```
e(d) = 0                                      d ≤ d_min      ← 阈值
     = e_max·(d − d_min)/(d_sat − d_min)       d_min < d < d_sat
     = e_max                                   d ≥ d_sat      ← 饱和
```

⛔ 不用 sigmoid：sigmoid 没有**真正的**阈值，因此**回答不了**「低于它无效应」这个问题
（准则 06：一条判不出为假的判据可能是恒真）。分段线性把这件事变成**可执行**的两条恒等式：
`e(d≤d_min)==0` **恰好**、`e(d≥d_sat)==e_max` **恰好**（L1/L2/L3）。

### 3.2 ⭐ 最小有效剂量段（逐字，交付判据要求的那一段）

> **睡眠**是唯一一条在**两个通道**上都拿得到一手阈值的恢复类干预，而两个阈值**不同**：
> **表现**通道的最小有效剂量是**亏欠 2 h/night（即 ≤ 6 h）**，出自 Craven 2022 自己的分组切点
> （逐字：control = `> 6 h in any 24 h period`，intervention = `≤ 6 h sleep in any 24 h period`）；
> **损伤**通道的最小有效剂量是**亏欠 0 h/night（即 < 8 h）**，出自 Milewski 2014 自己的切点
> （逐字：`Athletes who slept on average <8 hours per night were 1.7 times ... more likely to have
> had an injury`）。饱和点取值：表现通道取 Van Dongen 2003 的最大限制臂（4 h TIB ⇒ 亏欠 4 h）为
> 饱和，**这一条是文献臂**；损伤通道的饱和点（亏欠 3 h）**没有文献值，是本模型作出的可测预测**。
> ⇒ 本模型由此得到一条**可测预测**：把 `t_sleep` 从 6.0 h 提到 8.0 h，**表现**通道收益**恰好为 0**
> （6 h 已达该通道阈值），而**损伤**通道收益 > 0（8 h 才是它的阈值）。
> 直白的判据是：「**7 h 睡眠比 6 h 更能防伤，但不更能提成绩**」。
> ⚠ **这一条组合命题（"两通道阈值不同"）没有任何一篇文献直接给过** —— 两个阈值各自有一手出处，
> 而它们的**不同**是本模型的**推断**，⛔ 不是文献值。R6 就是它的具名断言。

其余两条有**一手阈值**的：
- **水合**：阈值 = **体重丢失 2%**，逐字出自 ACSM 2007 Position Stand（`prevent excessive (>2% body
  weight loss from water deficit) dehydration`）。⚠ ACSM 只给**阈值不给斜率** ⇒ 本模型的斜率是 **PRED**。
- **赛中碳水**：**推荐上界 90 g·h⁻¹**，逐字出自 J Appl Physiol 2024（现行推荐 `30-90 g·hr-1`）。
  ⚠ 这是**推荐上界**，⛔ **不是**生理饱和点；生理饱和点（外源氧化上限）本轮**未取得**一手续值。

**只有 PRED、没有文献阈值**的（⛔ 已在数据结构里标出，见 §5）：

| 剂量-响应 | 通道 | `d_min` | `d_sat` | `e_max` | 阈值出处 |
|---|---|---|---|---|---|
| `sleep_perf` | ATL | 2.0 h | 4.0 h | 0.45 | **LIT**（Craven 6 h 切点） |
| `sleep_inj` | D | 0.0 h | 3.0 h | 0.70 | **LIT**（Milewski 8 h 切点） |
| `cwi_atl` | ATL | 5.0 min | 15.0 min | 0.35 | **PRED**（本轮未取得阈值文献值） |
| `cwi_gain` | CTL_gain | 5.0 min | 15.0 min | 0.25 | **PRED**（饱和比例是 CALIB，见 R11） |
| `hyd_perf` | PERF | 2.0 % | 5.0 % | 0.10 | **LIT**（ACSM 2%）；饱和点是 **PRED** |
| `cho_exo` | G | 0.0 g·h⁻¹ | 90.0 g·h⁻¹ | 1.0 | **LIT**（推荐上界，⛔ 非生理饱和点） |

### 3.3 ⭐ 减量：一条**参数自由**的函数形（比阈值-饱和更强）

减量时长不能塞进上面的分段线性核 —— 它有一个**解析最优**，而最优**不是**参数的函数：

```
设块负荷 w_b、减量期以 w_t = f·w_b 走 T 天、比赛在减量末，CTL_start = c·w_b：
  perf(T) = CTL(T) − ATL(T) = w_b·[(c−f)·α1^T − (a−f)·α2^T],  α_i = 1 − 1/τ_i
  d/dT = 0  ⇒  T* = ln[ (a−f)·ln α2 / ((c−f)·ln α1) ] / ln(α1/α2)
```

⚠ **必须用离散形**：A3 的递推是 `x ← x(1 − 1/τ) + w/τ`，衰减因子是 `α^T`，**不是** `e^{−T/τ}`。
教科书的连续形 `ln(τ1/τ2)/(1/τ2 − 1/τ1)` 与 A3 的系统性差 **~0.7 d**（L8b 实测，且**不许**拿它冒充
"A3 的解析解"）。

两条**可证伪**性质：
- **(i)** `c=a=1`（块跑满稳态）时 `(1−f)` 被**完全约掉** ⇒ `T*` 与削减比例 `f` **无关**。
- **(ii)** `c<1`（块太短）时 `f` **不**被约掉 ⇒ `T*` 随 `f` 移动（18 周块实测 21.39 → 22.44 d，
  `f` 从 0.2 到 0.6）。⇒ 「2 周最优」这条结论**只在块跑满稳态时**严格成立。R16 是它的具名断言。

---

## 4. 事实表（任务 4：≥3 条定量事实 + 容差 + 一手出处）

**16** 条，各自带容差、一手出处、**具名坏输入**。分级：`REPRO 5 · LIMIT 5 · PRED 3 · CONFORM 2 · CALIB 1`。

| id | 事实 | 分级 | 模型值 | 发表值 | 容差 |
|---|---|---|---|---|---|
| R1 | 糖原耗竭时间（男） | REPRO | 88.24 min | 84 ± 7 min | ±7 min |
| R2 | sub-2h 所需外源碳水（男） | REPRO | 81.00 g/h | 93 ± 26 g/h | ±26 g/h |
| R3 | A3 无性别维度 ⇒ 女臂出界 | LIMIT | 102.3 min / 39.0 g/h | 71 ± 5 / 108 ± 22 | gap > 2×tol |
| R4 | **减量最优时长复现 Bosquet 的 2 周（@τ2=7）** | REPRO | **14.27 d** | **14 d** | ±3.5 d |
| R5 | A3 的 τ2=12 ⇒ 对不上 2 周（可判别的分支） | LIMIT | 20.41 d | 14 d | 超容差 6.41 d |
| R6 | 睡眠双通道双阈值（6 h / 8 h） | **PRED** | `e_perf@6h=0`, `e_inj@6h=0.4667` | 阈值 6 h / 8 h | 恰好 0 / 严格 >0 |
| R7 | 硬阈值给不出 Van Dongen 的 6 h 臂缺陷 | LIMIT | ATL 4/6/8h = 544.6/378.1/378.1 | 4h **与** 6h 都产生缺陷 | Δ(6h,8h)==0 |
| R8 | 核是**单侧**的（被 Mah 2011 证伪） | LIMIT | 延伸臂效应恒为 0 | 睡眠 +110.9 min ⇒ 冲刺 16.2→15.5 s | 延伸侧恒 0 |
| R9 | **碳水氧化率标签 `g·h⁻¹` 与它自己的耗竭时间差 60 倍** | REPRO | 按 g/min 读需 428.4 g；按 g/h 读只需 7.14 g | 实需 450 g | 比值 > 10×（实测 60×） |
| R10 | 冷疗钝化适应（**方向**） | REPRO | CTL_end 63.77 → 47.82 | ACT 增幅 > CWI (P<0.05) | 序关系 |
| R11 | 冷疗钝化的**幅度** | **CALIB** | 25.0 % | 19 / 17 / 26 % | ±3 % |
| R12 | 水合阈值 2% 体重丢失 | CONFORM | `e(1.99%)=e(2.00%)=0` | `>2% body weight loss` | 阈值恰好 2% |
| R13 | 出处分离是**结构性**的（LIT/PRED 分栏） | CONFORM | 6 条全带标签，LIT=5 / PRED=4 | LIT 与 PRED 各自 ≥1 | 字段级（可喂靶） |
| R14 | 量的最优是**角点**，给不出 41-60% 内点最优 | LIMIT | `f*=0.00` | 41-60%（内点） | 模型给不出内点 |
| R15 | 冷疗的**另一个算子**：疲劳通量臂 Ω_R | **PRED** | ATL_end 63.885 → 47.085 | 本轮未取得一手效应量 | 单调+严格更低+下界 0 |
| R16 | `T*` 与「块长」「削减比例」的耦合 | **PRED** | spread 1.05 d / shift 1.45 d | 文献只给**联合**最优点 | >0.5 d / >1.0 d / 配置点在校核区间内 |

⭐ **承重的三条 REPRO**（无拟合参数）：
1. **R4**：`τ2 = 7 d` 取自 Coggan PMC 的 TSB 约定（**独立于** Bosquet 的元分析），代进本模型自己的
   最优时长公式得 **14.27 d**，与 Bosquet 的 **2 周** 差 **0.27 d**。→ 这是喂给 P1.5（τ2 口径归一）
   的一条独立证据。
2. **R1/R2**：A3 自己的糖原常数 450 g × 发表氧化率 5.1 g/min ⇒ 88.24 min（发表 84 ± 7）。
   ⚠ 读法：这实为「A3 的常数是否与发表的 (率, 耗竭) 对隐含的 428.4 g 相容」，三者两两独立。
3. **R9**：一个**决定性的算术证伪** —— 见 §6。

---

## 5. 模型预测 vs 文献值：**在数据结构上分开**，⛔ 不是靠散文标注

每条剂量-响应的**阈值**与**饱和点**各自带 `thr_prov` / `sat_prov ∈ {LIT, PRED}` 两个字段
（`LIT` = 一手文献逐字，`PRED` = 本模型作出的可测预测）。`R13` 是一条**字段级**断言：
6 条剂量-响应必须全部带合法标签、且两类**都必须存在**。⇒ 「分开标」这件事**可被喂靶**
（喂 `{"drs_override": {"sleep_perf": {"thr_prov": "GUESS"}}}` ⇒ R13 变红）。

本文档 §3.2 的两张表就是由这两个字段分出来的，⛔ 不是手写的。

---

## 6. ⭐ 一条实打实的发现：碳水氧化率的单位标签自相矛盾（R9）

J Appl Physiol 2024 逐字写：`CHO oxidation rates in males (5.1 ± 0.5 **g·h-1**)`，
同一句里又写 `males were modeled to deplete glycogen in **84 ± 7 minutes**`。

- 按 `g·h⁻¹` 读：84 min 只氧化掉 `5.1 × 84/60 = **7.14 g**` —— 而一位 sub-2h 马拉松选手
  需要 **~450 g**。**差 60 倍**，自相矛盾。
- 按 `g·min⁻¹` 读：`5.1 × 84 = **428.4 g**` —— 与 A3 的糖原常数 450 g 同量级（差 4.8%），
  也与耐力运动的常识一致（5.1 g/min ≈ 306 g/h ≈ 1220 kcal/h 来自碳水）。

⇒ **标签必为 `g·min⁻¹`**，`g·h⁻¹` 是原文的印刷错误。

⚠⚠ **同一错标已经抄进了本仓**：`docs/marathon/A2-ontology-units.md` §3.5 的 `CHO_ox_rate` 行
写着单位 `g·h⁻¹`、值 `男 5.1±0.5 / 女 4.4±0.5` —— **与一手摘要逐字同错**。
⇒ 消费侧若按 `g·h⁻¹` 取数，会把碳水需求**低估 60 倍**。
（本条只**上报**，⛔ 本目录不改 A2 —— A2 属 A2。）

---

## 7. 可跑的判据（交付要求：一条命令 + 期望输出 + 实跑输出）

### 命令

```bash
cd /c/Users/<USER>/finagent/docs/marathon/ext/recovery
python -X utf8 run_recovery.py              # 全量：16 facts + 13 laws
python -X utf8 run_recovery.py --selftest   # 每条 fact 的具名坏输入（每条都必须变红）+ 覆盖检查
python -X utf8 run_recovery.py --meta       # ⭐ 负控的负控（无关扰动必须**保持绿**）
python -X utf8 run_recovery.py --laws       # 只跑算子律
```

### 退出码语义（与 A3 的 `sim/run_all.py` 同形）

| rc | 含义 |
|---|---|
| **0** | 全部 fact PASS（无 SKIP / 无 ERROR）且全部算子律成立 |
| **1** | 至少一条 fact FAIL，或某条算子律 FAIL |
| **2** | 至少一条 SKIP/ERROR（**"没跑" ⛔ 不等于 "通过"**），或自检契约被违反 |

### 实跑输出（2026-10-16 13:13 实跑，逐字）

```
$ python -X utf8 run_recovery.py ; echo RC=$?
[PASS ] R1  cho_depletion_time_male: sim=88.24min published=84+-7min tol=+/-7min
[PASS ] R2  cho_intake_needed_male_sub2h: sim=81.00g/h published=93+-26g/h tol=+/-26g/h
[PASS ] R3  cho_sex_dimension_absent_in_A3: sim=dep 102.3min / int 39.0g/h published=dep 71+-5 / int 108+-22 tol=限制存在 (gap > 2x tol)
[PASS ] R4  taper_optimum_reproduces_bosquet_2wk: sim=14.27d published=14d tol=+/-3.5d
[PASS ] R5  taper_optimum_a3_tau2_misses_bosquet: sim=20.41d published=14d tol=超容差 6.41d
[PASS ] R6  sleep_differentiated_thresholds_6h_vs_8h: sim=e_perf@6h=0, e_inj@6h=0.4667 published=阈值 6h / 8h tol=恰好 0 / 严格 >0
[PASS ] R7  hard_threshold_cannot_reproduce_vandongen_6h_arm: sim=ATL 4/6/8h = 544.57/378.13/378.13 published=4h 与 6h **都**产生缺陷 tol=限制存在 (Δ(6h,8h)==0)
[PASS ] R8  sleep_kernel_is_onesided__falsified_by_Mah2011: sim=延伸臂效应恒为 0 (对 t_sleep=9h,12h) published=Mah: 睡眠 +110.9 min ⇒ 冲刺 16.2→15.5 s (P<0.001) tol=限制存在 (延伸侧恒 0)
[PASS ] R9  cho_ox_rate_label_g_per_h_is_self_inconsistent: sim=g/min 读法需 428.4 g published=标签写作 g·h⁻¹；实需 450 g tol=比值 > 10x (实测 60x)
[PASS ] R10 cwi_blunts_adaptation_sign: sim=CTL_end 63.77->47.82 published=ACT 组增幅 > CWI 组 (P<0.05) tol=序关系（方向）
[PASS ] R11 cwi_magnitude_band__CALIB: sim=25.0% published=19-26% tol=+/-3%
[PASS ] R12 hydration_threshold_2pct_body_mass: sim=e(1.99%)=e(2.00%)=0 published=>2% body-mass loss tol=阈值恰好 2%
[PASS ] R13 provenance_tags_present_and_both_kinds_exist: sim=6 条带标签 published=LIT 与 PRED 各自 >=1 tol=字段级（可喂靶）
[PASS ] R14 volume_optimum_is_a_corner_not_41_60pct: sim=f*=0.00 (角点) published=41-60% (内点) tol=模型给不出内点
[PASS ] R15 cwi_recovery_flux_arm__PRED: sim=ATL_end 63.885->47.085 published=PRED（本轮未取得一手效应量） tol=单调 + 末端严格更低 + 下界 0
[PASS ] R16 taper_Tstar_couples_to_block_length_and_f__PRED: sim=spread=1.05d shift=1.45d published=PRED（文献只给联合最优点） tol=>0.5d / >1.0d / 配置点在校核区间内
[PASS] L1 dose-response monotone/endpoints/bounded
[PASS] L2 Ω_T threshold identity (dose<=d_min ⇒ byte-identical)
[PASS] L3 Ω_T saturation identity (dose>=d_sat ⇒ same as d_sat)
[PASS] L4a Ω_R(R=0) ≡ A3 impulse_response (element-wise)
[PASS] L4b Ω_R monotone in dose (ATL pointwise non-increasing)
[PASS] L5 Ω_G monotone (blunted gain ⇒ CTL pointwise non-increasing)
[PASS] L6 Ω_C monotone (higher repair ⇒ damage non-increasing)
[PASS] L7 Ω_T ≢ Ω_R (different trajectories at equal dose) + R floored at 0
[PASS] L8a taper T* exact(discrete) hits the numeric grid maximum
[PASS] L8b continuous form is biased ~0.6 d vs A3's discrete recursion
[PASS] L8c T*(f) invariant at c=a=1; MOVES when block is finite
[PASS] L9b volume optimum is a CORNER (model cannot give 41-60% interior)
[PASS] L9 hydration threshold present (ACSM 2 % body-mass loss)
14/14 laws PASS
16/16 facts PASS   (fail=0 skip=0 error=0; floor 16)
RC=0
```

### 自检输出（实跑，逐字节选）

```
$ python -X utf8 run_recovery.py --selftest ; echo RC=$?
  control rc=0 (expect 0)
  facts               : 16  (floor 16)
  facts with bad input: 16/16 -> R1,R10,R11,R12,R13,R14,R15,R16,R2,R3,R4,R5,R6,R7,R8,R9
  RecParams knobs     : 13 -> ['cho_dur_min', 'cwi_R_max_au', 'drs_override', 'label_read_as_per_min', 'ox_female_g_per_min', 'ox_male_g_per_min', 'sleep_ext_gain', 'sleep_ext_tau', 'sleep_ref_h', 'taper_block_weeks', 'taper_f_vol', 'tau2_coggan', 'volume_curvature']
  knobs exercised     : [同上 13 个]
  drs_override targets: all resolve to real DoseResponse fields
  coverage rc=0  (0=满覆盖 / 1=有未覆盖旋钮 / 2=有 fact 无坏输入或键名打空)

# ⭐ 条数**下界**：`FACTS_FLOOR = 16`（= 本包实测条数）。
#   ⛔ 不加下界的计数闸塌到 1 也全绿 —— 而 `16/16 PASS` 里的 16 是 `len(FACTS)`
#   （**相对量**）：某条 fact 若被**条件性静默移除**（从 `FACTS` 里拿掉而不抛异常），
#   就会打成 `15/15 PASS` **仍然全绿**。⇒ 条数本身必须是一条**会红的断言**。
#   双向实测（喂已知坏样本 / 已知该绿的样本）：
#     GOOD 16 条 -> rc=0 ; BAD 15 条（静默移除一条）-> rc=2 并打 `!! fact count 15 < floor 16`
#     17 条 -> rc=0（⭐ 它是**下界**，⛔ 不是"必须恰好 16"）
#   ⚠ 边界（⛔ 不是大缺陷）：构造失败会**抛** ⇒ 走 rc=2（"没跑"），
#   本下界**只**覆盖「条件性静默移除」这一种。形状照 `ext/medicine/run_medicine.py` 的 `FACTS_FLOOR`。
  R1: {'ox_male_g_per_min': 8.0} -> status=FAIL  RED (as required)
  R4: {'tau2_coggan': 20.0} -> status=FAIL  RED (as required)
  R6: {'sleep_ref_h': 10.0} -> status=FAIL  RED (as required)
  R8: {'sleep_ext_gain': 0.3, 'sleep_ext_tau': 10.0} -> status=FAIL  RED (as required)
  R12: {'drs_override': {'hyd_perf': {'d_min': 0.0}}} -> status=FAIL  RED (as required)
  R14: {'volume_curvature': 0.5} -> status=FAIL  RED (as required)
  R15: {'cwi_R_max_au': 0.0} -> status=FAIL  RED (as required)
  R16: {'taper_block_weeks': 60} -> status=FAIL  RED (as required)
  R16: {'taper_f_vol': 0.9} -> status=FAIL  RED (as required)
  ... （共 **32** 条注入：**27 FAIL + 5 ERROR**，逐条非 PASS；⚠ 两种红强度不同，见下）
  control rc=0 (expect 0) ; coverage rc=0 (expect 0)
  SELFTEST: OK -- 16 条 fact 各自在自己的具名坏输入下变红，且 control 保持绿。
RC=0

# ⚠ 红有两种形态，强度**不同**，必须分开读（本轮实测逐条计数）：
#   status=FAIL  = 喂进去的输入**结构合法**，而**被断言的那条命题**不成立  ⇒ 强证据
#   status=ERROR = 喂进去的输入**违反 DoseResponse 自己的不变量**（如 d_min≥d_sat / e_max=0），
#                  于是在**构造层**抛异常 ⇒ ⛔ 它证明的是**校验器在工作**，⛔ 不是**断言会红**
# 逐条计数（读上面同一次运行的输出，⛔ 非另写尺子）：
#   R1 FAIL=3 | R2 FAIL=3 | R3 FAIL=2 | R4 FAIL=2 ERROR=1 | R5 FAIL=2 | R6 FAIL=3
#   R7 FAIL=1 | R8 FAIL=1 | R9 FAIL=1 | R10 FAIL=1 ERROR=2 | R11 FAIL=1 ERROR=1
#   R12 FAIL=2 | R13 FAIL=1 | R14 FAIL=1 | R15 FAIL=1 ERROR=1 | R16 FAIL=2
#   ⇒ **无 FAIL 的 fact：无**（即没有哪条 fact 只靠 ERROR 变红）
# ⭐ 这条一致性**曾经不成立**：R10 原先两个坏输入**都是** ERROR（`d_min=999` 与 `e_max=0`
#   都被校验器挡在门外）⇒ 我原来那句「R10 会红」是**拿构造层的红冒充断言层的红**。
#   已补第 ③ 条 `{d_min:15.0, d_sat:20.0}`（合法，但让 15 min 落在阈值之下 ⇒ `e=0` ⇒
#   `kappa=1` ⇒ 与对照逐位相同 ⇒ 「末端严格更低」恰好不成立）。
#   ⭐ 通则：**一条只靠 ERROR 变红的断言 = 从未被证明会红**（准则 10 的入口条件那一半）。

$ python -X utf8 run_recovery.py --meta ; echo RC=$?
  R1: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R8]
  R2: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R15,R16,R5,R7]
  R3: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R10,R16,R4,R5]
  R4: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R2,R3]
  R5: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R4]
  R6: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R2,R3]
  R7: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R2,R3]
  R8: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R15]
  R9: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R10,R16,R4,R5]
  R10: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R2,R3]
  R11: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R6,R7]
  R12: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R14]
  R13: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R1,R2,R9]
  R14: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R1,R2,R9]
  R15: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R4]
  R16: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的; witness=R1,R2,R9]
  META-SELFTEST: OK -- 16/16 条事实各有 ≥1 条无关扰动，全部保持 PASS，**且每条扰动都真的动过至少一条别的事实**⇒ 第 2 层的红是**输入驱动**的，不是 harness 无条件打印的。
RC=0
```

### ⭐ 三条自检层 + 每条事实的**双向**负控（准则 10 的「负控的负控」）

| 层 | 做什么 | 证的是 |
|---|---|---|
| 1 `control` | 好参数 ⇒ 全绿 | 它**能**绿 |
| 2 `--selftest` | 每条喂**具名坏输入** ⇒ 必须红 | 它**能**红（未喂 == 未证） |
| 3 `--meta` | 每条喂**无关扰动** ⇒ 必须仍绿 | 第 2 层的红**不是自动的** |

⚠ 只有第 2 层时，一个「无条件打印 RED」的坏 harness 也会全绿通过 —— 第 3 层拦的就是它。

#### ⭐⭐ 双向负控（落成**字段**：`bad_input_count` / `reddened_count` / `noop_count`）

**每条**事实必须**同时**过三个条件，`control_audit()` 逐条算出来并打印
（⛔ 不只写在散文里；任一条不过 ⇒ 主跑 rc=1）：

| 条件 | 字段 | 含义 |
|---|---|---|
| ① 能红 | `reddened_count ≥ 1` **且** `fail_count ≥ 1` | 且至少一条是**强红 FAIL**；⛔ 只靠构造层 `ERROR` 不算 |
| ② 无关下能绿 | `noop_count ≥ 1` 且 `noop_green_count == noop_count` | 一条**恒红**的事实同样没有区分力 |
| ③ 那条扰动是**真的** | `perturbation_real` | ⭐ 见下 |

⭐ **条件 ③ 是这一层的要害**。若 no-op 写成 `{}`（空覆盖），它对该事实**恒等**
⇒「保持绿」是**恒真**的，什么都没证到 —— 那正是 A5R 那条 `build(L=0) == treat`
（拿 X 和 X 自己的构造比 ⇒ 互换语料两行后它仍打印 `True`）的同一种病。
⇒ 本目录的做法：把那条「无关」扰动**拿去跑全部 16 条事实**，要求 **≥1 条别的**事实的 `sim` 变了
（`witness` 字段记下是哪一条）⇒ 证这条扰动**确实动过东西**，只是**恰好不碰本条**。
⭐「无关」= 对**本事实**无关，⛔ 不是对**模型**无关。

⛔ 任何喂不红的事实**必须**写 `reddened: False`（**不许写成 PASS**）。
`self_retires_when` 与 `control_note` 两个字段分别记「它什么时候该退役」与「它为什么没被自证」。

### ⭐ 「这条判据有没有可能为假？」——两类已扫

| 类 | 症状 | 本目录的实例与处置 |
|---|---|---|
| ① 拿 X 和 X **自己的构造/输入**比 ⇒ 恒真 | 等式两边其实是同一个对象 | **已扫，未命中**：`L4a`（`Ω_R(R=0) ≡ A3 impulse_response`）的左边是 `_impulse_response_R` 的**独立循环**（`model_recovery.py`），右边是 A3 的 `impulse_response`，**两个不同实现**，⛔ 不是分派。⚠ 附带发现：`L4a` 只在 `R=0` 跑，那里钳位**不咬**（见下） |
| ② 断言**形状/比例不变**，而坏输入只改**尺度** | 尺度变化证伪不了尺度不变的形状 | **命中 2 处，均已修**：见下 |

**② 命中 1 — `L7` 的「floor respected」是不可证伪的。** 原文
`min Ω_R ATL >= 0.0`，实测 `min ATL = 0.3500 > 0` ⇒ **钳位根本没咬住**
⇒ 把 `_impulse_response_R` 里那行 `max(atl, atl_floor)` **整行删掉，它照样绿**。
这正是一条「每一秒都看起来在工作」的守卫。⇒ 已改为**双向**喂靶的 `L7b`：

```
L7b ATL floor REALLY BINDS (clamped to exactly 0; unclamped goes <0)
    R=50.0 AU/day ⇒ min ATL with floor=0.000000 (==0 恰好) ; without floor=-546.9827 (<0 ⇒ 钳位在干活)
```

且 `L7b` 本身按准则 10 喂过**已知坏样本**（把钳位关掉 = 换个已知会失败的实现）：

```
GOOD (real clamp, floor=0)         -> binds=True  min_with=0.0000      min_without=-546.9827  PASS
BAD  (clamp disabled, floor=-1e18) -> binds=False min_with=-546.9827   min_without=-546.9827  RED  <-- 真的变红
```

**② 命中 2 — `L8c` 的前半句是代数恒等式，不是经验发现。** `c=a=1` 时 `(1−f)` 在 log 内
**代数相消** ⇒ `spread == 0` 由**公式本身**保证，⛔ 不能拿它当「减量时长与削减比例无关」的证据。
它只能证明「实现写的是它宣称的那个公式」。⇒ 已在该律的 `detail` 里逐字标出，
并声明**可证伪的部分是后半句**（有限块 `spread > 0.5 d`，实测 1.048 d）。
⚠ 与之配对的 `R16` **不受此影响**：它量的是**有限块**下的 `spread`/`shift`，落在可证伪的那一侧。

### 自检**抓到的两个真 bug**（留在文件注释里，⛔ 不抹掉）

1. **喂靶打不中断言**：R4 原先把 `7.0` **写死**在自己函数体里，于是 `{"tau2": 20.0}` 这条
   喂靶**根本没进入断言** ⇒ R4 假绿。修法 = 让 R4 **读** `rp.tau2_coggan`。
   ⭐ 同族通则：**喂靶必须命中断言所读的那个变量**，⛔ 不能命中"看起来相关的那个"。
2. **`max(0, a − b)` 会静默吃掉修正项**：`sleep_channel_effects` 原先写
   `max(0.0, e(d) − ext_e)` —— 延伸臂上 `d=0 ⇒ e=0`，减去正数再夹到 0 **还是 0**，
   于是 `sleep_ext_gain=0.30` 打不中 ⇒ R8 假绿。
   ⭐ 判据：任何 `max(0, a − b)` 形状的修正项，都要问「**a 已经是 0 时它还做得了事吗？**」
3. **零消费者的旋钮**：`cwi_R_max_au` 一度没有任何 fact 用它 ⇒ 它是一个**不可证伪的常数**
   （被 `--selftest` 的覆盖闸抓出）。修法 = 补 R15（冷疗的 Ω_R 臂）。
   ⭐ 冷疗本来就是**双算子**，我一开始只证了其中一个方向，另一个方向的旋钮就悬空了。
4. **拿构造层的红冒充断言层的红**：R10 的两个坏输入**都**违反 `DoseResponse` 的不变量
   ⇒ 它们红在 `__post_init__`，**从来没碰到 R10 自己的断言**。⭐ 我的「每条都有具名坏输入」
   覆盖闸**看不见这件事** —— 它数的是「有没有坏输入」，⛔ 不是「那个坏输入是否**真的走到断言**」。
   已补一条结构合法的坏输入（见上）。
   ⭐ 通则：**计数闸只能证明"喂了"，⛔ 不能证明"喂中了"**（准则 09：接线 ≠ 生效）。

---

## 8. ⛔ 未核 / 未取得 / 退役（⛔ 不许把"判不了"写成结论）

- ⛔ **外源碳水氧化的生理饱和点**：本轮**未取得**一手续值。`cho_exo.d_sat = 90 g·h⁻¹` 是**推荐
  上界**，⛔ 不是生理饱和点 —— 代码里逐字这么标（`sat_src`）。**只**能说「本轮未取得」，
  ⛔ **不许**写成「文献里没有」。
- ⛔ **CWI 的疲劳通量侧效应量**：本轮**未取得**（R15 因此是 PRED）。同理，只记账不断言。
- ⛔ **CWI 的剂量阈值（5 min）**：`PRED`，无文献出处。
- ⛔ **损伤通道的饱和点（亏欠 3 h）**：`PRED`。
- ⛔ **水合 / 碳水的斜率**：ACSM 与 JAP2024 都只给阈值或区间，**斜率是本模型的 PRED**。
- ⚠ **CWI 幅度 25% 是 CALIB 不承重**（R11 的 `e_max=0.25` 是照 Roberts 的 19/17/26% 取的锚）
  ⇒ 「25% 落在 [19,26]」**部分是同义反复**。承重的是 R10（方向）。
- ⚠ **R8 的反面证据没有被修掉，只被记账**：核是**单侧**的，Mah 2011 证伪了它的另一侧。
  ⛔ 本文件**不**因此改参数 —— 那会引入一个**无出处的常数**（把一个未核项换成一个假装的核过项）。
- ⚠ **A2 §3.5 的 `CHO_ox_rate` 单位错标**：本目录**只上报**（§6），⛔ 不改 A2。
- ⚠ **`taper_len` 那条 `DoseResponse` 不走分段线性**：它的正确形状是 §3.3 的参数自由函数，
  故 L1 显式**跳过**它，且它的 `thr_src` 逐字说明为什么。⛔ 不许把它当成一条"有阈值的剂量-响应"。

### 检索通道状态（⚠ 一手 vs 二手，分开记）

- ✅ **可达且用上了**：Crossref / OpenAlex / Semantic Scholar Graph API（从 bash python 直连，
  带 `mailto` polite pool 与重试）⇒ 本轮所有一手摘要**逐字**取自这三条通路。
- ⛔ **本轮不可用**：wigolo `search` 检索池萎缩到 1/5（只剩 `bing`，返回无关中文词典/百科命中）；
  EuropePMC `fetch` 返回 `blocked_by_challenge`；Semantic Scholar 批量 DOI 连续
  `ConnectionResetError(10054)`。
- ⚠ **两次 DOI 猜错**（读了返回的标题才发现）：`10.1007/s40279-014-0147-0` 是
  "Sleep in Elite Athletes…"（**不是** Jeukendrup）；`10.1002/14651858.CD010262.pub2` 是
  **术后房颤** 的 Cochrane 方案（**不是** CWI）。⇒ 记为**猜错**的证据，⛔ **不记为事实**。

---

## 9. 文件清单

| 文件 | 内容 |
|---|---|
| `README.md` | 本文件：名字普查 · 算子 · 最小有效剂量 · 事实表 · 出处 · 可跑判据 |
| `model_recovery.py` | 词汇表（63 条）· 剂量-响应核（7 条）· 算子族 Ω_T/Ω_R/Ω_G/Ω_C · 减量解析解 · 14 条算子律 · `RecParams` |
| `facts_recovery.py` | 16 条事实（`FactResult` / 5 级出处 / `self_retires_when` / **双向负控字段**）· `BAD_INPUTS` · `NOOP_INPUTS` · `control_audit()` · `apply_override` |
| `run_recovery.py` | 入口：全量 / `--selftest` / `--meta` / `--laws`；rc 0/1/2；三层自检 + CONTROL TABLE |

**依赖方向（单向）**：`run_recovery.py` → `facts_recovery.py` → `model_recovery.py` → `sim/model.py`（A3，**只读**）。
⛔ 没有任何一条反向边；⛔ 本目录没有写 `sim/**` 的代码路径。
