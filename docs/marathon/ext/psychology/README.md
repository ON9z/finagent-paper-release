# A11 · 心理面（`docs/marathon/ext/psychology/`）

> 建目录时刻：**2026-10-16 13:56**（从 `date` 读，⛔ 非手写）。
> 归属：本目录 = D10 心理面的**唯一**写入面。⛔ 本目录**没有**改动 `docs/marathon/sim/**`（属 A3）、
> ⛔ 没有改动 A2/A4/A5，⛔ 没有改动 `ext/recovery/**`。

## 0. 这一份在做什么

审计件 `docs/marathon/A2-DOMAINS-AUDIT-20261016.md` 判：**D10 心理面在 A2 里完全缺失**
（§1 的 F6，§2 的 D10 行）。用户逐字点名的域：「动机、目标设定、自我效能、心理技能
（意象/自我对话/放松）、比赛焦虑、疼痛耐受/忍耐、正念、依从性」。

「动机强」「焦虑太高」这类话**算不出数**。故本目录把每条心理干预写成

> **作用在 A3 状态向量上的一个算子** `x_t = F(x_{t-1}, w_t; θ(d))`，
> `θ` = 被**剂量 d** 改变的那个参数；且**唯一**的机制通路是**知觉努力（RPE）**。

三条**动力学**落点（任务点名要求，逐条有落点）：

| 落点 | 住哪 | 断言 |
|---|---|---|
| **A4 L5（MDP：动机 = 奖励）** | `model_psychology.py` §8 + 事实 **P14** | 中间目标奖励**不是势函数** ⇒ 按 Ng 1999 定理**必然移动**最优策略（数值复核 `moved=278`，方向不慢，且只动 `i <= max(k)-1`） |
| **A4 L8（个体化先验）** | `check_operator_laws` L13/L14 | 闭式收缩因子 `n/(n+σ²/τ²)` 与**数值**层次后验逐位相等；三条极限（n=0→0 / n→∞→1 / τ²→∞→1） |
| **A4 L10（停时）** | 事实 **P19** | 努力耐受限是**整日清零**的状态依赖截断（⛔ 不是削顶）：上限越低被清零的天数严格越多（参考点 144/196 天） |

**本目录遵守的硬约束**：⛔ 不占 GPU / 不起训练 · ⛔ 不碰冻结件 · ⛔ 不写生产库 ·
⛔ 不提交 git · ⛔ **不新增守卫/钩子/告警** · ⛔ 不改机制/权限/schema · ⛔ 只写本目录。

**「代码纯 ASCII」的落实口径**（⭐ 与模板的冲突必须挑明）：本包与范本
`ext/recovery/*.py` **同形**，而范本的注释/文档串/人读输出**是中文**。
故本包的口径 = **机器面纯 ASCII**（标识符 · dataclass 字段名 · 字典键 · 状态值 ·
DoseResponse 键 · VOCAB 符号名 · `kind` 四值），注释/文档串/人读输出与范本一致用中文。
实测见 §7 的 ASCII/控制字节检查（`non_ascii_identifiers=0` `ctrl_bytes=0`）。

---

## 1. 名字普查（准则 24：进任何域之前先**列出它的名字**）

`PSY_VOCAB` = **75** 条，**9** 组。⛔ 这张表是**先列出来的清单**，不是 grep 搜出来的
（grep 只在你猜对了词时有效；搜不到会被读成「不存在」）。

`kind` 四值：`CTRL` 控制量（教练/运动员能在**事前**下决定 —— A2 `:144` 逐字判据）·
`OBS` 观测量（只能测）· `STATE` 状态量 · `DERIV` 派生量。
`proxy_of` 非空 ⇒ 它是**代理量**，**必须**给 `err_mode`（说明它往哪个方向骗你）。
实测分类：`CTRL 43 · OBS 23 · STATE 4 · DERIV 5`；其中 **23 条是代理量，23/23 都写了 err_mode**。

`VOCAB_REQUIRED_GROUPS` = 用户点名的 **9** 个词，**逐个**必须是自己的一个 group
（⛔ 不是「有一个叫心理的组就算覆盖」）：

