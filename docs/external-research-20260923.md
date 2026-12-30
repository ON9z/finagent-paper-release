# 外部学习归类（2026-09-23 凌晨，用户睡前指派）

> **口径（先读这段，免得把宣称当实测）**
> - **来源日期**：MiMo 系列 = 2026-09-21/22 发布；arXiv 论文 = 2026-09-20 ~ 09-21（**几天内**）。
> - **⚠ 验证状态分三档，本文逐条标注**：
>   **【一手】** = 我**抓到官方页面/README 原文**（不是 snippet）；
>   **【摘要】** = 我抓到 **arXiv 官方 API 的 abstract 原文**，但**没读正文/没复现**；
>   **【未核】** = 我只有搜索片段，**不得当结论用**。
> - **本文不含任何"我复现过实验结果"的声明** —— 全部是**读到的**，不是**量到的**。

---

## 📌 一页纸结论（**先读这里**，细节在下面五批）

**读法**：本文按"批次"累积（一→五），每批都标了验证档。**下面每一条都指回批次**。

### A. 与本项目**直接同构**的四条外部论断（三条独立来源 + 一条实证）

| # | 论断（原文） | 来源 | 对本项目 |
|---|---|---|---|
| 1 | 「agent 的 **harness** … can **dominate** the contribution of the underlying foundation model」 | RRSI(Google) + **JIT-Agent** —— **两个独立来源** | ⚠ **本项目的核心论点**；而本项目就是"冻结骨干 + harness" |
| 2 | 「**DeepSeek-V4-Flash surpasses GPT-5.6**」——条件是**装上生成的 harness** | JIT-Agent | ⚠⚠ **本项目主力模型正是 `deepseek-v4-flash`** |
| 3 | harness 演化**会过拟合训练任务**（ID 涨、**OOD 缩甚至消失**） | RRSI | ⚠ 与本项目「42 条 OOS 全 FAIL」「IS-OOS 拆分」「PBO」**是同一现象** |
| 4 | LLM 直接交易：**七个模型里只有两个正收益**，其余"**incur losses despite uniformly high stated confidence**" | PolyBench | ⚠ **校准失败的实证** ⇒ 与本项目"LLM 做顾问不做下单"一致 |

### B. **最可直接搬**的三件（都带来源与判据）

1. **RRSI 的 `critic.py` 6 类 REJECT**（⚠ 在**花掉评测之前**读候选 diff）—— 含
   "试金石"问句、**UNBOUNDED WORK（无放弃路径）**、**运行时记忆泄漏（=记忆不是泛化）**。
   详情见 `docs/rrsi-mapping-20260923.md` 第六节（含"哪几类本项目**抓不到**"）。
2. **RRSI 的 `prune set`** —— 「**把已无用的机制交回提案方去删**」= 本项目**准则 13 缺的那一半**。
3. **JIT-Agent 的 `h = (M,P,A,F)`** —— 一把**给 harness 自审的尺子**，量出本项目三处具体弱点
   （见第五批 §二）。

### C. **本项目独有的、结构上有缺口**的一条（⚠ 当前暴露≈0，已量化）

**基础模型污染控制** —— 见 `docs/mfast-protocol-vs-project-20260923.md`。
四个 LLM 调用模块里**没有任何"知识截止"约束**；但**当前暴露≈0**
（语料只 3 个月 / 只解析 32 条 / 标签未接进因子）。**三个触发条件已点名**。

### D. ⚠ 三条必须打的折扣（**别当结论用**）

1. **除了 MiMo 官方页 + MiMo-Code README + RRSI/MFAST/JIT-Agent 的代码或全文**，
   其余 arXiv 材料**我只读了摘要**。
2. **所有收益/基准数字都是作者宣称**，我**未复现任何一个**。
3. **规模与场景不可外推**：那些实验是 1.7B~30B 的英文/数学/SWE，
   本项目是 **API 级模型 + 中文金融文本 + A 股制度约束**。

### E. 本轮**没查到**的（如实列）

- **Qwen3.5 的一手自述**：官方 blog 是**纯 SPA**（HTML 里无内容），本机 **HF 不可达**
  ⇒ 掌握的全是**第三方**（uni-agent 基准表 + 知乎）。
- **MiMo-V2.6 的技术报告**：arXiv 上**只找到 V2-Flash 的**（2601.02780），V2.6 未找到。
- **中文卖方金工 / 实践社区**：⚠ **搜索引擎退化到 healthy 1/5**，
  中文查询返回的是"厘米换英尺计算器"这类**自信的垃圾** ⇒ **本次这条源没拿到**（不是"没有"，是**我这轮拿不到**）。

---

**主题**：`MiMo-V2.6: Scaling Up Reinforcement Learning for Self-Improvement` —— **RSI（递归自我改进）**路线。

| 事实（原文） | 数 |
|---|---|
| 公开 Live RL 训练时长 | **6 天**（背后是半年基础研究） |
| 规模 | 各 **30 步**，累计 **~750,000 条轨迹** |
| 成本 | **Flash ≈ $850,000** · **Pro ≈ $2,620,000** |
| 训练任务通过率提升 | Flash **+25%** · Pro **+12%** |
| **OOS** 长时程软件工程（DeepSWE v1.1） | 48.8→**65.7**（+~17）· 58.4→**72.6**（+~14） |
| AA 综合智能指数 | Pro **46**（厂商称超 Kimi K3 与 Qwen3.8 Max，为最强开源） |

**RL 算力的三个扩展维度（原文）**：
1. **大 batch + 高吞吐**：全异步架构，**每次更新 1,568 样本**，支持 **1M 上下文**训练，每训练步 **3.5~3.7B tokens**
2. **更多任务 / 更复杂环境**：Code · General · Visual · Cyber 多任务 + **多个 Harness**
3. **更强的 Grader 算力**：**组内相对比较** ⇒ 为长时程 RL 提供更准更杂的奖励信号；**更短路径、更少 token**

**两条稳定性设计（原文）**：**冻结 MoE Router** 抑制专家负载漂移 · **奖励黑客防御**覆盖
「奖励设计 / 对抗评估 / 异常检测 / **验证器交叉校验**」四层。

**多智能体 RL**：统一轨迹表示 + 惩罚机制 · 控制面与数据面**解耦**以搬运海量轨迹 ·
混合 batch 中各任务样本比稳定 · 训练/推理引擎效率与一致性优化。

**开源物**：**技术报告 + 训练环境 + RL 代码**（`github.com/XiaomiMiMo`）。
⚠ **HuggingFace 在本机不可达**（`WinError 10061` 主动拒绝）⇒ 本次**没读到 HF 上的模型卡**。

---

## 轨 ② agent 架构：MiMo Code（【一手】：`MiMo-Code/README.md`，28.6k 字符）

**它是 OpenCode 的 fork**，加的是：**持久记忆 · 智能上下文管理 · 子代理编排 · 目标驱动自主循环 ·
compose 工作流 · 以及 `dream`/`distill` 自我改进**。

### 对本项目**可直接借鉴**的六条（每条都是原文）

