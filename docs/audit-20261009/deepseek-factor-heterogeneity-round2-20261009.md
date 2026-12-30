# DeepSeek 咨询 第 2 轮（2026-10-09）：设计是否最优 + δ_min/T_req 复核

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。附实测实数。

## 我的提问（全文）

> ⭐ 这是我上一轮按你建议改后的【v2 设计】+【实测实数】。请判：(A) 是否已最优、还差什么；(B) 我的
> δ_min/T_req 算法对不对。⛔ 别附和，直接挑错，并给可执行形状 / 什么观察算我错。
> 
> 【场景】单人-单机 A 股量化（未上线）。因子评价层：每日**全市场**一个横截面 Spearman IC，只做时间聚合。
> 默认通路把行业/市值**中性化掉** ⇒ 观测不到异质性。
> 
> 【v2 设计（上一轮你帮我定的）】闭检验树 = MDE/功效门 → **轴级 omnibus**（逆方差加权 Cochran Q / DL τ²，
> ⛔ 非 F 型方差比）→ 轴内 Romano-Wolf stepdown → OOS+成本确认。零假设用**同日 股→组 重指派置换** +
> **按交易日分块 bootstrap** 校准。「不可判」= 第三态（MDE 事前算 / 经济 δ_min / T_req 自动转态）。
> 
> 【实测实数（真金白银量的）】
> · 收益横截面离散度 σ_cs(h)：h=5→6.13%, 10→8.83%, 20→12.72%, 60→24.25%（近 260 交易日，~6900 票/日）
> · 组内日 IC 抽样 SE≈1/sqrt(N_g−1)：行业(SW L1, N_g 中位 124)→0.0902；概念(N_g 中位 73)→0.1179
> · 成本（本仓成本模型常量）：往返 0.10%(2023后底价) / 0.15%(2023前) / 0.20%(含 ILLIQ 冲击) / 封顶 0.75%
> 
> 【我算的 δ_min / T_req】
> · 桥：E[Δalpha] ≈ ΔIC × σ_cs(h)（权重标准化多空组合）
> · δ_min = 1 个往返成本；δ_min_IC(h) = 往返 / σ_cs(h)：
>     h=20: δ_min_IC=0.0157(含ILLIQ)，年化地板=2.52%；h=60: 0.0082，年化 0.84%
> · T_req ≈ (κ·σ_IC_g / δ_min_IC)²，κ=2（≈80% 功效/α=0.05）：
>     行业 h=20→132 日 / h=60→479 日；概念 h=20→225 日 / h=60→818 日
> 
> 【⚠ 概念轴新发现（一手）】概念成分表**只有 2026-09-12 那一天是全量 375 概念/16862 行**；
> 此后每天**只有 ~20 概念/~900 行**。⇒ 概念轴实际是「**一天全量 + 20 概念/日**」，不是「1 个月」。
> 且**无证据源侧有 PIT 概念历史**（只有当期标签）。
> 
> 【外部文献（本轮查到的）】
> · 亚组异质性：**分开逐层检验 ⇒ 功效低 + 一类错误膨胀**；正解 = 拟合**亚组×效应交互项**（池化自由度、
> 一次检验所有亚组、控 experiment-wise error）——⚠ 这条**独立印证**了 v2 的「随机效应 + 轴级 omnibus」
> · 多重检验 FWER：closed-Stouffer / maximin stepdown 是备选；面板**净网络截面依赖**下有专门 FWER 程序
> · MDE 依赖 power/α/ICC/多重校正；preanalysis + **聚合指数假设**能靠降维保功效
> 
> 【问题】
> 【Q1】⭐⭐⭐ v2 的闭检验树**是否已最优**？有没有**更好形状**（如：轴当随机效应做 single mixed model
>       一次估所有 τ²，直接替代「逐轴 Cochran Q」；或 hierarchical Bayesian 收缩）？给判据。
> 【Q2】⭐⭐ **T_req 算法对不对**？我用的日 IC 抽样噪声 ~1/sqrt(N_g·T) 随 T 白噪平均；⚠ 但 IC 是**重叠 h
>       日收益**上算的（相邻日共享 h−1 日）⇒ 有效样本可能 ≈ T/h。**这对 T_req 是乘 h 还是无关**？我标了
>       「T_req 是下界」——够不够，还是**严重低估**（差一个数量级）？
> 【Q3】⭐ δ_min = **1 个往返成本**是**对的锚**还是**太低**（应 = 成本 + 风险/复杂度余量）？我的 IC→收益桥
>       `E[Δalpha]≈ΔIC·σ_cs` 的常数对吗（是否应含 √3 或分位因子）？
> 【Q4】⭐⭐ 给定 T_req = 130~820 日、概念轴只有 20 概念/日且无 PIT ⇒ **最优响应是什么**？
>       A) 轴条件化因子搜索**整体不值得做**，转「异质性当股票特征」；
>       B) 只做行业轴（T_req 较小）；
>       C) 先建概念 PIT 历史，等 T_req 满了再测；
>       D) 其他。给判据，⛔ 别「看情况」。
> 【Q5】⚠ 有没有**致命缺陷**让整套设计不成立？（如：中性化已经把异质性减掉 ⇒ 在残差 IC 上测组间差异
>       **结构上测不出**；或组间方差的来源根本无法与「不同组承担不同风险」区分 ⇒ 是风险不是 alpha。）
> 【Q6】⚠ **什么观察会证明「按你判的做」是错的**？给可观测信号。
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
> · 本仓可引用反制：「凡声称稳健的来源，默认视为 regime 顺风，直到证明是结构性的」·
>   「未核就写未核」·「组合爆炸：可见阈值会被优化掉」·「一个不在自动通路上的断言=不存在」·
>   「代理量当锚点会双向错：能直接量就别用代理」·「优化类任务没有完成，只有停止」。

### 结论（`content`）

## 先判

**v2 不是最优。** 保留三件事：MDE/功效门、第三态、轴级 omnibus 再 stepdown 的顺序。  
但至少有 4 个错/不完整：

1. **逐轴 Cochran Q / DL τ² 不适合你的轴结构**：概念轴是多隶属于、重叠、非独立；行业轴也有同日共同风险。Q/DL 的独立研究假设不成立。应换/并到**单混合模型或分层贝叶斯**，至少要有 day FE + 重叠隶属随机效应。
2. **T_req 算法严重低估**：IC 用重叠 h 日收益，日历日 T 的有效独立样本 ≈ T/h。你的 T_req 若按日历日解释，要乘 h；κ=2 也不是 80% 功效/α=0.05 双侧，应约 2.8。合起来差一个数量级以上。
3. **δ_min = 1 个往返成本只是 break-even，不是经济阈值**。IC→收益桥常数取决于组合权重，不是固定 σ_cs，更不是 √3。
4. **概念轴无 PIT 是致命项**。不是“等 T 满”，是当前根本无法无 look-ahead 测历史概念异质性。

---

## Q1：v2 闭检验树是否最优？更好形状？

**判据：**

- 轴是否交叉/多重隶属？概念轴是，行业轴近似划分。  
- 组间是否独立？概念组重叠，行业组也有共同市场/风格冲击。  
- 组大小是否悬殊、精度是否不同？是。  
- 目标是 FWER 还是 FDR？你要 FWER，closed gate 仍应保留。  
- 是否同时搜很多因子？如果是，最大多重检验在“因子层”，不是“组层”。v2 没解决这个。

**结论：**  
对你这套结构，**单 mixed model / hierarchical Bayes 优于逐轴 Cochran Q / DL τ²**。但不要用它替代 MDE 门；MDE 门仍在前。

**可执行形状：**

日截面模型，比先算组 IC 再 Q 更好：

\[
r_{i,t\to t+h}=\alpha_t+\beta_t f_{i,t}+\sum_a\sum_{g\ni i}\gamma_{a,g,t} f_{i,t}+\epsilon_{i,t}
\]

其中：

\[
\gamma_{a,g,t}\sim N(0,\tau_a^2)
\]

- 行业轴：partition，一个 stock 属于一个行业。
- 概念轴：multi-membership，一个 stock 属于多个概念，不能当独立组。
- \(\alpha_t\) 是 day FE，吸收同日共同冲击。
- 先检验 \(H_0:\tau_a=0\)，再检验各轴 \(\tau_a=0\)。
- Bootstrap 必须按交易日分块，块长 ≥ h。
- 轴内显著后，再用 empirical Bayes/后验收缩组效应；若必须 FWER，再接 Romano-Wolf 或 bootstrap max-t。

**v2 何时够用：**  
轴少、组独立、无重叠、每组 N 大、只做少量因子。你这里不符合，尤其概念轴。

---

## Q2：T_req 算法对不对？重叠 h 日要乘 h 还是无关？

**不对。你的 T_req 是独立日历日假设下的数。IC 用 h 日重叠收益，日历日 T 的有效样本约为 T/h。**

若日 IC 噪声方差为 \(\sigma^2\)，重叠 h 日后：

\[
\operatorname{Var}\left(\frac{1}{T}\sum_{t=1}^T IC_t\right)\approx \frac{\sigma^2 h}{T}
\]

所以：

\[
T_{\text{calendar,req}}
\approx h\left(\frac{\kappa\sigma}{\delta}\right)^2
\]

你原来的：

\[
T_{\text{req}}\approx\left(\frac{\kappa\sigma}{\delta}\right)^2
\]

只是在数“非重叠 h 日窗口”时成立。你若把 T 当交易日，必须乘 h。

另外 **κ=2 不对**。α=0.05 双侧、80% 功效：

\[
\kappa \approx z_{0.975}+z_{0.80}=1.96+0.84=2.80
\]

即再乘约 \((2.8/2)^2=1.96\)。

粗算：

| 轴/h | 你的 T_req | 乘 h | 再乘 κ 修正 |
|---|---:|---:|---:|
| 行业 h=20 | 132 | 2,640 | ≈5,170 |
| 行业 h=60 | 479 | 28,740 | ≈56,300 |
| 概念 h=20 | 225 | 4,500 | ≈8,820 |
| 概念 h=60 | 818 | 49,080 | ≈96,200 |

如果比较两组差异，还要方差相加，约再乘 2；如果是 max over many groups，Romano-Wolf 临界值更大。  
所以：**不是“T_req 是下界”够不够的问题，是按日历日解释时错了一个数量级。**

**什么观察算我错：**  
算日 IC 的 ACF。若 lag 1 到 h−1 的自相关近似 0，且 block bootstrap 方差 ≈ 白噪方差，则重叠修正可忽略。否则我判对。