| 组（= 点名要求的域名词） | n | 控制量（CTRL） | 观测量 / 状态 / 派生 |
|---|---|---|---|
| 心理技能 | 12 | `PSY_skill` · `n_psy_ses` · `t_psy_ses` · `PSY_when` · `PSY_comb` · `IMAG_view` · `IMAG_speed` · `IMAG_script` · `ST_type` · `ST_n` · `REL_type` · `t_relax` | — |
| 比赛焦虑 | 11 | `ANX_target` · `ANX_reapp` · `ANX_taper` | `CSAI2_cog`/`CSAI2_som`/`CSAI2_sc`(9-36) · `POMS_ten`/`POMS_vig`/`POMS_fat` · `DASS21_anx` · `ANX_state` |
| 动机 | 10 | `MOT_type` · `MOT_int` · `REW_struct` · `REW_c` · `REW_period` · `REW_deadline` · `AUT_support` | `BRSQ` · `SMS` · `MOT_state` |
| 目标设定 | 9 | `GOAL_type` · `GOAL_n` · `GOAL_diff` · `GOAL_prox` · `GOAL_spec` · `GOAL_fb` · `GOAL_src` · `GOAL_written` | `GAQ` |
| 疼痛耐受 | 9 | `PAIN_attn` · `PAIN_accept` · `NOCICE_alc` | `HPT_seg` · `HPTol_seg` · `CPM` · `PCS` · `FPQ` · `RPE_Borg` |
| 正念 | 7 | `MIND_type` · `n_mind` · `t_mind` · `d_mind` | `FFMQ` · `MAAS` · `MIND_state` |
| 自我效能 | 6 | `SE_src` · `SE_boost` | `GSES` · `SEQ` · `SE_state` · `SE_task_slope` |
| 依从性 | 8 | `ADH_plan` · `LOG_self` · `ADH_support` · `ADH_barrier` | `SES_done` · `DROP_rate` · `TQR` · `ADH_rate` |
| 接口 | 3 | — | `CTL_psy` · `ATL_psy` · `perf_index` |

⭐ **代理量的 err_mode 是本面的主要交付物之一**，因为心理面**全是**自报量表。
三条最贵的：

- `RPE_Borg`（代理 `INTENSITY`）：⭐ **双向脱钩** —— 心理技能可在**代谢不变**下降低 RPE
  ⇒「RPE 降了」既可能是真适应，也可能是重标定；把 RPE 当强度的硬指标会**两个方向都骗你**。
- `SES_done`（代理 `ADH_rate`）：⭐ **单向**高估 —— 自报依从率系统性高于客观记录。
- `CSAI2_cog`（代理 `ANX_state`）：⭐ **非单调** —— 与表现呈个体化倒 U（IZOF），
  同一分值在两个人身上**方向相反**；且该 meta 逐字说预测区间宽。
  量表区间 `9-36` 逐字出自 Sports (Basel) 2026 的 Table A2：「Subscale scores range from 9 to 36.」

---

## 2. 算子（⛔ 不是形容词，是方程 / 单调性约束）

三个算子，每一个都落到 A3 的 `sim/model.py` 上（⛔ 不复制 A3 的方程）：

| 算子 | 作用 | 症状（可观测） |
|---|---|---|
| `op_adherence` (Ω_A) | `w_t -> a·w_t` | CTL/ATL 逐点**等比缩放**（A3 的 `impulse_response` 对 w 线性 ⇒ 这条线性性本身是一条律 L2/L3） |
| `op_ceiling` (Ω_S) | `w_t -> min(w_t, cap)` | 只**削顶**，⛔ 不产生 0；`cap >= max(load)` ⇒ **逐位恒等**（L4） |
| `op_truncate` (Ω_P) | `RPE(w_t) <= cap ? w_t : 0` | **整日清零**，⛔ 不是削顶（L6 双向：削顶的 zeroed==0，截断的 zeroed>0） |

⭐ **RPE 是唯一通路**（不是修辞，是断言 L8 + 事实 P3）：通道关闭时技能效应
**不是变小，是恰好为 0**（`1e-15` 双侧）；而旁路旋钮 `rpe_bypass_gain` 非零时
**必须泄漏** ⇒ 那条事实会红。这直接落在 McCormick 2015 的逐字句上：

> "Interventions that influenced perception of effort consistently affected endurance performance."

**算子律 `check_operator_laws`：18/18 PASS**（L1–L15，含 L10b/L10c/L12b）。
其中 MDP 的两侧**都被测**：势函数塑形下最优策略**逐位不变**（L10 一个 Φ + L10b **另一个无关的 Φ**
+ L10c `Φ+const`），非势函数的检查点奖励**必然移动**（L11 残差 > tol；L12 数值复核）。

---

## 3. 最小有效剂量（分段线性，⛔ 不是 sigmoid）

⛔ 不用 sigmoid：**sigmoid 没有真正的阈值**，故无法回答「低于它无效应」这个问题。
每个剂量-响应都是 `DoseResponse(key, channel, dose_unit, d_min, d_sat, e_max, ...)`，
`d <= d_min ⇒ e == 0`（阈值恒等，L2 逐位复核）、`d >= d_sat ⇒ e == e_max`。
`__post_init__` 自己拒绝 `d_min >= d_sat` 与 `e_max <= 0`（⇒ 非法构造在**构造层**就抛）。

| key | 通道 | 单位 | d_min | d_sat | e_max | 出处标签 |
|---|---|---|---|---|---|---|
| `imagery_gain` | PERF | session | 1 | 8 | **0.431** | **LIT**（IRSEP 2020 合并 d=0.431 [0.298, 0.563]）；剂量轴 PRED |
| `selftalk_gain` | PERF | session | 1 | 8 | 0.30 | PRED（⛔ 未取得独立效应量） |
| `goalset_gain` | PERF | session | 1 | 6 | 0.34 | PRED（IRSEP 2021 逐字说证据 "mixed"） |
| `mindfulness_gain` | PERF | min/session | 10 | 30 | **0.81** | **LIT**（Front Psychol 2026 g=0.81 [0.51, 1.11]）；⭐ **外推**：该结局是 emotion regulation |
| `mentalfatigue_loss` | PERF | min | 15 | 45 | 0.35 | PRED（方向 LIT）`polarity=-1` |
| `verbenc_gain` | PERF | 1 | 0 | 1 | 0.10 | PRED（方向 LIT） |
| `headtohead_gain` | PERF | 1 | 0 | 1 | 0.15 | PRED（方向 LIT；机制归 D11 博弈层） |
| `se_ceiling` | PERF | 1 | 0 | 0.20 | 0.12 | PRED（2026 Beijing 马拉松只给**结构**，n=542，⛔ 无效应量） |

