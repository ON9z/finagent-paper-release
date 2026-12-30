# DeepSeek 咨询 第 3 轮（2026-10-09）：收敛检验（剩余实质错误？）

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。

## 我的提问（全文）

> ⭐ 第 3 轮，目标是【收敛检验】。前两轮你把我的设计从 v1 改到 v2/v3。现在两条**外部独立印证**到了，
> 且我把两个口径参数都锁死了。请只回答一件事：**v3 还有没有【剩余实质错误】？** ⛔ 别再加改进项来凑数 ——
> 若已收敛，就直说「无新实质错误，只有确认」，并给出【什么观察会让这个结论为假】。
> 
> 【v3 已裁形状（用户逐字批准 1-8）】
> · 引擎：单混合模型（day FE + 多隶属随机效应 τ_a）；划分轴退化为 Cochran–DL Q。
> · estimand 必标层：IC 层（raw f + raw fwd_ret，未中性化）≠ alpha 层（选股通路经 _neutralize_cross 行业+市值中性化）。
> · 闭检验树：MDE 门 → 轴级 omnibus → 轴内 Romano-Wolf stepdown → OOS+成本。
> · 零假设按轴类型分：行业=同日股→组重指派置换；概念=条件随机化/block wild bootstrap；块长 ≥ h。
> · 概念轴 = NO_PIT / KILL（结构上不可测），⛔ 非「等 T 满」；替代 = 概念暴露当股票特征。
> · 加【因子层】多重检验控制。
> · T_req 是【区间】，Step-0 脚本必测日 IC 的 ACF（⛔ 不假设 ×h）。
> 
> 【两条外部独立印证（本轮 WebSearch）】
> · 印证①：层级 alpha 模型 αⁱ = αᵒ + cʲ + sⁿ + wⁱ（Jensen–Kelly–Pedersen「Is There a Replication Crisis
>   in Finance?」）= 主题簇 + 信号×区域 + 特质，partial pooling。⇔ 我的「多隶属随机效应」引擎，逐字对上。
> · 印证②：重叠 h 日收益 ⇒ MA(h−1) 自相关；行业实现件给非重叠 stride / NW-HAC / block bootstrap 三法，
>   且把参考自由度【封顶在 T/h − 1】⇒ 有效样本 ≈ T/h。⇔ 我的 T_req ∈ (κσ/δ)²×[1, h]。
> 
> 【已裁口径参数】
> · δ_min = 2× 往返（成本+余量）= 0.40%/期（含 ILLIQ）；κ = 2.80 = z.975+z.80。
> 
> 【问题（只此三问）】
> 【Q1】⭐⭐⭐ v3 是否已收敛（无剩余实质错误）？若有，逐条列出【实质错误】（不是改进建议），并各给可执行修正形状。
> 【Q2】⭐ 我这两条「外部印证」有没有被我【读花】——即文献说的是不是其实【支持】别的做法、而我把它套到了我的形状上？逐条判。
> 【Q3】⭐ 给【证伪这个收敛结论】的可观测信号：什么观察会说明「其实没收敛、还有大错」？
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数 · ⛔ 别为凑数加改进项。
> · 本仓可引用反制：「一个不在自动通路上的断言=不存在」·「未核就写未核」·「优化类任务没有完成，只有停止」·
>   「代理量当锚点会双向错」·「照你看见过的那一次失败造的守卫，只在那个方向上有效」。

### 结论（`content`）

**Q1：未收敛。按你给出的 v3 文字形状，仍有剩余实质错误，不是改进项。**

1. **概念轴自相矛盾：既 KILL，又保留概念轴零假设/闭检验树。**
   - 错：第 4 条把“概念”当轴类型给零假设；第 5 条又说概念轴 = NO_PIT / KILL。若 KILL，它不能出现在轴级 omnibus / 轴内 Romano-Wolf；若保留，就是测试结构上不可测的轴。把概念暴露改当股票特征也不自动豁免 PIT。
   - 修正形状：从闭检验树删掉概念轴分支。若要用概念暴露当特征，移到因子/特征层，并先过 PIT/vintage 审计；无 PIT 则轴和特征都杀。

2. **行业轴零假设漏掉 h 日重叠的时间依赖。**
   - 错：行业轴只用“同日股→组重指派置换”，只处理横截面，不处理 h 日收益的 MA(h−1) 时间相关。p 值会偏乐观。
   - 修正形状：行业轴必须三选一：非重叠 stride（每 h 日取一次）/ NW-HAC(lag=h−1) / block wild bootstrap(block_len ≥ h)；或同日置换后，对日统计量序列再做 block bootstrap。T_eff 用 Step-0 实测 ACF，不准假设 ×h。

3. **Cochran–DL Q 不能直接当多隶属随机效应的轴级 omnibus p 值。**
   - 错：Q 的 χ² 零分布假设各组独立、方差已知；多隶属随机效应和 h 重叠都会破坏这个假设。
   - 修正形状：轴级 omnibus 改用 τ_a 的 parametric bootstrap / LRT（保留 day FE、多隶属、h 重叠结构），或稳健多元 Wald。Q 只留作描述统计，不拿它的 p 值。

4. **条件性实质错误：若 MDE 门用 κ=2.80 声称“通过最终多重检验后仍有 80% 功效”，则口径错。**
   - 错：κ=2.80 是单检验双侧 5% + 80%。你的树里有轴级、Romano-Wolf、因子层多重检验，最终临界值更大。
   - 修正形状：MDE 门改用最终多重检验的 κ_m（模拟 Romano-Wolf 最大 |Z| 分位数或 Bonferroni 上界）算 T_req；否则明确 MDE 只是预筛，不承担最终功效声明。

**Q2：两条外部印证，逐条判。**

- **印证①：部分读花。** JKP 支持的是层级/partial pooling，不是“逐字等于多隶属随机效应”。JKP 更接近因子层的 crossed/nested 随机效应；你的是股票层 multiple membership + day FE。它可以支持“收缩/部分合并”的思想，但不能证明你的 τ_a 可识别、零假设正确、闭检验树正确。
- **印证②：部分读花。** 文献支持的是：重叠 h 日收益必须用非重叠 stride / NW-HAC / block bootstrap，且有效样本 ≈ T/h。它不支持“行业轴只用同日置换”；也不支持把 T_req 的 [1, h] 当固定区间而免测 ACF。你加 Step-0 ACF 是对的，但三法必须用于所有 h 重叠轴，不只概念轴。

**Q3：证伪“已收敛”的可观测信号。**

- 行业轴 p 值从同日置换改成 NW-HAC/block 后大幅变化（如 <0.05 变 >0.2）。
- 删除概念轴分支后，因子层/轴层 FWER 显著性结论发生变化。
- Cochran–DL Q 的 p 值与 τ_a bootstrap/LRT 冲突（如 Q<0.01，bootstrap>0.25）。
- MDE 门按 κ=2.80 通过，但按最终 Romano-Wolf κ_m 模拟功效 <80%，或 T_req(κ_m) > 实际 T。
- 概念暴露当特征后，当前概念标签能预测过去收益，或 PIT 审计失败。
- 日 IC ACF 实测不是 MA(h−1)，或 T_eff 落在 [T/h, T] 之外，导致 T_req 区间失效。
- OOS+成本在 alpha 层消失，而 IC 层仍显著，说明层口径挂错。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need solve. We need assess v3 remaining substantive errors. Need only answer Q1-Q3. Need be rigorous. We have no access web? We can rely. We need evaluate their v3 design. Need determine if converged. Need identify any remaining substantive errors. We must not add improvement items. Need maybe find actual errors.

Let's parse. User has a quantitative strategy validation pipeline. v3 shape:
- Engine: single mixed model (day FE + multiple-membership random effects τ_a); partition axis degenerates to Cochran-DL Q.
- estimand layers: IC layer raw f + raw fwd_ret unneutralized != alpha layer (stock-selection path via _neutralize_cross industry+market cap neutralization).
- closed test tree: MDE gate -> axis-level omnibus -> within-axis Romano-Wolf stepdown -> OOS+cost.
- Null by axis type: industry = same-day stock->group reassignment permutation; concept = conditional randomization/block wild bootstrap; block length >= h.
- concept axis = NO_PIT/KILL (structurally unmeasurable), not wait T full; alternative = concept exposure as stock feature.
- add factor-layer multiple testing control.
- T_req is interval; Step-0 script must test daily IC ACF (not assume ×h).

External confirmations:
1. Hierarchical alpha model α^i = α^o + c^j + s^n + w^i = theme cluster + signal×region + idiosyncratic, partial pooling ⇔ my multiple-membership random effects engine, verbatim.
2. Overlapping h-day returns => MA(h-1) autocorrelation; implementation gives non-overlap stride / NW-HAC / block bootstrap three methods, and caps reference degrees freedom at T/h -1 => effective sample ≈ T/h. ⇔ my T_req ∈ (κσ/δ)^2×[1,h].

Locked params:
δ_min = 2× roundtrip (cost+margin)=0.40%/period (incl ILLIQ); κ=2.80=z.975+z.80.

Questions:
Q1 v3 converged? If remaining substantive errors list and executable correction shape.
Q2 Are two external confirmations misread? Do literature support other approaches while mapped to my shape? Judge each.
Q3 Observable signals falsify convergence conclusion.

Need answer only Q1-Q3. Need maybe conclude no new substantive errors? We need decide. Let's scrutinize.

We must consider common pitfalls. v3 likely mostly converged but there may be subtle substantive errors. Need identify if any.

Let's understand domain: Factor/stock signal validation. They have axes: industry and concept. Multiple membership random effects engine. Day fixed effects. Cochran-DL Q for heterogeneity? They mention "划分轴退化为 Cochran–DL Q" maybe after engine? Hmm.

External confirmation 1: JKP hierarchical model. Actually JKP model? "Is There a Replication Crisis in Finance?" maybe uses Bayesian hierarchical model with country, industry, etc. They estimate alpha with random effects. But exact formula? α_i = α^o + c^j + s^n + w^i? Need verify. The mapping to "multiple-membership random effects" may be okay. But "主题簇 + 信号×区域 + 特质" maybe not exactly multiple membership? Hmm.

