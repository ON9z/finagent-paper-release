# 核验：oracle Sharpe 35 通过 DSR/PBO 这条主张

**核验日期**：2026-09-23
**被核主张**（用户 2026-09-23 21:5x 给出）：
> 「*What survives honest evaluation?* 中泄露 oracle Sharpe 35 仍通过 Deflated Sharpe 和 PBO」

**标注约定**：每条标 `【实测】`（我自己拉的/我自己算的）/ `【转述】`（我读到别人这么说，未逐字核）/ `【拉不到】`/ `【推断】`（我从实测推的，未实测）。

---

## 0. 结论速览（先给判决）

| 主张成分 | 判决 |
|---|---|
| 论文存在、是我拉到的这篇 | ✅ **成立** `【实测】` |
| 「a deliberately leaky oracle posting a Sharpe ratio of **35**」 | ✅ **逐字属实**（abstract 原文）`【实测】` |
| 「survives **Deflated Sharpe**」 | ✅ **属实且稳健**——DSR=1.00，我按论文自己的 Eq.2 **独立复算**，N 从 1 到 10⁹、试验 Sharpe 离散度从 0 到 5.0，DSR 恒为 1.000000 `【实测】` |
| 「survives **PBO**」 | ⚠️ **论文这么写了，但正文没有这条证据，而且论文自己的 PBO 构造把 oracle 排除在外** —— 详见 §2.2。**方向上有理论支持，形式上属「断言未列表」**`【实测】` |
| 「DSR/PBO 抓不住**这类**泄露」 | ✅ **成立**，且另有独立复现 `【实测】` |
| 用户的下游推论「统计校正救不了 **LLM 记得答案**」 | ⚠️ **论文没测这个**。论文测的是**特征空间未来函数**（tomorrow's return），不是**训练窗记忆**。推论方向被论文自己写的**前提**支持（见 §6），但**是外推，不是这篇的结论** `【实测】` |

**一句话**：主张**属实**（abstract 逐字），但比用户复述的**范围窄**——它证的是「统计校正对**被污染的信息集**失明」，不是「统计校正对 LLM 记忆失明」。而**论文自己给的解法是架构性的**（把未来函数移出 agent 可选特征空间），**不是**统计校正。

---

## 1. 这篇论文到底是什么

`【实测】`

| 字段 | 值 |
|---|---|
| 标题 | *What survives honest evaluation? Leakage-safe, search-aware assessment of LLM-driven trading strategy discovery* |
| 作者 | **Eray Gençay**（单作者） |
| arXiv ID | **2608.27734**（v1，**Thu, 27 Aug 2026 21:50:28 UTC**，全文 HTML + PDF 均已拉到本地） |
| arXiv 分类 | `q-fin.ST`（Statistical Finance） |
| arXiv 备注 | **无 comments 字段；无 journal_ref；只有 v1** |
| DOI | `10.48550/arXiv.2608.27734` |
| **Venue** | ⚠️ **走 OpenAlex 核**：`primary_location.source.display_name` = **"arXiv (Cornell University)"**，`type = repository`，`is_oa=True`，**`is_core=False`，`is_in_doaj=False`**；work `type = preprint` ⇒ **没有任何期刊/会议 venue，是纯预印本** |
| OpenAlex ID | `W7171064646`；`cited_by_count=2`；`publication_date=2026-07-25` |
| 日期分歧 | OpenAlex 记 **2026-07-25**，arXiv v1 记 **2026-08-27** `【实测，两处不一致，未进一步定性】` |
| 作者身份 | ⚠️ OpenAlex `raw_author_name.search:"Eray Gencay"` 返回 8 条**全部无关**（SAN 配置、金属材料、兽医）⇒ **姓名碰撞，无可信作者档案**。`【实测】` 不做进一步推测。 |

**OpenAlex 的 2 条「引用」不是第三方**：

`【实测】` 两条都是同一作者自己的 Zenodo companion preprint：
- 《*Can a search hold its own bar? In-loop deflation and its exploits in autonomous strategy discovery*》
- DOI `10.5281/zenodo.21824826` / `10.5281/zenodo.21824827`
- 作者 = **Eray Gençay**（同一人），issued **2026-08-06**，publisher Zenodo，type article
- 摘要自称："Preprint of a manuscript submitted for publication"；代码/数据 artifact 另存 `10.5281/zenodo.21725589`
- 小疑点：Zenodo 记 2026-08-06 **早于** arXiv v1 的 2026-08-27，而 OpenAlex 说它 *cites* 这篇 `【实测，方向存疑，未核】`

