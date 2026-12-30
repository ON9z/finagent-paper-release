# DeepSeek 咨询（2026-09-29 · 第二十七轮）：**`A111` 的落地形状**

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 用户常设授权逐字：「**遇到待裁决、设计等问题……决策最优后执行。（我授权）**」
> ⚠ **我喂它的全是本次读码/读库得到的**（⛔ 非推断）。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。
> 
> 【场景】单人-单机 A 股量化系统（**未上线，paper trading**，**当前下单入口被闸死=只产信号**）；
> 一个 Agent 维护；人给了常设授权：「遇待裁决/设计类问题 → 分析 → 顾问 → 深度思考 → **决策后执行**」✓
> 
> ════ 一、缺陷（一手读码 + 只读实测，⛔ 非推断）════
> 一个「成交后写记忆」的函数，写进一张记忆表的一行，字段有 `category/content/outcome/`
> `importance/date/dedup_key` —— ⭐ **没有 `context`**。两个写者（同步成交 / 异步订单成交）
> **都**如此 ⇒ 实测：该类别共 **81 行**，其中 ⭐ **62 行 `context` = `None`**（= 卖方成交侧）
> · **19 行 `context` 是完整 dict**（= 另一个「信号侧」写者写的）✓
> 
> ════ 二、下游消费者（同一份源码里逐字）════
> 一个「T+N 回填」函数逐字做四件事：
>   ① `ctx = json.loads(raw) if isinstance(raw,str) else (raw or {})`
>   ② `if not isinstance(ctx, dict): continue`  ← ⚠ **`None` 在这里就被丢掉**
>   ③ 取四个键：`symbol` · `direction` · `check_date` · `signal_date`，
>      **任一为空 ⇒ 也 `continue`**
>   ④ `if check_date > today: continue`（尚未到期）· 然后用
>      `_compute_tn_change(sc, symbol, signal_date, check_date, ctx, horizon)`
>      算「从 `signal_date` 到 `check_date + horizon + 7` 个自然日」的收益，
>      写成 `outcome = profitable/loss` 并回写 `ctx`
> ⇒ ⭐ **所以那 62 行【永远进不了回填】**，学习环看不见它们 ✓
> 
> ════ 三、我这一步实测出来的关键（⚠ 它改变了原候选的形状）════
> ⭐ 那个成交侧写者的**函数签名里只有** `symbol` / `direction` / 价格 / 数量 / 账户 / 订单号 /
> 策略名 —— ⛔ **它手上【没有】`signal_date`，也【没有】`check_date`**（那两个是「信号侧」才有的）✓
> ⇒ ⭐⭐ **所以原候选①「给两个写者补 `context=`」如果只补 `symbol`+`direction`，**
>    **那 62 行只会从「第②道守卫」挪到「第③道守卫」—— 仍然被 `continue` ⇒ 【零收益】**
>    （⚠ 这是我自己的老坑：加了个东西，实测那个数还是 0，而它看起来像「改好了」）✓
> 
> ════ 四、人已经就【要不要供数】表过态（逐字）════
> 「**交易应该给学习，不用想都知道**」⇒ ⭐ 所以问题⛔ 不再是「要不要」，⭐ **是「怎么填」** ✓
> 
> ════ 问题 ════
> 【Q1】⭐⭐ **一笔【成交】的 `signal_date` 与 `check_date` 各该填什么？** 请给**一个**方案 + 判据：
>   (a) 两者都填**成交日**（= 把「入场时刻」当作 T+N 的锚）
>   (b) `signal_date` 从订单里存的 `signal_id` **回查信号表**取真信号日；`check_date` = 成交日
>   (c) 别的形状
>   ⚠ **判据：哪一个既能让回填【算得对】，又不会把「成交侧」和「信号侧」两种记录
>      混成同一个总体**（⚠ 它们现在 `outcome` 语义不同：成交侧写 `executed`，信号侧写 `pending`）✓
> 【Q2】⭐⭐ **这样补齐之后，会不会【双计】？** —— 同一笔交易可能**同时**有一条信号侧记录
>   （已有完整 `context`）和一条成交侧记录（补完也有）⇒ 下游按 `symbol+direction` 聚合时
>   **同一次交易被算两次**。⭐ 请给一个**判据**（能自动判的那种），并说明在**只读**前提下
>   能不能先量出「双计」的规模。
> 【Q3】⚠ **有没有第三种更小的形状**：⛔ 不改写者，⭐ 只让**回填侧**在缺 `signal_date` 时
>   **退回该行自己的 `date` 列**（= 写入日）—— ⚠ 那样**历史那 62 行也能一次救回来**。
>   ⭐ 请比较它与 Q1 的方案：**哪个更不易引入「造假数据」**？（⚠ 我担心「用写入日冒充信号日」
>   会让 T+N 的窗口整体偏移一天，而**偏移不会报错**）✓
> 【Q4】⚠ **为假条件**：什么观察会证明「按你选的方案做」是错的？
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
> · ⚠ 我已付代价：「**一条存在但不在任何自动通路上的断言 = 不存在**」·
>   「**找到真缺陷 ≠ 修它有收益**（改前先量：改完那个数变成几）」·
>   「**加完计数器要确认那个数不是 0**——是 0 就先问『是没走，还是我加错地方了』」·
>   「**授权的是【流程裁决】，⛔ 不是【风险偏好变更】**」。

### 结论（`content`）

【Q1 结论】选 **(c)：日期用 (a)，但必须加 `record_origin` 分区**。  
成交侧填：

```python
context = {
  "symbol": symbol,
  "direction": direction,
  "signal_date": execution_date,   # 实际成交日，不是 memory row.date
  "check_date": execution_date,    # 实际成交日
  "execution_date": execution_date,
  "record_origin": "execution",
  "anchor": "fill",
  "source_signal_id": order.signal_id_or_null,
  "source_signal_date": resolved_signal_date_or_null,
}
```

判据：  
- `execution` 算“成交后 T+N”；`signal` 算“信号后 T+N”。  
- 任何聚合/学习必须先 `partition by record_origin`。缺这个字段的聚合=不合格。  
- `source_signal_date` 只做追溯/去重，**不参与 T+N 锚**。  
- 回填到期条件应是 `check_date + horizon + 7 <= today`，不能只判 `check_date > today`，否则会提前算未来区间。  
- 拿不到实际 `execution_date` 就不填，标 `backfill_block_reason="no_execution_date"`，⛔ 不用写入日冒充。

---

