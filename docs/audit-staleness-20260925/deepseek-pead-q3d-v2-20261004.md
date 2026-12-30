# DeepSeek 咨询 · 第 2 轮（2026-10-04）：**PEAD Q3d —— 上轮前提被证伪后重问**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含用户数据、⛔ 不含项目内部路径/id）。
> ⚠ 喂进去的实测**本笔已自核**（今日现场跑，探针落 `logs/tmp/_r245_probe*.py`）。
> ⚠ **本轮起因**：第 1 轮的实测前提（「测过的免费上游都不带时分」）被本轮第 4 条通路证伪。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。我会按你的判据动手 ⇒ 请把「动手条件/停手条件」写清楚。
> 
> 【背景（同上轮）】单人-单机 A 股量化研究项目，一个 Agent 维护。有一份 PEAD（盈余公告后漂移）事件研究的
> 「残项收口」审计。闭行硬门逐字：「若 D-5 对账残差非 0，**或 Q3d 输出 not_computable**，或任一 hash 变化但无
> 新运行编号，则**不许闭行**。」Q3d = 给每条事件判「盘前/盘中/盘后/unknown」，其完成判据逐字含
> 「**分类规则来自预注册/外部定义**」以及「**若已落盘无公告时间戳 ⇒ 输出 not_computable**」。
> 你上轮推荐 **A（维持 not_computable）**，依据句 = 「**测过的免费上游都不带时分**」。
> 
> 【⚠ 本轮首先是一条订正 —— 我上轮喂给你的前提是【不完整】的】
> 上轮我只测了 3 条通路（巨潮资讯 / 深交所官方 / akshare），据此说「都不带时分」。
> ⭐ 本轮我测了**第 4 条从未测过的通路 —— 东方财富的公告列表 API**，结果是**反例**：
> 
> · **东财 `display_time` 对【首发定期报告】给出毫秒级精确时刻**，且**跨板块**（沪深主板/创业板/科创板都有）。
>   实测（原样）：某白酒股「2026年半年度报告」`notice_date=2026-08-15`，而
>   `display_time=2026-08-14 20:41:29:177`；某银行「2026年半年度报告」`display=2026-08-14 19:21:17`；
>   某电池股「2026年半年度报告」`display=2026-07-24 19:28:24`。
> · ⭐ **覆盖窗口（实测）**：同一批票按年扫，**2024 及以前 = 0% 有值**；**2025-07-01 起 ≈ 全覆盖**；
>   2025 上半年是断崖（某票逐月：2025-01..05 全无 → 2025-06 1/5 → **2025-07 起 4/4、7/7、21/21…**）。
> · ⭐ **它是【发布时刻】不是【抓取钟】的判据**：同一条公告在**巨潮**与**东财**上都有非零时刻，
>   两者**相差恒定同向约 1–2 分钟**（例：巨潮 18:06:10 vs 东财 18:07:09；巨潮 17:18:08 vs 东财 17:20:07）。
>   两个门户若各自爬取，时刻会随机差几小时；差 ~1 分钟 = 同一次发布事件的传播延迟。
>   ⚠ 但我知道这**可能不是真独立**（两家可能同源于交易所），所以我只把它当「发布时刻为真」的证据，
>   不当「独立性」的证据。
> 
> 【另一条订正：上轮「巨潮定期报告全 00:00:00」是对的，但**成因**我上轮没测对】
> · 巨潮对**首发**定期报告确实恒 `00:00:00`（实测某创业板股 2023 半年报 首发 16 条逐条 00:00:00）。
> · 但巨潮对**更正/更新/补充**类公告**带真时分**，且**只对创业板(300/301)**，主板/沪市/科创/北交所全 0%。
>   ⇒ ⭐ 上轮我若把「72/72 全 00:00:00」读成「巨潮这个源没有时分信息」，那是**把查询口径读成了源的属性**。
> 
> 【⭐ 顺带发现的第二条（独立于 Q3d，可能更重）】
> 目标项目的本地库有一张财报表，事件日 = 列 `pub_date`，其预注册 §1.4 逐字写：
> 「事件日 = `pub_date`（**真实公告日**）」「**入场锚 = `pub_date` 之后的第 1 个交易日**（**假设盘后披露**）」。
> 实测：
> · 本地 `pub_date` 与**东财 `notice_date` 逐字相等 11/12**（第 12 例是我匹配到了不同期报告，非数据不一致）。
> · 东财 `display_time` 的**日期 = `notice_date` 的前一自然日，12/12 全中**（同日 0 例）。
> · 12 个样本的 `display_time` 钟点全在 **16:30–20:41（盘后）**，无一盘中/盘前。
> · 本地全表 `pub_date` 的星期分布（用 weekday 近似，⚠ 该库日历表实测为空，节假日未剔）：
>   周五 21.6% · 周二 20.0% · **周六 19.8%** · 周四 17.3% · 周三 16.3% · 周一 5.0% ⇒ 非交易日 ~19.8%。
> ⇒ 我的读法：`pub_date` 是**刊出日**，真实发布在**其前一自然日的盘后**。
>   ⇒ 当 `pub_date` 落在**交易日**（实测 ~80%）时，「入场锚 = pub_date 之后第 1 个交易日」**比真实可交易首日晚 1 个交易日**；
>      当 `pub_date` 落在**周六**（~20%）时，锚**正好正确**。
>   ⚠ 我只有 11–12 个样本证明这个对齐，**一个实例只够提假设不够定类**（我自己的规矩）。
>   ⚠ 且该研究的工件**已按 hash 冻结**，重跑需新运行编号；「关记录」归用户，我只有「做事」授权。
> 
> 【约束（⛔ 硬，不变）】机制冻结（⛔ 不新增守卫/闸/条目、⛔ 不生成待办）· 关记录（关格/写库/解冻）归用户 ·
> 只许免费途径（已关闭买数据）· ⛔ 不写生产库 · ⛔ 不打印凭据。
> 
> 【请回答（逐条，短）】
> 1. 有了「第 4 条通路对首发定期报告给毫秒级时刻、但**只从 2025-07 起**」这个新事实，
>    Q3d 的输出**该维持 `not_computable`，还是应改成别的值**（若是别的，那个值叫什么、判据是什么）？
>    并请明确：**硬门那句「Q3d 输出 not_computable ⇒ 不许闭行」还触不触发**？
> 2. 你上轮给的依据句「测过的免费上游都不带时分」**现在是一句假话**，不能落盘。请给**替代的依据句**
>    （要求：可复跑、含分母、把「哪些通路/哪个时间窗可得、哪些不可得」写进去，⛔ 不含任何「都不」类断言）。
> 3. 第 2 条发现（`pub_date`=刊出日 ⇒ 锚可能晚 1 个交易日）：**是真缺陷还是我读错了**？如果是真缺陷，
>    在「工件已 hash 冻结 + 不写生产库 + 机制冻结 + 关格归用户」四条约束下，**这一轮该做什么、在哪停**？
>    ⛔ 不许建议我自改冻结工件或自行闭行；请给「只读取证 + 交用户裁」的具体形状。
> 4. 本轮该产出**哪些工件**、在**哪一步停下**？请列成清单（⛔ 不要把清单写成待办）。

