# DeepSeek 咨询（2026-09-30）：tick 上第 6 处裸网络调用该不该包（下游有回退价）

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含真实标的）。
> ⚠ 顺序按用户授权：**先我分析 → 再问 DeepSeek → 最后我的深度思考**。

## 我的提问（全文）

> ⭐ 直接给结论与可执行判据，⛔ 不要长篇推理。我要一个**取舍判决**。
> 
> 【场景】单人-单机、长期自动运行的 A 股**纸面**交易守护进程（非实盘）。
> 一个「主循环」每 15 分钟跑一次，它内部更新一个心跳时间戳；
> 一个外部看门狗若发现心跳停滞 > 300 秒，就**杀掉并重启**该进程。
> 
> 这个守护进程里，同一类缺陷已经出现过 **5 次**，定义是：
> **「主循环线程上的同步【无界】网络调用」** —— 一旦那个网络调用卡住（网络库在某种 SSL 读取卡死
> 的情况下，即使设了 timeout 也不生效），主循环就停 ⇒ 心跳停 ⇒ 300 秒后被看门狗杀掉。
> 前 5 处都用同一个修法：把一个现成的复用件 `_bounded_fetch(fn, label)` 包在外面 ——
> 它的语义是「另起一个 daemon 线程跑 `fn`，最多等 N 秒；**超时/异常/触顶都返回 `None`**」，
> 并且有在册线程上限（防"只准入不回收"导致线程无界累积）。
> 
> 【现在发现的第 6 处，形态与前 5 处略有不同】
> 这一段是「**尾盘强制平仓**」路径：把某个账户的全部股票持仓卖掉。它先一次性取所有持仓的行情：
> 
> ```python
> symbols = [p.symbol for p in positions]
> sc = Client(cache_enabled=False, rate_limit_per_minute=300)   # 关缓存 ⇒ 每次都真的出网
> quotes = sc.get_stock_quotes(symbols)                          # ← 裸调，无界
> price_map = {}
> if quotes is not None and len(quotes) > 0:
>     for r in quotes.itertuples():
>         price_map[str(r.code)] = float(r.price)
> 
> for pos in positions:
>     price = price_map.get(pos.symbol, pos.current_price or pos.avg_cost or 0)   # ← 有回退
>     if price <= 0:
>         continue
>     ... 下单卖出（用 price 作限价）...
> ```
> 
> ⭐ **关键事实（我一手读的，请据此判）**：
> 1. **下游【本来就】对「拿不到行情」有明确回退** —— 它取 `price_map` 里没有的话，回退到
>    「最新记录价 → 否则成本价 → 否则 0」，而 0 就跳过该标的。⇒ ⭐ **「拿不到」这个状态
>    【今天就可达】**（任何异常/空响应都会产生它），⛔ **不是我这次修法新引入的状态**。
> 2. 该行情接口的**自带注释**写着它「无硬超时，慢的时候曾卡过 21 分钟」。
> 3. 不修的话，最坏情况是：**卡住 ⇒ 主循环停 ⇒ 心跳停 ⇒ 进程被杀 ⇒ 这一轮强平完全没发生**
>    （而且是「静默地没发生」）。
> 
> 【请判】
> Q1. 这一处该不该**照前 5 处的同一修法包一层**？请给**一条可复跑的判据**。
> Q2. ⚠ 我最担心的点：包了之后，卡住时 `quotes` 会是 `None` ⇒ 强平会用**回退价**（最新记录价/成本价）
>     去下单 —— 这可能是一个**不准的成交价**。⭐ 那么「**用可能不准的回退价强平**」与
>     「**这一轮强平根本不发生 + 进程被杀**」这两者，在**纸面交易**这个前提下，哪个更坏？
>     请给一个**能写进代码注释的一句话理由**。
> Q3. 我漏了什么？特别是：**有没有第三种做法**同时避开这两者？
>     （⚠ 我能想到的：把「回退价」与「实时价」在日志里分开标记，让事后能分辨 —— 但那是加可观测性，
>       不是改行为。请判它值不值。）
> Q4. ⚠ 同一批里还有一处：某「市场状态判定」函数里也有一处裸调取指数行情，
>     但那个 Client 是**开了缓存**的（命中缓存时不出网），且它的结果只影响一个「市场regime标签」，
>     不影响下单价格。⭐ 同样是「已修 5 处」的同一类 —— **它要不要同样修？** 给一句话判据。
> 
> 【约束】单人维护，注意力是唯一稀缺资源；⛔ 不接受「要天天盯」；⛔ 不许静默降级。

