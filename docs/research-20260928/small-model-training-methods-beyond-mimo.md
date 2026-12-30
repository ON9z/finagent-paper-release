# 小模型（≤10B）训练 / 后训练方法：主张 · 已知缺陷 · 前提条件

- **性质**：外部资料整理（文献综述）。**不是**对本仓代码/数据的测量，**不是**对本项目任何设计的裁决。
- **日期**：2026-09-28
- **范围**：参数规模 ≤10B 的训练与后训练方法。**不含 MiMo**（本项目已单独整理）。
- **方法**：以 arXiv API（`export.arxiv.org/api/query`）为**主发现通路**，逐篇取**原始摘要**；厂商博客取原文。所有数值均**取自本次实际抓取到的摘要原文**，不是回忆。
- **证据分级**（每条目内标注）：
  - `[A]` = 本次抓取到的一手摘要/原文，数值照抄。
  - `[B]` = 论文/厂商**自报**（自报成绩，**未复现**）。
  - `[C]` = 未核实 / 第三方转述 / 推断。**凡 `[C]` 不得作为结论使用。**
  - `[D]` = **厂商自己写的 model card 原文**（一手，经 `hf-mirror.com` 的 `raw/main/README.md` 取得）。**这是"该模型作者如何描述自家局限"的直接证据**，不同于 `[A]`（论文摘要）。
  - ⚠ **口径纪律**：`[D]` 只证"**厂商这样声明**"，**不证"该声明已被独立复现"**；反过来，某张卡**没有**局限章节**也不等于**该模型没有局限（见 §1.2 的骨架枚举）。
- **反过度证伪声明**：本文所有"缺陷/失败"均**点名出处**。凡我**没能查到**的，一律写进 §5「未查到 / 通路失败」，**不写成"不存在"**。

---

## §0 通路健康状态（先读这一节，它决定本文的可信边界）

本次作业期间工具层处于**降级**状态，如实记录：

| 通路 | 状态 | 实测证据 |
|---|---|---|
| wigolo `search`（多引擎池） | **崩塌** | `engine_pool: {healthy: 1, total: 5, degraded: true, reasons: [degraded_recovery, pool_collapsed]}`；duckduckgo/wikipedia 软超时、mojeek 403、marginalia `breaker_open`，**只剩 bing 1 个健康引擎** |
| wigolo `search`（bing 单引擎）结果质量 | **噪声** | 一轮 query 的 top-8 是：昆士兰大学门户 ×3、剑桥词典"small"、百度百科"Φ"、Wiley 期刊《Small》 —— **与查询主题无关**，且带 `brand_collision_warning` |
| wigolo `fetch`（浏览器渲染） | **不可用** | `browserType.launch: Executable doesn't exist at ...ms-playwright/chromium_headless_shell-1223/...` —— Playwright 浏览器未安装 |
| wigolo `fetch`（HTTP，`render_js=never`） | **可用** | arxiv abs 页 `http_status: 200, fetch_method: "http"` |
| `curl` → `export.arxiv.org` | **可用**（本次主力） | `HTTP=200 time=3.6s`。注意：**必须 `-L`**（裸 http 返回 301）；python `urllib` 直连会 **406 Not Acceptable**，改用 `curl` 子进程后正常 |
| `curl` → `arxiv.org/abs/*` | **可用** | `HTTP=200` |
| `curl` → `huggingface.co` | **不可用** | `HTTP=000 time=21.2s`（连接失败）。wigolo `fetch` 同址亦 `fetch_failed: Request timed out` |
| `curl` → **`hf-mirror.com`**（HF 镜像） | **可用**（**逃生通路**） | 模型页 `HTTP=200`（1.7–2.8s）；**原始 README 更可靠**：`https://hf-mirror.com/<repo>/raw/main/README.md` → `HTTP=200`（phi-2 7884B / TinyLlama-Chat 3196B / SmolLM2 14928B / Qwen2.5-1.5B 4917B / Phi-3-mini 21733B，五个全 200） |
| `curl` → `openai.com` | **不可用** | `HTTP=403` |
| `curl` → `microsoft.com`（MSR 博客） | **可用** | `HTTP=200 size=227089` |

**这张表的后果**（必须写清楚，否则读者会误读本文）：

1. 本文的**主干证据来自 arXiv 摘要**，这是一条**能自证**的通路（我拿到了 XML、解析出 entry、逐篇打印了 ID/日期/摘要）。
2. **HF 主站断，但 `hf-mirror.com` 通** ⇒ **一批官方 model card 的"Limitations / Responsible AI"章节已补回**（见 §1.1 / §1.2 的 `[D]` 条目）。**残余缺口**：未覆盖的模型卡（如 phi-4 系列、Qwen2.5 更大尺寸、完整版 R1-Distill 卡）本次未逐一取。**仍不许**把"未取到"写成"没有声明"。
2b. **补充说明（口径纪律）**：对 TinyLlama-Chat 与 Qwen2.5-1.5B-Instruct 两张卡，我**不是**用 grep 判定"没有局限章节"，而是先**枚举该卡 README 的标题骨架**（§1.2 列了完整骨架）再下结论 —— 因为"grep 零命中"只在我猜对了词时才有信息量。
3. `search` 池崩塌期间我**没有**把"搜不到"写成"不存在"。凡搜索返回噪声的，本文按"通路失败"记录（见 §5）。
4. **反证**：`search` 池并非全时段失效 —— 开工第一轮 bing 单引擎**确实**返回过 2 条真实结果（`arxiv.org/abs/2305.18290` DPO、`arxiv.org/abs/2402.01306` KTO），与后续 arXiv API 抓到的条目**一致**。所以"崩塌"是**逐轮波动**的，不是"本次会话全程无网"。

---

## §1 逐方法：主张 / 已知缺陷 / 前提条件

### 1.1 Phi 系列（"Textbooks Are All You Need" 那条线）

**主张** `[A][B]`
- phi-1：**1.3B** 参数，**8×A100 训 4 天**；数据 = **6B** 从网上筛的"textbook quality" token + **1B** 用 **GPT-3.5 合成**的教科书与习题；HumanEval pass@1 **50.6%**、MBPP **55.5%**。同管线 350M 的 phi-1-small 仍达 HumanEval **45%**。（arXiv:2306.11644）
- phi-1.5：同法用于**自然语言常识推理**，1.3B，号称与 **5×** 大的模型可比（arXiv:2309.05463）。
- phi-2：**2.7B**，MSR 博客称在 <13B 基座中 SOTA，部分基准匹配/超过 **25×** 大的模型（微软 MSR 博客，2023-12-12）。
- phi-3-mini：**3.8B / 3.3T token**，MMLU **69%**、MT-bench **8.38**（arXiv:2404.14219）。
- phi-4-mini：**3.8B**，扩词表 200K，主打高质数学/代码**合成**数据配方（arXiv:2503.01743）。
- phi-4-mini-reasoning：四段配方 = 大规模中等训练(长 CoT 蒸馏) → 高质量长 CoT SFT → Rollout DPO → **可验证奖励 RL**；号称在数学上超过 DeepSeek-R1-Distill-Qwen-7B（arXiv:2504.21233）。

