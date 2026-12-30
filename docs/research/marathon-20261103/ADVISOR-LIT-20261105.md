# 文献顾问报告 · 三个阴性结果 vs 2026 年文献

> 2026-11-05 · 只读仓库 + arXiv API。**零 GPU、零付费 API、未改任何仓内文件**（本件除外）。
> ⛔ **证据等级（全文通用）**：**全部外部结论读的是 arXiv Atom 摘要（`<summary>`），没有一篇读全文。**
> 所以下面引的每个数都是**作者自己写进摘要的数**，我**没有**回到表/图核对。凡「读全文才能判」的地方，我标 `[需全文]`。
> ⛔ 本次**没有**用搜索引擎（已知引擎池塌）。全部走 `http://export.arxiv.org/api/query?...`。

---

## 0 · 实际用过的查询串（可复现；⛔ 不是「搜不到」=「不存在」）

| # | `search_query` | 命中 | 用来找什么 |
|---|---|---:|---|
| Q1 | `id_list=2611.05609,2611.06542,2610.19271,2609.34366,2611.06203,2609.32722` | 6/6 全在 | 核你给的六篇 |
| Q2 | `all:"process supervision" AND all:distillation` | 20 | 过程监督 |
| Q3 | `all:"table reasoning" AND all:"small language model"` | **2** | 表格数值 / 小模型 |
| Q4 | `all:"financial" AND all:benchmark AND all:"large language model"` | 452 | 金融基准 |
| Q5 | `all:"distillation" AND all:"teacher" AND all:"capacity"` | 430 | 容量边界 |
| Q6 | `all:"program of thoughts"` | 63 | PoT |
| Q7 | `all:"financial question answering"` | 70 | 金融 QA |
| Q8 | `abs:"surpass" AND abs:"teacher" AND abs:"distillation"` | 415 | 「超过老师」 |
| Q9 | `all:"tool use" AND all:"financial" AND all:LLM` | 22 | 金融工具 |
| Q10 | `all:DocSem OR all:DocInsights` | **9** | ⭐ DocSem 同任务 |
| Q11 | `abs:"process reward" AND abs:"data efficiency"` | 13 | 过程监督 × 数据量 |
| Q12 | `all:"knowledge distillation" AND all:"theoretical" AND all:"student"` | 133 | 理论边界 |
| Q13 | `all:"finance" AND all:"small language model" AND all:"distillation"` | **0** | ⚠ 这个布尔式返回 0，**只说明这串词没有同现**，⛔ 不是「没人做过金融蒸馏」 |
| Q14 | `all:FinanceBench OR all:BizBench OR all:FinQA` | 91 | 金融数值基准 |
| Q15 | `abs:"process supervision" AND abs:"limited"` | 68 | 过程监督的限制 |
| Q16 | `abs:"on-policy distillation" AND abs:"limitation"` | 142 | OPD 限制 |
| Q17 | `all:"tabular" AND all:"program" AND all:"small language model"` | **1** | 表格程序化 |
| Q18 | `abs:"capacity gap" AND abs:"distillation"` | 54 | 容量差 |
| Q19 | `all:"document-grounded" OR all:"document grounded reasoning"` | 133 | 文档接地 |
| Q20 | `abs:"process reward" AND abs:"scaling"` | 163 | PRM 规模 |

---

## 1 · 你给的六篇：逐篇核对

**判决先说**：**六篇全部真实存在，六组数字你一个都没读错。** 但其中 **两篇的结论方向你读反了**（2609.32722、2611.05609），**一篇不该引**（2611.06203），**一篇你漏了它自己的阴性结果**（2609.34366）。

### 1.1 `2611.05609` — On the Generalization Limitation of On-Policy Distillation for Post-RL Consolidation

- 你引的：「OPD 拿老师 96.04–102.73% 的 IND 分，但 OOD 比基座低 2.45–16.25%」→ ✅ **逐字存在**：
  > "Across extrapolative settings, OPD and MOPD reach 96.04-102.73% of their teachers' IND scores. Yet their out-of-distribution (OOD) scores remain 2.45-16.25% below the **base model's**."
- ⛔ **你漏了一个介词宾语**：OOD 的对照是 **base model**，⛔ 不是 teacher。这不是「蒸馏不如老师」，是「蒸馏把**基座原有的 OOD 能力**弄丢了」。这两句能推出的东西完全不同。
- ⛔ **而且这篇的结论不是「不能超过老师」，它明说可以**：
  > "Jointly alleviating these bottlenecks eliminates OOD forgetting in our experiments and **suggests the potential for generalization beyond the teacher**."
