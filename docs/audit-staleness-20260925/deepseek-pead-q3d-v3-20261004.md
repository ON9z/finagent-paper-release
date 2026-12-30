# DeepSeek 咨询 · 第 3 轮（2026-10-04）：**PEAD Q3d —— 规则找到了（窗口口径 vs 时刻口径）**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含用户数据、⛔ 不含项目内部路径/id）。
> ⚠ 喂进去的事实**本笔逐条自核**，且**含三条对我结论不利的 caveat**（源只是问答页 / 规则给窗口不给时刻 / 窗口与实测冲突）。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。请把「动手条件 / 停手条件」写清楚。
> 
> 【背景（接前两轮）】单人-单机 A 股量化研究项目，一个 Agent 维护。一份 PEAD 事件研究审计有一道闭行硬门：
> 「…**或 Q3d 输出 not_computable**…则**不许闭行**」。
> Q3d = 给每条事件判「盘前 / 盘中 / 盘后 / unknown」。其完成判据逐字含两条：
> (a)「**分类规则来自预注册 / 外部定义**」；(b)「若已落盘数据无公告时间戳 ⇒ 输出 `not_computable`」。
> 前两轮的病：我以为「外部不存在这样的规则」，于是把 (a) 判成「满足不了」。(a) 与 (b) 在**两条都失守**时才落到 not_computable。
> 
> 【⭐ 本轮的新事实（第 3 轮）—— 规则**找到了**，而且是**一手官方源**】
> · 我取到**交易所官方的投资者问答页**（引其《上市公司自律监管指南》系列之「信息披露业务办理」），
>   其中有一张**权威表**：公告披露分**四个时段**，各时段**可提交的公告类别**不同 ——
>   · 交易日**盘后** 15:30–19:00 ⇒ **全部公告类别**；
>   · 交易日**早间** 7:30–8:30 ⇒ **仅 4 类**：停复牌提示 / 澄清与说明 / 签订合同 / 境外市场发行证券披露的其他融资产品；
>   · 交易日**午间** 7:30–12:30 ⇒ **仅 2 类**：停复牌提示 / 澄清与说明；
>   · **非交易日** 13:00–17:00 ⇒ 直通类别公告。
> · ⭐ **关键推论**：**定期报告（年报/半年报/季报）不在这四类/两类名单里** ⇒ 定期报告的披露**只能落在
>   「交易日盘后」或「非交易日」两窗** ⇒ **结构上永不落在盘中或早间**。
>   ⇒ 这正是前两轮我找的那条规则（「定期报告须在非交易时段披露」）—— 而且它是**官方规则**，不只是经验。
> 
> 【⚠ 三条对我自己结论【不利】的 caveat（请一并纳入判断，⛔ 别只顺着我）】
> 1. **我拿到的只是问答页上的表格，没取到《指南》原文 PDF。** 若那张表是**摘要**（例如早间类别其实含
>    「等」字或另有兜底条款），则「定期报告不在早间」**会不成立** ⇒ 规则前提可能又塌。
> 2. **规则给的是【窗口】不是【时刻】。** 「盘后」是一个 15:30–19:00 的区间，不是一个时间点。
>    要落到「盘前/盘中/盘后」的**三类**分类上，还得知道事件落在**哪一窗**（盘后 vs 非交易日 ⇒ 对应 盘后 vs 盘前）。
> 3. ⭐⭐ **规则窗口与实测时刻冲突（本轮新发现的未核）**：我经一个免费门户的公告列表 API 实测到的
>    **首发定期报告释放时刻**是 **20:23**、**21:13**（另有 19:21、20:41 等），**全部晚于规则给的盘后窗上界 19:00**。
>    ⇒ 二者**至少有一个不是真实披露时刻**。我不知道是（i）门户的时刻是它的**入库/重发时刻**而真实披露在窗内，
>    还是（ii）规则窗是**提交**窗而披露可以更晚。
> 
> 【已冻结/授权边界（⛔ 硬，不变）】
> · 该研究的三个工件已按 hash 冻结；报告只许追加。**重跑需新运行编号**。
> · 机制冻结（⛔ 不新增守卫 / 闸 / 待办条目）。
> · **授权只解「做事的许可」（补分析 / 修 / 同步已有裁决）；⛔ 不解「关记录」（关格 / 写库 / 解冻）。**
> · 只许免费途径（已关闭买数据）· ⛔ 不写生产库 · ⛔ 不打印凭据。
> 
> 【请逐条回答（短）】
> 1. 既然**分类规则确实存在且来自官方**（判据 a 满足），那 Q3d 的阻塞**是不是已经从「规则不存在」变成
>    **只剩下「覆盖不全 + 窗口≠时刻」**？请明确：**硬门那句「Q3d 输出 not_computable ⇒ 不许闭行」还触不触发**，
>    以及**为什么**（我要的是判据，不是一个态度）。
> 2. ⭐ **核心问题**：我要不要**用「窗口口径」替代「时刻口径」** —— 即不再要求每个事件有精确时刻，
>    只按「是否交易日 + 落在哪个窗」把事件判成 盘后 / 盘前？**这是「改判据」还是「换一种同样合法的口径」**？
>    请给你的判据（⛔ 别只说「可以」或「不可以」）。
> 3. caveat 3 的那个冲突（窗口 15:30–19:00 vs 实测 20:23）**在只有免费途径、且我没有交易所的时分数据源的前提下**，
>    本轮**能不能查清**？若能，**用什么免费形状查**（给出可执行的一句话）？若不能，**该把它记成什么**（⛔ 不许写成「源没有」）？
> 4. 在「机制冻结 + 关记录归用户 + 工件已冻结」下，**本轮该做什么、在哪一步停**？请给清单（⛔ 别把清单写成待办）。

### 结论（`content`）

**1) 硬门状态**
结论：规则找到只处理「(a) 规则来源」。硬门不因“规则不存在”触发；仍按字面触发：**最终 Q3d = `not_computable` ⇒ 不许闭行**。  
按你引的逐字判据，**(b) 是独立触发**：已落盘数据无公告时间戳 ⇒ Q3d 必须 `not_computable`，硬门触发，不许闭行；不是等 (a)(b) 两条都失守才触发。  
若数据有公告时间戳/日期，且能输出 盘前/盘中/盘后/unknown，则硬门不触发；unknown 是否阻断闭行看预注册，不属硬门字面。  
当前不是只剩「覆盖不全 + 窗口≠时刻」；还缺：**a 的原文确认**（Q&A 表只能 provisional）、**b/时间字段语义**。

**2) 要不要用窗口口径替代时刻口径**
可用作候选实现，但不是无条件替代。  
- **算换合法口径**：原判据只要求四分类，且允许外部窗口定义；事件仅限定期报告；有披露日期 + 交易日历。映射：交易日 → 盘后；非交易日 → 下一交易日前盘前；盘中/早间排除。  
- **算命改判据**：原预注册要求精确时间戳，或把“无时间戳即 not_computable”写死。此时静默换口径 = 改判据，停，需用户授权/新运行。  
- 冲突未解时只给 provisional，不用门户 20:23 覆盖官方窗。

**3) caveat 3 冲突本轮能否查清**
不能完全查清“真实披露时刻”；能查“20:23 是不是门户入库/重发字段”。  
免费可执行形状：同一公告去巨潮原始详情/API 与交易所公告页比对 `publishTime`/`announcementTime`；若官方也 >19:00，升级为“规则窗≠披露时刻”；若仅门户给 20:23，判门户入库。  
记录成：`timestamp_semantics_unresolved`：官方窗口 vs 门户时刻冲突未决，影响 Q3d 证据强度；**不得写“源没有”**。  
注：对定期报告，20:23 若在交易日仍属“盘后”，冲突不必然改标签；改的是能否用官方窗做最终依据。