---

## Q3：δ_min = 1 个往返成本对吗？IC→收益桥常数对吗？

**δ_min = 1 个往返成本太低。**  
它是净收益为零的 break-even 线，不是经济显著线。真正阈值至少应：

\[
\delta_{\min} = \text{成本} + \text{风险补偿/融资} + \text{容量/冲击余量} + \text{模型不确定性余量}
\]

若只用 1 个往返成本，测出来也只能说明“可能刚好覆盖交易成本”，不能说明值得上线。

**IC→收益桥：**

\[
E[\Delta \alpha]\approx C\cdot \Delta IC\cdot \sigma_{cs}(h)
\]

常数 \(C\) 取决于你的组合构造，不是固定 1，也不是 √3。

举例：

- 权重 \(w_i=x_i/N\)，x 标准化：\(C\approx1\)。
- 归一化 gross=1：高斯下 \(C\approx \sqrt{\pi/2}\approx1.25\)。
- dollar-neutral gross=2：\(C\approx2.5\)。
- top/bottom decile 等权多空：\(C\approx3.5\) 量级。

所以你的桥只能用于粗筛。**可执行做法：**  
用实际组合构造回测，回归：

\[
R_{\text{net},t}\sim C\cdot \Delta IC_t\cdot \sigma_{cs}(h)
\]

估出 \(C\)。若 \(C\) 不稳定，就别用 IC 桥做经济阈值，直接看净 P&L 和换手成本。

---

## Q4：给定 T_req、概念只有 20 概念/日且无 PIT，最优响应？

**选 B，但 B 不是“概念也做一点”，而是：只做行业轴，且只在硬门满足的 h 上做。概念轴 kill。**

硬门：

1. PIT 可得？概念否。  
2. T_available ≥ T_req_corrected？概念 h=20/60 否；行业 h=20/60 按 Q2 修正也否。  
3. 成本后净收益阈值可事先定？否就别测。  
4. 多重校正后仍可行？否就进第三态。

按你的数据：

- **概念轴：C 否决。**  
  无 PIT + 只有一天全量 + 每日 ~20 概念 + 重叠隶属 + T_req 修正后几千到几万日。不是“等 T 满”，是结构性不可测。
- **行业轴：只保留短 h。**  
  例如 h=5 可能在 250–300 日历日量级边缘；h=20/60 直接第三态。
- 如果你的策略强制只看 h≥20，则 B 自动降级为 A：轴条件化因子搜索整体不值得做，转“异质性当股票特征”或放弃。

**一句话执行：**  
`concept = NO_PIT/KILL`；`industry = only h where T_req_corrected <= T_available and PIT industry available`；其余 `UNTESTABLE`，不是失败，也不是降级。

---

## Q5：有没有致命缺陷？

有，至少四个。

1. **概念无 PIT = 致命 look-ahead。**  
   用当期概念标签回测历史，不是异质性检验，是未来函数。

2. **中性化可能结构上抹掉你要测的东西。**  
   如果因子已按行业/市值中性化，那么行业间因子暴露差异被消掉。你只能测“行业内残差因子异质性”。  
   若收益也中性化，组间均值 alpha 也被消掉。  
   如果你的假设是“原始因子在不同组有效”，当前设计可能根本测不到。  
   修正：不要在异质性检验前按同一分组轴预中性化；应在同一模型里放 size/industry 控制 + group×factor 交互，并明确 estimand。

3. **同日股→组重指派置换，对概念轴不成立。**  
   概念组重叠，一个 stock 属于多个概念。简单重指派破坏：  
   - 每组大小  
   - stock 多隶属结构  
   - 行业/市值/流动性组成  
   - 概念内相关性  
   这会让 null 分布错，拒绝可能是组成差异，不是 alpha。  
   修正：条件随机化，保持 size/industry/liquidity bucket 和多隶属度；或者直接对 group effect 做按日 block wild bootstrap。

4. **重叠 h 日 + block bootstrap 块长不足 = 方差低估。**  
   块长必须 ≥ h，最好用 stationary bootstrap 期望块长 > h。否则 T_req、p 值全乐观。

另外，若你同时搜很多因子，**因子层多重检验没控**，这是“可见阈值会被优化掉”的直接来源。

---

## Q6：什么观察会证明“按我判的做”是错的？

按我上面的判断，反证信号：

1. **Q1 混合模型判错：**  
   用已知 τ² 的合成数据，逐轴 Cochran Q 与单 mixed model 的拒绝/不拒绝几乎一致；且概念重叠度 <5%、组间独立。则 v2 够用，我不该强推 mixed model。

2. **Q2 重叠修正判错：**  
   日 IC ACF 在 lag 1..h−1 全近似 0；block bootstrap 方差 / 白噪方差 ≈1。则乘 h 是错的。

3. **Q3 δ_min/桥判错：**  
   实际净多空回测中，`R_net` 对 `ΔIC*σ_cs` 回归斜率稳定在 0.95–1.05，且 1 个往返成本之上无额外风险/容量余量。则你的桥和 δ_min 够用。

4. **Q4 概念 kill 判错：**  
   你能找到真正 PIT 概念历史，日覆盖 ≥80% 目标概念，时间跨度 ≥ T_req_corrected，且无 look-ahead。则 C 可以重启。  
   或者行业 h=5 修正后 T_req 也 > 可得天数，且你只关心 h≥20。则 B 错，应选 A。

5. **Q5 中性化/置换判错：**  
   纯噪声合成收益 + 你的中性化 + 置换检验，在 5% 名义水平下拒绝率 ≈5%，且不同组组成下也 ≈5%。则中性化和置换不是致命缺陷。

6. **Q5 风险 vs alpha 判错：**  
   组间 IC 差异在加入 size、行业、beta、波动、流动性、动量等风险控制后仍显著，且 OOS 净成本后仍存在。则“只是风险补偿”不成立。

---

## 最终执行版

保留：

- MDE/功效门 → 第三态。
- Day FE + 按日 block bootstrap，块长 ≥ h。
- 轴级 omnibus 后再 stepdown。

替换：

- 逐轴 Cochran Q/DL τ² → 单 mixed model / hierarchical Bayes，行业 partition，概念 multi-membership。
- T_req → 乘 h；κ 用 2.8 起，多重校正另算。
- δ_min → 成本 + 风险/容量余量；IC 桥常数实测校准。
- 概念轴 → `NO_PIT`，不静默降级；除非拿到真 PIT，否则 kill。
- 行业轴 → 只做 T_req_corrected ≤ T_available 的 h；否则 `UNTESTABLE`。

**当前数据下最可能可执行的只有：行业轴短 h。概念轴不做。长 h 全部第三态。**

### 推理链（`reasoning_content`）

We need answer in Chinese. Need judge v2 design, δ_min/T_req algorithm. Need be critical not agreeable. Need address Q1-Q6. Need provide executable shapes / observations that prove wrong. Need not just "depends". Need account constraints. Need decide.

We need parse. User asks: previous v2 design: closed testing tree = MDE/power gate -> axis-level omnibus (inverse-variance weighted Cochran Q / DL tau^2, not F variance ratio) -> within-axis Romano-Wolf stepdown -> OOS+cost confirmation. Null via same-day stock->group reassignment permutation + block bootstrap by trading day. "not判" third state.

They measured:
- σ_cs(h): h=5 6.13%, 10 8.83%, 20 12.72%, 60 24.25% over ~260 days, ~6900 stocks/day.
- within-group daily IC sampling SE ≈ 1/sqrt(N_g−1): industry SW L1 median N_g 124 -> 0.0902; concept median N_g 73 -> 0.1179.
- costs roundtrip 0.10%, 0.15%, 0.20% incl ILLIQ, cap 0.75%.

Their δ_min/T_req:
- Bridge: E[Δalpha] ≈ ΔIC × σ_cs(h) (weight standardized long-short portfolio)
- δ_min = one roundtrip cost; δ_min_IC(h)= roundtrip / σ_cs(h):
 h=20: 0.0157 (incl ILLIQ), annualized floor=2.52%; h=60: 0.0082, annual 0.84%
- T_req ≈ (κ·σ_IC_g / δ_min_IC)^2, κ=2:
 industry h=20→132 days / h=60→479 days; concept h=20→225 / h=60→818.

Concept axis issue: only 2026-09-12 all 375 concepts/16862 rows; after daily only ~20 concepts/~900 rows. So "one day full + 20 concepts/day", not one month. No PIT concept history.

External lit: subgroup heterogeneity separate layer tests low power + type I inflation; correct fit subgroup×effect interaction; randomized effects + axis omnibus. Multiple testing FWER alternatives. MDE etc.

Questions:
Q1 v2 closed tree optimal? better shape (single mixed model axis random effect estimating all tau^2, hierarchical Bayesian shrinkage) Judging criteria.
Q2 T_req correct? IC overlapping h returns; effective sample maybe T/h. Does overlap multiply h? T_req lower bound enough or severe underestimate?
Q3 δ_min = 1 roundtrip cost correct anchor or too low? IC→return bridge constant correct? Should include √3 or quantile factor?
Q4 Given T_req 130-820, concepts 20/day no PIT, optimal response? A/B/C/D. criteria no "看情况".
Q5 Fatal flaws? e.g., neutralization removes heterogeneity so residual IC group differences structurally unmeasurable; group variance source cannot distinguish risk vs alpha.
Q6 What observations prove your recommendation wrong? observable signals.

Need craft.

Need reason deeply.

First, context single-machine A-share quant, factor evaluation layer daily full-market cross-sectional Spearman IC, only time aggregation. Default path neutralizes industry/market cap, so heterogeneity invisible. They want test subgroup heterogeneity of factor performance across industry/concept groups. Factor IC residual after neutralization? Need understand.

If default neutralizes industry and market cap, then factor values and returns? Usually neutralize factor exposures to industry/size before computing IC. If returns are not neutralized? If factor neutralized, IC within whole market still can vary by group due to residual factor performance in groups after removing industry/size mean. But if returns also industry-neutralized? Need clarify. They say default path neutralizes industry/market cap ⇒ heterogeneity not observed. If you neutralize factor by industry, then industry group mean of factor is zero by construction, but group-specific IC? The cross-sectional regression residual factor may still have within-industry variation. Computing IC by industry on neutralized factor vs raw returns: if returns contain industry mean returns, then any group difference in IC can be driven by industry return not factor. But if you also neutralize returns by industry? Then industry-level heterogeneity in alpha removed? Need assess fatal flaw.

