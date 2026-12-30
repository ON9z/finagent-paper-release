# 外部方法论整理：①移植—本土化 ②从他人失败中学习

| 项 | 值 |
|---|---|
| 性质 | **外部资料整理**（⛔ 非本仓实测；本文所有"事实"均为二手文献转述，未在本仓跑过任何验证） |
| 日期 | 2026-09-28 |
| 产出者 | 研究分片（只读；未改 `src/`、未碰账本、未写生产库、未重启进程） |
| 用途 | 为「移植判据」与「失败学习判据」提供**可执行形式**与外部先例 |

## 0. 通路健康状态（⚠ 必读，影响本文可信度分层）

**结论：搜索池崩塌，已换通路。本文证据 = 换通路后的产物，非单通路产物。**

| 通路 | 状态 | 证据 |
|---|---|---|
| wigolo `search` | ⛔ **崩塌**。5 引擎中仅 `bing` 存活，`duckduckgo`/`wikipedia`/`marginalia`/`mojeek` 全部 `breaker_open`；`engine_pool: {healthy:1, total:5, degraded:true, pool_collapsed}`。返回结果是**词典/品牌撞名噪声**（"technology"→剑桥词典；"cargo cult"→crates.io）。跑 4 次，4 次同型。 | 见 §附录A 三次原始遥测 |
| wigolo `fetch` | ✅ **可用**。成功直取 Feynman《Cargo Cult Science》全文、arXiv 2509.06301 摘要页。 | http 200 |
| 内置 `WebSearch` | ✅ **可用**，作为**替代发现通路**。本文 A/B 两族文献的**发现**几乎全部由它完成。 | — |
| `curl` 直取 | ⚠ **部分可用**。200：arxiv、crossref、plos、cochrane.org、errorprone.info、mit.edu(Saltzer)。403（反爬，非不存在）：bmj.com、cacm.acm.org、oreilly.com、science.org、doi.org(oje)。**000（本机不可达）**：pubmed.ncbi.nlm.nih.gov、apps.dtic.mil。 | 见 §附录B |
| `openalex` / `semanticscholar` | ⛔ 不可用（503 / 429）。 | — |

**⚠ 边界声明**：`403` 与 `000` 是**通路**问题，**不是**"源不存在"。凡我**未直接读到原文**的，正文一律标 `⚠未直读`，并写出我实际读到的是什么（二手转述 / 摘要 / PDF 镜像）。

**阅读约定**：每条判据写成 `[断言] → [为假条件（什么输入下它返回 FALSE）]`。
⛔ 本文不写无法为假的口号。若一条判据我答不出"什么输入下它为假"，我会写明"答不出"。

---

# A 族：移植 — 本土化

## A0. 这一族在工程/科学上的同型方法论（全景）

| 传统 | 代表框架 | 它回答的问题 | 可迁移到本仓的部分 |
|---|---|---|---|
| 实施科学 (implementation science) | **CFIR**（Damschroder 2009 / 2022 修订）、**NASSS**（Greenhalgh 2017）、RE-AIM | 「一个已被证明有效的东西，为什么在真实环境里落不下去」 | 领域清单（下方 A-1）；**core vs adaptable periphery** 的切分 |
| 创新扩散 | **Rogers DOI**（1962/2003）；Tornatzky & Klein 1982 元分析 | 「什么东西会被采纳得快」 | **五个感知属性**（下方 A-1、A-8）；可正向也可反向用 |
| 试验设计 | **PRECIS-2**（Loudon 2015, BMJ）；Schwartz & Lellouch 1967 | 「这个试验是解释性的还是实用性的」 | 9 个域的打分尺（1=解释 ←→ 5=实用） |
| 证据评级 | **GRADE**（Cochrane Handbook Ch.14） | 「这条外部证据该不该降级」 | **indirectness 域**（下方 A-7）——这是"适用性"的**独立**降级维度 |
| 规划方法 | **Assumption-Based Planning**（Dewar, RAND 1993 / Cambridge 2002） | 「哪些前提一垮，整个计划就垮」 | **承重 × 易变**二维 + signpost（下方 A-2、A-3） |
| 决策方法 | **Pre-mortem**（Klein 2007, HBR）基于 prospective hindsight | 「事前把失败理由挖出来」 | 产出形态（下方 A-4） |
| 软件工程 | **Evidence-Based SE**（Kitchenham 等）；Lung et al. ICSE 2008 | 「实验结论能推广到我的上下文吗」 | **context 必须显式记录**（下方 A-7 的姊妹条） |

**A0 的合成判据**
- 断言：一个"移植"提案若**不指名**它用的是上表哪个框架，则它没有被结构化，只是一句主张。
- 为假条件：输入 = 一个只写「我们应该学 X」而无任何域清单/前提清单的提案 ⇒ 返回 FALSE。
  （⚠ 这条很弱——**"没引框架"不等于"没想清楚"**。它的价值只在于：强制提案者暴露自己的检查面，便于别人复核。）

---

## A-1 [采纳门·四问] —— 由 Rogers 五属性 + CFIR adaptability 改写

对每个"引入方法 M"的提案，必须能回答四问，**且四问的答案都指向本地**：

1. **相对优势**：M 相对现状解决的，是哪个**已在本仓观测到**的问题？
2. **兼容性**：M 要求的前提（数据 / 组织 / 工具 / 技能 / 时间）中，哪些在本仓**不存在**？
3. **复杂度**：M 的**最小可用形态**是否 < 1 个迭代？（Rogers：complexity 与采纳率**负**相关）
4. **可试性**：是否存在**失败可回退**的试点？（Rogers：trialability 与采纳率**正**相关）
   附加：试点结果必须能被**提案人之外**的一方看见/复跑（observability 的工程对应）。

- **为假条件**：
  - 输入 = 唯一理由是「别的项目/著名公司用它成功了」的提案 ⇒ 四问全空 ⇒ FALSE。
  - 输入 = 一个前提清单**四项在本地全满足**且试点可回退的提案 ⇒ 这条判据**不应**返回 FALSE（它在"过度拦截"方向也会红）。
- **出处**：Rogers《Diffusion of Innovations》(2003)；Tornatzky & Klein (1982) 元分析（compatibility 与 relative advantage 几乎全部研究正相关、complexity 负相关）；CFIR Damschroder et al. 2009, *Implementation Science* 4:50。
- **⚠ 边界**：Rogers 属性的"解释 49–87% 采纳率方差"这个数字我只拿到**二手转述**，且 Rogers 自己指出五属性**概念上互相纠缠**。⇒ 五属性是**方向性共识**（有元分析背书），**不是定量定律**。
- **⚠ 未直读**：CFIR 2022 修订版（CFIR 2.0）我未读到原文，其"五域保留、首域改名 innovation domain"来自二手。

---

## A-2 [承重 × 易变 二维分类] —— 由 ABP (Dewar/RAND) 改写

**ABP 对"假设/前提"的定义本身就是判据原料**：

> 前提 = 关于未来某个特征、**支撑当前方案**的断言；它之所以重要，**当且仅当它的否定会显著改变当前方案**。

**判据（两步）**
1. **承重**：把该前提写成断言 `P`，问「`¬P` 成立时，当前方案需要改动吗？」需要 ⇒ 承重。
2. **易变**：规划时间窗内，是否存在**具体可命名的事件**使 `P` 为假？有 ⇒ 易变。

处置：
| 承重 | 易变 | 动作 |
|---|---|---|
| ✓ | ✓ | **必须**配 signpost（A-3）+ hedge |
| ✓ | ✗ | 记账，不监视 |
| ✗ | — | 丢弃（不进入检查清单） |

- **为假条件**（⭐ 双向）：
  - 若我把某前提判为"非承重"，但**实际**把 `¬P` 代进去后方案一字不改 ⇒ 判**对**。
  - 若代进去后方案要改 ⇒ 该次分类**错误**（判据在这个输入上红）。
  - 若我把某前提判为"承重"，但它其实在方案里**没有被任何动作使用** ⇒ 分类错误（过度）。
