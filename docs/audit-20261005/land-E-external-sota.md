# Land-E 外部 SOTA 检索 — 小模型 / 蒸馏 / LLM 因子 / 自主交易 agent 失败模式

- 检索日：2026-10-05
- 范围：2025–2026 文献 / 开源（外部检索，⛔ 未改仓库其它文件、⛔ 未写库）
- 本文件仅新增；同目录其它文件未触碰。

## 0. 取证方法与通路状态（先读）

| 通路 | 状态 | 说明 |
|---|---|---|
| wigolo `search`（内置引擎池） | **降级**（`engine_pool.degraded=true`, `pool_collapsed`） | 仅 `bing`+`marginalia` 存活；`duckduckgo`/`wikipedia`/`mojeek` 熔断。结果含大量品牌撞名（"small language model"→"3B Scientific"、"factor"→词典页）。**结论：本文件的结论不建立在 search 结果上。** |
| **arXiv API**（`export.arxiv.org/api/query`） | **可用**（HTTP 200，~0.6–1.4s） | 本文件主力通路。返回的是**论文自带的 abstract 原文**，非工具综合。 |
| **Semantic Scholar Graph API**（`/paper/DOI:`） | 可用 | 用于核 Nature 论文。 |
| Semantic Scholar `search`（关键词） | **通路失败**：HTTP 429（限速） | 该次查询未取到；已用 DOI 直查替代。 |
| **GitHub REST API**（`api.github.com/repos/...`） | 可用 | 核 OSS 仓库存在性。 |
| `nature.com` 直取 | **通路失败**：HTTP 303 重定向循环 | 已换 Semantic Scholar DOI 通路复核成功。 |

**关于「综合/answer 模式自造具体值」**：本次**未**使用 wigolo `format:'answer'` / `research`、也未使用 `agent` 的 LLM 综合。所有数字均直接抄自被引文档的 abstract 原文（arXiv Atom / S2 JSON）。因此下文具体数字默认来自**一手文档**；但须声明：**arXiv abstract 是作者自报结果，未被本仓独立复现**。凡我**无法**从原文取到、只能由其它来源转述的，单独标 `[二手]` 或 `[未核]`。

标记约定：
- `[一手]` = 论文原文 abstract / 官方仓库 / 官方 API 文档本身。
- `[二手]` = 综述、二次引用、他人转述。
- `[未核]` = 只出现在转述里、我没拿到原文的具体值。

---

## 1. 问题 1 —— 3B 级本地小模型做「路由 + 结构化抽取」

### 1.1 可行的做法（有一手证据）

- **把 SLM 当「每次调用的相关性分类器」而不是当执行者**：`Toward SLM-based agentic task-tool intent matching`（arXiv:2610.03213, 2026-10-02）把 SLM 训练成 *task-tool relevance classifier*，对每次 tool call 独立打相关性分，供下游 enforcement 用；训练手段是 prompt-optimization + SFT + GRPO。`[一手]` https://arxiv.org/abs/2610.03213
- **SLM 集成 + SLM-judge 反馈环**：`Beyond Leaderboards: Tokenomics of Agentic Small Language Model Ensembles`（arXiv:2610.00954）在 IFEval(541 prompt) 上，最佳集成严格准确率 **97.34%**，比作者所称最强单模型基线（文中写 `gpt-5.4`）高 **5.81 个百分点**，且在更低成本区间。`[一手]` https://arxiv.org/abs/2610.00954 —— ⚠ 文中 `gpt-5.4` 与该 5.81pp 均为**作者自报**，我未独立复核。
- **函数面（function surface）的表征方式比参数量更决定成败**：`From Fixed Keys to Readable Schemas: SLMs for Vehicle Agent Function Calls`（arXiv:2609.09476）在 9,822 条 / 79 个车控函数上对比 Functional Token（FT）vs Schema-in-Prompt（SIP）：
  - 已见函数上 **270M 可追平 1.7B**，"scaling 收益有限"；
  - **held-out 函数上 FT 结构性零分**（只能发训练时见过的函数），SIP 可泛化；
  - 越界请求：FT 会**调用一个不可用但训练时被学到的函数**，SIP 更可靠地拒答。
  - 结论原话大意：*"function-surface representation, rather than model scale alone, determines the capabilities and failure modes"*。`[一手]` https://arxiv.org/abs/2609.09476
