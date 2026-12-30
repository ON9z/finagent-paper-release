# 力量训练面（A6）· `docs/marathon/ext/strength/`

> GOAL §0：本团队的全部产出必须落到**一个能被测量证伪的数**上。
> 本件的落点是：把「力量训练」变成 A3 状态向量上的**可计算控制输入**，并让它的输出
> **对得上已发表的数**——对不上就红。

**本目录只读复用、⛔ 不修改 `docs/marathon/sim/**`**（属 A3）。`model_strength.py` 只
`import model`（A3 的模拟器），复用 `daniels_*` 与 `impulse_response` 两个函数，别的都不碰。

| 文件 | 作用 |
|---|---|
| `README.md` | 本件：域内名称枚举 → 逐条判定 → 动力学 → 事实表 → 可执行判据 |
| `model_strength.py` | 动力学本体（力量课 → 状态变化 → 跑步经济性 / 损伤率 / 干扰） |
| `facts_strength.py` | 10 条已发表定量事实（容差 + 来源 + **具名坏输入**） |
| `run_strength.py` | 唯一入口：跑事实套件 + 喂靶自证 |
| `lit_fetch.py` | 一手文献取回（Europe PMC REST）；`lit/QUOTES.md` = 逐字证据 |
| `lit/` | 取回的记录与逐字引文 |

---

## 1. 可执行判据（GOAL §1：一条命令 + 期望输出）

```bash
cd C:/Users/<USER>/finagent
python -X utf8 docs/marathon/ext/strength/run_strength.py --selftest --quiet
```

**期望输出（末尾）**：

```
SELFTEST SUMMARY
  facts with a named bad input     : 10/10
  facts with a named no-op input   : 10/10
  good sample green (stage 1)      : 10/10
  good sample green (stage 3)      : 10/10
  facts_registered                 : 10  (design floor 10)
  bad_input_count                  : 34
  reddened_count                   : 34/34
  noop_count                       : 10
  noop_identical_count             : 10/10
  legs_total                       : 40
  legs_reddened                    : 40
  legs_reddened_false              : 0
  legs_scale_immune                : 8
  noop_witness_count               : 10/10
rc=0  every fact green under the good configuration, every named bad input red, every no-op input bit-identical, every leg reddened:true
```

**rc 语义**（与 A3 同约定）：

| rc | 含义 |
|---|---|
| `0` | 10 条事实**全 PASS** 且 34 条具名坏输入**全红**，且 10 条 no-op 输入**逐位不变**，且每条事实**两样都有** |
| `1` | 至少一条事实 FAIL；**或**有好样本不绿；**或**有坏输入没红（**survivor**）；**或**有 no-op 输入**动了**；**或**某条事实缺具名坏输入 / 缺具名 no-op 输入 |
| `2` | 有事实 SKIP/ERROR，**或 runner 自己崩**，**或注册的事实条数跌破 `FACTS_FLOOR`** —— **「没跑」⛔ 不是「过了」**（准则 10）。事实异常被 `run_one()` 接住标 ERROR；runner 崩溃被顶层接住打 `rc=2`；被**条件性注册**静默丢掉一条事实也走 rc=2（见 §8.4） |

**全部可用命令**：

| 命令 | 作用 |
|---|---|
| `run_strength.py` | 10 条事实在默认参数下跑一遍（rc 0/1/2） |
| `run_strength.py --selftest [--quiet]` | 好样本 + 三段负控（坏输入 / no-op / 尺度），打印**每腿**字段 |
| `run_strength.py --coverage` | **只**打印字段，便于 grep |
| `run_strength.py --feed-guard` | ⭐ **拿已知坏样本喂这套负控机制本身**，要求它红（rc=0 才算机制有效） |
| `run_strength.py --tautology` | ⭐ 扫「这条判据有没有可能为假」：逐参数枚举，找**任何参数都推不动**的腿 |
| `run_strength.py --calib` | 标定残差（那些数**被用来解常数**，⛔ 不算复现） |

> ⚠ `rc=0` ⛔ **不是**「模型是对的」——它只说明**这 10 条事实在这组参数下没有红**，而
> 其中若干条（见 §7 的 `CALIB` 层级）本来就是被解出来的。

### 1.1 我当场跑出的真实末尾输出

`python -X utf8 docs/marathon/ext/strength/run_strength.py`（默认模式，2026-10-16 13:1x）：

```
[PASS] S10  cross_source_discrepancies tier=CONFORM sim={core_RE_gap_frac=0.043306, required_load_reduction_frac=0.097233} published={...} tol={core_RE_gap_frac=[0.03, 0.1], required_load_reduction_frac=[0.03, 0.25]}
      ok core_RE_gap_frac             0.043306        want [0.03, 0.1]   published: model 0.0025 vs study 0.0458
      ok required_load_reduction_frac 0.097233        want [0.03, 0.25]   published: residual the capacity channel cannot explain
      -> this fact asserts that the model DOES NOT match, and it goes red if the mismatch is tuned away (e.g. by raising SParams.w_re_core).  It is a guard against silent calibration, not a success claim.  model core-only RE = 0.0025 (0.25%), study = 0.0458 (4.58%).

------------------------------------------------------------------------------
TOTAL 10 facts: PASS=10 FAIL=0 SKIP/ERROR=0
facts registered: 10  (design floor 10)
rc=0  (all facts pass; this is NOT a claim that the model is right)
      negative controls (bad input / no-op / per-leg): --selftest
------------------------------------------------------------------------------
```

`python -X utf8 docs/marathon/ext/strength/run_strength.py --selftest --quiet` 的 STAGE 2（逐条喂靶，**原样**）：

```
  RED    S3   contraction_mode_erased                status=FAIL   sim={modality_ratio_CON_over_SSC=1.0766, ...}
  RED    S3   intensity_blind                        status=FAIL   sim={..., intensity_ratio_hi_over_lo=1, ...}
  RED    S3   ceiling_reached_in_6wk                 status=FAIL   sim={..., duration_ratio_12_over_6=0.85928}
  RED    S4   acute_RE_improvement_fault             status=FAIL   sim={..., vo2_abs_pct=10.4, ...}
  RED    S5   strength_never_saturates               status=FAIL   sim={..., strength_curvature=1.7842, ...}
  RED    S6   tissue_adapts_as_fast_as_muscle        status=FAIL   sim={..., acute_rr=0.81499, ...}
  RED    S7   single_exercise_credited_whole_body    status=FAIL   sim={hamstring_rr=0.47167, achilles_rr_untrained_site=0.47167}
  RED    S8   strength_counted_as_aerobic_AU         status=FAIL   sim={..., vo2max_vs_endurance_only_abs=0.079161, ...}
  RED    S9   durability_channel_off                 status=FAIL   sim={improvement_90_minus_15=0, durability_term_0_to_90=0, ...}
  RED    S10  core_weight_tuned_to_match             status=FAIL   sim={core_RE_gap_frac=-0.061555, ...}
```

第三段 `--calib` 打印标定残差（**这些数被用来解常数，⛔ 不算复现**）：

