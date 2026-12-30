# DeepSeek 咨询（2026-10-05）：否决的「反事实基线 + 误拦计数」该长什么形状

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / 编号 / 凭据）。
> ⚠ 触发：排期表 W2 D11–D12（F2/F5）属**设计**类 ⇒ 按长期授权「先分析 → 问顾问 → 深想 → 执行」，动手前先问。
> ⚠ 喂给顾问的事实**已先自核**（[[work-style-facts-fed-to-outsider-need-selfcheck]]）：11 条 / 存活 0 /
>   stage 分布 / 7 同族名里 6 个 dead / 仪表分母恒空 —— 每条都是 2026-10-05 只读实测（`mode=ro`）。

## 我的提问（全文）

> 我在维护一条「用 LLM 生成量化因子」的研究流水线，需要你判断**一个计量设计的形状**。请只就方法论作答，不必客气。
> 
> ## 背景（抽象描述，无任何内部命名）
> 
> 流水线：LLM 提出因子假设 → 生成因子代码 → 过一串**串联**闸门 → 通过的才进回测 → 极少数进生产。
> 闸门顺序（前一个不过，后面不跑）：
> 1. 语法 / AST 安全扫描
> 2. 沙箱运行
> 3. 未来函数静态检查
> 4. 输出契约检查（返回序列的形状 / 索引 / 长度）
> 5. 与既有因子的新颖性（与最相似者的相关性上限）
> 6. **统计回测**：t 统计量 / 子区间符号一致 / 多重检验校正（去膨胀 Sharpe）/ 相对最佳单因子的增量闸
> 
> ## 现状（一手实测，非转述）
> 
> - 历史上 **11** 条候选，**存活 0** 条。
> - 拒绝阶段的分布：**统计回测 8** · 输出契约 1 · 沙箱运行 1 · 未来函数 1。
> 
> **每条被拒记录里存了**：拒绝阶段 · 失败的闸门清单 · t 统计量 · 超额收益 · 覆盖率 · 与最相似既有因子的相关系数 · 最相似既有因子的**名字**。
> **没存**：任何「同族基线」—— 即「拿一个同族的既有因子，跑同一套检验，它会得多少分」。
> 
> **另有一套「误杀率」仪表**，口径是：分母 = **通过了统计回测**（verdict ∈ {PASS, NARROW}）的候选；分子 = 其中又被另一条白名单规则判为「不该通过」的。
> ⚠ 但存活 = 0 ⇒ **分母恒为空** ⇒ 它每次都只能打印「测不出来」。
> 
> ## 我要回答的问题（这就是我要设计的量）
> 
> **这条闸线到底在帮忙还是在添乱？闸是不是太紧？**
> 
> ## 我的候选设计（请你逐条评）
> 
> - **D1「反事实基线」**：给每条被拒候选记一个**同族基线** —— 拿它那个「最相似既有因子」，跑同一套统计检验，把基线的 t / 超额一起记下。这样「被拒者 − 基线」才有意义。
> - **D2「未经 alpha 检验即拒」计数**：把拒绝阶段分成两类 —— 「统计回测」（**真的测过** alpha）vs「语法 / 沙箱 / 契约 / 未来函数」（**从没测过** alpha）。后者的条数 = 闸在**未检验**的情况下杀掉的假设数。
> - **D3「拿已知好因子当正控」**：把若干**公认有效**的经典因子（规模 · 价值 · 短期反转 …）喂进**同一套**闸门，看它们过不过。若它们也被全拒 ⇒ 「闸太紧」第一次有了数。
> 
> ## 具体请回答（请逐条编号作答）
> 
> 1. **D1 有没有根本缺陷？** 我实测到：那 7 个「同族既有因子」里 **6 个在我系统里已被标记为 dead**。⇒ 「同族基线」其实是一个**我此前已经杀掉的因子**。那么「被拒候选 vs 一个 dead 因子」这个比较，**能不能**回答「闸是不是太紧」？如果不能，D1 该怎么改（还是该直接废掉）？
> 2. **D2 那个计数的语义边界在哪？** 「输出契约失败」可能是代码**真的**返回了错形状（该拒），也可能是**检查器太严**（不该拒）。在**不引入人工标注**的前提下，这个数能区分这两种情形吗？若不能，它该被写成什么样的**不会被误读**的量？
> 3. **D3 是不是唯一能在「存活 = 0」时给出信号的量？** 我此前已跑过一次类似的：**5 个经典因子 0/5 通过 |t| ≥ 2**，而同时我又能证明**我的评估器没坏**（同一评估器能**精确复现**历史记录的数值，误差 < 1%）。⚠ 这两句**同时为真**意味着什么？D3 的读数该**怎么解释**，才不会被读成「闸太紧」（或反向被读成「这 5 个因子无效所以没事」）？
> 4. **「存活 0 / 候选 11」本身**：在什么样本量 / 时间尺度下，这个读数才有**信息量**，而不是小样本噪声？给定 α 闸线 = |t| ≥ 2 **且** 多重检验校正后仍显著。
> 5. **最小落地形状**：在**不新增任何闸门/守卫**的硬约束下（我只能**增加记录**，⛔ 不能增加任何拒绝路径），D1 / D2 / D3 里哪一项**性价比最高**？请给出**一个**要落的最小字段集（字段名 + 语义 + 从哪来）。
> 6. **反方**：D1 / D2 / D3 里，哪一项**看起来有用、实际会制造伪精度**？请明确点名，并说明它会怎样被误读。
> 7. **我漏掉的**：在「存活 = 0」这个情形下，还有一个**我给不出的量**是你认为必须有的吗？

### 结论（`content`）

先给总判断：**「存活 0 / 候选 11」本身几乎不能回答“闸太紧还是添乱”。** 要回答这个问题，至少要把三件事拆开：候选真实有 alpha 的先验/base rate、统计检验的功效/MDE、以及各闸门的假杀率。你现在的记录大多缺前两者。

## 1. D1 有没有根本缺陷？

**有，而且在你说的 6/7 同族基线已 dead 的情况下，D1 基本不能回答“闸是不是太紧”。**

原因：

- 一个 dead 因子已经是被你们同一套历史流程筛掉的产物。拿它当基线，你比较的是「候选 vs 另一个被拒者」，不是「候选在更正确/更宽松闸门下会怎样」。
- 按“最相似既有因子”选基线，本身有选择偏差：相似可能只是代码风格、数据源、表达式相近，不等于同一个真实 alpha 家族。
- 如果基线 dead、候选也被拒，差值的符号没有因果解释。候选高于 dead 基线，只说明它比一个已知失败者好一点；候选低于 dead 基线，也不证明拒得对。
- 如果 6/7 最相似因子都 dead，你实际上是在做 dead-vs-dead 比较，这不能推断闸门松紧，只能说明 LLM 可能在生成“死因子邻域”的变体。

可以保留的部分：把 dead 基线当**负控/家族先验**，记录“候选落在 live 家族还是 dead 家族”。但不要把 `candidate - dead_baseline` 当反事实。

要改的话：

- 真正基线必须是**外部已知有效因子**，或内部仍 live 的因子，并在完全相同的 `eval_spec` 下跑。
- 对每条候选记录多个参照：最相似 live、最相似 dead、随机因子、同族平均。
- 若没有 live/known-good 基线，D1 作为“判断闸太紧”的工具应直接废掉。

## 2. D2 的语义边界在哪？

**这个数不能区分“代码真错”与“检查器太严”。**

“输出契约失败”是两类东西的并集：

- 真失败：返回形状、索引、长度、dtype、频率确实不符合契约；
- 假失败：契约定义过严、边界条件不合理、历史因子会通过但新写法被误杀；
- 还可能有一堆中间态：实现约定不一致、空值处理、多索引顺序、时区等。

在不引入人工标注的前提下，单靠“拒绝阶段 = 输出契约”无法拆分。你最多只能说：

> 这些候选在**进入 alpha 检验之前**就被终止了；它们的 alpha 状态是 UNTESTED，不是 FALSE_KILL。