- **出处**：Dewar, *Assumption-Based Planning: A Tool for Reducing Avoidable Surprises*, Cambridge UP, 2002；RAND 早期报告 ADA282517。RAND 报告的 PDF 我**未取到**（dtic.mil 000），原文细节来自检索转述 + Cambridge 书章节页。
- **⭐ 为什么这条重要**：它同时是**过滤非承重前提**（防"检查清单无限膨胀"）与**锁定必须核的前提**（防"漏核关键前提"）的**双向**机制。

---

## A-3 [signpost 必须是"可被独立观测的阈值"]

> ABP：signpost = **一个事件或阈值**，它清晰地指示某个前提的易变性正在变化。

- 断言：每条 signpost 必须可写成 `当 <可观测量> <比较> <阈值> 时，前提 P 变得可疑`。
- **为假条件**：
  - 输入 `signpost = "团队士气下降"` ⇒ 无阈值、无独立可观测方 ⇒ FALSE。
  - ⛔ **最典型的失败输入**：`signpost = "如果效果不好就回退"` —— 这是**事后**判断，**恒不可证伪**，在任何输入下都不为假 ⇒ 它不是 signpost，是口号。
  - 反向：若某 signpost **在现实中从不触发**（阈值设在不可能区间），⇒ 它是死的 ⇒ 需报"触发数 = 0"（见 B-2 的"分母"要求）。
- **出处**：同上（ABP 第 3 步）。

---

## A-4 [事前判据的产出形态 = 失败剧本，不是风险清单]

- 断言：pre-mortem 的产物必须是**失败剧本**（`假设已失败，失败的直接机制是 ___`），且**每条剧本都能映射到一个承重前提的否定**（A-2 的 ✓✓ 项）。
- **为假条件**：
  - 输入 = 一份泛泛的"风险清单"（"可能有性能问题"）⇒ 映射不到任何承重前提 ⇒ FALSE。
  - 输入 = 某条剧本映射不到**任何**前提 ⇒ 两种可能，**都可判**：① 该剧本是噪声；② **前提清单不全**（这是更有价值的信号）。
- **⚠ 未直读**：prompt 里那个"prospective hindsight 提升 30% 识别率"的数字，来自 Mitchell / Russo / Pennington (1989)，我只拿到 **Klein 2007 HBR 的二手引用**。Klein 原文（hbr.org）我未直读。
- **对写作的影响**：30% 这个数**不作为论据**，只作为"该方法有实证来源"的线索。方法本身的机制（把"可能出什么问题"换成"它已经坏了，因为什么"）不依赖那个数字。

---

## A-5 [教条主义信号：**引用了结论，却没核自己的前提**]

- 断言：任一句「X 有效 / 可行 / 应该做」的**外来**结论，在被本地当作依据前，必须补齐三项：
  - (a) 出处；
  - (b) 该结论成立所依赖的**前提清单**；
  - (c) 这些前提**在本仓的实测值**。
- **为假条件**：
  - 缺 (c) ⇒ 记为「**教条式引用**」⇒ FALSE。
  - 三项齐备 ⇒ 不应判为教条（反向也红）。
  - ⭐ 第三态：若某前提在本地**不可测** ⇒ 判据**不返回"通过"**，而返回 `无法本地核验 ⇒ 降级为假设，不得作为依据`。
- **旁证（工程侧同名现象）**：*cargo cult programming* —— "开发者使用代码/实践而不理解其原理，只知道它在别处成功过，于是仪式性地重复应用"。典型形态：`agile` 仪式保留而反馈环缺失；覆盖率数字被当质量代理；"因为某大厂这么用"直接抄架构。
  - ⛔ **反面注意**：该词条本身有批评（原初 cargo cult 在信息有限的条件下其实是**理性推断**；"抄而不懂"有时就是**正当的抽象**——用库不需要读库源码）。⇒ 本条判据要防的是**"引用而没核本地前提"**，**不是**"用了没读过源码的东西"。**这两者必须分开**，否则会退化成禁止一切复用。
- **出处**：Feynman, *Cargo Cult Science*, Caltech 1974 commencement —— ✅ **我直接取到全文**（http 200）：`https://calteches.library.caltech.edu/51/2/CargoCult.htm`。原文题记即："Some remarks on science, pseudoscience, and learning how to **not fool yourself**."
- ⚠ **另有一把更锋利的刀（医学版）**：Isaacs & Fitzgerald, "Seven alternatives to evidence based medicine", *BMJ* 1999;319:1618 —— 第一种代替品 **eminence-based medicine**：**"the more senior the colleague, the less importance he or she placed on the need for anything as mundane as evidence"**，并把"临床经验"定义为 *"making the same mistakes with increasing confidence over an impressive number of years"*。
  - ⚠ **未直读**：bmj.com 返回 403（反爬，非不存在）；该引文来自检索转述。**引用前请自行核**。
  - 工程对应判据：**"这条结论是谁说的"** 若在评审里比 **"这条结论的前提在本仓成不成立"** 权重更高 ⇒ eminence 型。

---

## A-6 [双向闸：**拒绝采纳**也是病（NIH）]

- 断言：一次「**不**采纳 M」的决定，必须**同样**附 A-5 的 (a)(b)(c)，且必须**指名** M 的哪一条前提在本仓为假。
- **为假条件**：输入 = 「因为不是我们自己做的 / 不符合我们的习惯，所以不用」⇒ (c) 空缺 ⇒ FALSE。
- **出处**：NIH (Not-Invented-Here) 研究综述，Burger-Helmchen 2024, *Administrative Sciences*（HAL: hal-04838784）。其中把 NIH 拆成三类**组织边界**：**权力**（谁能贡献）、**能力**（技术能不能整合）、**文化**（是否符合组织身份与价值观）；并指出它可被重新框定为**信息不足下的偏置决策**（对外部方案的价值/用例/可扩展性缺乏信息）。
- **⭐ 这一条为什么必须和 A-5 成对**：单装 A-5 ⇒ 闸只会拦"照搬"，对"因为不是自己人做的而拒绝"**全程静默**，且**每一秒都看起来在工作**。这与本仓已记录的守卫失效模式同型：**误拦有痛感、漏放无痛感 ⇒ 闸会系统性只治误拦**。
  ⇒ **成对判据**：采纳门 = `照搬闸 (A-5)` **且** `NIH 闸 (A-6)`。两闸必须各自有"看放行了什么"的通道。

---

## A-7 [外部效度折扣 = 直接套用 GRADE 的 **indirectness** 域]

GRADE 把「证据的**间接性**」列为**独立于** risk of bias 的降级域，降 1 或 2 级。

- 断言：把外部结论用于本仓前，逐一比对四要素 `人群 / 干预 / 对照 / 结局`：
  - 任**一**要素与本地是"**受限版本**"⇒ 视同 **serious indirectness ⇒ 证据等级 −1**；
  - **多**要素不同，或本地与原文只是"**同类但不同实例**"⇒ **−2**。
- **为假条件**：
  - 若一个外部结论在四要素上与本地**完全重合** ⇒ **不应**降级（判据在"过度折扣"方向也会红）。
  - ⚠ 特别注意 GRADE 的一个反直觉规定：**"仅因缺乏统计显著性"不构成降级理由**（那属于 imprecision 的另一套判据）。
- **出处**：Cochrane Handbook, Chapter 14 "Completing 'Summary of findings' tables and grading the certainty of the evidence" —— ✅ 我取到 200：`https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-14`。
- **⭐ 工程翻译（本族最有价值的一句）**：**「那篇论文做得很好」与「它适用于我」是两个独立问题。**
  GRADE 用两个**分离的**降级域（risk of bias vs indirectness）来强制这件事。工程上对应：一个"高质量的外部结论"照样可以在本地**不适用**，而这两件事**不能互相抵消**。