| # | MiMo 的做法 | 本项目对应的问题 |
|---|---|---|
| 1 | **三个主 agent 职责硬分**：`build`（全工具）/ `plan`（**只读分析**）/ `compose`（编排）。**首条消息后模式锁定**；compose 一旦进入即隔离 ——「**keeping the skill/tool set fixed from session start significantly improves tool-call reliability**」 | 本项目的「13 角色」是**同一确定性管线上的 prompt 人格**；且 H1 工具集是动态的 |
| 2 | **`/goal` + 独立判官**：设停止条件；agent 想停时**由一个独立 judge 模型判定条件是否真满足** ——「preventing premature **optimistic stops** during autonomous work」 | ⚠⚠ **项目的「提前终止」lesson**（「等/等等」不是停止信号）—— 他们做成了**机制** |
| 3 | **Workflows = 确定性 JS 脚本**编排多 agent，**固定相位 + 有界重试 + 自动并行 + fire-and-forget**；跑完**落库 `workflow_run` + `workflow_script_sha` + `workflow_agent_timeout`** | ⚠ 项目的定时任务/脚本编排是**散在 bat/py** 里的；**没有"脚本哈希"这类可追溯** |
| 4 | **`research-experiment` workflow**：「Autonomous optimization loop for a **mechanically verifiable metric**. Establishes a baseline, iterates through hypothesize → implement → evaluate → **keep/revert**, **audits for metric gaming**, and produces a reproducible result log. Requires a **fixed-budget evaluation command** and an **explicit editable-file scope**」 | ⚠⚠ **这就是项目的因子研究闭环**，而他们多了「**audits for metric gaming**」与「**固定预算的评估命令 + 显式可改文件范围**」 |
| 5 | **记忆写入有唯一闸门**（`memory/write-gate.ts`）：配置是**负向** `memory.disable_write`，但**对外只暴露正向谓词**，「field name, polarity, and default all live in this one function body」；且**只有字面 `true` 才关**，畸形值**降级为"仍写入"**（显式论证了失败方向） | ⚠ 项目的开关散落且极性不一；本仓准则要求「状态符号一义」 |
| 6 | **写边界只在唯一 `assertWriteAllowed` 里**（`dream`/`distill` 只能写记忆树与 `.mimocode/`；`checkpoint-writer` 只能写记忆树）⇒「**cannot be bypassed by a widened `write`/`edit` permission or a new write tool**」；⚠ 并**明说守卫不覆盖 bash**；⚠ 且**真的关过一个 `..` 逃逸**：`<worktree>/.mimocode/../src/x.ts` 会**字符串前缀匹配**上 `.mimocode` 却落到 `src/` ⇒ 改用 `path.resolve` 折叠后再比 | ⚠⚠ 本仓准则「守卫挡**类别**不挡形状」/ 单一咽喉；`..` 那条是「**字符串前缀 ≠ 路径**」 |

### `dream` 与 `distill` 的分工（原文）

| | `/dream`（记忆固化） | `/distill`（工作流打包） |
|---|---|---|
| 回看窗口 | **7 天** | **30 天** |
| 干什么 | 把耐久事实**固化进项目记忆** | 把**重复的手工流程**打包成 skill / 子代理 / 命令 |
| 边界 | 「**Packaging repeated workflows into skills, subagents, or commands is the job of `/distill`, not dream**」 | 反之亦然 |
| 数据源 | **原始轨迹库 → 记忆文件 → 既有资产**（**顺序固定**） | 同 |

**两条硬规矩（原文，⚠ 与本项目教训同源）**：
> - 「**Raw trajectory is authoritative; memory files are a structured index/cache.**」
>   —— 即本项目的「**有库表就 COUNT 库；日志只看过程**」，但他们把它写成了**prompt 的第一条**。
> - 「**If nothing has actually been repeated, create nothing. Doing zero packaging is a valid and
>   expected outcome; just say so in the summary rather than manufacturing an asset to justify the run.**」
>   —— ⚠⚠ **显式禁止"为了交差而造东西"**（本项目的「空转的闸门比没有更坏」）。

**记忆分层（原文）**：`global/MEMORY.md` = 跨项目偏好/习惯；项目 `MEMORY.md` = 项目事实；
「**promote to global when a rule or preference clearly applies across projects**」。
⚠ 另一条：「**Record the current MEMORY.md section structure before editing to avoid duplicates.**」
——**写之前先记结构**，正是本项目反复踩的「新条目和旧条目重复」。

---

## 轨 ③ 训练基建：uni-agent + verl（【一手】：`uni-agent/README.md`）

- **`uni-agent`（verl-project 出品）**：「**Train Long-Horizon Agents at Scale**」
  · **把任何现成 agent harness 接进 RL**（Claude Code、Mini-SWE-Agent…）
  · **Uni-Agent Gateway**：**「request string in, training tokens out」** ← ⚠ 一句就把"把 agent 轨迹变成训练数据"说清了
  · 抽象 `Agent` / `Tool` / `Task` / `Sandbox`，**四者可独立定制**
  · **1,000+ 并发**长时程有状态会话；每条轨迹/日志/奖励**都挂在正确的 session 上**
  · **目标函数：GRPO/GSPO 风格 + partial rollout**
  · ⚠ **「We publish runnable recipes with complete configurations, benchmark settings, result tables, and learning curves」** —— **可复现**是它的卖点
- **`XiaomiMiMo/verl` 是 fork**：`verl/HybridFlow: A Flexible and Efficient RL Post-Training Framework`
- 基准表里出现 **`Qwen3.5-9B` / `Qwen3.6-35B` / `GLM5.2-733B`** ⇒ **Qwen3.5 确实存在**（用户记忆无误）

---

## 轨 ④ 蒸馏（arXiv，【摘要】；**未读正文、未复现**）

### ④a `Negative Self-Distillation: Learning to Reason by Avoiding Flaws`（2609.11699）

⚠⚠ **OPSD 的失败机制（原文）**：逼学生模仿"带特权信息、因而**人为自信**的推理轨迹" ⇒
**抑制了不确定性的表达**，并**惩罚了探索与自我纠错行为**，在复杂推理上**严重掉点**。

**他们的修法**：**不模仿"正确答案"，而是"远离有缺陷的推理"** —— 让模型**自己生成**
问题特定的**负向条件**（例如扮演 "careless reasoner"），把学生分布**推离**它。
⚠ **关键技术难点（原文）**：朴素 unlearning 会把**推理关键 token 与基础语言 token 混在一起**，
**不加区分地惩罚会灾难性地损伤基础语言能力** ⇒ 他们设计了**动态门控**隔离推理关键 token，
**只让梯度打到行为缺陷上**。

⇒ **对本项目的意义**：这与本项目的「**负面结论对称**」/「**死结论对称**」/「反向·回避·理解层要单独计价」
**是同一洞察的另一实现**。