所以它不该写成“未经 alpha 检验即拒 = 闸在未检验情况下杀掉假设数”，这暗示“本应通过”。更不会被误读的写法是：

- `terminal_gate`
- `alpha_status ∈ {TESTED, UNTESTED}`
- `pre_alpha_terminal_reject_count`
- `pre_alpha_terminal_reject_fraction`

它语义是：**alpha 可观测性缺口**，不是假杀率。要区分真错/假错，必须给每个 pre-alpha 闸门配正控/负控，例如已知合法因子序列必须通过契约检查，已知坏形状必须失败。

## 3. D3 是不是唯一能在“存活 = 0”时给出信号的量？

不是唯一，但在 D1/D2/D3 里，**D3 是唯一能直接校准闸门/检验能力的量**。功效曲线、MDE、负控也能给信号，但你没把它们列为候选。

你那个事实：**5 个经典因子 0/5 通过 |t| ≥ 2，同时评估器能精确复现历史记录，误差 <1%**。这两句同时为真意味着：

- 评估器在数值上是可复现的、没有明显漂移；
- 但“可复现”不等于“统计有效”“有功效”“设定正确”。它可能一直在复现一个低功效或错误设定下的结果。
- 0/5 经典因子失败，可能是：
  1. 你的 universe、period、成本、中性化、频率、多重检验校正让经典效应不可检测；
  2. 经典因子的实现不适合你的数据；
  3. 这些效应在你的精确设定下确实弱或不存在；
  4. 测试本身功效不足。
- 它不能单独读成“闸太紧”；也不能反向读成“这 5 个因子无效所以没事”。

正确读法：把 D3 当**功效校准**，不是闸门判决。预先声明每个控制因子的预期效应量和应有功效。若正控在应有高功效时仍 0/5，先审计实现、数据、测试设定，再考虑闸线过严。若功效本来就低，0/5 是预期，信息量接近零。

## 4. “存活 0 / 候选 11”在什么样本量/时间尺度下才有信息量？

作为二项读数，0/11 的 95% 上界约为：

\[
p_{\text{pass}} < 1 - 0.05^{1/11} \approx 24\%
\]

如果只看统计回测那 8 条，0/8 上界约 31%。所以 0/11 完全不能区分「真实通过率 0%」和「真实通过率 20%+」。粗算：

- 要 95% 上界 <10%，需要 n≈30；
- <5%，需要 n≈60；
- <1%，需要 n≈300。

而且候选相关、LLM 生成非独立，有效样本量还会更低。

时间尺度上，若年化 Sharpe 为 SR，回测 T 年，粗略 \(t \approx SR\sqrt{T}\)。对 M=11、α=0.05 双侧，多重校正后 t 临界约 2.8。要 80% 功效，需要约 \(t \approx 3.6\)，所以：

\[
T \approx (3.6/SR)^2
\]

- SR=1.0：约 13 年；
- SR=0.5：约 52 年；
- SR=0.3：约 144 年。

如果回测期只有几年、成本高、中性化重，0 存活很可能是低功效下的预期结果，不是“闸太紧”的证据。另外，多重检验的真实分母 M 必须是所有被隐式搜索过的假设数，而不只是到统计回测的 11 条，否则 α 线本身不可解释。

## 5. 最小落地形状：哪一项性价比最高？

在不新增拒绝路径、只增加记录的约束下，**D3 性价比最高**。

D1 因 dead baseline 可能无效；D2 只记录“没测过 alpha”，不回答紧松。D3 能直接给校准信号：经典正控在相同评估器下过不过，失败在哪一闸。

最小字段集，建议作为一类新的 control-run 记录：

| 字段名 | 语义 | 来源 |
|---|---|---|
| `control_id` | 控制因子唯一 ID | 控制因子注册表 |
| `control_type` | positive / negative / random | 注册表 |
| `expected_effect` | 预先冻结的预期效应，如年化 Sharpe 或 t | 文献/经济先验 |
| `implementation_hash` | 控制因子代码版本 | 代码库 |
| `eval_spec_id` | 数据版本、universe、period、频率、中性化、成本、多重检验族 | 评估器配置 |
| `reached_stage` | 实际到达/终止闸门 | 流水线 |
| `verdict` | PASS / NARROW / FAIL | 流水线 |
| `t_stat` | 统计量 | 评估器 |
| `power_at_expected_effect` | 在真实效应=expected_effect 时，通过该闸的概率 | 预计算/模拟 |

极简版：`control_id, control_type, expected_effect, eval_spec_id, reached_stage, verdict, t_stat, power_at_expected_effect`。

注意：如果正控在 novelty 闸就被拒，它不能用来校准统计回测。所以 `reached_stage` 必须记录；要校准统计闸，最好直接让正控跑到统计评估器，即使它在生产 novelty 闸会被拒。

## 6. 反方：哪一项看起来有用、实际会制造伪精度？

**首名是 D1。**

`candidate - dead_baseline` 会产出一个很精确的差值，让人误以为得到了“反事实增量”。但 baseline 已经被同一流程杀掉，且是按相关系数挑出来的。它会被误读成：

- “候选比 dead 基线好，所以闸杀错了”；
- “dead 基线也失败，所以候选该死”；
- “同族基线都这样，所以这个家族不行”。

这些都不成立。D2 如果命名为“未经 alpha 检验即拒”，也会被误读成假杀数；D3 如果忽略功效，会被误读成“闸太紧”或“经典因子无效”。但 D1 的伪精度最直接：它给你数字，却不给你可解释的反事实。

## 7. 你漏掉的量

**必须有的量是：该统计闸在真实 `eval_spec` 下的功效曲线 / 最小可检测效应 MDE。**

也就是：

\[
P(\text{通过相关闸门} \mid \text{真实年化 alpha 或 Sharpe}=s,\ T,\ \text{universe},\ \text{costs},\ M)
\]

没有它，0/11 和 0/5 正控都无法区分「没有 alpha」和「测试太弱/闸太紧」。

第二个配套但不可省的量是：**真实多重检验分母 M 和候选间相关性结构**。如果 LLM 尝试了很多次，而只有 11 条到统计闸，deflated Sharpe / 多重校正的阈值本身就可能没有正确含义。

### 推理链（`reasoning_content`）

We need answer in Chinese, methodological, no fluff. Need evaluate D1-D3 and answer numbered 1-7. Need deeply analyze. Need craft final.

We need parse problem. User maintains LLM quant factor pipeline. Gates sequential. Historical 11 candidates, 0 survived. Rejection distribution: stats backtest 8, output contract 1, sandbox 1, future function 1. Records include rejection stage, failed gate list, t, excess, coverage, corr with most similar existing factor, name. No same-family baseline scores for existing factors. Mis-kill rate instrument denominator = candidates passing stats backtest (PASS/NARROW); numerator among them judged by whitelist rule as should not pass. But survival 0 => denominator empty. Need answer design.

Candidate designs:
D1 counterfactual baseline: for each rejected candidate, record same-family baseline using its most similar existing factor, run same stat tests, record baseline t/excess. Then "rejected - baseline" meaningful.
D2 count "rejected without alpha test": classify rejection stages as stats backtest (actually tested alpha) vs syntax/sandbox/contract/future function (never tested alpha). Latter count = hypotheses killed without alpha test.
D3 positive controls: feed known good classic factors into same gates. If all rejected => "too tight" first quantified.

Specific questions:
1. D1 fundamental flaw? Observed among 7 same-family existing factors, 6 already marked dead in system. So same-family baseline is a factor previously killed. Can comparison rejected candidate vs dead factor answer "gate too tight"? If not, how change or scrap?
2. D2 semantic boundary. Output contract failure may be genuinely wrong shape (should reject) or checker too strict (should not). Without manual labels, can this number distinguish? If not, how to write as not misleading quantity?
3. D3 only signal when survival=0? Prior: 5 classic factors 0/5 pass |t|≥2, while evaluator proven not broken (same evaluator exactly reproduces historical record numbers <1%). What does both true mean? How interpret D3 reading so not read as "gate too tight" or reverse "these 5 factors invalid so fine"?
4. "survival 0 / candidates 11": at what sample size/time scale has information vs small sample noise? Given α threshold |t|≥2 and multiple testing correction still significant.
5. Minimal landing shape: no new gates/guards, only records. Among D1/D2/D3 highest cost-benefit? Give one minimal field set (field names + semantics + source).
6. Counterargument: Which of D1/D2/D3 looks useful but creates false precision? Name and explain misreading.
7. Missing: Under survival=0, what quantity you think must exist that I didn't give?

