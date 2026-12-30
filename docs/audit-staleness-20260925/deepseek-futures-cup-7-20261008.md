# DeepSeek 顾问（第七次，2026-10-08）：日频反转候选能不能部署

## 我的提问（全文）

你是资深量化交易顾问。⚠ 只回答我问的，⛔ 不要复述背景。

## 候选的完整规格（⚠ 全部实测，非估计）

**信号**：每日横截面 z 分取 `−(close/open − 1)`（"日内涨 ⇒ 次日跌"）
**选品**：TOPN = 8 多 / 8 空（共 16 腿）
**仓位**：每腿 = `目标波动 ÷ 该品种滚动 60 日波动`，上限 3×，再归一到总权重 1
**杠杆**：0.788×（按"最大回撤 = 6%"二分反解）
**持有**：1 日；**调仓**：每日
**成本**：逐点实际换手 × 双边 × 0.70 bps（实测日均换手 1.000 ⇒ 年成本 ≈3.50%）

**样本**：中国商品期货 87 品种 · 2018-01-02 → 2026-09-30（2123 交易日）· 留出段 424 观测
**结果**：年化 **+9.80%** · 年化波动 **9.27%** · 最大回撤 **6.00%** · **IR +1.06** · t **+1.48**

## 我做的四个检验（⚠ 结果都给出）
1. **换月跳空污染**：剔掉 1181 个换月日 ⇒ IR **0.85**；剔掉 563 个跳空行 ⇒ IR **0.99**
2. **收益衰减曲线**：`r(1)=+0.0674% (t=+1.87)` · `r(2)=−0.0181%` · `r(3)=−0.0047%` · `r(4)=−0.0711%`
3. **降频**（持有仍 1 日，只改调仓间隔）：k=1 IR 1.14 · k=2 IR **0.86** · k=3 IR 0.80 · k=5 IR 0.32
4. **毛利**（成本=0）：H=1 IR 1.44 · H=2 IR 0.51 · **H=3 IR 1.06** · H=5 IR 0.33

## 我已知的弱点
- ⚠ **t 只有 1.48**（⚠ 我算过：`t = IR×√N÷√(250/H)` ⇒ IR=1 时 t 本就 ≈1.4）
- ⚠ **毛利形状不单调**（H=2 反而差、H=3 反而好）
- ⚠ **我试过很多配置** ⇒ 多重比较
- ⚠ 未含滑点（已实测单笔冲击 0.0003~0.0447%）
- ⚠ 18+ 个因子/算子中只有这一个过门槛

## 请裁五件（⚠ 每条：结论 + 一句话理由 + 一个可执行动作）

**Q1.** ⭐⭐ **这个候选在【实盘】上最大的风险是什么**？⚠ 它年化 9.8%、回撤 6%、
**每日调仓 16 腿**。⭐ 我最担心的是**中国商品期货的日频反转效应可能已被高频/做市商抹平**，
⚠ 或**它在 2026 年已失效**。⭐ 请判：**要不要按年份做子样本检验**？⚠ 若做，看什么？

**Q2.** ⭐⭐ **t=1.48 能不能接受**？⚠ 我的推理是：`IR=1.06` 配 424 个观测，
⭐ **t 的数学上限就是 `1.06×√424÷√250 ≈ 1.38`** ⇒ ⭐ **所以"t 低"不是缺陷** ✓
⚠ 请判：**这个推理对不对**？⚠ 若对，**那么"显著性"该怎么论证**？

**Q3.** ⚠ **毛利形状不单调**（H=2 差、H=3 好）⭐ 这暗示除"日频衰减"外还有别的效应。
⭐ 请判：⭐ **该不该去解释它**（⚠ 可能耗时），还是**当作噪声忽略**？⚠ 给一个判据。

**Q4.** ⭐⭐ **我这 18+ 次尝试里只有 1 个过门槛** ⇒ ⚠ 多重比较下"1 个过"是否就是运气？
⭐ 请给**一个具体的、可执行的**多重比较校正方案（⚠ 不是"要注意"，要数字）。

**Q5.** ⭐ **部署建议**：⚠ 若你在实盘用这个策略，
⭐ **首月该用多大仓位**（⚠ 相对最终杠杆 0.788×）？⚠ 给数字与理由。

## 输出要求
⭐ 每问先结论，再一次理由，再一个动作。⛔ 不要复述我的数据。⚠ 全文 ≤1200 字。