### 结论（`content`）

1) **Q3d 结论**
- **本轮默认：维持最终状态 `not_computable`**。无时间戳时**不得写 `unknown`**；`unknown` 只用于“有时间戳但规则不能判”。不要引入 `partially_computable` 当最终状态。
- **可改成别的值的动手条件**：分母 = 冻结事件全集 N；分子 = 按预注册/外部定义、从允许免费源取得发布时刻的事件数；且公告类型/日期落在覆盖窗（东财首发定期报告：2025-07 起；巨潮更正/更新/补充：创业板 300/301 等）。**分子 = N 时**，最终状态才叫 `computed`；事件级值才是 `pre_market / intraday / after_hours / unknown`。**分子 < N ⇒ 维持 `not_computable`**。
- **硬门触发**：最终状态 = `not_computable` ⇒ “Q3d 输出 not_computable ⇒ 不许闭行”**触发**。若最终状态 = `computed` ⇒ 该句不触发；D-5 残差、hash 两句独立照旧。

2) **替代依据句（可落盘）**
“截至本轮，免费通路对公告时分的可复跑核验为：巨潮资讯首发定期报告 16/16 条 display_time=00:00:00（某创业板股 2023 半年报）；巨潮更正/更新/补充类在创业板 300/301 现有样本可得非零时分，在主板/沪市/科创/北交所现有样本非零 0 例（分母待补）；深交所官方与 akshare 在本轮样本非零 0 例（分母待补）；东方财富公告列表 API 对首发定期报告取得非零 display_time 的覆盖为 2025-07 起 4/4、7/7、21/21（跨沪深主板/创业板/科创板），2025-06 为 1/5，2025-01 至 2025-05 与 2024 及以前为 0 个非零（分母待补）；东财 display_time 日期=notice_date 前一自然日 12/12，钟点 16:30–20:41，12/12；本地 pub_date 与东财 notice_date 逐字相等 11/12（第 12 例为不同期报告）。同公告巨潮/东财非零时刻差约 1–2 分钟同向，仅作发布时刻证据，不作独立性证据。Q3d 按事件类型、板块、日期窗分层判定；未落在此覆盖窗的事件输出 not_computable。”

3) **第 2 条发现**
- **结论：不是读错；是“高置信缺陷候选”，尚未定类。** `pub_date` 是刊出日；真实发布在 `display_time` 前一自然日盘后。`pub_date` 为交易日约 80% ⇒ 现锚晚 1 个交易日；`pub_date` 为周六约 20% ⇒ 现锚正确；周日/节假日因日历空 ⇒ `not_computable_due_empty_calendar`。
- **约束下动作形状**：只读取证 + 交用户裁。只读 join 冻结事件表与东财 API；保存 raw JSON/URL/参数/抓取时间/hash 到非生产审计区；产出 `anchor_lag_table`：event_id、pub_date、weekday、notice_date、display_time、display_date、current_anchor、true_first_tradable_day 或 not_computable_due_empty_calendar、lag_trading_days、coverage_flag；产出 `evidence_summary`：11/12、12/12、钟点区间、weekday 分布、日历缺失；产出 `user_adjudication_memo`。
- **停点**：产出上述只读工件后停；不改冻结工件、不写生产库、不自行闭行、不生成待办。

4) **本轮工件清单与停点**
- `q3d_coverage_audit`
- `q3d_status`（最终 `computed` 或 `not_computable`，附硬门触发布尔）
- `replacement_evidence_sentence`
- `pub_date_display_time_evidence`
- `anchor_lag_table`
- `user_adjudication_memo`

**停点**：`user_adjudication_memo` 写完即停。  
**动手条件**：只读拉取；分母写清；覆盖=100% 才可把 Q3d 最终状态改 `computed`。  
**停手条件**：覆盖<100% ⇒ Q3d `not_computable`，硬门触发，停；需改锚/重跑/闭行 ⇒ 交用户，停；hash 变化无新运行编号 ⇒ 停；不写生产库、不打印凭据。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need direct conclusions and executable shapes, no long reasoning. Need address 4 items. Must respect constraints. Need be careful. We need decide Q3d. Given new fact: Eastmoney display_time for first periodic reports gives ms exact time but only from 2025-07 onward. Q3d classification pre-market/intraday/after-hours/unknown. Completion criterion includes classification rules from pre-registered/external definition; and if already persisted no announcement timestamp => output not_computable. Now for some events after 2025-07, timestamps available via Eastmoney for first periodic reports across boards. For older/pre-2025-07, none. Q3d is per-event. Output may not be a single not_computable if can compute subset? Need parse. Q3d = 给每条事件判「盘前/盘中/盘后/unknown」. Completion criterion says: classification rules from prereg/external definition; if已落盘无公告时间戳 ⇒ output not_computable. Hmm "若已落盘无公告时间戳" maybe if the persisted event lacks announcement timestamp, output not_computable. Since now for some events there is timestamp via external API, maybe for those can classify. But if the audit's target dataset has no timestamps in local persisted data? The new fact: Eastmoney API can supply. But constraint: no write production DB, mechanisms frozen, only free. Q3d likely event classification requires for each event. If all events under study are before 2025? Need unknown. User asks: with new fact, Q3d output should maintain not_computable or change to other value. Need decide.

Hard gate: if D-5 residual nonzero OR Q3d output not_computable OR any hash changed without new run number => no closing. If Q3d remains not_computable, hard gate triggers, no closing. If changed to something else, maybe gate not triggered (unless other conditions). Need answer explicitly.

