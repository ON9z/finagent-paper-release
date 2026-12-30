# Paper 2 · Related Work · 2026-11-04 · 三槽已核 + 一槽 `[未核]`

> ⭐ **规矩沿用 Paper 1 的 `PAPER-SECTION-RW-related-work-20261103.md`（同一套纪律，⛔ 不是两套）**：
> **没亲自 `fetch` 打开的不许进稿**；每个槽只填**我在页面上读到的那句话**（原文摘）。
>
> ⚠ **证据分级，⛔ 不许混称**：`已开·摘要` / `已开·摘要+背景` / `未核`。
> ⚠ 本文与 Paper 1 的 `PAPER-SECTION-RW` **零重叠**（`grep` 实测：`Nijveen` · `41073-016` ·
> `Propagation of errors` · `retract`/`撤稿` · `aaai.70002` · `Auditing the Audit` · `2607.02586`
> 在 `docs/research/marathon-20261103/` 下**命中 0**）⇒ Paper 1 那 11 槽服务的是另外六条主张
> （蒸馏 · 提示敏感性 · 记忆 · 工具调用 · 金融基准 · 统计与成本），⛔ 本文不重复引用，也⛔ 不借它们的结论。

---

## RW.0 这一节要服务的三条本文主张

| # | 本文主张 | 它需要一个什么样的「前人位置」 |
|---|---|---|
| 1 | 生命周期量表在流转中会变质，且失效**不是「没量」** | 有没有人已经指出「**已经量到**的东西会在**记录层**变质」？ |
| 2 | 四条口径契约（单位 · 对象 · 代理 · **默认可复跑**） | 有没有人已经提出「一个数必须声明**它量的是什么**」？ |
| 3 | 四种机制 **M1–M4** | 有没有人已经给过「**审计自身会失效**」的分类学？若有 ⇒ 本文必须当场说清差别，⛔ 不许重复宣称 |

---

## RW.1 三个已核锚点

| 槽 | 服务于 | 文献 | 我读到的那句原文（逐字摘） | 状态 |
|---|---|---|---|---|
| `P2#1` | **M3** 撤回不传播 | Nijveen, H. *Propagation of errors in citation networks: a study involving the entire citation network of a widely cited paper published in, and later retracted from, the journal Nature.* **Research Integrity and Peer Review** (2016-05-03). DOI **10.1186/s41073-016-0008-5** | Results：「**directly citing articles is an important source of propagation of retracted research results. In contrast, in our case study, indirect citations do not contribute to the propagation of the retracted result.**」 | ✅ `已开·摘要+背景`（Springer 页，`http_status 200`） |
| `P2#2` | **C1 / C2** 单位与对象声明 | Afli, H. & Frank, M. *The Benchmark Is Not the Construct: Toward Distribution-Based Evaluation in NLP.* **Findings of EMNLP 2026**（ACL Anthology `2026.findings-emnlp.1992`） | 摘要首句：「**Current NLP evaluation often treats a scalar score on a fixed benchmark dataset as if it directly measured the construct the benchmark is intended to represent.** This Measurement-as-Instance paradigm is appropriate for a fixed evaluation configuration, but can suppress uncertainty, variance, and robustness when a single result is used to support broader capability or generalisation claims.」 | ✅ `已开·摘要`（ACL Anthology 页，`http_status 200`） |
| `P2#3` | **M1–M4** 分类学 | Li, Y., Fan, Z., Zhuang, Z. *Auditing the Audit: Five Failure Modes in Benchmark-Validity Audits.* **arXiv:2607.02586** [cs.LG]，v1 2026-07-01 | 摘要：「**We argue the audits are themselves fragile: their conclusions can be silently manufactured by implementation details that readers cannot see in the reported numbers.** We name five classes of pipeline failure and demonstrate each in a self-audit over safety benchmarks and open-weight instruction-tuned models.」；自述「**F1--F5 is an illustrative, deliberately non-exhaustive starting taxonomy -- not a comprehensive partition of audit failures**」；自述证据规模「**a single two-model, five-benchmark case study**」 | ✅ `已开·摘要`（arXiv abs 页，`http_status 200`） |

---

## RW.2 与最近邻居的具体差别（审稿人最可能追问的五条）

### Q1 「记录会变质 —— Nijveen 已经证明错误沿引用传播，你的新东西是什么？」

三层，缺一层都答不住：

1. **对象不同**：他们量的是**期刊引用网络里的被撤稿文章**；本文量的是**一个项目自己的 15 面台账里的格子**。
   后者**没有撤稿基础设施** —— 没有 retraction notice、没有 DOI 状态位、没有下游订阅者。