⭐ **参考场景的约定（与 `ext/recovery` 逐字同构）**：`PsyParams` 的默认值 =
**参考场景的剂量**，⛔ 不是「无干预」。一条旋钮的参考值若落在 0，那条事实就**恒真**、
喂不红 ⇒ 凡是被断言方向的旋钮，参考值都必须落在**效应不为零**的那一侧
（`n_psy_ses=6` `mf_pre_min=30` `eff_phi=0.20` `adherence_a=0.75` `rpe_cap=13` `mdp_bonus_c=1.0`）。

---

## 4. 事实表（19 条，每条：容差 + 一手出处 + 具名坏输入）

| id | 断言 | tier | 参考读数 | 容差 | 一手出处 |
|---|---|---|---|---|---|
| P1 | 意象标定锚落在发表 CI 内 | CALIB | 0.30786 | 区间判据 | IRSEP 2020 doi:10.1080/1750984x.2020.1780627 |
| P2 | max 规则合成落在 BF 带内且**低于**中点 | LIMIT | 0.34000 | 带 + 严格不等号 | Sports Med 2017 doi:10.1007/s40279-016-0552-7 逐字 |
| P3 | RPE 是唯一通路 | REPRO | open 0.30786 / shut 0 | 1e-15 双侧 | Sports Med 2015 doi:10.1007/s40279-015-0319-6 逐字 |
| P4 | 三技能：皆正 · 两两不等 · 次可加 | REPRO | comp 0.34 < sum 0.86214 | 1e-12 | 同上（"unclear whether…"） |
| P5 | 心理疲劳方向为负 + 有阈值 | REPRO | 2.83495 < 3.43631 | 严格不等号 + 1e-15 | 同上（"mental fatigue undermines…"） |
| P6 | 口头鼓励/头对头：正且**不同** | CONFORM | ve 0.10 / h2h 0.15 | 两向皆 >0 且不等 | 同上（"…can have a beneficial effect"） |
| P7 | h2h/ve 比值落在预测带 | PRED | 1.5000 | 带 [1.2, 2.0] | **本模型预测**（⛔ 无文献值） |
| P8 | 项目类型改变疼痛画像四个方向 | CONFORM | 5/5 方向一致 | 方向判据 | Eur J Pain 2019 doi:10.1002/ejp.1335 逐字 Results 段 |
| P9 | 正念标定锚落在发表 CI 内 | CALIB | 0.81000 | 区间判据 | Front Psychol 2026 doi:10.3389/fpsyg.2026.1875000 |
| P10 | 由**同一行**的 CI 半宽 + τ² 复算发表 PI | REPRO | CA 1.1388 / SA 1.0090 | ±0.10 | Sports (Basel) 2026 doi:10.3390/sports14080334 Table 2 逐字 |
| P11 | IZOF 符号在个体间翻转 + 参考场景在最优区外 | CONFORM | −0.2500 / +0.2500 | 符号积<0 + 解析式 1e-15 | 同上（IZOF） |
| P12 | 依从在 CTL 上精确线性、在损伤通道上**不**线性 | CONFORM | rel_gap 0.7452 | 1e-12 / ≥0.50 | A3 `impulse_response` vs `damage_series` 结构 |
| P13 | 出处分离是**字段级**的 + 外推必须自报 | CONFORM | 8 条全带 LIT/PRED | 字段级 | A2 `:144` 同族判据 |
| P14 | 非势函数检查点奖励**移动**最优策略 | PRED | moved=278 (slower=0) | >0 + 方向不慢 + 局部性 | Ng 1999 ICML 定理 + A4 L5 |
| P15 | 焦虑**没有**动力学 | LIMIT | 幅度 0.000e+00 | 1e-15 | ⛔ 限制（该 meta 逐字要求"longitudinal"） |
| P16 | 依从×技能可分离 + 参考上限恒等 | LIMIT | \|dratio\| 0.000e+00 | 1e-15 / 1e-12 | A2 `:144`（两个独立控制量） |
| P17 | 效能通道：活着 · **饱和** · 有上界 | CONFORM | ratio=1.120000 | 带 + 饱和 1e-12 | Front Sports Act Living 2026 doi:10.3389/fspor.2026.1765908 |
| P18 | 目标**类型**（过程/结果）在本模型里惰性 | LIMIT | inert=True, goalset 0.34 | 1e-15 | Sports Med 2015 + IRSEP 2021（"mixed"） |
| P19 | RPE 上限**整日**截断且严格单调 | PRED | 144/196 天被清零 | 两侧严格不等号 | Borg 6-20 口径的线性重标定（本模型预测） |

