# 飞书每日简报 — 数据连锁排查（只读侦察）

普查日：2026-09-24  | 被查对象：`daily_briefings` id=441（date=2026-09-23, model=`evening_deepseek-v4-flash`,
`generated_at=2026-09-23 17:17:54.570573`）—— 即用户贴来的那一份。

**权威工件已找到**（用户贴的是它的渲染版，非日志）：

```
SELECT id,date,market_summary,llm_model,generated_at
  FROM daily_briefings WHERE date='2026-09-23'
```
→ id 439 = morning(09:25:08) / 440 = midday(11:35:08) / **441 = evening(17:17:54)**。

**「已修」检查**（动手前先核）：`git log --oneline -4 -- <file>` 对
`src/agent/orchestrator.py` / `src/analysis/market_breadth.py` / `src/analysis/regime.py` /
`src/analysis/attribution.py` —— 四者最近改动只有 `335d409`、`5acaac1`、基线 `4686b76`。
⇒ **本报告 8 条均非「已修」**，无一项需要跳过。

---

## 判因（一句话版）

| # | 矛盾 | 一句根因 |
|---|------|---------|
| 1 | 均涨-0.41%(2118/7071) vs 均涨-0.24%(10/31) | **两条代码路径、两个宇宙**：头部走全市场 `daily_breadth`，喂给 LLM 的那行走 `CORE_SNAPSHOT_SYMBOLS`(31 只蓝筹) 却**仍标"今日市场"**。09-07 修了一半 |
| 2 | STRONG_BULL 与广度矛盾 | `regime.py` 的 **MA120 项在 n<120 时被静默跳过**，而 `_stage_analyze` 用 `target_date-120 日历日`=**86 个交易日** ⇒ trend +0.3×权重2.0=**+0.6**，把 2.050(WEAK_BULL) 抬成 **2.650(STRONG_BULL)**。判据全是调用方的窗口函数，不是市场 |
| 3 | 7071 这个分母 | 7072 行 = **5222 只股票 + 1850 只公募基金(ETF/LOF/货币/分级)**。**0 个北交所、0 个指数、0 个退市**。膨胀全来自基金（26.2%） |
| 4 | 微盘vs中位+0.02% | 后 20% 流通市值中位(仅股票，基金无 float_shares 被排除) **减** 全市场中位(含基金) ⇒ **两个操作数口径不同**；纯股票口径应是 +0.09% |
| 5 | 涨停51/跌停19 | **口径一致，非缺陷**：`_limit_thresholds` 近似算出的 51 只与 `limitup_pool_daily` **集合完全相同**（对称差为空） |
| 6 | 归因两区间不同 | **设计如此，不是 bug**：`start_date = MIN(executed_at)` 逐账户取首笔成交日（07-28 / 07-31）。基准实测复算吻合 |
| 7 | 推荐与成交脱节 | **两条互不相通的链**：执行方(daemon)当天 BUY 在入库前被 `chase_tail_filter` 杀光(411 条全是 SELL)；那 2 笔 BUY 是 orchestrator 策略师的产物，只由 ACT 阶段消费，而 **ACT 被"非交易时段"自动摘除** ⇒ 从未过闸、从未执行 |
| 8 | ✅ BUY 万科A「实际+2.89%」 | `actual_change` = **同一日快照的当日涨跌幅**，**不与成交表 join**。✅ 只表示"该股当天涨了"。两笔从未成交的 BUY **都拿了✅** ⇒ 简报确实在自我表扬 |
| ✚ | `情绪: neutral`（用户未问，但同源） | **接线缺陷，不是判断**：`compute_sentiment_from_db(target_date=...)` **三个 repo 一个都没传** ⇒ 5 个分量全 0.0 ⇒ 结构上恒为 `neutral/0.0/confidence 0.0` |

---

## 逐条证据

### #1 两个市场统计 ✅ 已复算（100% 吻合）