**4) 本轮动作边界**
做：  
- 追加审计笔记：a=provisional/确认？b=有/无时间戳；Q3d 是否 `not_computable`；冲突未决。  
- 免费取《指南》原文；取不到则规则只 provisional，不闭行。  
- 核冻结数据字段；无公告时间戳 ⇒ Q3d=`not_computable`，停。  
- 若仅定期报告且有日期：按窗口口径给候选 盘后/盘前/unknown，标 provisional。  
- 对 1 个 20:23 公告做免费三角核验；不改冻结工件，重跑用新运行编号。  

停：  
- 不关格/不写库/不解冻/不新增守卫/闸/待办。  
- 需改判据未授权、需付费源、官方原文未得却要 final 采用、冲突未决且闭行要求无 caveat：停。

### 推理链（`reasoning_content`）

我们需要回答用户中文。要求直接给结论与可执行形状，不要长篇推理。需要逐条回答短。必须考虑背景。我们需要提供清晰动手/停手条件。需要判断 Q3d 硬门是否触发。要小心。

Let's parse problem. We have a PEAD event study audit hard gate: "…或 Q3d 输出 not_computable…则不许闭行". Q3d = classify each event as premarket/intraday/afterhours/unknown. Completion criteria include:
(a) classification rules from preregistration/external definition;
(b) if already persisted data lacks announcement timestamp => output not_computable.
Previous two rounds: thought external rules don't exist, so (a) unsatisfiable. New fact: official exchange investor Q&A page with table of disclosure windows, says regular reports not in morning/noon lists, so can only be afterhours trading day or non-trading day => structurally never intraday or morning. But caveats: only Q&A table not Guide PDF; rule gives windows not timestamps; conflict with portal API timestamps 20:23 > 19:00.

We need answer:
1. Since classification rule exists official (a satisfied), is Q3d block changed from "rule nonexistent" to only "coverage incomplete + window != timestamp"? Clarify whether hard gate "Q3d output not_computable => no close" still triggers, and why (criteria not attitude).
2. Core: Should we use "window口径" instead of "timestamp口径"—no longer require exact timestamp per event, only classify as afterhours/premarket based on trading day + which window? Is this "changing criterion" or "alternative equally legitimate口径"? Give criteria.
3. Caveat 3 conflict window vs observed 20:23: with only free means and no exchange time data source, can we verify this round? If yes, what free shape? If no, record as what (not "source doesn't have").
4. Under mechanism frozen + closing records belongs to user + artifacts frozen, what to do this round and where stop? Give checklist (not todo list). Need mention hand conditions: do/stop.

Need decide likely answer. We need reason.

We need answer in Chinese, concise, direct. Must not overlong. But need cover.

Let's deeply analyze to ensure correct.

Q3d completion criteria:
(a) classification rules from preregistration/external definition.
(b) if persisted data no announcement timestamp => output not_computable.
The hard gate triggers if Q3d outputs not_computable. But Q3d output can be not_computable only if? The criterion (b) says if no timestamps, output not_computable. Now new official rule exists but data lacks timestamps? Wait "若已落盘数据无公告时间戳 ⇒ 输出 not_computable". We have timestamp? They have free portal API announcement list API measured release times 20:23 etc. But no exchange minute time source. "已落盘数据" likely event dataset has no announcement timestamp? They "经一个免费门户的公告列表 API 实测到的首发定期报告释放时刻是 20:23..." So maybe they have portal timestamps but not official exchange. Need determine if Q3d can compute classification per event using official windows? If dataset lacks announcement timestamp, then (b) mandates not_computable regardless of (a). But if rule allows classification by "是否交易日 + 落在哪个窗" maybe need know event date/window. However to know window, need announcement time. Unless regular reports only can be afterhours trading day or non-trading. To distinguish premarket vs afterhours, need whether event date is trading day or non-trading? Wait "盘前/盘中/盘后" classification: For regular reports, rule says never intraday or morning. So all regular reports are either trading-day afterhours (盘后) or non-trading day (盘前? maybe next trading day premarket?). If event date field available, can classify? Need know if announcement occurred on trading day afterhours or non-trading day. If event date from portal is date of release, then if date is trading day -> afterhours, if non-trading -> premarket? But caveat 2: window vs timestamp. The rule gives windows; if you know date and trading calendar, regular reports on trading day must be in afterhours window (15:30-19:00), non-trading day 13:00-17:00. But the "盘前" classification maybe if non-trading day? Actually for market, if announcement released non-trading day 13:00-17:00, next trading session sees it as盘前. If trading day afterhours 15:30-19:00, that's盘后. So date+trading calendar may suffice for regular reports, no exact time, provided you can trust the date and rule that regular reports only these windows. But caveat 3: portal timestamps show 20:23 on trading day? If on trading day at 20:23, outside afterhours window, conflict. If date is trading day and time 20:23, then according to rule it shouldn't be allowed. Could be portal ingestion/republish. If using window口径, you might ignore portal times and classify based on trading day date as afterhours. But is that legitimate? Need decide.

Question 2 asks "我要不要用窗口口径替代时刻口径——即不再要求每个事件有精确时刻，只按「是否交易日 + 落在哪个窗」把事件判成盘后/盘前？这是改判据还是换一种同样合法的口径？给判据." Need answer: Not automatically. It can be a legitimate operationalization if and only if:
- Preregistered/audit criterion actually defines Q3d as "披露时段" not "精确时刻". If hard gate criterion says give each event "盘前/盘中/盘后/unknown", it doesn't require exact timestamp, only classification. If official rule defines windows, then window-level classification is complete.
- Need have per-event date and trading calendar. Need map windows to labels: trading day afterhours -> 盘后; non-trading day 13:00-17:00 -> 下一交易日前盘前? But if non-trading day is Saturday, announcement 17:00, next Monday premarket. Could classify as 盘前 for next trading day. But if non-trading day before trading day? yes.
- For regular reports specifically, official rule excludes morning/noon, so no need exact time to exclude intraday/morning. But to label "盘后 vs 盘前" need know trading day vs non-trading day. Date enough.
- But if you want classify all event types, not just regular reports, window口径 may not suffice because many categories allowed multiple windows. So for Q3d maybe event types all PEAD? PEAD event may be earnings announcements? likely regular reports. Need clarify scope. If Q3d is for each event and PEAD event is earnings surprise from regular reports. Then rule covers regular reports. If event includes all announcements, no.

Is it "改判据" or "换合法口径"? Depends on original Q3d definition. If original says "判盘前/盘中/盘后/unknown" and allowed external definition, then using official window rules to produce labels is not changing criterion; it's implementing it. But if original required "精确公告时间戳" to derive label, then replacing with window is changing criterion and needs preregistration/new run. The completion criterion (b) mentions "若已落盘数据无公告时间戳 ⇒ not_computable" — that explicitly ties to timestamp. Wait (b) says if no announcement timestamp in persisted data => output not_computable. That suggests Q3d requires timestamp. However if classification can be done from date+window, does "无公告时间戳" mean no time-of-day? If no timestamp at all (date/time), cannot compute. If you have date but not time, not enough for general, but for regular reports plus official window maybe enough? The criterion is literal: "若已落盘数据无公告时间戳 ⇒ 输出 not_computable". If data lacks timestamp, must not_computable. But if data has date only? "时间戳" usually includes date+time. Portal API has timestamps? It produced 20:23. So maybe data has portal timestamps. But not official. The criterion doesn't say official timestamp; it says "已落盘数据无公告时间戳". If portal timestamps are in data, not not_computable on that basis. But if portal timestamps conflict with official window, can classify? Need maybe treat portal time as not authoritative. Could use official window rule to override? But you need know which window event falls in; if portal time 20:23 violates windows, you can't know if true disclosure was within 15:30-19:00 or outside. The official rule says regular reports can only be afterhours/non-trading. If portal time is 20:23 on trading day, it's outside. At least one is false. To classify event as afterhours, you must assume true disclosure within official window and portal time is ingestion. But not proven. This is "覆盖不全 + 窗口≠时刻 + 源时刻可信性未核". The hard gate not_computable? If you cannot resolve event-level window due to unreliable timestamps, Q3d may output unknown or not_computable? The hard gate triggers if output not_computable. Does it trigger now? We need answer.

