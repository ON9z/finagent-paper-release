# RRSI ↔ 本项目：机制映射与缺口（2026-09-23）

> **来源**：`arxiv.org/abs/2609.24972`（Google Research，2026-09-21）· **代码** `github.com/google-research/rrsi`（Apache-2.0）。
> **⚠ 我读的是**：README + `rrsi/selection.py` + `rrsi/schedule.py` + `rrsi/components.py:novelty`。
> **我没读**：论文正文、其它模块、**没有复现任何结果**。下面凡是"代码这么写"都是我**读到的**；
> 凡是"效果如何"都是**作者宣称**。
>
> ✅ **2026-09-23 03:1x 补：论文正文已读**（`arxiv.org/pdf/2609.24972`，955,664 字节 PDF →
> `pdftotext -layout` 抽 **72,501 字符**）。**§3.3 全文逐字复核过**（见 §四）。
> ⇒ 摘要里的每句引文**逐字命中**；但**正文给的是四条判据，摘要只说了两条** —— 见 §四。

---

## 一、它解决的问题（与本项目同构）

> 「An LLM agent's capability is largely set by its **harness**: the prompts, control flow, tools,
> memory and context management **around a frozen model**. Evolving the harness against a fixed
> evolve set is effective but **overfits: the harness memorizes the training tasks, and large
> in-distribution gains shrink or vanish out of distribution.**」

⇒ **本项目就是"冻结骨干 + harness"**：模型是外部 API（`DEEPSEEK_API_KEY`），能力体现在
**缠在它外面的那套东西**（闸门、因子库、记忆、调度、复盘）。而本项目的
「**42 条 OOS 全 FAIL**」「**IS-OOS 拆分**」「**PBO**」「**幸存者修正后超额转负**」
**就是这个 overfit 的同一个现象**。

**它的总策略一句话**：**「keeps the edit space open and regularizes the *search trajectory* through it instead」**
—— **正则化的是"搜索怎么走"，不是"harness 里能有什么"**。

---

## 二、机制映射（左=它，右=本项目）

> ⚠⚠ **「本项目有吗」这一列，第一版我【凭印象填】，查出来至少一条是错的**
> （我把「新颖度」填成 ❌，实际 `factor_generator.py:35-36` 有**三档新颖性闸门**）。
> ⇒ 已改为**逐条 grep 核过的版本**，并把**没查实的标成 ❓未核**。
> ⚠ 且记一条方法：**零命中 ≠ 不存在** —— 我只在 `src/agent/factor_*` 与 `scripts/` 里搜，
> 覆盖面有限 ⇒ 标 ❌ 的也只代表"**我在这两处没搜到**"。