| | 头部那行 | LLM 那行 |
|---|---|---|
| 代码 | `src/agent/orchestrator.py:2375-2386` | `src/agent/orchestrator.py:2797-2800` |
| 函数 | `_stage_brief` 内联（`market_summary`） | `_generate_post_decision_analysis` |
| 数据源 | `analysis["daily_breadth"]` = 全市场 `stock_daily` | `context["market_snapshot"]["stocks"]` |
| 宇宙 | `stock_daily` 当日全部 7072 行 | `CORE_SNAPSHOT_SYMBOLS`（`orchestrator.py:127-132`，**31 个**蓝筹代码） |
| 标签 | `今日市场:` | **`今日市场:`（同一个词，不同宇宙）** |

复算（`python -c` 直连 `mode=ro`）：

```
n CORE_SNAPSHOT_SYMBOLS = 31
rows 31  avg -0.2390  up 10          # ⇒ -0.24% / 10/31 ✅ 与简报逐字吻合
```

31 只 = `000001 平安银行, 600519 贵州茅台, 000858 五粮液, 300750 宁德时代, 601318 中国平安,
600036 招商银行, 000333 美的, 002415 海康, 601012 隆基, 600809 山西汾酒, 000651 格力,
603259, 300059, 688981, 601166, 000002 万科A, 600276, 601888, 002594, 300015, 000568,
600887, 002475, 300124, 600030, 000063, 601398, 600900, 000725, 601857, 600585 海螺水泥`

**根因是一条「改了一半」的修复**：同文件 `orchestrator.py:2370-2374` 的注释白纸黑字写着
「必须用 stock_daily 全市场，不能用 31 只核心自选股……09-07 实锤：旧代码用 market_snapshot.stocks
算，报『今日市场均涨 -0.52%』」——即 **09-07 的修复只作用在头部那一行，`_generate_post_decision_analysis`
里那段一模一样的旧代码原封不动**。这就是「半个修复把看得见的噪声换成了看不见的污染」：
头部对了，**LLM 段仍是错的，而且读者更容易信 LLM 段**（它写得像分析）。

对照：`_build_thinking_prompt`(`orchestrator.py:2678`) 把它标成 `实时行情 (31只)`、
`_build_light_prompt`(`orchestrator.py:2761`) 标成 `异动` —— 这两处**诚实**。
⇒ 误标**精确地只在 `orchestrator.py:2799` 一行**，不是散落的风格问题。

### #2 STRONG_BULL ✅ 已复算（两条路径都复现）

判据在 `src/analysis/regime.py:439`：`if total_score > t_sb:` → `STRONG_BULL`，`t_sb=2.5`。

我把 `_stage_analyze` 的**真实窗口**照搬（`orchestrator.py:765`：
`start = target_date - timedelta(days=120)`，即 **日历日**）复算：

```
window 2026-05-26 -> 2026-09-23 rows 86
exact_0.2996 -> STRONG_BULL score 2.650
   {'trend_strength': 1.4, 'breadth_score': -0.05, 'daily_breadth_score': -0.401,
    'volume_score': -0.999, 'volatility_score': 1.0, 'northbound_score': 0.0}
```

2.8 - 0.05 - 0.601 - 0.4995 + 1.0 = **2.6495 > 2.5** ⇒ STRONG_BULL。**与简报吻合**。

**决定性的是 trend 项**。`_compute_trend_score`（`regime.py:271-306`）：

```python
ma120 = np.mean(close[-120:]) if n >= 120 else current
...
if not np.isnan(ma120) and n >= 120:        # ← n<120 时整项静默跳过
    score += 0.3 if current > ma120 else -0.3
```

实测两条窗口的 MA：

```
full_history  n=8732  cur=3936.52  ma20=3930.96  ma60=3916.30  ma120=3998.35 | n>=120? True
   cur>ma20 True  cur>ma60 True  cur>ma120 False   ← ma120 项 = -0.3，会被算进去
120cal_window n=86    cur=3936.52  ma20=3930.96  ma60=3916.30  ma120=3936.52 | n>=120? False
   ← 整项被跳过 = 0.0
```

