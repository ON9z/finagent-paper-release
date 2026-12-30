# B9 · 评估与测试面（D12）+ 课型补全（D2）—— `docs/marathon/ext/assessment/`

- 域：**D12 评估与测试**（本包的**主轴**）+ **D2 课型 / 训练法**（本包**只做那 4 条缺口**）
- 归口：`A2-DOMAINS-AUDIT-20261016.md §1 表` —— `§3.3 SES_type 23 值 → ext/assessment/（B9）`
- 上游：`A2-DOMAINS-EXTERNAL-20261016.md` §D12 / §D2；`A2-ontology-units.md §3.3 / §6.1`
- 四件套：`README.md`（本文件）· `model_assess.py` · `facts_assess.py` · `run_assess.py`
- 日期：2026-10-16

---

## 0. 这一份在做了什么（以及它**不是**什么）

D12 的缺口**不是**又一个观测量。A2-EXTERNAL 的 diff 逐字写着：

> **diff vs A2**：A2 观测 26 + 状态含 VO₂max ⇒ **缺测试协议作输入**（audit §2 D12）。

⇒ 本包的承重结构是：**把「测试协议」建成一等 INPUT**（`Protocol` 注册表），并断言
**协议 → 可观测量** 的换算 / 校准关系。⛔ 本包**没有**再加一批「新观测量名」——
这正是 audit §2 说 A2 已犯过一次的错（「把工具当成了课型」，见 §5.3）。

三条设计后果（都是**可证伪**的，不是措辞）：

1. **协议是一等输入**：`AssessmentParams` 的 61 个字段里，**15 个**被登记为 `protocol` 类
   （级时长 / 级增量 / 采血时点 / RE 稳态速度 / 跑台坡度策略 …）。
   ⇒ 换协议**必须**改数 —— 这条由 `check_operator_laws` 的 `R3`（策略可见）与事实 A13 双向钉住。
2. **协议携带三个操作量**：`Protocol(key, cn, steps, tol, cv, tier, source)` 里，
   `tol`（容差）与 `cv`（重测变异）**是协议自己的属性**，⛔ 不是全局常数。
   ⇒ 同一条「跑得快不快」的问题，在 4 min 级和 8 min 级上**容差不同**（A6）。
3. **判据不是自由参数**：`crit_LT1` / `crit_LT2` / `cs_fit` / `secondary_ok` / `re_unit`
   被登记为 `choice` 类（**43 条**），并由覆盖闸逐条要求「必须被至少一个具名坏输入动过」
   （准则 06：**一条永远不会为假的常数 = 死闸**）。

---

## 1. 可执行判据（交付要求：一条命令 + 期望输出 + **实跑**输出）

### 1.1 命令与退出码

```bash
python -X utf8 docs/marathon/ext/assessment/run_assess.py              # 默认 = 全部 facts + 算子律 + 覆盖
python -X utf8 docs/marathon/ext/assessment/run_assess.py --selftest   # 第 2 层：每条 fact 的具名坏输入
python -X utf8 docs/marathon/ext/assessment/run_assess.py --meta       # 第 3 层：负控的负控（无关扰动必须仍绿）
python -X utf8 docs/marathon/ext/assessment/run_assess.py --laws       # 只跑算子律（28 条）
python -X utf8 docs/marathon/ext/assessment/run_assess.py --vocab      # 名字普查（VOCAB/代理量/协议表）
python -X utf8 docs/marathon/ext/assessment/run_assess.py --cov        # 覆盖闸
python -X utf8 docs/marathon/ext/assessment/run_assess.py --cov-selftest  # 覆盖闸**自己**必须会红
```

| rc | 含义 |
|---|---|
| `0` | 每条 fact 都 PASS，**没有** SKIP/ERROR，所有算子律成立，且**双向负控**全过 |
| `1` | ≥1 条 fact FAIL（或其算子律 FAIL），**或**某条 fact 的双向负控没过 ⇒ 该事实**未被自证** |
| `2` | ≥1 条是 SKIP/ERROR（「**没跑**」⛔ 不等于「通过」），或自检 / 覆盖契约被违反 |

### 1.2 实跑输出（2026-10-16 实跑，逐字）

```
$ python -X utf8 docs/marathon/ext/assessment/run_assess.py          ; rc=0
==============================================================================
MARATHON ASSESSMENT (D12) / SESSION-TYPE GAP (D2) -- fact reproduction [full run]
==============================================================================
params: 61 fields (choice 43 / const 3 / protocol 15) ; VOCAB 64 条 / 6 组 ; PROTOCOLS 9 ; DOSE_RESPONSES 4
        VO2max_ref=84.0 FULT_ref=0.85 cost_ref=200.0 mL/kg/km WR=1:59:30 lt_curve=(0.9,0.35,1.0)
...
  coverage rc=0  (0=满覆盖 / 1=有未覆盖的 choice 旋钮 / 2=契约被违反)
==============================================================================
------------------------------------------------------------------------------
CONTROL TABLE -- 每条事实的双向负控（⭐ 落成字段，⛔ 不是散文）
  id   bad red FAIL noop green reddened noop_ok pert_real  witness
  A1     3   3    3    1     1     True    True      True  A5,A6
  A2     2   2    2    1     1     True    True      True  A5,A6
  A3     2   2    2    1     1     True    True      True  A1
  A4     3   3    3    1     1     True    True      True  A6
  A5     4   4    4    1     1     True    True      True  A19
  A6     3   3    3    1     1     True    True      True  A1
  A7     4   4    4    1     1     True    True      True  A11
  A8     2   2    2    1     1     True    True      True  A7
  A9     3   3    2    1     1     True    True      True  A6
  A10    2   2    2    1     1     True    True      True  A11
  A11    4   4    4    1     1     True    True      True  A1
  A12    2   2    2    1     1     True    True      True  A15
  A13    1   1    1    1     1     True    True      True  A19
  A14    2   2    2    1     1     True    True      True  A20
  A15    3   3    3    1     1     True    True      True  A19
  A16    3   3    3    1     1     True    True      True  A11
  A17    2   2    2    1     1     True    True      True  A1,A11
  A18    1   1    1    1     1     True    True      True  A2
  A19    3   3    3    1     1     True    True      True  A5,A6
  A20    2   2    2    1     1     True    True      True  A5,A6,A7
  ⭐ 三条件全过的事实: 20/20  (⛔ 未全过 = [])
    ⭐ reddened=False ⇒ ⛔ 不许写成 PASS（喂不红的判据没有区分力）
    ⭐ perturbation_real=False ⇒ 那条 no-op 是空喂或顺带弄红了别处 ⇒ 它的绿是恒真/不惰性
------------------------------------------------------------------------------
  分母：fact 20 条（PASS 20 / FAIL 0 / SKIP 0 / ERROR 0）
  分母：坏输入 51 条，真变红 51 条，其中强红 FAIL 50 条
  分母：无关扰动 20 条，保持绿 20 条，带物证 20 条
operator laws rc=0   coverage rc=0
==============================================================================
```

```
$ python -X utf8 docs/marathon/ext/assessment/run_assess.py --selftest ; rc=0
#
# SELFTEST -- 每条 fact 各自的具名坏输入（每一条都必须变红）
#
  control rc=0 (expect 0)
...
------------------------------------------------------------------------------
  分母：注入 51 条坏输入（对应 20/20 条 fact）
  control rc=0 (expect 0) ; coverage rc=0 (expect 0)
  SELFTEST: OK -- 20 条 fact 全部过**双向**负控（坏输入下变红 · 无关扰动下保持绿 · 且那条扰动确实动过别的量、又没弄红任何东西）。
```

```
$ python -X utf8 docs/marathon/ext/assessment/run_assess.py --meta     ; rc=0
  A19: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的且惰性; witness=A5,A6]
  A20: noop_count=1 noop_green=1 -> GREEN (as required)   [扰动是真的且惰性; witness=A5,A6,A7]
------------------------------------------------------------------------------
  META-SELFTEST: OK -- 20/20 条事实各有 ≥1 条无关扰动，全部保持 PASS，
  **且每条扰动都真的动过至少一条别的事实、又没弄红任何一条**
  ⇒ 第 2 层的红是**输入驱动**的，不是 harness 无条件打印的。
```

```
$ python -X utf8 docs/marathon/ext/assessment/run_assess.py --laws     ; rc=0
[PASS] D5 缓和两带分离：Menzies 的慢带端点 <= 快带起点，且响应严格增
        慢带端点 0.4 <= 快带起点 0.6 ; e(0.20)=0 < e(0.80)=1
------------------------------------------------------------------------------
28/28 laws PASS   (LW_BAD_INPUTS = 32 条具名拒绝样本)
```