```
  solved constants: k_adapt=0.100600  eps_re=22.7602  risk_exp=1.40  k_int_ae=0.418708
  Storen 2008 1RM gain : sim +0.3320  published +0.332  residual +0.0000
  Storen 2008 RE  gain : sim +0.0500  published +0.050  residual +0.0000
  Storen 2008 RFD gain : sim +0.3061  published +0.260  (NOT solved)
```

`--selftest --quiet` 的 **STAGE 2b（no-op 输入，必须逐位不变）**（原样）：

```
  SAME   S1   injury_clock_moved       sim_identical=True  status=PASS
  SAME   S4   injury_clock_moved       sim_identical=True  status=PASS
  SAME   S5   injury_clock_moved       sim_identical=True  status=PASS
  SAME   S6   re_coefficient_moved     sim_identical=True  status=PASS
  SAME   S9   injury_clock_moved       sim_identical=True  witness=S10,S6,S7
  SAME   S10  acute_ceiling_moved      sim_identical=True  witness=S4
```

`--coverage`（只有字段）：

```
  facts_registered                 : 10  (design floor 10)
  bad_input_count                  : 34
  reddened_count                   : 34/34
  noop_count                       : 10
  noop_identical_count             : 10/10
  legs_total                       : 40
  legs_reddened                    : 40
  legs_reddened_false              : 0
  legs_scale_immune                : 8
  noop_witness_count               : 10/10
```

`--feed-guard`（⭐ 拿已知坏样本喂**这套机制自己** —— 见 §8.2）：

```
  (0) no injection            -> rc=0  (expected 0)
  (a) bad input is a no-op    -> rc=1  (expected 1)
  (b) no-op is actually on-path -> rc=1  (expected 1)
  (c) fact has no bad input   -> rc=1  (expected 1)
  (d) no-op is inert anywhere -> rc=1  (expected 1)
  (e) fact silently dropped   -> rc=2  (expected 2)
rc=0  green on the control, red on all FIVE known-bad samples
```

`--tautology --quiet`（⭐ 逐参数枚举找恒真的腿，约 1m47s）：

```
  legs_total                          : 40
  legs_unmovable_by_any_param         : 0
rc=0  every leg is movable by at least one parameter -- no leg is a restatement of its own construction
```

---

## 2. 域内名称枚举（准则 24：下任何判断之前，先把**名字**列全）

用户逐字点名的只有三个（核心 / 脚踝 / 臀部）并明说「等等，我就不一一列举了」。所以这一节
**先把域内的名字列全**，再逐条判定——⛔ 不靠 grep 猜词。

五个命名轴（**共 35 个名字**：8 + 12 + 6 + 4 + 5）：

**轴 A · 解剖部位（8，我的模型新增的向量维）**
核心 CORE · 臀伸 HIP_EXT（臀大肌）· 髋外展 HIP_ABD（臀中肌）· 股四头 QUAD · 腘绳 HAM ·
比目鱼肌 SOL · 腓肠肌 GAST · 足内在肌+踝背屈肌 FOOT

**轴 B · A2 §6.2 的 12 个 `STR_type` 取值（12，A2 已有）**
`HEAVY` `SUBMAX` `PLYO` `ISO` `ECC` `CON` `SINGLE` `NEURO` `COMPLEX` `CORE` `ANKLE` `HIP`

**轴 C · 力量素质名（6，日常语言里的「力量」）**
最大力量 · 力量耐力 · 爆发力/功率 · 力量发展速率 RFD · 反应力量（SSC）· 等长/静力耐力

**轴 D · 收缩模式（4）**
向心 CON · 离心 ECC · 等长 ISO · 拉长-缩短周期 SSC

**轴 E · 组织层级（5）**
肌腱 · 骨 · 韧带 · 足底筋膜 · 肌肉本身

（`assert len(STR_TYPES) == 12` 在 `model_strength.py:113` —— A2 §6.2 的 12 个取值是**核出来的**，
不是我列的；轴 A / C / D / E 是我按准则 24 补的，因为用户说了「等等」。）

### 2.1 逐条判定：谁能被 A2 现有量承载，谁需要新状态量

图例：**✅ 直接承载**（A2 已有该符号，我的模型直接消费）· **◐ 部分承载**（A2 有该符号但
**形状不对**，我加了扩展且**声明了缺口**）· **➕ 新状态量**（A2 三张表里没有，见 §3）

| 名字 | 判定 | 承载它的是谁 | 说明 |
|---|---|---|---|
| 轴 A 全部 8 个部位 | ◐ | A2 `F_1RM`(kg) → 我的 `S[g]`(比值) ×8 | ⚠ A2 的 `F_1RM` 是**标量**。用户问的是「**哪一块**力量」⇒ 必须向量化，否则 S7（腘绳 vs 跟腱）在结构上不可能 |
| 轴 B 的 12 个 | ✅ | A2 `STR_type` | 12 个取值逐字搬进 `STR_TYPES`，⛔ 未增未减（`:113` assert） |
| 轴 C · 最大力量 | ✅ | A2 `F_1RM` + 控制 `p_1RM` | |
| 轴 C · RFD | ◐ | A2 `RFD`(N·s⁻¹) → 我的 `R[g]`(比值) ×8 | 同样的标量→向量问题 |
| 轴 C · 爆发力/功率 | ✅ | A2 `P_max_neu`(W) | 本模型**未接线**（见 §9 未核） |
| 轴 C · 反应力量 SSC | ◐ | A2 `RSI` / `SSC_eff` | 我的模型用 `MODE_GAIN["SSC"]` 表达**模式质量**，⛔ 不是 `RSI` 的动力学 |
| 轴 C · 等长/静力耐力 | ✅ | A2 `STR_type` 的 `ISO` | 我的 `CORE` 部位协议用的就是等长保持时长 |
| 轴 C · **力量耐力** | ➕→**收线** | 无 | ⚠ A2 表里**没有**这个量。本模型也**没有**给它状态量 ⇒ **按 S3 收线**（§9-⑤），⛔ 只列名不出数 |
| 轴 D · 4 个模式（向心/离心/等长/SSC） | ✅ | A2 `STR_type` 的取值本身 | `MODE_GAIN` = 同负荷下模式的**质量倍率** |
| 轴 E · 肌腱 | ◐ | A2 `ADAPT_tendon` / `DAM_tendon`(AU) | 我的 `tissue` 标量 ≡ 它；⚠ AU **未标定**（A2 §9 逐字禁令，见 §3.3） |
| 轴 E · 骨 | ◐ | A2 `ADAPT_bone` / `DAM_bone`(AU) | 同上（本模型把肌腱/骨合成**一条**慢时钟，⛔ 未区分——**缺口**） |
| 轴 E · **肌肉本身** | ◐ | A2 `F_1RM` / `MUS_damage` | 力量与损伤有，**肥大没有** ⇒ 我加了 `H[g]`（§3.1） |
| 轴 E · 韧带 | ➕ | 无（只在**损伤位点**层出现） | 见 §3.4 的 `ANKLE_LIG` |
| 轴 E · 足底筋膜 | ➕ | 无（只在**损伤位点**层出现） | 见 §3.4 的 `PLANTAR` |

**净判定（35 个名字，逐条都有行）**：

