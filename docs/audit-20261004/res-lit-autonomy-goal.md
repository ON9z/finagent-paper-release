# 文献分片 `res-lit` —— 归档 + **我的一手复核**（2026-10-05）

> ⚠ **性质声明（先读）**：本文件**不是**一篇独立研究，而是**三件东西拼起来的**：
> ① **队友 agent `res-lit` 的文本报告**（它**按自己的作业单/系统约束拒绝落盘**，只以文本返回 ⇒ 由我转抄）；
> ② 那份报告在**传输中被截断**（harness `result truncated`）⇒ 我手上**只有摘要段 + Q1–Q5 段**，⛔ 没有全文；
> ③ **我对其中载荷最重的两条做的独立复核**（下面 §3，逐条给命令）。
> ⚠ 按 [[finagent-handoff-reports-are-stale-leads]]：**队友的转述 = 线索，不是事实**。凡我没独立核过的，逐条标「未核」。

---

## 1. 队友 `res-lit` 的方法自述（逐字要点）

- ⚠ **通路**：wigolo 搜索池 `pool_collapsed`（bing-only、聚合 `dedup_kept=0`）⇒ 它**换通路**走内建 `WebSearch`；
  `wigolo fetch` 对 arXiv/NBER **可用**，对 Wiley/OUP 被 `blocked_by_challenge`；`WebFetch` 被本机网络策略拦。
  ⇒ ⭐ 它自己写明：「**engine failure 不是 source absent**」（与我 `§10` 的披露同源）。
- ⭐ **它自标了证据等级**：`[verbatim]` = 检索里带的论文原文；`[synth]` = 搜索综合层（**它自己没打开 PDF**）。
- ⛔ **它三次拒绝 Write**，理由：原始作业单逐字「DO NOT write/create/edit/delete ANY file on disk」
  + 其 system 级约束「Do NOT Write report/findings `.md`」。⭐ **这两条是合理的** ⇒ 我**照它请求**代为落盘。

## 2. 它给出的结论（⚠ **我未逐条核**，按它自标等级保留）

| # | 结论 | 它的等级 |
|---|---|---|
| 1 | **比率指标不可加** ⇒ 不能当逐步 RL reward：「such object function is not additive, which prohibits us to use the old wisdom such as Q-learning and vanilla policy gradient methods」 | `[synth]` |
| 2 | 补救①=**差分 Sharpe**（Moody & Saffell 2001, IEEE TNN 12(4):875–889）；②=终值财富/CRRA 效用 | `[synth]` |
| 3 | **多周期 = 分解而非标量加权**（options/semi-MDP、FeUdal ICML 2017、Pareto MORL）；固定权重会过拟合 | `[synth]` |
| 4 | **「不输市场」= IR = active return / tracking error**，IR ≈ IC·√BR；**Roll 1992**：最小化 TEV 在基准非有效时均值方差无效率 ⇒ 靠 beta/方差/VaR **约束**补救 | `[synth]` |
| 5 | **Goodhart**：Skalse NEURIPS 2022 证「几乎不存在非常数、不可被 hack 的 reward」；金融同构 = **Deflated Sharpe**（须报**试验数 N**） | `[synth]`（Skalse 它标 `[原文]`） |
| 6 | **风险进约束、收益进目标**（CMDP/Lagrangian/CBF-QP；Grossman-Zhou 1993 回撤约束） | `[synth]` |
| 7 | **高且稳定复利 = Kelly**：最大化 `E[log W]`（时间平均增长），波动拖累 `μ−σ²/2`，分数 Kelly 治估计误差 | `[synth]` |
| 8 | 判据：**t > 3.0**（Harvey-Liu-Zhu）；DSR / PBO / MinBTL；多种子 + 含摩擦样本外 + 非 RL 基线 | HLZ `[原文]`，余 `[synth]` |

**它明说「未能查到」的四条**（⛔ 它没把「搜不到」写成「不存在」）：
① 统合「基准 + 多周期 + 稳定」的**单一**目标函数；② 「多周期互不支配」的**形式化**（只有机制）；
③ 标量加权过拟合的**权重设置定论**；④ 带阈值的**回测→实盘验收协议**。

## 3. ⭐⭐ 我的一手复核（本次真正改变结论的部分）

### 3.1 ✅ 复核通过：HLZ t>3.0

`fetch https://www.nber.org/papers/w20592`（HTTP 200，逐字）：
> 「it does not make any economic or statistical sense to use the usual significance criteria for a newly
> discovered factor, e.g., a **t-ratio greater than 2.0** … a newly discovered factor needs to clear a much
> higher hurdle, with a **t-ratio greater than 3.0** … **most claimed research findings in financial
> economics are likely false**」

