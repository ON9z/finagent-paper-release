# DeepSeek 咨询（2026-10-02）：**已判「不足」的事件研究，其声明过但未跑的四项稳健性对照该怎么补**

> ⚠ 提问已**抽象化**（⛔ 不含项目内部名/id、⛔ 不含凭据）。
> ⭐ 用户 2026-09-27 逐字：「有什么要**设计、裁决等（注意是等）**问题，把详细内容问 deep seek，
> 之后结合你的深度思考得到最优并处理（我授权）」
> ⚠ 带了**我的设计草案 + 全部实测数**，并明确请它**直接说草案的缺陷**。

## 我的提问

```
你是资深的**量化研究（A股）与计量/回测口径**专家。请**深度思考**，
**只给结论，不超过 1800 字**，⛔ 不展示推理过程。
⚠ **如果我给的设计草案有缺陷，请直接说，⛔ 不要顺着我。**

## 背景（全部数都是我只读查库实测，⛔ 非转述）

一个 A 股仓库做了一次 **PEAD（盈余公告后漂移）事件研究**，**预注册先冻结、再跑**，
跑完的判决是 **「不足」**（不是「不存在」，也不是「成立」）。
判决由两个**互不依赖**的分支共同支撑：
- **placebo 失败**：公告**前** 20 个交易日 `[-20,-1]` 的 Q5−Q1 = **+4.1187%**，且**五档严格单调**；
- 即使把 placebo 判据整个拿掉，**日历时间 NW t(lag=60) = 1.76**（< 2.5）与
  **(年,月,行业) 聚类 t = −0.27**（< 3，且为负）也会让判决落到「未成立」。

**主口径**：事件 = 「单季化后的扣非净利 / 期初总资产」的**季节性随机游走意外**（SUE），
按**公告月内**秩法分 5 组，等权 Q5−Q1；事件锚 = 公告日后第 1 个交易日；
主窗口 `[+1,+20]`，另报 `+1/+5/+60`；基准 = 全市场当日等权；基准分支由一条**跑前冻结**的
市值分位机械规则选出（事件股市值分位中位 0.512 < 中证1000 秩带中位 0.734）。
样本：原始 163,826 个事件，**同一股票 60 个交易日内只保留首个事件** ⇒ 去重后 **86,984**
（**一次砍掉 46.9%**）。V1/V2（剔 T+1 一字涨停·停牌·ST）/V3（扣费）三版都报。

**主窗口结果**（Q5−Q1 点估计）：`+1` +0.8154% · `+5` +0.9803% · **`+20` +1.1680%** · `+60` +2.2671%；
V3 扣费后 +20 仅剩 **+0.4571%**。三个 t：事件级 naive **7.51** · NW(lag=60) **1.76** · 聚类 **−0.27**。
（naive/NW ≈ **4.3 倍** —— 公告扎堆把 t 抬高的实测倍数。）

**事后诊断已排除的**：placebo 那 4.12 pp **不是基准选择造成的** ——
换成「全市场市值加权 +4.2250%」「**市值十分位内等权 +3.8810%**」「**完全不用基准 +4.2298%**」都在；
按前期动量分三档后档内价差 4.00% / 3.72% / 4.36% 也不塌。

**事后诊断发现的**：效应**不在公告窗口内**。逐日剖面（相对日）：
`[-20,-6]` 各日合计 **+1.32 pp** · `[-1]` **+1.36 pp** · `[+1]` **+0.82 pp** · `[+3] 之后 ≈ 0`。
⇒ 一段**公告前就开始、逐日缓慢、全程同号**的**前漂**，而不是事件后漂移。

## 预注册里【声明了但没跑】的四项稳健性对照（我现在打算补跑）

1. **中性化诊断**（预注册：**诊断项，⛔ 不作闭条门**）。变量集被逐字点名 =
   `log(总市值)` · `log(收盘价)` · **换手率** · 动量 · 行业（NULL 单列一组）。
   要求「raw 与中性化**并列报**」「按市值/价格**分层，层内**再跑多空」。
   措辞规则：raw 显著∧中性化弱但**同号** ⇒ 「与 size/price **纠缠**的 PEAD」；
   层内仍显著 ⇒ 才叫「**正交** PEAD」；中性化后消失 ⇒ 「**代理候选**」，⛔ 但不是闭条门。
2. **「基准 = 市值分层」的稳健性版**（主窗口 `[+1,+20]` 等，⛔ 现在只跑过 placebo 窗口的版）。
3. **备选分子 `Δ摊薄EPS / (期初总资产/1e8)`**（主口径分子是 `Δ扣非净利 / 期初总资产`）。
4. **不去重版本**（主口径已按「同股 60 交易日只留首事件」去重，砍掉 46.9%）。

## 我的设计草案（请逐条批）

**A. 中性化的操作化**：我打算用**两条并列**，而不是选一条：
   (a) **截面回归**：对每个 `(公告月)`，做 `CAR_i = α + β·SUE秩_i + γᵀX_i + ε`，
       报 `β` 与新 `t`；`X` = `log(总市值)` / `log(收盘价)` / `换手率` / 前期动量 / 行业哑变量。
   (b) **特征分层内多空**：按 `log(总市值)` / `log(收盘价)` 各分 5 层，**层内**再做 Q5−Q1。
   ⚠ 我担心 (a) 的 `CAR` 与 `X` 都是**同期**量 ⇒ 用**事件前一日**的 `X`（PIT 安全）。

**B. 我怀疑一个【截面前视】，请重点判**：标准化的 winsorize(1/99) 与稳健 z
（中位数 / MAD）都是在 **`(公告月 × 行业)`** 组内算的，而 5 组是**按 `公告月` 内秩**分的。
⚠ 这意味着：一个 **4 月 5 日**公告的事件，它的标准化与分位**用到了 4 月 28 日才公告的同行**的信息。
⇒ ⭐ **我怀疑这可能正是那段「公告前 20 日的单调前漂」的来源之一**（分了组的信号含未来信息）。
我打算加一条 **`no-look-ahead` 变体**：标准化与分位**只用 `pub_date ≤ 本事件 pub_date` 的样本**（滚动 PIT 秩）。
⚠ 但这样一来「分位」就是**滚动**的、不同事件的口径不同，⚠ 我不确定这算不算把口径改坏了。

**C. 不去重版的统计**：去重是**刻意的**（防重叠 ⇒ 日序列自相关）。
不去重时 `NW t` / `bootstrap` 我**认为失效**，所以打算**只报点估计 + naive t**，
并**显式标注「此版 t 不可用于判决」**。⚠ 这样够诚实吗？还是有更标准的做法？

**D. 备选分子**：`Δ扣非净利` 与 `Δ摊薄EPS` 的区别是**后者对股本不敏感**（每股化）。
标准化是组内稳健 z ⇒ **量纲会被消掉**，所以两者**不是**同一信号的缩放，而是**不同信号**。
⚠ 我打算把它当**独立的一条稳健性**报，⛔ 不当「主口径的替代」。

**E. 交付**：四项**并列一张表**，⛔ **不改动**已冻结的判决与主口径结果文件；
措辞上我只敢说「在 N 条口径下点估计仍为 +X%、t 仍 < 2.5」这类**强度=证据强度**的话。

## 请只给结论，回答：

**(1)** 一个**已判「不足」**的研究，事后补跑预注册里声明过的稳健性对照 ——
   ⚠ 这是「**补完声明过的分析**」，还是「**garden of forking paths**」（事后多口径挖掘）？
   两者的**分界线**在哪？请给我一条**能当场执行的判据**。

**(2)** ⭐⭐ **B 的截面前视**是不是真的？如果是，它**能不能**解释那段「公告前 20 日单调前漂」？
   我提的 `no-look-ahead` 滚动变体**做法对不对**，有没有更标准的修法？

**(3)** 中性化用 **(a) 截面回归** 还是 **(b) 层内多空** 还是**两个都要**？
   ⚠ 在**事件前漂**（效应在公告前）这个已实测的事实下，中性化的**结论该怎么读**？

**(4)** **C** 的做法够诚实吗？不去重版的点估计若与去重版接近/差很多，**各自说明什么**？
   有没有一条**能当场算出来**的数，用来判断「去重把结果改变到什么程度」？

**(5)** **D** 我判断「两者是不同信号」对吗？⚠ 如果是**同一信号**，我就该只报一条，⛔ 别虚增口径。

**(6)** ⭐ 这四项跑完，**「做完判据」**该怎么写？（可复跑的一行断言/一个数）

**(7)** ⚠ 一个我**没想到**的风险或维度（一句话）。

```

