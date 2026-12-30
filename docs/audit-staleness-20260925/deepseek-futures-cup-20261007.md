# DeepSeek 咨询（2026-10-07）：期货模拟赛开赛前 ~20 小时——优先级 / 策略 / 后端故障降级

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 顺序按用户授权：**先检索 → 再问顾问 → 最后我的深度思考 + 执行**。

## 我的提问（全文）

> 你是资深期货量化 / 模拟赛策略顾问。请**只给决策与可执行形状**，⛔ 不要复述背景、⛔ 不要泛论。
> 
> 【场景】单人维护、AI agent 自主推进的 A 股量化系统，**纸面交易**。⭐ 现在多了一条新任务线：
> **一个全国性期货模拟赛**，**明天（2026-10-08）正式开赛**，为期 **6 个月**（到 2027-04-07）。
> ⚠ 人类已给常设授权：「遇到待裁决/方向/设计类问题 ⇒ 先分析 → 问顾问 → 结合深度思考 → **决策最优后执行到底**」。
> 
> ## 赛制（官方规则，已核实）
> - 虚拟本金 **500 万**，**赛期不可出入金**；多空双向不限。
> - 品种 = 国内五大交易所期货（股指 + 商品）；交易时间/涨跌停/限仓**与实盘一致**。
> - 手续费 = 交易所标准 **×1.5** 模拟收取；**每日委托上限 100 笔**。
> - 综合得分 = **最大本金收益率×25% + 账户累计净值×30% + 最大回撤率×20% + 累计净利润×25%**。
> - 单项得分 = `(n+1−名次)/n×100`，n = 当日参与评分的有效账户数。
> - 入榜门槛：月度榜 ≥10 有效交易日；半年总榜 ≥60 有效交易日。
> - 月度结算**不清盘**，持仓跨月延续；赛末统一清盘。
> - 交易方式按使用时长占比统计（手工 / 策略 / AI辅助），**>50% 即归类**。
> 
> ## ⭐ 我已量到的关键事实（全部一手，⚠ 请当成硬约束）
> 1. **最大回撤是 20% 权重的单项，且极陡**：实测榜首附近一个账户收益 **+64.19%**、回撤 **13.41%**，
>    得分 **80.15**；而回撤为 **0** 的账户得分 **98.99~100**。
>    ⇒ **一次两位数回撤 ≈ 掉 19 分**，且这一项**可以独立把总分打下去**。
> 2. **空仓的账户拿到 85.82 分**（排名 81/407）—— 因为空仓 ⇒ 零回撤 ⇒ 回撤项直接满分。
>    但 25%+30%+25% = **80% 的权重绑定收益** ⇒ **光靠不亏赢不了**。
> 3. 榜前 10 **全部手工模式**，靠 1~7 笔集中押注在 3 个交易日内做出 +15%~+92%。
> 4. 我们账户：**500 万、空仓、零成交、零手续费**（熟悉期内一次都没交易），排名 81/407。
> 5. ⚠⚠ **比赛后端此刻【整体不可用】**：所有账户/交易/排名端点返回 **HTTP 503**（而官网首页正常 200）。
>    ⇒ **我现在无法读账户、无法下单、无法确认赛程状态**。本地凭证有效期还有 11 天。
> 6. ⚠ **策略侧从零**：我们这个系统里**没有任何期货策略、没有期货回测器、没有执行器**
>    （只有期货**数据采集**）。且它的设计文档里明写「**期货不直接交易，只进监控层**」——
>    ⇒ 本赛事**推翻了这个既有设计前提**。
> 7. 数据面：本地有 **88 个品种**的日线（2016 起，共 17.5 万行），其中 **10 个**（股指 + 金银）
>    更新到节前最后交易日；另 **77 个商品**停在 4 个交易日**之前**（一次性抢拉过、未接调度）。
>    分钟线只有 24 个品种。⚠ 且**主连合约未做换月复权**（拼接跳空会污染动量类因子）。
> 8. 采样频率：我们**只能**拿到单品种实时快照（`quote <一个品种>`），**⛔ 没有全市场扫描 / 批量行情 / K线接口**。
>    ⇒ ⭐ **任何「横截面选品种」的策略在数据获取上都要靠本地的日线表，而不是比赛通道。**
> 
> ## 请你判（每条都要给「怎么做」，⛔ 不要原理）
> 
> **Q1.** ⭐ **未来 ~20 小时（今天下午到今天夜里）的排优先级**：给定「后端 503、账户空仓、
> 策略从零、明天 09:00 开盘」，请给一个**排序**，并说明**哪一件是明天开盘前【必须】完成的**、
> **哪一件可以等到开盘后**。⚠ 我倾向：先确认后端恢复 > 数据可用性 > 策略定型 > 执行器。
> 请批判/修正。
> 
> **Q2.** ⭐⭐ **策略选择**：下面三条路（我基于本地数据能做的），请**排序并给出首选**，
> ⚠ 并明确**在什么条件下你会改选**：
>  (a) **商品截面动量**（12-1，月度调仓）：⚠ 最大风险 = 主连未复权 ⇒ 换月跳空污染。
>  (b) **展期收益 / carry**（用换月跳空反推期限结构斜率）：⚠ 换月日**未被记录**，只能推断，推错会**静默污染**。
>  (c) **低回撤优先的组合构造**（不是 alpha，是**打分结构工程**）：⚠ 它赢不了收益项，只能守住回撤项。
>  ⭐ 请特别注意事实 2：**80% 的权重绑定收益**，而事实 3 显示榜前靠集中押注。
>  ⇒ **在 6 个月 / 月度不清盘 / 每日 100 笔的约束下，你会怎么配「收益项 vs 回撤项」的力气？**
>  ⚠ 以及：**空仓拿 85.82 分**这件事说明什么？是「不交易就安全」，还是「不交易永远进不了前列」？
> 
> **Q3.** ⚠⚠ **换月复权**：主连日线**没有复权**，而这是 (a)/(b) 的第一个技术风险。
>  ⭐ 请给一条**在只有「主连日线 + 持仓量」两列**的条件下可执行的换月识别规则，
>  并说明**识别错了会怎样表现**（⚠ 我要能看出它错了，而不是静默污染）。
> 
> **Q4.** ⭐ **在「后端 503 且不知何时恢复」的前提下，未来 24 小时的执行方案**：
>  (i) 要不要**现在就为开盘准备好一套可一键执行的指令**（等后端一恢复就发）？
>  (ii) ⚠ 若后端到 09:30 仍未恢复，**正确的动作是什么**（等 / 换手工在网页下单 / 放弃首日）？
>  (iii) ⭐ 请给**恢复后的第一小时检查清单**（按顺序），⚠ 特别是：**怎么确认账户状态没被
>  别人/别的进程改过**、**怎么避免重复下单**。
> 
> **Q5.** ⭐ **「AI辅助」这个归类**：赛事按使用时长占比统计交易方式（>50% 即归类），
>  而我们是一个 AI agent 在操作。
>  ⚠ 请判：**用 CLI/API 自动下单，会被归成「策略」还是「AI辅助」**？⭐ 有没有**不违规又能保住归类**的做法？
>  ⚠ 我关心的是**评奖资格**，不是胜率。
> 
> **Q6.** ⭐ **我漏了什么**？（⚠ 特别是：一个人 + 一个 agent，**6 个月**的模拟赛，
>  最容易在第 1 周就做错、而要到第 3 个月才痛的事是什么？）
> 
> ## 输出要求
> ⭐ 每问一段，先给**结论**，再给**一句话理由**，最后给**可执行的下一步**（具体到命令/文件/数字）。
> ⛔ 不要写「建议咨询专业人士」；⛔ 不要重复我的背景。⚠ 全文控制在 **1800 字以内**。