【Q2 结论】会双计，若下游仍按 `symbol+direction` 聚合。  
自动判据：学习单元 = `(record_origin, trade_key)`。  
`trade_key = source_signal_id if not null else order_id`。  
双计候选 = 同一 `trade_key` 同时存在 `record_origin="signal"` 和 `"execution"` 两行。

只读测量：  
- 能精确测 iff 成交行现有持久化里能 join 到 `signal_id/order_id`。  
- 形状：

```sql
SELECT COUNT(DISTINCT trade_key)
FROM memory exec
JOIN memory sig
  ON sig.trade_key = exec.trade_key
 AND sig.record_origin = 'signal'
WHERE exec.record_origin = 'execution';
```

若成交行只有 `content/dedup_key` 里有 `order_no`，则走：

```text
execution_memory -> orders(order_no) -> signal_memory(signal_id)
```

若桥接键不存在：⛔ 不能精确测，只能给上界；不要声称“已量出双计规模”。

---

【Q3 结论】`row.date` 回退方案不做默认。  
它把“写入日”冒充 `signal_date/锚`。异步成交时 `date != execution_date`，T+N 窗口会静默偏移，且偏移不报错。  
且当前 62 行 `context=None`，回退 `signal_date` 仍缺 `symbol/direction/check_date`，救不了全部。

比较：  
- **Q1 更不易造假**：写真实 `execution_date` + `record_origin`。  
- **Q3 更容易造假**：除非有自动断言 `date == execution_date` 且能设 `record_origin`，否则就是造数。  
历史 62 行优先从 order 表回填 `execution_date/source_signal_id`；无桥接键则标 `backfill_block_reason="no_linkage"`，不救。

---

【Q4 证伪】  
- 改完后 `execution` 通过第③道守卫的行数仍=0/62 → 改错地方。  
- 任一聚合不按 `record_origin` 分区仍产生交易集合 → 混总体。  
- duplicate `trade_key` 计数 >0 且结果未去重 → 双计。  
- 异步成交中 `date != execution_date` 比例 >0，且仍用 `date` 当锚 → Q3 错。  
- `signal_id` 回查率低/大量 null，仍进不了第③道守卫 → b 不可行。  
- `check_date + horizon + 7 > today` 仍写 `outcome` → due 判据错。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need follow user: direct conclusions and executable shape, no long reasoning. Need answer Q1-Q4. Need decide scheme. We need reason carefully internally but final concise. Need satisfy. Let's parse.

Context: single-person offline A-share quant, paper, signals only. Agent authorized to decide execute. Defect: memory table rows: category/content/outcome/importance/date/dedup_key no context. Two writers: sync trade / async order fill both no context. 81 rows category, 62 context None (sell-side fills), 19 context full dict signal side. Downstream T+N backfill: parse context; requires dict; then keys symbol/direction/check_date/signal_date; any empty continue; check_date > today continue; compute T+N change from signal_date to check_date + horizon + 7 natural days; outcome profitable/loss write back ctx. Thus 62 never backfilled. Key: fill-side writer signature only symbol/direction/price/qty/account/order id/strategy name; no signal_date nor check_date. Original candidate add context only symbol+direction still fails guard 3 zero benefit. Human says trading should give learning.

Q1: For a fill, what should signal_date and check_date be? Give one scheme + criterion. Options:
(a) both fill date (entry time as T+N anchor)
(b) signal_date from order's stored signal_id lookup signal table true signal date; check_date = fill date
(c) other.
Criterion: which lets backfill compute correctly and not mix fill-side and signal-side records into same population (outcome semantics differ: fill side executed, signal side pending).

Need determine. Need know if order has signal_id stored. They mention signature has order number/strategy name, not signal_date/check_date. It may have signal_id? Problem says (b) signal_date from order里存的 signal_id回查信号表; presumably maybe available? They ask Q1. We need pick one. Need avoid mixing populations. If fill-side rows are executed trades, T+N returns should anchor? For learning, "交易应该给学习" means executed trades outcomes. Signal side pending measures signal hit/miss before execution? Outcome semantics differ. We need keep separate populations. The backfill function calculates from signal_date to check_date+horizon+7. For a fill, if signal_date=fill date and check_date=fill date, then window starts at fill date and ends fill date+horizon+7. That measures post-entry T+N performance. If signal_date=true signal date and check_date=fill date, then window starts at original signal date, ends fill date+horizon+7; includes time between signal and fill. For executed trade learning, you likely want post-execution performance? But the T+N backfill for signal side is about signal quality from signal date to check date+horizon+7. For fill side, to align with signal侧? But criterion says not mix populations. Need decide.

Let's inspect: fill-side outcome initially `executed`, signal-side `pending`. Downstream T+N writes `outcome=profitable/loss` and回写 ctx. If fill-side now backfilled, it becomes profitable/loss. If same trade also signal-side pending becomes profitable/loss. Double counting? Need separate by category? They said same category? "该类别共81行" perhaps both writers same category. Downstream aggregates by symbol+direction, not category? Q2 asks if double count. Need provide auto判据 and read-only measure.

Q1 likely answer (b) if signal_id exists. Because signal_date is actual signal date, check_date = fill date? Wait T+N function uses check_date as end anchor; for signal side, check_date maybe scheduled check date? Let's understand. The function: compute from signal_date to check_date + horizon + 7 natural days. It checks if check_date > today continue. It uses check_date to decide due? Actually if check_date > today continue (not due). Then compute return from signal_date to check_date+horizon+7. That seems check_date is "check date" maybe when to evaluate? If check_date is in future, not due. If check_date is fill date, then evaluate maybe historically. But if fill date today, check_date=today, then window ends today+horizon+7 future => not enough future data? Wait compute from signal_date to check_date+horizon+7. If check_date = fill date = today, then end = today + horizon + 7 future, maybe cannot compute until future. It may just be pending? But backfill checks check_date > today? If check_date = today, not continue; then compute future returns using data up to today? That would be impossible. Maybe _compute_tn_change uses historical data and if end > today returns None? Need infer. It says "尚未到期" if check_date > today continue; then compute from signal_date to check_date + horizon + 7 natural days. That implies if check_date is today, it's due? But end includes horizon+7 after check_date. Maybe horizon+7 buffer for T+N trading days? Actually check_date might be the date after signal when checking? Hmm.

Maybe "T+N 回填" function: It has `check_date` maybe date when the system checked the signal? It computes from `signal_date` to `check_date + horizon + 7` natural days. If check_date not due? Wait if check_date > today, skip; so check_date is the date to check? But end = check_date+horizon+7. That seems check_date is start of horizon? Let's parse: T+N回填: maybe for signal generated at signal_date, after horizon trading days, check outcome. They set check_date = signal_date + something? It uses check_date + horizon + 7 as end date. Hmm.