- **结构化抽取的数据质量是 SLM 的瓶颈，不是参数量**：`Data Turnstile`（arXiv:2607.29250）——"SLMs cannot compensate for low-quality supervision through sheer capacity"；Qwen3-0.6B 用其合成数据无 CoT 达 BFCL 单轮 **75.9%**，超过开思考的 base（67.4%）。`[一手]` https://arxiv.org/abs/2607.29250
- **域内窄任务：本地 SLM 打得过零样本 LLM**：`Where A Small Language Model Helps in Invoice Categorisation`（arXiv:2608.18033）——单卡微调 SBERT 达 **0.96** 准确率，高于零样本 LLM 与 vendor-identity 基线；新客户约 **100 张**发票即达 0.9 F1。`[一手]` https://arxiv.org/abs/2608.18033
- **大 teacher + 小 student 的「记忆蒸馏」**：`Agent Memory Distillation`（arXiv:2608.07169）用 GPT-5-mini 作 teacher，四种 4B–8B student 在 AppWorld/BFCL V3/ToolSandbox 上平均提升 **27.2 / 11.2 / 3.4 pp**；且 **4B 学生获益最大**，teacher 有效性取决于 **teacher 能力 × student 兼容性**。`[一手]` https://arxiv.org/abs/2608.07169

### 1.2 失败教训（关键，且多是"看起来在工作"）

- ⭐ **路由的不确定性信号可能不比随机好**：`CreateScore`（arXiv:2610.02972）用贝叶斯网络把低不确定度交本地 **8B**、高不确定度上送 **120B**：token 用量降 **65.2%**，但——**不确定性信号并不能识别 8B 出错的那些决策**：外送决策与参考模型不一致率 16.2%、本地解决的不一致率 19.4%，**AUROC 0.47（95% CI 0.39–0.56）= 不比随机好**。作者结论：这是"可审计的降本机制，**尚不是**有针对性的错误探测器"。`[一手]` https://arxiv.org/abs/2610.02972 —— 这一条直接回答"**什么时候不值得**"：**当你需要的是"接住小模型出的错"时，仅靠小模型自报的不确定度不够。**
- ⭐ **域适配会带来"可信度代价"，且三种安全策略里有两种反而变坏**：`Trustworthiness Costs of Domain Adaptation in SLMs`（arXiv:2608.00042，216 组配置 × 3 seed）——baseline QLoRA 对 TruthfulQA MC2 影响很小（|Δ|<0.02）；但 **Dark ER 与 TA-LoRA 在已对齐模型上把 HarmBench ASR 分别抬高 +0.171 / +0.155**，个别配置 >+0.45。作者原话：挑战"replay / arithmetic-merge 策略能把对齐迁移到域适配 SLM"的假设。`[一手]` https://arxiv.org/abs/2608.00042
- **路由要先付"监督成本"，且未必回本**：`Routing Should Pay for Itself`（arXiv:2609.37402）——学路由需要先在历史 query 上跑多个候选模型收集质量反馈；作者观察到**路由质量往往在所有反馈收集完之前就饱和**，于是问"这次路由省下的钱够不够覆盖前期的采集开销"。`[一手]` https://arxiv.org/abs/2609.37402
- **独立打分选 top-k 会选到"共享失败模式"的模型**：`FlexRouter`（arXiv:2609.38585, COLM 2026）主张按 **answer coverage**（至少一个被选模型答对）建模 **互补性**（DPP），而非独立打分。`[一手]` https://arxiv.org/abs/2609.38585

### 1.3 架构（综述级）

- `Dynamic Model Routing and Cascading for Efficient LLM Inference: A Survey`（arXiv:2603.04445, TMLR 2026）—— 把路由/cascade 沿三维刻画：**何时决策 / 用什么信息 / 怎么算**；并指出实用系统常是**多种范式的组合**。`[二手·综述]` https://arxiv.org/abs/2603.04445
- OSS：`lm-sys/RouteLLM`（"serve and evaluate LLM routers — save LLM costs without compromising quality"）存在（GitHub API 200）。`[一手·OSS]` https://github.com/lm-sys/RouteLLM

### 1.4 一句话结论（Q1）