```
$ python -X utf8 docs/marathon/ext/assessment/run_assess.py --cov      ; rc=0
  facts               : 20  (下界 20)
  facts with bad input: 20/20 -> A1,A10,A11,A12,A13,A14,A15,A16,A17,A18,A19,A2,A20,A3,A4,A5,A6,A7,A8,A9
     ⚠ 上面这一格是**比值**：分子分母一起变小 ⇒ 它**看不见** fact 被静默摘掉 ⇒ 下界由 ⓪ 道闸负责
  计数下界（⛔ 相对量不算 —— `N/N` 塌成 `1/1` 也全绿）:
    [OK  ] FACTS             20 / 下界 20
    [OK  ] VOCAB 条           64 / 下界 64
    [OK  ] VOCAB 组            6 / 下界 6
    [OK  ] PROTOCOLS          9 / 下界 9
    [OK  ] DOSE_RESPONSES     4 / 下界 4
    [OK  ] BAD_INPUTS 条数     51 / 下界 51
    [OK  ] NOOP_INPUTS 条数    20 / 下界 20
  param_class_audit   : OK（双向为空）
  choice knobs        : 43 条，已喂到 43 条  (⛔ 未覆盖 = [])
  const knobs (只报)  : 3 条 -> ['kj_per_kcal', 'marathon_m', 'marathon_wr_s']  已喂到 ['kj_per_kcal', 'marathon_wr_s']
  protocol knobs(只报): 15 条 -> [...]  已喂到 ['drs_override','lt_curve_amp','lt_curve_base','lt_curve_curvature','mlss_equiv_la_hi','mlss_stage_hi_min','re_session_gap_d','re_sessions']
  drs_override targets: 全部落在真实 DoseResponse 字段上（4 个响应 × 11 个字段）
  OBS 标注            : 全部带 err_mode ；其中**代理量** 11 条
  coverage rc=0
```

```
$ python -X utf8 docs/marathon/ext/assessment/run_assess.py --cov-selftest ; rc=0
  [对照] 不注入        : rc=0  (期望 0)
  [注入] drop=secondary_ok    : rc=1  RED (as required)
  [注入] drop=fult_ceiling    : rc=1  RED (as required)
  [注入] drop=tt_rest_min     : rc=1  RED (as required)
  [注入] drop=m_fade_frac     : rc=1  RED (as required)
  [反向对照] drop=drs_override (protocol 类，⛔ 不属本闸): rc=0  GREEN (as required)
------------------------------------------------------------------------------
  ⓪ 计数下界闸（⭐ 对照 = 真值 == 下界，必须绿；注入 = 截短，必须红）:
     [注入] 静默摘掉 1 条 fact (20 -> 19) : rc=2  RED (as required)
     [注入] 静默摘掉 2 条 fact (20 -> 18) : rc=2  RED (as required)
     [注入] 静默摘掉 8 条 fact (20 -> 12) : rc=2  RED (as required)
     [对照] 真值 20 == 下界 20 : rc=0  GREEN (as required)
     ⭐ 两个方向都钉住：`count < floor` ⇒ 红；`count == floor` ⇒ 绿（**双侧夹逼**）
------------------------------------------------------------------------------
  COVERAGE SELFTEST: OK -- 对照 0、四个 choice 注入 4/4 变红、三个**计数下界**注入 3/3 变红、
  一个域外注入**保持绿** ⇒ 这道闸的**红与绿两个方向**都被证明过。
```

**七个入口，七个 rc=0，全部实跑。** `--cov-selftest` 的**反向对照**是这一轮新加的：
只证明「闸会红」还不够 —— 一个**把什么都判成未覆盖**的闸也会红。域外的
`drop=drs_override`（`protocol` 类，⛔ 不属本闸）必须**保持绿**，才证明它没有过度报告。

### 1.3 ⚠ 红有两种形态，强度**不同**（`--selftest` 的读数纪律）

```
  status=FAIL  = 喂进去的输入**结构合法**，而**被断言的那条命题**不成立  ⇒ 强证据
  status=ERROR = 喂进去的输入**违反 DoseResponse 自己的不变量**，于是在**构造层**抛异常
                 ⇒ ⛔ 它证明的是**校验器在工作**，⛔ 不是**断言会红**
```

⇒ `reddened = (n_red >= 1 and n_fail >= 1)`。**一条只靠 ERROR 变红的断言 = 从未被证明会红。**

本包逐条读数（取自 §1.2 同一次运行的 `CONTROL TABLE`，⛔ 非另写尺子）：

| fact | bad | 真变红 | 其中 FAIL | 结论 |
|---|---|---|---|---|
| A9 | 3 | 3 | **2** | 第 3 条 `cs_fit_model: hyperbolic_3p` 走的是**构造层 ERROR**（`KeyError`）⇒ A9 的红**由另外两条 FAIL 承载**，⛔ 不靠 ERROR 冒充 |

20 条 fact 里，**19 条**的 `bad == red == FAIL`（全强红）；A9 是唯一一条有 ERROR 的，
且它**另有** 2 条 FAIL 支撑 ⇒ **无 fact 只靠 ERROR 变红**。

### 1.4 ⭐ 计数**下界**（2026-10-16 补 · 由 team-lead 的路由指出）

**缺口**：本包原来的两条闸打的**全是相对量** —— `facts with bad input: 20/20`、
`分母：坏输入 51 条真变红 51 条`。**分子分母一起变小，比值不变** ⇒
若某条 fact 因**条件性注册被静默移除**，输出会从 `20/20` 变成 `19/19` —— **仍然全绿**。
⛔ 一道「数出来的」闸如果没有下界，它**塌到 1 也全绿**。

**落法**：`run_assess.py` 里七个**设计量**各钉一个下界，由 `check_floors()` 断言，
并且**接在 `check_coverage()` 的 ⓪ 位**（⭐ 排在所有比值型检查**之前** —— 否则分母自己会缩，
而所有比值仍然好看）。⛔ 不是另开一个入口：**一条不在自动通路上的断言 = 不存在。**

| 下界常数 | 值 | 它保护的是什么 |
|---|---|---|
| `FACTS_FLOOR` | 20 | `F.FACTS` 的条数 |
| `VOCAB_FLOOR` | 64 | `M.ALL_VOCAB` 的条数 |
| `GROUPS_FLOOR` | 6 | VOCAB 的组数（`= len(VOCAB_REQUIRED_GROUPS)`） |
| `PROTOCOL_FLOOR` | 9 | 协议条数（协议是一等输入，少一条 = 缺一个测试协议） |
| `DRS_FLOOR` | 4 | 四个课型各一条剂量-响应 |
| `BAD_INPUT_FLOOR` | 51 | **总注入条数**（⛔ 不是「有几个 fact 有坏输入」） |
| `NOOP_FLOOR` | 20 | 无关扰动条数（⛔ 不是「有几条保持了绿」） |

⚠ **下界只对【下界固定】的量成立** —— 这七个都是**设计量**，**不随工作向下漂**
（⛔ 不是待办 / 未收口 / 缺口那类会计量）。若哪天它们开始随工作减少，
必须改成基线快照，⛔ 否则就是一个定时炸弹（同一个项目 10-14 的实伤：`rc=2` 而 `98==98`）。

**自证（准则 10 —— 必须拿已知坏样本喂一遍，且必须走【生产通路】）**：
`--cov-selftest` 里的三档注入证明 `count < floor ⇒ 红`、对照证明 `count == floor ⇒ 绿`（双侧夹逼）。
⚠ 但那三档是**直接调 `check_floors()`** —— 它只能证明**那个函数**会红，
⛔ 不能证明它**接在通路上**（接线 ≠ 生效）。⇒ 另跑一次**端到端**探针，改的是
`facts_assess.FACTS` 本身，再走 `run_assess.main()` 的三个真入口：

```
baseline (未注入)
  run_assess.main([])               rc = 0
  run_assess.main(['--cov'])        rc = 0
  run_assess.main(['--selftest'])   rc = 0

注入：F.FACTS = F.FACTS[:-1]  (模拟「一条 fact 被条件性注册静默移除」)
  run_assess.main([])               rc = 2 (期望 != 0)
  run_assess.main(['--cov'])        rc = 2 (期望 == 2)
  run_assess.main(['--selftest'])   rc = 2 (期望 != 0)

恢复 F.FACTS 之后（反向对照）
  run_assess.main([])               rc = 0 (期望 == 0)

PROBE: OK -- 下界闸在生产通路上真的会红，且注入撤销后恢复绿
```

⭐ 末段的**反向对照**是必须的：没有它，「三次都 rc=2」也可能只是探针自己把环境弄坏了。
**注入撤销后必须恢复绿**，才证明那次红是**注入驱动**的。

---

## 2. 名字普查（准则 24：进任何域之前，**先列出它的名字**）

`--vocab` 直接打印，⛔ 不靠本节的散文转述。**64 条 / 6 组**。