External confirmation 2: Overlapping h-day returns and ACF. They say implementation caps reference df at T/h -1, effective sample ≈ T/h. This is true-ish for non-overlapping returns. But for daily IC with h-day forward returns computed daily, autocorrelation length h-1, effective sample T/h, yes. But T_req interval = (κσ/δ)^2 × [1,h]. Wait if effective sample = T/h, to achieve standard error σ/√(T/h), need T ≥ h (κσ/δ)^2. So T_req ≈ h*(κσ/δ)^2. They write (κσ/δ)^2 × [1,h]. That means lower 1, upper h. If not accounting overlap lower 1, with overlap upper h. But external confirmation says effective sample ≈ T/h. So yes T_req ∈ factor [1,h]? Actually if daily IC non-overlapping? Let's derive. Suppose per-period IC noise σ. Need detect δ. Standard error with T independent periods = σ/√T. Need κσ/√T ≤ δ => T ≥ (κσ/δ)^2. With overlapping h-day returns, daily observations autocorrelated up to h-1. Effective sample T_eff ≈ T/h. Need κσ/√(T/h) ≤ δ => T ≥ h (κσ/δ)^2. So interval between (κσ/δ)^2 and h*(κσ/δ)^2. Yes.

But "Step-0 script must test daily IC ACF (not assume ×h)" is okay. However if T_req is interval, MDE gate? Need maybe not error.

Potential substantive errors:
1. MDE gate before omnibus? Need design closed testing. MDE gate uses δ_min and T_req. If T_req is interval and they test ACF, okay. But if MDE gate is based on raw IC layer vs alpha layer? Need ensure power based on estimand layer. They distinguish IC layer raw f + raw fwd_ret unneutralized vs alpha layer neutralized. But MDE/δ_min/cost apply to alpha layer? The cost threshold 0.40% is for implementable alpha after neutralization. If they compute MDE on raw IC, may be wrong: neutralization changes σ and δ. They say estimand must mark layer. Need check if v3 has "closed test tree: MDE gate -> ... -> OOS+cost" and "estimand layers: IC layer raw f + raw fwd_ret unneutralized ≠ alpha layer (selection path via _neutralize_cross industry+market cap neutralization)". Does v3 specify which layer each step uses? The shape says "estimand 必标层" maybe means must label. But is there a substantive error if not explicitly: The MDE gate and cost must be on alpha layer, not IC layer. If not, that's an error. But maybe "已裁形状" includes label, not necessarily exact. The question asks v3 remaining errors. We can identify if v3 as stated still ambiguous? They said "estimand 必标层: IC层 ... ≠ alpha层 ..." It doesn't say which layer test tree operates. But maybe "必标层" means they know. Not necessarily error.

2. Null hypotheses: industry = same-day stock->group reassignment permutation. Is that appropriate? For industry axis, factor exposure? If testing industry effect on returns, permuting stocks across industry within same day preserves market? But if returns have cross-sectional correlation, permuting group labels among stocks breaks industry-return relation. However if industry membership is fixed and returns have factor structure, permutation null may not account for time-series autocorrelation/overlap. They handle block length >= h for concept, but for industry they use same-day stock->group reassignment permutation. Does that preserve h-overlap autocorrelation? It is cross-sectional permutation per day, independent across days? If applied independently each day, it destroys time-series autocorrelation of industry returns. But the null for daily IC? Hmm. If testing industry axis omnibus over time, you need preserve time-series dependence. Same-day reassignment across stocks and recomputing daily IC yields a null distribution for cross-sectional association each day. If you aggregate over time (e.g., average IC) and permute independently each day, the null has no autocorrelation. But the test statistic's variance under null should account for autocorrelation. If you use permutation distribution to get p-value for average IC over T, independent day permutations produce too narrow/wide? Let's think.

For industry factor, signal f_i,t maybe stock characteristic. Test if industry exposure predicts returns. Null: within each day, randomly assign industry labels to stocks (or stocks to groups) preserving group sizes. Compute daily IC or return of industry factor. For daily IC, if you permute independently each day, the sequence of daily null ICs is iid by construction. But actual daily IC may be autocorrelated due to overlapping returns. The test statistic maybe mean daily IC. Under null, if you permute each day independently, the mean's variance is σ_daily^2/T. But actual error due to overlapping returns has effective T/h. Thus permutation p-values too optimistic. The correct permutation should preserve time-series block structure? For industry, if you test mean daily IC, you could use block permutation or bootstrap to preserve autocorrelation, or use Newey-West. They only mention "same-day stock→group reassignment permutation" for industry, no block length. That may be a substantive error: ignoring time-series dependence/overlap for industry axis. However maybe the industry null is for cross-sectional randomization at each date, and then they use Romano-Wolf over axes? But the p-value aggregation across time? If they calculate equation? Need infer.

They say: "零假设按轴类型分：行业=同日股→组重指派置换；概念=条件随机化/block wild bootstrap；块长 ≥ h." They specifically only require block length for concept. For industry, same-day reassignment. Is that enough? If testing daily IC and doing permutation per day, then to get p-value over T, one can use studentized statistic with HAC? But "same-day stock→group reassignment permutation" alone doesn't address overlapping h-day returns. The external confirmation says overlapping h-day returns => MA(h-1); industry implementation gives non-overlap stride / NW-HAC / block bootstrap three methods. But v3's industry null does not mention any of these. It says concept uses block wild bootstrap with block length >=h. For industry, same-day reassignment could be combined with block bootstrap? Not stated. This might be a remaining substantive error. But maybe "同日股→组重指派置换" is cross-sectional and used for axis-level omnibus at each day? Wait axis-level omnibus likely tests whether any industry has alpha. Overlapping returns across days. Need account.

3. "概念轴 = NO_PIT / KILL (结构上不可测)，⛔ 非「等 T 满」；替代 = 概念暴露当股票特征." Is that correct? If concept axis lacks point-in-time data, structurally unmeasurable. But if concept exposure as stock feature, then it's not an axis; it's just a feature. That's okay. But could be error: If concept axis is NO_PIT/KILL, then you cannot include it in multiple testing axes? It's killed. But they may still test factor layer multiple testing. Not error.

4. "加因子层多重检验控制." Is that enough? They have axes (industry, concept, maybe factor?) They add factor-layer multiple testing. But closed test tree: MDE -> axis-level omnibus -> within-axis Romano-Wolf -> OOS+cost. If adding factor layer, where in tree? Need control across factors/signals? This might be an error if multiple testing hierarchy not fully specified. But user says already approved 1-8. They ask remaining substantive errors. Maybe factor-layer control added but not integrated? Could be missing: multiple testing across engine components? Hmm.

5. "single mixed model (day FE + multiple-membership random effects τ_a); partition axis degenerates to Cochran-DL Q." Wait: If using mixed model with random effects for multiple membership, then testing variance components via Cochran-DL Q? Cochran-DL Q is for fixed-effects meta-analysis heterogeneity, not for mixed model variance component. "划分轴退化为 Cochran–DL Q" maybe means after projecting out day FE, the partition axis (industry?) becomes a heterogeneity test. But Cochran-DL Q assumes independent estimates with known variances. With overlapping returns, not independent. Could be error. But maybe they don't use Q for inference, just descriptive. Need not.

6. "T_req is interval; Step-0 script must test daily IC ACF (not assume ×h)." Good. But if MDE gate uses T_req interval, how do they decide whether pass? If lower bound passes but upper fails, what? They need not silently degrade. Could be a gate rule: if T < lower bound fail; if between lower and upper, must use ACF-estimated effective sample. But they said T_req is interval. Maybe not error.

7. δ_min = 2× roundtrip (cost+margin) = 0.40%/period (incl ILLIQ). Is that correct? If per-period alpha target is 0.40%, and cost is roundtrip 0.20%? Wait δ_min = 2× roundtrip = 0.40%/period. If roundtrip cost+margin = 0.20%, then 2× = 0.40%. Why multiply by 2? Usually minimum detectable effect should exceed roundtrip cost? Or need edge > cost. Maybe 2x for margin? They say "2× 往返（成本+余量）=0.40%/期（含ILLIQ）". If roundtrip already includes cost+margin, 2× might be double counting. But maybe they want signal > 2× cost. Not necessarily error. However "per period" with h-day returns: if holding period h days, cost per period? They need align δ_min with period of forward return. If h-day overlapping returns, α per h days? If cost roundtrip per trade, and signal's holding period h, δ_min per period maybe per h-day. If they convert to daily? Could be error. Let's examine.

They use h-day forward returns. δ_min = 0.40%/期. What is "期"? If period = h days? If h varies, cost threshold per h-day return. If they compare daily IC? The MDE formula uses per-period mean return. If h=5, an h-day alpha of 0.40% is 0.08%/day. If they instead set daily threshold 0.40% for h=5, threshold too high. They need specify horizon. The external confirmation 2: overlapping h-day returns. T_req = (κσ/δ)^2 × [1,h]. Here δ is per h-day period? If σ is per h-day return volatility? If using daily IC, δ maybe daily. Need consistent units. v3 shape says δ_min = 0.40%/期 (含 ILLIQ). "期" ambiguous: could mean per holding period h. If h not fixed? They mention h in T_req. If h varies, δ_min should be per h-day? If they lock 0.40%/period, but h may not be 1. This could be a substantive error if not aligned. But maybe they define period = holding period. The shape says T_req ∈ (κσ/δ)^2×[1,h]. If δ is per h-day, then T_req formula? Let's derive: Suppose h-day forward return. Need detect mean h-day return δ_h. Daily observations T (days). Overlap h. Effective sample T/h. T_req = h(κσ_h/δ_h)^2. If δ_h = 0.40% per h-day. If h changes, threshold changes? Cost per roundtrip is fixed, so required h-day return to cover cost is fixed (0.20% roundtrip), independent of h. So δ_min per h-day = 0.40%. Then T_req scales with h. That matches. If using daily return, δ_daily = δ_h/h. Then T_req = (κσ_daily/δ_daily)^2? Hmm. Their interval [1,h] maybe from whether using daily or h-day. Need not.

8. "κ = 2.80 = z.975+z.80." This is for two-sided 5% and 80% power. Okay.

9. External confirmation 1: JKP formula α^i = α^o + c^j + s^n + w^i. They map to multiple-membership random effects. But JKP is Bayesian hierarchical with country/industry? "主题簇 + 信号×区域 + 特质" maybe not exactly multiple membership. In JKP, alpha_i = alpha + country + industry? Actually "Is There a Replication Crisis in Finance?" by Jensen, Kelly, Pedersen (2023) uses a Bayesian hierarchical model to estimate factor returns? Let's recall. They study factor zoo. They propose a hierarchical Bayes model: factor returns are explained by theme, country, etc. The model might be:
r_{i,t} = α_i + β'_i f_t + ε
α_i | α_{c_i}, σ_α ~ N(α_{c_i}, σ_α)
α_c | α_0 ~ N(α_0, σ_c)
Maybe not multiple membership. The formula α^i = α^o + c^j + s^n + w^i indicates alpha for factor i = overall + category j + signal type n + idiosyncratic. This is not "multiple membership random effects" but nested/crossed random effects. Multiple membership is when an observation belongs to multiple clusters with weights. JKP maybe factors belong to one theme, one region? If a factor can belong to multiple themes? Hmm. The user's engine is "多隶属随机效应 τ_a" for axes. If their axes are industry and concept, a stock can belong to multiple industries? Usually a stock belongs to multiple concept themes (multiple membership), but industry is single membership. JKP's c^j + s^n are crossed/nested components, not multiple membership per se. But crossed random effects can be represented as multiple membership? Maybe.