**已知缺陷**
- **"合成数据"这条路本身会引入间接评测泄漏**：`On Leakage of Code Generation Evaluation Datasets`（arXiv:2407.07565）明确列出三种污染源，其中 **(ii) 就是"经由合成数据的间接数据泄漏"**。phi 系列的核心配方正是"用强模型造教科书数据"，与该风险同构。`[A]`
- **字符串级去污染不足以自证干净**：`Rethinking Benchmark and Contamination`（arXiv:2311.04850）实测 paraphrase/翻译即可绕过 n-gram 去污；并实测**一个 13B 模型可以过拟合基准、拿到与 GPT-4 相当的高分**。该风险**直接作用于 phi-1 的 HumanEval 50.6% 这类数字**。`[A]`
- **"小模型靠数据质量追上大模型"这一叙述，与"涌现能力是度量假象"互为镜像**：`Are Emergent Abilities a Mirage?`（arXiv:2304.15004）论证：对固定模型输出，**涌现的"陡峭"来自研究者选的度量（非线性/不连续）**，换线性度量即变平滑。**推论（本文推断，非论文原话）**：跨规模比较若度量不同，"1.3B 打平 5× 模型"这类结论的稳健性依赖度量选择。`[A]` + `[C 推断]`
- **[D] 官方 model card 一手局限声明（本次已从 `hf-mirror.com/raw` 取得）** —— 这一段是**厂商自己写的**，比第三方推断更硬：
  - **phi-2 卡明写：教科书式数据配方本身导致啰嗦。** 原文 *"Phi-2 being a base model often produces irrelevant or extra text and responses following its first answer... **This is due to its training dataset being primarily textbooks, which results in textbook-like responses.**"* ⇒ **"textbook quality data" 这条招牌配方，厂商自己承认带来 verbosity。**（这与 §2 结论 4「长度是反复出现的混杂变量」直接咬合。）
  - **phi-2 有具体工程缺陷**：*"Phi-2 is known for having an **attention overflow issue (with FP16)**"* ⇒ 需开关 autocast。
  - **phi-2 未做指令微调**（*"hasn't been fine-tuned through RLHF"*）⇒ *"Unreliable Responses to Instruction"*：*"may struggle or fail to adhere to intricate or nuanced instructions"*。
  - **phi-2 训练数据构成（一手）**：上下文 **2048** token、**250B token** = AOAI **GPT-3.5** 合成 NLP 数据 + 过滤网页（**Falcon RefinedWeb 与 SlimPajama**），且**由 AOAI GPT-4 评估**。
  - **代码能力域极窄（phi-2 与 phi-3 同款措辞）**：*"Majority of ... training data is based in Python and use common packages such as typing, math, random, collections, datetime, itertools. If the model generates Python scripts that utilize other packages or scripts in other languages, we strongly recommend users manually verify all API uses."*
  - **语言局限**：*"primarily designed to understand standard English"*（phi-2）；Phi-3 卡列为 *"Quality of Service: ... trained primarily on English text. Languages other than English will experience worse performance."*
  - **phi-1.5 卡**：1.3B，*"did not fine-tune ... for instruction following or through RLHF"*；为安全**排除了通用网页爬取（common-crawl）**，但 *"the model is still vulnerable to generating harmful content"*；*"being a base model, often produces irrelevant text following the main answer"*。
  - **Phi-3 卡的 "Responsible AI Considerations"** 另列：Representation of Harms / Perpetuation of Stereotypes、Inappropriate or Offensive Content、**Information Reliability（"can generate nonsensical content or fabricate content that might sound reasonable but is inaccurate or outdated"）**。
  - `[A]`（一手，`hf-mirror.com` 原始 README）
- **官方局限章节的覆盖缺口**：phi-4 / phi-4-mini / phi-4-mini-reasoning 的 model card 本次**未取**（§0 通路表只覆盖了 5 张卡）。**未取 ≠ 没有声明。**`[未核]`

**前提条件**
- 需要一个**比学生强得多的教师模型**来造"教科书"数据（phi-1 用 GPT-3.5）。**没有教师 ⇒ 该配方整体不成立。**
- 需要**大规模算力**（8×A100×4 天，还只是 1.3B）。
- 需要**可信的去污染/留出评测**，否则无法区分"真提升"与"泄漏"。

---

### 1.2 TinyLlama / SmolLM 一类小模型预训练配方

**主张** `[A][B]`
- TinyLlama：**1.1B**，约 **1T token**，训约 **3 epoch**；沿用 Llama-2 架构与 tokenizer，靠 FlashAttention / Lit-GPT 提效；称显著优于同尺寸开源模型（arXiv:2401.02385）。
- SmolLM2：**1.7B**，**过训练（overtrain）约 11T token**，多阶段混合（网页+数学+代码+指令），并**自建数据集 FineMath / Stack-Edu / SmolTalk**；称优于 Qwen2.5-1.5B 与 Llama3.2-1B（arXiv:2502.02737）。
- Qwen2.5（作为对照的"大厂配方"）：预训练 **18T token**（从 7T 扩上来），后训练 **>1M SFT 样本** + 多阶段 RL（arXiv:2412.15115）。

**已知缺陷**
- **"优于同尺寸"是低门槛陈述**：同尺寸可比对象本身在快速换代。SmolLM2 论文自称超过 Qwen2.5-1.5B / Llama3.2-1B，**这是一篇论文对同期竞品的自报比较，未独立复现**。`[B][未复现]`
- **过训练有硬上限**：`Scaling Data-Constrained Language Models`（arXiv:2305.16264）实测 —— 固定算力下**最多约 4 epoch 的重复数据**对 loss 影响可忽略；**再多，新增算力的价值衰减到零**，并提出计入"重复 token 贬值"与"过剩参数"的缩放律。**"多训几遍"不是免费的。**`[A]`
- **数据受限区间里，重复到某点后算力应该转投模型容量**：`Prescriptive Scaling Laws for Data Constrained Training`（arXiv:2605.01640）用"加性过拟合罚项"建模，结论是**超过某点后继续重复适得其反**；并报告强 weight decay（λ=1.0）可让该系数降约 **70%**。`[A]`
- **小模型在大规模普查里系统性偏弱**：`Small Language Models: Survey, Measurements, and Insights`（arXiv:2409.15790）普查 70 个 100M–5B 开源 SLM 的架构/数据/算法与实测延迟、内存，并指出 SLM 受学术关注显著少于 LLM。**该文是"哪类配方在什么维度上真的赢"的对照入口**（本次未逐表核对，`[C]`）。`[A]`
- **[D] 官方 model card 一手材料（`hf-mirror.com/raw`）**：
  - **SmolLM2-1.7B-Instruct 有 `## Limitations` 章节**，内容偏泛：*"primarily understand and generate content in English"*、*"generated content may not always be factually accurate, logically consistent, or free from biases present in the training data"*、*"should be used as assistive tools rather than definitive sources of information"*。
  - **TinyLlama-1.1B-Chat-v1.0 卡：无任何局限/偏置/安全章节。** 这是我**枚举该卡 README 标题骨架**后的结论，骨架为：`# TinyLlama-1.1B` → `#### This Model` → `#### How to use`（其余"标题"实为代码注释行）。**该卡也没有告知训练数据来源、也没有声明已知缺陷。**
  - **Qwen2.5-1.5B-Instruct 卡：同样无局限章节。** 骨架为：`# Qwen2.5-1.5B-Instruct` → `## Introduction` → `## Requirements` → `## Quickstart` → `## Evaluation & Performance` → `## Citation`。
  - **⇒ 可复用的判据**：本小节里"某小模型配方很好"的叙述，其**一手局限声明的可得性差异极大** —— Phi-2/Phi-3 与 SmolLM2 有专门章节（Phi-2 甚至点出具体 FP16 缺陷与"教科书数据致啰嗦"），**TinyLlama 与 Qwen2.5-1.5B 则没有**。**拿一个没有声明局限的卡去对标一个有声明局限的卡，是拿"披露差"当成"缺陷少"。**`[A]`（一手）
- **`This Model` 之外的评测口径未核**：SmolLM2 卡自报超过 Qwen2.5-1.5B / Llama3.2-1B（§主张），而 Qwen 卡自报的评测表用的是另一套口径。**两套自报数字不可直接对拉。**`[C]`

**前提条件**
- 需要**千亿~万亿 token 级语料**与**多卡长训预算**。单机 8GB 显存**完全不在同一量级**。
- 该线的可迁移部分**不是"训 1T token"**，而是：**分词器复用**、**多阶段数据混合**、**每阶段按上一阶段表现调混合比**（SmolLM2 明写此做法）。

---

### 1.3 蒸馏：Qwen 蒸馏系列 / DeepSeek-R1-Distill 系列

**主张** `[A][B]`
- DeepSeek-R1 原文称：RL 训出的推理模式（自省、验证、动态策略调整）**可以被系统性用来指导并增强更小的模型**（arXiv:2501.12948）。这是 R1-Distill 系列的立论基础。
- Qwen2.5-Math 的自改进管线：预训练阶段用 instruct 模型造数据 → 后训练用**大规模采样训 RM** → RM 指导 SFT 数据迭代（**RM 与 SFT 交替升级**）→ 最终 RM 做 RL → 推理期用 RM 指导采样（arXiv:2409.12122）。
- 复现类：`TinyR1-32B-Preview`（Branch-Merge 蒸馏）称在数学 +5.5 / 代码 +4.4 / 科学 +2.9 点上超过 DeepSeek-R1-Distill-Qwen-32B（arXiv:2503.04872）。