| 组 | 条数 | 成员 |
|---|---|---|
| **协议** | **15** | `PROT_mode` `stage_dur` `stage_inc` `n_stages` `T_tt` `verify_on` `verify_int` `fam_trials` `trial_dists` `bl_site` `bl_timing` `v_ss` `incline_policy` `wu_struct` `n_bl_samples` |
| **判据** | **6** | `crit_LT1` `crit_LT2` `cs_fit` `verify_drop_max` `secondary_ok` `re_unit` |
| **原始量** | **12** | `VO2_peak` `VO2_verify` `La` `La_base` `V_peak` `t_exh` `TT_perf` `RER` `RPE` `HR` `ECr` `V_trial` |
| **派生** | **15** | `VO2max_rel` `VO2max_abs` `LT1_spd` `LT2_spd` `La_at_LT2` `MLSS` `MMSS` `RE` `vVO2max` `CS` `D_prime` `FULT` `DURA` `TT_pred` `COD` |
| **课型** | **4** | `XTR` `DHR` `TM_INC` `WUCD` |
| **剂量** | **12** | `t_xtr` `I_xtr` `mod_xtr` `t_dhr` `grade_dhr` `I_dhr` `grade_tm` `v_tm` `t_wu` `I_wu` `t_cd` `I_cd` |

`未标 err_mode 的 OBS: []`（必须是空）—— 由 `--cov` 逐条核。

### 2.1 ⭐ 代理量 **11** 条（每一条**显式声明它代理谁 + 误差模式**）

| 代理量 | 代理谁 | 误差模式（逐字，来自 `model_assess.py`） |
|---|---|---|
| `VO2_peak` | `VO2max_rel` | **单向偏低**为主：未达真力竭 / 未过验证相 ⇒ VO2peak < VO2max；⚠ 但「采样窗过窄」也会单向偏高 |
| `VO2_verify` | `VO2max_rel` | **双向**：定得太轻 ⇒ 到不了 VO2max（偏低）；定得太重 ⇒ 已不是验证段（偏高） |
| `RER` | `VO2max_rel` | 二级判据 ⇒ **系统性低估**真实 VO2max（Costa 2024 **逐字**） |
| `HR` | `VO2max_rel` | **单向**：HR 到顶 ≠ 摄氧量到顶（心血管漂移）；⚠ `%HRmax` **不是** `%VO2max` |
| `La` | `MLSS` | ⚠ 采血部位与时点会改值；⚠ 更坏的是把「某一点的值」当成「阈值的值」。**MLSS 处的 [La] 不是定值** |
| `La_base` | `MLSS` | 热身强度会抬高基线 ⇒ 阈值速度被**单向抬高** |
| `V_peak` | `vVO2max` | 被**级增量与级时长共同**决定 ⇒ 跨协议不可比 |
| `t_exh` | `CS` | **单向**受动机影响（主观停 vs 生理停无法区分） |
| `TT_perf` | `p_perf` | **双向**：熟悉化不足 ⇒ 前几次偏慢；「今天状态好」⇒ 偏快。⛔ 不是能力量 |
| `V_trial` | `CS` | **单向**：全力程度不足 ⇒ 每次都由偏低 ⇒ CS 偏低（而 D′ 会被吸收掉一部分） |
| `ECr` | `RE` | ⚠ **单位口径**是最大陷阱：`kcal/kg/km` 与 `mL/kg/km` 差一个 4.184 与能量当量（律 R4） |

### 2.2 协议表 **9** 条（协议 = **输入**，⛔ 不是又一个观测量）

| 协议 key | 操作临界点 | 容差 | 重测 CV | 一手出处 |
|---|---|---|---|---|
| `vo2max_ramp` | 力竭判据 | 力竭判据本身**无唯一阈值** ⇒ 容差只能由**验证相**给 | CV ≈ **1.8–2.2%**（三种协议；McGawley 2017 逐字 `1.9 ± 1.0 / 2.2 ± 1.1 / 1.8 ± 0.8%`） | McGawley 2017 Front Physiol 8:270 (PMID 28515696) |
| `vo2max_verify` | 验证相强度 + 允许跌幅 | 本包默认 3% —— ⚠ **本模型常数**（见 §6 未核） | 与递增相同量级（2.2 ± 1.1%） | Costa 2024 PLOS ONE 19:e0299563 (PMID 38547136)；Michalik 2024 J Clin Med 13:5758 |
| `lt_obla` | 4.0 mmol·L⁻¹ 固定点 | 4 min 级最优判据是 **2.0 FBLA**（偏差 −0.06 km/h，LoA −1.78…1.66） | 见 `lt_dmax` 行（同批受试） | Sjödin & Jacobs 1981 Int J Sports Med 2:23-26 (PMID 7333732) |
| `lt_dmax` | 弦的**最大垂直距离**点 | 偏差 0.14 km/h（4 min 级）；D2Lmax 的 LoA −1.93…2.90 | 级时长改变重测性质（Gavin 2014） | Cheng 1992 Int J Sports Med 13:518-522 (PMID 1459746) |
| `mlss_30min` | **最后 20 min 内 [La] 上升 < 1 mmol/L** | LT2 的模型化定位与 MLSS 一致度只到**中-好**（ICC ≥ 0.698） | 30 min 恒定负荷内禀（< 1 mmol/L） | Keller 2025 Int J Sports Med 46:750-758 (PMID 40032263)；Beneke 2024 IJSPP 19:558-564 |
| `cs_field` | 3–5 次试验的线性-距离-时间拟合 | 场地 vs 跑台 **r = 0.83**，**R² = 68% 逐字**；结论逐字 `do not replace the conventional procedure for CS assessment` ⇒ ⛔ 不可互换 | 两次 T10 重测差 0.8 km/h（15.1±1.9 → 14.3±1.5）≈ **5.3%** | Barbosa 2025 J Bodyw Mov Ther 42:331-336 (PMID 40325687)；Lanzarini 2025 IJSM 46:661-669 |
| `re_steadystate` | 稳态的**到达判据** + 采气窗 | **日内** CV ≈ 1%、**日间** CV ≈ 2%（逐字 ICC .917/.945 与 .819/.849） | ⚠ 跨日变异**吃掉了**小效应 | Alda-Blanco 2026 IJSPP 21:792-799 (PMID 41764993)；Zanini 2025 SJMSS 35:e70080 |
| `tt_4min` | 全力 4 min 的平均速度 | VO2max 的 CV 与递增测试相当（1.8 ± 0.8% vs 1.9 ± 1.0%） | ⚠ **成绩**的 CV **大于**摄氧量的 CV（同研究） | McGawley 2017 (PMID 28515696) |
| `tt_10k_field` | 10 km 场地计时（分 1000 m 分段） | 该协议下 VO2peak 与马拉松成绩 **r = −0.73**（称解释 59% 方差 —— ⚠ 见 §6.1 的内部矛盾） | ⚠ 未找到该协议的重测 CV 一手值 ⇒ **未核** | Billat 2001 MSSE 33:2089-2097 (PMID 11740304) |

---

## 3. 算子律（28 条，`--laws` 逐条可喂靶）

`check_operator_laws` 返回 **28 条 `LawResult`**，配套 **`LW_BAD_INPUTS` = 32 条**具名拒绝样本。
每一族都能**单独**喂一条坏样本让它变红（⛔ 不是靠别条蕴含 —— 准则「喂靶先红的那条不一定是你要证的那条」）。

| 族 | 条数 | 断言（节选逐字） |
|---|---|---|
| V（VO₂max 确认） | 5 | V2 **上界**：VO2max 不许超过两次测试里测到过的最大值；V3 **确认边界**：无验证相 ⇒ `UNCONFIRMED`（⛔ 不返回 VO2peak）；V4 **二级判据不足**：只有 RER/RPE ⇒ 仍 `UNCONFIRMED`；V5 跌幅超限 ⇒ `UNCONFIRMED`（**⛔ 不是取两者最大值**） |
| L（乳酸阈值） | 4 | L1 `LT1_spd < LT2_spd` **严格**；L2 判据越严 ⇒ 插值速度**不减**；L3 同一曲线上 OBLA 与 Dmax 必须给出**不同**速度，曲线退化 ⇒ `INVALID`；L4 `v@4mmol/L` 随 `stage_dur` **严格**单调不增（⛔ 只断言方向） |
| R（跑步经济性） | 4 | R2 边界：`vo2_ss <= 0` ⇒ `INVALID`（⛔ 不许夹成一个数）；R3 **策略可见**：换 `incline_policy` 必须改数；R4 **单位恒等**：`kcal→kJ` 必须用热化学卡定义值 **4.184**，且换算结果必须落在**固定**能量当量区间 **[19.6, 21.1] kJ/L O₂** |
| C（临界速度） | 4 | C1 **尺度等变**：`linear_dt` 口径下时间 ×f ⇒ CS 严格 ÷f（两参数线性模型的**精确**性质）；C2 边界：互不相同的距离 < 2 ⇒ `INVALID`；C3 序关系：`0 < CS < min(试验速度)` 且退化设计必须 `INVALID` |
| F（分数利用） | 3 | F1 边界**上界**：`FULT > fult_ceiling` ⇒ `INVALID`（⛔ 不许 clamp）；F2 单调：固定可持续摄氧量时 FULT 随 VO2max **严格减**；**F3 锚点纪律**：算子**不**把 MMSS 的 90–94% 带写进定义（低出带、高出带的取值都必须仍然 OK） |
| M（马拉松成绩） | 3 | M1 单调：t 随 VO2max 严格减、随 FULT 严格减、随 cost 严格增；M2 边界：任一输入 ≤ 0 ⇒ `INVALID`；M3 **单一口径恒等**：v **逐位**等于 `VO2max×FULT÷cost_used×1000`（⛔ 输出通路里不许有第二条未声明的因子） |
| D（剂量-响应） | 5 | D2 **阈值恒等**：`d <= d_min` ⇒ 输出**逐位**等于 0；D3 **饱和恒等**：`d >= d_sat` ⇒ 与 `d == d_sat` 逐位相等；D4 **零坡度恒等**：跑坡机在 0% 坡度上的代价项**逐位**为 0；D5 缓和两带分离（Menzies） |