同一函数、同一天、只差调用方窗口：

```
full_history -> WEAK_BULL score 2.050   (trend 1.1)
120cal_window -> STRONG_BULL score 2.650 (trend 1.4)
```

**⇒ `STRONG_BULL` 的判据是「调用方传多长的窗口」，不是市场。**
**「它在什么输入下会为假？」的答案：任何窗口含 ≥120 行的调用方。** 当前 120 日历日 ≈ 86 交易日
**永远 < 120** ⇒ MA120 惩罚**永远被跳过**，趋势分恒被高估 0.3×2.0=0.6。

**而且系统当天自己就打了自己的脸**（同一件事的独立通路）：

```
SELECT trade_date,market_trend,... FROM minute_bars.db market_state_daily WHERE trade_date='2026-09-23'
('2026-09-23', 3936.5199, 3930.9628299999995, 'WEAK_BULL', 0.29953330504879083, 51, 19, 22401.62…)
```

`logs` 日志：
```
2026-09-23 17:15:53 [info] market_state_daily 落库  date=2026-09-23 limit_down=19 limit_up=51 regime=WEAK_BULL up_ratio=0.3
2026-09-23 17:17:32 [info] Agent daily cycle starting  date=2026-09-23 stages=['observe','analyze','think','decide','reflect','brief']
2026-09-23 17:17:33 [info] Stage: ANALYZE
2026-09-23 17:17:54 [info] Briefing saved  date=2026-09-23 type=evening
```

**17:15:53 落库 WEAK_BULL，17:17:33 的 ANALYZE 算出 STRONG_BULL，17:17:54 写进简报。相差 2 分钟。**
差别不在市场，只在 `write_market_state`（`market_breadth.py:200-211`）用
`WHERE date<=?`（**全历史**）而 `_stage_analyze` 用 120 日历日。

⚠ 附带：`volume_score = -0.999`（被 clamp 在下界）。`index_daily` 的 `volume` 列
**同一列里混了两套量纲**：`2026-08-19~08-28` 与 `2026-09-04` 是 `~4.6e10`，
`2026-08-31~09-03`、`2026-09-07~09-23` 是 `~4.6e6`（差 1e4）。⇒ `vol[-20:].mean()=7.83e9`
对 `vol[-5:].mean()=4.34e6` ⇒ ratio 0.00055 ⇒ **volume 项被永久钉在 -1.0**，白扣 0.4995。
它今天的方向是**把分数往下拉**（推向 WEAK_BULL），所以不是它造的 STRONG_BULL —— 但它是
「让 2.650 只比 2.5 高 0.15」的共犯：**这条标签坐在刀刃上**。同一列里 09-04 一行是旧写入者
迟到的回填，落在近 20 日内就把整项钉死（单点污染）。

### #3 7071 ✅ 已实测（推翻「指数/退市/北交所」假设）

```
date='2026-09-23' AND close>0 AND change_pct IS NOT NULL → 7072 行, avg -0.4073, up 2119
  fund/etf rows 1850   stock rows 5222
  BSE rows: 0                      ← 北交所 0 行
  前缀分布: 60=1702 00=1494 30=1408 15=740 68=618 51=446 56=261 16=175 58=149 52=53 53=14 55=12
```

1850 只基金抽样（`stocks.name`）：`510050 上证50ETF, 510300 沪深300ETF, 510500 中证500ETF,
510310 沪深300ETF易方达, 510330 沪深300ETF华夏, 510880 红利ETF, 159001 易方达保证金货币A,
159003 招商快线, 159005 添富快钱, 159905 深红利, 159937 黄金9999, 160119 南方500, 160125 南方香港,
160140 美国REIT …`
名称含 ETF/LOF/基金 = 1548，其余 302 是货币基金/分级/带简称的 LOF，**抽样无一只股票**。

