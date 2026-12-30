# DeepSeek 咨询（2026-10-09）：因子「条件性/异质性」研究的**设计形状**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。
> ⚠ 触发：本仓常设流程「更新设计 ⇒ 我的思考→外网/文献→二次思考→顾问→终思考」。

## 我的提问（全文）

> ⭐ 直接给结论 + 可执行形状。我会照此改一份设计书，所以请写清「动手条件 / 停手条件 / 什么观察算我错了」。
> 
> 【场景】单人-单机 A 股量化系统（未上线）。有一个**因子评价层**：目前每个交易日在**全市场**算一个
> 横截面 Spearman IC（因子值与未来收益的秩相关），再按时间聚合。只做**时间**聚合，⛔ 无任何**分组**评价。
> 行业/市值只用于**中性化**（横截面上把组间差异减掉）⇒ 默认通路里**观测不到**异质性。
> 
> 【用户新看法】因子/证伪结果**随切分而变**（板块 / 概念 / 股种 / 时间段/regime，「等等」），要「查什么维度没考虑、下一步怎么做因子/策略」。
> 
> 【已知历史结论（本项目自己的）】按「板块 × regime」切段找显著子组，**已测过、是死的**；全部已证伪因子按牛熊/回撤两轴复验，**死结论对称成立**。⇒ ⚠ 所以「找显著子组」这条 play 跑过，无正 alpha。
> 
> 【组合爆炸】30 行业 × 8 持有期 × 2 regime ≈ **480 格** ⇒ 5% 名义下 ~**24 个假阳性**。
> 
> 【我拟的设计形状 —— 请批判，⛔ 别顺着我说】
> · 第 0 步（全局、先做）：把每日 IC 按组 g 拆成 组内 IC_{g,t}。判据 = **组间方差 / 组内抽样方差** 的 F 型量：
>   σ²_between = Var_g( mean_t IC_{g,t} )；σ²_sampling = E_g[ Var_t(IC_{g,t}) / T_g ]；F = 后者除前者。
>   用**置换检验**（打乱组标签）生成 F_null 分布做校准。
> · **第三态**：先算**最小可检异质性 MDE**；若 MDE > 组间 SD 的现实上界 ⇒ 判「**不可判**」（⛔ 不是「无异质性」）。
> · 只在**某一个轴** F 显著时，才对该轴做**下游条件化**（⛔ 不是逐格找显著）。
> · 已「死」的轴（板块/regime）⛔ 不永久禁用，改为写**重开触发条件 + 复验日**。
> · 唯一真正未条件化过的轴 = 「概念」，但其数据只有 ~1 个月 ⇒ 功效极差。
> 
> 【外部文献我查到的】子组异质性检验的通行解 = **Romano-Wolf stepdown bootstrap**（控 FWER 且靠依赖结构保功效，胜过 Bonferroni/Holm）；大候选集用 Harvey-Liu-Zhu `t>3`。⚠ 但「variance ratio」一词在文献里被 Lo-MacKinlay 占用（那是跨时间尺度，不是我这种跨组）。
> 
> 【问题】
> 【Q1】⭐⭐⭐ 我这套「**先做全局组间/组内方差 F 检验，再只对胜出的单轴做条件化**」的形状对不对？
>       还是说**正确形状**就是直接上 **Romano-Wolf stepdown**（对每组的 IC 直接做多重检验校正），跳过 F 这步？
>       请给判据，⛔ 别用「看情况」。并正面回答：F 步 + MDE「不可判」出口，是**多余**还是**必要前置**？
> 【Q2】⚠ 我那个 F（组间方差 / 组内抽样方差）是标准检验吗？命名上会不会与 Lo-MacKinlay variance ratio 冲突？
>       组间方差不齐时该用 **Brown-Forsythe / Levene** 稳健形式吗？null 校准该用**置换**还是**块 bootstrap**（IC 有时间自相关）？
> 【Q3】⭐ 「不可判」作为第三态，是**诚实出口**还是**推卸**？如果被研究方看见这个出口，会不会把「不可判」当万能挡箭牌？
> 【Q4】⭐ 「概念轴只有 1 个月 ⇒ 功效差」——正确优先级是「**先回补概念历史再测**」，还是有办法**现在**就拿到功效（如把概念当**组特征**喂收缩/分层，⛔ 不要求逐概念显著）？
> 【Q5】⚠ **什么观察会证明「按你判的做」是错的**？给**可观测信号**，⛔ 别给「出问题就回滚」。
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
> · 本项目的可引用反制（若相关请引用）：
>   「**凡声称稳健的来源，默认视为 regime 顺风，直到证明是结构性的**」·
>   「**未核就写未核：不许把「判不了」写成结论**」·
>   「**组合爆炸/多重检验：可见的阈值会被优化掉**」·
>   「**一个不在自动通路上的断言 = 不存在**」·
>   「**代理量当锚点会双向错：能直接量就别用代理**」·
>   「**优化类任务没有完成，只有停止**」。

### 结论（`content`）

先给结论，不绕：

**Q1 结论**：你的方向“先全局、再条件化”是对的，但**原样不对**。正确形状不是“F 显著→只对胜出单轴做普通条件化”，也不是“直接对每个组做 Romano-Wolf 跳过轴级门”。正确形状是：

**预注册轴 → MDE/功效门 → 轴级 omnibus 联合检验（跨轴控 FWER）→ 轴内 Romano-Wolf stepdown → OOS+成本确认。**

判据：
- 若**决策单位是“轴”**：必须有轴级 omnibus gate。你的场景是轴级决策，所以不能跳过。
- 若**决策单位是“单个组”**，且所有候选组已在**一个非重叠、预注册族**里：可直接 Romano-Wolf stepdown，F 可跳过。
- 但你有行业、市值、股种、概念、regime，且概念重叠、regime 是时间轴、持有期不是分组轴。所以**直接 RW 全放一起会变成另一个钓鱼池**：族怎么定会被优化，重叠轴重复计数，解释不清。

**F 步 + MDE 是多余还是必要前置？**
- **MDE/不可判出口：必要前置，不是多余。**
- **F：作为“轴级闭检验根节点”必要；但你写的那个 F 公式不是可直接用的标准检验，必须改写。**
- 因此：**MDE 必要；轴级 omnibus 必要；你这个 F 原式不必要，且容易错。**
- 正面回答：**F 步不能单独用，MDE 不能省。直接 RW 不能替代轴级 gate，除非你承诺单一非重叠预注册族。**

---

## Q2：你那个 F 是什么？怎么校准？

你写的是：

\[
\sigma^2_{between}=Var_g(\overline{IC}_{g})
\]

\[
\sigma^2_{sampling}=E_g[Var_t(IC_{g,t})/T_g]
\]

若定义：

\[
HVR=\frac{\sigma^2_{between}}{\sigma^2_{sampling}}
\]

则 H0 下约等于 1，>1 表示组间异质。你写的“F=后者除前者”是倒数，H0 下约等于 1，异质时 <1。命名上不要叫 variance ratio，**Lo-MacKinlay variance ratio 是跨时间尺度**，不是跨组。

更标准写法：  
用逆方差权重：

\[
w_g=\frac{T_g}{\hat\sigma_g^2}
\]

\[
Q=\sum_g w_g(\overline{IC}_g-\overline{IC}_w)^2
\]

H0 下 \(Q\sim \chi^2_{G-1}\)。这是 Cochran Q / DerSimonian-Laird \(\tau^2\) 家族，不是普通 ANOVA F。普通 ANOVA F 假设等组内方差、独立观测；你的 IC 有时间自相关、同日跨组相关、概念重叠，不满足。

组内方差不齐时：
- 均值异质性：用 **Welch / 聚类稳健 Wald / 随机效应 meta 回归**。
- Levene / Brown-Forsythe：主要做**方差齐性诊断**，不是均值异质性的主检验。
- 概念重叠：不能当 partition ANOVA，要用 multi-membership 随机效应/多标签模型。

null 校准：
- **简单打乱组标签通常不够**，因为保留不了时间自相关、同日跨组相关、重叠结构。
- 用 **按交易日分块 bootstrap / wild cluster bootstrap**。若未来收益持有期 h>1，块长至少 ≥ h，或 HAC lag ≥ h。
- 置换只在“组可交换、等大小、不重叠、无时间结构破坏”时可用。A 股行业/概念通常不是。

---

## Q3：「不可判」是诚实出口还是挡箭牌？

**可以是诚实出口，但必须有约束，否则就是万能挡箭牌。**

