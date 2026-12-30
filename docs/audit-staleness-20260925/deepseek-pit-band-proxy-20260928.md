# DeepSeek 咨询（2026-09-28）：**能否用「从个股自身行情反推的历史板块幅度」当 PIT 代理**

> ⚠ 提问已**抽象化**（⛔ 不含项目内部文件名/id、⛔ 不含任何凭据）。
> ⭐ 用户 2026-09-27 逐字：「有什么要**设计、裁决等（注意是等）**问题，把详细内容问 deep seek，
> 之后结合你的深度思考得到最优并处理（我授权）」
> ⚠ 带了**我自己的推荐**、**两个已作废的仪器**与**实测数**，并明确请它**直接说缺陷**。

## 我的提问

```
你是资深的**量化回测 / 数据治理**架构师。请**深度思考**，
**只给结论，不超过 1400 字**，⛔ 不展示推理过程。
⚠ **如果我给的推荐有缺陷，请直接说**；⛔ 不要顺着我。

## 背景（已抽象化）

单人维护的 A 股量化回测系统。**回测的可买性闸门**要用「当日涨跌停幅度」这个参数：
入场日开盘跳空超过该幅度 ⇒ 判定「买不进（一字涨停）」⇒ **剔除该观测**。

**问题**：这个幅度**依赖于「该股当时是不是风险警示股（ST）」** ——
- 主板 ST：**5%**；主板普通：**10%**
- 创业板/科创板：**20%**（其 ST 也 20%）；北交所：**30%**（其 ST 也 30%）

⚠ 而系统**没有历史 ST 名单**。现在的做法是：用**今天的名字**里有没有 ST 字样，
**给该股的全部历史**贴同一个标记 ⇒ ⭐ **用今天的状态回测历史**（未来信息的一种）。

## 我做的实测（⚠ 数据是本地真实行情，2016–2026，2608 个交易日）

**候选代理**：⭐ 板幅会由**【触板日恰好停在 ±L】**暴露 ⇒
用「**滚动窗口内的 max |日涨跌幅|**」读板幅（读到就按最近的常用档 5/10/20/30 **向上取整**）。

- ⭐ **校准（这是关键）**：拿**已知板幅**的样本跑同一套读数 ——
  6 只已知 10% 板 ⇒ **全部读出 10.0**（其全程 max|涨跌幅| = 9.99/10.00/10.01/10.04…）；
  6 只已知 20% 板 ⇒ **全部读出 20.0**；1 只已知 30% 板 ⇒ **读出 30.0**。
  ⇒ **13 对 0 错**。⇒ ⭐ 在**已知答案**上，这个读数几乎是精确的。
- **应用到一个 257 只的「今天是 ST」的主板样本**（滚动窗口 = 500 交易日）：
  ⭐ **读成 5% 的只有 8 只**，**读成 10% 的有 205 只**，读成 20% 的 1 只。
  ⇒ ⭐ 也就是说：**绝大多数「今天戴帽」的股，在最近两年的窗口里根本不受 5% 限制**
    （= 它们是**最近才被戴帽**的，之前是普通 10% 板股）。
- ⚠ **另一个口径**（不设窗，看全序列「有没有出现过 >5.5% 的日子」）：
  **257 只里 0 只从未出现** ⇒ 每一只都曾有非 5% 的日子。
  其中 **127 只**在**最近 60 个交易日**内还有 ⇒ ⚠ 与"最近戴帽"自洽，
  ⚠ 但这一档**可能混入「除权/送转」造成的假跳变**（已把 |涨跌幅| ≥31% 的滤掉，⚠ 未滤干净）。

⚠⚠ **两个我已经【作废】的仪器**（写出来免得你重复推荐它们）：
1. 「窗口内最大**日内振幅** (最高-最低)/最低 ∝ 板幅」 ⇒ ⛔ 作废：
   10% 板组的 60 日窗口读数中位 0.055–0.074，20% 板组 0.092–0.144 ⇒ 量级太近。
   根因：**平时能涨多少 ≠ 板有多宽**（很少真摸到板）。
2. 「触板日在 ±L 处聚集 ⇒ 数各档命中」 ⇒ ⛔ 作废：
   **每一组都是「5%」档胜出**（连已知的 20%/30% 板也是）。
   根因：`|涨跌幅| ∈ [4.5,5.5)` **没有排他性** —— 任何股票都能日涨 5%，那**不是**触板。

## 请只给结论，回答：

**(1)** ⭐ **这个代理能用吗**？⚠ 还是说「它比『用今天的状态』更坏」（例如：它把
**真实的板幅变化**平滑掉，而那种平滑**系统性地偏向一个方向**）？
⭐ **请给一条判据**（什么条件下可以用、什么条件下必须弃用）。

**(2)** ⭐ **若能用，形状是什么**？我想到的候选（⭐ 请评估，⛔ 不必限于）：
- (a) **滚动窗口**（我试的 500 交易日）⇒ ⚠ 代价：**滞后 ≈ 窗长**（一只股被戴帽后，
  窗口还要把之前的高幅度日子"滑出去"才会读成 5%）
- (b) **扩张窗口**（从上市起取 max）⇒ ⚠ 但它**单调不减** ⇒ **换不回** 5%
  ⇒ 对「曾经 10%、现在 5%」的股**永远读成 10%**
- (c) **两个窗口并行**（长窗 + 短窗），短窗覆盖长窗 ⇒ 用短窗读数
- (d) **只用它给出【下界】**，不试图读出确切档位
⚠ 我倾向 **(a)**，理由是「它至少是 PIT 安全的，且逐日变化」，而 (b) 的不可逆是硬伤。

**(3)** ⚠ **一个我拿不准的点**：读数是**向上取整**到常用档的 ⇒ 若一只股在窗口里
**从未触板**，它的 max 会**很低**（实测已知 10% 板里有读到 7.47 的）⇒ 向上取整到 10 是**对的**；
但**一只真正的 20% 板股若窗口内只涨到 11**，也会被取整到 **20** ⇒ 看起来对。
⚠ 那**反向**呢：一只 **5% 板股**窗口内只涨到 4.9 ⇒ 取整到 **5** ✓；
若它涨到 **5.05**（贴板）⇒ 也取整到 5 ✓。
⭐ **我觉得这条是安全的，但请指出我漏掉的情形。**

**(4)** 一个我**没想到**的风险（一句话）。

```