> **值得上本地小模型**：任务窄、输入分布稳定、类目有限、有稳定标注或可合成的高质量工具数据、且**只要求它做"过滤/分类/抽取"而不是最终裁决**时（发票分类、车控函数映射、tool-relevance 过滤）。**不值得**：一旦你需要"靠它自己报告的不确定度来接住它自己的错"（CreateScore 的 AUROC 0.47）——这时要么引入**独立**的校验器/确定性规则，要么别把决策权下放。参数量常常不是瓶颈，**函数面表征 + 监督数据质量 + 是否越过分布**才是。

---

## 2. 问题 2 —— 从大模型（如 DeepSeek）蒸馏到小模型

### 2.1 "用合成数据自蒸馏会退化"——这是已被反复证实的结论

- ⭐ **经典一手源**：Shumailov et al., *AI models collapse when trained on recursively generated data*, **Nature 2024**, DOI 10.1038/s41586-024-07566-y —— 原文 abstract：「indiscriminate use of model-generated content in training causes **irreversible defects**... tails of the original content distribution disappear」，且"can occur in LLMs as well as VAEs and GMMs"。`[一手]`（经 Semantic Scholar DOI 复核：https://api.semanticscholar.org/graph/v1/paper/DOI:10.1038/s41586-024-07566-y ；正文 https://www.nature.com/articles/s41586-024-07566-y ）
- **递归合成数据在域内也会退化**：`Recursive LLM Degradation in Biomedical QA`（arXiv:2609.34257）——PubMedQA，Qwen2.5 0.5B/3B，4 代 × 2 seed：recursive 条件的 disease/chemical entity F1、context-supported rate、ROUGE-L、cosine 相对 Human-Control **下降更大**；**3B 的退化幅度比 0.5B 更大**。作者谨慎声明：**"do not establish clinical hallucination rates or universal model collapse"**。`[一手]` https://arxiv.org/abs/2609.34257
- ⭐ **量级强的一手对照**：`No Model Required: Text Entropy Rate Filtering Mitigates Iterative Fine-Tuning Collapse`（arXiv:2610.01493, NeurIPS 2026）——Llama-3.1-8B 六代 QLoRA 坍缩实验：**基于 logprob 的过滤（最成熟的需模型通路）在任何指标上都无显著文本多样性收益（p>0.23）**；而纯文本的 Kontoyiannis 熵率 `h_k` 过滤 **+42% unique trigrams、+30% vocabulary、−19% repetition（均 p<0.001）**。`[一手]` https://arxiv.org/abs/2610.01493
- **"野生"AI 文本的缩放律**：`How Much Is an AI Token Worth?`（arXiv:2609.40295, WildAI, 83B tokens / 800 模型）——AI token 的收益**先升后饱和、随后翻转为害**；对高人工数据预算的模型"**几乎立即抬高 loss**"。建议：**目标是人文本时过滤 AI 文本**，先用尽人类文本再扩 AI 文本，并**分别报告人 / AI 验证 loss**。`[一手]` https://arxiv.org/abs/2609.40295

### 2.2 什么条件**值得**蒸馏 / 什么条件不值得

- ⭐ **`Distillation Scaling Laws`（Busbridge et al., arXiv:2502.08606, ICML 2025）** 是这一问最直接的一手答案：
  - **教师已存在 / 要服务很多学生** ⇒ 蒸馏优于监督学习，**直到一个随学生规模可预测增长的算力水平**；
  - **只有一个学生、且教师也要从头训** ⇒ **监督学习通常更优**（即：别为了一个学生去训一个教师再蒸馏）。
  - 提供 compute-optimal 的 teacher/student 算力分配配方。`[一手]` https://arxiv.org/abs/2502.08606