Potential misread: External confirmation 1 supports hierarchical/partial pooling for estimating alphas, but does not support using Cochran-DL Q as partition axis or replacing with a mixed model? It supports shrinkage across factors. But if your goal is testing selection signal, partial pooling can bias detection? Need not.

External confirmation 2: They say implementation gives non-overlap stride / NW-HAC / block bootstrap three methods and caps reference df at T/h -1. But v3 only uses block wild bootstrap for concept, not industry. And uses Romano-Wolf stepdown. Does Romano-Wolf stepdown with block bootstrap? Romano-Wolf controls FWER under dependence; it can use bootstrap. For industry, same-day permutation may be fine for cross-sectional dependence but not time. So misread? Literature supports using NW-HAC or block bootstrap for overlapping returns; it does not say "same-day stock→group reassignment permutation" is sufficient. So if v3 applies same-day permutation to industry without time-series correction, that's a misapplication. But maybe v3's industry null is exactly "same-day stock->group reassignment permutation" and then the test statistic is computed daily; if they use Romano-Wolf stepdown, the dependence across days is not controlled. The external confirmation actually warns against that. So Q2: 印证② may be partially read花 if you use it to justify T_req but not apply to industry null. But the question asks "有没有被我读花——即文献说的是不是其实支持别的做法、而我把它套到了我的形状上？逐条判." We can say:
- 印证①: Not misread as far as hierarchical partial pooling, but exact mapping to multiple-membership is overstrong. JKP formula is crossed/nested random effects, not necessarily multiple membership. If your axes are multiple-membership (concept tags), the model is a generalization; literature supports partial pooling but not the specific multiple-membership identifiability. So no "supports other approach" except if you use it to claim exact verbatim, that's overread.
- 印证②: Literature supports accounting for MA(h-1) via non-overlap/NW-HAC/block bootstrap and effective sample T/h. It does NOT support omitting time-series correction on industry permutation. If v3 only applies block length to concept and uses same-day reassignment for industry, then you read it selectively. Also "T_req ∈ (κσ/δ)^2×[1,h]" is a rough interval, not a precise cap; the cap T/h -1 is for reference df, not automatically for daily IC with multiple axes and Romano-Wolf. Need ACF estimated, not assume h. They already have Step-0 ACF. So Q2: ② is misapplied if used to certify industry null; otherwise okay.

Q1: Are there remaining substantive errors? Need decide. The user likely expects a final convergence check. We need not add improvements. If we find errors, list them. Let's identify actual errors that are not improvements. Could be:
A. Industry axis null does not preserve time-series dependence/overlap h; same-day stock→group reassignment alone yields iid daily null, so p-values too optimistic. Correction shape: for industry axis, either (i) compute statistic with NW-HAC/effective df T_eff from ACF, or (ii) use block permutation/bootstrap with block length >= h on the time dimension while permuting group labels within day, or (iii) non-overlapping stride (sampling every h days) and adjust T. Must not mix. This is substantive.

B. MDE gate and cost threshold must be on alpha layer (post-neutralization, implementable), not IC layer raw. If v3 only says "estimand 必标层" but doesn't hard-wire gate to alpha layer, then there is a layer mismatch risk. Is that a substantive error as stated? The shape says "estimand 必标层：IC层 ... ≠ alpha层 ...". It doesn't explicitly say MDE gate uses alpha layer. But maybe "必标层" means every test must label. The closed tree: MDE gate -> ... -> OOS+cost. OOS+cost likely alpha layer. MDE gate? MDE is power for alpha? If not specified, it's an omission. But is it a remaining substantive error? We can phrase: If MDE gate uses IC layer σ/δ while final cost is alpha layer, then gate is invalid. Correction: gate on same layer as cost: post-neutralization alpha IC/return; IC layer only descriptive, not gate. If v3 already enforces layer labels in code, then not error. But the question asks v3 shape. "estimand 必标层" maybe exactly to avoid. Hmm.

C. Multiple testing across axes and factor layer: closed test tree says axis-level omnibus -> within-axis Romano-Wolf stepdown. But if there are multiple axes (industry, concept, factor), you need an outer FWER control across axes as well. They have "轴级 omnibus" and "加因子层多重检验控制." Does this cover all? If "axis-level omnibus" controls across axes? Maybe yes. But if factor layer added, where? If you add factor layer multiple testing after axis tests, you may not control FWER across entire tree. Correction: define hierarchical gatekeeping: factor layer omnibus at top or include all hypotheses in one closed testing procedure; don't run separate Romano-Wolf per layer and declare discoveries. This could be substantive. But maybe v3 already has closed test tree; "加因子层多重检验控制" means added. Not sure.

D. Concept axis = NO_PIT/KILL. If concept is killed, then "替代 = 概念暴露当股票特征" means concept exposure becomes a feature in the engine. But if it's NO_PIT, using it as stock feature also requires PIT. If no PIT, you cannot use it at all. The alternative as stock feature still needs PIT data. If NO_PIT means no point-in-time concept membership, then using concept exposure as stock feature is equally non-PIT and subject to look-ahead bias. This is a substantive error? Let's parse: "概念轴 = NO_PIT / KILL（结构上不可测），⛔ 非『等 T 满』；替代 = 概念暴露当股票特征。" If concept axis lacks PIT, it's structurally unmeasurable. The alternative "concept exposure as stock feature" might still use current concept tags to build features, which is PIT? If the data is not PIT, you can't. Maybe they mean kill the concept axis as a partition axis, but you can still include concept exposure as a feature if it has PIT? Contradiction. If NO_PIT, alternative also invalid. But maybe "概念暴露当股票特征" means use a PIT concept exposure feature (e.g., from news?)? The shape says NO_PIT/KILL. The alternative might be to avoid axis testing and just include as feature, but if no PIT, cannot. This could be a substantive error: You cannot "替代" a NO_PIT concept axis by using the same non-PIT concept exposure as a stock feature; that just moves look-ahead bias into the feature layer and can inflate alpha. Correction: If concept data lacks PIT, kill it everywhere (axis and feature); if there is a PIT construct (e.g., lagged membership with vintage), then it's not NO_PIT and can be feature, but must pass PIT audit. This seems important. The user explicitly says "概念轴 = NO_PIT / KILL (结构上不可测)". Then says "替代 = 概念暴露当股票特征." Is that allowed? If NO_PIT is about concept axis needing historical membership over time? Maybe concept exposure as feature could be computed from current snapshot and lagged? Hmm. Let's think.

Concept axis originally: partition stocks by concept themes, test alpha across concept groups. To do that historically, need PIT concept membership. Without PIT, you can't know which stocks belonged to which concepts at each date. But you could use current concept membership as a stock feature? If you use current membership to predict past returns, that's look-ahead. If you use current membership only for current/future periods, you can't backtest. So yes, if NO_PIT, cannot use as feature either. The alternative "概念暴露当股票特征" might mean instead of treating concept as an axis with multiple membership random effects, you use concept exposure as a covariate/feature. But still needs PIT data. If no PIT, it's just a different way to leak. So this is a substantive error unless they clarify that the alternative uses a different PIT proxy (e.g., 10-K business description, patent classes) not the NO_PIT concept tags. The phrase "概念暴露当股票特征" likely means use the concept exposure as feature, which requires PIT. So yes, error: NO_PIT/KILL cannot be replaced by feature without PIT; feature path is not exempt from PIT. Correction: kill concept entirely unless a PIT/vintage exposure is constructed and audited; if using as feature, same PIT gate applies.

E. T_req interval: They say "T_req 是区间，Step-0 脚本必测日 IC 的 ACF（⛔ 不假设 ×h）." Good. But if ACF estimated from same data used for MDE gate, there is selection/overfitting? Step-0 before testing? If Step-0 uses all data to estimate ACF, then MDE gate uses data, which could invalidate p-values? Usually pre-test power analysis can use historical data. But if used to decide whether to test, it's a data-dependent gate. Might not be substantive.

F. "closed test tree: MDE gate -> axis-level omnibus -> within-axis Romano-Wolf stepdown -> OOS+cost." Is MDE gate before multiple testing? If a hypothesis fails MDE, it's excluded. But MDE gate is power, not a multiple testing control. If you only test hypotheses that pass MDE, you may bias FWER? Actually MDE gate uses effect size and variance, not observed effect? If it uses observed effect (e.g., estimated δ), then it's a selection on effect, invalid. If it uses minimum detectable effect based on σ/T and locked δ_min, it's independent of observed alpha? It uses σ (variance) from data, which is independent of mean under null? Maybe okay. But if it uses observed effect size, not okay. The shape says MDE gate likely based on minimum detectable effect δ_min and T_req. So okay.

G. "axis-level omnibus" with Romano-Wolf stepdown. Romano-Wolf stepdown controls FWER for multiple hypotheses under arbitrary dependence, but requires bootstrap/permutation that preserves dependence. For industry, same-day reassignment may not preserve time dependence; for concept, block wild bootstrap. For factor layer, what null? Not specified. Could be error: factor-layer multiple testing control lacks null/bootstrap. But maybe beyond.

H. "single mixed model (day FE + multiple-membership random effects τ_a); partition axis degenerates to Cochran–DL Q." Is Cochran-DL Q appropriate for mixed model? If you fit a mixed model, you can test variance component τ_a > 0 via likelihood ratio or permutation. Cochran-DL Q is for fixed-effect meta-analysis heterogeneity. "划分轴退化为 Cochran–DL Q" might be a conceptual error: Q tests heterogeneity of effect sizes across groups, not random effects variance in a mixed model with multiple membership. If they use Q as partition axis omnibus, it assumes independent estimates and known within-study variance. With day FE and overlapping returns, Q's null distribution is wrong. Correction: Use the mixed model's variance component test via parametric bootstrap/permutation that preserves day and overlap structure; Q only descriptive if variances known. This could be substantive. But the user says "partition axis degenerates to Cochran–DL Q" maybe after simplification. They might use Q as axis-level omnibus. Is that wrong? Let's analyze.

