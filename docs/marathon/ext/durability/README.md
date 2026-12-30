# `ext/durability/` —— 生理韧性 / 耐久性（physiological durability）

> **耐力表现的第四个决定因子**。前三个（本体能 V̇O2max、阈值、跑步经济性 RE）测的都是
> **安静态/新鲜态**的值；耐久性问的是另一个问题：**这些值在一次长跑里掉多快**。
>
> 三个文件：`model_durability.py`（模型）· `facts_durability.py`（11 条事实 + 双向负控）·
> `run_durability.py`（入口）。入口一个命令可跑：`python -X utf8 run_durability.py`。

---

## §0 目的与定位

### 0.1 它要回答的唯一问题

> **同一个人，跑 90 min / 120 min / 180 min 之后，他的 RE / 阈值速度 / V̇O2peak / TT / FU_LT /
> CP 各掉几个百分点？这个「掉多少」是不是一个与「起点多高」**分开**的、可测量的量？**

⚠ 这句话里有两个词必须**分开**：

| 说法 | 问的是 | 本包的态度 |
|---|---|---|
| **durability**（耐久性） | 一段**给定**运动里某**内在**指标的衰减 | ⭐ 本包建模的就是它 |
| **resilience**（韧性） | 衰减的**后果**（成绩掉多少） | ⛔ 只是命名差异，本包**不用它当另一个量** |

⚠⚠ 但 2026 年有专文（JFMK 2026 doi:10.3390/jfmk11030291）主张 **physiological durability**
与 **performance durability** **应当区分**（前者=内在指标，后者=成绩）。本包按那个区分落地：
`DURA_leg`（逐腿内在指标）是**机制腿**，`TT` 是**结果腿**（见 `model_durability.LEGS["TT"].rho_src`）。

### 0.2 三条边界（本包**不**做的事）

1. ⛔ **不改** `docs/marathon/a2_ontology.py` / `A2-ontology-units.md` / `sim/**`。
   需要往 A2 加的符号写在 **§10「A2 待并入」**，由主控统一并入。
2. ⛔ 本包**不接在 A3 的比赛时间方程上** —— A3 至今**零**实现（这是 D11 这条事实的全部内容）。
3. ⛔ 本包不新建守卫 / 钩子 / 告警。唯一的自检是**域包自己的 `--selftest`**（见 §7）。

---

## §1 名字普查（准则 24：进任何域之前先列名字）

> 准则 24 的判据：**下「这里有什么 / 没有什么」之前，我列过这个域的名字吗？**
> ⇒ 下面是**先列全**，**再**逐个与 A2 对账。⛔ 不是先 grep 一个词、再拿空结果当「不存在」。

### 1.1 本域全部 30 个名字（7 组）

`model_durability.DURABILITY_VOCAB` 是**数据**（tuple of `V`），⛔ 不是文档里的一段散文；
`VOCAB_REQUIRED_GROUPS` 把 7 个组名钉死，`coverage_gaps()` 会检查每一组非空。

| 组 | n | 名字（`sym`） |
|---|---|---|
| **腿**（疲态下测的指标本体） | 8 | `VO2peak` · `sLT` · `sPeak` · `RE` · `FULT` · `CP` · `TT` · `NM` |
| **本体**（耐久性这个量自己） | 3 | `DURA` · `RES` · `DURA_leg` |
| **轨迹**（衰减的时间形状） | 6 | `rho_leg` · `t0_leg` · `gamma_leg` · `kappa_leg` · `t_ref_min` · `dec_cap_pct` |
| **个体**（个体差异的通道） | 3 | `vo2_ref_fit` · `lr_weekly_max` · `sex` |
| **测量学**（能不能测出来） | 3 | `ICC_leg` · `TE_leg` · `ident_leg` |
| **协议**（测的时候怎么跑） | 3 | `t_run` · `i_domain` · `pre_fatigue` |
| **机制代理**（⚠ 代理量，⛔ 不是机制） | 4 | `HR_drift` · `BLa_drift` · `RPE_drift` · `core_T` |

### 1.2 逐名 diff —— A2 里已经有什么（**本轮实测**，⛔ 不是手抄）

量具：`import a2_ontology` 后取 `set(q.sym for q in ALL_Q)`。

```
实测：len(ALL_Q) = 112 ; len(SIM_IMPLEMENTED) = 13
      vocab(30) ∩ A2(112) = {'RE', 'CP', 'DURA'}      ⇒ 3 个重名
      vocab 里 A2 **没有**的 = 27 个
      A2_ALREADY 那 15 个名字是否真的都在 A2 里 = True（缺失 = []）
      'DURA' ∈ ALL_Q = True ; 'DURA' ∈ SIM_IMPLEMENTED = False
```

**3 个重名的处置**（这 3 个是本包与 A2 的**接口面**，⛔ 不许各写各的）：

| 名字 | A2 的定义 | 本包的定义 | 关系 |
|---|---|---|---|
| `DURA` | `a2_ontology.py:324`，`STATE`，`%`，"长课前后测【同一指标】（RE / 阈值速度）的相对衰减率" | 逐腿的衰减率向量 | ⭐ **同一口径**：本包是它的**第一份实现**；⛔ 本包**没有**把它缩成一个标量（见 §3） |
| `RE` | 跑步经济性 | 疲态下测的 RE（`mL·kg⁻¹·km⁻¹`） | ⚠ **口径差**：文献常记 `mL·kg⁻¹·min⁻¹`；两口径**必须换算**才能比（写进 `LEGS["RE"]` 的 protocol） |
| `CP` | 临界功率（`W`） | 疲态下重测的 CP（`W`） | ⚠ **运动形式差**：Jones 2024 是**骑行**，本包其余腿是**跑** ⇒ D7 用它时**只在 κ 的离散上**用，⛔ 不跨运动形式借点估计 |

### 1.3 `A2_ALREADY` —— A2 已有、本包**引用而不重定义**的 15 个

`DURA` · `RE` · `vLT2` · `LT1` · `LT2` · `VO2max_rel` · `VO2max_abs` · `vVO2max` · `p_perf` ·
`CP` · `W_prime` · `TSS` · `ATL` · `CTL` · `ACWR`

⚠ 这 15 个全部**实测存在**于 A2（`missing = []`）。⛔ 本包不重定义任何一个。
⚠ 特别地：`W_prime` 与 `CP` 是**同一条 CP 线的两个参数**，本包只用 `CP`（`W_prime` 在当前
6 条腿里没有消费者 ⇒ 写进 §10 清单但标「本轮无消费者」）。

---

## §1.5 与**已有量**的区别（⛔ 不复制 A3 的任何东西）

任务书逐字要求：**「不许照抄 A3 的 `cardiac_drift_fraction` 或 `damage_series`——要么引用它们、
要么造一个**不同的**量并把区别写进 README。」** ⇒ 三个都查了，三次**实测**：

### 1.5.1 vs A3 `cardiac_drift_fraction`（`sim/model.py:438`）

```
实测：drift(1h) = 0.03094 ; drift(2h) = 0.06187 ; drift(3h) = 0.06875
      signature = (hours, hr_base=160.0, bpm_per_degc=11.0, core_rise_per_h=0.45, core_plateau_c=1.0)
      本包 RE 退化：decline_RE(1,2,3h) = 2.8000 / 5.6000 / 8.4000 (%)
```