⭐ **F3 是这一包里最容易被写错的一条**：A2-EXTERNAL §D12 逐字给了「世界级跑者在 MMSS 附近利用
**~90–94% VO₂max**」。诱惑是把 90–94% 写进算子的定义（= 一条**永远不会为假**的闸）。
本包的做法相反：**算子不内置这个带**，`fult_ceiling` 只做上界；90–94% 这个数**只在 facts 层**
作为**对照锚**出现（A17 的 `detail` 里逐字标为「未核」）。

---

## 4. 事实表（20 条，每条带一手出处 · 容差 · **具名坏输入**）

分级：`REPRO`（复现发表值）· `LIMIT`（能力边界，**自退役**）· `PRED`（跨时间预测）·
`CONFORM`（与独立文献结构同构）· `CALIB`（给模型常数定标）。分布：
**REPRO 4 / CONFORM 10 / CALIB 3 / PRED 2 / LIMIT 1**。

| id | fact | 分级 | sim（实跑） | 容差 | 一手出处 |
|---|---|---|---|---|---|
| A1 | `joyner1991_three_factor_reproduces_1h57m58s` | REPRO | `1:58:12 (7091.6s)` vs 发表 `1:57:58` | ±25 s | Joyner 1991 JAP 70(2):683-687, **PMID 2022559** |
| A2 | `joyner1991_ceiling_vs_2026_world_record` | PRED | `92 s`（快于 Joyner 假想值） | 双侧开区间 `0 < gap < 532 s` | 同上 + 赛事事实（World Athletics 口径） |
| A3 | `cost_of_locomotion_is_a_first_class_input` | CONFORM | 跨比 `1.2222×` | 残差 < 1e-9 | Keller 2025 IJSM 46:750-758 (PMID 40032263) |
| A4 | `re_unit_identity_and_round_trip` | REPRO | `RE 200.000000`（gap 2.8e-14） | 残差 < 1e-9 | 能量当量 19.6–21.1 kJ/L O₂ ⚠ **未核** |
| A5 | `dmax_and_obla_are_distinct_criteria` | REPRO | 间距 `7.101 m/min` | 严格 > 0 | Cheng 1992 (PMID 1459746)；Sjödin & Jacobs 1981 (PMID 7333732) |
| A6 | `lactate_criterion_shifts_with_stage_duration` | CALIB | `347.10 → 341.55 m/min` | 方向 + 残差 < 1e-9 | Gavin 2014 J Sci Med Sport 17(6):635-639 (PMID 24028777) |
| A7 | `obla_4p0_is_biased_proxy_of_mlss_at_short_stages` | CONFORM | `bias +0.500 / −0.050 @ 3/5 min` | `> 0.2` / `abs(·) ≤ 0.2` | Heck & Wackerhage 2024 BMC SSMR 16:36 |
| A8 | `verification_phase_is_not_replaceable_by_secondary_criteria` | CONFORM | `OK/UNCONFIRMED/UNCONFIRMED` | 三态判据 | Costa 2024 PLOS ONE (PMID 38547136) |
| A9 | `field_cs_identifiable_and_not_interchangeable_with_treadmill` | CONFORM | `13.931 km/h` vs 跑台 T10 `< 14.3` | 严格 < | Barbosa 2025 (PMID 40325687)；Lanzarini 2025 (PMID 40280181) |
| A10 | `cs_fit_model_changes_dprime_materially` | CONFORM | `ΔD′ = 7.84%` | 严格 > 5% | Lanzarini 2025 IJSM 46:661-669 |
| A11 | `re_protocol_design_resolves_the_published_cv` | CALIB | `SEM 1.000%、f = 0.516` | 双侧 `≤ 1.0%; 0.30–0.80` | Alda-Blanco 2026 IJSPP 21:792-799 (PMID 41764993) |
| A12 | `cross_training_must_not_claim_a_dose_threshold` | LIMIT | `d_min = 0.0、e_max = 0.34` | `d_min = 0`；`e_max ≤ 0.66` | Menges 2026 Front Sports Act Living 8:1843803 |
| A13 | `incline_policy_is_visible_and_changes_the_number` | CONFORM | `184.6154 → 188.3077 (1.020000×)` | `× (1 + 0.02)` | Bottura 2026 APNM 51:1-7（争议项，见 §6） |
| A14 | `treadmill_incline_cost_anchored_at_10_and_20_pct` | CALIB | `0 / 0.500 / 1.000 / 1.000` | `0 / 0.5 / e_max / e_max` | Osgnach 2025 EJAP 125(1):61-69 |
| A15 | `cooldown_clearance_has_two_bands` | CONFORM | `e(60)=1.0000 > e(40)=0.0000` | 方向 + 带序 | Menzies 2010 J Sports Sci 28(9):975-982 |
| A16 | `mlss_is_not_a_single_test_quantity` | CONFORM | `rise<1.0 / 30 min` | 双侧 `1.0 / 30 min / 带` | Heck & Wackerhage 2024 BMC SSMR 16:36 |
| A17 | `fult_operator_does_not_build_in_the_90_94_band` | CONFORM | `0.9 / 0.925 / 0.95 / INVALID` | 无内置带 + 上限 1.0 | Joyner & Coyle 2008（90–94% ⚠ **未核**） |
| A18 | `model_must_not_predict_a_positive_split` | CONFORM | 观测 `−88 s` / 模型 `m_fade=0.0` | `观测 < 0` 且 `m_fade ≤ 0` | 赛事分段事实（Sawe 2026 伦敦） |
| A19 | `downhill_dose_anchor_lands_inside_the_dose_response` | CALIB | `AU = 315.0, e = 0.0750` | `AU ∈ (30.0, 600.0)` | Lima 2018 Hum Mov Sci 60:1-9 (PMID 29751254) |
| A20 | `field_tt_protocol_fixes_the_recovery_segment` | CONFORM | `6.0 min` | 双侧闭区间 `[1, 30] min` | Billat 2001 MSSE 33:2089-2097 (PMID 11740304) |

### 4.1 ⭐ 双向负控，**落成字段**（⛔ 不是散文）

`FactResult` 上带 9 个控制字段：`bad_input_count / reddened_count / fail_count /
noop_count / noop_green_count / reddened / noop_ok / perturbation_real / witness`。
`FactControl.ok = reddened and noop_ok and perturbation_real`。

| 方向 | 要求 | 本包实测 |
|---|---|---|
| ① **坏输入 ⇒ 变红** | 每条 fact ≥1 条具名坏输入，且**至少一条是强红 FAIL** | **51/51 变红**，其中 **50** 条 FAIL |
| ② **无关扰动 ⇒ 保持绿** | 每条 fact ≥1 条跨族扰动，⛔ 不许弄红任何别的事实 | **20/20 保持绿**，collateral = **0** |
| ③ ⭐ **那条扰动必须是【非平凡】的** | 它必须**真的动过别的量**（有 `witness`） | **20/20 带物证** |

**③ 是本包与前作拉开距离的那一条。** 一个**空扰动**（喂一个模型根本不读的键）也能让
②「保持绿」—— 而那句绿是**恒真**的，什么都没证到。本包的机制：

- `witness` = **实际改动过 `sim` 字段的其它 fact 列表**（逐条 diff `sim` 字符串得来）。
- `perturbation_real = bool(witnesses) and not collateral` —— **两个条件都要**：
  它必须**动过别的量**（非空喂），**且**没有把别的 fact 弄红（**惰性**）。
- `collateral` 列表在 `control_audit` 里逐条收集并写进 `note`，⛔ 不静默吞掉。

⚠ **这条机制的已知边界**：`witness` **只比对 `sim` 字段**（`_ok`/`_bad` 的第 5 个位置参数）。
写进 `detail` 的内容对它**不可见**。这不是猜的 —— A14 的 no-op 最初选
`cooldown_fast_band_lo`，而那个量只出现在 **A15 的 `detail`** 里，`sim` 逐字节相同 ⇒
`perturbation_real=False`。改成 `{"tt_rest_min": 10.0}`（改 A20 的 `sim`）才成立。
⇒ **给这个包加 no-op 时，必须选一个会出现在别人 `sim` 里的键。**

### 4.2 `apply_override` 的一条硬规矩（防「喂靶打空」）

```python
def apply_override(base, override):
    # 未识别键 ⇒ KeyError，⛔ 不静默忽略
    raise KeyError(f"apply_override: {k!r} 不是 AssessmentParams 的字段 —— ⛔ 喂靶键不许被静默忽略")
```