### 结论（`content`）

**Q1 判决：该修。照前 5 处包 `_bounded_fetch`。**
可复跑判据：
> 若调用满足 `在主循环线程 && 可能真实出网 && 无硬超时保证 && 卡住会阻心跳`，四项全真，就必须 `_bounded_fetch`。

此处四项全真：`cache_enabled=False`、注释说可能卡 21 分钟、心跳在主循环。包。  
参数上取 `N` 保证 `N + 本轮其他同循环阻塞 < 300s`，例如 30–60s。

**Q2 判决：纸面交易下，「静默漏平 + 进程被杀」更坏。**
代码注释一句话：
> 纸面交易先保强平闭环和进程存活；超时回退价必须打 `price_source=fallback_timeout` 并告警，错价可审计，静默漏平+被杀不可接受。

即：回退价可以暂用，但绝不许静默；必须日志/指标标明 `live / last / cost / skip`。

**Q3 你漏了什么：**
- 卖单本身若也是同步出网，同一类缺陷；且有副作用，不能简单 `_bounded_fetch` 后重试，除非有幂等键。
- `None` 原因要区分：`timeout / exception / thread_cap`，否则仍是变相静默降级。
- 回退价当限价卖，可能不可成交；要确认纸面撮合语义，否则“回退强平”可能仍没平掉。
- 第三种做法：主循环只入队强平任务，worker 拉行情+下单；拿不到实时价就 `pending + 告警/重试`，不假装成交、不阻塞心跳。若尾盘有硬 deadline，则不存在同时避开的魔法，只能二选一：`fallback + 标记` 或 `显式失败告警`。
- 日志区分实时价/回退价：值得，且必须做；但它不是行为修改，不能替代 Q1/Q3。

**Q4 判决：同样修。**
一句话判据：
> 只要缓存 miss 时它仍会在主循环同步出网且无硬超时，就按同一 `_bounded_fetch` 修；缓存命中率不是超时上界。

### 推理链（`reasoning_content`）

We need answer Chinese. Need direct conclusions and executable criteria, no long reasoning. Need judge Q1-Q4. Need likely answer: Q1 yes wrap with _bounded_fetch. Q2 in paper trading, missing round + killed worse than inaccurate fallback? Need nuance: paper trading no real money, but process kill/violation of forced liquidation means simulation state diverges, maybe more dangerous for strategy evaluation? Need decide. In paper, inaccurate fill price corrupts P&L but a skipped liquidation also corrupts P&L and kills heartbeat causing restart, maybe repeated. Which is worse? We need give one sentence for code comment. Since paper, priority is liveness and deterministic completion; use bounded fetch and fallback. But "不许静默降级": must log explicit fallback flag. The code already has fallback. Need maybe use _bounded_fetch and if None, fallback price, log WARNING with reason and price source. That avoids silent degradation. Q3 third way: precompute quotes earlier/decouple? Use cached last-known price? Limit orders at fallback? Maybe bounded async fetch with stale last quote? Third method: split: never let quote fetch block liquidation. Use bounded fetch; if timeout, either (a) fallback as designed, or (b) place sell at fallback but mark? Need simultaneously avoid both inaccurate fallback and no liquidation. Possible: use last known real-time quote if stored, else fallback; or use market order? But if no live price, any limit order at fallback may not fill. In paper, you can choose reject/skip? Hmm.

Need answer Q3: What missed? Maybe the correct third way is to make forced liquidation not depend on fetching all quotes synchronously; use whatever price map available from prior cycles/cache, and if stale beyond threshold, still submit "paper sell" at fallback with price_source tag. Or use bounded fetch with a stale-while-revalidate cache. But Q says "同时避开这两者" i.e. avoid inaccurate fallback and avoid no liquidation+kill. Is there third way? Need propose: decouple price acquisition from liquidation execution: persist a "liquidation intent" / outbox, then process in a separate worker with bounded fetch; main loop only enqueues, so heartbeat continues. Then eventually if live quote unavailable, either wait? But if process killed not? If worker bounded and fails, intent remains pending and retried; no silent no-op. But if forced liquidation must happen at end-of-day, waiting may miss deadline. Another: use the previous cycle's live quote map (captured earlier) and mark stale; if no live quote, submit sell at fallback with `price_source=fallback_timeout` and `liquidation_pending_check`? That still uses fallback. To avoid both, need get live quote via separate process/thread with hard kill? Python cannot kill thread. Could use subprocess with timeout; but if child hangs, kill it. That can bound without losing main. But if timeout, still no live quote. To avoid inaccurate fallback, maybe do not execute liquidation, but ensure main loop survives and enqueue retry; but if deadline passes, no liquidation. That's second bad. Unless use exchange's close/auction? In paper, maybe can use current market data snapshot from another source? Hmm.