| | A3 `cardiac_drift_fraction` | 本包 `decline_pct` |
|---|---|---|
| **驱动量** | 体核温度（`core_T`），1 h +0.45 °C，**封顶 1.0 °C** | 时间（`t`），无温度项 |
| **单位** | 心率的**分数**（无量纲比值） | 指标自身的**百分比**（`%`） |
| **形状** | **饱和**：1→2 h 涨 +0.0309，2→3 h 只涨 +0.0069 | **不停增长**：1→2 h 涨 +2.80，2→3 h 涨 +2.80 |
| **是不是决定因子** | ⛔ 不是：它测的是**心率** | ⭐ 是：测的是 RE / 阈值速度本身 |

⭐ 这就是 **law L10** 的内容，它把「两者不是同一个量」变成一条**可跑的判据**
（`drift` 饱和 vs `decline` 不饱和，两条序列差一个数量级）。⚠ 本包与 A3 的关系是
**引用**（写进 README 与 law），⛔ **不是复制**。

### 1.5.2 vs A3 `damage_series`（`sim/model.py:295`）与 `impulse_response`（`:187`）

```
实测 signature：damage_series(loads, k=0.02, cap=100.0, p=1.5, recovery=0.08, d0=0.0) -> List[DamageState]
              impulse_response(loads, tau1=42.0, tau2=12.0, ctl0=0.0, atl0=0.0) -> List[DayState]
              glycogen_time_to_depletion(store_g, ox_g_per_min) -> float
```

| | A3 `damage_series` / `impulse_response` / 糖原 | 本包 `decline_pct` |
|---|---|---|
| **时间尺度** | **天 / 周**（`loads` 是逐**日**的序列） | **分钟**（单次跑内部） |
| **形状** | 一阶冲量-响应（`exp(-t/tau)`），有恢复项 | 幂律 `(t/t_ref)^γ`，**无恢复项** |
| **回答的问题** | 「练了这么多天，我现在是疲劳还是变强」 | 「**这一次**跑里，这个指标掉了几趴」 |
| **可逆性** | 可逆（ATL 会衰减） | ⛔ 单次跑内**不可逆**（不是同一种量） |

⇒ ⚠ **不要把 `decline_pct` 当成「日内版的 ATL」**：ATL 的时间常数是**天**，本包的指数是
**分钟**；两者相加或相乘都**没有**物理依据。

### 1.5.3 vs `ext/strength` 的 `re_durability_k`（`model_strength.py:200`）

```
实测：re_durability_k: float = 3.0    # ASSUME durability coefficient (strength buys resistance to the fatigue drift)
      d0_90: float = 0.030            # ASSUME baseline RE decline over 90 min of steady running (fraction)
      protection = 1.0 + p.re_durability_k * math.log(agg_re_strength(state, p)) / 0.2215   # :515
      decline = p.d0_90 * (minutes / 90.0)      # 线性，无 γ、无 κ、无腿
```

| | `strength.re_durability_k` | 本包 `kappa_leg` |
|---|---|---|
| **层级** | `ASSUME`（源码逐字标注） | `CALIB` / `CONFORM` / `REPRO`，逐腿标（见 §4） |
| **粒度** | **一个标量**，且它是**力量**的乘子 | **逐腿**，且是**个体**的乘子 |
| **方向** | 力量**买**来抗退化（越大越好，`protection > 1`） | κ 越小越抗退化 |
| **回答的问题** | 「练力量能不能少掉一点」 | 「谁掉得快、哪条腿掉得快」 |

⭐ **本包对 `strength.re_durability_k` 的态度是「证伪它的一个隐含前提」，⛔ 不是「取代它」**：
`strength` 隐含**单一 κ**（一个标量乘子作用于全部腿）。本包的 **D6** 实测：
单一 κ 会**凭空造出 7.56 pp 的 RE 性别差**，而文献逐字说 RE 的退化**男女相同**
（SMSS 2026 doi:10.1111/sms.70299: `'whereas running economy deteriorated similarly between sexes'`）。
⇒ ⭐ **law L9** 把这条变成可喂靶的判别子（`single_kappa_RE_gap_pp = -7.56` vs `per-leg = 0.0`）。

⚠ **一处诚实的重复**：本包 `LEGS["RE"].rho_pct = 4.2` 与 `strength.d0_90 = 0.030` 是**同一个
物理量的两个估计**（4.2% vs 3.0% @90 min）。⚠ 两者**都活着**，⛔ 我没有去统一它们 ——
因为统一需要一次跨包裁决，不在本包授权面内。⇒ 记进 **§8 未核**。

---

## §2 一个方程 + 15 条定律

### 2.1 唯一的核心方程

```
退化率（该腿、该时长）：
    decl(leg, t) = rho_leg · kappa_leg · S(t)                 [%]
    其中  S(t) = max(0, (t - t0_leg) / (t_ref - t0_leg)) ^ gamma_leg      ← 「形状」
          det(leg, t) = det0(leg) · (1 - decl/100)                         ← 「决定因子值」

拐点恒等式：t <= t0_leg  ⇒  S(t) 恰为 0.0（**逐位**，⛔ 不是 sigmoid 的渐近 0）
参考恒等式：decl(leg, t_ref) == rho_leg · kappa_leg（**逐位**，残差 0.000e+00）
```

### 2.2 四个参数各管什么（⛔ 不许互相冒充）

| 参数 | 管什么 | 判据（在 `--laws` 里） |
|---|---|---|
| `rho_leg` **衰减率** | 参考时长 `t_ref`（默认 90 min）处**掉几趴** | L3 参考恒等式 |
| `t0_leg` **拐点** | 从**哪一刻**开始掉（`t <= t0` ⇒ **恰好 0**） | L2 拐点恒等式（逐位） |
| `gamma_leg` **形状指数** | 掉的**快慢怎么随时间变**（>1 加速 / =1 线性 / <1 减速） | L4 线性恒等式 · L6 γ 在 `t_ref` 处与线性**恰好交叉** |
| `kappa_leg` **个体抵抗系数** | **同一个人**相对群体参照，抗退化多少（<1 = 更抗） | L5 κ 单调 · L9 κ **必须逐腿** |

⚠ 另有一个**协议**参数 `t_ref_min`（默认 90.0）：它是 `rho` 的**定义时点**。
⛔ 一个 `rho` 不能脱离 `t_ref` 单独说 —— 「7.5% 的衰减」这句话在 `t_ref=90` 与 `t_ref=120`
下是**两个不同的数**。这条不是注释，是 **D10 那条尺度律**的推广（见 §2.4）。

### 2.3 15 条定律（`--laws`，逐字输出见 §7）