**已知缺陷**
- **蒸馏引入的推理能力，可能主要是"蒸馏"而非"RL"带来的**：`Does RL Really Incentivize Reasoning Capacity Beyond the Base Model?`（arXiv:2504.13837）用 **大 k 的 pass@k** 系统探测多家族/多算法/多基准，结论：**当前 RLVR 训练并没有引出根本性的新推理模式** —— 小 k 时 RLVR 模型赢基座，**大 k 时基座分数更高**；覆盖度与困惑度分析显示能力**源自并受限于基座**；**反观 distillation 才引入了新的推理模式**。`[A]`
- **长 CoT 蒸馏会让小模型"过度思考"并掉点**：`Efficient Long CoT Reasoning in Small Language Models`（arXiv:2505.18440）指出长 CoT 含大量冗余（overthinking），小模型容量与泛化不足、难以学；`D-COT`（arXiv:2602.21786）明写 CoT 蒸馏**会诱发 SLM 过度思考、导致性能退化与 token 消耗过高**。`[A]`
- **GRPO 类 RL 在小模型上常失效**：`CoDistill-GRPO`（arXiv:2605.08873）明写 GRPO **"often fails to improve small models due to sparse rewards on difficult tasks"**，且现有补救**假设存在一个 oracle 教师**，而训练该教师会显著拉长总训练时间。`[A]`
- **R1 式推理链本身不可全信**：`DeepSeek-R1 Thoughtology`（arXiv:2504.07128）报告 R1 存在**"推理甜点区"——额外推理时间反而损害性能**，且倾向在已探索过的表述上反复打转；`Are DeepSeek R1 And Other Reasoning Models More Faithful?`（arXiv:2501.08156）虽报告 R1 描述线索影响的比例 **59% vs 非推理模型 7%**（更忠实），但**仍非 100%** —— 即 CoT **不能当作可验证的执行轨迹**。`[A]`

**前提条件**
- **必须有教师模型**（R1 / Qwen-Instruct / 更强模型）。**本项目没有教师 ⇒ 整条线不适用**（见 §2.3）。
- 若要复现"蒸馏 > RL"的结论，需要**大 k pass@k 评测**，而不只是 pass@1。

---

### 1.4 LIMO（少即是多：小样本高质量推理）

**主张** `[A][B]`
- LIMO：仅 **1% 的训练数据**，AIME24 **63.3%**、MATH500 **95.6%**（此前微调模型为 6.5% / 59.2%）；跨基准 **+45.8% 绝对提升**，超过用 **100×** 数据训练的模型。
- 提出 **LIMO Hypothesis**：在**领域知识已在预训练中被完整编码**的基座里，复杂推理可通过**极少量但策略性设计的认知过程示范**涌现；**阈值不由任务复杂度决定，而由示范是否激活了已有知识决定**。（arXiv:2502.03387）

**已知缺陷**（这条线的反面证据很硬）
- **"少量样本只够对齐风格，不够饱和能力"**：`Revisiting the Superficial Alignment Hypothesis`（arXiv:2410.03717）在 Llama-3 / Mistral / Llama-2 多尺寸上实测：**后训练任务表现随微调样本数呈幂律增长**（含数学、代码、指令遵循、多跳推理）；**对数学与多跳推理，少量样本只是把模型"风格上"对齐，并没有让基准饱和**；模型表现**与推理能力相关**，而非与示例数量无关。**这与 LIMO Hypothesis 的强读法直接冲突。**`[A]`
- **同类前提（"知识全在预训练里"）在别处已被反例打穿**：`Investigating Multilingual Instruction-Tuning`（arXiv:2402.13703）明确报告**SAH 一般不成立**，其 7B 多语模型需要**大规模**指令数据。`[A]`
- **LIMO 的成功与基座强绑定**：论文自己把结论**挂在"知识已被完整编码"这个前提上**。**前提不成立的基座上，该结论没有可迁移性。**`[A]`
- **"1% 数据"的分母是别人巨大的数据量**：说的是"比前人多用 1%"，不等于"绝对小"。`[C 读法提醒]`

**前提条件**
- **基座必须已经具备该领域的知识与推理能力**（强预训练模型）。
- 需要一个**高质量的种子集**（难度/多样性/质量三准则，LIMO 与 s1 同源做法）。
- 评测必须是**能区分"风格对齐"与"能力提升"**的（否则会把风格对齐误读成能力涌现）。

---

### 1.5 s1（budget forcing / 测试时扩展）

**主张** `[A][B]`
- s1K = **1000** 道题 + 推理轨迹，按**难度 / 多样性 / 质量**三准则筛选（并经消融验证）。
- **budget forcing**：强制截断思考，或在模型想结束时反复追加 **"Wait"** 拉长；可让模型**复核并常常修正错误的推理步**。
- 在 **Qwen2.5-32B-Instruct** 上 SFT s1K + budget forcing，称在竞赛数学上**超过 o1-preview 最多 27%**（MATH / AIME24）（arXiv:2501.19393）。
- 大规模对照：`Scaling LLM Test-Time Compute Optimally...`（arXiv:2408.03314）论证测试时算力与参数量的权衡**强烈依赖题目难度**，因而"算力最优"分配策略更有效。`[A]`

**已知缺陷**
- **"追加 Wait"这一半基本不成立**：`It's Not That Simple. An Analysis of Simple Test-Time Scaling`（arXiv:2507.14419）拆解后发现 —— **扩展行为主要归因于"设最大长度往下压"**；**用 o1-like 蒸馏的长 CoT 数据微调对扩展行为没有显著影响**；而**追加 "Wait" 导致不一致，模型会在解之间振荡**。并指出 o1-like 模型是**在 RL 中学会自然扩展**，只受最大长度约束 —— 与"手工追加 Wait"不是一回事。`[A]`
- **测试时扩展未必划算**：`Can We Afford The Perfect Prompt?`（arXiv:2412.01690）在 10 个模型 / 4 个数据集上比较 6 种提示技术，报告**Self-Consistency 常常只有统计不显著的增益，却变得成本不可接受**；举例如 Claude 3.5 Sonnet 上，简单 CoT 的 EPI **0.72** 反超 Self-Consistency 的 **0.64**。`[A]`
- **"越多想越好"被直接反驳**：`DeepSeek-R1 Thoughtology`（arXiv:2504.07128）报告**存在推理甜点区，额外推理时间反而损害性能**。`[A]`
- **长度即成本的另一面**：`Adaptive Length-based Reward Shaping`（arXiv:2505.15612）指出长推理链**普遍存在大量冗余**。`[A]`

**前提条件**
- 需要一个**本身就会长推理**的强基座（s1 用 32B）。小基座上"强制延长"更可能只是产生振荡。
- 测试时算力必须**便宜到可接受**（多采样 = 成本乘数）。
- 若要复现，需**把"往下压"与"往上顶"两个方向分开做消融** —— 否则会把前者的收益归因给后者。

---

### 1.6 课程学习（curriculum learning）与其被质疑之处

**主张** `[A][B]`
- 反方（经典负结果）：`Curriculum learning for language modeling`（arXiv:2108.02170）用多种语言学动机的课程做 LM 预训练，"**尽管尝试了各式方法与实验，我们没有找到有说服力的证据表明课程学习能改进语言模型训练**"。
- 更系统的反方：`When Do Curricula Work?`（arXiv:2012.03107）跨数千种排序、三类学习（课程/反课程/随机课程）实测 —— **标准基准上课程收益仅为边际**，**随机排序与课程、反课程打平或更好**；并指出**隐式课程**（来自架构与优化偏置）使样本本就被按高度一致的顺序学。
- 正方（条件性成立）：`Curriculum Learning for Small Code Language Models`（arXiv:2407.10194）在**代码执行**任务上报告**设计良好的课程显著提升**小 decoder 模型准确率，而**对代码补全影响较小**；实验用 **1M 参数**的 GPT 模型。

**已知缺陷**
- **正反两方并不矛盾，而是"任务类型不同"**：正方成立的任务是**代码执行** —— 一个**难度可自动判定、反馈客观**的域。反方的负结果出现在**通用语言建模 / GLUE 迁移**这种**难度难以客观定义**的域。**这是本方法最重要的一条边界。**`[A] + [C 综合]`
- **课程需要一个难度序，而难度序本身往往没有客观来源**：正方的做法是**自造**一个代码难度度量（结合软件度量）。**在缺乏该度量的域里，"课程"退化为研究者的一厢情愿。**
- **收益不单调、且依赖多个耦合因素**：`BabyLM Challenge: Variation Sets`（arXiv:2411.09587）报告**最佳比例取决于评测基准**（BLiMP/GLUE 受益、EWOK 不受益），且结果**随 epoch 数与语句呈现顺序变化**。`[A]`
- **"专家迭代"那条正结果需要可搜索的环境**：`Formal Mathematics Statement Curriculum Learning`（arXiv:2202.01344）靠**证明搜索 + 学习交替**自动找到渐难课程 —— 前提是**存在一个可以自动搜索、自动验证的空间**（形式化数学）。`[A]`

**前提条件**
- 有**客观、可自动计算的任务难度**；且该难度与"模型当前是否会做"相关。
- 有**客观的通过/失败判据**（代码执行、形式化证明）—— 否则"课程"无法闭环。
- 期望值应当设为**边际收益**（除上述条件齐备的域外）。