They propose axis-level omnibus of group differences in IC; null via same-day stock->group reassignment permutation. If factor is neutralized by group, then under null group labels? Wait, same-day reassign stocks to groups. But factor neutralization uses actual groups; if reassign groups for null, you need recompute neutralization? If not, invalid. Also group size.

Another fatal: "同一日股→组重指派置换" for concept groups with non-PIT labels. Concept membership endogenous/time-varying. Permuting labels destroys size/industry composition? Need condition on industry/size? Need exchangeability. Groups not exchangeable due to size/industry/liquidity. If factor/return neutralized? Maybe.

Need answer Q1: Is v2 optimal? Probably not fully. Better: one mixed model/hierarchical Bayesian can be better if number of axes/groups and sparsity. But closed tree has advantages FWER strong. Need judge. Need specify executable shape: For each factor, model daily group-level IC estimates y_{a,g,t} = μ_t + b_{a,g} + ε; b ~ N(0, τ_a^2). Estimate τ² across axes jointly via hierarchical/mixed effects, then test τ_a=0 using score/LRT with parametric bootstrap/permutation, then shrink group effects for ranking/confirmation. But watch: if axes overlap (industry and concept not nested; stocks belong to multiple concepts), crossed random effects. Single mixed model: y_{i,t} = μ_t + u_{industry(i),t?} + v_{concept membership} + ... Need vector random effects. Use "multi-membership" for concepts. But daily IC per group not independent; do by date.

Closed testing tree: Should be "MDE gate" first? Need be careful: MDE gate based on T_req if T insufficient marks "cannot判". Good. But closed testing tree with omnibus then stepdown: closed testing usually starts with intersection null all axes? If axes are separate dimensions, a tree maybe not necessary; simple hierarchical gate. "Axis-level omnibus" per axis then within-axis. If multiple axes, to control FWER across axes need gatekeeper or closed testing. If just two axes industry/concept, could do global test of any heterogeneity across all axes, then axes. Single mixed model with variance components provides global test: H0 all τ²=0 vs any. Then if reject, per-axis τ². Then within axis group effects via empirical Bayes / Romano-Wolf. That may be better than separate Cochran Q per axis because: shares information, handles unbalanced N_g, overlaps, gives shrinkage, avoids multiple variance component tests. But if τ² small and groups many, Bayesian shrinkage can over-shrink; need decision criteria.

Need give criteria: If axes are crossed and group sizes vary, single mixed model/hierarchical Bayes is better. If axes are few and independent, closed tree is okay. If goal is FWER over group labels, Romano-Wolf after omnibus is valid. If goal is screening factors, FDR may be better. The "optimal" depends on loss; but user demands not depends. We can say under your constraints, v2 is not optimal; replace per-axis Cochran Q with one crossed random-effects/multi-membership model, but keep closed testing gate for FWER. Rationale: concept axis has only 20 concepts/day, many concepts, overlapping memberships; Cochran Q per axis treats concept groups independent and ignores overlap; DL τ² unstable with small k and varying N; inverse-variance weights using SE=1/sqrt(N_g−1) ignore time correlation and overlapping h; false precision. Mixed model with day fixed effects and group random effects can pool axes. But must be computationally feasible. Single machine? Crossed random effects with 6900 stocks, 375 concepts, 31 industries, 260 days. Could be large but manageable via block coordinate / lme4? Maybe not. We can propose "iterative variance component estimation" or "two-stage empirical Bayes".

Need Q2: T_req algorithm. Their formula T_req ≈ (κ σ_IC_g / δ_min_IC)^2. Need derive. They use daily IC sampling noise ~1/sqrt(N_g T) white noise averaged. But IC computed on overlapping h-day returns. Adjacent daily IC uses forward h period. Overlap induces autocorrelation up to h-1. Effective independent observations ≈ T/h, so variance of mean IC ≈ σ_daily^2 * h / T, not σ^2/T. Thus T_req multiplies by h (or factor depending on overlap). So their T_req severely underestimated if they used T as independent. Need quantify: If daily IC series autocorrelation ~ (1 - lag/h) for |lag|<h. Sum variance ≈ σ² * [T + 2∑_{k=1}^{h-1}(T-k)(1-k/h)]/T² ≈ σ² * h/T? Let's derive: mean over T days of overlapping h returns. Each day IC_t uses return from t to t+h. Correlation between IC_t and IC_s ≈ 1 - |t-s|/h for |t-s|<h (assuming stationary returns). Var(mean) = σ²/T [1 + 2∑_{k=1}^{h-1}(1-k/h)(1-k/T)] ≈ σ²/T [1 + 2∑_{k=1}^{h-1}(1-k/h)] = σ²/T [1 + 2((h-1) - (h-1)h/(2h)? compute sum (1-k/h)= (h-1) - (1/h) * (h-1)h/2 = (h-1) - (h-1)/2 = (h-1)/2. times 2 = h-1. plus 1 = h]. Yes Var ≈ σ² h/T. So effective sample T_eff = T/h. Thus T_req should be h times their formula if σ_IC_g is daily non-overlapping? Wait their σ_IC_g maybe sampling SE per day? They set T_req ≈ (κ·σ_IC_g / δ_min_IC)^2. Here σ_IC_g is per-day IC sampling SE? They used within-group daily IC sampling SE≈1/sqrt(N_g−1). Then T_req = (κ * 0.0902 / 0.0157)^2 = (2*5.745)^2 = 132. Yes. This assumes daily IC standard error and independent days. For h=20, overlapping returns, effective independent every ~h days, so T_req ≈ 132 * 20 = 2640 days for industry h=20. h=60: 479*60 = 28,740 days. Concept h=20: 225*20=4500; h=60: 818*60=49,080. But maybe wait: δ_min_IC(h) decreases with h? For h=60, δ_min_IC=0.0082, σ_IC=0.0902, T_req=479. Multiply by h? 28,740. That's >100 years. So severe. However annualized floor? h=60 annualized cost? They calculated annual floor = 0.0082? Wait 0.0082*? Let's check: δ_min_IC=roundtrip/σ_cs. For h=60, roundtrip 0.20%, σ_cs=24.25%, δ=0.00825. Annualized floor = 0.84%? They probably multiply by 252/60? 0.00825*4.2=0.03465? No. Hmm maybe annualized floor = δ_min_IC * σ_cs * (252/h)? Actually cost per trade 0.20%, if rebalance every h days, annual cost drag = 0.20% * 252/h. h=20 -> 0.20%*12.6=2.52%. h=60 ->0.20%*4.2=0.84%. Exactly. That is annualized cost floor. They separate δ_min_IC. Okay.

But T_req should use per-period IC noise and number of non-overlapping periods N_periods = T/h. If you have T days, number of independent h-day periods ≈ T/h. The daily IC computed overlapping has correlation up to h. So T_req in calendar days = h * (κ σ_IC_h / δ_min_IC)^2? Wait σ_IC_h: if you compute IC on h-day returns for each day, the cross-sectional sampling SE of IC per day may not change much with h? Actually IC per day for h-day return uses N_g stocks, noise ~1/sqrt(N_g). But the signal itself maybe. The mean IC over T days. Effective sample T/h. So T_calendar_req = h * (κ σ_daily / δ)^2. Yes.

But also overlapping returns inflate cross-sectional? No, cross-sectional SE per day unaffected by h if h return cross-section. But time correlation. So multiply by h.

However there is a subtlety: If the factor is evaluated daily with overlapping returns, the daily IC series has h-overlap. To estimate mean IC with precision δ, you can use daily overlapping observations. The variance of mean over T calendar days is σ² h/T. Thus required calendar T = h * (κσ/δ)^2. Yes.

If they already use σ_IC_g = 1/sqrt(N_g−1) as daily sampling SE but not including time variation; also need include time variance of true IC? The T_req formula for detecting mean IC difference? Actually σ_IC_g is SE of daily IC within group. If true group IC varies over time, the standard error of average IC includes both sampling and time variation. They ignore time variation; if IC volatility high, T_req larger. But maybe daily IC sampling SE dominates? For N=124, SE=0.09, very high. True IC std maybe similar. Need mention.

Also if using Spearman IC, sampling SE 1/sqrt(N-1) is under null of zero correlation. For non-zero IC, variance approx (1-ρ²)^2/(N-1)? Actually Spearman under bivariate normal has Var(r_s) ≈ (1-ρ²)^2/(N-1)? Wait Pearson Var(r) ≈ (1-ρ²)^2/(N-1). For ρ=0, 1/(N-1). For ρ=0.05, similar. So okay. But if group IC differences small, need Fisher z? Spearman IC bounded. But okay.

Q2: Also T_req formula uses κ=2 ~80% power/α=0.05. But for multiple groups/Romano-Wolf, κ should account for multiplicity. Axis-level omnibus has many groups; for detecting one group's IC > others, need more. κ for two-sided α=0.05 power 80% ≈ (1.96+0.84)=2.80, not 2. They say κ=2 ≈80% power/α=0.05? Actually for one-sided α=0.05, power 80%, zα=1.645, zβ=0.84, sum=2.485. For two-sided α=0.05, sum=2.802. κ=2 underpowered (~52%? Let's compute power for d=2σ: two-sided α .05 power = Φ(2 -1.96)=Φ(0.04)=0.516. One-sided = Φ(2-1.645)=0.639. Not 80. So κ=2 is wrong. For 80% power two-sided use κ≈2.8; for multiple testing use more. This makes T_req multiply by (2.8/2)^2 ≈1.96. So even without overlap, double. With h multiply huge. Need mention.

Also δ_min_IC = cost/σ_cs. But T_req for detecting ΔIC between group and overall? If test group-specific IC vs zero? Let's parse. They want detect heterogeneity: group IC differs. The effect size ΔIC. δ_min_IC = minimum economically meaningful IC. Then T_req to distinguish mean group IC from zero? But if testing difference between groups, variance of difference involves two groups: σ_IC_g^2 + σ_IC_ref^2. Their formula uses σ_IC_g only. If comparing to overall, maybe okay but need factor √2. If comparing many groups, max difference requires more. So T_req underestimated by factor maybe 2-4. Need mention.