- **姊妹条（软件工程侧）**：Kitchenham 等的 EBSE 指南要求实验报告**尽量显式写出工业上下文**（行业、组织性质、从业者技能经验、产品类型、所用过程）；SE 文献反复出现的结论是 **"a conclusion drawn in a specific study is only true in the context in which it was conducted"**，跨上下文的推广需要**理论复现（theoretical replication，系统性地改变条件）**而非字面复现。
  - ⚠ 同一个文献群也给出了**这条自己的软肋**：SE 领域**复制研究缺乏激励**、**低统计功效**普遍、且模拟显示"仅采样误差就足以让相当一部分复制与原研究方向不一致"。⇒ 「原文说有效」这件事的信息量**比直觉小**。

---

## A-8 [本地小样本验证的**形态**（不是"打个样"）]

- 断言：试点必须同时具备 (a) **事前**定义的成功阈值；(b) 明确的**回退**动作；(c) 结果落到**可复跑**的产物。
- **为假条件**：输入 = 「跑了一下感觉还行」⇒ (a)(c) 空缺 ⇒ FALSE。
  - 反向：若试点**有**阈值、**有**回退、**有**可复跑产物，则不判 FALSE。
- **出处**：Rogers trialability（正相关）。⚠ 该结论的实证基础以**农业推广**早期样本为主，Rogers 自己承认属性间概念相关、外推有限 ⇒ 本条属"方向性共识"，**非定量定律**。

---

## A-9 [照搬失败的负面清单 → 事前检查项]

| # | 失败模式 | 变成检查项（可判真假） | 出处 / 证据强度 |
|---|---|---|---|
| a | **工具化误读**：把一套系统当成一箱工具抄走 | 采纳方案里若**只有**"工具/仪式/流程形式"条目、**没有**"制度/反馈环/维护责任"条目 ⇒ 命中 | TPS/lean 移植。⭐ 原话（丰田方对访客的评价）：*"They see all the parts and have copied the parts. What they do not see is the way all of the parts work together."*（经 Seddon/Senge 转引，⚠二手） |
| b | **配套缺失**（组织/数据/技能没到） | 用 A-2：承重前提中若存在**本地为假**的一条，且**无对应 hedge** ⇒ 命中 | lean 实施困难清单（愿景不清、误解目标、缺领导、缺 HR 支持、未延伸至供应链）⚠ 单一综述来源 |
| c | **adapt 过头损害 fidelity** | 把方案切成 `核心组件 / 可适配边缘`；若被改动的是**核心组件** ⇒ 命中 | CFIR 的 adaptability 构造 + Carroll et al. 2007 的"适应—保真"张力。⚠ 二手转述 |
| d | **文化/制度不匹配** | ⛔ **不要做成判据** | Fruin/Taira 一派主张"文化不匹配 ⇒ 移植必败"，但**同一文献群里有反例**：kaizen 移植到高权力距离国家、团队合作移植到个人主义国家**也成功过**。⇒ 只能作**提示检查项**，不能写成"文化不同 ⇒ 必败"。**那会是一条单向守卫**（挡住你踩过的那一脚，对同一件事的另一半失明）。 |
| e | **量级参照** | —— | Toyota Motor Manufacturing UK（Burnaston, 1989 建厂）曾被预期为欧洲最高效工厂之一，实际十年累计 **>£600M** 生产损失，1999 起陷入危机。⚠ **单一来源**（GERPISA），仅作量级锚，不作数字引用。 |

**对面证据（防止把 A-9 读成"移植必败"）**：GM–NUMMI 案例显示，**系统性的知识转移**（技术联络办公室、顾问计划、成文 TPS 知识）是可行的，并帮助 GM 的 Eisenach 新厂成为成功样板。⇒ **成败取决于转移方式，不取决于"是否移植"**。

---

# B 族：从他人的缺陷 / 失败中学习

## B-1 [复盘的可用形态] —— 以及"单链根因"为什么必须被排除

**断言（产出契约）**：一次复盘必须产出三件，缺一不可：
- (i) **多条并列**的促成条件（不是一条链）；
- (ii) 每条条件对应的**系统层**改动（不是"更小心一点"）；
- (iii) 每条改动有**单一责任主体** + **可核验的 done 判据**。

**为假条件（反模式，可自动查）**：
1. 链尾是**人** ⇒ 命中。「因为他没被培训」/「因为他大意」= **first story**（把人的失误当作原因），而**second story** 是"理解为什么在当时情境下这么做**是合理的**，并去找更深的组织脆弱性"。
2. **同一问题不同人跑出不同根因** ⇒ 结果**不可重复** ⇒ 命中（5 Whys 的已知缺陷之一）。
3. 终止条件 = 「找不到更深的因」而非「找到**可改的系统条件**」⇒ 命中。
4. ⭐ **最锋利的一条**：终止条件 = 「已经定位到**单个**根因」⇒ 命中。复杂系统里 **there is no root cause**（Allspaw 语：单一根因"seductively satisfying and compellingly simple, but **false**"）。

**核心替换（Allspaw）**：问 **how** 而不是 *why*。
- *why* 倾向于产出「是**谁**」（"为什么他没做对？因为他没被培训"）；
- *how* 产出一段叙事，描述**哪些条件允许这个事件发生**。
- 5 Whys 的错误链示例（Allspaw 原文用例）：新版本关闭了某功能 → 因为某台服务器挂了 → 因为某冷门子系统被错误使用 → 因为工程师不会用 → 因为没人培训他 → **因为他的经理觉得"太忙"所以不信培训** ⇒ 链尾落在**个人属性**上，而不是**允许事件发生的多重条件**。

**旁证（也来自丰田自己）**：Toyota 前全球采购常务董事 Teruyuki Minoura 称 5 Whys **"too basic a tool to analyze root causes to the depth that is needed to ensure that they are fixed"**。⚠ 二手引用。

**未直读声明（重要）**：Allspaw 原文《The Infinite Hows》在 `oreilly.com/radar/the-infinite-hows/`，我取到 **403**（反爬）。上述内容来自 **InfoQ 2015 报道**（我方 curl 得 405，可达但被拒）与检索转述。**引用原句前请自行核原文。**

**替代框架（更完整、有手册）**：**STPA / CAST**（Leveson & Thomas, *STPA Handbook*, 2018）。CAST = 同一套系统论模型的**回溯**用法，分析**层级安全控制结构**、控制为何失效、沟通与协调问题、系统动态 —— 而**不是**聚焦于追责。

---

## B-2 [把"别人踩过的坑"变成能自动检查的判据] ★ 本族最有价值的一条

**这是全文唯一给出「可执行阈值」的落地样本，且它是工业界大规模实测过的。**

**Google 的经验（Sadowski et al., CACM 2018；Tricorder, ICSE 2015）**：

1. **定义**：**effective false positive = 工具报了、但开发者选择不处理的那一条。**
   ⇒ **一条检查的有效性由它的消费者定义，不由它的作者定义。**
   - 工程判据：`FP_eff = 未处置报告数 / 报告总数`
   - ⚠ 注意推论：一条**"理论上不精确"**的报告，如果它的建议**改进了可读性**，开发者去处理了，那它**不算** effective FP。

2. **阈值（可直接抄）**：
   - 代码评审期检查：**FP_eff < 10%**，且必须**可理解 / 可行动 / 易修**。
   - 升为**编译期 error**：需 **0** effective FP、**且**必须是**正确性**问题（不是风格或最佳实践）。

3. **⭐ ratchet（棘轮）**：把检查升为 error 之前，**先把全仓已存在的实例全部修完**。
   ⇒ 这是**"准入 ≠ 清理"那类守卫单调累积**问题的**标准解**：**ratchet 就是配套的回收动作**。
   ⇒ 直接推论（本仓可用）：**每新增一条守卫，必须配一次"全量清理已存在违规"的动作**，否则新守卫只把"看得见的噪声"换成"看不见的污染"。

