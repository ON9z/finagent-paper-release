# 「师生净差是 prompt 伪影」这条发现的先行工作盘点 — 2026-11-05 13:36

> 五阶段循环的 **b 步（外部检索）**。目标 = 判 `WHY-NO-SURPASS-YET-20261105.md §1` 那张
> **三行符号翻转表**（裸 +237 → 等长占位 +245 → NORM −40）**是不是新东西** ——
> 它决定这条能不能作为论文的贡献。
>
> ⚠ **本件只报「这次检索命中了什么、没命中什么」，⛔ 不报「文献里没有」**（准则 07）。
> 检索式与命中数逐条写在 §1，可复跑、可被更强的检索推翻。

---

## §0 一句话

6 条检索里 **2 条通路退化到不可用**（wigolo 只剩 Bing，返回词典页），
**4 条 arXiv 摘要域查询可用**。命中的三条最近先行工作分别覆盖了
「prompt 敏感性大」·「prompt 长度是评估混淆量」·「自蒸馏里 teacher 就是同模型的另一个 prompt」——
⭐ **但没有一条把「等长安慰剂臂」用作师生配对比较的识别策略**，也没有一条报过净差**符号翻转**。

---

## §1 检索通路与命中（⚠ 逐条记录，含失败）

| # | 通路 | 检索式 | 结果 |
|---|---|---|---|
| 1 | wigolo `search`（category=papers） | 5 条变体：prompt sensitivity distillation / length-matched control / … | ❌ **0 条可用** · `engine_pool.healthy = 2/10` · arxiv breaker open · S2 429 · 返回词典页与 stablecoin 官网 |
| 2 | wigolo `search` | 4 条变体：prompt sensitivity Sclar / fair comparison budget-matched / privileged information / student exceeds teacher bound | ❌ **0 条可用** · `healthy = 1/5` · mojeek 403 · 返回剑桥词典 |
| 3 | arXiv API `abs:"prompt sensitivity" AND abs:"evaluation"` | — | ✅ 101 条命中，取前 20 |
| 4 | arXiv API `abs:"distillation" AND abs:"teacher" AND abs:"prompt"` | — | ✅ 422 条命中，取前 20 |
| 5 | arXiv API `abs:"student" AND abs:"teacher" AND abs:"outperforms"` | — | ✅ 1589 条命中，取前 15 |
| 6 | arXiv API `abs:"prompt" AND abs:"confound" AND abs:"evaluation"` | — | ✅ 100 条命中，取前 15 |

⚠ **这 4 条查询式是我选的**（准则 24：grep 只在猜对词时有效）⇒
它命不中 ≠ 不存在。⭐ 能说的只有「**以这 4 个词，没命中**」。

---

## §2 三条最近的先行工作（逐条：它做了什么 / 它没做什么 / 我们的差在哪）

### 2.1 Galeras — *Benchmarking Causal Study to Interpret LLMs for Source Code*
Rodriguez-Cardenas et al., **ICSME 2023**, arXiv:`2308.12415`

- **做了什么**：把 LLM 评估当**因果推断**问题处理，明确点名混淆量
  「confounding variables (e.g., **lines of code, prompt size**) that equally influence the accuracy metrics」，
  实测 `prompt size` 与准确率的相关 ≈ **0.412%**，并用 ATE ≈ 3% 度量 prompt 语义的效应。
- **没做什么**：这是**单模型**的准确率归因；混淆量的量级报成「相关性」，
  ⛔ 没有把混淆量做成**等长对照臂**去重跑一次完整比较；⛔ 没有师生配对结构。
- **我们的差**：⭐ 我们不是估计「prompt size 贡献多少方差」，
  而是**把它做成一条独立的对照臂**（202 字无意义填充，**双方同吃**），
  看**净差的符号会不会被它救回来**。答案是**不会**（+237 → +245）。
  ⇒ 这不是「混淆量有多大」，是「**混淆量排除之后，结论还在不在**」。

### 2.2 ReliableEval — *A Recipe for Stochastic LLM Evaluation via Method of Moments*
Lior et al., **Findings of EMNLP 2025**, arXiv:`2505.22169`

- **做了什么**：主张在**保义 prompt 扰动的空间**上做随机评估（method of moments），
  给出「需要重采样多少次 prompt 才有意义」的公式；实测 GPT-4o / Claude-3.7-Sonnet
  在单 prompt 报数下都有**实质的** prompt 敏感性。
- **没做什么**：它的扰动是**保义的**（meaning-preserving）—— 而我们的 NORM 那一句
  **恰恰是改义的**（点名了答案空间），⭐ 那是**处理**不是**噪声**。
  它建的是「单模型分数的置信区间」；⛔ 没有「两个模型差值的符号」这个对象。
- **我们的差**：⭐ **被检验的量不同**。它问「这个模型的分数稳不稳」，
  我们问「**这两个模型的净差稳不稳**」。后者对 prompt 的依赖**不可由前者推出** ——
  两个模型的分数可以各自都很不稳，而净差稳定；也可以各自都稳，而净差翻转（**我们观察到的就是这一种**）。

### 2.3 PBSD — *Preference-Based Self-Distillation*
Yu et al., arXiv:`2605.05040`

