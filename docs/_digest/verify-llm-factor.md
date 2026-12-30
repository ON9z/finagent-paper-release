# 用户清单 8 条来源 · 逐条核验

核验日: 2026-09-23 · 核验人: 证据核验队员
**全部判定为「现拉现核」**（无一条凭记忆）。每条标注 `实测` / `转述` / `拉不到`。

## 可用通路（本次实测有效）

| 通路 | 状态 | 用途 |
|---|---|---|
| `curl` + **https** | ✅ | arXiv API / abs 页 / OpenAlex / Crossref / GitHub API |
| **OpenAlex** `api.openalex.org` | ✅ 无钥匙不限频 | **本次最有价值的一条**——它带 venue/DOI/year，是核"声称在哪个会议"的唯一通路 |
| **Crossref** `api.crossref.org` | ✅ | 拿 ACM 的 `container-title` / `event`（ACM DL 本体 403） |
| GitHub API | ✅ | 仓库元数据 + README |
| 东方财富资讯 MCP | ✅ | **中文研报主力**——7/8 两条靠它定案 |
| SSRN (全部域名) | ❌ **WinError 10060 超时** | 与 brief 预判一致 |
| ACM DL `dl.acm.org` | ❌ 403 Cloudflare | 只能绕 Crossref |
| Semantic Scholar API | ❌ 429（无 key） | 弃用 |
| Baidu / Bing / DDG / Brave / Startpage | ❌ 302 或空 | 全废 |
| Mojeek | ⚠ 首次 200，随后 403 | 不可靠 |
| `fetch_page.py` / `pdftotext` | ✅ 在位（本次未成为瓶颈） | — |

---

## 一、8 行核验表

### 1. AAAI 2026《Navigating the Alpha Jungle》 — `实测`

| 项 | 内容 |
|---|---|
| **实际标题** | arXiv 版：*Navigating the Alpha Jungle: An LLM-Powered MCTS Framework for Formulaic **Factor** Mining*（arXiv:2505.11122v3，2025-05-16，v3 2025-11-12）<br>AAAI 版：*… Formulaic **Alpha Factor** Mining*（DOI `10.1609/aaai.v40i2.37069`，**Proceedings of the AAAI Conference on AI**，vol 40(2), pp 997-1005, 2026-03-14） |
| **作者** | Yu Shi, Yitong Duan, Jian Li |
| **一致吗** | ✅ **全中**。AAAI 2026 由 OpenAlex 的 venue 字段坐实（arXiv 页无 venue 字段，单看 arXiv **核不出**这条） |
| **原文关键句** | "integrates Large Language Models (LLMs) with Monte Carlo Tree Search (MCTS) … iteratively generate and refine symbolic alpha formulas within an MCTS-driven exploration. **A key innovation is the guidance of MCTS exploration by rich, quantitative feedback from financial backtesting** of each candidate factor … a **frequent subtree avoidance mechanism** is introduced to enhance search diversity and **prevent formulaic homogenization**" |
| **三条声称** | LLM+MCTS 迭代生成符号 Alpha ✓／MCTS 由回测引导 ✓／FSA 防同质化 ✓ —— **逐条对上** |
| **可否机械验证** | ✅ **可以**。产物 = 符号公式（表达式树）⇒ AST 解析 + 回测 IC/夏普；"同质化"可用子树频率直接度量 |

### 2. arXiv《Hubble: An LLM-Driven Agentic Framework…》 — `实测`

| 项 | 内容 |
|---|---|
| **实际标题** | *Hubble: An LLM-Driven Agentic Framework for **Safe, Diverse, and Reproducible** Alpha Factor Discovery*（`arXiv:2604.09601`v2） |
| **作者** | Runze Shi, Shengyu Yan, Yuecheng Cai, Chengxi Lv |
| **日期** | v1 2026-03-09，v2 2026-04-14 |
| **一致吗** | ✅ 用户三点**全中**：执行安全 = "abstract syntax tree (AST) execution sandbox"；结构化检索 = "dual-channel RAG"；家族多样性 = "family-aware selection" |
| **原文关键句** | "combines large language models (LLMs) with a **domain-specific operator language**, an **abstract syntax tree (AST) execution sandbox**, a **dual-channel retrieval-augmented generation (RAG)** module, and a **family-aware selection** mechanism. **Instead of treating the LLM as an unconstrained code generator, Hubble restricts generation to interpretable operator trees**, evaluates every candidate through a **deterministic cross-sectional pipeline** … **dual reporting of RankIC and Pearson IC**, and persistent diagnostics artifacts" |
| **实测数据** | 美股 ~500 只、3 轮、104 个有效候选、0 崩溃；top-5 在 2025-06-01~2026-03-13 留出期上 2 个 range + 2 个 volatility 因子仍为正、部分达 HAC 显著，最弱 trend 因子显著衰减 |
| **可否机械验证** | ✅ **可以，且是 8 条里最彻底的一条**——LLM 产出被**硬限定**为 operator tree，评估走确定性截面管线，双报 RankIC+Pearson IC + HAC |
| ⚠ 异常 | **ID 月份与 v1 日期不一致**：`2604` 应指 2026-04，而 v1 标 2026-03-09。我**未能解释**。但 API 与 abs 页**两条独立通路**给出同一 ID/标题/作者/摘要 ⇒ 论文实体存在无疑 |