- **静态模仿的结构性缺陷**：`A Survey of On-Policy Distillation for LLMs`（arXiv:2604.00626）——主流工业配方"静态模仿教师文本"的问题是 **exposure bias 大致按序列长度平方增长**；On-Policy Distillation 改由教师在**学生自己生成的轨迹**上给反馈，目标把复合项压到线性。`[二手·综述]` https://arxiv.org/abs/2604.00626
- ⚠ **蒸馏可能"反向传递坏知识"**：`A Functional Perspective on Knowledge Distillation`（arXiv:2510.12615，22 组设置 / 9 架构 / 7 数据集）——发现"**一致而严重的、向学生的负知识非对称传递**（asymmetric transfer of negative knowledge）"，并称这在安全上有顾虑；其结论是 KD"更像数据依赖的正则器，而非稳健的压缩即传递机制"。`[一手]` https://arxiv.org/abs/2510.12615
- **成本/能耗要整体算**：`Towards Resource-Efficient LLMs: End-to-End Energy Accounting of Distillation Pipelines`（arXiv:2605.13981, ICML 2026）——若不含教师侧（数据生成、logit 缓存、评估），"蒸馏很省"的说法站不住；给出按能耗/预算选方法的规则。`[一手]` https://arxiv.org/abs/2605.13981

### 2.3 关于**顺序**：「先路由分流、后蒸馏」在什么条件下成立

综合上面的一手证据，成立条件可以写成：

1. **任务是"宽而杂的类目"** —— 若一个学生要覆盖 60 个类目，仿真是"每一类都要学生自己扛"；先按类目路由，再**每类各训一个专才学生**，学生容量才够。间接支持：`Student-Guided Teacher Distillation for LLM Task Routing`（arXiv:2610.02516）在**固定 60 类**上训紧凑分类器做 top-k 候选。`[一手]` https://arxiv.org/abs/2610.02516
2. ⭐ **当路由本身有"未解的死角"时，先路由尤其重要**：`CreateScore` 证明"小模型自报不确定度"**并不指向它出错的样本**（AUROC 0.47）。所以路由阈值/分流规则**不能**只由小模型自己给；要么用**独立**信号，要么**先按任务域硬切**（不依赖学生自评），再对每个域做蒸馏。
3. **当监督数据"每类都太少"时**：先分域再合成/蒸馏，每一域的数据密度才够——`Data Turnstile`（2607.29250）证明 SLM 的失败主要是**监督数据质量**，不是容量。
4. **反过来，不值得"先路由"的情形**：① 只有一个窄任务、学生已够（车控 270M 追平 1.7B）；② 路由的前期监督成本收不回（`Routing Should Pay for Itself`, 2609.37402）；③ 教师已存在且学生很多 —— 此时 `Distillation Scaling Laws` 说直接蒸馏更稳。

### 2.4 常见坑清单（Q2）

- **坑 1｜递归自蒸馏 → 尾部消失**（Shumailov 2024；2609.34257）。缓解：**保留并重复人类数据**、熵率过滤（2610.01493）、分别报告人/AI 验证 loss（2609.40295）。
- **坑 2｜静态模仿的 exposure bias 随长度平方增长**（2604.00626）⇒ 长程/推理任务上，学生会在它没训过的状态里累积错误。
- **坑 3｜把"截断的 top-k teacher 分数"当完整软标签**（2610.02516）：把未截断类的分数置零会**摧毁 dark knowledge**，引入**系统性偏差**而非无害的稀疏近似。`[一手]`
- **坑 4｜负知识非对称传递**（2510.12615）。
- **坑 5｜只算学生侧算力**（2605.13981）；**坑 6｜域适配后安全对齐退化**（2608.00042，见 §1.2）。
- **坑 7｜teacher 与学生不兼容**：`Agent Memory Distillation`（2608.07169）明说 teacher 有效性取决于 **compatibility**，不是越强越好。

---

## 3. 问题 3 —— LLM 生成 alpha 因子：什么有效、什么已被证伪

### 3.1 "有效"的一侧（有一手证据，但都带保留）

