# 外部素材侦察 2026-09-24

> 侦察员: 外部情报员 agent（只读）。写入本文件是本次唯一允许的写操作。
> 五要素纪律: 每条必须有 ①标题 ②**现拉现核**的出处 ③它具体主张什么 ④对 A股/本项目能不能用 ⑤若要试第一步是什么。
> **没有 ④⑤ 的条目一律不进正文**，只进末尾「未核清单」。

## 本机网络实况（给下一个侦察员省时间）

| 通路 | 状态 | 证据 |
|---|---|---|
| `fetch_page.py <url> [--chars N] [--raw]` | ✅ 主力 | 见文件头自述；强制 IPv4 + certifi。**默认只出 8000 字符，要全文必须显式 `--chars`** |
| arXiv API | ✅ | **必须 `-A "Mozilla/5.0"`**，否则 `HTTP 406 Not Acceptable`；必须 https |
| `msedge --headless=new --dump-dom` | ⚠ 半可用 | 对 hibor 返回 **0 字节**（SPA 未渲染完就 dump） |
| wigolo `search` | ⚠ 退化 | `engine_pool.healthy = 1/5`，只有 bing，实测查中文研报返回 **0 条相关**（golang/知乎/词典噪声） |
| wigolo `fetch`/`crawl` | ⛔ 全挂 | 确认（Playwright 版本不匹配） |
| 东方财富 `reportapi.eastmoney.com/report/list` | ✅ | **但只覆盖个股(qType=1)/行业(qType=2)** |
| `pdf.dfcfw.com/pdf/H3_<infoCode>_1.pdf` | ✅ | 实测 HTTP 200 / 1.44MB / 7页真 PDF |
| 慧博 `hibor.com.cn/microns_18.html` | ⚠ 半可用 | `18` = **金融工程**频道；列表 JS 渲染，静态 HTML 仅 8.7KB ⇒ 只拿到约 5 条标题+摘要片段 |
| Sogou 微信搜索 | ⚠ 限频 | 前 6 次查询**成功**（拿到 7 家券商真实标题），之后返回 **36 字节**（被封）|
| 发现报告 fxbaogao | ⛔ | 返回「您的浏览器已不再支持」，需浏览器 |

---

# 一、DeepSeek 新论文 / 技术报告

## A1. DeepSeek-V4.1-Flash: Pushing the Limits of KV Cache Compression
- **出处**: arXiv **2609.19969v1**（2026-09-17，现拉）。官方发布日 2026-09-10（api-docs news 页现拉）。作者命中 `au:"DeepSeek-AI"`。
- **主张（一句话）**: 长程 agent 让负载变「输入重」，**KV cache 的 HBM/SSD/带宽占用才是部署成本主瓶颈**；它用 **CED（Causal Encoder-Decoder）架构**让 decode 激活 16B / **prefill 只激活 8B**，叠加 **CSA2 跨层 KV 复用 + FP4 KV 缓存**，把常驻全局 KV 压到 **890 bytes/token（≈V4-Flash 的 1/4）**，再用 **SWA Bounded Replay** 把持久 KV 压到 **≈1/8**，同时性能更好（552B MoE 主干、1M 上下文、45T tokens 预训练）。
- **对 A股/本项目**: ⛔ **不产生 alpha**。⚠ 对本项目「本地模型」方向**低**——552B 本地跑不动。**唯一硬含义**: 若将来本地跑长上下文 agent，显存/带宽主约束是 KV 不是权重。
- **第一步**: 不试。只记一行「若上本地长上下文 agent → 先读 CSA2 + FP4 KV，再核对 runtime(vLLM/llama.cpp) 是否已支持」。

## A2. DeepSeek Elastic Compute (DSec): A Sandbox Infrastructure for Effective Agentic Training at Scale
- **出处**: arXiv **2609.22978v1**（2026-09-19，现拉）。⚠ **未核**: `au:"DeepSeek-AI"` **未命中**该文，作者署名为 Jialiang Huang / Hongxuan Tang / Jingchang Chen 等，标题自称 DeepSeek ⇒ **是否官方出品我判不了**。
- **主张（一句话）**: 大规模 agentic RL 要的是**弹性执行平台而非单一沙箱 runtime**；统一 FnCall/container/microVM/full-VM 后端，与 RL 框架**协同**以「解耦 stateful rollout 与可抢占 GPU 训练」并在训练时保留 rollout state，且**缓解 agent 越轨（如 reward hacking）**；单生产单元约 160 节点、**3M 沙箱/天、38 万并发、5000 创建/秒**。
- **对 A股/本项目**: ⛔ **无用**。本项目没有也不会有这个规模。可移植的只有一句设计原则（沙箱生命周期与训练协同以保住 rollout state）。
- **第一步**: 不试。**建议直接从待读清单划掉**（我按「能不能用」判的，不是按「新不新」）。