### 3. arXiv《FaVOR: LLM-Based Agentic Framework…》 — `实测`

| 项 | 内容 |
|---|---|
| **实际标题** | *FaVOR: LLM-Based Agentic Framework for **Factor Mining via Empirical Validation***（`arXiv:2608.30192`v1，2026-08-31） |
| **作者** | Hyeonjin Kim, Minseok Kim, Seunghyeon Jung, Sujin Pyo, Huisu Jang, Woojin Lee |
| **一致吗** | ✅ "以假设层证据重构因子挖掘" ⇔ "*restructures factor mining around **hypothesis-level evidence** rather than return outcomes*"；"强制数学形式与经济逻辑一致" ⇔ "*enforces a **three-stage consistency loop tying mathematical form to economic rationale***" |
| **原文关键句** | "these automated approaches optimize directly for returns and rarely check whether a generated factor still expresses the economic hypothesis that motivated it. **We identify this inconsistency between mathematical form and economic meaning as a structural failure mode of return-oriented automation.**" … FaVOR = **F**actor **V**alidation through **O**bservable **R**easoning；(1) Decomposition (2) Validation (3) Integration |
| **数据** | CSI 500 + S&P 500，2025；代码 `github.com/damilab/FaVOR` |
| **可否机械验证** | ⚠ **部分**。"数学形式↔经济逻辑是否一致"这一**核心判据本身是人读的**；三段循环里的分解/检验可挂统计，但"经济含义保真"没有机械判据 |

### 4. ACM《FactorMAD: A Multi-Agent Debate Framework…》 — `实测`

| 项 | 内容 |
|---|---|
| **实际全称** | *FactorMAD: A Multi-Agent Debate Framework Based on Large Language Models for Interpretable Stock Alpha Factor Mining* |
| **出处** | DOI `10.1145/3768292.3770377`；Crossref `container-title` = **Proceedings of the 6th ACM International Conference on AI in Finance**，`event` = **ICAIF '25**；publisher **ACM**；2025-11-14 |
| **作者** | Yongkang Duan, C. Zhang, Jian Li |
| **一致吗** | ✅ 用户说"ACM"✓；"**两个** LLM 智能体**结构化辩论**"✓ 见下句 |
| **原文关键句** | "our framework employs **two specialized LLM agents that iteratively refine factors through structured debate**, leveraging diverse prior perspectives and critiques. … we develop a **code-based factor development pipeline** that allows LLMs to directly produce implementable factor code instead of being restricted to predefined operator sets." |
| ⚠ **arXiv 零命中** | arXiv 搜 `all:"FactorMAD"` = **0 条**。**只在 arXiv 搜会把它误判成不存在**——用户清单这条是对的 |
| **可否机械验证** | ⚠ **部分**。产物是**可执行因子代码** ⇒ AST 可解析、可回测 IC；但"辩论是否真的提升了逻辑质量"只能人读 |

### 5. SSRN/EconPapers《ChatGPT in Systematic Investing》 — ⚠ `转述`（原文拉不到）