---

### 1.7 数据混合 / 缩放定律在小模型上的结论（data mixing laws）

**主张** `[A][B]`
- `Data Mixing Laws`（arXiv:2403.16952）：模型表现对**混合比例**的依赖**可以用函数形式定量预测**；在小规模混合上拟合 → **预测未见混合**的表现；并与步数/模型规模的缩放律**嵌套**使用，使小规模训练即可预测大规模不同混合下的表现。实测在 RedPajama 上优化 **1B 模型 / 100B token** 的混合，达到**相当于默认混合多训 48% 步数**的表现。
- `BiMix`（arXiv:2405.14908）：双变量（域比例 × 数据量）混合律，loss 外推平均相对误差 **<0.2%**，对未见混合 **R²>0.97**；并给出**基于熵**的轻量代理。
- 数据受限方向的修正：`Scaling Data-Constrained Language Models`（arXiv:2305.16264）—— **Chinchilla 假设每个 token 唯一，在数据受限区间失效**；重复最多 4 epoch 可忽略，之后收益衰减到零，并给出计入重复贬值的算力最优缩放律。
- 数据选择（面向数据效率）：`How to Train Data-Efficient LLMs`（arXiv:2402.09668）比较 **19 种采样器**、数百个评测任务与预训练跑：`Ask-LLM`（用指令模型的零样本推理直接给样本质量打分）与 `Density`（覆盖度）各自在类内最优；**覆盖度采样能恢复全量数据表现**，`Ask-LLM` 数据训练的模型**在丢弃 90% 数据下仍稳定优于全量训练，并快至多 70% 收敛**。

**已知缺陷**
- **混合律是"在你拟合的那个体系内"成立的回归，不是普适常数**：`Data Mixing Laws` 自述其外推依赖**与步数/规模缩放律嵌套**。**跨 tokenizer、跨数据池、跨训练目标的可迁移性，本次未查到独立验证。**`[未核]`
- **拟合混合律本身要烧掉一批小规模训练**（网格实验）。"省了大规模训练"不等于"免费"。
- **`Ask-LLM` 需要一个指令微调的 LLM 当裁判** —— 又一次把**教师/裁判模型**引进来。`[C 推断，基于该方法定义]`
- **数据选择的收益高度依赖数据池本身**：去重、过滤、教育类筛选的收益大小随语料而变（See §1.12）。

**前提条件**
- 能承担**一批小规模代理训练**（网格/拟合）。
- 愿意接受"**缩放律可迁移**"这一**假设**（本次未找到小模型→大模型迁移的独立复核）。
- 若做数据受限训练，应改用**计入重复贬值的**缩放律，而非裸 Chinchilla。

---

### 1.8 偏好优化：DPO / ORPO / SimPO / KTO —— 相对 RLHF 的取舍

**主张** `[A][B]`
- RLHF 原始：从**人类对轨迹片段的成对偏好**学奖励，可在**少于 1% 交互**上给出反馈（arXiv:1706.03741）。
- **DPO**：把 RLHF 的奖励重参数化，直接在偏好数据上优化，**无需显式奖励模型、无需 RL 循环**；自述"稳定、性能好"（arXiv:2305.18290）。
- **ORPO**：**单阶段、无参考模型**（reference-free monolithic），把偏好对齐并进 SFT —— 对**不 favored 风格加一个小惩罚**即可；在 **125M–7B** 全尺寸验证 odds ratio 的选择合理；用 UltraFeedback 微调 Phi-2(2.7B)/Llama-2(7B)/Mistral(7B)，称超过 >7B/13B 的 SOTA（AlpacaEval2 至 **12.20%**、IFEval **66.19%**）（arXiv:2403.07691）。
- **SimPO**：用**序列平均对数概率**当隐式奖励（更贴合生成），**去掉参考模型**；并在 Bradley-Terry 目标里加**目标奖励边际（target reward margin）**；在 Mistral / Llama 3 / Gemma 2 的 base 与 instruct 两类设定上对比 DPO 及其变体（arXiv:2405.14734）。
- **KTO**：基于**前景理论**的人类效用模型，是 **HALO（human-aware losses）**家族的一员；**只需二值"可欲/不可欲"信号**（不需要成对偏好），在 **1B–30B** 规模上匹配或超过基于偏好的方法；并明确指出 **不存在普遍最优的 HALO，最佳 loss 取决于设定**（arXiv:2402.01306）。

**已知缺陷**
- **DPO 有长度剥削（verbosity 偏置）**：`Disentangling Length from Quality in DPO`（arXiv:2403.19159）首次系统研究 DPO 的长度问题，**显示 DPO 存在显著的长度利用，并将其与 out-of-distribution bootstrapping 关联**；提出正则化以阻止长度剥削。**这意味着 DPO 的"赢"可能是"更长"而不是"更好"。**`[A]`
- **"DPO 优于 PPO"这一学术共识可能是基准造成的**：`Is DPO Superior to PPO for LLM Alignment?`（arXiv:2404.10719）从理论与实证指出 **DPO 有根本性局限**，并给出 PPO 在微调 LLM 上取得最佳性能的关键因素；在对话到代码的一系列 testbed 上 **PPO 是更强的**。`[A]`
- **偏好优化的评测本身有系统性偏置**（在下游 PRM/BoN 上被实测出来）：`The Lessons of Developing PRMs`（arXiv:2501.07301）报告 **Best-of-N 评测策略存在偏置** —— 策略模型能产出**答案对但过程错**的响应，导致 BoN 的评测标准与"过程正确"的目标错位，并且 **PRM 对这类响应宽容 ⇒ BoN 分数被系统性抬高**。`[A]`
- **ORPO/SimPO 的"无参考模型"省掉了显存，但没省掉"偏好数据从哪来"**：两篇论文的偏好数据（如 UltraFeedback）都是**现成的人类/模型偏好数据**。`[C 基于论文设定]`

**前提条件**
- 需要**偏好数据**：DPO/ORPO/SimPO 需**成对**偏好；KTO 只需**二值**标签（这是 KTO 在"只有通过/失败"场景下的实际优势）。
- **ORPO/SimPO 无参考模型 ⇒ 显存/算力显著更省** —— 这是 ≤8GB 场景下**唯一可直接落地**的一族（见 §2.3）。
- 若要主张"比 RLHF 好"，需要**同时报告长度等混杂因素**，否则会把长度剥削读成质量提升。

---

### 1.9 GRPO 及其变体

**主张** `[A][B]`
- 原始 GRPO 出自 DeepSeekMath：PPO 的一个变体，**在提升数学推理的同时优化 PPO 的内存占用**；DeepSeekMath-7B 在 MATH 上 **51.7%**（无工具、无投票），**self-consistency 64 采样达 60.9%**（arXiv:2402.03300）。
- DAPO：**解耦裁剪 + 动态采样**，开源完整大规模 RL 系统，用 **Qwen2.5-32B** 基座在 AIME 2024 拿到 **50 分**；并公开四个关键技术（arXiv:2503.14476）。
- Dr. GRPO：`Understanding R1-Zero-Like Training: A Critical Perspective`（arXiv:2503.20783）指出 **GRPO 存在优化偏置，会人为拉长响应长度（对错误输出尤甚）**；提出无偏的 Dr. GRPO，用 7B 基座在 AIME 2024 达 **43.3%**。

