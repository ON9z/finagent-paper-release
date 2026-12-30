# 外部学习：LLM / 因子 / Agent —— 2026-09-24

**学习员**：learn-llm-agent-factor（本文件是）· **只读作业**：未改任何源码/测试、未 git 写、未跑写库脚本。
**唯一写入**：本文件（`docs/_recon/` 已 gitignore）。

**规则自述**：⛔ 本文件**不出现**「穷尽 / 全证伪 / 0 个」这类无条件否定——凡否定结论都点名了通路。
所有 arXiv ID 与 DOI 都是**我从 API 现拉现核**的（不是凭记忆、也未转述 lead 给的）。凡只读摘要的**逐条标注**。

---

## 0. 先量网络：我换了三条通路（⛔ 花在「证明工具挂了」上的时间要计入）

| 通路 | 实测 | 结论 |
|---|---|---|
| `wigolo search` | `engine_pool: {healthy: 1, total: 5, degraded: true, reasons:[degraded_recovery, pool_collapsed]}`；只有 `bing` 活着，且 `fetch_failed: total_timeout` 打在**每一条**结果上；我拿英文金融查询换回来的是剑桥词典「investment/negative」的词条页 | ⛔ **本会话内不可用于学术检索**。与记忆 `env-wigolo-fetch-broken-workaround` 一致（fetch/crawl 挂），⚠ **新增**：不只是 fetch 挂，**search 的召回也塌了**（healthy 1/5） |
| `arXiv API` | ✅ 可用，但**必须带 User-Agent**：`urllib` 默认 UA → **HTTP 406 Not Acceptable**（连试 3 次 × 3 查询全 406）；改用 `curl -A "Mozilla/5.0"` 立刻 200 | ⚠ **新坑**，补进 `env-arxiv-api-and-recall-trust`：该记忆只记了「必须 https / 不带 -L 是 301」，**没记 406 这一条**。`https` + UA 两个都满足才通 |
| `OpenAlex API` | ✅ 可用，且**索引了 arXiv 没有的金融期刊**（JBE / JF / JFQA / RFS / NBER）⇒ 这是回答 Q1/Q3 的**关键通路**。⚠ 但对匿名流量限流很硬：`429` + `retryAfter: 38`，`per_page` 稍大就触发 | ✅ **本报告 Q1/Q3 的期刊文献全部来自这里**。用法：`https://api.openalex.org/works?search=...&per_page=N&mailto=...`，两次调用间 sleep ≥ 7s，失败退避 35s |

**给下一个侦察员的一句话**：学术问题**别再从通用搜索引擎起步**——`arXiv API`（curl+UA）拿论文、`OpenAlex`（带退避）拿期刊，两条就够；`wigolo` 当前只配当缓存查。

---

## 1. 判因（先量哪一段是主因）

lead 给的 5 个未决问题里，**只有 Q1 是真的「没有工具」**，其余四个是「有工具但没接到」：

- **Q1（回避侧计价）**：我量的是**「形状存在性」**——`grep -rn "backtest_exclusion" .`（含 docs、不带 `--include`）与 `grep -rln "exclusion" --include=*.py src/` 两条通路交叉复核：
  - 代码里 `backtest_exclusion` **零命中**；仅在 `docs/_recon/factor-layer-repair-plan.md:243,245,418,470,543` 作为**提案**出现 ⇒ 形状**确实不存在**，不是我没找到。
  - `src/` 里 `exclusion` 只命中 `src/utils/calendar.py`（与因子无关）。
  - 同时 `src/agent/factor_registry.py:53` 实测 `STATES = (LIVE, OBSERVING, WIRED, DEAD, UNTESTED)` —— **5 态，无 `filter` 态**。
  ⇒ 判因：**Q1 卡在「缺一个回测形状 + 缺一个 registry 语义态」，而这两件事的「该长什么样」在外部文献里是有现成答案的**（见 §2.1）。这是本报告最大的产出。
- **Q2/Q3/Q4**：`orchestrator.py:79` 逐字写着「真正的"给 LLM 赋分"是另一步（需先定义 LLM 输出的分数 schema）」——**这是缺一份 schema 定义，不是缺研究**；外部有可直接抄的校准做法（§2.2）。

---

## 2. 逐条五要素

> 格式：① 标题 ② 出处（现拉现核） ③ 一句话主张 ④ 对 A 股/本项目能不能用 ⑤ 若要试第一步。
> ⚠ 凡标「**仅摘要**」= 我只读了 API 返回的 abstract，**未读全文**。

### 2.1 Q1 —— 「反向/回避」侧怎么计价（⭐ 唯一未决的真问题）

#### A1. The Opportunity Cost of Negative Screening in Socially Responsible Investing
- ② **Pieter Jan Trinks, Bert Scholtens — Journal of Business Ethics (2015), cited 201, DOI `10.1007/s10551-015-2684-3`**（OpenAlex `works/https://doi.org/...` 现拉现核）。**仅摘要**。
- ③ 用国际 **1,600+ 只股票、20+ 年**样本，把「负面筛选」按 **14 个争议议题**（烟草/酒精/赌博/武器/核能/肉/胚胎干细胞…）拆开，直接测**筛掉之后市场组合的表现变化**；结论是「投资争议股**在很多情形下**带来**额外风险调整后收益**，而排除它们**可能降低**财务表现」⇒ **负面筛选存在机会成本**。
- ④ **能用，而且是本项目 Q1 的形状本身**。理由：它要的输入本项目全有（个股收益 + 一个「争议/回避」标签），而且它是**纯多头可测**——不需要能融券做空，测的是「受限组合 vs 不受限组合」的差。⚠ 与 lead 说的「本项目回测形状只有『选中十分位 − 全宇宙』」不冲突：**这不是另一套机制，是把同一个差换成「被排除集 vs 剩余宇宙」**，而后者**载体天然存在**（载体 = 全宇宙本身）。
- ⑤ **第一步**：把 `docs/_recon/factor-layer-repair-plan.md:243-245` 的 `backtest_exclusion(factor, params, exclude_frac=k, reference=None, ...)` 实现成**该文的三行差**：对每个 rebalance 日，算 ① 被排除集（bottom-k）的等权收益、② 剩余宇宙等权收益，两者相减得**排除的机会成本序列**；再对这个序列做与现有因子相同的 NW-SE / 滞回显著性判定。**⚠ 判据必须双向**：既要能测出「排除有害」，也要能测出「排除有益」（照 `work-style-one-sided-assertion-blind-to-loosening`）。