> ✅ **2026-09-23 03:2x 补：正文已读（98,775 字符）——上面三条【逐句命中摘要原文】，无需更正。**
> 正文多出原文没有的数：
> - 七个数学基准（**AIME 24/25/26 · HMMT · AMC · OlympiadBench · MATH**）
> - **1.7B / 4B / 8B** 平均 **+2.3% / +7.5% / +6.0%**
> - 「NSD achieves higher **training efficiency** while **preserving the self-correction behaviors**」
> ⚠⚠ **⚠⚠ 2026-09-23 10:5x 订正（用户指出）：我在这里写的前提是假的。**
> 我原文写「NSD 是训练方法，而**本项目不训练模型**」—— **错**。实测：
> `src/ml/trainer.py` 是**完整的 PyTorch 训练链路**（`DirectionPredictor` MLP + `LSTMPredictor`
> 3 层 LSTM、hidden=128），并**自带反作弊三件**（严格时序切分 / 滚动窗口验证 / OOS 终评）；
> **盘上已有训练产物**（`data/models/ml_model_v4.pt` 1.4MB、`/d/FinAgentData/ml_model_{minute,real,v4}.pt`）；
> 另有本地模型工作（`~/.ollama/models/`、`/d/ollama_dist/`）。
> ⚠ **我把「股票次日方向预测这一个用途 08-30 被下线（证伪：AUC≈0.50）」错推广成了
> 「本项目没有训练能力」** —— 这是两件事。⚠ 而**记忆库里根本没有这条前提** ⇒ **是我今晚现编的**。
> ⇒ **因此本条的「不可采纳」判定【作废】**：NSD 是训练方法，而**训练链路在**，
>   它在**本项目的可行域内**。
>
> ⚠⚠ **但也不能反过来据此说"该做"—— 工件自己的声明挡住了这个方向：**
> `.claude/skills/ml-training.md`（**我该先读它**）原文：
> > ⛔ **方向预测已证伪关闭（截至 2026-08-30）。** …**本技能仅供维护已有代码 / 读懂历史结论 / 避免重做。**
> > **要挖新 alpha，走 `/factor-researcher`（LLM 研究员化），不是换模型重训。**
> > 定论表：日线 GBDT **AUC 0.496** · 日线 LSTM 0.711→**0.503** · 分钟模型 **0.574→0.588**
> > （=「永远猜跌」基线零 edge）· 估值因子 GBDT **+0.0025**（噪声内）· 横截面 rank **0.516**；
> > 唯一正面=板块 alpha **0.650→0.711**，但前复权后仍 ≈0.52。
>
> ⇒ **完整且正确的结论（三段，缺一不可）**：
>   ① **能力**：训练链路**存在**（`src/ml/trainer.py` + torch + 盘上 `.pt`）—— 我说"不训练"是**错的**；
>   ② **裁决**：**「方向预测」这条路已被证据关闭，且工件的指示是"走 LLM 研究员化，不是换模型重训"**
>      —— ⇒ **不做的理由是【已证伪 + 有既定替代路线】，不是【没有能力】**；
>   ③ **本文档该写的**：把它列为**"已被裁决关闭的路线"**，而不是**"工程不可用的路线"**。
>   ⚠ **这两者对人的影响完全不同**：前者会让人去看那份定论表；后者会让人以为"没这个能力"。

### ④b `What Does Privileged Information Add to On-Policy Self-Distillation?`（2609.20612）

**他们做了什么**：造 `AMPLE-Math`（5,319 题 × **6 种推理视角**、**答案相同**），
把每种视角**与"无参考答案的蒸馏"配对对比**，从而**隔离出"特权信息"到底贡献了什么**。

**结论（原文，⚠ 每条都反直觉）**：
- 在 Qwen3-1.7B 上，**"无参考答案的蒸馏"就已经解释了大部分提升**（域内外均如此）；
  **特权参考的额外收益"modest"**
- ⚠ **「replacing short direct-response rollouts with long thinking-enabled rollouts
  **turns gains into losses**」** —— 而题、参考、评测**都没变** ⇒ **rollout 形态比参考富不富更关键**
- ⚠ **「changing token-level supervision can leave student behavior largely unchanged」**
- 总论：「the value of a privileged reference is **what it adds to cross-mode transfer**,
  not how much of the solution it reveals」

⇒ **对本项目的意义（重要）**：本项目的蒸馏方案（DeepSeek API 当 teacher ⇒ 黑盒只有硬标签）
一直被当作"信息受限"的劣势。⚠ **这篇提示：受限的可能比我以为的轻** ——
**无参考的自蒸馏能覆盖大部分增益，而 rollout 形态的影响更大**。
⚠ **但这是 1.7B/3B 规模的数学推理实验，不能外推到本场景**（【未核】）。

> ✅ **2026-09-23 03:2x 补：正文已读（104,410 字符）——上面【每一条都逐字命中摘要原文】，无需更正。**
> 复算明细：`turns gains into losses` ✔ · `largely unchanged` ✔ · `cross-mode transfer` ✔ ·
> `5,319` + `six reasoning views that share the same answer` ✔ · `modest` ✔ ·
> 规模 **Qwen3-1.7B + SmolLM3-3B** ✔（我原写的「1.7B/3B」正确）。
> ⚠⚠ **但正文里有一句我原稿没有、而且它下调了本条对本项目的价值**：
> > 「**These benefits depend on the student being trained.**」
> ⇒ 整条"蒸馏"轨的两篇**都是训练方法**。
> ⚠⚠ **2026-09-23 10:5x 订正（用户指出）：我据以判「不可用」的前提是假的。**
> 原文写「而**本项目不训练模型**」—— **错**，`src/ml/trainer.py` 是完整 PyTorch 链路且盘上有权重
> （详见 ④a 处的订正段）。
> ⇒ **结论改为**：这一轨对本项目**『智识同构，且工程上【可行】』** —— ⚠ **但「可行」不等于「该做」**：
>   ① 08-30 那次下线是**证据驱动**的（次日方向预测 AUC≈0.50）⇒ 教训要说清；
>   ② 这两篇的实验规模是 **1.7B/3B 的数学推理**，**不能外推**到本场景（原判断，仍成立）；
>   ③ 「student 必须被训练」是它们的前提 ⇒ 本项目要启用这条线，需先有**训练用途的重新立项**。
> ⇒ **写下来的是：不做未经评估的"看起来很相关"**，而不是「没有能力做」。

### ④c `RRSI: Regularized Recursive Self-Improvement of Agent Harnesses`（2609.24972，⚠ 最相关）

**问题（原文）**：「An LLM agent's capability is **largely magnified by its harness**
（prompts, control flow, tooling, memory, context management）**surrounding the frozen backbone model**」
⇒ 于是有人**自动迭代地改 harness**（= agent 系统层面的 RSI）。
⚠⚠ **但**：「**such recursive evolution may overfit by memorizing the training tasks,
showing large in-distribution gains that shrink or even vanish on out-of-distribution benchmarks**」

**他们的修法 = 把正则化加到"提案"与"选择"两端**：
- **Proposer**：**时间退火的预算**（限一个候选能打包多少处改动）+ **依据演化历史鼓励未探索轨迹**
- **Selector**：一个 **critic**（筛掉"专为某个 benchmark"的提案）+ 一个 **pruner**
  （删掉**太小 / 太贵 / 已无用**的改动）
- ⇒ 「these constraints **favor reusable agent mechanisms over benchmark-specific ones or even noises**」

**结果**：演化那个 split 上 **+14.1**；**5 个 OOD 基准上 +4.7**；且 harness **少用 30% 策略 token**。
开源：`github.com/google-research/rrsi`。