Let's not overfix. Q1 asks for fill's signal_date and check_date. The two dates in fill context must make downstream not drop. The criterion: compute correctly and not mix populations. Need maybe use actual signal date for signal_date, fill date for check_date, plus a population discriminator in context, e.g. `record_origin='execution'` or `learning_unit='fill'` and `outcome_semantics='executed'`. But Q1 only asks dates. It asks "一个方案 + 判据". We can answer choose (b) if signal_id resolvable; if not, don't fabricate: store as unbackfillable with explicit reason, not fill date. But Q3 asks compare with fallback date column. Need choose. We can maybe pick (c): `signal_date` = actual signal date via signal_id if available; if no signal_id, leave null and mark `context_missing_reason='no_signal_id'`; `check_date` = fill date or maybe `date`? Need "one scheme". But if fill writer lacks signal_id in signature? They said signature has order号/strategy name. It might not have signal_id. But option (b) says signal_id from order. Need know if order stores signal_id. The problem says "signal_date 从订单里存的 signal_id 回查信号表取真信号日"; likely possible if order table has signal_id. But current writer signature doesn't include signal_date/check_date. It may include order_id; can query order table? Need maybe.

Need decide robustly. The human says trading should give learning. We want fill-side records for executed trades. For learning execution vs signal, maybe anchor should be execution date, because actual returns accrue after fill, not from signal. But if we want compare signal-to-trade slippage, use signal date. The T+N function is designed for signal records: from signal_date to check_date+horizon+7. If we pass signal_date actual and check_date=fill date, the window includes signal-to-fill lag. This might be desired for signal efficiency (including delay) but not for executed trade performance. Also it may mix with signal-side record if same signal. To avoid double count, we can use actual signal_date but with different `record_origin='execution'` and aggregate separately. The dates alone don't prevent mixing. Q1 asks "which既能让回填算得对，又不会把成交侧和信号侧两种记录混成同一个总体". Maybe answer (b) plus discriminator `record_origin='fill'`? But they specifically ask dates. Hmm.

Let's read Q1 wording: "一笔成交的 signal_date 与 check_date 各该填什么？请给一个方案 + 判据：(a) 两者都填成交日 (b) signal_date 从订单里存的 signal_id 回查信号表取真信号日；check_date = 成交日 (c) 别的形状 ⚠ 判据：哪一个既能让回填算得对，又不会把成交侧和信号侧两种记录混成同一个总体（⚠ 它们现在 outcome 语义不同：成交侧写 executed，信号侧写 pending）"

Thus they expect choose among a/b/c. Need maybe b, because (a) fabricates signal_date as fill date; (b) uses true signal date and fill date. But check_date=fill date? Is that "算得对"? For fill-side, if we want measure from signal to post-fill, maybe check_date=fill date. But if signal_date true and check_date fill date, the window from signal to fill date+horizon+7. It measures signal-to-fill delay plus post-fill. For execution learning maybe not. Could choose (c): signal_date = actual signal date via signal_id; check_date = actual signal's original check_date, not fill date; plus `record_origin='fill'` and `execution_date=成交日`. Then the T+N return is exactly same as signal-side? That would duplicate. To avoid mixing, maybe for fill side we want `signal_date = fill_date` and `check_date = fill_date` (entry date) plus `execution_date`? But Q3 worries using write date as signal date offsets window by one day. Fill date is actual trade date, not write date. Is using fill date as signal_date "造假"? It's not the signal date, but for execution performance, the relevant anchor is fill date. Maybe call it `entry_date`, not `signal_date`, but downstream expects `signal_date`. To feed downstream, you must put fill date in `signal_date` if measuring post-entry T+N. Is that fabricating? Semantically signal_date means anchor date. If the fill-side observation's learning question is "after I actually bought, what happened T+N later?", then the anchor is fill date. The field name is generic enough? But it will conflict with signal-side semantics. Need add `anchor_type='fill'` or `record_origin='execution'` to prevent mixing.

Option (a): both signal_date and check_date = 成交日. This makes T+N return from fill date to fill date+horizon+7. If downstream expects end = check_date+horizon+7, then setting both fill date gives post-entry window. It doesn't use signal_id. But it may mix with signal side if aggregated by symbol+direction. Need add discriminator/partition. The criterion includes "不会把成交侧和信号侧两种记录混成同一个总体". Dates alone can't. Need context include `record_origin='execution'` and downstream group by it. But Q1 asks for dates; we can answer (c): `signal_date=fill_date`, `check_date=fill_date` for execution-side, plus `record_origin='execution'`; do not use true signal date for execution-side T+N. For signal-side remains true signal date. If need signal-to-fill lag, store separately `signal_date_from_signal` as extra, not overload T+N anchor. This avoids mixing if downstream partitions by origin. But is it "算得对"? It computes post-fill T+N. For executed trade learning, yes. For signal quality, no. But human wants trading give learning, so maybe execution learning.

Need decide based on criterion: "既能让回填算得对，又不会把成交侧和信号侧两种记录混成同一个总体". If use (a) with both fill date, the T+N function for fill records computes post-entry performance. That is correct for execution records. Signal-side records compute from signal date. They are different populations. Add `context['record_origin']='execution'` and `context['anchor']='fill'`; downstream must group by origin. But Q1 says "给一个方案 + 判据"; maybe we can state choose (c) = (a) + origin discriminator + no fake true signal date; if signal_id available store as `source_signal_id` not as `signal_date`. This is a "smaller shape" maybe similar Q3? Wait Q3: third smaller shape: don't change writer, only backfill side fallback to row date if missing signal_date. Compare with Q1. Q1 likely change writer to include context with dates. Q3 changes backfill only. Need distinguish.

The user asks Q3: "有没有第三种更小的形状：⛔ 不改写者，⭐ 只让回填侧在缺 signal_date 时退回该行自己的 date 列（= 写入日）—— ⚠ 那样历史那62行也能一次救回来。⭐ 请比较它与 Q1 的方案：哪个更不易引入「造假数据」？" They worry using write date as signal date offsets T+N window by one day. We need compare. Likely Q3 fallback is worse: row `date` is write date, not fill date; for async fill, may differ from trade date; for sync maybe close. Using it masquerades as signal_date; silent offset; no auto assertion. Q1 using actual fill date or signal_id avoids fake. But Q1 option (a) uses fill date as signal_date, which is not fake if we define anchor as fill. But if field semantically "signal_date", maybe fake. Need be precise.