Need formulate.

Key methodological points:

- The pipeline has sequential gates. Observed 11 candidates. 0 survive. Need determine gate helping or hindering / too tight. We can distinguish:
  * Type I/II error of gates, false kill vs true kill.
  * Base rates: among generated hypotheses, what is prior probability of real alpha? If LLM generates mostly garbage, 0/11 may be correct.
  * Gate stringency: need compare against known positives and known negatives, and against alternative gate thresholds.
  * Selection effects: only 11, stats gate rejects 8. Multiple testing corrected. t threshold |t|≥2 plus multiple correction. With 11 candidates, if true alpha sparse, 0 survival plausible. Need power calculations.
  * Dead baselines: If existing factors are dead, using them as baseline can't test gate too tight; it can test whether new candidate improves over dead factor? But if both fail, differences may be noise. Need live/known-good baselines, or at least baseline distribution over existing factors with known status. A dead baseline killed by same pipeline may reflect same gate strictness or true no alpha. For D1, comparing rejected candidate to dead factor answers relative not absolute. It might show candidate better than dead but still below gate; doesn't show gate too tight unless dead factor was known to have real alpha. If existing factors are already dead, they are negative controls, not positive controls. To answer gate too tight, need positive controls or an external benchmark with credible expected alpha. Also need matched conditions: same universe, period, neutralization, transaction costs. If most similar existing factor is dead, then "same-family baseline" is not a counterfactual for what candidate would have if gate were looser; it's just another negative. D1 can be salvaged as:
   - Baseline should be "live/accepted factors" or "oracle positives" with known out-of-sample alpha, not most similar dead factor.
   - If using existing factors, record their lifecycle/status and reason dead; include dead as negative control only.
   - For each candidate, record distance to multiple reference factors: best live factor, best dead factor, random factor, same-family average. Use paired differences relative to pre-specified benchmark and compare to threshold.
   - More generally, record candidate's own performance under alternative gate thresholds and under same statistical test as historical accepted factors. But no new gates? For analysis, can compute offline.

- D2: Count of rejected before alpha test. Semantic: "not alpha-tested" doesn't imply "should have passed" or "gate too tight". It only says the pipeline cannot speak to alpha for those. Output contract failure: can be code invalid or checker strict. Without manual labels or known valid/invalid examples, count cannot distinguish. It can be renamed: "pre-alpha terminal rejects" or "unmeasured-alpha rejection count"; it is an observability gap, not a false-kill estimate. It should be reported separately by gate and by reason, with an explicit "unknown alpha status" label. It can be used to prioritize repairing checkers or running shadow alpha tests offline for those rejected pre-alpha. Do not call "误杀" or "闸太紧". If want distinguish, need positive/negative controls for the checker: known-good factor series passed to contract checker; known-bad shape passed. Or log checker diagnostics (expected vs actual shape) and maybe whether failure is contract violation vs schema mismatch. But without labels, count only upper bound on untested hypotheses, not lower bound on false kills. Actually "from never tested alpha" means killed before alpha. Could be true positives (bad code, future leak, wrong shape) or false positives (checker too strict). The count is total of both. It is not an estimate of either.

- D3: Positive controls. If known-good classic factors fail |t|≥2 in same evaluator, while evaluator reproduces history, what does that mean? Need interpret carefully. It means either:
   * Implementation/specification of classic factors in this system/universe/period doesn't produce |t|≥2 (e.g., after costs, neutralization, sample period, universe, lag, data quality, factor definition).
   * The statistical gate/test is too stringent for typical known factors in this setting (but maybe multiple testing correction)
   * The known factors are not "known good" in your exact test environment; "size/value/short-term reversal" may be weak or regime-dependent, or the version used is bad.
   * The evaluator numerical reproduction only proves consistency, not validity or power. It can reproduce historical records exactly and still be the reason all factors fail (e.g., wrong winsorization, overlapping returns, bad IC aggregation, mismatched horizon, severe multiple testing correction, no cross-sectional demeaning, including costs). So "not broken" is weak.
   * If 0/5 pass |t|≥2, that's a strong signal of low power or over-stringent test for the environment, but not necessarily "gate too tight" unless those 5 are pre-specified positive controls with expected effect sizes and power >80% under your design. Need power calculation: for a known factor with annual Sharpe S and N periods, t ≈ S√T. If 5 all fail, either effect size small in your data or design underpowered. It doesn't mean all 5 invalid; could mean test lacks power. It also doesn't mean gate too tight; it could mean no alpha in your universe/costs.
   * Interpretation: Treat D3 as a calibration of the test's power, not as verdict on gate. Report: number passing at each stage, effect sizes, CIs, and compare against expected effect sizes from literature under your universe/period/costs. If positive controls fail, first audit implementation/data/test, then consider relaxing thresholds (e.g., lower t, no multiple correction) only if you can show false positive inflation acceptable. If they pass, it calibrates sensitivity. If they fail, it says "the pipeline cannot detect even canonical effects in this configuration"; not "gate is too tight" nor "canonical effects absent".

- D4: Sample size/time scale. 0/11 is almost no information for gate tightness. Need compute. If each candidate independently has true probability p of passing full gate. Observing 0/11 probability (1-p)^11. If p=0.05, prob 0.57? Wait 0.95^11=0.568. p=0.10 => 0.313. p=0.20 => 0.086. So 0/11 is consistent with 0-20% pass rate. 95% upper bound for p given 0/11 is ~1 - 0.05^(1/11) = 0.238? Actually rule of three: upper 95% ≈3/n=0.273 for p? For binomial, if 0 successes in n, 95% upper = 1 - α^(1/n) = 1 - 0.05^(1/11)=1-0.761=0.239. So cannot distinguish 0% from 24% pass rate. Need n ~ 30 to upper bound 10%, n~300 to upper bound 1%. But this assumes iid candidates; LLM candidates correlated, nonstationary. For alpha t≥2 plus multiple correction, power depends on effect size and sample length. If candidate true Sharpe SR and T observations, t ≈ SR√T (for return series). Multiple testing correction can require t > 3 or 4. Need calculate minimum detectable SR. If T small, |t|≥2 is easy? Wait t = mean/std * sqrt(T). If annual SR=0.5 and T=5 years monthly? Actually t≈SR_annual * sqrt(years). For 10 years, t≈1.58 for SR=0.5; for 20 years, t≈2.24. So known factors may fail in short samples. Multiple testing: with M tests, need t threshold ~ Φ^{-1}(1 - α/(2M)). For M=11, α=0.05, two-sided threshold ~2.79. With 8 stats? If correct across 11, threshold ~2.8. So |t|≥2 plus multiple correction is stricter. Time scale: to detect SR=0.3 with 80% power at t>2.8, need T ≈ (2.8+0.84)^2/SR^2? If t = SR√T, T years? If SR annual 0.3, t over T years ≈0.3√T. Need 2.8+0.84=3.64 => √T=12.1 => T=147 years. So impossible. For SR=0.5, T≈53 years. For SR=1.0, T≈13.2 years. Thus if using annualized SR. With monthly periods, t = SR_annual * sqrt(years). Multiple correction threshold 2.8. Need long samples. So 0/11 under corrected threshold is expected unless effects huge. Need state: n=11 tells almost nothing; need compare to pre-specified power and false discovery. A gate line's information comes from known positives/negatives and threshold sensitivity, not from survival count alone. Time scale: backtest length must be long enough for target effect sizes after multiple correction; otherwise 0 survival is uninformative or expected. Also multiple testing correction across all LLM trials, not just 11? If LLM generated many hypotheses but only 11 reached stats, the "multiple testing" denominator should include all generated/considered? The correction must account for selection and sequential testing; else thresholds may be wrong. Important.

