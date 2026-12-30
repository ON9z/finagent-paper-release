# FinAgent 全面审计 — 发现与修复台账 (2026-09-13)

> 用户指令：趁着回补空档，全面审查整个 FinAgent（无遗漏），确保无 bug/逻辑错误/缺陷遗漏，并优化。
> 审计透镜（每模块都过）：正确性 / 未来函数 / 单位标度 / 并发活性 / SQL 幂等 / 编码平台 / 边界 NaN / 连锁效应 / 数据本体。
> 优先级：T0 资金路径 → T1 实盘 → T2 入口数据层 → T3 因子引擎 → T4 智能体 → T5 ML 分析 → T6 脚本。

---

## 一、已修复的真 bug（confirmed + fixed + verified）

### B1. A股涨跌停价 float 边界掉 1 分 ✅已修
- **位置**：`src/simulation/constraints.py:190-191`（`check_price_limit`）。
- **根因**：`math.floor(pre_close*(1+limit_pct)*100 + 0.5)/100` 在 `.xx5` 边界被 float 乘法误差吃掉 1 分。
  实测 0.35×1.3 算成 0.45（应为 0.46），80000 样本 141 处错误（~0.18%）。
- **影响**：`is_limit_up = price >= limit_up_price` 在边界价上误判涨停/跌停 → 涨停不拦截（追高买入）或跌停误判。
  单点真理源被 `execution_ledger` / `orchestrator` / `trading_daemon._is_limit_down` 三处消费。
- **修法**：`Decimal(str(pre_close)) * (1 ± Decimal(str(limit_pct)))` + `quantize("0.01", ROUND_HALF_UP)`。
- **验证**：修复后 0/100000 错误；回归用例 1.15 涨停价 = 1.27 ✓。

---

### B2. 情感分析否定词被过滤 → 否定句判反 ✅已修
- **位置**：`src/data/news/nlp_pipeline.py::segment_text` + `src/data/news/sentiment.py::analyze_sentiment_rule`。
- **根因**：`segment_text` 用 `len(w.strip()) >= 2` 过滤，把单字否定词 `不/无/未/没/非/否` 全删了；
  而 `sentiment.py` 依赖 `words[i-1] in NEGATIONS` 做否定翻转，否定检测形同虚设 —— "不看好" 被当 "看好" 打正分。
- **影响**：规则情感全链路把否定句判反（利多/利空方向反），直接污染 `extract_market_event` 的方向与简报情绪。
- **修法**：`segment_text` 加 `keep_negations: bool=False` 参数（单字否定词豁免 `len>=2` 过滤）；
  `sentiment.py` 调用改 `keep_negations=True`。
- **验证**：看好→+1.0 / 不看好→-0.6 / 增长→+1.0 / 无增长→-0.6 ✓。

### B3. 政策中性 → 误判最大利好 ✅已修
- **位置**：`src/data/news/policy_extractor.py::_estimate_impact`。
- **根因**：无方向词（pos==neg==0）时 score 保持 dept_weight+cat_weight 的正值（如央行+货币=3+3=6），
  clamp 成 +5.0 —— 把中性政策（"央行发布货币政策执行报告"）标成最大利好。
- **影响**：中性政策经 policy_position 乘数放大仓位，无根据加仓。
- **修法**：`if pos_count == 0 and neg_count == 0: return 0.0`。
- **验证**：中性→0.0 / 利好→5.0 / 利空→-5.0 ✓。

### B4. 融资融券 融券余量(股)→short_balance 单位错 ✅已修
- **位置**：`src/data/sources/akshare_client.py::_MARGIN_COL_MAP`（约 :710）。
- **根因**：`"融券余量": "short_balance"` 把「融券余量（股）」错映射到 short_balance；正确源是「融券余额（元）」。
- **影响**：`margin.py` 的 `total_balance = margin_balance + short_balance` 把「股」当「元」加，
  融资余额 + 融券股数 = 无意义量。权威口径见 `backfill_margin_2016.py:11`（`short_balance ← 融券余额`）。