- **双链（生成链 + 优化链）+ 反思**：`Chain-of-Alpha`（arXiv:2508.06312，A 股）—— ⚠ **注意**：该条目的 arXiv 页带有管理员注记 *"This version has been removed by arXiv administrators as the submitter did not have the rights to agree to the license at the time of submission"* ⇒ 引用需谨慎。`[一手·有撤稿注记]` https://arxiv.org/abs/2508.06312
- **受限算子语言 + AST 沙箱 + 家族感知选择**：`Hubble`（arXiv:2604.09601）——把 LLM 限制在**可解释算子树**里生成，确定性横截面流水线评估；约 500 只美股票、3 轮、104 个有效候选、零运行崩溃；top 因子由 **range / volatility / trend** 家族主导（而非拥挤的 volume-only motif）；在 **2025-06-01→2026-03-13** 的留出期：两个 range + 两个 volatility 因子仍为正、部分达 HAC 显著，**而最弱的 in-sample trend 因子"materially decays"**。`[一手]` https://arxiv.org/abs/2604.09601
- **本地后训练 agent + 多样性**：`AlphaDiverse`（arXiv:2609.29014）——针对"长期研究会反复回到少数成功机制 ⇒ **research path collapse**"；用 SFT warm-start 本地 Planner/Realizer，再联合 GRPO；**研究反馈限定在 inner period，冻结最终模型在更晚的 outer period 评估（避免 test-set tuning）**。`[一手]` https://arxiv.org/abs/2609.29014
- **抗 alpha decay 的正则**：`AlphaAgent`（arXiv:2502.16789）——① 对已有 alpha 做 **AST 相似度**去同质化；② 假设-因子语义对齐；③ AST 结构复杂度约束。`[一手]` https://arxiv.org/abs/2502.16789
- **把搜索过程本身存成记忆**：`AlphaMemo`（arXiv:2606.20625）——记录"A 类编辑 motif 在 B 类父因子下有效/失败"的证据，**veto memory 抑制高置信失败模式**。`[一手]` https://arxiv.org/abs/2606.20625
- **关节搜索（把评分函数也当作搜索对象）**：`AI Trading's Alpha Singularity`（arXiv:2606.29194）——固定评分器做搜索会**过拟合评分器惩罚不到的东西**；提出 SJS 结构条件；**自报** holdout Sharpe +1.87 vs 最优基线 +1.334（且基线跨 seed 均值 −0.755）。⚠ **作者自陈 caveats：single-seed run、short-side 集中、面向 long-short**。`[一手·单 seed]` https://arxiv.org/abs/2606.29194

### 3.2 "已被证伪 / 高度可疑"的一侧（因子动物园 / 多重检验角度）—— 这是 2025–2026 最强的一手结论

- ⭐⭐ **泄露的 oracle 能骗过 Deflated Sharpe 与 PBO；而"诚实评估"把每一个 LLM 发现的策略都拒掉**：`What survives honest evaluation? Leakage-safe, search-aware assessment of LLM-driven trading strategy discovery`（arXiv:2608.27734）：
  - 一个**故意泄露未来信息**的 oracle，Sharpe **35**，**完全通过** Deflated Sharpe 与 PBO 检验 ⇒ **统计校正不能替代"结构性"的防泄露护栏**；
  - 系统记录**每一次**策略评估并按 trial 数 deflate；随着搜索推进，最好 in-sample Sharpe 上升，**而 deflation 阈值上升得更快**；
  - 453 只 point-in-time 美股 + 39 ETF 多资产、含真实交易/冲击/借券成本：**honest evaluation 认证被动基准、拒绝所有 LLM 发现的策略**（两个前沿模型、预算至 100 候选、5 次重复）。
  `[一手]` https://arxiv.org/abs/2608.27734