- D5: Minimal landing no new gates. Highest cost-benefit among D1/D2/D3? Likely D3 positive controls, because it directly calibrates gate/test power and can be done by adding records for known factors run through existing pipeline, no new rejection path. D1 requires finding live baselines, may be impossible; D2 is just count of pre-alpha rejects, low information. D3 is the only one that can give signal when survival=0, if pre-specified. But user says "I can only add records, cannot add rejection paths." D3 might require running known factors through gates? That is not adding rejection path, just feeding candidates? Maybe it's external evaluation, not modifying pipeline. If only records, we can add fields to existing rejected records? D3 not per rejected candidate; it's a calibration dataset. But question asks "D1/D2/D3 which item highest cost-benefit? Give one minimal field set (fields + semantics + source)." We can choose D3? But minimal field set for D3 would be for positive controls: control_id, control_type, expected_effect_size, gate_stage_reached, pass/fail, t_stat, excess, coverage, corr, evaluation_spec_version, data_version. Source: known classic factors run through same evaluator; not from rejected candidates. But "no new gates" allowed, only records. D3 may require adding records for controls. That's allowed. It gives highest value. Alternatively, if strictly only adding fields to existing records, D1 with baseline fields? But D1 flawed due dead baselines. D2 is cheap but low value. D3 is highest but perhaps not a "field set" for each candidate. The question says "在...硬约束下（我只能增加记录，⛔ 不能增加任何拒绝路径），D1/D2/D3 里哪一项性价比最高？请给出一个要落的最小字段集（字段名+语义+从哪来）。" It allows records. So D3 likely highest. But if D3 requires running known factors through gates, that's adding control records, not gates. Minimal field set: for each positive control run:
  - control_id
  - control_family (size/value/reversal)
  - expected_sign/effect_size or literature Sharpe (pre-specified)
  - source_implementation_hash / code_version
  - data_version, universe, period, frequency, costs/neutralization
  - gate_version
  - reached_stage
  - verdict
  - t_stat, excess_return, coverage, corr_with_closest_existing
  - evaluator_repro_check (maybe historical record id and diff)
Maybe also "power_threshold" and "minimum_detectable_effect". But minimal. Need field names. Could choose D3. But let's consider D2 maybe highest because no new gates and only count. But the question asks "哪一项性价比最高" in constraint only add records. D3 is most informative; D2 is trivial but not enough. D1 is flawed. So D3. However, D3 "positive controls" might not be a field on existing records; but it's a record type. We can propose minimal "control run log" fields.

Could also propose combine D2 + D3? But asks one. We can say D3 (with D2 as a one-line derived count if you must, but not primary). Minimal field set as above.

- D6: Which looks useful but creates false precision? D1 likely. Because comparing rejected candidate to a dead same-family baseline gives a difference that looks quantitative but is uninterpretable: both may be below threshold, baseline dead; difference could be noise or due to different data/costs. It can be misread as "candidate is better than baseline, so gate wrongly killed it" or "baseline also dead, so candidate correctly dead", both false precision. D2 also can create false precision if "pre-alpha kills" counted as "unfairly killed". D3 can also create false precision if 0/5 positive controls interpreted as "gate too tight" without power/implementation audit. Which one "looks useful, actually creates false precision" among D1/D2/D3? The prompt asks "哪一项看起来有用、实际会制造伪精度？请明确点名". D1 is the clearest: using most similar existing factor as counterfactual. It seems to provide "excess over baseline", but if baseline is dead and selected by correlation, it's not a valid control. It will produce precise differences that don't identify gate tightness. D2 also could: "未经 alpha 检验即拒" count looks like false kill count but isn't. Which is more? We can mention D2 also, but if must name one, D1. The question says "D1 / D2 / D3 里，哪一项看起来有用、实际会制造伪精度？请明确点名". Could answer D1 as primary, and note D2 if mislabeled. But maybe they expect D2? Let's examine.

D1: They already found flaw: 6/7 same-family factors dead. They ask in Q1 if D1 flawed/how change/scrap. Then Q6 "反方：D1/D2/D3 里，哪一项看起来有用、实际会制造伪精度？请明确点名，并说明它会怎样被误读." Could be D1 because it's most obviously flawed. D2 maybe also "未经 alpha 检验即拒" count is semantically ambiguous. But D1's "baseline" produces numeric differences. D2 just count. D3 positive controls is actually useful but can be misread. The phrase "伪精度" (false precision) likely D1: "rejected - baseline" seems precise but baseline is dead. I'll name D1, and optionally caution D3 if overinterpreted.

- D7: Missing quantity under survival=0. Need quantity I think must have. Candidates:
   * Pre-specified power / minimum detectable effect under the actual test configuration (universe, period, costs, multiple testing correction). Without it, 0 survival cannot be interpreted.
   * The base rate / prior probability that an LLM-generated candidate has true alpha. Or distribution of true effects? Hard.
   * The false negative rate of each gate using positive controls, and false positive rate using negative controls. But D3 covers positive controls. Missing: "gate-level confusion matrix" with known positives and negatives, including pre-alpha gates. Maybe more essential: "power curve": probability of passing full gate as function of true effect size/Sharpe and sample length, under exact evaluator. This is the quantity needed to say too tight vs underpowered. Since survival=0, need know if gate can detect known effects. D3 gives a few points, but not full power. The missing quantity: **statistical power / minimum detectable alpha** of the full sequential gate at the actual data length and multiple-testing burden. Alternatively, "the denominator of multiple testing" i.e., number of hypotheses tried by LLM (including those not reaching stats) because correction depends on total search. This is crucial. If LLM generated many candidates and only 11 reached stats, multiple testing correction is undercounted if using only 11. The gate may be too loose or too tight? Actually if many generated but filtered before stats, the stats gate correction should account for all trials? The pre-alpha gates filter out many, but if they are independent, maybe the stats gate only sees 11; but the overall pipeline has selection. The true multiple testing across all LLM attempts matters. Missing: "total number of generated hypotheses and their correlation structure", not just 11. Also "live factor baseline distribution" or "known positives". But D3 covers positive controls. The question: "在「存活 = 0」这个情形下，还有一个我给不出的量是你认为必须有的吗？" They ask for one quantity you think must exist. I'd say **the power / minimum detectable effect of the statistical backtest under the exact evaluation protocol**. Because without it, 0/11 is uninterpretable; you cannot distinguish "no true alpha" from "test cannot detect it". Or **the prior/base rate of true alpha among LLM candidates**. But power is more actionable and can be computed. Let's think.

Given α threshold |t|≥2 and multiple correction, 0/11. To know if gate too tight, need know what effect sizes would have been detected. The missing quantity: **power function of the full gate** (P(pass | true alpha size, sample length, universe, costs, M tests)). Then compare to plausible LLM alpha sizes. If power < 0.8 for plausible effects, gate too tight/underpowered; if power high, gate not too tight. This is essential. D3 is an empirical point on power for classics. D4 sample size needs power. So answer Q7: missing power / minimum detectable effect (MDE) at target FDR and sample length. Could also mention total number of trials for multiple testing. Which is "must have"? The prompt says "还有一个我给不出的量" singular. I'd give **power/MDE** as the primary, and perhaps mention total trial denominator as a close second. Since D3 positive controls directly relate, but D3 is a candidate design. Q7 asks "我漏掉的" beyond D1-D3. D3 is positive controls, not full power. So missing is power curve/MDE.

Need answer each question numbered. Need be "只就方法论作答，不必客气". We can be direct.

Let's structure final:

0. Short framework: To answer "gate helping or too tight", need distinguish three scales:
   - Gate validity: false positive/false negative rates conditional on truth.
   - Power: probability of passing when true effect exists.
   - Base rate: prior chance candidate has true alpha.
   0/11 only gives posterior about pass probability under current mix; it doesn't identify gate tightness.
   Sequential pipeline makes survival product of many filters; need stage-conditional rates.