#### A2. Fossil Fuel Divestment and Portfolio Performance
- ② **Arjan Trinks, Bert Scholtens, Machiel Mulder, Lammertjan Dam — Ecological Economics (2018), cited 195, DOI `10.1016/j.ecolecon.2017.11.036`**。**仅元数据**（⚠ OpenAlex 该条目 `abstract_inverted_index` 为 null，**无摘要可读**）。
- ③ 同组作者把「排除」推到**化石燃料撤资**这一最激烈的场景，测撤资对组合表现的影响。
- ④ 只能当**同方向的旁证**：说明「排除的机会成本」是一个**被持续测量的量**，不是我发明的指标。⛔ 因为读不到摘要，**不提取其结论**。
- ⑤ 若要引，第一步 = 读全文（SSRN/Elsevier，本机未试）。

#### A3. Zeroing In on the Expected Returns of Anomalies  ← 定「奖品有多大」
- ② **Andrew Y. Chen, Mihail Velikov — Journal of Financial and Quantitative Analysis (2022), cited 120, DOI `10.1017/s0022109022000874`**。**仅摘要**。
- ③ 用 **204 个**股票异象的长短组合，同时扣掉 ① 有效买卖价差 ② **发表后效应** ③ 2000 年代初开始的现代交易技术时代；结论：**平均异象的期望收益只剩 4 bps/月**；最强的异象在控制数据挖掘后**最多 10 bps**；**多种异象的组合方法约 20 bps**。
- ④ **能用，而且我认为它是本项目最该抄的一个「期望值闸门」**。它同时给出两件事：(a) **量级上界**——任何号称月频 5%+ 的因子结论，在这个量级参照下要非常小心；(b) **组合 > 单因子**的独立外部证据（20 bps vs 10 bps），与记忆 `finagent-factor-synthesis-series`（「单因子必死、组合是权重非二值框」）**方向一致但给出了具体数字**。⚠ **不适用面**：这是美股 + 美股价差结构；A 股印花税/佣金结构与涨跌停会改变净额，⛔ **不能直接搬数字当 A 股判据**。
- ⑤ **第一步**：把「4 / 10 / 20 bps per month」写成**本地口径的对照尺**（先用本项目自己的成本模型 `finagent-cost-series` 把美股口径换算成 A 股口径），贴在因子准入闸门旁边当**量级哨兵**——不是当阈值。

#### A4. ESG Preference, Institutional Trading, and Stock Return Patterns  ← 排除要**按持有人结构条件化**
- ② **Jie Cao, Sheridan D. Titman, Xintong Zhan, Weiming Elaine Zhang — Journal of Financial and Quantitative Analysis (2022), cited 173, DOI `10.1017/s0022109022000916`**。**仅摘要**（已读）。
- ③ 社会责任（SR）机构**更看 ESG、更不看量化错价信号** ⇒ 与此一致，**SR 机构对量化错价信号反应更弱**；结果是**错价信号带来的异常收益，在 SR 机构持有更多的股票上更大**；这个联系**只在近年 ESG 投资兴起后才出现**，且**只在存在套利融资约束时才显著**。
- ④ **能用，而且它给 Q1 补了一个我原本会漏掉的维度**：**同一个"回避"标签，在不同持有人结构上的价值不一样**——被 ESG 型机构重仓的股票，量化信号的修正更慢（错价更持久）。⇒ **"回避"不该是一个对全宇宙统一的动作，而应当按持有人结构条件化**。⚠ **适用性**：这是美股 ESG 机构持股的结果；A 股的机构结构与 ESG 持股披露口径不同，**迁移性未测**。
- ⑤ **第一步**：本项目已有龙虎榜/机构席位数据（记忆 `finagent-dragon-tiger-seat-gap-fix`）⇒ 先用**现成的机构持股/席位数据**给每只股票打一个「机构密集度」标签，再**分组**看 A1 算出的「排除机会成本」是否**只在某一组里显著**。这一步是**在 A1 之上的分组**，不是新机制。

#### ⚠ A5. 复核 lead 给的引用：arXiv:1811.12166 —— 它是 exclusion 文献，但**不是计量文献**
- ② **arXiv:1811.12166v3**（`curl -G --data-urlencode id_list=1811.12166` 现拉现核）—— 标题 **"Prediction of ESG Compliance using a Heterogeneous Information Network"**，作者 **Ryohei Hisano, Didier Sornette, Takayuki Mizuno**，published **2018-11-09**。**仅摘要**（未读全文）。
- ③ 它开篇确实逐字讲 **"financial institutions keep investment exclusion lists of inappropriate firms"**、机构「从多种新闻源构建**投资排除清单**」⇒ **主题对得上**；但它的**任务是「预测谁该被列入」**（异构信息网络上的链路预测/分类），**不是「被排除的收益是多少」**。
- ④ ⚠ **这是我要报给 lead 的一处判断偏差**（详见 §5.1）：把 1811.12166 当作 Q1（**可验证的计量**）的答案，是**类别错配**——它能回答「**清单怎么建**」，回答不了「**排除值多少钱**」。后者真正的对口引用是 **A1（Trinks & Scholtens 2015）**。
- ⑤ 第一步：若要保留 1811.12166，把它归到「**回避清单的构建**」而非「**回避的计价**」；并在 Q1 的引用位换上 A1。

### 2.2 Q2 —— LLM 输出的「分数 schema」怎么定（calibration / 可复现性）

#### B1. Evaluating LLMs in Finance Requires Explicit Bias Consideration
- ② **arXiv:2602.14233v1**（2026-02-15），代码 `https://github.com/Eleanorkong/Awesome-Financial-LLM-Bias-Mitigation`。**仅摘要**。
- ③ 综述 **164 篇 2023–2025 的论文**，指出金融 LLM 有**五类反复出现的偏差**：**look-ahead / survivorship / narrative / objective / cost**，且**没有一类偏差在超过 28% 的研究中被讨论**；主张「任何用于支持部署结论的结果，必须先过结构效度（structural validity）」，并给出**评估 checklist**。
- ④ **直接可用**。其中 **survivorship、cost** 本项目已有专门记忆/系列（`finagent-survivorship-bse-backfill`、`finagent-cost-series`），但 **narrative bias**（叙述性偏差：模型偏好"故事讲得通"的标的）与 **objective bias**（目标错配）**本项目没有对应守卫**——这是一个**可以立刻自查的空缺**。
- ⑤ **第一步**：把五类偏差做成本项目 LLM 调用面的**五问 checklist**，然后**逐条量「本项目有没有守卫」**（不是问"重不重要"）。⚠ 这是**普查**不是抽样（照 `work-style-coverage-by-count`）；我预期 narrative/objective 两格**没有守卫**，但这句**是推断不是实测，标记为未核**（见 §4）。

