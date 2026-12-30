# Related Work · 十一槽已填（首轮六槽 2026-11-03 23:30 · 二轮五槽 2026-11-03 23:42，均由我本人逐篇打开）

> ⭐ **状态变更（首轮）**：原为「框架」。**2026-11-03 23:28–23:40 我自己检索并逐篇打开六个源**，
> 每个槽只填**我在页面上读到的那句话**（记在 §R.6 的核对表里）。
> ⭐ **状态变更（二轮）**：`lit-sweep` **已在本会话内交回**一张 30 条的表（⚠ 它到达的时刻我**没有记**，⛔ 不编）。
> 我**只用了我自己再次 `fetch` 取回正文的那 5 篇**（§R.5 的 `#7`/`#10`/`#8`/`#9`/`#6`）。
> ⚠⚠ **其中 4 篇（`#7` `#8` `#9` `#10`）命中的是【本地缓存】**（`fetch_method: cache`，`cached_at` 15:05:30–15:08:59），
> **只有 `#6` 是当场走 http**。⇒ 这 4 篇我读到的**是缓存里的那份 abs 页**，不是刚刚回源取的。
> ⚠ 缓存由谁、在 15:05 写入，**我未核** ⇒ ⛔ 不据此写任何「谁先读到」的先后关系。
> ⚠ **它表里其余 25 条⛔ 一条都没有进稿** —— 我读的是它的**转述**，不是原文。
> ⚠⚠ **二轮里有一篇推翻了我自己上一轮写下的新颖性声明**（`#10` PoPE 已有「保留形式、消融内容」的安慰剂臂）
> ⇒ 见 R.2.5 的订正。⛔ 这条不改，审稿人一搜就会抓到。
> ⛔ 仍守原规矩：**没亲自打开的不许进稿** —— `Fagerland 2013` 首轮打不开（反爬 + 303 重定向），
> 因此**当时没有**被引用；`Dietterich 1998` 被 `lit-sweep` 标为「bot 拦截」⇒ **同样不进稿**。
> ⭐ **2026-11-04 14:2x 更新**：`Fagerland 2013` **已打开**（走 Europe PMC 全文 XML，绕开 Springer 的 303），
> 现有摘要级引文，见下表 `#11`；`Dietterich 1998` 仍被拦（第三次尝试，见 R.6 的失败记录）⇒ **仍不进稿**。
> ⛔ 不许拿不相关的文献凑数：某一桶搜不到，就写「未找到」，并在正文里**不设该桶**。
> ⚠ **二轮五篇我只读了 `abs` 页的摘要**（未读全文）⇒ 状态列一律写 `✅ 已开·仅摘要`，
> 与首轮六篇（读过正文页）在**证据强度上不同级**，⛔ 不许混称「已读全文」。

---

## R.0 这一节要服务的五条本文主张

编号与 Methods（§3）一致：

| # | 本文主张 | 它需要一个什么样的「前人位置」 |
|---|---|---|
| 1 | 原样题面下学生领先 **99/508**；写进工具契约后翻成老师领先 **13** ⇒ 「超越」是**题面条件的产物** | 有人在**别的域**观察到「格式/措辞变化能翻转两个模型的相对次序」吗？若有 ⇒ 本文是**同现象在金融工具调用上的强案例 + 可识别的机制** |
| 2 | 等长占位负控把「变长/变显著」排除（老师 p=0.76；学生 0:5、p=0.063） | 有没有人已经用过**等字数占位**做这种负控？若少见 ⇒ 这是本文的**方法学贡献** |
| 3 | 构建期语料闸用**两把尺子**：训练语料每型 100%；对照臂要求坏 ID 集与参考臂**完全相等** | 语料自评（self-consistency scoring）与**对照臂血统一致性**在既有工作里是怎么处理的？⇒ 支撑「第二把尺子是被数据逼出来的」 |
| 4 | `completion_tokens` 倍率 5.4–6.3×，但**总计费**只有 1.26×（题面占大头且两边同一段文本） | 成本对比的**口径混乱**在文献里是怎么呈现的？⇒ 支撑「输出侧倍率不是成本」 |
| 5 | 评测尺本身有缺陷：金标必须与工具声明的**取值域相交**；题面例句可能就是金标串 | benchmark / rubric 缺陷的已知类型（label noise, unspecified output space, answer leakage in prompts） |

---

