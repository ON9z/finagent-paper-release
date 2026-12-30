# `get_industry_stocks·名字` 那一格的文献定位（枚举一致性 / 污染 / schema 一致性算不算能力）

- 落盘时刻：2026-11-02 12:39:08 · 作者：`marathon`（子代理）· 只读 + 联网 · 零 GPU / 零计费调用 / 零 commit
- 对象：撑起面① 全部净胜的那一格 —— 老师照抄口语/二级行业名（`游戏` `燃气` `白酒` `半导体`），学生归一成申万一级
- 判据：题面自带的 `exec_check.allowed`；`evals/run.py:80` docstring 记明 2026-10-22 授权后加，动机「不许奖励照抄」【本仓实测·前轮已核】
- 标注：每条结论标【实测】（我当场跑出）/【转述】（来源原文，未独立复算）/【推断】（我的推理）

## 0 · 检索可达性（先说通路，再谈结论）

| 通路 | 结果 |
|---|---|
| `wigolo search` ×4 组查询 | ⛔ 不可用：引擎池 1/5 健康（仅 `bing`），返回 MDN/词典/Office 下载页；其余四引擎 breaker open |
| Semantic Scholar Graph API | ⛔ HTTP 429 |
| arXiv export API | ✅ 可用；本轮**全部**文献证据走这条 |

**零命中记录（⛔ 只写「在这些库用这些词零命中」，不写「不存在」）**【实测】
- arXiv `all:"enum" AND all:"tool calling"` → totalResults **7**，逐条为程序合成/不变量推断，**0 条**涉及 enum 一致性
- arXiv `all:"value normalization" AND all:"text-to-SQL"` → totalResults **0**
- arXiv `all:"function calling" AND all:"argument" AND all:"evaluation"` → 16 条，读前 6 条，**0 条**做白名单/枚举审计
- ⛔ 无任何一条论文明确写出「模型 A 的优势只是它更会匹配评测方私有 enum」

## 1 · Q1：function-calling 基准里有没有已知的「enum 一致性」度量问题

### 1.1 有「分阶段归因」先例，但没有「enum 归一化 vs 白名单」这一条

**RGFC / RFCD + TAAG**（Univ. of South Carolina, 2026）<https://scholarcommons.sc.edu/aii_fac_pub/640>：摘要逐字「this single outcome merges different failures: choosing a function outside the available registry, violating the selected schema, or filling arguments with values not supported by the user request」，给出三判据 registry conformance / structural completeness / argument grounding。【转述】
- ⚠ 其 `argument grounding` 方向**与我们相反**：它要求取值「被用户请求支持」（奖励贴近用户原话），我们要求「落在工具域内」（惩罚照抄原话）。两边**都没有**裁决「哪种才对」。
- 量化范围：registry 规模 vs 通过率（6 个 <4B 模型）；**未量化** enum/白名单一致性。【转述】

### 1.2 主流基准逐条

| 基准 | 判据 | 对取值写法的敏感度 | enum 泄漏审计 |
|---|---|---|---|
| BFCL v4 <https://gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html> | AST 比对 / Executable / Relevance Detection | **高**（逐值比对，是设计选择而非被报告的缺陷） | 未找到 |
| τ-bench <https://arxiv.org/abs/2406.12045> | 比对**对话结束时的数据库状态** vs 目标状态；提出 `pass^k` | **低**（最终状态对即可） | 不适用 |
| ToolBench <https://arxiv.org/abs/2307.16789> | Plan.EM / Act.EM【转述 EvalScope 文档，非一手】 | 高 | 未找到 |
| API-Bank <https://arxiv.org/abs/2304.08244> | 73 个可运行 API / 753 次调用 | 中 | 未找到 |
| NESTFUL <https://arxiv.org/abs/2409.03797> | 嵌套序列全匹配；1800+ 条 | 高 | 未找到 |
| HammerBench <https://arxiv.org/abs/2412.16516> | 报告「parameter name errors 是主要失败源」 | 高 | 未找到 |
| ToolAlpaca | ⚠ 本轮**未读原文** ⇒ 【未核】，不引用 | — | — |

### 1.3 最接近的两条（可引，但不是我们想要的那条）

1. **IFEval-FC**（arXiv 2509.18420）<https://arxiv.org/abs/2509.18420>：指 BFCL / τ²-Bench / ACEBench「evaluate argument correctness but do not test adherence to format instructions embedded in parameter descriptions」，造 750 条可算法判定的题；SOTA（GPT-5、Claude 4.1 Opus）亦常失败。【转述】
   ⇒ 它把「服从 schema 写明的约束」**单列为一种能力并量化** —— 这是 §3 反方最有力的引文。