4. **成功度量**：**修掉的缺陷数**，**不是显示的报告数**。
   - 反面证据（同源）：早期 FindBugs 集成的三种失败——bug 看板被无视；手工提 bug 不能扩展（2009 一次 Fixit 中只有 **16%** 被复核的 FindBugs 警告被修）；**代码评审集成因 effective FP 让开发者失去信心而被关停**，且逐用户自定义导致结果视图不一致。

5. **平台化**：让领域专家贡献检查，而不是中心团队独写（Tricorder 到 2018-01 约 70 条可选分析，2,500 个项目启用至少一条）。

**为假条件 / 陷阱**：
- 输入 = 一条**"零假阳性"**的检查。因为它不会被不处理，`FP_eff` 恒为 0 ⇒ **这个指标在好的输入和坏的输入上都返回 0** ⇒ 无法区分好坏。
  ⇒ **必须同时报分母与触发数**：`触发数 = 0` 与 `FP_eff = 0` 是两件完全不同的事，**"没跑"不等于"通过"**。
- 输入 = 一个"有效"的检查，但它**从未出现在被消费的输出里**（只在日志里跑过）⇒ 不满足第 4 条的度量定义 ⇒ 记为未接线。

**出处**：Sadowski et al., "Lessons from Building Static Analysis Tools at Google", *CACM* 2018 —— `https://cacm.acm.org/research/lessons-from-building-static-analysis-tools-at-google/`（⚠ 我方 curl 403，未直读全文，内容来自检索转述 + PDF 镜像线索）。**Error Prone 的 bug pattern 目录**（✅ 200 可达）：`https://errorprone.info/bugpatterns`。

---

## B-3 [缺陷目录的另一种形态：ODC —— 以及"分类 ≠ 因果"]

**Orthogonal Defect Classification**（Chillarege et al., IBM, 1992, *IEEE TSE*）：把缺陷流里的**语义信息**转成对开发过程的可测度量。

- **正交维度**（部分）：`type`（缺陷导致的代码改动性质，7 值）/ `trigger`（**什么把这条缺陷暴露出来**，与 System Test / Function Test / Review-Inspection 等活动关联）/ `impact`（客户痛的类型：稳定性/完整性安全/性能/维护性/标准/文档/可用性/可靠性/能力）/ `source` / `age`。
- ⭐ **trigger 维度最有价值**：它度量的是**测试过程**，即回答「**哪类活动能暴露这类缺陷**」。
- **判据**：一个"失败模式目录"若只记录**问题类型**，而不记录**暴露活动（trigger）**，则它**无法回答"我该往哪儿加检查"** ⇒ 命中缺陷。
- ⚠ **ODC 自己的声明（重要）**：ODC 数据是 **"what is"，不是 "why"** ⇒ **ODC 分类不能直接等同于根因分析**。习惯用法是：ODC 数据是根因分析的**第一遍**，需要与开发团队讨论来确认。
  ⇒ **判据**：声称"做了根因分析"，而产出的是**分类统计** ⇒ 名不副实。
  ⇒ ⭐ 这与我记忆库里「**分类 ≠ 因果**」、「找到真缺陷 ≠ 修它有收益」同型：**把东西分好类，不等于知道改哪里**。
- **出处**：Wikipedia 条目（⚠ 二手）：`https://en.wikipedia.org/wiki/Orthogonal_defect_classification`；ACM DL 条目：`https://dl.acm.org/doi/abs/10.1109/32.177364`。

---

## B-4 [「某某方法已被证伪 / 某某论文说有效」的加权表]

**不要接受二元结论。** 按四栏给每条证据打分：

| 栏 | 判据 | 为假条件 |
|---|---|---|
| 1. **来源数与独立性** | ⭐ 独立 = **偏倚来源不同**，**不是**"两个不同的网站"。 | 两条证据若**共享同一混淆源**（如同一活动量、同一日历、同一数据源、同一上游错误）⇒ **不算两条**。 |
| 2. **是否预注册 / 事前定义** | 结果先于数据定义 ⇒ 免于 publication bias 类质疑。 | 事后选定的"显著结果" ⇒ 该栏记 0。 |
| 3. **效应量方向** | 把外部报告的效应量当**上界**，不当**下限**。 | 若把原报告值当预期值 ⇒ 该栏为假（系统性高估）。 |
| 4. **可升级条件** | 大效应 / 剂量-反应 / **"所有 plausible 混淆都只会削弱该效应"** ⇒ 可信度**上调**。 | 若无法指出混淆的**方向** ⇒ 不能上调。 |

**支持第 1 栏的权威定义（triangulation）**：

> 用若干**不同**方法整合结果，其中**每个方法有各自不同、且彼此无关的关键偏倚来源**。

最**强**的形式是：**各方法预期的偏倚方向不同甚至相反，结论仍然一致**。
**为假条件**：两条通路**机制独立但共因** ⇒ **假独立**。判据：**答不出"它和那个量受同一个东西支配吗" ⇒ 就是假独立。**

**支持第 3 栏（这一栏的数字是硬的）**：
- OSC 2015（*Science*，100 项心理学研究复现）：原研究 **97%** 统计显著，复现仅 **36%** 显著；效应量均值 **0.396 → 0.198（约一半）**；**83%** 的复现效应**小于**原研究。
- 另有多源旁证（学术转述）：Bayer 未能复现约 **3/4**；Amgen 在 53 篇里程碑论文中仅确认 **6** 篇；心理学平均功效 **33–36%**，神经科学中位 **21%**，经济学中位 **18%**。
- ⚠ **这些数字的层级**：OSC 是**单篇权威来源**（高被引、方法公开）；Bayer/Amgen 数字来自**二手转述**，⚠ 未直读。**用作方向，不作精确引用。**

**出处**：OSC, "Estimating the reproducibility of psychological science", *Science* 2015 —— `https://www.science.org/doi/10.1126/science.aac4716`（⚠ curl 403，未直读）。**可直取的替代通路**：PLoS ONE 上的贝叶斯再分析 ✅ `https://pmc.ncbi.nlm.nih.gov/articles/PMC4769355/`（此域 curl 亦不可达）；OSC 对批评者的回应 ⚠ 转述。Lawlor et al. 2016, *IJE* "Triangulation in aetiological epidemiology" —— `https://doi.org/10.1093/ije/dyw314`（⚠ curl 403；内容来自检索转述 + NAP 工作坊纪要）。

---

## B-5 [负面结果的系统性缺失 —— 一个被**默认值**挡住的盲区]

**事实（多来源一致）**：
- 正向/显著结果被**优先发表**，负向/零结果常未发表（"file drawer problem", Rosenthal 1979）。
- Fanelli 对 1990–2007 跨学科 4,600+ 篇的分析：正向结果比例上升 **>22%**，1999 年后 **>80%**，**2005 峰值 88.6%**；偏倚强度 **社科 > 生物 > 物理**。
- 一项注册试验队列：正向结果试验被发表的可能性约为负向的 **4 倍**，且更快。
- 补救机制各自的**局限**：负结果专刊"隔离即降格"；强制预注册治 questionable practices 但**不治** publication bias（除非预注册后发表是**强制**的）；Registered Reports 消除 publication bias，但**不消除**引用偏倚，且面临时间成本、期刊意愿、标准化问题（抽样中仅 **58%** 的心理学 Registered Reports 共享了数据/代码，58% 计算可复现）。

**判据**：
- 断言：**我看到的文献集合是被结果方向筛选过的**。因此：
  - 「我搜过，没找到 X 失败的报告」⇒ **⛔ 不能推出**「X 没失败过」。
  - 只能推出：「失败报告**未被发表 / 未被检索到**」。
- **⭐ 为假条件（这条判据的"能变红"形态）**：存在一个**发表激励与结果方向无关**的通道（监管事故库 / CVE / 公开 bug tracker / 公开 postmortem 库 / 内部事故单），且**在该通道里亦无 X 的失败记录** ⇒ 此时"未发现失败"才**开始**获得证据权重。
  ⇒ 换句话说：**默认拒绝"没找到 = 没有"；只有当查询落在"结果无关通道"上时才放行。**