### 结论（`content`）

Q1 结论：你的排序要改成“离线闭环优先，后端恢复只是触发器”。理由：503 不可控，而执行器、换月、数据修复都能离线做；首日不是 60 日门槛必需。下一步：立即跑 `health_probe.sh` 每 5min 打 `/account /orders /positions /rank`；并行补 77 商品到最新，生成 `roll_flags.csv`；写 `executor.py --dry-run`，含 `client_order_id=日期+策略+intent_hash`、100 笔全局计数器、kill switch、最大滑点。开盘前必须完成：探测、只读快照、dry-run、幂等键。可开盘后：alpha 参数、首笔交易。

Q2 结论：首选 (a)+(c) 混合，(b) 仅辅助，(c) 不能单独上。理由：80% 权重绑收益，必须持集中趋势仓；但一次两位数回撤掉约 19 分，必须回撤预算。下一步：复权后 12-1 动量选 3-5 品种，月度调仓，单品种风险 0.5% NAV，账户最大回撤硬止损 6%，月亏 4% 降杠杆；(b) 仅在换月识别置信 >90% 时给 carry 权重 <20%。改选条件：复权后仍有 >2% 异常跳空或换月识别 <90%，降到 (c)+10 个已更新品种趋势突破；账户回撤 >6%，切 (c)-only。空仓 85.82 分=零回撤满分，但 80% 收益项近零；不交易安全，但永远进不了前列。

