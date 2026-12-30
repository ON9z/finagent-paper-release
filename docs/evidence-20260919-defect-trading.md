# 交易/执行路径缺陷复核（只读）

> **来源**：`defect-census` 子代理 `a0bc7378f11ed5a9b`，投递于 2026-09-19 01:2x。
> **本文由 team-lead 从会话记录逐字导出**（子代理当时未落盘 ⇒ 补 R13）。
> 汇总与分类见 `docs/evidence-20260919-defect-census.md`。

---

交易/执行路径缺陷复核（只读）— HEAD c5b2918d，全部读于 2026-09-19 01:17–01:25

【编号|判定|证据(path:行号 + 原文)|判据|影响面|最小修复|置信度】

#83|仍成立|corporate_action.py:290 `conn.execute("BEGIN")`，其前 :274 `INSERT OR IGNORE INTO corporate_actions` → 隐式事务|①在 :memory: 复刻同序列(py3.11.9, isolation_level='')得 `OperationalError: cannot start a transaction within a transaction`；②只读 COUNT corporate_actions=0 行、applied_at NOT NULL=0；③调用方活：web_server.py:1952 `apply_all_active(today, dry_run=False)`|真影响记账：研究轨分红/送转永不入账|删 :290,298,304,311,320,324 的裸 BEGIN/COMMIT/ROLLBACK，改 conn.commit() 或 isolation_level=None|高

#84|✅已修|portfolio.py:841-845 INSERT 列含 cumulative_pnl + num_trades_today|对库中 DDL 的 8 个 NOT NULL 列全复核通过(11 列/11 占位符)；git d33c18e 2026-09-18 13:45|无|无|高

#85|✅已修|trading_daemon.py:1735-1740 记忆写在 :1741 take_snapshot 之前(注释 :1731 "#84 修(09-18): 先写记忆, 再拍快照")|读码确认次序已对调 + #84 已修|无|无|高

#86|仍成立(语义层)/影响面≈0|execution_ledger.py:583-587 gross=cash_div*rec_qty 再扣 _dividend_tax_rate；docstring 反：corporate_action.py:8 `cash += cash_div(税前)`；cash_flow_planner.py:155,162 同|打 tushare API：15 票 402 实施行中 175 行 cash_div≠cash_div_tax(比值恒 0.95)⇒cash_div 是税后列；差异只在 2007–2014，2015 起两列相等 ⇒ backlog −36% 不可复现|execution_ledger.py:583 改 cash_div_tax 或删 :584-586 二次扣税；改 corporate_action.py:8,11,69,73 docstring|代码高/影响面中

#87|仍成立(死代码)|portfolio.py:131 `return` 在 :133 `self._session = get_session()` 之前|daemon 10 处 PaperPortfolio 全 use_sqlite3=True ⇒ :1832 `pf._session.commit()` AttributeError 被 :1838 logger.debug 吞掉 ⇒ :1837 _redeploy_cash 不可达；第二道闸 READ_ONLY 使 cash_freed 恒 0|死代码|删 :131 return 改 else:，或 :1832 改 pf.commit()|高

#88|部分成立|async_orders.py:221-223/229-231/237-239/245-247 `filled += 1` 无条件执行(:280-282 涨跌停、:285-293 持仓不足、:314 失败均不回滚)|读 process_pending/_execute_order/process_pending_auto。**「自伤写锁」未复现**：process_pending 的 conn 在 _execute_order 前只做 SELECT|虚报有真影响：daemon.py:1742 `trades_today += proc_result["filled"]`|让 _execute_order 返回 bool，仅 True 时 filled += 1(4 处)|虚报高/写锁无法判定

#89|仍成立(代码)/生产影响面=0|risk_manager.py:369 `strftime("%Y%m%d")` 比 stock_daily 的 ISO 列；:386 置 panic_mode=True|①只读复刻：20260919/18/17 三次 total=0 ⇒ panic=True；同日 ISO 口径 up=4802/6891 ratio=0.6969(健康)；②src/ 内无复位；③**穷举 grep check_market_breadth：仅定义 + scripts/_test_lastmile.py:35，零生产调用者**|当前零；反面：本意恐慌保护从未生效|:369 改 %Y-%m-%d；给 panic_mode 加复位|高

