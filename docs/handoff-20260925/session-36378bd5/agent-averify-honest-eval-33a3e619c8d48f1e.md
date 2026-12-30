# 分片报告：verify-honest-eval

> 队：session-36378bd5
> 描述：Verify the oracle-Sharpe-35 leakage claim
> 分身文件：`agent-averify-honest-eval-33a3e619c8d48f1e.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

核验完成。产出：`C:/Users/<USER>\finagent\docs\_digest\verify-honest-eval.md`（只写了这一个文件，仓库其他文件未动、无 git 写操作）。

## 判决：主张属实，但比复述的范围窄

**论文拉到了** —— arXiv **2608.27734**，*What survives honest evaluation? Leakage-safe, search-aware assessment of LLM-driven trading strategy discovery*，单作者 Eray Gençay，v1 **2026-08-27**，q-fin.ST。**Venue 走 OpenAlex**：`primary_location.source` = "arXiv (Cornell University)"，`type=repository`，`is_core=False`，`is_in_doaj=False` ⇒ **纯预印本，无期刊/会议 venue**。

**1. 「oracle Sharpe 35」逐字属实**（abstract）：`a deliberately leaky oracle posting a Sharpe ratio of 35 survives Deflated Sharpe and probability-of-backtest-overfitting testing completely.` 正文数值 design SR **34.7**、eval SR 51.5、**DSR 1.00**。

**2. DSR 半句有据，且我独立复算过** —— 按论文自己的 Eq.2，N 从 1 到 **10⁹**、试验 Sharpe sd 从 0 到 5.0，DSR **恒为 1.000000**；要够到 34.7 需 sd=7.1。**不是「oracle 被排除出账本导致 N 太小」的假象。**

**3. ⚠️ PBO 半句：论文断言、正文无证据。** 我解析了 E1 Table 2 的 HTML 原始 `<table>`：列头**恰好三个**（Design SR / Eval SR / DSR），**没有 PBO 列**；全文所有 PBO 值（0.83/0.11/0.51/0.91/0.80/0.01）**没有一个是 E1 的**。而 §4.2 逐字规定候选矩阵 = "every ledger entry ... by an enforced invariant"，§4.1 与表注又明说 oracle **excluded from the trial ledger** ⇒ **oracle ∉ PBO 矩阵**。方向上有理论支持（PBO 是名次翻转概率，泄露若 OOS 仍成立则名次保住 ⇒ PBO→0），但**属「断言未列表」**。

**4. 论文给的解法 = 架构性** —— registry-validated tools "whose feature space excludes look-ahead **by construction**"，写进 "**the type system of the platform** ... rather than in prompts, conventions, or reviewer trust"。⚠️ 作者自己划界：oracle 是 "an intentionally extreme contamination that **bounds** ... **not a model of the subtler alignment errors that produce leakage in practice**"。

**5. 无第三方反驳**（按规矩标「未找到」而非「不存在」）。OpenAlex 的 2 条引用**全是同一作者的 Zenodo companion**。找到的是同向收敛证据：purgedcv 在零信号目标上 naive KFold R²=0.83–0.91 / PurgedKFold −1.48（label overlap 100%→0%）；MinervaScore（arXiv 2608.23808，359k 记录）称加厚成复合分 "close to the corrected DSR-alone baseline" 且预注册实盘不显著。

## 对 ④ 层最要命的一条

论文**没测 LLM 记忆** —— grep `memoriz|contaminat|training data|knowledge cutoff|pretrain`，"contaminat" 的 3 处命中**全部指那个植入特征**。E1 的泄露是 `tomorrow's return`（**特征空间**未来函数），不是「模型记得 2022 涨了什么」。用户推论的方向**被论文自己的前提支持**（§7 逐字："the trial count entering the correction must be the true one" —— LLM 先验隐性筛过假设空间 ⇒ 真实 N 不可观测 ⇒ 前提不成立），**但那是外推，不是这篇的结论**。

**反直觉连带后果**：论文的解药**也救不了**本项目 —— 注册表拦的是**特征空间**，拦不住「**提案分布**」。一个 PIT 干净、时点合法的因子，仍可能是「因为 LLM 记得」才被提出来的。**本项目的问题比论文的问题高一维。**

## 顺带两条

- **Purged K-Fold + embargo** = López de Prado 2018《AFML》**第 7 章 §7.4**（OpenAlex 确认书目：2018/book/cited 360）。⚠️ 书 PDF **拉不到** ⇒ 字面引用属**转述**。⚠️ 「匹配 label horizon H」口径混淆：准确描述的是 **purge**；书里 **embargo h ≈ 1.7% of T** 是另一个量（代码侧证：mlfinlab 参数名就是 `pct_embargo`）。
- **「registry-validated 工具 + 隐藏测试区」分属两处**：英文原词 = Gençay 本论文；中文原词「**隐藏测试区**」= **`khakhasshi/LLM_QUANT_FACTORY` README 逐字命中**（连同「冻结因子注册表/字段白名单/未来函数检查」）。LQF README 里**没有** "registry-validated" 字样。

## 附带发现（未测量，建议单独立项）

`src/agent/backtest_overfit.py:83` `embargo = max(1, int(n*0.01))`，**三个调用点全部不传 embargo** ⇒ purge 跨度恒为样本 1%（~1250 obs ≈ **12 天**），而项目自己的因子 horizon 到 **h=60** ⇒ **CPCV 的 purge 可能短于 label horizon**。⚠️ 我只读了代码，**没跑任何实验证明它真的咬到判决**；`:74-85` 的一阶自相关 `n_eff` 调整可能部分抵消，**未核**。不建议直接当结论。