Maybe Q1 should be (b): use real signal_date from signal_id, check_date = fill date. That avoids using write date. But does it avoid mixing? Need add `record_origin`. It also "成交侧和信号侧" may have same signal_id; if both backfilled, double count. Q2 addresses double count. So Q1 can choose b and Q2 mitigate with unique key.

Let's infer from Q2: "这样补齐之后，会不会【双计】？ —— 同一笔交易可能同时又一条信号侧记录（已有完整 context）和一条成交侧记录（补完也有）⇒ 下游按 symbol+direction 聚合时 同一次交易被算两次。请给一个判据（能自动判的那种），并说明在只读前提下能不能先量出「双计」的规模。"

This suggests Q1 scheme will give fill-side context with signal_date/check_date, enabling backfill. Double counting if downstream aggregates by symbol+direction ignoring origin. Need solution: use `dedup_key`? There is field dedup_key. Maybe signal-side and fill-side dedup_key differ? Need inspect. They have dedup_key. If fill-side can be linked to signal_id, set same `trade_id` or `signal_id`? Need avoid double count by partition: aggregate by `record_origin` separately; or if measuring same trade, deduplicate by `order_id`/`signal_id` and prefer execution row over signal row. Need auto判据: same `symbol+direction+strategy+signal_date+check_date`? But if fill and signal share signal_id, use signal_id. If no signal_id, use order_id. For double counting, count rows where same `signal_id` appears in both origins, or same `order_id`? Need read-only measure: SQL query count join on `symbol,direction,date,strategy`? Need know schema.

Need answer Q2: Yes, double counting risk if downstream groups by symbol+direction. Automatic criterion: define unit of learning as `origin + trade_id` or `signal_id + execution_id`. Count duplicates by key. For same trade, signal-side row and fill-side row should share `signal_id`; if both have non-null `signal_id`, duplication candidate. If only order_id on fill side and signal_id on signal side, join via orders table (order.signal_id). Read-only: query count of fill-side rows that have matching signal-side row on same `signal_id` (or via orders) = potential double count. Also query aggregate results with/without `origin` partition. Can measure now: the 62 fill rows have no context, so no signal_id in context; but maybe order table has order_id/signal_id. Read-only join memory fill rows -> orders -> signal memory rows. If order_id stored? The memory row doesn't have context but maybe content? Need not exact. We can say if order_id/signal_id not in memory row, cannot join from memory alone; can join through orders if fill row has order_no in content/dedup_key. If not, cannot measure exactly in read-only; can measure upper bound by matching fill rows to signal-side rows on symbol+direction+strategy+date proximity. But user wants "只读前提下能不能先量出双计规模". We need state: if the link (order_no/signal_id) is already persisted in memory row or order table, yes; if not, no exact measure, only upper bound. Since current fill writer signature includes order number, likely it can store order_id in content/dedup_key? The memory table has no context but may have content. Need maybe dedup_key contains order id? Unknown. We should say: exact double-count scale is measurable iff every fill row can be joined to its signal row via existing persisted key (`signal_id` in order, or order_no -> order.signal_id). If that key is not currently in the memory row, read-only cannot join exactly; only estimate by matching date/symbol/direction/strategy. Do not assume.

Need Q3: compare Q1 vs fallback. Q1 modifies writers to write context with correct anchor/dates and origin. Q3 modifies backfill to fallback to row date when missing signal_date. Q3 can救历史 62 rows without writer change. But uses写入日 as signal_date. Risks: row date may be execution date? If memory write happens immediately after fill, date maybe fill date. But async order成交 may write later, date = write date, potentially T+1/T+N. It silently shifts window. No error. It also treats signal_date and check_date? If fallback signal_date=date, what check_date? It says missing signal_date, fallback to its own date column. But downstream also needs check_date. If context None, no check_date either. Wait Q3 says "在缺 signal_date 时退回该行自己的 date 列". But the 62 rows have context=None, so missing both signal_date and check_date. If unchanged writer, context None; fallback only signal_date not enough; check_date also missing. Unless fallback for both? The question says "缺 signal_date 时退回该行自己的 date 列" maybe for both? Need clarify: To rescue 62 context=None, backfill must synthesize context with symbol/direction? Wait fill rows have no context, but maybe content contains symbol/direction? The T+N function needs symbol/direction/check_date/signal_date. If context None, it can't get symbol/direction either. It might get symbol from content? The problem says context None; function drops. Q3 says only fallback signal_date from date column—but how get symbol/direction/check_date? Maybe the row `content` includes symbol/direction? Need parse. Defect: fields category/content/outcome/importance/date/dedup_key no context. Two writers no context. Downstream requires context dict with symbol/direction/check_date/signal_date. If context None, it drops. To rescue history, backfill side could if context missing, construct from row's other columns? But it lacks symbol/direction. Unless content stores symbol/direction. Q3 says only let backfill side in缺 signal_date时退回 date column. Maybe assumes after adding context with symbol/direction? Wait Q1 original candidate "给两个写者补 context=" if only symbol+direction, those 62 move to guard 3 because no signal_date/check_date. Q3: third smaller shape: don't change writers, only backfill side when missing signal_date fallback to row's own date column. But if writers unchanged, context is None, so missing context and symbol/direction too. Maybe Q3 implies a smaller change: backfill side can read row fields? Need not. It might be: change backfill to accept context None? It can't compute without symbol/direction. Unless other columns content/dedup_key encode them. Hmm.

Maybe "不改写者" means we don't change the two writers to add full context, but we might change fill writer to add only symbol+direction? No, "不改写者" = no writer change. Then only backfill side can fallback missing signal_date. But context None means no symbol/direction. Unless the backfill can parse symbol/direction from `content` or `dedup_key`. The prompt says fields have content/outcome/importance/date/dedup_key; not context. Maybe content contains symbol/direction? It says 19 rows context完整 dict = another signal side writer. The 62 rows context None (sell-side fills). Does content contain symbol/direction? Could be. The T+N function takes ctx separately; it may not parse content. Q3 says "只让回填侧在缺 signal_date 时退回该行自己的 date 列" — maybe after context has symbol/direction (maybe the fill writer already writes context? No, says no context). Need not overcomplicate; answer conceptually: fallback row.date as fake signal_date is worse because it fabricates anchor and doesn't fix check_date/origin; it can救历史 but creates silent offset and still needs symbol/direction/check_date. If we consider it only for rows where context exists but signal_date missing, it solves guard 3 by fake data. Compare: Q1 correct writer with real anchor/origin is less likely to introduce fake data. But if Q1 option (a) uses fill date as signal_date, is that fake? Need define.