2. **要观测的量方向相反**：他们数「错误**传播了多少**」；本文数「有多少下游文档**没带上那句订正**」。
   同一枚硬币的两面，而两面的分母不同。
3. ⚠ **他们的结论给本文划了界（这一层必须写，否则是过度引用）**：他们**实测直接引用传播、间接引用（在其单案例里）不传播**
   ⇒ 本文的 M3 实例必须逐个核对「这句话是**直接**引用了那个数，还是转了三手」；
   ⛔ 本文**不得**由此推断「链条越长越会传」—— 那是与他们相反的方向。

⇒ **新东西不是「传播存在」**（他们已有），而是「**在一套自己写、自己审、自己引的内部记录体系里，同一机制照样成立，
且没有任何闸会响**」—— 因为撤稿基础设施本来就不存在。

### Q2 「你的四条契约和 Measurement-as-Distribution 有区别吗？」

- **他们的问题**：一个基准上的**标量分数**，配不配代表那个**构念**？答「不配，要报分布」，补救 = **分布化评测协议**。
- **本文的问题**：一个**已经量出来的数**，配不配被写成「**这一面的读数**」？补救 = 四条**声明契约**，⛔ 不是新的评测协议。
- **关键差别在位置**：他们在**测量之前与之中**（一次测量该怎么设计）；本文在**写入记录的那一格**（这一格该不该收这个数）。
- ⚠ 本文**不**提出任何分布化方法，也**不**评价他们的协议 `𝒫 = (𝒞, G, 𝛷, E, R)` —— 那是他们的贡献。
- ⚠ 他们是**position paper**（自述）⇒ 正确的定位是「把一个**已被论证**的测量学立场，落到**台账格子**这一粒度上」，
  ⛔ 不是「提出一个更强的测量学框架」。

### Q3 「Auditing the Audit 已经有五类失效了，你的四类和它是什么关系？」

⚠ **这是最危险的一条 —— 必须主动写，否则会被判为重复。**

1. **同**：都是「**审计自身会失效**」；都给**分类学**；都**拒绝出 confirmatory 判决**；都是**单案例**规模；都**自述非穷尽**。
   ⛔ 这五条相同点一条都不许省略或淡化。
2. **不同（可辩护的那一条）**：他们的五类发生在**测量管线里** —— 数字**还没生出来之前**（扰动生成 · 判分 · 汇聚 · 阈值）。
   本文的 **M1 / M2 / M3 全部假设那个数在被写下的那一刻是对的**，失效发生在它**成为记录之后**。
   ⇒ 一句话：**他们管「数怎么生出来」，本文管「数生出来之后怎么活着」。**
3. ⚠ **M4 不在这条线上，必须单独交代**：自派生根是**仪器**失效，与他们的
   「implementation details silently manufacture conclusions」**同类**。
   ⇒ 本文对 M4 的主张**不是「这一类存在」**（他们已说），而是两件更窄的事：
   ① 这类失效**会把一条已有判决降级成「判不了」，且全程不报错**，且自报原因读起来像**数据**问题；
   ② 对应一条**可写的契约 C4**：判据件**不带任何记忆中的参数**也要跑出同数。
4. ⚠ **不宣称 4 是一个划分**。与他们一样，本文的分类学是**示例性、非穷尽**的；
   本文只说「在**这一张表**上，这四种都实际发生过」，⛔ 不说「失效只有这四种」。

### Q4 「只有一张表、一个项目，泛化性在哪？」

⛔ 不辩解，只把主张的范围写死：本文主张的是
「在**这一张**由作者**自己逐面审过**的表上，一天后逐面重跑，**14 面里 2 面没过**」；
⛔ **不主张**「任何生命周期表都以 14% 的比率失效」。他们的单案例写法（`a single two-model, five-benchmark case study`）
是同一档次的边界写法，本文与之对齐。

### Q5 「M3 你怎么知道那个数真被撤回过，而不是你记错？」

撤回文字是**逐字引用**的（`docs/audit-20261023/exam-anatomy-audit.md` §⑥），
且给出了**两个复核口径都得不到 120/240**（三级名口径 **240/240**、名字出现口径 **0/240**）
⇒ 不是「我记错」，是「两个正确口径的算术结果**都不等于**那个正在流通的数」。

---

## RW.3 本文不主张的（⛔ 防审稿人误读，可直接进正文）