Then Q1:
- D1 has fundamental flaw as designed. Most similar existing factor can be dead. A dead baseline is not a counterfactual of "what would happen if gate were looser"; it's another output of the same selection process. Comparing candidate to dead factor answers "is candidate better than a previously killed factor?" not "would candidate be accepted under appropriate gate". If both below threshold, difference may be noise; if candidate above dead baseline but still below threshold, still no evidence gate too tight. If candidate below dead baseline, doesn't prove correct rejection. Also selecting by max correlation induces regression/selection bias; baseline may be similar in code but not in true alpha.
- Fix: Replace with pre-specified reference sets:
   1. Live/accepted factors as positive benchmarks (if any).
   2. Known-good external factors (D3).
   3. Negative controls: random factors, dead factors, shuffled factors.
   4. For each candidate record multiple baseline distances: best live, best dead, best random, family average; include status. Compute paired differences only against live/known-good and with identical eval spec. Or scrap D1 if no live/known-good baseline. If keeping, call it "relative to existing factor" not counterfactual; never use to infer gate tightness alone.

Q2:
- D2 cannot distinguish true contract violation vs checker too strict without labels. The count is "rejected before alpha was evaluated". It is an observability/funnel count. It does not estimate false kills. It can be written as:
   - `pre_alpha_terminal_reject_count` by gate, with explicit `alpha_status = UNTESTED`, not `FALSE_KILL`.
   - `post_alpha_reject_count` and `alpha_tested_count`.
   - Maybe `pre_alpha_reject_fraction = pre_alpha_terminal / all_terminal`.
   - For each pre-alpha reject, log checker diagnostic: `checker_expected`, `checker_actual`, `failure_mode` (missing column, length mismatch, index mismatch, exception, future leak). But still no truth label. To get false kill need controls for each pre-alpha gate: known-good series through syntax/contract/future check; known-bad series. Without that, you can only say "pipeline never looked at alpha for N hypotheses"; you cannot say "these N should have passed".
- Semantic boundary: Output contract failure can be true reject or false reject. Count is union of both. No manual labels => no separation. So name it as untested, not unfair.

Q3:
- D3 is not the only possible signal, but it is the most direct calibration if controls are pre-specified and run through exact same evaluator. When survival=0, it can give signal; D2 gives count but no truth; D1 flawed.
- The prior result: 5 classics 0/5 pass |t|≥2; evaluator reproduces history <1%. Both true means:
   * Numerical reproduction validates consistency/reproducibility, not statistical validity or power. Evaluator can be consistently wrong or low-powered.
   * 0/5 classics failing means either: (a) test design/universe/period/costs/neutralization/multiple testing makes canonical effects undetectable; (b) implementations of classics don't capture the effects in your data; (c) the effects are absent/weak in your exact setting. It does not automatically mean "gate too tight"; it means the pipeline cannot distinguish "no alpha" from "alpha too small/underpowered" for at least these canonical effects. It also does not mean "classics invalid so fine"; it may mean your test lacks power.
- Interpret D3 as a **power/calibration check**, not a gate verdict. Pre-specify expected effect sizes and required power. For each positive control, report pass/fail at each stage, t, effect size, CI, and compare to minimum detectable effect. If controls with historically robust effects fail while power calculation says they should pass, then audit evaluator/data/implementation and then consider looseness. If power is low, 0/5 is expected and says nothing about gate tightness. If controls pass, gate is not blanket-rejecting; 0/11 likely candidate quality/base rate. If controls fail despite high power, gate/test configuration is too stringent or mis-specified. Need also negative controls to check false positives.

Q4:
- 0/11 sample. Assuming iid Bernoulli pass probability p, 0/11 gives 95% upper bound p ≈ 24% (rule of three: 1 - 0.05^{1/11} ≈ 0.24). It cannot distinguish p=0 from p=20%. To bound p<10%, need n≈30; p<5%, n≈60; p<1%, n≈300. But candidates not iid; LLM generations are correlated, many fail pre-alpha, so effective n is smaller. Also rejection stage distribution means only 8 reached stats, so for stats gate n=8; 0/8 upper bound ~31%. So survival 0 is weak.
- Time scale: depends on effect size and multiple testing. t statistic for mean return with T periods: t ≈ SR_annual√T_years (rough). With multiple testing across M tests, threshold is not 2 but roughly Φ^{-1}(1-α/(2M)). For M=11, α=0.05, threshold ≈2.79. To have 80% power to detect annual SR=0.5, need T_years ≈ (2.79+0.84)^2 / 0.5^2 ≈ 53 years; for SR=1.0, ≈13 years; for SR=0.3, ≈147 years. So if your backtest length is short or costs high, 0 survival is expected and uninformative. Need pre-specified M, not just 11 if many LLM attempts. Also multiple correction should account for all searched hypotheses. So survival count has information only when:
   * n large enough (e.g., >30-100 effective independent candidates) and
   * test has power ≥80% for economically meaningful alpha (say annual SR 0.5-1.0 after costs) under actual T and M,
   * and candidate pool is stable/stationary.
   Otherwise it's small-sample noise / expected under low power.
- Also sequential gates: only 8 reach stats; stats gate survival 0/8. The full pipeline 0/11.

Q5:
- Highest cost-benefit: D3. Because it's the only one that directly calibrates the gate's ability to detect known effects when survival=0; D1 is invalid if baselines dead; D2 is an observability count with no truth. Under no new rejection paths, add a control-run record type.
- Minimal field set for D3:
   - `control_id`: stable ID for positive/negative control.
   - `control_type`: positive / negative / random / shuffled.
   - `expected_effect`: pre-specified sign and minimal economic effect (e.g., annual Sharpe or t under this design). Source: literature/economic prior, fixed before run.
   - `implementation_hash`: code/version of control factor. Source: control code repo.
   - `eval_spec_id`: data version, universe, period, frequency, neutralization, costs, multiple-testing family. Source: evaluator config.
   - `reached_stage`: terminal gate. Source: pipeline.
   - `verdict`: pass/narrow/fail. Source: pipeline.
   - `t_stat`, `excess_return`, `coverage`, `corr_closest_existing`: same as candidate record. Source: evaluator.
   - `power_at_expected_effect`: pre-computed probability of passing under eval_spec. Source: simulation/analytical power.
   - Maybe `repro_ref_id` and `repro_diff`: for evaluator consistency (optional).
   Minimal: control_id, control_type, expected_effect, implementation_hash, eval_spec_id, reached_stage, verdict, t_stat, power_at_expected_effect. That's enough to interpret. If only one field set, I'd include these.
- D2 can be added cheaply as derived field on existing rejects: `alpha_status = TESTED/UNTESTED` and `terminal_gate`. But D3 is better.

Q6:
- Name D1 as false precision. It produces `candidate - baseline` numbers that look like counterfactual alpha, but baseline is selected by max similarity and often dead. Misread as "candidate beats dead baseline, therefore gate killed a good factor" or "baseline dead, candidate dead too, therefore correct" when neither follows. Also selection on correlation and dead status creates bias. D2 can also be misread if labelled "unfair kill"; but D1 is the main pseudo-precision. D3 can be misread if 0/5 positives is taken as proof gate too tight without power/implementation audit; so caution.

Q7:
- Missing must-have: **power / minimum detectable effect of the full sequential gate under the exact evaluation protocol and multiple-testing denominator**. Specifically P(pass all gates | true annualized alpha/Sharpe = s, T, universe, costs, M) or MDE at target power and FDR. Without it, 0 survival cannot separate "no alpha" from "underpowered/too tight". Complementary: total number of hypotheses tried M (including pre-alpha filtered) and their correlation, because multiple-testing correction depends on it. If only one, power/MDE. I can mention both: power/MDE and M. The question says "还有一个我给不出的量是你认为必须有的吗？" I'll give power/MDE as primary, and note M as denominator if allowed. Maybe phrase: "必须有的量是功效曲线/MDE；没有它，D3 的 0/5 也只是另一个 0/5，而不是结论。第二必须的是多重检验的真实 M，否则 α 线本身不可解释." That covers.