Maybe best Q1: (b) if `signal_id` exists and resolves; else (c) but not fallback: write context with `signal_date = NULL` and `backfill_block_reason='missing_signal_id'`; for execution-side T+N use `entry_date=fill_date` and `signal_date` actual when known. Hmm.

Let's formulate a concrete scheme:

Q1 recommendation:
- For fill-side memory, write `context` with:
  ```
  {
    "record_origin": "execution",
    "symbol": ...,
    "direction": ...,
    "signal_date": <real signal_date if signal_id resolvable else fill_date?>,
    "check_date": <fill_date>,
    "execution_date": <fill_date>,
    "source_signal_id": <signal_id or null>,
    "anchor": "execution" or "signal"
  }
  ```
- Decision: For **execution learning**, anchor = `execution_date` (fill date), so set `signal_date = fill_date`, `check_date = fill_date`. If you need signal-to-fill lag, store `source_signal_id` and `signal_date_true` separately, but do **not** feed it as T+N anchor. Rationale: T+N for a fill should measure post-fill outcome; using true signal date would mix signal latency with execution outcome and duplicate signal-side. This is option (a) plus origin discriminator.
- If the business question is signal quality, then don't create new fill-side backfill; use existing signal-side row. For execution fill rows, only measure execution outcome. So choose (c): `signal_date = check_date = 成交日` + `record_origin='execution'` + `source_signal_id` optional. Criterion: downstream must partition by `record_origin` before any aggregation; if any aggregate lacks `record_origin`, the change is invalid.

But the Q1 asks "哪个既能让回填算得对，又不会把成交侧和信号侧两种记录混成同一个总体". If we set both fill date and add origin, it's not mixing. If we set true signal_date and check_date=fill date, it's more likely mixing because same signal_id. So maybe (a) plus origin is better for avoiding mixing. But Q1 options don't mention origin; we can propose (c) "a + origin". Is that allowed? Yes (c) 别的形状.

Q2: Double counting. Even with origin, if downstream aggregates by symbol+direction ignoring origin, yes. Automatic判据:
- Define key: `(record_origin, trade_id/signal_id/order_id)` not `(symbol,direction)`.
- Duplicate candidate: same `signal_id` (or order_id) appears in both `record_origin='signal'` and `record_origin='execution'`, or same `symbol/direction/strategy/execution_date` with one signal pending and one execution executed.
- Read-only measure: SQL:
  1. Count execution rows with non-null `source_signal_id` that join to signal rows on same `signal_id`: `dup_rows`.
  2. Count distinct `signal_id` in that join: `dup_trades`.
  3. If no signal_id in memory, join via orders: execution memory -> orders on order_no -> signal memory on signal_id. If order_no not stored, exact impossible; only upper bound by matching same symbol/direction/strategy and date within N days. State can measure only if link persisted. Current 62 have context None, so exact signal_id not in context; if order_no in dedup_key/content, yes; otherwise no.

Q3: Compare Q1 vs backfill fallback.
- Q1: writer writes explicit origin/anchor; no silent fabrication; historical 62 need backfill/repair or remain excluded with reason. It may not救历史 unless we backfill from order table. But can use order table to reconstruct actual fill date/signal_id. If not available, leave excluded, not fake.
- Q3 fallback: less code,救历史 62 immediately, but uses `date` (write date) as `signal_date`; async fills may be late; no provenance; T+N window shifts silently; outcome numbers not comparable to signal side; violates no fake data. Worse. If `date` equals fill date by invariant, then it's equivalent to Q1(a) for history but still missing origin/check_date. Need prove invariant: memory write date == exchange fill date, and context can supply symbol/direction/check_date. If invariant not asserted automatically, reject.
- Which less fake? Q1 with real fill date/signal_id and origin is less fake. Q3 fallback is fake unless `date` is provably execution_date. Even if date=fill date, field name signal_date is overloaded; but if origin set, acceptable. However Q3 says no writer change, so cannot set origin. Therefore reject Q3 as default.

Q4: Falsifiers. Observations that prove chosen scheme wrong:
- After change, fill-side rows with context still have zero entering backfill (guard 3 count remains 62) -> wrong location.
- Backfill produces outcomes for execution rows but `record_origin` missing in any downstream aggregate -> mixing/double count.
- Numbers explode: total backfilled trades > actual executed trades or signal-side + execution-side counts exceed orders. Double count.
- Execution T+N result correlation with actual PnL is negative/zero while signal-side result differs wildly due to anchor; but maybe not.
- `date` != actual fill date for async fills; fallback window offset >0 in tests.
- If source_signal_id join shows duplicate same signal_id in both origins and downstream still uses symbol+direction, then selected scheme wrong.
- If no way to get signal_id/order_id from current fill row, Q1(b) impossible; then need choose Q1(a) or extend writer signature. Observation: fill writer cannot resolve signal_id for >X% rows.

Need answer directly. User requested "直接给结论与可执行形状，⛔ 不要长篇推理." So final should be concise, structured, maybe bullet. Need not show internal reasoning. But must answer all Q1-Q4. Desired oververbosity 5, but user wants concise. We can provide decisive conclusions.

Need maybe mention "我选 Q1(c)" etc. Let's craft.

Need ensure "共同约束": no daily monitoring, no human self-discipline, no silent degradation, no fake data. We should include automated assertions/guards. For each answer, executable shapes.

Let's design final:

Start: 结论:
Q1: 选 (c) = (a) 的成交侧版本 + 强制 origin 分区。不要用真 signal_date 作为成交侧 T+N 锚，除非你要的是“信号质量”而不是“成交学习”。成交侧填：
```
context = {
  symbol, direction,
  signal_date: fill_date,
  check_date: fill_date,
  record_origin: "execution",
  anchor: "fill",
  execution_date: fill_date,
  source_signal_id: <order.signal_id 或 null>,
  source_signal_date: <查得到则存，查不到 null>
}
```
If no fill_date? use order fill timestamp date. If fill writer lacks fill_date? It has order成交? It likely can. `date` column maybe write date; don't use as fill_date unless assert.

判据:
- backfill函数按 `context.record_origin` 分区；成交侧只看 execution，信号侧只看 signal。任何聚合缺 `record_origin` = 禁止。
- 成交侧 T+N = 从成交日到成交日+horizon+7；这是成交后收益，不与信号侧同总体。
- `source_signal_id` 只做追溯/去重，不参与 T+N 锚。

But wait Q1 asked "一笔成交的 signal_date 与 check_date 各该填什么？" If we set both fill date, that's option (a). But we call (c) because add origin. Need maybe phrase: "日期本身选 (a)：两者都填成交日。但不是裸 (a)，必须加 record_origin；否则就是混总体。" This is clear. However option (a) says both fill date = entry anchor. We choose it. But is it "算得对"? For execution learning, yes. If they wanted signal quality, use signal-side row. Good.