Need Q3: δ_min = 1 roundtrip cost. Is it correct anchor? In quant, to be economically meaningful, alpha after cost must exceed costs plus risk/capacity/implementation uncertainty/turnover. If factor only generates exactly one roundtrip cost, net zero, not tradable. Should be > cost + margin. But for heterogeneity test, δ_min is minimum detectable *difference in IC* that would imply incremental alpha covering one roundtrip. If the goal is "is heterogeneity exploitable", you need net alpha > 0 after all costs and risk. One roundtrip cost is a lower bound, not an anchor. Need add risk premium / complexity / capacity / turnover. Also cost depends on turnover and holding period h; roundtrip cost per rebalance. If IC difference implies long-short portfolio with weights standardized, expected alpha per period = ΔIC * σ_cs? Need check bridge.

IC (Spearman rank correlation) between factor and forward returns. If you form long-short portfolio from factor quantiles, expected return of a zero-mean standardized factor portfolio? For Pearson correlation ρ, the return of a portfolio with weights proportional to cross-sectional standardized factor (demeaned, unit variance) is ρ * σ_cs? Let's derive. Let x standardized cross-sectionally: mean 0, variance 1. Portfolio weights w_i = x_i / N? Long-short dollar neutral. Return R_p = Σ w_i r_i. If w_i = x_i / Σ|x|? For long-short with weights sum abs = 1, expected return = cov(x,r)/E|x|? Hmm. The "alpha" per unit exposure? For weights proportional to x, total gross exposure = E|x|. If weights normalized to sum abs=1, expected return = ρ * σ_r / E|x|. For x normal, E|x| = sqrt(2/π)=0.798. If weights normalized to sum long=1 short=1? Then weights = x / (2 * sum positive x)? Expected return = ρ σ_r / (2 E[x^+])? Let's compute.

Common bridge: For long-short factor portfolio with weights w_i = (x_i - mean x)/Σ|x_i - mean x|? If x standardized to mean 0 variance 1, Σ|x| ≈ N * sqrt(2/π). If weights w_i = x_i / Σ|x|, then R_p = Σ x_i r_i / Σ|x|. Expectation ≈ N cov(x,r)/(N sqrt(2/π)) = ρ σ_r sqrt(π/2) ≈ 1.253 ρ σ_r. If weights w_i = x_i / N (unit gross per stock? sum abs = E|x|=0.798), then expected return = ρ σ_r. Many papers say long-short return ≈ IC * σ_cs if weights are standardized to unit risk (sum weights =0, variance =1?) Actually if w = x (mean 0, variance 1), R_p = Σ x_i r_i / N? Expected = cov(x,r) = ρ σ_x σ_r = ρ σ_r if σ_x=1. But this portfolio has gross exposure E|x|=0.798 per stock, total gross =0.798N, net zero. Not normalized. If you normalize to gross exposure 1, multiply by 1/E|x| = 1/0.798 = 1.253. So constant between 1 and 1.25. Also if you use rank IC and long-short quantiles (e.g., top/bottom decile), expected spread ≈ 2 * φ(z) / p? For top-bottom decile spread in normal, mean x in top decile = φ(1.28)/0.1=1.755, bottom=-1.755, difference=3.51. If x standardized, expected spread return = 3.51 * ρ σ_r? Wait correlation between x and r: E[r|x] = ρ σ_r x. Top-bottom average return diff = ρ σ_r (E[x|top]-E[x|bottom]) = ρ σ_r * 3.51. But portfolio weight top decile equal long, bottom short, gross exposure 2? If weights +1/0.1 for top? Let's be precise.

Their bridge E[Δalpha] ≈ ΔIC × σ_cs(h) (权重标准化多空组合). They assume weight standardized long-short portfolio. Need determine constant. If weights are cross-sectionally standardized (zero mean, unit variance) and invested with sum of absolute weights = 2? Let's derive standard: Let w_i = (x_i - \bar{x}) / σ_x / N? Then R_p = (1/N) Σ x_i r_i. Expected = cov(x,r) = ρ σ_x σ_r. If x standardized σ_x=1, expected = ρ σ_r. But this portfolio's weights sum to 0, and gross exposure = E|x| ≈0.798. If you normalize gross to 1 (sum |w|=1), then expected = ρ σ_r / E|x| ≈1.25 ρ σ_r. If long-short dollar neutral with sum positive=1 and sum negative=-1 (gross=2), then weights = x / (2 E[x^+]) = x / (2*0.399)=x/0.798 =1.253 x. Then R_p = 1.253 * (1/N) Σ x r? Wait if w_i = 1.253 x_i / N? Then sum positive = 1.253 E[x^+] = 0.5, not 1. Hmm.

Let's set N stocks. Weights w_i, sum w=0, sum |w|=2 (gross 2, long $1 short $1). For x standard normal, choose w_i = x_i / (N E[x^+])? Sum positive = (N E[x^+]) / (N E[x^+]) =1. Sum negative = -1. Sum |w|=2. Then R_p = Σ w_i r_i = (1/(N E[x^+])) Σ x_i r_i ≈ cov(x,r)/E[x^+] = ρ σ_r / 0.399 = 2.506 ρ σ_r. But if gross=2, return per dollar long? If gross=1, divide by 2 => 1.253 ρ σ_r. So constant depends on normalization.

Most factor IC bridge: expected return of top-bottom quantile spread ≈ IC * σ_cs * (spread in normalized factor between quantiles). For top decile vs bottom decile, factor spread = 3.51, but that's not just 1. If using continuous weights proportional to rank, constant around 1.25. If using long-short portfolio with unit beta and gross 2, constant can be 2.5. So their constant missing O(1) factor. But not √3 specifically. Where √3 might come from? If using equal-weighted top/bottom tertiles? Let's see. Top-bottom tercile (1/3) mean of standard normal top third: φ(0.43)/(1/3)? z=0.43, φ=0.364, /0.333=1.09. Bottom -1.09. Spread=2.18. If weights long top 1, short bottom 1, gross=2, return = ρ σ_r * 2.18. If normalized gross=1, =1.09. √3≈1.732. Not general. If using top/bottom half, spread=1.596. If using rank weights, E|x| etc. So constant not √3.

Need recommend: Do not use a single constant. Simulate actual portfolio construction and cost. For a given factor and group, compute actual backtest P&L with weights (e.g., rank-weighted long-short within group, industry/size neutral) minus actual costs. The IC bridge is only a heuristic. For δ_min, choose based on realized portfolio turnover and expected net Sharpe hurdle. Use cost + risk margin. If you must use bridge, make constant explicit: if weights w_i = (x_i - \bar{x})/(N \hatσ_x) then alpha ≈ ΔIC * σ_cs; if weights normalized to gross=1, multiply by sqrt(π/2)≈1.253; if top/bottom decile equal-weight, multiply by 3.51/2? Need not.

Q4: Given T_req 130-820 (but actually multiplied by h maybe 2600-50000), concept axis only 20 concepts/day and no PIT. Optimal response? Need choose A/B/C/D. Need decide. We must not say "看情况". We can give decision based on constraints. Need choose one. Which is best?

Let's evaluate. Industry axis: SW L1 has 31 industries, median N=124. Concept axis: full only one day, then 20 concepts/day, no PIT history. T_req for concept h=20 originally 225 days, h=60 818 days. But with overlap multiply by h -> 4500/49080 days. Without PIT, cannot construct historical concept membership. So concept heterogeneity testing is impossible now. Options:
A) Axis-conditioned factor search overall not worth doing, turn heterogeneity into stock feature.
B) Only industry axis (T_req smaller).
C) Build concept PIT history, wait T_req.
D) other.

Given concept no PIT and sparse daily, C is not viable unless you can reconstruct PIT concept history from external sources (not available) and wait decades. B: Industry axis T_req after correction: h=20 -> 132*20*~2 (κ/multiplicity) = 5280 days (~21 years). h=60 -> 479*60*2 = 57,480 days (~228 years). Even if use daily non-overlap? Wait h=20 T_req=132 days originally. But industry group IC with N=124, σ=0.09. To detect δ=0.0157, need T=132 independent days. But if using h=20 overlapping, effective T=132/20? Actually required calendar = 132*20 = 2640 days (~10.5 years). With κ=2.8 instead of 2, ~5174 days (~20.5 years). h=60 -> 479*60*1.96=56,000 days (~222 years). That's impossible. But maybe δ_min_IC for h=20 is 0.0157, annualized floor 2.52%. Is detecting 1.57% IC difference in industry groups over 10 years plausible? Maybe not. If you use h=5, σ_cs=6.13%, δ_min_IC=0.0326; T_req industry = (2*0.0902/0.0326)^2 =30.6 independent; *5=153 days; *1.96=300 days. Actually h=5 is much more feasible. They only computed h=20,60. For short holding h=5, T_req ~300 days. So maybe industry axis h=5 worth. But they focus h=20,60. Concept with h=5: δ_min_IC=0.0326; σ=0.1179; T_req=(2*0.1179/0.0326)^2=52.3 independent; *5=261 days; *1.96=512 days. But concept no PIT. So B for industry short horizons maybe. But Q4 asks given T_req=130~820日, concept only 20/day no PIT. Optimal response? If T_req as they computed (not corrected), concept h=20 225 days, h=60 818 days. But no PIT, can't do historical. Building PIT history requires years. So C not. B only industry axis. But if T_req corrected, even industry long horizon impossible, but short horizon maybe. The question says "给定 T_req = 130~820 日、概念轴只有 20 概念/日且无 PIT ⇒ 最优响应是什么？ A) 轴条件化因子搜索整体不值得做，转「异质性当股票特征」； B) 只做行业轴（T_req 较小）； C) 先建概念 PIT 历史，等 T_req 满了再测； D) 其他。给判据，⛔ 别「看情况」。"

Need choose. Since concept axis is structurally unmeasurable due to no PIT and sparse daily, not just low power. Industry axis has some data but T_req long if h=20/60; maybe not worth for those horizons. But the question's premise T_req 130-820, maybe industry h=20 132 days is feasible. Concept h=20 225 days but no PIT. If no PIT, can't even compute historical concept group IC. The only full concept snapshot is one day. So concept axis tests are impossible. Thus optimal response: B for industry axis only, stop concept axis until PIT exists; do not build PIT just for this unless business case. But "only do industry axis (T_req smaller)" seems reasonable. But if T_req corrected, industry h=20 is 2600 days, not feasible. However h=5 feasible. The option says "只做行业轴（T_req 较小）" not specifying horizon. So B. But also A? "轴条件化因子搜索整体不值得做，转异质性当股票特征" could be if industry T_req too long. But industry h=5 T_req ~300 days, so maybe worth. But their T_req 130-820 for h=20/60; 130 days is feasible. So B.