- ⚠ 这与本仓已记录的 **"工具层降级 ≠ 没有"** 是**两个不同的坏法**，必须分开：
  - 工具降级：**通路**坏了 ⇒ 查不到；
  - 出版偏倚：**通路健康** ⇒ 仍然查不到（因为源头就没发）。
  **两者都让"查不到" ≠ "不存在"。**

---

## B-6 [默认拒绝：从缺陷反推设计的规范源头]

**Saltzer & Schroeder 1975**（*The Protection of Information in Computer Systems*, Proc. IEEE 63(9)）的八条原则：
`Economy of mechanism` · **`Fail-safe defaults`** · `Complete mediation` · `Open design` · `Separation of privilege` · `Least privilege` · `Least common mechanism` · `Psychological acceptability`。

**逐条变成工程判据**：

| 原则 | 判据 | 为假条件 |
|---|---|---|
| **Fail-safe defaults** | **守卫的缺失必须导致"拒绝"，而非"放行"**；决策基于**存在显式许可**，而非**不存在禁止**。 | 输入一个"白名单没匹配上 ⇒ 放行"的守卫 ⇒ FALSE。 |
| **Least privilege** | 权限按**功能**授予而非按**身份**；用完即弃。 | 存在"长期持有"且无到期/回收机制的权限 ⇒ FALSE。 |
| **Least common mechanism** | 共享机制越少越好。 | 两个消费者共享一个可变状态且无隔离 ⇒ FALSE（爆炸半径）。 |
| **Complete mediation** | 每次访问都检查，不缓存授权结论。 | 授权结论被缓存且无失效路径 ⇒ FALSE。 |

**⚠ 重要的边界（来自该清单自己的回顾）**：2012 年 IEEE S&P 的回顾文章指出，这些原则中 **least privilege / separation of privilege 成了安全实践的标准**，而**另一些（simplicity / complete mediation）并未在实践里落地**。
⇒ **不能把"八原则"当成"已被验证有效"的清单。它是一份规范性主张（normative），不是实证结果（empirical）。**
⇒ 对应的自检：**要主张"X 是合理的设计"，必须能给 ①设计文档 ②提交信息 ③设计者；代码注释不算，有调用者也不算。**

**出处**：✅ 直取 200：`https://web.mit.edu/Saltzer/www/publications/protection/`；回顾文章（⚠ 未直读）：`https://ieeexplore.ieee.org/document/6226346`。

---

## B-7 [用"不安全控制动作"四分类**穷举**守卫的覆盖］（STPA）

STPA 把"控制失效"归成四类 UCA，这四类可以**直接当守卫覆盖面的检查表**：

1. 需要的控制动作**没给**（not provided）；
2. **给了**一个不安全的控制动作（provided）；
3. 给了，但**太早 / 太晚 / 顺序错**（wrong timing/order）；
4. 给了，但**停太早 / 持续太久**（stopped too soon / applied too long）。

- **判据**：任何一条守卫，必须能回答「它覆盖了这**四类中的哪几类**」。**只覆盖 1 类 ⇒ 记为单向守卫**，并显式写出它对其余三类**失明**。
- **为假条件**：输入一个"只挡某种危险的输入出现"的守卫，而它对"该输入出现得太晚/顺序错"完全无感 ⇒ 该守卫的覆盖声明若写成"防止了该危险"即为**假**。
- ⭐ 这与本仓已记录的 **"单向断言对放松方向失明"** 同构。
- **⚠ STPA 自己的局限（有实证对比，不是我的推断）**：
  - 无内建风险评估能力；UCA 数量大、难排序；UCA 类别**可重叠/歧义**，有时产出互相冲突的要求且无内建裁决法。
  - Sulaman et al. 实测：STPA 给出的可能原因**多于** FMEA，但**没找全**；**STPA 与 FMEA 各自发现了对方没发现的因果因素**。
  - ⇒ **结论：二者互补，不是替代。** ⛔ 不要写成"STPA 取代 FMEA"。
- **FMEA/FTA 的已知局限（Leveson 的论述）**：这些方法（40–65 年前定型）是**还原论/可靠性工程**取向——把安全目标分解到组件、设法找出并消除所有失效。对**软件密集系统**，"找出并移除所有缺陷"很难；且它们聚焦**组件失效**，看不到"**组件都没坏、但交互不安全**"这一类。
- **出处**：Leveson & Thomas, *STPA Handbook* (2018)；Leveson, *Engineering a Safer World* (2012)。可达替代通路（⚠ 非原文）：SEI CMU `https://insights.sei.cmu.edu/documents/1268/2016_005_001_484836.pdf`；UK CAA `https://www.caa.co.uk/publication/download/29372`。

---

## B-8 [学习闭环的失败模式 —— 结果是"做完判据的缺失"]

**实证（这一条是我直读到的，不是转述）**：
> Anandayuvaraj, Singla, Hammadeh, Lund, Holloway, Davis.
> *Learning From Software Failures: A Case Study at a National Space Research Center.* arXiv:2509.06301 (v3, 2026-02-25).
> 方法：某国家航天研究中心 **10 场深度访谈**；为评估**可迁移性（transferability）**另加 **5 场**其他高可靠性组织（HRO）的访谈。
> 结论三条：(1) 失败学习是 **informal, ad hoc, inconsistently integrated into SDLC**；(2) **复发性失败持续存在，原因是缺少结构化流程**；(3) 关键挑战 = 时间约束、**人员流动导致的知识丢失**、文档碎片化、流程执行弱。

- **判据**：一次复盘的产出，若**不进入任何被消费的位置**（测试 / 守卫 / runbook / 参数阈值），则它在结构上**等价于未发生**。
- **为假条件**：输入一份复盘报告，其每条 action item 都能指名一个**消费它的地方**（某条测试、某条守卫、某个参数）⇒ 不判 FALSE。
- ⭐ 这与本仓已记录的 **"接了线但从未被看见"** / **"改了文件 ≠ 行为变了"** 同型：**产出存在 ≠ 产出被消费**。

**⚠ 完成率的数字（弱来源，只作方向）**：
- 「60–80% 的 postmortem action item 从未完成」（Adaptive Capacity Labs / VOID report，经论坛转述）
- 「Google SRE 内部对 2,000+ 份 postmortem 的分析：**67% 未完成**；三大失败原因 = 条目空泛、**无明确责任人**、缺乏优先级」（**podcast 摘要**，非论文）
- 「incident.io 对 14,000 条 follow-up 的分析：中位完成时间 **7 天**」
- ⛔ **这些都不是同行评审来源**（厂商博客 / 播客 / 论坛）。**只作方向，不得作为引用数字。**
- 唯一有同行评审支撑的部分：Pope & Sillito 关于 post-incident action items 的研究 —— 但检索到的片段**未报告**完成率结论，只指出「incident-driven evolution 常常是非计划、非预期的」，且**跨组织没有标准方法**来挑选 action item。

**可执行的做法（机制清晰，来源弱）**：每条 action item = **单一具名责任人**（不是"团队"）+ **可核验的 done 判据** + **直接进 sprint**（不进 backlog）+ 每起事件**上限约 3 条**。
- 为假条件：若一条 action item 的责任主体是复数（"我们组"）或其 done 判据无法被第三方核验 ⇒ 命中。

---

# C. 落地用法（⚠ 本节只是映射建议；本分片未改任何文件）