## R.1 六个主题桶（结构先定；**六桶证据状态已全填**，逐桶见下表）

| 桶 | 名字 | 在正文里的作用 | 证据状态 |
|---|---|---|---|
| A | 知识蒸馏与 teacher→student 能力迁移 | 交代本文的**模型对**（7B 学生 / 更强老师）不是自造的设定 | ✅ `#2` |
| B | 提示词格式与措辞敏感性 | 主张 1 的**上位现象**；⚠ 二轮补 `#6`（含**反向**证据：那种敏感度可能只是判分器伪影） | ✅ `#1` `#6` |
| C | 基准污染 / 记忆 vs 泛化 | 解释「学生为什么在原样题面上赢」：**记忆**，不是规则 | ✅ `#3` |
| D | function calling / 工具契约遵循 | 本文的**任务面**；契约缺口是这个域的特有缺陷；二轮补 `#7`（**最近的邻居**）与 `#8`（格式指令遵循基准） | ✅ `#4` `#7` `#8` |
| E | 金融域 LLM 基准 | 为什么选 A 股工具调用，而不是通用 benchmark | ✅ FinEval |
| F | 对照实验方法学（负控 / 精确检验 / 成本口径） | 主张 2、3 的方法学立足点；二轮补 `#10`（安慰剂先例）与 `#9`（token≠成本） | ✅ `#5` `#9` `#10` |

---

## R.2 「本工作的位置」——句子骨架（原 **5** 条 ＋ 二轮**新增 3** 条 = 8 条；另有 **5 处**二轮补写落在 1–5 里）

> 每条骨架**只写形状**，`【#n】` 是引用槽。⛔ 在槽填上之前，这句话**不许进正文**。
> ⚠ 二轮的 `#6`–`#10` **只读了摘要**（见文首）⇒ 正文里只能引摘要说过的那部分。

1. **相对桶 B**：已有工作报告了提示格式/措辞会改变绝对分数，且**格式排名在模型之间只弱相关**
   【#1 Sclar 等, arXiv:2310.11324】；⚠ **但这一现象本身受到质疑**——【#6 Hua 等, EMNLP 2025】
   认为相当一部分「题面敏感度」是**启发式判分的伪影**（对数似然打分、刚性答案匹配），换 LLM 判官后方差大幅下降。
   ⇒ 本文的不同有两层：① 我们量的是**两个模型的相对次序**（不是单个模型的绝对分）；
   ② **我们正面回应 #6 那条反驳**：本文的判分是**工具层执行 `args_any` 精确匹配**，金标里**本来就有正确答案**，
   且翻转是**单边**的（老师 4:106、学生 11:1）⇒ 不是「同义改写被判错」那一类伪影（详见 R.3 新的第 4 问）。
   ⚠ 但这一层回应**只在本文这一格上成立**，⛔ 不许据此说「#6 说的现象不存在」。
2. **相对桶 A**：蒸馏工作通常比较**蒸馏前后**的同一模型【#2 Gu 等, MiniLLM, arXiv:2306.08543】；
   本文比较的是**学生 vs 老师**在同一批题上，且**两边题面可独立操控** —— 这才让「题面条件」成为可分离的自变量。
3. **相对桶 C**：污染工作主要针对**预训练/评测集重叠**【#3 Carlini 等, arXiv:2202.07646】；
   本文观察到的「记忆」发生在**蒸馏得到的权重**上，且**只在这批题面下生效**（换题面即失效）—— 这是一个可操作的**反污染探针**。
4. **相对桶 D**：工具调用评测通常把「工具 schema」当作题面的一部分固定不变【#4 Patil 等, Gorilla, arXiv:2305.15334】；
   ⚠ 而「参数描述里写的格式要求」本身**早已被承认为一条独立的评测轴**【#8 Skripko, IFEval-FC, arXiv:2509.18420】：
   该基准把可验证的格式指令直接写进 JSON schema 的 description（750 例，**完全算法化判分**），
   并报告连 GPT-5 / Claude 4.1 Opus 也**频繁违反**这些基本格式规则。
   ⇒ 本文承接这条轴，但把 schema 里的那段文字**当作自变量**（⛔ 不是当作被遵循的规范），
   并且量的不是绝对值，而是**同一模型对上的次序**。