| # | 定律 | 双向吗 |
|---|---|---|
| L1 | `|decl|` 对 `t` 单调不减（逐腿，6 腿 × 7 时点） | ✅ 还查 `violations=[]` |
| L2 | **拐点恒等式**：`t <= t0` ⇒ 恰为 `0.0`（bitwise） | ✅ |
| L3 | **参考恒等式**：`decl(t_ref) == rho·kappa`，残差 `0.000e+00` | ✅ |
| L4 | **线性恒等式**：`γ=1` ⇒ `decl(2·t_ref) == 2·decl(t_ref)` | ✅ |
| L5 | κ 单调：κ 大 ⇒ 逐点 ≥，且 `t >= t_ref` 时**严格** > | ✅ 弱/严**分开**查 |
| L6 | γ **恰在 `t_ref` 处**与线性交叉（γ>1：之前少、之后多） | ✅ 两侧都查 |
| L7 | 上限护栏**真的**在窗外咬住、且**在拟合窗内不咬** | ✅ 双向 |
| L8 | 单位不变性：相对退化无量纲 ⇒ 换单位**逐位**不变 | ✅ |
| L9 | **逐腿 κ 是承重的**（单一 κ 会造出 RE 性别差） | ✅ 造出反面 |
| L10 | A3 `cardiac_drift` **不是**耐久性（见 §1.5.1） | ✅ 两条序列对照 |
| L11 | `FULT` 是**唯一的反向腿**（恰好一条 rho<0，且就是 FULT） | ✅ |
| L12 | `kappa_vo2_exp` 复现跨队列退化比（**CALIB 锁**） | ✅ 残差 0 |
| L13 | `kappa_lr_exp` 在**只数一次**体能通道后复现 SDT/LDT 比（**CALIB 锁**） | ✅ 见 §6.1 |
| L14 | TT 腿复现男 −10% / 女 −1% @3 h（**CALIB 锁**） | ✅ |
| L15 | CP 腿复现 Jones 的均值 10% 与个体 <1%..32%（**CALIB 锁**） | ✅ 两端都查 |

⭐ **L1..L11 是结构断言**（⛔ 不能被拟合掉），**L12..L15 是 CALIB 锁**（就是那些把常数解出来的数
—— 它们**不是证据**，只是**防漂移锁**：谁把常数改了、这四把锁会红）。

### 2.4 「无量纲」这件事必须**双向**证

D10 的核心不是「比值不变」，而是「**判据真的在量不变性、而不是恒真**」。
⇒ 它带一条**探测器腿** `abs_term_sensitivity_delta`（准则 06：「这个检查在什么输入下会为假？」）：

```
实测：ratio_scale1 = 1.056000 ; ratio_scale1000 = 1.056000 ; bitwise_identical = 1
      探测器（给 det 加一个与参数无关的字面量绝对项 10.0）：r_lit = 1.053511
      abs_term_sensitivity_delta = |1.056000 - 1.053511| = 0.002489 > 0
```

⚠ 这条腿**必须 > 0**：如果它 = 0，说明这个判据在**任何**输入下都为真 ⇒ 它是一条**恒真**的
检查（准则 06）。它的存在使 D10 的坏输入**必须**是 `abs_add_units` ——
见 §6.5（我第一版把绝对项**写死成字面量**，于是喂 `abs_add_units` 时 D10 **纹丝不动**）。

---

## §3 主线结论：**κ 必须逐腿**（三条独立反证）

⚠ 这一节是本包**唯一的实质性主张**。它的强度靠的是**三条互不依赖的证伪**，⛔ 不是靠一句论点。

| # | 事实 | 证伪的对象 | 实测数 |
|---|---|---|---|
| 1 | **D5** 周最长跑通道 | 「κ 只由体能决定」 | 只数体能通道 ⇒ `model_ratio_FITNESS_ONLY = 0.7909`（**< 1**），而观测 `obs_ratio_SDT_over_LDT = 1.9355`（**> 1**）⇒ ⭐ **方向相反**，不只是数值不够 |
| 2 | **D6** 性别通道 | 「κ 可以是一个标量」 | 单一 κ ⇒ `single_kappa_RE_gap_pp = -7.5600`（凭空造出 7.56 pp 的 RE 性别差），而文献：RE 退化**男女相同** ⇒ 逐腿时 `RE_sex_gap_pp@180 = 0.0000` |
| 3 | **D9** 队列带 ⊂ 个体带 | 「模型自己的 SDT 队列 κ 没超上限」 | `MODEL_cohort_max_over_individual_hi = 1.1474`（**> 1**，模型自己的 SDT 队列均值**冲出**了自己的个体带），而 `OBS_cohort_max_over_individual_hi = 0.4464` |

⭐ 三条的**共同点**：它们都不是「拟合得不够好」，而是**符号或拓扑错了**（方向相反 / 凭空造差 /
带子装不下）。⇒ 一个标量 κ 在**结构上**不可能同时满足这三条。

⚠ **反向复核（准则 07：否定结论换通路）**：我用的不是同一个量三条腿，而是三个**不同的腿**
（SDT/LDT 配对比 · 性别 × RE 交互 · 队列带与个体带的包含关系），三者的数据源也**不同**
（D5 ← MSSE 3840 · D6 ← SMSS 70299 · D9 ← Jones 2024 + SMSS 70076/EJSC 70073）。
⚠ 但**同一批论文被多条事实共用**（SMSS 70076 供给 D1/D2/D4/D9；EJSC 70073 供给 D3/D4/D9）
⇒ 见 §8.4「共同来源」这条。

---

## §4 事实表（11 条 · 逐腿 provenance）

`tier` 是**逐腿**的（`FactResult.leg_tier`），下表给的是该事实的**主**层级。

| id | 主层级 | 腿数 | 事实 | 数据来源（一手） |
|---|---|---|---|---|
| D1 | `REPRO` | 4 | RE 退化轨迹（90 min 锚 · **120 min 是样本外**） | SMSS 2025 doi:10.1111/sms.70076 (pmid 40375575) |
| D2 | `CONFORM` | 3 | 轨迹形状：RE 近线性 · V̇O2peak **加速** | 同上 |
| D3 | `REPRO` | 3 | 跨腿一致性（伦敦马拉松队列：低 V̇O2peak、高 RE 韧性） | Eur J Sport Sci 2025 doi:10.1002/ejsc.70073 (pmid 41128270；2024 伦敦马拉松 n=18) |
| D4 | `CALIB` | 4 | κ 的**体能通道**（V̇O2max 63.1 vs 56.7，同腿同时长） | SMSS 70076 + EJSC 70073 |
| D5 | `REPRO` | 3 | κ 的**周最长跑通道**（SDT/LDT 配对） | Med Sci Sports Exerc 2026 doi:10.1249/MSS.0000000000003840 (pmid 40878015；13+13 男跑者按 10 km 成绩配对) |
| D6 | `REPRO` | 3 | κ 必须**逐腿**（性别通道只作用在 TT/NM 上） | SMSS 2026 doi:10.1111/sms.70299 (pmid 42104864；11 女 + 11 男配对) |
| D7 | `CONFORM` | 6 | κ 的**个体离散**（Jones 2024 · 骑行 CP @2 h） | J Physiol 2024 doi:10.1113/JP284205 (pmid 37606604) |
| D8 | `LIMIT` | 8 | **哪条腿测得出**：三值可识别性 + 最小可识别时长 | EJSC 2026 doi:10.1002/ejsc.70178 (pmid 42050344) + SMSS 2025 |
| D9 | `REPRO` | 11 | 队列均值带 ⊂ 个体带？ + 180 min 外推的相容性 | 主源 = Jones 2024（`PUB_JONES`）＋ UNVERIFIED 记录：`A2-DOMAINS-EXTERNAL-20261016.md §2.1` |
| D10 | `REPRO` | 4 | 单位不变性（相对退化无量纲）+ **探测器腿** | 结构断言（无需文献） |
| D11 | `LIMIT` | 11 | **缺口**：DURA 在 A2 已声明、在 A3 **零实现** | 本轮**当场实测**：`import a2_ontology` + 读 `sim/model.py` |

⭐ 全部 11 条 **PASS**（`fail=0 skip=0 error=0`），且全部过**双向**负控（见 §7）。

### 4.1 六条腿的参数（谁是 CALIB、谁是 REPRO）