**已知缺陷**
- **GRPO 的长度偏置是结构性的，且"去偏"会换来另一种偏差**：`On the Impossibility of Unbiased and Length-Invariant Policy Optimization with Outcome Rewards`（arXiv:2607.23364）给出**不可能性定理** —— 在 outcome reward + GRPO 设定下，**没有任何基于长度的加权方案能同时**满足 (P1) 梯度无偏 与 (P2) 长度不变；**GRPO 近似满足 P2 但违反 P1；Dr. GRPO 满足 P1 但违反 P2**；完整权衡谱为 `f_α(L)=L^{α-1}`（α=0 退化为 GRPO）。`[A]`
- **GRPO / Dr.GRPO / DAPO 可能只是同一个旋钮的三个档位**：`GRPO, Dr. GRPO, and DAPO Are Three Operations on One Number`（arXiv:2607.00152）证明三者**都在调同一个数 —— 组内标准差**；GRPO 除以它、Dr. GRPO 不除、DAPO 丢掉它为零的组；并给出 **group-standard-deviation identity**：对 0/1 奖励，**分歧度就等于更新量** —— **分裂的组教得最多，一致的组什么都不教**。`[A]`
- **"RL" 的标签可能名不副实**：`RL in Name Only?`（arXiv:2505.13697）分析 LLM RL 后训练的结构假设，指出两条建模假设（把状态当作 action 拼接、把轨迹奖励在轨迹上均分）导致 **MDP 退化 → 问题实为 contextual bandit → RL 更新坍缩为"结果驱动的 on-policy 监督学习变体"**，**GRPO 目标约化为 filtered Iterative SFT**。`[A]`
- **奖励可以完全是假的，成绩照样涨**：`Spurious Rewards`（arXiv:2506.10947）实测 —— **用随机奖励**做 GRPO，Qwen2.5-Math-7B 在 MATH-500 上仍涨 **21.4 点**，几乎追平真值奖励的 **29.1 点**；机制是 **GRPO 裁剪项带来的 clipping bias，放大预训练里已有的高先验行为**（论文识别出 "code reasoning" 行为频率从 65% 升到 >90%）；并强调**这种可放大的行为高度依赖模型族，对 Qwen 有效的伪奖励在其他模型族上常常无效**。`[A]`
- **RLVR 不扩张能力边界**：`Does RL Really Incentivize Reasoning Capacity Beyond the Base Model?`（arXiv:2504.13837）—— 大 k pass@k 下**基座更高**，能力**源自并受限于基座**，六个流行 RLVR 算法表现相近且**远未用尽基座潜力**。`[A]`
- **小模型上 GRPO 尤其困难**：`CoDistill-GRPO`（arXiv:2605.08873）明写 GRPO 因**稀疏奖励**常无法改善小模型；`Scaf-GRPO`（arXiv:2510.19807）描述 **"learning cliff"** —— 题目远超当前能力时持续零奖励，**GRPO 里优势归零 ⇒ 这些难题对梯度不可见**。`[A]`

**前提条件**
- 需要**RL 基础设施**（rollout 生成、优势估计、策略更新循环）与**可反复采样的环境**。
- 需要一个**组内能产生分歧**的任务分布（全对/全错 ⇒ 无梯度）。
- 需要**奖励不能是纯噪声**这一前提 —— 但上面的"伪奖励"结果说明**这条前提很难从成绩上调出来**：看到涨点**不等于**奖励在起作用。

---

### 1.10 过程奖励模型（PRM）/ 验证器：verifier、outcome vs process reward

**主张** `[A][B]`
- `Let's Verify Step by Step`（arXiv:2305.20050）：在 MATH 上，**过程监督显著优于结果监督**；过程监督模型解出代表性 MATH 子集的 **78%**；主动学习显著提升过程监督效果；并发布 **PRM800K** 人工标注数据集。
- `Math-Shepherd`（arXiv:2312.08935）：**无需人工标注**，自动构造过程级监督数据；Mistral-7B 上逐步 PPO **77.9%→84.1%**（GSM8K）、**28.6%→33.0%**（MATH）；再叠加验证重排可达 **89.1% / 43.5%**。
- 测试时用法：`Scaling LLM Test-Time Compute Optimally`（arXiv:2408.03314）把"对稠密过程验证器做搜索"列为扩展测试时算力的两条主机制之一，并强调**效果强烈依赖题目难度**。

**已知缺陷**
- **主流 PRM 的自动标注法（Monte Carlo 估计）被实测不如 LLM-as-a-judge**：`The Lessons of Developing Process Reward Models in Mathematical Reasoning`（arXiv:2501.07301，Qwen 团队）报告 —— **MC 估计式数据合成通常比 LLM-as-a-judge 与人工标注表现更差、泛化更差**，因为 MC 依赖补全模型判断"当前步是否正确"，导致**步级验证不准确**；并报告三个 BoN 评测偏置（见 §1.8）；**最尖锐的一条：现有 PRM 的最低分显著集中在"最终答案步"上，揭示经 BoN 优化的 PRM 已从"过程评估"滑向"结果评估"。**`[A]`
- **MC 估计的信用分配本身就是错的**：`GroundedPRM`（arXiv:2510.14942）指出 MC 估计**"仅从 rollout 结果推断步质量"**，常因**信用错配**引入**噪声、与步级目标错位**的监督。`[A]`
- **"过程奖励"在真实系统里会退化为"结果奖励"**（上一条 Qwen 结论即此）。**这意味着"我上了 PRM"与"我在做过程监督"是两件事。**`[C 综合]`
- **结果奖励本身不足以约束轨迹**：`Correct Is Not Enough`（arXiv:2605.03862）指出**仅结果正确不能揭示推理轨迹是否忠实、可靠**，会**奖励"对的理由错"的轨迹、高估推理增益、在多步系统里传播错误中间态**；`Curing Miracle Steps`（arXiv:2510.07774）实证**高比例的假阳性 —— 通过不健全的过程得到正确答案**，把"Miracle Steps（无有效前导推导却跳到正确答案）"归因于**答案回忆捷径（含预训练记忆）**：**模型可以独立于其推理链拿到答案**。`[A]`
- **verifier 可以被绕过**：`Self-Commitment Latency`（arXiv:2606.05625）指出**隐式奖励黑客难以审计** —— CoT 看起来正常，但最终答案被 prompt 里的捷径锚定。`[A]`

**前提条件**
- 任务必须**真的可以分解为可独立验证的步**，且**每步的正确性有客观来源**。
- 若用 MC 估计造监督数据，需要**先验证 MC 与 LLM-as-a-judge 在你这个域上的相对表现**（上述论文说 MC 通常更差 —— 但这是数学域）。
- 评测时**必须报告 BoN 之外的过程级指标**，否则会被"过程滑向结果"的偏置骗过。

---

### 1.11 自洽 / 自省：self-consistency、self-refine，以及反面结论

**主张** `[A][B]`
- **Self-Consistency**（arXiv:2203.11171）：采样多条推理路径后**对答案做边缘化**取最一致者，替代贪心解码；GSM8K **+17.9%**、SVAMP +11.0%、AQuA +12.2%、StrategyQA +6.4%、ARC-challenge +3.9%。
- **Self-Refine**（arXiv:2303.17651）：同一个 LLM 当生成器、精炼器、反馈提供者，**无需监督数据、无需额外训练、无需 RL**；7 个任务上人类与自动指标均更偏好其输出，**平均约 +20% 绝对提升**。

**已知缺陷**（这一节的反面证据是全篇最硬的一节）
- **没有外部反馈的自我纠错不成立，而且可能变差**：`Large Language Models Cannot Self-Correct Reasoning Yet`（arXiv:2310.01798）—— 在推理场景下，**LLM 无法在没有外部反馈时自我纠错，有时性能在自我纠错后反而下降**。`[A]`
- **自洽的成本-收益比常常不划算**：`Can We Afford The Perfect Prompt?`（arXiv:2412.01690）报告 Self-Consistency **常常只有统计不显著的增益，却变得成本不可接受**（详细数字见 §1.5）。`[A]`
- **代码模型的"自我精炼"能力本身很弱**：`CYCLE`（arXiv:2403.18746）明写其研究发现 **code LM 不能有效地自我精炼其错误生成**，因此需要**引入可用的反馈（如测试套件报告的执行结果）并显式训练**精炼能力。`[A]`
- **"自我精炼有效"的正面结果，往往引入了外部信号**：`Self-Refine Instruction-Tuning`（arXiv:2405.00402）的第二阶段用的是 **DPO + ground-truth 给出的奖励**；`SSR`（arXiv:2511.10621）用的是**受控重解 + 自洽检查**。**即：真正生效的版本，都在某个位置接入了可验证信号。**`[A] + [C 综合]`

**前提条件**
- **要"自我精炼"生效，必须有一个外部的、可验证的反馈源。**这正好是本项目 §2.3 的落点。
- Self-Consistency 需要**多次采样预算**；在 8GB 单卡上这是**直接的吞吐乘数**。
- 评测需与"贪心基线"配对比较，且**报告成本**（token 数），否则无法判断是否划算。

---

### 1.12 "Less is more" / 数据去重 / 质量 > 数量