⭐ **LIMIT 四条（P2/P15/P16/P18 共四条）都自带 `self_retires_when`**：那是一句
**改写指令** —— 一旦有人补上缺失的机制，该条会红，并被要求改写成 REPRO/PRED。
「限制」必须被写成**可证伪的断言**，⛔ 不能被静默省略（准则 06）。

---

## 5. 模型预测 vs 文献值：**在数据结构上分开**，⛔ 不是靠散文标注

`DoseResponse` 里每条剂量-响应的**阈值**与**饱和**各自带 `thr_prov`/`sat_prov ∈ {LIT, PRED}`
与 `sat_src`/`thr_src`。事实 **P13** 把这条约定**落成字段级断言**（因而可被喂靶）：

1. 任何 `*_prov` 只许取 `LIT`/`PRED`（喂靶给 `"GUESS"` ⇒ 红）；
2. `LIT` 的条目**必须指名出处**（`sat_src` 里必须有 `doi:`；喂靶抹成空串或 `"n/a"` ⇒ 红）；
3. 正念那条是**外推**（唯一一手效应量测的是 **emotion regulation**，⛔ 不是运动表现）
   ⇒ `sat_src` 必须**逐字**含 `EXTRAPOLATED` 与 `emotion regulation`。

⭐ 第 3 条的存在理由：该外推**本身是合理的**，但「合理」不等于「可以不说」。
把一句话写进**字段**，它才会在别人改动时**变红**；写在散文里，它只会被下一个读者**跳过**。

---

## 6. ⭐ 本包一条实打实的限制（须与「承诺」并读）

**本面有 5 个可调量是「处方型」的，而本模型对其中 4 个只有剂量轴、没有类型轴。**

具体地：`GOAL_type`（过程 vs 结果）在 `perf_index` 里**惰性**（事实 P18），
本模型唯一活的通道是目标设定的**课次剂量**；`MOT_type`/`IMAG_view`/`ST_type`/`REL_type`
同理（它们进了 VOCAB 的 `CTRL`，但**没有**进 `perf_index` 的方程）。这不是遗漏 ——
IRSEP 2021 逐字把 goal characteristics 上的证据写成 `"mixed"` ——
但「我给不了」必须**写成一条可证伪的限制**（P18 的 `inert=True` + `goalset>0` 双向）,
⛔ 不能靠读者以为「VOCAB 里有这个名字 ⇒ 模型里有这条通道」。

---

## 7. 可跑的判据（一条命令 + 期望输出 + **实跑**输出）

### 命令

```bash
python -X utf8 docs/marathon/ext/psychology/run_psychology.py              # 全量
python -X utf8 docs/marathon/ext/psychology/run_psychology.py --selftest   # 双向负控 + 覆盖闸
python -X utf8 docs/marathon/ext/psychology/run_psychology.py --meta       # 负控的负控
python -X utf8 docs/marathon/ext/psychology/run_psychology.py --laws       # 只跑算子律
python -X utf8 docs/marathon/ext/psychology/run_psychology.py --vocab      # 只跑词表闸
```

### 退出码语义（与 A3 的 `sim/run_all.py`、`ext/recovery` 同形）

| rc | 含义 |
|---|---|
| 0 | 每条 fact 都 PASS，且**没有** SKIP/ERROR，且所有算子律成立 |
| 1 | 至少一条 fact FAIL（或其算子律 FAIL），或某条事实**未过双向负控** |
| 2 | 至少一条是 SKIP/ERROR（⭐「没跑」⛔ **不等于**「通过」），或自检/覆盖契约被违反 |

### ⭐ 同一条判据在**两条解释器**上实测（2026-10-16，⚠ 报 `rc` 时必须带上是哪条）

⚠ 背景：隔壁 D11 包（`ext/race-tactics`）实测到**同一份代码在两条解释器上判决不同**
（`python` = **3.14.6** vs `Python311\python.exe` = **3.11.9**，根因是两条浮点腿的地板）
⇒ 本包**同一条义务**当场补测，⛔ 不靠"应该也一样"推断：

| 入口 | `python` **3.14.6** | `Python311\python.exe` **3.11.9** |
|---|---:|---:|
| 默认（全量） | **rc=0** —— `19/19 facts PASS (fail=0 skip=0 error=0; floor 19)` + `operator laws rc=0` | **rc=0** —— 同上，逐字相同 |
| `--selftest` | **rc=0** —— `RED (as required)` × **53** · `GREEN (!!)` × **0** · `coverage rc=0` · `control rc=0` | **rc=0** —— 同上（53 / 0） |

⇒ ⭐ 本包**两解释器一致**（⛔ 没有 D11 那条浮点地板）。⚠ 但**结论只到这一层**：
它证的是**这一次**、**这两条**解释器上的**这两条入口**一致，⛔ 不是"任何解释器都一致"。

### 实跑输出（2026-10-16 13:5x，逐字节选）