1. ⛔ 不主张本文的分类学是穷尽的，也⛔ 不主张 M1–M4 是唯一划分。
2. ⛔ 不主张「生命周期表普遍以 14% 的比率失效」—— 单表、单案例。
3. ⛔ 不提出新的评测方法（分布化是 `P2#2` 的贡献）。
4. ⛔ 不主张「审计无用」—— 主张是**审计需要一个关于记录本身的契约**。
5. ⛔ 不与 Paper 1 互借结论（见骨架 §6）。
6. ⛔ 不主张 M3 意味着「引用链越长越会传」—— `P2#1` 的实测是**间接引用没有传播**。

---

## RW.4 `[未核]` 清单（⛔ 不进稿）

| 项 | 状态 | 我做过什么 | 为什么放弃 |
|---|---|---|---|
| *Reproducibility in machine-learning-based research: Overview, barriers, and drivers*（检索结果称 AAAI 2025，DOI `10.1002/aaai.70002`） | ⛔ **未核** | `fetch` **两次**：`https://doi.org/10.1002/aaai.70002` 与 `https://onlinelibrary.wiley.com/doi/10.1002/aaai.70002`，**两次都是 `blocked_by_challenge`**（bot 挑战页无法自动通过）；再检索找替代源，引擎池 **1/5 健康**，返回的是词典页与 ABM 营销页 | **未取回任何正文**（只有搜索片段）⇒ 按本件规矩不进稿 |

⚠ **`P2#2` 的 DOI 一条独立记账**：检索结果给的 `10.18653/2026.findings-emnlp.1992` **缺 `/v1/` 段**；
补成 `10.18653/v1/2026.findings-emnlp.1992` 后 `doi.org` **仍返回 `404 DOI Not Found`**
⇒ **该 DOI 未在 DOI 系统注册**。⇒ 正文按 **ACL Anthology URL** 引用（我读的就是那一页），⛔ **不写 DOI**。
（对照组：Paper 1 的 `#6` Hua 等 EMNLP 2025 的 DOI `10.18653/v1/2025.emnlp-main.1006` 是可解形式
⇒ 说明 `/v1/` 是 ACL 的常规形状，而这一篇**两种写法都不存在**。）

---

## RW.5 检索核对表（可复现：谁 · 在哪 · 读到什么）

**工具**：`mcp__wigolo__search` + `mcp__wigolo__fetch`。三个锚点全部 `fetch` 过原页，读的是**页上的文字**，⛔ 不是搜索片段。

| 槽 | 检索式（关键词变体） | 引擎健康度（当次） | 取回方式 |
|---|---|---|---|
| `P2#1` | `reproducibility ML experiment records measurement validity` 等 5 个变体（`category=papers`） | **2/5**（arxiv 软超时、semantic-scholar 429、dblp 返回 HTML、openreview 超时） | 定向 `fetch` `doi.org/10.1186/s41073-016-0008-5` → Springer 页，`fetch_method: browser` |
| `P2#2` | 同上 | 同上 | `fetch` `aclanthology.org/2026.findings-emnlp.1992/`，`fetch_method: http` |
| `P2#3` | 同上 | 同上 | `fetch` `arxiv.org/abs/2607.02586`，`fetch_method: browser` |
| 替代源（失败） | `Reproducibility in machine-learning-based research overview barriers drivers` 等 3 个变体 | **1/5**（仅 bing；其余 `breaker_open`／`soft-deadline timeout`；`degraded: true`，`pool_collapsed`） | 无可取结果 |

⚠⚠ **阴性结果的强度上界（Paper 1 `R.6` 那条判据，原样继承）**：
本文**没有找到**关于「逐面审计一张**生命周期覆盖台账**」的先例 ——
这句话的强度上界只是「**我这几个引擎、这几个词，在这一次没有返回**」，
⛔ **撑不起「无先例」四个字**。当次引擎池自报 `healthy 1/5`、`degraded: true`、`pool_collapsed`。
⇒ 正文若写，只能写「**本次检索中未返回**」，且**必须同时写出池的健康度**。

---

## RW.6 记账

- `measured_at` = **2026-11-04 02:50**（`datetime.datetime.now()` 读，**与本次写入同一条命令**）。
- 三个锚点**全部由我本人 `fetch` 打开**，`http_status` 均为 **200**；无一条来自搜索片段。
- 一条 `[未核]`（Wiley，两次 `blocked_by_challenge`），**零次转述进稿**。
- ⛔ 与本轮 `lit-sweep` 式转述表**零交集**：本文这一节**没有**任何一条来自「别人交回的表」。
