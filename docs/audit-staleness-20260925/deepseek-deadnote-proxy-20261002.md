# DeepSeek 咨询（2026-10-02）：判死的「理由」用了兄弟代理 —— 是否违反自家的「代理≠维度」纪律

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 触发条件：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」。

## 我的提问（全文）

> 你是资深量化研究架构师 + 测量方法学顾问。⛔ 不要复述背景、⛔ 不要泛泛而谈。只给**判断 + 可执行形状 + 判据**。
> 
> 【场景】单人维护的 A 股量化研究系统，因子库约 44 个因子，纸面交易（无实盘风险）。
> 系统有一套「证伪登记簿」制度，它自己写着的纪律是：
>   ①判死必须给【口径】(哪个方向/哪个参数/哪个窗口)；
>   ②必须命中「报 0 的四类」之一：测了没翻 / 数学不可能 / 零对象 / 零触发；
>   ③必须有「B 栏同族检查」；
>   ④「代理 ≠ 维度」：拿一个粗糙代理的失败去宣判整个维度死亡 = 范畴错误。
> 另有一本「family-wise 多重检验总账」，但它自己声明**只覆盖**「LLM 研究员注册表」的 17 条假设；
> **44 个基础因子的判死从未进入任何多重检验校正**（文档自己写着「28 因子基础库的置换 p 尚未入注册表，后续扩展点」）。
> 
> ---
> 
> ## 决策 1 —— 一个因子的「死」应该挂什么理由（核心）
> 
> 某因子 A（市销率）。它现在挂在代码里的死因是：「源覆盖不足（原文"数据源仅 1 年"）」。
> 该理由**已被一手实测证伪**：该数据表实际覆盖 10.7 年、1127 万行，A 与其同表兄弟覆盖完全相同。
> 
> 订正时被改写成：「源不是问题；但**同表、同宽窗的兄弟因子 B、C** 已实测 FAIL×3、逐 horizon 净 t 全为负 ⇒ **放宽窗口救不回该族**」。
> 
> ⚠ 我随后做的一手实测（从代码与运行日志读出）：
> - **B 与 A 不是"兄弟"，是恒等式**：代码逐字登记 `B = 1/A`（**同一数据列、同一张表**）。
> - **C 是另一个因子**（账面市值比 = 1/市净率），列不同、构造不同，与 A 不同维度。
> - **同批还有一个因子 D（市现率）**，其倒数形式从未被测；且 D 的宽窗**数据齐备**（1127 万行非空），只是**从没跑过回测**。
> - ⇒ 我推出：B 在宽窗上的 FAIL **数学上蕴含** A 在宽窗也 FAIL（单调倒数变换，排序精确反转 ⇒ IC 取反）；C 的 FAIL 对 A **什么也不能说**；D 的宽窗状态**真未测**。
> 
> **我的判断**：这句订正「结论可能对（A 确实死），但机制错」——
>   (i) 用了 C（另一维度）当证据 ⇒ 违反「代理≠维度」；
>   (ii) 把 2 个兄弟外推到「该族」⇒ 范围放大；
>   (iii) 而**真正有效的那条论据（B ≡ 1/A 的宽窗实测）根本没被写出来**；
>   (iv) D 没被测，却被「该族」捎带判死。
> 
> **请判**：
>   (a) 我的判断对不对？有没有我漏看的合法路径？
>   (b) A 的正确处置：只改理由（结论不变、机制改对）即可？还是**必须真跑一遍**宽窗（即便已有恒等式证据）？
>   (c) D 的正确处置选哪个：①现在真跑一遍宽窗回测 ②标注「宽窗未测」并**降级措辞**（不写"死"）③保持原状。
>       请给一个**能否执行的判据**（不是"建议权衡"）。
> 
> ---
> 
> ## 决策 2 —— 多重检验与"措辞强度"
> 
> 判死理由里引用的统计量形如：净 t = −2.1、−2.219、−1.111、**−0.645**、−0.959；
> 而措辞从「净 t 全为负」直接推出「**反向**」。
> （外部文献锚点：Harvey-Liu-Zhu 2016，多重检验后新因子需 |t|>3.0；多数已发表发现可能是假阳性。）
> 
> **请判**：
>   (a) 对一个「必须拿到**正** alpha 才会使用」的因子，判死是否本来就**不需要** FWER 校正
>       （单侧论证：t≈0 ⇒ 无 alpha ⇒ 不用）？还是说在「证伪登记簿」这种**要写进权威记录**的语境下，
>       FWER 校正变成必需？两者边界在哪？
>   (b) 拿净 t = **−0.645**（|t|<1，纯噪声）的负号推出「**反向**」，统计上成立吗？
>       「未测得 alpha」与「被证伪为反向」的措辞边界，请给一条可机械执行的判据（比如阈值/显著性要求）。
>   (c) 对 44 个基础因子，**最小可执行**的多重检验处理是什么？若成本高，只做哪一步？（给判据）
> 
> ---
> 
> ## 决策 3 —— 设计文档体检
> 
> 系统有约 120 份设计/规格/分析类文档，其中约 30 份**被代码自己在注释里引用为权威**（cite 路径）。
> 疑似问题类：文档里的「设计断言」建立在代理/假设之上、而代码后来漂移了；或文档与代码互相引用形成自证。
> 
> **请判**：给出一个**最小可执行**的设计文档体检法——
>   ①应先分哪几类（判据是什么）？
>   ②每类各查什么（要求**可复跑、有判据**，⛔ 不许给"通读一遍/评审一遍"这类不可执行的动作）？
>   ③优先级顺序（先说做哪一件事）。
> 
> ---
> 
> ⛔ 输出要求：每问先给**一句话判断**，再给**可执行动作 + 做完判据**。不要罗列选项让人选。

### 结论（`content`）

## 决策 1

**(a) 判断：你基本对，但关键符号要改：B=1/A 在 rank/quantile 下只给 gross 反向；净 t 还受成本项影响，B 负净 t 既不能推出 A FAIL，也不能直接推出 A PASS。C 是另一维度，D 未测，都无权杀 A。**

动作/判据：
1. 读回测管道，标记是否 `rank/quantile`，是否含 `winsor/std/中性化/OLS/Pearson/成本`。
2. 若纯 rank 且无成本/中性化：`t_A,gross = -t_B,gross`。B 负 ⇒ A gross 正。
3. 若有对称成本 c：`net_A = -net_B - 2c`。要判 A 必须拿 c 或实跑 A。
4. C：只可进 context，不可进 A 的判死证据；要用 C，先证明与 A 同维度/同暴露。
5. D：未测不能进“该族”死。

**(b) 判断：不能只改理由；必须得到 A 自己的宽窗净 t。若能从 B 日志+成本精确推出，则不重跑；否则真跑 A。**

动作/判据：
- 先从 B 的 wide log 取 `gross_B, cost_B`，按 `net_A = -gross_B - cost_A` 推；只要含中性化/OLS/Pearson/winsor，映射不成立，实跑 A。
- 完成判据：A 的 registry 行必须有 `wide_net_t_A_by_horizon, config_hash, log_path, decision`。
- 若 `t_A` 不达预注册使用门槛，才可写“未达门槛/死”；若达门槛，A 复活。禁止写“B/C 救不回”。

**(c) 判断：选①真跑 D 宽窗；若回测入口不存在，才自动降为②“宽窗未测”，禁止③保持原状。**

判据：
- D 宽窗数据非空且覆盖 ≥ 预设最小样本，且回测入口存在 ⇒ 必须跑。
- 完成判据：D 有 `wide_net_t_by_horizon + config_hash + log`。
- 跑不了则状态只能写 `宽窗未测`，禁用“死/证伪”；解除条件 = 出现一次可复跑回测日志。

---

## 决策 2

**(a) 判断：操作层“不用”不需 FWER；登记簿若写“死/反向/无 alpha”这种权威否定性发现，则需要 FWER/FDR。边界 = 是否声称否定性发现。**

动作/判据：
- 字段拆成 `not_used` 与 `falsified_reverse`。
- `not_used`：只靠使用门槛，如要求正 alpha 时 `t < 3.0` 即可不用，不做 FWER。
- `falsified_reverse`：必须 `q < 0.05`（BH/Bonferroni）且 `|t| ≥ 3.0`。

**(b) 判断：拿 `t = -0.645` 推“反向”不成立。**

机械判据：
- 写“反向”当且仅当：`t < 0`，左尾 `p_adj < 0.05`，`|t| ≥ 3.0`，且各 horizon 同号。
- 否则只能写：`未测得正 alpha（方向为负，不显著）`。
- `-0.645`：左尾 `p ≈ 0.26`，`|t| < 1`，直接判噪声，不能写反向。

**(c) 判断：最小可执行 = 把 44 个基础因子的主 horizon 现有测试并入 BH-FDR q 值列；死亡/反向声明必须引用 q。只做一步就做这个。**

动作/判据：
- 预注册一个主 horizon。收集 44 个 `t`，正向算右尾 p，反向算左尾 p，做 BH-FDR。
- 晋级：`t > 3.0` 且 `q < 0.05`。反向/死：`q < 0.05` 且 `|t| ≥ 3.0`。
- 若多 horizon 都用于决策，family = `44 × H`；否则只算主 horizon。
- 完成判据：registry 每行有 `factor_id, horizon, t, p, q, family_size, decision`。

---

## 决策 3

**判断：先建“代码引用 → 文档断言 → 可执行证据”表，先查死亡登记簿引用的断言；任何权威断言必须有非文档叶节点。**

① 先分类，判据：
1. 数据事实类：含表名/列名/年份/行数/覆盖率。
2. 构造公式类：含公式/恒等式/方向/单位/窗口/参数。
3. 统计结论类：含 t/IC/p/alpha/FAIL/PASS/horizon。
4. 参数流程类：含 universe/rebalance/neutralize/cost。
5. 引用权威类：code comment cite doc，doc cite code，形成环。