```
vocab : 75 entries / 9 groups (required 9)
facts : 19
...
[PASS ] P10 anxiety_prediction_interval_recomputed_from_ci_and_tau2: sim=CA 1.1388 / SA 1.0090 published=CA 1.21 / SA 1.07 tol=+/-0.1
[PASS ] P14 non_potential_checkpoint_reward_moves_the_optimal_policy: sim=moved=278 (slower=0) ...
[PASS ] P19 rpe_cap_truncates_whole_training_days_monotonically: sim=144/196 天被清零 ...
------------------------------------------------------------------------------
18/18 laws PASS
------------------------------------------------------------------------------
CONTROL TABLE -- 每条事实的双向负控（⭐ 落成字段，⛔ 不是散文）
  id   bad red FAIL noop green reddened noop_ok pert_real  witness
  P1     2   2    2    1     1     True    True      True  P5,P9
  P8     4   4    4    1     1     True    True      True  P1,P2,P3,P4,P5
  P10    5   5    5    1     1     True    True      True  P5
  P12    3   3    3    1     1     True    True      True  P1,P2,P3,P4,P5
  P14    5   5    5    1     1     True    True      True  P5,P9
  P19    4   4    4    1     1     True    True      True  P1,P2,P3,P4,P5
  ⭐ 三条件全过的事实: 19/19  (⛔ 未全过 = [])
------------------------------------------------------------------------------
19/19 facts PASS   (fail=0 skip=0 error=0; floor 19)
operator laws rc=0
```

⚠ 上面这行**逐字重取过**（2026-10-16 15:3x）：旧快照写的是 `19/19 facts PASS   (fail=0 skip=0 error=0)`，
**少了 `; floor 19`** —— 而"分母/下界有没有被打印出来"正是本包的判据之一
（[[work-style-counting-guard-must-assert-its-floor]]：⛔ 报告里必须**同时打出分母**）
⇒ 以本行为准。

**实测 rc = 0**（`python -X utf8 …/run_psychology.py`；⚠ **解释器必须写明** —— 见下一节，两条解释器都实测过）。
另测：`--laws` rc=0 · `--vocab` rc=0 · `--selftest` rc=0 · `--meta` rc=0。

### 自检输出（实跑，逐字节选）

```
  facts               : 19  (floor 19)
  FACT_ID (名字面)     : 19  (floor 19)
  facts with bad input: 19/19 -> P1,P2,...,P19
  PsyParams knobs     : 31
  knobs exercised     : 31/31
  drs_override targets: all resolve to real DoseResponse fields
  entries: 75   groups: 9
  kinds : CTRL=43 OBS=23 STATE=4 DERIV=5
  required groups: 9 -> ['动机','目标设定','自我效能','心理技能','比赛焦虑','疼痛耐受','正念','依从性','接口']
  proxy_of 非空的条目: 23 -> 其中缺 err_mode 的: 0
  coverage rc=0  (0=满覆盖 / 1=有未覆盖旋钮 / 2=有 fact 无坏输入或键名打空) ; vocab rc=0
  P1: {'n_psy_ses': 1.0} -> status=FAIL  RED (as required)
  ...
  P19: {'rpe_int': 30.0} -> status=FAIL  RED (as required)
  SELFTEST: OK -- 19 条 fact 全部过**双向**负控（坏输入下变红 · 无关扰动下保持绿 · 且那条扰动确实动过别的量）。
```

⭐ **53 条注入，全部 `status=FAIL`，`GREEN (!!)` 出现 0 次**。
⭐ 强于范本的一点：⛔ **没有一条事实只靠 `ERROR` 变红**（`ext/recovery` 里有 **5** 条注入是
构造层 ERROR —— 按其 README 自己的逐条计数 `R4 1 + R10 2 + R11 1 + R15 1`）。
红有两种强度：`FAIL` = 输入结构合法而**被断言的命题**不成立（强证据）；
`ERROR` = 输入违反 `DoseResponse` 自己的不变量、在**构造层**就抛 ⇒ 它证明的是校验器在工作。

### ⭐ 条数**下界**：`FACTS_FLOOR = 19`（= 本包实测条数）

⛔ 不加下界的计数闸**塌到 1 也全绿** —— 而 `19/19 PASS` 里的 19 是 `len(F.FACTS)`（**相对量**）：
某条 fact 若被**条件性静默移除**（从 `FACTS` 里拿掉而不抛异常），就会打成 `18/18 PASS` **仍然全绿**。
⇒ 条数本身必须是一条**会红的断言**。形状照范本 `ext/recovery/facts_recovery.py:624` 与
`ext/medicine/run_medicine.py:50`（⚠ 本包**原先漏了**这一条，2026-10-16 补上）。

**双向实测**（脚本 `logs/tmp/feed_psych_floor.py`，⛔ 只在内存里改 `F.FACTS`、**不动盘上文件**）：

```
  GOOD      rc=0        # 19 条（已知该绿）
  BAD       rc=2        # 静默移除一条 => 18 条
  MORE      rc=0        # 20 条（下界之上）=> ⭐ 它是【下界】，⛔ 不是"必须恰好 19"
  RESTORED  rc=0        # 把内存改回去 => 复绿
  ALL AS DESIGNED
```

