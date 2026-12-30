# LEFTRIAGE-OUT-2 —— 未收口条目核验分片 2（35 条）

> 只读取证。读的是**工作区当前内容**（HEAD 27a36aa，`git status --porcelain` = 空）。
> 三态判的是**缺陷/活儿本身**，不是账本格文对不对。

**三数：STILL_OPEN 31 / ALREADY_FIXED 2 / UNDECIDABLE 2（合计 35）**

| id | verdict | 符号（文件:符号） | 依据摘要 |
|---|---|---|---|
| N6 | STILL_OPEN | `src/data/pipeline.py:Stage-1 StockDaily 构造（:404-409 or 0 段）· resolve_turnover()` | grep -n "or 0" src/data/pipeline.py ⇒ :404-409 open/high/low/pre_close/volume/amount/change_pct 仍是 float(r.get("x",0) or 0)（7 字段原样）；:410-414 注释逐字「★ 09-19 修 #104…只改 turnov |
| 35 | STILL_OPEN | `src/web_server.py:/api/health 的 last_scan −15 分支（:1241）` | grep -n last_scan src/web_server.py ⇒ :1241 elif d.get("last_scan") is None and d.get("status") == "trading": score -= 15; issues.append("守护未扫描") 原样在；:1240 注释自称「market_cl |
| 40 | STILL_OPEN | `collect_concept_boards_ths.py:main（:258 total_rows/fail · :309 fail+=1 · :320/:322 打印后无出口）` | grep -n sys.exit collect_concept_boards_ths.py ⇒ 唯一出口 :215 sys.exit(0)（锁分支）；main 末 :320/:322 只 print「完成: …\| 失败 {fail}\|…」，无按 fail 决定的退出码；脚本 15,094 B / mtime 09-13。 |
| W3 | STILL_OPEN | `backfill_money_standalone.py:2（文件头自称）· .claude/skills/data-pipeline.md:95,:122` | head -3 backfill_money_standalone.py 逐字仍为「Run daily at 08:30 via Windows Task Scheduler or manually.」；grep -n 08:30 .claude/skills/data-pipeline.md ⇒ :95「\| Northbound + N |
| C6 | ALREADY_FIXED | `backup_data.py:BACKUP_DIR=<EXCLUDED_DATA_ROOT>/backups（:18）· backup_task.bat:102-105 周五 --all 分支` | ①Get-ScheduledTaskInfo FinAgent_Backup ⇒ LastRunTime=2026/9/25 15:30:30 · LastTaskResult=0（今天=周五）；②ls <EXCLUDED_DATA_ROOT>/backups/20260925_153739/ ⇒ minute_bars.db 10,517,131 |
| W25 | STILL_OPEN | `src/agent/scheduler.py:_is_trading_day（:763 docstring / :771 / :791 周几兜底）` | ls -la <EXCLUDED_DATA_ROOT>/trading_calendar.json ⇒ 123,169 B / mtime 2026-08-13 23:21（与格内两数逐位一致）；src/agent/scheduler.py 的周几兜底 :771/:791 仍在；账本 L4495 两条自标「未核」原样（JSON 是否与 akshar |
| W39 | STILL_OPEN | `docs/backlog-master-20260917.md:A54 正文 B①（L196）· W39 行（L4501）` | grep -rn 40852 .（排除 .git）⇒ 只命中账本 L196/L4501 与 audit 产出（AUDIT-S2 / D12-OUT-D5 / KS-OUT-1 / NEWVERIFY-IN-3 / LEFTRIAGE-IN-2 / TRIAGE-G1）及账本 .bak，无任何 py-spy 复测产物或日志；grep -rl |
| W44 | STILL_OPEN | `docs/backlog-master-20260917.md:A85 正文 (b)（L258）· W44 行（L4506）` | 账本 L4506（W44）状态格逐字「⏳ 待做。⚠ 需逐条从 A85 正文取原始描述与判据」；A85 正文（L258）(b) 两处=「报账本 434/未收口 217 未标工作区口径」「futures_minute 56,632,579 行/88 符号 是转述 vf-C 未标转述」；两条的原始播报文本我未找到独立落点。 |
| W47 | STILL_OPEN | `docs/backlog-master-20260917.md:A85 正文 (d)（L258）· W47 行（L4509）` | 账本 L4509（W47）逐字「⏳ 待做 ⚠⚠ 本条【没有】现成判据可继承」；A85 正文 (d)（L258）：拿「归一化后 类别@表@文件 集合不变」当「写入面未变」的证据 ⇒ 看不见「同一文件同一表的新增调用」（ADD COLUMN retry_count 属这档）。 |
| W51 | STILL_OPEN | `docs/audit-staleness-20260925/D12-OUT-D1..D5.json（cost 字段）· 账本 W51 行 L4513` | 账本 L4513 状态格逐字「⏳ 已接线（索引在，判据全文在 tracked 目录）。⚠ 待办：把「有成本/需外部依赖」的判据逐条标注」；ls docs/audit-staleness-20260925/D12-OUT-D*.json ⇒ 五份在（D1/D2/D3/D4 各 14 条，D5 7 条）；逐条查 cost/花钱/外部依赖 字段 |
| W54 | STILL_OPEN | `src/agent/factor_graveyard.py:FACTOR_GRAVEYARD_ACTIVATE_DATE（:34）· _record_only()` | src/agent/factor_graveyard.py:34 逐字 FACTOR_GRAVEYARD_ACTIVATE_DATE = "2026-09-06"  # inert: RECORD_ONLY=False 时 _record_only() 短路, 此值不再被读取 —— 注释仍只解释 False 那一向，未写「ACTIVATE |
| W57 | STILL_OPEN | `docs/audit-staleness-20260925/P3-CENSUS.json（v2）· 账本 W57 行 L4519` | 账本 L4519（W57）状态格逐字「⏳ 待做。判据：① 把 93 条未核的族定位做完 ② 48 条已证伪族改判为「记录·不再跟踪」③ 61 条按三分法判」——三条均未被勾掉；grep -n 已证伪 docs/backlog-master-20260917.md \| tail ⇒ 命中 #20/#153/2844/3191/3193/34 |
| K3 | STILL_OPEN | `docs/knowledge-sellside-quant-20260920.md:§五（K3）· 账本 L3063` | grep -rln 众数投票\|滚动优选 . ⇒ 只命中账本 L3063、docs/knowledge-sellside-quant-20260920.md、handoff DIGEST、logs/tmp_cells_*（快照副本）；src/ 与 scripts/ 零命中 ⇒ 无实现、无检验产物。知识档自陈 K3 是「待检验的候选」。 |
| #159 | STILL_OPEN | `src/agent/briefing.py:ALLOCATION_FORWARD_RISK（:155）· :494 无条件拼接` | grep -n ALLOCATION_FORWARD_RISK src/agent/briefing.py ⇒ :155 常量定义仍在；:494 return body + ALLOCATION_FORWARD_RISK + _announcements_section() 无条件拼接（无「首日/变更」判据、无状态文件）。行号 119→1 |
| #150 | STILL_OPEN | `src/web_server.py:_post_market_running / _factor_pnl_running（裸布尔）· :2719 无界 while` | grep -n '_post_market_running *=\|_factor_pnl_running *=' src/web_server.py ⇒ 仅 :1394/:1398（初值 False）、:2251/:2725（置 True）、:2797/:3048（finally 复位）——无任何 >4h 超时强制 False 分支；:2 |
| #169 | STILL_OPEN | `src/agent/trading_daemon.py:_record_trade_memory（def :2394；末尾 except/pass :2442-2443）` | 读 src/agent/trading_daemon.py:2390-2470 ⇒ def _record_trade_memory 在 :2394；函数体末尾 :2442-2443 逐字 except Exception: / pass（整段包住）；内层 mem.smart_remember(...)（:2434）返回值从未被检查。 |
| 91 | STILL_OPEN | `src/simulation/portfolio.py:sell（:638-644 硬判 available_qty）· src/agent/trading_daemon.py:_execute_trading_cycle（:1631/:1634）` | grep -n is_t0_etf src/agent/trading_daemon.py ⇒ :1631 is_t0_etf = is_etf and symbol[:3] in ("511","513","518")、:1634 if not is_t0_etf:（豁免活着）；grep -n available_qty src/sim |
| 112 | STILL_OPEN | `src/agent/factor_library.py:_sector_rel_ret（:79 def，:84 docstring）` | grep -n 当前快照 src/agent/factor_library.py ⇒ :84 _sector_rel_ret docstring 逐字「行业分类用 stocks.industry_sw_l1(当前快照), 无行业股=NaN 不进横截面」；:34 因子登记 caveat「stocks.industry_sw_l1(申万一级, |
| 115 | STILL_OPEN | `tests/test_threshold_drift_guard.py:头注 :3/:16-18 · src/agent/constraint_judge.py:_UTIL_TOL` | tests/test_threshold_drift_guard.py 头注逐字：:3 点名 #115；域内已覆盖 3 条（_UTIL_TOL/_ROUNDTRIP_COST/_SPLIT_FRAC）；:16-18「⚠ 域外项（不在本队员文件域，未动）：trading_daemon.RESTART_COOLDOWN（交易路径，禁改）、fa |
| 79 | STILL_OPEN | `src/web_server.py:/api/health 的 days_old 分支（:1234-1235）` | grep -n days_old src/web_server.py ⇒ :1234 days_old = (_d.today() - _d.fromisoformat(str(latest))).days、:1235 if days_old > 2: score -= 20; issues.append(f"数据{days_old}天未 |
| 102 | STILL_OPEN | `src/data/money_flow.py:MoneyFlowFetcher._parse_pct（:445-452）` | 读 src/data/money_flow.py:443-455 ⇒ :452 return round(v / 100, 2) if abs(v) > 1 else round(v, 2)；:446 docstring 逐字「Parse Eastmoney percentage value (-350 means -3.50%)」⇒ 与 |
| 99 | STILL_OPEN | `src/data/sources/sina_client.py:_throttle（:443-469）` | grep -n '_min_interval\|_last_request_time' src/data/sources/sina_client.py ⇒ :443 self._min_interval = (、:448 self._last_request_time: float = 0.0、:465 elapsed = time.mon |
| 71 | STILL_OPEN | `<EXCLUDED_DATA_ROOT>/database/agent_memory.db:agent_memories（content 标签 / context 无 portfolio 键）· src/agent/trading_daemon.py:_record_trade_memory` | 只读连 <EXCLUDED_DATA_ROOT>/database/agent_memory.db（不是 market_data.db）：总量 656；category='trade_decision'=85；标签实测（列是 content，不是 context）[main_paper]=21 · [portfolio_2]=0 · [execut |
| 56 | UNDECIDABLE | `src/agent/memory.py:backfill_tn_outcomes（:965）· agent_memory.db:agent_memories（check_date / actual_change_tn）` | 只读 agent_memory.db：context LIKE '%check_date%'=23 条，其中含 actual_change_tn=15 条（差 8）；src/agent/memory.py 的 backfill_tn_outcomes（:965，horizon_days=3）机制在；portfolio_2 的 BUY 成交 |
| 42 | STILL_OPEN | `<EXCLUDED_DATA_ROOT>/database/market_data.db:stock_daily（pe_ttm/pb/total_mv/circ_mv 全 NULL）· valuation_baostock_hist · daily_basic_monthly` | 只读 mode=ro：stock_daily 11,608,889 行，pe_ttm IS NULL=11,608,889/11,608,889（100%）；换通路枚举估值表 ⇒ valuation_baostock_hist=11,270,883 行、daily_basic_monthly=477,306 行（含 pe_ttm/pb/t |
| 118 | STILL_OPEN | `migrate_cache.py:迁移段（:59 弱校验 → :63-66 for f in json_files: f.unlink()）` | 读 migrate_cache.py:50-75 ⇒ :59 if imported > 0 and stats['entry_count'] >= imported: 通过后 :63-66 for f in json_files: f.unlink() —— 删的是扫到的全部 json（仅跳过 cache.db），而非「本次成功导入的那 |
| 122 | STILL_OPEN | `check_fetch_status.py:107（BEGIN IMMEDIATE）· :18（直连生产库）` | grep -n IMMEDIATE check_fetch_status.py ⇒ :107 c.execute("BEGIN IMMEDIATE")（:18 直连 <EXCLUDED_DATA_ROOT>\database\market_data.db 生产库；脚本其余部分全是只读打印）。文件在仓库根（不在 scripts/）。 |
| 10 | STILL_OPEN | `scripts/check_summary_consistency.py（零程序化调用者）· .claude/skills 内的 daily-check skill` | grep -rln 'daily-check\|daily_check' --include=*.bat --include=*.ps1 . ⇒ 零命中（今日 17:2x 复跑）；前轮实测 FinAgent_* 计划任务 20 条中无 daily-check；daily-check 字样只命中 .md（.claude/skills、docs |
| 17 | STILL_OPEN | `<EXCLUDED_DATA_ROOT>/database/market_data.db:pre_gate_signals（逐日 COUNT）` | 只读 mode=ro SELECT date(created_at),COUNT(*) FROM pre_gate_signals GROUP BY 1 ORDER BY 1 DESC ⇒ 09-24=329 · 09-23=411 · 09-22=37 · 09-21=5 · 09-18=40 · 09-17=155 · 09-16=6 |
| 24 | STILL_OPEN | `docs/factor-flip-abc-rules.md:§6（:99-100）· scripts/reverify_nw_t.py / reverify_split_0.7.py` | ls scripts/reverify_*.py ⇒ 只有 reverify_nw_t.py、reverify_split_0.7.py，无成本口径产物；grep -n 成本层 docs/factor-flip-abc-rules.md ⇒ :99 逐字「成本口径的 B/C 数据尚未重跑（#362 未落地），「成本层」现在不可用」、:10 |
| U13 | ALREADY_FIXED | `src/agent/llm_router.py:TASK_TIERS["factor_generator"]（:64）· tests/test_llm_router_registry.py` | src/agent/llm_router.py:64 已登记 "factor_generator": {"tier": "T2", "provider": "deepseek", ...}，:59-63 注释逐字「⚠ 2026-09-24 补登（总账 U13 的上界一半）」；调用点 src/agent/factor_generator.p |
| T9 | STILL_OPEN | `src/agent/trading_daemon.py:_execute_trading_cycle（:1631/:1634）· src/simulation/portfolio.py:sell（:638-644）· 买入侧 :541` | grep -n is_t0_etf src/agent/trading_daemon.py ⇒ :1631 is_t0_etf = is_etf and symbol[:3] in ("511","513","518")、:1634 if not is_t0_etf:；grep -n available_qty src/simulatio |
| A21 | UNDECIDABLE | `docs/backlog-master-20260917.md:A21（L212）· evals/（README.md / run.py / tasks.jsonl）` | 搜索面 ①grep -rn '组合-执行联合评估\|受控自适应\|前瞻性检验' src/ scripts/ ⇒ 仅命中 scripts/_evidence_20260924_MASTER.txt:489（那是本条的账本快照副本），src/ 与 scripts/ 真正代码零命中；②ls evals/ ⇒ README.md / run.py / |
| A68 | STILL_OPEN | `src/agent/factor_units.py:_domination（:91/:113）· 账本 A68 行（L269）` | grep -n '0.95\|支配' src/agent/factor_units.py ⇒ :12 docstring「③ 支配测试…\|r\|>=0.95 即『被 X 支配』」、:113 if best and abs(best[1]) >= 0.95: 活着；账本 L269 三栏要求（长处/缺点/正交性）原样；而 docs/handoff |
| A74 | STILL_OPEN | `~/.claude/scheduled_tasks.json:tasks[e09d2707] · src/agent/scheduler.py:SCHEDULE（无 panda 项）` | 读 ~/.claude/scheduled_tasks.json ⇒ 仍有 ('e09d2707','43 20 * * *')（PandaAI 巡检 cron，每日 20:43）；grep -n panda src/agent/scheduler.py ⇒ 0 命中（未迁入 SCHEDULE）；cron 的 prompt 自陈「本 cr |

## 什么会推翻我（逐条 falsifier）

- **N6**：若这 7 个字段被换成显式缺失处理（照 resolve_turnover 形状）且 tests/ 下出现双侧测试（喂缺失⇒NULL、喂 12.5⇒12.5），我这条就翻。
- **35**：若 daemon 启动即写 last_scan（或该分支改判「距上次扫描时长」而非 None），我就翻。
- **40**：若 main 按 fail>0 返回非零、或 concept_board_daily.bat 传播 %ERRORLEVEL%，我这条就翻。
- **W3**：若文件头或 skill 文档被改成「进程内 TradingScheduler」口径（或真补上该计划任务），我就翻。
- **C6**：若 backups/20260925_153739 是手工产物、而计划任务的周五 --all 分支平时不执行，我这条就翻（本轮反证是 :28683 日志头与 LastRunTime 15:30:30 同时落在今天周五）。
- **W25**：若账本 L4495 的「未核」被换成两个带日期的实测数（含命令），我这条就翻。
- **W39**：若出现一份记录 40852 回补 py-spy 复测的产物（栈采样或进度对照）且带日期，我这条就翻。
- **W44**：若出现一份带工作区口径的「账本 N/未收口 M」重述、或标了「转述 vf-C」的 futures_minute 数字，我这条就翻。
- **W47**：若出现一条按「调用点级」重做的写入面证据（而非集合不变式），我这条就翻。
- **W51**：若 63 条判据各带上「有成本/需外部依赖」标记（尤其 A37 那条要跑 --live），我这条就翻。
- **W54**：若 :34 注释补上了「ACTIVATE_DATE 已过期 ⇒ True 档同样 inert」这句（或常量与分支一并删掉），我这条就翻。
- **W57**：若 48 条已证伪族在账本里被批量改判成「记录·不再跟踪」、且 93 条未核被逐个定位，我这条就翻。
- **K3**：若出现 K3 的检验产物（滚动优选+众数投票的横截面增量检验，且过 PBO/置换闸），我这条就翻。
- **#159**：若该常量改成「首日/变更时发一次」，或移出简报（单独成文 + 简报只放指针），我这条就翻。
- **#150**：若出现带时限的强制复位（或把标志改成带时间戳的对象），我这条就翻。
- **#169**：若失败改成 logger.warning（或记录到落盘痕迹）而非静默 pass，我这条就翻。
- **91**：若 portfolio.sell 对 T+0 ETF 加上 available_qty 豁免（或买入侧对 511/513/518 直接置可卖），我这条就翻。
- **112**：若行业分类改成带 PIT 的历史表（或该因子被移除），我这条就翻。
- **115**：若头注点名的域外项各自带上可 -k 点名的回归锁（且喂字面量副本会 FAIL），我这条就翻。
- **79**：若阈值改成按交易日计（或对被判表改成盘中更新的表），我这条就翻。
- **102**：若 abs(v) > 1 改成与 docstring 契约一致的判据（或 docstring 改成与实际一致），我这条就翻。
- **99**：若节流状态改成模块级/进程级（或客户端被复用为单例），我这条就翻。
- **71**：若猎豹以外的账户（portfolio_2 / execution_track）出现 >0 条带账户标签的 trade_decision 记忆，我这条就翻。
- **56**：若能给出「那 5 笔」的可复算口径（例如决策行里的账户键），我这条就能定；或若「已到期而缺 actual_change_tn 的行数=0」，则「从未回测」半被证伪到底。
- **42**：若判据被改成指向 valuation_baostock_hist/daily_basic_monthly（并给出该表的完备性判据），或那四列在 stock_daily 被真填上，我这条就翻。
- **118**：若删除集合被收窄为「本次成功导入的文件」（或迁移对象已不存在时显式拒绝执行），我这条就翻。
- **122**：若探测改为只读通路（如 mode=ro 打开或 PRAGMA quick_check）而不再取写意图锁，我这条就翻。
- **10**：若出现 daily-check 的 .bat/.ps1 或计划任务项（或它被接进进程内 TradingScheduler），我这条就翻。
- **17**：若最近交易日再次掉到判据(≥40)之下且与冻结同现，则「量骤降」复现；反之若账本把该格改写成哨兵口径，本条即收口。
- **24**：若出现成本口径的 reverify 产物（与另两个同构：_caliber_key() 写读对称 + factor_flip.flag_suffix 产出 B/C 标记）且 §6 那句被更新，我这条就翻。
- **U13**：若把 factor_generator 从 TASK_TIERS 删除后该测试仍绿（守卫失效），或那次 4 passed 是空跑（0 tests），我这条就翻。
- **T9**：若 portfolio.sell 对 511/513/518 增加豁免（或买入侧对 T+0 ETF 直接写入可卖量），我这条就翻。
- **A21**：若逐条读完六条件对应的实现面（PIT 数据链 / 目标对齐 / 组合-执行联合评估 / 自适应控制 / 前瞻性检验 / 治理），就能判开或闭；本轮给不起这个预算。
- **A68**：若账本 A68 的「③ 与现有因子的正交性=未测」被改指到那份四臂报告、且三栏并按用户框架补齐，我这条就翻。
- **A74**：若 SCHEDULE 里出现 panda 项且 grep -c panda_credit_daily src/agent/scheduler.py ≥1（真调用点），或该 cron 被显式续期并写下新到期日，我这条就翻。

## 每条为什么这样判

- **N6**（09-19 新发现的缺陷（未处置，见下））：主采集路径 7 字段仍 or 0，代码注释自陈「只改 turnover」。⚠ 编号撞车已实证：本条=账本 :406（or 0），而 :4539 的 closed:N6 是另一对象（longrun_sentinel，:3340）——引本条须带 section。
- **35**（Bug · 健康监控（同一类假阳性））：判据只看 None 不看时长 ⇒ 开盘瞬间固定 −15。⚠ 与 H2 是同一缺陷的两个编号（AUDIT-S7 同判），回填时勿计两次。
- **40**（Bug · 其他手查）：被打断仍 rc=0 的机制原样：退出码与「跑完了没有」不等价。⚠ 实测全仓 grep -rn LastTaskResult 零读取点（前轮）⇒ 当前无人消费，属潜伏档。
- **W3**（C. 新待办（W 系列））：文档声明与实测不符仍成立。⛔ 未核项保留：是否有非计划任务的入口（我只查了计划任务与 .bat/.ps1，未查进程内调度）⇒ 不写成「不存在」。
- **C6**（G. ⏳ 待用户（累计））：「从未备份」已被今天的周全量备份推翻（10.5 GB 落盘 + 日志头）。⚠ 前一轮报 unverifiable/keep 是查了 <EXCLUDED_DATA_ROOT>/backup/（单数），而 backup_data.py 的输出目录是 backups/（复数）——换过错目录。
- **W25**（H. 分片第三轮（同日 12:2x，只增不改）—— 改单）：⚠ 先读它自己的规矩：该兜底是已裁决的「设计如此」（evidence-20260919-defect-guardian.md §4 列 #117(b)，scheduler.py:755 docstring 自陈）⇒ 不是缺陷、不许当 bug 修。剩余开放面只有那两条没落账的数。
- **W39**（H. 分片第三轮（同日 12:2x，只增不改）—— 改单）：原判据来源 A54 正文（20:48/20:57 同 [3000/8079]）只活在账本与一个被 gitignore 的快照目录里；本仓无复测产物 ⇒ 这件活没做。⚠ 该行自陈「无现成判据可继承」属实。
- **W44**（H. 分片第三轮（同日 12:2x，只增不改）—— 改单）：A85(b) 是报告措辞缺陷（复述丢作用域），不是代码缺陷 ⇒ 无做完判据、也无从回改那份旧报告；本条要的是「回原文取判据再处置」，实测没做（行内仍写待做）。
- **W47**（H. 分片第三轮（同日 12:2x，只增不改）—— 改单）：该子项是 A85 自曝的代理量盲区（准则 16），已被本人记下但未按调用点级重做；行内无判据 ⇒ 与 W44 同形。⚠ 附本轮实测：find . -name "job_lock*"（换 find 通路）仍 0 命中，与 A85(c)① 原结论一致。
- **W51**（H. 分片第三轮（同日 12:2x，只增不改）—— 改单）：索引接线这半已成（5 份 JSON 已在 tracked 目录）；未做的是「逐条标注成本/外部依赖」这一半。原判「4 条未标」，本轮全量查为 0 条带标记 ⇒ 范围比原写的更大。
- **W54**（H. 分片第三轮（同日 12:2x，只增不改）—— 改单）：⚠ 先读它自己的规矩：:29 逐字「RECORD_ONLY=True 只记录不真挡（observe-first, 已弃用）」⇒ 那个分支是有意废弃，不是隐患。剩余只是「True 档也已 inert 这件事没写下来」。
- **W57**（H. 分片第三轮（同日 12:2x，只增不改）—— 改单）：P3 普查已入库（193/7/4），但 W57 这三条收口动作一条都没做；格内数字（212/48/61/93）标着「我未独立复算、标转述」⇒ 我本轮亦未复算，同样标转述。
- **K3**（二十四、09-20 追加（只增不改）—— 卖方金工知识档）：候选未被检验、无任何实现 ⇒ 条目原样。⚠ 它的前置条件（「必须过我们现有 PBO/置换闸」）是方法要求，不构成 K4 到期日。
- **#159**（十七、09-18 凌晨追加（只增不改））：逐字复现。⚠ 已读它自己的规矩：:491-493 注释「系统固化, 非 LLM, 不进 fact_checker 核查」说的是不进核查链，不含「必须每天发」⇒ 与条目不冲突。
- **#150**（十五、09-18 凌晨新增编号（只增不改））：格与代码逐点一致。⚠ 危害点比格写的更具体：标志若卡 True，:2719 那处不是「重活被阻塞」而是该线程无限等待。⚠ 且建议的修法只守「卡 True」一向，09-09 有反方向实伤记录。
- **#169**（十八、09-18 下午追加（只增不改））：「写失败静默」这一层未修（08-27 修的是另外三个成因，与格内所述一致）。行号 2155-2191 → 2394+ 属常态漂移。
- **91**（审计 · 交易/执行）：格的一行描述「豁免是死的」不准（09-19 已订正为「daemon 豁免活着、下游击穿」），但缺陷本身实测仍在：T+0 ETF 当日买入 available_qty=0 ⇒ execute_sell 硬拒。⚠ 与 T9 是同一缺陷两个编号。
- **112**（审计 · 因子研究 / 学习（中低））：第①半实测仍在。⚠ 第②半「ST 用今天的名字判历史」我只查到 is_st 是 FACTORS 里的结构字段（:1162），其取数源在 src/ 下多个 ST 位点、未逐行钉到 ⇒ 标未核，不据此判闭。
- **115**（审计 · 因子研究 / 学习（中低））：半个修复：_UTIL_TOL 族已带锁，COOLDOWN 族（trading_daemon:351 / money_flow:55 / baostock_client:52，前轮实测）未动，且测试文件自己把它们挂 #115 名下 ⇒ 不可闭。
- **79**（审计 · 守护/调度）：阈值(>2)+被判对象(stock_daily)+更新节奏(盘后写)三者一致 ⇒ 周一早上 MAX=上周五 ⇒ days_old=3 ⇒ 必扣 −20。⚠ 格写「每周一必报」是结构推导，我未复现周一当天的 health 输出 ⇒ 标未核。
- **102**（审计 · 数据层）：缺陷原样在。⚠ 但「改成什么才算对」缺可核通路（f169 真实量纲全仓未定），且同名 money_flow_daily 表由另一条管道（新浪 zjlrqs）灌入 ⇒ 属永不可闭档。
- **99**（审计 · 数据层）：per-instance 节流 + 多处 SinaClient(...) 实例 churn 仍在。⚠ 换通路订正（前轮）：原证据钉的 src/data/market/stocks.py:141 那个模块零消费者（两条通路 grep 仅自引用）⇒ 位置该改成 sina_client.py::_throttle 的实例属性。
- **71**（审计 · 高）：整个学习栈对 500k 鳄鱼账户盲：非主账户标签 0 条、context 无账户键。⚠ 订正一条仪器坑：标签在 content 列；原证据文档写「8 处均未传」已被现码推翻（9 处调用 6 处不传）⇒ 回填请写符号级、别写数字。
- **56**（执行 / 稳定性）：两半要分开：「从未回测」这半已被推翻（T+N 落盘+对账机制已落地并回填 15 条）；「鳄鱼盘后 5 笔」这半定位不到 ⇒ 既不能证实也不能证伪。⚠ 决策行 context 无账户键本身是 #71 未闭项。
- **42**（数据 / 回补）：判据命错对象（K9）：字面判据成立（四列 100% NULL），但它测的表从来就不写这四列，而回补实际写进了另两表（11.27M 行 / 477k 行）。判据改对前不算闭。
- **118**（根脚本 · 其余）：弱校验 + 误删逐字成立。⚠ 加重（前轮实测）：迁移对象已基本消失（<EXCLUDED_DATA_ROOT>/cache 现仅剩 5 个 *.json + cache.db）⇒ 今天重跑会把现存那几个（含 ant_knowledge.json）一并 unlink。⚠ 全仓无消费者（仅账本引用）。
- **122**（根脚本 · 其余）：逐字成立：一个只读状态检查脚本为探测「库是否被写者占用」而取写意图锁，与正在写的采集/daemon 互撞。⚠ 全仓无任何调用者（仅账本引用）⇒ 修的是没人跑的脚本，判据应带上有没有消费者。
- **10**（真待办 · P1（可观测性 / 静默累积））：「无 .bat/.ps1、无计划任务 ⇒ 每天不会被跑」三条实测成立。⚠ 搜索面：.bat/.ps1 全仓 grep + 计划任务全表（前轮）；未查「进程内调度」这一路 ⇒ 不写成不存在入口。
- **17**（真待办 · P1（可观测性 / 静默累积））：格内「量骤降(09-16 仅 67 行)」是 9 天前快照，当前不成立（最近两个交易日 329/411）。⚠ 但它被账本自己裁定为「冻结同现」的哨兵指标（K8）⇒ 条目保留、格文过期。
- **24**（真待办 · P2（研究/接线））：订正前轮结论：D12-OUT-D4 实测 #362 在 3 份非账本文档有引用（前轮「只 1 命中」是搜索面过窄）⇒ 现状可判：在 ls scripts/reverify_*.py（仅 2 个文件）这一搜索面里查不到成本口径产物。
- **U13**（📌 2026-09-22 深夜 · 之前未处理的，全部挂）：两半都被同一个双向测试覆盖，且我本轮亲自跑绿（4 passed / 5.24s）⇒ 已修。⚠ 本条在审计批次里已判 action: close（AUDIT-S6），我独立复跑得到同一结果。
- **T9**（🔴 交易/执行路径 专项（第 1 路；5 = 与第 4 ）：当日买入的 T+0 ETF available_qty=0 ⇒ 当日卖出 100% 返回 success:False。⚠ 与 91 同一对象两个编号，回填勿计两次。⚠ 上一轮 D10（T+0 制度前提）外部查证失败 ⇒ 制度现行性未核，未计入。
- **A21**（🚧 活动挂起项）：六条件必须逐条读代码，我只跑到「载体存在 + 三个中文词 0 命中」= 代理量，不构成证据（0 命中≠不对应）⇒ 按定义判不了。⚠ 条目自标【未核】与事实一致。
- **A68**（🚧 活动挂起项）：条目本体（复发二值框 + 缺三栏）仍待处置；但其中「③ 未测」这半句落后于本仓已有产物（同晚队员的正交性报告 §3 就是该栏判据）⇒ 条目仍开、格文需订正。
- **A74**（🚧 活动挂起项）：可闭的那半（cron→scheduler 迁移，有到期日、有目标文件）未做；另两半（gift−10 是过期还是被消费 / 余额数字）按 D12 批应改判为记录。⚠ 我本轮未再读 logs/panda_credit_daily.log ⇒ 余额类数字标未核。