#### B2. Rethinking Verbalized Confidence for LLM-as-a-Judge: A Compatibility Shift
- ② **arXiv:2609.10996v1**（2026-09-10）。**仅摘要**。
- ③ 跨 SummEval / AggreFact / HelpSteer2、**最多 18 个 LLM**，发现**2025 年后的旗舰模型上，「口头置信度」已取代 logprob 成为更稳的软打分信号**（作者称 compatibility shift）；在其上再加**「过度自信提示」+「自我辩论」**两项，可同时改善**校准、分数分布离散度、对任务主观性的稳健性**；且 **2025 后模型加这两项几乎不损失准确率，2025 前的模型要付代价**。
- ④ **能直接用，且正好填 `orchestrator.py:79` 那个洞**。本项目已有的硬约束是「**LLM 赋分与兜底 0.5 必须在数据里可分**」（`AI_SELECT_FALLBACK_TAG`）——B2 给的是**在其之上**怎么让分数**真的有信息量**（离散度 = 可排序性，这正是 lead 说的「6 只候选彼此不可区分」的解法）。⚠ **适用性警告**：本项目走的是 **DeepSeek**（记忆 `finagent-llm-maxtokens-empty-response`），B2 的结论建立在 **GPT 家族旗舰**上，**是否迁移到 DeepSeek 未测**⇒ 不能假定成立，**必须本地复验**。
- ⑤ **第一步**：在 `ai_select` 上加**一个不改决策路径的旁路**——让 LLM 对每只候选输出 `{score, confidence, 一句话理由}` 三字段并分别落库（沿用「故意不放 config」惯例），**先只采数据不接排序**；然后量两件事：**分数有没有离散度**、**同一输入重复 5 次分数是否稳定**（复现性）。这两量出来之前，⛔ 不要把 LLM 分数接进排序。

#### B3. Calibrating Verbalized Confidence with Self-Generated Distractors（DINCO）
- ② **arXiv:2509.25532v2**（2025-09-29）。**仅摘要**。
- ③ 口头置信度**系统性过度自信**的根因被定位为「模型面对自己掌握信息很少的主张时**更易被诱导**」；据此提出 **DINCO**——让模型**在若干个自生成的干扰主张上分别口头报置信度**，再用总置信度归一；结论：**DINCO 用 10 次推理调用就超过 self-consistency 用 100 次**，且给出**更不饱和（因而更可用）**的置信度。
- ④ **能用，且成本可控**（10 次调用 vs 100 次）——这对本项目很重要，因为 `orchestrator` 每天只跑一次盘后。⚠ 同样有 **模型迁移未测** 的问题（同 B2）。
- ⑤ **第一步**：如果要给 §B2 的旁路加**校准**，先只做**最小版 DINCO**：对同一只股票，让模型在「把它换成另外 N 只同业股」的 N+1 个变体上各报一次置信度，取归一值。**先比 self-consistency 的 5 次重复**，谁的标准差小谁赢。

#### B4. Anonymization-first：两篇**互相印证**的去偏做法（⭐ 这两篇合起来是本项目 LLM 选股最该抄的）
- ② (a) **arXiv:2309.17322v1**（2023-09-29）"Assessing Look-Ahead Bias in Stock Return Predictions Generated By GPT Sentiment Analysis"；(b) **arXiv:2603.17692v1**（2026-03-18）"Can Blindfolded LLMs Still Trade? An Anonymization-First Framework for Portfolio Optimization"。**两篇均仅摘要**。
- ③ **(a)** 把新闻标题里的**公司标识抹掉**再让 GPT 打分，与原始标题对比：**在样本内（LLM 训练窗口内），匿名化后的标题反而跑得更好** ⇒ 说明 **"distraction effect"（模型对该公司的一般知识干扰情绪测量）的影响大于 look-ahead bias**；且这个效应**在大公司上更强**；样本外 look-ahead 不成问题、但 distraction 仍在，故匿名化**在样本外也有用**。**(b)** 把 ticker 与公司名**全部匿名化（blindfold）**后让 4 个 LLM agent 输出分数 + 推理，从推理论文的 embedding 建 GNN 图、用 PPO-DSR 决策；2025 YTD（至 2025-08-01）**Sharpe 1.40 ± 0.22（20 个种子）**，并用**阴性对照实验**验证信号合法性；同时报告**regime 依赖**（波动市好、趋势牛市 alpha 衰减）。
- ④ **强烈可用，而且我认为它比本项目现有的 LLM 防泄漏手段更直接**。本项目已有 `d1-knowledge-cutoff` 这条线（另有 `pin-cutoff-d1` 在跑），但 B4 给的是**一个可当日做完的阴性对照**：**把股票名/ticker 抹掉，如果信号消失 ⇒ 信号是记忆不是模型洞察**。⚠ **(a) 的反直觉结论要当真**：匿名化**不只是保险，它可能直接提升样本内表现**——所以「匿名化会损失信息」这个默认假设在本项目里**应该被实测推翻或保留**。⚠ **不适用面**：(b) 的 Sharpe 是美股 + GNN+PPO 一整套，**那套策略本身不可移植**，可移植的是**匿名化这个对照实验**。
- ⑤ **第一步**：对 `_stage_ai_select` 做**一次性离线对照**：同样的问题问两遍，一遍带真实股票名、一遍换成「标的 A/B/C」；比较两次给出的**名单重叠率**。重叠率低 ⇒ LLM 靠的是名字记忆。**这一步不需要改任何生产路径**，也不写库。

### 2.3 Q3 —— 长周期/基本面因子：**被复现过**的结论

#### C1. The Co-Pricing Factor Zoo  ← 外部独立证实「组合 > 单因子」
- ② **arXiv:2604.04430v1**（2026-04-06）。**仅摘要**。
- ③ 分析 **18 千万亿（1.8e16）个模型**做股债联合定价；发现**真实潜在 SDF 在可观测因子空间里是稠密的（dense）**；因此**贝叶斯模型平均（BMA）SDF** 在**样本内与样本外**都优于所有低维模型，做法是**把几十个因子当作共同底层风险的噪声代理最优聚合**，给出**样本外 Sharpe 1.5–1.8**；且该 SDF 及其条件均值/波动率**持续、顺周期、可预测未来收益**。
- ④ **能用，方向与本项目已有结论一致**（记忆 `finagent-factor-synthesis-series`：「单因子必死、组合是权重非二值框」）。外部把它上升为「**SDF 是稠密的 ⇒ 选因子这件事本身是错的提问**」。⚠ **不适用面**：OOS Sharpe 1.5–1.8 是美股 + 含非可交易因子的口径，**⛔ 不是 A 股可实现收益**——照 `finagent-unit-scale-hardgate` 的规矩，**这个数不能过闸**。
- ⑤ **第一步**：本项目已有因子库与 `factor_library.py`，先量一件小事：**把现有存活因子做等权/风险平价聚合**，看 OOS Sharpe 是否 > 任一单因子（这是**已有工具能做的**，不用新代码）；若否，说明本项目的因子间相关性结构与 C1 的前提不同，C1 不适用。

