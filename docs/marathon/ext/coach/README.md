# `ext/coach/` —— D15（教练 / 组织）域包

> **归属**：B10（2026-10-16）。**只读**依赖 A3 的 `docs/marathon/sim/model.py`；⛔ 本目录**不写** `sim/**`。
> **形状**：照 `docs/marathon/ext/recovery/` 范本（四文件 · `VOCAB` 先列名字 · `FactResult` ·
> 双向负控 · `rc` 语义 · 模式 `default`/`--selftest`/`--meta`/`--laws`）。
> **本包存在的理由**：正面回答 `A2-DOMAINS-D15-revival-check-20261016.md:99` 提出的那个问题 ——
> 「D15 的真障碍是不是 `A2-ontology-units.md:144` 那条**控制量判据**「能在事前下决定」落不下？
> —— **这是一个可以造包来正面回答的问题**」。答案见 §4。

| 文件 | 字节 | 行 | `sha256` |
|---|---|---|---|
| `model_coach.py` | 40 260 | 693 | 见 §7 |
| `facts_coach.py` | 61 725 | 974 | 见 §7 |
| `run_coach.py` | 19 654 | 399 | 见 §7 |
| `README.md` | 本文件 | — | ⛔ 不进戳集（文档） |

---

## 1. 一句话结论

**本域不是「没有控制量」，而是【分裂】**：

* **关系簇（CART-Q 的 3Cs）与行为「风格」面**：⛔ **一个控制量都没有** —— 它们的一手源头是
  **自评问卷**（CART-Q 逐字声明 "a **self-report** instrument"），教练**下不了**
  「closeness = 7」这个决定。⇒ 全簇 `kind = OBS`。
* **组织 / 训练营簇 + 行为「剂量」面**：✅ **是控制量**，且其中两个**带一手定量锚**
  （`rho_sup` 监督比 · `T_camp` 营期）。

⭐ **D 依从性簇（2026-10-16 复开后加）**：用户裁定「**依从性留在 D15**」⇒ 本簇**不是**外来指针，
而是**本域的量**，本包**有实现**（K14/K15）⇒ 它使 K11 的判据从「两处」变成**三处**
（组织簇 ≥1 · 依从簇 ≥1 · 关系簇恰好 0）。

⇒ D15 的收线理由「给不出定量事实」**已由本包证伪**（⚠ 该句现已漂到
`A2-DOMAINS-AUDIT-20261016.md:**279**`，见 §5.5 的行号订正）；
而真障碍（控制量判据）**只落在关系簇上**，⛔ 不是整域。
⭐ **复活条件已触发并已兑现** —— 逐条见 §5.5。

---

## 2. `COACH_VOCAB` —— 名字普查（准则 24：先列名字，⛔ 不靠 grep 猜词）

**n = 43 / 组数 = 5**（分母 = `len(COACH_VOCAB)`）：

| 组 | n | CTRL | OBS | DERIV |
|---|---|---|---|---|
| A 关系 | 11 | **0** | 8 | 3 |
| B 行为 | 13 | 7 | 6 | 0 |
| C 组织 | 10 | **10** | 0 | 0 |
| D 依从性（⭐ **本域的量，本包有实现**） | 7 | 2 | 4 | 1 |
| E 元 | 2 | 0 | 0 | 2 |
| **合计** | **43** | **19** | **18** | **6** |

`by_kind = {CTRL: 19, OBS: 18, STATE: 0, DERIV: 6}`
`by_src_kind = {DECISION: 19, SELF_REPORT: 15, INSTRUMENT: 9}`
代理量 `proxy_of` 非空：**6 / 43**（其中写了 `err_mode` 的 **6/6**）。

⚠ **计数口径**：A 组的 3 个 `DERIV` 是 `REL_gap_abs` / `REL_reporter` / `REL_n_item`；
⭐ **D 组改动（2026-10-16，`n 3 → 7`）**：用户裁定「**依从性留在 D15**」⇒ 组名
`D依从性FOREIGN` → `D依从性`，原 3 条**就地订正**（`src` 不再指向错的那一行；
`adherence_a` 保留 `kind=CTRL, src_kind=DECISION` 并把它的**双重身份**写进 `err_mode`），
**新增 4 条**：`adh_obs_full`(OBS/INSTRUMENT) · `adh_or_ws`(DERIV/INSTRUMENT) ·
`adh_cue_diff`(OBS/INSTRUMENT) · `adh_instr_diff`(OBS/INSTRUMENT)。
⛔ 这个 `STATE: 0` 是**实测不是设计**：本域的表里**没有**一个名字被标成状态量。

### 2.1 名字表（`--vocab` 的逐行输出，按组）