| 腿 | `rho_pct`@90 | `gamma` | γ 的来源 | ICC 带 | TE 带（%） | 可识别？ |
|---|---|---|---|---|---|---|
| `RE` | 4.2000 | 1.0000 | ⭐ **设计值**（论文逐字 "more linearly with time"）⇒ D1 的 120 min 是**真样本外** | [0.52, 0.99] | [0.70, 1.40] | ✅ `snr@90 = 3.0` |
| `sLT` | 3.5714 | 2.4095 | CALIB（由 90/120 对解得） | [0.07, 0.36] | [3.50, **35.94**] | ⚠ **判不了**（TE 带跨 10 倍） |
| `VO2peak` | 3.1000 | 2.8806 | CALIB | [0.07, 0.36] | [3.50, 7.29] | ⛔ **测不出** |
| `TT` | 5.0000 | 1.0000 | ⚠ PRED（未取得） | **nan** | **nan** | ⛔ 不可判 |
| `FULT` | **−2.8000** | 1.9453 | CALIB | **nan** | **nan** | ⛔ 不可判 |
| `CP` | 7.5000 | 1.0000 | ⚠ PRED（Jones 只给 2 h 一个时点） | **nan** | **nan** | ⛔ 不可判 |

⚠⚠ **`FULT` 的 rho 是负的**，这不是笔误：疲惫时 FULT（= LT 处 V̇O2 / V̇O2peak）**上升**，
因为**分母 V̇O2peak 塌得比分子快**（−3.1% vs −2.8% @90 min）。⭐ 这条由 **L11** 钉住
（「恰好一条腿 rho<0，且就是 FULT」）——它把「FULT 是反向腿」从一个说法变成一条**可跑的判据**。

### 4.2 三值可识别性（⛔ 两值会撒谎）

`identifiable()` 是**三值**的，且是**双向夹逼**（准则 05）：

```
|模型预测该腿的变化| > TE 上界   ⇒ True    （可识别）
|模型预测该腿的变化| < TE 下界   ⇒ False   （可识别为**测不出**）
两者之间（含 TE 单位歧义带）      ⇒ None    （**判不了**，⛔ 不许写成 False）
```

实测（`--laws` 之外的 D8 腿）：`snr_RE@90 = 3.0` · `snr_VO2peak@90_at_FAVOURABLE_te = 0.8857`
（⭐「即使按**最有利**的读法也测不出」）· `min_ident_VO2peak_t_hi = 121.1053` min ·
`min_ident_VO2peak_t_lo = 93.8728` min · `sLT_band_straddles_90min = 1` ·
`legs_without_any_TE = 3`。

⭐ 另一条**计数腿带分母**：`n_legs_with_ICC_lo_ge_0.5 = 1 / 6`（只有 RE）—— 带分母是为了让
「只有 1 条」这句话**不会**因为「腿总数变成 1」而假绿（准则：数出来的闸必须断言下界**且**打分母）。

---

## §5 provenance 住在数据结构里（⛔ 不在散文里）

⚠ 本仓纪律：**「要求写在文档里 ≠ 要求已实现」**（准则：不能拿「规范里逐字写着」当完成证据）。
⇒ 本包所有 provenance 都在**能被程序读到的地方**：

| provenance | 住在哪 | 谁消费它 |
|---|---|---|
| `rho_src` / `gamma_src` / `te_src` | `LEGS[leg]` 的字段 | `--meta`（把「这条腿的出处」打进输出） |
| 逐腿 `tier` | `FactResult.leg_tier[label]` | `_res(...)` 的 6 元组第 6 位 |
| 文献值 | `FactResult.published[label]` | `legs_out_of_band()` 重算（⛔ 不采信缓存） |
| 常数出处 | `PUB_SRC[key]`（41 条） | D11 的对拍腿 + `--coverage` 的 `pub` 检查 |
| 会自退役的断言 | `FactResult.self_retires_when` | D9/D11 的坏输入（⭐ 见下） |
| 「哪一条旋钮没被喂过」 | `DurabilityParams.__dataclass_fields__` × `BAD_INPUTS` | `--coverage`（23/23） |

### 5.1 ⭐ `self_retires_when` 是**可执行**的，不是一句承诺

本包**唯一**一处「把承诺变成输入」的地方（D11）：

```python
# DurabilityParams
a3_src_path: str = ""            # "" ⇒ 用真的 sim/model.py
```

⇒ D11 的 `self_retires_when` 逐字是「A3 接上耐久性后本事实会红」。
这**通常**是一条**没法现在验证**的承诺。本包的做法：把**被测对象**参数化 ⇒ 喂一个
**真的含 `DURA` 词元**的源文件（A2 自己就是）⇒ D11 当场红：

```
D11: 把被测的 A3 源换成 a2_ontology.py（逐字含 `DURA` 词元）⇒ 缺口当场消失  -> status=FAIL  RED (as required)  legs_red=3/11
```

⚠ 另还有一条**已退役的**（D9）：`EJSC 70073` 的 RE 腿**只有 p 值、没有点估计**，
`PUB["london_re_90"] = 0.0` 是个**占位符** ⇒ 见 §6.4。

---

## §6 本轮真正的发现（自曝 7 处）

⚠ 这一节的每一条都是**我在本轮里犯的、被自己的判据抓回来的错**。⛔ 不写「我做得很好」。

### 6.1 κlr 的双重计数（**数值错**，已订正）

**自查方式**：把 `kappa_lr_exp` 从「解出来的值」代回比值，看残差。
`kappa_lr_exp` 的第一版 = **1.532924**，对应 `kappa_SDT/kappa_LDT = 1.532924`；
而观测比值 = `6.0 / 3.1 = 1.9354838709677418`。
⇒ 差的原因：**体能通道被数了两次**（V̇O2max 的影响已经进了 `kappa_vo2_exp`，SDT/LDT 的
体能差又进了一次）。订正后 `kappa_lr_exp = 2.077540300220704`，L13 残差 `0.000e+00`。

⭐ **L13 的输出逐字把这件事写在判据旁边**：
`(⚠ 若把 kappa_lr_exp 写成 1.532924，就等于把 fitness 因子记两次 ⇒ 本条会红)` ——
这样下一个人**改这个数的时候**会撞上它。

### 6.2 SMSS 70076 的两处**自相矛盾**（已作为两条腿并列，⛔ 不取平均）

```
(1) RE @120 min：论文**百分比**说 5.8%，论文**绝对值对**(215 → 228) 隐含 6.046512%
    ⇒ 差 0.2465 pp，两者都 > 测量噪声
(2) 同一篇的 V̇O2peak 与 sLT 的分母口径（一处 V̇O2peak、一处 FU_LT）
```

**处置**：D1 里**两条都列成腿**（`RE@120_oos` 与 `RE@120_from_ABS_pair_oos`），
⛔ **不**取平均、⛔ 不选一个「看起来对」的。⚠ 模型的 5.6% 同时落在两条腿的带内 —— 这**不是**
「模型对了」，而是「这篇论文自己的两个说法差了 0.25 pp」这件事被**记录下来了**。

### 6.3 EJSC 70178 的 TE **单位未声明**（⛔ 不许猜）

论文逐字：`'The changes in maximal oxygen uptake (V̇O2max) and ventilatory thresholds (VTs) had
poor reliability (ICC: 0.07-0.36 and TE: 3.5-4.6)'` —— ⚠ **没写单位**。