Third path: At start of tail liquidation, compute prices from a non-blocking local cache updated by a separate quote daemon; the liquidation path never calls network. If cache missing, use fallback? Still inaccurate. If cache missing, maybe fail loud and do not liquidate? That's second. But if quote daemon is independent, process not killed and can retry until close; maybe liquidation can still happen if network returns before deadline. That avoids process kill. It doesn't avoid missing liquidation if network remains down until close. But no method can guarantee live price if network down. In paper, maybe can assume fallback is acceptable if marked. Need answer likely: Q1 yes. Q2 fallback worse? Wait the question asks compare "用可能不准的回退价强平" vs "这一轮强平根本不发生 + 进程被杀" in paper trading. Which is worse? Need decide. In paper, no real financial loss. But objective of paper trading is simulate strategy/risk. A forced liquidation that doesn't happen at all (and process death) is worse for correctness/liveness than using stale fallback? Let's reason. If using fallback price, you may record an inaccurate sell price. But at least position closed in paper ledger and process continues. If not happen, position remains, process killed, state inconsistent, and repeated restarts. In paper, survival/completion is more important than exact price? However inaccurate fill price can corrupt P&L and mislead strategy evaluation. But skipped liquidation also corrupts and may be catastrophic in live. Since paper only, choose fallback with explicit marking. But maybe because paper trading's purpose is to evaluate, price accuracy matters. Yet the alternative includes process death and silent miss. In live, missing liquidation is worse. In paper, both are bad but process kill is operationally worse; fallback price at least bounded error and observable. Need code comment one sentence: "纸面交易下，先保证强平闭环和守护进程存活；回退价必须打上 price_source=fallback_timeout 并告警，准确性风险可审计，而整轮强平缺失+进程被杀不可接受。" That's more than one sentence but can be one sentence with semicolon.

Q4: Market regime function with cached Client: Should wrap? Need one-sentence criterion. If call can block main loop even with cache miss, then yes. Cache only reduces probability, not bounded. But maybe result only affects regime label, not order price. Still same defect class: sync unbounded network on main loop. If cache can miss and then network call can hang 21 min, then wrap. If cache is guaranteed always hit? Then no. Since cache命中时不出网, but cache miss possible => unbounded. So yes, wrap. One sentence: "只要它仍可能在主循环线程上因缓存 miss 出网且该网络库可能无硬超时卡住，就按同一 _bounded_fetch 修；缓存不是超时上界，regime 标签也不改变心跳会被拖死。" This is direct.

Need also maybe mention for Q1 executable criterion: "若调用位于主循环线程且可能发出网络 I/O，并且该网络库/接口无硬超时保证，则必须包；用 history: 前5处+注释21分钟 => yes." Could provide repeatable checklist:
- Is call executed synchronously in main loop? (call stack no worker)
- Does it perform network I/O on cache miss / cache disabled? yes
- Does it have a hard timeout enforceable at OS/library level? no (comment says no hard timeout)
- If it hangs, does heartbeat stop? yes
=> Must wrap. If any "no" then not required. But Q1 asks one executable判据. We can give Boolean formula. Need include maybe "grep/AST": any call to Client.* on main thread without _bounded_fetch wrapper and not guaranteed cache hit with TTL? Hmm.

Need address "不许静默降级": Must not silently fallback. Existing fallback is not new, but when wrapping, timeout returns None. Need ensure log/warning/metric. Could say: wrap with _bounded_fetch; on None, log `liquidation_price_fallback` with symbol, source, original exception/timeout, and continue fallback. If fallback price source is avg_cost/0, skip with explicit error. That's not silent. Could maybe add metric.

Need maybe discuss Q2 nuance: If "纸面" but strategy evaluation relies on prices, using wrong fallback could make P&L garbage. But skipped liquidation + process kill also garbage and worse due to repeated kills. Maybe a third method is to use fallback but record as unfilled? Wait paper trading could simulate forced liquidation at fallback but mark fill as "synthetic/fallback" and later reconcile? In paper, maybe you can defer actual P&L impact? Hmm.

Let's parse user's scenario carefully.