Question 1: "既然分类规则确实存在且来自官方（判据 a 满足），那 Q3d 的阻塞是不是已经从「规则不存在」变成只剩下「覆盖不全 + 窗口≠时刻」？请明确：硬门那句「Q3d 输出 not_computable ⇒ 不许闭行」还触不触发，以及为什么（我要的是判据）"

Need decide: Hard gate triggers conditionally: if Q3d output remains not_computable. Has Q3d output become computable? Maybe not necessarily. (a) satisfied means one blocker removed. (b) still says if persistent data lacks announcement timestamp => not_computable. If persisted data has no official timestamp? The fact they have portal API timestamps may not be "已落盘数据" or may be not official. If the frozen event dataset lacks announcement timestamp, then by criterion (b) Q3d must output not_computable, so hard gate triggers regardless of (a). If frozen dataset has timestamps (even portal), then (b) not triggered, but classification may still be unknown for events where timestamp unreliable/outside window/coverage incomplete. Need see "Q3d 输出 not_computable" vs per-event unknown. Q3d could output "not_computable" if no timestamp. If some events unknown, Q3d not necessarily not_computable? The hard gate says "或 Q3d 输出 not_computable" — if Q3d overall output not_computable. If Q3d can compute labels with some unknown, then gate not triggered? But completion? Need likely: Q3d blocks closure only if final output is not_computable. Rule existence satisfies (a). But (b) is a separate trigger. If data lacks announcement timestamps, must output not_computable => hard gate triggers. If data has timestamps but not authoritative, you may output labels with caveats? But if conflict unresolved, cannot certify. Maybe output unknown for conflicting events, not not_computable. But hard gate only not_computable. Hmm.

Let's read user: "前两轮的病：我以为「外部不存在这样的规则」，于是把 (a) 判成「满足不了」。(a) 与 (b) 在两条都失守时才落到 not_computable。" This sentence: "(a) 与 (b) 在两条都失守时才落到 not_computable" means not_computable only when both (a) and (b) fail? Wait they say (a) and (b) both失守 then not_computable. But completion判据逐字含两条: (a) rules from prereg/external; (b) if data no timestamp => output not_computable. So if (a) fails? Maybe Q3d not computable because no rules. If (b) condition true, output not_computable. If both? Let's parse: "其完成判据逐字含两条：(a)...；(b) 若已落盘数据无公告时间戳 ⇒ 输出 not_computable。前两轮的病：我以为「外部不存在这样的规则」，于是把 (a) 判成「满足不了」。(a) 与 (b) 在两条都失守时才落到 not_computable。" Actually if (a) no rules, cannot classify => not_computable. If (b) no timestamps, must output not_computable. They say both are失守 then not_computable? Maybe means Q3d becomes not_computable only when either? Hmm. The phrase "两条都失守时才落到 not_computable" might be their correction? Wait "前两轮...把(a)判成满足不了。 (a) 与 (b) 在两条都失守时才落到 not_computable。" They might be saying I erroneously thought (a) and (b) both? Need not rely.

They ask: Since rule exists, is block changed from "rule nonexistent" to only "coverage incomplete + window≠timestamp"? Clarify hard gate "Q3d output not_computable => no close" still triggers and why. I think answer: The gate is a conditional: it triggers iff Q3d final output is not_computable. It does not trigger merely because (a) was previously unsatisfied. Now (a) satisfied by official rule (subject to caveat 1 verification). But (b) independently can force not_computable if the frozen/persisted event data has no announcement timestamp. If the data has timestamps (even portal) but they are not authoritative/conflict, that does not satisfy (b) automatically; it moves issue to "can we produce valid labels?" If unresolved, for those events Q3d must output unknown, not necessarily not_computable. However if the audit requires no unknown or if unknown makes Q3d not computable? Need hard gate literal. We should state: The gate no longer fires because "规则不存在"; it still can fire only if final Q3d = not_computable. That will happen if (i) persisted data lacks announcement timestamp and you're not allowed to use external date/time; or (ii) you cannot map even to window labels and therefore Q3d cannot be computed. But "coverage incomplete" alone may produce unknown per event, not overall not_computable, unless pre-registered completion requires 100% known. "窗口≠时刻" alone is not a not_computable trigger; it's a semantic/口径 issue. So current block not just two; actual conditions: verify official rule source; verify data field; decide window口径; resolve conflicts or mark unknown/not_computable. Hard gate triggers if final output not_computable.

Need align with "a 与 b 在两条都失守时才落到 not_computable"? If both fail? We can say (a) now not失守. (b) depends on data. So not_computable no longer forced by (a). If (b) is true, forced. If (b) false but conflicts unresolved, Q3d may output unknown, not not_computable. But if unknown counts as not_computable? Need precise.

Question 2: Should use window口径? Need decide likely yes, because official rule is window-based; Q3d label is "盘前/盘中/盘后/unknown" not exact timestamp. Use window口径 is a legitimate operationalization if:
- Pre-registration/hard gate only requires category label, not exact timestamp. The external rule defines windows; so classification can be by window membership.
- Event type is regular reports (or periodic reports) for which rule excludes morning/noon. For other types, window口径 cannot classify because multiple windows allowed. So restrict to qualifying periodic reports.
- Inputs available: event's release date (from frozen data or portal) + trading calendar. For periodic reports: if date is trading day -> 盘后; if non-trading day -> 下一交易时段盘前. If date missing/time missing? If no date at all -> not_computable per (b) or unknown. If portal time conflicts with official window, do not use portal time to override; use official window rule for label, but record conflict as caveat. However if date itself may be portal ingestion timestamp, not true date, then cannot. Need verify date? Portal API "首发定期报告释放时刻" 20:23 on trading day? If date from portal might be ingestion. If date on trading day but time outside, if using window口径 we treat date as disclosure date? But if portal time is ingestion/republish, the date might also be portal date, not official. Hmm. Need cautious.

Maybe window口径 requires "是否交易日 + 落在哪个窗". To know "落在哪个窗" you need time. But for periodic reports, the rule excludes morning/noon; possible windows are trading day afterhours and non-trading day 13:00-17:00. To distinguish those, need know if announcement date is trading day or non-trading. If you have date, yes. But if the portal timestamp 20:23 on a trading day, you know date is trading day. Rule says periodic report can only be afterhours (15:30-19:00) if trading day. Portal time outside means conflict. If you ignore time, date says trading day -> afterhours. But is date of portal 20:23 the actual disclosure date? If true disclosure was after 19:00, then rule broken or time source wrong. If portal time is ingestion, true disclosure could have been same trading day afterhours. The date could still be same. So window口径 can classify as afterhours with caveat "assuming official rule and portal date not off by day". But if portal 20:23 is ingestion from next day? No.