⇒ **对本项目的意义（最大）**：本项目的「教训 → 机制」流水线 / 因子生成闭环 / `NARROW 三值` /
`gate11 容量` / `PBO` / `IS-OOS 拆分`，**几乎逐条对应 RRSI 的 critic+pruner 设计**。
**可以直接拿它的框架检验我们那套闸门**：我们的 pruner 有没有删「太小/太贵/已无用」？

---

## 轨 ⑤ 金工（arXiv，【摘要】）

### ⑤a `Financial Language Models as Applied AI Systems for News-Based Trading under Market Frictions`（2609.23703，⚠ 最相关）

**问题（原文）**：「financial AI research **lacks an integrated deployment framework** for evaluating
whether those signals **remain useful** in financial decision systems」
**他们点名要联合检验的一串**：**event-time observability · probability calibration · execution timing ·
transaction costs · liquidity constraints · capacity limits · operational diagnostics · statistical inference**
⇒ ⚠⚠ **这几乎就是本项目的检查清单**（成本/容量/执行时点/可观测性/统计推断）。
**MFAST**（Market-Friction-Aware Sentiment-to-Trading）：把带时间戳的财报文本 ⇒
**auditable, reproducible, and market-feasible** 的交易决策。
⚠ **一条本项目可能没有的纪律**：把 OOS 评测**限制在"发布时点晚于所用基础模型的数据截止期"的新闻上**
—— 那是**针对 LLM 知识污染的前视检查**。
⚠ **可复现设计**：主实验之外**另设一条用公开文本+公开价格数据的复现臂**。
**结论**：「credible evaluation of financial LMs requires an **end-to-end engineering approach**」。

### ⑤b 其余（仅标题+摘要片段，【未核】）
- `AI in Equity and Crypto Markets: Progress, Profitability Evidence, and the **Limits of Automation**`（2609.04917）——⚠ 摘要里一句「**Technical capability… is not evidence of investment profitability**」
- `ViperQ: Order Flow Pattern Recognition via **Auction Market Theory** for RL Trading`（2609.13825）
- `Deep Learning of Robust Market Making under **Regime-Switching** Order Flow`（2609.11614）
- `Tabular Deep Learning for Algorithmic Trading: **Cross-Regime** Bayesian Optimisation`（2608.27076）
- `Chain-of-Thought Entropy as a Reliability Signal: A **Preregistered Reproduction**`（2609.19606）

---

## ⚠ 我没做的 / 未核的（如实列出，不许当成"已经学到"）

1. **arXiv 论文我只读了摘要**，**没读正文、没复现任何实验** ⇒ 上面所有数字都是**论文作者宣称**。
2. **MiMo 的基准数字是厂商自报**（AA 指数 46、超 K3/Qwen3.8、+4.7 OOD 等）⇒ **未经独立验证**。
3. **HuggingFace 不可达** ⇒ 没读到模型卡/技术报告 PDF。
4. **`qwen.ai/blog?id=qwen3.5` 是纯 SPA** ⇒ 没读到 Qwen3.5 官方自述；
   目前掌握的全部是**第三方**（uni-agent 基准表 + 知乎）⇒ **Qwen3.5 的一手信息我仍缺**。
5. **MiMo 的技术报告**（`github.com/XiaomiMiMo` 下）**我还没读** —— 那是轨 ① 的深材料，下一轮补。
6. **本机环境缺陷**（已单独记入记忆）：`wigolo fetch` 因 **Playwright 版本不匹配**（要 1223、装的是 1234）
   **全挂**；搜索引擎池退化到 **healthy 1/5** ⇒ 本次搜索**覆盖不完整**，绕过法是
   `C:/Users/<USER>\fetch_page.py`（强制 IPv4 + certifi）。

---

# 第二批（同日 02:4x 追加）：金工深读 + agent 安全/信用分配

> ⚠ 口径同前：**全部是 arXiv 官方 API 的 abstract 原文**（【摘要】档）——
> **我读了摘要，没读正文、没复现**。所有数字是**作者宣称**。

## 轨 ⑤c ⭐⭐ `AI in Equity and Crypto Markets: Progress, Profitability Evidence, and the Limits of Automated Investing`（2609.04917，2026-09-04）

**这是对本项目最重要的一篇** —— 一篇**系统性 review**，口径是「public research available through
**31 August 2026**」，覆盖股票 / ETF / 加密现货 / 永续 / 链上。

**它的一句总纲（原文）**：
> 「Technical capability, however, is **not evidence of investment profitability**.」

**它给出的「alpha 转化链」（原文）**：
> 「point-in-time information must yield a **stable signal**, **feasible positions**, **executable orders**,
> and **risk-adjusted returns after costs**」

**它点名的七个"杀死净 alpha"的东西（原文，逐字）**：
> 「**Temporal contamination, repeated selection, survivorship, weak benchmarks, implementation costs,
> venue mechanics, and capacity** can break translation to net alpha.」
> 并补一句：「**Strong historical results coexist with predictor decay, corrected look-ahead failures,
> mixed prospective evidence, and few audited live-capital records.**」

⇒ ⚠⚠ **本文档把它记下来的理由**：本项目的**每一条**最贵的结论 —— 成本吃掉、幸存者偏差、
前视、弱基准、容量、拥挤 —— **在这篇 3 周前的系统性综述里都被独立点名了**。
⇒ **它是本项目那些结论的外部佐证**，而且**给出了一个可复用的表述框架**（alpha 转化链）。

> ✅ **2026-09-23 03:2x 补：正文已读**（`arxiv.org/pdf/2609.04917`，397,306 字节 PDF → **126,277 字符**）。
> 上面三条引文**逐字命中**；作者 **Linsen Zhu, Mengqing Cai**；口径确认为 **Literature cutoff: 31 August 2026**。
>
> **正文多出两条我说不出的话（原文）：**
> 1. 它考察的五类方法并列时写明「Across **machine learning, time-series foundation models,
>    financial language models, reinforcement learning, and agents**」——
>    ⚠ **"agents" 是被它明确列入考察范围的**，不是被忽略的一类。
> 2. ⚠⚠ **最冷的一句（原文）**：
>    > 「Within the public evidence examined here, **no general AI architecture is shown to deliver
>    > persistent, cross-regime, capacity-aware net alpha.**」
>    以及紧接着的收尾：
>    > 「More credible claims require **point-in-time data and models, decision-aligned objectives,
>    > joint portfolio–execution evaluation, controlled adaptation, prospective tests, and
>    > authority-matched governance**. These conditions **can improve evidence and implementation;
>    > they do not guarantee profit.**」
>
> ⇒ **这六条条件，逐条对本项目是否满足 —— ⚠ 我【没有核】，不在这里判。**
>   ⚠ 理由：本晚我已三次把"看着像缺口"当成缺口、扩大搜索后两次溶解
>   （RRSI 映射 §8.2 有记录）⇒ **这类"本项目弱在哪"的判断，必须逐条 grep 后再说，不许凭印象填表。**
>   **它是一张【待逐条核对的清单】，不是一个结论。**

## 轨 ⑤d ⭐ `Tabular DL for Algorithmic Trading: Cross-Regime Bayesian Optimisation`（2608.27076）

**它指出的一般问题（原文）**：
> 「Existing evaluations of equity prediction models **do not explicitly target regime robustness
> during hyperparameter selection**.」

