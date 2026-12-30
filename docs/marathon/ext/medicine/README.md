# D8 医学 / 伤病 / 康复 —— 域包（`docs/marathon/ext/medicine/`）

> 交付人：B3 · 日期：2026-10-16 · 依据：`docs/marathon/A2-DOMAINS-AUDIT-20261016.md`
> 审计结论：**D8 在 A2 里只有状态量（`DAM_*`），控制量为零 ⇒ 整域缺失**。
> 本包补的就是**控制量**与**可证伪断言**，并把它接到 A3 状态 / A4 生存分析上。

**边界（自始未越）**：本目录只写 `docs/marathon/ext/medicine/**`；对 A3 的 `sim/model.py`
**只读单向依赖**；⛔ 未改 A2/A4/A5，⛔ 未新增任何守卫 / 钩子 / 告警。

---

## 1. 文件与运行

| 文件 | 作用 |
|---|---|
| `README.md` | 本文件。中文 VOCAB 全表 + 一手出处 + 未核区 + 检索通道实况 |
| `model_medicine.py` | 三表（状态 `x` / 控制 `u` / 观测 `y`）词表、6 条剂量-响应核、4 个算子族、13 条算子律、生存核。**纯 ASCII** |
| `facts_medicine.py` | 19 条事实（每条带一手出处 · 容差 · **具名坏输入** · **无关扰动**）。**纯 ASCII** |
| `run_medicine.py` | 入口：分母 + 算子律 + 三层自检 + 覆盖闸。**纯 ASCII** |

```bash
python -X utf8 docs/marathon/ext/medicine/run_medicine.py              # 全跑：facts + 算子律
python -X utf8 docs/marathon/ext/medicine/run_medicine.py --selftest   # 每条具名坏输入
python -X utf8 docs/marathon/ext/medicine/run_medicine.py --meta       # 负控的负控
python -X utf8 docs/marathon/ext/medicine/run_medicine.py --laws       # 只跑算子律
python -X utf8 docs/marathon/ext/medicine/run_medicine.py --coverage   # 只跑覆盖闸
```

**退出码**：`0` 全 PASS 且无 SKIP/ERROR 且算子律全过 · `1` 有 FAIL / 律 FAIL / 双向负控未过 ·
`2` 有 SKIP 或 ERROR（**"没跑" ≠ "通过"**）或自检、覆盖契约被违反。

**实跑（本机，2026-10-16）**：

```
run_medicine.py                -> RC=0   19/19 facts PASS (fail=0 skip=0 error=0) · 13/13 laws PASS
run_medicine.py --selftest     -> RC=0   SELFTEST: OK（19 条全过双向负控）· coverage rc=0
run_medicine.py --meta         -> RC=0   META-SELFTEST: OK（19/19 扰动为真）
run_medicine.py --laws         -> RC=0   13/13 laws PASS
run_medicine.py --coverage     -> RC=0   旋钮 49/49 touched · 49/49 REDDENED · VOCAB 组 11/11
（模板对照）ext/recovery/run_recovery.py -> RC=0  16/16 facts PASS（未被本包触碰）
```

---

## 2. VOCAB：**65 条 / 11 组**

| 组 | 条数 | CTRL | OBS | DERIV | 该组要回答的问题 |
|---|---:|---:|---:|---:|---|
| `epidemiology` | 7 | 2 | 4 | 1 | 伤在哪 / 什么组织 / 发生率是怎么定义的 |
| `loadmgmt` | 9 | 8 | 0 | 1 | 周负荷怎么加、窗口怎么切、比值算不算 |
| `rehab` | 6 | 4 | 2 | 0 | 剂量、离心、疼痛闸、康复量 |
| `rtp` | 6 | 5 | 1 | 0 | 回归赛场的**判据、阈值、聚合规则、延迟** |
| `screening` | 5 | 4 | 1 | 0 | 筛什么、多久筛一次、AED/ECG 预案 |
| `cardiac` | 3 | 0 | 2 | 1 | 心脏骤停发生率与致死率 |
| `iron` | 6 | 3 | 3 | 0 | 铁剂剂量/途径/间隔 + 铁状态指标 |
| `vitd` | 3 | 1 | 2 | 0 | 维生素 D 剂量与血清阈值 |
| `reds` | 8 | 2 | 5 | 1 | 能量可用性、月经、骨密度 |
| `doping` | 5 | 4 | 1 | 0 | 禁药分类、TUE、**In-Competition 窗口**、剂量上限 |
| `survival` | 7 | 1 | 2 | 3 | 伤病当 time-to-event：hazard / HR / 生存函数 |
| **合计** | **65** | **34** | **23** | **7** | 另有 `STATE` 1（= A3 的 `DAM_*`） |

**控制量（CTRL）判定口径**：**教练 / 队医能在事前把它下成决定**（写在计划、处方、预案里），
而不是只有事后才知道。34 条 CTRL 的关键几条：