Need maybe suggest using official window rule to classify periodic reports as:
- If event date ∈ trading calendar -> 盘后 (because periodic reports cannot morning/noon; if date on trading day, only afterhours window)
- Else -> 盘前 (because non-trading day window, next trading day premarket)
This does not require exact time. But it does require event date is the disclosure date, not ingestion. If only portal timestamp, date may be ingestion. If date off by day due to 20:23? 20:23 same day likely. Could be ingestion same day. If after midnight? Then date next day, misclassify. Need check.

Question 3: Conflict window 15:30–19:00 vs portal 20:23. Can we verify with free means and no exchange minute data? Need answer. If can, how? Maybe can use official exchange disclosure page? The exchange website may show announcement time? SSE/SZSE? For free, maybe query official listed company announcement pages (e.g., cninfo.com.cn) whose API returns announcementTime? But that's also portal. Official exchange? SSE has e互动? The user has "交易所官方的投资者问答页" not PDF. To verify whether 20:23 is ingestion/republish vs true disclosure, we can compare multiple free sources for same announcement: exchange official website / cninfo / listed company website / Eastmoney etc. If official exchange announcement page lists "发布时间" or "公告时间" maybe? Need know A-share official disclosure: Shanghai Stock Exchange website has "披露" with announcement time maybe "2024-04-30" no time? Shenzhen? CNINFO has announcement time maybe "2024-04-30 20:23"? But CNINFO is designated disclosure platform? Actually CSRC-designated disclosure platform is Juchao (cninfo). It may be official-ish. It might provide "公告时间" with precise time? But user says free portal API. Maybe can use official exchange "上市公司公告" list with timestamp? Not sure. Need answer: Can verify partially by triangulating free sources; cannot fully resolve if no source exposes official receipt/publish timestamp. We can check if same announcement appears on exchange official site with timestamp or if portal's 20:23 is its own "updated at". Free shape: For one event, fetch original announcement PDF URL/metadata from 巨潮资讯 (cninfo) and exchange official announcement page; compare "公告日期/时间" fields and file upload metadata; check whether 20:23 equals portal's ingest field not official. One executable sentence: "对同一公告取巨潮原始公告详情页/API的 `announcementTime`/`adjunctUrl` 与交易所官网公告列表的 `publishTime`，若两者一致且 >19:00 则冲突升级；若巨潮/交易所也显示日内无时分或显示 15:30–19:00，则门户 20:23 判为门户入库时刻。" Need mention if only free and no exchange minute source, cannot conclusively prove true disclosure time. Record as "未决数据口径冲突：规则窗（提交/披露窗）与门户时刻字段语义不一致；需保留为 Q3d caveat/unknown/审计发现，不能写成源没有时分数据。" They ask "该把它记成什么（⛔ 不许写成「源没有」）". Record as:
- "门户时间戳字段语义未核：疑似 ingest/republish timestamp，非交易所披露时刻；与官方提交窗冲突，未决。"
- 或 "Q3d 的证据缺口：官方窗规则只给窗口，门户时间字段权威性/事件日归属未核；影响盘后/盘前判定。"
- "已观测冲突：portal_release_time=20:23 > official_window_upper=19:00; resolution=unresolved; 不据此改判，仅标记 unknown/caveat."

Question 4: Under mechanism frozen + close records belongs user + artifacts frozen. What to do this round and where stop? Give checklist not todo. Need say: Do:
1. Save/append (not modify frozen artifacts) a new audit note/round-3 memo with: official rule source URL, quote/table, caveats, conflict record, Q3d status. Since report only append and new run number if rerun. But "机制冻结（不新增守卫/闸/待办条目）" so don't create new gates. "授权只解做事的许可（补分析/修/同步已有裁决）；不解关记录." So can supplement analysis/fix/sync existing adjudication, but cannot close.
2. Verify official rule source: try to obtain Guide PDF or official page containing table. If cannot, mark source as Q&A summary, not finalized. But mechanism frozen? Can do analysis. Do not add guard.
3. Determine whether frozen event data contains announcement timestamp/date. If no, Q3d must remain not_computable per (b); stop. If yes, compute a candidate window-label for periodic reports using trading calendar and official rule, but do not overwrite/close; append candidate.
4. Run one free triangulation for caveat 3 if within scope; if not resolvable, record unresolved conflict.
5. Update existing adjudication: (a) satisfied (if source confirmed; else provisionally satisfied subject to caveat 1); hard gate not triggered by "rule absent"; still triggered if final Q3d not_computable per (b). Do not close row / write DB / unfreeze. Stop before closure and before any new guard/todo. Hand conditions: 
- 动手: 取官方原文/表；核数据字段；对同一公告做免费三角核验；追加审计笔记；同步已有 Q3d 裁决状态。
- 停手: 若需关格/写库/解冻/新增机制；若只能靠付费源；若官方原文无法获得则不能把规则升级为已证实，只能 provisional；若数据无时间戳则 Q3d=not_computable，不闭行；若冲突未决，标 unresolved/unknown，不闭行；若窗口口径需改判据且未预注册，不采用或需用户授权/新运行。
Need answer question 2 "要不要用窗口口径" with criteria. We can say: Yes, only for periodic reports and only if预注册允许“时段标签”而非“精确时刻”；otherwise changing criterion. Criteria:
- 原判据若要求 label 盘前/盘中/盘后/unknown，不要求 timestamp，那么 window口径是合法实现。
- 若原判据/预注册写死“由公告时间戳判定”或 (b) 要求无时间戳即 not_computable，则 window口径替代时刻口径是改判据，不能在本轮静默采用。
- 对定期报告，规则覆盖：交易日→盘后；非交易日→盘前（下一交易日前）。其他公告类别不能这样套。
- 必须有事件披露日期 + 交易日历；若日期来自门户入库时刻且可能偏移，只能给 provisional/unknown。
- 冲突未解时，不要用门户 20:23 去覆盖官方窗；用官方窗给候选标签，同时保留 caveat。若官方原文未核，caveat 1 makes rule provisional; cannot rely to close.

Need also address "覆盖不全 + 窗口≠时刻" maybe "覆盖不全" means rule only covers regular reports? The table covers all categories, but for non-regular, windows overlap/multiple, so Q3d for all events not fully determinable from window alone. For PEAD likely earnings events, maybe periodic reports. If event set is only periodic report surprises, coverage is enough for exclusion of intraday/morning but still need date to split afterhours/premarket. If event set includes other announcements, coverage incomplete. Need mention.

Need maybe mention "硬门那句还触不触发" more direct: 
- 触发条件只有一个：最终 Q3d 输出 `not_computable`。
- 现在 (a) 不再必然导致 not_computable；但 (b) 仍是独立触发器。若已冻结数据没有公告时间戳（或你拒绝使用任何外部日期作为披露日期），必须输出 not_computable ⇒ 触发，不许闭行。
- 若数据有可用日期/时间，且按官方窗可逐条给盘后/盘前/unknown，则 Q3d 可以不输出 not_computable；硬门不因本轮规则发现而自动消失，也不因规则存在而自动触发。是否触发取决于最终 Q3d 计算状态。
- "覆盖不全 + 窗口≠时刻" 本身不是 not_computable 的充分条件；它们导致 unknown/口径变更。若预注册要求全事件已知，则 unknown 可能导致 Q3d 整体 not_computable? Hmm. If completion criterion requires every event classified? It says Q3d = 给每条事件判... Completion? If some unknown, maybe Q3d still outputs unknown. But if audit requires no unknown? Not specified. We can say if完成判据要求 no unknown or full coverage, then unresolved coverage becomes not_computable for those events; hard gate then triggers. But literal gate is Q3d output not_computable. Need not overcomplicate.

