# DeepSeek 咨询②（2026-10-02）：**PEAD 预注册参数网格** —— 用数据侧实测攻击草案

> ⚠ 提问已**抽象化**（⛔ 不含项目内部名/id、⛔ 不含凭据）。
> ⭐ 承接咨询①（它已推翻我的构念：YTD 同季相减 ⇒ 二阶差分）。
> ⭐ 本轮把**二阶差分载体实测数 + 数据侧约束**喂回去，请它**冻结或攻击**参数。

## 我的提问

```
你是资深**量化研究（A股）+ 计量/回测口径**专家。请深度思考，
**只给结论，不超过 1700 字**，⛔ 不展示推理过程。
⚠ **若我的参数网格有缺陷，直接说，⛔ 不要顺着我。**

## 背景（承接上一轮）

一个 A 股研究仓库要**第一次真跑** PEAD（盈余公告后漂移）检验。
上一轮你已纠正我：**累计(YTD) EPS 的「同季相减」得到的不是「单季意外」**，
而是累计期间的同比增量，且 Q2/H1、Q3/9M、Q4/FY **量纲不同**；
正确构念 = **二阶差分（单季化）**：
  单季 S_q = V_q − V_{q−1}（V=年内累计，q=1 时 S_1 = V_1）；
  意外 Δ_q(t) = S_q(t) − S_q(t−1)。
你另给的约束：收缩 SUE + 横截面中性化（**中性化后消失 ⇒ 判代理，不叫 PEAD**）；
统计须 **NW t(lag=60) ≥ 2.5 ∧ (年,月,行业) 聚类 t ≥ 3 ∧ 按公告月 block bootstrap 95% CI 不跨 0
∧ 扣费后可交易版同号**；T+1 涨停须报**三版**；载体实现选**独立事件脚本**；
做完判据 = **预注册脚本 + JSON 字段齐全，闭条不要求显著**。

## 我**新测**的数（⛔ 非转述）

**载体（二阶差分口径，需 4 点：q/t、q−1/t、q/t−1、q−1/t−1）**：
**162,918 个 (股票,报告期)** / **5,405 只** / **2017–2026**
（分季 Q1 42,763 · Q2 42,755 · Q3 38,551 · Q4 38,849）。
⚠ 对照：只做「同季同比」(一阶差分, 2 点) 的老口径 = 164,734 ⇒ **二阶差分只少了 1.8K**
（即「年内的上一个季度」几乎总在库）。

**事件在日历上的集中度**（按真实公告日月份）：
4月 **72,066**(44.2%) / 8月 **41,654**(25.6%) / 10月 **38,500**(23.6%) ⇒ 三者 **93.4%**；
其余月 ≤ 8,856。**约 93% 挤在 3 个月**。

**数据侧约束（新发现）**：
- **没有一个合适的宽基指数**：库里只有 沪深300(2002起) / 中证1000(2014起) / 创业板指(2010起) 等，
  ⛔ **没有中证全指、没有中证500**。⚠ 指数成分问题让我倾向**自算「全市场当日等权均值」**当基准。
- **ST 标记**：库里有个**已废弃的死列**（值域只有 {空, 0}，**从没写过 1**）；
  另有一张**日频估值表**带**活 ST 列**（0: 1,065 万行 / 1: 61.6 万行）⇒ 可用它做剔除。
- **前复权日线** 2016-01-04 起约 1,150 万行；`涨跌幅` 列 **max = 9900.0**（脏值，非新股）
  ⇒ 我担心尾部污染。
- **行业分类空值 21.7%**（申万一级）。
- 基本面表另有 **扣非净利润**（`deducted_net_profit`，也是年内累计）与 **BVPS** 可用。

## 我的参数网格草案（请逐条批 / 冻结）

**P1 信号**：Δ_q(t) 如上。
**P2 标准化**：收缩 SUE —— z = Δ / σ̂，σ̂ = 0.5·σ_firm(过去 8 个同季 Δ) + 0.5·σ_pooled(同季全样本)。
  ⚠ 我算过：**加「过去 8 个同季 Δ」这个门槛会把载体从 16.3 万砍到很小**（需 5 年历史）
  ⇒ ⭐ **我想退回「Δ / |BVPS|」或「Δ / P」**，但怕退化成**低价/小市值代理**。
**P3 收益**：基准 = 全市场当日**等权**均值（自算）；AR = r − bench；
  主窗口 **[+1, +20]**，稳健 **[+1,+1] [+1,+5] [+1,+60]**；**同股 60 日内只留首个事件**（防重叠）。
**P4 组合**：按 SUE 分 5 组，多空 = Q5 − Q1，**等权**，日再平衡 ⇒ 日历时间日收益序列。
**P5 统计**：NW t(lag=60) + (年,月,行业) 聚类 t + 公告月 block bootstrap 95% CI；阈值同你上轮给的。
**P6 中性化**：对 log(市值)/log(P)/换手/动量/行业 取残差；**中性化后消失 ⇒ 判代理**。
**P7 三版**：全事件 / 剔（T+1 一字涨停·停牌·ST）/ 可执行含费（佣金万2.5双边+印花税0.05%卖出+滑点0.1%）。
**P8 脏值**：剔 |涨跌幅| 超板块带宽者（10%/20%/5%ST）与首日/复牌。
**P9 前视审计**：断言任何 t 用的公告日 ≤ t；因子在公告日+1 才可用。
**P10 一个我自己加的诊断**：看**公告日当天(0)** 的 AR —— 若显著异于 0，
  说明披露发生在**盘前或提前泄露**，则「+1 锚」需重新评估。

## 请只给结论，回答：

**(1)** ⭐ P2 标准化：加 8 季历史 σ 会让载体大幅缩小。**保载体**与**不退化**之间，
   有没有**第三条路**？如果只能选，「Δ/|BVPS|」和「Δ/P」哪个更不容易变成低价代理？
   ⚠ 直接用**扣非净利润**的变化除以**总资产**（而非 EPS）会不会更好（A 股语境）？

**(2)** ⚠ P3 基准：**自算全市场等权均值** ⛔ vs **中证1000** —— 在「PEAD 是小盘股现象」这个前提下，
   哪个当基准会**系统性高估或低估** PEAD？请给一个**能当场算出来**的判据来选。

**(3)** ⚠⚠ P6 与 P4 的**内在矛盾**：PEAD 公认与**小市值/低价格**相关，
   而 P6 要求「对 log(市值)、log(P) 中性化」。**中性化会不会恰好把 PEAD 消掉**，
   于是判据 P6「消失 ⇒ 代理」**几乎必然触发**？这个判据是不是**过严/自我实现**？
   诚实的做法应该是什么？

**(4)** ⚠ 载体里 **93% 的事件挤在 4/8/10 月**。用「日再平衡的日历时间组合」消化它时，
   那 3 个月之外的日收益**几乎是 0**（没有新事件）—— 这会不会让 **NW t(lag=60) 失真**？
   该用「有事件的日」还是「全部日」？

**(5)** ⚠ P8 脏值：`涨跌幅` **max = 9900** 这种值，除了「新股/复牌」还可能是**什么**？
   在**只有日线、没有更细数据**的前提下，最稳的**自动剔除规则**是什么？

**(6)** ⭐ P10 那个「公告日当天 AR」诊断，**能不能真的区分「盘前披露」与「提前泄露」**？
   如果不能，它最多能给出什么结论？（⛔ 别让我把它写成它做不到的事。）

**(7)** ⚠ 一个我**没想到**的、会让这次重测**结论无效**的风险（一句话）。

**(8)** ⭐ 一句话：如果最后结果是「**只有全事件版显著、扣费版不显著**」，
   报告里**该写什么、⛔ 不该写什么**？

```