5. **相对桶 F**：本文**没有**新统计量；用的是精确 McNemar、等长负控、双向自证 —— 统计部分有先例【#5 Demšar, JMLR 7:1–30, 2006】。
   ⚠⚠ **订正（本会话二轮；它推翻的是我自己上一轮写下的话）**：原写「『等长无关占位』这条负控，本轮检索没有命中先例」——
   **这句已被我亲自打开的 `#10` 推翻**：【#10 Iscan, PoPE, arXiv:2607.12962】明确使用
   "channel-specific placebos that keep the predeclared scaffold while **ablating task-relevant content**"
   —— 即**保留形式、消融内容**的安慰剂臂。
   ⇒ ⛔ **不许再写「没有先例」**。能保留的只剩一个**更窄**的空白：
   `#10` 的摘要**没有**说明其安慰剂与实臂**等字数**，而「等字数」正是本文用来排除**长度**的那个控制变量。
   ⇒ 本文的方法学贡献**降级为**：「**在等字数条件下**把内容效应与长度效应分开」，
   ⛔ 不是「发明了安慰剂负控」。
6. **相对 `#7`（最近的邻居，必须点名）**：【#7 Le, *Schema-Key Wording as an Instruction Channel
   in Structured Generation under Constrained Decoding*, arXiv:2604.14862】报告：
   ① 只改 schema **键的措辞**就能显著改变准确率；② 效应**有正有负、跨模型不同**；
   ③ 题面级指令与 schema 级指令**非加性地交互**。
   ⇒ 这三条与本文的观察**同形**，而且是在 `#7` 的第②条上：本文两臂拿到的是**两段不同措辞**的契约
   （学生版 202 字含 3 个示例、老师版 160 字无示例，见 §4 §1.2.0），**同一对模型上方向相反**
   （老师 **+102**、学生 **−10**）。⚠ **正因文字不同**，本文能说的只有
   「**方向**可信、**效应量之差**不可归因」，⛔ 不能说「同一句话对两侧相反」。
   **本文的不同**：`#7` 在 GSM8K/Math500 上看**单模型跨设置**，
   本文在**一个模型对**上看**相对次序的符号翻转**，并且加了 `#10` 那类**安慰剂**臂去排除长度。
   ⚠⛔ **不许写「我们首次发现 schema 措辞会改变得分」** —— 那是 `#7` 的贡献。
7. **相对成本口径**：【#9 Weinberger & Hozez, *Token Reduction Is Not Cost Reduction*, arXiv:2607.12161】
   在编码 agent 上实测：工具输出 token 压掉 **38.4%**，**计费成本反而 +6.8%**；token 减少与成本减少
   **弱相关（Pearson r = 0.15）**；成本分解显示**prompt-cache 的创建与读取占据输入侧主体**。
   ⇒ 直接支撑本文「输出侧 5.40–6.33× ⛔ 不是成本」这一条。
   ⚠ 差别必须写清楚：`#9` 量的是**供应商实际计费**，本文量的是**token 比**（本仓没有价格表）⇒
   本文的成本结论**比 `#9` 弱一级**，⛔ 不能引用 `#9` 来给 1.26× 背书成「成本差」。
8. **相对桶 C（补）**：`#3` 的记忆是「**prompted appropriately** 就逐字吐出训练数据」，随提示上下文长度 log-线性增长；
   本文观察到的是**同一批题、同一模型、只在某一段题面下**才复现出正确答案 ⇒ 与「逐字记忆」同族，
   但本文**没有做**逐字提取（extraction）实验 ⇒ ⛔ 不许把它写成「我们证明了存在可提取记忆」。

---

## R.3 与最近邻居的**具体差别**（审稿人最可能追问的五条）

- **「你是不是只是换了个 prompt 就比了一比？」**
  答：不是。三个臂里有一个是**等字数的无关占位**。若效应来自长度，占位臂会给同样大的效应；实测它给了 +3 / +5 道且不显著。