Need be careful with "a 与 b 在两条都失守时才落到 not_computable" in user. They say "前两轮的病：我以为「外部不存在这样的规则」，于是把 (a) 判成「满足不了」。(a) 与 (b) 在两条都失守时才落到 not_computable。" Maybe they mean "a 和 b 是两条，失守任一条? Actually "两条都失守时才落到 not_computable" = only both fail? If both fail? If (a) satisfies now, not_computable not triggered by both failing. But (b) if data no timestamp says output not_computable. This contradicts "both fail". Let's parse exact: "其完成判据逐字含两条：(a)「分类规则来自预注册 / 外部定义」；(b)「若已落盘数据无公告时间戳 ⇒ 输出 not_computable」。前两轮的病：我以为「外部不存在这样的规则」，于是把 (a) 判成「满足不了」。(a) 与 (b) 在两条都失守时才落到 not_computable。" Actually maybe they are saying (a) and (b) are not both conditions for not_computable; not_computable only when (b) condition holds? Wait (a) is a requirement for computability; if not satisfied, Q3d not computable. (b) is a condition: if no timestamp => output not_computable. So if (a) fails, not computable; if (b) true, not computable. "两条都失守" would mean if both (a) and (b) fail? But (b) "无公告时间戳" is data lack, not a rule. Hmm.

Could there be interpretation: Q3d completion判据 includes (a) rules from external, and (b) if no timestamp output not_computable. For Q3d to output not_computable, either (a) rules missing OR (b) timestamp missing. The previous mistake: thought (a) missing, thus not_computable. But actually (a) missing alone doesn't force not_computable? Wait if no rules, can't classify, so Q3d not_computable. But they say "a与b在两条都失守时才落到 not_computable" maybe they corrected: not_computable only if (a) missing AND (b) no timestamp? Hmm. Let's not rely. We can state literal: (b) is a hard trigger; if data lacks timestamp, output not_computable regardless of (a). If data has timestamp and (a) satisfied, Q3d computable. If data has timestamp but rule coverage incomplete, output unknown, not not_computable unless completion criteria require full.

Need maybe answer "是不是已经从规则不存在变成只剩下覆盖不全+窗口≠时刻?" I can say: 不完全是。规则存在只清掉 (a)。还剩三类：规则原文权威性（caveat 1）、数据字段/权威时刻（caveat 3 + (b)）、口径映射（窗口→盘前/盘后）。"覆盖不全 + 窗口≠时刻"是其中两项，但还多一个“源权威性/数据字段语义”。硬门触发看最终 Q3d。

Let's structure final:
- State upfront: 结论：规则存在仅满足 (a) 的候选；硬门不再因“规则不存在”触发，但仍按字面触发当且仅当最终 Q3d=not_computable。若冻结数据无公告时间戳，按 (b) 必须 not_computable ⇒ 继续不许闭行。
- 逐条.

Need provide "动手条件 / 停手条件" clearly. Could include at end or per item. They ask "请把「动手条件 / 停手条件」写清楚。" We can have sections. Desired oververbosity 5, so moderate. "⛔ 不要长篇推理" so concise bullets.

Let's craft answers.

Need maybe include exact label mapping for window口径:
- 定期报告：
  - 交易日 → 盘后（因为早间/午间不含定期报告，盘后含全部；但注意若官方原文有兜底则失效）
  - 非交易日 → 盘前（下一交易日前）
  - 若日期缺失/无法确认是披露日而非入库日 → unknown；若全无时间戳 → not_computable
This mapping uses date + calendar. It doesn't require exact time. But caveat 3: if portal date/time 20:23 on trading day, window口径 would label 盘后 if date is trading day, but conflict remains. Is that acceptable? We can say candidate only; do not certify until conflict resolved or explicitly accepted as caveat. If you need to actually compute Q3d, you can compute provisional labels with "rule-based window" and mark conflict. But if audit closure requires no unresolved conflicts, not close.

Question 2: "我要不要用窗口口径替代时刻口径" My answer: 可以用作 Q3d 的实现口径，但前提是原判据要的是“盘前/盘中/盘后”标签，且允许外部规则定义窗口；若原判据把“公告时间戳”作为输入，你不能静默替代——那是改判据，需用户授权/新运行/预注册。 判据:
1. 原预注册是否要求 timestamp? If yes -> no.
2. Event universe是否仅定期报告? If yes -> window can split afterhours/premarket by trading day. If includes other categories -> no, because windows overlap and categories not known.
3. 官方规则原文是否支持排除早间/午间? If only Q&A table -> provisional, cannot rely for final.
4. 有无披露日期 + 交易日历? If no -> not_computable/unknown.
5. 冲突是否已解释? If not, labels are provisional; if closure needs no caveat, stop.

Question 3: Can verify? I think answer: 本轮不能完全查清“真实披露时刻”，但可查清“20:23 是否门户字段语义”部分。 Free shape:
- 对同一公告，从巨潮资讯网公告详情/API 取 `announcementTime`/`publishTime` 或公告 PDF 元数据，与交易所官网公告页/公司官网披露页逐字比对；若多个官方/指定披露源均给 20:23，则冲突升级为“规则窗≠披露时刻或规则窗是提交窗”；若仅门户给 20:23，则记为门户入库/重发时刻。
But user said only free途径, no exchange minute data. Can we access exchange official? They already got Q&A. Maybe exchange official announcement pages may not show minute. We can say if official source lacks minute, cannot conclusively resolve. Record as:
"未决：官方规则给提交/披露窗；门户字段 `portal_release_time=20:23` 权威性未核，疑为入库/重发时刻；不得写成‘源没有时分数据’；记为 `timestamp_semantics_unresolved` / `Q3d_caveat`."
Need not write DB. Append to report.

Question 4: Checklist do/stop:
动手条件：
- 官方原文可免费获取或至少有官方页面引用：追加来源证据；否则只标 provisional。
- 冻结数据有公告日期/时间戳字段：核字段名、来源、语义；否则 Q3d=not_computable 停。
- 事件宇宙是定期报告：对每条按 交易日/非交易日 给候选 盘后/盘前；否则只给 unknown 或仅覆盖子集。
- 冲突可用免费源一对一三角核验：执行一句；否则记 unresolved。
- 可追加审计笔记/同步已有裁决：写明 (a) 候选满足，(b) 状态，硬门触发条件。

停手：
- 不关格/不写库/不解冻；不新增守卫/闸/待办。
- 若官方原文未取到，不把规则升级为 final；不据此闭行。
- 若数据无公告时间戳，按 (b) 输出 Q3d=not_computable；硬门触发，停。
- 若需把“时刻口径”改成“窗口口径”而原预注册未授权，停，交用户裁决/新运行。
- 若冲突未决且闭行要求无未决 caveat，停，不闭行。
- 若需付费源/交易所分钟数据，停。

Need maybe mention "重跑需新运行编号" if compute candidate Q3d. Since artifacts frozen, report append only. If need rerun Q3d, new run number. Do not modify frozen. We can include.

Potential issue: User asks "直接给结论与可执行形状，⛔ 不要长篇推理". We should keep concise but complete. Maybe use a table for answers. But final can be structured bullets.