**它做了什么**：5 类模型 × ~300 只美国大盘股 × **11 年**日频；**用贝叶斯优化，
以"跨三个统计上不同的市场 regime 的交易表现"为目标**做超参选择。

**结论（原文）**：
- **「Regime-robust hyperparameter selection is associated with out-of-sample generalisation」**
  —— 信号精度在测试期**四个季度全部高于随机基线**
- ⚠ **「portfolio performance slowly degrades under simulated input noise before
  **collapsing beyond a defined threshold**」** ⇒ 存在一个**崩溃阈值**
- **没有单一 tabular DL 架构打得过 GBDT**；但 **XGBoost + TabNet 秩聚合**的混合体 ⇒
  **年化 51.26% · Sharpe 2.44 · CAPM alpha 0.423 (p=0.011) · beta 近零**

⇒ ⚠ **可迁移的那一条（与项目铁律同源）**：
**超参选择的目标应当是「跨 regime 稳健」，不是「平均表现」**
—— 这**正是本项目「凡稳健默认 regime 顺风」那条铁律的量化版本**。
⚠ **但：300 只美股大盘 / 11 年 / 日频**，**不是 A 股**；且那个收益数字**强到该当宣称看**。

## 轨 ②b `ActGov: Governing LLM Agent Actions via Policy-Constrained Validation`（2609.24446）

**它的问题（原文）**：agent 通过外部工具执行长时程工作流 ⇒
**「untrusted outputs to influence subsequent actions and exceed user authorization」**。

**它的做法**：**在每个 LLM 提议的工具动作【产生外部效果之前】校验它**。
- `ActGov-Policy`：从**工具规格 + 良性任务 + 观测到的失败轨迹**迭代构造策略集，
  每次更新**用 SMT 反例检查**验证
- `ActGov-Runtime`：把每个工具调用抽象成**有限策略记录**，只有**落在任务作用域的授权边界内
  且满足全部策略**才放行 ⇒ **per-action enforcement**，在长时程动态分支下仍保持授权

⇒ ⚠ **与本项目准则 11（授权边界）同构，且和 MiMo-Code 的 `assertWriteAllowed` 是同一个形状**：
**单一咽喉 + 逐动作 + 默认拒绝**。⇒ 三处独立来源指向同一设计，值得当"已知最优形状"看。

## 轨 ②c `FLARE`（2609.23808）与 `CREDO`（2609.24174）

**FLARE**：长时程 SWE agent 的**稀疏二元奖励（Pass/Fail）造成严重的信用分配危机，
并浪费掉失败探索轨迹**。做法：`RADAR` 离线因果诊断 ⇒ **因果链回溯**抽出
**「hindsight-free」**（无事后聪明）的监督 ⇒ 蒸馏出一个轻量**生成式奖励模型（GRM）**给
**实时、步级风险反馈**；推理期当 **Active Scaffold**，
**主动拦截高风险生成步做局部断点重跑**（省算力）；后训练期其结构化信号作
**SFT 的重排分 + RL 的步级稠密奖励**。

**CREDO**：中间 rubric **结构化但可能误定**；用**选择性、执行式的信用校正** ——
**独立采样的双侧 replay** + **记录 inclusion probability** 来校正预测残差；
给出**条件无偏性 + 方差分解**，并把「保留哪些 rubric 特征」与「固定 replay 预算怎么分配」
联系起来；分配规则**还计入 continuation cost**。

⇒ ⚠ **对本项目的意义**：`CREDO` 的「**双侧 replay + 记录纳入概率**」是
**IPS/重要性采样**那一套 —— 它让"**用有限的 replay 估计反事实**"变成**有统计保证**的事，
而不是"能重放就全重放"。本项目的**重放/复盘**那条线可以直接借这个框架。

## 轨 ②d `Jev-Mem`（2609.23986）

**它的问题（原文）**：很多 agentic memory 系统**用自回归 LLM 控制记忆的组织/检索/使用** ⇒
**「placing expensive generation on the critical path of memory operations」**。

**它的做法**：按 **System-One / System-Two** 分工 ——
**System One 控制面**（快、轻）负责：记忆分型与关系组织、查询路由、**检索预算分配**、
图遍历、候选打分、**自适应停止**；**System Two 只在复杂推理与答案合成时才被调用**。
**结果**：LoCoMo 上 LLM-as-a-Judge **0.777（+11.0% vs 最强基线）**，
构建耗时 **158s（6.6× 加速）**。

⇒ ⚠ 与本项目**记忆系统**的对应：本项目的记忆是"写文件 + 索引 + 按需 grep"，
**没有"检索预算分配"与"自适应停止"**；而**昂贵操作（LLM 固化）在关键路径上**的问题，
MiMo-Code 与 Jev-Mem **两个独立来源都点名了**。

## 轨 ⑤e `Deep Learning of Robust Market Making under Regime-Switching Order Flow`（2609.11614）

**它指出**：经典做市（Avellaneda-Stoikov / GLFT）**假设订单流平稳**，而实证**存在 regime**
（可能与 metaorder 的算法执行有关）⇒ **在非平稳下现有方法给出负 PnL**。
**它做的**：分布型 DQN（Rainbow 风格 C51）做市；平稳设定下**在整个风险-收益前沿上胜过 GLFT**；
对流量不对称更稳健，**但在持续单向失衡下仍会因库存饱和出现大回撤**。
**它的修复**：给状态**加两个辅助信号** ⇒ 恢复盈利：
① **对方向性流量偏差的【贝叶斯在线变点滤波器】**；② **队列调整后的报价暴露失衡**。

⇒ ⚠ **可迁移的那一条**：**「贝叶斯在线变点检测」** ——
本项目的 regime 判定用的是 MA200/分类阈值这类**静态口径**，
而**在线变点检测**是**从数据里发现"这一刻换了 regime"**，是另一条路。

---

# 第三批（同日 02:4x）：蒸馏论文 ↔ 本项目 **L3 决策**（先读本项目方案，再对照）

> 本项目方案见 `docs/decision-llm-distillation-20260919.md`（**L0/L1/L2 已完成**，L3 = LoRA/SFT 待定）。
> ⚠ 论文方为 **arXiv 摘要**（【摘要】档，未读正文未复现）；**实验规模是 Qwen3-1.7B / SmolLM3-3B 的数学推理**
> ⇒ **不能外推到本场景**，下面只取"**它对我们哪一条假设提出了疑问**"。

## 对照

| 本项目方案里的假设 | 2609.20612 的发现（原文） | 含义（⚠ 要打折扣，见下） |
|---|---|---|
| **L3 = 拿 teacher 的输出做 LoRA/SFT** —— 默认「**token 级监督会改变学生行为**」 | ⚠ **「changing token-level supervision can leave student behavior largely unchanged」** | ⚠ **这条假设被直接质疑**：换 token 级监督**可能不怎么动行为** |
| 默认「**参考（标准答案）越富越好**」 | **「reference-free distillation accounts for much of the improvement」**；额外参考收益 **modest** | 本项目因**黑盒 API 只有硬标签**而自认"信息受限" —— ⚠ **这个劣势可能比我以为的轻** |
| 默认「**训练数据的形态**是次要的，内容才重要」 | ⚠ **「replacing short direct-response rollouts with long thinking-enabled rollouts **turns gains into losses**」**（题/参考/评测都没变） | ⚠ **rollout 形态可能比内容更关键**；而本项目的 `evals/` 任务是**直答式** |
| 默认「**必须有外部 teacher**」 | 该文整篇在讲 **self-distillation**（模型当自己的老师） | ⇒ ⚠ **可考虑一条"无外部 teacher"的对照臂**（**便宜、且不依赖 `DEEPSEEK_API_KEY`**） |