### 结论（`content`）

(1) **结论：不能当“ST/板幅判定器”，只能降级为 PIT 安全的“排除 5% 上限”证据。**  
判据：  
- **可用**：有板块代码锁定候选集（主板{5,10}，创业/科创{20}，北交所{30}）；已清洗除权、复牌、新股、低价 tick rounding；且只做单向推断——窗口内出现干净且 >5.5% 的涨跌幅 ⇒ 判“非 ST=10”。  
- **弃用**：若你要它给每只股全历史贴 5/10、不保留 `unknown`，或直接 `round_up` 成确切档位，则必须弃用。此时它比“用今天状态”更坏：它把真实板幅变化平滑成滞后状态，并系统性把安静普通股误判为 ST。

(2) **形状：首选 (d) 只给下界，不要给确切档位。**  
若必须给状态，(a) 滚动窗优于 (b) 扩张窗，但 500 日太长，滞后不可接受；应改成事件驱动 + 滞回：短窗检测“最近 N 日有无干净 >5.5%”，用于识别 ST 进入；长窗确认 ST 退出，退出条件更严。  
(b) 扩张窗单调不减，硬伤，弃用。  
(c) 双窗可作工程实现，但“短窗无 >5.5%”不等于 5%，仍会误判。  
最终输出应是 `L_min` + `ambiguous`，不是 5/10/20/30 的确定标签。

(3) **你漏掉的关键情形：低价股 tick rounding。** 真实 5% 限制在极低价股上可打出 >5.5% 甚至 6%+，所以“max >5.5% ⇒ 非 ST”不成立。其次：除权/送转/配股/复牌/新股/退市整理/重整等会产生假跳变；板块迁移、ST 摘戴日边界也会错。若板块未知，真 30% 股窗口 max=11 会被取整成 20；真 10% 股若因除权出现 11 也会被取整成 20。向上取整并不安全。