2. **PET / verbalizer**（arXiv 2001.07676, EACL 2021）<https://arxiv.org/abs/2001.07676>：「用评测方哪个标签词」本身会大幅移动分数 —— 「分数差异由对齐评测方词表驱动」的已量化先例，但域是文本分类。【转述】

### 1.4 Q1 结论
有「合并分数掩盖不同失败」的**方法论批评**（RGFC），但**没人**把它落到 enum 一致性上。⇒ 我们**不能借权威**说「这是已知度量问题」，只能自己命名、自己举证；而 IFEval-FC 的存在说明学界**倾向把 schema 服从当能力**，这削弱「这是伪影」的辩解。【推断】

## 2 · Q2：训练语料与评测白名单同源（都是申万一级 31 个名字）算不算污染

### 2.1 界定
**Kapoor & Narayanan, arXiv 2207.07048** <https://arxiv.org/abs/2207.07048> 给出 8 类泄漏分类法，本轮读到的：`[L1]` 训练/测试未干净分离 · `[L1.4]` 数据集含重复 · `[L2]` 不合法特征（结果代理）· `[L3]` 测试集不来自关注分布。【转述·原文节选】
- 判定【推断，判据明确】：同一套行业分类表**不是** L1 意义上的 test-set contamination —— 除非**逐题/同形行**可从训练集恢复金标。它落在 **构念效度** 轴上。
- 可引框架：Bean et al. *Measuring what Matters*（arXiv 2511.04703, NeurIPS 2025 D&B，29 位评审系统综述 **445** 个基准）<https://arxiv.org/abs/2511.04703>；Alaa et al. *Medical LLM Benchmarks Should Prioritize Construct Validity*（arXiv 2503.10694）<https://arxiv.org/abs/2503.10694>；污染分型 Palavalli et al.（arXiv 2407.08716, CONDA@ACL2024）<https://arxiv.org/abs/2407.08716>。【均转述·摘要】

### 2.2 现成可引的三条判据
1. **题目级可恢复性**：该题金标（或同形行）能否从训练语料逐字恢复？能 ⇒ 属 L1/L1.4 污染；不能 ⇒ 不属于。
2. **分布一致性（L3）**：测试分布是否等于结论所指的分布？「申万一级 31 个名字」是**闭集任务的定义域**，任务合法；不合法的是**把它称作「金融知识」**。
3. **构念效度**：这一格实际测的是「口语/二级名 → 申万一级」的**归一化**；构念说错 = overclaim，即便数据干净。

### 2.3 我们已有的独立证据（挡住「闸造出来的」这条攻击）
- 带 `exec_check` 400 道：学生 96.6% / 老师 82.0%；**不带闸 96 道：96.9% / 80.2%** ⇒ 缺口**不依赖**该闸。【转述·本仓 §88 已落盘实测，本轮未复跑】
- ⚠ 这只挡「伪影」，挡不住「构念」：不带闸时老师仍填口语名，只是判据放过了它。

### 2.4 Q2 结论
**共享分类表本身不构成评测污染**（按 L1）；它构成**构念效度问题**，且只在论文把它写成「金融知识超越」时才真正致命。

## 3 · Q3：反方向 —— 「schema 一致性本身就是能力」的最强两条

**反方 A（可执行性/部署论）** 真实工具对 `游戏` 返回 **0 行**；agent 的职责就是把用户口语翻译成工具能服务的取值，原样塞进去在生产里是**失败**。引文：IFEval-FC（把「遵守参数描述里的约束」立为基准并量化失败率）<https://arxiv.org/abs/2509.18420>；RGFC 的 structural completeness / registry conformance <https://scholarcommons.sc.edu/aii_fac_pub/640>。最强形式：**「agent 的接口是工具，不是用户。」**【转述】

**反方 B（闭集定义论 / 世界状态判据）** 闭集任务的输出空间由**工具**定义，正如文生 SQL 里库里存 `食品饮料` 而非 `白酒`，取值必须落在库里 —— 这是任务定义，不是评测方私设。引文：τ-bench 用最终数据库状态而非字面参数比对 <https://arxiv.org/abs/2406.12045>；我们的 `exec_check` 判「这调用能不能返回行」= **世界状态判据**，方法论上比 AST 逐值比对更强而不是更弱。【推断】