- ⚠ 口径：post-RL consolidation（把已 RL 过的老师并进学生）+ Qwen3。你的场景是 SFT/QLoRA 蒸馏，**不是同一件事**。
- **能否当你的支撑**：只能当「蒸馏有 OOD 风险」的引用，⛔ 不能当「蒸馏不能超过老师」的定理。

### 1.2 `2611.06542` — EvoOPD

- 你引的「+2.14pp 数学 / +1.30pp 代码」→ ✅ **逐字存在**：
  > "improving over **the strongest baseline** in each setting by an average of 2.14 percentage points in mathematics and 1.30 points in code."
- ⛔ **「over the strongest baseline」不是「over the teacher」**。这是一个**正向**结果（黑盒 OPD 有效），⛔ 不能拿去支撑阴性结论。
- 口径：Qwen3-1.7B/4B/8B × 数学/代码，6 个 setting。与金融文档数值无关。

### 1.3 `2610.19271` — Outcome-Routed Distillation (dLLM)

- 你引的「老师只在 18.6% 上成功 ⇒ 蒸馏超老师 +6.77pp」→ ✅ **两句都逐字存在**：
  > "The tool-calling teacher succeeds on only **18.6%** of the training prompts. At 24 denoising steps, distillation **exceeds the teacher by 6.77 percentage points**."
- ⚠ **但机制恰好是你最该引的那一条**：超老师发生在**老师大量失败**的地方，且靠的是**verifier 的 outcome 信号**（mixed group 走 REINFORCE；全失败但老师成功才走 KL）。
- ⭐ 把它反过来读，就是你的核心论证：**「超过老师」需要老师有失败质量（headroom）+ 一个独立的验证器**。你的老师 597/601、1,820/1,825 ⇒ **第一项就没有**。
- ⚠ 另有一条更强的数：`routing improves the distilled checkpoint by a further 18.31 points` —— 「超老师」主要是路由/验证器贡献，⛔ 不是蒸馏本身。

### 1.4 `2609.34366` — When Harness Beats Scale, and When Reading Beats Both ⭐ 最接近的一篇

- 你引的「PoT 给 7B +0.282 joint、给 72B ≤+0.005；27B+harness 追平 72B（0.884 vs 0.873）」→ ✅ **逐字存在**：
  > "**PoT added 0.282 joint accuracy to a compact 7B model but at most 0.005 to a 72B model**, and a 27B model with the full harness matched the 72B (0.884 vs. 0.873) at roughly 2.7× fewer parameters and a quarter of the CO₂."
- ⛔ **你漏了它自己最大的阴性结果，而那条对你极其有利**：
  > "On the raster, watermarked test PDFs the same system **collapsed to 13.58% joint (rank 149 of 163)**."
  > "…the leaderboard's bimodality is consistent with **reading quality, not reasoning**, having separated the field."
- ⭐ 这是**同一任务族（DocSem / DocInsights 2026）上的系统报告**。它的主张是「架构 > 规模」，⛔ 不是「蒸馏 > 规模」。**这是你唯一真正的新颖性缺口，见 §3。**

### 1.5 `2611.06203` — BiCG-Net

- 你引的「student exceeds teachers because it learns a new mapping … rather than mimicking them」→ ✅ **逐字存在**：
  > "The student exceeds its teachers because it learns a new mapping from the relative structure of teacher readings to the ground-truth label, rather than mimicking them."
- ⛔ **但这篇是 `cs.CV` 的图像质量评估（target-level IQA）**：11 个老师的集成、**39,482 参数**的学生、靠 in-image differencing 消掉老师偏置。
- ⛔ **不要引。** 在一篇金融/LLM 蒸馏论文里引它，审稿人会读成「你只有跨域类比」。它证不了 LLM 能超老师。

### 1.6 `2609.32722` — Scaling Properties of Same-Family On-Policy Distillation

- ⚠ 你只读到摘要开头，**但你引的方向与它后半段相反**。逐字：
  > "In **every observed weak-to-strong pair, the student's peak gold score exceeds its teacher's own**, so a compact RL expert can transfer capability to a much larger student via OPD."
  > "These laws show that **peak gold score improves with teacher scale only up to roughly the student's scale**, and that **at a matched gold score smaller teachers transfer better**, so a teacher's score alone does not define its supervision value."