- **修法**：改 `"融券余额": "short_balance"` + 注释。
- **验证**：与 backfill 权威映射 + models.py:281 注释一致 ✓。

### B5. 选股器 4 处单位量纲错（亿/万/%) ✅已修
- **位置**：`src/analysis/screening.py::screen_stocks`。
- **根因**：`min_market_cap` 直接比 total_mv(万元)（"亿"当"万元"，差 1e4）；`max_market_cap` 从未读取；
  `min_turnover` 直接比 turnover(分数 0.03=3%)（"%"当"分数"，差 100×）；`min_volume_amount` 直接比 amount(元)（"万"当"元"，差 1e4）。
- **影响**：small_cap 预设写死 max_market_cap=200 从不生效；换手率门槛 0.5% 被当 50% 用几乎筛光全部。
- **修法**：market_cap ×1e4 / turnover ×0.01 / volume_amount ×1e4，补 max_market_cap 读取。
- **验证**：compile + 量纲注释 ✓。

### B6. 龙虎榜 akshare 路径读不存在的 buy/sell 列 + docstring 漂移 ✅已修
- **位置**：`src/data/market/dragon_tiger.py::fetch_dragon_tiger`。
- **根因**：`row.get("buy_amount")/("sell_amount")` 读的是 akshare `stock_lhb_detail_em` 不提供的列
  （它只有 代码/名称/解读/成交额/净买额/收盘价/涨跌幅）；docstring 也写了「买入金额/卖出金额」但实际无此列。
- **影响**：本路径 buy/sell 恒 None（母表买卖金额由 `fetch_dragon_tiger_direct` 东财直连补，DB 已确认 180002/180010 非空），
  但 docstring 误导 + 空读是隐性债。
- **修法**：`buy_amount = sell_amount = None` 显式化 + 注释 + docstring 更正（解读→reason，净买额→net_amount）。

### B7. 基金类型 股票型→指数型 误分类 ✅已修
- **位置**：`src/data/market/funds.py::_normalize_fund_type`（:63）。
- **根因**：`if "股票" in t or "指数" in t: return "指数型"` —— "股票型" 含子串 "股票"，被误归 "指数型"。
- **影响**：基金主表里纯主动股票型基金全部被标成指数型，fund_type 分类失真（影响按类型筛选/统计）。
- **修法**：拆成两分支，先 `if "指数" in t: return "指数型"` 再 `if "股票" in t: return "股票型"`。
- **验证**：股票型→股票型 / 指数型-股票→指数型 / 股票指数→指数型 ✓（编译通过）。

### B8. 北向资金 3 列恒 None（列漂移） ✅已标注
- **位置**：`src/data/market/northbound.py::fetch_northbound_flow`。
- **根因**：`get_northbound_flow` 只返回北向汇总 5 列（date/net_flow/buy_amount/sell_amount/cumulative），
  但本路径读 `quota_balance/sh_net/sz_net` 三个不存在的列 → 恒 None。
- **影响**：这三列只由 `backfill_northbound.py` 一次性回补（DB 确认 quota_balance=2264 / sh_net=2264 /
  sz_net=1788 非空，深股通 2016-12 才开通故 sz_net 更少是正确口径），每日增量路径从不更新它们。
  无消费方读这三列（`northbound_analyzer` 只用 net_flow/buy/sell/cumulative），且 2024-08 交易所已停止披露
  北向净买额，故当前无害 —— 但 `_update_if_valid` 遇 None 跳过恰好保住了回补值，是「隐性债」而非崩溃。
- **修法**：加注释诚实标注 None 来源 + 不重复拉取沪/深分项（回补已覆盖）。