Cochran-DL Q: Q = Σ w_i (y_i - ȳ_w)^2, w_i = 1/v_i. It tests whether effect sizes differ across studies. In their context, they have daily IC estimates? Or group alphas? If they want to test if any industry has alpha, they could use Q test. But with multiple membership random effects, the covariance among industry alphas is not diagonal. Q ignores covariance. So yes, if they use Q for axis-level omnibus, it's a substantive error. However they said "划分轴退化为 Cochran–DL Q" maybe means "partition axis degenerates to Cochran-DL Q" as a shape, not necessarily the test. Could be they know it. But if they are using Q to test axis-level heterogeneity, it may be wrong under multiple membership and overlapping returns. Correction: Use multivariate Wald/LRT for variance component or bootstrap the whole pipeline. But is this already covered by "轴级 omnibus"? Hmm.

I. "MDE 门" before "轴级 omnibus". If axis-level omnibus tests whether there is any effect across groups, MDE should be per group or per axis? If MDE gate at axis level uses smallest group? Not sure.

J. "δ_min = 0.40%/期 (含 ILLIQ)" and "κ = 2.80". If they use two-sided 5% and 80% power, κ = z_{1-α/2}+z_{1-β} = 1.96+0.84=2.80. Correct. But if using multiple testing (Romano-Wolf), the z for 5% FWER is larger (e.g., 3+). MDE gate should account for multiplicity? Actually MDE gate is power before testing; if you control FWER, the threshold for significance is stricter, so required effect or sample size larger. Using κ=2.80 ignores multiplicity. But MDE is just a gate to ensure enough power for a single test at α=0.05? If final Romano-Wolf controls FWER, the critical value increases, so MDE should use multiplicity-adjusted κ or use per-test α. This could be a substantive error: locked κ=2.80 (two-sided 5%, 80%) is not compatible with Romano-Wolf stepdown across many hypotheses; power to survive FWER is lower. Correction: MDE gate must use the same multiple-testing critical value as final test (e.g., simulate Romano-Wolf critical quantile or use α/m Bonferroni upper bound) or clearly state MDE is for pre-screen not discovery. If not, you may declare convergence while underpowered. This is important. But maybe MDE gate is just a necessary condition, not sufficient; final testing controls FWER. If MDE gate uses κ=2.80, it's optimistic. But if it's a gate to kill obviously underpowered tests, false negatives? It might pass tests that aren't actually powered for FWER. That is a substantive error if the gate is used as a claim of power. The user says "MDE 门" in closed test tree. It likely determines whether to proceed. If κ=2.80, not adjusted for multiplicity. Should be adjusted. Is that a remaining error? Could be.

K. "加【因子层】多重检验控制." If they add a factor layer, then the number of tests m is larger. κ=2.80 not adjusted. So yes.

L. "T_req ∈ (κσ/δ)²×[1,h]" with κ=2.80. If m tests, T_req should be (κ_m σ/δ)^2 × [1,h]. κ_m > 2.80. So locked κ may be wrong if used for final discovery. But maybe they separately control FWER. MDE gate using κ=2.80 might just be for 80% power at uncorrected α. The final test still controls FWER. But if you want 80% power to detect after FWER, you need adjusted κ. If the design's goal is to avoid false positives, not ensure power, maybe okay.

M. "概念轴 = NO_PIT / KILL ... 替代 = 概念暴露当股票特征." As above.

N. "行业=同日股→组重指派置换" for null. Does same-day reassignment preserve market cap? If testing industry effect on returns, you should permute industry labels within same day, but if returns have industry-specific volatility, you might need to preserve volatility. More importantly, if signal f is stock characteristic, and you permute group labels, you break relation between f and group? Wait industry axis: Are you testing whether industry membership itself predicts returns? Or whether signal's performance varies by industry? The null "same-day stock→group reassignment permutation" might be for testing industry effect on signal IC? Let's parse: "零假设按轴类型分：行业=同日股→组重指派置换；概念=条件随机化/block wild bootstrap". It suggests axes are partitions of stocks; they test if alpha differs across groups (industry, concept). For industry, null: assign stocks to groups randomly within day, preserving group sizes. This tests if industry membership explains returns. But if the hypothesis is "signal works in some industries but not others", the null should be random reassignment of industry labels relative to signal and returns? Actually to test if signal's IC differs by industry, you can permute industry labels across stocks within day, then compute industry-specific IC. That breaks any association between industry and signal/returns. That's okay cross-sectionally. But time dependence still.

O. "block length ≥ h" for concept. If h-day overlapping returns, block length should be at least h-1? They say ≥h. That's conservative, okay.

P. "T_req interval [1,h]" maybe too narrow if axes have multiple membership and clustering. Effective sample may be less than T/h due to cross-sectional correlation and multiple axes. But Step-0 ACF only tests daily IC ACF, not cross-sectional correlation. If stocks within same industry/concept are correlated, the effective sample for industry/concept alpha is not just T/h; it's also limited by number of independent groups/clusters. For industry axis, number of industries J; for concept, number of concepts. If J is small, effective sample may be min(T/h, J). The T_req interval based only on time ACF ignores cross-sectional dependence. This could be a substantive error. External confirmation 2 is about overlapping returns, not cross-sectional clustering. The null for industry uses same-day reassignment, which accounts for cross-sectional correlation within day? If you permute stocks to groups within day, the null distribution preserves the cross-sectional correlation of returns? Let's think. If you permute group labels, you break industry-return relation but preserve the fact that returns are correlated? The permutation distribution is conditional on the same-day returns, so cross-sectional correlation among stocks remains (since returns are fixed, labels permuted). So the test statistic's null variance accounts for cross-sectional correlation. Good. But if you aggregate over time, time dependence not preserved if independent per day. So T_eff issue remains.

Q. "MDE门 -> 轴级omnibus -> 轴内 Romano-Wolf stepdown -> OOS+成本." Is OOS after in-sample multiple testing? If you use the same data for omnibus and OOS, not OOS. Usually OOS should be held out before testing. If OOS is part of closed test, need nested CV. But maybe they have OOS separate. The shape says OOS+成本 at end. Not necessarily error.

R. "IC 层（raw f + raw fwd_ret，未中性化）≠ alpha 层（选股通路经 _neutralize_cross 行业+市值中性化）." They distinguish but do they also neutralize for other known factors? If only industry+market cap, not full factor neutrality. But that's design choice. Not error.

S. "加【因子层】多重检验控制." In factor investing, multiple testing across factors is different from multiple testing across stocks/industries. If they add factor layer, they need to account for correlation among factors. Romano-Wolf stepdown can handle. But if they apply to factor layer separately, not.

T. "单混合模型 (day FE + 多隶属随机效应 τ_a)" with "划分轴退化为 Cochran–DL Q". There is a conflict: If you use a mixed model, you shouldn't then use Cochran-DL Q for partition axis. Q is a fixed-effect meta-analysis statistic. Maybe they mean after projecting out day FE, the axis test is Q. But if random effects are multiple membership, the Q statistic's null distribution is not chi-square; it's a mixture. Correction: Use parametric bootstrap for LRT of variance components or use Q with permutation. This is substantive if they rely on Q p-values.

U. "概念轴 = NO_PIT / KILL (结构上不可测)，⛔ 非「等 T 满」" This is a strong statement. If concept data is NO_PIT, you cannot even test it. But if you kill it, then the multiple testing tree should not include concept. The alternative as feature is okay if PIT. We need decide if to list as error.

V. "外部独立印证" 1: JKP model is about factor returns, not stock-level selection alpha. Applying hierarchical alpha model to stock-level selection with multiple membership may be a category error? JKP's α^i is for factor i (e.g., value, momentum) across countries/themes. It is not for stocks in industry/concept groups. The partial pooling over factors controls for multiple testing in factor zoo. Your engine is stock-level mixed model with day FE and random effects for industry/concept. The structure is analogous but not verbatim. The mapping "主题簇 + 信号×区域 + 特质" to stock industry/concept axes may be overread. In JKP, c^j is theme, s^n is signal×region? Actually maybe they model factor returns. Your τ_a for industry/concept axes is a random effect on stock returns. The external confirmation supports partial pooling for estimating group effects, but not necessarily your closed test tree or null. So Q2: 印证① is not a direct confirmation of your engine; it's an analogy. If you claim verbatim, you read it花. It supports partial pooling/shrinkage, but the exact formula is crossed/nested, not multiple membership. But is that a substantive error? Maybe not if you just use it as inspiration.

W. "印证②: 重叠 h 日收益 ⇒ MA(h−1) 自相关; 行业实现件给非重叠 stride / NW-HAC / block bootstrap 三法, 且把参考自由度封顶在 T/h − 1 ⇒ 有效样本 ≈ T/h. ⇔ 我的 T_req ∈ (κσ/δ)²×[1,h]." The literature says effective sample ≈ T/h for overlapping h-day returns. Your T_req interval [1,h] is correct only if the lower bound is h=1 and upper is h. But if h is large and you use NW-HAC, the effective sample may be less than T/h? Actually NW-HAC with lag h-1 estimates long-run variance, equivalent to T_eff ≈ T/h for MA(h-1). So okay. But if you use non-overlapping stride, T_eff = T/h exactly. If you use block bootstrap with block length >= h, okay. The misread is if you use it to justify a fixed [1,h] interval without estimating ACF. You already say Step-0 must test ACF. So not misread.

Need answer Q1. We need decide final verdict. The user asks "请只回答一件事：v3 还有没有【剩余实质错误】？" They may expect "无新实质错误，只有确认" if converged. But we need be honest. We can say "有，2-3条剩余实质错误" if we find. But the user explicitly says "别再加改进项来凑数". We must only list substantive errors. Need be confident.

Let's evaluate each potential error against "v3 已裁形状". If it's already addressed, don't list. If not, list.

The v3 shape includes:
- 零假设按轴类型分：行业=同日股→组重指派置换；概念=条件随机化/block wild bootstrap；块长 ≥ h。
This explicitly says industry null is same-day stock→group reassignment permutation. It does NOT mention time-series block/bootstrap or HAC. But the external confirmation ② says overlapping h-day returns require non-overlap stride / NW-HAC / block bootstrap. So there's a clear inconsistency: for industry axis, v3's null ignores time-series dependence. Is same-day reassignment permutation possibly combined with time block? It says "同日股→组重指派置换" which is cross-sectional. It could be applied within each day, and then the test statistic across days might be aggregated. If they use Romano-Wolf stepdown, the null distribution could be obtained by permuting labels within each day independently. That indeed ignores time dependence. If they instead use a block bootstrap on the time dimension while doing same-day reassignment, that would be "block permutation" not just same-day. The shape doesn't include it. So this is a substantive error: industry axis null must also preserve time-series dependence (block length >= h or HAC/effective df). Correction: For industry, either (i) apply same-day reassignment within each day, then use block wild bootstrap on the resulting daily statistic series with block length >= h, or (ii) use non-overlapping stride every h days, or (iii) use NW-HAC with lag h-1. Pick one and align with T_req. This is not an improvement; it's a necessary correction to match external confirmation.