⇒ **7071/7072 = 5222 股票 + 1850 公募基金**（基金占 **26.2%**）。
`market_breadth.py:89-96` 的 SQL 是 `FROM stock_daily`，**没有任何证券类型过滤**，
而同一函数的 docstring（`market_breadth.py:1-17`）自称算的是「**个股**」涨跌幅 → 自我声明与实现不符。

⚠ 7071 vs 7072 差 1 行（简报 2118 只上涨 vs 实测 2119）：17:17 的快照比现在少 1 行上涨股。
**差 1 行的具体来源未核**（无法回放 17:17 那一刻的表状态）。

### #4 微盘vs中位 ✅ 已实测

`market_breadth.py:126-134`：

```
mv_rows = [(r[5]*r[3], r[4]) for r in rows if r[3] and r[3] > 0 and r[5]]   # float_shares 有值
mv_rows.sort(...); k = len(mv_rows)//5
micro_median = median(mv_rows[:k] 的涨幅)
microcap_vs_all = micro_median - median          # ← median 是「全 rows」的中位
```

复算：

```
mv_rows 5222  (= 股票数；基金无 float_shares 被排除)
microcap_median -0.5550   all_median(含基金) -0.5700   ⇒ +0.0150 → "+0.02%"  ✅ 与简报吻合
纯股票中位                        -0.6400            ⇒ +0.0850 → "+0.09%"
```

⇒ **口径**：`后 20% 流通市值个股的中位涨跌` **减** `全样本(股票+基金)的中位涨跌`。
**两个操作数来自不同宇宙** ⇒ 这个差值里混着「基金少了 -0.07pp」的污染。
量级 ~0.07pp：今天方向上不改变结论，但**读数被污染且看不出来**（这是「半个修复」的另一副面孔：
`mv_rows` 已经天然排除了基金，`median` 没有）。

### #5 涨停51/跌停19 ✅ 已实测 —— **口径一致，非缺陷**

`market_breadth.py:42-55` 的 `_limit_thresholds(code, is_st)` 是**板位-0.5% 的近似**：

```python
if is_st:                     return 4.5, -4.5
if code[:2] in ("30","68"):   return 19.5, -19.5
if code[:1] in ("8","4"):     return 29.5, -29.5
return 9.5, -9.5
```

我用它重算的涨停集与独立表逐元素对比：

```
market_breadth 涨停集=51  limitup_pool_daily=51  交=51
仅在 mine=[]   仅在 pool=[]                          ← 对称差为空
```

⇒ 51 只**完全相同**（不只是计数巧合），`limitup_pool_daily`/`limitup_pool_ths` 当日也都=51。
**这条不用修。** 跌停 19 无独立表可对（`limitup_*` 系列只记涨停）⇒ 见「未核」。

### #6 收益归因两个区间 ✅ 已实测 —— **设计如此，不是 bug**

`src/analysis/attribution.py:56-59`：

```python
trade_range = conn.execute("SELECT MIN(substr(executed_at,1,10)) FROM sim_trades WHERE portfolio_id=?", (pf_id,))
start_date = trade_range[0]
end_date = conn.execute("SELECT MAX(date) FROM index_daily WHERE code='000300' AND close>0").fetchone()[0]
```

⇒ **`start_date` 逐账户取「该账户首笔成交日」**，所以两个账户区间必然不同。实测：

```
sim_trades 首/末笔:  portfolio_id=1 → 2026-07-28 / 2026-09-04 (138 笔)
                     portfolio_id=2 → 2026-07-31 / 2026-09-14 (204 笔)
000300 复算:  07-28→09-23 = -1.1433%   → 简报 -1.14% ✅
              07-31→09-23 = -1.5457%   → 简报 -1.55% ✅
账户:  main_paper   (46651.96-50000)/50000 = -6.696% → -6.70% ✅
       portfolio_2  (509954.59-500000)/500000 = +1.991% → +1.99% ✅
```