## A3. DeepSeek API 现状（定价 + Harness，官方文档现拉）
- **出处**: `https://api-docs.deepseek.com/quick_start/pricing`、`https://api-docs.deepseek.com/news/`（均现拉）。
- **主张（一句话）**:（a）当前模型 `deepseek-flash`（= **DeepSeek-V4.1-Flash**）/ `deepseek-v4-pro`，旧名已退役但请求仍由 V4.1-Flash 承接；（b）1M 上下文 / 384K 最大输出 / 并发 2500；（c）**cache hit 输入 $0.003/M vs cache miss $0.15/M（均 off-peak）= 50× 价差**，off-peak 是 peak 的一半；（d）**「DeepSeek Harness」已进入 developer preview**（面向 agent harness 开发者）。
- **对 A股/本项目**: ✅ **直接可用、且是省钱项**。本项目有大量 LLM 调用（研报解析 / 晨报 / 因子研究）。**50× 价差 ⇒ prompt 前缀是否稳定 = 成本数量级差异**。
- **第一步**: 本项目已有 `llm_calls` 仪表 ⇒ 在它上面**加 cache hit/miss 拆分**，量出当前 hit 率。零风险、当天可做。

---

# 二、Agent 架构

## B1. ⭐ MiMo Code: Scaling Coding Agents to Long-Horizon Tasks（本清单最值得读的一篇）
- **出处**: 小米 MiMo 团队博客 **2026-06-10**，`https://mimo.xiaomi.com/blog/mimo-code-long-horizon`（现拉，20677 字符全文）；代码 `https://github.com/XiaomiMiMo/MiMo-Code`（**MIT 协议，13,438 stars，2026-09-23 更新**）；基于 OpenCode 构建。
- **主张（一句话）**: 长程 agent 的瓶颈**按时间尺度分三层**——单轮=计算、会话内多轮=状态、跨会话=经验——并各给一个机制：
  - **Max Mode**（计算，并行）：每轮并行采 **N=5** 个候选（temp=1），由**同模型当 judge** 选最优后**才执行**；SWE-Bench Pro **+10~20%**，代价 **4~5× token**。
  - **Goal**（计算，串行）：用户给自然语言停止条件（如"测试全过且已提交"），**agent 每次试图终止时**另起一次**独立模型调用**复核全量对话；该验证者**不参与工作**，故**不产生对已完成部分的 alignment bias**；**误封（已满足却判未满足）比误放更常见**；死循环概率 **<0.5%**。
  - **Cycle / checkpoint**（状态）：**在约 20% / 45% / 70% 预算处**触发 checkpoint（**不是**快满时——因为「lost in the middle」让模型的压缩能力恰在此时最差，且 95% 利用率下**没有空间去想**）；每次由**独立 writer subagent** 写固定 **11 字段**结构化文件；**主 agent 不维护自己的记忆**（"让正在调 bug 的模型同时维护结构化日志，两件事都会变差"），主 agent 对结构化文件**只读**，唯一写通道是 `notes.md` 便签（checkpoint 时由 writer 归位后清空）；重建时注入总量**控制在约 65K token**。
  - **Dynamic Workflow**（编排）：把编排逻辑**从 prompt 变成代码**——主 agent 生成 JS 脚本在隔离沙箱里**确定性执行**，用 `agent()` 派子 agent、`parallel()/pipeline()` 控并发；理由原话: 「把流程写进 SKILL.md 用自然语言说"先 A 再 B、若 C 则 D"**在复杂工作流里系统性失败**——上下文压缩会吞步骤、模型会跳过阶段、分支重试靠模型判断而非代码保证、同一流程两次跑走不同路径。根本问题是**编排逻辑存在于自然语言里，而自然语言是歧义的、会忘的、不可验证的**。」
  - **四层记忆**：session(checkpoint.md) → project(MEMORY.md，**多次 checkpoint 稳定后才由 writer 向上提升**) → global(用户级) → history(SQLite 全量原文，**不作索引**，找不到时回原文)；**写权限在代码层强制**，后台 writer 只能写指定路径，越界直接拒绝。
  - **Dream**(每 7 天) / **Distill**(每 30 天)：独立 agent 读历史会话做**合并/去重/路径有效性校验/压缩**（Dream），以及**把重复出现的工作模式固化成 skills/CLI/自定义 agent/SOP**（Distill）。
  - 实测：576 开发者 / 474 私有仓库 / 1,213 组双盲 A/B。**≤200 步时两系统胜率接近 50%；>200 步时 MiMo Code 胜率升到 >65%**。