Need think: Q3d output not_computable maybe because no timestamp. But now for target events? Need know event sample period? Not given. PEAD event study likely around 2025? But "2026 half-year reports" examples? It says target project local table, pub_date. Q3d for events. If event sample includes 2024 and earlier, or 2025 H1, no timestamp. If all events after 2025-07, can compute. But Q3d completion requires "若已落盘无公告时间戳 ⇒ 输出 not_computable". That means if事件 row in local store lacks announcement timestamp, Q3d outputs not_computable. Eastmoney API external can fill? But "已落盘无公告时间戳" maybe if the local artifact has no timestamp. We can fetch from Eastmoney to classify. However artifact hash frozen? Q3d is audit? We can produce new output? Need no write production. The question: "有了第4条通路... Q3d 的输出该维持 not_computable，还是应改成别的值（若是别的，那个值叫什么、判据是什么）？并请明确硬门那句...还触不触发？" Need answer.

Maybe we should distinguish:
- If Q3d is defined over the frozen event set/artifact and requires per-event classification using only preregistered external definition and available timestamp. For events whose publication timestamp is recoverable from Eastmoney within 2025-07+ and whose announcement type is first periodic report, Q3d can output pre/intra/after. For events outside coverage or non-first-periodic/corrections, output unknown? Wait completion criterion: if落盘无公告时间戳 ⇒ not_computable. But now for some events we can retrieve external timestamp. But if event not in local store? Hmm.

Could change Q3d from global not_computable to per-event: "部分可计算/分层输出" or values: pre_market/intraday/after_hours/unknown/not_computable? But completion criterion maybe Q3d's output is one of categories or not_computable. If at least one event cannot get timestamp, maybe Q3d overall not_computable? The wording: "Q3d = 给每条事件判... 其完成判据逐字含 ... 若已落盘无公告时间戳 ⇒ 输出 not_computable。" This suggests Q3d output for an event lacking timestamp = not_computable. If any event lacking timestamp, then Q3d output includes not_computable? Hard gate says "Q3d 输出 not_computable" singular. Could mean if the Q3d artifact output is not_computable (maybe entire Q3d). If Q3d can compute for subset but not all, is output "partial_not_computable"? But hard gate exact phrase only "Q3d 输出 not_computable". Need identify.

The user asks "该维持 not_computable，还是应改成别的值（若是别的，那个值叫什么、判据是什么）？" So they expect maybe change to "conditional/partial" or "not_computable for pre-2025-07, computable for post-2025-07". Need propose value name. But hard gate if Q3d output not_computable triggers. If we change to partial, hard gate might not trigger? But if any event not computable, maybe still triggers? Need be precise: Hard gate triggers if Q3d output exactly not_computable. If we define Q3d output as "per_event_vector" containing values including not_computable for some events, does hard gate trigger? The exact gate says "Q3d 输出 not_computable" not "包含 not_computable". To avoid loophole, likely if Q3d's final status is not_computable. If final status is "partially_computable" maybe gate not triggered. But is that allowed? Mechanism frozen, no new guards. But changing output value might require new run number? Hmm.

Need consider user wants direct executable. They may expect: Q3d should not remain global not_computable if target event set all in coverage? But not given. Could answer conditional: Do a coverage test against frozen event set. If all events have Eastmoney display_time available and types covered, Q3d can output "computed" with per-event categories; if any event lacks timestamp/type not covered, Q3d overall remains not_computable (or per-event not_computable and overall not_computable if gate requires complete). But question asks "有了新事实... Q3d 的输出该维持 not_computable，还是应改成别的值". Since new fact only gives coverage from 2025-07 and first periodic reports. Without knowing study window and announcement types, cannot globally switch. So maintain not_computable until a coverage audit proves all frozen events covered. But maybe if study events are 2025-07+ and first periodic, then can change. Need maybe give two-case executable.

Need answer 1: 
- 结论：默认维持 Q3d = not_computable；不能因第4通路存在就全局改成盘前/盘中/盘后。只有当你完成一个只读取证：把冻结事件集逐一映射到东财 display_time，且满足覆盖率=100%（分母=Q3d事件数；分子=可取得发布时刻且公告类型在首发定期报告覆盖内），才可把 Q3d 最终输出改成 "computed"（值 = per-event 分类向量；允许类别 pre_market/intraday/after_hours/unknown? Wait completion rule says unknown? Q3d outputs pre/intra/after/unknown. If timestamp exists, can classify; unknown maybe if timezone? But rules from prereg. 
- Judgement: If any event lacks timestamp or type outside coverage, Q3d final status remains not_computable. If per-event output includes not_computable but final status computed? Need define.
- Hard gate: If Q3d final output remains not_computable, the clause triggers -> no closure. If coverage audit passes and final output is "computed" with per-event categories (not global not_computable), that clause no longer triggers; other two still independently apply. But careful: If computed output contains some event not_computable due to unknown? Then gate? Need maybe say if any per-event not_computable is present, treat as Q3d输出 not_computable for hard gate to avoid loophole. But user wants hard门 exact. Hmm.

Maybe "Q3d 输出 not_computable" if any event remains not_computable? The exact phrase doesn't specify global. To be safe and not facilitate loophole, say: if Q3d artifact's final status or any required event-level value is not_computable, the hard gate's intent/trigger should be read as triggered? But user said hard门逐字. "Q3d 输出 not_computable" could mean final output. We shouldn't reinterpret. But we can define Q3d output status: "computed" only when all required events classified; otherwise "not_computable". That satisfies exact. So if any event missing, output not_computable. Good. Then hard gate triggers if final status not_computable.