诚实条件：
1. MDE 在**看结果前**算好。
2. 有明确经济目标 \(\delta_{\min}\)：条件化后至少要带来多少净 alpha / Sharpe 改善，否则不值得。
3. 有 \(T_{req}\)：达到多少交易日必须自动转态。
4. 自动转态，不靠人：
   - \(T<T_{req}\)：不可判。
   - \(T\ge T_{req}\)：必须变成“已检验未显著”或“支持异质性”。
   - 不允许 \(T\ge T_{req}\) 还写不可判。
5. 不可判不能写成“无异质性”。这就是“未核就写未核”。

挡箭牌信号：
- MDE 事后算；
- 没有 \(T_{req}\)；
- 没有自动复验日；
- 数据已够还写不可判；
- 研究者可选择高 MDE 轴来回避检验。

---

## Q4：概念轴只有 1 个月，怎么排优先级？

结论：

1. **有 point-in-time 概念历史**：回补历史，然后按 MDE 排期测。  
2. **只有当前概念标签，没有 PIT**：**禁止回补**。拿今天的成分股套过去就是 look-ahead / survivorship，代理量当锚点会双向错。  
3. **现在拿功效的办法**：不要把“概念”当逐概念显著检验，把概念当**组特征/随机效应**，做层级收缩：
   \[
   IC_{g,t}=\alpha+u_g+\epsilon_{g,t}
   \]
   估计 \(\tau^2=Var(u_g)\)，只回答“概念是否解释 IC 异质性”，不要求每个概念显著。  
4. 但 1 个月通常仍不足以判组级概念异质性。正确动作是：
   - 从第一个 PIT 概念日开始 forward 积累；
   - 同时把概念暴露作为股票特征进全局 IC 评价；
   - 不宣布“概念无异质性”，只写“当前不可判”。
5. 若没有 PIT，概念轴不是“功效差”，而是**现在不可测**。

---

## Q5：什么观察证明“按我判的做”是错的？

给可观测信号，不给“出问题回滚”。

1. **Placebo FPR 超名义**：  
   随机组标签或未来收益后移的安慰剂轴，在 100+ 次预注册运行里，轴级或组级显著率 >5%。→ 校准错。

2. **MDE 状态被滥用**：  
   某轴 \(T\ge T_{req}\) 后仍写“不可判”，或“不可判”没有到期日。→ 第三态失效。

3. **Gate 过滤掉真信号**：  
   某轴 gate 没过，但直接 Romano-Wolf 在独立 holdout 上选出组，且净成本后 alpha>0，连续 ≥2 个独立时间段。→ 轴级 gate 过严或设定错。

4. **选组不可复现**：  
   在预注册的独立时间块之间，选中组的符号翻转率 >50%，或秩相关 <0.2。→ 不是结构异质性，是挖掘。

5. **相关轴扰动翻转结论**：  
   加/删一个高度相关轴后，入选组变化 >20% 或符号翻转。→ 模型不可识别，条件化不可信。

6. **净成本后 alpha≤0**：  
   统计显著仍在，但扣 A 股交易成本、冲击、涨跌停/停牌后策略净 alpha≤0。→ 统计异质性不可交易。

7. **结论需要人工读**：  
   任何“支持/不可判/已证伪”状态不在自动流水线上，或需要人自觉更新。→ 按项目约束，该断言不存在。

---

# 可执行形状

## 动手条件
1. 候选轴冻结：行业、市值、股种、概念、regime 分开定义。持有期不是分组轴，是评估参数。
2. 每个轴必须有 PIT 数据；没有 PIT，直接进“不可判-无数据计划”。
3. 预先定义 \(\delta_{\min}\)：经济上值得条件化的最小改善。
4. 预先算 MDE 和 \(T_{req}\)。
5. 轴级 omnibus 用聚类稳健联合检验或 Cochran Q；跨轴用 Romano-Wolf stepdown 或 Holm。
6. 轴内用 Romano-Wolf stepdown 对组间对比做校正。
7. 通过后必须 OOS + 成本确认。
8. 全流程自动，状态机：支持异质性 / 已检验未显著 / 不可判 / 已证伪。

## 停手条件
- MDE > \(\delta_{\max}\)：停，写不可判。
- 无 PIT：停，不回补。
- Placebo FPR > 名义：停，先修校准。
- 重叠轴未建模：停，不能做 ANOVA。
- \(T<T_{req}\)：停，不能写无异质性。
- 任何一步需要人工覆盖：停，不在自动通路等于不存在。
- 选组 OOS 或净成本失败：停该轴/该因子，不扩大解释。

## 重开已死轴
板块/regime 不永久禁用。重开触发：
- 新 PIT 数据长度达到 \(T_{req}\)；
- regime 定义事先变更；
- 成本模型变更；
- 因子集预注册变更。
复验必须在独立 holdout 上做，不能拿旧数据重挖。

一句话：**MDE 必要；轴级 omnibus 必要；你那个 F 要改成加权 Q / 聚类稳健联合检验；轴内再 Romano-Wolf；最后 OOS+成本。直接 RW 跳过轴级 gate，在你的多轴重叠场景不成立。**

### 推理链（`reasoning_content`）

我们需要回答中文。用户要求直接结论+可执行形状，批判不顺着。需要回答 Q1-Q5，动手条件/停手条件/什么观察算我错了。需严谨。需要思考因子评价层，单机A股，未上线。已有 IC 全市场每日 Spearman rank correlation with future return，时间聚合。无分组评价。行业/市值只中性化。用户拟设计：每日 IC 按组拆组内 IC_{g,t}。判据 = 组间方差 / 组内抽样方差 F 型量：σ²_between = Var_g(mean_t IC_{g,t}); σ²_sampling = E_g[Var_t(IC_{g,t})/T_g]; F = 后者除前者? 注意他写 "F = 后者除前者" 但通常 F=between/sampling. 需要指出方向。置换打乱组标签生成 F_null。第三态 MDE。只在某一个轴 F 显著才下游条件化。已死轴重开触发。概念1个月。

外部文献 Romano-Wolf stepdown bootstrap 控 FWER；HLZ t>3；Lo-MacKinlay variance ratio。问形状对不对？还是直接 Romano-Wolf stepdown 对每组 IC 多重校正，跳过 F？判据，别“看情况”。正面回答 F步+MDE不可判多余还是必要前置？

需要设计一个可执行决策规则。核心问题：全局异质性检验 vs 多重检验。需要考虑：因子评价的目标是决定是否条件化？ 现有全市场 IC 聚合。要查维度。组合爆炸。已有历史：板块×regime 已死，全部因子牛熊/回撤复验死对称。概念1个月。

关键统计：每日 IC_{g,t} 是组内横截面 Spearman IC，按时序。想要检验是否存在任何组均值异质性。全局 F（between/within sampling）像是在检验各组的平均 IC 是否相同（one-way ANOVA on time means? Actually if IC_{g,t} has within-group time variance, group mean IC = average over T. Between-group variance of means vs expected sampling variance. If T_g same and independent, F = Var_g(mean_t IC) / E[Var_t(IC)/T]. This is variance components / random effects. Null: all group means equal? If group means equal, between variance of sample means equals sampling variance. If random effects heterogeneity, between > sampling. This is Cochran Q? It's a heterogeneity test across groups. In meta-analysis, Cochran's Q = sum w_g (mean_g - pooled)^2, with w_g = T_g / s_g^2; also F? It tests heterogeneity of effect sizes. For random effects tau^2. This is standard in meta-analysis, not ANOVA exactly if unequal variances. The ratio between observed variance of group means and expected sampling variance is akin I^2/tau^2? Need mention.

But issue: groups are not independent? IC_{g,t} on same day across groups sum/weighted relation; cross-group correlation due to common market factor. Permutation of group labels across stocks? Need careful. You cannot "shuffle group labels" at what level? If groups are industry/concept fixed, permutation of labels across groups? For cross-sectional group labels, under null of no group differences, labels exchangeable across stocks. But time aggregation and overlapping returns, autocorrelation. Permutation at stock level may break within-stock time correlation? Need block bootstrap by time or cluster? Need propose.

Q1: Is shape "global F then condition on winning axis" correct? Or Romano-Wolf stepdown directly? Need decide. Probably neither exactly. Need separate two questions:
1) Whether there is any heterogeneity across candidate partitions. Global test is a gatekeeper for omnibus. Multiple testing stepdown controls FWER for individual group means. If goal is "which groups have nonzero conditional IC", you need simultaneous inference, not just omnibus. But if goal is to prevent data mining across axes, a pre-specified omnibus gate per axis plus multiplicity across axes can be useful. But it can miss heterogeneous effects with opposing signs? F detects variance of means, so okay for any deviations; but if many groups, low power? If groups have sparse true signals, omnibus weak; stepdown can identify specific. Conversely Romano-Wolf on each group across all groups/axes directly could be huge and low power; but controls FWER. Need "判据" not "看情况". We can set based on decision goal:
- If decision is "do we allow downstream conditional strategy/factor on this axis?" then require: (a) pre-specified axis list finite and frozen; (b) global heterogeneity test per axis with FWER across axes; (c) only if global passes, use Romano-Wolf stepdown within axis to pick groups; (d) out-of-sample/regime split validation. Thus F is necessary as gate before stepdown? But if you directly stepdown, you control FWER and can find groups even if omnibus not significant? In multiple testing, closed testing: an omnibus test is part of hierarchical testing. Romano-Wolf stepdown itself provides FWER for individual hypotheses, and if any individual significant, omnibus would be significant under closure? Not necessarily due to different tests. But stepdown can be sufficient. However for guarding against "axis fishing", you need multiplicity across axes too. You can include all groups across axes in one Romano-Wolf family, but dependencies and interpretation. But if axes overlap (industry vs concept vs size), groups not mutually exclusive; double counting. Need decide.