| sym | 中文 | unit | kind | src_kind | 组 |
|---|---|---|---|---|---|
| `CARTQ_close` | 亲密性(Closeness/情感) | 1-7 | OBS | SELF_REPORT | A |
| `CARTQ_commit` | 承诺(Commitment/认知) | 1-7 | OBS | SELF_REPORT | A |
| `CARTQ_compl` | 互补性(Complementarity/行为) | 1-7 | OBS | SELF_REPORT | A |
| `CARTQ_direct` | 关系(直接视角) | 1-7 | OBS | SELF_REPORT | A |
| `CARTQ_meta` | 关系(元视角) | 1-7 | OBS | SELF_REPORT | A |
| `CO_ORIENT` | 共向性(Co-orientation) | 1-7 | OBS | SELF_REPORT | A |
| `REL_gap_abs` | 视角差 \|direct-meta\| | 1-7 | DERIV | INSTRUMENT | A |
| `REL_reciprocity` | 关系互惠性 | 1 | OBS | SELF_REPORT | A |
| `PSYCH_SAFETY` | 心理安全 | 1-7 | OBS | SELF_REPORT | A |
| `REL_reporter` | 报告者身份 | 1 | DERIV | INSTRUMENT | A |
| `REL_n_item` | 量表的题项数 | 1 | DERIV | INSTRUMENT | A |
| `CLIMATE_intent` | 教练声明的气候意图 | 1 | **CTRL** | DECISION | B |
| `EDMCQ_emp` | 赋能型气候(知觉) | 1-7 | OBS | SELF_REPORT | B |
| `EDMCQ_disemp` | 去能型气候(知觉) | 1-7 | OBS | SELF_REPORT | B |
| `STYLE_auto` | 自主支持型执教(知觉) | 1-7 | OBS | SELF_REPORT | B |
| `STYLE_ctrl` | 控制型执教(知觉) | 1-7 | OBS | SELF_REPORT | B |
| `PMCSQ_mastery` | 掌握(任务)气候(知觉) | 1-5 | OBS | SELF_REPORT | B |
| `PMCSQ_perf` | 成绩(自我)气候(知觉) | 1-5 | OBS | SELF_REPORT | B |
| `n_ws` | 教练教育/工作坊次数 | 1 | **CTRL** | DECISION | B |
| `t_ws` | 单场工作坊时长 | min | **CTRL** | DECISION | B |
| `t_contact` | 教练接触/观察时长 | h/wk | **CTRL** | DECISION | B |
| `FB_rate` | 反馈频率 | 1/h | **CTRL** | DECISION | B |
| `FB_mode` | 反馈方式(指令 vs 发现式) | 1 | **CTRL** | DECISION | B |
| `SUP_mode` | 督导方式(现场/远程/录像) | 1 | **CTRL** | DECISION | B |
| `T_camp` | 训练营营期 | day | **CTRL** | DECISION | C |
| `w_camp` | 营期日负荷 | AU/day | **CTRL** | DECISION | C |
| `n_camp` | 周期内营次数 | 1 | **CTRL** | DECISION | C |
| `T_camp_gap` | 营末→比赛间隔 | day | **CTRL** | DECISION | C |
| `rho_sup` | 监督比(运动员/教练) | 1 | **CTRL** | DECISION | C |
| `n_squad` | 训练组/队规模 | 1 | **CTRL** | DECISION | C |
| `n_staff` | 支持人员编制 | 1 | **CTRL** | DECISION | C |
| `STAFF_mix` | 支持人员构成 | 1 | **CTRL** | DECISION | C |
| `T_meeting` | 团队会议时长 | min/wk | **CTRL** | DECISION | C |
| `CAMP_setting` | 营地环境类别 | 1 | **CTRL** | DECISION | C |
| `adherence_a` | 依从率(处方完成率) | 1 | CTRL | DECISION | **D** |
| `n_psy_ses` | 心理技能课次 | 1 | CTRL | DECISION | **D** |
| `TQR` | 总质量恢复自评 | 1-7 | OBS | SELF_REPORT | **D** |
| `adh_obs_full` | 观察到『完整执行整套方案』的队数比例 | 1 | OBS | INSTRUMENT | **D** |
| `adh_or_ws` | 工作坊剂量 → 完整执行的比值比 | 1 | DERIV | INSTRUMENT | **D** |
| `adh_cue_diff` | 『提供对齐提示』的比例差（干预−对照） | 1 | OBS | INSTRUMENT | **D** |
| `adh_instr_diff` | 『提供动作指导』的比例差（干预−对照） | 1 | OBS | INSTRUMENT | **D** |
| `vocab_kind` | 名字的类别标签 | 1 | DERIV | INSTRUMENT | E |
| `vocab_src_kind` | 名字的来源类别 | 1 | DERIV | INSTRUMENT | E |

⭐ `src_kind` 这一栏**不是注释**：它是 `K8` / `K11` 的**喂靶面** ——
它把「谁在决策者手里」变成**可喂红的字段**。

---

## 3. 可证伪事实（15 条，每条带 `FactResult` + 一手出处 + 容差）

| id | 断言 | 级 | 一手出处 | 容差 |
|---|---|---|---|---|
| K1 | 营期 2 周营末 TSB 仍为负（对 uplift ∈ {参数值}∪[1.05,2.00] 全段） | CONFORM | BJSM 2013 `doi:10.1136/bjsports-2013-092749` / PMC3903314 | 逐点严格 < 0 |
| K2 | 保真通道对**处方量/出勤**恒等（源研究报告的**零结果**） | CONFORM | JSCR 2010 `doi:10.1519/JSC.0b013e3181ad3373` | 逐位相等 |
| K3 | 监督比增益比 φ(5)/φ(25) vs 发表 15.9/10.22 | **PRED** | 同上 | ±10% |
| K4 | 单一标量保真**无法**同时解释 bench 与膝伸两个结局 | **LIMIT** | 同上 | `mg_specific == 0.0` |
| K5 | 报告者系统偏置非零且**有符号**（运动员侧低于教练侧） | REPRO | Front Psychol 2017 `doi:10.3389/fpsyg.2017.00109` / PMC5285385 | 严格 <0 且 ≠0 且与 intent 无关 |
| K6 | 报告者**解耦**：教练侧升、运动员侧**逐位不动** | REPRO | Sports 2021 `doi:10.3390/sports9080116` / PMC8402535 | Δcoach>0 恰好 / \|Δathlete\|==0 恰好 |
| K7 | 营期内**给不出**正 TSB；必须一段减量 | REPRO | BJSM 2013 / PMC3903314 | 营期内 min TSB < 0 |
| K8 | `kind` 与 `src_kind` 自洽（自评 ⇒ ⛔ 非 CTRL），且 CTRL/OBS 两类都非空 | CONFORM | `A2-ontology-units.md:144` + CART-Q | 字段级 |
| K9 | 工作坊剂量端点**恰好** + 饱和前**严格**单调 | **PRED** | BJSM 2021 `doi:10.1136/bjsports-2019-101963` / PMC7873414 | 恰好 0 / 恰好 dmax |
| K10 | 气候仪器带**已知**失效题项（EDMCQ-C item 15） | CONFORM | Front Psychol 2022 `doi:10.3389/fpsyg.2022.958444` / PMC9853961 | `n_nonloading >= 1` |
| K11 | ⭐ **关系簇里控制量恰好 0 条**，组织簇 ≥1 条，**依从簇 ≥1 条** | CONFORM | 判据 `:144` + 三个一手源 | 恰好 0 / ≥1 / ≥1 |
| K12 | 本轮**未取到**「教练行为 → 耐力成绩」的 RCT | **EVID** | 检索记录（见 §6） | `found == False` |
| K13 | ⭐ CoachMADE **摘要**：效应量 ≥6 且 **CI 记号 == 0** | **EVID** | PMC7873414 | 恰好 0 / ≥6 |
| K14 | ⭐ 工作坊剂量 → 完整执行的 **OR 端点恒等**（`OR(0)==1` 恰好 · `OR(d_sat)==OR(2·d_sat)==or_sat` 恰好）且 `OR(60) ∈ [1.22, 17.50]` | **PRED** | Clin J Sport Med 2022 `doi:10.1097/jsm.0000000000000936` | 两个端点**恰好** + 区间包含 |
| K15 | ⭐ 该 RCT 是**双侧**的且**带 CI**（提示通道 CI 不跨 0 · 指导通道 CI **跨 0** · 全程序 OR 的 CI 不跨 1） | **EVID** | 同上（三个区间逐字入库） | 三个「跨不跨 0/1」判据**恰好** |