Need ensure answer is methodological, not code. Could include equations. Desired oververbosity 5, but user asks detailed. We can be thorough. Need not be too long? The final should be maybe 2500-4000 Chinese chars? Desired oververbosity 5. But we can include numbered sections. Need be precise.

Let's think deeper about D1 and dead baselines. Suppose existing factor dead because it failed same gates. If candidate is more correlated with dead factor than with live factors, then it's in a dead family. That might be useful: if candidate is in a family where all existing factors are dead, the prior of candidate being good is low; maybe not gate too tight. But it doesn't answer gate tightness. If 6 of 7 most similar are dead, that suggests LLM is generating factors in dead neighborhoods or the system killed all families. But without live baselines, cannot calibrate. If all existing factors are dead, then the "existing factor" universe itself may have been killed by the same gates, so D1 is circular. It can be used as negative control: candidate similar to dead factors should also fail; if candidate passes, maybe novelty or alpha? But survival 0. It doesn't test tightness. To salvage, use external live factors or accepted factors from literature; also use "oracle" baselines with known out-of-sample alpha. If no live factors, D1 should be scrapped as a counterfactual; keep only as negative control / family prior.

D2 semantic boundary: The count of "未经 alpha 检验即拒" is not a count of false kills. It's a count of terminal rejections before alpha. It can be decomposed into gates. But output contract failure could be due to code/checker. Without manual labels, can't distinguish. Could use automated tests: known-good factor series should pass contract; if it fails, checker too strict. But that's D3-like controls for pre-alpha gates. If not, write as "alpha-untested terminal rejects". Also maybe "coverage of alpha testing" = fraction of candidates that reached stats gate. It's a process metric, not causal. It can be used to decide where to invest in checker reliability. It should not be called "误杀率". So in Q2: cannot distinguish; write as `pre_alpha_terminal_reject_count` and `alpha_status=UNTESTED`; maybe `gate_stage` and `failure_mode`. The semantics: "we never observed alpha for these; their counterfactual alpha is missing, not zero."

D3: 0/5 classics failing |t|≥2. Wait they say "5 个经典因子 0/5 通过 |t| ≥ 2". They didn't mention multiple correction? It says "类似的：5 个经典因子 0/5 通过 |t| ≥ 2，而同时我又能证明我的评估器没坏（同一评估器能精确复现历史记录的数值，误差 < 1%）". This means even at |t|≥2, not passing. If evaluator reproduces history, then historical records' t values are reproducible. But if historical records include factors that were rejected, they may also have |t|<2. So evaluator is consistent. The classics fail at |t|≥2. This suggests either the classics are not effective in their universe/period, or the evaluator/test has low power, or implementation is wrong. It does not prove gate too tight. Actually if classics fail |t|≥2, and gate requires multiple correction, then even more fail. If known factors are robust, this is a red flag. But "known factors" may not be robust in arbitrary universe/time; e.g., size/value in large-cap US post-2000? Short-term reversal after costs? So need specify expected effect sizes. The correct interpretation: D3 is a **positive control**; if they fail, you must first check whether your test can detect any effect of the size you expected. If power is high, then gate/test/universe is too hostile to those factors. If power is low, it tells you nothing. It doesn't mean "these 5 factors invalid so fine" because they might be invalid in your setting but still the pipeline may be underpowered for others. Also doesn't mean "gate too tight" because maybe all factors are truly weak after costs. Need separate "factor effect exists in data" from "test detects it". The evaluator not broken means numerical pipeline, not economic validity. It may have wrong universe, costs, neutralization, sample period, overlapping windows, multiple testing. So D3 reading: "0/5 positive controls at |t|≥2 indicates poor calibration for canonical effects. Before calling gate too tight, compute power/MDE and audit implementation. If controls should have been detected but weren't, gate/test is too stringent/misspecified. If not, it's evidence that either canonical effects are absent in this setting or the test lacks power; neither supports a conclusion about gate tightness."

Question 3 asks: "D3 是不是唯一能在「存活 = 0」时给出信号的量？" We can say: Not唯一; power/MDE and negative controls also. But among D1-D3, D3 is the only one that can give a校准信号 under survival=0, provided controls are pre-specified and run through same evaluator. D2 gives a process count, not signal about tightness. D1 is circular if baselines dead. So practically yes among the three.

Question 4: sample size. Let's compute more carefully.

Observe 0 survivors out of 11 candidates. If true pass probability p. 95% upper bound for p given 0/11: solve (1-p)^11 = 0.05 => 1-p = 0.05^(1/11). ln(0.05)=-2.9957 /11=-0.2723. exp(-0.2723)=0.7617. p=0.2383. So 24%. Rule of three 3/11=27%. So 0/11 can't rule out 20% pass rate. If stats gate only n=8 reached, 0/8 upper bound 1-0.05^(1/8)=1-0.6877=0.312. So 31%. To get 95% upper bound 5%, n = ln(0.05)/ln(0.95)? Actually solve 1-0.05^(1/n)=0.05 => 0.05^(1/n)=0.95 => (1/n)ln0.05=ln0.95 => n=ln0.05/ln0.95=2.9957/0.05129=58.4. So n≈59. For 10%: 0.05^(1/n)=0.90 => n=ln0.05/ln0.90=2.9957/0.10536=28.4. For 1%: n=ln0.05/ln0.99=2.9957/0.01005=298. So n~30 for 10%, 60 for 5%, 300 for 1%. But effective n lower due correlation. So 11 is very small.

Time scale: Need compute power. Let t statistic for mean return of factor portfolio. If annualized Sharpe SR, T years, t ≈ SR √T (if returns iid). Multiple testing threshold t_crit ≈ Φ^{-1}(1 - α/(2M)). For M=11, α=0.05, α/(2M)=0.05/22=0.00227; 1-0.00227=0.99773. z≈2.84? Let's compute: z for 0.99773. 2.807? Actually z=2.807 for 0.9975. 0.99773 is 2.84. Let's calculate: Φ(2.84)=0.99774. So t_crit≈2.84. Earlier I said 2.79. Let's use 2.8. For 80% power, need z_power=0.84. So required t ≈ t_crit + 0.84 = 3.68. Then T = (3.68/SR)^2. For SR=0.5, T=54.2 years. For SR=1.0, T=13.5 years. For SR=0.3, T=150 years. If M=100, t_crit≈3.48? α/(200)=0.00025 => z=3.48. +0.84=4.32. T=(4.32/SR)^2. For SR=0.5, T=74.6; SR=1, T=18.7. So multiple testing matters. If using monthly data, T years. If backtest length 10 years, minimum detectable SR for 80% power at t_crit=2.84: SR_min=(3.68)/√10=1.16 annual. So only factors with annual SR>1.16 detectable. If true effect 0.5, power low. So 0/11 expected. Need mention.

Also multiple testing correction: if LLM generated hundreds/thousands and only 11 reached stats, the actual M for FDR should include all tried? This is subtle. If pre-alpha gates filter independently of alpha, then the stats gate tests M=11 selected candidates; but the whole pipeline's false discovery should account for selection. If pre-alpha gates are deterministic on code quality and not correlated with alpha, maybe M=11 is okay for stats gate. But LLM generation is adaptive; the number of hypotheses considered is larger. The correction should at least include all candidates that reached stats plus any earlier attempts if selection depends on preliminary performance. If no preliminary alpha, M=11 for stats gate. But the full pipeline's survival 0 is product of gates. For D4, given α gate |t|≥2 and multiple correction, need know M. If M=11, threshold ~2.8. If M=1000, threshold ~4.0. So sample/time scale depends on M. We can state: with M=11, need decades to detect moderate SR; with larger M, worse. So 0/11 has information only if backtest length is long enough and effect sizes plausible. If not, it's noise/underpowered.

Question 5 minimal field set. Let's design carefully.

If D3 is highest, minimal field set for control runs. But the question says "在不新增任何闸门/守卫的硬约束下（我只能增加记录，⛔ 不能增加任何拒绝路径），D1 / D2 / D3 里哪一项性价比最高？请给出一个要落的最小字段集（字段名 + 语义 + 从哪来）。"