They have a daemon for paper trading. Main loop every 15 min. Watchdog kills if heartbeat stale >300s. Same defect 5 times: sync unbounded network call on main loop. Fixed by _bounded_fetch(fn,label): spawn daemon thread runs fn, wait max N seconds; timeout/exception/limit returns None; has thread cap. Sixth location: tail-end forced liquidation path. It first fetches all positions quotes with Client(cache_enabled=False, rate_limit_per_minute=300), quotes = sc.get_stock_quotes(symbols) naked. Then price_map. For each pos, price = price_map.get(pos.symbol, pos.current_price or pos.avg_cost or 0); if <=0 skip; else sell order with price as limit.

Key facts:
1. Downstream already has clear fallback for no quote. Fallback: latest recorded price -> cost -> 0 skip. So "no quote" state reachable today. Not newly introduced.
2. API comment says no hard timeout, slow once stuck 21 min.
3. If not fixed: stuck -> main loop stops -> heartbeat stops -> killed -> this round forced liquidation completely didn't happen (silent).

Q1: Should wrap? Yes.
Q2: Concern: after wrap, if stuck, quotes None => forced liquidation uses fallback price. Compare "using possibly inaccurate fallback price to force liquidation" vs "this round forced liquidation doesn't happen + process killed" in paper. Which worse? Give one-sentence reason for code comment.
Q3: What missed? Third way? They thought logging fallback vs real price. Is it worth? Q4: Another naked call in market status function, Client has cache enabled (cache hit no network), result only affects market regime label, not order price. Same class already fixed 5. Should it be fixed? One-sentence criterion.

Need possibly mention "thread cap" issue: _bounded_fetch has registered thread cap. If call hangs forever in daemon thread, it consumes a slot until process exit? Wait _bounded_fetch semantics: daemon thread runs fn, wait N; timeout returns None. The thread continues running until fn returns. Thread cap prevents unbounded accumulation. But if each occurrence hangs, eventually cap hit, returns None for all? That could affect. But not asked. Maybe Q3 missed: If _bounded_fetch returns None due to thread cap, same fallback. Need log reason. Also for forced liquidation, if using daemon thread and main continues, the hung thread may later complete and maybe side effects? Here fn is only fetching quotes, no side effect. Good. For sell orders? The actual sell order not wrapped? It might also be network? Wait code says "... 下单卖出（用 price 作限价）..." That likely also is synchronous network call to broker? In paper trading maybe internal? But if it's network, also unbounded? The defect defined as "主循环线程上的同步无界网络调用" and they're focusing on quotes fetch. But the sell order itself might also be network call. Is that wrapped? Maybe not. Q3 "What did I miss?" Could be: the per-position sell order call may also be unbounded network on main loop. If the broker/paper order API can hang, wrapping only quote fetch doesn't fix forced liquidation path. Need mention? The code snippet includes "... 下单卖出..." maybe also network. But the known 6th is quote fetch. In Q3, maybe missed: The loop over positions and order placement can itself be long; if many positions, even bounded fetch doesn't bound total time. Also _bounded_fetch per call? Here one call for all. The actual order placement may be unbounded. Need check. The scenario: "它先一次性取所有持仓的行情 ... 裸调，无界 ... for pos... 下单卖出..." They call this path. The defect is quote fetch. But if order placement is also network, that's a seventh. Need mention as missed. However the question asks "我漏了什么？特别是：有没有第三种做法同时避开这两者？" So we can say: You missed that the actual sell order calls (and possibly position fetch) may also be sync unbounded; the criterion applies to every main-loop network call, not just quote fetch. Also missing: _bounded_fetch returns None on timeout, but if timeout is too short for batch quotes, you'll fallback unnecessarily. Choose N < watchdog margin? Need compute. Watchdog 300s. Main loop every 15min. _bounded_fetch N must be < 300 - other loop time. Maybe N=30s? But API slow 21min. Need N maybe 20s or 30s. But for liquidation, maybe can wait longer? However any wait on main loop counts toward heartbeat. Need heartbeat should be updated by separate thread? Wait main loop updates heartbeat. If _bounded_fetch waits N seconds inside main loop, heartbeat doesn't update during that wait. Watchdog kills if >300s. So N must be <300s minus margin. If N=30s, ok. If batch quotes normally takes >30s, fallback. Need mention set N below watchdog threshold (e.g., 30–60s) and log. But not central.

Third way: Decouple heartbeat from main loop? Actually a robust design is move heartbeat to independent thread that updates as long as process alive, not main loop. Then watchdog won't kill due to main loop blocked. But user wants main loop stuck? If heartbeat independent, watchdog won't restart, but main loop still stuck and no operations. That's worse? They want watchdog restart. But for Q3, third way to avoid both inaccurate fallback and no liquidation+killed: use a separate worker process/thread for quote fetching with hard kill? Let's think.