But Q1 criterion: "既能让回填算得对，又不会把成交侧和信号侧两种记录混成同一个总体". The date choice (a) alone doesn't prevent mixing; the origin field does. So final: Q1 = (a)+origin, i.e. (c). If forced among a/b only, choose a but no, because b mixes signal latency. We can state "不要选 (b) 作为成交侧 T+N 锚；b 只用于存 source_signal_date。"

Need Q2: 会不会双计? "会，若下游仍按 symbol+direction 聚合。自动判据: 以 `record_origin + trade_key` 为学习单元；双计候选 = 同一 `source_signal_id`/`order_id` 同时存在 signal 和 execution 两行。只读能测规模 iff 能从成交行 join 到 signal_id/order_id。SQL shape:
```
-- exact if memory has source_signal_id/order_no or order table bridges
SELECT COUNT(*) FROM memory fill
JOIN memory sig ON sig.signal_id = fill.source_signal_id
WHERE fill.record_origin='execution' AND sig.record_origin='signal';
```
or via orders:
```
fill_memory -> orders(order_no) -> signal_memory(signal_id)
```
If link not persisted, exact=不能；只能给上界（同 symbol+direction+strategy+date window）。当前 62 行 context=None，若 order_no/signal_id 不在 content/dedup_key，不能只读精确测。先跑这个计数，不是 0 才做去重。

Need be careful: "只读前提下能不能先量出双计规模" We can say "能，当且仅当现有持久化里有桥接键；否则不能精确，只能估上界。不要猜。"

Q3: 第三种形状 fallback:
- 结论：不作为默认；只在严格等价证明下可用。它用写入日冒充信号日/锚，异步成交会偏移；偏移不报错；且救历史也需补 symbol/direction/check_date，否则仍进不了。
- 比较：Q1 更不易造数。Q1 写真实成交日/真实 signal_id 作为来源，并显式 origin；Q3 把 date 当 signal_date，除非自动断言 `date == execution_date`（写入日等于成交日）且 `record_origin='execution'` 可设，否则是假数据。
- 若只为历史 62 行：优先从 order 表回填 `execution_date/source_signal_id`；不能回填则标 `backfill_block_reason='no_linkage'`，不救。

But Q3 says "不改写者，只让回填侧在缺 signal_date 时退回该行自己的 date 列". We can say "更小但错". If we want historical rescue, maybe repair job from order table is better. Need mention no silent.

Q4: Falsifiers:
- 改完后统计 `context is not None` 和通过第③道守卫的成交侧行数仍为 0/62 -> 改错位置或字段没写入。
- 下游任何聚合不按 `record_origin` 分区仍产生交易集合 -> 混总体。
- 精确 join 计数：execution 与 signal 同 signal_id/order_id 的重复数 > 0 且结果未去重 -> 双计。
- 异步成交中 `execution_date != date` 的比例 > 0，而回填仍用 `date` 当锚 -> Q3 错。
- 若 `signal_id` 可回查率低于阈值（如 <95%）而仍用 b 或 source_signal_date -> 大量 null 仍进不了 guard 3; 需要改策略或标阻塞。
- 成交侧 T+N 结果与成交后真实 PnL 方向/量级显著背离 -> anchor 选错.
- 出现无法解释的 backfill 总数 > executed orders 数 -> 双计.

Need maybe include executable SQL? User asks "可执行形状". We can include small code shape.

Need ensure no long推理. We can do sections Q1-Q4 with bullets.

Let's refine Q1. There is nuance: Downstream T+N function computes from `signal_date` to `check_date + horizon + 7`. If we set both fill date, then end = fill_date + horizon + 7. If we set signal_date true, check_date fill date, end = fill_date + horizon + 7. Wait if check_date = fill date, then end is same regardless of signal_date? No, start differs. Compute return from start to end. So if signal_date true, start earlier; if signal_date fill, start at fill. Both end at fill+horizon+7. For post-entry T+N, start should be fill. Yes.

What is `check_date` for? It is used for due date and end anchor. If check_date = fill date, due when fill date <= today, but end includes future horizon+7. That seems not due until future? Wait function: if check_date > today continue (not due). If check_date = fill date (today), not > today, so it proceeds. Then compute from signal_date to check_date + horizon + 7 (future). If future data missing, _compute_tn_change might return None, not write outcome. Eventually when today >= fill+horizon+7, will it recompute? The function only checks check_date > today, not end. If check_date is fill date, once due, it will always try to compute to future date. If future data not available, maybe returns None; later when future data available, if it reprocesses same row? It might. But if it writes outcome early with None? Not sure. Maybe `check_date` should be a date after horizon? Wait let's re-evaluate.

Maybe T+N backfill function: It checks `if check_date > today: continue`. So `check_date` is the date when the check is scheduled. Then computes from `signal_date` to `check_date + horizon + 7`. Why add horizon after check_date? Maybe `check_date` is entry/check date? Let's imagine signal_date T, check_date = T+N? They want compute return from signal_date to check_date + horizon + 7. If check_date is signal_date? Hmm.

Could be: The function is for "T+N回填" where N is horizon. `check_date` is the date the signal was checked/executed? It computes from signal_date to check_date + horizon + 7. Actually if `check_date` is the date when signal was generated? Then end = check_date+horizon+7. But then signal_date? Maybe `signal_date` is actual signal date, `check_date` is date to check if signal is due? Wait if check_date > today skip until check_date arrives. Then compute from signal_date to check_date + horizon + 7. That means they evaluate horizon+7 days after check_date, not after signal_date. That's odd.

Let's parse Chinese: "一个「T+N 回填」函数逐字做四件事：... ④ if check_date > today: continue（尚未到期）· 然后用 _compute_tn_change(sc, symbol, signal_date, check_date, ctx, horizon) 算「从 signal_date 到 check_date + horizon + 7 个自然日」的收益" So indeed end = check_date + horizon + 7. If check_date is fill date, end = fill+horizon+7. If check_date is signal_date, end = signal+horizon+7. Maybe `check_date` might be the date they want to check? But then end adds horizon+7 after check_date. Hmm.

Maybe `check_date` is not due date but a parameter from signal side: e.g., signal_date is when signal generated; check_date is when order checked/placed? Then T+N horizon measured from check_date? They compute from signal_date to check_date+horizon+7. This includes signal-to-check delay plus horizon. For signal side, check_date maybe planned entry date? For fill side, check_date = fill date. Thus return from signal_date to fill_date+horizon+7. If signal_date=fill_date, return from fill to fill+horizon+7. So our earlier.