| 读法 | VO2peak 的 TE | sLT 的 TE |
|---|---|---|
| 百分点（绝对的 mL·kg⁻¹·min⁻¹） | 3.50 – 4.60 | 3.50 – 4.60 |
| 单位（相对该腿的新鲜态值） | 3.5/63.1 = 5.5468% – 4.6/63.1 = 7.2900% | 3.5/12.8 = 27.34% – 4.6/12.8 = **35.94%** |

⇒ **处置**：取**并集**当带（`sLT` = [3.50, 35.94]，**跨 10 倍**）⇒ `sLT` 在 90 min 处
**判不了**（`sLT_band_straddles_90min = 1`），⛔ 不写成「不可识别」，⛔ 也不装作单位是清楚的。

### 6.4 D9 的 LIMIT **是被一个占位符满足的**（最贵的一处自查）

`EJSC 70073` 的 RE 腿**只有 p 值**（"unchanged, p>0.05"），**没有点估计** ⇒
`PUB["london_re_90"] = 0.0` 是个**占位符**（`PUB_SRC` 里逐字记着）。

**我第一版**把它当**队列值**扔进 `min()` ⇒ 那条「队列最小值掉到个体带之外」的 LIMIT
**是被占位符满足的** —— 而占位符**不是证据**（准则 09：它「跑了」≠「它在被消费的输出里生效」）。

⇒ **订正**：把占位符从 `min()` 里**移出**，并把它**升成一条具名可喂的腿**：

```
london_RE_is_placeholder_zero = 1     ← ⭐ 它现在是一个**字段**，不是一个「我知道的坑」
n_cohorts_with_point_estimate = 3     ← 带分母：4 个队列里只有 3 个有点估计
min_point_estimate_over_individual_lo = 10.0
```

⇒ 坏输入 `pub["london_re_90"] = 5.0` 会红（把点估计**伪造**出来）。
⇒ `self_retires_when` = 「EJSC 70073（或任何一手研究）报告 RE 的**点估计** ⇒ 本条会红」。

### 6.5 D10 的坏输入**不在本事实的通路上**（准则 09：接线 ≠ 生效）

D10 量的是「换单位后比值不变」。我第一版把绝对项**写死成字面量**（`abs_add=10.0`）
塞进探测器腿 ⇒ ⭐ 喂靶面上的 `abs_add_units` **根本不在 D10 的通路上**：
喂 `{"abs_add_units": 0.0}` 时 D10 **纹丝不动**。
⇒ **订正**：所有比值腿读 `p.abs_add_units`，**只有探测器腿**用字面量 `10.0`
（这样它才会在**参数真的生效**时变红）。

### 6.6 `coverage_gaps()` 按**位置**推 fact id（准则：按位置取列）

第一版的 id 列表是 `["D%d" % (i+1) for i in range(len(FACTS))]` ——
⭐ 那是**按位置**推 id：一边加/删/重排一条事实，所有 id 就**整体错位**，
而每个 fact 在 `_res("D7", ...)` 里**各自**声明过自己的 id ⇒ 两个定义会**在没人察觉时分歧**。
**症状**：feed-guard 报 `no_bad=['D12']`，而它**应该**报 `['Z0']`。
⇒ **订正**：`ids = list(FACT_ID)`，并新增一道 `id_mismatch` 闸
（逐条跑一遍，比对「`_res` 里声明的 id」与「FACT_ID 的键」）。

### 6.7 ⚠⚠ **错的量具会把「不存在」伪装成「存在 2 处」**

这是本轮**唯一一次我差点把一条正确的断言「订正」成错的**：

D11 的上一版正文写着「'durab'（忽略大小写）也命中 0 次」。我复核时跑了
`grep -icE "dura|durab" sim/model.py` ⇒ **返回 2**。看起来那句话**错了**。

⇒ 在动笔「订正」**之前**先分开量（准则 07：否定结论换通路）：

```
                     实测
\bDURA\b（词元，区分大小写）  = 0 次    ← 这个才是「A3 里有没有耐久性」的正确量具
durab（忽略大小写，子串）      = 0 次
dura （忽略大小写，子串）      = 2 次    ← ⚠ 命中的是英文单词 "duration"
                                           （sim/model.py:96 与 :435 的注释）
```

⇒ ⭐ **那句话是对的**；返回 2 的那个**量具是错的**。用子串当量具，会得出
「A3 里有 2 处耐久性」的**假阳性** —— 而它**看起来完全正常**（一个非零的计数）。

⇒ **处置**：不写进散文当「注意点」，而是**升成一条腿**
（`A3_substring_dura_hits`，`tier=LIMIT`，带 ≥1 的下界），并把**量具名字**写进 `PUB_SRC` 与
D11 的 detail。⭐ 这样下一个人换量具时，**这条腿会带着解释一起出现在输出里**。

---

## §7 可跑的判据（逐字输出 + rc）

⚠ 以下 rc 与输出都是**本轮实测**（2026-10-16，`run_durability.py` mtime **14:35** 那一版，
六个模式 `""` / `--selftest` / `--meta` / `--coverage` / `--feed-guard` / `--laws` **逐个重跑**，
rc 依次 `0/0/0/0/0/0`；⚠ 每个 rc 都是**完整跑完**那一次的，⛔ 不是被 `| head` 截断的管道上的）。
rc 语义：**`0` = 通过 · `2` = 没跑起来（顶层异常兜底）**。
⚠ **「没跑起来」≠「通过」** —— 这是本仓的一条明文纪律。

### 7.1 默认跑（全量事实 + 定律 + 控制表 + 常数表）

```
$ python -X utf8 run_durability.py
...
TRAJECTORY LAWS -- 轨迹族 S(t)/decl(t)/det(t) 的单调性、恒等式与校准锁定律
...
15/15 laws PASS
------------------------------------------------------------------------------
CONTROL TABLE -- 每条事实的双向负控（⭐ 落成字段，⛔ 不是散文）
  id   bad red FAIL lRed lTot lFalse noop nIdent reddened noop_ok pert_real  witness
  D1     5   5    5    4    4     0    1     1     True    True      True  改性别系数（D1 不读 sex 通道）: D6
  D2     3   3    3    3    3     0    1     1     True    True      True  改 V̇O2max 参照点（D2 只读形状）: D1,D10,D3,D4,D5,D7,D8,D9
  D3     2   2    2    2    3     0    1     1     True    True      True  改 TE 覆盖（D3 不读测量学）: D8
  D4     2   2    2    2    4     0    1     1     True    True      True  改周最长跑参照（D4 只读体能通道）: D9
  D5     2   2    2    1    3     0    1     1     True    True      True  改性别系数（D5 只读 long-run + fitness）: D6
  D6     2   2    2    2    3     0    1     1     True    True      True  改周最长跑参照（D6 只读 sex 通道）: D9
  D7     3   3    3    3    6     0    1     1     True    True      True  改 TE 覆盖（D7 只读 κ 跨度与 CP 腿）: D8
  D8     3   3    3    3    8     0    1     1     True    True      True  改 κ 跨度端点（D8 只读测量学）: D7,D9
  D9     4   4    4    2   11     0    1     1     True    True      True  改 TE 覆盖（D9 不读测量学）: D8
  D10    1   1    1    3    4     0    1     1     True    True      True  改 κ 的**个体跨度**（D10 只比同一条腿在两个单位下的比值）: D7,D9
  D11    5   5    5    3   11     0    1     1     True    True      True  改衰减率（D11 只读 A2/A3 缺口计数）: D1,D10,D3,D4,D6,D7,D8,D9
  ⭐ 三条件全过的事实: 11/11 (floor 11)  (⛔ 未全过 = [])
    ⭐ reddened=False ⇒ ⛔ 不许写成 PASS（喂不红的判据没有区分力）
------------------------------------------------------------------------------
COVERAGE FIELDS (交付口径，一行可聚合)
  facts=11 (floor 11) bad_input_count=32 reddened_count=32 fail_count=32 noop_count=11 noop_identical_count=11 noop_witness_count=11
  legs_total=60 legs_reddened=28 legs_reddened_false=0 | legs_scale_immune=118/120 facts_ok=11/11
  ⭐ legs_reddened_false 必须 = 0（无关扰动下不许有任何一条腿出带）
------------------------------------------------------------------------------
CONSTANT TABLE -- DurabilityParams（⭐ 「谁动过它」= 哪一个坏输入喂过这个旋钮）
  knob                   value                    touched_by_bad_input
  a3_src_path                                     yes
  abs_add_units          0.0                      yes
  ...（23 个旋钮，全部 yes）
------------------------------------------------------------------------------
11/11 facts PASS (floor 11)   (fail=0 skip=0 error=0)
laws rc=0
```