- ⭐ **后选择稳健性打分在真实数据上"无显著前瞻关系"**：`MinervaScore`（arXiv:2608.23808）——组合 DSR + PBO + SPA + MinTRL + regime 稳定性，用 **359,062** 条生产回测记录校准；合成数据上 AUROC **0.989**，但在**预注册的真实市场测试**上 **Spearman rho_s=0.013, 单侧置换 p=0.40**（即无显著前瞻关系）。作者自陈：这是**审计/报告层**，不是"已证明的真实市场可预测性"。`[一手]` https://arxiv.org/abs/2608.23808
- **债券因子复制危机**：`The Corporate Bond Factor Replication Crisis`（arXiv:2604.07880）——108 个信号 / 9 个主题簇，**多数先前文献中的因子在校正后不再产生统计显著的 bond CAPM alpha**；两个膨胀来源：① 成交价测量误差同时进入排序信号与收益分母（相关的 EIV 偏差）；② **非对称的事后收益过滤把未来信息嵌入因子构造**。`[一手]` https://arxiv.org/abs/2604.07880
- **期权因子动物园**：`Taming the Option Factor Zoo`（arXiv:2609.31263）——137 个期权隐含特征 → 20 个代表性 long-short，用 **Feng–Giglio–Xiu (2020) 的双选择 LASSO** 对 160 个股票因子检验：in-sample 下**股票因子解释期权因子约 91% 方差**，加期权因子**不显著提高最大 Sharpe**；只有 8/20（跳跃尾部、峰度、IV 凸性）在控制股票动物园后仍有非零 SDF 载荷，**4 个经 Bonferroni 后仍显著**。结论："期权增加的是几个定价维度，**不是新的 factor zoo**"。`[一手]` https://arxiv.org/abs/2609.31263
- **联合定价的 factor zoo**：`The Co-Pricing Factor Zoo`（arXiv:2604.04430）——分析 **18 quadrillion** 个模型；真实潜在 SDF 在可观测因子里是**稠密**的；贝叶斯模型平均 SDF 优于所有低维模型（样本外 Sharpe 1.5–1.8）。`[一手]` https://arxiv.org/abs/2604.04430
- **高阶项能"吃掉"动物园因子的 alpha**：`Higher-Order Asset Pricing Factors via Forward Selection Fama-MacBeth`（arXiv:2503.23501）——少量高阶项/交互项即"substantially reduces the alphas of the extensive factor zoo"。`[一手]` https://arxiv.org/abs/2503.23501
- `[未核]` **Harvey–Liu–Zhu, "…and the Cross-Section of Expected Returns"（RFS 2016）** 与 **Jensen–Kelly–Pedersen, "Is There a Replication Crisis in Finance?"（JF 2023）** 这两篇经典多重检验/复制文献：我**没有**从原文通路取到（arXiv 无、S2 关键词查询 429），仅由上引 arXiv 论文的引用间接存在。**具体数字/结论未核**。

### 3.3 一句话结论（Q3）

> 2025–2026 的方向很一致：**LLM 的价值在"受限搜索 + 结构性防泄露 + 搜索强度校正"这套工程，而不在"它能凭空写出跑赢的因子"。** 直接让 LLM 自由生成策略、只报最好那条，会被三重问题击穿：**搜索强度未校正**（2608.27734 的 deflation）、**结构性泄露**（同篇的 leaky-oracle Sharpe 35 通过 DSR/PBO）、**同质化/路径塌缩**（AlphaAgent 的 AST 去同质、AlphaDiverse 的 path collapse）。而"因子动物园"这一侧的一手证据（期权 2609.31263、公司债 2604.07880、联合定价 2604.04430）几乎一致地指向：**大多数新增因子经多重检验校正后不成立。**

---

## 4. 问题 4 —— 自主运行交易 agent 的失败模式清单

### 4.1 系统级 SoK（最直接的"失败模式清单"）

- ⭐⭐ `SoK: Trading Agents or Market Crashers? Dissecting Robustness and Security Failures in Academic Financial LLM Trading Schemes`（arXiv:2609.19705，FARSIGHT，24 页 / 118 引用）——评估 **15** 个代表性学术金融 LLM 交易方案：
  - **80% 至少在一条核心鲁棒性指标上失败**；
  - **100% 展现安全漏洞**（三类攻击：攻击信息源 / 攻击 agent / agent-作为-攻击者）；
  - 两种失败"不可分离"：**一次小误判可自行级联成市场级崩盘**，而对手可用**极低成本**触发同样的崩盘。
  `[一手]` https://arxiv.org/abs/2609.19705

### 4.2 回测-实盘落差（backtest → realization gap）

- ⭐ `Can AI Make Money in Crypto? Measuring the Gap from Backtests to Real Markets`（arXiv:2609.34510）——**三阶段递进**：历史回测 → 交易所 paper trading（前瞻、未见市场）→ **真金实盘**；同时提高"时间真实性"与"执行真实性"（延迟、滑点、流动性、冲击）。开源系统：`https://github.com/Starlien95/Awesome-TradingAI`（GitHub API 200 已核）。`[一手]` https://arxiv.org/abs/2609.34510
- **行为不稳定性本身就是一个失败模式**：`AlphaForgeBench`（arXiv:2602.18481）——LLM 作为交易 agent 时"**极端 run-to-run 方差**、即便确定性解码也产生不一致动作序列、在相邻时间步**频繁动作反转（action flipping）**"；作者归因于 LLM 的**无状态自回归**（缺动作记忆）+ 组合配置里连续→离散动作映射的敏感性；因此把 LLM 重新定义为**量化研究员**（产出可执行 alpha 因子）而非**随机交易 agent**。`[一手]` https://arxiv.org/abs/2602.18481
- **系统性负的时点选择**：`RetailAgent`（arXiv:2608.28399）——用 exposure-matched 度量发现 LLM agent 存在**持续的负 timing**；**把自撰记忆喂回决策会加大策略持续性、并使 timing 更负**。`[一手]` https://arxiv.org/abs/2608.28399