Need maybe answer "硬门那句还触不触发" explicitly: 
"不因本轮规则发现自动触发；仍按字面触发：当且仅当最终 Q3d 输出 `not_computable`。若冻结数据无公告时间戳，按 (b) 必须输出 not_computable ⇒ 触发。若数据有可用时间/日期且能给出盘前/盘后/unknown，则不触发；unknown 是否阻断闭行取决于预注册是否允许 unknown（字面硬门只看 not_computable）。"
This is key. Need phrase "当且仅当" but if unknown? Hard gate says "或 Q3d 输出 not_computable"—if output unknown per event, not not_computable. But if Q3d overall output includes unknown? The gate not triggered. But completion criteria maybe require no unknown. We can add parenthetical.

Question 1 also asks "既然规则确实存在...阻塞是不是已经从规则不存在变成只剩下覆盖不全+窗口≠时刻?" Answer: "是，但还多一项：规则原文权威性/源字段语义。不是只剩两项。" This directly addresses caveat 1 and 3. Also (b) still. We can say: 阻塞变成 (i) 官方原文确认（caveat 1）；(ii) 数据时间戳/日期可用性（(b)）；(iii) 窗口→标签口径与覆盖（caveat 2）；(iv) 冲突解释（caveat 3）。硬门看最终输出.

Question 2 "窗口口径替代时刻口径" Need maybe state "它是换口径，不是改判据，当原判据只要求四分类且允许外部定义。若原判据要求时间戳驱动，就是改判据." That is a nuanced answer. Criteria listed.

Question 3 "能不能查清" Need maybe say "不能本轮查清真实披露时刻；能查清门户字段是否孤例/语义。若只能免费且官方源不暴露时分，结论只能是未决。" Record as "未决数据口径冲突：官方窗口 vs 门户时刻字段语义未核；不得写成源没有；作为 Q3d unknown/caveat 保留." Provide executable one sentence: "对同一公告，去巨潮/交易所公告详情页取原始发布时间字段，与门户 API 的 20:23 逐字段比对；若官方源也无时分，则只登记 `timestamp_semantics_unresolved`." Good.

Need maybe mention "免费形状" one sentence. "用公告标题+公司代码在巨潮资讯网搜索，打开原始 PDF/详情页，查看页面/API 的 `publishTime`、`announcementTime`、PDF 文件创建/上传时间；与门户 API 的 20:23 对比。" This is executable. But is巨潮 official? It's CSRC designated. Free. Good.

Need ensure "不新增守卫/闸/待办" — our checklist is not todo? User asked "清单（⛔ 别把清单写成待办）". We can label "本轮动作边界" not todo. Avoid checkbox? Use "做/停". That's okay.

Need maybe mention "机制冻结" means don't add new todo/guard; but checklist can be operational steps. We should not say "新增待办条目". We can say "只追加审计笔记，不新增机制项". Good.

Let's draft final in Chinese.

Potential final structure:

```
1) 硬门状态
结论：规则存在只清掉(a)。硬门不因“规则不存在”触发；仍按字面触发 iff 最终 Q3d=not_computable。
- 若冻结数据无公告时间戳：按(b)必须 not_computable ⇒ 触发，不许闭行。
- 若数据有可用日期/时间且能输出盘前/盘中/盘后/unknown：不触发；unknown 是否允许看预注册，不看态度。
- 当前不是只剩“覆盖不全+窗口≠时刻”；还差：官方原文确认(caveat1)、时间字段语义(caveat3)。 
```

2) 窗口口径
```
可用，但条件：
- 原判据只要求四分类，且允许外部定义窗口 ⇒ 是合法实现/换口径。
- 原判据要求时间戳驱动或“无时间戳=not_computable” ⇒ 静默替代=改判据，停。
- 只对定期报告成立：交易日→盘后；非交易日→下一交易日前盘前；盘中/早间=排除。
- 必须有披露日期+交易日历；日期若是门户入库时刻，只能 provisional/unknown。
- 冲突未解：不得用门户 20:23 覆盖官方窗；只记 caveat。
```

3) caveat3
```
不能查清“真实披露时刻”；可查清字段语义/是否孤例。
免费形状：同一公告去巨潮原始详情页/API与交易所公告页比对 publishTime/announcementTime；若官方也 20:23，升级为规则窗≠披露时刻；若仅门户，判门户入库。
记录：timestamp_semantics_unresolved / 官方窗口 vs 门户时刻冲突未决；不得写“源没有”。
```

4) 本轮清单/停手
```
做：
- 追加审计笔记：a 候选满足；b 状态；冲突记录；Q3d 是否 not_computable。
- 免费核官方原文/表；取不到则标 provisional。
- 核冻结数据字段：有无公告时间戳/日期。无 ⇒ Q3d=not_computable，停。
- 若事件仅定期报告且有日期：给候选 window-label（盘后/盘前/unknown），不覆盖工件的 final 裁决？ maybe append.
- 对 1 个冲突公告做免费三角核验。
停：
- 不关格/不写库/不解冻/不新增守卫/闸/待办。
- 官方原文未得 ⇒ 不 final 采用规则，不闭行。
- 需改判据未授权 ⇒ 停。
- 冲突未决且闭行要求无 caveat ⇒ 停。
- 需付费/交易所分钟数据 ⇒ 停。
```

Need maybe answer "重跑需新运行编号": If computing candidate Q3d, if rerun required, use new run number. We can add in stop/do.

Need maybe mention "报告只许追加". Good.

Let's ensure not too long. Desired oververbosity 5. We can produce around 800-1200 Chinese chars. The final should be direct. Maybe use headings.

Need maybe consider if answer to Q1 "硬门触发" should be more definitive. Is it currently triggered? Given facts: They have portal timestamps in free API but "已落盘数据" maybe event data? If no announcement timestamp in落盘数据, then not_computable. We don't know. The user asks "请明确：硬门那句...还触不触发". We can say "当前状态未定，取决于已落盘数据是否有公告时间戳/日期；若没有，触发；若有，不因规则不存在触发，但可能因冲突/覆盖输出 unknown，不直接触发." Is that satisfactory? They want criteria. They may expect: Since (a) satisfied, not_computable only if (b) true. So if data lacks timestamp, trigger; if data has timestamp, not trigger. But they want yes/no. We can say "不自动触发；条件触发." That is clear.

Need maybe mention "a与b在两条都失守时才落到 not_computable" from user. Hmm if they believe not_computable only when both fail, our answer might conflict. Let's re-read: "其完成判据逐字含两条：(a)「分类规则来自预注册 / 外部定义」；(b)「若已落盘数据无公告时间戳 ⇒ 输出 not_computable」。前两轮的病：我以为「外部不存在这样的规则」，于是把 (a) 判成「满足不了」。(a) 与 (b) 在两条都失守时才落到 not_computable。" Actually maybe they mean "a and b are two conditions; only if both fail does Q3d become not_computable." But (b) itself is a direct not_computable condition. Maybe they mean "(a) 与 (b) 在两条都失守时才落到 not_computable" as in their previous understanding? The new fact only addresses (a). If (b) still失守, both? Wait if (a) now satisfied, then even if (b) true, not both失守. Would not_computable not trigger? That seems wrong because (b) says if no timestamp => not_computable. The user likely is correcting: (a) missing alone wasn't enough; but (b) if no timestamp is enough? Let's parse grammar: "前两轮的病：我以为「外部不存在这样的规则」，于是把 (a) 判成「满足不了」。(a) 与 (b) 在两条都失守时才落到 not_computable。" They might be saying "the disease: I thought external rule doesn't exist, so judged (a) unsatisfied. (a) and (b) only fall to not_computable when both fail." They might have learned that (a) missing plus (b) missing? If (a) missing but data has timestamps, maybe you can still use empirical? Hmm. But they explicitly state (b) "若已落盘数据无公告时间戳 ⇒ 输出 not_computable". So (b) is sufficient. I should not challenge; just state literal. If they think both needed, my answer can clarify: "按你给的逐字判据，(b) 是独立触发器，不是只在两条都失守才触发." This is important. But they said "⛔别只顺着我". We should correct if needed. Let's do it politely: "按逐字判据，不是‘两条都失守才 not_computable’；b 是独立硬触发。" But maybe too confrontational. However user asks "caveat 不利请纳入". We can say "按我读到的字面，(b) 是独立触发；若你的预注册本意是‘a、b 都失守才 not_computable’，需要以原文为准，我这轮不能替你改。" This is good. But final should be concise. Include in Q1: "注意：按你引用的逐字，(b) 单独即可触发 not_computable；不是必须 (a)+(b) 都失守。若原文不是这个逻辑，需按原文改，不可口述覆盖。"