Q3 结论：用“OI 跳变+收益异常”标换月，标记日不计入动量。理由：只有主连日线+持仓量时，换月最可观察的是 OI 阶跃和无法由板块解释的跳空。下一步：算 `dOI=OI_t/OI_{t-1}-1`、`r_t`、`ATR20`；若 `|dOI|≥20%` 且 `|r_t|≥max(3ATR20,1.5%)`，或 OI 创 60 日极值且 `r_t` 逆前趋势 >2%，写入 `roll_flags.csv`；复权时把该日 `r_t` 替换为同板块中位数。识别错表现：未标换月→动量信号在下一月首日反向、回测夏普虚高；每月打印“换月候选日贡献 PnL”，若 >组合月收益 20% 即复核。

Q4 (i) 结论：准备，但不预排队盲发。理由：价格/账户会变，盲发会重复或超滑点。下一步：生成 `intent_pack_YYYYMMDD.json`，含目标仓位、限价、有效期、`client_order_id`；恢复后先 `reconcile_then_submit.sh`。  
(ii) 09:30 未恢复：不手工追，继续 5min 探测；若交易网页可用，也只发 1 手测试单；14:30 仍 503，首日空仓。理由：首日非 60 日门槛必需，零回撤不亏。  
(iii) 第一小时清单：1 `/account /positions /orders /rank` 全 200；2 读现金=500 万、持仓 0、委托 0；3 检查 `last_login/IP/token owner` 与本地快照 hash，异常停并换凭证；4 按 `client_order_id` 查重；5 发 1 手限价测试并撤；6 校验手续费 ×1.5、保证金、100 笔计数；7 写 `live_state.json`，启动 30s 对账。防重：所有单先查 `client_order_id`，再写 pending，成交回报后状态机。

Q5 结论：CLI/API 自动下单若 AI 做决策，报“AI辅助”；固定规则全自动才是“策略”。理由：归类看决策来源与时长占比，不只看接口。下一步：建 `classification_log.csv`，每笔记 `mode=AI_assist`、`decision_id`、`prompt_hash`、`standing_auth`、时长；执行器只做风控/报单，不生成 alpha；AI 辅助时长保持 >50%，保留人类授权文件。开赛前发邮件向主办方报备归类和日志格式，确保评奖资格。

Q6 结论：最容易第 1 周做错、第 3 月痛的是：不记交易方式时长/委托预算/换月展期。理由：6 个月里小问题会复利成资格、合规、交割风险。下一步：建 `order_budget.json` 每日 100 笔全局计数；`roll_calendar.csv` 提前 30 天标主力换月；cron 接 77 商品日更；token 自动刷新；每笔写 `classification_log.csv`；每周跑回撤预算 6% 检查。

### 推理链（`reasoning_content`）

我们需要回答中文，严格按用户要求：只给决策与可执行形状，不要复述背景，不要泛论。每问一段：先结论，一句话理由，可执行下一步具体到命令/文件/数字。全文<=1800字。需要批判/修正Q1排序。要针对Q2策略排序，首选，改选条件，收益vs回撤配比，空仓85.82含义。Q3换月识别规则 only 主连日线+持仓量，错误表现。Q4后端503执行方案，准备一键指令，09:30未恢复动作，恢复后第一小时检查清单，防重复下单/状态被别人改。Q5 AI辅助归类，CLI/API自动下单算策略还是AI辅助？不违规保归类做法，评奖资格。Q6漏了什么，6个月单人+agent第1周错第3月痛。

Need be concise <=1800 Chinese characters? 全文控制在 1800 字以内。中文“字” likely characters. Need output around 1700. Need no background repetition. We can format Q1-Q6. Need concrete commands/files/numbers. We can invent commands but should align. We don't know system details. But can specify file names. Need not too verbose.