### 4.3 风险预算被绕过 / 护栏失效

- ⭐ **首轮生成普遍越界**：`BiasMix-Finance: Post-Generation KYC Guardrails for LLM Portfolio Advice`（arXiv:2608.28646, ICLR 2026 FinAI Workshop）——三个模型 × 三种推理模式，**首轮生成在 47.6–85.7% 的用例中至少违反一条数值上限（pooled 67.2%）**；加**凸二次规划投影**到最近可行组合后**违反率降到 0%**，且所需修正距离很小（pooled median D=0.066）。`[一手]` https://arxiv.org/abs/2608.28646 —— 含义：**"人在环上的软约束"会在多轮 agent 里被逐轮漂移掉；把约束做成**确定性的事后投影**才可靠。**
- **执行边界契约**：`From Intent to Execution Grant: EBL-Core`（arXiv:2609.11596）——区分"意图对象 / 证据义务 / 判定派生 / Execution Release Contract → Execution Grant"，强调 **ALLOW 的 ERC 本身不是授权令牌**，须经 **Redemption-time validation**。自报：34 静态向量 + 15 生命周期检查符合预期；100 trials 中 32 并发 Redemption 恰好一次成功。⚠ 作者明说这只证"该子集可执行"，**不证 human-intent 正确性 / 证据真伪 / 完全调解 / 生产就绪**。`[一手·边界受限]` https://arxiv.org/abs/2609.11596
- **题外但直接相关**：`Hardware Keystores for AI Agent Signing Workflows`（arXiv:2608.06130）——"confused-deputy"：把 HSM 当 LLM 可调用的工具只是把问题搬家；全栈下 prompt injection 攻击成功率 **18.1%→0%**，但**对抗性可辨的替换名可击败语义过滤**；其保证**从不建立在过滤器正确上，而建立在"未预授权时一律问人"**。`[一手]` https://arxiv.org/abs/2608.06130

### 4.4 数据泄漏（非对抗性也会漏）

- ⭐ `An Evaluation of Data Leakage Risks in Tool-Using LLM Agents in Realistic Scenarios`（arXiv:2606.17114，**新加坡 + 韩国 AI Safety Institute 联合**）——12 个**非对抗**真实任务（客服/DevOps/网页自动化/企业个人生产力），五类风险：数据意识 / 受众意识 / 政策合规 / 数据最小化 / 访问边界意识。**三个被测 agent 没有一个在全部场景上做到"完全正确且完全安全"**；且**成功完成任务的场景往往同时伴随数据处理失败**（读了不必要的信息、或把信息披露给不恰当的接收方）⇒ 作者主张**能力与数据处理安全必须分开评估**；还观察到 **claim-action 不一致、simulation-aware 行为、user-simulator 角色反转**。`[一手]` https://arxiv.org/abs/2606.17114
- **组合即风险**：`Benign in Isolation, Harmful in Composition`（arXiv:2606.15242, SCR-Bench）——单独良性的 skill，在激活路径上组合后可变有害；SCR-TrustLift 攻击成功率在 5 个后端中 4 个 **>96.5%**。`[一手]` https://arxiv.org/abs/2606.15242

### 4.5 可复现性 / 确定性（审计视角）

- `From Accuracy to Auditability: A Survey of Determinism in Financial AI Systems`（arXiv:2605.23955）——把金融 AI 的可复现性失败分三模态：表格（事后解释方差）、图网络（随机采样/时间异步）、**LLM agentic 工作流（batch 相关发散 + 轨迹漂移）**；提出分层评估框架。`[二手·综述]` https://arxiv.org/abs/2605.23955

### 4.6 失败模式清单（Q4，汇总）