| 本仓常见动作 | 该用哪条判据 | 一句话 |
|---|---|---|
| 引入外部分类器/检测器 | **B-2** | 先定 `FP_eff` 阈值与**分母**；**ratchet**（升为强制前先清完全量存量） |
| 新增一条守卫 | **B-6 + B-7 + B-2** | 默认拒绝（缺失⇒拒绝）；覆盖 STPA 四类中的哪几类；配全量清理 |
| 引入一个外部策略/因子/方法 | **A-1 + A-5 + A-7** | 四问→前提本地实测值→按 indirectness 降级 |
| 否决一个外部方案 | **A-6** | 必须同样给"哪条前提在本地为假"，否则是 NIH |
| 给一个正在推进的方案做风险检查 | **A-2 + A-3 + A-4** | 承重×易变→signpost（可观测阈值）→失败剧本映射到承重前提 |
| 复盘一起事故 | **B-1 + B-8** | 多因并列、非人结尾、可核验责任人；产出必须进入被消费的位置 |
| 判断"某方法已被证伪/有效" | **B-4 + B-5** | 四栏加权；"没找到失败"要先问是否落在**结果无关通道**上 |
| 写一条结论/判据 | **A-5** | 三件：出处 / 前提清单 / 前提的**本地实测值** |

---

# D. 边界：哪些是共识、哪些是单一来源、哪些没查到

## D-1 证据强度分层

| 层级 | 内容 |
|---|---|
| **共识 / 标准机构** | GRADE（Cochrane Handbook Ch.14）；Saltzer & Schroeder 八原则（教科书标准，⚠ 但见 B-6 的"规范性 ≠ 实证"警告）；PRECIS-2 的九域结构；STPA 的方法结构 |
| **有多研究支撑** | Rogers 五属性方向（Tornatzky & Klein 元分析）；5 Whys 的缺陷清单（多来源一致）；CFIR/NASSS 的域结构 |
| **单篇权威来源** | OSC 2015 的复现数字；CFIR 2009；NASSS 2017；Google Tricorder 的 `<10%` 阈值；Badowski CACM 2018；arXiv 2509.06301 |
| **弱来源（⚠ 只作方向）** | postmortem 完成率 60–80% / 67%（播客、厂商博客、论坛）；TPS 移植的 £600M（单一 GERPISA）；"prospective hindsight +30%"（二手引用） |
| **未核 / 未直读** | 见下 |

## D-2 我**没查到**的（⚠ 这是"我没查到"，**不是**"不存在"）

1. **"移植"这个方法本身的元研究**（即：有没有研究在测「移植判据本身有没有用」）—— 没找到。搜索到的是各领域的框架，**没有**测"用框架 vs 不用框架"的对照。
2. **反模式目录的"疗效"实证**（把 anti-pattern 编成 linter 之后，缺陷率是否下降）—— 没找到直接对照研究。Google 的 Tricorder 论文给的是**采用率与修复量**，不是**缺陷率下降**。
3. **"教条主义"在软件工程里的量化研究** —— 没找到。找到的是**定性/比喻**（cargo cult programming），以及其**被批评**的一面。
4. **ABP 的实证有效性** —— 没找到受控评估；ABP 的方法描述来自 RAND/Cambridge，但其"降低了多少意外"的量化证据没找到。
5. **STPA vs FMEA 的系统性对比元分析** —— 只找到零散的对比（Song 的 Darlington 案例、Sulaman et al.），**没找到元分析**。

## D-3 通路失败清单（⚠ 每一条都是"通路"问题，不是"源不存在"）

| 目标 | 失败形态 | 我换的替代通路 | 该源的证据层级被降为 |
|---|---|---|---|
| `pubmed.ncbi.nlm.nih.gov` | curl 000（本机不可达） | 检索转述 / europepmc 镜像线索 | 二手 |
| `apps.dtic.mil/sti/pdfs/ADA282517.pdf` | curl 000 | Cambridge 书章节页 + 检索转述 | 二手 |
| `bmj.com/content/319/7225/1618` | curl 403（反爬） | 检索转述（引文为逐字引号，但**我未亲见**） | 二手，**引用前需自核** |
| `cacm.acm.org/.../lessons-from-building-static-analysis-tools-at-google/` | curl 403 | 检索转述 + PDF 镜像线索 + `errorprone.info` ✅200 | 二手 |
| `oreilly.com/radar/the-infinite-hows/` | curl 403 **且** wigolo fetch **403**（两条通路同败） | InfoQ 2015 报道（curl 405，可达被拒）+ 检索转述 | 二手，**原句未直读** |
| `science.org/doi/10.1126/science.aac4716` | curl 403 | 检索转述 + 回应文章链接 | 二手 |
| `doi.org/10.1093/ije/dyw314` | curl 403 | NAP 工作坊纪要 + 检索转述 | 二手 |
| `openalex` / `semanticscholar` API | 503 / 429 | 未用 | —— |
| **wigolo `search`** | **池崩塌**（4/5 引擎 breaker_open，返回词典噪声） | **内置 WebSearch**（改换发现通路）+ curl 直取 API + wigolo fetch | —— |

**⚠ 关于 O'Reilly 那一行，有一条值得记下的观察**：`curl` 与 `wigolo fetch` **两条通路同败于同一个源**。这意味着对 Allspaw 原文而言，我**没有**获得一个独立的第二条通路 —— 只能引二手。**"换了通路"不等于"通路独立"**；两条通路若打的是同一个反爬网关，它们的失败是**共因**的。

---

## 附录 A：wigolo search 崩塌的原始遥测（三次）

```
# 第 1 次  query: technology transfer framework / CFIR / external validity ...
engines_used: ["bing"]
engine_pool: {healthy: 1, total: 5, degraded: true, reasons: ["degraded_recovery","pool_collapsed"]}
duckduckgo: error "soft-deadline timeout"
wikipedia:  error "soft-deadline timeout"
marginalia: skipped "throttled ... breaker_open", cooldown 1260ms
mojeek:     skipped "breaker open", cooldown 57666ms
返回样例: dictionary.cambridge.org/zhs/词典/technology ; baike.baidu.com/item/Technology

# 第 2 次  query: cargo cult science / dogmatism ...
engines_used: ["bing"]            # 结果: rustwiki.org Cargo 手册 / crates.io / 剑桥词典 "cargo"
duckduckgo / wikipedia / marginalia / mojeek: 全部 breaker_open

# 第 3 次  search_depth=fast  query: implementation fidelity / external validity ...
engines_used: ["bing"]            # 结果: 剑桥词典 implementation / external / bing 词典
engine_pool: {healthy: 1, total: 5, degraded: true, reasons: ["degraded_recovery","pool_collapsed"]}
```

判读：**这是 `tool-layer-degradation`，不是 `absence`**。返回的"结果"是**词典条目与品牌撞名**（`cargo`→crates.io，`technology`→剑桥词典）——即引擎在匹配**词**而非**意图**。⛔ 因此本文任何"没搜到 X"一律不得读成"X 不存在"。

## 附录 B：curl 直取的状态码（本机实测，2026-09-28）

```
200  https://doi.org/10.1186/1748-5908-4-50                                  (CFIR)
200  https://www.cochrane.org/.../handbook/current/chapter-14               (GRADE)
200  https://journals.plos.org/plosmedicine/...pmed.0020124                 (Ioannidis 2005)
200  https://errorprone.info/bugpatterns                                    (Error Prone 目录)
200  https://arxiv.org/abs/2509.06301                                       (HRO 案例)
200  https://web.mit.edu/Saltzer/www/publications/protection/               (Saltzer & Schroeder)
200  https://export.arxiv.org/api/query...                                  (arXiv API)
200  https://api.crossref.org/works...                                      (Crossref API)
--- 以下为反爬 403（⚠ 可达但拒绝自动化取用，非"不存在"）---
403  https://www.bmj.com/content/319/7225/1618
403  https://cacm.acm.org/research/lessons-from-building-static-analysis-tools-at-google/
403  https://www.oreilly.com/radar/the-infinite-hows/     ← wigolo fetch 亦 403（两通路同败）
403  https://www.science.org/doi/10.1126/science.aac4716
403  https://doi.org/10.1093/ije/dyw314
405  https://www.infoq.com/news/2015/02/five-why/          (405 = 方法不允许，可达)
--- 以下为本机不可达 000 ---
000  https://pubmed.ncbi.nlm.nih.gov/29092808/
000  https://apps.dtic.mil/sti/pdfs/ADA282517.pdf
--- 健康但不可用的 API ---
429  https://api.semanticscholar.org/graph/v1/paper/search
503  https://api.openalex.org/works
```