红消息**逐字**：

```
  !! fact count 18 < floor 19 （⚠ 条件性静默移除 ⇒ 上面那句 `18/18 PASS` 会照样全绿）
```

⚠ 它的**边界**（⛔ 别把它当万能闸）：构造失败会**抛** ⇒ 走 rc=2（"没跑"），
本下界**只**覆盖「条件性静默移除」这一种形状。

### ⭐⭐ 条数下界的**第二条腿**：本包有**两个登记面**（B10-durability 的坑）

⚠ 只留上面那一条腿**不够**：本包的同一批事实**登记在两个面上** ——
`FACTS`（**函数表**，`facts_psychology.py:826`）与 `FACT_ID`（**名字表**，`:848`，运行期在 `:1011`
被消费：`fn = FACT_ID[fid]`）。⇒ 一条**只读 `FACTS`** 的计数腿，在
**只把一条摘出 `FACT_ID`** 时**照样全绿**（`FACTS` 的条数没变、`19/19 PASS` 照打）。
⭐ 这是「**同一个事实的两个陈述面**」形状的坑：**修一个面不等于修另一个面**
（[[work-style-requires-in-doc-is-not-implemented]] 的孪生：⛔ 别把"我加了闸"当成"两个面都被闸住"）。

⇒ 现为**三条腿**，逐条打印分母：① `len(FACTS)` ≥ `FACTS_FLOOR`
② `len(FACT_ID)` ≥ `FACTS_FLOOR` ③ `sorted(FACTS 的 id) == sorted(FACT_ID)`
（⚠ 第③条**不是**第①②条的推论：两条计数可以**相等而集合不同**）。

**双向实测**（脚本 `logs/tmp/feed_psych_floor2.py`，⛔ 只在内存里改、**不动盘上文件**）：

```
  GOOD               rc=0     facts 19 / FACT_ID 19
  BAD-A facts        rc=2     facts 18 / FACT_ID 19
  BAD-B name-face    rc=2     facts 19 / FACT_ID 18   # ⭐ 旧版在这里是全绿的
  BAD-C same-count   rc=2     facts 19 / FACT_ID 19   # 计数相等、集合不同
  BAD-D both-faces   rc=2     facts 18 / FACT_ID 18   # ⭐ 隔离样本：集合腿哑，只剩两条计数腿
  RESTORED           rc=0
  ALL AS DESIGNED
```

红消息**逐字**（BAD-B，即旧版漏掉的那一格）：

```
  !! FACT_ID count 18 < floor 19 ⇒ 名字面被静默摘条（⚠ 与上面那条是**两个不同的登记面**，只查一个面时另一个全绿）
  !! 两个登记面**不一致**：只在 FACTS=['P1'] · 只在 FACT_ID=[] ⇒ 同一个事实的两个名字面对不上（⚠ 计数可以相等而集合不同 ⇒ 只比条数查不出来）
```

⚠ **为什么要 BAD-C 与 BAD-D 两个样本**（准则 10 的"已知坏样本喂一遍"要喂到**能分辨腿**）：
**BAD-C**（两面条数都是 19、只把一条**改名**）证明**第③条腿不是第①②条的回声** ——
计数全过而它**单独**变红；**BAD-D**（两面**同摘**一条）反过来做**隔离**：集合一致 ⇒ 第③条腿**哑**，
只有第①②条腿能红（实测输出里确实**没有**"两个登记面不一致"那行）。
⇒ 两条样本**各自**把一条腿钉死，⛔ 不是"喂一次只要红了就算数"（[[work-style-fed-target-must-isolate-the-assertion]]）。

### 三层自检（准则 10 的「负控的负控」）

| 层 | 做什么 | 命中 |
|---|---|---|
| 1 `control`（默认跑） | 好参数 ⇒ 全绿 | 19/19 PASS，rc=0 |
| 2 `--selftest` | 每条喂**具名坏输入** ⇒ 必须变红 | 53/53 RED，`GREEN (!!)` = 0 |
| 3 `--meta` | 每条喂**无关扰动** ⇒ 必须**仍绿** | 19/19 GREEN，且每条扰动都**真的动过别的量** |

⭐ 只有第 2 层时，一个「永远打印 RED」的坏 harness 也会全绿通过 —— 第 3 层拦的就是它。
⭐ 第 3 层还带**物证**：`perturbation_real` 要求那条「无关」扰动拿全部事实跑一遍时
**至少改变一条别的事实**的 `sim`（witness 字段）。否则「保持绿」是**空喂**换来的**恒真**。
⚠ 排除本条自己：若只有**本条**的 sim 变了，「无关扰动」这句话就没被证明。

### ASCII / 控制字节检查（实跑）

```
facts_psychology.py   bytes= 67143 ctrl_bytes=0 non_ascii_identifiers=0 non_ascii_kwargs=0 ast_ok=True
model_psychology.py   bytes= 73686 ctrl_bytes=0 non_ascii_identifiers=0 non_ascii_kwargs=0 ast_ok=True
run_psychology.py     bytes= 20168 ctrl_bytes=0 non_ascii_identifiers=0 non_ascii_kwargs=0 ast_ok=True
VOCAB syms ASCII: True | dose keys ASCII: True | PsyParams fields ASCII: True
```