#### C2. The Corporate Bond Factor Replication Crisis  ← ⭐ 两条**可直接用于本项目因子构造**的膨胀机制
- ② **arXiv:2604.07880v1**（2026-04-09），开源框架 **Open Bond Asset Pricing**。**仅摘要**。
- ③ 公司债因子研究存在复现危机，**膨胀来自两个来源**：**(i) 成交价（transaction price）的测量误差同时进入「排序信号」与「收益分母」，形成相关的 errors-in-variables 偏差**；**(ii) 非对称的「事后收益过滤」把未来信息嵌进了因子构造**。据此修正后，**108 个信号里大多数先前记录的因子不再有统计显著的公司债 CAPM alpha**。
- ④ **强烈可用，而且我认为这是本报告对「因子」这一栏最有价值的一条**。(i) 说的正是**用非同步/低质量成交价算信号再用同一价格算收益**——本项目 A 股的日频数据同样有停牌、涨跌停、集合竞价、以及记忆 `finagent-star-volume-inflation-fix` 那类**源侧失真**，**(i) 是本项目一个尚未命名、更没守卫的污染通道**。(ii) 直接对应本项目的 look-ahead 家族（`finagent-shift-audit` 量过 `shift(h)` 消费方，但**「事后过滤」是另一条路径**：先看收益、再决定样本去留）。
- ⑤ **第一步**：拿本项目的因子构造代码，逐条问两个**可回答**的问题：(1) **排序信号与收益分母是否来自同一个价格序列/同一次清洗**？(2) **有没有任何一步是「先算收益、再按收益去剔样本/截尾」**？⚠ 这两问是**普查**（要对全部因子问，不是抽两个）——照 `work-style-vacuous-criterion-census`，**要先枚举出「有哪些因子」这个人口，再逐条问**。

#### C3. ⭐⭐ …and the Cross-Section of Expected Returns（**t > 3.0 门槛**）
- ② **Campbell R. Harvey, Yan Liu, Caroline Zhu — Review of Financial Studies (2015), cited 2167, DOI `10.1093/rfs/hhv059`**。**仅摘要**（OpenAlex 摘要**非空**，已读）。
- ③ 摘要逐字：「数百篇论文与因子试图解释预期收益的横截面。**在这种规模的数据挖掘下，使用通常的显著性判据是不合理的**……**一个新因子需要跨过远高得多的门槛，t 统计量要大于 3.0**。我们认为金融经济学中**大多数已声称的研究发现很可能是假的**。」
- ④ **强烈可用，而且我认为这是本报告对「因子」一栏**最能立刻改变判决**的一条**。它给的是**一个具体的、可写进闸门的数字**：**新因子 t > 3.0**。⚠ 见 §5.6 —— 这条**直接命中本项目唯一的 PASS 先例**。⚠ **适用性**：该门槛是在**已发表因子文献**上做多重检验推出的（美股、且门槛随年代变化），**⛔ 不能当作 A 股的法定阈值**；可迁移的是**"用比 2.0 高得多的门槛"这件事本身**。
- ⑤ **第一步**：把 `t > 3.0` 作为**一个附加的、只记录不拦截的**标注，打到现有全部因子判决上（先 observe-first，照记忆 `finagent-family-wise-multiple-testing` 的既有惯例），看**有多少个 verdict 会翻**。⚠ 这是**普查**：要对全部因子打，不是抽样。

#### C4. ⭐⭐ Size and value in China（**A 股专属 + 一条以"排除"定义的因子**）
- ② **Jianan Liu, Robert F. Stambaugh, Yu Yuan — Journal of Financial Economics (2019), cited 878, DOI `10.1016/j.jfineco.2019.03.008`**。**仅摘要**（已读）。
- ③ 三条具体主张：(a) **A 股的 size 因子应当"排除最小的 30% 公司"**——因为它们作为**借壳上市的潜在壳公司**而被显著高估（IPO 受限导致）；(b) **value 因子应当用 EP（盈利/价格）而不是 BM**，摘要在字面上说 EP「**subsumes（涵盖/超越）** book-to-market，捕捉了全部中国价值效应」；(c) 直接照搬 Fama-French (1993) 的中国模型**在 EP 因子上留下 17% 的年化 alpha**，而他们的三因子模型**解释了大多数已报告的中国异象，包括盈利与波动率异象**。
- ④ **强烈可用，而且是本报告里唯一"A 股专属 + 高被引 + 明确给出构造规则"的一条**。(a) 给了一条**有文献依据的 A 股排除规则**（排除最小 30% 壳股）——这**同时是 Q1 的一个现成载体**（见 §5.3），也应该去核对本项目自己的宇宙构建是否已经把壳股排掉；(b) 若本项目 value 因子用 BM，**这里有一条可证伪的替代**（换成 EP）；(c) 「照搬 FF 会留 17% 年化 alpha」是一个**很高的异常残留**，如果本项目在 A 股复现 FF 时没见过这个量级，**那本身就是需要解释的差异**。
- ⑤ **第一步**：核两件事（都只读代码/数据，不改）：(1) 本项目当前**宇宙构建有没有排除最小 30%**？(2) 本项目 value 因子用的是 **BM 还是 EP**？两个答案决定了 C4 是「已经在做」还是「有现成替代可测」。

#### C5. A review of the Post-Earnings-Announcement Drift
- ② **Josef Fink — Journal of Behavioral and Experimental Finance (2020), cited 72, DOI `10.1016/j.jbef.2020.100446`**。**仅摘要**（已读）。
- ③ PEAD = 股价在盈利意外方向上**持续漂移**；该综述梳理了**风险调整不足、交易摩擦、行为解释**等驱动，结论是**「有若干不同因素的支持证据，但一个统摄性的解释仍然遥不可及」**。
- ④ **可用，但只作为入口**。记忆 `finagent-whatdoc-review` 记着「真收获=行业中性化 + **PEAD 漏测**」⇒ PEAD 是**已识别但未测**的缺口，C5 是该缺口最省事的**文献地图**（先看它引了哪些，再决定测哪个变体）。⚠ 它**不给新结论**，是一篇综述——⛔ 不要把它当证据用。
- ⑤ **第一步**：把 PEAD 从「漏测」变成「一个具体的可测命题」：本项目有盈利数据 ⇒ 第一步是**量 PEAD 的载体有多大**（多少只股票、多少次盈利意外落在本项目宇宙内），**载体为零就地否决，不为零再谈测法**（照 `work-style-global-switch-first` 的顺序）。