**rc = 0** ✅

### 7.2 `--selftest`（第 2 层：每条事实的具名坏输入**必须**让它变红）

```
$ python -X utf8 run_durability.py --selftest
...
  D11: 把被测的 A3 源换成 a2_ontology.py（逐字含 `DURA` 词元）⇒ 缺口当场消失  -> status=FAIL  RED (as required)  legs_red=3/11
------------------------------------------------------------------------------
  facts=11 facts_floor=11 bad_input_count=32 reddened_count=32 fail_count=32 noop_count=11 noop_identical_count=11 legs_total=60 legs_reddened=28 legs_reddened_false=0 noop_witness_count=11 facts_ok=11 legs_scale_total=120 legs_scale_immune=118
  control rc=0 (expect 0) ; coverage rc=0 (expect 0)
  SELFTEST: OK -- 11 条 fact (floor 11) 全部过**双向**负控（坏输入下变红 · 无关扰动下保持绿 · 且那条扰动确实动过别的量）。
```

**rc = 0** ✅　⭐ 关键：`reddened_count == bad_input_count == fail_count == 32`
（⛔ 一个喂不红的判据没有区分力，`reddened=False` **不许**写成 PASS）。

### 7.3 `--meta`（第 3 层：无关扰动必须**保持绿**，**且扰动必须是真的**）

```
$ python -X utf8 run_durability.py --meta
  D11: noop_count=1 noop_identical_count=1 -> GREEN (as required)   [扰动是真的; witness=改衰减率（D11 只读 A2/A3 缺口计数）: D1,D10,D3,D4,D6,D7,D8,D9]
  META-SELFTEST: OK -- 11/11 条事实各有 ≥1 条无关扰动，全部保持 PASS，**且每条扰动都真的动过至少一条别的事实**⇒ 第 2 层的红是**输入驱动**的，不是 harness 无条件打印的。
```

**rc = 0** ✅　⭐ `witness` 是**必需**的（准则：负控的「绿」须先证明非平凡）——
一条「保持绿」的扰动如果**谁都没动过**，那它就是**恒真**的，而这和「通过了」不可区分。

### 7.4 `--feed-guard`（第 4 层：**计数闸自己**要能被已知坏样本喂红）

```
$ python -X utf8 run_durability.py --feed-guard
  [OK] 已知**该绿**：coverage no_bad=[] uncovered=[] ；双向负控全过=True
  [OK] 坏样本①「永远绿的假事实」：reddened=False reddened_count=0 ok=False ⇒ 闸抓住了（reddened=False ⛔ 不许写成 PASS）
  [OK] 坏样本②「没有具名坏输入的事实」：coverage no_bad=['Z0'] ⇒ 闸抓住了（rc 会变 2）
  [OK] 坏样本③「声明的 id 与登记键打错一位」：id_mismatch=['Z0 -> D99'] ⇒ 闸抓住了（rc 会变 2）
  [OK] 坏样本④「一条 fact 被静默移除」（删 D9）：面 (11, 11) -> (10, 10)（喂到了=True）；整包 coverage rc=0 / 无下界告警；删后 rc=2 / 触发(有告警) ⇒ 下界闸抓住了（rc 变 2）
  FEED-GUARD: OK -- 4 条已知坏样本全被抓住，且 1 条已知好样本不变红
```

**rc = 0** ✅　⚠⚠ 这里**同时**喂了**已知该绿的**样本（第 1 行）——
准则：只喂坏的一半 ⇒ 自检全绿却**杀光真样本**，与「闸坏了」也不可区分。

### 7.5 `--coverage`（喂靶面覆盖）

```
$ python -X utf8 run_durability.py --coverage
  facts               : 11  (floor 11)
  facts (实跑表 FACTS) : 11  (floor 11)
  facts with bad input: 11/11 -> D1,D10,D11,D2,D3,D4,D5,D6,D7,D8,D9
  DurabilityParams knobs: 23
  knobs exercised     : 23 -> ['a3_src_path', 'abs_add_units', ...（23 个全在）]
  ⭐ 每一个旋钮都被至少一个具名坏输入动过
  bad-input/no-op keys: all resolve to real DurabilityParams fields
  fact ids: 每个 fact 在 `_res(...)` 里声明的 id == FACT_ID 的键（11/11）
  [OK] t_ref == t0 ⇒ shape 抛 ValueError -> ValueError('shape: need t_ref_min > t0_min')
  [OK] kappa_spread_min == 0 ⇒ 构造层 ZeroDivisionError（⇒ ⛔ 当坏输入无效） -> ZeroDivisionError('float division by zero')
  ⚠ 构造层 ERROR **不算**「证明了断言会红」—— 它只证明这个输入没法用（准则 08）
  coverage rc=0  (0=满覆盖 / 1=有未覆盖旋钮 / 2=有 fact 无坏输入或键名打空或构造契约不成立或 fact 条数 < 下界)
```

**rc = 0** ✅　⚠ 最后两行的**语义**很重要：构造层抛异常（ERROR）**不是**「判据会红」。
⇒ D7 的坏输入从 `kappa_spread_min = 0.0`（→ ZeroDivisionError）改成 `1e-9`（→ 真的 FAIL）。

⚠ **下界闸只在被**触发**时才多打一行** —— 上面这次（满覆盖）**没有**那一行。被触发时逐字长这样
（实测：把 `D9` 从 `F.FACTS` **和** `F.FACT_ID` 两处一起删掉，再把下界降回 10 作反证）：

```
  facts               : 10  (floor 11)
  facts (实跑表 FACTS) : 10  (floor 11)
  !! fact 条数 10 [FLOOR-BREACH] < 下界 11  ⇒ 有条目被**静默移除**（分母跟着塌，`N/N` 照样全绿）。 在册: D1,D10,D11,D2,D3,D4,D5,D6,D7,D8
  ...
  coverage rc=2  (0=满覆盖 / 1=有未覆盖旋钮 / 2=有 fact 无坏输入或键名打空或构造契约不成立或 fact 条数 < 下界)
```