### ⭐ 自检**抓到的真 bug**（留在文件注释里，⛔ 不抹掉）

1. **P17 的第一版判据是恒真的**：写成 `perf(phi)/perf(0) == 1 + e(phi)` —— 两边由**同一个**
   唯一依赖 `phi` 的因子算出 ⇒ **在结构上恒成立**，喂多少坏输入都不红。
   是双向负控把它抓出来的（`bad=3 red=1` 而不是 `red=3`）。已改成三条**互不蕴含**的腿：
   `live`（通道活着）· `saturates`（超过 d_sat 不再增益 —— 任何无饱和实现都会红）· `bounded`（≤20%）。
2. **P11 的两个「坏输入」喂不红**：`{izof_opt: 20}` 与 `{izof_width: 2}` 都不变红 ——
   因为探针焦虑 `anx = izof_opt + 8` **跟着一起移动**，而解析式与实现**同源**。
   ⇒ 它们**不是**坏输入。已给 `izof_opt`/`izof_width` 造了两条**真的能红**的腿
   （参考场景必须落在个体最优区**之外**、且个体最优必须**低于**赛前唤醒）。
3. **P16 有一个坏输入与那条事实无关**：`{n_psy_ses: 1}` 不红，因为 P16 的对照臂用的是
   **硬编码**的 `n=1/8` 探针，与传入的 pp 无关 ⇒ 它测的是剂量通道，不是那条旋钮。已移除。
4. **P19 里把 `rpe_int` 写成了模块常量**（它住在 `PsyParams` 里）⇒ 参考场景直接 `ERROR`。
   ⭐ 这正是「恒真/恒假」的兄弟形态：**坏掉的对照臂**会让一条事实**永远红**，而它看起来在跑。
5. **`ceiling_load` 曾是「声明了但没人消费」的死参**：一条**记在交付物里却喂不红**的常数
   = 一条不可证伪的断言。已加 `sustainable_load_trace()` 把 Ω_S 经它走（参考值 1e9 ⇒ 恒等，L4 逐位复核）。
6. **参考场景自身与文献不符**：`t_mind_min=20` 时参考增益 0.405 **落在**发表 CI `[0.51, 1.11]`
   **之外**。已把参考剂量移到饱和点（30 min ⇒ 0.81，落在 CI 内）。
7. **L12/L12b 曾因「基臂与处置臂重合」而恒真**：基臂读的是「参考场景自己」，
   而参考场景的 `mdp_bonus_c` 已被改成 1.0 ⇒ 两支相同 ⇒「策略会移动」测的是空气。
   已显式构造 `bonus=0` 的基臂（`P_ck0`），所有 MDP 律都对着它比。

---

## 8. ⛔ 未核 / 未取得 / 退役（⛔ 不许把「判不了」写成结论）

| 东西 | 状态 | 为什么 |
|---|---|---|
| IRSEP 2020 `d = 0.431 [0.298, 0.563]` | **未二次复核** | 该刊不在 EuropePMC 收录范围（本轮复检通路返回 0 条）⇒ 只有**一条**通路读过它。已在 `PUB_IRSEP2020_SRC` 里逐字标注，且 P1 是 **CALIB**（不承重） |
| IRSEP 2021（goal characteristics） | **未二次复核** | 同上 |
| 意象的**第二条**可复核锚 | **已取得** | Front Psychol 2026 doi:10.3389/fpsyg.2026.1888190 逐字：`Hedges' g, 1.08, 95% HDI, 0.65 to 1.52`（自由投篮 `g 0.89, 95% HDI 0.38 to 1.40`）—— 与 IRSEP 的 `d=0.431` **不同对象**（篮球技能 vs 耐力），故**不作同一锚**引用 |
| 自我对话 / 目标设定的**独立效应量** | **未取得** | McCormick 2015 只给方向性结论 ⇒ `e_max=0.30/0.34` 是 **PRED**，已在 `sat_src` 里逐字声明 |
| 疼痛画像的**幅度** | **未取得** | Eur J Pain 2019 只给**方向**（n=19/17/17，无可比标准化效应量）⇒ P8 只断言方向 |
| 正念 → **运动表现** | **外推** | 一手效应量测的是 **emotion regulation** ⇒ `sat_src` 逐字含 `EXTRAPOLATED`，且 P9/P13 一起看才完整 |
| CSAI-2 的 `PI` 右半宽 | 取整差 | 表里 `PI [-1.73, 0.69]` 左半宽 1.21、右半宽 1.21（SA 行 1.07/1.08）⇒ 容差 ±0.10 吸收了这点 |
| 心理面的**训练适应**（长期） | **不在本模型** | 本面全是「干预 → 当期效应」，⛔ 没有多年期的适应/饱和 → 属于别的域 |

### 检索通道状态（⚠ 一手 vs 二手，分开记）