### 结论（`content`）

逐条结论：

**(1) 性质**：只有“预注册已逐字冻结到可执行参数”的补跑，才算补完声明；只要有一个可调项是看过结果后选的，就是 forking。  
**可执行判据**：任一分析若其变量集、样本、窗口、分组、估计量、t 阈值、多重检验规则都能在跑前提交/版本中逐字找到，且补跑不改主判决，则算补完；否则标 exploratory。现已判“不足”，四项补跑只能下调或维持证据强度，不能升级为成立。B 若暴露主口径前视，则是主口径缺陷复核，不是普通稳健性。

**(2) B 是真的**：用同一公告月未来公告算标准化/分位，确实有截面前视。它能**部分**解释公告前漂移：未来同行信息会通过行业/月共同因子污染分组。但若 PIT 重算后 placebo 仍约 +4p.p.，就不是主因。  
**修法**：不要用“累计 pub_date ≤ 本事件”这种同日边界；用事件日前一交易日/上月末/滚动历史窗口的 PIT 参数。每月分组若必须，用上月秩或等月末后再交易。滚动秩可接受，但需预注册 tie 规则与最小样本。

**(3) 中性化两个都要**：(a) 给条件 β，(b) 给非参数层内确认。X 用事件前一日对 `[+1,+20]` 是 PIT 安全；但若诊断 `[-20,-1]`，X 必须用 `-21` 或上月末，否则仍前视。  
**读法**：在公告前漂移已实测下，任何 `[+1,+20]` 中性化只说明“公告后残差”；若 placebo 不消失，不能叫 PEAD，只能叫“与 size/price/行业纠缠的公告前漂移”。层内仍显著也不等于正交 PEAD。