| 项 | 内容 |
|---|---|
| **实际标题** | *ChatGPT in Systematic Investing **- Enhancing Risk-Adjusted Returns with LLMs*** |
| **出处** | SSRN Electronic Journal，2025，DOI `10.2139/ssrn.5680782`，type = preprint，publisher = RELX/Elsevier |
| **作者** | **Nikolas Anic, Andrea Barbon, Ralf Seiz, Carlo Zarattini** |
| **拉不到** | ❌ 原文**未拿到**。SSRN 三个域名全部 `WinError 10060` 超时；arXiv `au:Zarattini` **只有天体物理论文**（无金融版）⇒ 无公开替代全文 |
| **一致吗（据中文二手源）** | ✅ 用户"实时解读新闻、评分调节动量选股与权重"三点**均被二手源复述到**：<br>· 实时解读新闻 → "*通过**实时解析企业新闻**来增强传统动量投资策略*"、"*LLM 增强策略在样本外期的表现不能归因于训练数据的记忆，支持其**实时解读新闻**的能力*"<br>· 评分 → prompt 让 ChatGPT 给 0~1 分，标准化为 **-1~+1**<br>· 调节动量权重 → 权重 = 基础权重 ⊕ η×评分，**η=5**；月频再平衡、月选 50 只 |
| **二手源数字** | 全样本夏普 **0.69 vs 基准 0.57**；样本外（2024-01 起）**1.06 vs 0.79** |
| **可否机械验证** | ✅ **可以**。LLM 的产物是**数值评分**，直接进权重公式 ⇒ 可回测、可对账。这是"LLM 输出落进确定性消费形式"的教科书例子 |
| ⚠ | **以上机制细节全部为转述**（360doc + 灵度智能两个中文来源，结论互相一致）。我**没读过原文任何一个字** |

### 6. GitHub `khakhasshi/LLM_QUANT_FACTORY` — `实测`

| 项 | 内容 |
|---|---|
| **存在** | ✅ `description` = "**Auditable multi-agent A-share factor research**, knowledge base, long-only backtesting, AutoCombine and QuantCombine." |
| **中文自述** | "**可审计的多智能体 A 股因子研究与组合发现平台**" — 与用户清单**逐字对上** |
| **元数据** | created 2026-07-24 · pushed 2026-08-05 · **66 stars / 21 forks** · Python · topics 含 `a-shares multi-agent factor-research` |
| **⚠ License** | **PolyForm Noncommercial 1.0.0** —— **不可商用** |
| **⚠⚠ 它自己写的免责** | "当前随项目验证的本地 A 股面板是 **non-PIT 研究代理数据**。截图中的历史绩效、排名和选股结果仅用于展示研究流程，**不代表生产资格**…真实交易前仍需补齐 **PIT 股票状态、复权与未复权成交口径、涨跌停、停牌、退市、费用、容量和独立盲测**" |
| **架构（直接答 Q4）** | "**LLM 负责提出机制假设、生成受控表达式和形成结构化研究意见；数据时点检查、回测、统计检验、组合权重、风险门禁和策略交付由确定性组件执行**" —— 这正是"LLM 做研究，确定性系统做裁决" |
| **口径明细** | 统计口径栏明写 **DSR / PBO / FDR**；因子库栏明写 **AST 指标**；另注"**Rank IC 和多空 Alpha 是研究输出，但受确定性交易门禁硬闸失败**" |
| **可否机械验证** | ✅ **可以，且是 8 条里工程化最明确的一条**（AST + DSR/PBO/FDR + Rank IC + 硬闸） |
| ⚠ | README 环境要求写 "**macOS 或 Linux**" —— 本项目跑 Windows |

### 7. 中金研报《大模型系列(7)》Loop Engineering — `实测`

| 项 | 内容 |
|---|---|
| **实际标题** | 「**大模型系列（7）：基于 Loop Engineering 的自动化因子发现引擎**」，中金公司 |
| **出处/日期** | 2026-08-04（晨会焦点 `AP202608041827606419`）；栏目"A股市场：量化策略"；作者含 **李瑾、李求索** |
| **一致吗** | ✅ **逐字对上**（系列号、主题、机构全中） |
| **原文关键句** | "本报告将这一流程封装为**基于大模型 Loop 机制的自动化价量因子发现系统**… **581 轮迭代中，累计测试 16,939 个候选因子，保留 69 个独立因子，成功率 0.41%**。28 个大类代表因子**平均夏普 1.63，平均年化超额 14.5%（费后）**… **Top 5 因子等权复合夏普 3.14，年化超额 18.3%，2025 年和 2026 年超额分别为 17.3% 和 13.9%**… **FSA 频繁子树规避机制在结构饱和后强制搜索转向新方向**，全程无需人工干预" |
| **⚠ 它自己写的局限** | "**信号源高度集中，overnight 字段出现率 85%**，趋势动量、反转、边界突破等 **8 个机制方向尚处于探索初期，因子库结构多样性不足**" |
| **溯源** | Loop Engineering 由 **Anthropic Claude Code 团队**提出；本项目处于 Loop 阶段，Graph 能力已在 sub-agent 分支初步体现 |
| **可否机械验证** | ✅ **可以**。产物 = 表达式因子 + 回测 + 成功率统计 |

### 8. 广发/华泰/中金 多智能体辩论挖基本面因子 — ⚠ `部分实测`