- **对 A股/本项目**: ✅✅ **与市场结构完全无关，是纯 agent 工程 ⇒ 100% 可移植**。⚠ 而本项目**正是它描述的那种形态**（编排写在 CLAUDE.md/skills 自然语言里 + 会话长了靠压缩 + 主 agent 自己写记忆）。它的结论**直接命中本项目三条已核实病**：
  1. 「上下文压缩强化近处、弱化远处」 ↔ 本项目记忆库 **376** 个文件里只有约 **166** 个在 MEMORY.md 索引里（记忆"被压缩掉了"）。
  2. 「主 agent 不维护自己的记忆；独立 writer + 只读 + 唯一写通道」 ↔ 本项目记忆是**主 agent 直接写** `memory/*.md`。**没有独立 writer，没有唯一写通道约束。**
  3. 「**误封比误放更常见**」 ↔ 本项目 `defect_claim_gate` 的 `MAX_FIRES_PER_SESSION=3`（会话满 3 次后**余下全程静默**）方向**恰好相反**——它是**误放**，且「会话越长越等于没有」。
- **第一步（具体、一步、低风险）**: **不必**改市场逻辑。抄它的 **「独立 writer + 主 agent 只读 + 单一写通道」三元结构**，对到本项目记忆写入路径上——即：把"主 agent 直接写 memory/*.md"改成"主 agent 只往一个便签追加，由一个独立步骤归位成结构化记忆"。这是纯工程改动，可先在本项目**一条**记忆路径上试点。

## B2. CLQT（本项目已引，我现拉 v3 复核——**三条判据仍成立**）
- **出处**: arXiv **2606.29771v3**（2026-06-29，注 **已到 v3**）。标题: *CLQT: A Closed-Loop, Cost-Aware, Strategy-Consistent Benchmark for Diagnostic Evaluation of LLM Portfolio-Management Agents*。
- **主张（一句话）**: 把 LLM 交易评估从「固定窗口收益排行榜」改成「**诊断**」——硬 **TimeGate** 强制 PIT；建模机构交易+融资成本；**跨轮策略一致性打分**；把每个 gather→analyze→decide→execute→reflect 循环封成**可复算审计链**；同一模型可作「受约束投委会」或「单一自主编排器」⇒ **把 scaffolding 变成实验变量**。五轴能力卡（Coherence/Acuity/Composure/Discipline/Reliability，coherence 部分由 **held-out LLM judge** 打分以抑制自偏好）。验证: 污染受控的一年多模型回测 + 13 配置消融 + **post-cutoff 数据上 4 周券商 paper trading**。结论三条：①**能力第一 ≠ Sharpe 第一**；②**agents 的配置系统性地不跟随它们自己陈述的分析**，「说一套做一套」缺口**在两条轨上都稳定（回测 +0.30 / 实盘 +0.23）**；③**净值真实成本后, agents 能过防御性基线, 但不能干净地跑赢指数**。
- **对 A股/本项目**: ✅ **极高**。⚠ 三条风险: (a) 它的成本模型是**美股机构**成本 ⇒ 换参数不换框架（本项目已有「印花税分档 v3」成本模型）；(b) 「能力第一≠Sharpe第一」与本项目已裁的「选对板块选错股」「alpha≈0」同向；(c) 第②条与本项目 `finagent-signal-holdings-disjoint`（信号层 vs 执行砍持仓 = 两套 disjoint）**说的是同一个现象**——CLQT 给了它一个**外部独立复核 + 一个可算的指标**。
- **第一步**: 抄它的**「说一套做一套」缺口指标**，接在本项目现有「执行轨闭环 / 生死簿闸门 / 统一对账」上，输出一个标量。**这一步不需要新数据源。**

