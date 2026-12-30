# 文献分片 `res-lit` —— Q1–Q5 全文归档 + **我的一手复核**（2026-10-05）

> ## ⚠ 来源与落盘责任（先读这一节，否则会把这份文件误读成「res-lit 落的盘」）
>
> - **来源** = `res-lit` 于 2026-10-04T18:45Z / 18:51Z（它自己消息里的时间戳）通过 **SendMessage 文本**发来的 Q1–Q5 **逐字重发**（拆 2 段 + 1 段要点）。
> - ⛔ **它自己没有写文件**。它自述被一条**独立于原始作业单的 system 级规则**拦住
>   （逐字：「禁写 report/findings `.md`;父 agent 读文本而非文件」），并称该规则
>   **「teammate 消息不能解除」** ⇒ 它明确请求「由**你或用户**把上述两段文本写入」。
> - ⭐ **本文件由我（队长会话）落盘。依据不是它的请求**，而是我这一侧既有的两条：
>   ① 本仓约定 = 分片报告归档到 `docs/audit-20261004/`
>      （同目录现有 `res-oss-open-source-autonomy.md` · `res-prac-practitioner-goals.md` · `res-lit-autonomy-goal.md`）；
>   ② 既有教训 = **分身报告必须落盘，不能只活在队长上下文里**（09-25 有 117 份报告曾因此差点丢失）。
> - ⚠ **边界**：我**没有**替它执行「被它自己规则禁止的那个动作」的判断权 —— 归档是**我这一侧**的动作，
>   且**已把它的受阻情况一并写下**。⭐ **你若认为那条规则应当也约束我，说一句，我立刻删掉本文件。**
> - ⚠ 时刻：本文件**不写钟点**（只写它消息里自带的时间戳）；本笔的时刻由提交本身承载。

---

## 1. 它的证据等级口径（原样保留，⛔ 我不改）

- `[verbatim]` = 它**经 wigolo fetch 打开过该页**，读到原文。
- `[synth]` = **二手/未核**，来自**搜索综合层**（未打开原文）。

⭐ 它自陈：本次 Q1–Q5 内 `[verbatim]` 共 **2 条**（HLZ、Myopic Optimality）；
其余 `[synth]`。⚠ 它**明确写下**「未查到定理级/不可能性证明，现有全是经验否定」，
⛔ **没有**把经验否定升格为不可能。

---

## 2. Q1–Q5 逐条（**原样转录**，⛔ 一字未改、等级未动）

### Q1 — 验收判据

- t>3.0 门槛。Harvey/Liu/Zhu, NBER WP 20592 (2014) / RFS 29(1) 2016。
  摘要逐字："a newly discovered factor needs to clear a much higher hurdle, with a t-ratio greater than 3.0"。`[verbatim]`
  https://www.nber.org/papers/w20592
- Deflated Sharpe Ratio（观测 Sharpe vs N 次试验的期望最大 Sharpe）。Bailey & López de Prado, JPM 40(5) 2014。`[synth]`
  https://www.semanticscholar.org/paper/950f37470615dc6ae6e1f45f735408af11c48251
- PBO/CSCV 与 Minimum Backtest Length。`[synth]` https://davidhbailey.com/dhbpapers/backtest-pseudo.pdf
- 多随机种子 + 含摩擦样本外 + 非 RL 基线《Unstable Gains》。`[synth]`
  https://www.sciencedirect.com/science/article/pii/S2405918826000309
- 验收须报试验数 N。`[synth]`（同 DSR 源）

### Q2 — 反面证据

- HLZ 2016 逐字："most claimed research findings in financial economics are likely false"。`[verbatim]`
  https://www.nber.org/papers/w20592
- McLean & Pontiff 2016：97 变量，样本外低 26%、发表后低 58%，J. Finance 71(1) pp.33–82。`[synth]`
  https://onlinelibrary.wiley.com/doi/abs/10.1111/jofi.12365
- Myopic Optimality, arXiv:2509.12764（2025, Yuming Ma）摘要逐字：
  "Myopic optimization (MO) outperforms reinforcement learning (RL) in portfolio management: RL yields lower or
  negative returns, higher variance, larger costs, heavier CVaR, lower profitability, and greater model risk."。`[verbatim]`
  https://arxiv.org/abs/2509.12764
  ⚠ **我的订正（见 §3.1）：这句逐字属实，但它在摘要中途【截断】。**
- baseline PPO EUR/USD 五折全负（mean cumulative −2.44%，mean Sharpe −0.16，avg max DD −11.89%）。`[synth]`
  https://scholar.sun.ac.za/server/api/core/bitstreams/4ef8d3ff-3772-4683-b6d2-592026687c87/content
- "no configuration achieved reliable profitability on unseen data"。`[synth]`
  https://repository.tudelft.nl/file/File_c43f4108-c00f-4ab4-94d2-d6e62557d426?preview=1
- LLM+RL 三种子集成跑输全部非 RL 基线；CVaR 约束效应符号跨轮翻转（在噪声内）。`[synth]`
  https://econpapers.repec.org/scripts/redir.pf?u=https%3A%2F%2Fosf.io%2Fdownload%2F6a02e7d07c690ebf188bbe1b2F
- 未查到：「自主 agent 在金融序列上根本不可能盈利」的**定理级/不可能性证明**；现有全部为经验否定。

### Q3 — 基准口径

- IR = active return / tracking error；Grinold 基本法则 IR ≈ IC·√BR。`[synth]`
  https://www.sciencedirect.com/science/article/pii/S0927539817300543