⚠ 但**这一次**的 rc 不是干净的单变量对照：删掉 D9 同时让它碰过的两个旋钮
（`kappa_ref_lr` / `n_studies_re_band`）变成未覆盖 ⇒ **另一条闸**给 rc=1。实测的反证半边：
把 `FACTS_FLOOR` 临时降到 10 再跑同一次删除 ⇒ `rc=1`（⇒ 那个 `2` 确实是**下界**给的，
⛔ 不是「删掉之后别处刚好也红」）。

### 7.6 `--laws`

```
$ python -X utf8 run_durability.py --laws
...
[PASS] L10 A3 cardiac_drift is NOT durability (saturates; different driver & unit)
        drift(1,2,3h)=['0.03094', '0.06187', '0.06875'] (saturates at core plateau) vs decline_RE=['2.8000', '5.6000', '8.4000'] (keeps growing)  ⇒ 两者⛔不是同一个量
------------------------------------------------------------------------------
15/15 laws PASS
```

**rc = 0** ✅

### 7.7 rc 语义表（本包全部模式）

| 命令 | rc | 含义 |
|---|---|---|
| `run_durability.py` | **0** | 11/11 facts PASS (floor 11)，laws 15/15 |
| `run_durability.py --selftest` | **0** | 双向负控 11/11 全过 |
| `run_durability.py --meta` | **0** | 无关扰动 11/11 保持绿且 witness 非空 |
| `run_durability.py --coverage` | **0** | 23/23 旋钮被喂过，11/11 fact 有坏输入，**且 11 ≥ `FACTS_FLOOR = 11`** |
| `run_durability.py --feed-guard` | **0** | **4 条**已知坏样本全被抓住（含**下界闸**那条）+ 1 条已知该绿不变红 |
| `run_durability.py --laws` | **0** | 15/15 定律 PASS |

⚠ **rc = 2 的含义**：顶层异常兜底 ⇒ **「没跑起来」**。⭐ 本包**不把 rc=2 写成「失败」**，
但更**不许**把它写成「通过」—— 判据是：**没有出现 `2` 才算绿**。

---

## §8 未核 / 会自退役的条目

⚠ 准则 08：**未核就写未核** —— 下面的每一条都标出「我是怎么知道的」。

### 8.1 ⛔ 未核：**「RE 到马拉松末段降 7–16%」**

主控手上这个数是**综述转述**（`docs/marathon/A2-DOMAINS-EXTERNAL-20261016.md` §2.1）⇒
任务书逐字要求：**「⛔ 不得直接抄；你要么找到一手支撑、要么把它标成未核。」**

**本轮的处置**：它**只**作为 D9 的一条腿存在，**逐字**是：

```
extrap_180min_RE_pct = 8.4      tier = UNVERIFIED
```

⚠ `tier=UNVERIFIED` 的含义是「**只作相容性记录，⛔ 不作证据**」。
⚠ 本轮**没有**找到一手支撑。它的**作用域**本轮**两个方向都量了**（⛔ 不是读代码推的）：

| 方向 | 操作 | 实测 |
|---|---|---|
| **收缩**（它自己会不会红） | 把这条腿的带从 `[7, 16]` 收紧成 `[1, 2]` | ⭐ `changed = {'D9': ('PASS', 'FAIL', ('extrap_180min_RE_pct',))}`（其余 10 条**不变**） |
| **删除**（有没有别的腿靠它） | 直接把这条腿从 `_res` 的 checks 里滤掉 | ⭐ `changed facts = []`（11 条判决全不变） |

⇒ **准确的说法**是：⭐ 它**是**一条腿（会贡献 D9 **自己**的 PASS/FAIL），
但 ⛔ **没有任何别的腿的判决引用它**（删掉后 11 条全不变）。
⚠ ⛔ **不许**把它写成「它不作证据」当作一句免除检查的护身符 —— 它**进了 D9 的带**，
所以它是「**相容性**记录」，而 `tier=UNVERIFIED` 说的是**这条相容性的证据等级**。

### 8.2 ⛔ 未核：V̇O2peak / VT 的**变化量**测量学

- EJSC 70178 给了 `ICC 0.07-0.36 / TE 3.5-4.6`，但 **TE 单位未声明**（§6.3）。
- ⛔ 更细的「变化量 ICC/TE」本轮**没有**取得 ⇒ `sLT` / `VO2peak` 的可识别性带靠**并集**兜住。

### 8.3 ⛔ 未核：TT / FU_LT / CP 的测量学**完全没有**

`LEGS["TT"].icc_lo = nan` · `["FULT"] = nan` · `["CP"] = nan` —— ⚠ 这是**有意**的 nan：
⛔ **不借用** `sPeak` 的 `ICC 0.81 / TE 1.8`（那是**另一个量**，递增试验最高速度）
⇒ 三者的 `ident` 腿**一律记为「不可判」**，⛔ 不写成「不可识别」（那也是一种断言！）。

### 8.4 ⚠ 共同来源：**一篇论文供给了多条腿**

`SMSS 70076` 供给 D1 / D2 / D4 / D9；`EJSC 70073` 供给 D3 / D4 / D9 ⇒
⭐ 这批事实的「独立性」**低于**表面上看起来的（其中多组是**同一次测量**的不同侧面）：
D4 的两条队列值 `VO2peak@90_smss = 3.1` 与 `VO2peak@90_london = 5.8201` 分别来自 70076 与 70073；
D9 的 3 个模型队列是 `smss / msse_SDT / msse_LDT`（即**又把** 70076 与 MSSE 3840 的语境
再数一次，只是这次拿来跟**个体带**比）。
⇒ ⛔ 本包**不**把它们当成互相独立的证据来加总。

### 8.5 ⚠ 与 `ext/strength` 的**未统一**重复

`durability.LEGS["RE"].rho_pct = 4.2`（CALIB，SMSS 70076）vs
`strength.d0_90 = 0.030`（ASSUME）—— 后者逐字标着 `ASSUME`。
⚠ 两者是**同一个物理量的两个估计**（4.2% vs 3.0% @90 min），⛔ 本包**没有**去统一它们
（需要跨包裁决，不在授权面内）⇒ **记在这里**，等主控裁。

### 8.6 ⚠ Jones 2024 的 CP 是**骑行**

`LEGS["CP"]` 的 `rho_src` 逐字记着这事。⭐ 本包**只在 κ 的个体离散上**用它（D7），
⛔ **不**跨运动形式借点估计（骑行的 CP 衰减 10% ≠ 跑 2 h 的阈值速度衰减 10%）。

### 8.7 ⛔ 本轮**没有**做的（列出来，⛔ 不留给读者去猜）

- ⛔ 没有**跑**任何外部数据（数据源是**已发表的论文数值**，⛔ 不是原始个体数据）。
- ⛔ 没有动 A2 / A3 / 期货域任何一个字节（见 §0.2）。
- ⛔ 没有把「综述转述」升级成证据（§8.1）。

⭐ **2026-10-16 追加的一条（初版漏了，由主控的收包核对项抓出）**：计数闸原先**没有下界** ——
`11/11 facts PASS` 里的 `11` 是 `len(F.FACTS)`（**相对量**）⇒ 某条 fact 若被**静默移除**，
输出会变成 `10/10 PASS` 而**仍然全绿**。现已补 `FACTS_FLOOR = 11` + `<` 报红路径 +
每处分母旁打 floor（见 §7.5 的触发态输出与 §7.4 的坏样本④）。
⚠ **覆盖边界（照实说）**：它**只**覆盖「条件性**静默移除**」这一半 —— 事实**构造失败**会**抛**
⇒ 走 SKIP/ERROR ⇒ `run_suite` 已经 `rc=2`（「没跑」≠「通过」，准则 10）。两条路合起来才是完整的。