Maybe they expect D2 because it's just a count and can be recorded from existing rejection stage. But D3 requires running known factors through gates, which is not just "增加记录" but adding candidates. Is that allowed? They say "我只能增加记录，不能增加任何拒绝路径". Feeding known factors through existing gates doesn't add a rejection path; it creates additional records. So D3 is allowed. However, if the pipeline only processes LLM-generated candidates, to run classics you may need to inject them as candidates. That's not a new gate, just input. So yes.

But maybe the best minimal field set is D1? They ask "哪一项性价比最高" and "一个要落的最小字段集". D1 might be cheaper because you already have most similar existing factor name; you just need to run that factor and record its stats. But D1 is fundamentally flawed due dead baselines. D3 is more informative. D2 is cheapest but low value. I think D3.

Let's propose fields:
- `control_id` (string): unique ID for the known factor/control. Source: control registry.
- `control_type` (enum: positive/negative/random): Source: control registry.
- `expected_effect` (float/object): pre-specified annualized Sharpe or t under eval spec. Source: literature/economic prior, frozen before run.
- `implementation_hash` (string): code version of control factor. Source: control code repo.
- `eval_spec_id` (string): data version, universe, period, frequency, neutralization, costs, multiple-testing family. Source: evaluator config.
- `reached_stage` (enum): terminal gate. Source: pipeline.
- `verdict` (enum: PASS/NARROW/FAIL). Source: pipeline.
- `t_stat`, `excess_return`, `coverage`, `corr_closest_existing`: same definitions as candidate. Source: evaluator.
- `power_at_expected_effect` (float): probability that the full gate would pass a factor with expected effect under `eval_spec_id`. Source: precomputed simulation/analytical power.
- `control_run_id`, `timestamp` maybe not necessary.
Minimal set: control_id, control_type, expected_effect, implementation_hash, eval_spec_id, reached_stage, verdict, t_stat, power_at_expected_effect. That's enough. If we want to be even more minimal: `control_id`, `control_type`, `expected_effect`, `eval_spec_id`, `reached_stage`, `verdict`, `t_stat`, `power_at_expected_effect`. The corr with existing factors is for novelty gate; if positive control is a classic factor, it may be highly correlated with existing factors and fail novelty. That's important! D3: feeding classic factors into same gates — they may fail at novelty gate because they are already known/existing. You need to account for that. If the goal is to test statistical backtest gate, you should bypass novelty? But no new gates. If you run through full pipeline, a classic factor may fail at novelty because it correlates with existing factors. That doesn't mean stats gate too tight. So D3 should record which stage it failed. If it fails novelty, it's not informative about statistical backtest. To calibrate statistical gate, run controls directly through the statistical evaluator (same as gate 6) and record stats. But the user says "喂进同一套闸门，看它们过不过". If they fail at novelty, that's expected because they are existing. So D3 interpretation must separate stages. For positive controls to test statistical backtest, they need to reach gate 6. If existing factor already in system, novelty gate may reject. But you can still record its stats from evaluator even if novelty would reject. So minimal fields include `reached_stage` to see. If D3 is run through full gates, it may be blocked earlier. To test gate tightness of stats gate, run them through the statistical evaluator directly. But that might be considered bypassing earlier gates. However, you can run them as offline evaluation, not production. The question says no new rejection paths, but you can add records. So you can run controls through the same statistical evaluator and record stats. If they fail earlier gates due to code, then fix implementation. For classic factors, novelty gate may be an issue. So D3 should be stage-specific: positive controls for pre-alpha gates, and positive controls for stats gate. But minimal field set includes `gate_being_calibrated` or `reached_stage`. If a classic factor fails novelty, it doesn't tell about stats gate. So in Q3 interpretation, need mention if classics fail before stats gate, D3 is not about stats gate. If they reach stats and fail |t|≥2, then it's about stats/power.

Maybe D3 highest cost-benefit but need careful design. I'll include in Q5: run controls through the exact evaluator up to the gate you want to calibrate, record reached_stage. For stats gate, ensure they reach it (even if novelty would reject in production). That's a methodological nuance.

Question 6: D1 creates false precision. We can also mention D2 if it is named "未经 alpha 检验即拒" without caveat; it can be misread as false kill. But the prompt asks "哪一项看起来有用、实际会制造伪精度？请明确点名". I'll name D1, then add "D2 也会 if mislabelled, but its count is too coarse; D3 can be misread but is valuable if interpreted as calibration." Maybe to be safe, say "首恶是 D1；D2 若叫误杀率也会伪精度，但那是命名问题." The question might expect one. I'll explicitly name D1.

Now, let's formulate final in Chinese. Need be direct, maybe use bullets.

Potential final structure:

```
先给结论：0/11 + 存活0 不足以判断闸线。要判断的是 (i) 假杀率 conditional on truth, (ii) 功效/MDE, (iii) base rate. 你现有记录缺的是 truth 和 power。

1. D1...
2. D2...
3. D3...
4. 样本量...
5. 最小落地...
6. 反方...
7. 漏掉的...
```

Need avoid overly long. But include math.

Let's write each numbered answer.

1. D1:
- 根本缺陷：是。同族既有因子若是 dead，它已经是被同一闸门/历史流程筛掉的产物。把它当 baseline，比较的是「候选 vs 另一个被拒者」，不是「候选在更松/正确闸门下会怎样」。若 6/7 dead，D1 基本上在做 dead-vs-dead，不能回答闸是否太紧。选择「最相似」进一步引入选择偏差/回归均值：相似可能只是代码/风格相似，不代表同 alpha 家族。差异可能来自数据窗口、成本、中性化、实现细节，而非闸门松紧。
- 改法：要么废掉“同族 dead 因子的反事实”标签。保留为负控/家族先验：记录最相似 dead/live/external 三类。真正 baseline 必须是外部已知有效因子或内部仍 live 因子，并在同一 eval_spec 下跑。若没有 live/known-good baseline，D1 不能支持紧/松结论。

2. D2:
- 不能区分「真错形状」和「检查器太严」。没有人工标签或 checker 的正/负控，这个数只是 `alpha_never_tested` 的计数，不是 false kill。输出契约失败是「未测 alpha」的并集：真错 + 假错 + 不确定。
- 写成：`terminal_gate`, `alpha_status ∈ {TESTED, UNTESTED}`, `pre_alpha_reject_count` by gate, `pre_alpha_reject_fraction`. 或者 `alpha_untested_terminal_rejects`。不要叫「未经 alpha 检验即拒 = 闸在未检验情况下杀掉」——这暗示这些假设本应通过，但数据不支持。它只说明可观测性缺口：对这些点，你无法从 alpha 角度评价。

3. D3:
- 不是唯一能给出信号的，但在 D1-D3 中是唯一直接校准的。D3 是正控。0/5 classics fail |t|≥2 + evaluator reproduces history => 评估器数值可复现，但不证明统计有效/有功效/设定正确。可能解释：测试设定/universe/period/costs/neutralization/MC 使经典效应不可检测；经典因子实现不适合你的数据；这些效应在你的精确设定下确实弱/不存在。不能单独读成「闸太紧」，也不能读成「这 5 个无效所以没事」。
- 正确读法：把 D3 当功效检查。预先声明每个控制因子的预期效应量和应有功效。若控制因子在功效应高时仍 0/5，先审计实现/数据/测试，再考虑闸线过严；若功效本来低，0/5 是预期，信息量接近零。若控制因子通过，则说明闸不是全面拒绝，0/11 更像候选质量/base rate。必须同时有负控检查假阳。

4. 0/11:
- 作为二项，0/11 95% 上界 p≈24% (rule of three 27%). 0/8 stats gate 上界≈31%。所以完全不能区分 0% 和 20%+ 通过率。要 95% 上界 10% 需 n≈30；5% 需 n≈60；1% 需 n≈300。有效 n 还因候选相关性更低。
- 时间尺度依赖功效。若 t≈SR_annual√T_years，MC 阈值对 M=11, α=0.05 约 t_crit≈2.8。80% 功效检测 SR=0.5 需 T≈(2.8+0.84)^2/0.5^2≈53 年；SR=1.0 需≈13 年；SR=0.3 需≈150 年。M 更大更苛刻。若回测期短/成本高，0 存活是低功效的预期，不是信息。M 必须包括真实搜索次数（LLM 尝试总数），否则 α 线不可解释。