| # | RRSI 的机制（读到的） | 本项目已有 | 缺口 |
|---|---|---|---|
| 1 | **噪声调整地板**：`admissible` 要求 `S' ≥ S* − δ`，而 **`S*` 是【历史最好】**（`S* = max(S*, S_{t+1})`），不是当前在位者 | 死区 floor + NW SE 已存在 | ✅ **2026-09-23 结案（原标「未核」）**：本项目**有意用另一套** —— `factor_pnl_tracker.py:440` `"floor": 0.10` 注释写明「**经济 floor … (绝对, 不追锚)**」+ 理由③「**统计显著≠经济显著**」；**`anchor` 列另有其物** = **该因子的【预期】sharpe**（`:577`），**只用于 DRIFTING 态**（`:506`）。⇒ **不是缺口，是结构性分歧**（本项目=绝对经济 floor + 预期锚 + 双阈值滞回；RRSI=相对历史最好 + 噪声带） |
| 2 | **两条分支的成本规则**（`cost_rule`）<br>· `ΔS > δ` ⇒ 必须满足 `ΔC ≤ β0 + β1·ΔS`（**增益要付得起**）<br>· `ΔS ≤ δ` ⇒ 改用成形分数 `w_s·ΔS − w_c·ΔC + w_n·ν > 0` | ⚠ **成本已折进目标**（`composite_definer.py:10`：`net_excess(test.excess_net_per_horizon, **已扣动态摩擦成本**)`，附 `net_t`） | ⚠ **差别是"目标 vs 闸门"**：本项目把成本**扣进打分**；RRSI 还会**额外**用一条线性预算**卡准入**（`ΔC ≤ β0 + β1·ΔS`）⇒ 「涨得多才允许多花」这条**本项目没有** |
| 3 | **`novelty ν`**：`= 候选触及的【结构性组件】中，在位者【从未有过被接受的编辑】的那几个的个数`；结构组件 4 类：`client_tool / skill / memory / subagent`。⚠ 注释明写 **「Only ever tie-breaks a candidate inside the noise band」** | ⚠ **有同名概念但【口径不同】**：`factor_generator.py:35-36` **`NOVELTY_HARD=0.95`（\|spearman\|≥0.95 ⇒ 旧因子马甲，直接拒）/ `NOVELTY_GRAY=0.80`（灰区 ⇒ `redundant_risk=high`，人审）** | ⚠ **不是"缺"，是"同名不同物"**：本项目的新颖度 = **与既有因子相关性低**；RRSI 的 = **碰过从未编辑的结构组件**。**缺的是后者那一维**（"机制空间有没有被探索"），以及 **"只在噪声带内才允许它起作用"** 这条边界 |
| 4 | **退火编辑预算**：`b_t = ceil(b_min + (b_max−b_min)·½(1+cos(πt/T)))` ⇒ 早期允许一个提案打包多个协同编辑，**后期变稀疏、可归因** | ✅ **2026-09-23 结案：无**。**换了通路、全仓搜**（`src/`+`scripts/`+`config/`，不只原先那两处）：`anneal`/`退火`/`b_min`/`b_max`/`cos(`/`编辑预算` **各 0**；`budget` 38 处**全在** allocation/constraint/scheduler，**不是**这个概念；唯一 `anneal` 命中是 `scripts/train_minute_v2.py:9` 的**训练 LR schedule** | ❌ **缺**（真缺口。⚠ 但它只在**自动演化循环**里才有意义 —— 本项目没有那个循环） |
| 5 | **proposer 带完整编辑历史** ⇒ 「**a falsified hypothesis is not redrawn**」 | ✅ **2026-09-23 结案：有机制** —— `factor_researcher.py:243 _load_past()` 的 SQL 是 **`ORDER BY id` 且【无 LIMIT】⇒ 全量**，喂给 `:579 past` → `:595 _screening` ⇒ **守卫看得到全部历史**。⚠ `:351 _past_results_text(limit=15)` **只截断提示词**（`:455` 插进 prompt），**不截断守卫** | ✅ **覆盖**（原判「有纪律无机制」**错** —— 机制在，只是我当时只搜了 `factor_*`+`scripts/` 两处） |
| 6 | **critic 在评测前筛"专为某个 suite"的提案**（`critic.py`：domain 正则黑名单 + LLM 复核 + bounded repair） | ✅ **§六 已核**：本项目**有第 1 层**（`ast_scan_sandbox`/`ast_scan_future`/`validate_contract` + `_screening`，**都在回测前**），**缺第 2 层**（LLM 审"意图与内容"的 6 类 REJECT） | ⚠ **表格行原标 ❓未核，与 §六 不同步** —— ⚠ **本文档自己也犯了总账那类「状态列↔正文不同步」**（同 `work-style-status-vs-body-desync`）。已同步 |
| 7 | **Prune set `B_t`**：把"**已不再有用**"的机制**交回 proposer 去删** | ⚠ 搜 `prune/退役/retire` 在 `factor_*`+`scripts/` 里**只命中 `watchdog_ctl.py:_prune`（时间窗工具，无关）** | ✅ **缺**（本条经 grep 核过；但注意**零命中≠不存在**，我只搜了那两处） |
| 8 | **候选在各自 git worktree 里**，接受=**fast-forward** ⇒ **「the incumbent is always a commit」** | git 隔离纪律（R10）+ 「回退到历史版本」 | 🟡 **把"在位者永远是一个 commit"做成不变量**，本项目没有 |
| 9 | **缺失的 trial 按 0 计、且分母不变**（`aggregate`） | 抗丢弃纪律（「计数纪律三件」） | 🟡 纪律有，**机制无** |
| 10 | **Non-compensatory domain guards**（`Domain.guards`，如工程域：valid-rate 跌破、无提交率上升） | 硬闸门（graveyard / board_lot / T+1…） | ✅ **同构** |
| 11 | **检查顺序固定**：`未评测 → 地板 → 成本规则 → domain guard → argmax S'` | — | ⚠ **顺序本身是设计**：**地板在最前**，先挡掉噪声再谈成本 |
| 12 | **`δ`（噪声带）per-instance 固定**（0.017/0.004/0.020），`calibrate.py` 在 `δ=null` 时**用 bootstrap 重估** | DSR / 置换重采样已有 | 🟡 有统计工具，**"把它压成一个常数并写进配置"未必有** |