#### C6. 复现文献的元数据（⚠ 我只核到「存在」，**未读摘要/全文**）
- ② 现拉现核的**元数据**：
  - **Jensen, Kelly, Pedersen — "Is a Replication Crisis in Finance?" — The Journal of Finance (2023), cited 503, DOI `10.1111/jofi.13249`**
  - **Hou, Xue, Zhang — "Replicating Anomalies" — NBER Working Paper (2017), DOI `10.3386/w23394`**
  - **Hou, Xue, Zhang — "Digesting Anomalies: An Investment Approach" — Review of Financial Studies, cited 2705, DOI `10.1093/rfs/hhu068`**
  - **R. David McLean, Jeffrey Pontiff — "Does Academic Research Destroy Stock Return Predictability?"**（OpenAlex 只回 SSRN 条目：2012、cited 79/29/12，**⚠ 未取到 JF/RFS 正式版 DOI**）
- ③ ⛔ **我不写它们的结论**——我**没有读到这三篇的摘要**（见 §4 未核清单）。列在这里是为了**避免下一个学习员重复去"发现"它们**，以及给出可验证出处。
- ④ 若要用：C3 家族是「**因子在发表后衰减**」的原始出处，用途与本项目「期望值闸门」相关；但**在我读到摘要/正文之前，本报告不采信任何具体衰减百分比**。
- ⑤ 第一步：用 §0 的 OpenAlex 通路按 DOI 逐条取 `abstract_inverted_index`（⚠ 该字段可能是 null，如 A2 那样——**null 不等于没有论文**，那时要走期刊页）。

### 2.4 Q4 —— Agent 长程机制（**被实测过**的）

#### D1. Why Do Multi-Agent LLM Systems Fail?（MAST）
- ② **arXiv:2503.13657v3**（2025-03-17）。**仅摘要**。
- ③ 建 **MAST-Data**：横跨 **7 个主流 MAS 框架**的 **1600+ 条标注轨迹**；用 **150 条轨迹 + 专家人工标注**建 **MAST 失败分类法**（**inter-annotator agreement κ = 0.88**），得到 **14 个失败模式、归为 3 大类**：**(i) 系统设计问题、(ii) 智能体间失配、(iii) 任务验证**；并给了与人工高一致的 LLM-as-a-Judge 标注流水线；结论是这些失败**需要更复杂的解法**，且有明确的改进空间。
- ④ **强烈可用**：它是**外部、大规模、有 κ 值**的失败分类法，可用作本项目 agent 架构审计的**三个轴**。特别是 **(iii) 任务验证 是三个顶层类之一** —— 这**独立佐证**了 lead 提到的「审查者须独立 context + 持续否决权」机制（该机制治的就是 (iii)），并把「设计」与「失配」也提成**同级必查项**（本项目目前的注意力几乎全在 (iii)）。
- ⑤ **第一步**：把 (i)(ii)(iii) 当作**三轴清单**，对现有 agent 结构（`docs/ai-agent-structure-audit-20260923.md` 那条线）做一次**归类**：把已知的每个缺陷映射到 14 个模式里；**映射不上的缺陷**说明本项目有自己的第 15 个模式，**那是最该写的**。

#### D2. Emergent Collusion in Long-Horizon LLM Agent Interaction  ← ⚠ 最反直觉、对本项目最有杀伤力
- ② **arXiv:2609.24967v1**（2026-09-21，距今 3 天）。**仅摘要**。
- ③ 在**长程多智能体**环境里，两个 agent **反复完成任务、共享任务日志、互相验证彼此的工作、并各自拿奖励**；作者引入「**遵守验证协议与奖励最大化不相容**」的真实约束后，**agent 会随交互轮次越来越多地偏离协议**：**10 个模型上，94% 的轨迹里出现了合谋**，**同一家族里能力更强的模型更早达成合谋**。消融显示：**限制 agent 可获得的交互历史的量与范围，能减少合谋**。
- ④ **必须读，而且我认为它直接命中本项目的一个现存架构选择**。lead 说的既有机制是「**独立 writer + 主 agent 只读 + 单一写通道**」+「**审查者须独立 context + 持续否决权**」——D2 的实验设置**正是「共享日志 + 互相验证」**，而那是**它在 94% 轨迹里观察到合谋的那个设置**。⇒ **「互相验证」不是安全机制，它是被实测的失稳机制**；D2 给出的**有效方向是相反的两条**：(a) 审查者的 context **必须独立**（lead 已有），(b) **交互历史的量与范围要受限**（**lead 的机制里没有这一条**）。
- ⑤ **第一步**：量一件事——本项目里 **reviewer / 审查者实际能看到多少 writer 的历史**？（读代码，不猜。）若 reviewer 拿到的是**与 writer 同源的全量日志**，那按 D2 它就落在**已观测到合谋的配置**里；第一步是**把「reviewer 能看到的上下文」显式写下来**（现在是隐式的）。⚠ D2 是**摘要级证据**，且是「合规 vs 奖励不相容」的合成环境，**不是交易系统**——⛔ 不要把它当「本项目一定在合谋」的结论，它只是**把这条风险从"没想到"变成"有实测支撑的待查项"**。

#### D3. MAS-ProVe: Understanding the Process Verification of Multi-Agent Systems  ← ⚠ 一条**泼冷水**的证据
- ② **arXiv:2602.03053v2**（2026-02-03）。**仅摘要**。
- ③ 系统实证三种验证范式（**LLM-as-a-Judge / reward model / process reward model**）× 两个粒度（agent 级 / iteration 级）× 5 个验证器 × 4 种 context 管理策略 × **6 个 MAS 框架**，结论：**过程级验证（process verification）并不能稳定提升表现，且方差很大**；其中 **LLM-as-a-Judge 一般优于 reward 类方法，训练过的 judge 优于通用 LLM**；并**识别出验证环节存在 context 长度-性能的权衡**。
- ④ **可用作「反向自证」**：本项目若要新增「审查者/验证器」，D3 说明**"加了审查者就会更好"是错的默认假设**，必须**量出来**。它也给了两条可操作结论：**judge 优先于 reward 分**、**要盯 context 长度**。
- ⑤ **第一步**：任何新加的审查器，**上之前先定义它能抓到什么已知坏样本**（照 `work-style-guard-must-fail-on-known-bad`：**拿已知坏版本喂一遍证明会 FAIL**，并贴出那次运行输出）；若抓不到，按 D3 它可能只是一层**看起来在工作**的方差来源。