Could answer: 正确形状不是“F 后只对胜出单轴条件化”，也不是“直接对每组 IC 做 Romano-Wolf 跳过 F”。正确形状是**分层闭检验/门控+stepdown**：先 frozen candidate axes；对每个轴做 omnibus（heterogeneity）并跨轴控 FWER；只有轴 omnibus 过门，才在该轴内做 Romano-Wolf stepdown；所有进入 family 的 hypothesis 必须预注册，数据 split。F 步+MDE不可判出口：F 步是必要前置？如果目标是控制“轴级别”探索，F/omnibus 是必要前置（或等价闭检验的根节点）；但如果目标只是列出显著组且已能承受大量假阳性，则不是。但用户要组合爆炸，必须控。MDE 不可判：必要，但必须预先固定计算方法和阈值，不能事后用。它不是额外检验，而是功效/样本量约束，决定哪些轴现在没有资格进入 family。若未达到 MDE，不允许输出“无异质性”，也不允许下游条件化，只输出“不可判”。所以必要前置。

Need be careful: F is not a multiplicity correction; it is an omnibus gate. Romano-Wolf stepdown controls FWER among groups, but if candidate axes many, you still need across-axis correction. You can combine by using hierarchical/closed testing: root hypotheses per axis; then group hypotheses. Or include all group hypotheses in one stepdown with pre-defined grouping and use max-t. But overlapping axes complicate.

Q2: Naming and standard test. The proposed F = between variance of group means / expected within sampling variance. This is standard? It resembles DerSimonian-Laird tau^2, Cochran Q, random-effects meta-analysis heterogeneity; in ANOVA, F = MS_between/MS_within where within is residual variance of individual observations, not variance of group means / T. Here using time-series IC per group and group mean precision. If each IC_{g,t} has variance σ_g² and T_g, then Var(mean_g) = σ_g²/T_g under null. The ratio of observed variance of means to expected sampling variance is Q-like. But they define σ²_sampling = E_g[Var_t(IC_{g,t})/T_g]; F = σ²_sampling / σ²_between? They wrote F = 后者除前者 (sampling/between) maybe inverse. Need correct: F_het = σ²_between / σ²_sampling; under null ≈1; >1 heterogeneity. If using inverse, <1. Need point out.

Name: Not Lo-MacKinlay variance ratio? Lo-MacKinlay VR tests random walk using ratio of variances of k-period returns to k times 1-period variance, across time horizons. Your ratio is between-group vs within-group time sampling; could call "between-group heterogeneity ratio", "Cochran Q", "tau²", "variance components ratio", not "variance ratio" alone to avoid collision. If must use "VR", call "cross-sectional/group heterogeneity variance ratio (HVR)" and cite not Lo-MacKinlay. But better avoid.

Robust forms: Brown-Forsythe/Levene test equality of variances across groups (within-group dispersion), not equality of means. If unequal within-group sampling variances (σ_g²/T_g) across groups, classic F/ANOVA not robust. Use Welch ANOVA for means, or meta-analysis random-effects with weights w_g = T_g / σ_g² and robust variance estimator (cluster/heteroskedasticity). Brown-Forsythe/Levene for variance equality can be a diagnostic; if variances differ, use Welch/robust Q. For between-group heterogeneity, use Cochran Q with weights, or likelihood ratio/mixed models with group random effects. For robust inference with few groups, use permutation/bootstrap.

Null calibration: IC time autocorrelation, overlapping returns. Simple iid permutation/block bootstrap? Need choose. For time-series autocorrelation, block bootstrap across time preserving within-day cross-group dependence. But testing group differences across cross-sectional groups: under null of no group mean differences, what is exchangeability? We can permute time? Let's parse data. For each day t and group g, IC_{g,t} is computed from cross-section of stocks in group g. Group labels fixed. We want test if mean over t differs across g. This is a longitudinal/clustered data problem: observations (t,g). Dependence: across t due to market regime/autocorrelation; across g same day due to common factor. Null: group labels have no relation to IC. Permutation options:
- Permute group labels across stocks before computing IC? Expensive but valid under exchangeability of stock labels conditional on time? But groups are structural; to break association between group and factor/returns, reassign group labels to stocks each day? Need preserve group sizes? If you permute labels across stocks globally, then compute IC_{g,t}. This accounts for cross-sectional. But time autocorrelation remains; use block permutation of days? 
- Permute group labels across group time series (i.e., shuffle g labels among the G series, keeping each series time structure). Under null of exchangeability across groups, this preserves within-group autocorrelation and cross-group contemporaneous correlation? If you permute entire group time series labels, you preserve each series' autocorrelation but not cross-group correlation? Actually if you shuffle labels among groups, the set of series is same; contemporaneous cross-group correlation structure is destroyed? The labels are swapped; if groups have different sizes, can't. But under null, group labels exchangeable if same sizes? Not if sizes differ; need stratified/permutation of group residuals. 
- Block bootstrap over time: resample days in blocks, compute group means, then center? For null, use bootstrap of residuals from pooled mean. Need handle cross-group dependence.

Given user's proposal "打乱组标签" likely permute group labels among stocks? Need say simple label permutation is only valid if labels exchangeable and sizes/overlap not informative. For A-share industry/concept, group sizes and overlap vary, and concepts not partition. Permutation of group labels across groups with different sizes changes precision; need studentize by sampling variance. Use studentized statistic (F already) so sizes accounted? Maybe.

Need specify: Use **block bootstrap by trading day** to preserve time autocorrelation and same-day cross-group dependence. For null, impose no group effect: subtract each group's mean? Wait to calibrate null for between-group variance, you need a null distribution. Options:
1. Wild/block bootstrap under null: Estimate residuals after removing group means (or pooled mean) and resample time blocks, reconstruct IC_{g,t} = pooled/group mean + residual. Then compute F. But if null is all group means equal, remove group means? If we remove group means, between variance zero. Need bootstrap residuals to get sampling variability. 
2. Permutation: For each time block, permute group labels within day? This preserves same-day cross-group distribution and time blocks. For each day t, shuffle the G group IC values across groups (within day). That destroys any group-specific mean but preserves cross-group dependence? Actually it permutes values within day, preserving the multiset of ICs and their cross-sectional relation? If you permute labels independently each day, time autocorrelation of a group's series is broken. To preserve time autocorrelation, use block permutation of labels: choose blocks of days and permute group labels within block? Hmm.

Alternative: Use cluster-robust standard errors by time: regress IC_{g,t} on group dummies, cluster by t. A joint Wald test for group coefficients. This controls arbitrary within-day cross-group correlation and time autocorrelation (cluster by t) if number of days large. For few groups, use wild cluster bootstrap. This is more standard and avoids questionable permutation. For Romano-Wolf stepdown, use bootstrap by time blocks/cluster.

Need recommend concrete: 
- Model: IC_{g,t} = α + β_g + ε_{g,t}, with β_1=0. Test H0: β_g=0 for all g. Use cluster-robust covariance by day (and perhaps Newey-West/block length if overlapping return horizon >1). Joint Wald. If G small, wild cluster bootstrap by day.
- For stepdown, studentized t_g = β_g / SE_cluster_g. Use Romano-Wolf bootstrap over time blocks: generate bootstrap samples by resampling days/blocks, compute max t over remaining groups, stepdown. This controls FWER asymptotically under dependence. This is better than F+permutation. But user's F can be seen as omnibus. Need answer Q1: Should use cluster-robust joint test and Romano-Wolf stepdown. The F step as described is not wrong in spirit but not sufficient. MDE necessary.

Need address "F = 后者除前者" inverse. Need correct.