| 判定 | 个数 | 构成 |
|---|---|---|
| ✅ 直接承载 | **19** | 轴 B 12 + 轴 C 3（最大力量 / 爆发力 / 等长耐力）+ 轴 D 4 |
| ◐ 部分承载（A2 形状不对，已声明缺口） | **13** | 轴 A 8 + 轴 C 2（RFD / SSC）+ 轴 E 3（肌腱 / 骨 / 肌肉本身） |
| ➕ 新增状态量 | **2** | 轴 E 韧带 / 足底筋膜（只在损伤位点层有定义，§3.4） |
| ⛔ 按 S3 收线 | **1** | 轴 C（力量耐力）—— 只列名，不出数 |
| **合计** | **35** | 19 + 13 + 2 + 1 = 35 ✓ |

---

## 3. 本件新增的状态量（单位 + 测量协议）—— 写进我自己的本体小节

⛔ 按 §7.3 规则 (b)：**模型参数不进状态表**。下表全部是**状态量**（随训练变化、可被测量），
不是参数。

### 3.1 神经肌肉向量（把 A2 的标量变 8 维）

| 符号 | 名称 | 单位 | 测量协议 | 出处/理由 |
|---|---|---|---|---|
| `S[g]` | 部位相对力量 | **1**（比值，1.0 = 基线） | 该部位的 1RM 或峰值力矩：臀伸 = 髋伸 1RM / 臀中肌 = 髋外展等长力矩 / 腘绳 = 等速向心肌力矩 / 比目鱼 = 屈膝跖屈 MVC / 腓肠肌 = 伸膝跖屈 MVC / 股四头 = 膝伸 1RM / 足内在 = 趾屈曲力矩 / 核心 = 等长平板保持时长 | 向量化理由见 §2.1 |
| `H[g]` | 部位相对肥大 | **1**（比值） | 超声肌厚度：股外侧肌 · 腓肠肌内侧头 · 股二头肌长头（MRI ACSA 为金标准） | A2 表里**没有**肥大状态量 ⇒ ➕ 新增 |
| `R[g]` | 部位相对 RFD | **1**（比值） | 力台/等动测力计力矩-时间曲线斜率（0-200 ms） | = A2 `RFD` 的向量版 |

⚠ **单位冲突，已声明**：A2 的 `F_1RM` 单位是 **kg**，我的是**无量纲比值**。换算关系是
`F_1RM[g] = F_1RM_baseline[g] × S[g]`，而**我没有 8 个基线的 kg 值** ⇒ 本模型**说不出「多少 kg」**。
这是**已知缺口**，复活条件见 §9-④。

### 3.2 急性代价与结构适应

| 符号 | 名称 | 单位 | 测量协议 | 与 A2 的关系 |
|---|---|---|---|---|
| `fat` | 神经肌肉疲劳 | AU | 课后 24-48 h 等长 MVC 峰值力矩亏缺（%基线） | ➕ 新增（A2 只有 42 d/12 d 两个**负荷**池，没有**部位级**急性疲劳） |
| `damage` | 肌肉损伤状态 | AU | 血清 CK(U·L⁻¹) + DOMS 视觉模拟量表 | ✅ **≡ A2 `MUS_damage`**（A2 §2.2 逐字：「由 CK/离心负荷推算（A3 建模用；观测代理 = `CK`）」） |
| `rbe` | 重复回合保护 | 0..1 | 标准课次第 2 次的 CK/DOMS 反应 ÷ 第 1 次（抑制比） | ➕ 新增 |
| `tissue` | 结构适应（肌腱+骨合成一条） | AU | 肌腱刚度（剪切波超声 m·s⁻¹）/ 骨 vBMD（HR-pQCT） | ✅ **≡ A2 `ADAPT_tendon` + `ADAPT_bone`**（我把两条**并成一条**——**缺口**，见 §9-②） |

### 3.3 ⚠ A2 自己的禁令，我逐字遵守

A2 §9 逐字写：

> ⛔ 本件里**所有 `AU` 量**（`TSS`/`CTL`/`ATL`/`DAM_*`/`MUS_damage`）**尚未标定** ⇒ 它们只能进「模型内部量」，
> ⛔ 不得写进任何**对外可证伪**的预测式

**本件怎么守**：`fat` / `damage` / `rbe` / `tissue` 四个 AU 量**只进模型内部**。凡是跨到已发表数上的
事实，用的都是**比值（率比 RR）或时间（τ）**——AU 的**尺度在比值里约掉**。
唯一的例外是 **S4**：它的 `ck_pct`/`doms_pct` 是把未标定的 `damage` AU 经一个**ASSUME 映射**
变成百分数的。**这一处我标出来**：S4 的**量级腿是内部量**，可证伪的内容是**分裂**
（神经肌肉/损伤类指标动、有氧类不动），⛔ 不是那三个几十个百分点。

### 3.4 损伤位点向量（新增 6 维）

`injury_rate[site]`，单位 **次/1000 训练小时**，协议 = 前瞻性损伤登记（每次 0/1 + 暴露小时数）。
位点：`HAMSTRING` `ACHILLES` `PLANTAR` `KNEE` `SHIN_BONE` `ANKLE_LIG`。
⭐ 这条**有 A2 一手对应**：van Dyk 2019（PMID 30808663）与 Naderi 2026（PMID 40937763）
报的都是**位点别率**，⛔ 不是「总损伤率」⇒ 不向量化就对不上已发表的数。

---

## 4. 三条动力学（用户点名的①②③）

### ① 力量 → 跑步经济性 / 抗伤（**传递**）

```
stim_str   = sat(周容量, v_half_str) × (w_vol + w_freq × f_freq) × 质量
  质量     = MODE_GAIN[模式] × p_1RM^inten_exp × (1 + 0.06·max(0, t_ecc−2))
  S[g]    += k_adapt × stim_str × 该部位被练? × 天花板 − k_decay × (S[g]−1)
  agg     = Σ_g W_RE[g] × S[g]           # W_RE 见下
  dRE     = eps_re × ln(agg) / 100        # 正 = 更好（与已发表同号）
```
`W_RE` 给踝/膝链最大的权重（`HIP_EXT .28 · QUAD .24 · SOL .12 · HAM .10 · CORE .08 · HIP_ABD .06 · GAST .06 · FOOT .06`，和 = 1.0）。
**CORE 权重故意小**（0.08）——因为 S10 就是量这个差。**⛔ 不是把它调大到对上为止**。

### ② 力量课的疲劳代价 + 最小有效剂量

一次课产生 `fat` 与 `damage`（离心课用 `c_dmg_ecc`，向心课用 `c_dmg_con`）；
`rbe` 随重复课次上升、**乘性地**压低后续 `damage`（重复回合效应）。
**最小有效剂量 ⛔ 不是常数**：代码里**没有任何阈值常量**，`min_effective_frequency()` 是
**扫描出**净增益（刺激 − 衰减）首次转正的那一点 ⇒ 实测 **1 次/周**。这是一个**涌现量**。

### ③ 力量与有氧的**干扰**