Need give criteria: If PIT concept history cannot be reconstructed without look-ahead, reject C. If industry axis T_req at target horizon <= available T (and after overlap correction), do B only. If not, do A. But they demand no "看情况". We can say: Given your numbers and no PIT, choose B with hard horizon constraint: only test industry at h where T_req_corrected <= available days; freeze h=20/60 industry; kill concept axis; do not build concept PIT unless you can buy/reconstruct PIT and commit to 5-10 years. But if after correction even industry h=20 T_req > available, then A. We need decide from given data. They gave T_req industry h=20 132 days. If we correct by h, 2640 days. They have near 260 days data. So not feasible. Thus maybe A? Wait they said "给定 T_req = 130~820 日" maybe they believe T_req. But we judge Q2 that T_req severe underestimate. So after correction, no axis at h=20/60 feasible with 260 days. For h=5 maybe not in Q4? They didn't give T_req h=5 but we can compute: industry h=5 T_req_corrected with κ=2: δ_min_IC=0.20%/6.13%=0.0326; σ=0.0902; independent T=(2*0.0902/0.0326)^2=30.6; *5=153 days. With κ=2.8: 300 days. They have 260 days. So h=5 industry borderline. Concept h=5 no PIT. So optimal response: A or B at h=5 only. The question includes T_req 130~820; if corrected, concept h=20 4500, industry h=20 2640. With 260 days, not enough. So "轴条件化因子搜索整体不值得做" for h=20/60. But h=5 maybe. The options: A) axis-conditioned factor search overall not worth, turn heterogeneity into stock feature. B) only industry axis. C) build concept PIT. D other. I think B might still be best because industry h=5 is feasible and industry PIT is available (SW L1 stable? Actually industry classifications have PIT? Need check A-share industry history? SW L1 historical membership? Usually industry classification is PIT if using vendor history; may have look-ahead if static current industry. But likely industry is available historically. The user didn't mention industry PIT issue. So B: only industry axis, at h where T_req corrected <= available; kill concept. If h=20/60 not feasible, restrict to h<=5 or declare不可判 for those. This is not "看情况" if we set rule.

Need Q5: Fatal flaws. Need identify if neutralization already removes heterogeneity. Let's analyze.

Default path neutralizes industry/market cap. If the factor is neutralized against industry and size, then the cross-sectional factor no longer has between-industry variation. If you then group by industry and compute IC within industry, you are using within-industry residual factor. This can still have industry-specific IC if the relationship between residual factor and returns varies by industry. But if returns are not neutralized, industry mean returns are present; within-industry IC can be affected by industry-level returns? Spearman IC within industry ranks stocks by residual factor and compares to raw returns. Raw returns include industry common component, which is constant within industry, so it doesn't affect within-industry rank correlation (adding constant to all group members doesn't change ranks within group). So industry mean return cancels in within-group IC. Thus it can detect differences in factor-return slope within industry. But if factor was neutralized by industry, the between-industry component of factor is removed. Heterogeneity in the between-industry component (e.g., factor works in industry A because industry A stocks have high factor) is removed. So you can only test within-industry residual factor heterogeneity. If your hypothesis is "factor performance differs by industry due to different within-industry efficacy", ok. If hypothesis is "industry-level exposure explains heterogeneity", neutralization kills it. Need state.

But more fatal: If you compute IC on residualized factor and residualized returns? If both factor and returns are neutralized by industry/size, then group-level mean differences in returns are removed. Testing group differences in IC may be testing residual covariance. But if the null permutation reassigns stocks to groups, the neutralization residual depends on group labels. If you reassign groups but keep residualized factor/returns, the permutation is invalid because residuals were computed under actual groups. You must recompute neutralization within each permuted assignment. If you only permute group labels for IC computation but use already neutralized factor, you break exchangeability. This is a potential fatal flaw. Need mention.

Also overlapping h and daily block bootstrap: Need use block bootstrap with block length >= h to preserve overlap. They mention block bootstrap by trading day, but if h=20, block length must be ≥ h or use stationary bootstrap with expected block length > h. If not, variance underestimated.

Also same-day stock->group reassignment permutation for concept groups: Concepts overlap and have varying sizes; permuting stock labels while preserving group sizes? Need. For industry, groups partition; for concept, stocks belong to multiple concepts. "股→组重指派" not well-defined for non-nested overlapping membership. You need permute concept membership matrix preserving each stock's number of memberships and each concept size, or use random graphs. Otherwise null wrong. This is serious. Also concept labels are endogenous (e.g., AI concept) and not PIT; same-day reassignment won't fix look-ahead if membership is post hoc. No PIT means any historical concept membership uses future information, causing look-ahead bias. That is fatal for concept axis.

Another fatal: Group variance sources cannot distinguish risk vs alpha. If industry A has higher IC because it has higher idiosyncratic volatility or different risk exposures, then a factor may appear to work better there, but it's compensation for risk. Without asset pricing model, you can't say alpha. But the design's OOS+cost confirmation may not solve. Need state: Heterogeneity in IC is not alpha unless it survives cost and risk adjustment. The omnibus tests only say "effect differs", not why. You can distinguish by: (1) test after neutralizing known risk factors (size, beta, volatility, liquidity, momentum, etc.); (2) test if group-specific returns are explained by group-specific risk premia; (3) check turnover/capacity. But if factor is already industry/size neutral, some risk removed.

Also "daily full-market one cross-sectional Spearman IC, only time aggregation" has low power for group-specific IC because group N median 124/73. Daily group IC SE ~0.09/0.12, huge. Need many days. Overlap h makes worse.

Need Q6: What observations prove recommendation wrong. Need give observable signals. For each recommendation. If we recommend: (1) replace per-axis Cochran Q with single mixed/hierarchical model; (2) T_req multiply by h and κ≈2.8; (3) δ_min > one cost, use actual portfolio sim; (4) choose B industry only at feasible horizons; kill concept until PIT. Need specify observations that would falsify.

Examples:
- If single mixed model gives materially different τ²/decisions than per-axis Cochran Q on same data, or if simulation shows Cochran Q FWER/power adequate and mixed model not, then my Q1 wrong.
- If daily IC autocorrelation estimated at overlapping h is negligible (e.g., ACF at lag 1..h-1 <0.05) or block bootstrap variance ≈ white-noise variance, then multiplying T_req by h is wrong. Observable: compute autocorrelation of daily IC series for each group/factor; estimate Var(mean) via block bootstrap with block length h vs T; if ratio ≈1, then overlap not issue.
- If actual long-short portfolio returns are ≈ ΔIC * σ_cs within 5% across h/quantile definitions, then constant missing is not material. If costs net out and one roundtrip is sufficient because factor implementation has zero extra risk/capacity, then δ_min anchor okay. Observable: backtest actual net alpha vs bridge; regression slope of portfolio returns on ΔIC*σ_cs.
- If industry h=5 T_req corrected > available and no industry PIT, then B wrong; if concept PIT can be reconstructed with point-in-time daily snapshots from a source and T_req corrected <= available (unlikely), then killing concept wrong. Observable: existence of PIT concept history with timestamps and coverage; actual T_req corrected <= available days.
- If neutralization is done on both factor and returns such that within-group IC differences are mechanically zero under permutations, then whole design invalid. Observable: permutation test null distribution not uniform; actual test rejects on pure noise synthetic data with same neutralization; or group ICs have zero variance across groups after neutralizing by group.

Need also provide "可执行形状". Need outline concrete pipeline.

Let's structure answer.

Potential answer sections:

0. Verdict:
- Not optimal. v2 is a decent gate but has at least 4 errors: T_req off by h (and κ/multiplicity), δ_min too low, per-axis Cochran Q not optimal for crossed/overlapping concept axis, concept PIT missing fatal.
- Under corrected math, concept axis is dead; industry only at short h; long h 不可判.

Q1:
- v2 closed testing tree: Good points: MDE gate, omnibus before stepdown, third state. Not optimal.
- Better shape: two-stage with one joint mixed model / hierarchical Bayes:
   Level 1: For each factor f, compute daily group IC y_{f,a,g,t} (or group effect via interaction factor×group in cross-sectional regression per day). Keep day fixed effects.
   Model: y_{f,a,g,t}= μ_{f,t}+ b_{f,a,g}+ ε, b ~ N(0, τ_{f,a}^2). For concept multi-membership: y for concept g uses stocks in g; model group effects with overlap; or model at stock-day level with random slopes: r_{i,t+h}=α_t + β_t f_{i,t} + β_{a,g(i),t} f_{i,t} + ... with random β across groups. Better: fit per-day cross-sectional regression with interaction f×group; get b_{g,t}; then estimate variance component across g,t. Single mixed model estimates all τ² jointly, handles unbalanced N_g via precision weights, shrinks group effects.
   Test: H0 all τ²=0 via score/LRT with parametric bootstrap by date; if reject, test each axis τ_a=0 using closed gate or hierarchical Bayesian credible intervals; then within axis use empirical Bayes shrunken effects + Romano-Wolf for selected groups.
- Judging criteria: Use single mixed model if axes crossed, concept overlapping, group sizes vary, many groups; use closed per-axis Q if axes independent, k per axis large, no overlap, and you need simple FWER. For your case, mixed model wins.
- But caution: single mixed model is not magic; with T=260 and h overlap, τ² estimates noisy. It should not replace MDE gate. Keep MDE.

Q2:
- Formula T_req ≈ (κ σ_IC / δ)^2 assumes independent daily IC. For overlapping h-day returns, adjacent IC_t correlate ≈ 1-|lag|/h. Var(mean over T days) ≈ σ² * h / T. Effective independent N_eff = T/h. Required calendar days = h * (κ σ_IC / δ)^2.
- Therefore their T_req is a lower bound only if you use non-overlapping h-day windows and T counts windows. If T counts calendar days with daily overlapping IC, multiply by h. For h=20: industry 132→~2640 days (plus κ correction); h=60: 479→~28,740; concept h=20: 225→~4,500; h=60: 818→~49,080. With κ=2.8 instead of 2, multiply ~1.96 more. With multiplicity, more.
- κ=2 is wrong for 80% power/α=0.05 two-sided; κ≈2.8. For FWER many groups, κ larger (or use simulated critical value).
- Also if comparing group to overall or max group, variance has factor √2 or more. So severe underestimate, likely >10x for h=20/60.
- Executable: compute ACF of daily IC per group; estimate T_eff = T / (1+2Σ(1-k/h)ρ_k); or directly block bootstrap with block length h. If ACF small, my claim falsified.