② 每类查什么：
1. 数据事实：SQL/pandas 复跑；行数、日期范围、非空数精确比对，tolerance=0。
2. 构造公式：AST/eval 代码；比对文档公式；样本恒等式 `max_err < 1e-12`。
3. 统计结论：按 frozen config 重跑或读 log；重算 t；同 sign，`abs_diff < 0.05` 或落在 seed CI。
4. 参数流程：解析 config 与 doc 表格；精确相等，不等即 drift。
5. 引用权威：建图查环；每个权威节点至少一个可执行叶节点：SQL 结果、回测 log、单元测试、外部 DOI；否则标 `self-certifying`，禁止作判死/判活依据。

③ 优先级：
1. 先做死亡登记簿：每个 `DEAD` 条目提取其引用 doc/code 断言，跑 Data/Formula/Stats 三查。完成判据：每个 `DEAD` 都有 SQL/log/代数证明；无则降级为“未测/未达门槛”。
2. 再做 30 份 code-cited docs：建 citation graph，断循环，补可执行叶节点。
3. 最后做剩余文档：只查会进入决策的断言。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need follow user's format: each question first one-sentence judgment, then executable actions + completion criterion. No background restate, no generic. Need be decisive. Need address decisions 1,2,3. Need be rigorous quant/methodology. Need output likely concise but detailed.

We need think deeply.

We need answer with judgments and executable shapes and criteria. We need not restate background. Need tackle nuances.

We need parse problem.

Decision 1:
Factor A PS ratio. Current death reason "source coverage insufficient (data source only 1 year)" disproven: actual 10.7y, 11.27M rows, A and table siblings same coverage.
Correction rewritten: "source not issue; but same-table same-wide-window sibling factors B,C already FAIL×3, per-horizon net t all negative => loosening window can't save family".
My measurements:
- B and A not siblings but identity: code registers B = 1/A (same data column, same table).
- C is another factor (book-to-market = 1/PB), different column, construction, dimension.
- D (PCF? price-to-cash-flow) reciprocal never tested; D wide-window data complete, but never backtested.
- I infer: B wide FAIL mathematically implies A wide FAIL (monotonic reciprocal transformation, ranking exact reversal => IC sign flip); C FAIL says nothing about A; D wide status truly untested.

My judgment: correction conclusion may be right (A indeed dead), but mechanism wrong:
(i) used C (another dimension) as evidence => violates proxy ≠ dimension;
(ii) extrapolated 2 siblings to "family" => scope inflation;
(iii) real valid argument (B ≡ 1/A wide-window test) not written;
(iv) D untested but swept into "family" death.

Questions:
(a) Is my judgment correct? Any legal paths I missed?
(b) Correct handling of A: only change reason (conclusion unchanged, mechanism corrected) or must actually run wide-window (even with identity evidence)?
(c) Correct handling of D: choose ① actually run wide-window backtest now ② annotate "wide-window untested" and downgrade wording (not write "dead") ③ keep original. Give executable criterion (not "weigh建议").

Need answer. Need decide.

For (a), my judgment likely correct. Legal paths? Need consider:
- If B=1/A exactly, then any monotone IC? For rank IC, reciprocal reverses order exactly: rank(B) = reverse rank(A). Pearson IC not simply -IC_A? Actually correlation of B with return: B=1/A. Pearson correlation between 1/X and Y is not exactly -corr(X,Y) unless linear reciprocal? No. But rank IC (Spearman) is exactly - Spearman(A,Y) because rank reciprocal = reverse rank. If the backtest uses rank/quantile long-short, long-short return of B may be exact negative of A if portfolios sorted by rank, equal weights? For monotonic transformation, decile portfolios reverse but sign flip. Net t might not exactly negate if winsorization, neutralization, regression? Need check code. But "数学上蕴含" maybe only for monotonic rank-based tests and same transforms. Need be precise: If B is computed as 1/A on same column and same preprocessing, and the test uses rank/quantile ordering, then the signal direction flips exactly. If test uses OLS cross-sectional regression on raw B vs A, not exact due nonlinearity. If factor is standardized/zscored, 1/A nonlinear. If neutralization residuals, not exact. If IC is Pearson, not exact. But net t sign? The factor in code may be validated sign already? Need note depends on test statistic. The user says "数学上蕴含" maybe assuming monotonic reciprocal and sort. We can refine: exact implication only for rank-based monotone tests; for Pearson/regression/winsorization it is near/not exact. Need mention as missed legal path? The legal path: If their test is rank IC / quantile long-short, yes; if not, need verify or run. Also if B's FAIL×3 and per-horizon net t all negative at wide window, then A's same wide test if rank-based would be positive? Wait careful: If B = 1/A, and B has negative net t (FAIL) for positive alpha? Suppose B return correlation is negative. Then A correlation is positive (if rank). That means A might PASS, not fail? Wait user says B FAIL and per-horizon net t all negative. For a factor, "FAIL" likely means no positive alpha; net t negative means if using B in its defined direction, returns negative. If B = 1/A, then A's IC = - IC_B. If B's net t all negative, A's net t all positive. That would imply A passes! Wait, but user's "B wide FAIL mathematically implies A wide FAIL" says reciprocal monotonic reversal => IC取反. If B net t negative, A net t positive. That does not imply A fail; it implies A's inverse direction has negative, so A has positive alpha. Wait maybe "FAIL×3" means factor failed in all three horizons? If B has negative net t, then A has positive net t and would be good if positive alpha required. Hmm critical. Let's parse.

Original correction: "兄弟因子 B、C 已实测 FAIL×3、逐 horizon 净 t 全为负 ⇒ 放宽窗口救不回该族". They use B,C fail with net t negative to say A dead. But if B=1/A, B net t negative implies A net t positive (for rank/quantile) if same sign convention. That would mean A might actually be alive if B is just reciprocal? Wait maybe B=1/A but code registers B as same? Let's reason.

Factor A = 市销率 (P/S). Its reciprocal maybe S/P (sales yield). If B = 1/A = S/P. If B FAIL with net t negative, meaning high S/P predicts negative returns? Then high P/S (A) predicts positive returns? That would be weird but possible? If B has negative alpha, A has positive alpha. So B's fail would be evidence A passes, not fails, assuming B is tested as a factor with same direction (higher B -> higher future return). But maybe factor definitions include expected sign? If a factor is "value" then high book-to-market has positive alpha; low price-to-sales maybe? Wait P/S: high P/S = expensive/growth, likely negative alpha. Sales yield (S/P) = cheap/value, likely positive alpha. If B = S/P and B net t negative, then cheap (high S/P) predicts negative returns, so expensive (high P/S) predicts positive returns. That contradicts prior. But data can.

Wait maybe "净 t 全为负" means after neutralization? If B = 1/A, and B net t negative, then A net t positive. So if the requirement is positive alpha, A would be a candidate, not dead. Unless code's sign convention for A already opposite? Need be careful. The user states: "B 在宽窗上的 FAIL 数学上蕴含 A 在宽窗也 FAIL（单调倒数变换，排序精确反转 ⇒ IC 取反）". Is that true? If IC_B is negative, IC_A = -IC_B positive. So if B FAIL because IC_B negative, A does not fail; A has positive IC. Unless FAIL is defined as |t| not positive? But the context says "必须拿到正 alpha 才会使用". So negative alpha for B means positive alpha for A. Therefore B's negative net t is not evidence A dead; it's evidence A alive (or at least inverse alive). Wait maybe A and B are both defined as price-to-sales? Let's parse code: B = 1/A. If B factor is "sales yield". They may test B with expected negative sign? Usually factor validation may consider direction sign? The "net t" maybe net of costs, and they require positive alpha. If B net t negative, B's raw signal has negative alpha; its inverse A has positive alpha. So yes.

But user says "B wide FAIL mathematically implies A wide FAIL" maybe they assume if B fails, its inverse also fails? That is false for directional alpha. If failure means no significant alpha (t≈0), inverse also t≈0. But if B has significantly negative t, inverse has significantly positive t. So "FAIL×3、净 t 全为负" would not imply A fail; it implies A positive. Unless "FAIL" is not "negative alpha" but "no alpha" and the negative t values are just negative but insignificant? They listed net t = −2.1, −2.219, −1.111, −0.645, −0.959. For B maybe net t all negative. If B is inverse, A's net t would be +2.1, +2.219, +1.111, +0.645, +0.959. Some >2. Not all significant. But if threshold |t|>3, none pass. But if positive alpha required, A might be positive but not robust. Hmm.

Need answer decision 1 (b): A's correct handling: Does B's wide FAIL imply A fail? Actually it implies A's alpha sign is opposite. If B fails, A might pass in the opposite direction. So if B was tested at wide window and has negative t, then A's wide test is effectively already run (for rank-based) and shows positive t. Thus A should not be killed by B's failure; rather A may be revived or at least needs sign-corrected interpretation. But user's own judgment says "B wide FAIL mathematically implies A wide FAIL". Is that wrong? Need decide. Let's re-read: "B 与 A 不是"兄弟"，是恒等式：代码逐字登记 B = 1/A（同一数据列、同一张表）。" "我推出：B 在宽窗上的 FAIL 数学上蕴含 A 在宽窗也 FAIL（单调倒数变换，排序精确反转 ⇒ IC 取反）". Wait if IC取反, a negative IC for B becomes positive IC for A. If B FAIL because negative IC, A PASS. If B FAIL because no positive alpha? Hmm. Maybe their factor B is defined such that both A and B are expected to have negative alpha? But the system says "必须拿到正 alpha 才会使用". So no. Maybe they define B's "net t" as after reversing sign? Let's not assume. Need explicitly state: The implication is not "same FAIL"; it's sign flip. Therefore B's negative net t at wide window is actually direct evidence for A (if rank/quantile). If B's t were negative, A's t positive. So the correction's conclusion "A dead" is not supported by B; it's contradicted unless A's code/test sign already accounts for inverse. Wait if A's death reason is "source coverage不足" originally, they want to update to something else. If B wide FAIL negative, then A might be alive. But user says conclusion may be right (A indeed dead). We need judge whether A indeed dead. They might have other evidence? They didn't provide. The correction's mechanism wrong. Question (b) asks: A correct handling: only change reason (conclusion unchanged, mechanism corrected) or must actually run wide window (even with identity evidence)? We need say: Must actually run A's wide-window test under the exact same pipeline, because identity does not prove A FAIL; it proves sign flip. Unless the test is rank-based and you are willing to invert sign, then B's negative t is a valid A test (A's t = -B's t) and you must record that as A's wide-window result. But if B's wide-window test was actually run and B is exact reciprocal, then you already have A's wide-window statistic (with sign reversed) for any rank/quantile monotone test. So no additional run needed for A if you can mechanically map B's test to A's test. But if B's test is not exact reciprocal (winsorization, standardization, neutralization, regression, raw Pearson), then run A. Since the code registers B=1/A, but the backtest may include transformations. Need inspect pipeline. Executable判据: If test statistic is Spearman rank IC or quantile long-short using only sorted ranks of raw factor, then A's wide-window t = -B's wide-window t exactly; no rerun needed, just record. If the pipeline does cross-sectional OLS, Pearson IC, winsorization before ranking? Winsorization of reciprocal changes ranks at tails? Actually monotone winsorization? If winsorize A, then reciprocal winsorize not same. If neutralize by regression on industry/size, residual of 1/A not negative residual of A. Then rerun A. So criterion based on code path.