- **「学生的契约臂变差，是不是你的契约写坏了？」**
  答：⛔ **不能这样答（2026-11-04 10:4x 订正）。** 两臂用的**不是同一段契约**：学生的 `RULE_F` 多写了
  「（**申万一级**）」、其 `NORM` 是「标准**全称**」并附 **3 个示例**（共 202 字），老师的是「标准**名称**」、
  无示例（共 160 字）。⇒ 正确回答分两层：
  ① **事实层**：学生那一段（**它自己那一段**）确实让它掉了 **10** 道，且错法高度集中；
    老师那一段（**它自己那一段**）确实让老师涨了 **102** 道。两个读数各自成立。
  ② **归因层**：⛔ **「所以写坏的/写好的内容是唯一变量」这一句尚无证据。**
    预注册的 **`T0`**（学生吃老师那段原文）**已跑**：**488 vs 494**（差 −6 · 8/14 · p = 0.2863）⇒ 同题面下学生**不领先**；
    `T0` 落地前，⛔ 不许把两侧差异归给「契约内容」，只能写成「**两段不同措辞各自的效果**」。
  ⇒ ⭐ 见 §12.2.0「⛔ 两臂契约不是同一段文字」订正块。
- **「你是不是挑了个对学生不利的工具？」**
  答：本节的结论**只在一个格子**（508 道 / 13 个具名工具里的 1 个）。我们**不主张**推广到其余 398 道（373 道 / **其余 12 个**具名工具 ＋ 25 道无工具；Methods M.7 已写）。
- **「你说的『题面敏感』是不是只是你的判分器太死？」**（这是 `#6` Hua 等最可能被审稿人拿来的反驳）
  答：本文的判分**不是**启发式打分或字符串相似度，而是**把模型吐出的参数交给工具层做 `args_any` 匹配**，
  而金标 `args_any` 里**本来就含正确答案**（§1.3 F4 已写）。学生的错是**语义错**（`建筑装饰`→`建筑材料`、
  `商贸零售`→`社会服务`），不是「同义改写被判错」。⚠ 但**我们接受 `#6` 的方法学要求**：
  凡是报题面敏感度的工作，都应说明判分器会不会制造它 —— 我们已在 §7 的局限里登记这一条。
- **「文献里内容消融的安慰剂臂跟实臂打平了，你凭什么说内容起作用？」**（`#10` PoPE 的方向**与我们相反**）
  答：**在同一批题上，我们的安慰剂臂没有复现效应** —— 等长无关占位只给老师 **+3**、学生 **+5**，
  而真契约给老师 **+102**、学生 **−10**；并且真契约臂的逐题翻转是**单边**的（4:106 / 11:1）。
  ⇒ 在**本域本处理**上，「内容」是唯一能把效应做出来的那一项。
  ⚠⛔ **但这是本域的经验事实，不是普遍定律**：`#10` 在「冻结小模型 + 执行反馈自修复」上
  得到 content-ablated 安慰剂 **12** 个解锁 vs 实臂 **10** 个 —— 内容消融**没有变差**。
  ⇒ 我们的结论必须限定为：**「安慰剂必须跑」是普遍的；「内容一定起作用」不是。**

---

## R.4 本文**不**主张的（⛔ 防审稿人误读，可直接进正文）

1. ⛔ 不主张「学生永远不如老师」—— 原样题面下学生**确实**领先 99 道，那是真的。
2. ⛔ 不主张「契约文字是唯一变量」—— 我们只排除了**长度**这一条；其他混杂（显著性、位置、题面字段换序）未全部排除。
3. ⛔ 不主张「1.26× 便宜就值得多错 2.6 pp」—— 这需要价格表，本仓没有。
4. ⛔ 不主张其余 398 道（373 道 / **其余 12 个**具名工具 ＋ 25 道无工具；⚠ 906 共 **13** 个具名工具，第 13 个 `get_industry_stocks` 就是那 508 道本身）上有同样现象。
5. ⛔ 不主张「**内容**在任何域都起作用」——【#10 PoPE】在自修复域实测 content-ablated 安慰剂 **12** 个解锁、实臂 **10** 个，
   ⇒ 内容消融**没有变差**。本文只能说：**在本域本处理上**，等长占位做不出效应、真契约做得出（+102 / −10）。
6. ⛔ 不主张「我们首次发现 schema 措辞会改变得分」——【#7】已系统报告该现象（含正负双向、跨模型不同）。
   本文的贡献是**把它移到「蒸馏学生对老师」的相对次序上**，并加了等长安慰剂臂。
7. ⛔ 不主张「token 少了就便宜了」——【#9】实测压掉 38.4% token 而**计费 +6.8%**。
   本文的 1.26× 是**token 比**（无价格表）⇒ 它的地位是**登记**，不是「便宜多少」的主张。

---