### 结论（`content`）

(1) P2：8季历史σ不能做主门槛。第三条路：`Δ扣非净利润 / 期初总资产`，再做公告月+行业内稳健z（winsorize 1/99、MAD或rank）；历史不足只用 pooled/同月截面σ。若只能二选一：`Δ/|BVPS|` 比 `Δ/P` 更不低价代理，因P不在分母；但BVPS近0会爆，须设下限/剔负。更优就是扣非/总资产。

(2) P3基准：若事件股多为微盘，用中证1000会系统性高估PEAD；全市场等权会吸收小盘、偏低估。当场判据：算事件股公告前一日市值分位；若中位数低于中证1000中位数/下沿，选全市场等权或自建同市值分层基准；若分布重叠，才可用中证1000。再看[-20,-1] placebo AR应近0且不随市值单调。

(3) P6：会。若PEAD本就是小市值/低价现象，残差化可能恰好消掉；“消失⇒代理”当硬判据过严且自我实现。诚实做法：raw与中性化并列；做市值/价格分层内检验。若raw显著、中性化弱但同号，写“与size/price纠缠的PEAD”；若分层内仍显著，才叫正交PEAD。P6只作诊断，不作唯一闭条门。

(4) 不要用“只有公告日”，也不要把无持仓日当0。用有活跃持仓的日历日；无持仓设NaN/剔除，并报无持仓日占比。若策略可空仓吃现金，可另报全日历日版，但不能替代。93%集中下，NW lag=60与block bootstrap必须按公告月；有事件日/全活跃日双报。