**(4) C 不够**：只报 naive t 不够诚实；应加 stock 聚类、日历日/月聚类、stock×date block bootstrap。不去重版 t 仍不可判决。  
**当场算的数**：算“被去重剔除样本”的 Q5−Q1，以及 no-dedup 与 dedup 的点估计差 Δ；再给 stock-cluster bootstrap CI。若 Δ≈0 且 CI 跨 0，去重不改结论；若 Δ 大且 CI 远离 0，去重是结论关键。

**(5) D 判断太强**：Δ扣非净利 与 Δ摊薄EPS 不是独立信号，但也不是纯缩放；后者含股本变化、摊薄与扣非口径差。先报秩相关/标准化后相关。若 rank corr >0.9 且结论同向，只能算一条敏感性；若 <0.7，才可并列，但仍不构成独立证据。

**(6) 做完判据**：维持冻结判决，除非触发主口径重做。可写一行：  
“四项补跑后，若 PIT placebo 仍显著单调，且主窗口 NW t<2.5 或聚类 t<3，则维持‘不足’；若 B 修正后 placebo 消失但主窗口仍不显著，则改判‘主口径有前视缺陷，PEAD 仍未成立’；不得直接升级为成立。”  
唯一升级门只能是重新预注册后的完整门：PIT placebo 绝对值小、NW≥2.5、聚类≥3。

**(7) 未想到的风险**：公告前漂移在事前不可交易；若效应主要在公告前，扣费后 +0.4571% 的公告后策略经济价值可能接近零，甚至方向不对。

### 推理链（`reasoning_content`）

We need answer in Chinese, concise <=1800 chars? User says only conclusions, no reasoning, <=1800 字. Need answer 1-7. Must be decisive, critique flaws. Need deep. We can produce final only. Need ensure <=1800 Chinese characters maybe. Need cover all. Need not show reasoning process. We can state conclusions.

We need evaluate. Important: They ask as expert. Need judge design draft. Need not follow. Identify flaws. Key issues: A-B-C-D-E. Need answer.

Need think deeply. Main points:

(1) Post-hoc running pre-registered but not run robustness after "不足": If exactly pre-specified variables/windows/tests and not data-dependent modifications, it's completing declared analyses, not forking. Boundary: pre-registration must specify variable set, sample, window, grouping, test, decision role; any new choice after seeing results = forking. Executable criterion: a change is confirmatory if it is verifiable that its code/options were frozen before seeing outcome (or can be reconstructed from prereg text) and does not alter the primary decision rule; any choice where multiple equally defensible options exist and selection is informed by results = exploratory. Practical: label as "post-hoc robustness, non-confirmatory"; keep p/t thresholds only for primary. Since judgment already "不足", these cannot upgrade to成立; can only downgrade/confirm insufficiency. For B if it reveals lookahead affecting primary, that's a flaw in primary and may invalidate primary, not just robustness; must run before.