```
力量块在有/无有氧两种情形下各跑一遍
ATP/aerobic 疲劳由 A3 的 impulse_response 给（tau1=42, tau2=12，⛔ 不另造一个）
mult = 1 − k_int_ae × min(1, ATL/参考负荷)      # 有氧疲劳压低力量增益
attenuation = (单独练 − 同时练) / 单独练
```
⭐ **结构断言**：力量课**不是**有氧刺激 ⇒ 它**不可能**改变有氧能力
（`vo2max_vs_endurance_only` 恒为 0），⛔ 除了被具名坏输入手动打开一条路。
干扰来自**共享的疲劳池**，⛔ 不是一条额外的自由项。

---

## 5. 事实表（10 条 · 容差 · 来源 · 层级）

| id | 事实 | 层级 | 来源（一手） | 容差来自哪 |
|---|---|---|---|---|
| **S1** | 8 周 4×4RM → 1RM +33.2% / RE +5.0% / RFD +26.0% | **CALIB** | PMID 18460997（Støren 2008, n=17） | 前两条**是解出来的**；RFD/1RM 腿 ±25% 相对（**我定的**） |
| **S2** | 10 周力量 → RE 提高 **2-8%** | **REPRO** | PMID 29249083（Blagrove 2018, 24 篇） | **就是论文的区间** 2-8% |
| **S3** | heavy>plyo · ≥90%>低负荷 · 10-14wk>6-8wk | CONFORM | PMID 36370207（22 篇） | 论文 CI **无界**（如 −1.05~0.70 跨 0）⇒ 只能测**序**；带子**我定的且故意宽** |
| **S4** | 课后：峰值力矩↓ · CK↑ · DOMS↑ · RPE↑；CMJ/VE/VO₂/La/HR **无差** | CONFORM | PMID 35976540（13 篇 meta） | 论文只给 p 值 ⇒ 「有差」阈值 **5%** 是**我定的**；量级=ASSUME |
| **S5** | 容量对**两者**都单调↑；力量**递减更明显**；频率只对力量有效 | CONFORM | PMID 41343037（67 篇 / 2058 人） | 论文只给后验概率 100%/<100% ⇒ 序 + 曲率**我定的** |
| **S6** | 过度使用伤↓、**急性伤无差**；负荷突增 1.5× 风险↑ | **REPRO** | PMID 40937763（Naderi 2026, n=264, 39 周） | 过度使用用**重算**的 4.04/7.61=0.531；急性用 [0.85,1.10]（**我定的**）；τ 下界是**导出量** |
| **S7** | Nordic → 腘绳伤 **RR 0.49** | **REPRO** | PMID 30808663（van Dyk 2019, 8459 人） | **就是论文的 95% CI 0.32-0.74**，⛔ 没自造带子 |
| **S8** | 同时训练 → 力量增益被削 25-29%，**有氧能力不动** | CONFORM | PMID 27857692 + PMID 18460997 | 削幅用论文的 +38.5/28.7/27.5 反算；**有氧不动是结构断言** |
| **S9** | 力量改善 RE 的**耐久性**（90 min 内越跑越省） | CONFORM | PMID 40016936（Zanini 2025 RCT, n=28） | 耐久项带子 **[0.010, 0.040] 我定的**；⚠ 与论文标题数字**不可直接比** |
| **S10** | **模型对不上**：核心练 8 周 → 论文 RE 4.58%，模型 0.25% | CONFORM | PMID 30849105（Hung 2019）+ PMID 40937763 | 差带子 [3pp, 10pp] **我定的**；⭐ 这是**反静默调参闸**，不是成功声明 |

**层级统计**（诚实口径）：**REPRO 3 条**（S2/S6/S7）· **CONFORM 6 条** · **CALIB 1 条**（S1）。
另有 **S8 第 1 腿**与 **S6 第 5 腿**是各自被解出来的 ⇒ 内部算 **CALIB 腿 3 个**。
GOAL §2 的 S1 要求「复现 ≥5 条已发表定量事实」，本件交了 **10 条（每条带容差 + 一手来源）**，
其中**完全没用过的独立面 3 条**——**这个区分我写在表里，⛔ 不靠 reader 猜**。

---

## 6. 溯源（每条常数标注来源）

`model_strength.py` 的 `SParams` 每条常量带一个标签，逐字三类：

| 标签 | 含义 | 本件有几条 |
|---|---|---|
| `SRC(x)` | 从来源取的值 | `w_vol`/`w_freq`（PMID 41343037）· `tau1`/`tau2`（A3 `Params`，⛔ 不另造）· `MODE_GAIN` 的**序**（PMID 40991853，重算 1 : 0.43 : 0.12）· `W_RE` 的**序**（PMID 36518102）· `tau_fat_week`（PMID 42757036，⚠ **跨人群外推**，见下）· `rbe_max`（McHugh 2003，**未在本机复核**，见 §9-③） |
| `CALIB` | **解出来**的常数（必须披露，⛔ 不算复现） | `k_adapt=0.100600` · `eps_re=22.7602` · `risk_exp=1.40` · `k_int_ae=0.418708` · `struct_tau_wk=100` |
| `ASSUME` | 无来源的显式建模假设 | 其余全部（含 §3 的急性映射常数 `pt_max`/`k_ck`/`k_doms`…），**以及所有 `SRC` 常数的【数值】**——只有它们的**序**有来源 |

⭐ **三条 `SRC` 是 2026-10-16 当场按 PMID 取回、逐字落进 `lit/QUOTES.md` 的**（36518102 · 40991853 · 42757036）。
取回后**订正了两处措辞**：① `MODE_GAIN` 那篇的 0.42 是**等速向心**（不是泛指向心）；
② `tau_fat_week` 那篇是**足球比赛后的恢复时程**（U20 球员），⛔ **不是**跑步者的一次力量课 ——
我把它标成 `SRC(extrapolated)` 并把这条跨人群缺口写在 `SParams` 的**行内注释**里。

⭐ **只解了两个常数在 Støren 上**（`k_adapt`, `eps_re`），另外两个各有锚点：
`k_int_ae` 解在 PMID 27857692，`risk_exp` 解在 Gabbett 的负荷突增锚点。
**事实集是围绕"承重腿尽量在样本外"设计的**——S2/S6/S7 三条都**没有**用任何常数去凑。

### 6.1 通路状态（**本行自带的日期：2026-10-16**）

| 通路 | 状态 | 证据 |
|---|---|---|
| **Europe PMC REST**（`https://www.ebi.ac.uk/europepmc/webservices/rest`） | ✅ **今天可用** | 2026-10-16 13:17 实测 `Q_RE_META` → `hitCount=11`，见 `lit_fetch.py` 头部 |
| `pubmed.ncbi.nlm.nih.gov` 直连 / wigolo 检索池 | ⚠ A3 于 2026-10-14 报**失效** | ⛔ **本件未复核该通路**（我用的是另一条）。⚠ **未复核 ≠ 不存在** |
| 逐字引文 | ✅ 落盘 | `lit/QUOTES.md`（22.9 KB / 16 个 `###` 块 = 12 篇 + 4 条 Achilles 检索；每篇含标题/摘要原文） |

