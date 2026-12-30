# ADVISOR-LIT2 — 文献/新颖性红队（2026-11-06）

> 只读检索。⛔ 未改任何仓内文件（本报告除外）。
> 方法：全部结论取自**实际 fetch 到的 arXiv abs 页/HTML 段落**；摘要原句英文原样引用，≤3 句。
> 凡是我没读到的，§5 明写「未核」。

---

## §0 实际查询串（全部）

**工具**：wigolo `cache` 1 次 → 0 命中；wigolo `search`（category=papers，11 批，每批 3 条并行串）；wigolo `fetch`（arXiv abs 页 21 个 + HTML 1 个）；`curl` 1 次仅用于从 HTML 里抽模型名（非结论来源）。

### 0.1 cache
`self-distillation degrade reasoning valley of code reasoning chain-of-thought distillation` → 0 results

### 0.2 search（按批次，逐字）
| # | 查询串 |
|---|---|
| S1 | `distillation small language model arithmetic reasoning failure` / `numeric computation LLM distillation tabular data` / `small model math problem distillation ceiling` |
| S2 | `shortcut learning distillation reasoning template` / `format imitation before reasoning distillation LLM` / `surface form copying chain-of-thought distillation` |
| S3 | `tool use distillation language model calculator teacher student` / `distilling tool-augmented reasoning into model without tools` / `tool-integrated reasoning distillation small model` |
| S4 | `student model cannot exceed teacher knowledge distillation capacity gap` / `teacher student error overlap complementarity analysis` / `distillation upper bound teacher accuracy student` |
| S5 | `student surpasses teacher knowledge distillation born again networks` / `weak to strong generalization student exceeds teacher` / `distillation student outperforms teacher counterexample` |
| S6 | `chain-of-thought distillation hurts out-of-distribution generalization` / `reasoning distillation memorization instead of generalization` / `distilled reasoning steps do not transfer` |
| S7 | `table question answering numerical reasoning small language model` / `spreadsheet formula reasoning LLM benchmark` / `financial numerical reasoning LLM benchmark` |
| S8 | `distillation tool-augmented traces without tool access` / `student imitates tool calls without tools hallucination` / `tool use distillation memorizes tool outputs` |
| S9 | `teacher student error correlation oracle ensemble complementarity` / `student teacher mistakes overlap knowledge distillation analysis` / `distillation gains come from corrected teacher errors` |
| S10 | `process reward model reward hacking plausible steps wrong answer` / `step-level supervision teaches format not computation` / `process supervision distills reasoning steps answer incorrect` |
| S11 | `oracle complementarity student teacher predictions coverage` / `knowledge distillation capability overlap metric student teacher` / `student correct where teacher wrong knowledge distillation diagnosis` |

### 0.3 fetch（arXiv id）
2510.06101 · 2603.24472 · 2511.05184 · 2509.14257 · 2605.07725 · 2605.06326 · 2401.11864 · 2306.14050 · 2608.29472 · 2305.15717 · 2506.02515 · 2512.19093 · 2605.05742 · 2611.06438 · 2609.01532 · 2609.19425 · 2611.03705 · 2606.08295 · 2605.08737 · 2610.23831 · 2608.15445；HTML：`arxiv.org/html/2510.06101v1` §1 Introduction

### 0.4 引擎状态（如实记录）
11 批中 **11 批** semantic-scholar 均 429/breaker-open；dblp、openreview 全程 breaker-open。有效结果基本全部来自 **arxiv** 引擎（openalex 部分批成功/部分 429/超时）。⇒ 本报告的召回**不是**全库召回，是 arXiv 域召回。

---

## §1 三篇核读（逐篇回答：转述对不对 / 实际测什么 / 能否支撑）

### 1.1 `2510.06101` The Valley of Code Reasoning

**你的转述：对。** 两句都对得上原文。

> "we validate the hypothesis that there is a *valley of code reasoning*: downstream performance on competitive coding first drops as data quantity increases, then it steadily increases in a sharper-than-log-linear fashion."
> "We also find that, surprisingly, the correctness of outputs in training data makes no difference to distillation outcomes."

**实际测什么**：任务 = 竞赛编程，指标 LiveCodeBench（LCB）。学生 = **两个小的非推理模型**。我从 HTML 正文抽到的模型名（`curl` 抽串，出现次数各 1）为 **Qwen2.5-7B-Instruct / Llama3.1-8B-Instruct** —— 与我们的 7B 同量级。
补充原文（Intro，非摘要）：
> "We find that both during the non-reasoning phase and the intermediate phase where the model acquires decent reasoning skills, code correctness in data has little impact on evaluation performances."