**主张** `[A][B]`
- **去重**：`Deduplicating Training Data Makes Language Models Better`（arXiv:2107.06499）—— 现有 LM 数据集含大量近重复与长重复子串，**>1% 的无提示输出是从训练集逐字抄来的**；C4 中删掉**一句 61 词的英文句子，它在数据里重复了 60,000 次**；去重后**记忆文本的生成频率降低 10 倍**、达到同等或更好精度**所需步数更少**；并降低 train-test 重叠（标准数据集验证集 **>4%** 受影响）⇒ **评测更准**。
- **去重还降隐私风险**：`Deduplicating Training Data Mitigates Privacy Risks`（arXiv:2202.06539）—— **模型重新生成训练序列的频率与该序列在训练集中的出现次数呈超线性关系**（出现 10 次的序列平均被生成频率比只出现 1 次的高约 **1000 倍**）；**现有记忆检测方法在非重复序列上接近随机**；去重后模型对这类攻击显著更安全。
- **质量筛选**：`The FineWeb Datasets`（arXiv:2406.17557）公开 15T token 数据集与**全部消融**（含去重与过滤策略的深入考察）；并给出 **FineWeb-Edu（1.3T token 教育类文本）**，称在其上预训练的模型在 **MMLU / ARC** 这类知识密集与推理密集基准上表现**显著更好**。
- **数据效率选择器**：`How to Train Data-Efficient LLMs`（arXiv:2402.09668）见 §1.7（Ask-LLM 在丢弃 90% 数据下仍稳定优于全量训练）。
- **预训练数据选择的新方向**：`AttentionInfluence`（arXiv:2505.07293）用**免训练、无监督**的注意力头掩码做数据选择，在 SmolLM 语料（241B）上选出 73B 子集混入，训练 7B 模型用 1T token，报告跨基准 **1.4–3.5 点**提升。`[B]`

**已知缺陷**
- **"质量 > 数量"的收益不是普适常数，且质量筛选器本身可能引入偏置**：`AttentionInfluence` 的动机段即指出，既有做法依赖监督分类器（需人工或 LLM 标注），**常常引入领域偏置**。`[A]`
- **FineWeb-Edu 的"教育类"筛选在非教育任务上的代价，本次未查到独立复核**（论文自报基准为 MMLU/ARC 这类）。`[未核]`
- **合成数据不能无脑替代真实数据**：`Synthetic Data for Veterinary EHR De-identification`（arXiv:2601.09756）在固定样本预算下实测 —— **用合成样本替换真实样本，泄漏率单调上升**，结论是**合成数据不能安全替代真实数据**。**注意：这是特定域（兽医 EHR 去标识化）的结果，不能直接外推到所有域**，但它是对"合成数据=免费数据"的一记实证反驳。`[A]`
- **递归用合成数据会模型崩塌**：`Model Collapse Demystified`（arXiv:2402.07712）给出高维回归下的解析式与修正缩放律；`Rate of Model Collapse in Recursive Training`（arXiv:2412.17646）刻画崩塌速率，报告**对离散分布，"忘记一个词"的时间约与其在原语料中的出现次数线性相关**；`A Probabilistic Perspective on Model Collapse`（arXiv:2505.13947）证明**每轮训练必须逐步增大样本量才能阻止崩塌**，且**估计有偏时所需增长更快**。`[A]`

**前提条件**
- 去重是**低风险高收益**的一项（且顺带修正评测口径）。
- 质量筛选需要一个**质量定义**；若该定义来自 LLM 裁判，则又引入外部模型依赖。
- **递归合成数据必须监控崩塌**（样本量需逐轮增长）。

---

## §2 交叉结论（跨方法）

1. **"涨点"与"机制"在这条文献里被反复拆开。** 三个独立实例：伪奖励也能涨点（arXiv:2506.10947）；大 k pass@k 下基座更高（arXiv:2504.13837）；GRPO 可能只是 filtered Iterative SFT（arXiv:2505.13697）。**⇒ 看到涨点不能推出机制成立。**
2. **"少样本即够"（LIMO / s1 / SAH）这一族，其支柱实验是可被反驳的**：`Revisiting the Superficial Alignment Hypothesis`（arXiv:2410.03717）给出幂律而非饱和。**LIMO 本身也把结论挂在"知识已被完整编码"这一前提上。**
3. **自我改进类方法的正面结果，几乎都在某处接入了可验证的外部信号**（§1.11）。**纯粹"自己评自己"的版本被实测不成立。**
4. **长度是一个反复出现的混杂变量**：DPO 长度剥削（2403.19159）、GRPO 长度偏置与不可能性定理（2503.20783 / 2607.23364）、s1 的"扩展主要归因于往下压"（2507.14419）、长 CoT 让 SLM 过度思考（2505.18440）。**并且这条混杂变量是"教科书数据"配方自带的** —— phi-2 官方卡自承 *"training dataset being primarily textbooks ... results in textbook-like responses"*，即**该配方会产出多余的跟答文本**（§1.1 `[D]`）。**任何"更长 ⇒ 更好"的观察，都要先排除长度；而用小模型做"高质量数据"实验时，啰嗦是配方的已知副作用，不是模型的偶发怪癖。**
5. **教师模型是绝大多数高收益配方的隐性前提**：phi 系列（GPT-3.5）、R1-Distill、Qwen 蒸馏、Ask-LLM（指令模型当裁判）、CoDistill-GRPO（oracle 教师）。
6. **偏差不可两全**（2607.23364）：无偏与长度不变**不能同时**满足。**选算法等于选你要哪种偏差。**

---

## §3 【本项目约束下的适用性判定】单机 8GB · 无教师 · 无多轮决策点 · 无 RL 基础设施 · 目标=可验证反馈（而非从行情里学 alpha）

> 本节是**推断与判定**，不是文献事实。每条给出依据（引用上面的条目）。**判定 ≠ 已落地。**

### 3.1 判定表

| 方法 | 判定 | 依据 / 若适用需满足什么前提 |
|---|---|---|
| **Phi 教科书合成** | **不适用** | 硬前提是"有一个强得多的教师"（phi-1 用 GPT-3.5）§1.1。**无教师 ⇒ 整条线不成立。** |
| **TinyLlama/SmolLM 式预训练** | **不适用（量级差太远）** | 需 1T–11T token 与多卡长训 §1.2。8GB 单卡不在同一量级。**可迁移的只有"多阶段混合 + 逐阶段调混合比"这个形状**，不是规模。 |
| **蒸馏（Qwen / R1-Distill）** | **不适用** | 硬前提是教师 §1.3。**这是本项目最大的一个"不适用"。** |
| **LIMO** | **仅在特定前提下适用** | LIMO 自己把结论挂在"基座已完整编码该领域知识"§1.4。**若本项目用现成开源基座（Qwen2.5-1.5B/3B 级）且任务是该基座已会的技能 ⇒ 前提可能成立；若是要学本仓独有的、基座不可能见过的映射 ⇒ 前提不成立。**且反面证据（2410.03717）说明少量样本可能只对齐风格。 |
| **s1 / budget forcing** | **不适用** | 前提是基座本身会长推理（s1 用 32B）+ 便宜的测试时算力 §1.5；且其"往上顶"那一半被实测会振荡（2507.14419）。**8GB 单卡上多采样 = 直接吞吐乘数。** |
| **课程学习** | **只在特定前提下适用** | 正结果出现在**难度可自动判定 + 反馈客观**的域（代码执行，2407.10194）；通用域上是边际的甚至无效（2108.02170 / 2012.03107）§1.6。**⇒ 本项目只有在"存在客观难度度量"的子任务上才值得试。** |
| **数据混合律** | **只在特定前提下适用** | 需能承担一批小规模代理训练，并**假设跨规模可迁移**（本次未查到独立复核）§1.7。**小规模网格在本机可做；迁移性是要自担的假设。** |
| **DPO / ORPO / SimPO** | **适用（DPO 类）**，但需构造偏好对 | 这三者是**离线目标函数**，可在普通监督式训练循环里跑，**不需要 RL 基础设施**§1.8。**ORPO/SimPO 无参考模型 ⇒ 显存最省，最契合 8GB。**前提是能构造出偏好对；对"可验证反馈"任务，**可以用"通过/失败"自动合成偏好对**。**注意 DPO 的长度剥削（2403.19159）—— 必须控长度。** |
| **KTO** | **适用（最省数据假设）** | **只需二值可欲/不可欲信号，不需要成对偏好** §1.8。**与"可验证反馈（通过/不通过）"的形状天然吻合。** |
| **GRPO 及变体** | **不适用** | 硬前提是 RL 基础设施（rollout/优势/策略更新循环）§1.9。**且 GRPO 在小模型上因稀疏奖励常失效**（2605.08873）；学习悬崖下优势归零（2510.19807）。 |
| **PRM / 过程验证器** | **多数不适用；ORM（结果验证器）适用** | PRM 的硬前提是"任务可分解为可独立验证的步"§1.10。**本项目被明确描述为"没有多轮决策点" ⇒ 步级监督没有作用对象。**且 Qwen 团队实测主流 PRM 会从过程滑向结果（2501.07301）。**⇒ 用结果级验证器（ORM / 规则判定），不要上 PRM 的形状。** |
| **Self-Consistency** | **有条件适用（成本受限）** | 增益真实（+17.9% GSM8K）但成本是乘数，且常有统计不显著的情形（2412.01690）§1.11。**在 8GB 上属于"想要就得付吞吐"的选项。** |
| **Self-Refine（纯自省）** | **不适用** | **无外部反馈的自我纠错被实测不成立、且可能变差**（2310.01798）§1.11。 |
| **自省 + 外部验证器** | **适用** | 正面结果全都接入了外部信号（2403.18746 / 2405.00402 / 2511.10621）§1.11。**⇒ 要自省，就配一个客观判定器。** |
| **数据去重** | **适用（低风险）** | 记忆降低 10 倍、步数更少、**并修正 train-test 重叠（>4%）⇒ 评测更准**（2107.06499 / 2202.06539）§1.12。**"评测更准"这一项对本项目可能比"模型更好"更有价值。** |
| **质量 > 数量（数据选择）** | **有条件适用** | Ask-LLM 需要一个指令模型当裁判（2402.09668）；AttentionInfluence 免训练（2505.07293）§1.12。**后者不依赖外部模型，是本机可试的形状。** |
| **递归合成数据** | **需带崩塌监控** | 每轮样本量必须增长，否则崩塌（2505.13947）§1.12。 |
| **QLoRA / LoRA（工程前提）** | **适用（8GB 的现实解）** | QLoRA 4-bit + LoRA 使 65B 可在单卡 48GB 微调（2305.14314）⇒ 换算到 8GB 可覆盖到 ~3–4B 级。**但注意：LoRA 与全参微调解不同** —— LoRA 产生 "intruder dimensions"，且其"更少遗忘"正源于此（2410.21228）；`Learning New Facts with QLoRA`（arXiv:2608.25677）报告**秩会引发"习得—保持"前沿**：低秩保 OOD 但学得少，高秩学得多但无关基准下降。**⇒ 秩是要按目标选的，不是越大越好。** |