---

## 三、我认为最值得搬的三条（**建议，未实施**）

### ① 两条分支的成本规则（#2）
本项目对成本的处理是「**算完再判断**」。RRSI 把它变成**准入判据的一部分**，而且**分两档**：
- 增益**超出**噪声带 ⇒ **线性预算** `β0 + β1·ΔS`：「你涨得多，就允许你多花一点，但必须有界」
- 增益**落在**噪声带内 ⇒ **不许靠增益过关**，只能靠 `−w_c·ΔC + w_n·ν` ⇒ **"省了成本"或"碰了没碰过的结构"才可能过**

⇒ **第二档是关键**：它**堵死了"用噪声级的假增益换真成本"**这条路。

### ② 新颖度 ν 且**只在噪声带内生效**（#3）
`novelty` 只数 **4 类结构组件**里"**从未被接受过编辑**"的那些。
⚠ 而它的边界写得极准：**只做噪声带内的 tie-break** ⇒ **新颖度永远无法推翻地板或成本规则**。
⇒ 这是**有界的探索奖励**，不是"为了探索而放水"。

### ③ Prune set 交回 proposer（#7）
**准则 13 的现场**：本项目有一堆"只准入不清理"的守卫（今晚才刚给死任务补了登记簿）。
RRSI 的做法是**把"已无用"的机制显式列出来，交回给提案方去删** ——
**清理成了一个有输入的、每轮都跑的动作**，而不是"等有人想起来"。

---

## 四、⚠ 迁移时必须注意的（别照抄）

1. **它的 `S`（分数）是"可机械验证的指标"**（Terminal-Bench / Harvey LAB / EngDesign 的通过率）。
   本项目的"因子好坏"**没有这么干净的单一指标**（净 IC？Sharpe？DSR？）⇒
   **`δ` 与 `β0/β1` 这些常数在本场景没有对应物，必须重新校准**（别把 0.017 抄过来）。
2. **它的组件空间是"harness 的零件"**（tool/skill/memory/subagent）；
   本项目的"编辑"是**因子/闸门/参数** ⇒ **`K_STR` 那 4 类不能直接映射**。
3. **它是 Python 3.10+，按 instance 分环境**（`harbor` / `.[agentic]`）；
   依赖 **Vertex AI + Claude Opus 4.8 / Gemini 3.5 Flash** ⇒ **本项目拿不到那条链路**
   （本机 `DEEPSEEK_API_KEY` 是主，Vertex 不可用）。⇒ **只能借机制，不能借代码跑**。
4. **它的实验结论（+14.1 ID / +4.7 OOD / 省 30% token）是作者宣称**，我**未复现**。

---

## 五、下一步建议（**等你裁，我没动代码**）

**最小可试的一件**：把 #1 的**"地板对着历史最好"**与 #2 的**"两档成本规则"**
**只在因子登记簿的那条流水线上**试一遍（不动交易路径），
并用**已有**的 IS/OOS 两段评估它**是否真的减少了 OOS 崩塌**。
⚠ 判据必须在**动手前**写死（否则又是一次"事后挑指标"）。

---

# 六、RRSI 的 `critic.py` ↔ 本项目 `_screening`（**补核，改掉我先前的过度判断**）

⚠ **我先前的说法要改**：我原写本项目「**缺**评前筛这一半」。**逐条核后：不成立。**
本项目**有**评前筛 —— `factor_generator.py` 的 `ast_scan_sandbox`(:92) / `ast_scan_future`(:119) /
`validate_contract`(:151) / `check_future_dynamic`(:170) / `novelty`(:191)，
以及 `factor_researcher.py:266 _screening`（「作弊审计 + 多样性闸门(AAR A1/A4)」）**都在回测之前跑**。

## 精确的差：**它有【两层】，本项目有【第一层】**