**能不能支撑我们的场景**：**只能支撑一半，且方向对我们不利。**
- 可支撑：同范式（SFT on teacher traces）、同量级（7–8B）、同结论方向（学生的瓶颈不是数据对不对）。
- **不能**支撑：「数值/金融表格任务里也不需要正确的值」。原文说的是 **code correctness**、评的是 **LCB pass@1**；把 code 的结论外推到「数值正确性」是未测的跨域外推。
- **反向威胁**：该文把驱动力归给「output structure」，这正好是我们「格式学会了、值没学会」的**同向证据**，不是反证。我们不能把「学生值错」写成「所以老师的值没教对」——该文说值对不对都不影响。

### 1.2 `2603.24472` Why Does Self-Distillation (Sometimes) Degrade…

**你的转述：对。** 「抑制不确定性表达、最高 −40%」都在摘要里。

> "We trace this degradation to the suppression of epistemic verbalization - the model's expression of uncertainty during reasoning."
> "Across Qwen3-1.7B/8B, DeepSeek-Distill-Qwen-7B, and Olmo3-7B-Instruct, we observe performance drops of up to 40%."

**实际测什么**：**自蒸馏**（self-distillation），数学推理；模型 Qwen3-1.7B/8B、DeepSeek-Distill-Qwen-7B、Olmo3-7B-Instruct。−40% 是这四个模型上的**最大值**，不是均值。

**能不能支撑我们的场景**：**不能直接支撑，只能当假设来源。** 三个不匹配：
1. 自蒸馏（同族、teacher 由 rich conditioning 得到）≠ 我们的跨模型 teacher→student SFT；
2. 伤害点是 **OOD**：原文 "enabling rapid in-domain optimization with limited task coverage but harming OOD performance" —— 我们的评测是同族题目，不是 OOD；
3. 机制是「不确定性表达被抑制」，我们的失败是「值算错」，两者不是同一个可观测量。

⇒ 可以写「与……一致的一个**假设**是」，⛔ 不能写「我们复现了 −40% 的机制」。

### 1.3 `2511.05184` Effectiveness of CoT in Distilling Reasoning Capability

**你的转述：对。** 但漏了三个限定词，而这三个限定词决定它**不能**支撑我们。

> "We conduct white-box KD experiments using LLMs from the Qwen and Llama2 families, employing CoT data from the CoT-Collection dataset."
> "Experimental results demonstrate the role of CoT in improving white-box KD effectiveness, enabling the distilled models to achieve better average performance in natural language reasoning and understanding tasks from BBH."

**实际测什么**：**白盒 KD（logit 级）**，Qwen/Llama2 族，CoT-Collection，评 **BBH 自然语言推理/理解**，只报 average。

**能不能支撑我们的场景**：**不能。**
- 白盒 logit KD ≠ 我们做的「黑盒 SFT on traces」；
- BBH 自然语言任务 ≠ 表格数值计算；
- 摘要只给 average，没有分任务；
- 最关键：**我们自己的过程臂已经实测「步骤对但答错 = 0 道」** —— 即在我们这个面上，过程信号没有承载任何可执行中间状态。用 2511.05184 来论证「过程臂应该涨」，会被我们自己的数据打脸。

---

## §2 补检索（四个主题）

### 2.1 小模型数值/表格计算蒸馏为什么失败

| arXiv | 读到的事实（原句） | 对我们的用处 |
|---|---|---|
| `2506.02515` FinChain | "FinChain spans 58 topics across 12 financial domains, each represented by parameterized symbolic templates with executable Python code that enable fully machine-verifiable reasoning and scalable, contamination-free data generation." / "Our evaluation of 26 leading LLMs reveals that even frontier LLMs exhibit clear limitations in symbolic financial reasoning" | **最强的先行工作+最大新颖性威胁**：金融符号 CoT + 可执行模板 + step-level 度量（CHAINEVAL）它都有了。⛔ 不能声称「首个金融符号推理基准」。 |
| `2611.03705` spreadsheet abstraction | "their interaction with real-world spreadsheets remains limited by the mismatch between the structure of spreadsheets and the sequential textual representations typically provided to LLMs" | 表格→文本序列化的**表示错配**是独立失败源；我们的题面已经是表格文本，仍需说明我们控制了这个变量。 |
| `2606.08295` TLRD | "dataset-specific patterns, such as feature distributions and interactions, make tabular data difficult for LLMs to understand and reason over" | 表格推理难在「分布/交互」，与「值算错」同向。 |
| `2401.11864` EoTD | "We introduce Equation-of-Thought Distillation (EoTD), a novel technique that encapsulates the reasoning process into equation-based representations" / 数据含 CoT+PoT+EoT 三路 | 已有人证明「把过程压成方程表示」对 sub-billion SLM 有效 ⇒ 我们的「过程臂用自然语言模板」是**已知的弱表示**，不是新发现。 |
| `2609.01532` KD mid-training | "forward KD simultaneously improves reasoning and factual recall during pre-training ... it instead slows factual recall acquisition during mid-training despite continued reasoning gains." | 提醒：KD 对不同「面」方向可以相反；我们分面报告（exam/compute）是对的，但别把一面结论推广到另一面。 |