If check_date > today skip? If check_date is entry/fill date, once fill date <= today, it tries to compute to fill+horizon+7. It might be intended to wait until check_date arrives, then compute with future buffer? But if end future, maybe not enough data. Unless horizon negative? No.

Maybe they use `check_date + horizon + 7` as end; if check_date is the date the signal is checked (maybe after signal_date), then horizon is additional? Hard.

But Q1 asks exactly dates; likely they want fill date for both to anchor at entry. We can answer.

Need maybe mention if downstream due logic is wrong, add `due_date = check_date + horizon + 7` and only backfill when `due_date <= today`, otherwise skip. That prevents future-data issue. This is an executable shape. The current function only checks check_date > today, but end future. Maybe that's a hidden bug. But user didn't ask; maybe not. However "能让回填算得对" might require due_date. If check_date=fill date, compute future. Need include: "同时把到期判据改成 `check_date + horizon + 7 <= today`，否则填了也会用未来数据/空算。" Is that too much? Maybe relevant. Let's see: Current function checks `check_date > today` not `check_date+horizon+7 > today`. If check_date=fill date, it will run before horizon elapsed. That could produce wrong/None. For signal side, if check_date is future, it waits until check_date, but still end is future. Maybe they intended check_date to be signal_date + horizon? Wait if check_date = signal_date + horizon, then end = signal_date + 2*horizon + 7. Unlikely.

Could be that `check_date` is the date to start the T+N interval? Actually they compute from signal_date to check_date+horizon+7. If check_date is the date the signal was checked, then end = check_date+horizon+7. That is horizon after check_date, but start is signal_date. Maybe "T+N回填" means after N days from check_date? Hmm.

Let's not overcomplicate. But maybe in final, include a guard: "回填函数的 due 判据必须是 `anchor_date + horizon + 7 <= today`，不能用 `check_date > today` 单独判；否则你填成交日会让它在未来区间空跑。" This is a valuable executable correction. But user asked Q1-Q4; adding this may be okay.

Need decide final length. User asked no long推理. We can write ~1000-1500 Chinese chars? Desired oververbosity 5. We can include bullets.

Let's outline final:

```
结论先行：
Q1 选 (c)：成交侧日期用 (a)，但必须加 origin 分区。
填：signal_date=check_date=成交日/execution_date；record_origin="execution"; anchor="fill"; source_signal_id/source_signal_date 另存，不参与 T+N 锚。
判据：下游任何学习/聚合先 partition by record_origin；execution 算成交后 T+N，signal 算信号后 T+N。缺 origin 或混聚合=不合格。
```

Then Q2:
```
会双计，若下游仍按 symbol+direction 聚合。
自动判据：学习单元 = (record_origin, trade_key)；trade_key = source_signal_id if not null else order_id。
双计候选：同一 trade_key 同时存在 signal 和 execution 两行。
只读测量：能精确测 iff 成交行可 join 到 signal_id/order_id。SQL shape...
否则只能上界，不能声称测出。
```

Q3:
```
第三种更小形状：不做默认。它把 row.date（写入日）冒充 signal_date/锚；异步成交时 date != execution_date，窗口静默偏移；且 context=None 时还缺 symbol/direction/check_date，救不了全部。
与 Q1 比：Q1 写真实 execution_date + origin，更不易造假；Q3 除非有自动断言 date==execution_date 且能设 origin，否则是造数。
历史 62 行优先从 order 表回填 execution_date/source_signal_id；无桥接键就标 block_reason，不救。
```

Q4:
```
证伪：
1. 改后通过第③守卫的 execution 行数仍=0/62 -> 改错地方。
2. 下游任一聚合不按 record_origin 分区仍出交易集合 -> 混总体。
3. exact join 重复计数 >0 且结果未去重 -> 双计。
4. async date != execution_date 比例 >0 而仍用 date 当锚 -> Q3 错。
5. signal_id 回查率 <阈值/大量 null 仍进不了守卫 -> b 不可行。
6. 回填到期前写入 outcome，或 end>today 仍算 -> due 判据错。
```

Need maybe include executable context shape. Good.

But let's think if Q1 should maybe be (b) instead. The user likely expects (b)? Let's infer from their hints: They emphasize fill writer signature lacks signal_date/check_date. They ask "一笔成交的 signal_date 与 check_date 各该填什么？" They give options. Criterion: "既能让回填算得对，又不会把成交侧和信号侧两种记录混成同一个总体（它们现在 outcome 语义不同）". If choose (a) both成交日, then signal_date is not true signal, but for execution population it's correct. If choose (b), signal_date true, check_date成交日, then fill and signal records for same trade have same signal_date but different check_date? Actually signal side context likely has signal_date true and check_date maybe signal's check_date (maybe signal_date+?); fill side check_date=成交日. If check_date differs, downstream aggregation by symbol+direction still counts twice. But you can distinguish by origin. Which is "算得对"? For execution learning, you want entry date. For signal learning, signal side already exists. If you use true signal_date for fill, you're measuring signal-to-post-fill, not execution. That's less correct for "交易应该给学习" (executed trades). So (a)+origin seems more aligned.

But Q1 option (a) says both fill date = "把入场时刻当作 T+N 的锚". That's exactly execution learning. They ask "哪个既能让回填算得对，又不会把成交侧和信号侧两种记录混成同一个总体". Option (a) alone doesn't prevent mixing, but if we add `record_origin`, it does. The prompt says (c) 别的形状. So yes.

Need maybe mention "不要用 b 作为成交侧锚；b 只能作为 source_signal_date 存证". Good.

Now, Q2 double counting: If we set both fill date and origin, same trade has signal-side row (true signal date) and execution-side row (fill date). Downstream if partition by origin, no double count within same population. But if you want total executed trades, use execution only. If you want signal-to-trade conversion, join on signal_id, not sum. So answer: potential double计数 exists but not if origin分区. Provide automatic criterion.

Need maybe include "dedup_key" field. It could be used to avoid double count. For fill side, dedup_key should include `execution:{order_id}` or `execution:{trade_id}`; signal side `signal:{signal_id}`. If they share signal_id, don't use same dedup_key; otherwise one overwrites? Actually dedup_key prevents duplicate writes. Use origin prefix to keep separate. For double count downstream, use origin. We can mention.