⇒ ⚠️ **截至核验时，这篇论文没有任何第三方公开回应**（§4）。

---

## 2. 主张的原文

### 2.1 Abstract（逐字）`【实测】`——**「35」和「DSR + PBO」都在**

> "First, the agent can only act through registry-validated tools whose feature space excludes look-ahead by construction; **we show that this guardrail is not redundant with statistical correction: a deliberately leaky oracle posting a Sharpe ratio of 35 survives Deflated Sharpe and probability-of-backtest-overfitting testing completely.**"

⇒ ✅ **与用户复述一致**：「Sharpe 35」对、「通过 Deflated Sharpe」对、「PBO」这个名词也在同一句里。

**全文另外四处复述（逐字）** `【实测】`：
- 贡献列表：> "(i) **Deflation does not catch leakage: a planted oracle with a Sharpe ratio of 35 passes every statistical test**, so the two guardrails are complementary, not substitutes."
- 结论段（§8）：> "They also expose a limit of statistical correction: **a planted look-ahead oracle survives deflation at a Sharpe ratio of 35**, which is our argument for treating leakage-safety as structural."
- 局限对比（§7）：> "a sufficiently contaminated information set **survives statistical deflation entirely (DSR = 1.00 at Sharpe 35)**"
- 正文 §6.1：> "the oracle posts a **design Sharpe ratio of 34.7**, an evaluation Sharpe of 51.5, and a **DSR of 1.00**."

### 2.2 ⚠️ 但「PBO」这半句：正文没有证据，且 oracle 被排除在 PBO 总体之外

`【实测】`——这是本次核验**最实质的新发现**，请重点看：

**(a) E1 的表里没有 PBO 列。** 我直接解析了 arXiv HTML 的 `<table>` 原始结构（不是文本转写），Table 2 的列头**恰好三个**：

```
| Arm | Design SR | Eval SR | DSR |
| Look-ahead oracle (unsafe) | 34.7 | 51.5 | 1.00 |
| Buy-and-hold (equal-weight) | 1.15 | 0.60 | 0.99 |
| SPY buy-and-hold | 0.98 | 0.67 | 0.97 |
| Random floor | 0.06 | −0.09 | 0.46 |
| Momentum L/S (safe) | −0.07 | 0.01 | 0.35 |
```

**全文所有 PBO 数值**（我逐条 grep 过）：0.83(E2)、0.11(E3 变体)、0.51(claude-sonnet-5)、0.91(E4 top-300)、0.80(E5)、0.01(E3 最佳发现)。**没有一个是 E1 / oracle 的。**

**(b) 论文自己的 PBO 构造，结构上容不下 oracle。** §4.2 逐字：
> "The candidate matrix contains the design-window return series of **every ledger entry**, so the column count equals the trial count **by an enforced invariant**."

而 §4.1 与 §6.1/Table 2 表注都明说 oracle **被排除在 trial ledger 之外**：
> "Deliberately planted demonstration arms (the E1 oracle) **are excluded** so that their pathological Sharpe ratios cannot distort the deflation of honest arms."

⇒ **oracle ∉ ledger ⇒ oracle ∉ PBO 候选矩阵 ⇒ 论文这套系统里 oracle 的 PBO 值不可定义。** abstract 里「survives ... PBO testing completely」**没有任何列表数字支撑**。

**(c) 但方向上，这半句大概率是对的** `【推断】`：PBO(CSCV) 是**名次翻转**概率——`PBO = P(λ≤0)`，即「样本内赢家在样本外掉到中位数以下」的概率。泄露若**在样本外依然成立**（本文的泄露是「明天的收益」，OOS 当然照样成立），赢家**保住名次** ⇒ λ→+∞ ⇒ PBO→0 ⇒ **PBO 判它「不过拟合」= 放行**。论文自己在 E3 讲过同一机制（原文）：
> "**PBO is low here (0.01): the winner keeps its rank among the mostly losing candidates out of sample** while losing its absolute edge"