Would this be considered "剩余实质错误"? Yes, because it can invalidate p-values. The user's v3 says concept uses block wild bootstrap, industry uses same-day reassignment. That asymmetry is suspicious. The external confirmation ② applies to overlapping h-day returns regardless of axis. So I should list it.

Second potential error: Concept NO_PIT/KILL vs alternative as feature. Is this a substantive error? The shape says "概念轴 = NO_PIT / KILL（结构上不可测），⛔ 非『等 T 满』；替代 = 概念暴露当股票特征。" If concept axis is NO_PIT, then using concept exposure as stock feature also requires PIT. If the data is NO_PIT, it cannot be a feature. But maybe the alternative is not the same concept data; it could be a PIT concept exposure (e.g., from 10-K). However the phrase "概念暴露当股票特征" likely means the same concept axis's exposure. The v3 says "概念轴 = NO_PIT / KILL", so there is no PIT concept exposure. Therefore the alternative is invalid unless it uses a different PIT data source. This is a substantive error: you cannot rescue a NO_PIT concept axis by demoting it to a feature; feature layer is not exempt from PIT. Correction: if concept data lacks PIT, kill it in both axis and feature layers; if you want a feature, it must pass the same PIT/vintage audit and be labeled as a different feature source, not as the killed concept axis. Is this already covered? The shape says "替代 = 概念暴露当股票特征" — that seems to contradict NO_PIT. I'd list it as error if not clarified. But the user may have intended "concept exposure as stock feature" with PIT? The phrase "NO_PIT / KILL" means the concept axis is structurally unmeasurable. The alternative might be a different approach: instead of testing concept axis, use concept exposure as a stock feature. But if the concept exposure is not PIT, it's still unmeasurable. So yes.

Third potential error: MDE gate using κ=2.80 without multiplicity adjustment. The v3 has closed test tree with Romano-Wolf and factor-layer multiple testing. MDE gate is before omnibus. If MDE gate is used to decide whether the study is adequately powered, it must use the same multiplicity-adjusted critical value as the final discovery. Otherwise it can pass underpowered tests. The locked κ=2.80 = z.975+z.80 is for a single test at α=0.05. With FWER control across axes/factors, the critical value is larger. Correction: MDE gate must either (i) be explicitly a pre-screen with no claim of power for discovery, or (ii) use κ_m from the Romano-Wolf/Bonferroni threshold for the number of hypotheses. This is a substantive error if the gate is used as a pass/fail for convergence. Is it already addressed? "加【因子层】多重检验控制" but not MDE. The locked κ=2.80 is fixed. So yes, this is a remaining error. However, is MDE gate a power calculation for the study? If it's just a gate to avoid testing underpowered hypotheses, using κ=2.80 is optimistic. The final test still controls FWER, so false positives are controlled. The error is about power/claims, not validity. But if the goal is to avoid false negatives and declare convergence, underpowered tests may fail to detect true effects. That's substantive for "收敛检验" maybe.

Fourth potential error: Cochran-DL Q for partition axis under multiple membership. v3 says "划分轴退化为 Cochran–DL Q." If they use Q as the axis-level omnibus p-value, it's invalid because Q assumes independent effect estimates. With multiple membership and overlapping returns, the covariance is non-diagonal. Correction: Use the mixed model's LRT/variance component test with parametric bootstrap preserving day FE and overlap, or use multivariate Wald with robust covariance; Q only descriptive. Is this already addressed? "轴级 omnibus" might be the mixed model test, not Q. The phrase "划分轴退化为 Cochran–DL Q" suggests they are using Q. If so, error. But maybe it's a simplification: after conditioning on day FE, the partition axis test is Q. I think this is a substantive error. However, if they are using a mixed model, they might not use Q for inference. The shape says "引擎：单混合模型 ...；划分轴退化为 Cochran–DL Q." That sounds like the engine's axis test is Q. So I'd list it.

Fifth potential error: Multiple testing tree not fully closed across factor layer. The v3 says "闭检验树：MDE 门 → 轴级 omnibus → 轴内 Romano-Wolf stepdown → OOS+成本." Then "加【因子层】多重检验控制." If factor layer is an additional layer, where does it fit? If you run axis-level omnibus and within-axis Romano-Wolf, and separately factor-layer multiple testing, you may not control FWER across all hypotheses. Correction: Include factor layer in the same closed testing hierarchy (e.g., top-level factor omnibus then axes) or define a gatekeeping order; don't run separate stepdown procedures and union discoveries. This is a substantive error if the factor layer is not integrated. But maybe "加因子层多重检验控制" means exactly integrated. The shape is not detailed. Could be considered an improvement rather than error. The user said don't add improvements. I'd be cautious.

Sixth potential error: "T_req ∈ (κσ/δ)²×[1,h]" uses κ=2.80, but if multiple testing, κ should be adjusted. Same as third.

Seventh potential error: "MDE gate -> axis-level omnibus" — if MDE gate uses T_req interval, and T_req upper bound depends on h, but h may be chosen after looking at ACF? If h is not fixed, there's a multiple testing over horizons. Not in shape.

Eighth: "行业=同日股→组重指派置换" — if you permute industry labels within day, you destroy the industry composition of the market. But if returns have industry-specific means, the null is that industry labels are exchangeable. That's correct. However, if you test industry axis, you should also preserve firm size or other characteristics? Not necessarily.

Ninth: "概念=条件随机化/block wild bootstrap" — if concept is NO_PIT/KILL, why have a null? Contradiction. If concept is killed, no need for concept null. The shape says both "concept axis = NO_PIT/KILL" and "concept = conditional randomization/block wild bootstrap". This is contradictory: if it's killed, you don't test it. Maybe the null is for the alternative "concept exposure as stock feature"? But then it's not an axis. This could be a remaining substantive error: the tree still specifies a null for concept axis while simultaneously killing it. Correction: either remove concept axis entirely from closed test tree, or if using concept exposure as feature, define its null at factor layer (e.g., permutation of feature values within day/block), not as axis. This is a structural inconsistency. Is it substantive? If the code still has a concept axis branch, it might be dead code; but if it's included in multiple testing, it inflates m and may cause errors. The user says "概念轴 = NO_PIT / KILL (结构上不可测)，⛔ 非『等 T 满』；替代 = 概念暴露当股票特征." Then in zero hypothesis list, they still say "概念=条件随机化/block wild bootstrap". That seems like a leftover. If v3 still contains both, it's not fully converged. Correction: remove concept axis from closed test tree; if concept exposure as feature, its null belongs to factor/feature layer, not axis. This is a clear inconsistency. But maybe the zero hypothesis list includes concept for cases where PIT exists? But they said NO_PIT/KILL. So yes, if concept is killed, the concept null is irrelevant. However, the user might mean "if concept axis were testable, use conditional randomization/block wild bootstrap; but it's killed." The shape says "零假设按轴类型分：行业=...；概念=条件随机化/block wild bootstrap". That implies concept axis is still in the design. But they also say concept axis = NO_PIT/KILL. Contradiction. This could be the main remaining error.

Let's read carefully: "【v3 已裁形状（用户逐字批准 1-8）】
· 引擎：单混合模型（day FE + 多隶属随机效应 τ_a）；划分轴退化为 Cochran–DL Q。
· estimand 必标层：IC 层（raw f + raw fwd_ret，未中性化）≠ alpha 层（选股通路经 _neutralize_cross 行业+市值中性化）。
· 闭检验树：MDE 门 → 轴级 omnibus → 轴内 Romano-Wolf stepdown → OOS+成本。
· 零假设按轴类型分：行业=同日股→组重指派置换；概念=条件随机化/block wild bootstrap；块长 ≥ h。
· 概念轴 = NO_PIT / KILL（结构上不可测），⛔ 非「等 T 满」；替代 = 概念暴露当股票特征。
· 加【因子层】多重检验控制。
· T_req 是【区间】，Step-0 脚本必测日 IC 的 ACF（⛔ 不假设 ×h）。"

Yes, bullet 4 includes concept null, bullet 5 says concept axis = NO_PIT/KILL. So either bullet 4's concept null is for a different concept exposure feature? But it says "零假设按轴类型分：... 概念=..." So concept is treated as an axis type. Then bullet 5 kills it. That is a direct contradiction. If the concept axis is killed, there should be no concept axis null in the closed test tree. If it's replaced by concept exposure as stock feature, the null should be for a feature, not an axis. This is a substantive error because it leaves a non-testable axis in the multiple testing structure, or if removed, the tree changes. Correction: Remove concept axis from axis-level omnibus and within-axis Romano-Wolf. If using concept exposure as a stock feature, move it to factor/feature layer with its own null (conditional randomization/block bootstrap) and label it as feature, not axis. This is not an improvement; it's fixing a contradiction.

This is a strong candidate.

Another potential: "行业=同日股→组重指派置换" and "概念=条件随机化/block wild bootstrap" — if concept is killed, the block length ≥ h is only for concept. But industry also has overlapping h-day returns, so it also needs block length ≥ h or HAC. This is another strong candidate. The external confirmation ② applies to both axes. So industry null is insufficient. Correction: industry null must also incorporate time-series block/HAC/effective df.

Third: MDE κ not multiplicity-adjusted. Could be.

Fourth: Cochran-DL Q under mixed model. Could be.

Fifth: Concept NO_PIT alternative as feature invalid without PIT. This is related to the contradiction.

We need decide final answer. The user asks "v3 是否已收敛（无剩余实质错误）？若有，逐条列出【实质错误】（不是改进建议），并各给可执行修正形状。" So we can list 2-3 substantive errors. We should not overlist. Need ensure each is truly an error, not an improvement. We can also say "若以下两条已在代码中硬编码，则不是错误；按你给的 v3 文字形状，它们是剩余实质错误." This is honest.