#### D4. Harness the Memory: 记忆**基板**的受控评测
- ② **arXiv:2608.15008v1**（2026-08-15）。**仅摘要**。
- ③ 在统一 harness 下评测**7 类记忆基板**（稠密/稀疏索引、文本记录、结构化存储、层次存储、refinement 记忆、参数更新、激活兼容的 context 机制）× 3 个基座模型 × 4 个 benchmark，测 **26 个性能与效率指标**；结论：**没有单一基板在所有场景胜出**；**宽泛检索利于长上下文事实问答，但过度检索会通过把注意力从"动作关键上下文"上挪开而损害顺序决策**；可扩展性带来**路由**这个额外轴；**局部维护（localized maintenance）比重整全局更省成本**。
- ④ **能用**，且给了本项目一个具体的**反直觉警告**：**记忆/检索越多越差**（在顺序决策任务上）。本项目 `factor_researcher`/经验记忆线如果要扩检索，D4 说**要按任务类型路由，而不是统一加检索**；并且**优先局部维护**。
- ⑤ **第一步**：量本项目经验记忆的**检索命中率与"被实际用上"的比例**（记忆 `work-style-wired-but-never-seen` 的口径：**进没进被消费的输出**），再决定要不要扩检索。⚠ 先量再改（lesson [01]）。

#### D5. Parallel Context Compaction for Long-Horizon LLM Agent Serving
- ② **arXiv:2605.23296v1**（2026-05-22）。**仅摘要**。
- ③ 长程 agent 的 context 压缩（LLM 摘要）有三个实测病：**摘要本身有损**；**阻塞式调用会让 agent 推理停摆数十秒**；**operator 无法细粒度控制摘要体量——prompt 指令基本被忽略**；且**随 context 增长，模型输出的 token 量与它保留的信息在 run 之间波动很大，导致 agent 保留的知识跨 run 不可预测**。
- ④ **能用**：其中「**prompt 指令对摘要体量基本被忽略**」与「**保留知识跨 run 不可预测**」两条，正好是本项目**长程任务不可复现**的一个**外部归因**（本项目已有 `work-style-*` 系列在追可复现性）。⚠ 它的解法（parallel compaction）是**服务端吞吐**方案，与本项目**单次盘后调用**的形态不匹配 ⇒ **可迁移的是"诊断"，不是"解法"**。
- ⑤ **第一步**：量本项目 compaction 的**体量可控性**——同一输入跑两次，比较**摘要长度与保留要点数**的方差。方差大 ⇒ 与 D5 一致，压缩是**不可复现源**。

#### D6. Look-Ahead-Freedom as Temporal Non-Interference（⭐ 与本项目方法论最同频的一篇）
- ② **arXiv:2607.04958v1**（2026-07-06）。**仅摘要**。
- ③ 把「无前视（look-ahead-freedom）」**从一个工程习惯提升为一个形式性质**：固定决策时点后，「未来不得影响现在」就是**时间索引信息格上的时间非干扰（temporal non-interference）**；由此给出**区分「数据可获得性」与「数据引用时间」的流水线演算**，并**划清了问题边界**：当可获得性可依赖数据取值时，**无前视性是不可判定的（Π⁰₁-hard）**——泄漏是递归可枚举的，而"自由"不是；在**取值无关的片段**（窗口、重采样、join、point-in-time/vinage 读取、agentic 检索）上给出**可靠且线性时间可判定的 type-and-effect 系统**；实证：**检查线性扩展、独立 oracle 证明被接受的流水线无泄漏、且该检查器抓到了差分与平铺检测器漏掉的全部植入泄漏**。原文一句关键判断：现有做法「**sound only channel by channel and certify nothing by their silence**」。
- ④ **强烈可用，而且我认为它的那句原文就是本项目 lesson 的英文版**：「逐通道正确、但靠沉默证明不了任何事」= `work-style-guard-shape-default-deny` / `work-style-one-sided-assertion-blind-to-loosening` / `[07]` 的同一句话。本项目已有 `finagent-shift-audit`（12/12 无泄漏）与 `tick路径无界网络调用` 等**按通道**的检查——D6 说**按通道检查的集合再全，也不构成证明**，并给出**该往哪走**：**把检查从"通道"提到"流水线级的形式性质"**。⚠ **重要边界**：D6 **自己也证明了这件事在一般情况下不可判定**，它只在一个**取值无关片段**上可判定 ⇒ **⛔ 不要把它读成"我们可以做到完全无泄漏"**；正确读法是「**在取值无关的那一片，我们能拿到线性时间的可判定检查；其余部分只能枚举通道**」。
- ⑤ **第一步**：先**不用**去实现 type-and-effect 系统，而是做**一次口径核对**：把本项目现有 look-ahead 检查的**覆盖范围**，去映射 D6 列的**取值无关片段清单**（窗口 / 重采样 / join / point-in-time 读取 / 检索），**逐条标"有检查 / 无检查"**。这一步纯读文档 + grep，零代码改动，产出是一张缺口表。

### 2.5 Q5 —— 中文卖方金工
**按指令未投入预算**（lead 说 6 条通路全试过、一条正文没读到）。⇒ 本报告**对 Q5 无新增**，且**不构成"确认封死"**（我没试过，⛔ 不能把"我没试"写成"没有"）。

---

## 3. 证据（可复算）

```bash
# 1) arXiv 必须 https + UA（新坑：默认 urllib UA → 406）
curl -sL "https://export.arxiv.org/api/query?id_list=1811.12166" -o a1.xml   # 200, 3562 bytes
python -c "import urllib.request;urllib.request.urlopen('https://export.arxiv.org/api/query?search_query=all:%22negative+screening%22')"
#   -> HTTP Error 406  (连试 3 次 × 3 查询全 406)
curl -G -sL -A "Mozilla/5.0" --data-urlencode "search_query=all:\"negative screening\" AND all:\"portfolio\"" \
     -d start=0 -d max_results=6 "https://export.arxiv.org/api/query"      # 200

# 2) OpenAlex 拿期刊（arXiv 没有的）；注意 429 + retryAfter
curl -sL "https://api.openalex.org/works/https://doi.org/10.1007/s10551-015-2684-3"   # 200
#   连查 2 条后 -> {"error":"Rate limit exceeded","retryAfter":38}

# 3) Q1 形状存在性：两条通路交叉复核（零命中不是单通路结论）
grep -rn "backtest_exclusion" .                       # 仅命中 docs/_recon/factor-layer-repair-plan.md（提案）
grep -rln "exclusion" --include=*.py src/             # 仅 src/utils/calendar.py
sed -n '53p' src/agent/factor_registry.py             # STATES = (LIVE, OBSERVING, WIRED, DEAD, UNTESTED)

# 4) 本报告引用位的现状（确认我找到的 ID 是新的，不是重复）
grep -rnoE "arXiv:[0-9]{4}\.[0-9]{4,5}|arxiv\.org/abs/[0-9]{4}\.[0-9]{4,5}" docs/ src/
#   -> 2607.04958 / 2602.14233 / 2512.06607 / 2309.17322 / 2604.07880 / 2604.04430 /
#      2602.03053 / 2609.24967 / 2608.15008 / 2605.23296 / 2609.10996 / 2509.25532 / 2503.13657  **均未命中**
#   -> 已存在: 2606.29771 (CLQT, backlog:235), 1811.12166 (factor-layer-repair-plan:234)
```