But wait user asks: "A 的正确处置：只改理由（结论不变、机制改对）即可？还是必须真跑一遍宽窗（即便已有恒等式证据）？" We need answer decisively. We can say: Not "only change reason"; either run A or use B's test as A's test under sign inversion. If B's wide-window test exists and test is rank/quantile monotone, you already have A's wide-window result, so no new backtest; but you must rewrite A's death reason as "A wide-window net t = +... (sign-flipped from B), FAIL/PASS under threshold ...". If B's test is not exactly rank-monotone pipeline, run A. But if B FAIL means negative t, A may not be dead. The conclusion "A dead" depends on A's actual t and threshold. If A's t positive but below threshold, it's "未达使用门槛", not "证伪为反向". If A's t > threshold, it's alive. So cannot preserve "A dead" solely from B. Need run or map. The completion criterion: a record with A's exact wide-window net t per horizon, same pipeline, sign convention, and decision under pre-registered threshold. If using B, show algebraic proof of sign flip for that pipeline and log the mapping.

Need maybe mention if B's net t = -2.1, then A = +2.1. Under HLZ |t|>3, A fails to meet discovery threshold, but not killed as reverse. So "A dead" may still be true under high bar (not positive alpha with |t|>3). But the issue: B's negative t is not evidence of no alpha, it's evidence of positive alpha of magnitude 2.1. So if threshold >3, A not usable; if threshold 2, A might be usable. So need pre-registered threshold.

Decision 1(c): D correct handling. Options: run wide backtest now; annotate untested and downgrade wording; keep original. Need give executable criterion. D (price-to-cash-flow) reciprocal never tested; D wide data complete but never backtested. Correct: Do not write "dead". Since data complete, run it. But question asks choose one and give判据. We can say: If D has no wide-window result and wide data is complete, the execution cost is one backtest; the correct action is ①真跑一遍宽窗回测. If for some reason cannot run now, then ② mark "wide-window untested" and downgrade to "未测/待测", not "死". But since user asks "选哪个" and "能否执行判据", we need not give options? They want a decision. We can set criterion: If D's data coverage >= minimum required (e.g., same 10.7y/1127万行) and code path can run within a fixed budget, then must run. If run fails due missing code? Then not dead, status "untested". So the判据: "宽窗数据齐备且回测入口存在 ⇒ 执行回测；若回测完成且按预注册口径不达门槛 ⇒ 才可写死。若无法执行，则状态只能降到 ‘宽窗未测’ 并禁止使用‘死/证伪’字样；解除条件=出现一次可复跑回测日志。" This is executable.

Need also discuss (a) legal paths missed. Legal paths:
- If A's death is not about alpha but about source coverage, and source coverage now disproven, then original death reason invalid; need new reason. No legal path to keep original.
- If B=1/A and B wide FAIL negative, then A wide alpha sign flips; so correction's mechanism not just wrong, it points opposite. This is a missed legal path: A might be alive or at least "positive but insignificant".
- If C is same dimension? User says C different dimension; if C is book-to-market = 1/PB. Does it correlate with A? Not identity, different dimension. Could be used as prior/control? Legally, C's failure can only affect "value family" if you define family as "value dimensions" and use Bayesian shrinkage? But "代理≠维度" says cannot kill dimension by proxy. For A specifically, C's failure cannot be direct evidence. It can be used as context if A shares common risk exposure, but then need factor-level correlation/exposure test, not just family label. So no legal path to use C as direct proof.
- D untested cannot be swept; legal path is to run or mark untested.
- "同族" scope: If they define family by data table, that's not a factor dimension; B identity and D different ratio; C different table? Need define family by code/economic construction. Scope inflation is invalid.

Decision 2:
Cause of death cites net t = -2.1, -2.219, -1.111, -0.645, -0.959; wording from "net t all negative" to "反向". External anchor HLZ |t|>3.0.

Questions:
(a) For a factor that must have positive alpha to use, is death judgment originally not needing FWER? Single-sided argument: t≈0 => no alpha => not use. Or in "falsification registry" authoritative record, FWER necessary? Boundary?
Need judge. We need think.

The context: Factor must have positive alpha to be used. For a go/no-go decision, you don't need FWER to reject using it. If t is not large positive, you don't use. FWER matters when you claim a discovery (positive alpha) or when you claim "no effect" / "reverse" as a scientific finding. For internal falsification, if you only need to decide not to allocate to factor, a low t (including negative) is sufficient: no positive alpha evidence. But if the registry writes an authoritative claim "this factor is dead / no alpha / reverse", then multiple testing matters because with 44 factors, some will have t<-2 by chance. However, for "not use" the cost of false negative (killing a true factor) is real. If you have 44 factors, testing each at t<-2 or t<0? Wait to kill for no positive alpha, you need evidence against positive alpha. A negative t doesn't provide strong evidence against positive alpha unless one-sided p small. t=-0.645 is not evidence. But if t is simply not > threshold, absence of evidence is not evidence of absence. To kill as "no alpha", you need equivalence test / power. But for "not use", you can always not use due to insufficient evidence. But registry "死" implies stronger. So boundary: Operational exclusion does not need FWER; epistemic death/negative claim does. In registry, if "dead" means "do not use unless new data", maybe can be based on operational threshold. But if it claims "no alpha" or "reverse", need FWER and adequate power. We can give criterion: For "not use" label, require one-sided p for positive alpha > α (e.g., t < 1.64 or < 2.0) or simply not above gate; no FWER. For "dead/falsified" label, require multiple-testing adjusted one-sided p for H0: α≤0? Wait to reject positive alpha? Actually to kill as no positive alpha, need test H0: α ≥ min positive? Or equivalence. Standard hypothesis testing cannot prove null. Need define minimum economically meaningful alpha δ. Then test H1: α ≤ δ (or α=0?) against H0: α > δ. If reject H0, can say "not positive enough". With multiple testing, adjust. But HLZ is for discovering positive alpha, not for killing. For negative/reverse claim, need two-sided or one-sided against positive? Hmm.

Let's structure: There are two claims:
1. "Not eligible for use" (operational): need no evidence of positive alpha above threshold. This is a screening decision; FWER not required because you're not claiming discovery. You can set a gate: require t>3 (HLZ) for use. If t<3, don't use. That's conservative and no FWER needed for rejection? Actually requiring t>3 already accounts multiple testing for discovery. If t<3, you don't use. You don't need FWER to say "not used".
2. "Factor is dead / no alpha / reverse" (registry fact): requires evidence against the possibility of positive alpha. For "no alpha", need power/equivalence; for "reverse", need significant negative alpha after multiple testing. That does need FWER because you're making a directional/negative scientific claim across many tests.

Boundary: The registry entry should distinguish "not promoted" vs "falsified". "Not promoted" no FWER. "Falsified as reverse/no alpha" yes FWER (or FDR) and pre-specified threshold. The "death" label should be reserved for ②③④? Actually the falsification registry has four types: 测了没翻 / 数学不可能 / 零对象 / 零触发. "测了没翻" likely means tested and didn't flip? Wait "报0的四类": 测了没翻 / 数学不可能 / 零对象 / 零触发. "测了没翻" maybe means after testing, no alpha? Need not.

We need answer (a) with one-sentence judgment: 判死分两层：操作层"不用"不需FWER；登记簿若写"证伪/反向/无alpha"则必须FWER或FDR，边界是是否声称一个跨因子的发现/否定性事实。 Then executable.