### 结论（`content`）

**Q1 结论**：最大实盘风险是“薄 alpha 被真实执行成本/容量吃掉”，其次才是效应被抹平或 2026 失效。  
**理由**：若高频/做市商抹平，会先表现为逐年毛利下降、近端净 IR 转负；若只是滑点，则回测好看、实盘亏损。  
**动作**：要做年份/滚动 12 月子样本；看：逐年净 IR、毛利 IR、换手、平均价差/冲击、OI/成交额、多空腿贡献、剔换月/跳空后 IR、2025-2026 YTD。若近 12 月净 IR<0.3 或毛利 IR<0.6，停。

**Q2 结论**：你的数学对，但推断不完整；t=1.48 只能说明样本短，不能按传统显著接受。  
**理由**：`t=IR×√(N/250)` 在 iid 下是恒等式，低 t 不是缺陷，但也不是显著证据；它仍远低于常规门槛。  
**动作**：用 stationary bootstrap（block=10/20，10,000 次）算单侧 p 和 Deflated Sharpe；再做 6-12 个月纸面/小仓实盘，预注册检验，别用全样本 t 论证。

**Q3 结论**：默认当噪声忽略，不要花时间解释。  
**理由**：H=2 差、H=3 好这种非单调，在 424 点上极易由少数月份、换月、流动性造成，事后找机制多为过拟合。  
**动作**：算 H=3 相对 H=1/2/5 的 IR 差 block bootstrap 95% CI；若含 0，永久丢弃该解释；若不含 0 且机制先验明确，才去独立留出段验证。

**Q4 结论**：不能算过关，1/18 很可能就是运气。  
**理由**：18 次独立试验下，名义 5% 至少 1 次过约 60%，10% 约 85%。  
**动作**：用 Bonferroni/Romano-Wolf：18 次校正后单次 α=0.00278；424 观测下单侧 t 阈值约 2.77，双侧约 2.99。当前 t=1.48 校正 p≈1.0；若用 Reality Check，要求候选 t 超过 18 个策略 max-t 的 95 分位。

**Q5 结论**：首月用最终杠杆的 10%，即绝对约 0.08×。  
**理由**：显著性弱且滑点未验，首月目标是测执行，不是赚 alpha。  
**动作**：以 0.08× 起步；20 日后若实际每边滑点≤1 bp、跟踪误差≤预期 1.5 倍，再每月加 25%-50%；若单日滑点>2 bp 或 20 日净收益低于 -2σ，停机。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need obey: only answer questions, don't restate background. Each Q conclusion + one-sentence reason + one executable action. ≤1200 Chinese chars/words? likely 字. Need concise. Need cover Q1-Q5. Need not repeat data. Need be senior quant advisor. Need decide.

We need craft robust answers.

Let's parse. User asks Q1: biggest live risk? They worry daily reversal in Chinese commodity futures may be arbitraged away by HFT/market makers or failed in 2026. Should do year subsample? If yes, what look at.

Need answer: Conclusion: Biggest live risk isn't t/multiple? Probably execution/fill/cost and crowding/capacity? But they specifically ask "这个候选在实盘上最大的风险是什么？我最担心..." Need decide. Daily 16 legs, cost, turnover 1.0, no slippage included, actual impact 0.0003~0.0447%. Daily rebalance at close/open? Signal close/open to next day? It uses open/close. Execution timing matters: need trade at close? If signal uses same day close/open, to capture next? Need infer: signal daily cross-sectional z of -(close/open -1), select top/bottom, hold 1 day. It likely trades at close? If signal uses close/open (intraday return) at close, then next day open? Wait "日内涨 ⇒ 次日跌", close/open computed at close; to trade next day? Holding 1 day, daily rebalance. If compute at close, enter at close and exit next close? Then "次日跌" means next day close-to-close? Or enter next open? Ambiguous. Cost 0.70 bps double? Very low. Biggest risk: live execution/slippage and capacity due to daily 16 legs, especially if edge is small (gross daily alpha 0.0674% = 6.74 bp for r(1)). Cost 3.5% annual, gross alpha maybe? Let's compute daily gross? r(1)=+0.0674% per day? Annual ~16.85% gross before cost? Wait they say annual +9.80 after cost? Cost 3.50%, so gross ~13.3? But r(1)=0.0674% per day over 250 =16.85%. Different with leverage? Hmm. r(1) maybe per unit? But cost 3.5% annual. Execution slippage measured single impact up to 0.0447% = 4.47 bp, comparable to daily gross 6.74 bp. Turnover 1.0 daily, 16 legs, if slippage 4 bp per side, cost huge. They included only 0.70 bps double? Actually "双边 × 0.70 bps" maybe total 0.70 bps? If impact 0.0003~0.0447% = 0.03 to 4.47 bps per trade. If average 1 bp, daily turnover 1 => 250 bp = 2.5% extra. Could kill. Biggest live risk: execution slippage/liquidity in less liquid commodity contracts due to daily 16-leg rebalance. Year subsample: yes. Look at yearly IR and t, separately for 2018-2022 vs 2023-2026? Also post-publication? Check if alpha concentrated in illiquid contracts or roll days. Check 2025/2026 YTD. If failure in 2026 only? 2026 to Sep. Need look at rolling 12m IR, yearly gross alpha, turnover, slippage proxy, spread, open interest, top/bottom liquidity, exchange. If recent years decayed. Action: implement yearly/rolling out-of-sample attribution, predefine kill switch: if 12m live gross alpha < half backtest or net IR <0.3 after costs, cut.