**一条打到空处的坏输入和一个通过的自检，在输出上长得一样。** 所以键名必须**当场炸**。
`drs_override` 的子字典走的是**合并**（⛔ 不是整体替换）—— 否则改一个亚字段会把其余全抹掉，
而那种「红」是构造出来的，⛔ 不是断言出来的。

---

## 5. STOP-3 对拍（`A2-DOMAINS-EXTERNAL-20261016.md` §D12 / §D2）

### 5.1 D12 逐名对拍（A2 名表 9 名 → 本包）

A2 §D12 外部名表逐字：`VO₂max 测试 · LT1/LT2（OBLA）· 临界速度 CS · 跑步经济性 RE（mL/kg/km）· vVO₂max · MMSS · 计时赛 · 场地测试 · FULT（VO₂max 分数利用）`。

| A2 名表 | 本包落点 | 形态 |
|---|---|---|
| VO₂max 测试 | `vo2max_ramp` + `vo2max_verify` | **2 条协议**（递增相 + 验证相 —— 本包坚持它们是**一回事的两半**，见 A8） |
| LT1/LT2（OBLA） | `lt_obla` + `lt_dmax` | **2 条协议**（A5：两个判据**必须**给出不同速度） |
| 临界速度 CS | `cs_field` | 1 条协议（3–5 次试验的拟合） |
| 跑步经济性 RE（mL/kg/km） | `re_steadystate` | 1 条协议（含 `incline_policy`） |
| vVO₂max | **派生量** `vVO2max` | ⚠ 不是协议：它是递增测试的**输出**，由 `V_peak` 代理 |
| MMSS | `mlss_30min` | 1 条协议（最后 20 min [La] 上升 < 1 mmol/L） |
| 计时赛 | `tt_4min` + `tt_10k_field` | **2 条协议**（实验室 4 min vs 场地 10 km） |
| 场地测试 | `cs_field` + `tt_10k_field` | 与上两行**共用协议**（场地口径是协议的一个属性，⛔ 不是另一条协议） |
| FULT（VO₂max 分数利用） | **派生量** `FULT` | ⚠ 不是协议：由 `VO2max` 与可持续摄氧量导出 |

**缺口（显式）**：`vVO2max` 与 `FULT` 在 A2 名表里被列在「测试」名下，而它们**不是测试**
⇒ 本包把它们落成**派生量**（VOCAB 的 `派生` 组）。这是一处**归域订正**，⛔ 不是遗漏。
⇒ 可复制句：`A2 §D12 名表把 vVO2max 与 FULT 列在「测试」下；二者是递增测试的派生物，已在 ext/assessment/ 落成派生量，⛔ 不加协议行。`

**协议表覆盖 9 名中的 9 名**（7 名落成协议，2 名落成派生量；「场地测试」与「计时赛」共用协议行）。

### 5.2 ⭐ A2 名表**没提**而本包补上的（协议作为输入的三个隐藏面）

1. **验证相**（`vo2max_verify`）：A2 名表只写「VO₂max 测试」。
   Costa 2024 逐字给出理由：`Secondary maximal oxygen uptake criteria have been shown to
   commonly underestimate the actual VO2` ⇒ 二级判据**替代不了**验证相（A8 三态断言）。
2. **采血部位 / 时点**（`bl_site` / `bl_timing` / `n_bl_samples`）：这三个是**协议头等输入**，
   在 A2 名表里没有名字。⚠ 它们的坏法**不是**「读数偏一点」而是**把阈值的值当成某一点的值**
   （`La` 的 `err_mode` 逐字）。
3. **熟悉化**（`fam_trials`）：计时赛的**系统性偏移源**（`TT_perf` 的 `err_mode` 双向：熟悉化不足 ⇒ 前几次偏慢）。

### 5.3 D2 逐名对拍（A2 §6.1 `SES_type` 23 值 → 本包 4 条）

A2 §6.1 逐字定义了 23 个取值；★ 者 13 个。A2-EXTERNAL §D2 的 diff 逐字：

> **diff vs A2**：A2 已有 23 取值 ⇒ 补 **交叉训练 · 下坡跑（独立）· 跑坡机 · 热身/缓和结构化**（audit §2 D2）。

| 本包取值 | 与 A2 现况的关系 |
|---|---|
| `XTR` 交叉训练 | **全新**。⚠ A2 §3.5 另有一个 `T_actrec`（主动恢复时长，协议行逐字 `Z1 恢复跑/交叉训练时长`）⇒ **同一个词在两处**，见 §5.4 |
| `DHR` 下坡跑 | ⚠⚠ **与 A2 的 `TRAIL` 冲突** —— 见 §5.4 |
| `TM_INC` 跑坡机 | **对 `HILL` 的拆分**：`HILL`（跑坡）在 A2 是用户清单内的 10 个之一；`TM_INC` 拆出的理由是**器械化 ⇒ 坡度与速度解耦** |
| `WUCD` 热身/缓和结构化 | ⚠ **本包认为它不该是 `SES_type` 的一个取值** —— 见下 |

⭐ **`WUCD` 的归域主张（需要裁）**：A2 的 23 个取值里，热身与缓和**根本不在 `SES_type` 里**
—— 它们不是「一节课」。A2-EXTERNAL 把它们列进 D2 的补全清单，而本包的处理是：
把它们**升格为一节课的两个可处方时段**（`t_wu`/`I_wu`/`t_cd`/`I_cd` 四个剂量量），
**⛔ 不新增 `SES_type` 取值**。
⇒ 结果：本包的 `课型` 组 4 条里，**3 条是真 `SES_type` 取值**（`XTR`/`DHR`/`TM_INC`），
`WUCD` **显式记为非 `SES_type`**。若最终按 A2 字面把 `WUCD` 计入，则 `SES_type` 应为 **23 + 4 = 27**；
按本包主张则应为 **26**。**这个差是要裁的**，⛔ 本包不替 A2 决定。
⇒ 可复制句：`热身/缓和是 SES_type 的取值，还是一节课的两个时段？A2-EXTERNAL §D2 把它们列进补全清单，ext/assessment/ 落成时段（t_wu/I_wu/t_cd/I_cd），未新增 SES_type 取值。`

### 5.4 ⚠⚠ 同批必须一起改的冲突（⛔ 不改就会有两个值争同一个刺激）

**冲突 1（承重）：`DHR` vs A2 的 `TRAIL`。**
A2 `A2-ontology-units.md:332` 逐字：

```
| ★ `TRAIL` | 越野/下坡跑 | Z2-Z4 | 离心负荷与地形适应 |
```

⇒ **A2 已经把「离心负荷」这个刺激分配给了 `TRAIL`**，而本包的 `DHR` 主张同一件事。
⇒ ⛔ 两条路都通，但**只能选一条**：

- **(a)** 改 A2 的 `TRAIL` 行：`TRAIL` 只保留**地形 / 越野**语义，离心负荷**移交** `DHR`；
- **(b)** 撤本包的 `DHR`，把下坡跑并入 `TRAIL`。

⇒ 本包选 **(a)**，理由：`DHR` 的剂量轴是**坡度**（`grade_dhr`），而 `TRAIL` 的剂量轴是**地形**
—— 两个不同的控制量被塞进一个取值，`TRAIL` 的剂量就无法用一条曲线表达。
⚠ **但这是本包的主张，⛔ 不是已定的裁决。** A2-EXTERNAL §D2 的 diff 写的正是「下坡跑（**独立**）」
⇒ 方向上支持 (a)；⚠ **而 A2 的 `TRAIL` 行本身没有被改** ⇒ 若只落本包，A2 会留下一个
**无人执行的旧定义**（准则 15 的同形：改了一处、另一处留着）。
⇒ 可复制句：`把 A2-ontology-units.md:332 的 TRAIL 说明由「越野/下坡跑 … 离心负荷与地形适应」改为只保留地形语义，离心负荷移交 ext/assessment/ 的 DHR；同批改，⛔ 否则两个取值争同一个刺激。`

**冲突 2（次要）：`XTR` vs `T_actrec`。**
A2 §3.5 逐字：`| T_actrec | 主动恢复时长 | min | Z1 恢复跑/交叉训练时长 | 前作 §6.1 |`
⇒ 交叉训练在 A2 里**已经**作为**恢复手段**的一个模式存在。
本包的 `XTR` 是**训练课**（`xtr_transfer` 的通道是**跑步成绩迁移**），⛔ 不是恢复手段。
⇒ 两者**都合法**，但必须写清：`T_actrec` 的交叉训练 = **Z1 恢复剂量**；`XTR` = **可处方的训练剂量**。
⚠ 若同一段时长被两处**同时**计入负荷，就是**重复计数** —— 本包在 README 里点名，⛔ 不在代码里偷偷兜底。
⇒ 可复制句：`A2 §3.5 的 T_actrec 把交叉训练当恢复手段；ext/assessment/ 的 XTR 把它当训练课。两者都留，但须写明「同一段时长 ⛔ 不得同时计入恢复剂量与训练剂量」。`

### 5.5 ⚠ A2 自己的一个归域错，本包**不重复**