- ✅ **EuropePMC REST**（`/search` core resultType = 摘要原文；`/<PMCID>/fullTextXML` = 正文含表）
  —— 本包的每一条一手数字都从这两条通路**逐字**读到（Sports 2026 的 Table 2 与 Table A2 是
  从 fullTextXML 读的，`Subscale scores range from 9 to 36.` 即出自那里）。
- ⛔ **MDPI 直连 403 / PMC HTML reCAPTCHA / wigolo fetch on PMC 超时** —— 都不用作通路。
- ⚠ **win32 Python 打不开 `/tmp/...`**：Git Bash 的 `/tmp` 不是 win32 路径，须 `cygpath -w` 转换
  （否则报 `FileNotFoundError`，而它看起来像「文件不存在」）。

**⭐ 2026-10-16 通道状态复测（⚠ 结论只对这一天这一次成立）**：`wigolo` 的**网络层**彼时不通
（`fetch mode:"cache"` 对本包**新** URL 一律 `cache_miss`；`pubmed.ncbi.nlm.nih.gov` 直取回 **403**），
而**内置 `WebSearch` 可用**、**EuropePMC REST 仍可达**。⇒ 本包这一轮的走法固定为两步：
**① `WebSearch` 命中题录 → ② 把 DOI/PMID 喂回 EuropePMC REST 取回`abstractText` 逐字核**。
⛔ **本包不把 WebSearch 返回的那段"合成摘要"当出处**（它是**二手**，实测**会自造具体数字**）：

| WebSearch 合成摘要里的说法 | 原文（EuropePMC `abstractText`）里有没有 | 处置 |
|---|---|---|
| 自我对话提升 TTE「**17.9%（114 s）**」 | ⚠ 原文是 `637 ± 210 vs 750 ± 295 s` ⇒ 差 **113 s = +17.7%** | ⛔ 不引用那对，**用**原文那一对 |
| 「自我对话 ≥ **6 周**才内化」 | ⛔ 该综述**未走本通路取回** | ⛔ 不引用（**未核**） |
| 多篇综述「效应量多为 **小到中等**」 | ⛔ 同上，**未取得题录** | ⛔ 不引用（**未核**） |

⚠⭐ 本轮**新取得的自我对话一手 RCT**（⛔ **不用**来升级 `e_max`，理由见末行）：
**Blanchfield AW, Hardy J, De Morree HM, Staiano W, Marcora SM.** "Talking yourself out of exhaustion:
the effects of self-talk on endurance performance." *Med Sci Sports Exerc* **2014**;46(5):998–1007.
PMID **24121242** / doi:10.1249/MSS.0000000000000184（原文逐字）：随机分组前后测，`24 participants`
（年龄 `24.6 ± 7.5 yr`，`VO2max = 52.3 ± 8.7 mL·kg·min`），`constant-load (80% peak power output)
cycling time-to-exhaustion (TTE) tests`，`2-wk ST intervention`；ST 组 `637 ± 210 vs 750 ± 295 s, P < 0.05`，
对照组 `486 ± 157 vs 474 ± 169 s`（**无变化**）；`motivational self-talk significantly reduced RPE at
50% isotime (7.3 ± 0.6 vs 6.4 ± 0.8, P < 0.05)`。
⚠⚠ **为什么它⛔ 不作 `e_max` 的锚**：它的结局是 **cycling TTE（力竭时间）**，而 `e_max` 要的是
**耐力表现时间的百分比改善** —— 两者**不是同一个量**（TTE 对 RPE 高度敏感、且本项目里 `e_max`
走的是**分段线性剂量-响应**）。⇒ `e_max=0.30/0.34` **仍标 PRED**（准则 16：能直接量就别用代理；
[[work-style-probe-must-use-the-objects-own-builder]] 的邻居——⛔ 别拿近邻结局当同一锚）。
⭐ 它**真**支持的是本包的**通路**那一层：`RPE` 被自我对话**压低**，与本包 **P3**（`RPE 是唯一通路`）
那条把 RPE 当唯一通道的建模选择**方向一致**（⚠ 方向一致 ≠ 幅度可借）。

---

## 9. 文件清单

| 文件 | 行数 | 作用 |
|---|---|---|
| `README.md` | 444 | 域说明 + 名字普查 + 出处 + 实跑证据 |
| `model_psychology.py` | 1284 | `V`/`PSY_VOCAB`(75 条 9 组) · `DoseResponse` 注册表(8) · `PsyParams`(31 旋钮) · Ω_A/Ω_S/Ω_P · MDP/A4-L5 · 层次模型/A4-L8 · `check_operator_laws`(18 律) |
| `facts_psychology.py` | 1067 | `FactResult` · 19 条 fact(P1–P19) · `BAD_INPUTS`(53 注入) · `NOOP_INPUTS`(19) · `apply_override` · `FactControl`/`control_audit` |
| `run_psychology.py` | 400 | 入口：词表闸 + facts + 律 + 三阶自检 + 覆盖闸（**两个登记面**各一条下界 + 集合一致腿）+ rc 0/1/2 |

**依赖方向（单向，与范本逐字同构）**：`run_* → facts_* → model_* → sim/model.py`（A3，**只读**）。
⛔ 本目录没有反向 import，⛔ 没有复制 A3 的方程。