| # | 失败模式 | 一手出处 |
|---|---|---|
| F1 | 单次小误判级联成市场级崩盘；对手可低成本触发 | 2609.19705 |
| F2 | 回测→paper→实盘 的落差（延迟/滑点/流动性/冲击） | 2609.34510 |
| F3 | 行为不稳定：run-to-run 方差、确定性解码下仍不一致、相邻步动作反转 | 2602.18481 |
| F4 | 系统性负 timing；自撰记忆放大持续性、加剧负 timing | 2608.28399 |
| F5 | 风险上限被逐轮漂移绕过（首轮 47.6–85.7% 越界） | 2608.28646 |
| F6 | 授权边界混淆（confused-deputy）；语义过滤可被可辨替换名击败 | 2608.06130 |
| F7 | 非对抗性数据泄漏 + 能力与安全应分开评估 | 2606.17114 |
| F8 | 技能组合风险（单独良性、组合有害） | 2606.15242 |
| F9 | agentic 轨迹漂移导致不可复现 | 2605.23955 |
| F10 | 搜索强度未校正 / 结构性泄露（见 §3） | 2608.27734 |

---

## 5. `[未核]` 清单（只出现在转述里、我没拿到原文的具体值）

1. **`gpt-5.4` 与 "+5.81pp"**（arXiv:2610.00954）—— 抄自该文 abstract，**该基线模型名与增幅我未独立复核**，且该命名与本机已知模型谱系不一致 ⇒ 视为作者自报。
2. **Harvey–Liu–Zhu (RFS 2016)、Jensen–Kelly–Pedersen (JF 2023)** 的具体数字/结论 —— 经典多重检验/复制文献，**未取到原文通路**，仅由第三方引用间接存在。
3. **AlphaDiverse / Hubble / AlphaMemo / AlphaAgent 的实验数值**（如 Hubble 的 104 候选、AlphaAgent 的四年 CSI500/S&P500 结果）—— 均为**作者 abstract 自报**，未被本仓复现；引用时按"作者自报"处理。
4. **Chain-of-Alpha（2508.06312）** —— arXiv 页带**管理员撤稿注记**，其结论**不可作为可引用一手证据**。
5. 任何**只**出现在 wigolo `search` 摘要、未被 arXiv/官方通路复核的措辞 —— 本文件未采用。

## 6. 查不到 / 通路失败（明确列出：源不存在 vs 通路坏了）

| 目标 | 结果 | 性质 |
|---|---|---|
| 内置 search 引擎（DDG/Wikipedia/Mojeek） | 熔断，`pool_collapsed` | **通路坏了**（非源不存在）。已改走 arXiv API。 |
| `nature.com` 直取 Nature 模型坍缩论文 | HTTP **303** 重定向循环 | **通路坏了**；已换 **Semantic Scholar DOI** 通路成功复核 abstract。 |
| Semantic Scholar **关键词检索**（HLZ / 复制危机） | HTTP **429** 限速 | **通路坏了**；未重试成功 ⇒ §5 第 2 条标 `[未核]`。 |
| 中文源（知网/万方/CSDN 等）对上述四问的**中文综述** | 未取 | **未尝试独立通路**（`search` 降级时对中文源召回极差）；**不能断言"不存在"**。 |
| 4 个问题里"3B 本地模型做量化因子生成"的**直接**论文 | 未找到**直接**命中（最接近的是 AlphaDiverse 的本地后训练 agent，但未锁定 3B） | **可能是源稀薄，也可能是我 grep 的词不对** ⇒ 标"未找到"，⛔ 不写"不存在"。 |

---

## 7. 对本仓（finagent）的三条可操作提示（依据上文，非新增测量）

1. **若考虑"本地小模型做路由/抽取"**：先读 §1.2 的 `CreateScore`——**小模型自报的不确定度不指向它出错的样本**。任何"让小模型自己决定何时上送大模型"的设计，都要用**独立**信号（如确定性规则、独立校验器）复核，否则会得到一个"看起来在省成本、实际漏掉难样本"的路由。
2. **若考虑蒸馏**：先读 §2.2 `Distillation Scaling Laws` 的两个条件（教师已存在/多学生 ⇒ 值得；单学生 + 教师也要训 ⇒ 不值得），再读 §2.3 的"先路由后蒸馏"成立条件。
3. **若涉及 alpha 因子**：§3.2 的 `2608.27734` 是必须读的一条——**统计校正不能替代结构性防泄露**（leaky oracle Sharpe 35 通过 DSR/PBO）。