## B3. Look-Ahead-Bench（本项目已引，我现拉复核——**成立**）
- **出处**: arXiv **2601.13770v1**（2026-01-20）；代码 `https://github.com/benstaf/lookaheadbench`。
- **主张（一句话）**: 不测 Q&A 式「内心知识」，而测**实际金融工作流**里的 look-ahead；用**跨不同市场 regime 的性能衰减（alpha decay）**把「真预测」与「背题」分开；实测标准 LLM（**Llama 3.1 8B/70B 与 DeepSeek 3.2**）**有显著 lookahead bias**，而 PiT 系模型（Pitinf-Small/Medium/Large）**随规模增大反而泛化更好**。
- **对 A股/本项目**: ✅ 高。⚠ 风险: 它的对照是**商业产品**（PiT-Inference），拿不到；**可拿的是方法（regime 间衰减当 lookahead 判据）**。⚠ **本项目的缺口**: 现在的 PIT 检查（`shift(h)` 消费方审计 12/12 无泄漏）是**数据面**的，**没有模型面**的——即「这个 LLM 在 X 年训练，它知道 X 之前发生的事」没人管。
- **第一步**: 用它的「**跨 regime 衰减**」判据，复核本项目**每一个 LLM 调用点**（研报解析、晨报、因子研究）——而不是只查数据表。

## B4. Profit Mirage（本项目已引，我现拉复核——**成立**）
- **出处**: arXiv **2510.07920v1**（2025-10-09）。标题: *Profit Mirage: Revisiting Information Leakage in LLM-based Financial Agents*。
- **主张（一句话）**: LLM 金融 agent 普遍存在「profit mirage」——**亮眼的回测收益在模型知识窗口结束处蒸发**（因 LLM 固有信息泄漏）；沿四维量化泄漏并发布 **FinLake-Bench**；缓解方案 **FactFin**（**反事实扰动**逼 agent 学因果驱动而非背结果：Strategy Code Generator + RAG + MCTS + Counterfactual Simulator）。
- **对 A股/本项目**: ✅ 高（**方法论**）/ ⛔ 低（**数据**，FinLake-Bench 是美股）。⚠ 判据本身在 A股**更该用**——A股研究里 LLM 常被用来「解释」已经发生的行情。
- **第一步**: 本项目 `docs/d1-knowledge-cutoff-20260924.md` 已在处理知识截止 ⇒ **补一步**: 把「知识窗口结束处收益是否蒸发」作为**判据**接到 LLM 参与的决策链上。

## B5. Agentic Quantitative Trading: A Survey of Workflows, Systems, and Evaluation
- **出处**: arXiv **2608.31041v1**（2026-08-31，26页/5图/12表）。
- **主张（一句话）**: 沿因子挖掘→信号发现→组合构建→订单执行→风险管理五阶段综述 agentic quant；发现 ①现有系统**集中在信号发现**，「与组合构建、执行、风控的**完整整合仍不常见**」；②多 agent 系统**仍严重依赖 aggregation**，尽管 workflow 结构已越来越多样；③**benchmark 证据显示「强模型 / 强预测能力」不能可靠转化为实盘交易表现与可靠性**。
- **对 A股/本项目**: ✅ 高（**负面结论**，且**第三方独立确认了本项目的核心证伪**）。⚠ A股额外风险: 它的 benchmark 几乎全是美股；A股 T+1/涨跌停/微盘流动性会让「执行」一环**更差**，所以结论只会**更悲观**。
- **第一步**: 不需实验。把第③句**挂到本项目已有的证伪闸门**上作外部独立复核（本项目缺的正是「外部同行结论」）。同时用第②句**自查**: 本项目的多角色产出是不是最终都靠一个加权/汇总步，而非各自**独立否决**？

---

# 三、LLM + 因子（arXiv，2026 年）