(5) 9900还可能：除权除息、送转、复牌、长期停牌、重组、退市整理、北交所/B股口径、前复权错误、单位/小数点脏值。最稳：自己用前复权收盘算ret；与给定涨跌幅对不上、|ret|>对应板块涨跌停+0.5%、或|ret|>50%且非IPO/复牌，直接剔；新股/复牌单独标记。

(6) P10不能区分盘前披露与提前泄露。最多结论：公告日0收益已非0，信息在0日收盘前部分进入价格；+1锚可能低估即时反应。要区分需公告时间戳/分时数据。

(7) 最大未列风险：财务数据若非point-in-time、含追溯调整/更正，SUE用了未来信息，结论可整体无效。

(8) 写：全样本原始AR显著，但扣费/可执行版不显著，无可交易alpha，仅统计现象；交易成本/换手/容量是边界。不写：发现可交易PEAD、策略有效、显著超额收益可实盘。

### 推理链（`reasoning_content`）

We need answer in Chinese, <=1700 chars? User says only conclusions, no reasoning, <=1700 字. Need answer 8 points. Need be direct, correct. Need not show reasoning. Need likely concise. We can provide conclusions. Need think deeply but final only conclusions. Need satisfy parameters. We can draft.

Need address each. Need be careful.

We need answer in Chinese, no reasoning. <=1700 Chinese characters. Need maybe 1000-1500. Let's formulate.

Point 1: P2 standardization. Need third path preserving coverage and not proxy. Options:
- Use Δ scaled by lagged total assets or revenue? For A-share, earnings surprise denominator should be scale-free and not price/market cap. EPS/Shares? Need handle changing shares. Use Δ扣非净利润 / 期初总资产 (ROA surprise) is better. Or Δ扣非 / 市值? But Δ/P is yield surprise; price in denominator creates low-price bias. Δ/|BVPS| is per-share equity, still price? BVPS is book value per share, not price; Δ EPS / BVPS = ΔROE-ish. But EPS cumulative vs BVPS timing? BVPS per share, denominator book equity per share; scale-free. It may still correlate with price-to-book? Better: Δ扣非净利润 / 期初总资产. This is A-share robust, avoids per-share distortions, not price. But need use total assets from same report? Use lagged total assets to avoid lookahead. If only need choose between Δ/|BVPS| and Δ/P: Δ/|BVPS| less low-price proxy because P directly in denominator. But BVPS can be negative/small; winsorize, exclude BVPS<=0? Use absolute BVPS? Actually Δ/|BVPS| can explode near zero; use Δ/(|BVPS|+floor) or Δ/期末总资产. Also net profit vs deducted: deducted net profit is better to remove non-recurring. But Δ deducted net profit / total assets. Need "保载体" third path: use rolling 8 same-quarter only if available, else fallback to pooled σ or cross-sectional robust z within announcement month; or use fixed effect regression σ from residuals? Better: shrink using pooled same-quarter σ plus cross-sectional rank/z, no 8-quarter requirement. E.g., z = Δ / MAD_pooled(same quarter) then cross-sectional rank normalized; or use scaled Δ by lagged total assets then winsorize + within announcement month industry-size neutralized rank. But P6 neutralizes size; for signal scaling, use total assets.