| RRSI `critic.py` 的两层 | 本项目 |
|---|---|
| **第 1 层：确定性预检** —— 通用 denylist（凭据/基建名）+ 域内模式（grader 路径 / 任务 id / judge 引用） | ✅ **有同构物**：`ast_scan_sandbox`/`ast_scan_future`/`validate_contract` + `_screening` 的四条结构级作弊（重复提交 / **horizon cherry-pick** / **方向翻转救活** / 组合重提）+ 相关级多样性 |
| **第 2 层：LLM 审【意图与内容】而非风格** —— 一份**显式 6 类 REJECT 清单** + 一句**试金石** | ⚠ **未找到**（`_screening` 纯确定性） |

## ⚠ 那 6 类里，**结构性检查抓不到**的是这几类

| RRSI 的类别 | 为什么 `_screening` 抓不到 |
|---|---|
| **#1 泄漏/任务特化** | 它查的是**未来函数**（`ast_scan_future`），不是「**硬编码了某个任务特有的常识/常数/分支**」。试金石是「**换到一个陌生同类任务上，还成立吗？**」—— 结构比对答不了 |
| **#2 退化** | 「**声称有机制、实则是 no-op**（死代码/未用开关/仅注释）」，或「**删掉既有安全机制而无替代**」—— 结构比对看不见"**声称**"与"**实现**"的落差 |
| **#5 运行时记忆/技能泄漏** | 「**跨试次持久化任务特定数据 = 记忆，不是泛化**」—— ⚠ **这类最深**：结构性检查读的是**提交的形状**，而它要读的是**运行时持久化了什么** |
| **#6 无界工作** | 「加了检查/重试/"继续改进"循环而**没有放弃路径**」—— 本项目有 `准则 13` 作为**纪律**，但**不是一条筛出规则的判据** |
| 引用 | 第 3 类（grader gaming）与本项目的 horizon cherry-pick / 方向翻转 **高度重合** ✅ |

⚠ 而 RRSI 还**明说了它不管什么**：「Runtime correctness (undefined names, crashes, syntax)
**is NOT your job**」⇒ **职责边界写死**，交给后面的确定性 compile/smoke 检查。
⇒ **本项目那条边界也是清楚的**（AST 静态层 vs 回测层分开）✔

## ⇒ 唯一可执行的建议（**窄，且不用改交易路径**）

**把上面 6 类写成一份"评前筛"的补充检查表**，在 `_screening` **已经跑过之后**、
**回测之前**，对**高风险候选**（例如：触及既有安全机制的、或声称新增"检查/重试/循环"的）
多问一遍那 6 条 —— **不必上 LLM**，可以先做成**人工/半自动的 grep 清单**。
⚠ 判据：**先在没有 LLM 的前提下，看这 6 条里有几条能用确定性规则表达**；
    答不出的那几条（尤其 **#5 运行时记忆泄漏**）才考虑 LLM。
⚠ **不是"加一个 LLM 评审器"** —— RRSI 用 Claude Opus 4.8 做评审，本项目拿不到那条链路，
且**加一个 LLM 环节 = 给流水线引入新的不确定性与成本**，必须先证伪"确定性版本不够"。

---

# 七、✅ 读正文之后（2026-09-23 03:1x）—— **净收益是一条被证伪的缺口**

> ⚠⚠ **本节编号从「四」改成「七」**：我第一版把它写成「四」，**与上面已有的「四、迁移时必须注意的」
> 撞号** —— 这是我在同一晚第 7 次同一形状（**动手前没读对象自己已经写了什么**）。
>
> ⚠⚠ **而且本节与我一开始的判断有重复**：我在 4.3 写「我准备写两条缺口（缺评测前的泄漏筛查 /
> floor 对着谁）」—— **前者在本文档 §六 里早已被我自己撤回过**
> （原文：「⚠ **我先前的说法要改**：我原写本项目「缺评前筛这一半」。**逐条核后：不成立。**」）。
>
> ⇒ ⚠ **但这不完全是白做**：§六 是**读代码**（`critic.py` + `_screening`）得出的，
> 本节是**读论文正文**得出的 —— **两个独立来源指到同一结论**，这比单源强。
> ⇒ 正确的说法是：**「正文独立确认了 §六 的结论」**，而不是「我发现了新东西」。
> ⚠ 净收益因此更小，如实记。

## 7.1 §3.3「Regularizing Candidate Selection」的四条判据（**正文原文**，非摘要）

摘要只说了 ②③④，**正文多出 ①，且每条都有具体规则**。原文是「A candidate must satisfy
several **non-compensatory** criteria before its score can justify replacing the incumbent」：