Q3:
- δ_min = one roundtrip cost is too low. It is a break-even floor, not a decision threshold. Need cost + risk premium + capacity/impact + model uncertainty + multiplicity. At minimum use N× cost where N maybe 2-3? But don't invent. Use actual net Sharpe hurdle: δ_min such that after cost expected net alpha > e.g. 0.5-1.0 annual Sharpe? But that's subjective. Under constraints, use cost + realized slippage + risk margin. The only honest anchor is the actual portfolio P&L net of costs and borrow/financing, not IC.
- Bridge constant: E[Δalpha] ≈ ΔIC × σ_cs only for a specific normalization. If weights w_i = (x_i-\bar{x})/(N σ_x) (sum weights 0, variance of weights =1/N? Actually per-stock weight), expected = ΔIC σ_cs. If weights normalized to gross exposure 1, multiply by E|x|^{-1} ≈1.253 for Gaussian; if top/bottom decile equal-weight, multiply by ~3.51/2? Need state not √3; depends on portfolio construction. Don't use √3 as universal. Executable: calibrate constant C by regressing actual long-short net returns on ΔIC*σ_cs over historical data; use C for your construction. If C stable, use it; if not, abandon bridge.

Let's refine bridge constants carefully to avoid errors.

Let x_i standardized cross-sectionally mean 0, variance 1. Let r_i return. Pearson corr ρ = E[x r]/σ_r. Spearman approx same. Consider portfolio weights w_i proportional to x_i. If w_i = x_i / N, then R_p = (1/N)Σ x_i r_i = ρ σ_r. This portfolio has sum w=0, gross exposure = (1/N)Σ|x_i| ≈ E|x| = 0.798. Not gross-normalized. If instead w_i = x_i / (N E|x|)? Wait if w_i = x_i / Σ|x_i|, then Σ|w|=1, R_p = (1/Σ|x_i|) Σ x_i r_i = (N/Σ|x_i|) * (1/N)Σ x_i r_i ≈ ρ σ_r / E|x| ≈1.253 ρ σ_r. So gross=1. For long-short with gross=2 (long $1, short $1), weights w_i = x_i / (N E[x^+])? Check sum positive: Σ_{x>0} x_i/(N E[x^+]) = (N E[x^+])/(N E[x^+]) =1. Sum negative = -1. Gross=2. R_p = (1/(N E[x^+])) Σ x_i r_i = ρ σ_r / E[x^+] = ρ σ_r /0.399 =2.506 ρ σ_r. So per gross=2. Per gross=1 divide by 2 =>1.253. So constant for dollar-neutral gross=2 is ~2.5. For top-bottom decile equal weight: long top 10% weight 1/0.1=10 per stock? If long $1 total, each top stock weight 10/N? Short bottom -10/N. R_p = (1/N) Σ_{top} 10 r_i - (1/N) Σ_{bottom} 10 r_i = 10 (mean_top - mean_bottom). E[r|x] = ρ σ_r x. Difference in means = 3.51. So R_p = 10 * ρ σ_r * (mean_top x - mean_bottom x)? Wait mean_top x = φ(z)/0.1 =1.755. mean_bottom = -1.755. Difference=3.51. But weights sum long=1 (10*0.1=1), short=-1. So R_p = 1 * mean_top return - 1 * mean_bottom return = ρ σ_r (1.755 - (-1.755)) = 3.51 ρ σ_r. Actually if long $1 total, average return of top decile is 1.755 ρ σ_r, short bottom return -1.755 ρ σ_r, spread =3.51 ρ σ_r. This is gross=2. Per gross=1 =1.755. So constant depends.

Thus bridge with weights standardized? If "权重标准化多空组合" ambiguous. If weights are cross-sectionally standardized to sum abs=1, constant ~1.25. If dollar-neutral gross=2, constant ~2.5. If decile spread, ~3.5. So their constant missing factor 1.25-3.5. Not √3. Need mention.

Also σ_cs(h): They use cross-sectional dispersion of h-day returns. If returns overlap? It's just cross-sectional std of h-day returns. For annualized, need scale. The bridge uses ΔIC * σ_cs(h) per h period. Then compare to roundtrip cost per rebalance. Okay.

Q4:
- Decision: B (industry only) with hard horizon/coverage constraints. Kill concept axis until PIT exists. Do not build concept PIT now unless you can acquire timestamped history and commit to T_req_corrected. Under corrected T_req, only test h where T_req_corrected <= available days; for you likely h=5 industry only; h=20/60 mark不可判. If no industry PIT or h=5 also fails, then A. But final choose B (with h=5 only). Wait question says "给定 T_req = 130~820 日、概念轴只有 20 概念/日且无 PIT ⇒ 最优响应是什么？" If we answer B, we must note after Q2 correction, their T_req for h=20/60 is not 130~820 but thousands. So B only for short h. But option B says only industry axis (T_req较小). That aligns. C not because no PIT and waiting impossible. A not because industry h=5 feasible. So B.

- Criteria: Use concept axis only if (i) point-in-time concept membership daily coverage ≥ e.g., 80% of concepts and (ii) T_available ≥ T_req_corrected for target h. Since false, reject C. Use industry if T_available ≥ T_req_corrected and industry membership PIT. If not, reject B. But we need not "看情况". We can state: Your current data: industry h=5 borderline feasible; h=20/60 no; concept no. Therefore implement B@h=5 only; all other axes/horizons third state. If h=5 not in strategy, then A. Hmm.

Q5:
- Fatal flaws:
  1. Concept no PIT = structural look-ahead. Cannot test concept heterogeneity historically. Any result invalid. Fatal for concept axis.
  2. Neutralization: if factor is neutralized by industry/size, between-group factor variation is removed. You are testing only within-group residual heterogeneity. If your hypothesis is about group-level efficacy, you may be structurally blind. If returns are also neutralized, group mean alpha removed. Need define estimand. Fix: test interaction on raw factor/returns with group fixed effects included, not on already group-neutralized residuals; or explicitly define within-group estimand and recompute neutralization under permutations.
  3. Permutation null invalid for overlapping concept membership and unequal group risk. Same-day stock→group reassignment must preserve group sizes, industry/size/liquidity composition, and multi-membership. If not, null rejects due to composition. For concept, overlapping membership makes "regroup" ill-defined. Fix: conditional randomization within size/industry buckets, or permutation of factor within day? But factor permutation changes cross-sectional ranks. Better: use wild bootstrap by date at group effect level.
  4. Overlap: block bootstrap must have block length ≥ h; otherwise variance underestimated. Fatal if ignored.
  5. Risk vs alpha: group IC differences may be risk compensation. Need neutralize known risk factors and test net alpha, not raw IC. But not necessarily fatal if OOS+cost confirmation.

Q6:
- Observables that prove my judgment wrong:
  For Q1: If mixed model produces same τ² decisions as per-axis Cochran Q on simulated data with known τ², and concept overlap ignored is negligible (membership overlap <5%), then simpler v2 is sufficient.
  For Q2: Compute autocorrelation of daily IC for each group. If lag1..h-1 ACF ≈0 or block bootstrap variance ratio ≈1, then overlap correction not needed. If T_req from non-overlapping h-day windows equals their formula, my multiply by h wrong.
  For Q3: Backtest actual long-short net returns. If regression of actual net alpha on ΔIC*σ_cs has slope between 0.95-1.05 across h, then bridge constant correct. If one roundtrip cost exactly equals break-even and strategy risk/capacity negligible, then δ_min anchor okay.
  For Q4: If you find a point-in-time concept database with daily history covering ≥T_req_corrected days and no look-ahead, then killing concept axis is wrong. If industry h=5 T_req_corrected > available and no other horizon, then B is wrong; A is right.
  For Q5: Synthetic test: generate pure noise returns, apply your neutralization and permutation. If test rejection rate ≈5% for all group structures, neutralization not fatal. If rejection >5% on noise, fatal.

Need also discuss "轴级 omnibus inverse-variance weighted Cochran Q / DL τ²" specifics. Potential errors:
- Cochran Q is for testing homogeneity of effect sizes across studies. Here groups have different N_g and time correlation. Inverse-variance weights using 1/sqrt(N_g−1) as SE? Wait for IC per group, SE = 1/sqrt(N_g-1). The variance of IC is ~1/(N_g-1). Inverse-variance weight = N_g-1. But groups are not independent; same day market factor induces common shocks. Cochran Q assumes independent groups. If you aggregate over time first, daily group ICs are correlated across groups due to market-wide factor. Need account cross-group correlation. DL τ² estimator assumes independent studies. This is a flaw. Mixed model with day fixed effects handles common daily shocks. Also concept groups overlap, so not independent. So v2's per-axis Cochran Q is invalid for concept axis and possibly industry due to common market shocks. Need mention. That supports Q1.

- "同一日 股→组 重指派置换" for omnibus: If you permute group labels within day, you can preserve common shocks? If you recompute group ICs under permuted labels, daily common shocks affect all groups similarly? For industry groups partition, permuting stocks to groups with same size may destroy size composition; if factor neutralized by size, okay? But common market return cancels? Within group IC uses raw returns; market return constant across all stocks, so doesn't affect within-group ranks? Wait if market return is same for all stocks on that day, adding constant to all returns doesn't affect within-group ranks. So daily common shock cancels in within-group IC. But cross-group correlations due to industry returns? Within-group IC for group g uses returns of stocks in g; if there is an industry-specific shock, it's constant within group, so doesn't affect within-group rank correlation. So group ICs might be independent across groups except common factor loadings? If returns have factor structure, within-group ranks can be correlated across groups if factor loadings vary within groups. So yes.

- "逆方差加权 Cochran Q / DL τ²" with group ICs: If each group's daily IC has SE ~1/sqrt(N_g-1), then inverse variance weight ~N_g. But group ICs are not estimates of a common effect with known within-study variance; there is also true between-group heterogeneity and time. DL tau² may be negative. Need hierarchical.

- "轴内 Romano-Wolf stepdown": Romano-Wolf controls FWER for multiple hypotheses. But if groups overlap (concepts), hypotheses not independent; Romano-Wolf can handle arbitrary dependence via bootstrap. But need bootstrap under null preserving overlap. Good.

Need mention "not F型方差比" - they correctly avoid F because groups have different N and heteroskedasticity. But Cochran Q also assumes independent normal errors. Mixed model better.

Need maybe give equations.