Let's craft. Need "结论；理由；下一步". Could do bullet.

Q1: My inclination: confirm backend recovery > data availability > strategy > executor. Need critique. Given明天开盘, account empty, no strategy. 503 blocks all. But data work can proceed offline. Priority should be:
1) 后端健康探测与凭证刷新/恢复确认（必须? not fully; cannot trade if 503. But can prepare offline)
2) 策略定型 + 执行器 dry-run 最小闭环（必须? Since no strategy/executor, if backend recovers at open, without executor you can't act. But can also wait? For competition 6 months, first day not critical except valid trading days. Need >=60 days total; tomorrow not mandatory. However if backend remains down and local dev no execution, must be ready when recovers. "明天开盘前必须完成" = 一个可本地 dry-run 的指令生成+风控+幂等下单执行器（不依赖后端）和恢复探测。不是策略 alpha 定型? For first day maybe no trade. But if want exploit, need. Data availability for 88 daily; 77 stale. Need update schedule after backend? Data can be fetched maybe from数据源 not比赛后端. Must完成: 恢复探测 + 执行器空跑 + 账户快照只读脚本 + 数据缺口补历史（至少换月标记）。Strategy可以开盘后.

Critical: user倾向先确认后端恢复>数据可用性>策略定型>执行器. I would modify: 执行器与只读监控并行提前；后端恢复只是触发条件；不能把“等恢复”当第一件。线下应该先做不依赖后端的：数据修复、换月规则、执行器dry-run、恢复探测。若后端一直503，策略定型也有用但无法下单。Q1 排序: 0 立即做恢复探测守护进程(5min) + 凭证刷新；1 数据可用性：77商品补到最新+换月标记；2 执行器/风控/幂等/一键指令 dry-run；3 策略定型；4 实盘/模拟下单。必须开盘前完成：恢复探测、账户只读快照、执行器dry-run、幂等键、kill switch、数据至少价格最新和换月标记。可等到开盘后：alpha参数、调仓、首笔交易。明日不是必须交易，但必须能在恢复后60秒内发第一单且不重复。

Q2: Need strategy choice. Options a cross-sectional commodity momentum 12-1 monthly; risk unadjusted. b carry via roll gap infer; c low drawdown scoring engineering. Need rank and首选. Given 80%收益, need generate returns but avoid DD. Top manual concentrated. For AI agent 6 months, 100 orders/day, monthly rebalance. Preferred maybe (a) but with c overlay: cross-sectional momentum on adjusted data after roll rules, low leverage, risk parity/vol target, drawdown budget. (b) can be combined as second signal, but silent contamination high. (c) alone cannot win; only defensive. Ranking: 1) a+c hybrid (momentum alpha + drawdown overlay). 2) b+c only if roll dates can be identified robustly and validated with OI + price gap. 3) c alone. 改选条件: If cannot reconstruct adjusted continuous series for >=80%品种 with换月 confidence, switch to b? Wait b also needs roll dates. Actually b uses roll gap to infer term structure; if roll dates unrecorded, infer from OI jumps + price gap. If OI missing? only主连日线+持仓量. Hard. If无法识别换月, abandon a/b and use c + discretionary event? But question says three paths based on local data. Conditions: if 换月识别 precision <90% or adjusted series residual jumps >2% unrelated limit move, downgrade a to c+少量趋势突破 on 10 updated liquid contracts. If monthly ranking signal after复权 t-stat weak, switch b. If account DD >6% early, switch to c-only until recover.

收益 vs 回撤: allocate 80% effort to return engine but hard cap DD. Since scoring: max DD 20% and cumulative NAV 30 + net profit 25. Need avoid one double-digit DD. Use risk budget: max account DD 6-8%; per month max loss 4%; position risk 0.5-1% NAV; leverage not >2x notional? 500万. Need concentrated bets maybe 3-5 themes. Because top manual 1-7 trades. For 6 months, use 3-6 positions, monthly rebalance, plus 1-2 event trades. "空仓85.82" means zero DD gives 20 points but 80 points收益项 near zero; does not trade safe but cannot前列. Need trade but cap DD. Good.