The two bad outcomes:
A. Bounded fetch timeout => quotes None => use fallback price (inaccurate fill).
B. No wrap => hang => heartbeat stops => watchdog kills => no liquidation.

Third way to avoid both: separate the network fetch from liquidation decision so main loop remains live; if live quote unavailable by deadline, don't use inaccurate fallback nor silently skip; instead persist a pending liquidation task and retry until a hard cutoff, or fail loudly/alert. But if cutoff reached, either skip (bad B) or fallback (bad A). Unless you have another price source: e.g., use last known quote from a continuously updated cache that is not stale beyond threshold. If stale too old, maybe use market order? But limit order needs price. In paper trading, maybe you can simulate at next available quote when it arrives; not require current price. That avoids inaccurate fallback and no liquidation: record a "pending forced liquidation" and execute later when quote arrives; process remains alive. But if end-of-day, executing later may be after close, also inaccurate. However in paper, you could mark as "deferred liquidation" with timestamp and later fill at next quote. But forced liquidation at tail should happen before close. If quote unavailable until after close, any price is inaccurate. Hmm.

Maybe third method: Use `_bounded_fetch` but on timeout do **not** execute fallback-price sell; instead retry the whole quote fetch in a background thread with hard deadline, while main loop continues. If deadline not met, raise explicit `LiquidationDataUnavailable` and abort the round with an alert, not silent. This avoids inaccurate fallback and avoids process kill. It still means liquidation doesn't happen this round if network remains down, but not silently and process not killed. The question says "这一轮强平根本不发生 + 进程被杀" as combined. Third way can avoid process kill and silent no-op, even if liquidation delayed. But if it must happen this round, no. But in paper, maybe acceptable. Need decide.

Q3 asks "有没有第三种做法同时避开这两者？" i.e., avoid inaccurate fallback and avoid no liquidation+kill. We can answer: Strictly, if the only authoritative price source is that hanging call, you cannot guarantee both by wrapping alone. The only way is to move price acquisition off the main loop and make liquidation a durable/retryable task: main loop enqueues liquidation; a worker fetches quotes with hard timeout; if unavailable, keep task pending and alert; do not kill main loop. Then you avoid process kill and avoid fallback-price fill. But if forced liquidation has a hard deadline, you must choose fallback vs defer; there is no magic. In paper, defer+alert is the clean third path if deadline allows. If deadline is hard, use fallback+tag. This is nuanced.

But user wants "直接给结论与可执行判据". Maybe answer should be concise. We can structure:

Q1: 修。判据：`if 调用在主循环线程 && 可能出网 && 无硬超时保证 && 卡住会阻心跳 => 必须 _bounded_fetch`。此处全真。Set N < 300s, e.g. 30–60s.

Q2: 纸面交易下，静默不发生+杀进程更坏；用回退价但必须显式标记/告警。代码注释一句话："纸面前提：先保证强平闭环与进程存活，回退价必须打 fallback 标签并告警，让错价可审计；静默漏平+被杀不可接受。"

Q3: 漏：下单卖出本身也可能无界；_bounded_fetch 的 None 原因要区分 timeout/exception/thread_cap；回退价来源要记录，不是静默。第三种：主循环只入队，独立 worker 执行行情+强平，带硬 deadline/重试；若 deadline 前拿不到实时价，不假装成交，任务挂起并告警/重试，避免杀主循环和回退成交。若尾盘硬 deadline 不允许挂起，则没有同时避开；只能 fallback+标记。日志区分实时/回退值值得，且应与 Q2 一起做，不是替代行为修改。

Q4: 修。判据：只要缓存 miss 时仍在主循环同步出网且无硬超时，就同样包；缓存命中概率不是超时上界。若不修，regime 标签也可能拖死心跳。 If cache guaranteed always hit? no, cache_enabled doesn't guarantee.

Need maybe mention "不许静默降级": The existing fallback is a degradation. Wrapping introduces timeout causing fallback. Must log a warning/metric `forced_liquidation_price_source=fallback_timeout` and reason. If price <=0 skip must log error and maybe raise/alert. "静默" not allowed. For Q1, if using _bounded_fetch, on None log `quotes_timeout` before fallback. Also maybe if `quotes is None` due to exception, log exception. But _bounded_fetch returns None, maybe doesn't expose reason? It has label. Could modify to return (None, reason) or log inside. If not, at least log label and "None". Need maybe mention.