#90|仍成立|paper_broker.py:184-188 `check_board_lot(quantity, symbol=symbol)` → `if not valid: return REJECTED`；constraints.py:326-328 无 direction 参数|150 股主板 → valid=False → REJECTED（A股卖出可不足整手）|仅 replay_*；生产侧直写 SQL 路径无手数校验|:184 传 direction；check_board_lot 对 SELL 放行|高

#91|仍成立(被下游击穿)|豁免活着：trading_daemon.py:1474-1478 `is_t0_etf = is_etf and symbol[:3] in ("511","513","518")`；**但** portfolio.py:639 `available_qty < quantity` 无条件硬判，:444 新建仓 available_qty=0|数据：513310 于 2026-08-25 三买(14:31/14:33/14:45)+同日一卖(id=325 19:21:22)，但那笔走直写 SQL 非 execute_sell|仅 T+0 脉冲同日回转经 place_order 被挡|execute_sell 加 511/513/518 跳过 available_qty 判定|中高

#92|不成立(闸门已在)|trading_daemon.py:1523-1529 check_price_limit + check_circuit_breaker，基准取前收(:1513-1522)；constraints.py:238-239 涨停禁买|读码确认即时成交在 :1707 place_order 前过闸；git log -S 该文件仅基线提交 ⇒ backlog 的 :1628 是旧行号|无|无|高

#93|设计如此|execution_ledger.py:607 docstring "盘后结算: 分红送转 → 逆回购兑付 → T+1 可卖股数滚动"；:613 无条件滚|execution_pipeline.py:551 settle 在 :552/:560 买入之前 ⇒ 当日新仓 available_qty=0，T+1 语义正确|无|无|中高

#94|仍成立(低危)|execution_ledger.py:255 `price = float(price)` 后无 price<=0 校验|price=0 时 _check_price_limit 返回 None 放行 ⇒ amount=0 建仓；自动化路径有护栏(execution_pipeline.py:282)，仅人工 record_fill(:356) 可达|低|:255 后加 `if price <= 0: return {"ok": False}`|高

#95|仍成立 6/7|a: daemon.py:70 docstring "whichever is tighter" vs :74 `max(...)` 取更松；b: goal_ledger.py:81-82 正则取不到 % 则 chg=0 一律放行(调用方 daemon.py:1665)；c: daemon.py:2367-2369 _has_pending_buy 无年龄过滤；e: execution_ledger.py:58-60 要求 688 为 200 整数倍 vs constraints.py:287-288 (200,1) 递增；f: daemon.py:2071 `available_qty or total_qty` 回退(与 :1805-1807 "不得回退" 自相矛盾)；g: daemon.py:3181/3183 改局部 conf 未写回 sig(:3202)，反例 :3218 有写回|逐条读码|a 真影响下单(止损更宽)；b 闸门失效；c+g 与 #52 叠加|a 改 docstring 或 min()；b 取 sig["chg"]；c 加 created_at 年龄；e 复用 get_board_lot_rule；f 删 or total_qty；g 补 sig["confidence"]=conf|a高 b高 c高 e高 f中 g中

#95-d|✅已修|execution_ledger.py:417 `WHERE account_id=? AND redeemed=0 AND maturity<=?` 已在；:425 置 redeemed=1|读 410-433|无|无|高

#52|仍成立|pending_orders DDL 无过期列(读 sqlite_master)；唯二迁移 async_orders.py:291 cancelled / :315 filled|grep "expire|expires_at|过期|作废|stale" 于 async_orders.py+paper_broker.py 无输出(已先 ls)；全仓 15 处引用无清理作业；实测 cancelled 68 / filled 81 / pending 0|与 #95-c 叠加 ⇒ 标的永久无法重入；当前无存活 stuck 单|async_orders.py 对超龄 pending 置 expired + 加 expires_at 列|中高