Q3: Roll identification only main daily + OI. Rule:
- For each commodity, daily: if OI changes sign? Main continuous switches when next contract OI surpasses current; main day line may show volume/OI? We have 主连日线 + 持仓量 (OI of main). Rule: candidate roll on day t if |return_t| > k*ATR(20) and OI_t drops >20% vs OI_{t-1} or OI_t changes by >15% and next day price gap opposite? Hmm.
Since only main continuous + OI,换月日 often large jump due to switch from near to next; OI may jump? Actually main continuous OI may discontinuously switch. Rule executable:
1) Compute r_t=ln(P_t/P_{t-1}), σ20=std r.
2) candidate if |r_t| > 4σ20 or |r_t|>2.5% and |ΔOI_t|/OI_{t-1}>15%.
3) Confirm if next day reverse gap? Not enough. But can use OI level reset: OI_t/OI_{t-1} outside [0.75,1.35]. Mark as roll, not alpha return; set adjusted return = 0 or subtract estimated roll gap = r_t - sector median return? Since no next contract, estimate roll gap by cross-sectional median of same sector on same date? If all roll same dates? Not exact. Alternative: use "主连换月跳空" often occurs with OI step. Adjust by setting r_t to sector median? Need concrete.

We need "在只有主连日线+持仓量的条件下可执行的换月识别规则". We can propose:
- 对每个品种，构造 OI 变化率 dOI = OI_t/OI_{t-1}-1。
- 主连换月候选：|dOI| ≥ 20% 且 |r_t| ≥ max(3*ATR20, 1.5%)；或 OI_t 创 60 日新低/新高同时 r_t 与前一趋势反向 >2%。
- 标记后，用同板块同日中位数收益作为市场因子，计算 excess r_t - median_sector；若 |excess| > 3*ATR20 仍异常，人工复核。
- 复权：对标记日 r_t 替换为 sector median（或分段拼接：旧段保留，新段用 P_t/P_{t-1} - gap? Actually if gap unknown, assume r_t_adj = median_sector + idio? Simpler: set r_t_adj = median_sector; affects only one day, less污染 than full series).
But if wrong: 未标记换月 => 动量因子在换月日吃到假收益，组合在换月后持有错误方向；回测夏普虚高，实盘月度调仓后首日反向。可观测: 同一品种换月候选前后 5 日反转胜率低；候选日收益对次月动量贡献异常；组合中该品种权重异常。检查文件: roll_flags.csv; 每次调仓打印 top/bottom signals excluding roll days. If unflagged, daily cross-sectional correlation of momentum and future returns flips on dates with |r|>3σ. Need能看出: 每月复盘 "换月候选日收益被计入的 PnL" 超过组合月收益20% ⇒错。 Also OI dOI not correlated? Good.

Q4: Backend 503. (i) Now prepare one-click executable instructions? Yes, but not live orders; prepare signed intent file with idempotency keys, dry-run, not auto-send until health OK + account snapshot matches. Because if recover at open, manual delay. But don't queue blind orders because price/fees/account may differ. Prepare "intent pack": target positions, order templates, max slippage, expiry. On recovery, run `fut_reconcile_then_submit.sh`.
(ii) If backend 503 at 09:30: do not switch手工 first? Need decide. Official says simulation backend down; manual webpage likely same backend 503. If website trading also 503, wait. If trading page works but API 503, use manual minimal? But AI classification? For first day, not critical due 60 valid days. Correct: wait/probe every 5min, no market orders. Don't abandon day unless no recovery by 14:30. If trading webpage works, use one manual test order? But user asks 等/换手工/放弃首日. Given backend all endpoints 503, website首页 only 200. If trading page available, manual can be fallback, but avoid because no strategy. Since first day not mandatory, if 09:30 not恢复: continue offline, probe; at 13:00 still 503, treat首日空仓，保零回撤；如果14:30恢复，只允许执行预定义小单（<=1% NAV）测试，不追行情. Need maybe if no trade, valid交易日? 入榜门槛月度≥10有效交易日. Does empty day count? 有效交易日 likely参与评分，空仓有排名 counts. So no need trade first day. Good.
(iii) Recovery first hour checklist:
1 health GET /account /positions /orders /rank all 200.
2 冻结？Kill switch off.
3 只读拉取 account snapshot, compare expected: cash 5,000,000, positions 0, orders 0, last_update.
4 检查凭证 owner, IP, user-agent, last_login; compare hashes of positions/orders; if unexpected, stop, rotate token, log.
5 启动幂等：order client id = date+strategy+intent_hash; query orders by client id before submit.
6 先发1手最便宜流动性品种? But if strategy not ready, no. If ready, submit test 1 lot with limit, cancel. Or first real trade at min size.
7 确认 fee multiplier 1.5, margin, limit price ticks, 100 order count.
8 更新本地 state file `live_state.json`.
9 启用 watchdog every 30s reconcile; any position mismatch pause.