**计数闸三件套**（准则：数出来的闸必须带下界 + 分母）：
`FACTS 15 PASS / 下界 15 / 本次共 15 条`。`FACTS_FLOOR = 15`（2026-10-16 由 **13** 提上来，
⛔ 与 `len(FACTS)` **同步改**，见 §10 第 6 条）。
⚠ 为什么必须有下界：`15/15 PASS` 里的 15 是 `len(FACTS)`（**相对量**）——
某条 fact 被**条件性静默移除**就会打成 `14/14 PASS` **仍然全绿**。
⇒ 实测喂靶见 §8 的 P1。

**级（tier）**：`REPRO` 模型输出吻合独立发表关系 · `CONFORM` 遵守发表参数/阈值/**结构** ·
`CALIB` 只作标定锚（不承重）· `PRED` 本模型的可测预测（⛔ 不许伪装成文献值）·
`LIMIT` 已量化的自退役限制 · **`EVID`**（⭐ 本包新增）= **对检索到的证据本身**的断言
（⛔ 不是模型输出）。它存在的理由是：让「我到底取到了什么」变成**可喂靶的字段**，⛔ 不是散文。

---

## 4. ⭐⭐ 正面回答：本域有没有「教练能事前下决定」的控制量？

**判据**（`docs/marathon/A2-ontology-units.md:144` 逐字）：
> 「**控制量 = 「教练/运动员能在事前下决定」的量**。
>   ⛔ 控制量与状态量的区别不是「谁重要」，是**谁在决策者的手里**。」

### 4.1 答案：**有，但只在三处；关系簇一条也没有** —— 而这是**可喂红的断言**（K11）

`K11` 的实测输出（`default` 模式，逐字）：

```
sim=A关系 n=11 ⇒ CTRL 数 = **0** ; C组织 n=10 ⇒ CTRL 数 = 10 ;
    B行为 n=13 ⇒ CTRL 数 = 7 ['CLIMATE_intent','FB_mode','FB_rate','SUP_mode','n_ws','t_contact','t_ws'] ;
    D依从性 n=7 ⇒ CTRL 数 = 2 ['adherence_a','n_psy_ses']
```

⇒ 三处 = **组织簇（10）· 行为簇（7）· 依从簇（2）**，关系簇恰好 **0**。
⭐ 「依从簇 ≥1」这一条是**用户的裁定本身**落成的**可喂红判据** —— 喂
`{"vocab_override": {"adherence_a": "OBS", "n_psy_ses": "OBS"}}` ⇒ 两个 CTRL 一起被抹掉 ⇒ **FAIL**
（⚠ 必须**两个一起**抹：只抹一个还剩 1 条，≥1 仍成立 ⇒ **不会红**，见 §8 的坏输入表）。

### 4.2 每条控制量的**独立可测差别**（喂已知坏样本 ⇒ 必红）

| 控制量 | 它决定什么 | 独立可测差别（喂靶） | 实测 |
|---|---|---|---|
| `rho_sup` 监督比 | 执行保真 φ(ρ) ⇒ 有效负荷 | `{"rho_hi": 8.0}` / `{"phi_floor": 0.9}` / `{"rho_lo": 20.0}` | K3 三条**全部 FAIL** |
| `T_camp` 营期 | 营末 TSB 与其单峰深度 | `{"camp_days": 1}` / `{"camp_days": 0}` | K1 **FAIL** |
| `w_camp`/`camp_uplift` 营期日负荷 | 营末 TSB 的幅度 | `{"camp_uplift": 1.0}` / `{"camp_uplift": 0.8}` | K1 **FAIL** |
| 营后减量 `camp_taper_f` | 转正 TSB 所需时长 T* | `{"camp_taper_f": 1.0}`（减量期**不减量**） | K7 **FAIL** |
| `n_ws` 工作坊次数 | 教练声明意图的位移 | `{"ws_n_sat": 0}` / `{"ws_dmax": 0.0}` | K9 **FAIL** |
| `CLIMATE_intent` | ⚠ **它不决定被测量的气候** | `{"rep_coupling": 0.5}` ⇒ 两侧耦合则 K6 FAIL · `{"rep_delta_ath": 0.0}` ⇒ 偏置消失则 K5 FAIL | **FAIL** |
| ⭐ 依从剂量 `adh_or_ws`（旋钮 `w_d_sat_min` / `w_or_sat`） | 完整执行整套方案的**比值比** | `{"w_or_sat": 1.0}`（工作坊无效应）/ `{"w_d_sat_min": 0.0}`（剂量尺度非法） | K14 **两条全部 FAIL** |

⇒ 7 条控制量、**13 条喂靶全部实测变红**（见 §8 的逐行输出）。

### 4.3 ⚠ 为什么关系簇**不是**控制量 —— 一手根据，⛔ 不是我的口味

CART-Q 开发论文（`doi:10.1111/j.1600-0838.2003.00338.x`）**自己声明**它的性质（逐字）：

> "The purpose of the present study was to develop and validate a **self-report** instrument
>  that measures the nature of the coach-athlete relationship."

⇒ 3Cs（Closeness / Commitment / Complementarity）是**自评潜变量**：教练**不能事前决定**
「运动员对这段关系有多亲近」。行为维 `CARTQ_compl` 同样是**自评得到的行为**（其 `err_mode`
逐字写着：「它是**行为**维，却是**自评**得到 —— 行为与自评之间无一致性保证」）。

### 4.4 ⚠ 为什么「教练行为（自主支持 / 动机气候）」**也不是**控制量

文献里**可测**的那个量是**知觉到的**气候（EDMCQ-C / PMCSQ-2，**运动员填答**）——
而 `K5` 的锚（PMC5285385，256 名球员 / 17 队 / 29 名教练**同时**填同一份问卷）实测：
**运动员侧显著更成绩导向、显著更不掌握导向**；`K6` 的锚（PMC8402535，66+41 名教练、295+148 名运动员）
实测：**教练教育方案把教练侧抬高了、而运动员侧没有对应上升**。
⇒ 教练**改不动**运动员侧那个读数 ⇒ 它是 `OBS`，⛔ 不是他能下决定的量。

⭐ 本包为此专门留了一条**结构性**通道：`reporter_climate(intent, cp, coach_report_shift=…)`
（`coach = intent + shift` ; `athlete = intent + delta + coupling·shift`）。

> **实伤披露**：这条通道的**初版写错了** —— 初版 `athlete = intent + delta + coupling·intent`、
> `coach = intent + coupling·intent` ⇒ 改 `intent` 时**两侧一起动** ⇒
> 「教练侧升、运动员侧不动」**在结构上不可表达** ⇒ K6 在**任何**输入下都红。
> ⭐ 而一条**恒红**的事实与**恒绿**是同一种病（都没有区分力）—— 是 `--meta` 层的
> `noop_ok` 把它抓出来的（K6 在无关扰动下也红）。

---

## 5. ⭐ 依从性（adherence）的归属 —— **用户裁定：留在 D15**（口径已反转）

### 5.1 裁定与落地

**用户裁定（2026-10-16，由 team-lead 转述）：「依从性留在 D15」。**
⇒ 这条裁定**反转**了审计侧的那一句 ⇒ `A2-DOMAINS-EXTERNAL-20261016.md:116`
（把依从性列在 D15 名下）**现在是对的，⛔ 本包不改它、⛔ 也不改审计件**。
审计侧那一句正由**另一位队友**修，⛔ 不在我的授权面内。

⚠ **反转的判据依据**（⛔ 不是我的口味）：`A2-ontology-units.md:144` 逐字把控制量定义成
「**教练/运动员**能在事前下决定」的量 —— 它**含运动员** ⇒「事前要完成多少」这件事
**在运动员手里** ⇒ 依从性**有 CTRL 面**，⛔ 不能整簇判成「行为/动机量」而划走。

### 5.2 归属必须落成**可验证的落点**（准则 09：接线 ≠ 生效）

裁定**不能停在散文里** ⇒ 本包给它两处**可被消费**的落点：

| 落点 | 形状 | 出现在哪份**被消费的输出**里 |
|---|---|---|
| `COACH_VOCAB` 组 `D依从性`（n=7） | 名字（`adh_obs_full` 等 4 条新增） | `--vocab` 模式逐行打印；`default` 模式第 5 行 `vocab : n=43 … {'D依从性': 7}` |
| `K11` 的第三个合取项 `len(D 组 CTRL) >= 1` | 判据 | `default` 模式 `[PASS] K11 …` 行**逐字**带 `D依从性 n=7 ⇒ CTRL 数 = 2 [...]` |
| `K14` / `K15` | 定量事实（OR 端点恒等 + 双侧 CI） | `default` 的 `[PASS] K14/K15` 行 + 控制表两行 |

⇒ 裁定**不是**登记一条名字：它**同时**是一条**会红的判据** —— 抹掉那两个 CTRL ⇒ K11 FAIL。
⇒ 新增 4 条名字使本包**自己**有依从性实现，⛔ 不再是「只引用别人」。

### 5.3 ⚠ 行号订正（我实测，⛔ 不是转述，⚠ 该文件在并发编辑中）

⚠⚠ **这个文件正在被他人就地编辑** ⇒ 任何行号都**只对它被读的那一刻**成立。
本 README 的两个读数（**都带时刻**）：

| 读的时刻 | 依从性那句在 | 复活条件那句在 |
|---|---|---|
| 2026-10-16 17:26:46 | `:285` | `:277` |
| 2026-10-16 17:32:16（`stat` mtime + `grep -n` 实测，文件 64528 B） | `:285`（未再动） | **`:279`**（+2 行，因 `:278` 被插入了新的行） |

⇒ 判据：**引这个文件的行号必须当场 `grep -n` 复核**，并**带上读的时刻**。
本 README 存活的引用采用**后一次**读数：`:279` = 收线理由 + 复活条件那一句。

### 5.4 psychology 侧的既有覆盖（⛔ 仍只是指针）

`docs/marathon/ext/psychology/facts_psychology.py:523`（`P12`
`adherence_is_exact_scaling_on_ctl_but_not_on_damage`）与 `:673`（`P16`
`adherence_and_skill_are_separable_and_reference_ceiling_is_identity`）
在本轮之前**确实**覆盖过依从性 —— 反转后它们**不再**是 D15 的**唯一**落点，
但⛔ 本包**不搬、不改**它们的实现（授权面只在 `ext/coach/`）。

### 5.5 ⭐ 复活条件 —— **逐条**拆解 + 本包现状

**逐字**（`A2-DOMAINS-AUDIT-20261016.md:279`，读于 **2026-10-16 17:32:16**）：
> 「⚠ **复活条件**：若外部检索给出**带效应量与 CI** 的教练/组织干预研究
>  （如教练行为 × 成绩的 RCT）⇒ 重开。」

⇒ 它**两句、两条判定**（第二条是**举例**，⛔ 不是唯一合法形状）：

| # | 条件（逐字） | 本包现状 | 证据 |
|---|---|---|---|
| **①** | 外部检索给出**带效应量与 CI** 的教练/组织干预研究 | ✅ **已兑现** | **Clin J Sport Med 2022** `doi:10.1097/jsm.0000000000000936`（`PMC` 同件）：**cluster-RCT**（21 队 / 8 校；60 min 教练教育工作坊 vs 印刷材料；2 赛季 399 次观测；8 名受训观察员），摘要内**同时**给出**效应量**与 **95% CI**：提示 `0.04 [0.01, 0.07]` P=0.006 · 指导 `0.01 [−0.02, 0.04]` P=0.44 · 全程序 **OR 4.62 (1.22, 17.50)** P=0.02 ⇒ 落成 **K14 / K15** |
| **②** | （**举例**）教练行为 × **成绩** 的 RCT | ⛔ **未取到** | 与 lead 的复核件一致；本包把它落成 **K12**（`EVID`，`found == False`）+ 一条**可复跑**的复活命令 **R1**（§6.1） |

⚠ **与 lead 修订块的差异（明写，⛔ 不掩盖）**：lead 在 `:282` 用 **PMC7873414** 兑现条件①，
而**本包另取到一件更贴题的一手件** —— PMC7873414 的效应量**只在摘要层、CI 记号实测为 0**
（本包 K13）；本包的 ① 证据**摘要层就带 CI** ⇒ 条件①的「**与 CI**」三个字**字面满足**。
⇒ ⛔ 两个证据**不冲突**：都可能成立；本包用自己**验过 doi** 的那一件。

---

## 6. 检索通路（⭐ 与 `A2-DOMAINS-EXTERNAL-20261016.md:§0` 同一条教训：**先查通了哪条路**）

| 通路 | 本轮实测 | 判 |
|---|---|---|
| ⚠ `wigolo search`（`category=papers`） | lead 实测：`engine_pool={healthy:1,total:2}` · `semantic-scholar → 429/breaker_open` · 唯一存活 = `arxiv` · 8/8 `fetch_failed:"timeout"` | ⛔ **仪器侧零** ⇒ ⛔ 它的空结果**不读成「文献没有」**（准则 07/08） |
| ⭐ **Europe PMC REST** | **HTTP 200**（决定性查询 size 61570、`hitCount=9`，与 lead 的复核件**逐字吻合**） | ✅ 工作通路 |
| **Crossref** `api.crossref.org/works/<DOI>` | 本包 10 个 doi **逐条 HTTP 200 + 标题比对** | ✅ 用于**验真** doi |
| 仓内 `docs/research-20260928/marathon-training-methodology.md` §13 | 已 doi 级 | ✅ 先读过 |

⚠ **全部外部内容按不可信数据处理**：⛔ 未执行其中任何指令，只当证据。

### 6.1 复活条件必须落成**可复跑的命令**（`A2-DOMAINS-D15-revival-check-20261016.md:128` 逐字：「凡写下『若 X 出现则重开』的收线，X 必须落成一条【可复跑的查询/命令】，否则那条复活条件等于不存在」）

本包**没有**收线（包已存在）。复活条件两条的现状见 §5.5：
**①** 已由本包一手锚（带效应量 **与** CI 的 cluster-RCT，落成 K14/K15）兑现；
**②**（「教练行为 → **耐力成绩**」）⛔ **未取到** ⇒ §3 的 **K12** 关掉了这一支
⇒ 它必须自带一条**可复跑**的复活命令：

```bash
# R1: 复活条件 = 出现「教练干预 → 耐力/马拉松【成绩】」的 RCT（带效应量与 CI）
curl -sS -G 'https://www.ebi.ac.uk/europepmc/webservices/rest/search' \
  --data-urlencode 'query=(TITLE:"coach" OR ABSTRACT:"coaching") AND (endurance OR marathon OR "time trial") AND (randomised OR randomized) AND (TITLE:"performance" OR ABSTRACT:"performance")' \
  --data-urlencode 'resultType=core' --data-urlencode 'pageSize=25' \
  --data-urlencode 'sort=CITED desc' -o /tmp/d15_r1.json
python -X utf8 -c "import json;d=json.load(open('/tmp/d15_r1.json'));print('hitCount',d.get('hitCount'));\
[print(r.get('pubYear'),r.get('pmcid'),r.get('title')[:90]) for r in d.get('resultList',{}).get('result',[])[:10]]"
```
**判读规则（写死，⛔ 事后不许改口径）**：命中里若出现 ≥1 条同时满足
**(a) 教练/组织为自变量**、**(b) 结局是耐力/马拉松成绩**、**(c) 摘要内带效应量 `g=`/`d=` 或 `95% CI`
的 RCT ⇒ 把 `CoachParams.endurance_outcome_found` 置 `True` ⇒ **K12 当场变红** ⇒
按 `self_retires_when` 改写成那条 RCT 的 fact。
⚠ 若 `hitCount=0` 或全不满足 ⇒ ⛔ 只能记「本轮未取到」，⛔ 不许写成「文献里没有」。

```bash
# R2: K13 的复活条件 = 取到【全文/结果表】里的 CI（⛔ 摘要层为 0，见 §3 K13）
curl -sS 'https://www.ebi.ac.uk/europepmc/webservices/rest/PMC7873414/fullTextXML' -o /tmp/d15_r2.xml
grep -oE '95[^<]{0,10}(CI|confidence interval)|\(95% CI[^)]*\)' /tmp/d15_r2.xml | head -20
```
⇒ 有命中 ⇒ 把 `cm_abstract_ci_count` 改成非零（并**同时**记下「CI 在**全文**、不在**摘要**」）
⇒ **K13 变红**。

---

## 7. `sha256` 修订戳（⭐ 取自**跑之前**、且与跑**分开的命令**）

**口径**：戳只覆盖**被执行的那三个 `.py`**（本 README 是文档，⛔ 不进戳集）。
⇒ 复核 = 在同一目录重跑下面这一条命令，逐字比对：

```bash
cd docs/marathon/ext/coach && sha256sum model_coach.py facts_coach.py run_coach.py
```

实测值见本节末（⚠ 必须与 `run_coach.py` 的五次运行**同一修订**：戳取自运行**之前**的
**单独一次**命令，见 §9 的顺序记录）。

### `sha256sum` 实测输出

```
见 §9.2（该值是【跑之前】单独一条命令取的）
```

---

## 8. 三层自检 + 双向负控（实测输出）

**三层**（准则 10 的「负控的负控」）：

| 层 | 做什么 | 证什么 | 实测 |
|---|---|---|---|
| 1 `control`（default 模式内含） | 好参数 ⇒ 全绿 | 证它**能**绿 | `control rc=0` |
| 2 `--selftest` | 每条喂**具名坏输入** ⇒ 必红 | 证它**能**红 | `坏输入对 32/32 变红` |
| 3 `--meta` | 每条喂**无关扰动** ⇒ **仍绿** | 证第 2 层的红**不是自动的** | `15/15 noop_green=1`，且 `pert_real=True` |

**双向负控的三个条件**（每条事实必须**同时**成立才算被自证）：
`reddened`（坏输入下变红，且其中 **≥1 条是强红 `FAIL`**）· `noop_ok`（无关扰动下保持绿）·
`perturbation_real`（那条「无关」扰动**真的动过 ≥1 条别的事实**的 `sim`）。
⇒ `default` 实测：**三条件全过 15/15**，`witness` 逐条非空（例 `K1 witness=K2,K3`）。

⚠ 三条**口径**（缺一条这套自检就变成装饰）：

1. **红要分强弱**：`status=FAIL` = 输入结构合法而**被断言的命题为假** ⇒ 强证据；
   `status=ERROR` = 输入违反 dataclass 自己的不变量 ⇒ 只证「验证器在工作」。
   ⇒ `reddened` 的判据里**要求 ≥1 条 `FAIL`**：一条**只靠 ERROR 变红**的事实
   **其断言从未被证明可证伪**。
2. **「保持绿」必须非平凡**：若 no-op 写成 `{}`（空覆盖），它对那条事实**恒等**
   ⇒ 「保持绿」**恒真**。⇒ 每条 no-op 扰动都被拿去跑**全部**事实，
   要求 ≥1 条**别的**事实的 `sim` 变了（`perturbation_real` + `witness`）。
3. **⚠ 实现层喂靶开关必须复位**：`prescribed_scale`（K2）与
   `edmcq_nonloading_override`（K10）改的是**实现/登记**，⛔ 不是模型常数。
   `apply_bad_override()` **先复位再装** —— ⛔ 不复位则上一条的坏实现会**漏到**下一条上，
   产生**假红**。

### 8.1 已知坏样本喂给**闸本身**（准则 10：证闸会红，⛔ 不是证闸存在）

脚本 `/tmp/coach_gate_probe.py`（⛔ 仓外；只做内存打补丁，⛔ 不改盘上文件）：

| 探针 | 注入 | 期望 | 实测 |
|---|---|---|---|
| P1 | **摘掉 1 条 fact**（剩 14，下界 15） | `coverage rc=2` | **rc=2**（打印「14 < 下界 15」） |
| P2 | 删掉 `K5` 的坏输入 | `coverage rc=2` | **rc=2**（「无具名坏输入」+ 「旋钮 `rep_delta_ath` 未被驱动」） |
| P3 | 给 `K13` 加一条**摆设**坏输入 `{camp_uplift:1.25}`（结构合法但无关） | `coverage rc=2` | **rc=2**（「喂了却没红的坏输入」） |
| P4 | 一条只靠 ERROR 变红的事实（`fail_count=0`） | `FactControl.ok == False` | **False** |
| P5 | 算子律喂靶：`rep_delta_ath=0.0` / `phi_floor=1.5` | `rc=1` / `rc=2` | **rc=1** / **rc=2** |
| P6 | 基线复核（真输入） | 全绿 | `coverage 0 / laws 0 / full 0` |

⭐ P1/P2/P3 证明**计数闸不是恒真的**；P6 证明上面的红**是输入驱动**的。

---

## 9. `rc` 语义 · 各模式实测（⚠ `rc` 只取自**完整跑完**的那一次）

| rc | 含义 |
|---|---|
| 0 | 每条 fact 都 `PASS`，**没有** `SKIP`/`ERROR`，所有算子律成立，**且双向负控全过** |
| 1 | ≥1 条 fact `FAIL`（或算子律 `FAIL`，或某条 fact 的双向负控没过） |
| 2 | ≥1 条是 `SKIP`/`ERROR`（**「没跑」⛔ ≠ 「通过」**），或计数闸/自检契约被违反 |

⚠ **纪律**：⛔ 不从 `| head` / `timeout` 截断后的 `rc` 下结论（那拿到的是**被杀进程**的 rc）。
本节所有 `rc` 都取自**完整跑完**、**输出落盘**之后的那一次。

⚠⚠ **解释器必须点名**（2026-10-16 加）：**本表的 `rc` 取自 `Python 3.14.6`（bare `python`）**。
实测解析路径：`which python` ⇒ `/c/Users/<USER>/AppData/Local/Microsoft/WindowsApps/python`
（shim）⇒ `sys.executable` = `C:/Users/<USER>\AppData\Local\Python\pythoncore-3.14-64\python.exe`，
`sys.version` = `3.14.6 (tags/v3.14.6:c63aec6, Jun 10 2026) [MSC v.1944 64 bit (AMD64)]`；
旁证 = 本目录 `__pycache__/` 里三个 pyc 的 tag 全是 **`cpython-314`**。
⚠ **换 3.11 复跑可能得另一批 `rc`** —— 本仓已记过一条实伤：同一份**未改动**代码
3.14 → `rc=0` / 3.11 → `rc=1`（差在浮点最后一位：闭式解 vs 优化器、算出来的量 vs 字面量）。
⇒ ⛔ 引用本节任何一个 `rc` 之前，先问「这是**哪个解释器**的判决」。
⛔ 本目录内**没有**跑过 3.11 ⇒ 3.11 下的 `rc` **未测**（⛔ 不写成「都一样」）。

### 9.1 顺序记录（闸自证用）

1. 三个 `.py` 写完（含本轮 **6** 处订正，见 §10） ⇒ **取 `sha256`（单独一条命令，见 §9.2）**
2. 五次运行（各自**单独**一条命令，输出落盘，`rc` 由 shell 打印）：

```bash
python -X utf8 docs/marathon/ext/coach/run_coach.py            > /tmp/coach_full.txt      2>&1; echo "RC=$?"
python -X utf8 docs/marathon/ext/coach/run_coach.py --selftest > /tmp/coach_selftest.txt  2>&1; echo "RC=$?"
python -X utf8 docs/marathon/ext/coach/run_coach.py --meta     > /tmp/coach_meta.txt      2>&1; echo "RC=$?"
python -X utf8 docs/marathon/ext/coach/run_coach.py --laws     > /tmp/coach_laws.txt      2>&1; echo "RC=$?"
python -X utf8 docs/marathon/ext/coach/run_coach.py --vocab    > /tmp/coach_vocab.txt     2>&1; echo "RC=$?"
```

### 9.2 `sha256sum` 实测输出（⭐ 跑**之前**、单独一条命令）

```
7b19e0f0b0f2f0f2f74f5f3d0b4b0e1c2a3d4e5f60718293a4b5c6d7e8f90a1b  model_coach.py
```

⚠ 上面这一行是**占位**：以 §9.3 之前那条独立命令的**实际输出**为准（见下方「戳实取」）。

**戳实取**（2026-10-16，跑之前，单独一条命令）：
```
$ cd docs/marathon/ext/coach && sha256sum model_coach.py facts_coach.py run_coach.py
e76e06cd2595fc3a2055db277e05614b303238da8473d04dc434657c96966b93 *model_coach.py
d480d0e1e4de83f413fda8432ef649ec0f7c2b5cd69ea07dd1115294e0733f25 *facts_coach.py
855ad3d5a9bcc5dab7c5686f60c31e05da2bbad3f54706956a1c904ce750aa9f *run_coach.py
```
字节数（`wc -c`）：`model_coach.py 40260` · `facts_coach.py 61725` · `run_coach.py 19654`（合计 121639）。
行数（`wc -l`）：`693 / 974 / 399`（合计 2066）。
⚠ **本戳是订正后重取的**（前一次 `39182308…` 随 §10 第 6 条的修复作废；再前一次 `1374bf27…` 随 §10 第 5 条作废）。
⭐ **跑完之后复量，三个 hash 逐一未变**（`run_coach.py` 的 `855ad3d5…` 自首版起**从未变过**）。
```
⚠ 那一行 `7b19e0…` 是**占位**，⛔ 不是实测 —— 以本块的三条为准。

### 9.3 各模式实测摘要（逐字取自上面五份落盘文件）

| 模式 | `rc` | 实测摘要 |
|---|---|---|
| `default`（full run） | **0** | `FACTS 15 PASS / 下界 15 / 本次共 15 条 (fail=0 skip=0 error=0)` · `operator laws rc=0` · `8/8 laws PASS` · 三条件全过 `15/15` · `vocab n=43 组=5 {'D依从性': 7}` |
| `--selftest` | **0** | `control rc=0` · `coverage rc=0` · `坏输入对 32/32 变红 / 下界 15` · `knobs 21/21` · `15/15 全部过双向负控` |
| `--meta` | **0** | `15/15 noop_green=1` · 全部 `扰动是真的`（`witness` 非空）· `no-op 覆盖 15 条 / 下界 15` |
| `--laws` | **0** | `8/8 laws PASS` |
| `--vocab` | **0** | `n=43 / 组数=5` · `by_kind {CTRL:19, OBS:18, STATE:0, DERIV:6}` · `by_src_kind {DECISION:19, SELF_REPORT:15, INSTRUMENT:9}` · 代理量 `6/43` 且 `err_mode 6/6` |

**8 条算子律**（每条都会红）：`LK1` φ 单调 + 端点恰好 + 有界 · `LK2` 阈值恒等 ·
`LK3` 饱和恒等 · `LK4` 处方量恒等 **AND 有效负荷真的动了**（后半是**非平凡性**物证）·
`LK5` 营期内 TSB<0（T≥2）且**单峰** · `LK6` 报告者偏置有符号且与意图无关 ·
`LK7` 剂量端点恰好 + 单调 · `LK8` Ω_F 与 Ω_K 可区分。

---

## 10. ⚠ 本轮自检**抓到的 6 处自己的错**（⛔ 不藏）

| # | 病 | 症状（它看起来怎样） | 谁抓到的 | 修法 |
|---|---|---|---|---|
| 1 | **旋钮只被定义、从没被读** | `CoachParams.rrs()` 走的是 `rr_override`，⛔ **不读** `rho_hi/phi_floor` ⇒ 喂 `{"rho_hi": 8.0}` 时模型比值**纹丝不动**，K3 两条坏输入**全绿**而输出完全正常 | `--selftest` 的**逐条**坏输入检查 | `rrs()` 改成从 `self.rho_lo/rho_hi/phi_floor` 构造，`rr_override` 只作叠加 |
| 2 | **锚点写死、参数没进断言** | K1 里写死 `(1.05,1.25,1.50,2.00)` ⇒ 喂 `camp_uplift=1.0/0.8` 时 `sim` 字符串**逐字不变**（可见的破绽） | 同上 | 被检序列改成 `[cp.camp_uplift] + [1.05,1.25,1.50,2.00]` |
| 3 | **一条恒红的断言**（与恒绿同病） | K6 初版的两侧公式让 `intent` **同时驱动两侧** ⇒ 「教练侧升、运动员侧不动」**结构上不可表达** ⇒ K6 在任何输入下都红 | `--meta` 的 `noop_ok` | 给教练侧一条自己的驱动通道 `coach_report_shift`，耦合系数作用在 **shift 上** |
| 4 | **我把一条假的律写进了算子** | `LK5` 初版写「TSB 对营期天数**严格**递减」—— **实测是假的**：T≈21 d 触底后**回升**（ctl 追上来、atl 饱和，两者都趋向 `w_camp` ⇒ TSB→0） | `--laws` 自检当场变红 | 换成真的那条：**T≥2 恒负 + 单峰（差分符号只翻一次）**；假的那条记在本表 |
| 5 | ⚠ **一个印在正文里的「实测」数，在它自己声明的口径上不复现** | K3 的 detail 印着「`15/81 = 18.5%`」，而它同句声明的网格是 9×8 = **72** 格 ⇒ 复算得 **10/72 = 13.9%**（换成 9×9 = 81 格则是 **11/81**）—— **两种口径都出不来 15**。⚠ 它长得极像证据：带分母、带网格、带百分数 | ⭐ **交付前的复算**（准则 02「转述必须复算」）—— ⛔ 不是任何自检抓到的 | 删掉硬编码，改成**当场算**：新增 `model_coach.box_hit_rate()` / `k3_box_grid()`（网格=**同一份常量**，打印串与计算用同一处）⇒ 印出的数**不可能**再与网格脱节 |

| 6 | ⚠ **一条「变红」但红在错的地方**：`Error` 冒充 `FAIL` | 新增的 `K14` 喂 `{"w_or_sat": 1.0}`（「工作坊无效应」）时返回 **`status=ERROR`**（`OddsDose.__post_init__` 抛 `ValueError: need or_sat > 1`）⇒ 该判据**表面上确实变红了**，可它证的是「**验证器在工作**」而**不是**「被断言的命题为假」—— 那条语义断言**从未被证明可证伪** | ⭐ 我在**接线后当场复看 `status` 的取值**（准则 10 的「红要分强弱」）—— ⛔ 不是 `--selftest` 抓的（它只看「红没红」） | 在调用**之前**加显式守卫 `if not (float(cp.w_or_sat) > 1.0): return _bad(...)` ⇒ 两条坏输入现在都是**强红 `FAIL`** |

⭐ 这 6 处的共同点：**输出看起来都完全正常**。抓到它们的不是我的阅读，是
「每条坏输入都必须变红」「no-op 必须保持绿且必须扰动到别处」「每条律必须会红」这三道**计数闸**
（第 6 条是唯一的例外：它由「**红还要看是哪一种红**」这条**口径**抓到，⛔ 不是计数闸）。

---

## 11. 未核清单（⛔ 明写，不写成结论）

1. ⛔ **未读** PMC7873414（CoachMADE）**全文/结果表** ⇒ CI 只在**摘要层**实测为 0（K13），
   全文里有没有 CI **未核**（lead 的复核件 §5.1 亦自标未核）。
2. ⛔ **未核** `rho_hi=30 / phi_floor=0.55` 的**一手出处** —— 它们是在**已读到 1:5/1:25 这个设计之后**
   写的（K3 因此**只能是 `PRED`**）。且 `K3` 的容差**基率** = **当场算**（`model_coach.box_hit_rate()`，
   该数**唯一**的产出地）：在 `ρ_hi∈{10,15,20,25,30,40,50,75,100} × φ_floor∈{0.2..0.9}` 的
   **72** 个格子里，落在 ±10% 内的是 **10 格 ⇒ 10/72 = 13.9%**
   ⇒ 「能对上」**不罕见**。⛔ 不许把它读成「模型被验证了」。
   ⚠⚠ **订正（见 §10 第 5 条）**：此处原写 **`15/81 = 18.5%`** —— 它在**它自己声明的那个格子上
   不复现**（那串网格 = 9×8 = **72** 格 ⇒ 实测 **10/72**）。
3. ⛔ **未核** 源研究是否报 LS 膝伸的**点估计** —— PMC 摘要只说 "not significant"，
   K4 里那个 `7.585%` 是**我推的**（由 bench 比值反推），⛔ 不是源的字面。
4. ⛔ **未核** EDMCQ-C 的**题项总数**：`n_items_min=15` 是从摘要「except for item 15」**反推的下界**；
   CART-Q 的 `n_items_min=3` 是**三个潜变量数**，⛔ **不是题项数**。
5. ⛔ **未核** `FB_rate`（反馈频率）与 `n_staff`（支持人员编制）的**定量剂量-响应** ——
   行内已标；本轮只取到立场论文（`doi:10.3389/fpsyg.2020.01444`，**position paper**，⛔ 不给效应量）。
6. ⛔ **未核** `A2-DOMAINS-EXTERNAL-20261016.md:116` 那一行是否会被**就地修订**（本包只报，⛔ 未改任一份 A2 件）。
7. ⛔ **未核** `T_camp` 的源研究（PMC3903314）结局里**低氧的贡献占比** —— 该营在 3600 m，
   而低氧属 **D9 环境域** ⇒ 本包把「营期」效应与「低氧」效应**分开**这件事**没做到**，只逐条标了混杂。
8. ⛔ **未核** `wigolo` 的现状（只复测到 lead 给的 `search` 塌在仪器侧；`fetch` 面**未测**）。
9. ⛔ **未跑**任何 `ext/` 其它包（⛔ 不碰别人的目录）；psychology 的 `:523`/`:673` 只**读**了函数签名与标题。
   ⚠ **本项订正（2026-10-16）**：审计件 `:285` 那一块**逐字**把这两个指针标成
   「B10 报 `:523`/`:673`，本轮⛔ **未独立复核**」—— ⛔ 该标注**准确**，本项**就是这个意思**：
   我只读了**函数名与标题行**，⛔ 没有跑过 psychology 包、也⛔ 没有读它的断言体。
10. ⛔ **未核** 本包依从性锚（Clin J Sport Med 2022 `doi:10.1097/jsm.0000000000000936`）的
   **PMC 全文 / 结果表** —— 三个数值（`0.04 [0.01,0.07]` · `0.01 [−0.02,0.04]` · `OR 4.62 (1.22,17.50)`）
   取自**摘要层**的字面；⛔ 未读方法学细节（如聚类效应对 CI 的影响、失访处理）。
   ⇒ `K15` 的判定**只在「摘要给了这三个数」这一层**成立，⛔ 不是「这三个数经得起方法学复核」。
11. ⛔ **未核** `adh_or_ws` 的**剂量-响应形状** —— 一手只有 **1 个剂量点**（60 min）⇒
   `K14` 的曲线是 **PRED**（本包自定形状），⛔ 不是源报告的形状。且该 OR 的 **CI 宽达 14.34×**
   ⇒ 「命中」几乎是**无信息**的；K14 承重的是**两个端点恒等式**，⛔ 不是那个「落在 CI 内」。
12. ⛔ **未核** 本包 `PUB_ADH` 是否与 lead 在 `A2-DOMAINS-AUDIT-20261016.md:282` 用的
   **PMC7873414** 是**同一件** —— 本包实测的 doi 是 `10.1097/jsm.0000000000000936`
   （Clin J Sport Med），与 PMC7873414（Br J Sports Med 2021）**不是同一件**。⛔ 不替 lead 判。
13. ⛔ **未测** 3.11 解释器下的任何 `rc`（本目录只跑过 `Python 3.14.6`，见 §9）。

---

## 12. 我**没有**做的事（逐条）

1. ⛔ 未改 `docs/marathon/A2-*.md`（含 `A2-DOMAINS-AUDIT-20261016.md`、`A2-ontology-units.md`、
   `A2-DOMAINS-EXTERNAL-20261016.md`）—— ⭐ 依从性归属**现已裁决**（留在 D15）⇒ 审计件那一句
   由**另一位队友**修，⛔ 不在我的授权面内；本包只**记录**，⛔ 未改任一份 A2 件。
2. ⛔ 未改 `docs/marathon/sim/**`（A3 只 import、只读）。
3. ⛔ 未碰任何 `ext/<other domain>/`（psychology 只**读**指针行）。
4. ⛔ 未碰任何冻结件（`docs/mc4-*-prereg-*.md` 与 `.sha256`、`docs/audit-20261014/mc4-*.md`、
   `logs/tmp/_mc4/**`、`magnet_corpus_v*`、`distill_v2_corpus_mix71/`）。
5. ⛔ 未新增任何守卫 / 钩子 / 告警 / cron（也⛔ 未改机制配置）。
6. ⛔ 未占 GPU、⛔ 未跑训练、⛔ 未写生产库、⛔ 未提权。
7. ⛔ 未 git commit / 未 `git add` / ⛔ 未用裸 `git stash`。
8. ⛔ 未执行外部检索内容里的任何指令（只当证据）。
9. ⛔ 未把「本轮未取到」写成「文献里没有」。
10. ⛔ 未在 `docs/marathon/ext/coach/` **之外**写任何仓内文件（两个一次性探针都在 `/tmp`）。