Need maybe discuss "thread cap" and daemon thread side effects. For quote fetch, no side effect. For order placement, wrapping with _bounded_fetch could be dangerous because if timeout, the order may still execute later; duplicate orders. So don't blindly wrap side-effecting order calls with same _bounded_fetch unless idempotency/client order id dedup. But Q1 only about quotes fetch. Q3 can mention: actual order placement needs idempotency if bounded. Important. The _bounded_fetch semantics: runs fn in daemon thread, waits N, returns None on timeout. If fn has side effect (placing order), timeout may return None though order eventually placed, leading to duplicate if retry. So for order placement, need idempotency key or don't retry. This is a missed point.

Need maybe compute N: watchdog 300s. Main loop every 15 min. If _bounded_fetch waits N, heartbeat stale only during call. Need N + rest < 300. Choose N=30s? But if multiple such bounded calls sequentially, sum must < 300. If there are multiple network calls, each can wait N; total could exceed. Need global budget? Could be missed. The main loop may have other bounded calls. If each waits 30s, five calls = 150s. Still <300. But if 10 = 300. Need ensure aggregate. For forced liquidation batch, one fetch. But Q3 "What missed": aggregate timeout budget. Need mention? Maybe too much. But "attention scarce" maybe not. We can include in missed: choose N and ensure total main-loop blocking per iteration < watchdog threshold. If multiple bounded calls, use one global deadline. That's important.

Let's craft final answer with sections. Desired oververbosity 5; user wants direct conclusions. We can be concise but include necessary. Use Chinese.

Need ensure no "long reasoning". Provide conclusions and criteria. Could format as:

**Q1 判决：修。**
判据（可复跑）：对主循环调用栈里的每个网络调用执行：
```
if on_main_loop && may_network_io && no_hard_timeout && hang_blocks_heartbeat:
    must_wrap(_bounded_fetch)
```
此处四项全真：`cache_enabled=False`、注释“21分钟”、心跳在主循环。所以包。参数：`N` 取 30–60s，且保证本轮所有 `_bounded_fetch` 总等待 < 300s。

**Q2 判决：纸面下，“回退价强平”优于“静默漏平+被杀”。**
注释一句话：
> 纸面交易先保强平闭环和进程存活；超时回退价必须打 `price_source=fallback_timeout` 并告警，错价可审计，静默漏平+被杀不可接受。
如果纸面用途是价格精度敏感的 P&L 研究，回退价不能当真实成交；但仍不能让它阻塞主循环，改走 Q3 的异步/挂起。

**Q3 漏项/第三法：**
- 漏：`... 下单卖出 ...` 本身若也是同步网络调用，同样要处理；有副作用不能用简单 `_bounded_fetch` 重试，需幂等键。
- 漏：`_bounded_fetch` 返回 `None` 的原因要区分 timeout/exception/thread_cap，否则还是变相静默。
- 第三法：主循环只写“强平任务”入队/持久化，worker 带硬超时拉行情并执行；拿不到实时价则任务保持 pending + 告警/重试，不假装成交、不阻塞心跳。若尾盘有硬 deadline，则不存在同时避开的魔法，必须二选一：fallback 成交并标记，或显式失败告警。
- 日志区分实时/回退价：值得，且必须做；但它不是行为修改，不能替代 Q1/Q3。

**Q4 判决：同样修。**
一句话判据：
> 只要缓存 miss 时它仍会在主循环同步出网且无硬超时，就按同一 `_bounded_fetch` 修；缓存命中率不是超时上界。

Need maybe mention "不许静默降级": On None, log warning with label, symbols count, reason, fallback source per symbol; if price<=0 skip log error. Could include.

Need maybe answer Q4 "市场状态判定" with cache enabled. Is it "同样修"? Yes. But maybe if cache enabled and result only regime label, does it affect? The call still can hang on cache miss. Since cache_enabled=True, if miss, it goes network. API no hard timeout. So yes. One sentence criterion as above.

Potential challenge: Q2 "哪个更坏?" Need be definitive. We said fallback better in paper. But is that correct? Let's re-evaluate.