(2) B lookahead: Yes real if standardization/ranking uses future announcements within same month/industry. But can it explain pre-announcement drift? Partly possible if SUE construction uses later peers to determine rank/z and cross-sectional rank correlates with pre-event returns via industry/month common factors or future info leakage. However pre-announcement drift across [-20,-6] +1.32 and [-1]+1.36 means effect exists before pub_date. Cross-sectional lookahead can induce mechanical relation if future peers' performance affects grouping and common factors (industry/month). But if grouping by rank within month, using future peers changes threshold not individual signal; not likely fully explains 4.12pp placebo unless the future information maps to unobserved industry/month returns. Need test: no-look-ahead rolling PIT rank; recompute placebo. If placebo collapses, primary SUE contaminated. If persists, not source. Standard fix: For each event date t (or monthly as-of previous month end), estimate industry median/MAD/winsorization using only data available at t (e.g., prior fiscal reports? For SUE, fundamentals known at pub_date; using same month future announcements is clear leakage). But for ranking into quintiles within announcement month, if the portfolio is formed monthly after all announcements? In event study, grouping by month may be okay if you trade at each event's +1? Wait if you need cross-sectional ranking at time of event, using all events in same calendar month including later pub_date means you know later events before they occur, causing look-ahead. Standard: use expanding/rolling as-of previous month or previous quarter, or form portfolios at month-end and trade only after all events in month? But primary event anchored at each pub_date+1; if grouping uses entire month, leakage. To preserve cross-section, use as-of previous month/quarter industry stats for standardization and ranks (PIT). Rolling same-day/prior cumulative is acceptable but can make ranks unstable/ties; pre-register tie handling. More standard: use only information available up to day t-1 or previous month-end, not cumulative same month. For SUE, compute using same firm's previous quarter; no future. For standardization, use historical rolling window (e.g., past 8 quarters) or previous month cross-section. For quintiles, if need cross-section at event, use prior month-end characteristic SUE? Hmm event-specific SUE only known at pub_date; cannot rank before. But grouping can be based on SUE as of just after announcement; for event-time returns [+1,+20], using future announcements in same month still leaks into pre-event returns only if placebo uses pre-event. For main window +1 onward, future peers after event may not affect pre-period? If event on Apr 5, grouping uses Apr 28 peers; for Apr 5 event, before Apr 5 you didn't know Apr 28. But placebo [-20,-1] ends Apr 4; using Apr 28 info to assign quintiles induces selection on future information, which could correlate with pre-return if industry/month common factors persist. So yes.

Need maybe mention "no-look-ahead rolling cumulative PIT" is direction correct, but "只用 pub_date ≤ 本事件" includes same-day announcements maybe okay if after close? Need lag by one trading day for data available. Better: as-of previous trading day/month-end; not cumulative within same month. Also need ensure not using future fundamentals. Use point-in-time database with actual announcement timestamps. If ranking must be monthly, drop events until month-end or use prior month's rank.

(3) Neutralization: Under pre-drift, neutralization on [+1,+20] CAR? Wait if effect is pre-drift, main window after event may show +1.168 but placebo +4.12. Neutralization of post-event returns answers whether post-event difference remains after size/price/etc, but doesn't address pre-drift. Both (a) and (b): (a) regression with event-time CAR and controls; (b) within-strata long-short. Need both? (a) efficient but model-dependent, (b) nonparametric robust to functional form but coarse. Pre-reg says both? It required raw and neutralized parallel, stratified within. So run both. But if using (a) with CAR [+1,+20] and X at event-1, that's PIT safe. But if effect is pre-announcement, neutralization on post-event window may show weak/negative; cannot "rescue". Also if pre-drift is the actual signal, neutralize pre-drift too: run placebo window CAR[-20,-1] as outcome with X; but that's diagnostic. Conclusion reading: If post-event Q5-Q1 attenuates after neutralization but placebo remains, then "apparent PEAD is a repackaging of pre-event characteristics/momentum/industry", not PEAD. If within size/price quintiles post-event remains significant, still cannot call PEAD because pre-drift violates event study causal ordering; at best "orthogonal abnormal pre-drift". Need use phrase "与 size/price 纠缠" vs "代理候选". Since placebo failed, any post-event significance after neutralization is secondary.