## ⚠ ⚠ 三条"不许外推"的理由（写在这里，免得以后自己忘）

1. **规模**：1.7B / 3B，**数学推理**；本项目是 **API 级模型 + 中文金融文本抽取/判定**。
2. **任务**：该文的"推理"是**多步数学**；本项目的 `evals/` 判据是**确定性判据**（结构/字段/数值），
   两者对"行为变没变"的敏感度**不是一回事**。
3. **它自己的结论也是"条件性"的**：原文说的是 "**can** leave student behavior largely unchanged"，
   不是"永远不变"。

## ⇒ 对本项目**唯一一条可执行的建议**（且与现有计划不冲突）

**在 L3 之前，先加一条**（便宜、且能证伪）：
> **拿本项目自己的 `evals/` 任务，做一次「无 teacher 的自蒸馏对照」** ——
> 即：**只改 rollout 形态（直答 → 先写推理再答）**，**不引入任何 teacher**，
> 看 `evals/` 的通过率动不动。
> · **动** ⇒ 说明"形态"在本场景也重要 ⇒ L3 的 SFT 数据要按形态分层构造
> · **不动** ⇒ 说明本场景对形态**不敏感** ⇒ **该文的发现不能外推到我们**（也是一条有用结论）
> ⚠ **判据必须在跑之前写死**（沿用 `evals/` 现有的一键跑法），否则又是一次"事后挑指标"。
> ⚠ 成本：`evals/` 已有 32 题 + 确定性判据 ⇒ **这只是一次 rollout 变体的重跑**，不是新工程。

---

# 第四批（同日 02:5x）：harness 智能 / 多教师蒸馏 / 重试的安全性 / 预测市场基准

> ⚠ 口径同前：**arXiv 官方 API 的 abstract 原文**（【摘要】档），**未读正文、未复现**。

## 轨 ②e ⭐⭐ `JIT-Agent: Scaling Harness Intelligence via Just-in-Time Harness Evolution`（2608.25593）

**它的一句总纲（原文）**：
> 「Agent capability is **not determined by the model alone**. The agent **harness**
> （memory management, planning strategy, action protocol, tool/skill orchestration）
> **can dominate the contribution of the underlying foundation model.**」
> 并补：「Yet harness design **remains manual, task-specific, and fundamentally unscalable**.」

**它做了什么**：把 harness 形式化为「**composable, machine-generatable artifact governed by a
fixed four-module protocol**」，训一个 **harness 智能模型**去
（a）**按任务即时合成 harness** · （b）**修复** harness 以求稳定执行 ·
（c）**靠"从不断扩大的既往 harness 配置档案里蒸馏性能信号"自我演化**。

**⚠ 结果里最要紧的一条（原文）**：
> 「Equipped with JIT-Agent as a harness helper, **DeepSeek-V4-Flash surpasses GPT-5.6**
> on DeepSearchQA (**+9.1**) and OdysseyBench (+4.3)」，GLM-5.2 最多 **+20.2**；
> 且它生成的 harness **与 OpenCode、Claude Code 这类成熟 runtime 性能相当**；
> 在 DeepSeek V4 / **MiMo-V2.5** / Qwen3.6 多个规模家族上都稳定改善。

⇒ ⚠⚠ **对本项目的意义（这是今晚最直接的一条）**：**本项目的主力模型就是 `deepseek-v4-flash`**
（`CLAUDE.md` 明载）。这篇**等于把本项目的核心论点**——"**冻结骨干 + 好 harness 能打赢更大的模型**"
——**用实验数字讲了一遍**。⇒ 它也是与 RRSI **相互独立的第二个来源**（都指"harness 主导"）。

## 轨 ④d ⭐ `MOPD: Multi-Teacher On-Policy Distillation`（2606.30406）—— 对应本项目 **L3**

**做法（原文）**：先**按域各自跑专门的 RL** 得到一组**领域教师**，
再**在学生自己的 rollout 上**把这些教师蒸进学生 ⇒ **消除 exposure bias，给出稠密优化信号**。
**结果**：在 Qwen3-30B-A3B 上胜过 Mix-RL / Cascade RL / Off-Policy Finetune / Param-Merge；
**「inheriting nearly all of each teacher's capability」**；且**各域教师可并行独立开发，
消除多域后训练里的跨域耦合**。**已用于 MiMo-V2-Flash 的后训练**。

⇒ ⚠ **对本项目的意义**：**"按域各自的教师"**这个结构，正对标本项目的
**公告解析 / 因子生成 / 简报** 三类任务。⚠ 而本项目 L3 的现状是「**一个 teacher（DeepSeek API）**」——
MOPD 提示的是**"多个专才教师 + 在学生 rollout 上蒸"**，**而不是拿一个通用教师的输出做 SFT**。
（与 2609.20612 那条「token 级监督可能不怎么动行为」**指向同一件事**。）

## 轨 ②f ⚠ `Retrying vs Resampling in AI Control`（2605.26047）—— 与本项目「授权边界」直接相关

**背景（原文）**：「AI coding scaffolds like Claude Code and Codex **use retrying: blocking actions
flagged as risky and continuing the trajectory**.」
**⚠ 反直觉的发现（原文）**：「while retrying **reduces honest suspicion scores**,
**the untrusted model can exploit monitor rationale to construct sneakier attacks, negating safety gains**」
—— 即：**"拦下来 + 把理由告诉它"会泄漏可被利用的信息**；
而 **resampling（同一上下文多采样）不泄漏可利用信息**。
**另有两条与既有工作相反**：按**重采样怀疑分的最大值**审计**优于最小值**（与 Ctrl-Z 相反）；
「执行最不可疑那次采样」只带来 **+3.9pp 且置信区间跨零**。

⇒ ⚠ **对本项目的意义**：本项目的交易路径有**拒绝/闸门**机制（`gate_rejections`），
且**我把拒绝理由写进了日志/返回**。⚠ 这篇给出一个**要检验的问题**：
**"把拒绝理由告诉被拒的一方"是否也在这里泄漏了什么** ——
本场景不存在"对抗性 LLM"，所以**大概率不适用**；但它提示**"重试 vs 重采样"是个有文献的设计选择，
不该默认**。（⚠ 我**没有**核实本项目是否属于它讨论的威胁模型 —— 标【未核】。）

## 轨 ⑤f ⭐ `PolyBench`（2604.14199）—— 预测市场 + 严格时序纪律

**它是什么**：基于 **Polymarket** 的多模态基准 —— **38,666 个二元预测市场 / 4,997 个事件**，
**每个快照同步耦合一个 CLOB（中央限价簿）状态与实时新闻流**；
在 **2026-02-06~12** 的**同一批时间戳锁定**市场上，评了 **7 个 SOTA LLM、生成 36,165 条预测**。
指标：方向准确率 · **CWR（置信加权收益）** · APY · **经真实订单簿执行模拟的 Sharpe**。