⇒ **两个区间不同是正确行为**（各自建仓日），且期间基准差异由窗口决定，不是错算。
⚠ 残留口径微差（未量化）：分母用 `initial_capital`（开户资金），窗口却从首笔成交日起 ——
若开户日早于首笔成交日，账户收益窗口比基准窗口**宽**（多出的天数里是现金，收益≈0，
方向上是把超额算得略保守）。差几天没量。

### #7 推荐与成交脱节 ✅ 已实测 —— **是两条链，不是一个断点**

**链 A（真正的执行方 = TradingDaemon，main_paper）**

```
pre_gate_signals WHERE date='2026-09-23'  GROUP BY portfolio,signal_type:
('main_paper','SELL',232)  ('portfolio_2','SELL',179)          # BUY = 0
gate_rejections WHERE date='2026-09-23':
factor_graveyard reject portfolio_2 168 / main_paper 111
t1_no_position   reject portfolio_2  25 / main_paper  19
chase_tail_filter reject portfolio_2 18 / main_paper  14
ST               reject portfolio_2   1
sim_trades WHERE executed_at>='2026-09-15'  → (空)
sim_positions WHERE total_qty>0             → (空)
```

⇒ BUY 候选在 **入库之前** 就被 `chase_tail_filter` 丢掉了（`trading_daemon.py:3260-3286`
自述：「本处运行在 `_scan_signals` 内、**早于** `_execute_trading_cycle` 的 `_persist_pre_gate_signals`
⇒ 它们**从未进入** `pre_gate_signals`」）。加上账户 411 条全是 SELL 而**当前空仓**
（无仓可卖）⇒ **0 成交是结构性必然**，不是"推荐没被执行"。

参照：`pre_gate_signals` 有 BUY 的日子确实存在（08-27 BUY=335、09-01=82、09-03=20），
但 09-10 起 BUY 基本消失（仅 09-17 有 1 只）⇒ 09-23 的 0 不是"字段从来没写过"。

**链 B（那 2 笔 BUY = orchestrator 策略师，与链 A 不相通）**

```
llm_call_log WHERE date='2026-09-23':
  account=portfolio_2  llm_tier=full  created_at=2026-09-23 17:17:57  executed_json = None
  recs: [{"symbol":"000002","direction":"BUY","confidence":0.6927,
          "reason":"强势上涨+2.9%，趋势跟踪","strategy_name":"momentum","combined_score":1.299},
         {"symbol":"600585","direction":"BUY","confidence":0.5700,
          "reason":"强势上涨+1.1%，趋势跟踪","strategy_name":"momentum","combined_score":1.069}]
```

`_persist_llm_call_log` 的 docstring（`orchestrator.py:473`）自述：「`recommendations_json`:
最终决策(**规则打分**, LLM 仅顾问文本)」「`executed_json`: `_stage_act` 执行结果
(**盘后自动调度跳过 act 时为 NULL**)」—— **`executed_json=None` 就是"ACT 没跑"的落库证据**。

而 ACT 为什么没跑，在同一份日志里：

```
2026-09-23 17:17:32 [info] 非交易时段: skipping ACT stage
```

对应 `orchestrator.py:397-405`：

```python
all_stages = ["observe","analyze","think","decide","act","reflect","brief"]
if not _is_trading_time() and "act" in stages:
    stages.remove("act")
    logger.info("非交易时段: skipping ACT stage")
```

⇒ **链 B 的 2 笔 BUY 只由 `_stage_act`（`orchestrator.py:1533+`）消费，而盘后 ACT 被摘除
⇒ 它们从未过任何闸门、从未进入执行**。

**「在哪一步丢的？」的答案（分链）**：
- 链 A（daemon）：丢在 **`chase_tail_filter`**（入库前，`trading_daemon.py:3260`），
  存活下来的 411 条全是 SELL，而空仓 ⇒ 无事可做。