Let's plan final answer in Chinese. Desired oververbosity 5, but user asks complex. We can be thorough but not too huge. Need maybe use bullet/table. But final should be detailed enough.

Let's outline final:

Start with "结论先说" bullets:
- v2 未最优；概念轴现在不可做；T_req 严重低估；δ_min 太低；κ=2 错；有致命缺陷（概念无PIT、中性化估计量、置换/重叠）。
- 修正后：概念轴 kill；行业轴只保留短 h（如 h=5）且 T 校正；其余第三态。

Then Q1:
- 判据: axes crossed? overlapping? group sizes unbalanced? Then single mixed/hierarchical better than per-axis Q.
- Executable shape:
  1. Daily cross-sectional regression: r_{i,t→t+h} = μ_t + f_{i,t} * (β_t + Σ_a β_{a,g_a(i),t}) + ε. Extract β_{a,g,t} or compute group IC y_{a,g,t}.
  2. Model y_{a,g,t} = μ_t + u_{a,g} + ε; u ~ N(0, τ_a^2). For concept multi-membership: u_{a,g} for each membership; stock-level random slope with sum over concepts.
  3. Test τ=0 via score/LRT + date block bootstrap. Then axis τ_a=0. Then empirical Bayes shrunken group effects; Romano-Wolf on selected.
- Why better: shares info, handles overlap, day FE, unequal N.
- When v2 ok: few independent axes, no overlap, large k, simple.

Q2:
- Derive overlap. Formula. Table:
  axis h=20 original T_req; corrected calendar T (h*T_req); plus κ=2.8 factor ~2.
  Industry h=20: 132 → 2640; *1.96 ≈ 5170.
  Industry h=60: 479 → 28740; *1.96 ≈ 56300.
  Concept h=20: 225 → 4500; *1.96 ≈ 8820.
  Concept h=60: 818 → 49080; *1.96 ≈ 96200.
  Note if T_req already counts non-overlap windows, then no h multiply; but your T counts days and IC uses overlapping h returns, so multiply.
- κ correction. Also factor √2 for group difference. So severe underestimate.

Q3:
- δ_min = one cost is break-even, not min economic. Use net hurdle: cost + slippage + capacity + risk margin. If forced, multiple of cost; but better actual portfolio sim.
- Bridge constant: depends on weights. Examples: w=x/N => C=1; gross=1 => C≈1.25; dollar-neutral gross=2 => C≈2.5; decile spread => C≈3.5. Not √3. Calibrate C by regression. If C unstable, abandon.

Q4:
- Decision: B, but with hard constraints. Kill concept axis (no PIT, sparse, overlap, T_req corrected huge). Do not build PIT unless you can acquire timestamped history and T_available ≥ T_req_corrected for target h. Industry only at h where corrected T_req ≤ available. Given 260 days, likely only h=5 industry; h=20/60 = third state. If your strategy requires h≥20, then A. But final: B@short-h only; concept C rejected.
- Criteria: PIT coverage, T_available, multiplicity, cost. If any fail, third state/kill.

Q5:
- Fatal flaws list:
  1. Concept no PIT = look-ahead; fatal.
  2. Neutralization estimand: if factor (and returns) neutralized by group, between-group heterogeneity removed. You test only within-group residual. If that's not your hypothesis, structural blind. Fix: define estimand, do not pre-neutralize by same groups, include group FE/interaction.
  3. Permutation invalid for overlapping concepts and composition; need conditional randomization preserving size/industry/liquidity/multi-membership. Otherwise reject due to risk.
  4. Overlap and block length.
  5. Risk vs alpha: group IC差异 may be risk compensation; OOS+cost not enough if risk exposures differ.

Q6:
- Observables:
  - ACF/block bootstrap variance ratio ≈1 => Q2 wrong.
  - Actual net portfolio regression slope ≈1 => Q3 wrong.
  - Mixed model vs v2 decisions identical on simulations with known τ² and overlap => Q1 wrong.
  - PIT concept history exists with coverage and T_req_corrected satisfied => Q4 wrong.
  - Synthetic noise rejection rate ≈α under neutralization/permutation => Q5 neutralization/permutation not fatal.
  - Industry h=5 corrected T_req > available => B wrong, A.

Need also mention "共同约束" compliance:
- No daily monitoring: all gates automated.
- No human discretion: third state auto.
- No silent downgrade: if PIT missing, status NO_PIT not fallback.
- No fake data.
- "凡声称稳健..." etc. Maybe not necessary but can mention.

Need be careful with "T_req is lower bound" phrase. They ask: "我标了「T_req 是下界」——够不够，还是严重低估（差一个数量级）？" Answer: 不够. If you mean lower bound ignoring overlap, it's not a useful lower bound because it's off by h and κ. It's not just lower; it's wrong by factor h. For h=20/60,差一个数量级以上.

Need maybe compute effective T_req with their formula and h. Let's compute precisely:

Given their T_req:
Industry h=20 132.
Corrected calendar days = h * T_req = 20*132 = 2640.
κ correction: (2.8/2)^2 = 1.96. 2640*1.96 = 5174.4.
If multiplicity for many groups, κ maybe 3.5? Then factor (3.5/2)^2=3.06 -> 8078. But we can mention.

Industry h=60: 479*60=28,740; *1.96=56,330.
Concept h=20: 225*20=4500; *1.96=8820.
Concept h=60: 818*60=49,080; *1.96=96,197.
If comparing two groups, multiply by 2: ~10k-190k. If max over many groups, more.

But wait, their T_req formula uses σ_IC_g = 1/sqrt(N_g-1). For industry N=124, σ=0.0902. δ_min_IC h=20=0.0157. κ=2. T=(2*0.0902/0.0157)^2=132. If we multiply by h=20, T=2640. But is that correct for detecting group IC difference from zero? Suppose true IC = δ_min_IC. Daily IC noise σ=0.0902. Over T=2640 days, mean IC std = σ * sqrt(h/T) = 0.0902 * sqrt(20/2640)=0.0902*0.087=0.00785. Then 2*std=0.0157. Yes. So to detect δ=0.0157 with κ=2, need 2640 days. So correct.

But if you use non-overlapping h-day windows, you have T_windows = T/h = 132 windows. Mean IC over 132 windows std = σ/sqrt(132)=0.0902/11.49=0.00785. Same. So T_calendar = h * T_windows. Yes.

However, note that daily IC computed on h-day overlapping returns: each day's IC uses a different h-day forward return. If you average all T days, you are not just averaging independent windows; but the variance reduction saturates at h. So yes.

Need maybe mention if h large, you can also use overlapping returns but adjust via Newey-West with lag h. The T_req in calendar days is h times.

Q3: annualized floor calculation: They say h=20 δ_min_IC=0.0157, annualized floor=2.52%. That is just roundtrip cost * 252/h. But if you require net alpha > cost, yes. But δ_min_IC to annualized alpha? E[Δalpha] per h = ΔIC * σ_cs. For h=20, σ_cs=12.72%, δ=1.57% gives 0.20% per 20d. Annualized simple =0.20%*252/20=2.52%. So that's cost. If you need risk-adjusted, add.

Need maybe mention "σ_cs(h)" measured over 260 days. But for T_req, you need cross-sectional dispersion of h-day returns; if h=60, overlapping windows? They measured near 260 days, h=60 gives many overlapping windows? σ_cs is cross-sectional per day, not time. It's okay. But if using 260 days, for h=60 you have 260 daily observations of 60-day forward returns, overlapping; cross-sectional dispersion estimate per day may be okay, but time variation may matter.

Need Q1: "轴级 omnibus（逆方差加权 Cochran Q / DL τ²，⛔ 非 F 型方差比）" - We need judge if Cochran Q / DL τ² correct. It is for meta-analysis. But here groups are not independent studies. Inverse variance weights from N_g ignore time correlation and overlapping h. DL τ² can be negative and unstable with many groups and small k? Actually k = number of groups per axis: industry ~31, concept up to 375. DL τ² with 31 groups okay but if N_g varies. But concept overlapping: groups not independent. Also groups share stocks. Cochran Q assumes independent effect sizes; overlap violates. So not optimal. Single mixed model with multi-membership better.

Need perhaps mention "closed检验树" shape. The current tree: MDE gate -> axis-level omnibus -> within-axis Romano-Wolf -> OOS+cost. If axes are industry and concept, to control FWER across axes, you need a global omnibus across all axes first? Or closed testing across axes. Their tree may not control FWER across axes if they do separate axis omnibus and then within-axis. If they treat axes as separate families, maybe okay. But if searching factors, need factor-level multiple testing too. They didn't mention factor-level FWER across many factors. "组合爆炸：可见阈值会被优化掉" suggests many factors. Need mention: The biggest multiple testing is across factors, not just groups. v2 as described only controls within-axis group differences for one factor? If evaluating many factors, need a gate at factor family level. Otherwise data mining. So v2 not optimal. Add: Need pre-registered factor set or factor-level FDR/FWER. Otherwise "visible threshold optimized away". This is important. Their design: "因子评价层：每日全市场一个横截面 Spearman IC，只做时间聚合." They may evaluate many factors. The closed tree should include factor-level multiplicity. If not, fatal.

Also "OOS+成本确认" after Romano-Wolf: If OOS used to confirm, it should not be used in discovery; need nested CV / split. They mention OOS+cost confirmation. Need specify: use purged/embargoed walk-forward with h embargo to avoid leakage. Otherwise OOS contaminated by overlapping h. This is another fatal if not. Add under Q5.

Need maybe give "可执行形状" for T_req and gates:
- Pre-register factor list, axes, horizons, δ_min.
- For each factor/axis/h, compute daily group IC panel y_{g,t}.
- Estimate autocorrelation / block bootstrap variance. Compute MDE = κ * sqrt(Var(mean IC under null)). If MDE > δ_min => status UNTESTABLE.
- Only if MDE <= δ_min, run mixed model/omnibus.
- Then stepdown.
- Then OOS net P&L with purged blocks length h.
- Status: reject/accept/untestable. No silent fallback.

Need maybe answer Q6 with "如果这些观察出现，我错".

Let's formulate final answer elegantly.

Potential final structure:

```
先给判词
1. v2 不是最优。保留 MDE 门和第三态；改 per-axis Cochran Q -> 单混合/分层模型；概念轴现在应 kill。
2. T_req 不对：要乘 h，κ=2 也要改。你的 130~820 变成 2.6k~96k 日历日量级。
3. δ_min 只是 break-even，不是经济阈；IC→收益桥常数取决于权重。
...
```