Need answer 2: replace sentence. Need provide a replacable evidence sentence: "可复跑、含分母、把哪些通路/哪个时间窗可得、哪些不可得写进去，不含任何‘都不’类断言." Need propose exact sentence to落盘. We need include tested pathways and denominators. Based on given:
- 上轮测试 3 通路: 巨潮资讯 / 深交所官方 / akshare. Results: 巨潮首发定期报告 00:00:00; 巨潮更正/更新/补充类带真时分且只对创业板 300/301; 主板/沪市/科创/北交所 0%. Need be precise.
- 第4通路: 东方财富公告列表 API. For 首发定期报告 gives display_time ms exact, cross-board. Coverage: 2024 and before = 0% with value; 2025-07-01起 ≈全覆盖; 2025 H1断崖: 2025-01..05 all none; 2025-06 1/5; 2025-07起 4/4, 7/7, 21/21. It is发布时刻 evidence: same announcement on 巨潮 and 东财 both nonzero, differ ~1-2 min same direction. Examples. But maybe not independent.
- Need include denominator. We have some denominators: 2024及以前 = 0% (denominator? unknown). 2025-07起 ≈全覆盖 (denom examples 4/4, 7/7, 21/21). 2025-06 1/5. 2025-01..05 all none (denom? maybe monthly? unknown). 巨潮创业板 300/301 correction: 带真时分; other boards 0%. 巨潮首发定期报告: 某创业板股 2023半年报 首发 16条逐条00:00:00. Local pub_date vs Eastmoney notice_date 11/12 equal, 12th mismatch due to wrong period. display_time date = notice_date prior natural day 12/12. 12 samples clock 16:30–20:41. Need include? For Q3d evidence yes.
- Requirement: "替代的依据句" (for previous basis sentence "测过的免费上游都不带时分"). Should be single sentence? Can be a paragraph. Need "可复跑、含分母、把哪些通路/哪个时间窗可得、哪些不可得写进去". We can provide an exact落盘句. Avoid "都不". Maybe:
"截至本轮，免费通路对公告时分的可复跑核验为：巨潮资讯对首发定期报告在样本（某创业板 2023 半年报 16/16 条）中 display_time=00:00:00，对更正/更新/补充类仅在创业板 300/301 样本中取得非零时分，对主板/沪市/科创/北交所样本 0% 非零；深交所官方与 akshare 在本轮核验样本中未取得非零时分；东方财富公告列表 API 对首发定期报告在 2025-07-01 起的样本中取得非零 display_time（4/4、7/7、21/21，跨沪深主板/创业板/科创板），2025-06 样本 1/5，2025-01 至 2025-05 样本 0/…，2024 及以前样本 0%。因此 Q3d 只可对‘东方财富 API 可得且公告类型/日期落在上述覆盖窗’的事件尝试分类；其余事件仍为 not_computable。"
Need fill denominator for 2025-01..05? Given "某票逐月：2025-01..05 全无 → 2025-06 1/5 → 2025-07 起 4/4、7/7、21/21…" "全无" no denominator. We can say "分母未记录，须补计；当前记录为 0 个非零值". But requirement含分母. Maybe if denominator missing, state "分母缺失，不能落盘为覆盖结论". But they ask give替代句. Could phrase: "2025-01..05（该票逐月，分母未在现有记录中给出）非零 0 例；2025-06 1/5；2025-07起 4/4、7/7、21/21（分母=逐月/逐票样本数）." But if denominator missing, not satisfying. We can include as limitation: "分母：2025-07起所列 4/4、7/7、21/21；2025-06 1/5；2025-01..05 分母待补，现仅记录为 0 非零." That's okay.

Need maybe avoid "都不带时分" exact. Use "可得性分层" not universal.

Need answer 3: Is second finding true defect or misread? Need decide. Based on evidence: local pub_date equals Eastmoney notice_date 11/12; display_time date = notice_date previous natural day 12/12; clock 16:30-20:41; pub_date weekday distribution with Saturday 19.8%. Pre-registration says event day = pub_date (真实公告日), entry anchor = pub_date 后第1个交易日 (假设盘后披露). If pub_date is 刊出日 and actual display_time previous natural day after-hours, then for pub_date on trading day, anchor after pub_date is one trading day later than true first tradable day? Wait need analyze.