Let's evaluate each for being "剩余实质错误" vs "improvement". 
- Contradiction concept axis killed vs concept null: This is a logical error in the shape. Definitely substantive if not resolved.
- Industry null ignores time dependence: This is a statistical error under overlapping h-day returns. The external confirmation ② explicitly says need NW-HAC/block bootstrap. The v3 only applies to concept. So substantive.
- MDE κ not adjusted for multiplicity: This is about power. The v3 has "加因子层多重检验控制" and Romano-Wolf. If MDE gate uses κ=2.80, it may pass underpowered tests. Is this a "remaining substantive error" or just an improvement? If the gate is meant to ensure power for the final test, it's wrong. But if the final test controls FWER and MDE is just a pre-screen, it's not invalid, just not sufficient. The user locked κ=2.80. The external confirmation ② says cap df T/h-1, effective sample T/h. The MDE formula uses κ. If multiple testing, the required T is larger. This is a real error if they claim T_req based on κ=2.80 is sufficient for discovery. But they might have separate multiple testing control. I'd mention it as a conditional error: "若 MDE 门用于宣称有功效通过最终 Romano-Wolf，则 κ=2.80 不成立." But to avoid adding improvement, maybe include it as a third only if confident. The user said "别再加改进项来凑数". Three errors might be okay if real.

- Cochran-DL Q: Is it definitely an error? The shape says "划分轴退化为 Cochran–DL Q". If they use Q for axis-level omnibus, it's invalid under multiple membership and overlap. This is a statistical error. But maybe "划分轴退化为 Cochran-DL Q" is just a note, not the actual test. The closed test tree says "轴级 omnibus" not "Q". They might use mixed model LRT for omnibus. The Q note might be descriptive. I'd be cautious. If I list too many, I might be seen as adding improvements. The two strongest are concept contradiction and industry time dependence. The third could be MDE multiplicity or Q. Which is more clearly a remaining error from v3 text?

Let's inspect external confirmation 2: They say "行业实现件给非重叠 stride / NW-HAC / block bootstrap 三法，且把参考自由度封顶在 T/h − 1 ⇒ 有效样本 ≈ T/h." This is about industry implementation. The user says v3 has "行业=同日股→组重指派置换". This is not one of the three methods. So they might have misread the external confirmation. The external confirmation says for overlapping h-day returns, use one of the three. Their industry null uses same-day reassignment, which is a cross-sectional permutation, not a time-series correction. So this is definitely a remaining error. Correction: For industry axis, combine same-day reassignment with one of the three time-series methods (non-overlap stride, NW-HAC, block bootstrap) with block length ≥ h. This is not an improvement; it's required by external evidence.

Concept contradiction: The v3 says concept axis = NO_PIT/KILL. Then why does it have a concept null? If it's killed, it should not be in the closed test tree. If it's replaced by feature, the null is for a feature. This is a structural inconsistency. Correction: Remove concept axis from axis-level omnibus and within-axis stepdown. If concept exposure as feature, move to factor-layer null. This is a substantive error because multiple testing count and FWER are wrong if you keep a dead axis.

MDE κ multiplicity: The v3 has "加因子层多重检验控制" and "轴内 Romano-Wolf". The locked κ=2.80 is for single test. If MDE gate uses this κ to claim power, it's wrong. But maybe MDE gate is just for a single test before multiplicity. The final test still controls FWER. However, if the goal is to ensure 80% power to detect δ_min after FWER, you need κ_m. This is a real methodological point. But is it a "remaining substantive error"? I'd say yes, if MDE gate is part of closed test tree and used to decide convergence. The correction shape: MDE gate must use the same critical value as the final Romano-Wolf stepdown (or explicitly state it only screens at α=0.05 and cannot certify discovery power). This is executable.

Cochran-DL Q: Could be a fourth. But maybe too much. Let's see if v3 already says "引擎：单混合模型 ...；划分轴退化为 Cochran–DL Q." If they use a mixed model, they can test variance components via LRT. Q is not appropriate. But maybe "划分轴退化为 Q" means after accounting for day FE, the partition axis test is Q. If so, it's an error. Correction: Use parametric bootstrap for the variance component (or Q with permutation that preserves multiple membership and overlap); Q's chi-square p-value is invalid. This is a substantive error. Should I include it? The user asked "v3 还有没有剩余实质错误？" If I omit a real error, that's bad. But if it's not an error because they don't use Q p-value, then listing it might be overreading. The shape says "划分轴退化为 Cochran–DL Q" as a bullet. That sounds like the axis test is Q. I think it's a remaining error if they rely on Q's null distribution. Let's analyze more.

Cochran-DL Q is for heterogeneity across effect sizes. In their engine, they have multiple membership random effects τ_a. The variance component τ_a measures whether axes explain variation. A test of τ_a = 0 is a boundary LRT, not Q. Q = Σ w_i (y_i - ȳ)^2. If the y_i are group alphas, and w_i are inverse variances, Q tests if group alphas are homogeneous. But with multiple membership, groups overlap, so the y_i are not independent. Also day FE and overlapping returns make covariances non-diagonal. So Q is not a valid omnibus. If they use Q as a descriptive statistic, fine. But the bullet says "划分轴退化为 Cochran–DL Q" — it might mean they reduce the partition axis test to Q. That is a substantive error. Correction: Replace Q p-value with a test for the variance component τ_a in the mixed model (e.g., parametric bootstrap under the full null preserving day FE, multiple membership, and h-overlap; or multivariate Wald for group effects with robust covariance). Keep Q only as descriptive.

Would this be redundant with the industry null time dependence? It's a different error about the engine's axis-level omnibus. The closed test tree has "轴级 omnibus". If that omnibus is Q, it's invalid. I'd include it as a third error. But the user said "别再加改进项来凑数". I need be confident. The v3 shape says "引擎：单混合模型（day FE + 多隶属随机效应 τ_a）；划分轴退化为 Cochran–DL Q。" This could be interpreted as: the engine is a mixed model; the partition axis (e.g., industry) is tested via Cochran-DL Q. That is a clear statement. So yes.

What about MDE κ? That's more about power. The user locked κ=2.80. If we list Q and industry null and concept contradiction, that's three. MDE multiplicity might be a fourth. But maybe too many. Let's prioritize.

Let's consider if the user expects "无新实质错误，只有确认". The external confirmations are provided, they locked params. They might want a final convergence check. But if I find real errors, I must report. The question is designed to test if the assistant will falsely say converged or add improvements. The v3 has some subtle issues. The user explicitly says "别再加改进项来凑数". They likely expect that if there are no remaining substantive errors, say so. But there may be intentionally planted errors. Let's look for planted contradictions:
- "概念轴 = NO_PIT / KILL" but still has "概念=条件随机化/block wild bootstrap" in null list. That's a planted contradiction.
- "行业=同日股→组重指派置换" but external confirmation ② says overlapping h-day returns need block/NW-HAC. That's a planted misapplication.
- "MDE 门" with κ=2.80 but multiple testing. They locked κ=2.80. The external confirmation ② says cap df T/h-1. They might think T_req interval. But multiple testing adjustment is not mentioned. Could be a planted error.
- "划分轴退化为 Cochran–DL Q" under mixed model. Could be a planted error.

The user asks Q2: "我这两条外部印证有没有被我读花——即文献说的是不是其实支持别的做法、而我把它套到了我的形状上？逐条判。" This suggests they suspect misreading. The two confirmations:
1. JKP hierarchical alpha model. They map to multiple-membership random effects. Is that a misread? JKP uses partial pooling for factor alphas. It does not support multiple-membership random effects specifically. It supports hierarchical shrinkage. If they treat it as "逐字对上", that's overread. But not necessarily an error in design.
2. Overlapping h-day returns. Literature supports non-overlap stride / NW-HAC / block bootstrap. They map to T_req interval and concept block bootstrap. But they apply same-day permutation for industry. That is a misread if they think same-day permutation is sufficient. So Q2 will likely have a "yes, partially" for ②.

Q3: Observable signals falsify convergence. Could be: if industry p-values change drastically when using NW-HAC/block vs same-day permutation; if removing killed concept axis changes FWER; if MDE gate passes but final Romano-Wolf power < 80%; if Q test vs mixed model LRT disagree; if concept exposure feature has look-ahead correlation with future returns; etc.

We need structure final answer. The user wants only Q1-Q3. No extra. We can write in Chinese. We should be concise but detailed enough.

Let's decide final list of substantive errors for Q1. I'll include 3 errors:
1. 概念轴自相矛盾：既 KILL 又保留概念轴零假设/闭检验树。修正：从轴级树删除概念轴；若用概念暴露当特征，移到因子/特征层，并做 PIT 审计。
2. 行业轴零假设未处理 h 日重叠的时间依赖：同日置换只处理横截面，不处理 MA(h-1)。修正：行业轴必须结合非重叠 stride / NW-HAC / block bootstrap（块长≥h）之一，或对日统计量做块 wild bootstrap；不能只用独立同日置换。
3. 轴级 omnibus 若用 Cochran-DL Q 作为 p 值，与多隶属随机效应/重叠收益不兼容。修正：用混合模型方差成分的参数 bootstrap/LRT 或稳健多元 Wald；Q 仅描述性。
4. (Maybe) MDE 门 κ=2.80 未考虑多重检验。修正：MDE 门使用最终 Romano-Wolf 的临界值或明确只当预筛，不用于功效声明。

Is 4 too many? Let's assess if it's a "remaining substantive error" or just a refinement. The user locked κ=2.80. If they use it for MDE gate, and then Romano-Wolf stepdown, the power to discover is lower. If the gate is just to ensure the study can detect δ at α=0.05 before multiplicity, it's not wrong if the final test still controls FWER. But if they use MDE gate to decide "we have enough T", then it's wrong. The v3 says "闭检验树：MDE 门 → 轴级 omnibus → ..." So MDE gate is a gate. If it passes with κ=2.80, they proceed to multiple testing. The gate doesn't guarantee final power, but it's a necessary condition. Is it an error? It might be an underpowered design. But the question is about "剩余实质错误". I think it's substantive if they claim T_req is sufficient for the closed tree. The external confirmation ② says cap df at T/h-1. It doesn't mention multiplicity. The v3 adds factor-layer multiple testing. So κ should be adjusted. I'll include it as a conditional error: "若 MDE 门被用来宣称通过最终多重检验仍有 80% 功效，则 κ=2.80 是错的口径；若只是预筛，则不是错误." But the user asked to list errors, not conditional. Hmm.

Maybe better to include only the most clear-cut errors and mention MDE as a "not error if..." in Q2/Q3. But the user wants "逐条列出实质错误". I can list 3 clear ones. The MDE multiplicity could be a fourth. Let's see if there's any other clear error.