⭐ **Naderi 那篇是 2026-10-16 按 DOI 重新取回后才进事实表的**——因为它的数**原先不在**已缓存的证据文件里，
按准则 02/08 ⛔ 不许转述一个我拿不出出处的数。

---

## 7. 每条对应**禁止什么 / 强制作出什么可测差别**（GOAL §6 R2）

| 对应 | ⛔ 它禁止什么 | ✅ 它强制的可测差别 | 喂靶证明 |
|---|---|---|---|
| 力量课 → **不是**有氧刺激 | 禁止把一次力量课换算成有氧 AU 塞进 impulse-response | 开这个坏输入 ⇒ `vo2max_vs_endurance_only` 从 0 跳到 **0.0792** | S8 坏输入①（红） |
| 部位向量（8 维） | 禁止把腘绳课的收益记到跟腱上 | 把单动作课记成全身课 ⇒ 跟腱 RR 从 **1.000 → 0.472** | S7 坏输入①（红） |
| 收缩模式**不在容量里** | 禁止用"多做几组"冒充"离心/超等长" | 抹平模式序 ⇒ 模式比从 **1.182 → 1.077** 跌破下界 | S3 坏输入①（红） |
| 强度**不在容量里** | 禁止用低负荷大容量冒充 ≥90% 1RM（两臂**周容量已配平**） | 抹掉强度指数 ⇒ 强度比从 **1.131 → 1.000** | S3 坏输入②（红） |
| 力量**曲线是弯的** | 禁止把剂量-响应做成线性的（线性会让"容量翻倍=收益翻倍"） | 容量半衰常数拉大 ⇒ 曲率从 **0.578 → 1.784** | S5 坏输入①（红） |
| **两条损伤时钟** | 禁止让肌肉适应速度 = 组织适应速度（否则急性伤也必然下降——而数据说没有） | τ 从 100 → 11 周 ⇒ `acute_rr` 从 **0.936 → 0.815** 跌破下界 | S6 坏输入①（红） |
| **疲劳池共享** | 禁止给干扰加一条与有氧强度挂钩的自由项 | 让强度做中介 ⇒ HIT/MICT 削幅差从 **0 → 0.321** | S8 坏输入②（红） |
| **耐久性通道存在** | 禁止让力量收益在 90 min 里**是常数**（那样"耐久性"就是空话） | 关掉耐久系数 ⇒ 0→90 min 的改善增量从 **+0.0227 → 0** | S9 坏输入①（红） |
| 反静默调参（S10） | 禁止把核心权重从 0.08 调到能对上为止 | 调到 0.60 ⇒ 差从 **+4.33pp → −6.16pp**（overshoot，也红） | S10 坏输入①（红） |

---

## 8. 具名坏输入总表（准则 10：每一条事实都必须**能被喂红**）

`run_strength.py --selftest` 逐条跑，**34 条全部 RED**（⚠ 补过一圈：原 19 条只把 40 条腿里的 **22 条**
推出带外，还有 18 条从没被喂过靶，见 §8.1.1）：
`facts_strength.py:BAD_INPUTS` 是唯一来源。⭐ 自证是**双向**的：喂完 34 条坏输入之后
**再跑一次好配置**（STAGE 3），证明好样本**仍然绿**（⛔ 不是「只喂了坏的一半」）。

| 事实 | 坏输入（全部已实测变红） | 条数 |
|---|---|---|
| S1 | `k_adapt` 减半 · `eps_re` 归零 · RFD 天花板压到 0.05 | 3 |
| S2 | 传递**关**（eps_re=0，下边界）· 传递**加倍**（eps_re=45，上边界）——**双向夹逼** | 2 |
| S3 | 抹平收缩模式 · 抹掉强度指数 · `max_gain`=0.05（6 周就撞顶） | 3 |
| S4 | 强行让力量课**急性改善** RE · 删掉损伤通路 · 峰扭矩效应抹掉 · RPE 效应抹掉 · 去掉 PAP · 通气天花板荒谬 · 心率天花板荒谬 · 打开乳酸通道 | 8 |
| S5 | 力量**永不饱和** · 频率被忽略 · 容量响应压平（`v_exp=0`）· 肥大变得吃频率（`fault_hyp_freq`） | 4 |
| S6 | 组织**和肌肉一样快** · 风险指数 4.0 · 负载分布放到极宽（`load_cv=3`）· 风险指数压平 | 4 |
| S7 | 单动作课记成**全身课** · 完全没有力量适应（`k_adapt=0`） | 2 |
| S8 | 力量**记成有氧 AU** · 有氧**强度**做中介 · 干扰效应直接删掉（`k_int_ae=0`） | 3 |
| S9 | 耐久通道关掉 · 完全没有力量适应 · RE 权重去归一化（`w_re_core=0`） | 3 |
| S10 | 核心权重调到能对上 · 负载分布放到极宽 | 2 |
| | | **34** |

⭐ 每条事实**同时**有一条 **no-op 输入**（`facts_strength.py:NOOP_INPUTS`）：把一个**通路外**的
参数乘 3，要求 `sim` **逐位不变**。S1–S5、S8、S9 用 `risk_exp`（只在损伤通路里）；S6、S7 用 `eps_re`
（只在 RE 通路里）；S10 用 `pt_max`（只在急性通路里）。

⚠ **「保持不变」必须先证明它有非平凡性**（2026-10-16 补）：一个扰动若在**全模型里哪儿都不动**，
那它的「绿」是**先验保证**的，什么也没证明。所以每条 no-op 现在**另记一个 witness** ——
**同一个扰动**在**别的**事实上的位移动：S1–S5/S8 的 `risk_exp×3` 会动 **S10/S6/S7**；S6/S7 的
`eps_re×3` 会动 **S1/S10/S2/S9**；S10 的 `pt_max×3` 会动 **S4**。字段 `noop_witness_count: 10/10`，
**witness 为空 ⇒ rc=1**（`feed-guard` 的 (d) 就是拿 `risk_exp=("x",1.0)` 这个**真·空转**样本喂的）。

⚠ **一条实测边界，我把它写下来**：S3 的 `mode_flat` 坏输入**单独**不足以掀翻"重负荷>超等长"——
因为两条臂的 `p_1RM`（0.85 vs 0.5）本来就不同。所以 S3 的**模式腿被我改成同负荷配平**
（都是 0.80、4×4），坏输入才干净地把它从 1.182 打到 1.077。**⛔ 如果我没做这一步，
那条腿的"红"会来自别的变量**（准则：喂靶先红的那条不一定是你要证的那条）。

---

## 8.1 负控三件套：每条判据必须**两个方向**都自证（2026-10-16 团队负责人加派）

**规则**：① 坏输入下**必须红**（证明这条判据**可能为假**）；② **no-op 输入**下**必须逐位不变**
（证明它⛔ **不是恒红** —— 一条恒红的事实同样没有区分力）。

| 段 | 输入类 | 断言 | 为什么需要 |
|---|---|---|---|
| STAGE 2 | 具名**坏输入**（在该事实**通路上**的参数上） | 必须 RED | 判据能失败 |
| STAGE 2b | 具名 **no-op**（在**通路外**的参数上） | `sim` 字典**逐位相同**、状态相同 **且该扰动在别处真的有位移（witness）** | 判据不白红；⛔ 防「空转扰动」的假绿 |
| STAGE 2c | **尺度输入**（乘 10 / 除 10 一个**量级常数**） | ⛔ 不作成败断言，**只记录**每条腿动没动 | 见类② |
| STAGE 4 | —— | 逐腿打 `reddened: true/false`、`scale_moved: true/false` | 落成**字段** |