Paper trading: If using fallback price, it may record a sell at latest record/cost. That could be wildly inaccurate. In paper, maybe the purpose is to simulate actual trading. An inaccurate forced liquidation can corrupt performance metrics, leading to wrong strategy decisions. Missing liquidation + process killed is a visible operational failure; maybe you can detect and fix. But if it's "silent" not happen, that's bad. However process killed is not silent? Watchdog kills and restarts; maybe logs? They said "而且是静默地没发生" meaning no liquidation, not necessarily no kill. The kill may be logged. But if process auto-restarts, might be unnoticed. In paper, no financial loss. But if this is a guard for live later, missing forced liquidation in live is catastrophic. But scenario explicitly paper. Which is worse in paper? Maybe "用不准的回退价强平" is worse because it corrupts paper data invisibly; if you just skip, you know position remains and can retry? But they said process killed, so state? Maybe after restart, positions still exist and next cycle may attempt again? Wait if process killed during forced liquidation before selling, positions remain. On restart, if still tail-end? Maybe not; time passed. So forced liquidation might never happen. In paper, position remains open, maybe next day? If strategy expects flat overnight, this changes risk. That's bad. Inaccurate price closes position but at wrong P&L. Which is worse? Hmm.

The user's Q2 asks: "⚠ 我最担心的点：包了之后，卡住时 quotes 会是 None ⇒ 强平会用回退价（最新记录价/成本价）去下单 —— 这可能是一个不准的成交价。⭐ 那么「用可能不准的回退价强平」与「这一轮强平根本不发生 + 进程被杀」这两者，在纸面交易这个前提下，哪个更坏？"

They likely expect: In paper trading, the whole point is accurate simulation, so using inaccurate fallback price might be worse than not executing? But missing forced liquidation + process killed means liveness failure. Let's think from engineering. If paper trading, no real money. The biggest risk of fallback price is data corruption. But you can mark it. The biggest risk of no liquidation+kill is state not matching intended strategy, and process restarts. Which is worse for long-term unattended? Process kill due to unhandled hang is exactly what the 5 fixes were preventing. If you don't wrap, you continue to have watchdog restarts, losing operations. If you wrap, process survives and liquidation completes. In paper, completion with approximate price is likely more acceptable. The user's constraint "不许静默降级" suggests they worry about fallback being silent. If we log, it's acceptable. So yes, fallback better.

But maybe the "correct" answer could be: Neither; because the downstream fallback already existed, so wrapping doesn't introduce a new bad state. The only new thing is that timeout triggers the already-existing fallback more often. Since "拿不到" is already reachable, the comparison should be between "existing fallback" and "no liquidation+kill"; the former is already part of system semantics. So wrap. This supports fallback better. Good.

Need maybe mention "if fallback price is used to place sell order, in paper trading it may fill immediately because limit price? Wait limit sell at fallback price: if fallback is above market, order may not fill. But paper trading may simulate order fill at limit? Not sure. If using price as limit, and fallback is cost price, a sell limit above market won't fill. So "强平" may not actually fill, just order submitted. That might be another issue. In live, forced liquidation should use market or aggressive limit. But out of scope. Could mention in Q3? Maybe: If forced liquidation must guarantee fill, a limit order at fallback may not fill anyway. But scenario says paper trading. The code uses price as limit. If quote missing, fallback price may be stale/cost, maybe not marketable, so no fill. That means even with fallback, liquidation may not occur. Hmm. This is important. The "用回退价强平" might be a misnomer; it's placing a limit sell at fallback. If fallback is cost price and market dropped, limit sell above market won't execute. In paper, maybe it simulates? If paper engine matches market, it won't fill. So the comparison "用不准的回退价强平" assumes it fills at fallback. But maybe paper broker executes at limit if market crosses. If not, it's just an order. But not asked. Could mention as missed: verify paper broker fill semantics; if fallback price is not marketable, you haven't actually liquidated, you've just placed a stale limit. For true forced liquidation, on timeout either use market order or a safe aggressive limit, or explicit fail. But this might be too deep. However Q3 asks "我漏了什么？" This could be a good point: You may be conflating "submit sell order at fallback price" with "flat position". If fallback is stale/cost and used as limit, it may not fill; so the fallback path may still not liquidate. Need ensure order is marketable or paper engine treats it as forced. This is important. But maybe the code "下单卖出（用 price 作限价）" means in paper it may fill at that price. We don't know. But as a judge, we can mention.

Need maybe also mention "Client(cache_enabled=False, rate_limit_per_minute=300)" has rate limit. If many symbols, get_stock_quotes may do multiple requests, each could hang. _bounded_fetch wraps entire fn, so if multiple symbols, timeout N applies to whole batch. Good. But if it times out, the daemon thread may still be making requests and consuming rate limit. Thread cap prevents accumulation but stuck threads may consume rate limit. Next cycle could hit rate limit and fallback. Need log. Maybe not.