`inj_case_def`（病例定义）· `exposure_def`（暴露怎么算，1000h 的分母）· `growth_cap`（周增幅上限）·
`load_prog`（渐进负荷阶梯）· `ecc_dose`（离心剂量）· `pain_gate`（疼痛闸：能不能继续跑）·
`rehab_vol`（康复量）· `rtp_battery` / `rtp_thr` / `rtp_rule`（回归判据、阈值、**聚合规则**）·
`rtp_delay`（推迟多久回归）· `screen_int`（筛查间隔）· `ecg` / `aed_plan`（预案）·
`iron_dose` / `iron_route` / `iron_int`（铁剂剂量/途径/**间隔**）· `vitd_dose` ·
`ea` / `ei`（能量可用性 / 摄入，即 RED-S 的处方量）· `wada_class` / `tue` / `incomp_win` /
`dose_ceiling` · `d_event`（事件阈值）。

> ⭐ `incomp_win` 与 `dose_ceiling` 是同一件事的两半：禁药规则里 **"什么时候吃"和"吃多少"各是一个控制量**
> —— 见第 6 节 M2。

VOCAB 全表（65 行，含中文译名与 `err_mode`）在本文件末尾 **附录 A**（`sym`/`cn`/单位/`kind`/`group`/
`err_mode` 各列由 `model_medicine.MED_VOCAB` **直接生成**，⛔ 非手抄；中文译名一列由本 README 补）。

---

## 3. 算子族与 13 条算子律（`--laws`，实跑 13/13 PASS）

A3 的恢复面用 Ω_T/Ω_R/Ω_G/Ω_C。本域的四族是：

| 族 | 作用方式 | 为什么本域需要它 |
|---|---|---|
| `Ω_E` 增益 | 剂量 → 乘性改变表现 | 能量可用性、维 D、铁对表现的增益 |
| `Ω_S` 阈值平移 | 剂量 → 平移核的 `d_min`/`d_sat` | 康复进度改变"多大量算超载" |
| `Ω_C` 上限/耐受 | 剂量 → 抬高损伤峰值容忍 | 组织耐受性（渐进负荷的目标） |
| `Ω_I` **发生率密度** | 剂量**只作用在暴露分母上** | 载荷管理最隐蔽的一族：它不改事件数，只改每单位暴露的事件数 |

13 条律逐条会红：L1 剂量-响应单调 + 端点精确；L2/L3 Ω_S 阈值与饱和恒等式；L4a/L4b Ω_I 零剂量恒等 + 单调；
L5 Ω_E 单调；L6 Ω_C 单调（耐受越高峰值损伤越低）；**L7 Ω_S ≠ Ω_E**（同一剂量两种算子必须可区分，
否则"平移"与"增益"是同一个东西）；L8a Weibull 闭式 == 数值积分；L8b Cox HR 恒等（z₁=z₀ ⇒ 1，β=0 ⇒ 1）；
L8c S(t)=exp(−H(t)) 且 S(0)=1 单调不增；L9 RTP 核单调 + 平台后平坦 + 与线性核可区分；L10 耦合窗**包含**
急性窗、非耦窗与之**不相交**。

---

## 4. 与 A4 的桥：**伤病 = time-to-event，因此 hazard 是可算的**

审计要求把 D8 接到 A4 的生存分析/可靠性理论上。本包的接法是**把 A3 的累积损伤状态变成生存观测量**：

1. 取 A3 `damage_series` 的 `.damage` 序列（⚠ 属性是 `.damage`，不是 `.d`）；
2. 定义**首次穿越** `t_event = min{t : damage_t ≥ d_event}` —— 这就是一次"受伤事件"；
3. 除以**暴露定义**（`exposure_def`，1000 小时跑量）得**发生率密度**；
4. 于是标准机器全部可用：Weibull 基线 `λ0=(k/η)(t/η)^(k−1)`、`H0=(t/η)^k`、`S0=exp(−(t/η)^k)`、
   Cox `λ(t|z)=λ0(t)·exp(Σβᵢzᵢ)`、`HR=exp(β(z₁−z₀))`、以及**从已发表的 HR + 95%CI 反解 SE**。

实测：默认参数下 `d_event=25` 给出 1 次事件、196 h 暴露、**5.102/1000h**，落在文献带 **2.5–33.0**（Videbæk 2015）内。
⇒ 本域**不是**一组形容词，而是一个能插进生存/可靠性机器、能算 hazard 的域。这条就是事实 **M19**。

⭐ 关键点：`d_event` **本身是控制量**。每一次发生率的移动都随它走 —— 所以"发生率"永远必须与"事件阈值"同时报出。

---

## 5. 19 条事实

| id | 事实 | tier | 一手出处（作者·期刊·年·卷期页；逐条核验见 **§9b**，全文出处串见 `facts_medicine.py` 的 `PUB_*_SRC`） |
|---|---|---|---|
| M1 | WADA 吸入 β2 上限 **24h 与 8h 同时生效**（3×600µg=1800>1600；2×36µg=72>54） | REPRO | WADA 2026 禁用清单（官方 PDF，本轮取回） |
| M2 | In-Competition 窗口锚在**赛前一天 23:59**：同样 12h 间隔 → 相反判定 | REPRO | 同上 |
| M3 | 心脏骤停致死比例两套分母互相印证（42/59=0.7119 vs 0.39/0.54=0.7222） | REPRO | Kim 2012 NEJM |
| M4 | 筛查产出率：NNS = 1/(0.54e-5) ≈ 185185（马拉松口径 99010） | DERIV | Kim 2012 |
| M5 | 新手发生率 **>2×** 娱乐跑者，且 95%CI 不相交（17.8 [16.7,19.1] vs 7.7 [6.9,8.7]） | REPRO | Videbæk 2015 Sports Med |
| M6 | 最高发部位随轴改变（**发生率 top1=Achilles，患病率 top1=PFPS**）；两轴不可合并 | REPRO | Kakouris 2021 JSHS 10(5):513–522 |
| M7 | **数学耦合**：耦合慢性窗与急性负荷相关 +0.575，非耦合 −0.142（gap 0.717） | REPRO | BJSM 2019（数学耦合） |
| M8 | **比值≈它自己的分子**：corr(急性, 比值)=0.933，随机分母 0.931（\|差\|=0.0025），ewma 0.518 | REPRO | Impellizzeri 2020 IJSPP + JCM 2022 |
| M9 | Nielsen HR 1.59 [0.96,2.66] **反解出 P=.07 与 ~16/202 暴露事件**（无一自由参数）；⚠ 该对比窗口是 **2 周**，且仅 **distance-related** 损伤 | PRED | Nielsen 2014 JOSPT 44(10):739–747 |
| M10 | 三档进步带互不相同，且中档边界 == 核的 (0.10, 0.30) | REPRO | Nielsen 2014 |
| M11 | **LIMIT**：「不优于随机分母」这条主张**只在相关层面成立**，风险层面不成立（见第 8 节） | LIMIT | JCM 2022 |
| M12 | RTP 通过是**合取**（>90 全项通过），不是均值：4 好 + 1 差 ⇒ conj=False / mean=True | REPRO | Grindem 2016 BJSM 50(13):804–808（Delaware-Oslo） |
| M13 | RTP 延迟两个核**可区分**：指数-平台 vs 线性最大差 0.549（第 3 月） | PRED | Grindem 2016 BJSM（同上） |
| M14 | 跟腱渐进负荷阶梯 55%→90% 1RM / 12 周 / **每 2 周重测 RM** | CONFORM | Moreno 2026 PLoS One 21(3):e0342934〔方〕 |
| M15 | 能量可用性：45 零效应、30 饱和 —— LEA/OEA 两臂恰在两端点上 | REPRO | FASEB J 2024 + Front Nutr 2026 + Curr Dev Nutr 2025 |
| M16 | 维 D **非单调**：70,000 IU/wk 比 35,000 更差；缺阈 (25 vs 50 nmol/L) 有争议 | PRED | Owens 2017 MSSE + Owens 2018 Sports Med + Front Endocrinol 2026 |
| M17 | **隔日补铁优于每日**（前提：hepcidin 抑制窗 >24h）；模型臂间比 1.3397 vs Stoffel 发表值 1.3374 —— **报告，⛔ 不声称复现** | PRED | Stoffel 2017 Lancet Haematol 4(11):e524–e533（一手比分）+ Grover 2025 IJH（〔儿〕）/ McCormick 2020 IJSNEM / Alfaro-Magallanes 2022 EJAP（〔正〕）/ Njoku 2026 Blood Adv（〔评〕） |
| M18 | 合并"无性别差"（0.99）与两条**反向**分层效应（0.52 / 1.86）**同真** | REPRO | Sports Med 2020 |
| M19 | 首穿时间 → 发生率密度 5.102/1000h，落在文献带内（**A4 的桥**） | PRED | Videbæk 2015 |

**tier 口径**：`REPRO` 模型输出与独立发表的定量关系一致（无拟合参数）· `CONFORM` 服从发表的参数/阈值
（≠ 复现它）· `CALIB` 只作标定锚（须声明，本包未用）· `PRED` 本模型给出的可检验预测（无文献值，且
⛔ 不打扮成有）· `LIMIT` **本模型的定量局限**，自退役：补上缺口它就变红，`detail` 里逐字写着要改写成 REPRO。

---

## 6. 三条值得单列的结果

**① M7/M8：载荷管理的比值的病是"定义病"，不是"数据病"。**
传统慢性窗**包含**急性窗 ⇒ 分子在分母里被复用一次。这是**定义**的性质，与是否有伤病数据无关：
实测耦合慢性窗与急性负荷相关 **+0.575**，把慢性窗改成不相交的窗后 **−0.142**（gap **0.717**）。
再往前一步（M8）：比值与原始急性负荷相关 **0.933**，而与一个**随机分母**比值相关 **0.931**
（\|差\| = **0.0025**）⇒ 在这个序列上，"比值"与"它自己的分子"数值上不可区分。这就是
Impellizzeri 2020「failing to normalize the numerator by the denominator」与 JCM 2022
「no better than a synthetic ACWR created from a random denominator」的**可执行形式**。

⚠ 事前预测被实测**推翻过一次**，记录在此：原计划押"耦合 vs 非耦合在**比值-急性相关**上分开"，
实测 0.9334 vs 0.9438 —— **几乎相同**，该主张为假。耦合的真实痕迹在**慢性项**（+0.575 vs −0.142），
M7/M8 因此改锚在慢性项上。

**② M2：禁药规则里"什么时候吃"和"吃多少"是两个独立控制量。**
In-Competition 窗口始于**赛前一天 23:59**（不是赛日 00:00）。于是同样 12h 的给药-开赛间隔，
A 场景（09:00 开赛，前一天 21:00 给药）**在窗外**，B 场景（20:00 开赛，当日 08:00 给药）**在窗内**
—— 间隔一样，判定相反。C/D 两点相隔 1 分钟跨过锚点，必须相反。⇒ 给药**时刻**本身是可判定的控制量。

**③ M18：合并估计会摧毁它自己的信号。**
分层 RR 0.52（骨应力，95%CI 0.36–0.76）与 1.86（跟腱，1.25–2.79）**方向相反且各自排除 1**；
等权合并 log RR = −0.0167 ⇒ **HR 0.983**，复现发表的合并 0.99。
⇒「总体无性别差」与「性别特异的伤风险」**同时为真**；按合并值定的政策**两头都不命中**。

---

## 7. 三层自检 + 双向负控 + 覆盖闸（**都实测过会红**）

与 A3 / recovery 同形，且每一条事实必须同时过**三条件**（落成字段，⛔ 不是散文）：

| 条件 | 含义 | 判据 |
|---|---|---|
| `reddened` | 能被喂红 | ≥1 条坏输入进 RED **且 ≥1 条是强 FAIL**（只靠构造器 `ERROR` 变红**不算**证明会红） |
| `noop_ok` | 无关扰动下**仍绿** | 该事实自己的 `NOOP_INPUTS` 全部保持 PASS |
| `perturbation_real` | 扰动是**真的** | 该扰动必须真的改变**至少一条别的事实**的 `sim`（⛔ 否则"保持绿"是空喂换来的恒真） |

**实测（19/19 三条件全过；56 条坏输入 · 19 条无关扰动）**。

**闸自己会不会红？—— 拿已知坏样本喂了一遍（准则 10）**：

| 注入的坏 harness 状态 | 期望 | 实测 |
|---|---|---|
| 删掉某条事实的坏输入表 | coverage 2 | **2** — `!! facts with no named bad input: ['M7']` |
| 把某条坏输入换成**绿着**的 | coverage 1 | **1** — `!! knobs moved ONLY by bad inputs that stayed GREEN (= empty feed): ['wada_8h_cap_ug']` |
| 清空某条事实的无关扰动 | meta 2 | **2** — `M16: noop_count=0 ... [EMPTY FEED ...]` |
| 把某条事实改成**无条件 PASS** | selftest 2 | **2** — `M15: {'ea_lea': 50.0} -> status=PASS  GREEN (!!)` |
| 全部还原 | 全绿 | **0 / 0 / 0** |

**计数闸带下界**（⛔ 否则"塌到 1"也全绿）：`facts ≥ 19` · `VOCAB 组 ≥ 11` · 每旋钮须被**红着的**坏输入动过
（只被绿着的坏输入动过 ⇒ rc=1，「喂了等于空喂」）。

---

## 8. 过程中发现并修掉的两个缺陷（都留在代码注释里）

**① 喂靶键名在两层参数对象里重名 ⇒ 静默落空。**
`acwr_acute` / `acwr_chronic` 同时存在于 A3 的 `M.Params` 与本周期的 `MedParams`。
`apply_override` 起初先查 A3 层，于是 `{"acwr_acute": 14}` **改的是 A3 base**，
`MedParams.acwr_acute` 仍是 7 —— 事实**保持绿**，而覆盖闸**照样把这个旋钮算作"已覆盖"**。
修法：本层优先，并把重名键显式打印（`SHARED_KEYS = ('acwr_acute','acwr_chronic')`），
覆盖闸另加"只被绿着坏输入动过"的判据把这类**假覆盖**钉住。

**② 阈值靠"挑种子"才成立 ⇒ 那不是边界，是优化目标（准则 21）。**
M11 起初断言"风险层面两比值差 ≥ 0.05"，种子 (5,7) 下通过。实测：种子 5 差 **+0.011**、
种子 7 差 **+0.350** —— 即**过/不过完全取决于我选的种子**。已改成断言**整个声明网格的结构**
（种子 1..10 全列出，报中位数与符号分布），并把**挑种子**这件事连同数字写进事实的 `detail`。
同族地，`acwr_random_seed` 这个旋钮**在任何取值下都无法让任何事实变红**（结论对它恒不变）
⇒ 该旋钮已**删除**，负控改为**确定性**构造：用**时间反序**的慢性窗（同一池、同一窗长、配对被打散）。
实测两者几乎一致（corr(急性,随机)=0.942→**0.931**，corr(真,随机)=0.872→**0.866**）。

---

## 9. 外部检索通道实况（⛔ 不把"搜不到"写成"没有文献"）

**两个阶段，都要记下来，因为第二段推翻了第一段的结论。**

**阶段一（本包建模时）**：按要求先用 **wigolo MCP**（`search`）。实测**降级**：返回词典噪声且报
`pool_collapsed`，通道健康度自报 **1/5 healthy**，可用引擎只剩 `bing`。⇒ 改为**直接一手通路**：
**OpenAlex**（`search` / `by_doi`）、**Europe PMC**（`europepmc`）、**Crossref**，并**逐条打印原文句子**再引用。
一处被拦：`bjsm.bmj.com` 返回 `blocked_by_challenge` ⇒ 当时该条**不以页面为据**。
WADA 的 Q&A 页 404 ⇒ 改取**官方 2026 Prohibited List PDF**（S3 逐字引用）。OpenAlex 偶发 HTTP 429 ⇒ 退避重试。

**阶段二（2026-10-16，领队更正通路后）**：⚠ **"wigolo 不通"不等于"没有通路"** —— 内置
**`WebSearch` 实测可用**（返回真文献）。阶段一的 22 条出处**全部用 `WebSearch` 逐条重核**，
结果见 **§9b**。⭐ 这一更正买到了三样阶段一拿不到的东西：
① **作者 / 卷 / 期 / 页**（Crossref 的元数据给不出摘要里的数）；② 三条"仅标题"的**内容**；
③ **两处出处的类型被识别出来是 `editorial`、一处是 `protocol`、一处是立场文、一处带 `Correction`、一处人群不符**
（见 §10 的「出处强度」表）—— 这些在阶段一只看 DOI 是看不见的。

**所有进出仓的检索脚本都在仓外**（`%TEMP%/medlit`），⛔ 未写入本目录。

---

## 9b. 一手出处核验（内置 `WebSearch`，全部查询执行于 **2026-10-16**）

图例：〔研〕原始研究 ·〔综〕系统综述/meta ·〔方〕研究方案 protocol ·〔评〕评论/editorial ·
〔法规〕监管文件 ·〔策〕立场·政策文 ·〔正〕该文另有 Correction ·〔儿〕人群与成人运动员不符。

| # | 事实 | 一手出处（作者 · 期刊·年·卷期页） | 逐字核到的关键量 | 类 |
|---|---|---|---|---|
| 1 | M1 M2 | WADA **2026** Prohibited List, S3（官方 PDF） | salbutamol 上限 **1600 µg/24h**，且任一 **8h** 内不超 **600 µg**；formoterol 上限 **54 µg/24h**，且任一 **12h** 内不超 **36 µg**；salmeterol 200/24h；尿阈 salbutamol **1000 ng/mL**、formoterol **40 ng/mL** | 〔策〕 |
| 2 | M3 M4 | Kim JH, Malhotra R, Chiampas G, et al. **NEJM 2012;366(2):130–140** | 10.9M 参赛者 · 59 例骤停 · **0.54/100000**（95%CI 0.41–0.70）· **42/59=71% 致死** · 死亡 0.39/100000 · ≈1/184000 | 〔研〕 |
| 3 | M5 M19 | Videbæk S, Bueno AM, Nielsen RO, Rasmussen S. **Sports Med 2015;45(7):1017–1026** | novice **17.8 (16.7–19.1)** vs recreational **7.7 (6.9–8.7)** per 1000 h；全距 **2.5–33.0** | 〔综〕 |
| 4 | M6 | Kakouris N, Yener N, Fong DTP. **J Sport Health Sci 2021;10(5):513–522** | incidence **40.2%±18.8** / prevalence **44.6%±18.4**；发生率 Achilles 10.3 · MTSS 9.4 · PFPS 6.3 · PF 6.1 · 踝扭 5.8；患病率 PFPS 16.7 · MTSS 9.1 · PF 7.9 · ITBS 7.9 · Achilles 6.6 ⇒ **11 个常数逐个对上** | 〔综〕 |
| 5 | M7 | Lolli L, Batterham AM, Hawkins R, et al. **BJSM 2019;53(15):921–922**（Epub 2017-11-03） | 共享项造成伪相关 ~0.50（模拟 1000 人 **r=0.52**） | 〔评〕 |
| 6 | M8 M11 | Impellizzeri FM, Tenan MS, et al. **IJSPP 2020;15(6):907–913** | 逐字："an inaccurate metric (failing to normalize the numerator by the denominator **even when uncoupled**)" | 〔评〕 |
| 7 | M8 M11 | Carbone L, Sampietro M, et al. **J Clin Med 2022;11(19):5945** | 随机分母 **ACWRr**（γ~N(1900, 730)）；"no better than a synthetic ACWR … from a random denominator" | 〔研〕 |
| 8 | M9 M10 | Nielsen RØ, Parner ET, Nohr EA, et al. **JOSPT 2014;44(10):739–747** | 874 名新手 / **202 人受伤**；"**>30% over a 2-week period**" vs <10% 的 **distance-related** 损伤 **HR 1.59（0.96–2.66, P=.07）** | 〔研〕 |
| 9 | M12 M13 | Grindem H, Snyder-Mackler L, et al. **BJSM 2016;50(13):804–808** | 判据 "**>90** on all tests"（任一项不过即整体不过）；fail **38.2%** vs pass **5.6%**（HR 0.16, p=0.075）；每推迟 1 月、至 9 月，再伤率 **−51%** | 〔研〕 |
| 10 | M14 | Moreno MJ, Agergaard A-S, et al. **PLoS One 2026;21(3):e0342934** | HLG **3×15@55% → 5×4@90% 1RM**、12 周、**每 2 周以 10RM 重测 1RM**；MLG 全程 55% | 〔方〕 |
| 11 | M15 | Caldwell HG, Jeppesen JS, et al. **FASEB J 2024;38(21):e70157** | OEA **51.9±2.0** vs LEA **22.3±1.5** kcal/kg FFM/d；计时赛 **−7.8%**（−16.8 W） | 〔研〕 |
| 12 | M15 | Garay JL, Sebe JG, et al. **Curr Dev Nutr 2025;9(5):106007** | mean EA **24.5±12.8**；**63%** 满足低 EA（<30 kcal/kg FFM/d） | 〔研〕 |
| 13 | M15 | Bianchi E, Tucci M, et al. **Front Nutr 2026;13:1858754** | mean EA **33.3±7.0**，高于 ~30 但低于最优 45 | 〔研〕 |
| 14 | M16 | Owens DJ, Tang JCY, et al. **MSSE 2017;49(2):349–356** | 46 名精英（42 完成）；**35,000 vs 70,000 IU/wk**；70,000 额外升高 24,25(OH)₂D 且**停药后仍高** | 〔研〕 |
| 15 | M16 | Owens DJ, Allison R, Close GL. **Sports Med 2018;48(Suppl 1):3–16** | ">180 nmol/L" 是**被引述的论点**，而**同一篇作者质疑它**；"screening may be **unnecessary**" | 〔综〕 |
| 16 | M16 | Christie S, Uday S, Hill TR, et al.（ACT NOW Vitamin D）**Front Endocrinol 2026;17:1870408** | 现行阈 = SACN 2016 **<25 nmol/L**；本文主张提到 **<50** | 〔策〕 |
| 17 | M17 | Stoffel NU, Cercamondi CI, et al. **Lancet Haematol 2017;4(11):e524–e533** | 累积分数吸收 隔日 **21.8%** vs 连日 **16.3%**（p=0.0013）；总量 175.3 vs 131.0 mg；连日组 hepcidin 更高 | 〔研〕 |
| 18 | M17 | Grover P, Sampagar A. **Int J Hematol 2025;122(6):893–900** | 隔日组 Hb 升更多、hepcidin 更低、GI 副作用更少；⚠ 对照臂是**每日两次**（标题写 daily）、人群是**儿童**（6 月–10 岁, n=40） | 〔儿〕 |
| 19 | M17 | Alfaro-Magallanes VM, Barba-Moreno L, et al.（IronFEMME）**Eur J Appl Physiol 2022;122(12):2683–2694** | 月经周期影响铁稳态与运动后 hepcidin；⚠ 该文另有 **Correction**（doi:10.1007/s00421-022-05064-5，误放 Fig 1/2） | 〔正〕 |
| 20 | M17 | Njoku F, Gordeuk VR. **Blood Advances 2026;10(17):5914–5915** | ⚠ DOI 解析出来是 **2 页 editorial** ⇒ 只作**评论**，不作数据源 | 〔评〕 |
| 21 | M17 | McCormick R, et al. **Int J Sport Nutr Exerc Metab 2020**（运动员臂，Part 2） | 隔日口服铁：铁蛋白增益可比、**总铁量减半**、GI 不适更少 | 〔研〕⚠**二手通路**（本轮未取到该 DOI 原文页 ⇒ 标未核） |
| 22 | M18 | Hollander K, Rahlf AL, Wilke J, et al. **Sports Med 2021;51(5):1011–1039**（online 2020） | 20.8 vs 20.4 per 100；总 **RR 0.99（0.90–1.10, n=24）**；骨应力 RR(男) **0.52（0.36–0.76, n=5）**；跟腱 RR(男) **1.86（1.25–2.79, n=2）** | 〔综〕 |
| 23 | M14 | Silbernagel KG, Thomeé R, Eriksson BI, Karlsson J. **AJSM 2007;35(6):897–906** | 原文核到："用疼痛监测模型继续跟腱负荷（跑/跳）不显示负效应"；**数字判据仍未在原文/摘要中核到** | 〔研〕 |

**⚠ 三条本轮仍未取得原文的，逐条标出（⛔ 不编）**：

| 未取得项 | 我跑的 query | 处理 |
|---|---|---|
| McCormick 2020 的 DOI 原文页 | `"Efficacy of alternate day versus" iron supplementation athletes hepcidin 2025 randomized` | 断言该文的**方向**由二手通路（多篇综述引用）支持，⛔ 其效应量**不**入任何常数 |
| Silbernagel 2007 的**数字**疼痛判据 | `Silbernagel 2007 American Journal Sports Medicine pain monitoring model Achilles tendon VAS 5 next morning` | 该数字只出现在**二手科普摘要**；原文/摘要里没有 ⇒ 仍记 **UNVERIFIED**，⛔ 不入常数。旁证：一份 2026 方案用 **≤4/10** 的疼痛监测（**不同**出处，⛔ 不可混用） |
| ICON 2019 肌腱术语 | （阶段一 query，本轮未重跑） | ⛔ 未用于任何常数 |

---

## 10. 未核 / 退役区（⚠ 逐条标出，⛔ 不当数字锚）

### 10a. 出去处的**类型**（阶段一按 DOI 看不见、阶段二才看得见）

| 出处 | 类型 | 后果 |
|---|---|---|
| Lolli 2019 BJSM 53(15):921–922（M7） | **editorial（2 页）** | 它给的是**论点与模拟值（r=0.52）**，⛔ 不是一组观测数据；M7 用的是"共享项在**定义上**存在"这一性质 + 本模型自己的量，⛔ 不把 r=0.52 当被复现的对象 |
| Njoku & Gordeuk, Blood Advances 2026;10(17):5914–5915 | **editorial** | 降级为**评论**，⛔ 不作数据源（原「仅标题」标记现已解析成"是评论，本来就不该取数"） |
| Christie 2026 Front Endocrinol 17:1870408（M16） | **立场/政策文** | 它给的是**阈值之争本身**，⛔ 不给"哪个阈对"的答案 ⇒ 落在 `err_mode` 里，⛔ 不当测量 |
| Moreno 2026 PLoS One（M14） | **protocol（尚未出结果）** | tier 只能是 **CONFORM**（服从其处方参数），⛔ **不是** REPRO（没有可比的结果量） |
| Alfaro-Magallanes 2022 EJAP（M17） | **带 Correction** | 该文图 1/2 曾错发 ⇒ ⛔ 不从其图取任何数；只作机制引用 |
| Grover 2025 Int J Hematol（M17） | **人群/对照不符** | 儿童 + 对照为每日两次 ⇒ 只支持**方向**，⛔ 不供成人运动员效应量 |

### 10b. 仍未核 / 仍争议的条目

| 条目 | 状态 | 说明 |
|---|---|---|
| Silbernagel 2007 的**疼痛监测数字判据**（VAS ≤5 + 次日晨判定） | **仍 UNVERIFIED（但已收窄）** | 论文与**模型名**已核（AJSM 2007;35(6):897–906）；⚠ 但那个数字**只出现在二手科普摘要**，原文/摘要里没有 ⇒ ⛔ 本包**未**把它写进任何常量或事实。旁证仅到"2026 方案用 ≤4/10，且出处不同" |
| 铁的三条 + M17 的定量比较 | **部分核到，且新增了一条"报告而非声称"的界线** | Stoffel 2017 给出唯一可比的**臂间比 21.8/16.3 = 1.3374**；本模型默认参数下 **1.3397**（差 0.0023）。⚠ **但不称复现**：抑制因子是本模型的自由常数（`iron_absorbed_total` 里的 **0.35**），而该比率对它极敏感（实测 supp 0.20→0.50 时 比值 **2.1875→0.9655**，约 −6.8/单位）⇒ 除非该常数先于比较被钉住，这只能是巧合。此段已逐字落进事实 M17 的 `sim`/`detail` |
| 维生素 D 缺乏阈值 | **有争议（已带出处）** | SACN 2016 **<25 nmol/L** vs Christie 2026（ACT NOW）主张 **<50 nmol/L** ⇒ "缺不缺"随**选哪个权威**翻转。此**约定**作为 `err_mode` 携带，⛔ 不当测量 |
| `A2 :157` 的 80/20 | 已在 A2 声明为**观察性** | 本包**未**把它改写成因果或控制量 |
| M11 自退役 | **LIMIT** | `self_retires_when`：JCM 2022 的主张被**指明比较层面**，或出现 ≥3× 更长的负荷序列（≥588 天） |
| M5 / M6 / M15 / M16 的 pub-only 对比 | 已用**模型侧量**或**内部一致性**锚住 | 纯文献对比若不带可失败对象就是恒真；已逐条改成"喂同组即塌"或"两个分母必须互证" |

---

## 11. ASCII 决策（显式记下，⛔ 不是静默分歧）

模板 `ext/recovery/*.py` 内含中文**字符串字面量与注释**。本包交付约束为「**代码纯 ASCII**」
⇒ 三个 `.py` 文件**全部纯 ASCII**（英文标识符 / 组名 / 打印标签 / 注释）。
⚠ 代价：`run_medicine.py` 的**打印语言是英文**，与模板的中文输出不同形 —— 但**结构与字段名逐一同形**。
中文**译名**放在本 `README.md`（`.md` 不是代码）—— 即附录 A 的「中文」一列；
⚠ 代码里 `V.cn` 字段本身**仍是英文释义**（受同一条 ASCII 约束），附录 A 把它逐字并排打出来，
⇒ 谁要换成中文，按名对拍即可（两列都在）。
实测：`model_medicine.py` / `facts_medicine.py` / `run_medicine.py` 非 ASCII 字节 **0**、控制字节 **0**。

---

## 12. STOP 判决

**STOP-1 不成立。** 判据是"列不出控制量"，而本域列得出**34 条 CTRL**：渐进负荷上限与阶梯、康复剂量与
疼痛闸、RTP 判据/阈值/**聚合规则**/延迟、筛查面板与间隔、铁剂剂量/途径/**间隔**、维生素 D 剂量与停药、
能量可用性目标、WADA/TUE 剂量上限与**给药时刻**、事件阈值。
⇒ 域包**交付完成**，⛔ 未触发 STOP-1 收线。

STOP-2 / STOP-3 不适用（本轮未出现"新一轮外部检索无新名字"的情形，见第 9 节列出的新增来源）。

---

## 附录 A —— VOCAB 全表（65 条）

> 除「中文」一列外，其余各列（`sym` / `cn` / 单位 / `kind` / `group` / `err_mode`）**逐字由
> `model_medicine.MED_VOCAB` 生成**，⛔ 非手抄 —— 手抄 65 行必然与代码漂移。
> ⚠「中文」一列是本 README 补的**译名**；代码里的 `cn` 字段因「代码纯 ASCII」约束是**英文释义**
> （两列都保留，便于将来有人把 `cn` 换成中文时按名对拍）。

| # | `sym` | 中文 | 代码里的 `cn`（英文释义，逐字） | 单位 | kind | group | err_mode |
|---:|---|---|---|---|---|---|---|
| 1 | `inj_site` | 损伤解剖部位 | injury anatomical site | site | OBS | `epidemiology` | site coding depends on the case definition in use |
| 2 | `inj_tissue` | 受损组织类型 | injured tissue type | class | OBS | `epidemiology` | overuse vs acute is retrospective; recall biases toward memorable events |
| 3 | `inj_case_def` | 把什么算作一次损伤（病例定义） | case definition used to COUNT an injury | days lost | CTRL | `epidemiology` |  |
| 4 | `exposure_def` | 暴露怎么计（每次训练的小时数） | exposure definition counted per session | h | CTRL | `epidemiology` |  |
| 5 | `inc_rate` | 每 1000 小时跑量的发生率 | incidence per 1000 h of running | n/1000 h | DERIV | `epidemiology` |  |
| 6 | `prev` | 损伤患病率 | injury prevalence | 1 | OBS | `epidemiology` |  |
| 7 | `inc_overuse` | 过度使用伤占比 | overuse share of injuries | 1 | OBS | `epidemiology` | single-source retrospective coding; both directions |
| 8 | `wk_load` | 周训练负荷处方 | weekly training load prescription | AU/wk | CTRL | `loadmgmt` |  |
| 9 | `acwr_rule` | 急慢性负荷比（ACWR）规则 | acute:chronic workload ratio rule | 1 | CTRL | `loadmgmt` | a ratio whose numerator is re-used in its denominator is mathematically coupled (fact M7) |
| 10 | `acute_win` | 急性窗长度 | acute window length | day | CTRL | `loadmgmt` |  |
| 11 | `chronic_win` | 慢性窗长度 | chronic window length | day | CTRL | `loadmgmt` |  |
| 12 | `wr_coupled` | 急性窗是否嵌在慢性窗内（耦合） | is the acute window INSIDE the chronic window | bool | CTRL | `loadmgmt` |  |
| 13 | `mono` | 训练单调性 | training monotony | 1 | CTRL | `loadmgmt` |  |
| 14 | `strain` | 训练应变 | training strain | AU | CTRL | `loadmgmt` |  |
| 15 | `growth_cap` | 周负荷增幅上限 | weekly progression cap | fraction/wk | CTRL | `loadmgmt` |  |
| 16 | `acwr_val` | ACWR 数值 | ACWR value | 1 | DERIV | `loadmgmt` |  |
| 17 | `load_prog` | 渐进负荷处方（%1RM/周） | progressive loading prescription | %1RM/week | CTRL | `rehab` |  |
| 18 | `ecc_dose` | 离心训练剂量 | eccentric exercise dose | sets x reps | CTRL | `rehab` |  |
| 19 | `pain_gate` | 疼痛监测闸（能否继续跑） | pain-monitoring gate | VAS + next-morning rule | CTRL | `rehab` |  |
| 20 | `rehab_vol` | 康复期维持的训练量 | training volume maintained during rehab | km/wk | CTRL | `rehab` |  |
| 21 | `isom_test` | 等长收缩力量测试 | isometric strength test | N | OBS | `rehab` | joint angle and warm-up change the number; not interchangeable across clinics |
| 22 | `func_score` | 患者自评功能评分 | patient-reported function score | score | OBS | `rehab` | ceiling effect near full recovery; patient expectation biases upward |
| 23 | `rtp_battery` | 回归赛场（RTP）测试组合 | RTP test battery composition | test list | CTRL | `rtp` |  |
| 24 | `rtp_thr` | 每项测试的通过阈值 | RTP pass threshold per test | score | CTRL | `rtp` |  |
| 25 | `rtp_rule` | 合取 vs 均值 的通过规则 | conjunctive vs mean pass rule | bool | CTRL | `rtp` |  |
| 26 | `rtp_delay` | 术后到回归的延迟 | delay from surgery to return | month | CTRL | `rtp` |  |
| 27 | `rtp_level` | 回归等级 | return level | level 1-4 | CTRL | `rtp` |  |
| 28 | `reinjury` | 再伤率 | reinjury rate | 1 | OBS | `rtp` |  |
| 29 | `pps_plan` | 赛前筛查方案 | pre-participation screening plan | panel | CTRL | `screening` |  |
| 30 | `screen_int` | 筛查间隔 | screening interval | month | CTRL | `screening` |  |
| 31 | `ecg` | 是否含 12 导联心电图 | whether 12-lead ECG is included | bool | CTRL | `screening` |  |
| 32 | `aed_plan` | 赛道医疗应急/AED 预案 | on-course medical response plan | plan | CTRL | `screening` |  |
| 33 | `syncope_hx` | 本人或家族晕厥史 | personal/family history of syncope | bool | OBS | `screening` | both: under-reported (denial) and over-reported (anxiety) |
| 34 | `ca_inc` | 心脏骤停发生率（每 10 万参赛者） | cardiac arrest incidence | per 100000 participants | OBS | `cardiac` |  |
| 35 | `ca_fatal` | 心脏骤停的病死率 | case fatality of cardiac arrest | 1 | OBS | `cardiac` |  |
| 36 | `nns` | 需遇到多少人才撞上 1 例事件 | number needed to encounter one event | n | DERIV | `cardiac` |  |
| 37 | `iron_dose` | 铁剂剂量 | iron supplement dose | mg elemental | CTRL | `iron` |  |
| 38 | `iron_route` | 铁剂给药途径 | iron route | oral/IV | CTRL | `iron` |  |
| 39 | `iron_int` | 铁剂给药间隔 | iron dosing interval | day | CTRL | `iron` |  |
| 40 | `hepcidin` | 铁调素 | hepcidin | nmol/L | OBS | `iron` | assay-dependent reference range; single time point misses the diurnal peak |
| 41 | `ferritin` | 血清铁蛋白 | serum ferritin | ug/L | OBS | `iron` | FALSELY HIGH in inflammation/infection (a low iron store can hide) |
| 42 | `hb` | 血红蛋白 | haemoglobin | g/L | OBS | `iron` | stays normal in iron-deficient non-anaemic states => underestimates the gap |
| 43 | `vitd_dose` | 维生素 D 补充剂量 | vitamin D supplement dose | IU/wk | CTRL | `vitd` |  |
| 44 | `s25ohd` | 血清 25(OH)D | serum 25(OH)D | nmol/L | OBS | `vitd` | assay-standardisation differs between labs; season drives the value more than the dose |
| 45 | `vitd_tox` | 维生素 D 毒性阈值 | vitamin D toxicity threshold | nmol/L | OBS | `vitd` | the deficiency cut-off is disputed between authorities => the screening verdict flips with the authority chosen |
| 46 | `ea` | 能量可用性目标 | energy availability target | kcal/kg FFM/day | CTRL | `reds` |  |
| 47 | `ei` | 能量摄入 | energy intake | kcal/day | CTRL | `reds` |  |
| 48 | `eee` | 运动能量消耗 | exercise energy expenditure | kcal/day | OBS | `reds` | wearable EE is biased by mode and intensity; under-reporting of intake and over-reporting of EE compound |
| 49 | `lea` | 低能量可用性标记 | low energy availability flag | bool | DERIV | `reds` |  |
| 50 | `lea_thr` | 低能量可用性阈值 | low-EA threshold | kcal/kg FFM/day | OBS | `reds` | a hard cut-off applied to a continuous, noisy quantity => misclassifies both ways near the line |
| 51 | `rmr_ratio` | 静息代谢率比值 | resting metabolic rate ratio | 1 | OBS | `reds` | prediction equation choice moves the denominator; a low ratio is neither sensitive nor specific |
| 52 | `menstr` | 月经状态 | menstrual status | class | OBS | `reds` | self-report; hormonal-contraception users are systematically misclassified |
| 53 | `bmd` | 骨密度 | bone mineral density | g/cm2 | OBS | `reds` | site selection and machine change the number; a single Z-score hides the trajectory |
| 54 | `wada_class` | 禁药分类是否适用 | prohibited class applicability | class | CTRL | `doping` |  |
| 55 | `tue` | 治疗用药豁免（TUE） | therapeutic use exemption | bool | CTRL | `doping` |  |
| 56 | `incomp_win` | In-Competition 窗口 | in-competition window | time | CTRL | `doping` |  |
| 57 | `dose_ceiling` | 吸入剂允许剂量上限 | permitted inhaled dose ceiling | ug/24h | CTRL | `doping` |  |
| 58 | `sample` | 尿药浓度 | urine drug concentration | ng/mL | OBS | `doping` | hydration and timing shift the concentration at a fixed dose => a threshold can be crossed without any dose change |
| 59 | `dmg_state` | A3 累积损伤状态 | A3 cumulative damage state | AU | STATE | `survival` |  |
| 60 | `tte` | 到受伤事件的时间 | time to injury event | day | OBS | `survival` |  |
| 61 | `censored` | 删失指示 | censoring indicator | bool | OBS | `survival` |  |
| 62 | `haz` | 风险率（hazard rate） | hazard rate | 1/day | DERIV | `survival` |  |
| 63 | `hr` | 风险比（hazard ratio） | hazard ratio | 1 | DERIV | `survival` |  |
| 64 | `surv` | 生存函数 | survival function | 1 | DERIV | `survival` |  |
| 65 | `d_event` | 事件损伤阈值 | event damage threshold | AU | CTRL | `survival` |  |