- 链 B（orchestrator 策略师）：丢在 **ACT 阶段入口**（`orchestrator.py:400`，非交易时段自动摘除）。

**简报那句「推荐与成交完全脱节」把两条链当成了一条。** 真正的脱节是：
**策略师的推荐 → 执行 之间根本没有连线**（推荐只写 `llm_call_log`，执行只读 `pre_gate_signals`）。

### #8 ✅ BUY 是「事后回看」✅ 已实测 —— **是的，简报在自我表扬**

生成链：

1. `orchestrator.py:2258-2273` —— `signals_with_outcome`：
   ```python
   for rec in recs[:8]:
       chg = 0
       for s in snapshot.get("stocks", []):
           if s.get("code") == sym:
               chg = s.get("change_pct", 0); break
       signals_with_outcome.append({**rec, "actual_change": chg, ...})
   ```
   ⇒ `actual_change` = **同一日 `market_snapshot` 的当日涨跌幅**，**不与 `sim_trades` join**。
2. `briefing.py:335-341` —— ✅ 判据：
   ```python
   chg = s.get("actual_change", 0)
   f"- {'✅' if chg * (1 if direction == 'BUY' else -1) > 0 else '❌'} ... (置信度{conf:.0%}, 实际{chg:+.2f}%)\n"
   ```

复算：

```
stock_daily 000002 2026-09-23 → ('2026-09-23', 3.92, 2.89)   → 简报「实际+2.89%」✅
stock_daily 600585 2026-09-23 → ('2026-09-23', 17.3, 1.05)   → 简报「实际+1.05%」✅
```

⇒ ✅ 的语义是「**这只票当天涨了**」，**不是**「买到了/赚到了」。
两笔 BUY 当天 **fill = 0**（`sim_trades` 无 09-23 行；`executed_json=None`），
**却都拿了 ✅** ⇒ **确认：简报在自我表扬两个当天根本没成交的信号。**

⚠ 而且这个陷阱**已经在同一文件里被修过一次、只修了一处**。
`orchestrator.py:1939-1943` 的注释：「08-27 修: 旧实现用 `compute_signal_accuracy(signals=当日推荐,
outcomes=actual_changes)` —— `actual_changes` 取自生成这批信号的**同一个**当日快照,
判 'BUY and actual>0' **对动量信号恒真** → 100% 是构造出来的」。
那次修复改的是 `compute_signal_accuracy`；**`signals_with_outcome` 走了同一条路子，没被改**。
⇒ 又一次「同一类缺陷只改了一处」。而且 `filled_orders` 集合**当天已经算出来了**
（`orchestrator.py:1902-1917`，从 `SimTrade` 查当日成交的 `(symbol, direction)`），
**却只喂给 `reflect_daily`，没喂给 `signals_with_outcome`** —— 数据就在手里，线没接。

### ✚ `情绪: neutral` 是接线缺陷（用户未问，同源，建议一起修）

`orchestrator.py:805-806`：

```python
from src.analysis.sentiment import compute_sentiment_from_db
sentiment = compute_sentiment_from_db(target_date=target_date)     # ← 三个 repo 一个都没传
```

`sentiment.py:102-169` 的三个块全靠 repo 保护：

```python
if news_repo:        ... news_score      # 跳过
if northbound_repo:  ... nb_net, nb_trend # 跳过
if margin_repo:      ... margin_change   # 跳过
```

⇒ `compute_composite_sentiment(0, 0, 0, 0)`。实测：

```
{"composite_score": 0.0, "label": "neutral", "confidence": 0.0,
 "components": {"news":0.0,"northbound":0.0,"northbound_trend":0.0,"margin":0.0,"price_volume":0.0}}
```

对照（证明该函数本来能返回别的）：