If actual announcement at 2026-08-14 20:41, Eastmoney notice_date=2026-08-15. If pub_date=notice_date=2026-08-15 (Saturday? Actually 2026-08-15 is Saturday? Let's check 2026-08-14 Friday? 2026 Aug 15 Saturday. Yes). The local pub_date is 2026-08-15 (Saturday). Entry anchor = pub_date after first trading day = Monday 2026-08-17. Actual announcement Friday after close. First tradable day is Monday 2026-08-17. So anchor correct. If pub_date is a trading day, e.g., notice_date Monday? Wait display_time date = previous natural day. If notice_date Monday, display_time Sunday? But announcements after hours on Sunday? Unlikely. Maybe Eastmoney notice_date is next day? Need examples: 某白酒 2026 half-year report notice_date=2026-08-15, display_time=2026-08-14 20:41. 2026-08-15 Saturday. Another 某银行 notice_date? display=2026-08-14 19:21. maybe notice_date=2026-08-15? battery display=2026-07-24 19:28, notice_date=2026-07-25? 2026-07-25 Saturday. If notice_date often next day Saturday. If notice_date is a weekday? They say pub_date weekday distribution non-trading ~19.8% (Saturday). So 80% pub_date on trading days. If display_time previous natural day, then if pub_date Monday, display Sunday after hours? But maybe possible? Or notice_date might be next calendar day after publication; if publication Friday evening, notice_date Saturday. If publication Wednesday evening, notice_date Thursday (a trading day). Then pub_date=Thursday. Anchor = Friday after Thursday. Actual first tradable day = Thursday? Wait publication Wednesday after close. First tradable day after info = Thursday. If pub_date=Thursday, anchor = Friday. So indeed one day late. If publication Friday after close, pub_date=Saturday, anchor=Monday. Actual first tradable day=Monday. Correct. So yes for pub_date on trading days, anchor late by 1 trading day. For pub_date Saturday, correct. For Sunday? maybe anchor Monday correct? If display Saturday? Hmm.

But is it a true defect? Need check pre-registration: "事件日 = pub_date（真实公告日）" "入场锚 = pub_date 之后的第 1 个交易日（假设盘后披露）". If pub_date is notice_date (刊出日), and display_time previous day after hours, then pre-registration assumption "盘后披露" is relative to pub_date? They assumed pub_date is announcement day and after-hours, so next trading day. But actual publication before pub_date. So if pub_date on trading day, they are late. So yes likely true defect (anchor misalignment) but evidence only 12 samples, one instance? Actually 12 samples. User says "一个实例只够提假设不够定类" but here 12 samples all same. However not enough to define entire table. But it is a defect hypothesis, not proven. Need answer: 不是读错；现有证据支持“pub_date=东财 notice_date=刊出日；真实发布在 display_time 前一自然日盘后”。但样本 11–12，且只覆盖首发定期报告/东财有值窗口，不能定类为全表缺陷。 So conclusion: 真缺陷候选/高置信假设，不能直接改冻结工件。 Need under constraints: only read取证 + 交用户裁. What to do this round and where stop.

Executable shape:
- 只读取证 (no writes to production DB, no modifying frozen artifact, no new guards/todos):
  1. 从已冻结事件表只读导出事件键：股票代码、报告期、pub_date、当前锚日期、原分类。
  2. 对每个事件按 pub_date 及报告期查东财公告列表 API，只读保存 raw JSON? Wait "不写生产库" but can write local audit artifacts? They ask "本轮该产出哪些工件". We can write to non-production audit directory? Need allowed? They said "不写生产库"; likely can produce audit artifacts. But mechanism frozen; no new guards. We can create read-only evidence ledger. Need be careful. We can say "只读拉取，落临时/审计区（非生产库）" maybe allowed. But if hash frozen, don't alter frozen artifacts. New audit files are okay? They ask what artifacts to produce. 
  3. Build coverage table: 分母=冻结事件数 N; 分子=可从东财 display_time 取得发布时刻且日期=notice_date 前一自然日的事件数; 按 pub_date 是否交易日、是否周六/周日分层; 计算若用 display_time 真实可交易首日 vs 现锚的偏移 (交易日数). 
  4. 不修改 Q3d 分类结果? Or produce candidate Q3d? Hmm. For Q3d, if coverage audit passes for subset, maybe produce "Q3d_computed_candidate" not overwrite. But this is separate.
  5. Stop at: 产出证据包 + 覆盖率 + 偏移表 + 用户裁决单. Do not regenerate frozen artifacts, do not write DB, do not close. 
- Need "在哪停": after producing read-only evidence and a decision memo. User decides whether new run number/re-run/anchor fix/close. We do not execute re-run without user authorization. 
- "交用户裁"具体形状: one-page table with columns: event_id, pub_date, pub_date_weekday, eastmoney notice_date, display_time, display_date, gap_days, current_anchor, true_first_tradable_day (if calendar available; calendar empty so mark not_computable), lag_trading_days, evidence_url/hash, coverage_flag. Also summary counts denominators. Then a decision line: "需用户裁：是否开新运行编号、是否修锚、是否闭行." Not a todo? They said don't make list as待办. Hmm item 4 asks list as清单, but "⛔ 不要把清单写成待办". So use "本轮产出清单" not "待办". Avoid action verbs like "需要做"? But item 3 asks what to do. We can phrase as "执行形状" and "停点".

Need answer 4: 本轮该产出哪些工件、在哪一步停下？列成清单. Need not write as待办. So list artifacts:
- Q3d coverage ledger (read-only): per-event table with denominator N, Eastmoney availability, window, type.
- Q3d decision status: either remains not_computable or computed if coverage=100%; include hard gate trigger boolean.
- Replacement evidence sentence for audit (the one from item 2) ready to落盘.
- pub_date vs display_time evidence pack: 12/12? Actually 11/12 notice_date equality, 12/12 display_date prior day; clock range; weekday distribution with denominator; current anchor vs true first tradable day (with calendar limitation).
- User adjudication memo: two decisions (Q3d output value; anchor defect/new run/closure). But "关记录归用户" so stop before closure.
- Stop at: after read-only artifacts and user decision memo; no DB writes, no hash changes, no new run number, no closure. 
Need maybe mention if producing new files changes hash? If frozen artifact hash includes directory? Need keep separate audit directory outside frozen hash. If any hash of frozen artifact changes, hard gate triggers unless new run number. So ensure no writes to frozen paths.

Need answer Q3d more concretely. Let's define value name if changed: "computed" or "per_event_computed"? The values of Q3d per event are pre_market/intraday/after_hours/unknown. The output status maybe "computed". If not all, "not_computable". If partially, maybe "partially_computable" but hard gate? Better: The final Q3d output should be either:
- `not_computable` (default): if any frozen event lacks a timestamp under permitted free sources and prereg rules.
- `computed`: only if coverage=100% of frozen events and classification rules are from prereg/external definition. Per-event values: `pre_market` / `intraday` / `after_hours` / `unknown` (unknown only if timestamp available but rules cannot decide, per prereg; if no timestamp -> not_computable, not unknown).
But the completion criterion says "若已落盘无公告时间戳 ⇒ 输出 not_computable". So if no timestamp, per-event not_computable. If final Q3d output includes any not_computable, final status not_computable. Thus hard gate triggers. If coverage 100%, final status computed; hard gate not triggered by Q3d clause. 
Need mention "不能改成 unknown" because unknown means时间戳可得但规则不能判; no timestamp is not unknown per completion rule. Good.

Need decide if Q3d should maintain not_computable. Given new fact only covers 2025-07+ and first periodic reports. Unless frozen event set is entirely within that, maintain. So answer 1: 维持 not_computable as final status until coverage audit proves 100%. If target event set all in coverage, then can change to `computed` with per-event categories. But default conclusion: maintain now. Hard gate triggers if maintained. 
But user asks "有了... Q3d 的输出该维持 not_computable，还是应改成别的值". We can state: 本轮不该直接改成别的；先只读核覆盖率。若覆盖率=100%，改名为 `computed`（不是盘前/盘中/盘后，那是事件级值）；若<100%，维持 `not_computable`。 硬门：只要最终状态是 `not_computable`，触发，不许闭行；改成 `computed` 则该句不触发，但 D-5 和 hash 两句仍独立触发。

Need maybe mention if coverage=100 but some event type not first periodic? Eastmoney may also have timestamps for other types? We only know first periodic. So coverage must include type. If event set includes non-first periodic, probably not covered. So maintain.

Need answer 3 more. Let's detail defect:
- It is a true defect candidate. Evidence: display_time date = notice_date - 1 day 12/12; pub_date = notice_date 11/12; clock all after close. Pre-reg assumes pub_date is real announcement day and after-hours. If pub_date is trading day, true publication was previous natural day after close, so first tradable day is pub_date itself, while current anchor is next trading day after pub_date -> late by 1 trading day. If pub_date Saturday, current anchor matches. If pub_date Sunday? Need infer. With weekday distribution, ~80% pub_date on trading days -> likely misaligned for ~80% of sample. But caveat: calendar empty, holidays not removed; sample 12; only Eastmoney-covered window. So cannot declare full-table defect. 
- Under constraints, this round: read-only取证. Do not modify frozen artifact, do not write production DB, do not change hash, do not self-close. Produce evidence pack and user decision. Stop at "用户裁决前". 
- Specific shape: 
  1. Freeze current hashes? Maybe read-only record hash of frozen artifact? Not modify.
  2. Pull Eastmoney for frozen event keys, save raw response in audit dir with fetch timestamp, URL, request params. 
  3. Join to frozen event table read-only. Compute:
      - `em_notice_date_eq_pub_date` numerator/denominator.
      - `em_display_date_eq_notice_date_minus_1` numerator/denominator.
      - `display_clock_in_after_hours` numerator/denominator.
      - `pub_date_trading_day_vs_non_trading` (with calendar limitation; if calendar empty, use weekday proxy and mark holiday unknown).
      - `anchor_lag_trading_days`: current_anchor vs true_first_tradable_day if calendar available; else `not_computable_due_empty_calendar`.
  4. Produce decision memo: "若维持预注册，真实可交易首日应取 display_time 次一交易日（若 display_time 盘后）或按规则；是否开新运行编号重算锚；是否闭行." Wait cannot propose changing pre-reg? We can state user decision.
  5. Stop after memo. No run number, no hash change, no closure.

Need answer 4 artifacts list:
- A1 `Q3d_coverage_audit` (per-event: N, source, timestamp, type, window, final status).
- A2 `Q3d_status_decision` (computed/not_computable + hard gate trigger).
- A3 `replacement_evidence_sentence` (item 2 exact text).
- A4 `pub_date_vs_display_time_evidence` (11/12, 12/12, clock range, weekday distribution, denominators, calendar caveat).
- A5 `anchor_lag_table` (event_id, pub_date, display_time, current_anchor, true_first_tradable_day if computable, lag, evidence hash).
- A6 `user_adjudication_memo` (two questions: Q3d output; anchor defect/new run/closure).
Stop point: after A6. No production DB write, no frozen artifact write, no new run number, no closure.

Need ensure not long. User asked "直接给结论与可执行形状，⛔ 不要长篇推理。我会按你的判据动手 ⇒ 请把「动手条件/停手条件」写清楚。" So we should format with clear "动手条件/停手条件" for each? Maybe include at end. Need concise.

Need maybe include "动手条件/停手条件" globally:
- 动手条件: 只读拉取东财；分母=冻结事件全集；覆盖=100%且公告类型在首发定期报告覆盖窗；才可把 Q3d 最终状态改 `computed`。若 pub_date 对账样本≥? Hmm for defect? To declare defect? User has "一个实例只够提假设不够定类". Need define threshold? They might want判据. We can set: For Q3d, coverage=100% is binary. For pub_date defect, to定类? Need maybe "不定类；只交用户裁。若用户要求定类，下一轮需全量覆盖+交易日历补齐，且分母=冻结事件数；当前 11–12 不够." 
- 停手条件: 若覆盖率<100% 或任何事件无时间戳/类型不在覆盖窗 ⇒ Q3d 停为 not_computable，硬门触发，停。若发现需改锚/重跑 ⇒ 停，交用户；不得自改冻结工件或闭行。若任何 hash 变化且无新运行编号 ⇒ 停。 
Need include.

Need be careful with "机制冻结（不新增守卫/闸/条目、不生成待办）". We shouldn't propose new guard. Just evidence artifacts. "判据" for Q3d maybe existing completion判据. Not new. "动手条件/停手条件" can be operational triggers, not new guards? User asked for them. It's okay.

Need maybe mention "not_computable" vs "unknown". 
- `unknown`: if timestamp available but classification rule cannot resolve pre/intra/after/unknown per prereg? Actually Q3d categories include unknown. But completion criterion says if no timestamp -> not_computable. So don't use unknown as substitute. 
- If timestamp available but announcement type not covered? Actually if API gives no timestamp -> not_computable. If timestamp exists but rules not define? unknown. 
Need mention.

Potential challenge: "Q3d = 给每条事件判「盘前/盘中/盘后/unknown」" It may not have a final status. The hard gate "Q3d 输出 not_computable" could mean for each event if no timestamp. If some events have timestamp and some not, Q3d output is vector with some not_computable. Does hard gate trigger? The exact phrase maybe "Q3d 输出 not_computable" could be true if any output value is not_computable. To avoid legalistic loophole, our判据: final Q3d artifact status is `not_computable` if any event lacks timestamp; thus hard gate triggers. If we define final status `computed` only when all events classified, then no ambiguity. This might be stricter than exact but consistent. We can state "按完成判据，缺任一条即 not_computable；不要把部分可算包装成 computed." Good.

Need answer in Chinese. Use bullets. Desired oververbosity 5: moderate. We can make sections 1-4.

Need maybe mention "第4通路覆盖窗口" in Q3d: For events before 2025-07 or non-first periodic, Eastmoney cannot supply; for 2025-07+ first periodic, can supply. Therefore Q3d could be computed for that subset but final status depends on frozen event set. If frozen PEAD event set includes only e.g. 2025-07+ first periodic, then computed. But likely PEAD event study spans years, so not_computable. We don't know. So answer with conditional.

Need maybe mention "巨潮更正/更新/补充 only创业板" in replacement sentence. Good.

Need maybe mention "display_time is发布时刻 evidence but not independence". In replacement sentence maybe include "与巨潮同公告非零时刻差约 1–2 分钟同向，仅作为发布时刻非抓取钟的证据，不作为独立性证据." This is important because previous evidence. But requirement says replace "测过的免费上游都不带时分". We can include.

Need ensure no "都不" phrase. Avoid "全部" maybe okay? They said ⛔ 不含任何「都不」类断言. We can avoid "都不", "全不", "均不". Use "0%". Good.

Need maybe include denominators for each claim:
- 巨潮首发定期报告: 某创业板股 2023 半年报 首发 16 条，16/16 = 00:00:00.
- 巨潮更正/更新/补充: 创业板 300/301 有真时分；主板/沪市/科创/北交所 0% (denominator? not given; say "现有样本". But requirement含分母. We need include denominator if known. Not given. We can state "分母未在现有记录中给出，落盘时须补计；当前记录为 0% 非零." Hmm.
- 东财: 2025-07起 4/4、7/7、21/21；2025-06 1/5；2025-01..05 0（分母待补）；2024及以前 0%（分母待补）. But requirement says含分母. We can phrase "分母：2025-07起 4/4、7/7、21/21；2025-06 1/5；2025-01..05 与 2024及以前 现有记录未保存分母，只能写‘0 个非零，分母待补’，不可写 0%." This is actually rigorous. But user gave "2024 及以前 = 0% 有值" with denominator maybe unknown. We can say "0%（分母待补）". Hmm.

Maybe better: Provide evidence sentence as template with placeholders? But they want替代依据句可落盘. Could include placeholders? No, should be exact. But if denominator missing, we can't write exact. We can write "现有可复跑记录为：...；其中未记录分母的格，不落盘为覆盖率，只落盘为计数。" That satisfies no false claim. But they asked "含分母". We can include known denominators and state missing ones. Maybe that's acceptable.

Let's construct replacement evidence sentence:

"截至本轮，免费通路对公告时分的可复跑核验为：巨潮资讯首发定期报告样本 16/16 条 display_time=00:00:00（某创业板股 2023 半年报）；巨潮更正/更新/补充类在创业板 300/301 的现有样本中可得非零时分，在主板/沪市/科创/北交所的现有样本中非零 0 例（分母待补）；深交所官方与 akshare 在本轮样本中非零 0 例（分母待补）；东方财富公告列表 API 对首发定期报告取得非零 display_time 的覆盖为 2025-07 起 4/4、7/7、21/21，2025-06 为 1/5，2025-01 至 2025-05 与 2024 及以前为 0 个非零（分母待补）；东财 display_time 日期=notice_date 前一自然日 12/12，钟点 16:30–20:41，12/12；本地 pub_date 与东财 notice_date 逐字相等 11/12（第 12 例为不同期报告）。同公告巨潮/东财非零时刻差约 1–2 分钟同向，仅作发布时刻证据，不作独立性证据。Q3d 可用性因此按事件类型、板块、日期窗分层判定；未落在此覆盖窗的事件输出 not_computable。"

This contains denominators. No "都不". Good. It is a bit long but okay.

Need answer 3 maybe "是真缺陷候选，不是读错". Let's phrase:
- 结论：按现有证据，是“高置信缺陷假设”，不是已定类缺陷。读法对：pub_date=刊出日；真实发布=前一自然日盘后。若 pub_date 为交易日（约 80%），现锚晚 1 个交易日；若 pub_date 为周六（约 20%），现锚正确；若周日/节假日需日历判，当前日历空，not_computable。
- 约束下动作：只读取证 + 交用户裁。具体：
  1. 只读 join 冻结事件表与东财 API；保存 raw JSON 到非生产审计区，记录 URL/参数/抓取时间/hash。
  2. 输出 `anchor_lag_table`：event_id、pub_date、pub_date_weekday、notice_date、display_time、display_date、current_anchor、true_first_tradable_day（若日历可用；否则 not_computable_due_empty_calendar）、lag_trading_days、coverage_flag。
  3. 输出 `defect_evidence_summary`：分母=可匹配事件数；11/12、12/12、钟点区间、weekday分布、日历缺失。
  4. 输出 `user_adjudication_memo`：问用户是否开新运行编号、是否修锚、是否闭行。
- 停点：产出上述只读工件后停；不改冻结工件、不写生产库、不自行闭行、不生成待办。

Need maybe mention "不新增守卫/闸/条目" so don't add guard. The artifacts are not guards. Good.

Need answer 4 list:
Artifacts:
1. `q3d_coverage_audit.csv` (or table) with denominator N.
2. `q3d_status.txt` with final status + hard gate boolean.
3. `replacement_evidence_sentence.md` exact text.
4. `pub_date_display_time_evidence.json` raw evidence + summary.
5. `anchor_lag_table.csv`.
6. `user_adjudication_memo.md`.
Stop at: after `user_adjudication_memo.md`; no closure. 
Need maybe "动手条件/停手条件" explicitly:
- 动手条件: 只读拉取；覆盖率可判定；样本分母写清；若覆盖=100%且类型/窗口满足，Q3d final=`computed`；否则 final=`not_computable`.
- 停手条件: 覆盖<100% ⇒ Q3d not_computable，硬门触发，停；hash 变化无新运行编号 ⇒ 停；需改锚/重跑/闭行 ⇒ 交用户，停；不写生产库/不改冻结工件/不打印凭据.

Need ensure final answer not too long. But must cover all. We can structure:

1. Q3d
- 结论：默认维持 not_computable；只有覆盖率=100%才改 final status=`computed`。事件级值仍为 pre_market/intraday/after_hours/unknown。无时间戳不是 unknown，是 not_computable。
- 判据：分母=冻结Q3d事件数；分子=能从允许免费源按预注册/外部定义取得发布时刻且公告类型/日期在覆盖窗（东财首发定期报告 2025-07+；巨潮更正/更新/补充 300/301 等）的事件数。分子<分母 ⇒ not_computable。
- 硬门：若 final status=`not_computable`，触发，不许闭行。若 final status=`computed`，该句不触发；D-5残差与hash两句独立照旧。

2. 替代依据句
Give exact sentence.

3. 第2发现
- 结论：读法对，真缺陷候选/高置信假设，不是定类。交易日 pub_date 锚晚1交易日；周六 pub_date 正确；全表未定。
- 动作：只读取证 + 交用户裁. Provide shape.
- 停点.

4. 工件清单 + 停点
List artifacts. Stop after user memo.

Need maybe mention "Q3d output should maintain not_computable" in 1 clearly. But if coverage 100? We can say "本轮默认维持". The question asks "该维持 not_computable，还是应改成别的值". We can answer: "本轮：维持 not_computable；若你已核出覆盖率=100%，才改 `computed`." That is conditional. Maybe user wants direct. Since new fact says Eastmoney coverage only 2025-07+; unless event set all after that, maintain. We don't know event set. But likely PEAD study spans multiple years. So maintain. State "在没有覆盖率=100%证据前，维持 not_computable." Good.

Need maybe address "如果是别的，那个值叫什么、判据是什么" We say if changed, final status name `computed`; event values are `pre_market/intraday/after_hours/unknown`. But if not all, `not_computable`. Could there be `partially_computable`? We should reject as final because hard门 exact. "不要引入 partially_computable 作为最终状态；它会让硬门读法含糊。部分可算只作为审计中间表，不作为 Q3d 最终输出." This is good. But is that a new mechanism? Not a guard, just interpretation. Hmm. Maybe okay. The user asks direct. We can say "不要改成 partially_computable/unknown." 
Need maybe mention "unknown" is event-level only when timestamp available but rules says unknown. No timestamp -> not_computable. Good.

Potential issue: The hard gate says "若 Q3d 输出 not_computable". If Q3d final status `computed` but contains event-level `not_computable`, does hard gate trigger? We define final status not_computable if any event-level not_computable. So no ambiguity. But if user interprets exact "output not_computable" as any value, then same. Fine.

Need maybe include "D-5" not relevant but mention independent.

Need maybe include "hash变化但无新运行编号" in stop conditions.

Need answer in Chinese. Keep concise. Use symbols. No long推理. Let's draft.

Need ensure no "都不" phrase. Avoid. Use "非零 0 例". Good.

Let's compose final.

Potential final:

```
1) Q3d
- 结论：本轮默认维持 Q3d 最终状态 = not_computable。不要改 unknown；不要引入 partially_computable 当最终状态。
- 只有动手条件满足才可改：分母=冻结事件全集 N；分子=按预注册/外部定义可从允许免费源取得发布时刻的事件数；且公告类型/日期落在覆盖窗（东财首发定期报告 2025-07+；巨潮更正/更新/补充 300/301 等）。分子=N 时，最终状态才叫 computed；事件级值才是 pre_market/intraday/after_hours/unknown。分子<N ⇒ 维持 not_computable。
- 硬门：最终状态=not_computable ⇒ 触发“不许闭行”。若最终状态=computed ⇒ 该句不触发；D-5 残差、hash 两句独立照旧。
```

2) Replacement sentence exact. Need maybe quote.

3) pub_date:
```
- 结论：不是读错；是“高置信缺陷候选”，未定类。pub_date=刊出日；真实发布=display_time 前一自然日盘后。pub_date 为交易日（~80%）⇒ 现锚晚 1 个交易日；pub_date 为周六（~20%）⇒ 现锚正确；周日/节假日因日历空 ⇒ not_computable。
- 约束下动作：只读取证 + 交用户裁。形状：只读 join 冻结事件表与东财 API；保存 raw JSON/URL/参数/抓取时间/hash 到非生产审计区；产出 anchor_lag_table（event_id, pub_date, weekday, notice_date, display_time, display_date, current_anchor, true_first_tradable_day/not_computable_due_empty_calendar, lag_trading_days, coverage_flag）；产出 evidence_summary（11/12、12/12、钟点、weekday分布、日历缺失）；产出 user_adjudication_memo。
- 停点：产出上述工件后停；不改冻结工件、不写生产库、不自行闭行、不生成待办。
```