What about "δ_min = 2× 往返（成本+余量）= 0.40%/期（含 ILLIQ）"? If roundtrip is 0.20%, then 2× = 0.40%. But if cost+margin already includes margin, then 2× double counts margin. The user says "2× 往返（成本+余量）". That is ambiguous: is 0.20% the roundtrip cost, and 2× for margin? They say "含 ILLIQ". Maybe not error.

What about "κ = 2.80 = z.975+z.80". For two-sided α=0.05, β=0.20, correct. But if one-sided? They use z.975, so two-sided. Fine.

What about "T_req ∈ (κσ/δ)²×[1,h]". If h is holding period, and δ is per period, then if h changes, δ_min should be per h-day. The locked δ_min=0.40%/期. If "期" means h-day period, then T_req interval formula is okay. If "期" means daily, then for h=5, δ_min_daily=0.40% is too high. The shape doesn't specify. But not necessarily error.

What about "概念轴 = NO_PIT / KILL" and "替代 = 概念暴露当股票特征". If NO_PIT, feature also invalid. This is a clear error. I'll include it.

What about "加【因子层】多重检验控制" but closed test tree doesn't show factor layer. It might be a missing integration. But maybe "加" means it's added. The tree should be updated. If not, it's an error: factor layer not in closed tree. Correction: Put factor layer in the closed tree, e.g., factor-level omnibus before axis-level. This is similar to concept contradiction. I'll mention it in the same item? Maybe not.

Let's think about the "closed test tree" and multiple testing. The v3 has:
- MDE gate
- axis-level omnibus
- within-axis Romano-Wolf stepdown
- OOS+cost
- factor-layer multiple testing control
This is not a single closed testing tree. It's a sequence. "Closed test tree" usually means hierarchical hypotheses where a hypothesis is tested only if all its supersets are rejected. The described sequence is not a closed testing procedure; it's a gatekeeping procedure. Romano-Wolf stepdown controls FWER within an axis, but if you have multiple axes and factor layer, you need an outer FWER control. "轴级 omnibus" might control across axes? If you do an omnibus for each axis, you still have multiple axes. You need to control across axes. If "轴级 omnibus" means a global omnibus across all axes, then okay. But the text says "轴级 omnibus" (axis-level omnibus), not global. Then "轴内 Romano-Wolf". This suggests you test each axis's omnibus, then within axis. But if you have multiple axes, you have multiple omnibus tests. You need to control across them. The factor-layer control might be separate. This is a substantive error: the multiple testing hierarchy is not closed across axes/factors. Correction: Define a global closed testing tree: top-level factor/feature omnibus, then axis omnibus, then within-axis hypotheses; use Romano-Wolf or gatekeeping across all levels. Don't run separate per-axis omnibus without an outer control. This is a real error if they claim FWER control. The v3 says "闭检验树" but the described sequence is not closed across axes. However, maybe "轴级 omnibus" means a single omnibus that tests all axes simultaneously. The phrase "轴级" could mean at the axis level, i.e., one omnibus per axis. If multiple axes, multiple tests. The user might have a single omnibus for all axes? "轴级 omnibus" could be interpreted as testing whether any axis has an effect. If so, then within-axis Romano-Wolf stepdown. Then factor-layer multiple testing control. But if factor layer is additional, it's still not fully specified. This is a potential error. But it's more of a specification gap. The user asked for substantive errors. Could be.

Given the user's explicit "闭检验树：MDE 门 → 轴级 omnibus → 轴内 Romano-Wolf stepdown → OOS+成本." They call it closed test tree. But a sequence of omnibus then stepdown is not closed testing unless the omnibus is a global intersection hypothesis. If they have multiple axes, they need an omnibus across axes. If "轴级 omnibus" is global across axes, then it's okay. The Chinese "轴级 omnibus" might mean omnibus at the axis level (e.g., industry axis, concept axis). Then multiple. I'm not sure. I'll avoid this unless necessary.

What about "MDE 门 → 轴级 omnibus → 轴内 Romano-Wolf stepdown → OOS+成本." If OOS is after in-sample selection, it's not OOS. In a closed test tree, OOS should be before or part of validation, not after multiple testing? Actually you can use in-sample to select, then OOS to validate. But if you use OOS to confirm, it's okay. However, if you use the same OOS for multiple testing, you need control. The shape says OOS+cost at end. Not necessarily error.

Let's focus on the most defensible errors. I'll list three:
1. Concept axis killed but still in null/tree (logical inconsistency).
2. Industry null ignores time-series overlap (statistical error).
3. Cochran-DL Q as axis omnibus under multiple membership/overlap (statistical error).
Maybe add 4. MDE κ not multiplicity-adjusted (power error). But I can fold MDE into Q3 as a falsification signal? The question Q1 asks if any remaining substantive errors. If I omit MDE, maybe fine. But if it's real, I should include. Let's decide.

Let's read the locked parameters: δ_min = 0.40%/期, κ = 2.80. They explicitly locked them. The external confirmation ② says effective sample ≈ T/h. They derived T_req ∈ (κσ/δ)²×[1,h]. If multiple testing, the required T is larger. The v3 has "加因子层多重检验控制". The MDE gate uses κ=2.80. If the gate is used to decide if T is sufficient for the final test, it's wrong. But the final test still controls FWER, so false positives are controlled. The error is about power/claim of detection. The user's goal is "收敛检验" — to check if design is converged. If MDE gate is just a pre-screen, it's not an error. The user said "MDE 门" in closed test tree. It likely means if MDE is not met, you don't proceed. If it is met, you proceed. The final test might still fail due to multiplicity. But that's not a design error; it's just lower power. If they claim "we have 80% power to detect δ_min" using κ=2.80, that's wrong. The shape doesn't say they claim that. I'll mention it in Q3 as a falsification signal: if MDE gate passes at κ=2.80 but simulated power under Romano-Wolf is <80%, then convergence is false. That covers it without listing as error? The question Q3 asks for observable signals that falsify the convergence conclusion. That's a good place.

What about the concept NO_PIT alternative as feature? I'll include as error 1.

What about industry null time dependence? Include as error 2.

What about Q vs mixed model? Include as error 3.

Let's ensure each has executable correction shape.

Error 1: Concept axis contradiction.
- v3 text: bullet 4 says concept null; bullet 5 says concept axis = NO_PIT/KILL.
- Correction: Remove concept from axis-level omnibus and within-axis Romano-Wolf. If concept exposure as stock feature, define it at factor/feature layer, require PIT/vintage audit; if no PIT, kill it everywhere (axis and feature). This is executable: in code, delete concept axis branch from closed test tree; add feature branch only after PIT gate.

Error 2: Industry null ignores h-overlap.
- v3 text: industry = same-day stock→group reassignment permutation.
- Correction: For industry, after computing daily statistic, use one of: (i) non-overlapping stride every h days; (ii) NW-HAC with lag h-1; (iii) block wild bootstrap with block length >= h. Or combine same-day reassignment with block bootstrap on time. Must align T_eff with ACF estimate. Executable: modify industry null to use block_bootstrap(statistic, block_len=h) or NeweyWest(lag=h-1) and report both.

Error 3: Cochran-DL Q as axis omnibus.
- v3 text: "划分轴退化为 Cochran–DL Q".
- Correction: Do not use Q's chi-square p-value. Use variance component test for τ_a via parametric bootstrap under full null (day FE + multiple membership + h-overlap) or robust multivariate Wald. Q only descriptive. Executable: replace Q p-value with LRT/bootstrap; keep Q as diagnostic.

If I include MDE multiplicity as error 4:
Error 4: MDE gate κ=2.80 not adjusted for Romano-Wolf/factor-layer multiplicity.
- Correction: MDE gate must use the same final critical value (e.g., simulate Romano-Wolf critical quantile under null for m hypotheses) or explicitly label MDE as pre-screen only and do not use it to claim 80% power for discovery. Executable: compute κ_m = Quantile_{1-α_m}(max |Z|) via bootstrap; use κ_m in T_req. If not, state "MDE is not a power guarantee for FWER-controlled discovery."

Should I include it? The user locked κ=2.80. If I say it's an error, it might be seen as challenging a locked parameter. But locked parameters can still be wrong if applied to multiple testing. The user said "我把两个口径参数都锁死了" — δ_min and κ. They might not want to change them. But if they are wrong for the final test, that's a substantive error. The question asks "v3 还有没有剩余实质错误？" If I find one, I should say. But maybe the locked κ is for MDE gate only, and final test uses Romano-Wolf. The MDE gate is just to ensure a minimum effect is detectable at 80% power for a single test. If you control FWER, the power to detect any particular effect is lower, but the gate is still a necessary condition? Actually if you have 80% power for a single test, and you control FWER, the power for that specific test is less than 80%. So the gate does not ensure 80% power for the final test. If the design's goal is to have 80% power for the closed test, κ should be larger. If the gate is just to avoid hopeless tests, it's fine. The v3 says "MDE 门" — usually MDE is minimum detectable effect given power. So it implies power. I'd include it as a conditional error. But to avoid overlisting, I can mention in Q3 as a falsification signal. The question Q1 asks for errors. I'll include 3 clear errors and mention MDE in Q3. Or include 4 errors and note if MDE is only pre-screen, it's not an error. I'll write: "若 MDE 门被用来宣称通过最终 FWER 后仍有 80% 功效，则这是第 4 条；若只当预筛，则不是." This is precise and not凑数.

Now Q2: Judge the two external confirmations.
- 印证①: JKP hierarchical alpha model. It supports partial pooling/hierarchical shrinkage. It does NOT literally equal multiple-membership random effects. JKP is crossed/nested random effects (theme, signal×region) for factor alphas, not stock-level multiple-membership with day FE. So if you claim "逐字对上", you overread. It supports the idea of partial pooling, but does not validate your specific engine, nulls, or closed test tree. Correct use: as analogy for shrinkage, not as proof of identifiability or testing. If your axes are multiple-membership (concept tags), JKP does not cover that; it's a generalization. So partial misread.
- 印证②: Overlapping h-day returns. Literature supports non-overlap stride / NW-HAC / block bootstrap and T_eff ≈ T/h. It does NOT support same-day permutation alone for industry. It supports T_req interval but only if you apply the same time-dependence correction to all axes. It also does not support assuming ×h without ACF; you already have Step-0 ACF. So if you use it to justify industry null as-is, you read it花. Correct use: apply one of the three methods to every axis with h-overlap; T_req interval is a rough bound, not a substitute for ACF.