#67|数据层成立/因果链不成立|sim_trades 342 行：LIKE '%T%'=213、'% %'=129(37.7%)，substr(executed_at,11,1) 去重=[(' ',),('T',)]；两写入方 portfolio.py:427/650 isoformat vs :586/:786 ORM DateTime|**逐条核完 12 个消费点**：attribution.py:157/160 substr、portfolio.py:841 date()、memory_auditor.py:103/232 LIKE day+'%'、replay/reconcile.py:179 LIKE、web_server.py:869/1053/258、orchestrator.py:1859/2164 —— 全部对两格式等价，无一丢行；execution_rule_backtester.py:78 已防御性 replace("T"," ")|当前 0；属潜在|统一写入格式：portfolio.py:586/786 改存 now.isoformat()；或加 CHECK|数据高/因果高

#140|✅已修(日期)|portfolio.py:423-427 注释 "#140 修(09-18)" + `datetime.combine(trade_date, now().time()).isoformat()`；:506-507、:649-650、:724-725 同|四路径(buy/sell × sqlite/ORM)全钉日期；新增 tests/test_executed_at_date_pinning.py|记账归属日正确|残留：时间仍是 wall-clock(实测 id=325 = 2026-08-25 19:21:22)|高

#142|✅已修|trading_daemon.py:2119 `def _session_bought(self, symbol, cooldown_s=1800)` / :2132 `(time.time()-last) < cooldown_s` / :2134 _mark_bought；接线 :1651/1659、:1703、:1719、:1930/1947|读 2118-2135 + grep 调用点|无|无|高

#61|✅已修|attribution.py:310 `if code in rejected:` 先于 :314 `elif code in signaled:`(注释 :305-309 "#61 修(09-18)")；_gated_symbols :187-193 只收 verdict=='reject'|文件 mtime 2026-09-18 23:57(晚于修复提交)已重读确认；数据佐证 gate_rejections 有真实 reject：factor_graveyard 2261 / t1_no_position 267 / ST 18 / board_lot 5 / chase_filter 3 / circuit_breaker 1|无|无|高

#169|仍成立|trading_daemon.py:2190-2191 `except Exception:` / `pass` 裸静默|对比同函数内层 :2171-2172 有注释；姊妹实现 async_orders.py:358-359 有 logger.debug；docstring 未写"有意静默"|记忆写入失败不可观测|:2191 改 logger.warning|中

#58|设计如此|daemon.py:1087 `"confidence": 0.45,`；注释 :1092-1093 「抢占第一顺位买入。且 anomaly 是 confidence 写死 0.45 的兜底策略, 本就不该排在高确信信号之前 —— 封顶后最高 1.6 分。」+ :1095 score 封顶|读 1057-1099；注释显式定为设计 ⇒ 触发「设计如此」口径|无|无|高

#71|仍成立|agent_memory.db 77 条 trade_decision：'%[main_paper]%'=21、'%[portfolio_2]%'=0、'%[execution_track]%'=0；daemon.py:2143 `portfolio_name=""` 默认空 + :2175 `acct = f"[{portfolio_name}]" if portfolio_name else ""`|仅 BUY :1735-1740 传 portfolio_name；8 处 SELL(:719/1827/2089/2449/2479/2510/2583/2779) 均未传|真影响学习栈：鳄鱼账户盲、跨账户记忆污染|8 处 SELL 补 portfolio_name= 或参数改必填|高

【仍成立条数】13 个编号：#52 #67 #71 #83 #86 #87 #88 #89 #90 #91 #94 #95 #169（#95 含 6 子项）
总账：仍成立 13 / ✅已修 5(+#95-d) / 设计如此 2 / 不成立 1
须修正口径的 4 条：#89(零调用者，别写"阻断全部交易")、#87(双闸死)、#91(daemon 豁免活着，是下游击穿)、#86+#67(影响量级复现不出来)

【没能判定】
1) #88 的「自伤写锁」— 缺运行期证据(需复现 SQLite 锁冲突；不能跑 proc/不能改库)。静态看 process_pending 的 conn 在 _execute_order 前只做 SELECT ⇒ 未复现，不据此报缺陷
2) #95-f 实际发生次数 — 缺 sim_orders.notes LIKE 'force_liquidate_14:50%' 与当日买入的配对时间线；已知该函数只用于 main_paper ⇒ 必被 READ_ONLY 拦
3) #86 的「正确应记多少」— 缺设计拍板：派息日按税前全额入账(财税[2015]101号) 还是净额