Need maybe answer "只读前提下能不能先量出双计规模": We can say:
- If `order_id` or `signal_id` already in fill row's `content`/`dedup_key`, yes exact.
- Else, if orders table has `order_id -> signal_id`, and fill row has `order_id`, yes exact via join.
- Else no exact; only upper bound. Since current fill writer signature has order号, likely it can store order_id in dedup_key/content. But context None doesn't matter. So run count:
```
SELECT COUNT(DISTINCT o.signal_id)
FROM memory m
JOIN orders o ON o.order_id = m.order_id  -- order_id from dedup_key/content
JOIN memory s ON s.signal_id = o.signal_id AND s.record_origin='signal'
WHERE m.record_origin='execution';
```
If this count >0, double counting scale. If not executable, cannot measure exactly.

Need maybe mention "outcome semantics": fill side outcome `executed`, signal side `pending`. After backfill both become profitable/loss. If you aggregate outcomes without origin, you lose executed/pending distinction? Actually backfill overwrites outcome. If signal side pending becomes profitable/loss, fill side executed becomes profitable/loss. Then aggregation by symbol+direction sums both. Need partition by origin and maybe keep original outcome in `outcome_stage`? Could add `outcome_stage` or `record_origin`. We can mention: don't overwrite `executed`; store `tn_outcome` separately or preserve `outcome_stage`. But user asks Q2. Maybe include: "回填只写 `ctx.tn_outcome`，不改 `outcome`，否则语义丢失." This is an executable shape. Actually current function writes `outcome = profitable/loss` and回写 ctx. If fill side outcome was `executed`, after backfill it becomes profitable/loss; then you can't distinguish executed vs pending. But record_origin can. Still, preserving original outcome is safer. We can mention as part of Q2: "用 record_origin 分区还不够，若 outcome 被覆写，需保留 execution_status". But maybe too much.

Let's consider if final should include code shape for writer:
```
ctx = {
  "symbol": symbol,
  "direction": direction,
  "signal_date": fill_date,
  "check_date": fill_date,
  "record_origin": "execution",
  "anchor": "fill",
  "source_signal_id": signal_id_or_null,
  "source_signal_date": resolved_signal_date_or_null,
  "execution_date": fill_date,
}
```
And backfill:
```
origin = ctx.get("record_origin")
if origin not in {"signal","execution"}: skip with reason
...
if origin == "execution":
    # do not use source_signal_date as anchor
```
Could include.

Need ensure final doesn't violate "不要长篇推理". It can be concise.

Let's maybe structure:

```
【Q1 结论】
选 (c) = (a)+强制 origin。成交侧填：...
判据：...
```

```
【Q2 结论】
会双计，除非按 origin 分区。自动判据：...
只读测量：...
```

```
【Q3 结论】
fallback date 不做默认。...
```

```
【Q4 证伪】
...
```

Need maybe mention "共同约束" compliance:
- 自动通路：assertions/counters. e.g., after deploy, counter `backfill.execution.passed_guard3` must be >0; `aggregate.without_origin` must be 0; `duplicate.trade_key` count.
- 不静默降级: if missing signal_id, write `backfill_block_reason`, not fill date.
- 不造数: no row.date as signal_date unless invariant.

Let's include a small "最小落地形状" at end? Maybe not, but executable shapes in each.

Let's write final in Chinese. Need direct. Avoid overly verbose. Include SQL shape? Maybe yes.

Potential issue: In Q1, if we set `signal_date = fill_date`, then `check_date = fill_date`, the T+N window ends at fill_date+horizon+7. But due check `check_date > today` will not wait for horizon+7. Need mention: "同时修 due 判据为 `signal_date + horizon + 7 <= today`（或 `check_date + horizon + 7 <= today`），否则会提前算未来区间。" This is important. Include under Q1判据.

Wait if check_date = fill date and signal_date = fill date, due should be `check_date + horizon + 7 <= today`. Yes.

What about signal side: if check_date is signal's check_date, due should also be `check_date + horizon + 7 <= today`. Current code only checks check_date > today. So this is a bug. We can say "回填到期条件必须是 `check_date + horizon + 7 <= today`；否则你填对日期也会算空/未来。" This is actionable.

Let's craft final:

```
【Q1 结论】选 (c)：日期用 (a)，但加 origin 分区。
成交侧 context:
{
  symbol, direction,
  signal_date: execution_date,
  check_date: execution_date,
  execution_date,
  record_origin: "execution",
  anchor: "fill",
  source_signal_id: order.signal_id|null,
  source_signal_date: 查得到则存|null
}
判据：execution 和 signal 是两个总体；任何聚合/学习必须先 partition by record_origin。source_signal_date 只做追溯，不做 T+N 锚。回填到期改 check_date+horizon+7 <= today。
```

Q2:
```
会。若下游仍按 symbol+direction 聚合，同一笔交易 signal+execution 两行被算两次。
自动判据：trade_key = source_signal_id if not null else order_id；重复 = 同一 trade_key 同时存在 record_origin='signal' 和 'execution'。
只读测量：能精确测 iff 成交行可 join 到 signal_id/order_id。SQL shape...
不能则只能上界，不要声称精确。
```

Q3:
```
fallback row.date 不做默认。它用写入日冒充 signal_date/锚；异步成交会静默偏移；context=None 时还缺 symbol/direction/check_date，救不了全部。Q1 更不易造假，因为写真实 execution_date + origin。历史62行优先从 order 表回填 execution_date/source_signal_id；无桥接键标 block_reason='no_linkage'，不救。
```

Q4:
```
证伪：
- execution 通过第③守卫 count 仍=0/62 -> 改错。
- 任一聚合不分区仍产生交易集合 -> 混总体。
- duplicate trade_key count >0 且结果未去重 -> 双计。
- async date != execution_date 比例>0 且仍用 date 当锚 -> Q3 错。
- signal_id 回查率低/大量 null 仍进不了守卫 -> b 不可行。
- check_date+horizon+7 > today 仍写 outcome -> due 判据错。
```

This is concise. But maybe Q1 wants "signal_date 与 check_date 各该填什么" clear: both fill date. I say "日期用 (a)". Good.

Need maybe mention "成交日" not "写入日". The fill writer signature has order number, account, prices; it should have trade date? If not, async order fill has timestamp. Use actual fill timestamp's date. If only write date available, that is not enough; must get execution date from order. If not, cannot implement Q1, leave blocked. This is important. Add in Q1: "成交日 = 实际成交时间戳日期；不是 memory row.date。若拿不到，不填，标 block_reason。"

Let's include.

Need maybe mention "Q1(b) if human wants signal quality not execution learning". I can say "b 只用于 source_signal_date/source_signal_id；不要作为成交侧 T+N 锚。" Good.

Let's final. Ensure no long推理. Use markdown.