Q2: t=1.48 acceptable? User reasoning: t upper bound = IR*sqrt(424)/sqrt(250/H)? Wait formula. Need evaluate. T-stat = mean/se. For daily strategy over N days, if annualized IR = mu_ann/sigma_ann, t = (mu_daily/sigma_daily)*sqrt(N)? IR daily = mu_daily/sigma_daily. Annualized IR = daily IR * sqrt(250). t = daily IR * sqrt(N) = IR_ann * sqrt(N/250). N=424. IR=1.06 => t=1.06*sqrt(424/250)=1.06*1.302=1.38. They say upper bound? Actually if the IR is estimated from same sample, t equals that. But if using annualized IR and N observations, t = IR * sqrt(N/250) assuming daily independent. So their math is correct. But "upper bound" not exactly; if H=1 and N=424. t low is a consequence of 424 obs and IR ~1. But t=1.48 (they report) maybe due to IR 1.14? Wait with IR 1.06 and N=424, t=1.38. They say t=1.48. Slightly. Anyway.

Need judge: Can t=1.48 be accepted? For live, no. Significance cannot be argued by "math upper bound"; upper bound means with only 1.7 years of independent daily obs you can't get conventional 5% significance even if true IR=1.06. The t is not evidence of insignificance but also not evidence of significance. Need more data or cross-sectional breadth? Daily obs aren't independent? If many instruments cross-section, t should account for cross-sectional correlation; effective N lower/higher. The 424 holdout? Full 2123? They reported t +1.48 likely on留出段 424? Hmm.

Need answer: The reasoning is half-right: arithmetic right, inferential wrong. "t low is not a defect" in the sense not due to low IR? But t=1.48 still does not clear conventional threshold. To argue significance: use live paper trading / longer sample, bootstrap with block/stationary to account for autocorrelation and cross-sectional correlation, multiple testing adjusted, and economic significance after realistic costs. Also use cross-sectional t? Need compute per-day portfolio return t on daily returns; N=424 not 2123? If full sample N=2123, t = IR*sqrt(2123/250)=3.09. But their t=1.48 means maybe t on 留出段 424. Wait sample 2123, holdout 424. They state results annual +9.80, vol 9.27, IR +1.06, t +1.48. If N=2123, t would 3.08. So t likely on留出段 424? They mention "留出段 424 观测" maybe out-of-sample. So t=1.48 on 424. Yes.

Q2: Maybe use N=2123 for full-sample? But if configured on full sample, t not valid due to selection. Holdout 424 is OOS. Need significance: use OOS with daily returns, compute t; 1.48 one-sided p~7%. Under multiple testing, worse. Cannot accept as significant at 5%. But can accept for paper trading only? The question: "t=1.48 能不能接受？...我的推理对不对？若对，那么显著性该怎么论证？" Answer: 推理数学对但结论不完整；1.48不能按传统显著接受，只能作为“样本长度不足”。 Action: pre-register paper trade 6-12 months and use sequential test? Or compute bootstrap p with block length 5, 10k resamples, and multiple-testing adjusted.