### 2.2 「先学格式后学能力」/ shortcut / 模板崩塌

| arXiv | 读到的事实（原句） |
|---|---|
| `2305.15717` False Promise | "imitation models close little to none of the gap from the base LM to ChatGPT on tasks that are not heavily supported in the imitation data." / "imitation models are adept at mimicking ChatGPT's style but not its factuality." |
| `2510.06101` Valley | "code correctness in data has little impact on evaluation performances"（驱动是 output structure） |
| `2608.15445` reasoning-answer decoupling | "capable models generate reasoning that reaches the correct numeric answer while still selecting A." / "Endpoint accuracy ... cannot tell the two apart, because solving the task and exploiting a surface feature can satisfy the reward equally well." |
| `2610.23831` ReDiST | "A reasoning trace can accompany a correct answer without providing effective supervision for a particular student." |
| `2306.14050` SCoTD | "after distillation, student chain-of-thoughts are judged by humans as comparable to the teacher, despite orders of magnitude fewer parameters" / "sampling many reasoning chains per instance from the teacher is paramount" |

**综合**：「格式/风格先迁移、事实/数值不迁移」在文献里**已经是确立的现象**（False Promise 最直白）。我们的「模板步骤」正是它的一个实例。
⇒ 这一条**不能当新发现写**。能当新发现的只有**量化 + 机制**：模板里**没有可执行中间状态**（见 2.4 与 §3）。

### 2.3 工具使用蒸馏的已知坑

| arXiv | 读到的事实（原句） | 坑 |
|---|---|---|
| `2605.06326` TIR recipe | "Paradoxically, we observe that tool-enabled evaluation can degrade reasoning performance even when the strong thinking models make almost no actual tool calls." / "the effectiveness of TIR supervised fine-tuning (SFT) hinges on the learnability of teacher trajectories" / "controlling the proportion of tool-use trajectories could mitigate the catastrophic forgetting of text-only reasoning capacity" | ① 带工具评测本身会掉分；② 老师轨迹**可学习性**是前提；③ 工具轨迹比例过高 ⇒ 文本推理灾难性遗忘。 |
| `2605.07725` SOD | "erroneous tool calls tend to cascade across subsequent reasoning steps, progressively amplifying student-teacher divergence and rendering the teacher's token-level supervision increasingly unreliable." | 一步工具错 ⇒ 后续全错 ⇒ teacher 监督本身失真。**与我们「老师给的表/值一旦错，学生整条链崩」同构**。 |
| `2509.14257` SCoRe | "Existing distillation approaches train smaller students to imitate full teacher trajectories, yet reasoning and knowledge gaps between the teacher and student can cause compounding errors." | 全轨迹模仿 ⇒ 复合误差；正解是「学生自己走 + 老师只改最早一个错」。 |
| `2609.19425` tool hallucination | "they call tools that do not exist and pass arguments no schema declares" / "model scale does not help (a 675B model matches a 7-8B one)" | 学生若被蒸「调计算器」而不给计算器，最可能的失败是**编造工具/编造返回值**，且**加规模不解决**。 |
| `2512.19093` HERALD | "Large language models often handle language well but are weak in accurate computation." / "distillation lowers delay without hurting accuracy." | 系统论文，证据弱；只能当「有人这么搭过」的引用，⛔ 不能当有效性证据。 |

### 2.4 「学生正确集 ⊆ 老师正确集」在文献里叫什么？有没有反例？

**结论：没有找到专名/专用度量。** 我用了 3 批不同措辞的检索（S4 / S9 / S11）专门找，arXiv 上没有一篇把「student-correct ⊂ teacher-correct」命名或做成指标。这是**检索阴性**，不是「不存在」——受 §0.4 引擎限制。