⇒ 判决：**「通过 DSR」= 有据且我复算过；「通过 PBO」= 论文断言、机制说得通、但没有列表证据、且按论文自己的不变式 oracle 不在 PBO 总体里。** 用户复述把这两半句并列成同等强度的事实，**前半句比后半句硬**。

### 2.3 我自己按论文 Eq.2 复算（不是转述论文的数）`【实测】`

论文 Eq.2（逐字拉到）：
> SR*₀ = √V · [ (1−γ)·Φ⁻¹(1 − 1/N) + γ·Φ⁻¹(1 − 1/(Ne)) ]，γ = Euler–Mascheroni，V = 各次试验 Sharpe 的方差，N = 试验数

我用 design SR=34.7、T≈1259（2017–2021 五年日频），per-obs SR = 34.7/√252 = 2.186，**t ≈ 77.6**，扫了 N 与 √V：

| N | √V（试验 Sharpe 的 sd，年化） | 阈值（年化） | DSR |
|---|---|---|---|
| 1 | 0 | 0.00 | **1.000000** |
| 5 | 0.5 | 0.596 | **1.000000** |
| 102 | 0.5 | 1.269 | **1.000000** |
| 102 | 2.0 | 5.075 | **1.000000** |
| 10⁶ | 0.5 | 2.434 | **1.000000** |
| 10⁹ | 5.0 | 30.452 | **1.000000** |

⇒ 即便把 N 抬到 **10 亿次试验**、把试验间 Sharpe 离散度抬到**年化 5.0**（荒谬地大），阈值也只有 **30.45 < 34.7**，DSR 仍是 1.00。要够到 34.7，在 N=10⁶ 时需 √V = **7.1**（年化试验 Sharpe sd = 7.1）。

**结论**：DSR=1.00 **不是**「oracle 被排除出 ledger 所以 N 太小」造成的假象——**无论 N 取 1 还是 10⁹ 都是 1.00**。这半句**独立复算通过**。

---

## 3. 论文实际主张什么能挡住泄露？

`【实测】`——**架构性措施，不是统计校正，也不是时间轴**。

1. **registry-validated tools / 受校验的动作面**（abstract + §3.2 + Fig.1）：
   > "the agent can only act through **registry-validated tools whose feature space excludes look-ahead by construction**"
   > "**look-ahead features are not in the agent-selectable registry**"
   E1 的 oracle 是**绕过 agent 路径**手工植入的配置臂——原文：> "E1 plants it in a literal configuration arm, **something the agent path cannot do**"

2. **把两条修正写进「平台的类型系统」而不是写进 prompt/约定**（§7）：
   > "both belong in **the type system of the platform**, the agent-selectable feature registry and the single evaluation entry point, **rather than in prompts, conventions, or reviewer trust**"

3. **完整 trial ledger + 单一评测入口** 让 N 是真值（这是另一半，管搜索强度，不管泄露）：
   > "the ledger is complete by construction"
   > "**the trial count entering the correction must be the true one**, which is precisely what a validated action surface feeding a complete ledger guarantees"

4. **三者是互补而非替代**：> "Deflation corrects for selection among **honestly computed** backtests; it has **no mechanism against a strategy whose information set is contaminated**"

⚠️ **作者自己划了边界**（§6.1，逐字）——这句对下游极重要：
> "The oracle is **a proof by counterexample: an intentionally extreme contamination that bounds what any statistics-only defense can catch, not a model of the subtler alignment errors that produce leakage in practice.**"

⇒ 作者明说 oracle 是**极端上界**，**不是**现实泄露的模型。用户把它当成「现实泄露的代表」是**放大**了。

---

## 4. 反例 / 分歧

`【实测】` **没有找到任何第三方反驳。** 搜索覆盖：arXiv、OpenAlex 引用图、Semantic Scholar（429 限流，未取到）、Crossref、网页搜索（多关键词，含「critique / rebuttal / review / debunk」）。OpenAlex 的 2 条引用**全部是同一作者自己的 Zenodo companion**（§1）。

- ⚠️ **搜索局限**：该作者/标题在通用搜索引擎里几乎没有足迹（arXiv v1 距今约 1 个月，未发表）。**「没找到反驳」≠「不存在反驳」**——这是一个**负结论**，通路受限（wigolo 全挂 + 无索引足迹），仅供参照。
- **没有找到任何主张「DSR 在某口径下确实能抓住泄露」的论文。** 找到的是**同向收敛**证据：