**另**：wigolo `fetch` 成功直取两处 —— `calteches.library.caltech.edu/51/2/CargoCult.htm`（Feynman 全文，http 200，`fetch_method: http`）与 `arxiv.org/abs/2509.06301`（http 200）。这两处是本文**唯一**"我亲见原文"的外部来源。

---

## 附录 C：参考清单（按本文出现顺序）

| # | 来源 | URL | 我的取用状态 |
|---|---|---|---|
| 1 | Damschroder et al. 2009, *Implementation Science* 4:50（CFIR） | https://doi.org/10.1186/1748-5908-4-50 | ✅ 200 |
| 2 | Greenhalgh et al. 2017, *JMIR* 19(11):e367（NASSS） | https://doi.org/10.2196/jmir.8775 | ⚠ 转述（pubmed 000） |
| 3 | Loudon et al. 2015, *BMJ* 350:h2147（PRECIS-2） | — | ⚠ 转述 |
| 4 | Rogers, *Diffusion of Innovations*（2003）；Tornatzky & Klein 1982 | — | ⚠ 转述（书 + 元分析） |
| 5 | Dewar, *Assumption-Based Planning*, Cambridge UP 2002 | https://www.cambridge.org/core/books/assumptionbased-planning/CEB920081B04403472F14DD77E66E2C9 | ⚠ 转述（RAND PDF 000） |
| 6 | Klein 2007, "Performing a Project Premortem", *HBR* | https://wiki.lyrasis.org/download/attachments/104563925/ProjectPremortem.pdf | ⚠ 转述 |
| 7 | Feynman 1974, *Cargo Cult Science* | https://calteches.library.caltech.edu/51/2/CargoCult.htm | ✅ **直取全文** |
| 8 | Isaacs & Fitzgerald 1999, *BMJ* 319:1618 | https://www.bmj.com/content/319/7225/1618 | ⚠ 403，转述 |
| 9 | Saltzer & Schroeder 1975 | https://web.mit.edu/Saltzer/www/publications/protection/ | ✅ 200 |
| 10 | Burger-Helmchen 2024, *Administrative Sciences*（NIH） | https://hal.science/hal-04838784v1 | ⚠ 转述 |
| 11 | Kitchenham 等（EBSE）；Lung et al. ICSE 2008 | http://www.cs.utoronto.ca/~sme/papers/2008/Lung-ICSE2008.pdf | ⚠ 转述 |
| 12 | GERPISA, TMUK 案例 | https://www.gerpisa.org/en/node/149 | ⚠ 转述，单来源 |
| 13 | Canning, "The Problem with 'Tools and Techniques'" | https://comms-numeriques.hec.ca/wp-content/uploads/2020/11/Graham-Canning-Paper.pdf | ⚠ 转述 |
| 14 | Allspaw, *The Infinite Hows* | https://www.oreilly.com/radar/the-infinite-hows/ | ⛔ 403（两通路同败） |
| 15 | InfoQ 2015, "Limitations of the Five Whys Technique" | https://www.infoq.com/news/2015/02/five-why/ | ⚠ 405，转述 |
| 16 | Leveson & Thomas 2018, *STPA Handbook* | https://insights.sei.cmu.edu/documents/1268/2016_005_001_484836.pdf | ⚠ 转述 |
| 17 | Sadowski et al. 2018, *CACM* | https://cacm.acm.org/research/lessons-from-building-static-analysis-tools-at-google/ | ⚠ 403，转述 |
| 18 | Error Prone bug patterns | https://errorprone.info/bugpatterns | ✅ 200 |
| 19 | OSC 2015, *Science* | https://www.science.org/doi/10.1126/science.aac4716 | ⚠ 403，转述 |
| 20 | Ioannidis 2005, *PLoS Med* | https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.0020124 | ✅ 200 |
| 21 | Cochrane Handbook Ch.14（GRADE） | https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-14 | ✅ 200 |
| 22 | Lawlor et al. 2016, *IJE*（triangulation） | https://doi.org/10.1093/ije/dyw314 | ⚠ 403，转述 |
| 23 | Vaughan, *The Challenger Launch Decision*（normalization of deviance） | — | ⚠ 转述 |
| 24 | Anandayuvaraj et al., arXiv:2509.06301 | https://arxiv.org/abs/2509.06301 | ✅ **直取摘要** |
| 25 | Chillarege et al. 1992, *IEEE TSE*（ODC） | https://en.wikipedia.org/wiki/Orthogonal_defect_classification | ⚠ 二手 |
| 26 | Brown et al. 1998, *AntiPatterns* | — | ⚠ 二手 |
| 27 | incident.io, follow-up 时间分析 | https://incident.io/blog/where-does-the-time-go-after-you-resolve-an-incident | ⚠ 厂商来源，弱 |

---

# E. 把「踩坑记忆」系统化成守卫（⭐ team-lead 指定的加练题）

## E0. 先量：本仓的素材到底有多少（⚠ 只数了名字，未读内容）

| 项 | 数量 | 我的测量方式 | ⚠ 边界 |
|---|---|---|---|
| 记忆库总文件 | **470** | `ls \| wc -l` | 只能算"文件数"，⛔ 不等于"条数" |
| `work-style-*`（教训类） | **126** | `ls \| grep -c '^work-style-'` | ⛔ **我只数了文件名前缀，没有读这 126 份的内容** |
| `finagent-*`（项目事实类） | **316** | 同上 | 同上 |
| `tests/*.py` | **223** | `ls tests/*.py \| wc -l` | —— |
| 现存守卫先例 | `scripts/defect_claim_gate.py`（**808 行**）、`.claude/skills/negative-claim-gate.md` | `find` + `head` | ✅ 我读了前 70 行 |

⛔ **不许把这 126 当成"126 条可自动化的判据"** —— 我没读它们。下面给的是**分类轴**，不是分类结果。

## E1. 核心诊断：现有目录缺了 ODC 的 **trigger** 维度

按 §B-3（ODC）：一个"失败模式目录"若**只记录问题类型**、**不记录暴露活动（trigger）**，
它**无法回答"我该往哪儿加检查"**。

`work-style-*.md` 的命名与结构记录的是「**我踩了什么坑**」（= ODC 的 `type`），
⚠ 而"**什么活动把它暴露出来**"（= ODC 的 `trigger`）**通常只写在正文里，没有变成可检索的字段**。

⇒ **判据 E1**：每条教训若要进入"可自动化"清单，必须能填出 `trigger ∈ {写代码时, 提交时, 收口时, 派片时, 读报告时, 量数据时}`。
- **为假条件**：一条教训的 trigger 落不到**任何一个已有的执行点**（hook / CI / 提交前 / 测试）⇒ 它**注定不会被消费**（§B-8）⇒ 只能留在 checklist，⛔ 不许写成"已纳入守卫"。

## E2. 从"教训"到"守卫"的准入谓词

- **判据 E2**：一条教训可成为守卫，**当且仅当**存在一个**可计算的谓词** `P(仓状态) → {通过, 拦截}`。
- **为假条件**：
  - 输入 `"要更谨慎"` / `"要复核"` / `"别过度断言"` ⇒ 无谓词 ⇒ **不能**成守卫（只能成 checklist 项）。
  - 输入 `"报告里出现『缺陷/故障/停摆』断言时必须出现『设计文档已查』标记"` ⇒ **有谓词**（子串存在性）⇒ 可成守卫。
    ⭐ **这正是 `defect_claim_gate.py` 的 `_CLAIM` / `_QUIT` 两个词表** —— 它可执行，**因为它是子串谓词**。
- ⭐ **由此得出一条设计规则**：**"什么是坏的"必须能被枚举或可计算地否定**，
  ⛔ 不能是"什么看起来对"（后者不可计算，写成守卫只会退化成仪式）。

