# 先行工作对表（2026-11-06 · 只用标题/摘要级证据）

> ⚠ **证据等级**：本件每条只读了 **arXiv 摘要页**（两条逐字引在下面），⛔ **未读全文**。
> 引用进论文前必须补读正文，特别是「他们量了什么、没量什么」那一段。
> ⚠ **覆盖不足**：本次检索时引擎池 **2/5 健康**（dblp / openreview 熔断未恢复，semantic-scholar 429）
> ⇒ **「没找到」⛔ 不等于「不存在」**（本仓已踩过：把「搜不到」写成「没有文献」）。

---

## 1. 直接相关的六篇

| # | 文献 | 它做了什么 | 与本文的关系 |
|---|---|---|---|
| 1 | **PAL: Program-aided Language Models** — Gao et al., arXiv:2211.10435 | 让 LLM 只做「把题分解成程序」，**求解交给 Python 解释器**；13 个 BIG-Bench Hard 类任务 | ⛔ **本文的 C 臂就是 PAL**。「给个计算器就有 +98」**不是本文的贡献** |
| 2 | **Program-Aided Reasoners (better) Know What They Know** — arXiv:2311.09553 | 程序辅助不只提准确率，也提**校准** | 本文只量准确率，**没量校准** ⇒ 是缺口，可补 |
| 3 | **Language Models Don't Always Say What They Think** — Turpin et al., arXiv:2305.04388 | CoT 解释可以**不忠实**：加入未言明的线索会改变答案而解释不变 | 本文 §6.4「中间态是答案的影子」是它的一个**实例**，⛔ 不是新现象 |
| 4 | **Measuring Faithfulness in Chain-of-Thought** — Lanham et al., arXiv:2307.13702 | 方法：**对 CoT 做干预**（加错、改写），看预测怎么变；模型越大越不忠实 | ⭐ **本文的 `_s690`（尾部 vs 中位对扰动）与 `_s692`（两向确定性仪器测试）就是这套方法** ⇒ ⛔ 不能把「干预 CoT 看它变不变」当成我们的方法创新 |
| 5 | **Faithfulness as Information Flow** — arXiv:2605.24286 (2026) | 把忠实度定义为信息流，并**训练**忠实 CoT | 本文只诊断不训练；它给了「忠实度可以训」的对照面 |
| 6 | **Causal Chain of Thought: Mitigating Attention Leakage via Context Isolation** — arXiv:2610.31639 (2026) | CoT 步骤**未必因果驱动**答案；用上下文隔离缓解 | 与本文 §6.4 同向；它给的是**干预手段**，本文给的是**测量** |

### 逐字引（两条关键）

> **PAL（2211.10435）摘要**：「While LLMs seem to be adept at this sort of step-by-step decomposition,
> LLMs often make logical and arithmetic mistakes in the solution part, even when the problem is
> decomposed correctly. … offloads the solution step to a runtime such as a Python interpreter.」

> **Lanham（2307.13702）摘要**：「We investigate hypotheses for how CoT reasoning may be unfaithful,
> by examining how the model predictions change when we intervene on the CoT (e.g., by adding
> mistakes or paraphrasing it). … As models become larger and more capable, they produce less
> faithful reasoning on most tasks we study.」

---

## 2. 因此：本文**能**主张的与**不能**主张的

**⛔ 不能主张（已有先例）**
- 「给模型一个确定性计算器能显著提分」 —— PAL / program-aided 已立。
- 「CoT 的中间步骤可以不可信」 —— Turpin / Lanham / 2605.24286 / 2610.31639 已立。
- 「对 CoT 做扰动看答案怎么变」是方法 —— Lanham 已立；本文的扰动只是**在同一方法下的新用法**。

**✅ 可以主张（本次检索未见到同样的量）**
1. **通道律**：不是「忠实 / 不忠实」的二分，而是 `P(答案对 ∣ n_wrong = k)` 的**分段实测**
   —— `k=0` → 100%（83/83）· `k∈1..4` → 28.0% · `k≥5` → 0/15 ⇒ **吸收上限 = 4/20**（§6.13）。
   ⇒ 它把「不忠实」换算成**输出统计量对输入错误的容忍度**，这是可写进部署决策的量。
2. **增益的分解**：把一次部署增益拆成 **具现率 × 转写错误下存活概率**，并分别量（§5.1 / §6.6）。
3. **一个否定性的方法学结论**：在本面上「超越老师」是**题面伪影** ——
   老师失败族 = **信息赤字**，补一句 41 token 的口径后 60/60（§ 见 `finagent-teacher-failure-is-information-deficit-20261106`）。
   ⇒ ⛔ 「超越老师」的很多报告可能都是这一类，本文给的是**可复用的排除程序**（信息对等对照）。
4. **仪器纪律**：口径与落盘件不同长（`raw[:200]`、§6.15）、两个分母不许相减（§4）、
   配对判据必须有**双向**仪器自证（§6.14.1）。⚠ 第 4 条只是**工程规范**，⛔ 不是学术发现。

---

## 3. 待补（⛔ 本件没做）

- 六篇的**正文**都没读 ⇒ 「它没量 X」这类断言目前**只有摘要级证据**，⛔ 不能写进论文的 related work。
- 没检索 **金融/数值表格问答** 这个子领域（FinQA、TAT-QA 一类）——本文是金融面，那里可能已有「抄表 / 计算」的拆分。
- 没检索 **evaluation harness 截断/口径** 的既有讨论（§6.15 那一类问题在 LLM eval 社区是否已有系统研究）。