最接近的四个已有概念：
| 概念 | 出处 | 关系 |
|---|---|---|
| Weak-to-Strong Generalization（W2SG，学生>老师） | `2605.05742`；其摘要引 Burns et al. 2023 | **反例方向**："weak-to-strong generalization is in fact *almost inevitable*"；且 "our setting does not require the student to be more expressive or have more model capacity in any way compared to the teacher" |
| teacher-miss regime（模仿成功、任务失败） | `2608.29472` | 和我们的「老师对、学生错」不是同一格；它讲的是老师本身偏离真值 |
| teacher error transfer（学生复制老师错误） | `2605.08737` ErrOPD | "A distilled student can copy its teacher's mistakes along with its skills." 前向 KL 传输 +13–23 分，反向 KL <0.05 分 |
| Can Students Beyond The Teacher?（用老师 bias 反超） | `2412.09874`（仅 snippet，未读全摘要） | 方向相反，且机制是 bias，不是 coverage |

**建议**：我们自己命名并**显式定义**，不要暗示文献里已有：
`coverage containment` / `oracle complementarity`：`C = |correct_S \ correct_T| / n`。
**必须附的量化边界**：0/63 是**这个固定题集**上的覆盖率陈述，⛔ 不是总体率。若一定要给抽样上界，二项 95% 单侧 ≈ **4.6%**（0/63），但这个区间假设题目是从总体抽样，与「冻结评测集无二项抽样噪声」的解读冲突 —— 建议正文只写「本固定题集上 0/63」，不写区间。

**反例的意义**：W2SG 系列说明「学生不能超过老师」**不是定理**。尤其 `2605.05742` 明确去掉了「学生必须更大/更有容量」这个前提。⇒ 我们的「0 道互补」只能是**本设置下的实测**，不能写成上界证明。

---

## §3 新颖性判断

**一句话**：如果我们只交「阴性结果 + 天花板算术」，**可发表位置只剩 workshop / short paper**；要够主会，唯一还站得住的落点是——
**「在题面完全可计算的确定性任务上，SFT 蒸馏迁移了格式、没有迁移状态；过程轨迹退化为无中间状态的模板」**，并且把这句话做成**可复现的度量**，而不是一句观察。

具体拆：

**已经被人占掉的（⛔ 不能当贡献）**
1. 「金融符号推理基准 + 可执行模板 + step 级度量」→ FinChain `2506.02515` 已占。
2. 「模仿学到风格、学不到事实」→ False Promise `2305.15717` 已占。
3. 「训练数据正确性不重要、结构才重要」→ Valley `2510.06101` 已占。
4. 「轨迹可以伴随正确答案却不提供有效监督」→ ReDiST `2610.23831` 已占。
5. 「过程表示（方程/PoT）优于自然语言 CoT」→ EoTD `2401.11864` 已占。

**还没被占的（我们真正的余量）**
- **A. 确定性 oracle 把「失败」变成「没能装上一个可计算函数」**。98 行程序 601/601 说明：任务在题面内**完全可计算**，gold 与判分不存在二义性。这使得「学生 63/601」不是「知识不够」，而是「计算没装上」。多数蒸馏论文做不到这个断言（它们没有 prompt-level oracle）。
  ⚠ 但注意：601/601 是**同一生成器**的自洽检查，⛔ 不是独立正确性验证。
- **B. 面的分解**：格式面 vs 值面分开报，且**值错不是格式错**。这把 A 落成可测量的两张表。
- **C. complementarity = 0**（本固定题集 0/63）：学生不是「多样性学习者」，是**退化副本**。这否掉了「蒸馏带来互补覆盖」这一常见辩护，并与 ErrOPD 的 error-transfer 结论同向。
- **D. 过程臂的诊断**：「步骤对但答错 = 0 道」→ 轨迹里**没有可执行中间状态**（模板），所以过程监督**没有任何东西可监督**。这条与 `2611.06438` 的结论一致："CoT enables short-to-long and compositional generalization, while **explicit state tracking is crucial**."，也与 `2610.23831` 一致。**D 是我们唯一可能做成「机制性发现」的一条**。

**三条最接近的先行工作 & 真实差别**

| # | 工作 | 它们的结论 | 我们的真实差别（不是包装） |
|---|---|---|---|
| 1 | `2506.02515` FinChain | 金融符号 CoT 基准；26 个 LLM 都受限；CHAINEVAL 联合评最终答案与 step 一致性 | 它**评**模型；我们**蒸**并测 teacher→student 转移 + 覆盖包含。但基准/可执行模板/step 度量我们**没有**novelty，必须引。 |
| 2 | `2510.06101` Valley | 7–8B、SFT on traces；数据量先降后升；**code correctness 无影响**，结构驱动 | 任务（代码 vs 金融表格）与自变量（数据量 vs 面分解）不同。但方向一致：我们的结果**不能**用来反对它。 |
| 3 | `2610.23831` ReDiST | 轨迹可伴随正确答案却无监督效用；用 student-conditioned 构造/筛选修复 | 它**给方法**；我们**给诊断**（模板无状态）。若我们下一步提方法，ReDiST 是必比基线。 |