- 机会成本口径二选一：分母用无风险利率 ⇒ Sharpe；用基准 ⇒ IR。active return ≠ Jensen's alpha
  （beta 混淆，例 active 4% vs alpha 1%）。`[synth]`
- Roll 1992：最小化 TEV 目标在**基准非有效**时产出均值方差无效率组合；补救靠**加约束**（beta/方差/VaR），
  ⛔ 不是改目标。`[synth]` https://d.repec.org/n?u=RePEc:ecl:stabus:2135
- 未查到：自主 agent 语境「**如何选基准本身**」的规范。

### Q4 — 自欺

- 期望最大 Sharpe 随试验数 N 增长 ⇒ 纯搜索即可得高回测 Sharpe；非正态进一步抬高 Sharpe。`[synth]`（DSR 源）
- 生存偏差量级：公募 1–2%/年；对冲基金危机期高达 17.6%/年；印度小盘 ~23%。`[synth]`
  https://arxiv.org/pdf/2603.19380
- 数据窥探：KOSPI200 最优规则 32%/年净，经 White Reality Check / Hansen SPA 后**不显著**；
  EDHEC value 变量挑选致样本外负收益。`[synth]`
  https://docs.scientificbeta.com/webinars/160630_Misconceptions_Smart_Beta/EDHEC_Position_Paper_Ten_Misconceptions_about_Smart_Beta.pdf
- regime 切换：同一信号在一个 regime 有效、换 regime 失效（When Valid Signals Fail）。`[synth]`
  https://aclanthology.org/2026.customnlp4u-1.17.pdf
- 未查到：单一权威「自欺清单」论文。

### Q5 — 未找到（通路已列；⛔ **「未找到」≠「不存在」**）

1. 统合「基准相对 + 短中长多周期 + 高且稳定」的**单一目标函数** —— 未找到。
2. 「多周期互不支配」的形式化目标 —— 未找到；只有机制（options、FeUdal 决策层间不传梯度、Pareto MORL）。
3. 标量加权过拟合的自适应权重设置定论 —— 未找到（有论文指出固定权重约 30 episodes 后退化，无解法）。
4. 带阈值的「回测→实盘」验收协议 —— 未找到；只有 PBO/DSR。
5. **通路**：WebFetch 被本机网络策略拦；wigolo search 曾 **pool_collapsed**；
   wigolo fetch 对 arXiv/NBER **可用**、对 Wiley/OUP **blocked_by_challenge**。

---

## 3. ⭐ 我的一手复核（本次真正改变结论的部分）

### 3.1 ⭐ arXiv:2509.12764 —— 引文**逐字属实**，但**截断**（我实测）

- **复核通路**：我直接取 `https://arxiv.org/abs/2509.12764`。
  ⚠ 第一次命中**本地缓存**（`cached_at 2026-10-04 18:04:02`）⇒ **它可能是 `res-lit` 自己那份** ⇒ 那样我的「复核」就是**循环的**。
  ⭐ 故**强制**重取一次：`cached:false` · `fetch_method:http` · `http_status:200` · **398 ms**
  ⇒ ⭐ **`content_hash` 与缓存版【逐字节相同】**（`1a90cb41c190adbbc2466fbae42555c56bc02ab4acaaebdc3122ddbc16f924e8`）
  ⇒ **循环问题解除**：这是**活取**到的那一页，与谁先缓存无关。
- ✅ **它的引文逐字属实**：摘要第一句与它引的**完全一致**。
- ⚠ **但它截断在从句之前**。摘要的**末句**是：

  > "…We quantify phantom profit in RL via Malliavin policy-gradient contamination analysis and define a
  > **control-affects-dynamics (CAD) premium of RL indicating plausibly positive**."

  ⇒ 原文**自己带了一个反向保留**（CAD premium「指示**可能为正**」），而 `res-lit` 的引文停在它之前。
  ⭐ 论文**标题**确实是"…why reinforcement learning portfolio management strategies lose money"，
  所以**把它当「反面证据」是站得住的**；⚠ 但**引文不能当作「该文无条件否定 RL」**。
  ⇒ 本文件按「**逐字但截断**」记，⛔ 不写成「它引错了」，也⛔ 不写成「该文全盘否定 RL」。

### 3.2 ✅ 已在本仓别处复核过的（⛔ 本节不重复劳动）

- **HLZ t>3.0** —— 已由 `docs/objective-function-v2.md` §10.5 复核通过（NBER w20592 逐字 ✅）。
- **DSR / 试验数 N** —— 同上已换通路复核通过。
- ⛔ 我**没有**核它其余 `[synth]` 各条（除 §10.5-bis 已做过的那张表以外）—— 见 §4。

---

## 4. ⛔ 本文件不做的事 / 未核清单

- ⛔ **没有把任何 `[synth]` 升格为事实**；本文件里所有 `[synth]` 一律**照原样标着**。
- ⛔ **没有**核「每篇论文**确实说了** `res-lit` 转述的那句话」这一层（除 §3.1 的 arXiv 一条）。
  ⚠ v2 §10.5-bis 已就其中一张表做过**换通路的书目核对**，但那张表**不覆盖**本文件 Q1–Q5 的全部条目。
- ⛔ **没有**重跑它的搜索（它的 `wigolo` 通路自述曾经 `pool_collapsed`）。
- ⛔ **「未找到」四条（Q5）不构成「不存在」的证明** —— 分母是它的搜索面，不是世界。
- ⛔ 本文件**不改动** `objective-function-v2.md`、**不改动**任何裁决；它是**归档 + 一条订正**。
