# 分片报告：recon-feishu

> 队：session-36378bd5
> 描述：飞书简报连锁排查
> 分身文件：`agent-arecon-feishu-e2b21e7e0d6807e6.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

排查完成。报告：`C:/Users/<USER>\finagent\docs\_recon\recon-feishu-chain.md`（唯一写入的文件）

**权威工件已找到**（不是日志）：`daily_briefings` id=441, date=2026-09-23, model=`evening_deepseek-v4-flash`, `generated_at=17:17:54`。
**「已修」检查**：4 个相关文件 `git log` 无近期修复 ⇒ 8 条均未修，无一项需跳过。

## 逐条根因（全部现测复算）

1. **两个统计** = 两条代码路径、两个宇宙。头部 `orchestrator.py:2375-2386` 走全市场 `daily_breadth`；喂 LLM 那行 `orchestrator.py:2799` 走 `CORE_SNAPSHOT_SYMBOLS`(31 只蓝筹) 却**仍标"今日市场"**。实测 31 只 avg=**-0.2390**/up=**10**，与简报 `-0.24%/10-31` 逐字吻合。同文件 `2371-2374` 注释写明 09-07 已修这个错——**只修了头部，没修 LLM 段**。

2. **STRONG_BULL 根因不在阈值**。`regime.py:271-306` 的 `_compute_trend_score` 在 `n<120` 时静默跳过 MA120 项；`_stage_analyze`(`orchestrator.py:765`) 用 120 **日历**日 = **86 交易日** < 120 ⇒ 少扣 -0.3×权重2.0 = **+0.6**。实测：`120cal→STRONG_BULL 2.650` / `全历史→WEAK_BULL 2.050`。阈值 2.5 从未变更。且 `market_state_daily` 同日 **17:15:53 落库 WEAK_BULL**，17:17:33 ANALYZE 算 STRONG_BULL——同系统同日两个标签。答"什么输入下为假" = **任何窗口 ≥120 行的调用方**。

3. **7071 分母：你的假设方向错了**。实测 7072 = **5222 股票 + 1850 公募基金**(ETF/LOF/货币/分级)，**0 北交所、0 指数、0 退市**。膨胀 100% 来自基金（26.2%）。

4. **微盘vs中位**：后 20% 流通市值中位（仅股票，基金无 `float_shares` 被排除）**减** 全样本中位（含基金）⇒ 两个操作数口径不同。实测 `+0.0150→"+0.02%"`；纯股票口径 `+0.0850→"+0.09%"`。

5. **涨停51/跌停19**：口径一致，**非缺陷**。实测近似算出的 51 只与 `limitup_pool_daily` **集合完全相同**（对称差为空）。

6. **归因两区间**：**设计如此，不是 bug**。`attribution.py:56-59` `start_date=MIN(executed_at)` 逐账户。实测首笔 07-28/07-31；000300 复算 -1.1433%/-1.5457% 与简报 -1.14%/-1.55% 吻合。**这条别修**。

7. **推荐与成交脱节：你的框架把两条链当成一条**。链A(daemon)=`pre_gate_signals` 411 条全 SELL/0 BUY，BUY 候选在**入库前**被 `chase_tail_filter` 杀光(`trading_daemon.py:3260`)，加空仓 ⇒ 0 成交是结构性必然。链B(那 2 笔 BUY)=orchestrator 策略师，落在 `llm_call_log` 且 `executed_json=NULL`，只由 ACT 消费而 ACT 被"非交易时段"摘除(`orchestrator.py:397-405`，日志有原文)。⇒ 不是"某步丢了"，是**推荐与执行之间没有连线**；盯 `pre_gate_signals` 找那 2 笔 BUY **永远找不到**。

8. **✅ BUY 确认是自我表扬**。`orchestrator.py:2258-2273` `actual_change` = 同日快照涨跌幅，`briefing.py:335-341` 判 ✅ 也不与成交表 join。实测 000002=+2.89、600585=+1.05 与简报吻合；两者 **fill=0 却都拿 ✅**。且 `filled_orders` 当天已算出来(`orchestrator.py:1902-1917`)却只喂 reflector——**数据在手线没接**。同文件 1939-1943 注释记录了同一陷阱在 `compute_signal_accuracy` 上被修过（又一个半个修复）。

**✚ 补一条你没问的**：`情绪: neutral` **是接线缺陷不是判断**。`orchestrator.py:806` 调 `compute_sentiment_from_db` 三个 repo 一个都没传 ⇒ 5 分量全 0.0 ⇒ 结构上恒 `neutral/confidence 0.0`。它与 STRONG_BULL 并排在同一行，**两个都是坏值却看起来像一个判断**。

## 未核（8 条，报告内详列）
含 7071vs7072 那 1 行来源、跌停无独立对照表、`index_daily.volume` 量纲断裂只测了 000001 未扫全表、市场快照误标未做全仓普查、`_is_trading_time()` 函数体未读。

## 我认为你判断有错的地方
①#3 方向（是基金，不是指数/退市/北交所）②#7 框架（两条链不是一条）③#6 是设计不是 bug ④#2 别只看阈值 ⑤补：情绪 neutral 恒真。