**收敛证据 1——独立实现、独立数据（实测其 README）**`【实测】`
`eslazarev/purged-cross-validation`（`purgedcv`）做了一次对照实验：构造一个**没有任何特征能预测**的目标，比较朴素 shuffle KFold 与 PurgedKFold 的样本外 R²：

| model | naive shuffled KFold R² | PurgedKFold R² |
|---|--:|--:|
| predict-the-mean（参照） | −0.01 | −0.13 |
| k-NN | **0.83** | −1.48 |
| RandomForest | **0.91** | −1.87 |

> "Train/test label overlap: **100% under naive → 0% under PurgedKFold**."
> "Naive CV reports R² ≈ 0.83–0.91 on a target **nothing can predict**. That is pure leakage from the overlap."

⇒ **统计分数对泄露完全不报警**（R²=0.83~0.91 在零信号目标上），只有**结构性** purge 才消掉它。这是与 Gençay 同向的**独立复现**，只不过场景是监督学习的 CV。

**收敛证据 2——同期同题的另一队**`【实测】`
arXiv **2608.23808**《*Equity Strategy Backtesting: Luck or Edge? The MinervaScore as a Statistical Robustness Grade*》（Santoni, Jouanne, Scullin；2026-08-24；359,062 条生产回测记录标定）。它把 DSR/PBO/SPA/MinTRL + regime 稳定性打成复合分，并说：
> "it remains **close to the corrected DSR-alone baseline**"
> 预注册实盘检验：> "no significant forward relationship... (Spearman rho_s = 0.013, one-sided permutation p = 0.40)"

⇒ **不同团队、独立数据**：把 DSR 加厚成复合分，**相对 DSR 单指标几乎没有增益**；且**实盘前向预测不显著**。这不反驳 Gençay，反而说明「统计校正这一族」的天花板不高。

---

## 5. 顺带核的两条

### 5.1 「Purged K-Fold + embargo（匹配 label horizon H）」

| 项 | 结论 |
|---|---|
| 出处 | **Marcos López de Prado,《Advances in Financial Machine Learning》, Wiley 2018, 第 7 章「Cross-Validation in Finance」§7.4**（7.4.1 Purging / 7.4.2 Embargo / 7.4.3 The Purged K-Fold Class）`【实测：OpenAlex 确认书目存在——2018, type=book, author=Marcos López de Prado, cited_by=360；章节结构由多来源一致确认】` |
| 是不是 López de Prado 原话 | **是他的概念，且他是原始出处**。⚠️ 但**本书原文 PDF 我拉不到**（两个 host 均 `getaddrinfo failed` / HTTP 000）⇒ **逐字引用属 `【转述】`，不是我实测的原文**。 |
| ⚠️ 「**匹配 label horizon H**」这个括号 | **口径混淆，须纠正**。原书里**两个量不是一回事**：<br>• **purge**：删掉**标签在时间上与测试集重叠**的训练观测——这个跨度**由 label horizon 决定**（`Training End ≤ Validation Start − h`）✅ 与用户括号吻合<br>• **embargo**：另外删掉测试集**紧邻之后**的训练观测，跨度 `h` 书中写作**很小的比例**（转述：`h ≈ .017`，约 1.7% 的 T），用来处理序列自相关 `【转述】`<br>⇒ 「匹配 label horizon H」**准确描述的是 purge**；把它同时安到 **embargo** 上是**混为一谈**。 |

**同向侧证（代码级）**`【实测】`：`hudson-and-thames/mlfinlab` 的 `PurgedKFold.__init__` 参数名就是 **`pct_embargo: float = 0.`** —— "*Percent* that determines the embargo size"，**是百分比，不是 horizon**。

### 5.2 「registry-validated 工具 + 隐藏测试区」

`【实测】` **两个出处，是两个不同东西**：