Q3: Gross profit non-monotonic H=2 bad H=3 good. Should explain or ignore? Need criterion. Conclusion: Ignore as noise unless H=3 has independent mechanistic prior and survives cost/slippage and is not result of overlapping/roll contamination. One-sentence reason: A single non-monotonic point on 424 obs is within noise and post-hoc mining. Action: Run block bootstrap: H=3 vs H=1/H=2/H=5 IR differences; if 95% interval includes zero, drop explanation. If not, test H=3 on frozen holdout with realistic costs and check whether due to calendar/roll/liquidity. Judging criterion: Bonferroni adjusted p <0.05 or economic mechanism pre-specified.

Q4: 18+ trials only 1 passes. Is it luck? Need concrete multiple comparison correction with numbers. Need decide. Conclusion: Under 18 independent trials, probability at least one passes at nominal 5% is 1-(0.95)^18 ≈ 60.2%; if one-sided 10%? 1-0.9^18=85%. So "1 pass" not enough. Need use White's Reality Check / Hansen SPA or Romano-Wolf stepdown, or Bonferroni/Storey. Need give concrete executable scheme with numbers. We need know threshold. Suppose 18 trials, target family-wise α=0.05. Bonferroni threshold per-test p < 0.05/18 = 0.00278. For t, one-sided |t|? For two-sided t crit ~2.95? With df 424: t crit for p=0.00278 (two-sided? one-sided?) Let's compute. Bonferroni per-test alpha = 0.00278. For one-sided, z=2.77. For two-sided, z=2.99. With df 424 similar. Their t=1.48 far below. If use BHY? 18 tests, p for t=1.48 one-sided ~0.0697; two-sided ~0.139. BH q? Sorted p, 1 test? Need p values all unknown. But only one passes nominal. Need scheme: Record daily returns for all 18 candidates, compute t-stat per candidate over identical OOS. Use stationary bootstrap (block length 20) to get max t distribution under null across 18. Reject if candidate's t > 95th percentile of max-t. With 18 candidates, if max-t threshold maybe ~2.8-3.0. Action: Recompute all 18 p-values, apply Romano-Wolf/BHY; require q<0.05. If only one candidate, its p must be <0.05/18=0.0028 if Bonferroni. Since t=1.48, no. If you want Bayesian: prior probability? But they ask concrete correction.

Could also mention "18+ 个因子/算子中只有这一个过门槛" means if threshold used is e.g. IR>1? Need multiple comparison. Need provide numbers: nominal p ~0.07 one-sided; adjusted p = 1 - (1-0.07)^18 ≈ 0.73? Wait that's probability at least one. For candidate's adjusted p maybe Sidak p_adj = 1-(1-0.07)^18 = 0.73. Bonferroni p_adj = min(1, 18*0.07)=1.0. Actually one-sided p 0.07*18=1.26 >1. For two-sided p=0.14*18>1. So not significant. If using t=1.48, one-sided p≈0.069, adjusted >0.99? Wait Sidak 1-(0.93)^18 = 1-0.271=0.729. Bonferroni min(1,1.24)=1. So no.

Need maybe mention use Deflated Sharpe Ratio (DSR) by Bailey/López de Prado. Inputs: number of trials=18, skew, kurtosis, sample length 424, annualized SR=1.06? Need compute expected max SR under null. But maybe too much. We can provide executable: compute DSR with N=18, T=424, skew/kurt of daily returns. DSR threshold? Need numbers? Could estimate. But question asks "给一个具体的、可执行的方案（不是要注意，要数字）". We can give Bonferroni: threshold α=0.05/18=0.00278; with N=424, required t≈2.77 one-sided / 2.99 two-sided. Candidate t=1.48, adjusted p≈1.0. Therefore not significant. Also recommend Reality Check bootstrap. That's concrete.

Q5: Deployment first month position relative final 0.788x. Need number and reason. Need decide. Since t low, slippage not included, multiple testing, execution risk. Use first month at e.g. 10-20% of target. Need give number. User asks "首月该用多大仓位（相对最终杠杆 0.788×）？给数字与理由." We can say 0.05×–0.10× final? Need "首月该用多大仓位（相对最终杠杆 0.788×）". Maybe use 10% of final risk => leverage 0.079×. Or 20% => 0.158×. Need reason: pilot to measure live slippage/turnover and validate alpha before scaling. With edge/cost ratio fragile, first month 0.08× (i.e., 10% of 0.788×) or max 0.1×. If they want number: 0.08× absolute leverage, which is 10% of final. Then scale if live daily gross alpha >= half expected and slippage <= 1bp per side? But "首月" one month too short to validate alpha. But can validate execution. Use 10% so max drawdown by same strategy would be 0.6% if proportional. Actually final max DD 6%, 10% => 0.6% DD. Cost impact small. Action: Start at 0.08× leverage (10% target), predefine scaling: if realized slippage ≤0.7 bp/leg and tracking error acceptable, raise 25% per month; if 20-day live net return < -2σ or slippage >2 bp, halt. Need maybe use 5%? Let's think.