## C1. QuantaAlpha: An Evolutionary Framework for LLM-Driven Alpha Mining
- **出处**: arXiv **2602.07085v3**（2026-02-06）。
- **主张（一句话）**: 把每次端到端挖掘 run 当一条 **trajectory**，做 **trajectory 级 mutation/crossover**（定位次优步骤做定点修订 + 重组高分片段以复用有效模式）；生成时**强制 hypothesis→因子表达式→可执行代码三者的语义一致性**；约束复杂度与冗余以缓解 crowding。**CSI 300** 上（GPT-5.2）**IC 0.0472 / ARR 4.68% / MDD 11.8%**；迁到 **CSI 500 与 S&P 500 四年累计超额 40.28% / 19.1%**。
- **对 A股/本项目**: ✅ **本清单里最该试的一条——它直接在 CSI300/500 上做，不是"国外结论"**。⚠ 三条风险: (a) **ARR 4.68% vs MDD 11.8% ⇒ 收益/回撤 <0.5**，对本项目**没有吸引力**；(b) 「四年累计超额 40%」≈年化约 8.8%，但**摘要未说明是否净值成本**——本项目铁律是「42 条 OOS 全 FAIL，成本修正救不活」；(c) IC 0.0472 是日频截面量级，本项目多次见到「IC 真但成本吃掉」（idio_vol 最强那条）。
- **第一步**: 读它的 **trajectory mutation/crossover 机制**（与本项目 `factor_generator`/`researcher` 最直接的对照物），**不要抄它的结果**。具体落点: 本项目已有的「因子生成闭环首跑 0 存活」「357 桥接已修但两闸门词汇不同」——直接问: QuantaAlpha 的 **trajectory 级反馈**能不能补上那个断点？

## C2. FactorMiner: A Self-Evolving Agent with Skills and Experience Memory
- **出处**: arXiv **2602.14670v2**（2026-02-16）。
- **主张（一句话）**: 用 **Modular Skill Architecture**（把系统性金融评估封装成可执行工具）+ **structured Experience Memory**（把历史挖掘轨迹蒸馏成 **成功模式 + 失败约束** 两桶），实例化 **Ralph Loop**（retrieve→generate→evaluate→distill）；迭代时**用记忆先验引导探索**以减少冗余搜索；目标是**在「Correlation Red Sea」约束下控制因子库冗余**，同时保持可解释性。
- **对 A股/本项目**: ✅ **架构可移植，结论不可移植**。⚠ 本项目痛点恰是「`factor_generator`/`researcher` 登记簿 disjoint（jsonl 与表无桥接）」+「因子库冗余」。FactorMiner 的 **failure constraints** 正是本项目缺的一环——本项目登记簿枚举 `rejected@{stage}`，但**没有把失败约束在 generate 之前读回**。
- **第一步**: 把「Experience Memory 双写（成功模式 **+** 失败约束）」对到本项目登记簿上，**只查一件事**: 本项目 generate 之前读不读 rejected？读不到 ⇒ 就是它说的「冗余搜索」。

## C3. AlphaLogics: A Market Logic-Driven Multi-Agent System
- **出处**: arXiv **2603.20247v1**（2026-03-10）。
- **主张（一句话）**: 主张该挖的是 **market logic** 而非因子本身——三段闭环: ①从历史因子库**反向抽取** market logic 建库 ②用新 logic 指导因子生成，用回测反馈优化因子 ③**条件化生成新 logic**，并用其引导因子的回测结果**聚合优化每条 logic** 从而持续刷新库。**CSI 500** 与 S&P 500 上预测指标与风险调整收益均超基线。
- **对 A股/本项目**: ✅ 中高（**CSI 500 = A股**）。⚠ 两条风险: (a) 「logic」是 LLM 生成的**自由文本，不可证伪**——本项目已踩过「LLM 研究员化，首批 6 条全证伪」；(b) **摘要未报告 OOS 衰减**（而本项目 `finagent-split-0.7-reverify` 表明 0.6→0.7 迁移会翻号）。
- **第一步**: **不必试**。它最有价值的是**当否证的对照面**: 把它的三段闭环对到本项目「两闸门词汇不同」那个断点上，判是不是同一类断点。

## C4. AgonAlpha: Autonomous Alpha Discovery via Prompt Economy and Scalable Agentic Search
- **出处**: arXiv **2608.11250v1**（2026-08-04）。
- **主张（一句话）**: 搜索对象是 **frozen research artifacts**（假设 / 可执行表达式 / 平台证据 / rationale / review status）而非公式；三个机制: ①**verified artifact search** ②**fresh-context adversarial reviewer，带 re-execution 与 veto 权** ③**pending-aware 并行预算分配**；在 **WorldQuant BRAIN** 上达成 "SPECTACULAR-grade alphas"，Fitness 9.50 / Sharpe 3.48。
- **对 A股/本项目**: ⚠ **低，且结果疑似不可信**——Sharpe 3.48 / Fitness 9.50 是**平台内打分，不是净成本实盘**；BRAIN 的因子池与 A股结构差异极大。⛔ **不要因为"论文说有效"就建议上。** 唯一值得拿的是「**fresh-context adversarial reviewer with re-execution and veto**」这条设计——它与 MiMo 的 **Goal** 机制、CLQT 的 **audit chain** **三方指向同一个设计**。
- **第一步**: 不复现。提取「**审查者必须独立 context + 有 veto 权**」，对到本项目哨兵/闸门上问: 本项目有没有**带否决权**的独立 context 审查者？（对照: `defect_claim_gate` 满了 3 次就静默 = 有闸门但**无否决权持续性**。）