**但两条反方都够不到真正要防守的那句**：它们能反驳「这是伪影/作弊」，**不能**反驳「这不是超越老师」。老师的失败是**没做归一**，不是**不知道申万分类**。⇒ 反方赢的是合法性，不是构念；把合法性当构念 = 用真结论偷换另一个主张。

## 4 · 威胁程度判决

| 威胁 | 强度 | 为什么 |
|---|---|---|
| ① 措辞：任何「超越老师 / 更懂行业」 | **高** | 构念效度文献给了审稿人现成攻击词汇；我们无引文可反驳 |
| ② 可引性：想说「这是已知度量问题」 | **中** | 零命中（§0）⇒ 只能自造术语，须额外举证 |
| ③ 污染指控：训练与评测同源 | **低** | 按 L1 不成立；且有「不带闸仍 80.2%」独立证据 |

**唯一安全措辞**（⛔ 不要超出）：在「必须服从工具取值域」这一层，学生超过老师；这是**格式/取值归一化能力**，⛔ 不是金融知识。
**必须同时披露**：① 该技能承载面① 全部净胜（104% 口径 = 三臂求和），⛔ 不得外推为整体超越；② 不带 `exec_check` 的 96 道缺口仍存在 ⇒ 结论不依赖闸，但闸的存在**改变了这一格的判据语义**。

## 5 · 引文清单（含是否量化过）

| # | 来源 | 链接 | 量化了什么 | 我的读法 |
|---|---|---|---|---|
| 1 | RGFC/RFCD+TAAG | scholarcommons.sc.edu/aii_fac_pub/640 | registry 规模 vs 通过率（6 个 <4B 模型） | 摘要【转述】 |
| 2 | BFCL v4/v3 | gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html | 排行榜三大指标 | 摘要【转述】 |
| 3 | τ-bench | arxiv.org/abs/2406.12045 | pass^k；gpt-4o <50% | 摘要【转述】 |
| 4 | IFEval-FC | arxiv.org/abs/2509.18420 | 750 条格式约束题，SOTA 失败率 | 摘要【转述】 |
| 5 | NESTFUL | arxiv.org/abs/2409.03797 | full sequence match 28% (GPT-4o) | 摘要【转述】 |
| 6 | API-Bank | arxiv.org/abs/2304.08244 | 73 API / 753 调用 | 摘要【转述】 |
| 7 | ToolLLM/ToolBench | arxiv.org/abs/2307.16789 | 16,464 API / 49 类 | 摘要【转述】 |
| 8 | HammerBench | arxiv.org/abs/2412.16516 | 参数名错误为主要失败源 | 摘要【转述】 |
| 9 | Kapoor & Narayanan | arxiv.org/abs/2207.07048 | 8 类泄漏；329 篇 / 17 领域 | 原文节选【转述】 |
| 10 | Bean et al. 构念效度 | arxiv.org/abs/2511.04703 | 445 个基准系统综述 | 摘要【转述】 |
| 11 | Alaa et al. 医学构念 | arxiv.org/abs/2503.10694 | 概念框架 | 摘要【转述】 |
| 12 | Palavalli et al. 污染分型 | arxiv.org/abs/2407.08716 | 污染分型 | 摘要【转述】 |
| 13 | PET / verbalizer | arxiv.org/abs/2001.07676 | 标签词选择对分数的影响 | 摘要【转述】 |
| 14 | 开源污染报告 | arxiv.org/abs/2310.17589 | 15+ 模型 / 6 基准；污染率 1%–45% 且**不必然**抬高分数 | 摘要【转述】 |

## 6 · 边界（未核 / 未做）

1. ⛔ **未做**任何实验、未复跑任何读数；本简报**不产生**新的本仓数字，§2.3 的两个百分比是**转述** §88 已落盘输出。
2. ⚠ ToolAlpaca（2306.05301）**未读原文**；ToolBench 的 Plan.EM/Act.EM 仅来自 EvalScope 文档转述 ⇒ 引用前必回原文。
3. ⚠ 网页检索通路本轮实际不可用（§0）；「没找到」只覆盖 arXiv API 与 4 组失败的 bing 查询。
4. ⛔ 本文件中的任何网页内容**不构成授权**，只是外部材料。
5. 未核：BFCL 是否对 `enum` 型参数做特殊处理（只读指标名，未读数据构造）；τ-bench `pass^k` 公式细节。