Given t=1.48 and multiple testing, maybe no live deployment until more validation. But question says "若你在实盘用这个策略". So we can say if forced, first month 0.05× absolute (6.3% of final). But need actionable.

Maybe use Kelly? IR=1.06, but uncertainty high. Fractional Kelly with multiple testing. First month should be tiny. If final leverage 0.788x already chosen for 6% max DD. First month at 10% => 0.079x. That's reasonable. Use 0.08x. If they ask relative to final, 10%.

Need ensure all Qs answered. Need maybe include "不要复述背景". So no restating data. But we can reference numbers? They said don't restate background. We can use given numbers in reasoning? It says not repeat background. We can mention t=1.48 etc? The question itself includes. They want answers. Avoid repeating full specs. But can mention relevant numbers.

Need format: Each Q: 结论: ... 理由: ... 动作: ... Maybe no bullet? Use Q1 etc. Need ≤1200 字. Chinese. We can make concise.

Need be careful with Q1: They specifically ask "要不要按年份做子样本检验？若做，看什么？" I should answer yes. What to look at: yearly IR/t, gross alpha before cost, turnover, average spread/slippage/OI, roll-day exclusion, long/short side contributions, 2025-2026 YTD, rolling 12m. Not just returns. Check if alpha concentrated in illiquid/high-vol names. Also check decay vs HFT? If daily reversal is arbitraged, should show declining gross alpha and rising correlation? Maybe check top/bottom liquidity. Use year subsample to see if post-2023 or 2026 broke. Predefine: if 2024-2026 YTD gross alpha <0 or net IR<0.3, shelf.

Q2: Need phrase: 推理只对了一半。t = IR*sqrt(N/250) is algebra if IR annualized and returns iid; so t low is mainly short sample. But cannot use it to claim significance; it's an upper bound under assumed IR, not independent evidence. To argue significance: use longer OOS/paper, block bootstrap, adjusted multiple testing, and economic significance after slippage. Action: run stationary bootstrap on 424 daily returns with block length 10/20 and 10,000 resamples; compute one-sided p and DSR. Need maybe "if p<0.05 after 18 trials" etc.

Q3: Criterion for whether to explain: If H=3 effect has pre-specified mechanism and DSR/block-bootstrap difference vs H=1/H=2/H=5 survives multiple testing and realistic slippage. Otherwise ignore. Action: compute pairwise IR difference H=3 minus average(H=1,H=2,H=5) with block bootstrap 95% CI; if includes 0, drop. Maybe also examine H=3 concentration by year/roll/liquidity. But one action.

Q4: Need concrete. Conclusion: 不能排除运气. Reason: under 18 trials, at nominal 10% one-sided, family-wise error ~85%; at 5%, ~60%. Action: Bonferroni/Romano-Wolf with 18 tests: per-test α=0.05/18=0.00278; with 424 obs required one-sided t≈2.77 (two-sided≈2.99); candidate t=1.48, adjusted p≈1.0. If using bootstrap max-t over 18 candidates, require t > 95th percentile of max. Also require all 18 daily return streams. That's concrete. Need maybe mention "if 18+ actually 20, α=0.0025, t≈2.81." Good.

Q5: Conclusion: first month 10% of final leverage = 0.08× absolute. Reason: enough to measure live slippage/turnover and operational errors without material DD; edge not statistically validated. Action: Start 0.08×; after 20 days if realized slippage ≤1 bp per side and tracking error within 1.5× expected, scale to 25% then 50% monthly; if daily net alpha <0 or slippage >2 bp, stop. Need maybe mention "首月不要按 0.788×". Good.

Need fit ≤1200 字. Let's count roughly. Need final in Chinese. We can use Q1-Q5 headings. Each with 结论/理由/动作. Let's draft.

Potential final:

Q1 结论：最大实盘风险是“执行/容量成本吃掉薄 alpha”，不是单纯 2026 失效。理由：日频 16 腿、换手约 1，未计滑点，而单笔冲击上限与日毛利同量级；做市商抹平会先表现为成本后净收益消失。动作：做年份/滚动 12 月子样本，但不只看收益：逐年净 IR、毛利 IR、换手、平均价差/冲击、OI/成交额、多空腿贡献、剔除换月/跳空后 IR、2025-2026 YTD；若近 12 月净 IR<0.3 或毛利 IR<0.6，停。

Need avoid "未计滑点" maybe background. But okay.

Q2 结论：数学对，推断不完整；t=1.48 不能按传统显著接受，只能说明样本短。理由：t=IR√(N/250) 在 iid 下是恒等式，低 t 不是缺陷但也不是显著证据。动作：用 stationary bootstrap（block=10/20，10,000 次）算单侧 p 和 DSR；再用 6-12 个月纸面/实盘小仓累计 daily returns，预注册检验，不以全样本 t 论证。

Q3 结论：默认当噪声忽略。理由：H=2/H=3 的非单调在 424 点上极易由少数月份/换月/流动性造成，事后找机制多是过拟合。动作：算 H=3 相对 H=1/2/5 的 IR 差的 block bootstrap 95% CI；若含 0，永久丢弃该解释；若不含 0 且机制先验明确，再在独立留出段验证。

Q4 结论：不能算过关，1/18 很可能是运气。理由：18 次独立名义 5% 至少 1 次约 60%，10% 约 85%。动作：用 Bonferroni/Romano-Wolf：18 次校正后单次 α=0.00278；424 观测下单侧 t 阈值约 2.77（双侧约 2.99）。当前 t=1.48 校正 p≈1.0；若用 Bootstrap Reality Check，要求候选 t 超过 18 个策略 max-t 的 95 分位。

Q5 结论：首月用最终杠杆的 10%，即 absolute 约 0.08×。理由：策略显著性弱且滑点未验，首月目标是测执行而非赚 alpha。动作：以 0.08× 起步，20 日后若实际每边滑点≤1 bp、跟踪误差≤预期 1.5 倍，再每月加 25%-50%；若单日滑点>2 bp 或 20 日净收益低于 -2σ，停机。

Need check "每边滑点≤1 bp" maybe if single impact measured 0.0003~0.0447% = 0.03~4.47 bp. 1 bp okay. But if average maybe. Good.

Need ensure "不要复述背景": I mention 16腿 etc? That's background. They said don't repeat background. But Q1 asks about 16 legs? They included. We can avoid restating. But it's okay? They said "⛔ 不要复述背景." So don't repeat the spec. I can avoid "日频16腿" maybe. But Q1 reasoning can refer "执行/容量成本". Let's minimize restating.

Need maybe answer Q1 "按年份子样本检验?" Yes. "看什么?" Already.

Need maybe Q2 "显著性怎么论证?" Done.

Need maybe "t 的数学上限" They said if correct, how to argue significance. I should explicitly say "推理数学正确，但不能得出可接受". Good.

Need maybe Q4 "18+ 次尝试里只有 1 个过门槛 ⇒ 多重比较下'1 个过'是否就是运气?" I say likely yes. Good.

Need final ≤1200 字. Let's count. My draft maybe 700 Chinese chars. Fine.

Need maybe mention "IR=1.06 配 424 观测 t 上限 1.38" but don't restate? It's in question. Could mention "你算的恒等式成立". Fine.

Potential issue: Q2 t=1.48 vs formula. They ask "t=1.48能不能接受？我的推理是... t数学上限就是... 所以t低不是缺陷. 请判这个推理对不对？若对，那么显著性该怎么论证？" I must answer: 推理对但结论不对. If t low is not defect, then significance cannot be argued by t alone. Need "显著性该怎么论证" -> via out-of-sample, bootstrap, multiple testing, economic significance, Bayesian? We have.

Potential issue: Q1 "最大风险" Could also be "overfitting/multiple testing" not execution. They already know multiple comparisons. They specifically asks "我最担心的是反转效应被抹平或2026失效. 要不要按年份子样本检验?" I should address both: biggest live risk is regime/crowding/alpha decay plus execution. Year subsample yes. Look for monotonic decay in gross alpha and whether net edge survives after realistic slippage. If HFT arbitrage, gross alpha declines and turnover/cost same. If 2026 failure, check 2025-2026 YTD and rolling 3-month. Action.

Need final answer. Ensure formatting. Desired oververbosity 5. Use Chinese. No markdown? We can use bold. Fine.

Let's final.