- **做了什么**：on-policy 自蒸馏里 **teacher = 同一个模型在另一个 prompt context 下**
  （「the same model serves as both teacher and student under different prompt contexts」），
  并指出这种自蒸馏「lacks the exploratory diversity provided by a genuine external teacher」。
- **没做什么**：它把这个结构当**方法**用（并试图修好它），
  ⛔ 没有把它当**混淆源**去审计「所谓 teacher 的优势有多少来自那个 context」。
- **我们的差**：⭐ 我们给这个结构**做了定量分解**：
  同一对模型，NORM 那一句给老师 **+264**（412→676）、给学生 **−13**（649→636）。
  ⇒ 「teacher」这个角色在本题上**几乎完全由 prompt context 造出来**，
  而这正是 PBSD 那一句「lacks diversity」的**强形式**，只是它是定性的、我们是配对的定量。

### 2.4 另外两条（次要，但会在 related work 里出现）

- **TP-Eval**（arXiv:`2410.18071`, 2024）：MLLM 评估里「不同模型对不同 prompt 有不同偏好，
  同一个 prompt 用于所有模型会造成 **evaluation bias**」。
  ⇒ 这是「**给双方同一个 prompt 才公平**」的直系依据，⭐ 我们的 X-D 臂（488 vs 494, p=0.286）
  就是在执行这条原则。⚠ 但它是**多模态 + 图像**，且没做净差符号。
- **K2P**（arXiv:`2609.38898`, 2026-09）：无标签 KD 到 prompt，明确写
  「agreement with the teacher can reward **shared mistakes**」。
  ⇒ 与我们的「老师本身的 312 道错里 279 道是同一个分类缺口」同族，但它是**方法**，不审计净差。

---

## §3 ⭐ 我们的位置（一句话，可直接进论文贡献段）

> 已有的 prompt 敏感性工作度量的是**单模型分数的方差**（ReliableEval）或**混淆量的相关强度**（Galeras），
> 自蒸馏工作把「teacher = 同模型 + 不同 prompt context」当作**方法**来用（PBSD）。
> ⭐ **我们把它当作识别问题**：在**同一批题、同一对模型**上，用**等长安慰剂臂（双方同吃 202 字填充）**
> 把「长度」这条替代解释排除掉，然后观察到**净差的符号翻转**
> （+237 → +245 → **−40**），从而把「学生超越老师」这条结论**归零为口径伪影**。

⭐ **等长安慰剂臂**是这条的**方法学杠杆**，也是我认为最可能是新东西的那一件：
它不是「再多加一个 prompt 变体」，而是 ⭐ **一个专门用来杀死「字多就好」这个替代解释的对照臂**，
且它**必须双方同吃**才有意义（只给一方加 = 又制造一个新的不对称）。

---

## §4 ⛔ 本件不说的（引用时必须带上）

- ⛔ **不说「文献里没有这个」**。§1 的 4 条查询式是我选的，且 wigolo 的两条通路**完全退化**。
  正确的话是：「**本次 4 条 arXiv 摘要域查询未命中**」。
- ⛔ **不说「我们第一个」**。要做这个断言，必须先有一次**系统检索**
  （至少：arXiv 全字段 + OpenAlex + Semantic Scholar + ACL Anthology，且检索式预注册）。
  ⚠ 当前 S2 是 429、OpenAlex 只在第一次通路上出过 34 条（未逐条读）。
- ⛔ **不把 §2 的三条写成「他们做错了」**。他们各自的对象与我们不同，不是错，是**不同的问题**。
- ⚠ **Galeras 那个 0.412% 是它的读数，不是我们的**（准则 02：转述必须标转述）。

---

## §5 复跑

```bash
# arXiv API（无需 key，返回 Atom XML）
curl -s 'http://export.arxiv.org/api/query?search_query=abs:%22prompt%20sensitivity%22%20AND%20abs:%22evaluation%22&max_results=20&sortBy=relevance'
curl -s 'http://export.arxiv.org/api/query?search_query=abs:%22distillation%22%20AND%20abs:%22teacher%22%20AND%20abs:%22prompt%22&max_results=20&sortBy=relevance'
curl -s 'http://export.arxiv.org/api/query?search_query=abs:%22student%22%20AND%20abs:%22teacher%22%20AND%20abs:%22outperforms%22&max_results=15&sortBy=relevance'
curl -s 'http://export.arxiv.org/api/query?search_query=abs:%22prompt%22%20AND%20abs:%22confound%22%20AND%20abs:%22evaluation%22&max_results=15&sortBy=relevance'
```

⚠ 本次实际走的是 `mcp__wigolo__fetch`（同一 URL），`http_status=200`，
`content_hash` 分别 `0a922849…` / `64bf9eb5…` / `35b61b5d…` / `aae9ace3…`。

---

## §6 检索通路本身的状态（⚠ 这是一条独立的问题，不进论文）

`wigolo` 的 `engine_pool` 两次调用分别是 `healthy 2/10` 与 `1/5`，
`arxiv` / `dblp` / `openreview` / `duckduckgo` / `wikipedia` 全部 `breaker_open`，
Semantic Scholar **429**，mojeek **403**。
⇒ ⭐ **可用的学术检索面几乎只剩 arXiv API 一条**。
⚠ 这意味着：**任何基于 wigolo search 的「文献里没有」结论都不可信**，
因为它量的主要是「引擎活着没有」。