This is an important correction. Let's include.

Need maybe answer "硬门那句还触不触发" with "如果已落盘数据无公告时间戳，按字面触发。若你的冻结数据有公告时间戳（哪怕是门户字段），(b) 不触发；但时间戳语义冲突可能导致不能给最终标签，输出 unknown；unknown 是否阻断闭行要看预注册是否把 unknown 视作未完成。硬门字面只看 not_computable." Good.

Need maybe mention "Q3d output not_computable" vs per-event unknown. If Q3d overall can still compute with unknowns, hard gate not triggered. But if completion criteria require every event classified, unknown may make Q3d incomplete. The user says Q3d = 给每条事件判... The completion判据 (a)(b). It doesn't say unknown disallowed. Hard gate specifically not_computable. So yes.

Let's craft final with maybe bold. Use bullets.

Potential final:

```
结论先行：规则存在只解决 (a)。硬门不因“规则不存在”触发；仍按字面触发 iff 最终 Q3d=not_computable。按你引的 (b)，若已落盘数据无公告时间戳，单独就触发，必须 not_computable；不是两条都失守才触发。
```

Then numbered.

1. 
- 阻塞变成：源权威性(caveat1)+数据时间字段((b)/caveat3)+窗口口径(caveat2)+覆盖范围。不是只剩两项。
- 触发判据：Q3d_final == not_computable => 闭行禁止。否则不因硬门禁止；unknown 是否允许看预注册。
- 动手/停手: 核数据字段；无时间戳则停并写 not_computable。

2.
- 结论：可作候选实现，不是无条件替代。
- 合法换口径条件：原判据只要求四分类且允许外部窗口定义；事件仅定期报告；有披露日期+交易日历；映射固定：交易日→盘后，非交易日→下一交易日前盘前。其他公告类别不可套。
- 改判据条件：原预注册要求精确时间戳或 (b) 明说无时间戳即 not_computable。此时静默换=改判据，停/新运行/用户授权。
- 冲突未解：标签只能 provisional，不能闭行。

3.
- 本轮不能完全查清真实披露时刻；能查字段语义。
- 免费形状：同一公告在巨潮原始详情/API 与交易所公告页比对 publishTime/announcementTime；若官方也 >19:00，升级为规则窗≠披露时刻；若仅门户 20:23，判门户入库/重发。
- 记录：`timestamp_semantics_unresolved`：官方窗口 vs 门户时刻冲突未决，影响 Q3d 盘后/盘前。禁止写“源没有”。