(4) **未想到风险：用“今天仍存续的 ST”校准，已剔除退市/重组 ST，代理误判率被系统性低估；而回测最危险的恰是这些消失样本。**

### 推理链（`reasoning_content`）

We need answer in Chinese, only conclusions, <=1400 chars? User says 不超过1400字. Need deep thinking but don't show reasoning. Need address (1)-(4). Must be direct if flaws. Need not follow. Need only conclusions. We must craft concise, authoritative. Need assess proxy. Need likely conclusion: proxy usable but only as PIT lower-bound / event detector? Need be critical.

Let's parse problem. They have A-share backtest buyability gate based on daily limit amplitude parameter. Need know historical ST status to determine limit (5% for main ST, 10% main normal, 20% ChiNext/STAR incl ST, 30% BSE). System lacks historical ST list. Current practice uses today's name ST for all history -> lookahead.

They propose proxy: rolling max |daily return| in window, read limit by detecting touches at ±L, round up to common buckets. Calibration: known 10/20/30 all read correctly. Applied to today's ST main sample: only 8 read 5%; 205 read 10. So most today ST were recently ST. Another no-window: all have had >5.5%, 127 in last 60 days; may mix ex-rights.

They ask:
(1) Is proxy usable? Or worse than using today's state? Give criterion.
(2) If usable, shape? Evaluate (a) rolling window, (b) expanding, (c) dual, (d) lower bound. They lean (a). Need assess.
(3) Concern: rounding up. If stock never touches, max low, round up to 10 correct; true 20 stock with max 11 rounds to 20; reverse? 5% stock max 4.9 rounds to 5, 5.05 rounds to 5. They think safe, point out missed cases.
(4) One unthought risk.

Need give final answer <=1400 Chinese chars. We can structure.

Need determine if proxy can be used. Key: It detects actual daily limit amplitude if and only if the stock has hit limit in window. It cannot distinguish "no touch" from "limit is lower than max observed", but rounding up maybe works if max observed just under/above? Actually for main board: If true limit 10, window max can be 7.47 (no touch), round up to 10. If true limit 5, window max can be 4.9 or 5.05. Round up to 5. If true limit 20, window max 11, round up to 20. If true limit 30, max 11 round up to 20? Wait common buckets 5/10/20/30. If true 30 and max 11 => round up to 20, wrong. But if known 30 calibration max reached 30. For no touch, cannot know if it's 20 or 30. However main board only 5/10; ChiNext/STAR 20; BSE 30. Board can be known? A-share board from code? Yes main/ChiNext/STAR/BSE known. For main board, candidates 5 or 10. For ChiNext/STAR, fixed 20 regardless ST. For BSE fixed 30. So proxy only needed for main board ST vs normal? Also maybe main board risk warning 5. So for main board, if max |ret| in recent window >= 5.5? Then not 5%? Wait if true 5% limit, daily return cannot exceed ~5% (with rounding to 0.01, can be 5.00, 5.05? A-share limit price rounded to cents; percentage can exceed 5% due to rounding, e.g., low price stock can have 5.05%, 5.1? Need consider. If observed max > some threshold, e.g., >5.5%, then definitely not 5% (unless ex-rights). So can rule out ST. If observed max <=5.5%, could be 5% limit or just not hit limit. To distinguish true 5 vs 10 no-touch, need look for exact ±5% touches? But their previous instrument "hits at ±L" failed due to non-exclusivity. However for main board, if true 5, any day with |ret| >5.5 impossible. So if no >5.5 in window, likely 5? But a 10% stock may not hit >5.5 in window. That gives false ST. Their applied sample read 5% only 8, so many today ST recently had >5.5. But old ST stocks with true 5 for long periods may have no >5.5? Actually if true 5, max <=5.5, so read 5. If true 10 but quiet, max could be <=5.5, misread as 5. So proxy can falsely classify normal as ST. Is that worse than using today's ST? Using today's ST assigns 5 to all history for today's ST, which for recently ST is wrong (should be 10 before). Proxy rolling: for recently ST, before ST window may still contain old high returns until they slide out; after slide out, if no >5.5, it will classify as 5 even before ST? Wait rolling window only uses past. On the day before actual ST, if last 500 days had no >5.5, it would read 5, causing false ST in pre-ST period. That's lookahead? No, it's PIT but can be wrong. It may systematically assign 5 to quiet normal stocks. For backtest buyability gate: If falsely assign 5 instead of 10, then a normal 10% stock with open gap >5% would be wrongly excluded as "can't buy". That biases. If falsely assign 10 instead of 5, then a true ST stock with open gap 6% might be considered buyable when actually not. Which error worse? Need know.