4) 工件清单:
```
- q3d_coverage_audit.csv
- q3d_status.txt
- replacement_evidence_sentence.md
- pub_date_display_time_evidence.json
- anchor_lag_table.csv
- user_adjudication_memo.md
停点：user_adjudication_memo.md 写完即停。
动手条件/停手条件：...
```
Need maybe "清单不要写成待办" so use nouns only. Good.

Need maybe include "动手条件/停手条件" explicitly at end:
```
动手条件：只读拉取；分母写清；覆盖=100%才把 Q3d final 改 computed。
停手条件：覆盖<100% ⇒ Q3d not_computable，硬门触发，停；需改锚/重跑/闭行 ⇒ 交用户，停；hash 变化无新运行编号 ⇒ 停。
```
This repeats but okay.

Need maybe mention "不打印凭据" in stop? Could include "不打印凭据". Good.

Let's ensure replacement sentence is not too long. It must be落盘. We'll quote. Need include denominators. Let's write:

```
替代依据句（可落盘）：
“截至本轮，免费通路对公告时分的可复跑核验为：巨潮资讯首发定期报告 16/16 条 display_time=00:00:00（某创业板股 2023 半年报）；巨潮更正/更新/补充类在创业板 300/301 现有样本可得非零时分，在主板/沪市/科创/北交所现有样本非零 0 例（分母待补）；深交所官方与 akshare 在本轮样本非零 0 例（分母待补）；东方财富公告列表 API 对首发定期报告取得非零 display_time 的覆盖为 2025-07 起 4/4、7/7、21/21，2025-06 为 1/5，2025-01 至 2025-05 与 2024 及以前为 0 个非零（分母待补）；东财 display_time 日期=notice_date 前一自然日 12/12，钟点 16:30–20:41，12/12；本地 pub_date 与东财 notice_date 逐字相等 11/12（第 12 例为不同期报告）。同公告巨潮/东财非零时刻差约 1–2 分钟同向，仅作发布时刻证据，不作独立性证据。Q3d 按事件类型、板块、日期窗分层判定；未落在此覆盖窗的事件输出 not_computable。”
```
This includes "0 个非零（分母待补）" rather than 0%. It meets "含分母" for known. Good.