- ⭐ 对你**有用**的读法是第二句：**老师规模超过学生规模后不再有边际**。这支持「你的 7B 学生不缺更大的老师」，⛔ 不支持「学生不能超老师」。
- ⚠ 口径：same-family Qwen、RL expert 老师、数学。弱→强（small teacher → big student），与你（大老师 → 小 7B）**方向相反**。

### 1.7 六篇核对小结

| 论文 | 数字对不对 | 你读的结论对不对 | 能不能当你的支撑 |
|---|---|---|---|
| 2611.05609 | ✅ | ⚠ OOD 是 vs **base**，且作者说可能超老师 | 只能撑「OOD 风险」 |
| 2611.06542 | ✅ | ⚠ 是 vs 最强基线、且是**正**结果 | ⛔ 不能用 |
| 2610.19271 | ✅ | ✅ 但机制=老师失败+verifier | ⭐ 反过来用（headroom） |
| 2609.34366 | ✅ | ⚠ 漏了 13.58% 崩塌 | ⭐ 最近邻，见 §3 |
| 2611.06203 | ✅ | ✅ 但跨域（IQA） | ⛔ 不要引 |
| 2609.32722 | ✅ | ⛔ **方向反了**（学生确实超过老师） | ⭐ 用「老师规模在knee之后无用」 |

---

## 2 · 补检索：11 篇（2026 年，全部只读摘要）

| # | arXiv id | 日期 | 一句话 | 与你的关系 |
|---|---|---|---|---|
| S1 | `2607.26952` | 2026-07-29 | **CreditCardQA**：1,800 道真实信用卡协议的数值推理；PoT 稳定增益、**弱基座受益更大**；错误分析说「failures arise **less from arithmetic** and more from misapplied financial rules, missed conditions, and misunderstandings of contractual terms」 | ⭐⭐ 与你「计算面真正算术成分仅 2%」**同构**，且是金融域、CoLM 2026 |
| S2 | `2611.05166` | 2026-11-03 | **When Self-Verification Hurts**（FinRank/Fin-RATE/FinQA）：金融 QA 的错是「把数接到错的 entity / period / unit / accounting concept 上」；CAR 回收 14.6% 漏项、损坏 2.1% 已对项 | ⭐⭐ 把「你的残差不是算术」写成文献语言 |
| S3 | `2609.35833` | 2026-09-24 | **Neurosymbolic Routing**（树莓派 4B/8GB）：确定性求解器路由 **98.3%** vs Program-of-Thought **72.0%** vs 工具调用 agent **58.7%** | ⭐⭐ 「确定性程序 > 小模型 PoT」的超强对照；⛔ 但也是你新颖性的最大威胁之一 |
| S4 | `2609.39013` | 2026-09-30 | **DocSem 另一份系统报告**（EVICALC）：官方 test **8.61% joint / 1,730 题**；公开验证 92.17% 答案准确率（**作者自己说两者不可比**）；失败分析指向 OCR/block 分组把证据并错块 | ⭐⭐ 同一 shared task 的第二篇；证明「证据选择」是主要失败源 |
| S5 | `2610.38383` | 2026-10-28 | **Teacher Bridges**：Qwen3-1.7B←4B，**预注册**比较 no-loss/forward-KL/reverse-KL，`pre-specified tests detected no added accuracy benefit`，三臂在 ±5pp 内等价；作者明确列出**自己的边界**（BF16 推理、4 步后崩） | ⭐⭐ 方法学范本：小规模 OPD 的**预注册零结果**长什么样 |
| S6 | `2605.31191` | 2026-05-29 (v2) | **Student Capacity Moderates KD**：严格协议 + 5 seed 后，只有 R34 学生有显著增益（+0.19/+0.21pp, p<0.05），**R18 学生与 0 不可分**；「architecture dominates KD：+5.5–7.2pp，是最大 KD 增益的 25 倍」；v2 **撤回了 v1 的一条归因** | ⭐⭐ 你的零结果**不是孤例**，且有干净的统计模板 |
| S7 | `2609.22566` | 2026-09-18 | **Do Student LLMs Inherit OOD Robustness?**：蒸馏学生 OOD 退化有两机制（数据伪相关 + 老师不可靠），IWD 重加权在 15/16 OOD 基准最好 | ⭐ 与 2611.05609 同族，给「为什么 OOD 掉」的机制 |
| S8 | `2602.04145` | 2026-02-05 | **Multimodal PRM 的数据效率**：随机子采样下训练**很快饱和** ⇒ 语料冗余极大；BIS 选 10% 数据即达全量 | ⚠ 这条是**正**结果；但反面说明「过程监督缺的常常不是数据量」 |
| S9 | `2607.24273` | 2026-07-27 | **INS-ActBench**（精算，12,050 题）：前沿 LLM 在标准知识上强，但**case reasoning / tool workflows / jurisdiction-sensitive practice 明显弱** | ⭐ 「知识 ≠ 可执行流程」的金融邻近域证据 |
| S10 | `2609.31341` | 2026-09-25 | **DocInsights**：≤8B 本地模型的信息抽取管线；**哪种表示更优随文档类型翻面**；batch 是最大能耗杠杆（−38–85%） | ⭐ 「读的质量决定架构」，与 S4/2609.34366 同一条线 |
| S11 | `2610.27555` | 2026-10-20 | **Can Native Safety Travel**：小老师 → 大学生；学生 utility **48.20%** 远超老师 **27.42%** | ⚠ 又一个「学生超老师」的实例，但口径是**效用**不是准确率 |