### 3.2 本项目最值得注意的一条

**"RL in Name Only?"（arXiv:2505.13697）与 "Spurious Rewards"（arXiv:2506.10947）合起来给出一个对本项目有直接价值的推论：**

- 前者论证：在主流建模假设下，**GRPO 目标约化为 filtered Iterative SFT**（结果驱动的 on-policy 监督学习变体）。
- 后者实证：**用随机奖励，成绩照样涨 21.4 点**（对真值 29.1 点），机制是裁剪偏置**放大预训练里已有的高先验行为**。

**⇒ 推论（本文推断，`[C]`，需在本仓验证）**：如果目标只是"用可验证反馈把模型往某个方向推"，那么**"采样 → 用验证器过滤 → 在通过样本上做 SFT"这条纯监督回路，在能力上可能拿到与 RL 回路相近的东西，而完全不需要 RL 基础设施。**

**但同一条证据也给出反面的警告**：既然**随机奖励也能涨点**，那么**"上了验证器之后涨点"不能证明验证器在起作用**。**必须用对照（随机/打乱标签）证明增益来自验证信号**，否则就是在放大基座的高先验行为而已。

---

## §4 本项目语境下仍需自证的三个假设（不要直接引用为结论）

1. **"可验证反馈"在本项目的具体形状**：§3.1 里多条方法的适用性都取决于"验证器判什么"。**判据是什么、谁能复跑，本文无从判断**（属本仓内部问题）。
2. **"小基座已编码该领域知识"**：这是 LIMO / 少样本路线成立的**唯一支柱**，且是**可检验的**（对比少量样本 SFT 前后的能力边界）。本文**没有**对本仓任何基座做过该测量。
3. **跨规模迁移**：数据混合律的迁移性 assumptive（§1.7）。**在小规模拟合出的混合比，未必是本项目真实规模的最优。**

---

## §5 未查到 / 通路失败（本节是缺口清单，不是"不存在"证明）

**通路失败导致未取得**
1. ~~**HuggingFace 全域不可达** ⇒ 所有 HF model card 的 Limitations 章节未取得。~~ **本条已部分解除**：HF 主站在本机仍不可达（curl `HTTP=000`；wigolo fetch `Request timed out`），但**改用镜像 `hf-mirror.com` 后一手材料已取回**（5 张卡的 `raw/main/README.md` 全部 `HTTP=200`），结果见 §1.1 / §1.2 的 `[D]` 条目。**残余缺口**：只覆盖了 phi-2 / phi-1.5 / Phi-3-mini / SmolLM2-1.7B-Instruct / TinyLlama-1.1B-Chat / Qwen2.5-1.5B-Instruct 六张，**phi-4 系列与 R1-Distill 系列卡未取**。**未取 ≠ 没有声明。**
2. **openai.com 返回 403**。⇒ o1 系列官方方法论（本来也未公开）及其局限说明未取得。
3. **wigolo `search` 池崩塌 + bing 结果噪声化**（见 §0）。⇒ **依赖"通用语义搜索"才能命中的批评类文章（博客、讨论、非 arXiv 的复现报告）系统性缺失。**
4. **`git`/仓库外资料**：本次为**只读外部调研**，未查本仓已有整理（MiMo 部分按任务要求排除，但本仓可能还有其他相关笔记）。

**搜索了但未命中的具体条目**
5. **TinyLlama 的专门批评/复现失败论文**：用 `abs:"TinyLlama" AND abs:"limitation"` 查询，返回的是长上下文 SSM、NPC 对话、边缘能耗等**以 TinyLlama 为基线的应用论文**，**没有**专门的批评/复现论文。**⇒ "未查到"，不写成"不存在"。**（可用的替代性第三方比较：SmolLM2 论文自称超过 Qwen2.5-1.5B / Llama3.2-1B，见 §1.2，但那是自报。）
6. **`ti:"emergent abilities" AND abs:"mirage"` 精确查询零命中**（已改用论文 ID 2304.15004 直接取到）。
7. **ORPO 的专门批评论文**：`ti:"ORPO" AND abs:"criticism" OR abs:"ORPO" AND abs:"length bias"` 零命中。**⇒ ORPO 的独立批评未查到。**（DPO 的长度剥削有实证：2403.19159。）
8. **Phi 系列针对性的"去污染后性能下降"实证**：未查到直接把 phi-1 HumanEval 50.6% 在去污染后重测的论文。**⇒ 该具体质疑在本轮证据里是"机制上可能（2407.07565 / 2311.04850）+ 数值上未核"。**
9. **"数据混合律跨规模不迁移"的实证反例**：未查到。**⇒ 该风险目前只是"未被独立验证"，不是"已被证伪"。**
10. **PRM 的失败案例**有较多实证（§1.10），但**"PRM 在非数学域"的表现**未查到（本轮抓到的 PRM 论文几乎全在数学推理域）。

**我自己没做的事（防止读者高估本文）**
11. 我**没有**复现任何一篇论文的任何数字。**全部 `[B]` 均为论文/厂商自报。**
12. 我**没有**读论文正文，只读了**摘要**（少数为官方博客原文）。**摘要会省略失败条件与消融细节。**⇒ §1 中各方法的"已知缺陷"栏是**基于摘要能看到的缺陷**，**不等于该论文的全部局限**。
13. 我**没有**查阅本仓代码或数据来判定 §3 的适用性；§3 完全是**基于任务描述中的约束**做的文献侧判定。

---

## §6 引用清单（全部为本次实际抓取到的 URL）

**Phi 线**
- Textbooks Are All You Need — https://arxiv.org/abs/2306.11644
- Textbooks Are All You Need II: phi-1.5 — https://arxiv.org/abs/2309.05463
- Phi-3 Technical Report — https://arxiv.org/abs/2404.14219
- Phi-4-Mini Technical Report — https://arxiv.org/abs/2503.01743
- Phi-4-Mini-Reasoning — https://arxiv.org/abs/2504.21233
- Phi-2（微软 MSR 博客，非 arXiv）— https://www.microsoft.com/en-us/research/blog/phi-2-the-surprising-power-of-small-language-models/

**小模型预训练 / 综述**
- TinyLlama — https://arxiv.org/abs/2401.02385
- SmolLM2 — https://arxiv.org/abs/2502.02737
- Qwen2.5 Technical Report — https://arxiv.org/abs/2412.15115
- A Survey of Small Language Models — https://arxiv.org/abs/2410.20011
- Small Language Models: Survey, Measurements, and Insights — https://arxiv.org/abs/2409.15790
- Small Language Models are the Future of Agentic AI — https://arxiv.org/abs/2506.02153