Then sections.

Need be precise with "Cochran Q / DL" vs "mixed model". Maybe mention "单 mixed model 一次估所有 τ²" is better but not automatically; need judge:
- If axes are crossed/multi-membership, yes.
- If you need strict FWER closed testing, still use closed gate on top of mixed model.
- If you have only 2 axes and no overlap, per-axis Q is simpler and maybe adequate.
For your case: industry partition + concept multi-membership overlap; mixed model wins.

Need maybe include formula for mixed model:
\[
r_{i,t\to t+h} = \alpha_t + \beta_t f_{i,t} + \sum_a \sum_{g\ni i} \gamma_{a,g,t} f_{i,t} + \epsilon_{i,t}
\]
\[
\gamma_{a,g,t} \sim N(0,\tau_a^2)
\]
Then test \(\tau_a=0\). But this is per day; if \(\gamma\) varies by t, then random effects by group and maybe group×time. Alternatively first compute group IC:
\[
\widehat{IC}_{a,g,t} = \text{Spearman}(f_{i,t}, r_{i,t\to t+h})_{i\in g}
\]
Model:
\[
\widehat{IC}_{a,g,t} = \mu_t + u_{a,g} + e_{a,g,t},\quad u_{a,g}\sim N(0,\tau_a^2),\quad e\sim N(0, s_{a,g}^2)
\]
For overlapping concepts, \(u\) shared among overlapping groups? Actually if concept groups overlap, group effects are not independent; a stock belongs to multiple concepts. Better at stock level. But two-stage with group IC and covariance due to overlap: use block bootstrap/mixed model with known overlap. Mention.

Need maybe include "Romano-Wolf stepdown after omnibus" is okay if bootstrap under null preserves overlap and day blocks. But if using empirical Bayes shrinkage, you can't feed shrunken effects into Romano-Wolf? Actually you can use hierarchical model posterior probabilities/credible intervals. But if you need FWER, use bootstrap of unshrunken effects.

Q4: Let's decide final recommendation: "B，但只做行业轴，且只在 h 使 T_req_corrected ≤ 可得的 PIT 天数；对你现在，h=20/60 直接第三态，h=5 可试。概念轴 C 否决。" If the question expects one of A/B/C/D, answer B. But note if h=20/60 only, then A. To avoid seeming equivocal, say: "选 B；不是全做，而是行业轴短 h。若你的目标 horizon 只能是 h≥20，则 B 降级为 A。C 直接否决。" But they said don't "看情况". Maybe present as decision rule with current data: B for h=5; A for h≥20. But is that "看情况"? It's conditional on horizon. They gave h=20/60. If only those, then A. Hmm.

Let's re-read Q4: "给定 T_req = 130~820 日、概念轴只有 20 概念/日且无 PIT ⇒ 最优响应是什么？ A) 轴条件化因子搜索整体不值得做，转「异质性当股票特征」； B) 只做行业轴（T_req 较小）； C) 先建概念 PIT 历史，等 T_req 满了再测； D) 其他。给判据，⛔ 别「看情况」。"

They give T_req 130~820. They ask given that. If T_req is 130~820, industry h=20 132 days is feasible. Concept h=20 225 days but no PIT. So optimal: B, only industry. Because concept no PIT, C too slow. A too broad. So answer B. But we also found T_req correction makes h=20 2640. They may have set T_req as given for decision. But they ask Q2 separately. We can say after Q2 correction, the premise changes. Under their uncorrected T_req, B; under corrected, only B for short h, else A. But they want not "看情况". We can be decisive: "选 B，但附硬条件：只做行业轴，且只保留 T_req_corrected ≤ 可得天数的 h。按你实测，h=20/60 不满足；所以如果你只关心 h≥20，B 自动变为 A。概念轴 kill。" This is a decision algorithm, not vague. But might be seen as D. Hmm.

Maybe final answer: "Q4 选 B（行业轴），但把 h=20/60 从 B 里删掉；概念轴选 kill。若你的策略强制 h≥20，则选 A。判据是 T_req_corrected ≤ T_available 且 PIT 可用。你的数据：concept 不满足任何 h；industry 只有 h=5 可能满足。因此执行形状 = B@h≤5，A for h≥20." This is nuanced but decisive.

Need ensure we don't violate "⛔ 别「看情况」". We can frame as: "不是看情况；这是硬门。当前数据下：concept 全灭；industry h=5 做，h=20/60 不做。" That is concrete.

Q5: "致命缺陷" maybe the biggest: concept no PIT. Also "中性化已经把异质性减掉". Need answer directly: If default path neutralizes industry/size on factor, then testing industry heterogeneity on same factor is not entirely impossible if you define within-industry residual; but if you expected between-industry heterogeneity, it's structurally unmeasurable. If you also neutralize returns, group mean alpha removed. So yes, potentially fatal if estimand is raw factor. Fix: Do not pre-neutralize by the grouping axis for heterogeneity tests; include group fixed effects/interaction in the same model. But then you must control size/industry risk. So best: test interaction on raw factor but include size/industry controls as covariates, not residualize ex ante. Or define both: raw heterogeneity and residual heterogeneity. If raw passes but residual fails, it's risk/composition not alpha.

Also "组间方差来源无法与风险区分": Yes, IC difference can be risk. Need test net alpha after risk adjustment and cost. But if your goal is just heterogeneity of IC, it's descriptive; for alpha, need risk model. Not necessarily fatal but must label.

Q6: Provide table of "观察算我错". Could be bullets.

Need also mention "κ=2 ≈80% power/α=0.05" is wrong. Let's compute power for κ=2 two-sided α=0.05: power = Φ(2 - 1.96) + Φ(-2 -1.96)? ≈0.516. For one-sided =0.639. So not 80. Use 2.8 for two-sided. For 80% one-sided use 2.49. If using Romano-Wolf, critical value >2.8. So T_req multiply.

Need maybe mention "δ_min_IC(h) = roundtrip / σ_cs(h)". This is correct if E[Δalpha] = ΔIC * σ_cs. But if σ_cs(h) is cross-sectional dispersion of returns, and IC is Spearman, the bridge uses Pearson IC. Spearman IC is correlation of ranks. If returns are normal, Spearman and Pearson differ by factor? Spearman correlation ≈ (6/π) arcsin(ρ/2) ≈ ρ for small. For small IC, same. For larger, slight. Not major. But if using rank IC, the portfolio weights are ranks, not standardized normal. Constant different. Need mention: Spearman IC → rank-weighted portfolio constant is not σ_cs exactly. For small effects, okay; for δ_min~0.01, small. So fine.

Need also mention "annualized floor" not directly relevant to T_req. If h=20 cost 0.20% per 20d, annual 2.52%. To detect that, need T_req. But if you require annual 5% net, δ_min higher, T_req lower. So δ_min choice determines T_req. If δ_min too low, T_req too high. If you raise δ_min to cost+margin, T_req decreases. But economically meaningful threshold should be higher, making tests easier? Wait T_req ∝ 1/δ_min^2. If δ_min is too low, T_req is overestimated (harder). But they ask δ_min too low or correct? If δ_min too low (break-even), T_req is conservative (requires more days) to detect break-even. If you require higher economic threshold, T_req smaller. But if you want to avoid false positives, you might set δ_min higher. So "δ_min = one cost too low" means you're testing for break-even, which is not economically meaningful; you might spend time detecting something that has zero net value. But T_req would be larger, so not a false positive, just irrelevant. If you instead set δ_min = cost + margin, T_req decreases. But you need ensure margin.

Need clarify: "δ_min 太低" means threshold for economic significance is too low; it will declare a difference worth acting on even if net zero. It also makes T_req longer. So both issues.

Need maybe mention "成本封顶 0.75%" - if costs can be 0.75%, δ_min should use worst-case or distribution? For capacity, use expected cost at target AUM, not cap. One roundtrip 0.20% maybe too optimistic if ILLIQ. Use realized cost distribution.

Need final answer not too long? Desired oververbosity 5. But user asks many details. We can produce ~3000-4000 Chinese words. That's okay.

Let's now draft final in Chinese.

Need ensure no "附和". Use direct "不对", "错", "不够".

Let's write.

Potential final:

```
先判：v2 不是最优，且有一个结构性致命项（概念无PIT）。你的 T_req 不是下界，是错在独立假设；对 h=20/60 至少乘 h，κ 还要 2→2.8，所以差 >10 倍。δ_min=1往返成本只是 break-even，不是经济阈值。IC→收益桥常数取决于组合权重，不是 √3。
```

Then sections.

Let's include formulas.

Q1 details:
```
判据：
- 轴是否交叉/多重隶属？是 -> 单 mixed/hierarchical。
- 组间是否独立？否 -> Cochran Q/DL 不成立。
- 组大小是否悬殊？是 -> 逆方差权重需精度加权，但 Q 仍错。
- 目标 FWER 还是 FDR？要 FWER -> closed gate on top.
```
Then shape.

Q2:
```
Var(mean IC) ≈ σ² h / T. T_req_cal = h (κ σ / δ)^2.
κ: two-sided α=.05, power .8 -> 2.8.
表.
```
Maybe table:

|轴/h|你的T_req|乘h|再乘(2.8/2)^2|
|...|

Compute:
Industry h20: 132 -> 2640 -> 5174
Industry h60: 479 -> 28740 -> 56330
Concept h20: 225 -> 4500 -> 8820
Concept h60: 818 -> 49080 -> 96197

If comparing two groups multiply by 2: industry h20 ~10348, etc. If max over many groups, more.

Q3:
```
δ_min = cost + risk/capacity margin. One cost is break-even.
Bridge C:
w=x/N -> 1
gross=1 -> 1.25
dollar-neutral gross=2 -> 2.5
decile spread -> ~3.5
```
Maybe avoid too many constants. Just say calibrate.

Q4:
```
选 B，但 B = 行业轴且只做 T_req_corrected ≤ T_available 的 h。按你的数据，concept 全灭；industry h=5 可能，h=20/60 第三态。若策略只要 h≥20，则 A。C 否决。
```
Need maybe say "不是看情况，这是硬门". Good.

Q5:
List fatal.

Q6:
List observations.

Need also mention "共同约束" maybe at end:
- All gates automated: MDE gate outputs TESTABLE/UNTESTABLE/NO_PIT.
- No silent downgrade: if concept PIT missing, status NO_PIT, not fallback to 20 concepts.
- No daily monitoring: computations nightly, human only for threshold pre-registration.

Let's craft final now.