A2-EXTERNAL §D2 逐字指出：`YASSO` 更像**评估/预测工具**（D12 评估域），而 A2 把它当课型
（与 F9 跑鞋归域错同族）。⇒ ⛔ 本包**没有**给 `YASSO` 建协议行或事实，
即使它在 D12 的名字上「看起来」该归这里。理由：本包的事实必须能**喂靶**，
而 Yasso 800 的一手证据只有 1 篇硕士论文（n=15，3 周前测），
⛔ 撑不起一条 `REPRO`/`CALIB` 断言。它列在 §6 未核。

---

## 6. 一手出处清单 · 「未核」清单

### 6.1 已核（逐条从 Europe PMC / 内置 `WebSearch` 取回，⛔ 不用模型记忆当出处）

⚠ **本包的通路**：`wigolo` 的整个网络层当前不通（搜索池坍缩）。改用**内置 `WebSearch`** +
**Europe PMC REST**（`https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:<pmid>&format=json&resultType=core`）。
⇒ 每一条 PMID 都**逐号查回**，核对期刊/卷/页/标题/摘要逐字。

| # | 出处 | PMID | 核到的层级 |
|---|---|---|---|
| 1 | Joyner 1991, J Appl Physiol (1985) 70(2):683-687, doi:10.1152/jappl.1991.70.2.683 | **2022559** | 摘要逐字（VO₂max 70/77/84、LT 75/80/85%、1:57:58、表内另有一处 1:57:48、距离 42.195 km、当时 WR 2:06:50、**已按 ~10% 下调**） |
| 2 | Costa 2024, PLOS ONE 19:e0299563 | 38547136 | 摘要逐字（`Secondary maximal oxygen uptake criteria have been shown to commonly underestimate the actual VO2`） |
| 3 | Michalik 2024, J Clin Med 13:5758 | 39407817 | 题录 + 取 85% 峰值功率 |
| 4 | Gavin 2014, J Sci Med Sport 17(6):635-639 | 24028777 | 摘要**整段逐字**（4 min：2.0 FBLA 偏差 −0.06 km/h、LoA −1.78…1.66；Dmax 0.14；8 min：1 mmol/l 偏差 −0.13、LoA −1.22…0.97）；n = 19（14男/5女），原文自述 **pilot study** |
| 5 | Barbosa 2025, J Bodyw Mov Ther 42:331-336 | 40325687 | 摘要逐字（15.1±1.9 → 14.3±1.5；r = 0.83；**`R² = 68%` 逐字**；`do not replace the conventional procedure for CS assessment`） |
| 6 | Lanzarini 2025, Int J Sports Med 46:661-669 | 40280181 | 四个模型名逐字；⚠ 「四个不同的 D′」**不在摘要里 ⇒ 未核** |
| 7 | Alda-Blanco 2026, IJSPP 21:792-799 | 41764993 | 逐字 ICC .917/.945 与 .819/.849；⚠ 载体是**先进跑鞋**的 RE 可靠性研究 |
| 8 | Osgnach 2025, Eur J Appl Physiol 125(1):61-69 | (见正文) | 逐字 `uphill at 10 or 20% incline`；n = 12 男，2.11–2.89 m/s |
| 9 | Menzies 2010, J Sports Sci 28(9):975-982 | (见正文) | 逐字 `60-100% ... than 0-40% ... (P < 0.05)` + `Maximum clearance occurred at active recovery close to the lactate threshold` |
| 10 | Heck & Wackerhage 2024, BMC Sports Sci Med Rehabil 16:36 | (见正文) | 逐字 `1 mmol/L during the last 20 min`、`≈ 30 min`、`impractical ... requires too many exercise bouts`、`gold standard` |
| 11 | Beneke 2024, IJSPP 19(4):558-564 | 38521054 | 摘要逐字（`6.0 (1.5) versus 3.8 (1.2) mmol·L-1`，`MLSS was higher at 100 per minute than at 50 per minute`；标题 = **Cadence Paradox in Cycling**） |
| 12 | Menges 2026, Front Sports Act Living 8:1843803 | (见正文) | 逐字（g = 0.02, 95%CI (−0.62, 0.66), p = 0.88） |
| 13 | Bottura 2026, Appl Physiol Nutr Metab 51:1-7 | (见正文) | 1% 坡度规则的**争议项** |
| 14 | Keller 2025, Int J Sports Med 46:750-758 | 40032263 | 逐字 ICC ≥ 0.698；LT2 = 峰值摄氧量 × 分数利用 × 跑动成本 |
| 15 | Lima 2018, Hum Mov Sci 60:1-9 | 29751254 | 逐字 `ran downhill on a treadmill (-15%) for 30 min`；⚠ 「70% VO2peak」**不在摘要里 ⇒ 未核**；受试者 = **30 名未训练男性** |
| 16 | Billat 2001, Med Sci Sports Exerc 33:2089-2097 | 11740304 | r = −0.73 与「解释 59% 方差」；⚠ **两者内部不一致**，见下 |
| 17 | Cheng 1992, Int J Sports Med 13:518-522 | 1459746 | Dmax 法的弦-垂距定义 |
| 18 | Sjödin & Jacobs 1981, Int J Sports Med 2:23-26 | 7333732 | OBLA 4.0 mmol·L⁻¹ 的原始口径 |
| 19 | McGawley 2017, Front Physiol 8:270 | 28515696 | 逐字三种协议 CV `1.9 ± 1.0 / 2.2 ± 1.1 / 1.8 ± 0.8%` |
| 20 | Zanini 2025, Scand J Med Sci Sports 35:e70080 | 40421635 | 耐久性口径 ICC 0.96–0.99、TE 0.7–1.4% |

### 6.2 ⚠⚠ 两处**我自己的**订正（保留在文件注释里，⛔ 不抹掉）

**(1) 一次**方向反了**的「订正」（本会话最重要的一条）。**
上一轮留下了「`model_assess.py` 的验证相引用写错了，应把 **Costa 2024** 改成 **Costa 2021**」的计划。
**两篇都取回摘要后实测**：

| | Costa **2021** (PMID 33596256) | Costa **2024** (PMID 38547136) |
|---|---|---|
| 人群 | **健康成年人** | **特殊 / 临床人群** |
| 结论 | CPET 与验证相**高度一致**，甚至 `question[ing] its necessity in all testing contexts` | 逐字含 `Secondary maximal oxygen uptake criteria have been shown to commonly underestimate the actual VO2` |

⇒ **原文件引 Costa 2024 是对的**；我那一条「订正」**会把一个正确引用改成误引**。
两条都是真论文、都在同一主题上，⛔ 唯一的差别是**人群与结论方向**。
`PUB_COSTA_NOTE` 把这个**自订正**逐字记下，并把教训按**方向**写：
**一个未经核验的记忆被用来「订正」一个正确的引用，产出的东西比原来的错读起来更可信。**
⚠ 且 Costa **2021** 现在**也在**本包的出处里 —— 它承担的是**反面**那一半（「有人主张可以省掉验证相」），
`secondary_ok` 那个 choice 旋钮就是为它存在的。

**(2) 一个**页码相邻**的 PMID 陷阱。** 本包曾把 Joyner 1991 的 PMID 写作 **2022557**。
逐号查回：

- `PMID 2022557` = *Criteria for analysis of arterial and venous occlusion* —— **同刊同期，pp. 665–675，另一篇文章**；
- ✅ `PMID 2022559` = *Modeling: optimal marathon performance on the basis of physiological factors* —— 与 DOI 及页码 683–687 一致。

⇒ ⛔ 一个页码相邻的 PMID 会指向一篇**真实存在但与本题无关**的论文，它读起来完全正常。
这类错**只有逐号查号才抓得到**。已在 `model_assess.py` 与 `facts_assess.py` 双处订正并留注释。

**(3) 一个「我自己算的数」冒充了论文的数。** `R² 0.69` = 0.83²（我算的）。
Barbosa 2025 的摘要逐字是 **`R² = 68%`**。⇒ 已在两处订正。

**(4) Beneke 2024 被读成了「跑步人群的 [La] 带宽」。** 摘要逐字：`6.0 (1.5) versus 3.8 (1.2) mmol·L-1`
是**同一批人两种踏频**下的 MLSS，标题是 **Cadence Paradox in Cycling** ⇒ 载体是**自行车**、
⛔ 不是人群带宽、⛔ 不是跑步。原文件把它当成「MLSS 处的跑步人群带宽」写进了 `La` 的 `err_mode`
与 `mlss_30min` 的边界文案 ⇒ 已在两处订正为「本包**拿不出跑步人群的带宽** ⇒ 记未核」。
⚠ 仍记：`mlss_equiv_la_lo/hi` 这两个模型常数**至今没有**跑步人群的一手带宽（见 §6.3）。

**(5) Lima 的年份。** 文中四处写作 `Lima 2021`，实测为 **Lima 2018**（Hum Mov Sci 60:1-9, PMID 29751254）⇒ 已全改。

### 6.3 ⛔ 未核清单（⛔ 不许把「判不了」写成结论）