Q3: "不可判" as third state: honest if pre-registered and bounded; otherwise shield. Need conditions:
- It must be computed before seeing results, based on design (T, G, within variance, effect size of interest δ_min).
- It must not be used for axes already adequately powered; if MDE ≤ observed upper bound then must output判. If MDE > realistic max, output 不可判 and it expires after X data or data backfill.
- It cannot block re-testing when data grows; automatic trigger.
- It must be in auto pipeline and logged; not human discretion.
- It cannot be reported as "no heterogeneity"; must have separate states: 支持异质性 / 未发现但功效足够 / 不可判 / 数据不足.
- To avoid shield: define target effect size δ_min from economic significance (e.g., conditional IC improvement enough to change Sharpe after costs? or t? Actually MDE for group mean difference). If MDE > max plausible δ, then no downstream. If MDE <= δ, then test must run and cannot claim不可判.
- Also against "不可判" as shield: require power curve and max achievable; if axis has enough data and fails, then "已检验未显著"; if not enough, "不可判" with 复验日/回补计划. No infinite不可判: time-bound.

Q4: Concept axis only 1 month. Correct priority: backfill concept history first? Or use concept as group feature with shrinkage/hierarchical? Need answer. For A-share concept membership historical? Concepts change; backfill may be hard/survivorship. Need not fabricate. If historical concept membership not point-in-time, backfill creates look-ahead/survivorship. So cannot just backfill raw current concepts. Need use point-in-time concept data. If unavailable, concept axis is not testable at group granularity. But can use concept as **stock-level feature** in a hierarchical/shrinkage model: e.g., each stock has concept memberships; include concept random effects with partial pooling to test variance component, not individual concept significance. However if only 1 month of concept labels, can't estimate historical. If concept labels static current applied to past returns, that's look-ahead. So no. Alternative: use concept as **group feature** only from current data, but not for historical IC; may do forward paper trading/online accumulation. Or use concept embeddings from public data? Need no造数. Could use point-in-time concept membership if available from vendor? If only 1 month, not enough for T. But maybe you can pool time and cross-section: concept group effects on daily IC; with many stocks and days, can estimate variance component even with 20 days? If groups many and time short, MDE huge. Shrinkage/hierarchical can estimate variance of concept effects if many groups, but if T=20, within-group IC variance maybe high. Need compute MDE. 
Correct priority: 
1) Do not backfill using current concept membership (look-ahead/survivorship).
2) If point-in-time concept history available, backfill; if not, concept axis is "不可判" until enough forward data or point-in-time vendor. 
3) In parallel, you can use concept as **group feature** in a hierarchical model with partial pooling: IC_{g,t} = α + u_g + ε; estimate τ² = Var(u_g). But this still requires concept membership at time t. If only one month, MDE for τ² likely large; but if many concepts, can estimate variance component with many groups even short T? Need assess. Suppose G=100 concepts, T=20. Each group mean has sampling variance σ²/T. If σ²=0.04, SE mean=0.045. Between SD 0.02 -> not detectable. Need T ~ (σ/τ)^2 ≈ (0.2/0.02)^2=100 days per group. But overlapping groups. So 1 month insufficient. 
4) Use concept as a **stock characteristic** in cross-sectional model (e.g., concept momentum/heat) and evaluate via standard IC across stocks, not subgroup significance. But that changes hypothesis: factor is concept-based score; you don't need per-concept significance. This can be done now if concept data available for current period but cannot backtest historically without PIT. For forward test, set paper trading from now.
Need answer Q4: "先回补 PIT 概念历史再测" is priority if you want group-level concept heterogeneity. "现在拿功效" via hierarchical shrinkage/feature is possible only for variance component/feature, not per-concept significance; still requires PIT labels for the period. With 1 month, not enough for group-level; use as feature and forward accumulate. If no PIT, do not backfill. 
Could also use "concept as group feature" to reduce dimensionality: instead of testing each concept, model IC_{i,t} (or stock returns) with concept exposures and estimate random effect variance. This tests whether concept explains variation, not individual concepts. But if concept labels only current, no historical. 
Need mention "代理量当锚点会双向错": don't use current concept membership as proxy for historical.

Q5: What observations prove your recommended approach wrong? Need give observable signals, not "if problems roll back". Need specify:
- If global/omnibus gate rejects axes with true sparse signals that Romano-Wolf would find without gate in simulation with known synthetic factors? But no造数? They said no造数 for project, but can run simulation? "不许造数" means not fabricate data. Simulations okay? Maybe avoid. 
- Observable on real data:
1) Gate suppresses an axis that later, on pre-registered holdout, shows significant group effect after multiple correction and remains after costs. If this happens repeatedly (e.g., ≥2 independent holdout periods) then gate is too conservative / mis-specified.
2) MDE "不可判" state persists while data grows to pre-specified sufficiency threshold; if MDE computed with actual variance ≤ δ_min and still no significant heterogeneity, then "不可判" was unnecessary; if it never resolves, the MDE formula is wrong.
3) Block bootstrap calibration fails: null distribution from block bootstrap differs from permutation/null simulation? Real observable: false positive rate in A/A placebo tests (e.g., randomly assign groups, or use future returns lagged) exceeds nominal. If placebo axes show significant F/stepdown > 5% across many placebo runs, calibration invalid.
4) Group effect selected by stepdown reverses sign in next independent regime/holdout with high probability; if selected groups have OOS IC near zero or opposite, then the inference was data-mining despite correction.
5) Overlapping axes: if industry and concept groups are collinear (e.g., high VIF), stepdown selects one arbitrarily; observable: adding/removing one axis changes selected groups and signs. If ranking unstable across pre-registered resamples/blocks, method not identifying structural heterogeneity.
6) Costs: conditional strategy based on selected group fails net of transaction costs/impact in paper trading. But user asks what observation proves "按你判的做" wrong. Could be if the method's outputs don't change decisions: e.g., all axes return 不可判 or no axis passes, but you still need factor selection? Hmm.
Need give "动手条件 / 停手条件 / 什么观察算我错了" for each? The prompt asks "直接给结论 + 可执行形状。... 请写清「动手条件 / 停手条件 / 什么观察算我错了」." So final should include a clear section: 结论; 可执行形状 with 动手条件/停手条件; Q1-Q5. Maybe organize.

Need critically evaluate their proposed shape. Let's think deeply.

Statistical framework:
- Let candidate axes A = {industry, size, concept, regime, holding period, ...}. But "holding period" is not a grouping of stocks? It's factor evaluation horizon; conditioning on holding period is not a cross-sectional subgroup; it's a factor parameter. Mixing axes like industry × holding period × regime creates cells. The global test by group g for a single axis? For holding period, IC_{g,t}? If g=holding period, each stock has same holding period? Actually for a factor, you compute IC for future return over h days. There is no group by holding period at a given day; holding period is a parameter, not a partition. You cannot "group" stocks by holding period. So user's 30 industry × 8 holding × 2 regime = 480 cells is not a single partition. Need point out: candidate axes have different types:
  - Cross-sectional partitions: industry, size bucket, concept membership (overlapping), board/股种.
  - Time/regime: bull/bear, drawdown, volatility regime. These condition time, not stocks.
  - Holding horizon: evaluation parameter, not subgroup. If you treat as subgroup, you're testing factor predictability at different horizons, not heterogeneity across stocks. Multiple testing still applies but model is different.
  - Concept is overlapping, not partition. Groups not mutually exclusive; ANOVA assumptions fail. Need handle multi-membership.
  - Industry and size used in neutralization: if you neutralize by industry/size, then group-level IC may be mechanically affected. If factor already neutralized, testing industry IC differences may be testing residual after removing industry differences. Need decide whether to test raw or neutralized. The current default neutralizes industry/market cap; if you then split by industry, you may have removed exactly the between-industry variation. So "行业轴" in current pipeline is not observable; if you want test, use unneutralized IC or include industry in model. Important! User says industry/市值 only used for neutralization, default通路观测不到异质性. If you neutralize cross-section by industry, the factor values/returns? Usually neutralization: factor exposure regressed on industry/size, take residual. Then IC between residual factor and future returns. This removes factor's industry mean, but future returns still have industry differences. The IC within industry? Actually if factor is neutralized to industry, its industry mean is zero. Splitting by industry and computing IC_{g,t} may still show differences due to industry-specific residual relation. But if you also neutralize returns? Not specified. Need mention: testing an axis that was used in neutralization is not the same as raw axis; if you want heterogeneity, define whether IC is computed on neutralized factor/returns or raw. Otherwise you can get null by construction for that axis.
  - Regime: time-based; daily IC_{g,t} under regime? For a given day, regime is common to all groups, so IC_{g,t} by group and regime? You can compare group means within regime, not group variance across regime? The proposed σ²_between = Var_g(mean_t IC_{g,t}) ignores regime. To test industry×regime, need two-way or interaction. But they already said dead. 
Need answer maybe not too broad but include.