| 措辞 | 出处 |
|---|---|
| **registry-validated tools**（英文原词） | ✅ **本论文（Gençay, arXiv 2608.27734）**——§3.2 / Fig.1："the agent acts only through **registry-validated tools**"；"**look-ahead features are not in the agent-selectable registry**" |
| **隐藏测试区**（中文原词） | ✅ **`khakhasshi/LLM_QUANT_FACTORY` 的 README，逐字命中**——<br>README 原文：> 「为每个研究任务冻结市场、数据可见范围、探索区、滚动验证区和**隐藏测试区**。」<br>另：> 「LLM 可以提出组合假设和解释边际贡献，但**不能越过确定性门禁、直接批准策略或读取隐藏测试指标**」<br>相关：> 「类型化表达式树、**字段白名单**、信号时点和**未来函数检查**」、「在同一**冻结因子注册表**上运行」 |
| | 仓库：`khakhasshi/LLM_QUANT_FACTORY`（66 stars，"Auditable multi-agent A-share factor research..."）`【实测：GitHub API】` |

⇒ ⚠️ 用户把「registry-validated 工具」与「隐藏测试区」当**同一句**来引，实际**分属两处**：英文范式（工具注册表）来自 Gençay 论文，中文实现（隐藏测试区）来自 LLM_QUANT_FACTORY。**LLM_QUANT_FACTORY README 里没有 "registry-validated" 字样**（英文 grep 零命中），它用的是「冻结因子注册表 + 字段白名单 + 确定性门禁」。

---

## 6. 下游：这对本项目 ④ 层（DSR 硬闸 + PBO）意味着什么

⚠️ **本节把论文结论外推到本项目，属 `【推断】`；我只读了代码，没有跑任何东西。**

### 6.1 论文的结论**确实**打到 ④ 层，但机制要说准

`【实测】` 本项目 ④ 层现状（只读）：
- `src/agent/factor_backtester.py:215` `DSR_N_TRIALS = 44`，`:981` `n_trials = DSR_N_TRIALS`（**固定常数**）
- 同文件常量注释写明：**原先**用的是全局单调计数器 `factor_trial_count.json`（实测到 **386**），**09-17 因「判决非确定性」被有意改成常数**，理由是「同一因子同一口径，判决不该取决于历史跑过多少次回测」，并把 386 定性为「**对因子过度惩罚**」
- 阈值 `_DSR_MIN_PROB = 0.95`，fail-closed
- `src/agent/backtest_overfit.py:49` `pbo_single`，`:96` 判 `oos_mean <= 0 or np.sign(oos_mean) != np.sign(is_mean)`

**论文对这一层的两条命中**：

1. **最轻的一条（但论文说得很直白）**：论文 §4.1 说 N **必须来自记录的账本**，> "**rather than from an author's estimate**"。
   本项目的 `DSR_N_TRIALS = 44` **正是**一个手工维护的常数（与 `len(FACTORS)` 用回归测试同步）。它**主动丢弃**了真实搜索历史（386）。项目这么做的理由是**判决确定性**（可辩护），但代价是：**N 不再是「搜索实际发生的次数」**。项目自己的注释也承认另一口径是 `len(FACTORS) × 3`（即 132）——**两个口径都不是「真值」，都是估计**。

2. **重的一条（论文的核心）**：DSR/PBO 是**选择偏差**工具，对**被污染的信息集完全失明**。本项目 ④ 层的输入是**已算好的日频收益序列**——它**看不见**这条序列是怎么被想出来的。若候选策略的**产生过程**用到了未来信息（LLM 记忆、prompt 里塞了答案、研究员人工挑过），回测本身**时点干净、逐笔真实**，④ 层**没有任何仪器能感知**。

### 6.2 用户的下游推论：方向成立，但**不是这篇的结论**

用户推论：> 「统计校正救不了『LLM 记得答案』」

- ✅ **方向被论文自己写的前提支持**（§7 逐字）：> "the requirement it expresses is domain-independent: **the trial count entering the correction must be the true one**"
  ⇒ 若 LLM 的先验已隐性筛选过假设空间，**真实的 N 是不可观测的**（远大于账本 N）⇒ **DSR 的前提不成立** ⇒ 校正失效。**这是论文能支撑的最强推论。**