以下每一条都**在代码里显式标了「未核」**，⛔ 不静默当常数用。
**每一条都必须能回答「它进了哪条断言 / 它进没进断言」**：

| 未核项 | 落在哪 | 是否进了断言 |
|---|---|---|
| Heck 1985 的 3.5-vs-4.05 数值 | 只作题录级引用 | **否**（题录级，未取回全文） |
| `verify_drop_max = 0.03`（验证相允许跌幅 3%） | `vo2max_verify.tol` | **是**（A8 用它做三态判据）⇒ ⚠ **本模型常数**，非文献值 |
| `VERIFY_INT_MIN = 0.60` | 验证相强度下限 | **是** |
| `incline_delta_frac = 0.02`（1% 坡度规则的 2%） | `incline_policy` | **是**（A13 断言 `× (1 + 0.02)`） |
| `cost_ref = 200 mL/kg/km` | 全局成本基准 | **是**（A1 的承重输入） |
| `dhr_ecc` 的 `d_min = 30` / `d_sat = 600` AU | `DoseResponse` | **是**（A19 断言 AU = 315 落在区间内） |
| `xtr_transfer.d_sat = 300 min/week` | `DoseResponse` | **是**（A12 只断言 `d_min = 0`，⛔ 不声称它是阈值） |
| 缓和强度带 `[0.40, 0.60]` 之间的插值形状 | `wucd_clear` | **是**（A15 只断言**方向与带序**） |
| Alda-Blanco 派生的 **CV ≈ 1% / 2%** | `re_steadystate.cv` | **是**（A11 断言 `SEM ≤ 1.0%`） |
| McGawley 2017 的 CV | `vo2max_ramp.cv` / `tt_4min.cv` | **是** |
| MMSS 附近的 **90–94% VO₂max** 带 | 只在 A17 的 `detail` | **否**（F3 **故意不内置**它；作为对照锚） |
| `mlss_equiv_la_lo/hi` | A7 的插值端点 | **是** ⇒ ⚠ **本包拿不出跑步人群的一手带宽**（Beneke 2024 是自行车，见 §6.2(4)） |
| `lt_dmax_degeneracy_frac` | Dmax 退化阈值 | **是**（但它**不可单独隔离**，见 §6.4） |
| `secondary_ok = 0` 在**健康人群**上的取值范围 | `choice` 旋钮 | **是**（Costa 2021 说健康人群里可省，Costa 2024 说临床人群里不可 ⇒ **人群是条件**，本包只对后者的方向做断言） |
| Lima 2018 的「70% VO2peak」 | `downhill_ref_int = 0.70` | **是**（A19 的 AU = 315 由它算出）⇒ ⚠ 摘要里**没有**这个数 |
| Lima 2018 的「未训练男性」外推到跑者 | A19 的 `detail` | **否**（只记为人群警告） |
| Lanzarini 2025 的「四个不同的 D′」 | A10 的动机 | **否**（不在摘要里） |
| Menges 2026 的**剂量轴从未被扫描** | A12 | **是**（A12 的全部意义就是**拒绝**给这条曲线一个阈值） |
| Osgnach 2025 的**插值形状** | `tminc_cost` | **是**（A14 只断言 0 / 0.5 / e_max / e_max 四个锚点） |
| `YASSO` 的一手证据 | ⛔ **本包不建** | **否**（只有 1 篇硕士论文 n=15） |

### 6.4 ⚠ 两处**能力边界**（写进代码，⛔ 不是「已解决」）

**(a) A5：`lt_dmax_degeneracy_frac` 不可单独隔离。**
在 `model_assess.py` 的曲线族里，能让「垂距/弦长比」低于阈值的曲线，
其 LT1 判据点**也同时不可达** —— 两者挤在**同一条** `INVALID` 消息里。
⇒ 该参数**不可**用一个坏输入单独证伪（准则 06 的死闸形态）。
本包的处理：**记下**，并把它列进本节，⛔ 不假装它是一道活的闸。

**(b) A7：`mlss_stage_lo_min` / `mlss_stage_hi_min` 在带端点处**代数上抵消**。**
A7 原来的两条级时长旋钮**不可证伪**：实测 `pred_mlss_la(lo) ≡ lo_la`、
`pred_mlss_la(hi) ≡ hi_la` ⇒ 带宽端点**自动消掉**，喂 `mlss_stage_hi_min = 5.5`
之后 A7 的 `sim` **逐字节相同**。
⇒ 修法：新增模块常数 `MLSS_STAGE_LO_MIN = 3.0` / `MLSS_STAGE_HI_MIN = 5.0`，
加 `pair_ok` 把参数**钉在已发表的这一对上**，再加 `order_ok`，并补一条坏输入 `{"mlss_stage_hi_min": 5.5}`。
⇒ 这是「**量到的那一份必须就是写下的那一份**」在**代数层**的一个实例：
两条断言都「看着在跑」，而它们的差在构造上恒为 0。

### 6.5 ⚠ 出处**内部**的两处矛盾（⛔ 不替文献圆场）

1. **Billat 2001**：正文给 **r = −0.73**，又称**解释 59% 方差**。
   `0.73² = 0.533 ≠ 0.59` ⇒ **两者不能同时成立**。
   本包**只引 r = −0.73**，把 59% 标注为「与该 r 不自洽」。⛔ 不选一个好看的写。
2. **Joyner 1991**：同一篇文章的**摘要**写 `1:57:58`，**表内**另有一处 `1:57:48`，差 **10 s**。
   A1 的 ±25 s 容差**同时**覆盖这两处 —— 这是**故意**的，且已在 `detail` 里说明。
   ⚠ 另记：Joyner 的文自述其预测**已按 ~10% 下调**以计入风阻与长时间运动中的 VO₂ 上漂，
   而 `op_marathon_time` 是**一行纯代数**（`v = VO2max×FULT÷cost×1000`），**⛔ 未实现这一步**。
   ⇒ A1 的 13.6 s 残差**方向是对的**（未修正 ⇒ 偏快），但本 fact **只断言**
   「同一条公式 + 三个发表输入 ⇒ 落在 25 s 内」，⛔ **不声称**复现了那一步修正。

---

## 7. D2 补全：四个新取值的**控制量语义** + 剂量

⚠ 本节只讲**差量**（A2 已有的 23 个取值不重复）。四个取值的 `protocol` 逐字写在
`model_assess.py` 的 VOCAB 里，剂量对象在 `DOSE_RESPONSES` 里。

### 7.1 `XTR` 交叉训练

- **控制量语义**：交叉训练替代的是**机械负荷**（冲击 / 离心 / 骨-肌腱应力），
  **⛔ 不是有氧刺激**。⇒ 它**不能**被当作「等价的跑量」写进负荷账本。
  若模型把 `t_xtr` 直接折成跑步时长，**两件事**同时错：机械负荷被系统性低估、有氧刺激被**重复计入**。
- **模式**（`mod_xtr`）：骑行 / 水中跑 / 椭圆机 / 越野滑雪 —— ⛔ 不是可交换的：水中跑与骑行的**离心负荷都≈0**，
  但**姿势特异性**不同（水中跑保留了跑步的关节角序列）。
- **剂量量**：`t_xtr`（min/session）· `I_xtr`（%LT | %HRmax）· `mod_xtr`。
- **剂量响应 `xtr_transfer`**：通道 = **跑步成绩迁移（|Hedges g| 的【上界】）**，
  单位 `min/week`，`d_min = 0.0`、`d_sat = 300`（**占位 / 未核**）、`e_max = 0.34`。
  ⇒ **`e_max = 0.34` 的来源是 Menges 2026 的置信区间【上界】**（g = 0.02, 95%CI (−0.62, 0.66), p = 0.88）。
  ⇒ ⭐ A12 的全部内容就是**拒绝**给这条曲线一个阈值：`d_min` 必须 = 0，
  且 `e_max` 必须 ≤ 0.66（= 该 CI 的上界）。
  ⛔ **把一条 p = 0.88 的效应写成有阈值的剂量-响应曲线，是这一域最容易犯的错。**

### 7.2 `DHR` 下坡跑

- **控制量语义**：坡度 ≤ **−3%** 的持续跑，**主刺激 = 离心**（⛔ 不是缺氧）。
  ⚠⚠ **这是与 A2 的 `TRAIL` 正面冲突的那一条** —— 见 §5.4。
- **强度量的一个陷阱**：`I_dhr` 是 **%VO₂peak**。同一配速下**下坡的 VO₂ 更低**
  ⇒ **按配速处方的下坡课是系统性偏轻的**。这是「处方量 ≠ 内部负荷」在下坡上的具体形态。