Q1 shape:
- "先全局 F 再只对胜出单轴条件化" is not generally correct as written because:
  1. F is omnibus, not a multiple-testing procedure. It can miss sparse heterogeneity; Romano-Wolf stepdown can identify individual groups even when omnibus is weak? Actually if any group truly nonzero, omnibus power increases with number of nonzero groups; sparse single group among many may be underpowered. Stepdown also underpowered but can be more focused. However if omnibus not significant, stepdown would not declare any? In closed testing, if root not rejected, no individual rejected at FWER. Romano-Wolf stepdown doesn't require root? Let's recall Romano-Wolf stepdown: It controls FWER for individual hypotheses H_j: θ_j=0 by bootstrap max-t. It can reject some individual hypotheses even if joint test of all not rejected? Example: one large effect among many? Joint F might have power? If one large effect, F should be significant if large enough. But if effects have different signs, F may be less powerful? max-t better. In general stepdown can be more powerful for individual hypotheses because it uses max-t and ordered p-values; it does not need omnibus. But if no individual significant, none. 
  2. "只对胜出单轴" ignores that multiple axes are tested; you need control across axes. If you test 10 axes at 5%, expect false axis. Need pre-specified family.
  3. "组间方差/组内抽样方差" tests equality of group means under equal sampling variance. If group sizes differ and within variances differ, invalid. Use cluster-robust joint test or Welch/random-effects.
  4. If groups are overlapping (concepts), F not valid. Need multi-membership model or permutation.

Decision rule: 
- If goal is **axis-level screening** (should we spend degrees of freedom exploring this axis?), use pre-specified omnibus gate per axis, with multiplicity across axes. This is equivalent to closed testing root. F/heterogeneity test is necessary as gate if you want to prevent fishing across axes. 
- If goal is **identify which groups have conditional alpha**, after axis gate, use Romano-Wolf stepdown (or max-t bootstrap) within axis, with all groups in that axis. Do not use F alone to declare "axis heterogeneous" and then run unadjusted group tests.
- If goal is **one global family of groups across axes**, use Romano-Wolf stepdown on all pre-specified group hypotheses simultaneously, with a hierarchical/overlap-aware correction. Then F step is not strictly necessary, but you must handle overlapping axes and interpretation. For non-overlapping axes, stepdown can be root. But if axes are many, stepdown across all groups may be too low power; hierarchical gate can improve power by testing axes first if true heterogeneity is dense at axis level. But "判据": if candidate axes are non-overlapping and you want individual group conclusions, direct RW with all hypotheses is statistically cleaner. If candidate axes are overlapping/nested and you want axis-level decisions, hierarchical gate first is necessary. 
Need not "看情况"; state based on decision target. Since user's target: "查什么维度没考虑、下一步怎么做因子/策略" and avoid组合爆炸. They want axis-level. So for them: **F/omnibus gate per axis is necessary前置**, but not sufficient; after gate, must use Romano-Wolf stepdown within axis and across axes. Direct RW skipping F would be acceptable only if you commit to one family over all groups and do not need axis-level gate; but with overlapping axes and 480 cells, direct RW without hierarchy will either lose power or become a fishing pool. Thus recommended shape: frozen axes -> power/MDE screen -> per-axis omnibus with FWER across axes -> within-axis RW stepdown -> OOS confirmation. F+MDE not多余; MDE is necessary. But the exact F formula needs fix.

Q2:
- F as standard? Let's derive. Suppose IC_{g,t} independent over t within group. Define \bar IC_g = mean_t IC_{g,t}, \bar IC = mean_g \bar IC_g. Between sum squares? Their σ²_between = Var_g(\bar IC_g) (unweighted across groups). σ²_sampling = E_g[Var_t(IC_{g,t})/T_g]. Under null of equal group means and if T_g large, Var(\bar IC_g) ≈ σ²_sampling (if σ_g² equal? Actually Var_g(\bar IC_g) across groups estimates variance of sample means around common mean, which includes sampling error. If sampling variances differ, expected Var_g(\bar IC_g) = average of σ_g²/T_g (unweighted) if group means equal. Their σ²_sampling is exactly that. So ratio >1 indicates true between variance. This is like Method of Moments for τ²: τ² = Var(\bar IC_g) - E[Var/T]. In meta-analysis, τ² = max(0, Q - df)/C. Cochran Q = Σ w_g(\bar IC_g - \bar IC_w)^2 with w_g = 1/(σ_g²/T_g). Q has chi-square df G-1 under null. Their F ratio is not exactly Q but similar. Need call "heterogeneity variance ratio / Method-of-Moments τ² test", not standard ANOVA F. 
- If T_g differ, weighting matters. Use inverse-variance weighted mean, not simple mean. Use Cochran Q or DerSimonian-Laird. 
- Brown-Forsythe/Levene: These test equality of variances, not means. If group within variances differ, use Welch ANOVA (for means) or robust random-effects. Brown-Forsythe is robust ANOVA for mean equality? Wait Brown-Forsythe test is for equality of means when variances unequal? Actually Brown-Forsythe test is a robust test for equality of means; Levene tests equality of variances. Let's recall: Levene's test tests equality of variances across groups by ANOVA on absolute deviations from group means/medians. Brown-Forsythe uses medians; it's for equality of variances. There is also Brown-Forsythe test for equality of means using a modified F. The user says "组间方差不齐时该用 Brown-Forsythe / Levene 稳健形式吗？" They mean within-group variance unequal. For equality of means with unequal variances, use Welch ANOVA, not Levene/Brown-Forsythe (which test variances). Brown-Forsythe robust ANOVA for means? Let's verify. Brown-Forsythe test (1974) is robust test for equality of means; Levene's test is for equality of variances. Actually Brown and Forsythe (1974) proposed robust tests for equality of means, including using trimmed means? Hmm. Levene's test tests equality of variances. Brown-Forsythe is a modified Levene using medians to test variances. There is also Brown-Forsythe test for equality of means. To avoid confusion: "Levene/Brown-Forsythe 是检验方差齐性/方差相等，不是检验均值异质性；若不齐，均值检验用 Welch ANOVA/异方差稳健 Wald/聚类稳健，方差齐性用 Levene/BF 做诊断." That is safe.
- Null calibration: use block bootstrap by time (trading day) for autocorrelation and same-day cross-group correlation. Permutation of group labels can be valid only under exchangeability and no size/overlap issues; for A-share industries/concepts, invalid or fragile. Use studentized statistics and wild cluster bootstrap by day. For overlapping concept, use multi-membership random effects and block bootstrap. 
- Need mention overlapping returns: if future return horizon h >1, daily ICs overlap; use block length ≥ h, or Newey-West/HAC with lag h. In A-shares with T days, block length maybe max(5, 2h). Not "天天盯".

Q3:
- Third state honest if:
  - It is not a result but a **design status** at a given data vintage.
  - It has explicit formula for MDE and input data cut.
  - It has expiry/trigger: when T reaches T_req, automatically transitions to test; if still fails, state becomes "已检验未显著" not "不可判".
  - It cannot be used to suppress re-open requests.
  - It is reported alongside power curve.
- It becomes shield if:
  - MDE is computed post-hoc, threshold arbitrary, no expiry, no auto re-test, or used after data sufficient.
  - Researchers can choose axes where MDE high and avoid testing.
- Need maybe define MDE for heterogeneity. For testing τ²>0 vs τ²=0, minimum detectable τ (group SD) given G, T, within variance. Approx if balanced T and within variance σ²: SE of group mean = σ/√T. The between variance estimate noise ~ σ²/T * sqrt(2/(G-1)). To detect τ, need τ > z * σ/√(T) * sqrt(2/(G-1))? Actually for F = τ² + σ²/T. Need MDE for τ. For group mean differences, MDE per group mean difference = (z_{1-α/2}+z_{power}) * σ * sqrt(2/T). For heterogeneity SD τ, the test statistic Q = Σ (mean_g - pooled)^2 / (σ²/T) ~ χ²_{G-1} under null. Noncentrality λ = T Σ (μ_g - μ̄)^2 / σ² = T (G-1) τ² / σ² (if τ² population variance of μ_g). Power. MDE τ ≈ σ * sqrt( (χ²_{crit} + z_power?)/ (T(G-1)) ). But can state formula qualitatively. Need maybe not derive fully but give executable: compute MDE_τ = σ / sqrt(T) * sqrt( (χ²_{1-α, G-1} + 2 z_{power}√(G-1)? ) / (G-1) )? Hmm not necessary. But perhaps include concrete formula:
For balanced groups, test H0: τ=0 using Q. Under H1 with group effects variance τ², Q approximately χ²_{G-1}(λ), λ = T (G-1) τ² / σ². MDE at power 1-β: solve for τ:
τ_MDE = σ sqrt( (χ²_{1-α, G-1}(0) - (G-1) + 2 z_{1-β}√(2(G-1))? ) / (T(G-1)) )? This is messy. Maybe approximate: detectable τ ≳ σ / √T * √( (χ²_{crit} + z_{1-β}√(2(G-1)) - (G-1)) / (G-1) ). Not needed; can say precompute via simulation? But "不许造数" maybe simulation not real. Use analytic. 
Need be accurate. For Q ~ noncentral chi-square with df G-1 and noncentrality λ. Power = P(Q > χ²_{crit} | λ). MDE λ solves. Then τ_MDE = sqrt( λ_MDE σ² / (T(G-1)) ). For unequal T, use weights. That is executable. Good.