(b) From net t=-0.645 (|t|<1, pure noise) negative sign to "reverse": statistically invalid. Need give mechanical criterion for "未测得 alpha" vs "被证伪为反向". Need threshold/significance requirement. We can propose:
- For "反向" claim: require one-sided p for H0: α≥0 against α<0, after multiple-testing adjustment, at pre-specified α (e.g., BH-FDR 5% or Bonferroni α/m), AND |t| ≥ 3.0? Wait HLZ for positive discovery; for negative claim maybe also need |t|≥3.0 to avoid false discoveries. Also require economic significance: |net t| > 3 and sign consistent across horizons? But if multiple horizons, need family-wise over horizons too. Mechanical: reverse if adjusted one-sided p_neg < 0.05 AND |t| ≥ 3.0 AND net alpha < - cost threshold (e.g., annualized -2%). If not, label "no positive alpha" or "untested/insufficient evidence". For "未测得 alpha": if t not > threshold for positive (e.g., t < 3.0), you can say "未达使用门槛"; if t negative but |t|<3, say "方向为负但统计上不可区分于0，未证伪为反向". 
But user asks "拿净 t = −0.645 的负号推出反向，统计上成立吗？" Answer no. Need "可机械执行判据（阈值/显著性要求）". Could give specific: For "反向" require |t| ≥ 3.0 (or at least 2.0? HLZ anchor says new factor needs |t|>3.0. But here they are killing, not discovering. To avoid false reverse, use same |t|>3.0. Also multiple-testing: adjusted p < 0.05. If using Bonferroni for 44 factors, α=0.05/44≈0.00114; two-sided z≈3.25; one-sided z≈3.06. So |t|>3.0 roughly matches. Good. So mechanical: reverse only if |t| ≥ 3.0 AND sign negative AND at least 2 of 3 horizons? Hmm. For per-horizon t, if one horizon t=-3.2 but others -0.6, do you call reverse? Better require same sign and at least one |t|≥3 after multiple testing, or composite? The user wants boundary. We can say: per-horizon reverse claim requires every horizon negative (same sign) AND at least one horizon |t|≥3 AND no horizon positive with |t|>3? Or use min? Let's design a simple mechanical rule:
- Compute one-sided p for α<0 for each horizon.
- Apply BH across all factor-horizon tests in the batch.
- Label "反向" only if BH q < 0.05 on the primary horizon (or pre-specified horizon) and |t| ≥ 3.0, and sign is negative; for multi-horizon, require direction consistent in all horizons and at least primary horizon q<0.05.
- Else if t ≤ 0 but not meeting, label "未测得正alpha（方向为负但不显著）".
- If t > 0 but below use threshold, "未达门槛".
This is executable.

But note: If you require positive alpha to use, negative t with |t|<1 is not "reverse"; it's just not positive. The correct label: "未测得正 alpha" or "未达使用门槛". "反向" is a stronger claim: α<0 significantly after multiple testing.

(c) For 44 base factors, minimal executable multiple testing. If cost high, only do哪一步? Need give判据.
We need propose minimal multiple testing treatment. They already have family-wise ledger only covers 17 LLM hypotheses, not 44 factors. Need incorporate 44 factors. Minimal: For all 44 factors × horizons × specifications actually used to declare "pass/dead", collect raw p-values; apply Benjamini-Hochberg FDR (or Bonferroni for death?) to the family of "base factor tests" separately. Since 44, Bonferroni threshold 0.05/44=0.00114 (|t|>3.25 two-sided, one-sided ~3.06). But if they use HLZ |t|>3.0, that's close. Minimal step: Don't re-run everything; take existing test statistics for the 44 factors at the canonical wide window/horizon, convert to one-sided p for positive alpha, apply BH-FDR at 5% across 44 (or 44×horizons if horizons are separate). Freeze a "base-factor multiplicity ledger" with factor ID, horizon, t, p, q, decision. Then any new death/keep claim must use q. If only one step due cost: apply Bonferroni/BH to the existing 44-factor screen at the primary horizon and use adjusted p/q, not raw t. But need caution: For killing, if using FWER, Bonferroni controls false death; for discovery, HLZ threshold. They ask "最小可执行的多重检验处理是什么？若成本高，只做哪一步？" We can say: Create a single pre-registered family: 44 base factors at the canonical horizon (or horizons if independent) that enter the same decision. Use BH-FDR 5% for death/not-use claims and HLZ |t|>3 for promotion. If only one step: compute BH q-values for the 44 existing primary-horizon tests and require q<0.05 for any "dead/reverse" claim; for "not use" you don't need it, but for registry "dead" you do. Alternatively, if cost high, "只做一步" = apply Bonferroni threshold 0.05/44 to all new factor death claims. This is cheap. Which is better? Need decide.

Need also address 17 LLM vs 44 factors. The total ledger should include both? If they are separate families, can adjust separately, but if both compete for same trading capital/use, they should be one family. Since single-person, paper trading, maybe all hypotheses share one family. Minimal: Define family by "claims entering the same decision record": at least 44 base + 17 LLM = 61. But user asks for 44 base factors. We can say: Minimal: add 44 to the existing family-wise ledger as a separate block but with combined correction if both can be promoted. If only one step, apply Bonferroni over 44 (or 61) to existing primary-horizon p-values. The judgment: HLZ |t|>3.0 already approximates Bonferroni for 44 (one-sided 0.00114 -> z=3.06), so enforce |t|>3.0 for any positive alpha discovery across 44, and for "reverse/dead" claims require |t|>3.0 with FDR/Bonferroni. That may be enough minimal.

Need be precise: For 44 factors, multiple testing correction for discovery: if using HLZ, threshold |t|>3.0. But for death by no positive alpha, you don't need multiple testing? Wait if you're scanning 44 factors and killing those with negative t<-2, you'll have false deaths. But "not use" is safe? If a true factor has negative sample t by chance, you might discard it; that's a false negative. Multiple testing doesn't control false negatives; power does. FWER for negative claims controls false positives of declaring "reverse/no alpha". So for "dead" claims, use adjusted p for α<0 or equivalence. Minimal: For all 44, apply BH-FDR to negative-direction p-values when writing "reverse". For "no positive alpha", use equivalence/power. But if they just want not use, no correction.

Need maybe propose a "two-tier registry":
- Tier U (Use gate): require positive alpha with |t|>3.0 (HLZ). No FWER needed for exclusion because not claiming discovery. If not >3, status "未达使用门槛".
- Tier D (Death/reverse): require adjusted p (BH q<0.05 or Bonferroni) for the specific negative/null claim. For t=-0.645, not even close, so cannot write reverse. Status "未测得正alpha".

Now Decision 3: Design doc体检. Need give minimal executable audit method for ~120 docs, ~30 cited by code as authority. Suspected: design assertions based on proxies/assumptions, code drifted; or docs and code circular cite. Need:
① 先分哪几类 (判据是什么)?
② 每类各查什么 (可复跑、有判据, no "read through")
③ 优先级顺序 (first thing).

Need design a doc/code audit. We need be specific and executable. Think of categories based on relationship between doc claims and code:
- Category A: Docs with assertions about data coverage/counts/columns. Suspected drift. Check via code/SQL. Criterion: doc says N rows/years/columns; run query; mismatch.
- Category B: Docs with factor definitions/formulas/identities. Check by executing code and comparing to doc. Criterion: doc formula vs code formula; sample outputs; exact match? e.g., B=1/A.
- Category C: Docs with statistical claims/ thresholds (t, IC, p, windows). Check by rerunning backtest or extracting log. Criterion: doc t vs registry/log; recompute.
- Category D: Docs cited by code as authority. Need verify citation actually holds: code comment cites doc for parameter/assumption. Check if doc contains that parameter and if code matches. Criterion: parse comments, extract cite path and claimed parameter; compare doc text/table.
- Category E: Circular/self-referential docs (doc cites code; code comments cite doc; no external data). Need break cycle: require each authoritative assertion to have a "ground truth" artifact: data query, backtest log, unit test, or external reference. Criterion: no circular path; at least one leaf is executable evidence.
- Category F: Design assumptions vs implementation drift: semantics/units/timing (e.g., window length, rebalance, neutralization). Check via unit tests/golden samples.

Need minimal executable method. We can propose:
1. Build a citation graph: nodes = docs, code files/comments, data/log artifacts. Edges = cite path in code comments, doc references. Use grep/script to extract citations. Classify each cited doc by what it is cited for: parameter, formula, data coverage, statistical conclusion, architecture/assumption.
2. For each cited doc, extract all "assertions" that are machine-checkable: numbers, formulas, table names, column names, windows, thresholds. Represent as assertions with ID.
3. For each assertion, map to an executor: SQL query, unit test, backtest run, code AST/eval. Run and compare. Criterion: exact match or within tolerance; if no executor, mark "unfalsifiable" and downgrade from authority.
4. Prioritize by "authority and drift risk": first docs cited as authority for data coverage and factor definitions (especially death reasons), because they directly affect decisions. Then statistical claims. Then architecture.

Need give categories and checks. The user asks: "①应先分哪几类（判据是什么）？②每类各查什么（要求可复跑、有判据，⛔ 不许给"通读一遍/评审一遍"这类不可执行的动作）？③优先级顺序（先说做哪一件事）."

We need maybe define categories by "what kind of claim" not by doc type:
- A: 数据事实类 (coverage, row counts, column availability, missingness)
- B: 构造/公式类 (factor definition, identity, transformation, sign)
- C: 统计/回测结论类 (t, IC, alpha, p, FAIL/PASS, horizon)
- D: 流程/参数类 (window, rebalance, universe, neutralization, cost)
- E: 引用/权威类 (code cites doc, doc cites code, circular)
Maybe also "假设/代理类" (proxy vs dimension).

For each:
A: Run SQL/DataFrame query for doc assertion (table, date range, row count, non-null count). Criterion: exact number or within stated tolerance; if mismatch, doc invalid.
B: Parse code AST to get factor formula; compare with doc formula; run on sample and check identity (e.g., B=1/A) with max error < 1e-12. Criterion: exact algebraic equivalence or documented drift.
C: Extract doc t/p from text/JSON; re-run backtest with frozen config or locate log; recompute t; criterion: same sign, same horizon, abs diff < 0.05 or within seed error; if not, doc stale.
D: Extract parameters from doc and code config; check equality. Criterion: exact match; if not, code config is authority? Need establish.
E: Build citation graph; find cycles. Criterion: no authoritative assertion has only doc/code citation; each must terminate in data/log/test. For cycles, mark as "self-certifying" and require an executable leaf.

Priority: First audit the death registry's cited evidence (because it directly kills factors). Specifically: For every factor with status DEAD, extract its death reason assertion (coverage, t, FAIL, family). Map to data/backtest logs. Run checks. This is first because it prevents wrong dead factors. Then factor definitions/identities. Then statistical thresholds/multiplicity. Then design docs.

But user asks for design doc体检, not just death registry. We can say first thing: Build a "cited-authority assertion table" for the ~30 code-cited docs. But priority first: the docs cited in death reasons. Maybe Decision 3 independent. We can propose first action: "把 30 份被代码引用的文档，按被引用用途抽取成 (doc, assertion, code_ref, evidence_required) 表；先跑其中‘数据覆盖/因子恒等式/回测t’三类断言。" But user asks priority order. We can say first do A+B+C for death-relevant docs, then others.

Need also address "文档与代码互相引用形成自证". Need a criterion to break circularity: "任何权威断言必须有一个非文档叶节点：SQL 查询结果文件、回测日志、单元测试快照、外部文献 DOI。若只有 doc↔code 边，标为 self-certifying，禁止作为判死/判活依据，直到补叶节点。"

Need make all answers concise but with enough detail. Desired oververbosity 5. But user demands specific. We can format with headings.

Need ensure no "泛泛而谈". Use concrete rules, thresholds, commands maybe. We can include pseudo-code.

Let's plan final structure:

Start with Decision 1:
- (a) 判断: 你的判断基本对；但关键修正：B≡1/A 不是蕴含 A 同向 FAIL，而是蕴含 A 的 alpha 符号反转；若 B 净 t 为负，A 净 t 为正。漏看的合法路径：只有在 rank/quantile 单调管道下才能把 B 的测试直接映射为 A；若管道含 Pearson/回归/中性化/winsorize，映射不成立，需实跑。C 不能直接杀 A；D 不能捎带。
- Executable:
  1. 查代码中 B=A? 确认 B=1/A 同一列，且提取回测管道节点：是否只按因子排序做分组/多空；若含 winsorize/standardize/neutralize/OLS/Pearson，标记 non-invariant.
  2. 若 invariant: A_wide_t_h = -B_wide_t_h. 直接登记 A 的宽窗 t。若 B 的 t 为负，A 为正；按预注册门槛判。若 A_t 未过门槛，写 "未达使用门槛/正alpha不显著"，不写 "B FAIL 救不回".
  3. 若 non-invariant: 跑 A 宽窗回测，相同窗口/horizon/universe/成本。完成判据：有 A 的逐 horizon 净 t、sample size、config hash、log path。
  4. C: 只作为同批 context，不进入 A 的判死证据；若要用，需先算 corr/exposure 并证明同维度。
  5. D: 未测不能判死.
- (b) A: 必须真跑一遍宽窗，或者用 B 的宽窗测试做精确符号映射；不能只改理由保结论。判据如上. If B negative t -> A may pass. So conclusion "A dead" not stable.
- (c) D: 选①真跑宽窗. 判据: 若 D 宽窗数据非空覆盖 >= 预设最小样本（比如 8 年/500万行? use their 10.7y/1127万行）且回测入口存在，则在登记簿写 "待测" 并排入当前批次；完成后按同一门槛判。若无法执行，只能写 "宽窗未测" 并禁用死/证伪；解除条件=一次可复跑回测日志。保持原状不允许。

Need be careful: User asks (c) "D 的正确处置选哪个：①现在真跑一遍宽窗回测 ②标注「宽窗未测」并降级措辞（不写"死"）③保持原状。请给一个能否执行的判据". They want one of three. I can say "选①；若执行入口不存在则自动落到②，但不得③。判据..." That is decisive.

Decision 2:
- (a) 判断: 操作层排除不需要 FWER；登记簿若写 "死/反向/无alpha" 作为权威结论则需要 FWER/FDR。边界: 是否声称一个可被复查的否定性发现。 
  Executable: Define two labels: "未达使用门槛" (can use raw t, no FWER; e.g., require t>3 for use) vs "证伪/反向" (require adjusted q<0.05 and |t|≥3). Registry schema must include label and adjustment.
- (b) 判断: t=-0.645 推反向不成立。 
  Executable机械判据:
  - 反向 iff: 同 horizon 的净 alpha < 0，且 |t| ≥ 3.0，且 BH/Bonferroni q < 0.05（或 one-sided p_adj < 0.05），且至少 2/3 horizons 同号；否则只能写 "未测得正alpha（方向为负，不显著）".
  - 未测得 alpha iff t ≤ 0 或 t < use threshold but not meeting reverse criterion.
  - 正 alpha 使用 iff t ≥ 3.0 (or q<0.05) and alpha > cost.
  For t=-0.645: |t|<1 => 直接判 "噪声", not reverse.
- (c) 判断: 最小可执行 = 把 44 因子现有主 horizon 测试并入同一 multiplicity ledger，用 BH-FDR 5% 控制死亡/反向声明；若只能做一步，先做 Bonferroni/BH q 值覆盖 44 因子主 horizon。
  Executable:
  - 收集每个因子在 canonical horizon 的 t 和 p (one-sided for positive; for reverse use negative side).
  - Apply BH across 44 (or 61 with LLM if same decision). Compute q.
  - For promotion: require t>3.0 (HLZ) and q<0.05? Actually HLZ is for discovery. For death/reverse: require q<0.05 and |t|≥3.
  - If only one step: compute q for 44 primary-horizon tests and attach to registry. No re-run.
  - Completion criterion: registry has factor_id, horizon, t, raw p, q, family_size, decision; all new "dead/reverse" entries reference q<0.05; otherwise downgraded to "未达门槛/未测".

Need maybe note multiple horizons: If 44 factors × 3 horizons = 132 tests, adjust across that if each horizon separately claim. Minimal: choose one primary horizon pre-specified; do not multiply. If you make claims across horizons, include them in family. This is important.

Decision 3:
- 判断: 可执行体检 = 建“代码引用→文档断言→可执行证据”表，先杀循环引用和无叶节点断言。
- ①分类判据:
  1. 数据事实类: 断言含表名/列名/年份/行数/覆盖率/缺失率。
  2. 构造公式类: 断言含公式/恒等式/方向/单位/窗口/参数。
  3. 统计结论类: 断言含 t/IC/p/alpha/FAIL/PASS/horizon。
  4. 参数/流程类: 断言含 universe/rebalance/neutralize/cost/execution。
  5. 引用权威类: code comment cites doc path; doc cites code; cycles.
- ②每类查什么:
  1. Data: SQL query; criterion exact match or within stated tolerance; generate artifact hash.
  2. Formula: AST/eval code; compare to doc formula; sample identity max error < 1e-12.
  3. Stats: re-run frozen backtest or extract log; recompute t; criterion same sign, same horizon, diff < 0.05 or seed CI.
  4. Params: parse config and doc; criterion exact equality; if mismatch, flag drift.
  5. Citations: build graph (grep cite paths); find cycles; criterion each authority node has at least one executable leaf (SQL/log/test/external DOI); else mark self-certifying.
- ③优先级:
  First: 对死亡登记簿里所有被引用的文档断言做 Data/Formula/Stats 三查，因为直接改变因子生死。 Specifically, start with factor A/B/C/D case. Then break cycles for code-cited docs. Then remaining docs.
  Completion criterion for first: every DEAD entry has a linked evidence artifact (SQL result, backtest log, algebraic proof) and no circular-only support.

Need maybe include "可复跑" commands? We can mention "脚本 extract_assertions.py, run_assertion.sh". But not necessary? User asks "可执行形状". We can give pseudo-schema.

Need ensure final answer doesn't restate background. Use concise.

Need also maybe mention "代理≠维度" in Decision 1: C is another dimension, cannot be evidence. Good.

Potential issue: In Decision 1, user's own judgment says "B wide FAIL mathematically implies A wide FAIL". We need correct them. Is that okay? Yes. Need be explicit: "这里你有一个反了：若 B=1/A，B 的净 t 为负，则 A 的净 t 为正（rank/quantile 管道下）。所以 B 不是 A 的死因证据，反而是 A 的正 alpha 证据（或至少需按门槛重判）。" This is crucial. Let's verify: Suppose B = 1/A. Rank(B) = N+1 - Rank(A). Spearman IC(B, y) = - Spearman IC(A, y). If B net t = -2.1 (negative alpha), then A net t = +2.1 (positive alpha). So yes. If B "FAIL×3" because t negative, then A "PASS×3" in sign? If threshold |t|>3, not pass. But sign positive. So conclusion "A dead" may be wrong if A has positive t=2.1. If use threshold >3, A still not usable. But death reason should say "A wide t=+2.1, below HLZ threshold; not promoted" not "B FAIL". This is a key insight.

But wait: What if B is defined as A? They said code registers B = 1/A. Maybe B's "net t" is already computed with a sign flip? For example, if B is "sales yield", they might define expected sign positive. If B has negative net t, then A (P/S) has positive net t. Yes. If they require positive alpha, A might be a positive alpha factor. So the correction that "brothers B,C failed => A dead" is not just mechanism wrong; it may be opposite. Need state.

Need consider if A's death original reason "source coverage不足" is disproven. If A actually has positive t=2.1, maybe A should be revived? But if threshold is 3, no. The user says "结论可能对（A 确实死）". We can say: "结论是否对取决于预注册门槛。若门槛是 |t|>3 或 q<0.05，A 的 t=2.1 仍不达标，可以说未达门槛；但不能说被 B 证伪为死/反向。若门槛是 t>2，A 反而活。" So not necessarily dead.

Need answer (b) "只改理由（结论不变、机制改对）即可？还是必须真跑一遍宽窗（即便已有恒等式证据）？" We can say: "不是只改理由；必须把 B 的宽窗测试按符号反转映射成 A 的宽窗测试，或实跑 A。若映射成立且已有 B 宽窗日志，则不需要重跑；若映射不成立，则必须重跑。不能保留‘结论不变’除非 A 的宽窗 t 本身不达门槛。" So the decision depends on actual t. But we can give a criterion: "先做映射/重跑，得到 A 的 t_A。若 t_A 不达使用门槛，可写死/不晋级；若 t_A 达门槛，则 A 复活。判据不是 B 的 FAIL，而是 A 的 t_A 与门槛。" This is decisive.

Need maybe define "死" in registry. If "死" means "not use", then A can be dead if t_A < threshold. But if t_A positive 2.1, under HLZ |t|>3, not use. So conclusion "not use" can remain, but reason should be "A's own wide-window t below threshold" not "B FAIL". If t_A positive and above threshold, conclusion changes. So (b): Must run/map to get A's own wide-window statistic; cannot just change narrative.

Decision 2(a): Need maybe tie to HLZ. HLZ says for new factor discovery, |t|>3.0. For death, if you require positive alpha to use, you can simply not use if |t|<3.0. But if you write "dead", you need FWER for negative claim. The boundary: "使用门槛" vs "证伪登记". We can say: "证伪登记簿是权威记录，里面写‘死’就是否定性发现；因此 FWER 必需。若只写‘未达使用门槛’，不需要 FWER。" This matches user's suspicion. Good.

Decision 2(b): Mechanical判据:
- 定义 "反向" = 有统计证据支持 α<0，而非仅仅样本 t<0。
- 阈值: 使用单侧 p_adj < 0.05（BH-FDR across family）且 |t| ≥ 3.0（HLZ 锚点）。如果 horizon 数 k，且作多 horizon 声明，则把 horizon 也纳入 family。若要更严，Bonferroni: |t| ≥ Φ^{-1}(1-0.05/(2m)) ≈ 3.25 for m=44? Actually one-sided for α<0: p_one < 0.05/m. For m=44, p_one < 0.001136, z ≈ 3.05. So |t|≥3.05. HLZ |t|>3.0 close. Use |t|≥3.0.
- 对 t=-0.645: p_one for negative? If testing α<0, p = Φ(-0.645?) Wait t=-0.645, one-sided p for α<0 = P(T < -0.645) ≈ 0.26? Actually if t negative, evidence for negative is 1 - Φ(t)? For t=-0.645, p_neg = P(T ≤ -0.645) ≈ 0.26. Not significant. So cannot reverse.
- For "未测得 alpha": if t not > use threshold (e.g., t < 3.0) or positive p not significant. But if t negative and not significant, write "未测得正alpha，负方向不显著".
- For "无 alpha" equivalence: need TOST with δ, e.g., 90% CI within ±0.2 Sharpe? But maybe too much. The user asks "未测得 alpha 与 被证伪为反向". We can focus on reverse.

Decision 2(c): Minimal multiple testing for 44 factors:
- Family definition: all 44 base factors at the pre-specified primary horizon, plus any horizons if you make claims per horizon. If LLM and base share same promotion decision, combine to 61. But minimal for 44: use BH-FDR at 5% across 44 primary-horizon tests.
- If only one step: compute q-values for existing 44 t-stats; require q<0.05 for any "dead/reverse" claim. For promotion, require t>3.0 (HLZ) and q<0.05. Attach q to registry.
- Completion criterion: each factor registry row has raw t, raw p, q, family_size, decision. All "reverse" entries have q<0.05 and |t|≥3; all "dead/no alpha" entries either have equivalence test or are downgraded to "未达门槛/未测".

Need perhaps mention "测了没翻" category. "测了没翻" maybe means no flip? Not sure. But we can ignore.

Decision 3: Need maybe provide a concrete schema and scripts. We can include:

Schema:
`assertion_id, doc_path, code_ref, claim_type, claim_text, executable, expected, actual, tolerance, evidence_path, status`

Classification criteria:
- Data: regex for `\d+年|\d+万行|表名|列名|覆盖率`
- Formula: regex `= |/|\*|factor|window`
- Stats: regex `t=|IC|alpha|p=|FAIL|PASS`
- Param: regex `window|rebalance|universe|neutralize|cost`
- Citation: parse comments `cite: path` or `@see`.

Checks:
- Data: `sql/run_assertion.sql` or pandas query; compare row count/date range.
- Formula: `python -c "import factor; assert np.nanmax(abs(B-1/A))<1e-12"`; AST diff.
- Stats: `replay --config_hash ... --factor ... --horizon ...`; compare t; tolerance 0.05 or bootstrap CI.
- Params: load YAML/JSON config; diff with doc table.
- Citation: `grep -R "doc_path" code/`; build graph with networkx; find cycles; require leaf.

Priority:
1. Build citation graph for 30 code-cited docs.
2. For each doc cited in death registry, extract data/formula/stats assertions and run checks. First do A/B/C/D factor case.
3. For cycles, mark self-certifying and block authority until executable leaf.
4. Then remaining 90 docs.

Completion criteria:
- Every DEAD entry has evidence artifact.
- Every code-cited doc has at least one executable leaf.
- No self-certifying cycle used as authority.

Need maybe answer "①应先分哪几类（判据是什么）？" We can list exactly 5 classes. "②每类各查什么" with "可复跑、有判据". "③优先级顺序" first thing.

Need ensure final output doesn't exceed desired oververbosity too much. But user wants detailed. We can use bullets.

Let's also consider if there are any legal paths missed in Decision 1(a). We should mention:
- If A's death is not about alpha but about data coverage, and coverage is fixed, original death is invalid; but you could reclassify as "not in use due to multiplicity/insufficient alpha". That's a legal path.
- If B=1/A and B has negative t, A has positive t; so A might be alive. This is the biggest missed path.
- If C is another value factor, you could use it for a Bayesian prior or family-level shrinkage, but only if you define family by economic dimension and then adjust A's own t with prior. But that is not direct proof. You can mention as legal but requires explicit model, not current phrasing.
- D untested cannot be killed; but you can mark "wide untested" and not use due to no evidence? For D, if it's not currently used, you can keep not using, but not call dead. The legal path is "not promoted, untested".

Need maybe mention "B与A同表同宽窗" actually B's test is A's test with sign flip. If B was tested at wide window, A's wide-window test exists. So no need to rerun if exact. But if A's death reason must be "A itself failed", you can write "A's wide-window net t = +2.1 (from B=-2.1 via B=1/A), below HLZ threshold". That is not a death by B; it's A's own mapped test. So answer (b) nuanced.

Let's refine Decision 1(b):
- "必须真跑一遍" vs "只改理由". My answer: "必须得到 A 自己的宽窗统计量。获得方式两种：①若回测管道对单调变换不变（rank/quantile），B 的宽窗 t 直接给 A 的宽窗 t = -t_B，且要写代数证明和日志路径；②若不满足，实跑 A。只改理由不行，因为当前理由里的 B FAIL 与 A 的 alpha 符号相反，可能改变结论。"
- Completion criterion: "A 的 registry row 出现：wide_window_t_A_by_horizon, sign, q, threshold, decision. 若 t_A > use threshold => A 复活/进入候选；否则写 '未达门槛'，不写 'B/C 救不回'."

Decision 1(c):
- "D: 选①. 判据：D 的宽窗数据非空覆盖且回测入口存在且能产出 config hash+log => 必须跑；跑完按同一门槛判。若因代码缺失跑不了，则状态改为 '宽窗未测' 且禁用 '死/证伪' 字样；解除条件=一次可复跑回测日志。③ 保持原状不允许，因为原状是未测却当已判。"

Decision 2(a): Could be answered as:
- "判断: 若只是决定'不用'，不需要 FWER；若登记簿写'死/反向/无alpha'，需要 FWER/FDR。边界=是否声称一个否定性发现。"
- Executable: "登记簿字段拆成 decision: not_used vs falsified_reverse. not_used 可只靠 use gate (t<3). falsified_reverse 必须 q<0.05 + |t|≥3.0."

Decision 2(b): 
- "判断: t=-0.645 推反向不成立。"
- Executable: "反向 iff 单侧 p_adj<0.05 且 |t|≥3.0 且同 horizon 净 alpha<0；否则写'未测得正alpha'. 对 -0.645，p_neg≈0.26，直接卡在第一步."

Decision 2(c):
- "判断: 最小可执行 = 给 44 因子主 horizon 建一个 BH-FDR q 值列，死亡/反向声明必须用 q；若只做一步，就做这个。"
- Executable: "收集 44 个 t，计算 p_one（正向用 right-tail，反向用 left-tail），BH q。Family=44 primary-horizon tests; if horizons claimed, include them. Promotion: t>3 and q<0.05. Reverse/dead: q<0.05 and |t|≥3. Completion: registry row has q and family_size."

Need maybe mention "HLZ |t|>3.0" is for new factor discovery; it approximates Bonferroni for 44. So if only one step, use |t|>3 for promotion and no raw t=-2.1 death. But for death, need q.

Decision 3:
- "判断: 先建引用图+断言表，先查死亡登记簿引用的文档；任何权威断言必须有非文档叶节点。"
- Categories and checks as above.
- Priority: "第一件事：对死亡登记簿中每个 DEAD 条目，提取其引用的 doc/code 断言，跑 data/formula/stats 三查，输出 evidence artifact。完成判据：每个 DEAD 都有 SQL/log/代数证明；无则降级为未测/未达门槛。"
- Then "30 份 code-cited docs: citation graph, break cycles."
- Then remaining.

Need ensure final answer follows "每问先给一句话判断，再给可执行动作 + 做完判据". We can structure with headings and "判断:" then "动作/判据:".

Need avoid "不要罗列选项让人选" — so we should not present options as choices; we can say "选①" or "判据是...". But user gave options in questions; we can answer decisively.

Need maybe include "A 的正确处置" not just options. We'll say "不是只改理由；先做符号映射或实跑得到 A 自己的宽窗 t。若映射成立，不重跑；否则重跑。"

Need maybe mention "B FAIL 数学上蕴含 A FAIL" is wrong. Let's formulate elegantly:
"这里有个符号错误：B=1/A 且 rank 管道下，IC_A = -IC_B，t_A = -t_B。B 的净 t 为负 ⇒ A 的净 t 为正。若 B 的失败是'负 alpha'，那它不是 A 的死亡证据，而是 A 的正 alpha 证据（强度相同、方向相反）。若 B 的失败是'不显著'，A 也不显著，但不是反向。"

This is important.

Let's also consider if "FAIL×3" might mean "failed all three criteria" not "negative t". The user says "逐 horizon 净 t 全为负". So yes.

Need maybe define "净 t" as net of costs? If B net t negative, A net t positive? Costs are symmetric for long-short? If B long-short is exact opposite of A, then gross returns A = - gross B. But net returns after costs? If costs are proportional to turnover, long-short A and B have same turnover (reverse portfolios) so costs same. Net return A = - gross B - costs? Wait if B long-short return = (B_high - B_low). A long-short return = (A_high - A_low). Since B_high corresponds to A_low, A long-short = (A_low - A_high) = - (A_high - A_low) = - B long-short? Let's compute: B=1/A. High B = low A. B long-short = high B - low B = low A - high A = -(high A - low A) = - A long-short. So gross returns are opposite. Costs: Both long-short portfolios have same constituents? B long high = A low; B short low = A high. A long high = A high; A short low = A low. So A long-short is exactly opposite positions of B? B long high = A low; B short low = A high. A long high = A high; A short low = A low. So A portfolio is negative of B portfolio. Costs are same because both long and short legs same absolute positions. Net return A = - gross B - cost? Wait B net = gross B - cost. A gross = - gross B. A net = - gross B - cost. B net negative could be due to gross negative or cost. If B net = -2, A net = -gross B - cost. Since B net = gross B - cost = -2. Then gross B = -2 + cost. A net = -(-2+cost) - cost = 2 - 2cost. So A net may be positive if cost <1. So not exact sign flip after costs. Hmm. Important: If testing net of costs, the exact negative relation may not hold because costs subtract for both. If B net t negative, A net t may not be simply positive; cost can dominate. If B net t all negative due to costs, A also has same costs but opposite gross, so A net = -gross_B - cost = -(B_net + cost) - cost = -B_net - 2cost. So if B_net=-2.1 and cost=1, A_net=2.1-2=0.1. So sign flip not exact for net. But if "净 t" means net of costs, the mapping is not exact. Need mention! User says "净 t". If costs are included, B and A long-short are opposite positions, but costs are symmetric? Actually if A and B portfolios are exact opposites, then costs for A and B are identical (same turnover? If you switch from B to A, you reverse positions; starting from cash, turnover same). The net return of A = gross_A - cost. gross_A = - gross_B. B net = gross_B - cost. So A net = - (B_net + cost) - cost = -B_net - 2cost. Thus not simply -B_net. If cost is small, sign flips; if cost large, both negative. So B's negative net t does not mathematically imply A positive net t. It implies A gross positive but net could be less. So if B failed due to costs, A might also fail. This is a subtle legal path. The user's statement "数学上蕴含" might be for gross alpha/IC, not net. We need be precise: For gross rank IC, sign flips. For net long-short t after costs, exact mapping includes cost terms. The death reason mentions "净 t". So we cannot simply say B negative => A positive net. Need check cost model. This is important. The user says "净 t 全为负". If net, the reciprocal identity does not directly flip net t. It flips gross, but costs are symmetric and can make both negative. So A's correct handling: must compute A's net t, not infer sign from B's net t unless cost=0 or cost accounted exactly. If cost is symmetric and B net = gross_B - cost, A net = -gross_B - cost = -B_net - 2cost. So A net could be negative even if B net negative? Let's test: B_net = -2.1. If cost=0, A=+2.1. If cost=1.5, A= -(-2.1)-3= -0.9. So both negative. So B's negative net t does not imply A dead nor alive; it implies A gross is opposite, but net depends on cost. If cost is large, A may also fail. So the death reason "放宽窗口救不回该族" might be true if costs kill both? But the mechanism still wrong. Need mention this nuance. The user didn't mention costs, but "净 t" strongly implies net. We should incorporate.

Let's re-read: "同表、同宽窗的兄弟因子 B、C 已实测 FAIL×3、逐 horizon 净 t 全为负". "净 t" likely net of costs. The identity B=1/A. If B net t negative, A net t not simply positive. So my earlier sign flip may be too simplistic. Need be accurate.

What is "净 t"? Could be "net t" meaning net of factor exposure? Or "净" as after neutralization? In Chinese quant, "净 t" often means net return t after costs? Could also mean "net of neutralization"? The context "逐 horizon 净 t" likely net alpha? Hmm.

If "净 t" = t-stat of net returns after costs, then reciprocal identity:
- Portfolio A = - Portfolio B (for long-short quantile).
- Gross A = - Gross B.
- Costs: If cost function depends only on turnover and positions, A and B have same absolute positions, so same cost C. Net A = Gross A - C = -Gross B - C. Net B = Gross B - C. Then Net A + Net B = -2C. So Net A = -Net B - 2C. So if Net B is negative, Net A could be positive only if |Net B| > 2C. If B's negative net t is large enough relative to costs, A positive. If not, both negative. So B's FAIL net does provide some evidence about A net: it tells Gross A = -Net B - C? Actually Gross B = Net B + C. Gross A = -Net B - C. Net A = -Net B - 2C. So to know A net, need C. The test log likely has costs. So you can compute A net from B net and cost. If B net t = -2.1 and cost C maybe 1.0, A net = 0.1. So not a clear pass. But if B's net t is -2.1, A net may be around 0. Thus B's failure does not imply A fail; it implies A gross positive but net uncertain. So must compute A net or derive with cost.

If "净 t" means after neutralization (e.g., industry/size neutral), then 1/A residual is not exactly negative, so no exact mapping. Need run.

Thus in answer, we should avoid overclaiming exact sign flip. State: "只有在 gross rank/quantile 且无成本/中性化的管道下，才有 t_A = -t_B。对净 t，成本项使关系变为 net_A = -net_B - 2C（若成本对称），所以 B 的负净 t 不能直接推出 A 的正净 t，更不能推出 A 的负净 t。必须拿到成本项或实跑 A。" This is more nuanced and correct. The user said "净 t" so this is likely important.

Let's adjust Decision 1(a): The user's judgment "B wide FAIL implies A wide FAIL" is wrong; but also our correction "B negative => A positive" only holds for gross/rank, not net. So the correct judgment: B's wide FAIL does not imply A wide FAIL; it gives at most a sign-flipped gross relation. For net t, cost term breaks exact mapping. Therefore A must be evaluated on its own net t or derived with cost. C and D invalid. This is a strong answer.

Let's formalize:
Let portfolios sorted by B. Since B=1/A, B-long portfolio = A-short portfolio. Thus gross long-short return g_A = -g_B. If cost for A and B are equal c (same absolute positions), net_A = g_A - c = -g_B - c = -(net_B + c) - c = -net_B - 2c. So if net_B = -2.1 and c=1.0, net_A = 0.1. If c=1.2, net_A=-0.3. So B's negative net t does not determine A's net t sign. You need c and volatility. If c is small, A positive; if c large, A negative. So B's FAIL is not a valid death reason for A; it's at best a gross-alpha clue. A's correct handling: compute A net t (or derive from B net and cost) under same pipeline. If A net t below threshold, A dead; if above, A alive. The death reason must be A's own net t.

This is excellent. We can include this in (b): Must run A wide-window or derive exact mapping including costs/neutralization. If mapping not exact, run.

Decision 1(a) legal paths missed:
- If B's test is gross rank IC, then A gross IC = -B gross IC. If B gross negative, A gross positive. But net/cost may kill.
- If B's test includes neutralization, no exact mapping.
- C cannot kill A.
- D untested.

Decision 1(b): "必须真跑一遍宽窗" unless you can derive A's net t exactly from B's net t and cost/neutralization. Since B and A are reciprocal, you can derive gross, but net requires cost. If you have B's log with gross and cost components, you can compute A net. If not, run A. Completion criterion: A's own wide-window net t per horizon. Conclusion "A dead" only if A's net t fails pre-registered threshold. If A's net t passes, A not dead.

Decision 1(c): D: run wide window.判据: D wide data complete and backtest entry exists, so run. If not executable, mark untested and downgrade. Do not keep original.

Decision 2: Need also consider net t and multiple testing. The t values listed are net t. For reverse claim, need multiple testing. Use HLZ |t|>3.0. For t=-0.645, no.

Decision 2(a): Let's refine with net/cost? Not needed.

Decision 2(c): For 44 factors, minimal multiple testing: Since HLZ threshold |t|>3.0 for discovery. For death/reverse, if you write "dead" as authoritative, apply BH-FDR across 44. If only one step: compute q-values for existing 44 primary-horizon tests and require q<0.05 for any "reverse/dead" claim. For "not use", no FWER. Completion: registry has q.

Need maybe mention "FWER vs FDR". Harvey-Liu-Zhu use |t|>3.0 for multiple testing. For 44, Bonferroni threshold 0.05/44=0.00114 one-sided z=3.05. So |t|>3.0 is roughly Bonferroni. BH-FDR is less strict but fine for internal. For authoritative death, maybe Bonferroni to control FWER. But minimal executable: use BH-FDR 5% or Bonferroni. Which one? User asks "最小可执行". BH-FDR is simple and less conservative. But for "death" claims, false positives (declaring dead incorrectly) are costly. FWER maybe better. But with 44, Bonferroni is easy. We can say: "用 BH-FDR 5% 先落地；若登记簿是权威死讯，升级为 Bonferroni q<0.05/44." Actually BH q<0.05 controls FDR, not FWER. For authoritative record, maybe use Bonferroni. But HLZ |t|>3.0 already approximates Bonferroni. So minimal: require |t|>3.0 for any positive discovery; for reverse/dead, require |t|>3.0 and BH q<0.05. That is easy.

Need maybe mention "44 factors × horizons" multiplicity. If you test 44 factors at 3 horizons, family size 132. Bonferroni threshold 0.05/132=0.000379; z≈3.36. If you only claim primary horizon, family=44. Pre-register primary horizon to avoid explosion. Minimal: pick one primary horizon per factor; if multiple horizons are reported but not used for decision, don't adjust for them. This is a good executable shape.

Decision 3: Need maybe tie to "自证". We can give a concrete example: If doc says "source only 1 year" and code comment cites doc, but data query shows 10.7y, then doc is stale. The audit should find such.

Let's draft final answer in Chinese.

Potential final structure:

```
## 决策 1

(a) 判断：你的判断基本对，但有一处反了：B=1/A 下，宽窗证据不是“A 也 FAIL”，而是至多给出 A 的 gross 反向；对净 t，成本项破坏直接映射。C 无权杀 A，D 未测不能杀。

动作/判据：
1. 读回测管道...
2. 若 rank/quantile 且无成本/中性化：gross_A = -gross_B；有成本 c 时 net_A = -net_B - 2c。要算 A net t，必须拿 c 或实跑。
3. C 只可做 context，不可作 A 判死证据；D 未测...
```

Then (b):
```
判断：不能只改理由；必须得到 A 自己的宽窗净 t。若能从 B 日志+成本精确推出，则不重跑；否则重跑。
动作：...
完成判据：A 的 registry 有 wide_t_A_by_horizon, config_hash, log_path, decision。若 t_A 不达门槛才可写死；否则复活/候选。
```

(c):
```
判断：选①真跑 D 宽窗；若入口不存在则自动降为②“宽窗未测”，禁止③。
判据：D 宽窗数据非空且覆盖>=...且回测入口存在 => 必须跑。完成判据：有 D 的 log/config/t。若跑不了，只写“未测”，解除条件=一次可复跑回测。
```

## 决策 2

(a) 判断：操作层“不用”不需 FWER；权威“死/反向/无 alpha”需要 FWER/FDR。边界=是否声称否定性发现。
动作：登记簿字段...
(b) 判断：t=-0.645 推反向不成立。
动作：反向 iff ...
(c) 判断：最小=44 因子主 horizon 并入 BH-FDR q 值；只做一步就做这个。
动作：...
```

## 决策 3

判断：先建引用图+断言表，先查死亡登记簿引用的断言，任何权威断言必须有可执行叶节点。

①分类：
...
②每类查：
...
③优先级：
...
```

Need ensure "每问先给一句话判断" satisfied. For sub-questions, we can have "判断:" at start.

Need maybe not overdo with too many bullets? But okay.

Let's refine Decision 2(a) boundary. "单侧论证：t≈0 ⇒ 无 alpha ⇒ 不用" — Actually if t≈0, you don't use, but that's not "dead". So boundary: If the registry only records "not used", no FWER. If it records "dead" as in "falsified", FWER. Also if you use "dead" to prune factor library and prevent future retesting, that's an epistemic claim, so FWER. Good.

Decision 2(b)机械判据: We can specify:
- Let m = number of tests in family. For a reverse claim on factor i horizon h:
  - t_ih < 0
  - p_ih = P(T ≤ t_ih) (left-tail)
  - p_adj_ih = BH q-value or Bonferroni min(m*p,1)
  - require p_adj_ih < 0.05
  - require |t_ih| ≥ 3.0
  - require sign consistency across all reported horizons (or at least primary + not contradicted)
- If not met, label "未测得正 alpha（方向为负，不显著）".
For t=-0.645: p_left ≈ 0.26, |t|<1, fail both.

Decision 2(c) minimal:
- For 44 base factors, primary horizon only. Compute t_i. For promotion: one-sided p_i for α>0; apply BH q. Use gate: q<0.05 and t_i>3.0. For reverse/death: one-sided p_i for α<0; q<0.05 and |t_i|≥3.0.
- If only one step: compute q for all 44 primary-horizon tests and attach to registry. No new backtests.
- If horizons are all used for decisions, family = 44×H. Pre-register H_primary to avoid.

Decision 3: Need maybe include "可复跑、有判据" specifics. We can write:
- Class 1 Data facts: regex for table/column/date/row count. Check by SQL; tolerance 0 for counts, date range exact.
- Class 2 Formula/identity: parse code AST; check doc formula; run sample identity max error <1e-12.
- Class 3 Statistical claims: extract t/p; rerun frozen config or read log; tolerance same sign, abs diff <0.05 or within seed CI.
- Class 4 Params/process: parse config; exact match.
- Class 5 Citation/authority: build graph; cycles; require leaf.

Priority:
1. Death registry docs: for every DEAD entry, extract cited doc/code assertion and run Data/Formula/Stats checks. First thing: A/B/C/D case.
2. Code-cited 30 docs: build citation graph, break cycles.
3. Remaining 90 docs: only if they feed decisions.

Completion:
- Every DEAD entry has evidence artifact.
- Every code-cited doc has at least one executable leaf.
- No self-certifying cycle used as authority.

Need maybe mention "文档与代码互相引用形成自证" check: "若 A 引用 doc，doc 引用 A，无外部叶节点，则标记 self-certifying，禁止作为判死/判活依据。" Good.

Need final answer in Chinese. Keep concise but detailed. Use headings.

Let's also consider if there is any need to mention "family-wise ledger only covers 17 LLM hypotheses, 44 base not in any correction". In Decision 2(c), we address. Could mention "把 44 基础因子加入同一 ledger 或至少新增 base-factor block". Good.

Need maybe mention "HLZ 2016" in Decision 2(a) boundary: HLZ is for discovery, not for exclusion. But their |t|>3.0 can be used as use gate. For death/reverse, use it as well. Good.

Need maybe mention "反向" vs "未测得 alpha" in Decision 2(b): "反向" is a directional claim; requires negative alpha significant. "未测得 alpha" is absence of evidence; cannot infer reverse from negative point estimate. The mechanical rule: if |t|<3 or q≥0.05, you cannot write reverse. For t=-0.645, write "未测得正 alpha，负方向为噪声".

Need maybe mention "净 t 全为负" can be due to costs; not necessarily reverse. Good.

Let's now compose final.

Need ensure no "背景复述". We won't.

Let's write in a clear way. Use "判断:" and "动作/判据:".

Potential final:

```
## 决策 1

(a) 判断：你基本对，但关键符号要改：B=1/A 在 rank/quantile 管道下只给 gross IC 反向；净 t 还受成本项影响，B 负净 t 既不能推出 A FAIL，也不能直接推出 A PASS。C 是另一维度，D 未测，都无权杀 A。

动作/判据：
- 读回测管道，标记是否 rank/quantile + 是否含 winsor/std/中性化/OLS/Pearson/成本。
- 若纯 rank 且无成本/中性化：t_A,gross = -t_B,gross。若 B 负，A gross 正。
- 若有成本 c：net_A = -net_B - 2c（对称成本下）。要判 A 必须拿 c 或跑 A。
- C：只可进 context，不可进 A 判死证据；D：未测不能进“该族”死。
...
```

Wait net_A formula: Let's verify with cost. B net = gross_B - c. A gross = -gross_B. A net = -gross_B - c = -(net_B + c) - c = -net_B - 2c. Yes. But if cost is not same? It is same if same absolute positions. Good.

(b) 判断：不能只改理由；必须得到 A 自己的宽窗净 t。若能从 B 日志+成本精确推出，则不重跑；否则重跑。
动作/判据:
- 优先从 B 的 wide log 中取 gross_B, cost_B; 计算 A net = -gross_B - cost_A (cost_A=cost_B if exact reciprocal). If pipeline has neutralization, run A.
- 完成判据: A 的 registry row 有 wide_net_t_A per horizon, config_hash, log_path. If t_A below use gate -> dead; if above -> not dead. No "B/C 救不回".
```

(c) 判断：选①真跑 D 宽窗；若入口不存在则自动降为②，禁止③。
判据:
- D 宽窗数据非空且覆盖>=预设最小样本，且回测入口存在 => 必须跑。
- 完成判据: D 有 wide_net_t per horizon, config hash, log. If not runnable, status="宽窗未测", 禁用死/证伪; 解除条件=一次可复跑回测。
```

Decision 2:

```
(a) 判断：操作层“不用”不需 FWER；权威“死/反向/无 alpha”需要 FWER/FDR。边界=是否声称否定性发现。
动作/判据:
- 字段 label: not_used vs falsified_reverse.
- not_used: can use use gate (e.g., t<3) no FWER.
- falsified_reverse: require q<0.05 (BH/Bonferroni) + |t|≥3.0.
```

(b):
```
判断：t=-0.645 推反向不成立。
动作/判据:
- 反向 iff: t<0, left-tail p_adj<0.05, |t|≥3.0, sign consistent across horizons.
- Else label "未测得正 alpha（方向为负，不显著）".
- For -0.645: p_left≈0.26, |t|<1 => 噪声.
```

(c):
```
判断：最小=44 因子主 horizon 现有测试并入 BH-FDR，死亡/反向用 q；只做一步就做这个。
动作/判据:
- family=44 primary-horizon (if horizons decided, 44×H). Collect t, p_one. Compute BH q.
- Promotion: t>3 and q<0.05. Reverse/dead: q<0.05 and |t|≥3.
- Completion: registry row has factor_id, horizon, t, p, q, family_size, decision.
```

Decision 3:

```
判断：先建 code-cited docs 的引用图 + 断言表，先查死亡登记簿引用的断言；任何权威断言必须有非文档叶节点。

①分类判据:
1 数据事实: 表/列/年份/行数/覆盖率.
2 构造公式: 公式/恒等式/方向/单位/窗口/参数.
3 统计结论: t/IC/p/alpha/FAIL/PASS/horizon.
4 参数流程: universe/rebalance/neutralize/cost.
5 引用权威: code comment cite doc, doc cite code, cycles.

②每类查:
1 SQL/pandas query; exact row count/date range; tolerance 0.
2 AST/eval code; compare formula; sample identity max err<1e-12.
3 Rerun frozen backtest or extract log; recompute t; same sign, abs diff<0.05 or seed CI.
4 Parse config vs doc; exact equality.
5 Build citation graph; find cycles; require executable leaf (SQL/log/test/DOI); else self-certifying.

③优先级:
1. 死亡登记簿所有 DEAD 条目：提取其引用断言，跑 Data/Formula/Stats 三查。完成判据：每个 DEAD 有 SQL/log/代数证明；无则降级为未测/未达门槛。
2. 30 份 code-cited docs: 建图，断循环，补叶节点。
3. 剩余文档：只查进入决策的断言。
```

Need maybe mention "A/B/C/D case" in priority? Could say "先跑 A/B/C/D 这一条". But decision 3 independent. We can mention "第一件事：跑死亡登记簿里 A 的引用链". Good.

Need final answer. Ensure no "选项" phrasing? We can say "选①" but that's answering. It's fine.

Let's now produce final in Chinese.