Point 2: Benchmark. PEAD small-cap. Self-computed all-market equal-weight includes event stock and small caps. For small-cap PEAD, using all-market equal-weight benchmark may be too close to small-cap returns; it may absorb small-cap factor, underestimating PEAD if event firms small and market equal-weight also small. CSI1000 is small-cap index; if PEAD is small-cap, using CSI1000 may absorb small-cap common component, also underestimates? Need compare. Need judge to choose. Let's reason.

We want abnormal return around earnings. Benchmark should remove market/common. If PEAD is concentrated in small caps, using equal-weight all-market (heavily small cap) as benchmark removes small-cap returns, potentially reduces PEAD. Using CSI1000 (small-cap) also removes small-cap. Which systematically over/underestimates? Need define.

If event stocks are small, and small caps outperform, then AR vs all-market equal-weight (which includes small) will be lower than AR vs value-weighted. CSI1000 is small-cap, so also removes small-cap. If PEAD effect is within small-cap, using CSI1000 may be most appropriate, but if no CSI500/All, maybe use self-computed size-decile matched benchmark. But question asks self-computed all-market equal-weight vs CSI1000. Which systematically high/low? Need a判据能当场算出来.

We can propose: Compute event-firm pre-event market cap decile. If event distribution is mostly in CSI1000 universe (below CSI1000 boundary? Actually CSI1000 is small cap after CSI800? It includes 1000 small caps excluding CSI800. A-share ~5000, so bottom ~1000? Actually CSI1000 = 1000 small-cap after excluding CSI800, so covers ranks 801-1800 by size. Many tiny stocks below not in index. If events are in microcaps below CSI1000, using CSI1000 may overstate PEAD because event stocks are smaller than benchmark; if events are within CSI1000, using CSI1000 may be appropriate. Self-computed all-market equal-weight includes microcaps, so likely lower AR (underestimate) if event firms are smaller? Wait if event firms are microcaps and microcaps outperform CSI1000, then AR vs CSI1000 = event - CSI1000 positive extra microcap; AR vs all-market equal = event - all-market equal (includes microcaps) smaller. So CSI1000 overestimates. If event firms are large? But PEAD small. Need judge.

A "当场算出来" criterion: Calculate event sample's market-cap percentile distribution vs benchmark constituents. If event median cap < CSI1000 median or below its lower bound, CSI1000 baseline will overstate PEAD; then use all-market equal-weight (or better size-matched). If event median cap inside CSI1000 range, CSI1000 is acceptable. Or compute pre-announcement 60-day return of event sample minus each benchmark; choose benchmark with ex-ante exposure closest to event firms' size/return? Actually need avoid benchmark absorbing treatment? We want benchmark not include event? Better: Compute average pre-event beta/loading to small-cap factor (e.g., log size) and choose benchmark whose pre-event AR is not systematically nonzero. If using benchmark leaves significant pre-event drift, contaminated. Criterion: Placebo window [-20,-1] AR should be near 0 and not correlated with size; choose benchmark with smaller |mean pre-event AR| and less size-loading. But "当场算" maybe: compare event firms' median market cap to CSI1000 median and all-market equal-weight. If event median below CSI1000 median by >30%, CSI1000 overestimates. Need concise.

Point 3: P6 neutralization vs PEAD. PEAD is related to small size/low price, but "PEAD" as anomaly often survives size/price neutralization? Actually post-earnings drift may be stronger in small/illiquid, but if fully neutralized, maybe still exists? If the signal is purely size proxy, neutralization kills it. The criterion "中性化后消失 ⇒ 判代理，不叫 PEAD" is too strict if PEAD is intrinsically correlated with size. Honest: report raw and neutralized side by side; if raw significant but neutralized insignificant, call "size/price-linked PEAD heterogeneity" not pure PEAD; don't claim pure anomaly. Use double-sort within size/price buckets instead of residualizing the signal? Actually P6 says residualize returns? "对 log(市值)/log(P)/换手/动量/行业 取残差" likely signal? They said P6 中性化: 对 log(市值)/log(P)/换手/动量/行业 取残差; 中性化后消失 ⇒ 判代理. If residualize SUE on these, that removes signal components correlated with size/price. PEAD could still exist within. But if PEAD is small-cap phenomenon, neutralization may kill. Better: don't define disappearance as proxy; define: if raw and neutralized same sign but weaker, report both; if neutralized zero, conclusion is "edge is not orthogonal to size/price; tradable only via size/price exposure". Also test within size terciles: does SUE predict within each? If yes, not pure proxy. Use matched benchmark rather than residualize returns. Honest: pre-register that P6 is diagnostic not gate; or make it gate only if raw also not tradable after size/price controls? Need answer.

Point 4: Calendar-time daily rebalancing with clustered events. 93% in Apr/Aug/Oct, other months no new events. If portfolio holds 20 days after event, positions overlap into May/Sep/Nov? Actually events in Apr, hold +1 to +20, so positions in May too. But new events only Apr/Aug/Oct. Calendar daily returns outside have positions from prior events until +20, so not zero. But for long windows +60, May-Jul etc have positions from April events. However if using daily rebalancing and only event days? Need decide.

NW t with lag=60 and daily returns: if many zero/no cross-sectional variation days? Calendar-time returns have positions if nonzero. Days without positions = 0; including them adds zeros, lowers volatility and mean, can inflate/deflate t? If mean positive and zeros, t? Actually adding zeros reduces mean and variance; t approx mean*sqrt(N)/sd. If zeros included, mean decreases proportionally to fraction active, variance decreases? For sparse returns, t may be distorted. Better use all calendar days with portfolio defined only when at least min N events; otherwise exclude days or set NaN. But then NW lag needs account for gaps. Since holding window +20 creates overlapping positions, calendar-time all days is correct. Use all days where portfolio has >= K active positions; report K sensitivity. For bootstrap block by announcement month. NW lag=60 on daily all days okay but overlapping and clustered. If no positions, don't treat as 0; drop or set NaN. But calendar day returns with no new events but existing holdings are not zero. If truly no holdings (outside all windows), exclude. Criterion: Use all days with at least one active position and same number? To avoid "event-day only" selection, use calendar-time daily with all days where long-short portfolio has ≥10 names; outside report as empty/NaN. Also include all days for NW but zero only if strategy is in cash? If strategy can be in cash, zero returns are real. But if testing signal, better active days. Need mention.

Point 5: Dirty 涨跌幅 max=9900. In daily only, possible causes: stock split? Actually A-share 前复权日线 "涨跌幅" should be based on pre-adjusted? 9900% likely from ex-rights? Or data error: decimal issues, rights issue, resumption after long suspension, asset restructuring, delisting/relisting, B-share? Also 前复权 errors, unit errors, stock dividend? New股 first day no limit before 2023? ST? 退市整理? 破产重整? Need autofilter: Use exchange price limit by board and date: Main 10%, ST 5%, ChiNext/STAR 20% after reform, BJ 30%. For daily returns compute from adjusted close yourself; if |ret| > limit + tolerance (e.g., 0.5%) and not first day/resumption, flag. Also require positive prices, volume>0, not suspended; exclude if |涨跌幅|>50% except known no-limit days. More robust: winsorize? No, exclude. Use return from preclose? Maybe compute ret = adjclose/lag(adjclose)-1; compare with 涨跌幅; if discrepancy > 1% drop. Also exclude if price < 0.5 or turnover > 100%? But question asks "最稳自动剔除规则". I'd say: compute own adjusted return; require it matches provided 涨跌幅 within 0.1 percentage point; drop if abs(ret)> applicable limit + 0.5% except first trading day after IPO/resumption; drop if abs(涨跌幅)>50% (or >31% for BJ/20% for ChiNext) unless flag; set dirty to NaN not winsorize. Need mention no finer data, so conservative exclude any |ret|>50% or not matching limits; report count.

Point 6: P10 AR on announcement day 0. Can it distinguish pre-market disclosure vs leakage? No. Day 0 positive AR can be pre-market disclosure, prior leakage, or overnight news, or timing misclassification. It cannot identify leakage. Max conclusion: day 0 AR nonzero ⇒ announcement info is at least partly impounded by close of day 0; +1 anchor may miss immediate reaction, and event timing relative to trading hours is ambiguous. Need use announcement timestamps (盘前/盘中/盘后) or intraday data to distinguish. Without, only report day0 AR and test sensitivity using +0 vs +1 as entry; cannot call leakage.

Point 7: One unnoticed risk invalidating conclusion. Need one sentence. Possibilities:
- Survivorship / point-in-time universe: using current stock list or delisted missing; ST delisting; fundamental restatements. Data has 5,405 stocks 2017-2026 but if delisted missing, PEAD biased. Or lookahead: using report period? Actually announcement dates. Or sample includes 2026 future? 2017-2026 includes future if now 2026? Current date 2026-05-09, so 2026 partial. But Risk: 财务数据使用最新追溯调整/更正后值，不是公告时点可见值，导致 SUE 前视。This is critical. Also 扣非净利润 in cumulative may be restated. Use point-in-time vintages? Without, invalid. One sentence: 若财务数据不是 point-in-time 且含后续追溯调整/更正，二阶差分 SUE 会用未来信息，统计显著可能全来自前视。 That's good.

Point 8: If only all-event significant, after-fee not. Report what? Should write: raw anomaly exists but not net of trading costs; no tradable strategy; cost/turnover/capacity explain; treat as academic/statistical phenomenon. Do not write: "发现可交易 PEAD", "策略有效", "显著 alpha", "可直接实盘"; don't hide non-significant fee version, don't call significant if only raw.

Need also freeze parameter grid. Maybe mention P1 etc? User asks "请逐条批 / 冻结" but final asks only (1)-(8). We can include brief freeze/verdict at start? They want only conclusions. Maybe answer each with "P1 冻结" etc? But final maybe just answer 8. Need maybe within 1700 chars.

Need ensure <=1700 Chinese chars. We can count roughly. We need produce final in Chinese. We can structure numbered.

Let's draft concise.

Potential final:

(1) P2：不要用8季历史σ做主门槛。保载体第三条：Δ(扣非净利润)/期初总资产，再按公告月+行业做稳健z（winsorize 1/99，MAD或rank），缺历史只用 pooled/同月截面σ。若只能在 Δ/|BVPS| vs Δ/P 选：Δ/|BVPS|更不低价代理，因P不进分母；但BVPS近0会爆，需设下限/剔负。更优：扣非净利润变化/期初总资产，A股更稳。

(2) P3基准：若事件股多为微盘，用中证1000会系统性高估PEAD（事件更小）；全市场等权会低估/吸收小盘。当场判据：算事件股公告前一日市值分位；若事件中位数低于中证1000中位数或低于其下沿，则选全市场等权或自建同市值分层基准；若事件市值分布与中证1000重叠，才可用中证1000。再看[-20,-1] placebo AR应近0且不随市值单调。

(3) P6：会，若PEAD本就是小市值/低价现象，残差化可能恰好消掉；把“消失⇒代理”当硬判据过严且自我实现。诚实做法：raw与中性化并列，做市值/价格分层内检验；若raw显著、中性化弱但同号，写“与size/price纠缠的PEAD”；若分层内仍显著，才是正交PEAD。P6只诊断，不作唯一闭条门。

(4) 用全部日历日，但只保留组合有≥K只活跃持仓的日；无持仓日设NaN/剔除，不要当0。93%集中会令有效天数少，NW lag=60与bootstrap必须按公告月block；并用有事件日/全活跃日双报。日再平衡本身可消化重叠，但不能把空仓0收益当信息。

(5) 9900可能：除权除息/送转、复牌、长期停牌、重组、退市整理、B股/北交所口径、前复权错误、单位/小数点脏值。最稳：自己用前复权收盘算ret；与给定涨跌幅对不上、|ret|>对应板块涨跌停+0.5%、或|ret|>50%且非IPO/复牌，直接剔；新股/复牌单独标记不混入。

(6) P10不能区分盘前披露与提前泄露。最多结论：公告日0收益已非0，信息在0日收盘前部分进入价格；+1锚可能低估即时反应。要区分需公告时间戳/分时数据。

(7) 最大未列风险：财务数据若非point-in-time、含追溯调整/更正，SUE用了未来信息，结论可整体无效。

(8) 写：全样本原始AR显著，但扣费/可执行版不显著，无可交易alpha，仅统计现象；交易成本/换手/容量是边界。不写：发现可交易PEAD、策略有效、显著超额收益可实盘。

Need count. This is about maybe 800 Chinese chars? Good. But user asked "逐条批 / 冻结" earlier. We only answer (1)-(8). Good. Need maybe mention P1 P4 etc? No.

Need ensure no reasoning. It is conclusions. Need maybe not too long. Desired oververbosity 5. Final only.

Need check if any issues.

Point 2: "自算全市场等权均值 vs 中证1000" Which systematically over/under? I said if event micro, CSI1000 overstates. But is that always? Need maybe if PEAD is small-cap phenomenon, using all-market equal-weight (which is also small-cap) will absorb small-cap premium and understate. CSI1000 also small but less micro. If event in CSI1000, using CSI1000 appropriate. If event includes micro below CSI1000, CSI1000 overstates. Good.

But "中证1000" starts 2014; sample 2017-2026, okay. But if event stock not in CSI1000, using index as benchmark includes only 1000 stocks. Could be okay. Need "能当场算出来判据": event median market cap percentile vs CSI1000. Good.

Point 4: Need "该用有事件的日还是全部日？" I answered all active days, not all calendar incl zeros. But phrase "全部日" ambiguous. I said 用全部日历日，但只保留组合有≥K只活跃持仓的日. That's not all days. Maybe better: 用“有活跃持仓的全部日”，不是“只有公告日”，也不是无持仓零收益日. Need clarify. If strategy is always in market? Calendar-time portfolio holds positions for 20 days after each event. On days between events but within holding period, active. Outside, no positions. If you include zeros outside, you're assuming cash. That may be valid for a strategy with cash, but for PEAD factor, exclude. So answer: 用有持仓日；报告无持仓日占比。NW lag=60 on active days but gaps may violate; alternatively use all calendar days and treat no-position as 0 if strategy is cash; report both. Hmm.

Question: "用「日再平衡的日历时间组合」消化它时，那 3 个月之外的日收益几乎是 0（没有新事件）—— 这会不会让 NW t(lag=60) 失真？该用「有事件的日」还是「全部日」？"

Actually if using daily rebalancing and hold +20, outside 3 months there may still be positions from April until May. But for +1,+20, after May no positions. For most months no new events. So daily returns outside are zero if no positions. If include all days, many zeros. This can distort t. They ask use event days or all days. Correct: Use all calendar days where portfolio is active (has positions). If no positions, don't include as 0 unless you model cash; but if you're testing anomaly, use active days. However NW with gaps? Could use daily calendar all days with zero for actual strategy returns if you can choose not to trade; then t on all days is strategy t. But if many zeros, it's real. Yet NW lag 60 with zeros may be okay if you report. But the question likely wants "有事件的日" vs "全部日". I'd say neither only event days (selection) nor all zeros; use active holding days. If strategy can sit in cash, all days is also legitimate but must show active-day stats and cost. Need mention.

Also 93% event concentration; block bootstrap by announcement month. Good.

Point 6: Could day0 AR distinguish pre-market vs leakage? No. Max: day0 response exists; if day0 is negative/positive? If positive, either pre-market or leakage. If zero, maybe after-hours. Cannot distinguish. Good.

Point 7: One risk: point-in-time. Good.

Need final. Ensure no markdown? Fine. Keep <=1700 chars. Let's count roughly: The draft maybe 1100 chars. Good.

Need maybe mention "冻结 P1/P4/P5/P7/P9"? Not required by final queries. But initial says "请逐条批 / 冻结" then "请只给结论，回答 (1)-(8)". We'll answer only (1)-(8).

Potential final now.