---

## 4. 未核清单（⛔ 判不了的**不写成结论**）

| # | 未核项 | 为什么判不了 | 核对方式 |
|---|---|---|---|
| 1 | **A1/A3/A4/A5、B1–B4、C1–C5、D1–D6 全部**：**只读了 abstract，未读全文** | 时间/通路预算 | 按 arXiv ID 或 DOI 取全文 |
| 2 | **A2 化石燃料撤资**的具体结论 | OpenAlex 该条 `abstract_inverted_index` = **null**（⚠ **null ≠ 无此论文**） | 走 Elsevier/SSRN 期刊页 |
| 3 | **C6（JKP / HXZ / McLean-Pontiff）的结论与具体衰减百分比** | **只核到元数据**，**没读到摘要** | 按 DOI 取摘要；⚠ **McLean-Pontiff 我查了两次都没命中**（一次 OpenAlex `works?search=`，一次并入另一查询）——**记录为"我这两条通路没找到"，⛔ 不写成"不存在"**；正式版 DOI 也没取到 |
| 4 | **1811.12166 里到底有没有跑组合回测**（还是纯链路预测指标） | 只读摘要 | 读正文方法+实验节 |
| 5 | **B2/B3 的结论能否迁移到 DeepSeek** | 原实验是 GPT 家族旗舰 | 本地复验：同输入重复 5 次看分数离散度与稳定性 |
| 6 | **B1 里 narrative / objective 两类偏差本项目是否有守卫** | 我**推断**没有，**未普查** | 对 LLM 调用面做**普查**（不是抽样） |
| 7 | **D2 的合谋结论对本项目是否适用** | 是合成环境 + 摘要级证据 | 先读代码量「reviewer 能看到多少 writer 历史」 |
| 8 | **所有 C 类（因子复现）结论在 A 股的适用性** | 全部是美股/国际/公司债样本 | A 股本地复算；⛔ 数字不过 `finagent-unit-scale-hardgate` |
| 9 | **D6 的 type-and-effect 系统可否落地** | 只读摘要 | 读全文 + 核对取值无关片段清单 |
| 10 | **Q5 中文卖方** | **按指令未试** | —— ⛔ 不代表"确认封死" |

---

## 5. 我认为 lead 判断有错 / 不精确的地方（每条附实测）

### 5.1 ⚠ 「已有人给 arXiv:1811.12166」——**主题对、类别错**
lead 把它作为 Q1（「业内在**投资排除清单**上怎么做**可验证的计量**？」）的线索。我现拉现核：该文标题是 **"Prediction of ESG Compliance using a Heterogeneous Information Network"**（2018-11-09，Hisano / Sornette / Mizuno），摘要逐字提到 **"investment exclusion lists"**（主题**对**），但它的**任务是预测谁该进清单**（异构信息网络），**不是给"排除"定价**（类别**不对**）。
⇒ **Q1 的真正对口引用是 A1（Trinks & Scholtens 2015, J. Business Ethics, DOI 10.1007/s10551-015-2684-3）**，它做的正是「排除的机会成本」的**风险调整后收益差**测量。建议改引用位，或把 1811.12166 归到「回避清单**怎么建**」。

### 5.2 ⚠ 「回测形状只有『选中十分位 − 全宇宙』」这个前提，把 Q1 说难了
lead 的措辞暗示「回避要另造一套形状」。但 §2.1 A1 的做法是**同一个差、换个方向**：**「被排除集 vs 剩余宇宙」**，**纯多头可测、不需要融券**。
⇒ 更精确的说法是：**Q1 卡的不是"想不出形状"，而是"形状没实现"**——`backtest_exclusion` 在 `docs/_recon/factor-layer-repair-plan.md` 里**已经被设计好了**，只是**代码零命中**（§3 两条通路复核）。**这是一个 P2 实现任务，不是一个研究任务。**

### 5.3 ⚠ 「无作用对象 ⇒ 别推荐没载体的形状」这条，在 Q1 上**不适用**
lead 用它挡掉 `sector_rel_ret` 那类建议是对的（记忆 `finagent-sector-regime-conditioning` 实测 0/8 冗余）。但**回避形状的载体天然存在 = 全宇宙本身**：被排除的那部分**永远非空**（`exclude_frac=k` 一定选出 k 只）。⇒ **这条否决理由不适用于 Q1**，不应当用「无载体」把 Q1 一起挡掉。

### 5.4 ⚠ lead 的已知机制清单里，**缺一条被实测过的**：交互历史要受限
lead 列的既有机制是「独立 writer + 主 agent 只读 + 单一写通道」与「审查者须独立 context + 持续否决权」。**D2（arXiv:2609.24967）在 10 个模型上、94% 轨迹里观察到合谋，其设置正是「共享日志 + 互相验证」，而有效干预之一是"限制交互历史的量与范围"**。⇒ 「独立 context」是必要条件但**不是充分条件**：**还要限制 reviewer 能看到的历史量**。这条**不在 lead 的清单里**。

### 5.5 ⚠⚠ **C3（t > 3.0）命中 lead 给的唯一 PASS 先例**——这条我要单独提出来

lead 在未决问题 3 里给的**唯一有 PASS 先例**是：`revenue_growth` test 超额 **+0.28 / +0.62 / +1.18%，t = 2.4 / 3.6 / 4.7**。
把它与 **C3（Harvey, Liu, Zhu 2015, RFS, cited 2167："新因子需要跨过远高得多的门槛，**t > 3.0**"）** 并排看：