---

## §9 文件清单 + 单向依赖

| 文件 | 字节 | 角色 |
|---|---|---|
| `README.md` | 47740 | 说明 + 名字普查 + A2 待并入清单 |
| `model_durability.py` | 47188 | 方程 / LEGS / PUB / 15 条定律 / 23 个参数 |
| `facts_durability.py` | 52236 | 11 条事实 + BAD_INPUTS(32) + NOOP_INPUTS(11) + 双向负控 |
| `run_durability.py` | 30403 | 入口（`--selftest` / `--meta` / `--coverage` / `--feed-guard` / `--laws`）+ `FACTS_FLOOR` 下界闸 |

### 9.1 依赖方向：**单向**（⛔ 无环）

```
run_durability.py  ──►  facts_durability.py  ──►  model_durability.py  ──►  sim/model.py (A3, 只读)
                                                                       └──►  a2_ontology.py (A2, 只读)
```

⚠ 依赖 A3/A2 的方式是**只读 import**（`sys.path.insert` 后 `import model as M`），
⛔ **不写**、⛔ **不改** 任何 A2/A3 文件。D11 更是**只读文本**地读它们（`_a3_source()` / `_a2_sets()`）。

### 9.2 ⚠ 交付物不许留 `__pycache__/`

本轮已 `rm -rf __pycache__` ⇒ 目录里**只有** 4 个文件。
⚠ 每次跑完 python 都会重新生成 ⇒ **交付前必须再删一次**（已做）。

---

## §10 「A2 待并入」符号清单

⚠ 本节是**给主控的输入**（⛔ 本包**不**自己去改 A2）。格式：符号 · 名称 · 状态量/控制量/观测量 · 单位 · 出处。

`kind` 取值：`STATE` 状态量 · `CTRL` 控制量 · `OBS` 观测量 · `DERIV` 派生量。

### 10.1 建议**新增**（27 个，A2 里没有）

| 符号 | 名称 | kind | 单位 | 出处 |
|---|---|---|---|---|
| `VO2peak` | 峰值摄氧量(**疲态测**) | STATE | mL·kg⁻¹·min⁻¹ | SMSS 2025 doi:10.1111/sms.70076 |
| `sLT` | 乳酸阈速度(疲态) | STATE | km·h⁻¹ | 同上 |
| `sPeak` | 递增试验最高速度(疲态) | STATE | km·h⁻¹ | EJSC 2026 doi:10.1002/ejsc.70178 |
| `FULT` | 阈值利用率 | STATE | 1 | SMSS 2025 doi:10.1111/sms.70076 |
| `TT` | 计时赛成绩 | STATE | 1 | SMSS 2026 doi:10.1111/sms.70299 |
| `NM` | 神经肌肉能力 | STATE | 1 | MSSE 2026 doi:10.1249/mss.0000000000003991 |
| `RES` | 生理韧性(resilience) | STATE | 1 | Jones 2024 doi:10.1113/JP284205 |
| `DURA_leg` | 逐腿耐久性 | DERIV | % | JFMK 2026 doi:10.3390/jfmk11030291 |
| `rho_leg` | 衰减率(参考时长处) | CTRL | % | SMSS 2025（4.2% @90 min） |
| `t0_leg` | 拐点(衰减起始时刻) | CTRL | min | 结构参数（本包设计值 0.0） |
| `gamma_leg` | 轨迹形状指数 | CTRL | 1 | SMSS 2025（RE 线性 / V̇O2peak 加速） |
| `kappa_leg` | 个体抵抗系数 | STATE | 1 | 由 MSSE 3991 / Jones 2024 反解 |
| `t_ref_min` | 参考时长 | CTRL | min | 协议参数（默认 90.0） |
| `dec_cap_pct` | 衰减上限 | CTRL | % | 结构护栏（默认 95.0） |
| `vo2_ref_fit` | 参照 V̇O2max(高体能组) | CTRL | mL·kg⁻¹·min⁻¹ | SMSS 2025（63.1） |
| `lr_weekly_max` | 周最长跑 | CTRL | min | MSSE 2026（≥90 / <70 min 分组） |
| `sex` | 性别 | CTRL | 1 | SMSS 2026 doi:10.1111/sms.70299 |
| `ICC_leg` | 组内相关系数(该腿) | OBS | 1 | EJSC 70178 / SMSS 2025 |
| `TE_leg` | 典型误差(该腿变化量) | OBS | % | 同上（⚠ 单位歧义见 §6.3） |
| `ident_leg` | 该腿可识别性 | DERIV | 1 | 本包三值判据（D8） |
| `t_run` | 持续跑时长 | CTRL | min | 90 / 120 / 180 min 三档 |
| `i_domain` | 强度域 | CTRL | 1 | moderate / heavy / 阈值速度 |
| `pre_fatigue` | 预疲劳协议 | CTRL | 1 | SMSS 70076（先跑 90/120 min 再重测） |
| `HR_drift` | 心率漂移 | OBS | % | ⚠ **代理**（`proxy_of = V̇O2peak/RE`），A3 已实现 |
| `BLa_drift` | 血乳酸漂移 | OBS | mmol·L⁻¹ | ⚠ **双向**代理（SMSS 2025: time effect p=0.01） |
| `RPE_drift` | 主观用力漂移 | OBS | 1 | JFMK 2026（撞墙框架的承重腿） |
| `core_T` | 体核温度 | OBS | °C | A3 `cardiac_drift_fraction` 的驱动量 |

### 10.2 建议**引用**（3 个，A2 已有 ⇒ 只需加交叉引用，⛔ 不重新定义）

| 符号 | A2 现状 | 本包怎么用它 | 建议 |
|---|---|---|---|
| `DURA` | `a2_ontology.py:324`，`STATE`，`%`，有 `source` | 本包是它的**第一份实现**，且**逐腿** | ⭐ 建议在 A2 的 `DURA` 上标注「实现见 `ext/durability/`」 |
| `RE` | A2 已有 | 疲态下的 RE（`mL·kg⁻¹·km⁻¹`） | ⚠ 建议在 A2 注明**两个单位的换算需求** |
| `CP` | A2 已有 | 疲态下重测的 CP | ⚠ 建议注明「Jones 的 CP 衰减是**骑行**」 |

### 10.3 ⚠ 一个**已有但本轮无消费者**的 A2 符号

`W_prime`：本包 6 条腿里**没有**任何一条用它 ⇒ ⛔ 本包不声明它、也不动它。
⚠ 列在这里是为了**不静默丢**（它确实与 `CP` 同线），⛔ 不是建议改动。

### 10.4 `SIM_IMPLEMENTED` 的**缺口**（D11 的全部内容）

```
本轮实测：len(ALL_Q) = 112 ; len(SIM_IMPLEMENTED) = 13
          'DURA' ∈ ALL_Q = True ; 'DURA' ∈ SIM_IMPLEMENTED = False
          sim/model.py 的 \bDURA\b 词元命中 = 0 次
```

⇒ ⭐ **A2 声明了 DURA，A2 自己说它没实现，A3 里零命中。**
本包是它的**第一份实现**，但**不接在 A3 的比赛时间方程上**。
⚠ 这条缺口是**可执行的**：把 `a3_src_path` 指向任何含 `DURA` 的源 ⇒ D11 当场红（§5.1）。