【设计如此 + docstring 原文】
#58 — daemon.py:1092-1093「抢占第一顺位买入。且 anomaly 是 confidence 写死 0.45 的兜底 / 策略, 本就不该排在高确信信号之前 —— 封顶后最高 1.6 分。」
#93 — execution_ledger.py:607「"""盘后结算: 分红送转 → 逆回购兑付 → T+1 可卖股数滚动。"""」
(额外/全局级) paper_broker.py:23-28「# 快轨(猎豹 main_paper / 鳄鱼 portfolio_2)自 09-05 起永久降级为「研究轨」: / # 只产信号、不下单、不改持仓。place_order 入口在此闸死, 信号只写结构化日志供回测复盘。 / # 故意不放 config, 要恢复快轨交易须改代码(把 FAST_TRACK_READ_ONLY 设回 False)。」佐证 backlog:305、ARCHITECTURE.md:34

【设计文档已查】docs/backlog-master-20260917.md(:13 取证顺序/:305 只读闸自承/:310 #83 详述/:324 #95 七项/:520-588 登记行/:669-682 #86 外部证据)、docs/ARCHITECTURE.md(:34/:37)、docs/fix-plan-140-executed-at.md(存在 9259B, mtime 09-17 22:09)、docs/audit-2026-09-13-findings.md:188(称「T+0 ETF 豁免正确」— 与我 #91 冲突：该审计只看 daemon 层)、docs/factor-generation-loop-design.md、docs/db-inventory.md:285

【全局开关扫描】grep -rn "READ_ONLY|DISABLED|RECORD_ONLY|SKIP|故意|降级|永久" src/ scripts/ → 决定性命中 paper_broker.py:27 FAST_TRACK_READ_ONLY=True + :28 FAST_TRACK_ACCOUNTS={"main_paper","portfolio_2"}，:167-176 闸死 place_order ⇒ 生产两账户不下单，多数「交易路」缺陷影响面=0，只剩 replay_* 与 execution_track 会真下单。其余命中均属既有设计：factor_graveyard.py:33 / hunter_strategy.py:84 / data_lifecycle.py:3 "PERMANENTLY DISABLED" / strategist.py:28

【待核修复实测】d33c18e(2026-09-18 13:45) 确已修 #61/#84/#140/#142 —— backlog §十六「⏳ 待做」是过期状态。我只在现码逐条验到，**未跑 pytest**(有 600534f「测试改写生产库」前科 + 红线禁写库)，故为静态 + DDL 核对级证据，非实跑级。

红线：全程只读，库连接均 `sqlite3.connect("file:...?mode=ro", uri=True)` + PRAGMA busy_timeout=5000，只 COUNT/SELECT；tushare pro.dividend() 为只读 HTTP。未改文件/未写库/未跑 git 写/未杀进程/未跑回测。未调用 risk_manager.check_market_breadth() 本身(它内部开非只读连接)，改为只读连接复刻同一 SQL 逻辑。
注：SubagentHandback 已连续 4 次返回 "Nothing was sent: the agent that spawned you is no longer running"，报告已由 SendMessage 成功投递给 defect-census。

---

## 【补充】作者终稿（2026-09-19 01:5x 收到，比上面初次投递更细）

**完整 HEAD**：`c5b29186d68d4fff688fcc533577510649509841`

### #95 的 7 个子项拆分（初版只列 a–g，终稿给独立行 + 完整表达式）

| 子项 | 判定 | 证据（path:行号 + 原文） | 影响面 | 最小修复 | 置信 |
|---|---|---|---|---|---|
| **#95-a** | 仍成立 | `daemon.py:70` docstring "whichever is tighter" vs `:74` `max(floor, min(0.10, atr_pct*1.5))` **实际取更松**（止盈 `:79` vs `:83` 同） | 真影响下单：止损更宽 ⇒ 砍仓更晚（仅 replay） | 改 docstring 或改 `min()`（**须先确认本意**） | 高 |
| **#95-b** | 仍成立 | `goal_ledger.py:81-82` `re.search(r"([+-]?\d+\.?\d*)%", reason)` 取不到则 `chg=0` **一律放行** | 调用方是活的 `daemon.py:1665-1666`；信号本有权威 `sig["chg"]` 不用 ⇒ **闸门对不含百分比的 BUY 完全失效** | `:81` 优先取 `signal.get("chg")`，无值时**拒绝** | 高 |
| **#95-c** | 仍成立 | `daemon.py:2367-2369` `_has_pending_buy` SQL **无 `created_at` 年龄过滤**（调用点 `:1648` 记 skip_pending）| 与 #52 叠加 ⇒ 标的**永久无法重入** | `:2368` 加 `AND created_at >= datetime('now','-1 day')` | 高 |
| **#95-d** | ✅已修 | `execution_ledger.py:417` `WHERE account_id=? AND redeemed=0 AND maturity<=?` 已在；`:425` 置 `redeemed=1` | 无 | 无 | 高 |
| **#95-e** | 仍成立 | `execution_ledger.py:58-60` `qty % lot != 0` 要求 **688 为 200 整数倍** vs `constraints.py:287-288` `(200, 1)` 递增（**250 合法**）| **两套规则冲突** ⇒ 执行轨 688 建仓只能 200 整数倍 | `:58` 改用 `get_board_lot_rule` | 高 |
| **#95-f** | 仍成立 | `daemon.py:2071` `qty = int(pos.available_qty or pos.total_qty or 0)` | `available_qty=0` 是 falsy ⇒ **回退 total_qty（T+1 违规）**；与同文件 `:1805-1807`「**不得回退 total_qty**」自相矛盾 | `:2071` 删 `or pos.total_qty` | 中 |
| **#95-g** | 仍成立 | `daemon.py:3181` `conf -= 0.10` / `:3183` `conf += 0.05` 改**局部** conf，`:3202` `a_grade.append(sig)` **未更新 `sig["confidence"]`**（反例 `:3218` 有写回）| **分级与仓位脱钩** | `:3183` 后补 `sig["confidence"] = conf` | 中 |

### 两处行号订正（终稿 vs 初版）

- **#58**：终稿引 `**trading_daemon.py**:1092-1093`（初版写 `daemon.py:1092-1093`）；并补 `:1089`「⚠ 必须封顶(min 20%)」
- **#93**：终稿直接内联 docstring 原文
- **#89**：终稿补 `:386 global_state.panic_mode = True`（初版只写「置 panic_mode=True」）

### 终稿补充的自我约束

> 「未调用 `risk_manager.check_market_breadth()` 本身（它**内部开非只读连接**），改为只读连接**复刻同一 SQL 逻辑**取等价证据。**grep 无输出前均已先 `ls` 确认文件存在。**」

---

## team-lead 抽验记录（本文件导出时补充）

| 编号 | 抽验 | 结果 |
|---|---|---|
| **#71** | 查 `agent_memories`（表名；`trade_decision` 是 category 值）@01:32:52 | ✅ `[main_paper]`=21 / `[portfolio_2]`=0 / `[execution_track]`=0 —— **与报告逐字吻合** |
| **#83** | 读 `src/simulation/corporate_action.py:288-292` | ✅ `conn.execute("BEGIN")` 确实在（**报告未给目录，我先前按 `src/agent/` 猜错，非报告错**）|
| **#89** | `grep -rn check_market_breadth` | ✅ `RiskManager.check_market_breadth` 唯一调用者是 `scripts/_test_lastmile.py:35`。**⚠ 要点明**：`hunter_strategy._check_market_breadth_db` 是**另一个近似同名的方法且在用**，勿混 |