(4) C: Not dedup: reporting point estimate + naive t with warning is honest but insufficient; better: cluster by event date or calendar time? Wait no dedup means overlapping events for same stock. NW t for event-time portfolio can be invalid due cross-sectional correlation and event clustering. Standard: Use calendar-time portfolio regression (as they did) with NW; but if overlapping multiple events per stock, portfolio weights may overrepresent same stock, but calendar-time returns with daily rebalancing can handle? Actually if multiple events same stock open, stock might get multiple positions, overweighting. Need cap/weight or use one position per stock. The no-dedup version: can report event-level bootstrap clustered by stock and calendar month/date (block bootstrap) to account for same-stock overlap. Also can compute "effective N" or variance inflation. A number: compare point estimate and t; also compute average number of events per stock, max overlap, and inflation factor = (naive t / clustered t)^2 or variance ratio. To judge dedup effect: run same code on both, compute difference in point estimate with cluster bootstrap CI; or compute share of events removed whose 20-day CAR and SUE-quintile membership differ. If no-dedup point estimate close and cluster-robust t similar, dedup not driving; if point estimate larger, dedup maybe removes clustered same-stock events that inflate. Since primary already dedup, no-dedup cannot rescue; if no-dedup stronger but t invalid, doesn't change. "不能用于判决" enough? Add cluster by stock and date, block bootstrap. Since "当场算": number = Δ = Q5-Q1_no_dedup - Q5-Q1_dedup; bootstrap CI clustered by stock. Also fraction of no-dedup events dropped (46.9% known). But need "去重把结果改变到什么程度": compute same estimator on dropped sample? If dropped events' Q5-Q1 is D, overall no-dedup = w*dedup + (1-w)*dropped? Not exactly due grouping. Compute Q5-Q1 on dropped-only. If dropped-only similar to kept, dedup not selection; if different, dedup matters.

(5) D: Δ扣非净利 vs Δ摊薄EPS: Not independent. EPS = net income attributable to ordinary shareholders / weighted avg shares. ΔEPS not simply Δ扣非净利 / shares; shares change can introduce signal. But after scaling by beginning assets and robust z, not pure same. If denominator assets, ΔNP/assets vs ΔEPS/(assets/1e8) differ by shares and numerator definitions (deduct non-recurring vs diluted EPS). They are correlated but not identical; "different signals" is too strong; call "related but not redundant robustness". Need report correlation of standardized signals and rank correlation. If rank corr >0.9 and results same, report as one sensitivity; if <0.7, separate. Pre-register threshold? Could use Spearman rank corr. If same sign but one insignificant, don't count as independent evidence; it's not independent confirmation. Also if standardized by group robust z, scalar multiples same, but share count variation makes not scalar. But Δ摊薄EPS includes share changes; could be contaminated by dilution/buybacks. Use as complementary, not independent.

(6) "做完判据" how write: A one-line assertion/number. Since judgment already "不足". After four robustness, decision remains "不足" unless primary flaw B invalidates? Need if no-look-ahead kills placebo and t > threshold? But primary judgment can't be upgraded post-hoc? If B exposes lookahead, primary invalid; need re-run pre-registered? If no-look-ahead placebo still +4.1 and t<2.5, conclusion unchanged. If placebo collapses and post-event t still <2.5, still不足/不存在? Need "做完判据": "在四项预注册稳健性全部完成后，主口径和任何单一口径均未使日历时间NW t≥2.5、聚类t≥3或placebo不单调/显著；故维持‘不足’。若B的PIT重算使placebo消失但主窗口聚类t仍<3，则改判‘主口径不可用，PEAD仍未成立’." But user asks can rerun one-line assertion/number. Maybe: "判决规则：只有当任一预设稳健性口径同时满足 (i) placebo[-20,-1] Q5-Q1 < 1% 或非单调，且 (ii) 主窗口日历时间NW t ≥2.5 与聚类 t ≥3，才可升级；否则维持不足." Since pre-reg likely had thresholds. Need state no post-hoc can upgrade because判据 frozen. "做完判据" = "四项补跑只允许下调证据强度：若任一口径出现方向反转、placebo仍≥4p.p.、或t仍<2.5/聚类<3，则维持不足；若B的PIT修正使placebo<1p.p.且主窗口聚类t≥3，则触发主口径缺陷复核，不是直接成立."

(7) Unforeseen risk/dimension: multiple testing across four robustness + many t; need pre-specify multiplicity/control FDR. Or survivorship/backfill/PIT database. Or event clustering: announcement dates cluster in earnings season; calendar-time NW lag=60 may still understate cross-sectional correlation if industry shocks. Need one sentence.