⇒ 「t>3.0」与「likely false」两句 **逐字属实**。

### 3.2 ✅ 复核通过（换通路）：DSR / 试验数 N

`WebSearch`（第二通路，⛔ 非重跑 res-lit 的检索）：Bailey & López de Prado,
*The Deflated Sharpe Ratio*, **JPM 40(5):94–107 (2014)**, DOI `10.3905/jpm.2014.40.5.094`；
「**maximum Sharpe from pure luck grows as O(√ln M)**」；DSR 输入含 **试验数 M / 观测数 T / 偏度 / 峰度**。

### 3.3 ⭐⭐⭐ **最重要的一条：这不是本项目的缺口 —— 它【早就实现并接线了】**

> ⚠ **我差点犯下与 §6② 完全相同的错误**（把「已经实现的东西」写成「缺口」）。
> 抓到它靠两步：① 写之前先 `ls docs/` 那个**域的名字**（准则 24 +
> [[work-style-writing-a-doc-bypasses-the-mechanism]]）；② 读那两个模块**自己声明的规矩**（准则 19）。

**实测（2026-10-05 只读）**：

| 机制 | 落点 | 是否接线（消费者） |
|---|---|---|
| **DSR 去膨胀** | `src/agent/factor_backtester.py:185-247`「A6 搜索级闸门: DSR + 累计候选计数 T」；`_DSR_MIN_PROB = 0.95`；`_TRIAL_COUNT_PATH = factor_trial_count.json` | ✅ 在 `factor_backtester` 内（Gate 7） |
| **PBO（CPCV 变体）** | `src/agent/backtest_overfit.py:49 pbo_single` | ✅ `factor_backtester.py:51` + `constraint_judge.py:546` |
| **BH FDR** | `src/agent/backtest_overfit.py:108 bh_adjust` | ✅ 同上 |
| **跨假设 family-wise 总闸** | `src/agent/family_wise.py`（档A 组内 min p 跑 BH / 档B 全局 BH / 档C Bonferroni） | ✅ `src/agent/factor_researcher.py:794-797, 1035-1036` |
| **产物** | `docs/family-wise-multiple-testing.md`（2026-09-19 生成） | ✅ 存在 |

⭐⭐ 而且**比文献更细**：`factor_backtester.py:195-247` 已经发现「**全局单调试验计数器是错的**」
（原实现「每次 backtest 都 +1，只增不减，实测已到 386」），并改成
「`n_trials` 定义逐字是「同一宇宙累计搜索的**独立假设数**」⇒ **45** 才是它的正确输入」。
⇒ ⭐ **文献给的建议（报告试验数 N），本项目不但做了，还修掉了文献没提的那个坑。**

### 3.4 与目标函数 v2 的对照结论

| 文献建议 | 本仓状态 |
|---|---|
| 风险进**约束**、收益进**目标**（Thread 5） | ✅ 已是 §1 的 `H`（硬约束）vs `O`（唯一目标）分层 |
| 比率指标 ⛔ 不当目标（Goodhart） | ✅ 已是 §1 的 `M`（评价口径，「只用于测量 H 与 O」） |
| 多周期 = **分解**非标量（Thread 2） | ✅ §2 已是「三档**不是三个目标**，是三个评价与资金层」 |
| **DSR / 报试验数 N / t>3.0** | ✅ **已实现且已接线**（见 §3.3）—— ⛔ **不是缺口** |
| 终值财富 / Kelly（`E[log W]`） | 🟡 §1 的 `J = CE(净收益 − 基准 − 现金机会成本)` 与之同族（CE ≈ 确定性等价），⚠ **但本文件未把它写成 log 效用形式** ⇒ 「是否要把 J 明确成时间平均增长」= **未裁** |
| 「不输市场」= IR | ✅ §3 已给层级基准；⚠ IR 的**跟踪误差上限**未预注册 |

## 4. ⛔ 本文件不做的事 / 未核清单

- ⛔ 未核：§2 表里标 `[synth]` 的 7 条（Moody-Saffell 数值、FeUdal、Skalse、Roll 1992、Grossman-Zhou、
  Kelly/CRRA、IR≈IC·√BR）—— 我**只逐条核了 §3.1/§3.2 两条**；其余**保持「转述未核」**。
- ⛔ 未做：没建任何新闸、没改任何现有闸、没动 `factor_backtester` / `family_wise`。
- ⚠ 全文截断未补：队友的完整六线程正文在传输中被 harness 截断，本文件只保留了摘要段。