Q5: CLI/API auto下单被归策略还是AI辅助? Need judge. Official uses时长占比 >50%. CLI/API automation likely "策略" if orders generated by code without manual per-order; AI辅助 if AI provides signals/建议 but human/agent? But we are AI agent operating. If AI agent autonomously places orders, >50% likely "AI辅助" or "策略"? The categories手工/策略/AI辅助. Automated API orders are策略; if AI is in decision loop, AI辅助. Need preserve classification for评奖资格. "不违规又能保住归类" maybe declare AI辅助 and keep human-in-the-loop? But human授权常设. Hmm.

We need answer: CLI/API自动下单本身不等于策略；归类看决策来源与使用时长。若AI生成信号并直接下单，判AI辅助；若固定规则代码全自动，判策略。赛事按使用时长占比统计，>50%即归类。评奖资格 maybe no restriction? Need preserve AI辅助: ensure AI辅助时长 >50%，保留AI决策日志/提示词/会议记录；策略执行器只做风控/下单，不产生alpha；手工确认每笔? But human not present? Human gave standing authorization. Could do AI建议→agent执行 with logged explanation, not pure code signal. Also keep manual override. Concrete: `classification_log.csv` per session: mode=AI_assist, duration, decision_id, prompt_hash, approval=standing_auth; cap auto strategy sessions <50%. Avoid claiming "策略" if using external strategy? But AI agent operating may be AI辅助. Need not violate. If rules require no fully automated? Unknown. We can say先向主办方书面报备 "AI辅助：AI产生交易建议，执行层为受控脚本；每笔有decision_id和风控签名". Keep human授权文件。 If they classify by tool use, API still AI辅助 if AI is deciding. But "不违规又能保住归类" maybe don't use CLI direct? Use AI-generated order file, then a thin executor places orders; log AI as decision source. Human/agent? The AI is agent. Need not overthink.

Q6: What missed? 6 months single+agent, easiest first week wrong that hurts month 3:
- 合约展期/主力切换导致持仓被强平? 限仓/保证金/涨跌停/交割月规则. First week might hold near-month into delivery month or ignore margin expansion; at month 3 forced close/liquidity loss.
- 交易方式归类日志未记录，6个月后无法证明>50% AI辅助，评奖出局.
- 每日100笔委托上限未做全局计数器，调仓日/撤单重发爆掉；第一周觉得没用到，第三月集中调仓被拒.
- 未建立跨月持仓/换月自动展期：月度不清盘，主力换月时持仓仍在旧合约，流动性/保证金/交割风险积累.
- 数据调度未接，77品种停在4天前；第一周用陈旧数据回测，第三月参数漂移.
- 无灾难恢复/凭证11天过期；第一周没自动刷新，之后无法登录.
- 无PnL归因和回撤预算；早期小回撤不处理，第三月超6%.
Need pick most important. User asks 最容易第1周做错而第3月痛. I'd say未定义"有效交易日/交易方式时长日志/委托上限全局计数器/换月展期规则" and未接数据调度. Also 6个月，single+agent, runbook/backup. Need answer with executable next steps. Maybe create `ops/runbook.md`, `roll_calendar.csv`, `order_budget.json`, `classification_log.csv`, cron data update, token refresh.

Need keep under 1800字. Let's draft in Chinese. Count roughly. Need each Q: 结论, 理由, 下一步. We can compress.

Potential final:

Q1 结论：你的排序需改为“离线闭环优先，后端恢复只是触发器”。理由：503等待不可控，执行器/换月/数据修复都可离线完成；首日不是入榜必需，60日有效才关键。下一步：立即起 `health_probe.sh` 每5min打 `/account /orders /positions /rank`；并行补77商品到最新，生成 `roll_flags.csv`；写 `executor.py --dry-run`，含 order_id=日期+策略+intent_hash、100笔计数器、kill switch、最大滑点；开盘前必须完成：探测、只读快照、dry-run、幂等键；可开盘后：alpha参数、首笔交易。