---

# 四、MiMo / 开源社区（用户点名「昨天 mimo 开源的网站」）

**那个网站找到了**: 小米 MiMo 团队官方站 `https://mimo.xiaomi.com/`（GitHub 组织 `XiaomiMiMo`）。
「知识精华」在哪（我按 stars/更新日现拉，均 2026-09-23 更新）:

| 仓库 | stars | 是什么 |
|---|---|---|
| `XiaomiMiMo/MiMo-Code` | **13,438** | MiMo Code: 「Where Models and Agents Co-Evolve」——**这就是"昨天开源"的那个**（MIT，基于 OpenCode）|
| `XiaomiMiMo/MiMo` | 2,350 | 原始 MiMo 推理模型（pretraining→posttraining 解锁推理）|
| `XiaomiMiMo/MiMo-V2-Flash` | 1,380 | **309B MoE / 15B active**，agentic 基座（详见 D1）|
| `XiaomiMiMo/awesome-mimo-agent` | 41 | **23 个 agent/编码工具的接入指南清单**（AstrBot/Cherry Studio/Claude Code/Cline/Codex/Cursor/Hermes/Kilo Code/LobeHub/OpenClaw/OpenCode/Qwen Code/TRAE/Zed/Zoo Code…）——**"知识精华"性质最接近这一条** |
| `XiaomiMiMo/MiMo-Skills` | 95 | Agent skills（目前只有 `mimo-v2-5-tts` 一个，MIT）|
| `XiaomiMiMo/uni-agent` | 8 | 训练长程 agent 的框架 |
| `XiaomiMiMo/mimoagent` | 17 | 「100 行的 AI agent」 |

## D1. MiMo-V2-Flash（模型卡现拉）
- **出处**: `https://github.com/XiaomiMiMo/MiMo-V2-Flash`（技术报告 `paper.pdf`，HF 镜像 `huggingface.co/XiaomiMiMo/MiMo-V2-Flash`）。
- **主张（一句话）**: **309B MoE / 15B active**；**Hybrid Attention**（Sliding Window : Global = **5:1**，**128-token 窗口**，配可学 **attention sink bias**）⇒ **KV cache 存储降近 6×**；**MTP**（0.33B/block）⇒ **输出速度 3×** 且加速 RL rollout；27T tokens / FP8 / 32k 原生；后训练用 **Multi-Teacher On-Policy Distillation (MOPD)** + 大规模 agentic RL。对照表: 它 **15B/309B** 打 Kimi-K2 32B/1043B、DeepSeek-V3.1 37B/671B，且 **MMLU-Pro 73.2 vs 69.2 / 58.8 / 62.1**（明显领先）。
- **对 A股/本项目**: ✅ **对"本地模型"方向最直接可试的一条**。⚠ 风险: (a) **15B active 仍远超本项目本地 3B 的算力位**（本项目蒸馏裁决: 本地 3B 72% vs flash 97%）；(b) 模型卡给的是**结果表**，**训练配方的可复现细节未核**。**真正的价值不是"换成它"，而是 MOPD 这个配方**——本项目蒸馏裁决「不做」的第①条腿（"老师在该维是常数函数"）**已过期**，重启条件已写在总账 P3（比 22/24 高出 ≥6 题 = 噪声带宽）。
- **第一步**: ⛔ 不要下载 309B。**一步 = 读它的 MOPD 章节**，判断「多教师 on-policy」能否补上裁决第②条腿（格式层上界 ≈2 题）。

## D2. MiMo Code 的 agent 架构
见 **B1**（同一份博客，同一批结论）。此处不重复。

---

# 五、本项目已引三条判据的复核结果（团队点名要我核）