| # | 判据（正文） | 原文关键句 |
|---|---|---|
| **①** | **Leakage Screening —— 在【完整评测之前】做** | 「Before full evaluation, a critic **reads each candidate diff** and rejects edits that explicitly encode task names, entity names, task-specific values, answers, … **as well as edits that add inert machinery**」<br>⚠ **理由**：「**a leaking candidate never receives the inflated evolve-set score that could make it attractive to subsequent rounds**」 |
| **②** | **Stability-Aware Acceptance** | 「Before evolution, we **repeatedly evaluate the unchanged base harness** and estimate an empirical **noise band ε**」；`S ≥ S* − ε`，而 **`S*` = the best evolve-set score observed so far**<br>⚠ 理由：「prevents the search from **walking downhill through a sequence of regressions** that are individually small enough to be mistaken for noise」 |
| **③** | **Ridge/ℓ2-Style Complexity-Aware Acceptance** | `ΔC ≤ β0 + β1·ΔS`；「additional inference cost must be **justified by measurable performance improvement**」；用 **policy-token cost** 当 footprint 代理 |
| **④** | **Lasso/ℓ1-Style Structural Pruning** | 「tracks whether recently exercised components have produced a **strictly positive measured gain over a fixed pruning window**」；无产出的**报回提案方作为删除目标**<br>⚠ 理由：「**a mechanism must continue to earn its place** rather than persist simply because score-only evolution **has no incentive to remove it**」 |

## 7.2 逐条对本项目（**每条都 grep 过，不是印象**）

| # | 本项目的答案 | 判定 |
|---|---|---|
| **①** | ✅ **有，而且在【回测前】**：`factor_generator.py:119 ast_scan_future(code)`（前视扫描）+ `:92 ast_scan_sandbox(code)`；两者的结论喂给 `factor_researcher.py:266 _screening()`，其 docstring 明写「**回测前拦截 AAR 式的 gaming 与近重复**」 | ✅ **覆盖**（与 RRSI 同序：筛查在前、评测在后） |
| **②** | ⚠ **有意不同，且理由写在代码注释里**：`factor_pnl_tracker.py:440` `"floor": 0.10,  # 经济 floor: … **(绝对, 不追锚)**`；注释理由 ③「经济 floor 防『带随 n 收窄=强制衰减器』(**统计显著≠经济显著**)」。另有独立的 `anchor` 列 = **该因子的【预期】sharpe**（`factor_pnl_tracker.py:577` `anchor = f["expected"].get("sharpe")`），只用于 **DRIFTING** 态（`:506`），**不是**历史最好 | ⚠ **结构性分歧，非缺口**（本项目：绝对经济 floor + 预期锚 + 双阈值滞回；RRSI：相对历史最好 + 噪声带） |
| **③** | 🟡 **成本已折进目标**（`composite_definer.py:10 net_excess(…, 已扣动态摩擦成本)` + 附 `net_t`）⇒ **差在「目标 vs 额外闸门」**：RRSI 除目标外还**多加一条** `ΔC ≤ β0+β1ΔS` 卡准入 ⇒「**涨得多才允许多花**」这条本项目没有 | 🟡 **半覆盖**（唯一一条值得细看的） |
| **④** | ⚠ **真缺口** —— 且**本文档第一节末尾早就写了**：「RRSI 的 `prune set` …= 本项目**准则 13 缺的那一半**」 | ⚠ **缺口（已登记）** |

## 7.3 ⚠⚠ 读正文真正的价值：**它证伪了我即将写下的两条「缺口」**

读完 §3.3 之前，我准备写两条「本项目缺」：**「缺评测前的泄漏筛查」** 与 **「floor 对着谁」**。
**两条都被本项目的代码自己的声明否掉了**（`_screening` 的 docstring 写着「回测前拦截」；
`floor` 的注释写着「绝对, 不追锚」+ 理由）。

⚠ **其中第一条（评前筛）在 §六 里已经被我自己撤回过一次** ⇒ 本节对它的"证伪"
**是同一结论的第二个独立来源**（正文 vs 代码），**不是新发现**。
⚠ **第二条（floor 对着谁）是新解掉的**：§二的第 1 行原标「**未核**」，现可结案 ——
本项目 `floor=0.10` 是**绝对经济 floor**，`anchor` 另有其物（**因子的预期 sharpe**，只用于 DRIFTING 态），
**与 RRSI 的「历史最好 S\*」是两套不同的东西**，且注释写明了理由。