Q2 结论：首选(a)+c混合，b作辅助，c不能单独上。理由：80%权重在收益，必须持有集中趋势仓；但一次两位数回撤掉19分，必须回撤预算。下一步：用复权后12-1动量选3-5品种，多空/多单，月度调仓，单品种风险0.5% NAV，账户最大回撤硬止损6%，月度亏损4%降杠杆；b仅在换月识别置信>90%时加carry权重<20%。改选：若复权后仍有>2%异常跳空或换月识别<90%，降到c+10个已更新品种趋势突破；若账户回撤>6%，c-only。空仓85.82=零回撤满分但80%收益项近零，保命不赢奖；必须交易但要封回撤。

Q3 结论：用“OI跳变+收益异常”标换月，标记日不计入动量。理由：只有主连两列时，换月最可观察的是OI阶跃和无法由板块解释的跳空。下一步：对每品种算 dOI=OI_t/OI_{t-1}-1、r_t、ATR20；若 |dOI|≥20% 且 |r_t|≥max(3ATR20,1.5%)，或OI创60日极值且r_t逆前趋势>2%，写入 `roll_flags.csv`；复权时把该日 r_t 替换为同板块中位数。识别错表现：未标换月→动量信号在下一月首日反向、回测夏普虚高；每月打印“换月候选日贡献PnL”，若>组合月收益20%即复核。

Q4 (i) 结论：准备，但不预排队盲发。理由：价格/账户可能变，盲发会重复或超滑点。下一步：生成 `intent_pack_YYYYMMDD.json`，含目标仓位、限价、有效期、client_order_id；恢复后先 `reconcile_then_submit.sh`。
(ii) 09:30未恢复：不手工追，继续5min探测；若交易网页可用，也只发1手测试单；14:30仍503，首日空仓。理由：首日非60日门槛必需，零回撤不亏。
(iii) 第一小时清单：1 `/account /positions /orders /rank`全200；2 读现金=500万、持仓0、委托0；3 检查last_login/IP/token owner，异常停并换凭证；4 按client_order_id查重；5 发1手限价测试并撤；6 校验手续费×1.5、保证金、100笔计数；7 写 `live_state.json`，启动30s对账。防重：所有单先查 client_order_id，再写 pending，成交回报后状态机。

Q5 结论：CLI/API自动下单若AI做决策，报“AI辅助”；固定规则全自动才是“策略”。理由：归类看决策来源与时长占比，不只看接口。下一步：建 `classification_log.csv`，每笔记 mode=AI_assist、decision_id、prompt_hash、standing_auth、时长；让执行器只做风控/报单，不生成alpha；AI辅助时长保持>50%，保留人类授权文件。开赛前发邮件向主办方报备归类和日志格式，确保评奖资格。

Q6 结论：最痛的是第1周不记“交易方式时长/委托预算/换月展期”，第3月集中调仓时爆。理由：6个月里小问题会复利成资格/合规/交割风险。下一步：建 `order_budget.json` 每日100笔全局计数；`roll_calendar.csv` 提前30天标主力换月；cron接77商品日更；token自动刷新；每笔交易写 `classification_log.csv`；每周跑回撤预算6%检查。 

Need ensure 1800字. This is around maybe 1500 Chinese chars. Good.

But need "先给结论，再给一句话理由，最后给可执行下一步" each question. We have. Need no mention "建议咨询". Good.

Maybe refine Q1: "哪一件明天开盘前必须完成" explicitly. We did. "哪一件可以等到开盘后" did. "批判/修正" did. Good.

Q2: "在什么条件下你会改选" did. "收益项 vs 回撤项力气" did. "空仓85.82" did. Good.

Q3: "识别错了会怎样表现" did. Good.

Q4: "怎么确认账户状态没被别人/别的进程改过" did check last_login/IP/token owner; maybe need hash of positions/orders? Add "比对本地快照 hash". "避免重复下单" did client_order_id. Good.

Q5: "有没有不违规又能保住归类" did. Good.

Q6: "漏了什么" did. Good.

Need maybe include specific commands/files/numbers. We include.

Potential issue: Q2 "多空/多单" maybe futures can short. For commodity momentum, cross-sectional long-short but A-share? Futures okay. Need margin. But okay.

Need keep no background repetition. We use some context but not repeat. Fine.

Need final only. Ensure no markdown tables maybe bullets. Could use Q headings. Under 1800. Let's produce.