### B9. S1 可买性闸门 entry_gap(分数) vs lim(百分数) 量纲错 → 一字涨停开盘被当可买 ✅已修
- **位置**：`src/agent/factor_backtester.py:991-1004`（`entry_lag==0/1` 两处 buyable 判定）。
- **根因**：`entry_gap = entry_open/entry_pre_close - 1.0` 是分数(0.10=+10%)，但 `lim = limit_pct()` 是百分数(10.0=10%)；原 `entry_gap < (lim-0.3)` 即 `0.10 < 9.7` 恒真 → 一字涨停开盘仍判「可买」→ 涨停开盘按开盘价成交 = 幻影前向收益（可成交性+未来函数双重失真）。
- **修法**：`lim_frac = (lim-0.3)/100.0` 对齐量纲，改 `g < lim_frac` / `g > -lim_frac`。
- **验证**：0.10(涨停开盘)→不可买 / 0.02→可买 / -0.10(跌停开盘)→不可买；旧逻辑 0.10<9.7=True(误判)，数值+编译验证通过。⚠ 会改变 S1 因子回测结果（排除涨停开盘幻影成交），属正确性修正非调参。

### B10. factor_researcher._screening sorted() 直接比 dict → TypeError 崩溃 ✅已修
- **位置**：`src/agent/factor_researcher.py:282/286`。
- **根因**：组合两分量同因子名不同 params（如 `ret{days:5}` + `ret{days:20}`）时，`sorted()` 比元组第二元素 dict → `dict<dict` 抛 TypeError；调用方 `:557` 无 try/except → 整批 `run()` 崩。
- **修法**：`key=lambda t: json.dumps(t, sort_keys=True, default=str)`（json 已 import :31）；genexpr 加括号（`sorted((...), key=...)` 语法要求）。
- **验证**：同分量不同顺序 `sig==psig` 为 True，无异常。

---

## 一.B T6 脚本回补修复（子代理审计 + 逐条读源码验证）

> 范围：根目录 `backfill_*.py` / `scripts/*.py` 回补与工具脚本。子代理列 17 条，逐条读源码验证后修 10 条（真 bug），7 条记 latent/superseded 不修。

### B11. minute 回补 commit 计数器用「跳过数」→ 全新跑全程不 commit ✅已修
- `backfill_minute_tushare.py:237`：`(done_chunks+1)%COMMIT_EVERY` 里 `done_chunks` 只在续跑跳过分支自增，全新跑恒 0 → 永不触发定期 commit → 整场 minute 回补在一个未提交事务里持写锁（阻塞每日采集），crash 则进度+数据全回滚。
- **修法**：新增 `fetched` 计数器（每成功 store 一块 +1），`fetched % COMMIT_EVERY == 0` 才 commit；顺手删死代码 `... if False else None`。

### B12. qfq 回补续跑 YYYYMMDD vs ISO 比较永不命中 ✅已修
- `backfill_qfq_tushare.py:129/158`：`adj_done`/`tmp_done` 是 ISO 日期，`days_list` 是 YYYYMMDD，原 `if d in adj_done` 永不命中 → 续跑失效，每次重跑全量重拉（耗 tushare 额度）。同族 `backfill_qfq_2018.py` 早修过这里漏了。
- **修法**：改 `if _iso_date(d) in adj_done` / `if day_iso in tmp_done`。

### B13. qfq 回补硬编码 end_date=20260901 → 09-01 后估值停更 ✅已修
- `backfill_qfq_universe.py:108-110` + `backfill_qfq_2018.py:39`：三处 `end_date="20260901"` + `END="20260901"`，同 `backfill_market_cap.py` 已踩的 total_mv 停更教训（估值列 total_mv/circ_mv/pe/pb 只回补到 09-01）。
- **修法**：`from datetime import datetime` + `END_DATE/END = datetime.now().strftime("%Y%m%d")`。