### 8.1.1 ⚠ 我实测发现的缺口（⛔ 先写下来，这个数很难看）

加派前我的说法是「19 条坏输入全红」——**这个说法在腿的粒度上是虚的**。实测（`--coverage` 前身）：

```
按【事实】数：10/10 事实能被喂红    ← 我原先报的就是这一层
按【腿】数  ：40 条腿里只有 22 条曾被任何具名坏输入推出带外   ← 少报了 18 条
```

（⚠ 这个 22 是**复算出来的**，不是我记的：把 `BAD_INPUTS` 回退到加派前的 19 条原样重跑一遍，
逐事实数被推出带外的腿。分项 S1 3/3 · S2 2/2 · S3 3/3 · S4 3/9 · S5 3/7 · S6 2/5 · S7 1/2 ·
S8 2/3 · S9 2/4 · S10 1/2 = 22/40。⚠ 我第一版 README 把这个数写成「7」，是**手抄错**，
准则 02：引用自己的数字也要当场复算。）

也就是说：**原来 19 条坏输入只证明了「10 个事实会红」，没有证明「40 条判据都可能为假」**。
最典型的是 S4：9 条腿里 `peak_torque`/`rpe`/`cmj`/`ve`/`lactate`/`hr` 六条**从来没被喂过靶**。

### 8.1.2 补法

- **加 15 条具名坏输入**（19 → **34**）：S4 加 6（`pt_max=0.5`·`rpe_k=0`·`pap_frac=0`·`ve_max=50`·`hr_max=20`·
  `fault_acute_lactate=0.5`）· S5 加 2（`v_exp=0`·`fault_hyp_freq=3`）· S6 加 2（`load_cv=3`·`risk_exp=0.2`）·
  S7 加 1（`k_adapt=0`）· S8 加 1（`k_int_ae=0`）· S9 加 2（`k_adapt=0`·`w_re_core=0`）· S10 加 1（`load_cv=3`）。
- **加 2 个故障旋钮**（改的是我自己的 `model_strength.py`，**默认值下行为逐位不变**，见 §1.1 默认跑的输出与加派前一致）：
  - `SParams.fault_hyp_freq`（默认 0）—— 因为 `stim_hyp` 里**根本没有** `f_freq` 项，S5 的
    「肥大不吃频率」是一条**构造上的重述**，**没有旋钮就结构上不可能被喂红**。
  - `acute_response(fault_acute_lactate)`（默认 0）—— 因为 `lactate_pct` 原来**硬编码 0.0**，同上。
- ⚠ **这两条是「恒真的判据」的实例**（团队负责人点名的类①）：它们原本把**模型自己的构造**
  当成了一条可测主张。**修法⛔ 不是删掉它**，是给它一个**能改形状的旋钮**，让它重新变成判据。

### 8.1.3 结果（原样，见 §1.1）

```
  facts_registered=10 (floor 10)
  bad_input_count=34  reddened_count=34/34
  noop_count=10       noop_identical_count=10/10   noop_witness_count=10/10
  legs_total=40       legs_reddened=40      legs_reddened_false=0
```

⭐ `reddened: false` 的腿**本件现为 0 条**；但这个字段**每次都会打出来**，且如果将来掉出覆盖，
它会**单独列出**并⛔ **不计入通过的腿**（`--coverage` 与 `--selftest` 都打）。
**⛔ 不许把 `reddened: false` 写成 PASS。**

### 8.1.4 类②：**尺度不变**的判据——它们的证伪者必须改**形状**，⛔ 不是改尺度

`--selftest` 的 STAGE 4 打出每条腿的 `scale_moved`。40 条腿里 **8 条 `scale_moved: false`**，
逐条给出理由（**没有一条是隐藏的形状依赖**）：

| 腿 | 为什么尺度不动它 | 它的证伪者（改**形状**） |
|---|---|---|
| S4 `vo2_abs_pct`(0.4) · `lactate_abs_pct`(0) | 结构零：模型**写死**「一次力量课不碰有氧通道」 | `fault_acute_re_gain` / `fault_acute_lactate` |
| S5 `freq_effect_hypertrophy_rel`(0) | 构造上 `stim_hyp` **没有** `f_freq` 项 | `fault_hyp_freq` |
| S6 `load_spike_rr_at_1.5x` | ⭐ **纯比值**（1.5×负载的RR ÷ 1×负载的RR）—— 按定义对整体尺度不变 | `risk_exp`（改尾部**形状**） |
| S7 `achilles_rr_untrained_site`(1.000) | 未训练位点的比值恒 1，**不是量级** | 训练到该位点（`fault_train_all_groups`） |
| S8 `vo2max_vs_endurance_only_abs`(0) · `HIT_vs_MICT_attenuation_gap`(0) | 结构零 | `fault_str_as_aerobic_au` / `fault_intensity_exponent` |
| S9 `control_abs_improvement_90`(0) | 未训练对照**按构造**为 0（权重已归一化时） | `w_re_core` 去归一化 |

⭐ S6 那条是**教科书式的类②**：它是一条**比值**断言，任何「乘 10 / 除 10」的坏输入都推不动它，
而 `risk_exp=4.0`（**改尾部形状**）能把它从 3.578 推到 10.679。

### 8.2 ⭐ 这套负控机制**自己**的喂靶（`--feed-guard`）

准则 10 的判据也适用于**刚写的这道闸**：一个**永远不会红**的负控机制毫无价值。所以
`run_strength.py --feed-guard` **拿已知坏样本喂它自己**，并断言**真的那个出口**——`selftest` 的 `rc`——

| 喂的东西 | 期望 | 实测 |
|---|---|---|
| (0) **不注入**（对照组） | rc=0 | **rc=0** ✓ |
| (a) 一条「具名坏输入」其实是 **no-op** | rc=1 | **rc=1** ✓ |
| (b) 一条「no-op」其实**在通路上** | rc=1 | **rc=1** ✓ |
| (c) 某条事实**没有**具名坏输入 | rc=1 | **rc=1** ✓ |
| (d) 一条「no-op」的扰动**哪儿都不动**（`risk_exp=("x",1.0)`） | rc=1 | **rc=1** ✓ |
| (e) 一条事实被**静默移出注册**（`FACTS` 9 < floor 10） | rc=2 | **rc=2** ✓ |

⭐ (0) 是**必须**的：没有它，(a)(b)(c)(d)(e) 五个红也可能来自「这条 rc 恒为 1」——那就什么都没证明。
⚠ (d) 是后补的：没有它，「witness 为空 ⇒ rc=1」这条新判据**从没被喂过靶**（准则 10）。
⚠ (e) 喂的是**这一条判据自己**：它**同时** `pop` 掉 `FACTS` 与派生的 `FACT_IDS`，好让套件**照常跑完**
（只 pop `FACTS` 会让 `FACT_IDS` 越界 → **以「崩了」而非「跌破地板」红** ⇒ 那个样本就证明不了地板这条）。
其余全绿、只有地板这一个量变了 ⇒ rc=2 **可归因到地板本身**（⭐「喂靶先红的那条不一定是你要证的那条」）。