## E3. ⭐ 守卫的盲区 = 它的**词表**（这是本仓已记录过的共因）

`defect_claim_gate.py` 用**字面值列表**做谓词：
```python
_CLAIM = ("缺陷","故障","停摆","失效","死代码","死分支","坏了","异常停","生产问题","正在发生的问题")
_QUIT  = ("设计文档已查","docstring 已查","注释已查","设计如此","有意设计","by design","确认是设计")
_QUIT_MEM = ("记忆库已查","memory 已查","已查记忆","已查 memory","记忆已查")   # ★ 09-19 才补上的
```

- **判据 E3-a（词表即共因）**：凡"检测某类**话**/某类**形状**"的守卫，其**盲区 = 词表**。
  两条扫描通路若**共用同一份词表**，它们**不是独立通路**（本仓已记：`_dry_names()` 只枚举
  `dry_run`/`dryrun` ⇒ 漏掉 4 种形态，其中一种是**走同一条 argparse 通路**只是**属性名叫 `dry`**）。
  ⇒ 新谓词必须按**类别/前缀**匹配（`startswith`/正则类别），⛔ 不是枚举几个拼写。
- **判据 E3-b（白名单的追加方式）**：`_QUIT` 是**白名单** ⇒ 对**没见过的合法形态永远沉默**。
  ⭐ 注意 `_QUIT_MEM` 的来历：它是 **09-19 一次实伤之后被追加的**（"我宣布 ETF 只有一条路，
  依据是只测了一个源，而记忆库 323 个文件里全是答案"）—— 即**白名单是被事故喂大的**，
  ⛔ 不是设计出来的。
  ⇒ **判据**：每次给白名单追加一项之后，问「**这次追加的是一个【值】，还是一个【类别】？**」
  **只加值 ⇒ 下一次换个说法还会漏。**
- **为假条件（E3 整体）**：若一个守卫的谓词是**类别闭合**的（如"任何 `<0x20` 的控制字节"、
  "任何非 ASCII 字节"），则它在**放松方向**上也有效 ⇒ 不命中本条。
  ⚠ 本仓已有正例：`tests/test_no_control_bytes_in_tracked_text.py`（字节类别）、
  `tests/test_bat_files_are_ascii_only.py`（字符集类别）—— 这两个**不是**词表型。

## E4. 计数型闸必须断言**下界**，并且必须记录**放行了什么**

`defect_claim_gate.py` 自己写了两次订正：
- 「每会话只拦一次」⇒ 长会话里等于**后半程无闸** ⇒ 改成 `MAX_FIRES_PER_SESSION`；
- 原写「三个子闸合起来最多 9 次」⇒ ⛔ **不准**：计数键实测是 `session + ":" + 子闸名`，
  子闸 3 个 + 主闸用**裸 session** ⇒ 共 **4** 个键 × 3 = **上限 12**。
  ⭐ 它自己把教训写在 docstring 里：**「转述计数类断言前必须复算」**。

- **判据 E4-a（下界）**：任何"数出来的"守卫必须**同时**断言 `floor`。否则它塌到 1 也全绿。
- **判据 E4-b（放行通道）**：⚠ 配额型闸（`MAX_FIRES_PER_SESSION`）满员后**全程静默**，
  **且它自己不知道**。⇒ 每个闸必须配一条**"看放行了什么"**的通道。
  ⭐ **正面样本已经在仓里**：同一脚本的 `_record_decision()` **放行 + 拦截都记**
  （`logs/defect_claim_gate_decisions.jsonl`）。
  ⇒ 判据：只记"拦截"不记"放行"的守卫 ⇒ **无法回答"它放过了什么"** ⇒ 命中。
- ⚠ **机制层面的必然**：**误拦有痛感、漏放无痛感** ⇒ 闸会**系统性只治误拦**。
  ⇒ 这就是为什么"放行记录"不是加分项而是**必需的对称项**。

## E5. 闸的效力必须**自证**，且"没跑"≠"通过"

- **判据 E5-a**：新守卫必须拿**已知会失败的样本**喂一遍，**并贴出那次运行的输出**。
- **判据 E5-b**：⚠ 全红几乎总是**语法级**破坏（例如把右括号注释掉 ⇒ 8 failed）⇒ **假红**。
  必须确认红的是**判定条**，不是**解析器崩了**。
- **判据 E5-c**：**入口条件不成立时它也会红吗？** —— `触发数 = 0` 与 `FP_eff = 0` 是**两件不同的事**。

## E6. ⭐ 准入 ≠ 清理：ratchet（Google 的标准解，见 §B-2）

- **判据 E6**：新守卫上线时，必须**同时**给出"**存量违规数**"（跑一次全仓/全账本），
  且该数必须**归零**或**进入有主的清单**。
- **为假条件**：上线后存量违规仍 >0 且无责任人 ⇒ 它漏过去的**每一条**都**永久驻留并累积**，
  **而它每一秒都看起来在工作**。
- ⭐ Google 原做法：把检查升为 error **之前**，**先把全仓已存在的实例全部修完** —— 那一次全量修复
  **就是**配套的回收动作。

## E7. 效力度量：**修掉数**，不是**报告数**；且"假阳性"由**消费者**定义

- **判据 E7**：`FP_eff = 未处置报告数 / 报告总数`。
  阈值：评审期 `< 10%`；升为强制期需 `0`，**且**必须是**正确性**问题（⛔ 非风格）。
- ⭐ **定义权**（Google）："开发者选择不处理的那一条"就是有效假阳性 ⇒ **有效性由消费者定义，不由作者定义**。
- **为假条件**：若某守卫的成功度量是"**显示了多少条**"而不是"**修掉了多少条**" ⇒ 命中。
  （同源反面证据：早期 FindBugs 集成中，一次 Fixit 里只有 **16%** 被复核的警告被修。）

## E8. 守卫的**覆盖面**要按类别穷举（用 STPA 四类 UCA 当检查表）

四类：**没给 / 给了错的 / 给得太早太晚顺序错 / 停太早或持续太久**（§B-7）。

- **判据 E8**：每条守卫必须声明它覆盖**哪几类**；**只覆盖 1 类** ⇒ 必须显式写出"**对其余三类失明**"。
- **为假条件**：一条守卫声称"防止了 X"，而它对"X 出现得太晚/顺序错"完全无感 ⇒ 该声明为**假**。

## E9. 本节的落地形状（⚠ 建议，本分片**未实施**）

一个**唯一**的、低成本的下一步（⛔ 不是"建一个体系"）：

1. 按 E1 给 126 条 `work-style-*` **逐条补一个 `trigger:` 字段**（⚠ 需要读原文，我做不了——我只数了名字）；
2. 按 E2 把它们**二分**：`有可计算谓词` vs `只有 checklist`；
3. 对"有谓词"的那一撮，按 E6 **先跑一次全仓存量**，再决定是否接线；
4. 新闸一律按 E4-b 带**放行记录**、按 E5-a 带**喂靶证据**。

⚠ **不要**跳过第 3 步直接写闸 —— 那正是 §B-2 里 FindBugs 的失败模式（先集成、后失去开发者信心）。

---

## 附录 D：team-lead 独立报告的通路状态（⚠ 同一工具的第二次测量）

team-lead 于本会话独立回报：`healthy 1/5` · `pool_collapsed` · duckduckgo/wikipedia/marginalia/mojeek
全 `breaker_open` · bing 返回噪声（relevance 0.007）。

⭐ **这与我的四次实测逐项一致** —— ⚠ **但它不是"独立通路"的印证**：那是**同一个搜索池、同一批引擎**的
第二次测量。⇒ 按 §B-4 第 1 栏与本文全文的判据，这属于 **"同一仪器二次读数"，不是三角测量**。
（本文把它记为**一致性**，⛔ 不记为**独立性**。真正独立的通路是内置 WebSearch、curl、wigolo fetch —— 那三条我实际用了。）