⚠ 另有两条看了摘要但**没用**（列出来防你以后自己撞上）：`2611.03953` P²-MOPD（1.7B 恢复 94.7% vs MOPD 80.9%）、`2611.02112` Order-Only OPD（六对师生全胜，最高 +2.9）。两者都是**正**结果，引用时别放错边。

---

## 3 · 新颖性判断（直说）

**如果卖点是「文档接地定量推理面上，确定性程序 vs 7B 蒸馏模型」—— 相对 `2609.34366` 没有新颖性。**

三条理由，逐条给 id：

1. `2609.34366` **已经在同一 shared task（DocSem）上**给出「PoT 给 7B +0.282、给 72B ≤+0.005」。你做的「程序 vs 7B」是它的**同一张图**，只是把「72B」换成了「蒸馏 7B」。
2. `2609.35833` 已经给出更极端的对照：确定性路由 **98.3%** vs PoT **72.0%**，且**更省能**。审稿人会问「你比这多了什么」。
3. `2607.26952` + `2611.05166` 已经把「金融数值失败不是算术，是规则/条件/实体绑定」讲清楚了。你若把这条当发现，会被判为**重复**。

⭐ **唯一还有位置的两块**（都不在「程序赢 7B」上）：

- **(A) 训练信号侧的阴性 + 天花板算术。** 「在这个面上，三种正交干预（剂量 / 过程 / 配方）都不动它；而老师的错误只有 5/1,825 ⇒ **不是训不动，是上方没有余量**」。这条与 `2611.05609`（OOD 侧）、`2605.31191`（容量侧）、`2610.38383`（预注册零结果）**相邻但不同**：他们说的是「蒸馏有损」，你说的是「**在这条面上蒸馏连可学的增量都不存在**」。
- **(B) 机制拆分：残差不是算术执行，是证据绑定。** 你手上已有 5 族分解（4 个连续值族近满熵、`up_streak` 塌缩）+ 平凡基线 51/601。但要变成论文，**必须补一个同前端的消融**：同一检索/同一证据，只换「谁写表达式」。⛔ 没有这个 1-DOF 对照，(B) 只是叙述。

⚠ 还有一条**必须自己先否掉的**：「程序 > 7B」这个结论若来自**不同前端**（程序拿到干净表、7B 拿到原始 PDF），那是 S4/S10 说的**读的质量**差异，⛔ 不是推理差异。`2609.34366` 的 test 崩塌（13.58%）正是这条的实证。

---

## 4 · 审稿人最可能点名「你已经被人做过了」的论文

按威胁度排序（每条给**他们会怎么说**）：

| 排名 | arXiv id | 审稿人的原话（预期） |
|---:|---|---|
| 1 | `2609.34366` | "Harness vs scale on **the same shared task**; PoT +0.282 on a 7B. Your comparison is a subset of Fig. X." |
| 2 | `2609.35833` | "A deterministic solver router already beats PoT by 26 pp at 98.3% on edge hardware. Why is your program arm interesting?" |
| 3 | `2607.26952` | "Financial numerical errors are **rule/condition** errors, not arithmetic — already established on 1,800 credit-card items." |
| 4 | `2611.05166` | "Entity/period/unit/concept attachment failure is already named and measured; your 'evidence binding' is a rename." |
| 5 | `2609.39013` | "A second DocSem system already reports evidence-first, arithmetic-second, with a **lower** official score than yours would be." |
| 6 | `2611.05609` | "OPD's distribution-shift limitation is published; your null is a special case." |
| 7 | `2605.31191` | "KD gains can be statistically indistinguishable from zero under a corrected protocol — this is known." |
| 8 | `2610.38383` | "Pre-registered nulls in small-scale OPD already exist; +4/p=0.627 is the same shape." |
| 9 | `2610.19271` / `2609.32722` | "Students **do** exceed teachers when the teacher has failure mass (18.6%) or in weak-to-strong pairs." |