| 机构 | 结果 | 证据 |
|---|---|---|
| **中金** | ✅ **逐字对上** | 《**大模型系列（6）：Multi-Agent 如何辩论出基本面 Alpha？**》（2026-07-25 / 07-29）。原文："由**两个 Agent 分别从价值/质量、成长/动量视角**提出因子假设，并围绕经济逻辑、变量组合和代码实现**相互质疑**"；"以 12 个基础的基本面因子为起点…最终生成包含 **44 个高质量低相关因子**的因子库…样本期内（2014-2023）**平均 IC 3.5%、单因子最高 5.8%、最大年化超额 10.84%**；样本外（2024-2025）**平均 IC 2.1%、最高 4.9%、最大年化超额 18.53%**" |
| **华泰** | ⚠ **近邻，非同一物** | 财联社 2026-09-22："华泰证券打造的**因子挖掘系统**，将投研团队十余年的经验沉淀为可调用的 skill，通过**专家 agent 调度、具体 agent 执行**" —— 是 AI 因子挖掘，**未见**"多智能体辩论挖基本面因子" |
| **广发** | ❌ **未找到** | 反复搜到的是 广发证券《多 Agent 矩阵与 Skill 体系搭建 AI 投研系统》（经新浪财经 2026-09-03 转述）与投行垂域模型"文曲星" —— **都不是**"多智能体辩论挖基本面因子" |
| **可否机械验证** | 中金那套 ⚠ **部分**（IC/超额可验）；"辩论提质/去同质"本身靠人读 |

> 旁证：中金确有编号系列 —— (6) 辩论基本面 Alpha（07-25）、(7) Loop Engineering（08-04）、**(8) 量价 Multi-Agent 架构（08-28）**。用户的系列号命名是对的。

---

## 二、用户清单里我**没能核实**的

1. **#5 的原文**。SSRN 全站本机不可达（`WinError 10060`），无 arXiv 版，无公开替代全文。机制细节全部来自中文二手源（转述）。
   ⇒ **本项目若要用它的"LLM 打分 → 权重倾斜"设计，应自己复现，不能引它的数字。**
2. **#8 的「广发」**。多轮定向搜索无命中。也**不能**断言不存在（见 `work-style-list-memory-names-before-trusting-grep`：搜不到 ≠ 不存在，我可能只是没猜对词）。**标"未找到"而非"没有"**。
3. **#8 的「华泰」**。只找到近邻物，非同一物。
4. **FactorMAD 全文**。ACM DL 403（Cloudflare），我只拿到摘要 + OpenAlex/Crossref 元数据。
5. **各中金研报的 PDF 原件**。`research.cicc.com` 需机构权限；我用的是东财资讯聚合的**转述**（其中"点击小程序查看报告原文"表明聚合方也只是转述）。
6. **Hubble 的 arXiv ID 月份异常**（`2604` vs v1 = 3月9日）。未解释。

---

## 三、用户清单里我核出【不对】的

### ⚠ 1（最重要）中金对 FactorMAD 的描述，与 FactorMAD 摘要**不一致**

- **中金《从速度到认知，AI 时代的量化新生态》（2026-03-11）**说：FactorMAD 有两个 Agent —— "**Proposer Agent**（提案智能体）" 与 "**Debater Agent**（批判智能体）：**扮演风控的角色**…**它会检查代码是否使用了未来数据**、逻辑是否过于复杂、或者是否违背了经济学逻辑"
- **FactorMAD 自己的摘要**只说：*"two specialized LLM agents that iteratively refine factors through structured debate, leveraging **diverse prior perspectives and critiques**"*
- ⇒ **摘要里没有"风控 / 查未来数据"这一分工**，也没有谁扮演执法者。中金那版是**中金的读法/再创作**，不是原文。
- **对本项目的直接影响**：若要抄 FactorMAD，抄**对称辩论**那版（两个 agent 交换 diverse perspectives），**不要**照抄中金的"提案者+风控"分工——那个分工在原文里我没找到依据。

### ⚠ 2 二手源把中金研报说成"会议纪要"，且数字对不上

- 微信公众号盘点（2026-08-29）写："**中金公司会议纪要（2026）**披露 Loop Engineering 自动化因子发现引擎，**2026 复合因子多头超额达 19.9%**，入库 69 个大类因子"
- 而中金研报《大模型系列(7)》自己写的是 **"2025 年和 2026 年超额分别为 17.3% 和 13.9%"**、Top5 复合年化超额 **18.3%**
- ⇒ ① 出处写成"会议纪要"，实为**编号研报**；② **19.9% 这个数我在任何一手文本里都没见到**。"69 个大类因子"倒是对上了（69 个独立因子）

### ⚠ 3 FaVOR **同名不同物**