- **剂量量**：`t_dhr`（min）· `grade_dhr`（%，**负值、是主剂量轴**）· `I_dhr`（%VO₂peak）。
- **剂量响应 `dhr_ecc`**：通道 = **离心损伤（EIMD 的代理）**，
  单位 `AU = |坡度%| × 时长min × 强度分数`，`d_min = 30`、`d_sat = 600`（⚠ **PRED / 未核**）、`e_max = 0.15`。
  ⇒ A19 的锚点：Lima 2018 的 (−15%, 30 min, 0.70) ⇒ **AU = 315.0**，落在 `(30, 600)` 内、`e = 0.0750`。
  ⚠ 通道是 **EIMD 的代理**（`e_max = 0.15` 是**0–1 归一化的损伤量**），⛔ 不是 CK 浓度、⛔ 不是力量损失。
  ⚠ 该 `DoseResponse` 的 `e_max` 与阈值都是 **PRED** 级 —— 本包**没有**一手剂量-损伤曲线。

### 7.3 `TM_INC` 跑坡机

- **控制量语义**：跑坡机是**器械化**的坡跑 ⇒ **坡度与速度解耦**（户外 `HILL` 里两者耦合：
  上坡要维持配速必然提高 VO₂）。⇒ 同一句话在两者上**指不同的控制量**。
- ⭐ **它同时是 RE 的测量协议** ⇒ 与 D12 直接交叉：`incline_policy` 就是为它存在的。
  ⚠ 争议项：**1% 坡度规则**（Bottura 2026 把它作为可争议的约定）——
  本包**不**内置 1%，而是把它做成一个**显式的协议旋钮**（`incline_policy` / `incline_delta_frac = 0.02`），
  并且 A13 断言「**换策略必须改数**」（`184.6154 → 188.3077`，`× (1 + 0.02)`）。
  ⇒ 一条**看不见的**约定会在两个实验室之间产生**系统不可比**的 RE 值；做成旋钮 ⇒ 它可见、可喂靶。
- **剂量量**：`grade_tm`（%）· `v_tm`（m·min⁻¹）。
- **剂量响应 `tminc_cost`**：通道 = **RE 的坡度代价（归一化）**，单位 `% 坡度`，
  `d_min = 0.0`、`d_sat = 20.0`、`e_max = 1.0`，出处 **LIT**（Osgnach 2025 的 **10% / 20%** 两个锚点）。
  ⇒ A14 只断言四个点：`0 / 0.500 / 1.000 / 1.000`（0% ⇒ 0；10% ⇒ 半程；20% 与其以上 ⇒ 饱和）。
  ⚠ **两个锚点之间的插值形状未核** ⇒ A14 **不**断言中间值。

### 7.4 `WUCD` 热身 / 缓和结构化

- ⚠ **归域主张**：⛔ 本包认为它**不是** `SES_type` 的一个取值（见 §5.3）。
  处理方式：升格为**一节课的两个可处方时段**。
- **控制量语义**：
  - **热身段**（`t_wu` / `I_wu`）：影响**后续课的起始状态**，⛔ 不是一个独立的训练刺激。
    ⇒ 把它计入「训练量」是**重复计数**（它已经在后续课里体现）。
  - **缓和段**（`t_cd` / `I_cd`）：**唯一的剂量量是强度，不是时长** —— 见下。
- **剂量响应 `wucd_clear`**：通道 = **血乳酸清除速率（归一化）**，单位 `缓和强度 / LT`，
  `d_min = 0.40`、`d_sat = 0.60`、`e_max = 1.0`，出处 **LIT**（Menzies 2010）。
  ⇒ Menzies 的**两带**逐字：`60-100% LT` 的清除 > `0-40% LT` 的清除（P < 0.05），
  且 `Maximum clearance occurred at active recovery close to the lactate threshold`。
  ⇒ A15 断言 `e(60) = 1.0000 > e(40) = 0.0000`（方向 + 带序）。
  ⇒ ⭐ **实践含义**：把缓和控制成一个**强度**问题（走到快带），⛔ **不是**一个时长问题
  —— 这正好与「缓和 = 慢跑一会儿」的通行做法相反。

### 7.5 四个剂量响应的总表

| key | 通道 | 剂量单位 | `d_min` | `d_sat` | `e_max` | 阈值出处 | 饱和出处 |
|---|---|---|---|---|---|---|---|
| `dhr_ecc` | 离心损伤（EIMD 代理） | `AU = abs(坡度%) × min × 强度分数` | 30 | 600 | 0.15 | **PRED** | **PRED** |
| `xtr_transfer` | 跑步成绩迁移（\|g\| 上界） | min/week | 0.0 | 300（占位） | 0.34 | LIT | LIT |
| `tminc_cost` | RE 的坡度代价（归一化） | % 坡度 | 0.0 | 20.0 | 1.0 | LIT | LIT |
| `wucd_clear` | 血乳酸清除速率（归一化） | 缓和强度 / LT | 0.40 | 0.60 | 1.0 | LIT | LIT |

---

## 8. ⭐ 「这条判据有没有可能为假？」—— 已扫的两类

准则 06 的判据：**这个检查在什么输入下会不成立？** 答不出来 ⇒ 它可能恒真。本包逐类扫过：

**第一类：自满足 / 恒真的判据。** 逐条问「它在什么输入下为假」，被删或改写的：

- **A2（跨 35 年）** 原写法可能退化成「2026 比 1991 快」—— 那在**任何**输入下都可能为假，但**也不好**：
  它太弱（几乎必然成立）。⇒ 改成**双侧夹逼** `0 < gap_now(92) < gap_1991(532)`，
  并加 `self_retires_when`：**男子马拉松世界纪录回到 ≤ 7078 s 时本断言自动退役**。
  ⇒ 「一条**会自己退役**的断言」比「一条永远真的断言」强（`LIMIT` 层的定义）。
- **A12** 若写成「交叉训练有迁移效应」则**恒真**（效应量非零就行）。⇒ 改成断言**曲线形状**
  （`d_min = 0`、`e_max ≤ 0.66`）—— 这条**会被**「给它一个阈值」的建模选择弄红。
- **A17/F3** 若把 90–94% 写进算子定义则**恒真**。⇒ 故意不写，改成「带外取值也必须 OK」。

**第二类：只能从一个方向证伪的判据。** 逐条找**反方向**的输入：

- **A7** 只证「3 min 级上 OBLA 高估 MLSS」是**单向**的。⇒ 加 `abs(bias5) <= obla_bias_limit`
  （**5 min 级上不许显著偏**）⇒ 双侧。
- **A20** 只证「休息 ≥ 1 min」是单向的。⇒ 加 `≤ 30 min`（**太长 ⇒ 已不是残余能力测量**）⇒ 双侧。
- **A11** 只证「SEM ≤ 1%」是单向的。⇒ 加 `f` 的双侧区间 `0.30–0.80`。
- **A16** `mlss_30min` 只证「上升 < 1 mmol/L」是单向的。⇒ 加「≈ 30 min」与「带」⇒ 双侧。

**⇒ 一道闸的「放松」方向必须也变红**，否则它对放松**失明**。

---

## 9. 文件清单

| 文件 | 行数 | 字节 | 内容 |
|---|---|---|---|
| `docs/marathon/ext/assessment/README.md` | 734† | 58335† | 四件套之一：名字普查 / 可执行判据 / 事实表 / D2 补全 / 未核 |
| `docs/marathon/ext/assessment/model_assess.py` | 1587 | 97948 | `V`（64 条 / 6 组）· `Protocol`（9）· `DoseResponse`（4）· `AssessmentParams`（61 字段 / 43 choice）· 算子族 · `check_operator_laws`（28 律）· `LW_BAD_INPUTS`（32） |
| `docs/marathon/ext/assessment/facts_assess.py` | 1269 | 81236 | 20 条 fact · `BAD_INPUTS`（51）· `NOOP_INPUTS`（20）· `apply_override` · `FactControl` / `control_audit` |
| `docs/marathon/ext/assessment/run_assess.py` | 561 | 30344 | 七个入口 · rc 阶梯（0/1/2）· **计数下界（7 条）** · 五道覆盖闸 · 覆盖闸的自检（含下界注入） |

⚠ 行数/字节是 **2026-10-16 实测**。⚠⚠ **两种口径第一次量出来【差 1】**，而那不是噪声：
`len(txt.split("\n"))` 把文件末尾换行之后的**空串**也算成了一行；`wc -l` 数的是**换行符个数**。
⇒ 本表用的是 **`wc -l`** 的口径（⛔ 不是我的 Python 计数）。⚠ 这条**正是**「量到的那一份必须
就是写下的那一份」的一个实例：两个都叫「行数」的量，对同一个文件给出**不同的**数，
而两边读起来都完全正常。
⚠ **† 号的两格是自指的**：本表**含它自己**，而写下这两格的动作**本身**又改了本文件
⇒ 这两格**必然滞后**（这一版写下时读到 734/58335，交付时的真值更大）。
⛔ 这不是「差不多」，是一条**结构上关不掉**的偏差 —— 所以打上 † 而⛔ 不假装它是精确值；
其余三格是 .py 的读数，未被本文件的编辑影响。

**本包的写入范围**：⛔ 只这一个目录。
**控制字节**：纯 UTF-8，⛔ 无 0x00–0x1F（除 `\t\n\r`）—— 四份文件**逐字节实扫**，`ctrl=none`，`crlf=0`。
**未提交**（按指令 ⛔ 不提交）。