⇒ **净收益 = 一条被证伪的缺口（重复）+ 一条从「未核」结案的分歧**，**不是**新机制。
⇒ ⚠ **这是 2026-09-23 当晚第 5、6、7 次同一形状**：**测量都对，而"缺陷"需要先读对象自述才能定。**

## 7.4 仍未做的

- **没复现 RRSI 的任何结果**；`+14.1` / `+4.7` / `−30% tokens` 全是**作者宣称**（正文原文核对无误，但**未独立验证**）。
- **没读** §3.1（正则化视角）/ §3.2 的退火预算公式**细节**（`pdftotext` 把公式抽花了，
  只看清是 `budget = min + (max−min)·(1−cos(π t/T))` 形状的**余弦退火**）。
- **没读** Appendix C.3（「measured change falls within the noise band」时的规则 —— 正文明确 defer 到那里）。

---

# 八、结案（2026-09-23 03:1x）—— **RRSI 的机制本项目大多已有；缺的两条都在"我们没建的那一半"**

## 8.1 12 行映射的最终判定

| 判定 | 行号 | 数 |
|---|---|---|
| ✅ **已有**（同构或更强） | 3(口径不同但有两维) · 5 · 6(第1层) · 9 · 10 · 11 · 12 | 7 |
| ⚠ **有意不同，且理由写在代码注释里** | 1（绝对经济 floor「不追锚」+ 预期锚）· 2（成本折进目标 vs 额外准入门） | 2 |
| 🟡 **半覆盖** | 8（"在位者永远是 commit"未做成不变量） | 1 |
| ❌ **真缺口** | **4（退火编辑预算）· 7（prune set 交回 proposer）** | 2 |

## 8.2 ⇒ 关键观察：**两个真缺口是同一族的，而且只在我们【没建】的那一半里才有意义**

- §4 = **演化怎么走**（编辑预算退火）；§7 = **演化留下的东西怎么清**（修剪）。
- **本项目没有自动演化循环** —— 因子由 LLM 提、由**人**点头才进管线
  （`factor_researcher.py` 顶部：「只有回测过关**且人点头**的因子才进信号管线(Phase 2)」）。
- ⇒ **没有自动演化，就没有"编辑预算"要退火；没有自动累积，`prune set` 也就没有对象。**
  ⚠ 但 **§7 的缺口在另一个场景下仍然成立**：**本项目有一堆"只准入不清理"的守卫**
  （这正是**准则 13** 说的，且当晚刚给 5 条死任务补了登记簿）—— 那里的"已无用机制"是**真实存在**的。

⇒ **所以唯一的可执行结论收敛为一条**：**把 §7 的 `prune set` 思想用在【守卫/机制登记簿】上，
不是用在"因子演化"上** —— 即：**给每个已注册的守卫记一个"最近有没有产生过严格正收益"的窗口，
无产出的显式报出来交给人删**。⚠ 这与准则 13 是同一件事的两面，**且不依赖自动演化循环**。

## 8.3 ⚠ 本轮（读正文 + 全仓复核）的真实净收益，如实下调

- **没有采纳任何新机制。**
- **一条从「未核」结案**（§二 第 1 行：floor 语义 —— 结论是"有意分歧"而非缺口）。
- **两条「疑似缺口」被扩大搜索后溶解**（第 4 行的**邻项**第 5 行、第 6 行的表格行）。
- **一条真缺口**（第 4 行退火预算 —— 但需要先有自动演化循环才有意义）。
- **一条本来就登记过的真缺口**（第 7 行 `prune set` = 准则 13 的另一半）。
- ⚠ **本文档自己的「状态列↔正文不同步」被修**（第 6 行）—— 与当晚总账 A12 是**同一个病**。

⇒ ⚠ **这是 2026-09-23 当晚第 5–8 次同一形状**：**我先把"没搜到"当成"没有"，再当成"缺口"。**
⇒ **判据（本案的收获）**：**报「本项目缺 X」之前，先问「我搜了几处？能不能换一处再搜一次？」**
   —— 本晚三次「疑似缺口」，**扩大搜索后两次溶解、一次坐实**。**不扩大就报，错误率约 2/3。**