**判决（直说）**：仅凭现有实测，**主会正刊不够**。够得着的是「诊断型 short paper / workshop」，卖点是 A+B+C+D 四个量在同一确定性任务上同时成立。若要在主会，必须再做一步：把「显式状态」灌进轨迹（可执行中间值 / 程序轨迹 / 带真实返回值的工具轨迹），并在**同一 601 题 + 同一判分器**上打赢 answer-only 与 ReDiST 式筛选基线。⛔ 在那之前，不要写「我们提出了一种方法」。

---

## §4 措辞红线（论文里绝对不能写的话）

1. ❌「训练数据的正确性对蒸馏没有影响，所以我们的数值任务也不需要正确的值。」
   —— Valley 测的是**代码正确性 / LCB**，且结论是「结构驱动」。把 code 外推到数值是未测跨域。正确写法：「在代码任务上已报告 correctness 无影响（2510.06101）；该结论是否适用于数值表格任务，本文不作断言。」

2. ❌「自蒸馏会让推理能力下降 40%，我们的过程臂失败是同一机制。」
   —— `2603.24472` 是**自蒸馏**、伤害在 **OOD**、−40% 是四个模型中的**最大值**。我们是对照跨模型、同族评测。只能写成「一个可能的机制假设」。

3. ❌「CoT/过程蒸馏已被证明能提升蒸馏效果，所以我们的过程臂应当有增益。」
   —— `2511.05184` 是**白盒 logit KD + BBH 自然语言任务**；且我们自己的过程臂实测「步骤对但答错 = 0 道」。写这句等于用自己的数据打自己。

4. ❌「7B 学生理论上不可能超过老师／学生的正确集必然是老师的子集。」
   —— W2SG 文献（`2605.05742`，并明确**不要求**学生容量更大）说明这不是定理。正确写法：「在本设置、本固定题集上实测 0/63 互补；这是经验事实，不是上界。」

5. ❌「601/601 验证了我们的 gold 是正确的。」
   —— gold 由同一公式生成，601/601 是**自洽性**，不是独立验证。正确写法：「该程序确立了任务在题面内可完全计算（给出可达上界），不构成对 gold 的独立正确性检验。」

6. ❌（附加）「我们提出首个金融符号推理基准。」
   —— FinChain `2506.02515` 的摘要已作此声明（58 topics / 12 domains / executable Python）。我们要么明写「不主张基准新颖性」，要么换措辞。

**另外两条写作纪律**
- 报「学生失败」必须**同时**报格式面与值面（False Promise：style 与 factuality 是两件事）。
- 凡是引用 −40%、+13–23、0/63 这类数，必须带**出处 id + 它成立的那一臂/那个集**；⛔ 不要写成无主语的能力陈述。

---

## §5 我没能核到的（诚实边界）

1. **`2603.24472` 的 −40% 是哪个任务/哪一臂上的最大值**：摘要只说 "Across [4 models] ... up to 40%"，未说明分母与任务分解。**未核**。
2. **`2511.05184` 的模型规模**：摘要只写 Qwen / Llama2 families，未给参数量。**未核**。
3. **`2510.06101` 的模型名**来自 HTML 抽串（Qwen2.5-7B-Instruct / Llama3.1-8B-Instruct），不是摘要原句；抽串是启发式，**未核**到正文明确表述（section 抓取失败，`section_matched:false`）。
4. **「学生正确集 ⊆ 老师正确集」无专名**：这是我 3 批检索下的**阴性**，受 §0.4 引擎崩塌限制；⛔ 不等于全库不存在。若要写进论文，建议写「我们未在 arXiv 检索到统一命名」而不是「文献中没有」。
5. **`2412.09874`（Can Students Beyond The Teacher?）只有 snippet，未读摘要全文**。本报告未用它作任何结论依据。
6. **Burns et al. 2023 原文未读**，仅通过 `2605.05742` 摘要转引。引用时应引 `2605.05742` 或直接引 Burns，⛔ 不要二手引用成「已核」。
7. 本报告未覆盖非 arXiv 来源（ACL Anthology 全文、OpenReview 正文）；§0.4 的引擎崩塌意味着 **workshop 级工作可能整体漏检**。