- ⛔ **但论文没有测记忆。** 我 grep 过 `memoriz|contaminat|training data|knowledge cutoff|pretrain|parametric`：**"contaminat" 的 3 处命中全部指那个植入的特征**（oracle 的 information set），**全文没有一处讨论 LLM 训练窗记忆/知识泄露**。E1 的泄露是 `tomorrow's return, available today`——一个**特征空间**的未来函数，**不是**「模型记得 2022 年涨了什么」。
- 🔻 **一条反向信号（用户可能没考虑到）**`【实测】`：论文跑了 **gpt-4.1 + claude-sonnet-5**，设计窗 2017–2021、评测窗 **2022–2025——全在两个模型的训练窗内**。如果「LLM 记得答案」真能变现，这里应该出东西。结果：> "**Neither vendor's hundred-candidate search produces a certifiable strategy**"。最好的一条 design SR 1.69、OOS 塌到 0.18。
  ⚠️ 但**这不构成反驳**：可能是**仅凭记忆产不出可认证策略**，也可能是**仪器太严**（作者自己说其中一条 "genuinely profitable out of sample" 仍未过闸）。**记忆有没有帮上忙，论文没做归因。**

### 6.3 ⚠️ 一个反直觉的连带后果：**论文的解药也救不了用户的问题**

论文的解是「把未来函数移出 agent 可选特征空间」。本项目确有注册表（`factor_library.FACTORS`）。
**但**：这个注册表管的是**特征空间**（不许用未来函数），**不管「假设是怎么被想出来的」**。一个 PIT 干净、时点合法的因子，**仍然可以是「因为 LLM 记得 2022 年发生了什么」才被提出来的**——注册表**拦不住**，因为它拦的是特征不是**提案分布**。
⇒ **照搬论文的架构修正，不能闭合「LLM 记忆」这个口子。** 用户的问题比论文的问题**高一维**。

### 6.4 附带发现（超出委派范围，**未测量**）

`【实测：代码】` `src/agent/backtest_overfit.py`：
- `:83` `embargo = max(1, int(n * 0.01))`（默认 = **样本的 1%**）
- **三个调用点全部不传 embargo**：`:159 pbo_single(s)`、`constraint_judge.py:508 pbo_single(np.asarray(net_w))`、`factor_backtester.py:1377 bo.pbo_single(_ov)`
- `:43` purge 范围 = `[lo-embargo, hi+embargo]`

`【推断，未测量】` 按 §5.1，purge 跨度须 **≥ label horizon**。本项目因子 horizon 到 h=60（见 `DSR_N_TRIALS` 注释里的 `h=60`），而 1% 的样本在 ~1250 个观测上 ≈ **12 天 < 60 天** ⇒ **本项目 CPCV 的 purge 可能短于 label horizon，训练/测试标签仍可能重叠**。
⚠️ **我只读了代码，没有跑任何实验去证明它真的咬到判决**。这条**不建议直接当结论**，建议单独立项量。附带一句：`:74-85` 另有一条 `n_eff` 一阶自相关调整（保守口径），**可能部分**抵消，**未核**。

---

## 7. 诚实边界

- ✅ **实测**：arXiv abs/HTML/PDF 全文（本地 `C:/Users/<USER>/vtmp/paper.pdf`、`ht.html`、`paper_html.txt`）、OpenAlex work + 引用图、arXiv `<table>` 原始结构、Zenodo DOI content-negotiation、GitHub API（LQF、mlfinlab、purgedcv）、本项目源码只读、DSR 数值复算。
- ⚠️ **转述（未逐字核）**：López de Prado 2018 第 7 章**原文句**（书 PDF 两个 host 全 `getaddrinfo failed`/HTTP 000）——含 embargo `h ≈ .017` 这个数。**章节结构**与**书目存在**是实测确认的，**具体句子的字面**不是。
- ⛔ **拉不到**：Semantic Scholar（HTTP 429）、Zenodo REST API（HTTP 000，改走 DOI content-negotiation 成功）、AFML 书 PDF。
- ⚠️ **负结论的通路局限**：「无第三方反驳」是**受限搜索**下的结论（wigolo fetch/crawl 全挂、search 退化；论文 1 个月新、无引用足迹）。**按规矩标为「未找到」而非「不存在」。**
- ⛔ **没做**：没有跑任何实验；没有验证 §6.4 那个 purge 跨度问题真的影响判决；没有核 OpenAlex 那条 citation 方向（Zenodo 08-06 早于 arXiv 08-27）。
- ⛔ **未采用**：wigolo fetch/crawl（Playwright 版本不匹配，全挂）、wigolo search（已退化）——零采用。