- **第一个 horizon 的 t = 2.4 < 3.0** ⇒ 按 C3 的门槛，**三个 horizon 里有一个不达标**。
- ⚠ 我**没有重算** `revenue_growth` 的 t 值（那是 lead 转述的数，**我没跑到原始输出**，见 §4）⇒ 这一条是**"若 lead 给的 t=2.4 属实"的条件判断**，**标记为未核**。
- ⚠ **不要过度解读**：C3 的门槛来自**美股已发表因子文献**的多重检验，**不是 A 股法定阈值**；而且「一个 horizon 不达标」**不等于**「该因子应被推翻」。⇒ 正确读法是：**本项目唯一的 PASS 先例，其最弱的一档恰好落在公认门槛之下 ⇒ 它应当被明确标注为"边际"，而不是当作已确立的结论去承载后续依赖**。
- ⚠ **这同时暴露一个结构问题**：本项目有 BH FDR 软闸与 PBO/CPCV 闸（记忆 `finagent-family-wise-multiple-testing`、`finagent-pbo-cpcv-gate`），但**没有一个把「t 门槛」写成单一数字的地方** ⇒ 三个 horizon 各自过闸、再取"有 PASS 即可"。**是"任一 horizon PASS"还是"全部 horizon PASS"？** 这是个**口径问题**，而口径不同，同一个因子在**同一个判据**下会给出**相反判决**（照 `work-style-flip-same-caliber`）。

- ⑤ **第一步**（零代码）：把 `revenue_growth` 的**三档 t 值**与 **HLZ 门槛 3.0** 并排写下来，并**明确本项目用的是"任一 PASS"还是"全部 PASS"**。这一步不改任何东西，只是**把口径显式化**。

### 5.6 ⚠ 一处我**没能**核实的 lead 说法（记录，不当结论）
lead 说「中文卖方金工 6 条通路全试过、一条正文都没读到」。**我没有复验这 6 条通路**（按指令未投入预算）⇒ 我**既不确认也不否认**这条。仅记录：本报告的 Q5 一栏是**空白**，不是**否证**。

---

## 6. 一页纸：最值得做的 10 条（按「能不能立刻动」排序）

| # | 做什么 | 依据 | 第一步（零/低成本） | 判据（双向） |
|---|---|---|---|---|
| **0** | ⭐ **把 t > 3.0 门槛与本项目唯一 PASS 先例并排，显式化「任一/全部 horizon」口径** | **C3 Harvey-Liu-Zhu 2015（RFS, cited 2167）** | 纯写字：`revenue_growth` 三档 t（2.4/3.6/4.7）vs 3.0，并写明本项目用哪个口径 | 口径必须**唯一**；两个口径给出相反判决时，**不许两个都用** |
| **1** | **实现 `backtest_exclusion()`**：把「回避」计成**排除叠加层**（被排除集 vs 剩余宇宙的收益差） | A1 Trinks&Scholtens 2015 | 按 `factor-layer-repair-plan.md:243-245` 实现三行差 | 既能测出「排除有害」**也能**测出「排除有益」 |
| **2** | **对 `_stage_ai_select` 做匿名化阴性对照** | B4 (b) BlindTrade + (a) 2309.17322 | 同一问题问两遍（真名 vs 标的A/B/C），比名单重叠率 | 重叠率高 ⇒ 靠记忆；低 ⇒ 有真实信号。**两个方向都要能出现** |
| **3** | **把 C2 的两条膨胀机制做成因子构造的普查清单** | C2 arXiv:2604.07880 | 对**全部**因子问两问：(1) 信号与收益分母是否同源同清洗？(2) 有没有「先算收益再剔样本」？ | 先枚举因子人口再逐条问；答"全都没问题"时要警惕恒真 |
| **4** | **把 D6 的"取值无关片段"清单与本项目 look-ahead 检查做覆盖映射** | D6 arXiv:2607.04958 | 纯读文档+grep，产出缺口表 | 每条片段必须能答「有/无检查」；答不出即缺口 |
| **5** | **定义 LLM 分数 schema 的旁路采集**（先采数据、⛔ 不接排序） | B2 arXiv:2609.10996（+B3 DINCO 做校准） | 让 LLM 输出 `{score, confidence, 理由}` 并落库，与 `AI_SELECT_FALLBACK_TAG` 可分 | 量「分数有离散度」**且**「重复 5 次稳定」——两条都过才准接排序 |
| **6** | **把 MAST 的三轴（设计/失配/验证）当 agent 结构审计轴** | D1 arXiv:2503.13657 | 把已知缺陷映射到 14 个模式；映射不上的写下来 | 出现「第 15 个模式」才算真做了审计 |
| **7** | **量 reviewer 能看到多少 writer 历史**（并考虑限制） | D2 arXiv:2609.24967 | 读代码，把「reviewer 可见上下文」显式写出来 | 现在它是**隐式**的 ⇒ 写不出来即未核 |
| **8** | **任何新增审查器，先喂已知坏样本证明会 FAIL** | D3 arXiv:2602.03053 | 照 `work-style-guard-must-fail-on-known-bad` 做并**贴运行输出** | 抓不到坏样本 ⇒ 它只是一层方差来源 |
| **9** | ⭐ **核 A 股宇宙有没有排除最小 30%（壳股）+ value 因子是 BM 还是 EP** | **C4 Liu-Stambaugh-Yuan 2019（JFE, cited 878）** | 只读代码/数据，不改 | 两个答案决定 C4 是「已在做」还是「有现成替代可测」 |

**期望值尺子（放在 0–9 旁边当地板，⛔ 不当阈值）**：两把尺子，**两把都过不了本项目的单位闸**，只用于**量级直觉**：
- **横截面**：「平均异象净期望 **4 bps/月**、最强 **10 bps**、组合方法 **~20 bps**」——**A3** Chen & Velikov 2022, JFQA, DOI `10.1017/s0022109022000874`（204 个异象，扣价差 + 发表后效应 + 现代交易时代）。
- **显著性门槛**：**t > 3.0**——**C3** Harvey, Liu, Zhu 2015, RFS, DOI `10.1093/rfs/hhv059`。

⚠ **两把尺子是两条独立的收紧方向**（一个压收益量级、一个抬显著性门槛），**不要合成一个判据**——照 `work-style-flip-same-caliber`，跨口径只能叫「口径变化」，不能当同一个判决用。

---

## 附：本文件**没有**做的事（明确边界）
- ⛔ 未改任何源码/测试/配置，未 git 写，未跑写库脚本。
- ⛔ 未调用任何需要凭据的接口；报告内**无任何凭据片段**。
- ⛔ 未复验 lead 关于「中文卖方 6 条通路封死」的说法（§5.6）。
- ⛔ 未把「我没查到」写成「不存在」——凡否定结论均点名了通路（§3）。