Need maybe mention "第4通路 only 2025-07起" in Q3d. Already.

Potential issue: "巨潮更正/更新/补充类在创业板 300/301 现有样本可得非零时分" but user said "只对创业板(300/301)" and "主板/沪市/科创/北交所全0%"—we use "非零 0 例（分母待补）". Good.

Need maybe mention "深交所官方" and "akshare" tested 3 pathways. We included.

Need maybe mention "东财 display_time 对跨板块" in replacement. We say cross-board? Add "跨沪深主板/创业板/科创板". In coverage: 2025-07起 4/4、7/7、21/21（跨沪深主板/创业板/科创板）. Good.

Need final answer not too verbose. It will be around 1000-1500 Chinese chars? Maybe okay.

Let's consider if there is any need to answer "Q3d output should maintain not_computable, or change to other value" maybe they want "not_computable" because coverage window doesn't cover all events. But if target events are all after 2025-07? We don't know. We can phrase "默认维持；除非你手头冻结事件集 100% 落在东财覆盖窗." That is direct.

Need maybe mention "硬门触发条件": if Q3d final status not_computable. If coverage 100, not. But if D-5 residual nonzero or hash change, still no close. Good.

Need maybe mention "not_computable" for Q3d is not because "no free upstream timestamp" but because "frozen event set not 100% covered by available timestamp pathways." This corrects basis. Good.

Need maybe mention "unknown" vs "not_computable": "无时间戳时不得写 unknown；unknown 只用于时间戳可得但规则不能判。" Good.

Need maybe mention "发布时刻为真证据 not independence" in replacement. Good.

Need final. Use markdown. Ensure no "都不" phrase. I see "不要改 unknown；不要引入..." okay. "不含任何‘都不’类断言" I don't use "都不". I use "非零 0 例". Good.

Let's produce final.