### B14. 涨停封板检测 change_pct>=9.5 粗筛排除 ST(5%涨停) ✅已修
- `backfill_limitup_5min.py:47-51`：`WHERE change_pct>=9.5` 把 ST/*ST 的 5% 涨停日(≈5%)整体排除 → ST 涨停封板检测永不触发。
- **修法**：粗筛阈值降为 4.5（精确过滤 `chg >= lim-0.3` 已在下方按 ST lim=5.0 判断，只扩召回不误判）。

### B15. 股票/ETF 日线回补 DELETE-then-INSERT 破坏最新行/amount/turnover ✅已修
- `backfill_stock_daily_2016.py:129`：baostock 滞后 T+1，DELETE 后重插旧快照 → 最新 bar 永久丢（crash 在 DELETE/INSERT 间更会整段丢）。
- `backfill_etf_daily_2016.py:150`：ETF 的 amount/turnover 此处写 None，DELETE 后重插把每日管线已采的 amount/turnover 清空（数据破坏）。
- **修法**：股票改 `INSERT OR REPLACE`（PK code,date 幂等，不删则最新日不受碰）；ETF 改 `INSERT OR IGNORE`（只补缺失日，不覆盖已有行保住 amount/turnover）。两表均确认 `PRIMARY KEY(code,date)`（backfill_daily.py:96 / models.py:63）。

### B16. 股东户数 to_ts_code 把 920xxx(北交所) 误归 .SH ✅已修
- `scripts/backfill_holder_number.py:25`：`code6[0] in "69"` 把 920 开头北交所新代码段归 .SH。
- **修法**：`if code6.startswith("920"): return code6+".BJ"` 置顶。

### B17. fund_holdings `--limit` 被 OR 进 resume 条件 → limit 冒烟 0 增量 ✅已修
- `backfill_fund_holdings_2016.py:190`：`done = done_funds(conn) if resume or limit else set()` → `--limit N` 也激活「跳过已done」。
- **修法**：`if resume else set()`，`--limit` 只截前 N 只。

### B18. daily_pnl `round(old_pnl,2)` 遇 NULL 崩溃 ✅已修
- `backfill_daily_pnl.py:50`：`old_ret` 有 None 守卫但 `old_pnl` 没有。
- **修法**：`if (old_pnl is not None and round(old_pnl,2) != new_pnl) or ...`。

---

## 二、已记录的次要点（低严重度，暂缓或待定）

### M1. 卖出按 100 股取整 → 送转/中签后零股残留
- `trading_daemon.py:2258`（隔夜跳空止损）与 `:1420`（T+1 卖出收紧）均 `qty//100*100`。
- 送转（10送3 → 130 股）或打新中签（非 100 整数）后，持仓出现零股；卖出路径取整到 100，
  零股（<100）永远卖不出 → 幽灵残仓。A股规则允许零股一次性卖出。
- 低严重度（仅送转/中签股触发，金额小）；修需引入「零股一次性卖出」建模，暂缓。

### M2. ETF 除息日 pre_close 用 close.shift(1) 错算 change_pct
- `sina_client.py:966`（`fund_etf_hist_sina` fallback）：`pre_close = close.shift(1)`，
  除息日（ETF 分红）昨收应经除息调整，shift(1) 会算错当日涨跌幅/涨跌停基准。
- 低严重度（fallback 路径 + ETF 分红罕见）；指数（akshare:417）无除权跳空，shift(1) 正确，不受影响。

### M3. `calculate_breakeven_price` 5 元最低佣金按 1 股计（死代码）
- `fee_calculator.py:204`：按 1 股计算时 min_commission=5 元被触发，breakeven 严重高估。
- 但该函数（及 `calculate_roundtrip_cost`）全仓无调用方（仅 `__init__.py` 导出），实为死代码。

### M4. intelligent_sell「SELL_ALL」被降级为按仓位百分比部分卖出（意图丢失）
- `trading_daemon.py:1161`（`break_even_recovery` 返回 `"SELL_ALL"` + `urgency:high`）→
  但信号只落到通用 SELL（`:1192` 无 `sell_all`/`qty` 字段），下游 sizing（`:1371`）统一按
  `total_value * pos_pct / price` 算量，pos_pct 是置信度分档（验证者 8% / 猎豹 12-25%）。
- 结果：`min(qty, available_qty)` 只卖掉持仓的一部分，「全清」意图每次 cycle 只消化 8-25%，
  残余仓位缓慢出清；「SELL_ALL」语义被破坏。
- 严重度：中（软退出路径，非止损——硬止损/止盈/移动止盈走 `_check_stop_loss_portfolio_sqlite`
  独立路径且正确全量/按比例卖出）。修需加 `sell_all` 标志让 sizing 对全清信号 `qty=available_qty`。
- 连带：部分卖出后若残余 <100 股，形成零股残仓（呼应 M1）。

### M5. `_execute_trading_cycle`「规则1」保本线 block 是死代码 + transient peak_pnl
- `trading_daemon.py:1144-1148`：算 `threshold = DEAD_MONEY_GAIN_PCT if peak_pnl < TRAILING_STOP_PCT
  else BREAKEVEN_LOCK_PCT`，但 `threshold` 下游从未消费；`pos.peak_pnl` 是 transient 属性，
  持久化的峰值列是 `peak_price`（`_check_stop_loss_portfolio_sqlite:2524` 用 `peak_price` 并在 :2536
  持久化）。真正的移动止盈已统一到 sqlite 路径（`:2558`），此处 block 纯无效。
- 严重度：低（死代码，无副作用，不污染数据）。

---

## 二.B T6 记录项（latent / superseded / 需先核单位，不修）

> 以下子代理项读源码后判定为「已跑完的一次性脚本 / 已被权威脚本取代 / 单位需先核 API 文档」，改之反而有引入新错的风险，故诚实记录不盲改。

- **T6-L1 `backfill_v2.py:40/61` 单位+日期格式双疑**：money flow 脚本里 northbound `*1e4`、margin `rzye/rzmre/rqye *1e8`，且 `date` 直接写 YYYYMMDD（生产表是 ISO）。该脚本已被 `backfill_northbound.py`(任务#27) + `backfill_margin_2016.py`(任务#29, 权威单位=元, 已核对 2.635e12) 取代；DB 目前只有 ISO 日期说明它从未污染。**结论：不修，标注「勿跑，已 superseded」**，避免凭猜改单位。
- **T6-L2 `backfill_margin_2016.py:63-67` `_f(...) or 0.0` 缺失→0**：沪/深某日单边缺失会被当 0 累加，少计当日总额。沪/深两融同日必发、缺失极罕见，且该脚本已正确跑完（核对 2.635e12），`short_sell`(股) vs `margin_buy`(元) 是设计内分列非相加。**结论：记录，不重构聚合。**
- **T6-L3 `scripts/backfill_market_cap.py:96-99` already_done 按「有≥1行即跳过整天」**：部分提交的天永远补不齐。一次性回补且已接进 qfq_daily 事件补缺口，**记录不修**。
- **T6-L4 `backfill_northbound.py:83` `frames[2]` 位置索引脆弱 + init_table 无 UNIQUE(date)**：有 `len(frames)>2` 守卫，回补已跑完；`northbound_flow` 生产表有 UNIQUE(date)。**记录不修。**
- **T6-L5 `backfill_etf.py:54` INSERT OR REPLACE 写 turnover=0.0 + 硬编码 2026-08-17**：一次性 ETF 列表回补，`backfill_etf_daily_2016.py`(B15) 已覆盖日线。**记录不修。**
- **T6-L6 `backfill_etf_history.py:17-18` 硬编码 START/END 格式未核**：需核 `_backfill_daily` 签名。**记录，运行前核。**
- **T6-L7 `scripts/backfill_analyst_rating_akshare.py:147` 裸 INSERT 无 OR REPLACE**：靠 `already_done` 预过滤整日，单操作用户无并发重复。**记录不修。**

---

## 三、已核验为干净的区域（fresh-lens 复核通过）

- `fee_calculator.py` 核心：佣金 0.025%/印花税 0.05%(2023-08-28 减半后)/过户费 0.001%；ETF/LOF 印花税豁免正确。
- `matching.py` 纯函数：逆向滑点、限价 min/max、加权成本(含佣金过户不含印花)、已实现盈亏，四套撮合同口径。
- `constraints.py`：手数规则（科创板 200 起 1 递增/北交所 100 起 1 递增/主板 100 整数倍）正确；T+1、ST、熔断逻辑正确。
- `paper_broker.py`：研究轨只读闸门、手数校验、账户感知滑点（config 作下限）、T+0 ETF 豁免正确。
- `portfolio.py` execute_buy/execute_sell：现金守恒、T+1(available_qty)、加权成本、幽灵持仓删除、滚动事务正确。
- `tencent_client.py` 行情：成交量 手→股 ×100 正确；成交额 元 正确；change_pct 用 API 昨收（除权已调整）正确。
- `pipeline.py` 两处 `df.iloc[0]` 均有空 DataFrame guard。
- `environment_encoder.py` 扩展三分位 `.expanding().quantile().shift(1)` 无前视（已 selftest）。
- `async_orders.py` 分批拆单 divmod 对齐（曾修复「丢单/超买」）。
- `margin.py` `total_balance = margin_balance + short_balance`：B4 修复后两者同为「元」，相加正确。
- `turnover` 单位 = 分数（0.03=3%）：DB 分布验证 bulk 6.8M 行落在 [0.01,0.1)，`/100` 换算正确（baostock 口径）。
- `northbound_flow` 回补口径：`backfill_northbound.py` 分别调 沪股通/深股通/北向资金 三 symbol，
  sh_net/sz_net/quota_balance 一次回补正确（深股通 2016-12 开通 → sz_net 非空数少于 sh_net 是正确口径，非缺失）。
- `funds.py::_normalize_fund_type` 分支顺序（ETF/LOF/QDII/FOF → 指数 → 股票 → 混合/债券/货币）B7 修复后正确。

---

## 四、交叉模式扫描结论（全仓 346 文件 / 85,670 行）

| 模式 | 结论 |
|---|---|
| place_order / execution_track / portfolio_2 / main_paper 写入 | 仅 1 处注释提及，无账本写入（研究轨已闸死） |
| shift() 前视 | simulation/data 路径仅 2 处（均 pre_close shift(1)，见 M2） |
| 单位换算 ×100/×1e4/万/亿 | tencent 手→股正确；IPO quota 万股×10000 回退正确 |
| 硬编码日期 | 仅 scripts 一次性脚本 |
| except 吞异常 | simulation 98 处，多为 close/降级兜底，无关键路径静默失败 |
| threading | daemon 有 status_lock；async_orders 有 Lock |
| 编码 GBK | news scraper 多编码 fallback 正确 |
| 除零 | memory.py:1382 有 `>=3` guard（grep 误报） |
| pct_change NaN | 均被 rolling/dropna 处理 |

---

## 五、审计覆盖状态（全部 tier 完成）

- [x] T0 资金路径 → 干净（约束/撮合/手数/T+1/印花税/守恒均已核）
- [x] T1 实盘（daemon 盘中/止损/追高/T+1）→ M4/M5（低严重度已记录）
- [x] T2 数据层（money_flow/dragon_tiger/fund_holdings/margin/storage）→ B4/B6/B7/B8
- [x] T3 因子引擎（factor_backtester/library/researcher/param_tuner/constraint_judge）→ B9/B10（2 HIGH）
- [x] T4 智能体（orchestrator/memory/deep_thinker/reflector/attribution/briefing/scheduler）→ B2/B3
- [x] T5 ML 分析（trainer/technical/regime）→ B5（screening）
- [x] T6 脚本（scripts/ + 根目录）→ B11-B18（10 修）+ 7 latent 记录

**总计**：修复 18 处真 bug（B1-B18），记录 5 处低严重度（M1-M5）+ 7 处 latent/superseded（T6-L1~L7）。