Q4:
Need perhaps answer "概念轴只有1个月 ⇒ 功效差" with numbers. Suppose within IC SD σ=0.15 daily? Over T=20, SE group mean=0.15/√20=0.0335. To detect τ=0.02, need T ≈ (σ/τ)^2 * (some factor) ≈ (0.15/0.02)^2=56 days. With G maybe 100, if testing many, need more. 1 month likely not enough. But don't need exact. 
Correct priority: 
- If concept membership is point-in-time available for history: backfill and test later; set T_req based on MDE.
- If only current concept membership: do not backfill; that's look-ahead. Use as forward feature from now, with paper trading, not subgroup test. 
- If point-in-time only 1 month but many concepts: you can estimate a hierarchical variance component, not per-concept. But power still low. Use partial pooling/shrinkage; do not declare individual concepts. 
- Use concept as group feature: e.g., for each stock, concept strength (number of hot concepts, concept momentum) enter cross-sectional factor; evaluate full market IC. This does not require per-concept significance and can be tested now if PIT data exists for 1 month? But 1 month still too short for factor evaluation. Could do forward accumulation. 
- Do not use current concept labels as historical. 
- If backfill vendor concept history has survivorship/lookahead, use only if PIT and audit.

Q5: Need list "什么观察算我错了". We need be explicit: If you adopt my recommended hierarchical gate + RW + MDE, the following observations would falsify:
1. Placebo false positive rate > nominal: In pre-registered placebo axes (random group labels or future-shifted labels that should have no effect), the pipeline rejects >5% at axis level or >5% FWER across many placebo runs. That means calibration invalid. (This uses random labels, not造数? It's placebo test, okay.)
2. MDE screen misclassifies: An axis marked不可判 later, after T reaches T_req predicted by MDE, still no effect—this proves MDE was too conservative? Actually if MDE says undetectable but after T grows still no effect, then it was indeed undetectable; not necessarily wrong. If after T reaches predicted T_req, effect is found, then MDE was too conservative? Wait if MDE predicted need T_req to detect τ, and at T_req it detects, that's correct. If at T < T_req it detects, MDE overestimated required T. If an axis marked "已检验未显著" later reveals effect after T_req, then MDE/power was wrong. 
3. Gate suppresses true signals: On pre-registered holdout, a group selected by direct RW but not by gate has OOS IC significant after costs. If this repeats ≥2 independent holdouts, gate is too strict.
4. Selected groups non-reproducible: In independent time blocks, sign/rank correlation of group effects near zero or negative; then stepdown is mining.
5. Overlap instability: Adding/removing one correlated axis changes selected groups/signs beyond pre-specified tolerance; then model not identified. 
6. Costs: Net alpha after costs/impact of conditional strategy ≤0 while statistical significance remains; then statistical heterogeneity not economically actionable. 
7. State transitions: "不可判" never transitions despite data reaching T_req; then third state is shield.
8. Auto pipeline: If any conclusion requires manual reading or not in auto通路, it is void. If you cannot produce daily/weekly automatic report with states and triggers, design fails. 
Need "动手条件 / 停手条件":
- 动手条件: point-in-time data available; candidate axes frozen and pre-registered; power/MDE computed; placebo calibration passed; no manual override; costs model defined.
- 停手条件: MDE > economic δ for all axes; placebo FPR > nominal; selected groups unstable across blocks; net alpha after costs not positive; data lacks PIT; overlapping axes not modeled.
- 什么观察算我错了: as above.

Need perhaps give a concrete "可执行形状" pipeline:
1. Freeze candidate hypotheses. Separate axes:
   - Partition axes: industry, size bucket, board/股种.
   - Overlapping axes: concept (multi-membership).
   - Time axes: regime, drawdown.
   - Horizon: not subgroup; separate evaluation parameter.
2. Define IC_{g,t}:
   - For partition axes: within group g, compute Spearman IC between factor and future return for stocks in g at day t. Require n_g,t ≥ 20? Pre-set minimum to avoid noisy IC. If less, missing, not zero.
   - For overlapping concepts: use multi-membership; either compute IC for each concept's members (overlapping) and use cluster-robust/multi-membership; do not treat as partition.
   - For time axes: compute IC_{g,t} where g is stock group and t in regime; or model interaction.
   - For horizon h: compute separately; do not mix in group family. Multiple horizons controlled separately or via joint.
3. MDE screen per axis:
   - Compute within-group time variance σ_g², T_g, G. For target τ_min (economic), compute required T_req or MDE. If MDE > τ_max_plausible, state = 不可判; no downstream; schedule retest when T reaches T_req.
   - τ_min must be tied to economic significance: e.g., conditional IC uplift needed to improve net Sharpe after costs. Pre-register.
4. Omnibus gate:
   - For each axis, H0: all group means equal. Use cluster-robust Wald / Welch / random-effects Q. For overlapping, multi-membership mixed model.
   - Control FWER across axes using Romano-Wolf stepdown (axes as hypotheses) or Holm/Bonferroni if few axes. Since axes few (maybe <10), Holm okay; RW better.
   - If axis not rejected, state = 已检验未显著 at current T (if power sufficient) or 不可判 (if not). No group claims.
5. Within-axis stepdown:
   - For axes passing gate, test H0: IC_g=0? Wait groups have different means, but conditional化 means find groups with IC different from pooled? Need define. If goal is conditional strategy, test H0: group mean IC = 0? Or group mean = global? 
The user's F tests between-group variance. Once axis heterogeneous, what hypothesis per group? For downstream conditionalization, you want groups whose conditional IC is significantly different from zero or from global? Suppose factor has positive global IC. If some groups positive, some zero. You might condition on groups with reliable positive IC. Test H0: IC_g = 0 (or IC_g ≤ 0) with one-sided? But because you preselected axis, you can do within-axis stepdown for group means vs pooled? Need define. 
Romano-Wolf stepdown for each group's IC_{g,t} against zero? But if global IC is positive, many groups may be positive by common factor; you need test **difference from global** to find heterogeneity, not zero. For conditionalization, you care if group IC differs from overall enough to improve. Could test H0: IC_g = IC_pooled or IC_g = 0? Let's reason.
If global IC is positive and all groups have same positive IC, no heterogeneity; conditioning on any group doesn't improve. F test would not reject. If some groups have higher IC, test difference from pooled. If you test IC_g=0, all groups may be significant due to global alpha, useless. So within-axis after heterogeneity, test group effects β_g in model IC_{g,t}=α+β_g, H0: β_g=0 for all g (with g=1 baseline). Or H0: μ_g=μ̄. For conditional strategy, you want groups with μ_g > μ̄ + δ. Use stepdown on contrasts μ_g - μ_pooled. 
Need specify. Romano-Wolf stepdown can test any set of contrasts; use studentized contrasts. 
Then OOS validation: Use pre-registered holdout/regime not used for selection. Conditional factor/strategy must have net alpha after costs. 
6. States:
   - 不可判: insufficient power/MDE.
   - 已检验未显著: power sufficient, no rejection.
   - 支持异质性: axis gate passed, within-axis groups selected, OOS confirmed? Maybe separate discovery vs confirmed. 
   - 已证伪: prior dead axes? They already dead. Reopen trigger: new PIT data length, new regime, new cost model, new factor set; not permanent ban.
7. Automatic: all in pipeline; no manual reading. Daily job computes IC, states, triggers. If not in auto通路, not exist.

Need answer Q1 explicitly:
- 结论: Your shape is directionally right only if "F" means pre-registered omnibus gate at axis level. It is not sufficient as written. Correct shape: frozen axes -> MDE/power gate -> per-axis omnibus with FWER across axes -> Romano-Wolf stepdown within passing axes -> OOS/cost confirmation. Direct RW skipping F: if you put all group hypotheses in one family, it controls FWER, but with overlapping axes and 480 cells it will either be underpowered or invite post-hoc family definition. For your goal (查维度), F/omnibus gate + MDE is necessary. 
- F step + MDE不可判: MDE is necessary前置; F is necessary if you want axis-level decisions and to prevent fishing. They are not "多余". But F alone is not enough; must not do unadjusted downstream tests. 
- 判据: If decision unit = axis, omnibus gate required. If decision unit = individual group and you can pre-specify one non-overlapping family, direct RW can replace omnibus. Because your candidate axes overlap/nested and historical dead axes, decision unit is axis, so use gate.

Need mention "F = 后者除前者" inverse. If they compute sampling/between, under null <1? Actually if F = sampling/between, under null ≈1, under heterogeneity <1. But conventional F >1. So define clearly.

Q2 details:
- "组间方差不齐" terminology: between-group variance vs within-group variance. Their σ²_sampling is within-group time variance scaled. Unequal σ_g²/T_g. Use inverse-variance weights: w_g = T_g / σ_g². Compute Q = Σ w_g (\bar IC_g - \bar IC_w)^2, df=G-1. This is Cochran Q. If σ_g² unknown, estimate. Robust: use Welch/heteroskedasticity-robust Wald; Brown-Forsythe/Levene for variance equality diagnostic.
- Null calibration: block bootstrap by trading day, not simple permutation. Because IC has time autocorrelation and same-day cross-group correlation. For h>1 overlapping, block length ≥ h. Permutation can be used for cross-sectional label exchangeability only if group sizes/overlap ignored and within time; but for A-share industry/concept, not primary. Use wild cluster bootstrap by day with studentized statistic. 
- Naming: Avoid "variance ratio" alone. Call "between-group heterogeneity ratio", "Cochran Q", "τ²", "HVR". Lo-MacKinlay VR is time-scale variance ratio.

Q3:
- Third state honest if pre-registered, formula, auto transition, no human override, not a conclusion. Otherwise shield. 
- To prevent shield: "不可判" must have expiry and T_req; if T≥T_req, state must be either 已检验未显著 or 支持异质性, not 不可判. If MDE>δ_max, it's not a failed test; it's a data acquisition ticket. If no plan to acquire data, mark "不可判-无数据计划" and it cannot be used in factor decisions. 
- "未核就写未核：不许把判不了写成结论" aligns.

Q4:
- Answer: Priority is not "先回补概念历史再测" blindly. If PIT concept history available: backfill, then test. If not PIT: do not backfill; current concept applied to past is look-ahead. 
- Now get power: use concept as group feature in hierarchical/shrinkage model; estimate variance component τ², not per-concept significance. Or use concept exposure as stock feature and evaluate global IC. But with only 1 month PIT, group-level concept heterogeneity remains 不可判. You can start forward accumulation and paper trading. 
- Do not require per-concept significance; that's exactly where shrinkage helps. 
- If concept data only current, use it only for forward period from first PIT date; no backtest.

Q5:
Need formulate "什么观察算我错了" maybe in table:
- Placebo FPR > nominal (e.g., random group labels or future-shifted returns produce significant results >5% across ≥100 runs). → Calibration wrong.
- MDE state persists after T reaches T_req: If T≥T_req and no effect, "不可判" is misused. If effect appears after T_req, MDE was too conservative. 
- Gate suppresses a signal that direct RW on holdout confirms in ≥2 independent blocks; net alpha > costs. → Gate too strict.
- Selected group effects not stable: rank/sign correlation across pre-registered time blocks <0.2 or sign flips >50%. → Mining.
- Adding/removing one correlated axis changes selected groups >20% or sign flips. → Not structural.
- Conditional strategy net alpha ≤0 after cost/impact while statistical significance remains. → Not economically actionable; my method not wrong statistically but for strategy it's wrong.
- Any conclusion requires manual review or not in auto pipeline. → violates constraint; design void.
- Data not PIT. → any backfill result invalid.
Need also "动手条件 / 停手条件":
动手条件:
- PIT data for axis exists; candidate axes frozen; economic δ_min defined; MDE computed; placebo calibration passed; auto pipeline in place; costs model.
停手条件:
- MDE > δ_max for all axes; no PIT; placebo FPR > nominal; axis overlap not modeled; data length < T_req; no auto transition; manual override.
- If selected groups fail OOS/cost, stop that factor/axis, not entire system.

Need maybe include "重开触发条件" for dead axes:
- For board/regime: reopen if (a) new PIT data length ≥ T_req; (b) regime definition changed ex ante; (c) cost model changed; (d) factor set changed predetermined. Reverify on new holdout. Not permanent ban. But user already said. We can mention.

Need be critical of their proposed F: 
- They wrote "F = 后者除前者" maybe inverse. Need correct.
- They propose "σ²_between = Var_g(mean_t IC_{g,t})" unweighted. If group sizes differ, group mean IC precision differs. Use weighted. 
- "σ²_sampling = E_g[Var_t(IC_{g,t})/T_g]" assumes time independence. IC has autocorrelation; use HAC/block. 
- "置换检验打乱组标签" may destroy time and overlap. 
- "只在某一个轴 F 显著时" What if two axes both significant? You cannot condition on both sequentially without controlling interaction. Need closed testing or model with multiple axes jointly. If industry and size both significant, condition on both might create cells; need joint model and interaction tests. 
- "第三态 MDE" good but need pre-specified δ and expiry.
- "概念轴 only 1 month" MDE likely huge; don't backfill current concepts.

Need maybe discuss "Romano-Wolf stepdown bootstrap" and "Harvey-Liu-Zhu t>3". HLZ t>3 is for multiple testing in cross-sectional asset pricing, not a substitute for RW. For 480 cells, t>3 is a threshold; but with dependencies, RW better. However if candidate set huge and arbitrary, HLZ t>3 is crude. Need mention: HLZ applies to asset pricing multiple tests; use as cross-check, not primary. For your 480, t>3 corresponds p~0.0027, Bonferroni for 480 is p~0.000104 (t~3.9). RW can be less conservative. But if you pre-register axes and use gate, within-axis family smaller. 
Need maybe correct: 30 industry × 8 holding × 2 regime = 480 cells, but if you test interactions, each cell's IC_{g,h,r,t}? Holding period h is not a stock group; regime r is time. You should not treat 480 as one ANOVA. Separate families: cross-sectional group (30), horizon (8), regime (2), interactions (30×2=60) etc. Multiple testing correction over the family you actually search. If you search all interactions, family 480. If gate axes, family smaller. 
Need answer "F step + MDE不可判出口，是多余还是必要前置？" Direct: **必要前置，但必须改造成 omnibus gate + power screen; F alone 多余?** Wait question: "F 步 + MDE「不可判」出口，是多余还是必要前置？" I'd say:
- MDE 不可判出口: 必要前置，不是多余。没有它，你会在低功效轴上把“没发现”误当“没有”。
- F 步: 作为 **轴级 omnibus gate** 必要；作为你写的单一 F 公式不必要且可能错。也就是说，需要的不是这个 F，而是正确的轴级联合检验/闭检验根节点。若你直接做 Romano-Wolf 单组校正并把所有轴的所有组放进同一个预注册族，则可以跳过 F；但对你这种多轴、重叠、已有死轴、要轴级决策的场景，不能跳过轴级 gate。 
This nuanced answer.

Need maybe include "可执行形状" as a numbered pipeline with thresholds. Need be concrete:
- 预注册文件: axes, groups, T_req, δ_min, cost model, family.
- 每日运行:
  1. Compute IC_{g,t} for each pre-registered g with n_g,t ≥ n_min (e.g., 30; set by group size). Missing if below.
  2. For each axis, fit model IC_{g,t}=α+β_g+ε_{g,t} with cluster by day; joint Wald H0: β=0.
  3. MDE check: before test, compute τ_MDE. If τ_MDE > δ_max (economic max plausible), output 不可判, schedule retest at T_req.
  4. Axis gate p-values across axes: Romano-Wolf stepdown for axes (or Holm if few). Only axes with adjusted p<0.05 pass.
  5. For passing axes, within-axis Romano-Wolf stepdown for contrasts μ_g - μ_pooled (or β_g) using same block bootstrap; adjusted p<0.05.
  6. OOS validation: selected groups must hold in pre-registered holdout/regime and net alpha after costs >0. If not, state = 已证伪/不进入策略.
  7. Auto states and logs.
- 停手: if placebo FPR >5%, if T < T_req, if no PIT, if no cost model, etc.
- 什么观察算错: as above.

Need maybe mention "A股 T+1, 涨跌停, 停牌" in data? Not necessary but could mention returns and factor must be point-in-time; missing group IC if too few stocks; handle delisting/survivorship. But user didn't ask. Could mention as PIT data condition.

Need be mindful of final length. Desired oververbosity 5. User asks detailed. Need answer in Chinese, direct. Could structure with headings. Should not be too verbose but enough. Maybe 2000-3000 Chinese chars? They want clear. We can produce ~3000-4000 Chinese characters. Need include formulas.

Let's craft final.

Start with "先给结论" maybe:
1. Q1: 形状方向对，但你写的 F 不是可直接用；正确形状 = 预注册轴 → MDE/功效门 → 轴级 omnibus（不是你这个 F 的原式，而是 cluster-robust joint/ Cochran Q） → 跨轴 FWER → 轴内 Romano-Wolf stepdown → OOS+成本。直接 RW 跳过 F：只有当你把所有组放进一个预注册非重叠族时可行；你的场景不行。F+MDE：MDE 必要，F 作为轴级 gate 必要，但原式需改。
2. Q2: 不是 Lo-MacKinlay；叫 between-group heterogeneity ratio/Cochran Q/τ²。不等权、不独立、不重叠问题。用加权 Q/Welch/聚类稳健。置换不够，用按日块 bootstrap/wild cluster。
3. Q3: 第三态可诚实，但必须有 T_req、到期、自动转态；否则挡箭牌。
4. Q4: 不要用当前概念回补历史。PIT 才回补。1 个月内只能做层级收缩/特征，不能逐概念显著；否则 forward 积累。
5. Q5: 可观测反证：placebo FPR>名义、T≥T_req 仍不可判、gate 过滤掉 holdout 确认的组、选组跨块不稳定、加删相关轴结论翻转、净成本后 alpha≤0、结论需手工。

Then "可执行形状" table maybe.

Need ensure "动手条件 / 停手条件 / 什么观察算我错了" explicit. Could have sections:
- 动手条件
- 停手条件
- 反证信号

Let's write.

Need include formula for MDE maybe:
For balanced T, group effect variance τ², within IC variance σ²:
Q = Σ_g T_g (\bar IC_g - \bar IC_w)² / σ_g² ~ χ²_{G-1}(λ), λ = Σ_g T_g (μ_g - μ̄)²/σ_g².
If μ_g ~ (0,τ²), λ ≈ T(G-1)τ²/σ².
MDE_τ = sqrt( λ_{crit} σ² / (T(G-1)) ), where λ_{crit} solves P(χ²_{G-1}(λ)>χ²_{1-α,G-1})=power.
This is executable. For unequal, use weights.

Need mention "F = 后者除前者" inverse: define HVR = σ²_between / σ²_sampling. Under null ≈1; >1 heterogeneity. If you compute sampling/between, call it something else.

Need mention "Brown-Forsythe/Levene" correct: Levene/BF test variance equality; if unequal within variance, use Welch ANOVA/robust Wald, not BF for mean. Actually Brown-Forsythe also for means? Let's be precise: "Levene/Brown-Forsythe 主要是方差齐性诊断；均值异质性在异方差下用 Welch、聚类稳健 Wald、或随机效应 meta 回归。" That avoids error.

Need mention "块 bootstrap" vs "置换":
- 置换组标签: only if groups exchangeable and same size/overlap; otherwise invalid.
- 块 bootstrap by day: preserves time autocorrelation and same-day cross-group correlation. For h>1, block length ≥ h. For Romano-Wolf, use wild cluster bootstrap by day.
- If overlapping concepts, use multi-membership random effects + cluster bootstrap by day.

Need mention "行业/市值中性化" issue:
- If industry used in neutralization, testing industry on neutralized factor is not raw industry. Define raw vs neutralized. If you want find omitted dimensions, don't test axes already neutralized on the same neutralized factor; that can be mechanically zero. Or test both and label. This is important. Add in Q1 or pipeline.

Need maybe mention "holding period" not group:
- 8 持有期不是分组，是评估参数。不要放进 IC_{g,t} 的 g。多重检验要分开：横截面分组族、horizon族、regime交互族。

Need final include "组合爆炸 480" handling:
- Pre-register families. Don't do all 480 cells as one ANOVA. For industry×regime interaction, G=30 industries per regime; test interaction with two-way model. For 8 horizons, control across horizons separately. If you search all 480, use RW over 480 or HLZ t>3 cross-check. But better hierarchical gate reduces family.

Let's formulate final in Chinese. Use bullet/table.

Potential final:

```
结论：
- Q1: 你的形状方向对，但原样错。正确：轴级预注册 -> MDE功效门 -> 轴级 omnibus（聚类稳健联合检验/Cochran Q，不是你的F原式） -> 跨轴FWER -> 轴内Romano-Wolf stepdown -> OOS+成本。直接RW跳过F只在一个非重叠预注册族时成立；你的多轴/重叠/死轴场景不成立。MDE必要；F作为轴级gate必要，但需重写。
...
```

Need "判据，别用看情况": Provide if-then:
- 若决策单位=轴：必须轴级 omnibus。
- 若决策单位=单组且所有候选组已在同一非重叠预注册族：直接 RW，F可跳过。
- 你的决策单位=轴，且有重叠概念/行业/市值/regime，故必须轴级 gate。

Need "正面回答：F步+MDE多余还是必要前置？" 
- MDE：必要前置。
- F：作为轴级闭检验根节点必要；作为你现在写的单一 F 公式，不必要且要改。不是多余，但不能单独用。

Q2:
```
HVR = σ²_between/σ²_sampling. null≈1.
标准名：Cochran Q / DerSimonian-Laird tau² / variance components. 不是Lo-MacKinlay VR.
不等权：w_g=T_g/σ_g²; Q=Σw_g(\bar IC_g-\bar IC_w)^2.
异方差：用Welch/聚类稳健Wald；Levene/BF只做方差齐性诊断。
null校准：按交易日块bootstrap/wild cluster，块长≥max(h,自相关长度)。置换仅在组可交换且等大小/不重叠时用。
```

Q3:
```
诚实条件...
挡箭牌信号...
```

Q4:
```
优先级：
1 有PIT概念历史 -> 回补后按MDE测。
2 无PIT -> 禁止回补；只能从有PIT日起forward积累。
3 现在拿功效：概念当组特征/随机效应，收缩估计τ²；不要求逐概念显著。
4 1个月通常达不到组级MDE；别宣布无。
```

Q5:
```
什么观察算我错了:
- placebo FPR>5%
- T≥T_req仍不可判或不可判无到期
- gate过滤掉holdout确认且净成本后正的组（≥2独立块）
- 选组跨块sign/rank不稳定
- 加删相关轴结论翻转
- 净成本后alpha≤0
- 结论需手工/不在自动通路
```

Then "动手条件/停手条件":
动手:
- PIT数据、预注册轴/族、δ_min、成本模型、自动流水线、placebo校准通过。
停手:
- MDE>δ_max、无PIT、placebo FPR>名义、重叠未建模、T<T_req、需人工覆盖、选组OOS失败。

Need maybe include "重开触发" for dead axes:
- 当 T 达到 T_req、regime定义变更、成本模型变更、因子集变更，自动重验；否则保持死。

Need mention "未核就写未核" in Q3.

Need ensure final doesn't say "看情况". Use "若...则..." which is condition-based, not vague.

Need maybe mention "A股未上线" but not necessary.

Let's write final now. Use Chinese. Keep concise but detailed. Ensure no unsupported claims. Avoid too many formulas but enough.

Potential final answer:

```
先给结论...
```

Let's compose.

Need check formula for MDE:
Q = Σ w_g(\bar IC_g - \bar IC_w)^2, w_g=T_g/σ_g².
Under H1, noncentrality λ = Σ w_g(μ_g-μ̄_w)^2. If μ_g variance τ², λ≈τ² Σ w_g? Actually if weights, λ = Σ w_g(μ_g-μ̄_w)^2. For balanced w=T/σ², λ=T/σ² Σ(μ_g-μ̄)^2 ≈ T(G-1)τ²/σ². Then MDE τ = sqrt(λ_MDE / Σ w_g?) Wait λ = Σ w_g(μ_g-μ̄_w)^2. If μ_g ~ (0,τ²), E[Σ w_g(μ_g-μ̄_w)^2] = τ² (Σ w_g - Σ w_g²/Σ w_g). For balanced w, = τ² (G-1)w = τ² (G-1)T/σ². So λ ≈ τ² (G-1)T/σ². Yes. So τ_MDE = sqrt(λ_MDE σ² / ((G-1)T)). For unequal, use formula. Good.

Need mention "F = 后者除前者" inverse. 
Maybe "你写的 F=σ²_sampling/σ²_between 是倒数；若坚持这个叫法，H0≈1，异质<1。不要把它和 Lo-MacKinlay VR 混。"

Need mention "Romano-Wolf stepdown" details:
- Use studentized max-t over remaining hypotheses; bootstrap by time blocks; stepdown.
- For axis gate, if axes few, Holm is okay; RW better with dependence.

Need mention "HLZ t>3": use as cross-check when candidate set huge, not primary; if you search 480, Bonferroni threshold t≈3.9; RW can be less. But not central.

Need final. Ensure "什么观察算我错了" clearly labeled.

Let's produce final.