4.
- 做：追加审计笔记；免费取官方原文；核冻结数据字段；若可，按 window口径给候选标签并标 provisional；对 1 冲突公告做三角核验；同步已有裁决，不改冻结工件，若重跑用新运行编号。
- 停：不关格/不写库/不解冻/不新增守卫/闸/待办；官方原文取不到→规则只 provisional，不闭行；无时间戳→Q3d=not_computable，硬门触发停；需改判据未授权→停；冲突未决且闭行要求无 caveat→停；需付费源→停。
```

This is good.

Need ensure "清单不是待办" — I label "做/停" maybe it's a checklist. They asked "请给清单（⛔ 别把清单写成待办）". Maybe "动作边界" not "待办". Fine.

Could include "动手条件 / 停手条件" explicitly at end. Maybe use "动手条件：..." "停手条件：..." This satisfies. But we already have 做/停. We can label.

Need maybe mention "只许免费途径" in caveat3. Good.

Potential issue: "窗口口径替代时刻口径" — I said for periodic reports trading day -> 盘后, non-trading -> 盘前. But what about non-trading day 13:00-17:00 "直通类别公告" — regular reports maybe can submit on non-trading day? The table says non-trading day 13:00-17:00 => 直通类别公告. Does that include regular reports? "直通类别公告" maybe all? The user's key inference: regular reports not in four/two lists => only can land in "交易日盘后" or "非交易日" two windows. So yes non-trading day -> 盘前 (next trading day premarket). Good.

Need maybe mention "早间 7:30-8:30" is actually premarket? Wait user says four time segments: trading day afterhours 15:30-19:00 all; trading day morning 7:30-8:30 only 4 categories; trading day noon 7:30-12:30 only 2; non-trading 13:00-17:00 direct. Hmm "早间 7:30-8:30" is before market open, but they call "早间". The classification Q3d "盘前/盘中/盘后" — if announcement at 7:30-8:30 on trading day, that's 盘前. But regular reports not allowed. So regular reports cannot be 盘前 on trading day. They can be afterhours on trading day or non-trading day -> next trading day premarket. Good.

Need maybe mention "盘前" for non-trading day: If non-trading day 13:00-17:00, it's after market close (if Saturday) but before next trading day. In event study, classify as 盘前 for next trading session. Good.

Need maybe mention "窗口≠时刻" issue: If using window口径, you don't need exact time, but you need know which window. For periodic reports, date+trading calendar gives window. However if date is non-trading day, the exact window is 13:00-17:00; if portal time 20:23 on non-trading day, conflict too. But mapping still next trading premarket. If date is trading day, mapping afterhours. Good.

Could there be "盘后" vs "盘前" for 20:23? If true 20:23, that's after afterhours but still before next trading day? Actually 20:23 on trading day is after market close, so in broad "盘后" category even though outside official afterhours submission window. Wait Q3d "盘前/盘中/盘后" likely event time relative to trading session. 20:23 is after market close, so it is "盘后", not "盘前". The official afterhours window 15:30-19:00 is a submission window, but actual disclosure at 20:23 is still after market close, so classification "盘后" would be same. The conflict is with official window but not with 盘后 label. Ah important! Caveat 3 says window 15:30–19:00 vs actual 20:23. If the label is just 盘后, 20:23 is still 盘后 (after 15:00 close). So why conflict? It affects whether official rule covers it, but classification might still be 盘后. However if rule says regular reports can only be in afterhours window, 20:23 violates. But for Q3d label, both afterhours window and 20:23 are "盘后" relative to market. The user says "窗口≠时刻" and "要落到三类分类上，还得知道事件落在哪一窗（盘后 vs 非交易日 ⇒ 对应 盘后 vs 盘前）". They consider non-trading day -> 盘前, trading day afterhours -> 盘后. If portal 20:23 on trading day, it's still 盘后 by market timing. So conflict with official window doesn't change label if date is trading day. But it undermines rule's authority? Maybe if true disclosure at 20:23, regular report still after market close, so "盘后" is correct. The official rule says only window 15:30-19:00; 20:23 would be outside but still after market close. It could be a submission at 18:00 and publication at 20:23. So for Q3d classification, portal time 20:23 is enough to label 盘后 (if date trading day). The conflict matters for using official window to infer, but not for label if you trust portal time. Wait if portal time is ingestion, true disclosure could be 18:00, still 盘后. If true disclosure 20:23, still 盘后. Either way, trading day after close => 盘后. So caveat 3 may not be blocking for "盘后 vs 盘前" if you have date. It only blocks the rule's window as a basis for excluding? Hmm.

But user says "规则给的是窗口不是时刻...要落到三类分类上，还得知道事件落在哪一窗（盘后 vs 非交易日 ⇒ 对应 盘后 vs 盘前）." They worry conflict. Actually if you have portal timestamp, you know trading day 20:23 -> 盘后. If you don't have timestamp, official window rule tells regular reports trading day -> afterhours. Both yield 盘后. Conflict doesn't matter for label. But it matters for source authority and audit. We should include? Maybe not necessary, but could mention: "对定期报告，20:23 仍属交易日盘后；冲突不等于盘前/盘中误判，主要影响官方窗口作为证据的严格性。" This is insightful. But user asked caveat 3 conflict. We can mention in Q3: "该冲突对‘盘后’标签本身可能不改变（20:23 仍是交易日收盘后），但影响能否用官方窗口规则作最终依据；不能据此升级为规则已验证。"

Need maybe adjust Q2 mapping: If using window口径, trading day -> 盘后 regardless of 20:23. So caveat 3 less severe for label, but if official window says not allowed, it challenges rule completeness/authority. However if portal time is ingestion, true disclosure in window. If portal time is true, rule窗≠披露时刻 but still label盘后. So Q3d label can still be computed if date is available. Good.

Question 1 "覆盖不全 + 窗口≠时刻" maybe they say only remaining. We can say "窗口≠时刻不是 not_computable 的必然；对定期报告，20:23 仍是盘后。它只使官方窗不能替代时刻来源，除非你接受窗口口径."

Need maybe mention "覆盖不全" if all events are periodic reports, coverage enough. If event set includes other announcement types, windows overlap and cannot infer. Good.

Let's refine final.

Need maybe be careful with "a 满足" — caveat1 says only Q&A table not Guide PDF. Is (a) truly satisfied? The判据 says "分类规则来自预注册/外部定义". Official investor Q&A page citing Guide is an external definition? It might satisfy if official source. But caveat1 means if table is summary with "等", rule may fail. So we should say "a 目前是候选满足/provisional satisfied，不是无条件满足，直到原文或足够官方证据确认。" The user says "既然规则确实存在且来自官方（判据 a 满足）". But caveat1 says not original PDF. We should not just accept. We can say "按你给的新事实，a 的‘外部来源’已出现；但严格说，在未取到《指南》原文/条款前，只能记为 provisional satisfied。若审计要求原文，a 仍未最终满足。" This is important and aligns with "别只顺着我". Good.

Question 1: "是不是已经从规则不存在变成只剩下覆盖不全+窗口≠时刻?" Answer: "不是。严格说还多两条：a 的原文权威性未最终确认；b/时间字段语义未核。覆盖不全+窗口≠时刻只是其中两项。" Good.

Need maybe mention "硬门触发" if a not final? If a provisional, Q3d still might not_computable? But hard gate triggers if Q3d not_computable. If a not final, cannot final compute? But can compute provisional. For closure, need final. So if a not final, Q3d final maybe not_computable? Hmm. But the user says a satisfied. We can say "在未拿到原文前，不能把 a 写成 final satisfied；若审计要求 final，Q3d 不能 final 关闭。但字面 not_computable 触发仍看最终输出。"

Maybe final answer can be:

```
1. 结论：规则存在只清掉“规则不存在”这个理由。严格判据：
- a：目前是 provisional 满足；若要求《指南》原文，尚未 final。
- b：独立触发；已落盘数据无公告时间戳 ⇒ Q3d 必须 not_computable ⇒ 硬门触发，不许闭行。
- 若数据有公告时间戳/日期且能输出标签，硬门不触发；unknown 是否阻断看预注册。
所以不是只剩“覆盖不全+窗口≠时刻”；还有 a 原文确认与 b 字段语义。
```

This is clear.

Need maybe mention "a 与 b 在两条都失守时才 not_computable" correction: "按字面，b 单独即可触发；不要按‘两条都失守’理解，除非预注册原文如此。" Include.

Let's write final now. Ensure not too long but complete. Use bold and bullets. Avoid excessive reasoning. Final desired oververbosity 5. We'll produce maybe 1000-1400 Chinese characters. That's okay.

Need maybe include "动手条件 / 停手条件" explicitly. Could at end:

```
动手条件（满足才做）：
- ...
停手条件（任一见即停）：
- ...
```

Let's craft final.

Potential final text:

```
**1) 硬门状态**
结论：规则找到只处理 (a)。硬门不因“规则不存在”触发；仍按字面：最终 Q3d=not_computable ⇒ 不许闭行。
按你引的逐字，(b) 是独立触发：已落盘数据无公告时间戳 ⇒ Q3d 必须 not_computable，触发硬门；不是等 a+b 都失守。
若数据有公告时间戳/日期，且能输出盘前/盘中/盘后/unknown，则硬门不触发；unknown 是否阻断闭行看预注册，不属硬门字面。
当前不是只剩“覆盖不全+窗口≠时刻”：还缺 a 的原文确认（Q&A 表只能 provisional）和 b/时间字段语义。
```

```
**2) 窗口口径**
可用作候选实现，不是无条件替代。
- 合法换口径：原判据只要求四分类、允许外部窗口定义；事件仅定期报告；有披露日期+交易日历。映射：交易日→盘后；非交易日→下一交易日前盘前；盘中/早间排除。
- 改判据：原预注册要求精确时间戳，或把无时间戳即 not_computable 写死。此时静默换口径=改判据，停/需用户授权/新运行。
- 冲突未解时只给 provisional，不用门户 20:23 覆盖官方窗。
```

```
**3) caveat3 冲突**
本轮不能完全查清“真实披露时刻”；能查“20:23 是不是门户入库/重发字段”。
免费可执行：同一公告去巨潮原始详情/API 与交易所公告页比对 publishTime/announcementTime；若官方也 >19:00，升级为“规则窗≠披露时刻”；若仅门户给 20:23，判门户入库。
记录成：`timestamp_semantics_unresolved`：官方窗口 vs 门户时刻冲突未决，影响 Q3d 证据强度；不得写“源没有”。
注：对定期报告，20:23 若在交易日仍属“盘后”，冲突不必然改标签；改的是能否用官方窗做最终依据。
```

```
**4) 本轮清单**
做：
- 追加审计笔记：a=provisional/确认？b=有/无时间戳；Q3d 是否 not_computable；冲突未决。
- 免费取《指南》原文；取不到则规则只 provisional，不闭行。
- 核冻结数据字段；无公告时间戳 ⇒ Q3d=not_computable，停。
- 若仅定期报告且有日期：按窗口口径给候选盘后/盘前/unknown，标 provisional。
- 对 1 个 20:23 公告做免费三角核验；不改冻结工件，重跑用新运行编号。
停：
- 不关格/不写库/不解冻/不新增守卫/闸/待办。
- 需改判据未授权、需付费源、官方原文未得却要 final 采用、冲突未决且闭行要求无 caveat：停。
```

This final is good. Ensure "清单不是待办" maybe "动作边界" but okay. We can label "做/停" as requested. They said "请给清单（⛔ 别把清单写成待办）". Our "做" list might look like todo. But they asked checklist. It's okay. Maybe phrase "本轮动作边界" not "待办". Good.

Need maybe mention "机制冻结" not adding guard. Done.

Need final answer no extra.