```
(0,0,0,0)                      -> neutral  0.0   0.0
(0.5, 1e9, 2e9, 1e9)           -> bullish  0.55  0.9
(-0.5, -1e9, -2e9, -1e9)       -> bearish -0.55  0.9
```

且 `compute_sentiment_from_db` 全仓**只有这一个调用方**（`grep -rn compute_sentiment_from_db src/ scripts/`
→ 3 处命中，其中 2 处是定义/import）⇒ **简报的「情绪」结构上恒为 `neutral`**，
与 `STRONG_BULL` 并排呈现时读者会以为是「牛市但情绪中性」的判断 —— 其实是**没接线**。

---

## 未核清单（没查透，⛔ 不是结论）

1. **7071 vs 7072 的那 1 行**：只知差 1 只上涨股。17:17 那一刻 `stock_daily` 的表状态无法回放
   ⇒ 无法判定是「迟到插入」还是「当时的筛选口径多排除 1 行」。量级 1 行，方向未知。
2. **跌停 19 的独立复核**：`limitup_*` 系列表只记涨停，无跌停对照表 ⇒ 只知它出自
   `market_breadth.py:112-120` 同一函数，**没做独立集合级核对**（涨停做了，跌停做不了）。
3. **链 A 里 BUY 候选的完整去向**：我只知道 0 个 BUY 进入 `pre_gate_signals`，
   且 `chase_tail_filter` 拒了 32 个。**"其余 BUY 候选死在更上游（还是本来就没生成）"没查**
   —— 那需要进 `_scan_signals` 内部插桩（只读做不到）。
4. **`_is_trading_time()` 的实现**：我只读了日志那行 + `orchestrator.py:397-405` 的调用点，
   **没读函数体**，也没确认 17:17 判定为"非交易时段"的边界条件（周六/节假日分支等）。
5. **`index_daily.volume` 量纲断裂的成因与范围**：只测了 `000001`，只看到"同列两套量纲 +
   09-04 一行异质"。**没扫其它指数/全表**，也没定位是哪个写入者写的哪一套。
6. **账户收益 vs 基准的窗口宽度差**：`init_capital` 起始日与首笔成交日之间的天数差**没量**
   ⇒ 上面"口径微差"只给了方向，没给大小。
7. **`market_state_daily.market_trend` 的下游影响面**：`grep` 到的消费者只有
   `src/ml/trainer.py:244`（ML 方向预测，已关闭）。**没确认有没有 web 页面/飞书其它消息读它**
   ⇒ "同一天两个 regime 标签"对用户的可见影响未评估。
8. **`_generate_post_decision_analysis` 之外的同类误标**：我只核了 `2655/2743/2790` 三处
   读 `market_snapshot` 的地方。**全仓"用快照冒充市场"的其它站点没做全量普查**（按 lessons：
   闭包召回未知，我不说"扫干净了"）。

---

## 我认为你的判断有错的地方

1. **#3 的假设方向错了**：「可能把指数/退市/北交所都算进去了」—— 实测 **0 个北交所、0 个指数、
   0 个退市**，膨胀 100% 来自 **1850 只公募基金(ETF/LOF/货币/分级)**。查的时候按"指数/退市/北交所"
   找会一无所获。
2. **#7 的框架把两条链当成一条**：你问「信号 → 闸门 → 执行，在哪一步丢的」。
   实际上**那 2 笔 BUY 与 411 条 SELL 根本不在同一条链上**：BUY 来自 orchestrator 策略师
   （只写 `llm_call_log`），SELL 来自 daemon（写 `pre_gate_signals`）。
   「推荐与成交脱节」不是"某一步丢了"，而是**推荐和执行之间没有连线**。
   只盯 `pre_gate_signals` 找那 2 笔 BUY 会永远找不到。
3. **#6 你倾向怀疑是 bug**：实测**是设计如此**（`start_date` 逐账户取首笔成交日），
   且基准复算逐位吻合。这条不需要修，修了反而会把正确的窗口算错。