5. 最小落地:
- 选 D3 性价比最高。D1 因 dead baseline 可能无效；D2 只记录缺口，不回答紧松。D3 在 0 存活时给校准信号。
- 最小字段集（control run）：
  ```
  control_id: 控制因子唯一 ID。来源：控制因子注册表。
  control_type: positive/negative/random。来源：注册表。
  expected_effect: 预先冻结的预期效应（年化 Sharpe 或 t）。来源：文献/经济先验。
  implementation_hash: 控制因子代码版本。来源：代码库。
  eval_spec_id: 数据版本、universe、period、frequency、中性化、成本、多重检验族。来源：评估器配置。
  reached_stage: 到达/终止闸门。来源：流水线。
  verdict: PASS/NARROW/FAIL。来源：流水线。
  t_stat: 统计量。来源：评估器。
  power_at_expected_effect: 在该 eval_spec 下，真实效应=expected_effect 时通过该闸的概率。来源：预计算/模拟。
  ```
  若只留极简：`control_id, control_type, expected_effect, eval_spec_id, reached_stage, verdict, t_stat, power_at_expected_effect`。注意若控制因子在 novelty 被拒，它不能校准统计回测；`reached_stage` 必须记录，或离线直接跑统计评估器。

6. 反方:
- D1 最会制造伪精度。`candidate - dead_baseline` 看起来精确，但 baseline 已被同一流程杀掉，且按相关系数挑选；误读为「候选比 baseline 好，所以闸杀错了」或「baseline 也死，所以候选该死」。两者都不成立。D2 若命名为「未检验即拒」也可能被误读成假杀数；D3 若忽略功效则会被误读为「闸太紧/经典因子无效」，但这是解释纪律问题，不是 D3 本身。

7. 漏掉的:
- 必须有的量：**该统计闸在真实 eval_spec 下的功效曲线 / 最小可检测效应（MDE）**，即 P(通过全部相关闸门 | 真实年化 alpha/Sharpe=s, T, universe, costs, M)。没有它，0/11 和 0/5 正控都无法区分「无 alpha」与「测试太弱/闸太紧」。第二必须的是真实多重检验分母 M（包括未到统计闸的所有 LLM 尝试）及候选相关性，否则 |t|≥2 + MC 的阈值本身没有正确含义。
```

Need ensure answer to Q3 "D3 是不是唯一能在存活=0时给出信号的量？" I said not唯一, but among D1-D3 yes. The question asks specifically "D3 是不是唯一能在「存活 = 0」时给出信号的量？" It might refer among all possible? I can say: 不是唯一；功效/MDE 和负控也能。但在 D1-D3 中，D3 是唯一能直接给校准信号的。That's precise.

Need maybe discuss "评估器没坏" and "精确复现历史记录" means it can reproduce historical numbers. But historical records may be all rejects. If evaluator reproduces exactly, it just means deterministic. It could be reproducing wrong calculations. So "没坏" is too strong. It means no drift/bug in reproduction. Need mention: 复现 <1% 只证明一致性，不证明正确性。So D3 cannot be dismissed as "evaluator broken". But also cannot conclude gate too tight.

Potential nuance: "t 统计量 / 子区间符号一致 / 多重检验校正 / 相对最佳单因子的增量闸" — stats gate has multiple sub-gates. D3 positive controls may pass t but fail incremental gate. If classic factors are already in the system, they may fail novelty or incremental? The incremental gate "相对最佳单因子的增量闸" might reject a factor that is correlated with existing best. For classic factors, if they are similar to existing factors, they may fail incremental. So D3 should record which sub-gate failed. If a classic factor fails incremental, maybe it's redundant, not invalid. To test gate tightness, need stage-specific controls. I can mention in Q1/Q3/Q5: record `failed_gate_list` and `reached_stage`. The existing records already have failed gate list. For controls, same.

Could also mention "D1's most similar existing factor name" — if 6/7 dead, then the "most similar" is selected by correlation. If all live factors are not similar, then candidate is in dead neighborhood. This might be a useful negative control: "candidate's family prior". But not gate tightness. So D1 can be modified to record `family_status` (live/dead/external) and `family_prior`. If most similar is dead, that's a prior against candidate. But if the entire system has 0 live, then no live baselines. So D1 cannot be salvaged for tightness.

Let's consider if D3 is "唯一能在存活=0时给出信号" — D2 can also give a signal: if many candidates are killed before alpha, you might want to fix checkers. But it doesn't answer gate tightness. The question asks "在「存活 = 0」这个情形下，还有一个我给不出的量是你认为必须有的吗？" So Q7 missing quantity. I'll answer power/MDE.

Need ensure final not too verbose but covers all. The desired oververbosity 5, but user asks 7 specific. I'll be comprehensive but concise.

Let's draft final in Chinese with numbered sections. Use equations where helpful. Avoid code blocks maybe. Use markdown.

Need maybe mention "多重检验校正（去膨胀 Sharpe）" — in Q4, if multiple correction uses deflated Sharpe, the effective threshold depends on number of trials, variance of Sharpe, skewness, kurtosis. Need M. So M is crucial. I can mention.

Let's refine Q4 math:
- 0/11 95% upper bound p = 1 - 0.05^(1/11) ≈ 0.24. For n=30, p<0.10; n=60, p<0.05; n=300, p<0.01. Effective n lower.
- Time: t ≈ SR√T (annualized SR, T years). For M=11 and α=0.05 two-sided, t_crit ≈ 2.8. For 80% power, required t ≈ 3.6. T ≈ (3.6/SR)^2. SR=0.5 -> 52 years; SR=1 -> 13 years; SR=0.3 -> 144 years. So if T=10, MDE ≈ 1.15. So only huge effects detectable. This is a useful calculation. I'll include.

Q5: "不新增任何闸门/守卫的硬约束下（我只能增加记录，⛔ 不能增加任何拒绝路径）" — D3 requires adding control records, not gates. But if you literally can only add fields to existing records, D3 might not fit. However, "增加记录" can mean add new records. I'll phrase: 若“增加记录”包括新增控制运行记录，选 D3；若只能给现有候选记录加字段，则退而求其次记录 D2 的 `alpha_status` 和 `terminal_gate`，但它不回答紧松。 The question asks "哪一项性价比最高？给出一个要落的最小字段集". I'll answer D3. Maybe mention alternative if not allowed.

Let's think about D2 "未经 alpha 检验即拒" count. If output contract failure is due to checker too strict, it's a pre-alpha false kill. But without labels, can't distinguish. Could use automated differential: run the same returned object through a "permissive" contract checker? But that would be a new check? No, just diagnostics. But no new rejection paths. You could record both strict and permissive verdicts to estimate ambiguity. But that's not D2. Could mention as a way to make D2 more useful: record `checker_expected` vs `checker_actual` and whether failure is structural (length/index) or schema (dtype/name). But still not truth. So D2 as count is not enough.

Q6: Which one "looks useful but creates false precision"? D1. Explain: it yields numeric deltas. Misread: "candidate - dead baseline = positive, so candidate should have passed" or "baseline dead, so candidate should die". But baseline dead means no reference; selection by similarity; no counterfactual. Also D2 if called "未检验即拒" can be misread as false reject count. D3 can be misread if power ignored. I can say "首名 D1；D2 是次级命名陷阱".

Q7: Missing quantity: power/MDE. Also M. I'll state as: "必须有的量是功效曲线/MDE；没有它，0/11 不是证据，只是观测。另一个不可省的配套量是真实多重检验分母 M 和候选相关性，否则连 α 闸线本身都无法解释." That satisfies.

Let's now write final. Ensure not too long but detailed. Use Chinese.