⭐ **第 9 条是唯一能反打的**：这两篇恰好说明「超老师需要 headroom」。**主动引它们，把 18.6% 和你的 597/601 并排**，比被审稿人拿出来强。

---

## 5 · 最小可发表主张（minimum publishable claim）

**一句话：**

> 在一个冻结的 601 道文档接地定量推理面上，从 **597/601** 的 API 老师蒸馏出的 7B QLoRA 学生只答对 **59/601（9.8%）**，仅比「每族恒报众数」的零能力参照 **51/601（8.5%）** 高 **1.3 pp**；三种正交干预（语料剂量、过程监督、配方）都没有可检出的增益（51 组剂量-反应 **r≈−0.05**；过程臂 **+4 道、McNemar p=0.627、38/601=6.3% 的翻转方向 21:17 对称**）；原因不是训练信号不够，而是**上方没有余量**——老师在四个冻结面上共错 **5/1,825（99.73%）**，准确率口径的最大可赢空间只有 **0.27 pp**。

**它必须靠这几个数支撑（缺一不可）：**

| 数 | 值 | 出处（本仓） | 缺了会怎样 |
|---|---|---|---|
| 学生答题面 | **59/601 = 9.82%**（C₀） | `PREREG-PROCESS-COMPUTE-20261105.md` §9.4 | 没有主读数 |
| 零能力参照 | **51/601 = 8.49%** | 同上（5 族众数，当场算） | 9.8% 会被读成「有一点能力」 |
| 净差 | **+8 道 = +1.3 pp** | 同上 | 主张的核心 |
| 过程臂 | **63/601、+4、p=0.627、21:17、6.3%** | 同上 §9.3 | 「过程不是杠杆」的唯一一手证据 |
| 剂量-反应 | **51 组、r≈−0.05** | `PREREG-PROCESS-COMPUTE` §9.7 | 第二种正交干预 |
| 老师天花板 | **1,820/1,825 = 99.73%**（compute 597/601） | `DECISION-PAPER-CLAIM-CANNOT-BE-ACCURACY-20261105.md` §1 | 没有它，「不是训不动」这句无依据 |

**⛔ 措辞红线（否则主张会被自己的数据推翻）：**

1. **不能说「过程监督没用」**。冻结判决器的官方输出是 `判决 = 判不了（§7 δ 未量）` ⇒ 只能说「**在这个剂量上无可检出增益**」。
2. **不能把 63/601 写成「学生正确率」**。63 是**过程臂 C₁**；C₀ 是 59、N=0 是 30、v7full 是 30。⚠ 你给我的消息里写「学生 63/601」，缺了臂名 —— 落盘前必须点名。
3. **不能把 30/601 与 51/601 的差当能力**：30/601 里 **26 道（87%）出自 `up_streak`**，而该族平凡基线 35.2%，学生 21.3% ⇒ 是**低于常数**。
4. **不能写「课堂上的三个阴性 = 三个独立复现」**：剂量 / 过程 / 配方共用同一评测面与同一学生血统，证据是**同向**而非**独立**（准则 05）。

---

## 6 · 我没核的事（⛔ 不许当已核）

1. **六篇与十一篇全部只读摘要**。摘要里的数我一个都没回表核对；`2609.34366` 的 0.282 是否是 **+28.2pp** 还是 **0.282 的 joint 分数**，需全文表 2 `[需全文]`。
2. **没查 `2609.34366` 与 `2609.39013` 是否是同一 test split**。若是，则「8.61% vs 13.58%」的对比必须同 split 才可写。
3. **601 道里有多少个不同题面**我没查（行业面已知 508 道 → 409 题面）⇒ 若计算面也有重复题面，McNemar 的 b/c 不是独立配对。
4. **`2611.05609` 的 OOD 是 vs base 还是 vs teacher**：摘要写 base，我按字面读，未回正文确认它是否另有 vs-teacher 的表。
5. **Q13 返回 0 结果**：这只说明 `finance ∧ small language model ∧ distillation` 三词未同现，⛔ 不构成「该方向无人做」。