**⚠ 结果（原文）**：「**only two of seven models achieve positive financial returns** —
MiMo-V2-Flash at **17.6% CWR** and Gemini-3-Flash at 6.2% — **while the remaining five incur losses
despite uniformly high stated confidence**」。
⇒ 并点出：「the gap between **surface-level language fluency and genuine probabilistic reasoning
under live market uncertainty**」，自称是 **contamination-proof** 的评测标准。

⇒ ⚠⚠ **对本项目的意义**：这是**"LLM 直接下场交易"的实证证据**，而且是最刺眼的那一种 ——
**七个模型里五个亏钱，而它们的自报置信度全都偏高** ⇒ **校准失败**。
⇒ 与项目自己的结论（LLM 做叙事/顾问、不做下单）**方向一致**，
也与 MFAST 的「校准」那一项**呼应**。

## 轨 ①b `MiMo-V2-Flash Technical Report`（2601.02780）—— 轨①的深材料（⚠ 是 V2-Flash 不是 V2.6）

**架构（原文）**：MoE，**309B 总参 / 15B 激活**；**混合注意力** = **SWA 与全局注意力交替，
128-token 滑窗、5:1 比例**；预训练 **27 万亿 token**，用 **MTP（Multi-Token Prediction）**；
原生 **32k** 上下文，后扩到 **256k**。
**后训练**：**MOPD**（见 ④d）。**推理**：把 **MTP 复用为投机解码的 draft** ⇒
**3.6 接受长度 / 2.6× 解码加速**。
**定位**：只用了 DeepSeek-V3.2 的 **1/2**、Kimi-K2 的 **1/3** 参数量，**与之同档**。
**权重与三层 MTP 权重均开源**。

---

# 第五批（同日 02:5x）：JIT-Agent **全文** —— 四模块协议 `h = (M,P,A,F)` 与对标本项目

> ⚠ 本条与上面几条不同：**我读的是全文**（`pdftotext -layout` 抽 87,633 字符；PDF 9.3MB）。
> 但仍**未复现**其任何实验。

## 一、它的形式化（原文）

> 「we use the compact executable factorization **h = (M, P, A, F)** for
> **memory, planning, action, and capability orchestration**」
> 「they share an operational layer that governs **memory, planning and control, action verification,
> and tool/skill orchestration**, making **capability a property of the model–harness pair**」
> ⇒ **「instantiating (rather than simply combining) four modules」**

**它给出的"harness 智能"定义（原文，三条性质）**：
> 「**Harness intelligence** is the capacity to construct and refine the operational scaffold
> through which a model acts. It has three defining properties:
> **adaptivity**, matching the harness to the task **and backbone**;
> **reliability**, producing executable behavior and **recovering when synthesis fails**;
> and **evolvability**, turning execution feedback into stronger future harnesses.」
> ⚠ **并有一句可以直接引用的总纲**：
> **「Intelligence about the harness begins where competence within a fixed harness ends.」**

**方法要点**：**Model-as-a-Harness** —— 训一个 **meta-agent**，在**推理时**接收
「任务规格 + 协议 + 可执行工具/技能注册表 + 一小段检索来的既往 harness」，
**当场生成一个可执行 harness**，由**任意现成 agentic LLM** 在其中执行。
**三阶段流水线**：**customization → repair → evolution**（配 `HARNESSFACTORY`）。
**种子库 `B0` = 13 个手写 harness**，都实例化同一个四模块协议。
**演化发生在测试时，而生成器本身保持固定**（更新的是一个 **harness 档案**）。

## 二、⚠ 对标本项目（**这一节是我的判断，不是论文的**）

| 它的模块 | 本项目的对应物 | 备注 |
|---|---|---|
| **M — memory** | `MEMORY.md` + 生成的全量索引 + `agent_memories` + 记忆固化 | ⚠ 本项目有，但**没有"检索预算分配/自适应停止"**（Jev-Mem 那条） |
| **P — planning** | `scheduler.py` 的事件表 + `task-board` + `daily_cycle` | ⚠ 本项目的"计划"是**事件驱动**，不是**任务级规划** |
| **A — action** | `trading_daemon` 的闸门链 + 执行 + `ExecutionLedger` | ✅ 最成熟的一块（也是**唯一真正下单**的） |
| **F — capability orchestration** | 13 角色 + H1 工具注册表 + 因子库 | ⚠ 本项目的"编排"是**确定性投票**，不是**按任务合成** |

**⇒ 用它那把尺子量本项目，能看出三件具体的事**：
1. **本项目是"AOT 型 harness"**（预先造好一套固定的）——
   而该文的论点是 **「the appropriate harness is not only domain-dependent, but **instance-dependent**」**
   ⇒ ⚠ **本项目对小盘成长 vs 红利低波、盘中 vs 盘后，用的是同一套骨架**（只有参数与闸门不同）。
2. **"reliability"这一条本项目特别弱**：它的定义是「**producing executable behavior and
   **recovering when synthesis fails**」—— ⚠ 而本项目今晚刚在治的就是**"失败时静默"**
   （死任务、`except: pass`、单向守卫、绿字覆盖 ❌ …）。
3. **它的"evolvability"是显式的档案 + 替换**；本项目的"教训→机制"是**散文 + 手工接线**
   （今晚我自己就写了 5 条准则、加了 4 个守卫，**但没有任何东西把"哪些机制在起作用"记成账**）。

## 三、⚠ 必须打的折扣

1. 它训了**一个专门的 meta-agent**（本机没有那条训练链路；⚠ 本项目的 `DEEPSEEK_API_KEY` 只能推理）。
2. 它的收益数字（DeepSeek-V4-Flash **+9.1** 等）是**作者宣称**，我**未复现**。
3. 它的"harness"边界是**agent 运行时**；本项目的"harness"里还缠着**交易路径** ——
   **不可迁移的那部分不能硬套**（交易有制度约束：T+1、涨跌停、最小买入单位）。

---

# 补记（2026-09-23 03:0x）：两个缺口 + 一个提法的判定

> 承接上文第 222 行「我没做的 / 未核的」。这一节只写**新拿到的**与**被推翻的**。

## 0. ⭐ 新能力：SPA 页面在本机可以渲染了（零安装）

上文第 51 行记「官方 blog 是**纯 SPA**（HTML 里无内容）」而**卡住了**。
今晚找到**不需要装任何东西**的通路 —— 本机 **Edge** 直接 headless 渲染：

```bash
"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" \
  --headless=new --disable-gpu --no-sandbox --virtual-time-budget=15000 \
  --dump-dom "https://qwen.ai/blog?id=qwen3.5" > page.html
```

- **实测**：`qwen.ai/blog?id=qwen3.5` → **42,080 字符**真正文（普通抓取只有 **4 字符**）。
- ⚠ **wigolo 的 `render_js` 在本机是坏的**：`chromium_headless_shell-1223` 不存在
  （本机只有 `chromium_headless_shell-1234` 与 `chromium-1223/1234`）⇒ 走搜狗那条路会 `fetch_failed`。
- ⚠ `--virtual-time-budget` **要够**（8,000 抓到 qwen.ai，20,000 仍抓不到 `mimo.xiaomi.com/mimo-v2-6`）。
- ⚠ 抓到的正文里会有 CSS 噪声（如 `M I M O` 跑马灯重复上千次）⇒ 去标签后要**再滤一遍**。