4. **#2 你问「哪一行、什么阈值 / 它在什么输入下会为假」——答案不在阈值上**：
   `t_sb=2.5` 没动过（配置也没覆盖）。假的是**输入**：`_compute_trend_score` 在 `n<120` 时
   静默丢一项，而调用方的 120 **日历**日窗口永远只有 ~86 交易日。
   ⇒ 只查阈值会得出"2.5 很合理"的错误安心结论。
5. **补一条你没问的**：`情绪: neutral` 恒真（接线缺陷）。它和 #2 并排出现在同一行
   （`市场状态: STRONG_BULL | 情绪: neutral`），**两个都是坏值，看起来却像一个判断**。

---

## 复现命令（全部只读；DB 均以 `mode=ro` 打开）

```bash
# 权威简报工件
python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute(\"SELECT id,date,market_summary,generated_at FROM daily_briefings WHERE date='2026-09-23'\").fetchall())"

# #1 31 只快照复算 → -0.2390 / 10
python -c "import sqlite3,numpy as np;from src.agent.orchestrator import AgentOrchestrator as A;s=A.CORE_SNAPSHOT_SYMBOLS;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);rows=c.execute('SELECT code,change_pct FROM stock_daily WHERE code IN (%s) AND date=?'%','.join('?'*len(s)),(*s,'2026-09-23')).fetchall();ch=np.array([r[1] for r in rows],float);print(len(rows),ch.mean(),(ch>0).sum())"

# #2 两条窗口 → 两个标签（实测输出 120cal STRONG_BULL 2.65 / full WEAK_BULL 2.05）
python -c "import sqlite3,pandas as pd;from datetime import date,timedelta;from src.analysis.regime import detect_regime,compute_market_breadth;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);q=\"SELECT date,close,COALESCE(volume,0),COALESCE(change_pct,0) FROM index_daily WHERE code='000001' AND %s ORDER BY date\";t=date(2026,9,23);mb=compute_market_breadth();[print(lbl,detect_regime(pd.DataFrame(c.execute(q%w).fetchall(),columns=['date','close','volume','change_pct']),market_breadth=mb,daily_breadth=0.2996)['regime'],round(detect_regime(pd.DataFrame(c.execute(q%w).fetchall(),columns=['date','close','volume','change_pct']),market_breadth=mb,daily_breadth=0.2996)['score'],3)) for lbl,w in (('120cal',\"date>='%s' AND date<='%s'\"%(t-timedelta(days=120),t)),('full',\"date<='%s'\"%t))]"

# #3 分母构成
python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);P=('15','16','51','52','53','55','56','58');rows=c.execute(\"SELECT d.code,s.name FROM stock_daily d LEFT JOIN stocks s ON s.code=d.code WHERE d.date='2026-09-23' AND d.close>0 AND d.change_pct IS NOT NULL\").fetchall();print('total',len(rows),'fund',sum(1 for r in rows if r[0][:2] in P),'stock',sum(1 for r in rows if r[0][:2] not in P),'BSE',sum(1 for r in rows if r[0][0] in '84'))"

# #7/#8 推荐落库 + 空成交
python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute(\"SELECT account,recommendations_json,executed_json,created_at FROM llm_call_log WHERE date='2026-09-23'\").fetchall());print(c.execute(\"SELECT portfolio,signal_type,COUNT(*) FROM pre_gate_signals WHERE date='2026-09-23' GROUP BY 1,2\").fetchall())"

# 同日两个 regime 标签
python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro',uri=True);print(c.execute(\"SELECT trade_date,market_trend,up_down_ratio FROM market_state_daily WHERE trade_date='2026-09-23'\").fetchall())"
```

日志：`C:/Users/<USER>/finagent/web_server.stdout.2026-09-23.log`（2543 行；17:15:53 落库 /
17:17:32 stages / 17:17:54 Briefing saved / 非交易时段 skipping ACT）。