### 8.3 `--tautology`：类①的**可跑**扫描

逐条腿枚举**全部 49 个 SParams 字段**（各取 0、×100、×0.001）+ 3 个 kwarg 旋钮，问
「**有没有任何一个参数能把它推出带外**」。答不出的腿就是「X 和自己构造的比」——**不是判据**。

```
  legs_total                          : 40
  legs_unmovable_by_any_param         : 0
rc=0  every leg is movable by at least one parameter -- no leg is a restatement of its own construction
```

⚠ 这条扫描与 `reddened` 字段是**两把不同的尺子**，两把都要过：
`reddened:false` + **可动** ⇒ 不是恒真，而是**具名坏输入覆盖不足**（补一条坏输入即可）；
`reddened:false` + **不可动** ⇒ 真·恒真（本件为 0 条）。

⭐ **判据口径（一句话）：**「一条腿被某参数推出带外」= 存在某个**单参数取值**，使该腿的 `sim` 值
**掉出这条腿【自己声明的那条容差带】** —— 带就是事实自带的 `FactResult.tol[leg]`（形如 `"[lo,hi]"`），
**⛔ 不是构造器的带、⛔ 不是我另设的阈值**；它与 `PASS/FAIL` 用的是**同一字段**（`facts_strength.py:legs_out_of_band`）。
该带**与参数无关**（实测：S2 在 `eps_re=45` 扰动下 `tol` 逐位不变）⇒ 每一次扰动实验比的都是**同一条固定的带**。
`movable` = 全部 (参数 × 取值) 扫描上的**并集**：只要**有一个**取值能把它打出去，这条腿就不是恒真。

### 8.4 ⭐ 事实条数的**地板**：`FACTS_FLOOR = 10`（2026-10-16 补）

**病灶（很窄，就一句）**：本件所有汇总打的都是 `n/N`，而 **`N` 是 `len(F.FACTS)`（相对量）**。
⇒ 若某条事实被**条件性注册**（例：`FACTS = [...] + ([s11] if COND else [])`）静默拿掉，
**分母跟着分子一起缩** ⇒ 它会打 `9/9 PASS` 并**全绿**，而**没有任何断言看得见**。

**补法**（照同批 `ext/medicine/run_medicine.py:50` 的形状）：

| 项 | 值 |
|---|---|
| 常量 | `run_strength.py` 顶层 `FACTS_FLOOR = 10`（= **当前实测条数**，`S1..S10`） |
| 唯一生产者 | `facts_registered()` → `(n, floor, breached)` —— `summarize` / `selftest` / `coverage_only` / 打印字段**全部**走它（准则 32：量到的那个数就是写下的那个数） |
| 打印 | 默认模式 `facts registered: 10  (design floor 10)`；`--coverage`/`--selftest` 打 `facts_registered : 10  (design floor 10)`，跌破时该行尾随 `!! BELOW FLOOR` |
| 报红 | `_floor_breach_rc()` → **rc=2**（`registered facts N < design floor M ... it did NOT run; 'did not run' is NOT 'passed'`） |

**为什么用固定地板**：事实条数是**设计量**（⛔ 不是随工作向下漂的「未收口/待办」数）⇒ 固定下界安全。
⚠ 反过来：**随工作向下漂的量 ⛔ 不许放固定地板**（那会变成定时炸弹）。

**⚠ 这条地板**只**覆盖「条件性静默移除」，边界写清**：
- **构造失败**（拿不到 `FACTS`）会**抛** ⇒ 走 `rc=2`（顶层接住）—— 那条路本来就红，⛔ 不是这条地板管的；
- **只 `pop` `FACTS` 而派生列表 `FACT_IDS` 没跟着缩** ⇒ `IndexError` ⇒ 也 rc=2，但那是**崩了**、⛔ **不是**地板判的
  （实测：`facts_strength.py:501 FACTS[idx]` 越界）。⇒ **两种红的理由不同**，⛔ 别把「崩了」当「地板生效」。

**两个方向都实测过**（原样，非转述）：

| 喂的东西 | 默认 `summarize` | `--coverage` | `--selftest` |
|---|---|---|---|
| **好样本**（`len(FACTS)==10`） | rc=0 | rc=0 | rc=0 |
| **坏样本**：注册缩到 9 | **rc=2** ✓ | **rc=2** ✓ | **rc=2** ✓ |
| 继续缩到 7 / 3 | — | **rc=2** ✓ | — |
| **no-op**：把同一条列表原样重注册 | — | **rc=0** ✓ | — |

⇒ 三条报红通路**都不是恒真**（在 9/7/3 三个尺寸上都红），而同一条判据对**等价的输入**（原样重注册）
**保持绿** ⇒ 它红的是「条数掉了」这件事，⛔ 不是「跑过这段代码」。
⭐ 独立性：地板**与 `--facts S3,S7` 子集运行正交** —— 它读的是 `len(F.FACTS)`（全量注册），
⛔ 不是 `len(results)`（子集），所以调试子集**不会**被地板误杀。

---

## 9. ⛔ 未核 与按 S3 收线的条目（含**复活条件**）

| # | 条目 | 状态 | 复活条件 |
|---|---|---|---|
| ① | **跟腱侧**的位点特异性预防锚点（离心练 → 跟腱伤率↓ 的 RCT/meta） | **未核** | 检索返回的 4 篇全是**机制/影像**研究（`lit/QUOTES.md` 末尾），⛔ **没有一篇是发生率终点**。⚠ **「没搜到」⛔ 不等于「没有文献」**——它只说明**我这条通路没取到**。要求：一次**换词的通路**（Achilles tendinopathy prevention RCT incidence） |
| ② | 肌腱与骨**分开**建模 | **收线** | 本件把两者并成**一条** `tissue`。理由：没有把 `ADAPT_tendon` 与 `ADAPT_bone` 分开标定的数据。复活条件 = 拿到同时测肌腱刚度与骨密度的纵向训练研究 |
| ③ | McHugh 重复回合效应的**量级** | **未核（SRC 但未在本机复核）** | `rbe_max=0.50` 标着 `SRC(McHugh 2003)`，而**我没在本机取回它** ⇒ 它是**转述**，按准则 08 记为未核。要求：取回 McHugh 2003 或任一 RBE meta 的效应量 |
| ④ | 绝对载荷（kg） | **收线** | 模型全程用**相对量**（比值 / 相对容量），⛔ 说不出「多少 kg」⇒ 与 A2 的 `F_1RM`(kg) / `VL_str`(kg) **未接**。复活条件 = 补 8 个部位的基线 1RM（kg）表 |
| ⑤ | **力量耐力** | **收线（S3）** | A2 表里没有这个量，本模型也**没有**给它状态量 ⇒ 只列名、**不出数**。复活条件 = 定义其状态量 + 单位 + 协议（如「70% 1RM 至力竭的重复数」）并给出**独立于最大力量**的动力学 |
| ⑥ | 最大输出功率 `P_max_neu` | **未接线** | A2 有该符号，本模型⛔ **未消费**。复活条件 = 引入跳跃测力台的功率-速度剖面并在 `S[g]` 上接一条功率通道 |
| ⑦ | S9 与论文标题数字**直接对比** | **不可比** | Zanini 未报**新鲜态**的 RE 变化 ⇒ 它的 90 min 数**无法分解**成"新鲜增益 vs 耐久增益"。本件**只测耐久项**并写明 |
| ⑧ | Naderi 摘要里的「**54%**」 | **不可复现** | 按它自己的率（4.04/7.61）重算是 **47%**；两个率对**都是 47%**。本件用**重算的 0.531**，并把 54% 记为**从摘要推不出来** |