Need structure answer 1-7. Need <=1800 Chinese chars. We can write concise. Need no reasoning. But we can include conclusions.

Need be careful with "只给结论，不超过1800字". We'll answer as bullets.

Let's draft in Chinese.

Need maybe mention "判据能当场执行": A change is confirmatory if its code/options existed in prereg before results and no outcome-dependent choice; else exploratory. Practical: freeze a manifest: variable list, sample filter, window, estimator, t threshold, multiplicity; any deviation gets label. Since now after results, all补跑 are post-hoc until proven pre-declared; but because预注册声明过, can be "补完声明" if exact operational choices were in prereg. If not fully specified, it's exploratory. The four items: A variable set named but operational details not fully; B is new; C/D are robustness. So A/C/D partially补完; B is post-hoc diagnostic/primary defect. Need say.

(2) B yes real. Can explain part of pre-drift but likely not all. Standard fix: use as-of prior trading day/month-end/rolling window; not cumulative same-day; if monthly grouping unavoidable, delay portfolio formation to month-end or use previous month rank. Cumulative PIT is acceptable but not ideal because ranks unstable; pre-register ties and minimum sample. Use point-in-time timestamps.

(3) Both. (a) and (b). X at event-1 PIT safe. Under pre-drift, neutralization conclusion: post-event neutralization only says post-event residual; if pre-drift remains, cannot call PEAD; at best "与size/price/行业纠缠的公告前漂移". If pre-drift neutralized away, then it's proxy.

(4) C not enough. Report point + naive t plus cluster by stock and calendar date/month; block bootstrap by stock/date. Dedup change metric: compute dropped-only Q5-Q1 and cluster CI, or Δ between no-dedup and dedup with bootstrap. If close, dedup not driving; if far, dedup matters. Since t invalid, no decision.

(5) D not independent. They are related; report Spearman/rank corr and incremental R2. If corr high and same result, one line sensitivity; if low, separate but not independent evidence. Not scalar due shares and numerator definition.

(6) Judgment line: "四项补跑后，若 placebo[-20,-1] 仍显著单调、主窗口 NW<2.5 或聚类<3，则维持‘不足’；若 B 的 PIT 重算使 placebo 消失但仍无主窗口显著，则改判‘主口径有前视缺陷，PEAD未成立’；不得直接升级为成立。" Maybe one number: "升级唯一门：PIT placebo Q5-Q1 绝对值<1p.p. 且主窗口聚类t≥3 且 NW≥2.5." But they already froze. Need say "不能改判，除非触发主口径缺陷重做预注册".

(7) Risk: multiplicity/FDR or PIT database survival. Choose one. "未想到": 预注册补跑四项本身引入多重检验；应预先指定这四项不改变判决，只报效应量/CI。 Another: if effect pre-announcement, transaction costs and tradability: pre-drift cannot be traded after announcement, so economic significance zero for PEAD. That's actually important. But asked one sentence risk/dimension. We can say "最大未列风险：公告前漂移在事前不可交易；若效应在此，任何公告后策略的经济价值可能为零，扣费后+0.4571%尤其如此." This is good.

Need keep under 1800 chars. Let's count roughly. I can produce maybe 1500 Chinese chars. Need no markdown? Fine.

Let's formulate final. Ensure "只给结论" no reasoning. We can say "逐条结论". Use numbers.

Need maybe include "A 草案缺陷": A (a) CAR同期 vs X event-1 is good; but if CAR is pre-event window, X at event-1 is post-CAR, not PIT for pre-drift. For pre-drift diagnostic, X must be at t=-21 or previous month-end. Important! They said (a) CAR and X same period; they worry use event前一日. But if outcome is [-20,-1], event-1 X is not PIT relative to outcome start. So for placebo neutralization, use X at -21 or prior month-end. For post-event [+1,+20], event-1 is PIT safe. Need mention. Good.

Need mention B can explain? "能部分解释，不能单独解释全部；必须重算placebo判定." Good.

Need answer (1) boundary. Maybe "判据：若该分析的每个可调参数都能在预注册文件/版本控制提交中逐字找到，且不看结果直接运行，则算补完；否则算 forking。因已见结果，补跑只能降级/标注探索，不得升级冻结判决." Good.

Need final. We'll write in Chinese.

Check length. I'll aim ~1200-1500 chars. Need no reasoning process. Final answer only.