| 记忆里的说法 | 我现拉的出处 | 复核结论 |
|---|---|---|
| 「Look-Ahead-Bench 点名 DeepSeek 有显著 lookahead bias」 | arXiv **2601.13770**（2026-01-20） | ✅ **成立**。摘要原话: 评了 Llama 3.1 (8B/70B) 与 **DeepSeek 3.2**，「Results reveal **significant lookahead bias in standard LLMs**, as measured with alpha decay」。⚠ 注意: 它评的是 **DeepSeek 3.2**，不是 V4.x——本项目若引，别把版本说错 |
| 「Profit Mirage: back-tested returns evaporate once the knowledge window ends」 | arXiv **2510.07920**（2025-10-09） | ✅ **成立，原话几乎一致**（"dazzling back-tested returns evaporate once the model's knowledge window ends"）|
| 「CLQT: net of costs, agents clear defensive baselines but do not cleanly beat the index」 | arXiv **2606.29771v3**（2026-06-29） | ✅ **成立，原话一致**（"Net of realistic costs, agents clear defensive baselines but do not cleanly beat the index"）。⚠ **该文已到 v3**，新增了 4 周 post-cutoff 实盘 paper trading 轨与「说一套做一套」缺口（+0.30 回测 / +0.23 实盘）|

---

# 六、未核清单（没查透的 + 卡点）

## 6.1 ⚠ **中文卖方金工：我一条正文都没读到**（六个通路全试过）

用户点名「广发等等」，要求「至少覆盖 广发/华泰/开源/招商/中信/申万/天风」。**我只拿到了可复核的标题，没读到任何一篇的正文**，所以按五要素纪律**不作为条目进正文**，只作**线索**列在此处。

**我搜过什么（复现命令）**:
```
https://weixin.sogou.com/weixin?type=2&query=<URL编码: 广发金工>     # 华泰金工 / 开源金工 因子 / 招商金工 / 申万金工 因子 / 天风金工 / 中信金工 因子
```
**前 6 次查询成功，命中的真实标题（我原样记下，未读正文）**:
- **广发金工**: 「量化精选·致远-2026 深度研究十六: **日内高频知情交易因子**:海量 Level 2 数据因子挖掘系列(七)」/「量化精选·致远-2026 深度研究十七: **StableAlpha: 更稳定的深度学习因子**」/「**AI 识图**关注银行、金融、公用事业、红利低波:A股量化择时研究报告」/「**OpenClaw 多平台部署与投研应用**」
- **申万金工**: 「因子观察第 5 期:**OpenClaw 能否实现零代码基础构建量化策略?**-23页」/「行业动量分域视角:再论行业轮动模型的因子化——因子观察第 4 期 20260226」
- **华泰金工**: 「多任务学习选股模型的改进」/「基于遗传规划的选股因子挖掘——华泰人工智能系列之二十一」/「人工智能选股之特征选择」
- **开源金工**: 「可转债的多因子方法初探」/「股东户数因子的深挖和改进」/「**大小单重定标与资金流因子改进**」/「独家量价因子的高频测试」/「开源量价因子-28: 小结·流程大纲」
- **招商金工**: 「因子模型系列(2):**市值类因子有效性剖析**」
- **中信金工**: 「价值与成长维度的多因子选股逻辑」/「多因子模型构建中的组合优化与风险预算研究」
- **天风金工**: 「基于预期业绩季度化分解的**超预期 30 组合**」/「事件驱动:潜伏业绩预增策略今年超额 11.95%」

**卡点（逐条实测）**:
1. 东方财富 `reportapi.eastmoney.com/report/list` **只覆盖 qType=1(个股)/qType=2(行业)**；`qType` = 3/4/5/6/7/8/9/10/11/12/13 **全部 `hits:0`** ⇒ **金工报告不在这个 API 里**。（我抓了 2,800 行、跨 2026-04~09，按 7 家券商 + 金工关键词过滤，**零命中**。）
2. 慧博 `hibor.com.cn/microns_18.html` = **金融工程频道**（我逐个试 `microns_14..23` 定出的），但**列表是 JS 渲染**，静态 HTML 仅 **8,762 字节**，`--raw` 里没有任何报告详情链接 ⇒ 只能拿到约 5 条标题 + 一句摘要片段（例: 「山西证券-金工因子周报:Barra 风格因子市场追踪-260921」）。
3. Sogou 微信搜索**前 6 次可用、之后被限频**（返回 36 字节）。
4. `msedge --headless=new --dump-dom` 对 hibor **返回 0 字节**（SPA 没渲染完就 dump）。
5. 发现报告 `fxbaogao.com` 需真浏览器（返回「您的浏览器已不再支持」页）；`/aisearch/report?keywords=` 同样。
6. wigolo `search` 池退化（healthy **1/5**，只剩 bing），查中文研报**返回 0 条相关**。