But (1) asks: can proxy be used? Or is it worse than "today's status"? Criterion. Likely: It is usable only as a conservative lower bound / to rule out ST, not to assign 5% limit. Specifically for main board, if rolling max >5.5% (with ex-rights cleaned), then limit cannot be 5, so use 10. If max <=5.5, do NOT infer ST=5; use "unknown" or default to 10? Wait if true ST 5, open gap >5 can't happen? Actually if true ST, limit is 5; if open gap >5, then can't buy. Need identify to exclude. If we default to 10 when unknown, we may include unbuyable ST gaps 5-10. If we default to 5, we may exclude buyable normal gaps 5-10. Which bias? For a buyability gate, conservative is to exclude? But backtest performance: false exclude may bias. Need decide.

They want if proxy can be used. Their calibration on known limit samples: reads exact if hit limit. But on today's ST sample, most read 10: that means most today ST were not 5 recently. So using today's ST for all history is bad. Proxy at least avoids that. But proxy has false positives for quiet 10 stocks (read 5) and false negatives? For true 5, any >5.5 impossible, so if window max >5.5, not 5; so no false negative (except if limit changed from 10 to 5 recently: rolling window still has old >5.5, reads 10, so misses true 5 until window slides. That's the lag. During lag, it assigns 10 to true 5, so false negative for ST). So two error types:
- False ST: quiet 10 read 5.
- Missed ST: recently ST but window still contains old high returns read 10.
Both PIT-safe but inaccurate. Using today's ST: for any stock labeled ST today, all history read 5. That creates false ST for pre-ST period (before actual ST) and correct for post-ST? Actually if stock is ST today, likely ST recently, but if it was ST years ago, delisted? Today's ST could have become normal then ST again. Today's label for all history is definitely wrong for normal periods. Also for a stock not ST today but was ST in past, today's label gives 10 for ST period -> false negative. So today's status is worse due to lookahead.

Proxy (a) rolling 500 is PIT but lag ~500 days. Is lag acceptable? For backtest buyability, if you misclassify limit during 2 years after ST status change, that's big. But can improve with dual windows? Let's think.

Candidate (b) expanding max: monotone nondecreasing, cannot return to 5. So if stock ever had 10, always read 10. That fails for ST periods after normal. Bad.

(c) two windows parallel (long + short), short covers long? Meaning use short window reading if it can determine? Need design. If short window max >5.5, then not 5 -> 10. If short window max <=5.5, ambiguous. Long window can prove not 5 if >5.5. But to detect ST, you need absence of >5.5 over a long enough lookback, but that's exactly ambiguous. Dual window: use short for current regime, but short may not have hit limit. If short has max 4.9, could be 5 or quiet 10. Long has max 10 from earlier, so if short <=5.5, you might infer current is 5 (because if it were 10, over short window you might see >5.5? Not necessarily). So short window as "recently no >5.5" -> likely ST. But false positives for quiet 10. Need threshold and sample size. Better: use event-based: detect actual limit touches by looking at days where |ret| is near some L AND high==low? Wait one-price limit? Actually one-word limit (一字板) means open=high=low=close at limit. For buyability gate, if open gap > limit, then cannot buy. To know limit, need actual limit. Proxy max can infer if it hit limit. But if no hit, ambiguous.

Maybe there are other data: daily high/low/open/close, volume, order? Historical ST names? Could reconstruct from announcement? But user asks evaluate proxy.

Need answer (3) missed cases. Rounding up: If true 5 and window max 5.05, rounds to 5. But what if due to ex-rights, max |return| is 8% for a 5% stock? Ex-rights can create larger adjusted return if using unadjusted prices. They filtered >=31% but not all. Ex-rights/dividend can cause >5.5 for ST, which would make proxy read 10 (false negative). Also if price rounding: low-price ST stock can have daily return >5.5? For A-shares, limit = previous close * 1.05, rounded to 0.01. For very low price e.g., 1.00 -> 1.05 = 5.0%; 1.01 -> 1.06 = 4.95%; 1.02 -> 1.07 = 4.90%; 1.05 -> 1.10 = 4.76%; for high price, rounding can cause 5.00% exactly. Can it exceed 5.5? Example prev close 0.50 -> limit 0.53? 6%? But A-share minimum price? Stocks below 1? ST can be <1. If prev close 0.99, 5% = 1.0395 -> 1.04, return 5.05%. If prev close 0.51, 5% = 0.5355 -> 0.54, return 5.88%. So low-priced ST can have daily limit return >5.5% due to tick rounding. Also if price is extremely low, >6%. So using >5.5 to rule out ST may fail for low-priced ST. Need mention. Also first day after IPO/no limit, suspension, ex-rights, restructuring, etc. Also ST limit can be 5 but if stock is on main board and price low, limit percentage can exceed 5.5. Also 10% stocks can have limit return >10% due to rounding, so calibrations? They filtered? Need mention.

(3) "I think safe" reverse: missed cases:
- Low-price tick rounding can make true 5% limit produce >5% (even >5.5), so window max >5.5 does not logically rule out 5.
- Ex-rights/dividend/split adjusted vs unadjusted can create fake >5.5.
- First day after IPO/ST removal/复牌/no limit days can create >5.5.
- True 20% stock with max 11 rounds to 20; but what about true 30% stock with max 11 rounds to 20? If board unknown or BSE? For BSE, limit 30, max 11 would round to 20, wrong. But if board known BSE, just use 30. For main board, true 10 stock with max 19? Not possible unless ex-rights. For ChiNext/STAR, 20 fixed, so no need proxy. So rounding up direction: it biases toward larger limit when max between buckets, which means less exclusion (false buyable) for true lower limit? Wait if true 5 and max 5.05, round to 5 correct. If true 5 but ex-rights max 11, round to 20 -> huge false buyable. If true 10 and max 11, round to 20? But main board 10, max 11 could be ex-rights or no-limit; if using board known main, candidate max 10, so cap at 10. But if you round to common buckets without board cap, true 10 with max 11 -> 20, wrong. Their calibration says known 10 read 10, so they must be capping by board? Need mention.

(1) Criterion: Use only if you have board (code) to restrict candidate set {5,10} for main, {20} for ChiNext/STAR, {30} BSE, and only use proxy to *rule out* 5 when a clean >5.5 (or better >5.5 after adjusting for price tick/ex-rights) occurs. Never use proxy to *confirm* 5 just because max <=5.5. For exact ST status, proxy is insufficient. So if backtest buyability gate requires exact ST, must acquire historical ST list or default policy with sensitivity analysis. If no historical ST, rolling window lower-bound can be used as PIT-safe approximation, but with known misclassification and must be validated. Is it worse than today's status? Generally not worse for avoiding lookahead, but can be worse for quiet normal stocks if it falsely assigns 5. Need compare: today's status gives future info for all history. Proxy rolling is PIT but noisy. For backtest integrity, PIT noise > lookahead? Actually lookahead can inflate performance; PIT misclassification also biases but not using future. So for causal backtest, proxy is better if you accept measurement error. But if proxy systematically assigns 5 to quiet stocks, it may bias buyability exclusions. Need say: "能用，但不能用来判定 ST；只能用来排除 5% 上限。若要直接给板幅，必须弃用。"

(2) Shape: (a) rolling window is best among given, but window length not 500. Need choose based on ST status persistence and acceptable lag. Use dual: long window for exclusion of 5 (if any >5.5 in long, then not 5), short window for current regime? Actually to detect ST onset, need short window to say "recently no >5.5" -> likely 5. But long window still has old >5.5, so if you use long to rule out, you'll miss ST. So use short window as primary for regime, long window as guard. But short window false positives. Maybe use event: if in last N days no >5.5 and no ex-rights, and price not low, infer 5. If short window has >5.5, infer 10. That is (a) with shorter window. But short window may be too short to catch a 10% stock that didn't move >5.5 recently. So need threshold based on trading days. If N=60, probability a 10% stock has no >5.5 in 60 days? Could be significant. Their data: 127 of 257 today ST had >5.5 in last 60 days. That means 130 of 257 today ST had no >5.5 in last 60 days. But many of those may already be ST? Wait "today ST" sample, last 60 days no >5.5 for 130. If they are ST now, true limit 5, so correct. But if some are recently ST, last 60 days includes ST period, so no >5.5 expected. For pre-ST, if we use 60-day window on a day before ST, it might have no >5.5, falsely infer 5. So short window can create false ST pre-ST. So no perfect.

Maybe recommend: don't infer exact limit from price alone. Use historical ST list. If impossible, use a PIT-safe *lower bound*: limit = max(candidate from board, observed_max_rounded_down? Actually observed max gives upper? Let's define: If observed max |ret| = M (clean), then true limit L >= M. So M gives a lower bound on L. But for buyability, you need L to compare open gap. If open gap G > L => cannot buy. If you only know L >= M, then if G > ? If G <= M, then G <= L, so definitely buyable (not limit). If G > M, you cannot conclude; could be >L or <=L. For conservative gate, if G > M, maybe assume cannot buy? That would over-exclude. If you use L = round_up(M), that's an upper bound? Actually round_up(M) >= M, but not necessarily >= true L? If M=4.9 true L=10, round_up=5 < true L. So it's not upper bound. If M=11 true L=10, round_up=20 > true L. So no simple.

Better: Use observed max as evidence: if M > 5.5 and clean, then L !=5. If M <=5.5, L could be 5 or 10. For main board, if you must choose, choose 5? That's conservative for buyability? If true L=10 but you use 5, you exclude open gaps 5-10. That may introduce negative bias. If choose 10, you include ST gaps 5-10. Which is worse depends. But for backtest integrity, misclassifying limit changes buyability. Need sensitivity.

Maybe answer (2): (a) is only PIT-safe shape but must be *event-based*, not "rolling max + round up to exact". Use rolling window only to produce a state: "recently observed >5.5 => not ST; else ST unknown/assume ST". Window length should be tied to minimum number of trading days to observe a 10% touch, not 500. 500 is too long, lag too high. (b) expanding unusable. (c) dual window can be used as: short window for ST onset, long window for ST exit; use hysteresis. But if you don't have exact ST, dual window is heuristic. (d) lower bound is the safest. So recommend (d) over (a). Specifically, never round up to buckets as if exact. Instead carry `L_min = max(observed_clean_max, board_floor?)` and `ambiguous` flag. For buyability: if open gap <= L_min, definitely not blocked by limit; if open gap > L_min, treat as blocked only if conservative. But if you need exact, get historical ST.

(3) Missed cases:
- Tick rounding on low-price stocks: true 5% limit can print >5.5%, so "max >5.5 => not ST" fails.
- Ex-rights/dividend/split/复牌/新股/退市整理期/重整等 no-limit or special limit days.
- Board transfer: 主板→创业板? ST removal? Code changes? 北交所? 
- ST status changes intraday? Actually ST implemented from next day? 
- 5% limit applies to ST and *ST; but some risk warning stocks may have 10%? Actually main board risk warning is 5%. But some stocks under delisting risk? Still 5? 
- 科创板/创业板 ST still 20%, so proxy not needed. But if board unknown, rounding to 20 can be wrong.

(4) One unthought risk: Using same price data to infer limit and to generate signals creates endogenous selection: you only observe max in window if stock traded/had volatility, which correlates with backtest alpha; or survivorship: today's ST sample excludes delisted ST stocks, so historical ST distribution is biased. Also no historical ST list means delisted STs absent, so proxy calibration on current names has survivorship. That's a good one. "只用今天还活着的 ST 样本推断历史，已剔除退市/重组 ST，代理的误判率被系统性低估；回测中恰恰这些段风险最大." That's one sentence. Good.

Need final <=1400 Chinese chars. We need include all. Let's draft concise.

Need be careful with "只给结论，不超过1400字" We should not show reasoning. We can present bullet conclusions. Need maybe 1000-1300 Chinese characters.

Let's craft:

(1) 结论：不能作为"ST判定器"用；只能作为PIT安全的"排除5%上限"证据。若必须直接输出5/10档位，必须弃用，改用历史ST名单/公告。判据：当且仅当(a)有板块代码锁定候选集：主板{5,10}，创业/科创{20}，北交所{30}；(b)已清洗除权、复牌、新股、低价tick rounding；(c)仅当窗口内出现干净且>5.5%的涨跌幅时，才判"非ST=10"；窗口内无>5.5%只能标"未知/可能ST"，不能判5。满足此三条可用；若你要用它给每只股全历史贴5/10，且不保留unknown，则比今天ST更坏：它把真实板幅变化平滑成滞后状态，并系统性把安静普通股误判为ST。

(2) 形状：推荐(d)下界，不是(a)精确档位。若必须给状态，(a)滚动窗优于(b)扩张和(c)双窗裸用，但500日太长，滞后不可接受；应改为事件驱动+hysteresis：短窗只看"最近N日有无干净>5.5%"，用于检测ST进入；长窗用于确认ST退出，退出条件更严。窗口长度按该股流动性和价格档定，不能用统一500。 (b) 扩张窗硬伤，弃用。 (c) 双窗可作工程实现，但短窗无>5.5%不等于5%，仍会误判。最终：不要round_up到确切L；输出L_min和ambiguous。

(3) 漏掉情形：低价股tick rounding，真实5%可打出5.5%以上甚至6%+，所以"max>5.5⇒非ST"不成立。除权/送转/配股/复牌/新股/退市整理/重整等可产生假跳变。板块迁移/代码变更/ST摘戴日边界也会错。若板块未知，真30%股窗口max=11会被取整成20。真10%股若因除权出现11也会被取整成20。这些都会反向破坏"向上取整安全"。

(4) 未想到风险：用"今天仍存续的ST"样本校准，已剔除退市/重组ST，代理误判率被低估，而回测最危险的恰是这些消失样本。

Need maybe mention "如果回测可买性闸门只关心是否买不进：对G>L_min保守剔除，并做敏感性." But word limit.

Let's ensure <=1400 Chinese chars. Count roughly. My draft ~850 chars? Good. Need maybe more precise.

Let's refine (1) criterion. "什么条件下可以用、什么条件下必须弃用." We'll state.

Potential issue: They ask "这个代理能用吗？还是说它比用今天的状态更坏（例如：它把真实的板幅变化平滑掉，而那种平滑系统性地偏向一个方向）？" My answer: Not worse if used as PIT evidence; worse if used to assign exact ST. But need direct. "能用，但只能降级用." Good.

(2) evaluate candidates. They lean (a). I should say (a) is acceptable only as heuristic, but (d) is safer. If forced to choose exact shape, (a) with shorter window and hysteresis. (b) bad. (c) can improve but not solve. (d) best. Need mention "短窗覆盖长窗" is not logically valid because no-touch ambiguity.

(3) They think safe. I need point out missed. Good.

(4) one risk. Survivorship. Good.

Need final only conclusions. No reasoning. We can format.

Let's final in Chinese. Ensure no more than 1400 characters. We can use bullets. Need perhaps count. I'll write around 1100 Chinese chars.

Let's produce final.