- 因子挖掘那篇：*FaVOR: LLM-Based Agentic Framework for Factor Mining via Empirical Validation*
- **另一篇完全无关的**：*FAVOR: Efficient **Filter-Agnostic Vector ANNS** Based on Selectivity-Aware Exclusion Distances*（向量检索）
- ⇒ 引用时必须带 arXiv ID，光写 "FaVOR" 会歧义

### ⚠ 4 Alpha Jungle **标题两版不同**

- arXiv 版：`Formulaic **Factor** Mining` ／ AAAI 版：`Formulaic **Alpha Factor** Mining`
- ⇒ 按 venue 选标题

### ⚠ 5 用户说 FactorMAD 产出"**稳健**可解释 Alpha"

- FactorMAD 摘要只有 **"interpretable"**，**"robust" 不在摘要里**。用户这句**略微超出**摘要。

### ⚠ 6 LLM_QUANT_FACTORY 的"可审计"要打折读

- 用户清单说"**可审计**多智能体 A股因子研究平台"—— 标题没错（项目自述就是这四个字），但：
  - 它**自己声明**随仓库验证的面板是 **non-PIT 研究代理数据**，并列出 7 项投产前必须补齐的东西
  - license = **PolyForm Noncommercial**（**不可商用**）
- ⇒ 拿它当**架构参考**可以；拿它的**绩效截图**当证据不行；拿它的**代码**进商用产品不行

---

## 四、对本项目最关键的一问：**哪条的产物能被【机械验证】？**

判据不是"方法先进不先进"，而是 —— **LLM 的输出是否落在一个确定性组件能消费的形式上。**

| 产物形态 | 条目 | 机械验证手段 | 档位 |
|---|---|---|---|
| **操作符树 / AST**（LLM 被硬限定） | **#2 Hubble**、**#6 LLM_QUANT_FACTORY** | AST 解析 + 确定性截面管线 + **RankIC/Pearson IC** + HAC + **DSR/PBO/FDR** + 硬闸 | ✅✅ **最强** |
| **符号表达式** | **#1 Alpha Jungle**、**#7 中金 Loop** | AST + 回测 IC/夏普；同质化可用**子树频率**度量（FSA 正是这么做的） | ✅ |
| **数值评分** | **#5 ChatGPT Systematic Investing** | LLM 直接吐 0~1 分 → 进权重公式 ⇒ 可回测、可对账 | ✅ |
| **可执行因子代码** | **#4 FactorMAD** | 代码可 AST 解析、可回测；**但需防未来函数**（正经的 pipeline 要自己加检查） | ⚠ |
| **自然语言论证 / 一致性判断** | **#3 FaVOR** 的"数学形式↔经济逻辑一致"；**#8 中金辩论**的"提质/去同质"；FactorMAD 的"辩论是否真提升逻辑" | **无机械判据** | ❌ **只能人读** |

**结论（三句）**

1. **#2 Hubble 与 #6 LLM_QUANT_FACTORY 是本项目最该抄的两条**——它们把 LLM 的输出**限定**为 AST/操作符树，再由确定性管线裁决，是本项目"LLM 做研究、确定性系统做裁决"这条原则**已经落地的两个实例**，不是构想。
2. **#5 是"LLM 输出落进确定性消费形式"的最小可用样板**——LLM 只吐一个数，进权重公式。风险最低、接入最快。（但**原文没拿到**，设计要自己复现。）
3. **#3 FaVOR 和 #8 中金辩论的"价值主张"恰恰落在机械验证不了的象限**——它们的卖点（"经济逻辑保真"、"辩论提质"）**正是没法机械判的那一块**。本项目若引这两条，只能引它们的**流程骨架**（分解→检验→集成 / 多视角对抗），**不能**引它们的"效果已证"。

---

## 五、附：本次核验暴露的通路事实（供后续复用）

- **核"某论文在哪个会议"必须走 OpenAlex**，arXiv 摘要页**没有 venue 字段**——单看 arXiv 会把 #1 的 "AAAI 2026" 判成"无法核实"。
- **ACM 论文绕过 Cloudflare 的正确姿势是 Crossref**（拿 `container-title` + `event`），不是打 `dl.acm.org`（403）。
- **arXiv 零命中 ≠ 不存在**（#4 FactorMAD 就是）。反例同样成立：**有个条目在 arXiv 上，不代表它没在别处正式发表**（#1 两版标题不同）。
- **中文券商研报的最有效通路是东财资讯聚合 MCP**，一次调用就定位到了 #7 的**确切标题 + 系列号 + 全部数字**，比任何搜索都强。但**它给的是转述**，数字要交叉验（19.9% 那个坑就是这么发现的）。