**⇒ 我的建议（这是判据层面的，不是抱怨）**: 这一类的**公开通路已实测封死**。要么 (a) 把目标从「读正文」**降级为「拿到标题 + 检索式」**（我上面已经给了，是可复现的）；要么 (b) 走付费源 / 项目已有的研报数据源。⛔ **不要**让下一个侦察员再从"免费网页"这条路重试一遍——我已把六条通路都跑过了。

## 6.2 其它未核
- **DSec (2609.22978) 的官方性未核**: `au:"DeepSeek-AI"` 未命中。
- **MiMo-V2-Flash 训练配方细节未核**: 模型卡只给结果表，MOPD 的可复现细节没读（技术报告 `paper.pdf` 未下载）。
- **DeepSeek Harness 的实质未核**: 文档页提到「已在 developer preview」，但 `api-docs.deepseek.com` 是 SPA，我试的 `/guides/harness`、`/harness`、`/quick_start/agent_integrations` **全部回落到同一份 45,814 字节的 Quick Start 壳**，拿不到 Harness 正文。**卡点**: 需要浏览器渲染，或 Harness 文档不在该站（在别处）。
- **AgonAlpha 的 BRAIN 结果未复现、也未交叉验证**（单篇论文自述，Sharpe 3.48 我**不信**）。
- **我没有读任何一篇 arXiv 全文**——本报告所有 arXiv 结论均来自**摘要（现拉）**。⚠ 摘要可能省略关键限制条件（尤其 QuantaAlpha 的「是否净值成本」）。

---

# 七、我认为团队判断可能有问题的地方

1. **「学完就丢了」的修法可能是无效的**。把报告写到 `docs/_recon/` 属于**产出落盘，但不属于自动召回层**。本项目记忆里已核实的两条：`work-style-lesson-must-be-global`、以及「总账 4000 行里的大结论 = 记忆库零命中 ⇒ 差点重分析一遍」。**⇒ 写到 docs/ 的文档，如果不同时进 `memory/` + MEMORY.md 一行，30 天后**仍然**是"丢了"——这正是"学完就丢"的机制本身。**建议**: 每条"要做的"条目落一个 memory 文件 + 索引一行。（⚠ 我是只读 agent，写不了 memory，**这一点必须上报给有写权的角色**。）

2. **「国外不一定适合中国市场」这个前提，被本清单部分反驳**。本清单里**最有价值的三条与市场结构无关，是纯工程/方法论**：MiMo 的 long-horizon agent 架构（B1）、CLQT 的"说一套做一套"判据（B2）、Look-Ahead-Bench 的 regime 衰减判据（B3）。⇒ 更准的判据是「**这条结论依赖市场结构吗**」，而不是「出处是不是国外」。反过来，**依赖市场结构的三条我判为不可用/低用**：AgonAlpha 的 Sharpe 3.48（平台内打分）、DSec（规模不对）、FinLake-Bench 的数据（美股）。**⇒ 建议改判据。**

3. **「四个源类别必须覆盖」里，第 2 类（中文卖方金工）的可获得性被高估了**（见 6.1）。我实跑六条通路全封死。**⇒ 建议把这一类改成"标题级 + 检索式"，或明确改用付费源**，而不是每次派一个 agent 去撞同一堵墙。

4. **本项目已有的大量"闸门/哨兵/审计"结构，可能缺的正是「独立 context + veto」**。B5(AgonAlpha) + B1(MiMo Goal) + B2(CLQT audit chain) **三条独立来源指向同一个设计**：审查者必须**独立 context**（不共享被审对象的注意力/预算，否则产生 alignment bias）、且要有**持续性否决权**。本项目实测到的 `defect_claim_gate MAX_FIRES_PER_SESSION=3`（满 3 次**全程静默**）是**这个设计的反面**——不是"有没有闸门"的问题，是"闸门会自己失效"的问题。

5. ⚠ **一条自我提醒**: 本报告所有 arXiv 结论**均来自摘要**，我没读全文。我在 ⑥ 里标了「未核」。**不要把本报告当成"已核实的结论"往下游传**——要传的话，先把 6.2 那几条清掉。