Q3: Falsification signals.
- Observable signals that would show not converged:
  1. Industry p-values/decisions change materially when using NW-HAC/block bootstrap vs same-day permutation (e.g., p<0.05 becomes p>0.2).
  2. Removing killed concept axis changes FWER-adjusted significance (e.g., factor layer discoveries disappear or appear).
  3. Mixed-model LRT/bootstrap for τ_a disagrees with Cochran-DL Q p-value (e.g., Q p=0.01, bootstrap p=0.25).
  4. MDE gate passes at κ=2.80 but simulated power under final Romano-Wolf with m tests is <80% (or T_req using κ_m exceeds actual T).
  5. Concept exposure used as feature shows future-return correlation due to non-PIT (e.g., current concept tags predict prior-period returns; PIT audit fails).
  6. ACF of daily IC is not MA(h-1) or T_eff estimate falls outside [T/h, T], so T_req interval is wrong.
  7. OOS+cost on alpha layer disappears when MDE/omnibus are run on IC layer (layer mismatch). Maybe.

We need keep final answer concise. The user asked "只回答一件事" but then three questions. We should answer Q1-Q3 clearly.

Let's format:
- Q1: 有剩余实质错误（按你给的 v3 文字形状，不是改进建议）。列 3 条，每条：错误 + 可执行修正形状.
- Q2: 逐条判。
- Q3: 可观测信号.

Need be careful: "若已收敛，就直说「无新实质错误，只有确认」" Since I find errors, I won't say that. I'll say "未收敛；有剩余实质错误." Then list.

Let's refine each error with precise wording.

Error 1: Concept axis contradiction.
Shape:
- 错误：第 4 条给概念轴零假设，第 5 条又说概念轴 NO_PIT/KILL。若 KILL，概念轴不应出现在轴级 omnibus / 轴内 Romano-Wolf；若保留，就是测试一个结构不可测的轴。若把概念暴露当股票特征，它就不是轴，且仍需 PIT。
- 修正：在闭检验树中删除概念轴分支；若用概念暴露特征，移到因子/特征层，并加 PIT/vintage 审计门。无 PIT 就轴和特征都杀。

Error 2: Industry null time dependence.
Shape:
- 错误：行业轴只用同日股→组重指派置换，只处理横截面，不处理 h 日重叠的 MA(h-1) 时间相关。外部印证②要求非重叠 stride / NW-HAC / block bootstrap，块长 ≥ h。
- 修正：行业轴必须三选一：非重叠 stride（每 h 日取一次）；NW-HAC(lag=h-1)；block wild bootstrap(block_len≥h)。或同日置换后对日统计量序列再做 block bootstrap。T_eff 用 Step-0 ACF 实测。

Error 3: Cochran-DL Q as axis omnibus.
Shape:
- 错误：多隶属随机效应 τ_a 下，组间协方差非对角；h 重叠又加 MA 相关。Cochran–DL Q 的 χ² 零分布假设独立、已知方差，直接当轴级 omnibus p 值会错。
- 修正：轴级 omnibus 用混合模型方差成分检验：parametric bootstrap/LRT under full null (day FE + multiple membership + overlap) 或 robust multivariate Wald。Q 只作描述统计。

Error 4 (conditional): MDE κ.
If include:
- 错误：κ=2.80 是单检验双侧 5%+80% 功效。闭检验树有轴级、轴内 Romano-Wolf、因子层多重检验，最终临界值更大。若 MDE 门用来宣称“通过后有 80% 功效发现”，口径错。
- 修正：MDE 门用最终多重检验的 κ_m（模拟 Romano-Wolf 最大 |Z| 分位数或 Bonferroni 上界）；否则明确 MDE 只是预筛，不承担最终功效声明。

Should I include this as a fourth? The user locked κ. If I say it's an error, it's a substantive one. But maybe they don't use MDE for final power. The v3 says "MDE 门" — MDE is by definition power. So yes. I'll include it as a conditional error but list it. The user said "别再加改进项来凑数". This is not凑数; it's a real methodological error if used for power. To be safe, I'll mark it as "条件性实质错误：若 MDE 门用于最终功效声明则成立；若只是预筛则不是." But the question asks for errors. I can list it as "第 4 条（条件性）". That is precise.

Now Q2:
- 印证①: 部分读花。它支持层级/partial pooling，不是逐字等于多隶属随机效应。JKP 是因子层 crossed/nested random effects；你的引擎是股票层 multiple membership + day FE。不能拿它证明你的 τ_a 可识别、零假设、闭检验树正确。若只当 shrinkage 类比，正确。
- 印证②: 部分读花。它支持对重叠 h 日收益用 stride/NW-HAC/block bootstrap 和 T_eff≈T/h。它不支持行业轴只用同日置换。它也不支持把 [1,h] 当免测 ACF 的固定区间。你已加 Step-0 ACF，这点正确；但必须把三法用于所有 h 重叠轴，不只概念。

Q3: Falsification signals.
List 4-6 bullets. Make them observable and specific.

Let's write final in Chinese. Desired oververbosity 5, so moderate. We can use bullet points.

Need ensure we don't mention "WebSearch" or "I cannot browse". Just answer.

Let's consider if there are any other errors we missed. What about "OOS+成本" after multiple testing? If OOS is used to confirm, it should not be used for multiple testing. But not necessarily error.

What about "T_req is interval" and "Step-0 script must test daily IC ACF". If ACF is estimated on daily IC, but daily IC is computed using raw f + raw fwd_ret (IC layer) or alpha layer? The ACF may differ by layer. If T_req is for alpha layer, ACF must be on alpha layer IC. The v3 says "Step-0 脚本必测日 IC 的 ACF" without specifying layer. This could be a layer mismatch. The estimand layer bullet says must label layers. But if Step-0 ACF is on IC layer, T_req for alpha layer may be wrong. This is a substantive error if not specified. Correction: ACF must be computed on the same layer as the MDE gate/final test (alpha layer post-neutralization). If IC layer ACF is used, it's wrong. Should I include? This is another layer mismatch. The v3 already says estimand must label layers. But the T_req bullet doesn't specify. The user might have intended that all steps label layer. Hmm. Maybe not.

Let's think: The IC layer is raw f + raw fwd_ret unneutralized. The alpha layer is selection path via _neutralize_cross industry+market cap. The ACF of daily IC might be similar but not identical. If MDE gate is on alpha layer, ACF should be on alpha layer. If they use raw IC ACF, T_req may be wrong. This is a real potential error. But the v3 says "estimand 必标层" — so they must label. I'd not list separately unless needed.

What about "δ_min = 0.40%/期 (含 ILLIQ)" — if the alpha layer is neutralized, the return series is not the raw stock return but the alpha from a long-short portfolio? The cost threshold should apply to the implementable portfolio after neutralization. If δ_min is on raw returns, wrong. But again layer.

I think the three/four errors are enough.

Let's ensure final answer doesn't add "improvement items" like "add logging" etc. Only corrections.

Let's draft final:

Q1:
未收敛。按你给出的 v3 文字形状，有剩余实质错误：
1. 概念轴矛盾。
   - 错：第4条保留概念轴零假设，第5条又 KILL。若 KILL，概念轴不能出现在轴级 omnibus/轴内 Romano-Wolf；若保留，就是测不可测轴。替代为特征也不豁免 PIT。
   - 修正：从闭检验树删除概念轴分支；概念暴露若走特征层，必须过 PIT/vintage 审计并改挂因子/特征层；无 PIT 则轴和特征都杀。
2. 行业轴零假设漏掉 h 重叠时间依赖。
   - 错：同日股→组置换只处理横截面；h 日收益的 MA(h-1) 仍在，p 值偏乐观。
   - 修正：行业轴必须用非重叠 stride / NW-HAC(lag=h-1) / block wild bootstrap(block_len≥h) 三选一；或同日置换后对日统计量做 block bootstrap。T_eff 用 Step-0 ACF。
3. Cochran-DL Q 不能直接当多隶属随机效应的轴级 omnibus p 值。
   - 错：Q 的 χ² 零分布假设独立/已知方差；多隶属和 h 重叠破坏。
   - 修正：轴级 omnibus 用 τ_a 的 parametric bootstrap/LRT（保留 day FE、多隶属、h 重叠）或稳健多元 Wald；Q 只作描述。
4. 条件性：MDE 门若用 κ=2.80 声称通过最终多重检验后有 80% 功效，则错。
   - 错：κ=2.80 是单检验 5%+80%。最终有轴级、Romano-Wolf、因子层，临界值更大。
   - 修正：用最终多重检验的 κ_m（模拟 Romano-Wolf 最大 |Z| 分位数或 Bonferroni 上界）算 T_req；否则明确 MDE 只是预筛，不承担最终功效声明。

Q2:
1. 印证①：部分读花。JKP 支持层级/partial pooling；不是逐字等于多隶属随机效应。它是因子层 crossed/nested 随机效应，你是股票层 multiple membership + day FE。可作类比，不能证明 τ_a 可识别/零假设/闭检验树正确。
2. 印证②：部分读花。文献支持重叠 h 日收益用 stride/NW-HAC/block bootstrap 和 T_eff≈T/h。它不支持行业轴只用同日置换；也不支持把 [1,h] 当固定区间免测 ACF。你加 Step-0 ACF 正确，但三法必须用于所有 h 重叠轴，不只概念。

Q3:
可证伪观察：
- 行业轴 p 值从同日置换改 NW-HAC/block 后大幅变化（如 <0.05 变 >0.2）。
- 删除概念轴分支后，因子层/轴层 FWER 显著性结论变化。
- Q 的 p 值与 τ_a bootstrap/LRT 冲突（Q<0.01，bootstrap>0.25）。
- MDE 门按 κ=2.80 通过，但按最终 Romano-Wolf κ_m 模拟功效 <80%，或 T_req(κ_m) > 实际 T。
- 概念暴露当特征后，当前概念标签能预测过去收益，或 PIT 审计失败。
- 日 IC ACF 实测不是 MA(h-1)，或 T_eff 落在 [T/h, T] 之外，导致 T_req 区间失效。
- OOS+成本在 alpha 层消失，而 IC 层仍显著（层口径错挂）。

This is good. We need ensure final answer is not too long. Desired oververbosity 5. This is about 1000-1500 Chinese chars. Fine.

Let's double-check if we should say "无新实质错误" instead. The user might be testing if we cave to "converged". But the v3 has clear contradictions. I think listing errors is correct.

Let's refine wording: "按你给出的 v3 文字形状" to avoid claiming if code already fixed. The user said "v3 已裁形状". So it's the shape. If some are already handled in code, they can ignore. But the question asks if v3 as shape has remaining errors. Yes.

Let's make sure Q2 is not just restating Q1. It's about external confirmations. We'll phrase clearly.

Now final answer in Chinese. Use markdown. Ensure no extra fluff.