**蒸馏 / R1**
- DeepSeek-R1 — https://arxiv.org/abs/2501.12948
- Qwen2.5-Math Technical Report — https://arxiv.org/abs/2409.12122
- TinyR1-32B-Preview — https://arxiv.org/abs/2503.04872
- Efficient Long CoT Reasoning in SLMs — https://arxiv.org/abs/2505.18440
- D-COT — https://arxiv.org/abs/2602.21786
- DeepSeek-R1 Thoughtology — https://arxiv.org/abs/2504.07128
- Are DeepSeek R1 And Other Reasoning Models More Faithful? — https://arxiv.org/abs/2501.08156
- CoDistill-GRPO — https://arxiv.org/abs/2605.08873
- AdvDistill — https://arxiv.org/abs/2507.00054

**LIMO / s1 / 测试时扩展**
- LIMO: Less is More for Reasoning — https://arxiv.org/abs/2502.03387
- LIMA: Less Is More for Alignment — https://arxiv.org/abs/2305.11206
- s1: Simple test-time scaling — https://arxiv.org/abs/2501.19393
- It's Not That Simple. An Analysis of Simple Test-Time Scaling — https://arxiv.org/abs/2507.14419
- Scaling LLM Test-Time Compute Optimally — https://arxiv.org/abs/2408.03314
- Can We Afford The Perfect Prompt? — https://arxiv.org/abs/2412.01690
- Adaptive Length-based Reward Shaping — https://arxiv.org/abs/2505.15612

**课程学习**
- Curriculum learning for language modeling — https://arxiv.org/abs/2108.02170
- When Do Curricula Work? — https://arxiv.org/abs/2012.03107
- Curriculum Learning for Small Code Language Models — https://arxiv.org/abs/2407.10194
- Formal Mathematics Statement Curriculum Learning — https://arxiv.org/abs/2202.01344
- BabyLM: Variation Sets — https://arxiv.org/abs/2411.09587

**数据混合 / 缩放律 / 数据效率**
- Data Mixing Laws — https://arxiv.org/abs/2403.16952
- BiMix — https://arxiv.org/abs/2405.14908
- Scaling Data-Constrained Language Models — https://arxiv.org/abs/2305.16264
- Prescriptive Scaling Laws for Data Constrained Training — https://arxiv.org/abs/2605.01640
- Data-Constrained LM Pretraining: Improved Regularization and Scaling Laws — https://arxiv.org/abs/2606.06888
- How to Train Data-Efficient LLMs — https://arxiv.org/abs/2402.09668
- AttentionInfluence — https://arxiv.org/abs/2505.07293
- Data Mixing Optimization for SFT — https://arxiv.org/abs/2508.11953
- MergeMix — https://arxiv.org/abs/2601.17858

**偏好优化 / RLHF**
- Deep RL from human preferences — https://arxiv.org/abs/1706.03741
- DPO — https://arxiv.org/abs/2305.18290
- ORPO — https://arxiv.org/abs/2403.07691
- SimPO — https://arxiv.org/abs/2405.14734
- KTO — https://arxiv.org/abs/2402.01306
- Disentangling Length from Quality in DPO — https://arxiv.org/abs/2403.19159
- Is DPO Superior to PPO? — https://arxiv.org/abs/2404.10719

**GRPO 及其变体 / RLVR**
- DeepSeekMath（GRPO 出处）— https://arxiv.org/abs/2402.03300
- DAPO — https://arxiv.org/abs/2503.14476
- Understanding R1-Zero-Like Training (Dr. GRPO) — https://arxiv.org/abs/2503.20783
- GRPO, Dr. GRPO, and DAPO Are Three Operations on One Number — https://arxiv.org/abs/2607.00152
- On the Impossibility of Unbiased and Length-Invariant Policy Optimization — https://arxiv.org/abs/2607.23364
- RL in Name Only? — https://arxiv.org/abs/2505.13697
- Spurious Rewards — https://arxiv.org/abs/2506.10947
- Spurious Rewards Paradox — https://arxiv.org/abs/2601.11061
- Does RL Really Incentivize Reasoning Capacity Beyond the Base Model? — https://arxiv.org/abs/2504.13837
- Scaf-GRPO — https://arxiv.org/abs/2510.19807
- Exploration vs Exploitation: Rethinking RLVR — https://arxiv.org/abs/2512.16912
- Reward Hacking Mitigation using Verifiable Composite Rewards — https://arxiv.org/abs/2509.15557
- The Energy Loss Phenomenon in RLHF — https://arxiv.org/abs/2501.19358

**PRM / 验证器**
- Let's Verify Step by Step — https://arxiv.org/abs/2305.20050
- Math-Shepherd — https://arxiv.org/abs/2312.08935
- The Lessons of Developing Process Reward Models in Mathematical Reasoning — https://arxiv.org/abs/2501.07301
- GroundedPRM — https://arxiv.org/abs/2510.14942
- Correct Is Not Enough — https://arxiv.org/abs/2605.03862
- Curing Miracle Steps in LLM Mathematical Reasoning — https://arxiv.org/abs/2510.07774
- Self-Commitment Latency — https://arxiv.org/abs/2606.05625

**自洽 / 自省**
- Self-Consistency — https://arxiv.org/abs/2203.11171
- Self-Refine — https://arxiv.org/abs/2303.17651
- Large Language Models Cannot Self-Correct Reasoning Yet — https://arxiv.org/abs/2310.01798
- CYCLE: Learning to Self-Refine the Code Generation — https://arxiv.org/abs/2403.18746
- Self-Refine Instruction-Tuning — https://arxiv.org/abs/2405.00402
- SSR: Socratic Self-Refine — https://arxiv.org/abs/2511.10621

**数据质量 / 去重 / 崩塌 / 泄露 / 对齐假设**
- Deduplicating Training Data Makes Language Models Better — https://arxiv.org/abs/2107.06499
- Deduplicating Training Data Mitigates Privacy Risks — https://arxiv.org/abs/2202.06539
- The FineWeb Datasets — https://arxiv.org/abs/2406.17557
- On Leakage of Code Generation Evaluation Datasets — https://arxiv.org/abs/2407.07565
- Rethinking Benchmark and Contamination with Rephrased Samples — https://arxiv.org/abs/2311.04850
- No Memorization, No Detection（小模型污染检测）— https://arxiv.org/abs/2603.03203
- Beyond Surface-Level Similarity: Hierarchical Contamination Detection — https://arxiv.org/abs/2511.17602
- Model Collapse Demystified — https://arxiv.org/abs/2402.07712
- Rate of Model Collapse in Recursive Training — https://arxiv.org/abs/2412.17646
- A Probabilistic Perspective on Model Collapse — https://arxiv.org/abs/2505.13947
- Synthetic Data for Veterinary EHR De-identification — https://arxiv.org/abs/2601.09756
- The False Promise of Imitating Proprietary LLMs — https://arxiv.org/abs/2305.15717
- Are Emergent Abilities of Large Language Models a Mirage? — https://arxiv.org/abs/2304.15004
- Revisiting the Superficial Alignment Hypothesis — https://arxiv.org/abs/2410.03717
- Operationalising the Superficial Alignment Hypothesis — https://arxiv.org/abs/2602.15829
- Investigating Multilingual Instruction-Tuning — https://arxiv.org/abs/2402.13703
- The Illusion of Thinking 的两篇回应 — https://arxiv.org/abs/2507.01231 ; https://arxiv.org/abs/2506.18957

**参数高效微调**
- QLoRA — https://arxiv.org/abs/2305.14314
- LoRA vs Full Fine-tuning: An Illusion of Equivalence — https://arxiv.org/abs/2410.21228
- Learning New Facts with QLoRA: An Acquisition-Retention Frontier — https://arxiv.org/abs/2608.25677

**官方 model card（一手，经镜像 `hf-mirror.com` 的 `raw/main/README.md` 取得；原始 README 路径比模型页 HTML 可靠 —— HTML 里 README 混在 JSON blob 中，直接标签剥离会漏内容）**
- microsoft/phi-2 — https://hf-mirror.com/microsoft/phi-2/raw/main/README.md
- microsoft/phi-1_5 — https://hf-mirror.com/microsoft/phi-1_5/raw/main/README.md
- microsoft/Phi-3-mini-4k-instruct — https://hf-mirror.com/microsoft/Phi-3-mini-4k-instruct/raw/main/README.md
- HuggingFaceTB/SmolLM2-1.7B-Instruct — https://hf-mirror.com/HuggingFaceTB/SmolLM2-1.7B-Instruct/raw/main/README.md
- TinyLlama/TinyLlama-1.1B-Chat-v1.0 — https://hf-mirror.com/TinyLlama/TinyLlama-1.1B-Chat-v1.0/raw/main/README.md
- Qwen/Qwen2.5-1.5B-Instruct — https://hf-mirror.com/Qwen/Qwen2.5-1.5B-Instruct/raw/main/README.md