⚠ **一条我没做、但记下来的事**：S7 的喂靶显示，坏输入把跟腱腿掀翻之后**腘绳 RR 完全没变**
（0.47167 → 0.47167）。**这说明**：本模型的"NHE 减半腘绳伤"是由**剂量**（周容量 × 质量）驱动的，
**⛔ 不是**由「这个动作叫 Nordic」驱动的。**诚实措辞**：模型能说「2 次/周 × 3 组 × 9 次的**离心腘绳**块
把腘绳伤率减半」，**⛔ 不能说**「Nordic 这个动作有特殊疗效」。

---

## 10. 已知局限（⛔ 不藏在正文里）

1. **`damage`/`rbe`/`fat`/`tissue` 都是未标定 AU**（A2 §9 逐字禁令）⇒ 只进模型内部；跨到已发表数上的
   一律是**比值或时间**，AU 尺度约掉。唯一例外 S4 的量级腿已标出（§3.3）。
2. **S3 的"模式腿"不是纯模式效应**：`CON` 与 `PLYO` 练的**部位集合不同**（前者 HIP_EXT+QUAD，后者
   SOL+GAST+FOOT+QUAD）。已发表比的就是**两种教学法**，所以这是忠于来源的；但它**不是**一个
   干净的"收缩模式"实验。**写在 `facts_strength.py` 头部**，⛔ 不让 reader 误读。
3. **RE→成绩的链是 A3 的 Daniels 方程**，我把 RE 折成等效 VDOT（÷(1−dRE)）。这会**放大** RE 的成绩效应
   （5.02% → 全马 −8.1 min）。⚠ A3 的 Daniels 曲线在**短时**区间会给出 `pct_max > 1`（A3 已证）⇒
   本件**只用它设计好的马拉松区间**。
4. **DAMA 的边界**：模型只有**过度使用**与**急性**两条通道；⛔ 没有直接创伤（踩坑、被撞）。
5. `W_RE`（部位→RE 的权重）的**序**有来源，且该来源今天复核过：PMID 36518102（Front Physiol 2022，
   13 篇 / 272 人）——腿刚度 r = **−0.568**（95% CI −0.723~−0.357）· 垂直刚度 **−0.520**（−0.635~−0.384）·
   膝 **−0.290**（−0.508~−0.037）。但**具体数值是 ASSUME**：`W_RE` 的 8 个数不是从这些 r 推的。
   **S10 就是量它对不对得上的那道闸**。
6. **`tau_fat_week` 是跨人群外推**：来源（PMID 42757036）测的是 U20 足球员**比赛后**的离心腘绳力量恢复
   （24 h −16% / 48 h −13% / 72 h −8%，MDC 15.9%），⛔ 不是跑步者**力量课后**的时程。
   它只决定 `fat` 的衰减速度，⛔ 不参与任何事实的承重腿（S4 用的是**单课**值，不是稳态）。
7. ⚠ **结构通道（`tissue`）不吃剂量**（2026-10-16 读 `simulate` 时发现，写下来）：`tis` 每周边际
   `= (struct_max − tis) * (1 − exp(−1/struct_tau_wk))`，**里面没有 `on`、没有 `vol_wk`、没有 `q`**。
   ⇒ 它只随**周数**走，⛔ 与练什么、练多少**无关**。后果：S6/S7 的**急性**通道只由周数驱动。
   ⚠ 这**不是**我这次发现的 bug，是模型的既有设计；但它是**未核**的——真实肌腱适应**应当**吃负荷。
   复活条件：给 `tis` 加一个剂量项，并检查 S6 的 `struct_tau_lower_bound_wk`（现 90.0 wk）是否仍在 [40,400]。
8. ⚠ **两个故障旋钮是本次加的**（`fault_hyp_freq`、`acute_response(fault_acute_lactate)`），默认值下
   **行为逐位不变**（§1.1 默认跑与加派前一致）。它们存在**只为**让两条原本**恒真**的腿重新可被喂红（§8.1.2）。
   ⇒ ⛔ 别把它们当成模型的一部分读；它们是**负控的探针**。
   ⛔⛔ **这两条旋钮【不得进任何官方入口】** —— 它们**不是**可调参数、**不是**设计口径。理由：它们**只**
   服务于「让一条判据可被喂红」；一旦它们能被外部设值，就又变成「事后挑口径」的入口（本仓明令禁止）。
   ⚠ **一句实话：这条禁令目前是「规矩」，⛔ 不是「结构性保证」**（2026-10-16 实测查过，准则 08）：
   `fault_hyp_freq` **就是** `SParams` 的一个字段（`in SParams.__dataclass_fields__ == True`），而
   `simulate(prog, p)` 的 `p` **正是** `SParams` ⇒ 调用方**在类型上确实可以把** `SParams(fault_hyp_freq=3.0)`
   传进官方入口。`Program.heavy/multicomponent` 的签名里没有它 ✓，但那条路堵不住上面的。⇒ 现状 = **可达但禁用**；
   ⛔ 我没有加闸去堵它（本任务 ⛔ 不新增守卫/改机制）。要真堵，需一道拒绝夹带的入口检查 —— 那是**新机制**，
   **本件不做**，留给有权限的线。

---

## 11. 与 GOAL 停止条件的关系

- **S1（复现 ≥5 条已发表定量事实）**：本件交 **10 条**，每条带容差 + 一手 PMID；其中 **3 条属 REPRO**
  （没用过任何常数去凑）。⚠ 我不把 CALIB 那条算进"复现"。
- **S2（≥1 条对 LLM 训练可测的预测）**：⛔ **本件不产出**——那是 A5 的事。本件只交**可计算量**。
- **S3（只能产出比喻 ⇒ 收线）**：本件**有一条**按 S3 老实收线（力量耐力，§9-⑤）。§9 另外 8 条的
  状态是**逐条分开写的**，⛔ 不合并成一个数：**未核 2**（§9-①③）· **收线（非 S3，结构简化）2**（§9-②④）·
  **未接线 1**（§9-⑥）· **不可比 1**（§9-⑦）· **不可复现 1**（§9-⑧）。⛔ 我没有把它们写成"成果"
  （⚠ 第一版这里写成"另有 3 条标未核"，与 §9 表对不上，已按表复算订正）。
- **S4（GPU）**：本件 **⛔ 不占 GPU、不起任何训练**，全程纯 CPU 算术。