## R.5 引用槽登记（首轮 2026-11-03 23:28–23:40 · 二轮 2026-11-03 23:42，**均由我本人逐篇打开后填**）

| 槽 | 桶 | 文献 | 我读到的那句话（原文摘） | 状态 |
|---|---|---|---|---|
| `#1`@R.2.1 | B | Sclar, Choi, Tsvetkov, Suhr. *Quantifying Language Models' Sensitivity to Spurious Features in Prompt Design…* arXiv:**2310.11324** (2023) | "format performance only weakly correlates between models, **which puts into question the methodological validity of comparing models with an arbitrarily chosen, fixed prompt format**"；同文报 up to **76** accuracy points 的格式差 | ✅ 已开 |
| `#2`@R.2.2 | A | Gu, Dong, Wei, Huang. *MiniLLM: On-Policy Distillation of LLMs.* arXiv:**2306.08543** (2023) | "we propose a KD approach that distills LLMs into smaller language models… replaces the forward KLD with reverse KLD… student models are named MiniLLM" | ✅ 已开 |
| `#3`@R.2.3 | C | Carlini, Ippolito, Jagielski, Lee, Tramèr, Zhang. *Quantifying Memorization Across Neural Language Models.* arXiv:**2202.07646** (2022) | "**when prompted appropriately**, they will emit the memorized training data **verbatim**"；记忆随模型容量/重复次数/**提示上下文长度** log-线性增长 | ✅ 已开 |
| `#4`@R.2.4 | D | Patil, Zhang, Wang, Gonzalez. *Gorilla: LLM Connected with Massive APIs.* arXiv:**2305.15334** (2023) | 难在 "their **inability to generate accurate input arguments** and their tendency to **hallucinate the wrong usage** of an API call" | ✅ 已开 |
| `#5`@R.2.5 | F | Demšar. *Statistical Comparisons of Classifiers over Multiple Data Sets.* **JMLR 7:1–30** (2006) | "methods for comparing **two learning algorithms on a single data set** have been scrutinized for quite some time already" ⇒ 单数据集配对检验有成熟先例 | ✅ 已开 |
| E@R.0-5 | E | Guo 等. *FinEval: A Chinese Financial Domain Knowledge Evaluation Benchmark for LLMs.* arXiv:**2308.09975v2** | 8,351 题；含 **Financial Agent（工具使用 + 复杂推理，616 题）** 分桶；"closely aligned with Chinese financial domain" | ✅ 已开 |
| `#6`@R.2.1 | B | Hua, Tang, Gu, Gu, Wong, Qin. *Flaw or Artifact? Rethinking Prompt Sensitivity in Evaluating LLMs.* **EMNLP 2025**, pp. 19889–19899, DOI **10.18653/v1/2025.emnlp-main.1006** | "much of the prompt sensitivity stems from **heuristic evaluation methods, including log-likelihood scoring and rigid answer matching**, which often overlook semantically correct responses expressed through alternative phrasings"；"When we adopt large language model as a judge evaluations, we observe a **substantial reduction in performance variance**"；7 个模型 × 6 个基准 × 12 个模板 | ✅ 已开·仅摘要 |
| `#7`@R.2.6 | D | Le. *Schema-Key Wording as an Instruction Channel in Structured Generation under Constrained Decoding.* arXiv:**2604.14862** (v1 2026-04-16, v3 2026-09-16) | "we present the **first systematic study of schema keys as an implicit instruction channel** under constrained decoding"；"changing only schema-key wording can substantially affect accuracy, with **both positive and negative effects across models**"；"Prompt-level and schema-level instructions also **interact non-additively**"；GSM8K / Math500 × 7 模型 | ✅ 已开·仅摘要 |
| `#8`@R.2.4 | D | Skripko. *Instruction-Following Evaluation in Function Calling for Large Language Models*（**IFEval-FC**）. arXiv:**2509.18420** | 既有基准（BFCL / tau²-Bench / ACEBench）"evaluate argument correctness but **do not test adherence to format instructions embedded in parameter descriptions**"；本基准 **750 例**，"Evaluation is **fully algorithmic**"；"even state-of-the-art proprietary models, including **GPT-5 and Claude 4.1 Opus**, frequently fail to follow basic formatting rules" | ✅ 已开·仅摘要 |
| `#9`@R.2.7 | F | Weinberger, Hozez. *Token Reduction Is Not Cost Reduction.* arXiv:**2607.12161** (v5 2026-08-12) | "reduced delivered tool-output tokens by **38.4%** but **increased billed cost by 6.8%**"；"token reduction was **weakly correlated** with cost reduction (**Pearson r = 0.15**)"；"**prompt-cache creation and reads dominate** the measured input-side cost" | ✅ 已开·仅摘要 |
| `#10`@R.2.5 | F | Iscan. *Form, Not Content? A Preregistered, Placebo-Controlled Evaluation of Learned Error-Conditioned Self-Repair…*（**PoPE**）. arXiv:**2607.12962** | "error content is paired with **channel-specific placebos that keep the predeclared scaffold while ablating task-relevant content** or deranging the task-error assignment"；prompt 通道 "**12** units under the content-ablated form placebo versus **10** under the live error-pattern arm… recorded as **mechanism-null**"；weight 通道 "an **8-8 tie**… (p=1.0), while the **SHA-deranged placebo adapter stayed ahead with 10** unlocks"；⚠ 作者自述 "These results **do not constitute evidence of equivalence or non-inferiority**" | ✅ 已开·仅摘要 |
| `#11`@R.2.5 | F | Fagerland, Lydersen, Laake. *The McNemar test for binary matched-pairs data: **mid-p and asymptotic are better than exact conditional**.* **BMC Medical Research Methodology 13:91** (2013-07-13), DOI **10.1186/1471-2288-13-91**, PMCID **PMC3716987** | 摘要原文：mid-p「**strike a balance between overly conservative exact methods and asymptotic methods that frequently violate the nominal level**」；「It was **almost as powerful** as the asymptotic test」；9595 个场景里 mid-p「did not violate the nominal level」 | ✅ 已开·**仅摘要**（Europe PMC 全文 XML 到 `logs/tmp/_mc4/_epmc_fagerland_full.xml`，读的是 `<abstract>` 段，⛔ 未逐节读正文） |

⭐ **它对本稿的作用是【加强】不是【削弱】**：本文的判决统计量用**精确条件 McNemar**，
而它恰好是这篇指为**过度保守**的那一个 ⇒
> **本文的 p 值是保守方向上的值**：显著的那些，在更宽松的检验下只会更显著；
> ⛔ 不会因为「换了检验」而变不显著。

⚠ **作用域（⛔ 不许写过头）**：它**没有**说 mid-p 的 p 值逐例 ≤ 精确 p 值 —— 摘要明说 mid-p
「**does not guarantee preservation of the significance level**」。⇒ 能写的是
「**精确条件是保守的那一侧**」，⛔ 不能写「mid-p 一定更小」，更不能把它当成「我们的结果因此更强了」的证据。

⚠ **本条仍有一个我自己没做的事**：我只读了摘要段，**没读**它正文里关于「exact conditional 保守」的
表与模拟细节 ⇒ 上面那句「本文 p 值是保守方向上的值」**是从摘要措辞推的**，
⚠ 若审稿人追问具体方向，必须回去读正文第 3–4 节。

---

## R.6 检索核对表（可复现：谁、在哪、读到什么）

**工具**：`mcp__wigolo__search` + `mcp__wigolo__fetch`。**全部六个源我都 `fetch` 过 `arxiv.org/abs/…` 或 `jmlr.org` 原文页**，
读的是**摘要/正文原文**，不是搜索片段。

| 桶 | 检索式（关键词变体） | 引擎健康度（当次） |
|---|---|---|
| B | `prompt format sensitivity LLM spurious features` / `Quantifying Language Models Sensitivity to Spurious Features…` / `fantastically ordered prompts` | **1/5**（仅 openalex；arxiv·S2·dblp·openreview 超时） |
| A | `MiniLLM knowledge distillation large language models` / `distilling step-by-step smaller models reasoning` | 2/5（arxiv + openalex） |
| C | `data contamination benchmark evaluation LLM survey` / `extractable memorization training data LLM` | 2/5 |
| D | `Berkeley Function Calling Leaderboard function calling evaluation` / `Gorilla LLM connected with massive APIs` | 2/5 |
| E | `FinBen financial LLM benchmark` / `FinEval Chinese financial domain benchmark` | 2/5 |
| F | `Approximate Statistical Tests … Dietterich` / `McNemar test paired nominal data 1947` | 2/5（**bing 单引擎**，返回结果与本域无关 ⇒ 该次检索作废） |
| F（补） | 直接开 `jmlr.org/papers/v7/demsar06a.html` | — |
| 负控先例 | `placebo prompt negative control equal length` / `length-controlled baseline prompt perturbation` | 2/5（arxiv + openalex） |
| F（2026-11-04 14:2x 三补） | ⛔ **不用搜索引擎**：`api.crossref.org/works/<DOI>` 取元数据 → `europepmc.org/…/search` 取 PMCID → `/PMC3716987/fullTextXML` 取全文 | —（REST，无引擎） |

⭐ **`Fagerland 2013` 是怎么终于打开的呢（记下来，下次同类直接照做）**：
`wigolo fetch` 走 `bmcmedresmethodol…` 与 `link.springer.com` 两条都被 **303 + 空 body** 挡掉
（`content_hash = e3b0c442…` 是空串的 sha256 ⇒ **缓存里那条「已抓过」其实是抓到了空**）；
⇒ 改走 **Europe PMC REST**：`search?query=DOI:…` 一次就拿到 `PMCID=PMC3716987`，
`/PMC3716987/fullTextXML` 返回 **93 715 字节**真全文。
⚠ **教训**：`fetch` 返回 `cached: true` 且有 `content_hash` **不等于**「抓到过内容」——
**空串也有 sha256**。判「打开过」要看 **字节数/正文字符**，⛔ 不看有没有 hash。

| `Dietterich 1998` 的第三次尝试（2026-11-04 14:2x–14:3x，**三条通路全部走完**） | 结果 |
|---|---|
| ① `web.engr.oregonstate.edu/~tgd/publications/nc-stats.pdf` | **curl `000`**（连不上）· 0 字节 |
| ② `web.engr.oregonstate.edu/~tgd/publications/nc-stats.ps.Z` | **curl `000`** · 0 字节 |
| ③ `direct.mit.edu/neco/article-pdf/10/7/1895/1031552/089976698300017197.pdf` | **HTTP `403` · 5 586 B · `text/html`** ⇒ ⛔ **那不是 PDF，是一张拦截页** |
| Crossref `10.1162/089976698300017197` | ✅ 200，**元数据齐全**（Neural Computation 10(7):1895–1923, 1998-10-01） |
| 正文 | ⛔ **三条通路 0 条返回非空正文** ⇒ 按本件开头的规矩，**仍然不进稿**；Crossref 只给了我引用格式，**没给我它说了什么** |

⚠ **③ 那条特别容易读错**：`403` 确实**回了 5 586 字节**，但 `Content-Type` 是 `text/html`
⇒ **「有字节返回」不等于「打开了」**。判打开只能看 **是不是正文**（PDF 魔数 `%PDF` / 正文字符），
⛔ 不看响应非空。这与 `Fagerland` 那次是**同一个坑的两面**（那次是 0 字节，这次是非正文）——
⇒ 合并成一条判据：**「非空」是必要条件，⛔ 不是充分条件**。

⚠⚠ **首轮那条「等长占位负控无先例」已被二轮推翻 —— 全过程记账（这条本身是本文最好的反面教材之一）**：

| 步 | 发生了什么 |
|---|---|
| 1 | 首轮检索式 `placebo prompt negative control equal length` / `length-controlled baseline prompt perturbation` **零命中**；当时池只有 **arXiv + OpenAlex 2/5**，`dblp` 返回 HTML 解析失败 |
| 2 | 我据此写「**我们没有找到**」并把「等长安慰剂」登记为**方法学贡献候选**（⚠ 措辞已加了「本轮」「我们没有找到」两道保险） |
| 3 | **二轮（`lit-sweep` 交回后我复查）**：`#10` PoPE 就有「保留形式、消融内容」的安慰剂臂 ⇒ **第 2 步那句话在事实层面是错的** |
| 4 | 处置：**R.2.5 已订正、R.4 加了反向不主张**；贡献降级为「**等字数条件下**分离内容与长度」 |

⭐ **判据（这条我留下）**：**检索的阴性结果，其强度上界是「我这几个引擎、这几个词，在这一次没有返回」——
⛔ 它永远撑不起「没有先例」这四个字。** 而当时的措辞之所以没酿成大错，**不是因为判据对，是因为措辞保守**
（写的是「我们没有找到」而不是「没有」）⇒ ⚠ **保守措辞救了一次，但下一次不会**。

### R.6-bis · `lit-sweep` 交回的那张表：**我用了什么、没用什么**

- **交回**：本会话内，**30 条**（含 H/M/L 三档置信度）＋ 一份「未找到」清单（⚠ 到达时刻未记）。
- **我采用的**：只有 `#6` `#7` `#8` `#9` `#10` 这 **5 条**，**且全部由我自己重新 `fetch` 打开过**（见 R.5）。
- **我未采用的**：其余 **25 条** —— 我读的是**它的转述**，不是原文 ⇒ 按本件开头的规矩**一条都没进稿**。
- ⛔ `Dietterich 1998`（*Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms*）：
  `lit-sweep` 报告**被 bot 拦截**、未取到原文 ⇒ **不进稿**，并在正文里**不出现**该引用。
  ⭐ **2026-11-04 我自己补做了三次独立尝试，三通全断**（OSU `.pdf` `000` · OSU `.ps.Z` `000` ·
  MIT Press `403` + `text/html` 拦截页）⇒ 这不再是「转述别人失败」，而是**我自己实测的不可达**（见上表）。
  ⚠ 但它**仍只是一条通路记录**：⛔ 不许升级成「这篇文献不存在 / 不可得」，也不许拿它当理由去引二手转述。
- ⚠ **它的两条覆盖限制（⭐ 转述，我未独立复核 → 未核）**：
  ① 它自报 arXiv 返回 **429**、Semantic Scholar / dblp / OpenReview 处于 breaker-open ⇒ 只能走 openalex + bing；
  ② 它自报**中文检索词返回的是垃圾结果** ⇒ **不能据此得出「中文学界缺少相关研究」**。
  这两条⛔ **不许写成结论**，只许写成「本次检索面受限」。
- **它的「未找到」清单（⭐ 转述，未核）**：无 A 股 LLM benchmark、无等长安慰剂、无双口径成本比、无两把尺子的语料闸。
  ⚠ 其中「**无等长安慰剂**」这一条**与我自己的 `#10` 结果冲突**（PoPE 有安慰剂，但摘要未说等长）⇒
  **以我读到的原文为准**：**「未见等长版本」，不是「未见安慰剂」。**

**未采用（首轮就搜到但没进稿，理由不变）**：`POSIX` 提示敏感指数（EMNLP 2024 findings）、`FinBen`（arXiv:2402.12659）、
`Spurious Prompts`（arXiv:2605.29678）—— 三篇**只读了搜索片段、没 `fetch` 原文** ⇒ 按本件规矩**不许进稿**。

measured_at: 2026-11-03 23:30（`datetime.datetime.now()` 读，**与本次改写同一条命令**；这是本件真实的填写时刻）


---

## R.7 二轮记账（append-only；⛔ 不改上面首轮那几行）

- **二轮改写时刻**：`2026-11-03T23:42:41`（`datetime.datetime.now()` 读，**与本次写入同一条命令**）。
- **5 篇的取回方式**（逐字取自已记录的 `fetch` 返回）：`#6` = `http_status 200 / fetch_method "http" / cached false`；
  `#7` `#8` `#9` `#10` = `fetch_method "cache"`，`cached_at` 分别 **15:05:42 / 15:05:30 / 15:08:59 / 15:08:48**。
  ⇒ **「我打开了」对 4 篇应读作「我读了本地缓存里的那一份」** —— 内容与源页一致的前提**未独立验证**。
- **本轮我改了哪些主张**（可逐条回查）：
  1. `R.2.5`：**撤回**「等长安慰剂无先例」（被 `#10` 推翻），贡献降级为「等字数条件下分离内容与长度」。
  2. `R.4` 新增 5/6/7：⛔ 不主张内容普遍起作用（`#10` 反例）· ⛔ 不主张首次发现 schema 措辞效应（`#7`）· ⛔ 不主张 token 少即便宜（`#9`）。
  3. `R.3` 新增两问：判分器伪影反驳（`#6`）· 安慰剂打平反驳（`#10`）。
  4. `R.6` 新增「阴性结果被自己推翻」的四步记账。
- ⚠ **仍未做的**：`#6`–`#10` **全部只读摘要**；若正文要用到它们的方法细节（例如 `#10` 的安慰剂**是否等字数**），
  必须**先打开全文**再说 —— ⛔ 现在**一个字都不能写**。