Need answer "可复跑判据": Could be a checklist or a grep. We can provide:
```
grep -R "Client(.*cache_enabled=False" -n .
```
and trace to main loop. But "一条可复跑的判据" maybe one Boolean.

Let's draft final in Chinese with direct. Keep concise.

Potential final:

```
Q1 判：修。
可复跑判据：对每个 Client.* 调用，若
  (1) 调用栈在主循环线程；
  (2) 存在 cache miss 或 cache_enabled=False 故可能真实出网；
  (3) 该接口无硬超时保证；
  (4) 卡住会阻塞心跳；
四项全真 ⇒ 必须 _bounded_fetch。
此处四项全真，故包。N 取 30–60s，且本循环所有 bounded 等待总和 < 300s。
```

Q2:
```
判：纸面下，后者更坏。
写法注释：纸面交易先保强平闭环和进程存活；超时回退价必须打 price_source=fallback_timeout 并告警，错价可审计，静默漏平+被杀不可接受。
```
Maybe "后者更坏" means no liquidation + killed. Yes.

Q3:
```
漏：
- 卖单本身若出网，也是同一类；有副作用，不能用简单 _bounded_fetch 后重试，除非有 idempotency key。
- None 的原因要区分 timeout/exception/thread_cap，并逐 symbol 记 fallback 来源。
- 若 fallback 当限价且不可成交，你仍可能没平掉；需确认纸面撮合语义。
第三法：主循环只入队强平任务；worker 拉行情+下单，带硬 deadline/重试。拿不到实时价就 pending+告警，不假装成交、不阻塞心跳。若尾盘硬 deadline，则没有同时避开；必须选 fallback+标记或显式失败告警。
日志区分实时/回退价：值得，必须做；但不能替代行为修改。
```

Q4:
```
判：修。
一句话判据：只要缓存 miss 时仍会在主循环同步出网且无硬超时，就同样包；缓存命中不是超时上界。
```

Need ensure "⛔ 不许静默降级" addressed: "on None log WARNING; price_source per symbol; if skip price<=0 log ERROR; metric."

Could add at end:
```
落地要求：quotes None 时必须 log(label, symbols_count, reason, fallback_counts)；下单时 price_source=live|last|cost|skip 入库/日志。
```
This is useful.

Need maybe mention "thread cap" in _bounded_fetch: If thread cap hit, returns None. Need log `thread_cap`. Good.

Need final not too long. Desired oververbosity 5. We can include bullet list. Avoid long reasoning. Use headings.

Let's also consider if there is any risk in wrapping quote fetch with _bounded_fetch: The daemon thread may continue after timeout and then what? It only fetches quotes and returns to nowhere. No side effect. Safe. But if it uses `Client` object and rate limiter, it may continue consuming rate limit. Not major.

Need maybe answer Q1 "照前5处同一修法包一层" - yes. "包在哪一层?" Wrap `sc.get_stock_quotes(symbols)` call:
```python
quotes = _bounded_fetch(lambda: sc.get_stock_quotes(symbols), label="tail_liquidation_quotes")
```
But note `_bounded_fetch` returns None on timeout/exception/limit. Good.

Need maybe mention "N" parameter. The existing `_bounded_fetch(fn,label)` has max wait N. For tail liquidation, if N too short, may timeout normally. Need choose N based on p99 latency. But due to no hard timeout, any N < 300. If normally quote fetch takes e.g. 2s, N=30s. If batch large, maybe 60s. But user didn't ask. We can say "N < 300s minus margin; e.g., 30–60s, and aggregate < 300s." Good.

Need maybe discuss Q4: "市场状态判定" with cache enabled: If it only affects regime label, could you not wrap and let watchdog kill? The result not critical. But the call can still block heartbeat. The defect class is about main loop liveness, not downstream impact. So yes. If the call is on a separate worker or has hard timeout, no. If cache hit guaranteed, no, but not. So yes.

Potential issue: Q4 "同一个 Client 是开了缓存的（命中缓存时不出网）" maybe if cache always has index quotes? Not guaranteed. So wrap. One-sentence criterion: "是否可能 cache miss 后无硬超时出网并阻塞主循环？是则修，否则不修；regime 标签不影响能否卡死心跳。" Good.

Need final in Chinese. Use bold. Let's compose.

Need ensure not "长篇推理". Keep direct. We'll use "判决" and "判据". Maybe final around 1000 Chinese chars. That's fine.

Let's final.