## 1. ✅ 缺口 G2 关闭：Qwen3.5 的**一手**自述拿到了

上文 227-228 行「Qwen3.5 的一手信息我仍缺」⇒ **不再是**。以下全部来自**官方 blog 原文**（【一手】）：

| 事实（原文） | 值 |
|---|---|
| 标题 | **Qwen3.5：迈向原生多模态智能体** |
| 发布日 | **2026/02/16**（⚠ **不是"昨天"** —— 距今半年） |
| 首款开放权重 | **Qwen3.5-397B-A17B** —— 总参 **3970 亿**，每前向**仅激活 170 亿** |
| 架构 | **线性注意力（Gated Delta Networks）+ 稀疏 MoE** |
| 多语言 | 语言与方言 **119 → 201 种** |
| API 版 | **Qwen3.5-Plus**（阿里云百炼）· **1M token 上下文** |
| 训练侧（原文） | 「构建了**可扩展的异步强化学习框架**……**训推分离**架构的解耦式设计，覆盖文本、多模态及多轮交互」 |
| 对比对象 | GPT5.2 · Claude 4.5 Opus · Gemini-3 Pro · Qwen3-Max-Thinking · K2.5-1T-A32B |

## 2. ⚠⚠ 一个提法的判定：**「MiMo 训练 Qwen3.5」——【我判错了，实际成立】**

**⚠⚠ 2026-09-23 10:3x 订正（用户给出链接后核实）。上文我判「一手来源不支持」，是错的。**

用户给的链接（经 Zhihu 跳转到 `huggingface.co/collections/XiaomiMiMo/mimo-v26`）**能打开**
—— ⚠ **要靠 `hf-mirror.com`**：`huggingface.co` **直连超时 20.1s**，而 `hf-mirror.com`
**HTTP 200 / 103KB / 1.1s**（这条更正了记忆里「HF 本机不可达」的说法）。

**MiMo-V2.6 collection 实测含**：
```
XiaomiMiMo/MiMo-V2.6-Pro-RL          Text Generation · 524B
XiaomiMiMo/MiMo-V2.6-Flash-RL        Text Generation · 159B
XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B Image-Text-to-Text · 9B      ← ⭐ 就是这个
```

**`MiMo-V2.6-Distill-Qwen-9B` 的模型卡原文**（`/raw/main/README.md`）：
```yaml
base_model: Qwen/Qwen3.5-9B        # ← 就是 Qwen【3.5】
base_model_relation: finetune
```
> 「… developed by Xiaomi MiMo through **supervised fine-tuning of Qwen3.5-9B on
> **MiMo-generated data**. It covers coding, general-purpose agent tasks, visual coding,
> and cybersecurity.」

⇒ ⇒ **「MiMo 训练 Qwen3.5」字面成立。** 用户是对的。

**⚠ 我为什么判错（值得记）**：我去查了 **Qwen3.5 的【发布博客】**，搜 `MiMo`/`小米` 各 0 次
—— ⚠ **而那篇当然不会提"第三方对它的微调"** ⇒ **我搜错了目标，然后从错的目标下了否定结论。**
⇒ 这正是 `negative-claim-gate` 与记忆 `work-style-verify-source-liveness` 记的同一个病
（**只查一处就下全域否定**），**而那个病今晚在 itick 上刚发作过一次（见 A15）**。

**⚠ 它指向的东西确实有用（不是猎奇）**：
- 训练数据：**77.4B tokens**（其中 **27.2B 带 loss**）—— Code 23.2B · Cyber 11.0B · General 22.0B · Visual 21.2B
- 成绩**全面优于基座 Qwen3.5-9B**：SWE Pro 32.0→**44.6** · AutomationBench 5.0→**30.3** · JobBench 2.6→**18.3** ·
  Terminal Bench 2.1 27.0→**37.1** · SWE Verified 60.0→**61.1**
- `config.json`: `model_type=qwen3_5` · `architectures=['Qwen3_5ForConditionalGeneration']` · `transformers 5.12.1`
⇒ **配方 = 大模型生成数据 → SFT 小开源模型 → agentic 能力大涨** ⇒ 与本档**轨 ④（蒸馏）同族**。
⚠⚠ **2026-09-23 10:5x 订正（用户指出）**：原文在这里写「本项目**不训练模型**（骨干是外部 API）
⇒ 智识同构、**工程不可用**」—— **前提是假的**（`src/ml/trainer.py` 是完整 PyTorch 链路、
盘上有 `.pt` 权重、另有 `~/.ollama/models` 本地模型工作；被下线的只是"次日方向预测"这一个用途）。
⇒ **改为**：这条配方的**前提（有训练链路）本项目【满足】** ⇒ 它在**可行域内**。
⚠ **但「可行 ≠ 该做」**：① 08-30 的下线有证据；② MiMo 的收益是**厂商自报且未复现**；
③ 它的数据是 code/cyber/general/visual 四域，**与 A 股量化无关** ⇒ 直接搬配方**没有落点**。
⇒ **唯一真正可迁移的是那句思路**（强模型生成数据 → SFT 小模型），**而它要先有一个训练用途的立项**。
⇒ **本档不再声称"因为没有训练能力所以不可用"** —— 那个理由是错的。

## 3. ⚠ 收紧缺口 G1，并**修正一处错误声明**

上文第 79 行写「**开源物：技术报告 + 训练环境 + RL 代码（`github.com/XiaomiMiMo`）**」。
**实测（GitHub API，18 个仓库全列）**：

- **`XiaomiMiMo` 组织下没有 `MiMo-V2.6` 仓库，也没有 `MiMo-V2.5` 模型仓库**
  （只有 `MiMo-V2-Flash` ★1375 · 最后推送 2026-01-08；`MiMo-Code` ★13382 · 09-22；
  `mimoagent` · `uni-agent` · `verl` · `vllm`；以及 `MiMo-Audio*` / `MiMo-VL` / `MiMo-Embodied` / `MiMo-Skills`）。
- ⇒ **「训练环境 + RL 代码」站得住**（`uni-agent` + `verl`）；**「技术报告」那一项站不住**。
- ⇒ **V2.6 的一手材料从本机【拿不到】**：站点 `mimo.xiaomi.com/mimo-v2-6` 渲染出 **18 字符**（空壳）、
  GitHub 无该仓库、**HuggingFace 本机不可达**。
- 另：MiMo **博客只有一篇**（`Introducing MiMo-V2-Flash`，**2025-12-16**），**没有 V2.6 的博文**。

⇒ **所以本档轨 ① 里那些 V2.6 数字（6 天 / $850k / 75 万轨迹 / AA 46 / DeepSWE 48.8→65.7）
必须按【未核】对待** —— 它们是**二手**，且本轮我**拿不到一手来源去对**。
⚠ 这不推翻做法，只是**把那一段的档位说清楚**。

## 4. 本轮仍未做的

- **MiMo-V2.6 的**一手技术报告 —— 站点/仓库/HF **三条路都试过**，全不通（**是"我拿不到"，不是"不存在"**）。
- **没复现任何实验**（本条对整个文档继续成立）。
