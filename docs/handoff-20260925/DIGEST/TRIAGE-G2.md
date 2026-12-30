# TRIAGE G2 —— 未收口 28 条

> 分片 G2 · 负责人 = 只读 triage（⛔ 未改账本/代码/记忆 · 无 git 写 · 库一律 `mode=ro`）
> 覆盖 SEC00 / SEC03 / SEC09 / SEC11 / SEC14 / SEC15 / SEC18
> 取数口径：`logs/tmp_handoff/open_by_section.md` 逐条 ID → `docs/backlog-master-20260917.md` 读**完整状态格与正文**
> 判类定义见 `logs/tmp_handoff/TRIAGE_BRIEF.md` §1

---

## A. 汇总（与 §B 逐条表逐项相加一致）

**T-闭 0 · T-幽 2 · T-设 4 · T-真 13 · T-裁 7 · T-核 2  = 28** ✅

| 节 | 条数 | T-幽 | T-设 | T-真 | T-裁 | T-核 |
|---|---|---|---|---|---|---|
| SEC00 | 4 | 0 | 3 | 1 | 0 | 0 |
| SEC03 | 2 | 0 | 0 | 1 | 1 | 0 |
| SEC09 | 11 | 1 | 0 | 4 | 5 | 1 |
| SEC11 | 2 | 0 | 0 | 1 | 1 | 0 |
| SEC14 | 2 | 0 | 0 | 2 | 0 | 0 |
| SEC15 | 3 | 0 | 1 | 1 | 0 | 1 |
| SEC18 | 4 | 1 | 0 | 3 | 0 | 0 |
| **合计** | **28** | **2** | **4** | **13** | **7** | **2** |

---

## B. 建议状态变更表（供队长机械应用）

⚠ 判据（`scripts/backlog_status.py:_is_done` 逐字）：**先看首标记** —— `_lead_mark(status) in _LEAD_OPEN("⏳","⛔","🚧") ⇒ 未收口`；
否则 `any(DONE_MARKS("✅","完","已修","已收口","划掉")) ⇒ 已收口`。
⇒ **把首标记改成 `✅` 即机械收口**（正文里残留的「待办/未修」二字不再影响判决，因为首标记先判）。

| ID | 现首标记 | 判类 | 建议新首标记 | 一句话依据 | 出处（sha / 文件:符号名 / 命令） |
|---|---|---|---|---|---|
| **SEC00-2** | ⛔ | T-设 | ✅ | 用户 2026-09-24 00:4x 六行决定表**第 2 行**逐字：「⛔ **物理接线不接**（`sigma_eta` 代入 → 影响下单 = 交易路径）· ⚠ **逻辑门禁【待前向影子实现后可接】，当前【无处可接】**」 | `docs/backlog-master-20260917.md:82`（决定表行）· 同表 `:112` 逐字「v2 §5.4 里【没有】『前向影子未实现 ⇒ 无处可接』这个 caveat」 |
| **SEC00-4** | 规 | T-设 | ✅ | 决定表**第 4 行**逐字：「**规模保护传感器**…**硬编码常量** · ⛔ **不得暴露给 LLM 段**」= 裁决明写有意 | `docs/backlog-master-20260917.md:84` |
| **SEC00-5** | ⚠ | T-设 | ✅ | 决定表**第 5 行**逐字：「⚠⚠ **只否证，不证实**」= 对该项**性质的裁决**，不是待办 | `docs/backlog-master-20260917.md:85` |
| **SEC00-6** | 🚧 | T-真 | 🚧（不变） | 核心模块已落、**其余部分**（数据接入/悲观填充/涨停日不计观测/剔除报告/D5 挂载点）未做；实测**零消费者** | `ls src/agent/forward_shadow_gate.py`（10496 B / 09-24 01:00）· `grep -rn "forward_shadow" src/ scripts/ *.py` = **空**（除 `tests/`）· `docs/backlog-master-20260917.md:86` 自列 6 项未做 |
| **N5** | ⏳ | T-真 | ⏳（不变） | 「停更 + 零消费者」**两项今日仍成立且加重**（账本写 8 天，实测 **13 天**；库侧无数据消费者） | `python -c "os.stat('docs/factor-environment-map.json')"` ⇒ size 178931 · mtime **2026-09-11 15:31:06**（距今 13 天）· `grep -rn "factor-environment-map"` 命中仅在 `docs/` 与 `shift_audit.py:61,63`（**枚举项、不读数据**），`src/`/`scripts/` **零数据消费者** |
| **N6** | ⏳ | T-裁 | ⏳（不变） | 「不盲改 597 处」是**范围决定**，需用户定「只修实测触发的那一处 vs 维持现状」 | `src/data/pipeline.py:406` 逐字 `pre_close=float(r.get("pre_close", 0) or 0),`（⚠ 账本写的 `:281-286` **已漂**；该处现为 `fetch_market_data`）· 复算命令 `grep -rn "or 0" --include="*.py" src/ scripts/ *.py` ⇒ **420**（⚠ 与账本 597 **不同口径**，见 §G-5） |
| **U2** | 🔴 | T-裁 | 🔴（不变） | 死路径**实测复核成立**（`check_trade` 生产零调用；`config/risk/default.yaml` 零生产加载器；孪生 `check_market_breadth` 唯一调用方是手工测试脚本）⇒ 建议「改注释/接线，**不改逻辑**」，等用户点头 | `grep -rn "check_trade"` ⇒ 非测试命中仅 `risk_manager.py:21`（**自身 docstring 示例**）· `grep -rn "risk_profile" src/` ⇒ 无生产 caller 传 `risk=`（唯一出现是 `config_loader.py:75` 的 **docstring 用法示例**）· `grep -rn "check_market_breadth"` ⇒ 唯一调用 `scripts/_test_lastmile.py:35`；写者 `risk_manager.py:386 global_state.panic_mode = True` ⇒ 消费者 `trading_daemon.py:729` / `hunter_strategy.py:126` 不可达 |
| **U3** | 🟡 | T-裁 | 🟡（不变） | 过度概括的措辞**逐字仍在**（第 26 行有口径、第 30 行没有）；账本记「**等你确认改法**」 | `src/agent/factor_graveyard.py:30` 逐字 `#   RECORD_ONLY = False 立即生效 —— 短线 alpha 已死, 这是「承认短线不该做」的显式收口。` vs `:26` 逐字「**42 因子**已证「**短线规则交易**扣费后 <=0」」· `docs/decisions-pending-20260922.md:58` |
| **U4** | 🚧 | T-真 | 🚧（不变） | 「全死」已被订正，**真缺口仍是**：批量接口 `get_flow_by_codes` 已实现、**未接 daemon**；判据脚本存在但**全仓零引用** | `src/data/money_flow.py:190 def get_flow_by_codes` · `grep -rn "get_flow_by_codes"` ⇒ 仅 `scripts/verify_money_flow_scaling.py:43`（**判据脚本自身**，08-27 建、无调用方）· `docs/backlog-master-20260917.md:1548` |
| **U6** | 🟠 | T-裁 | 🟠（不变） | 「10+ 闸门从未触发」**成立且被低估**（DB 实测 9 道触发 / 22 道有落库调用）⇒ 建议按账本自述「**不必动，只改口径**」收口，等用户确认 | `SELECT gate, count(*) FROM gate_rejections GROUP BY 1` ⇒ 9 个：`factor_graveyard 3084 · t1_no_position 378 · chase_tail_filter 81 · ST 21 · board_lot 9 · chase_filter 3 · t1_qty 1 · min_trade_value_shrink 1 · circuit_breaker 1`（区间 2026-08-31~09-24 / 19 个交易日）· `grep -oE '_log_gate_rejection\([^,]*, *\"[a-z_0-9]+\"' src/agent/trading_daemon.py` ⇒ **22 个**不同 gate 名 ⇒ **16 道零行** |
| **U7** | 🔴 | T-核 | 🔴（不变） | `n_buy=0` **实测复现**，但**原因不是「结构性为空」**：09-22/09-23 有 **7 条 BUY 决策**，只是 T+N **未到期**（`check_date` = 09-25/09-26）；⚠ **两条通路给出不同诊断** ⇒ 需等回填结果才能定案 | `sqlite3 agent_memory.db`：近 30 日 `trade_decision` ∧ outcome∈(profitable,loss) = 15 条，**n_buy 0 / n_sell 15**；全量 85 行分布 = `executed,direction=None 60` · `loss,SELL 10` · `pending,BUY 7` · `profitable,SELL 5` · `pending,SELL 1`；7 条 BUY 的 `check_date` = 5×`2026-09-25` + 2×`2026-09-26`。更新口 `src/agent/orchestrator.py:1984` 逐字 `if ba is not None and accuracy.get("n_buy", 0) >= _MIN_N_REPORT:`（`_MIN_N_REPORT=5`） |
| **U8** | 🟡 | T-真 | 🟡（不变） | 「长度/重复率」判据**仍不存在**（`grep` 零命中）；空响应目前只落进 `except` 计数 | `grep -n -e 重复率 -e repeat -e 空响应 src/agent/announcement_parser.py` = **空输出**（⚠ 已换通路复核：同文件 `:159 except Exception` 逐字只做 `fail += 1` + `print`） |
| **U9** | 🟡 | T-真 | 🟡（不变） | 先清后写**仍不原子**，且**注释里没有写这件事**（账本给的两条路都没走） | `src/agent/announcement_parser.py:96-101` 逐字 `if reparse: n = conn.execute("UPDATE apocdata_announcements SET summary=NULL, importance=NULL, sentiment_ai=NULL WHERE content IS NOT NULL")…conn.commit()` · `grep -n -e 原子 -e 两阶段 -e 中断 src/agent/announcement_parser.py` = **空** |
| **U13** | 🟡 | T-幽 | ✅ | **已修（上界一半）**：`factor_generator` 已于 09-24 **补登** `TASK_TIERS`，并配**双向守卫测试** | `src/agent/llm_router.py:59-64` 逐字「⚠ 2026-09-24 补登（总账 U13 的上界一半）：`factor_generator.py:323` 一直在调 `route_model("factor_generator")` 而**本表没有它**」+ `:64 "factor_generator": {"tier": "T2", …}` · `tests/test_llm_router_registry.py` **实跑 4 passed**（`:78` 上界「任何字面量必须在表里」· `:90` 下界「表里不得有死条目」） |
| **U14** | 🟡 | T-裁 | 🟡（不变） | 现象**仍成立**（账本 62.9% → 实测 **65.2%** 中性），但两个选项（继续调提示词 / 接受「多数公告对股价中性」）**仍待用户选** | `SELECT sentiment_ai, count(*) FROM apocdata_announcements WHERE sentiment_ai IS NOT NULL GROUP BY 1` ⇒ `中性 75 / 利空 23 / 利好 17`，total 115 ⇒ **65.217%** |
| **U16** | 🔴 | T-真 | 🔴（不变） | **表仍停更且更久**：账本 09-22 记「停在 09-18」，**09-25 实测仍停在 09-18**（4 个交易日未写） | `SELECT MAX(date) FROM etf_premium_daily` = **2026-09-18**（行 24016；逐日 `09-18 1621 / 09-17 1618 / 09-15 1611 …`）· `docs/backlog-master-20260917.md:665-667` 自标「⏳ 待修」 |
| **U17** | 🟡 | T-裁 | 🟡（不变） | 数据**活的**（09-24 13 行）但**无决策消费者**（消费者只有哨兵/验证脚本）⇒ (a) 接消费者 (b) 标为原料层 (c) 退役，待用户选 | `SELECT max(trade_date), count(*), count(distinct trade_date) FROM limit_board_ladder` ⇒ `('2026-09-24', 82, 5)` · `grep -rn "limit_board_ladder"` ⇒ 消费者只有 `scripts/freshness_sentinel.py:135`（存活哨兵）+ `scripts/post_deploy_verify.py:237-241`（部署验证），**无策略/信号读方** |
| **SEC11-3** | ⬜ | T-裁 | ⬜（不变） | 该项**一半有用户裁决（选股路径 key 已删）**、一半是真未接线（**免 key 的资讯 gateway**）⇒ 需要用户定「接不接资讯路径 / 清不清把 key 写成『需求』的残留引用 / 删不删 `query_iwencai_stocks` 工具」 | `docs/data-source-schedule-audit-20260922.md:68` 逐字「**key 已按用户指令删除**」· `docs/plan-20260924-sleep-round.md:12-24` 逐字【作废】标记 + 「⚠ **资讯搜索那条路（`iwencai_client.py` 的 gateway）是【免 key 已验证可用】的 ⇒ 应保留**」+ 「残留待办（⚠ 需用户点头）」点名 `orchestrator.py:1119` · `tools/iwencai_query.py:5,43` · `tools/registry.py:139` · `data-source-map.md:124/125/180/448` · 实测 `.env` 无 `IWENCAI_API_KEY`（`grep -o "^[A-Z_]*IWENCAI[A-Z_]*" .env` = 空） |
| **SEC11-4** | ⬜ | T-真 | ⬜（不变） | `macro_data` **有生产者、无消费者**：`collect_macro.py` 写库，`src/` **零读方**；账本写 1767 条，实测 **1774** | `SELECT count(*) FROM macro_data` = **1774**（cols `indicator, period, value`）· `grep -rn "macro_data" src/` = **空**（唯一 `src/` 命中是 `miaoxiang_client.py` 的 `mx_macro_data`，**另一个源**）· 生产者 `collect_macro.py:35-151`，由 `backup_task.bat:85` 调用 · `src/analysis/regime.py` 内 `grep -n macro` = **空** |
| **H1** | 未 | T-真 | 未（不变） | 根因**未改**：`_load_prev()` 仍只读 **HEAD** 版本，账本建议的「优先读 staged」**未落实** | `scripts/audit_write_paths.py:496-513` 逐字 `["git","show",f"HEAD:{SNAPSHOT.relative_to(ROOT).as_posix()}"]`（**无** `:path` staged 分支）· 绕过协议仍写在钩子里：`.githooks/pre-commit:204-215` 逐字「the audit snapshot must be committed **ALONE**」+ `:12`「Bypass any block with: git commit --no-verify」 |
| **H2** | 未 | T-真 | 未（不变） | 开盘瞬间固定扣 15 分**仍成立**：判据仍无**时长**维度（`#78` 那次只补了 `frozen` 一支，**不是这一支**） | `src/web_server.py:1241` 逐字 `elif d.get("last_scan") is None and d.get("status") == "trading": score -= 15; issues.append("守护未扫描")`（无 age 门槛）· 窗口仍在：写 `status="trading"` 在 `src/agent/trading_daemon.py:619`，写 `last_scan` 在 `:1034` |
| **O2** | 未 | T-真 | 未（不变） | 锁仍是**裸 PID 文件 + 只判「该 PID 存在」**，无进程身份校验 ⇒ PID 复用会静默跳过采集 | `collect_concept_boards_ths.py:176-192` 逐字 `def _acquire_lock()` → `pid = int(open(LOCK_FILE…))` → `if _pid_running(pid): … return False`；`:167-174 _pid_running` 只用 `tasklist /FI "PID eq {pid}"`、**不比对映像名/命令行** · ⚠ 账本写 `collect_concept_boards_ths.py:177`，**实际文件在仓库根**（不在 `scripts/`） |
| **O3** | 未 | T-设 | ✅ | 账本该行**自述「非缺陷」**；主索引亦记「设计·待清理」；且「加注释避免后人误判」**已由 `CLAUDE.md` 现状段承担** | `docs/backlog-master-20260917.md:1970` 逐字「**非缺陷**：已被 web_server 内嵌 scheduler 取代。但建议清理或加注释，避免后人误判」· 主索引 `:2245` 逐字「设计·待清理」· `CLAUDE.md` 交接段逐字「**CLI 自动调度是死的**：`FinAgent_PreMarket`/`_PostMarket`/`_NightLearn` 三个计划任务**全部 Disabled**」· 实测 `Get-ScheduledTask` ⇒ 三条 State=**Disabled** |
| **O4** | 未 | T-核 | 未（不变） | 「被打断却记 0」**只读复现不了**（需一次可控中断）；但**它写的危害路径实测不存在**：无任何消费者读 `LastTaskResult`，且该采集另有独立存活哨兵 | `check_readiness.py:74` 逐字只查**任务是否存在**（`ok = "ERROR" not in r.stdout and r.returncode == 0`），**不读 LastTaskResult**；`scripts/longrun_sentinel.py:145-149` 逐字已改盯真游标 `_concept_snapshot_state.last_snapshot_date`、`tol=50`（「漏跑一次就报」）⇒ 静默跳过会被哨兵抓到；实测 `Get-ScheduledTaskInfo FinAgent_ConceptBoard` ⇒ `LastRunTime 2026/9/24 23:30:30 · LastTaskResult 0 · Next 2026/9/25 23:30:30`，产物 `SELECT max(snapshot_date) FROM concept_member_snapshot` = **2026-09-24** ⇒ 上次真跑成功 |
| **D1** | 未 | T-真 | 未（不变） | 工具+测试**齐备**、`watchdog.bat` **零引用** ⇒ 真实剩余 = **接线**（账本主索引已按此订正） | `grep -n "timeout" watchdog.bat` ⇒ 四处原样在：`:52`（/t 10）`:82`（/t 3）`:84`（/t 10）`:87`（/t 60）· `grep -c "watchdog_ctl" watchdog.bat` = **0** · `scripts/watchdog_ctl.py`（9469 B，**自身 docstring 逐字「供 watchdog.bat 调用」**）· `tests/test_watchdog_budget.py`（9048 B）· `docs/backlog-master-20260917.md:2308` 逐字「**真实剩余 = 把 `watchdog_ctl` 接进 `watchdog.bat`**」 |
| **D2** | 未 | T-幽 | ✅ | **本条描述的是 `#76` 修复【之前】的代码**；双实例已被**内核级文件锁**挡住，测试在 | `git merge-base --is-ancestor 55561b6 HEAD` = **YES**（`git show --stat 55561b6` 逐字「单实例闸门从「探测」改成**真锁** —— #76 的 TOCTOU」+ `tests/test_single_instance_lock.py`）· `src/web_server.py:1632 _acquire_instance_lock()`（`msvcrt.LK_NBLCK` @`:1658`）先于端口探测 `:1792` · 主索引 `:2312` 记「✅ 已修（2026-09-24 订正：`9920292 + 55561b6`）」· `docs/pending-decisions-20260925.md:88-106` 逐字「✅ **已核实不成立（又一个幽灵待办）**」 |
| **D3** | 未 | T-真 | 未（不变） | 两条重启路径**确实不看** `_post_market_active()`；且窗口函数本身仍**无上界** | `src/web_server.py:1539` 逐字 `if crashed or frozen or stopped_stale:` —— 只有 `:1536-1538` 的 `stopped_stale` 带了 `and not _post_market_active()`；`crashed`(`:1533-1534`) 与 `frozen`(`:1535`) **不带** · `_post_market_active()`(`:1401-1411`) = 裸布尔 flag + 硬窗口 `_t(15,0) <= now.time() <= _t(16,0)` **两处无上界** |
| **E2** | 未 | T-真 | 未（不变） | 代际校验**仍只有一处**（阻塞 I/O 后那一点），其后的 `_scan_signals` → `_execute_trading_cycle` 之间**无再校验** | `src/agent/trading_daemon.py:439` 逐字 `gen_at_entry = self._generation  # 进入时代际, 供阻塞 I/O 后校验(防 stale tick 幽灵单)` · `:564` **唯一**校验点 `if gen_at_entry != self._generation: return` · 两处下单入口 `:788`/`:792` 调 `self._execute_trading_cycle(...)`，**无 gen 参数、无校验** · `grep -n "_generation"` ⇒ 全文件仅 284/338/339/346/384/385/413/439/564 |

---

## C. T-真 的「做完判据」清单（每条一行命令 + 期望）

| ID | 命令 | 期望 |
|---|---|---|
| SEC00-6 | `grep -rn "forward_shadow" src/ scripts/ web_server.py 2>/dev/null` **且** `python -m pytest tests/test_forward_shadow_gate.py -q` | 前者**非空**（≥1 个生产调用点）· 后者 pass；并补齐 `docs/backlog-master-20260917.md:86` 自列的 6 项未做 |
| N5 | `python -c "import os,time;print((time.time()-os.stat('docs/factor-environment-map.json').st_mtime)/86400)"` **且** `grep -rln "factor-environment-map" src/ scripts/` | 天数 **< 7**（已接调度）**或** json 已删、`factor-environment-map.md` 保留；后者**非空**（有真读方） |
| U4 | 交易时段跑 `python scripts/verify_money_flow_scaling.py`（⚠ 本分片**未跑**：它会写 `scripts/verify_money_flow_scaling_out.txt`，越出「只写一个输出文件」的边界） | 脚本自带判据行：输出「**缩放一致…→ 可把 `get_flow_by_codes` 接入 daemon**」⇒ 据此接 daemon；或输出「不一致 ⇒ 先 ÷100」；**并把该决策落盘**（脚本零引用 = 决策从未落盘） |
| U8 | `grep -n "重复率" src/agent/announcement_parser.py` **且**对该判据喂一个已知坏样本（空串 / 重复串） | grep **非空**；喂靶时**必须红**（判据指向 `except` 之外的新分支，不能只落进 `fail += 1`） |
| U9 | `grep -n -e 原子 -e 两阶段 src/agent/announcement_parser.py` | **非空** —— 二选一：① 注释写明「中断 ⇒ 那批停 NULL，**可重跑自愈**」② 两阶段（先写新列/临时表再切） |
| U16 | 造一次源失败（断网/改错 URL）后跑采集链，看 `echo %errorlevel%` 与 `backup_log.txt` | **退出码非 0** 且日志里**可见** FAIL（现为「失败 `return 0` + bat 不查 errorlevel」三层静默）· 另：`SELECT MAX(date) FROM etf_premium_daily` 应推进到当日 |
| SEC11-4 | `grep -rn "macro_data" src/analysis/regime.py` **或**用户裁决「不消费、只留档」 | 前者**非空**（有消费点）；或账本状态格写明「**record-only，有意不消费**」并收口 |
| H1 | `grep -n "show" scripts/audit_write_paths.py`（看 `_load_prev()` 里那一行） | `_load_prev()` 出现 **staged 形式** `git show :<path>`（HEAD 仅兜底）⇒ 刷新快照的那次提交**不再需要 `--no-verify`** |
| H2 | `grep -n -e status_since -e "last_scan.*300" -e age src/web_server.py`（看 `:1241` 附近） | 扣分需**同时**满足「`status=="trading"` ∧ `last_scan is None` ∧ 该状态已持续 > 300s」；开盘瞬间不再扣 15 |
| O2 | `grep -n -e tasklist -e image -e 映像 -e cmdline collect_concept_boards_ths.py` | 锁判据从「PID 存在」升级为「**PID 存在 ∧ 映像/命令行匹配**」；或直接用 `msvcrt.locking` 内核锁（同 `src/web_server.py:1632` 的成熟形态） |
| D1 | `grep -c "watchdog_ctl" watchdog.bat` **且** `python -m pytest tests/test_watchdog_budget.py -q` | 前者 **≥1**（四处 `timeout.exe` 改为 `pace`/`budget` + `goto pacefail`）· 后者 pass · ⚠ 前置：需用户点头开一个「停 watchdog（PID 22728）→ 改 → 起」的窗口（`docs/pending-decisions-20260925.md:116`） |
| D3 | `sed -n '1533,1539p' src/web_server.py` | `crashed`/`frozen` 两支也带 `and not _post_market_active()`（或 `_post_market_active` 本身改成带起止时间戳的有上界形态） |
| E2 | `grep -n "gen" src/agent/trading_daemon.py` 附近 `:788`/`:792` | 每个下单前置点再插一次代际校验，**或**把 `gen` 透传进 `_execute_trading_cycle` 并在其内部入口校验（⚠ 先定「该在哪加」—— `docs/decision-sheet-20260924.md:325` 已标「要先定位」） |

---

## D. T-裁 清单（要用户决定什么 + 我的建议）

| ID | 要你决定什么 | 我的建议 |
|---|---|---|
| **N6** | 「`or 0` 家族」的处置**范围**：① 只修**实测触发过的那一处**（`src/data/pipeline.py:406`）② 全量修 ③ 维持现状（下游已兜住） | **①** —— 账本自己写「消费者已各自兜住、危害低」，而 `:406` 是**实测触发过**的那一处在主采集路径上；全量修 = 拿 400+ 处无实测的位置换风险（准则 17 的「可见噪声换不可见污染」）。同时**把「不盲改」写进状态格**，否则它每轮都被重开 |
| **U2** | 是否按「**改注释/接线，不改逻辑**」处置 `RiskManager` 死路径 + `config/risk/default.yaml` 死配置（孪生 `global_state.panic_mode` 一并解决） | **是，且先改注释**（零行为变更、可立即做）。⚠ 前提已实测：`check_trade` 生产零调用、yaml 零加载器、`panic_mode` 唯一写者是不可达的手工脚本 ⇒ 现在改 yaml **真的不改变任何行为**，最坏的一种静默 |
| **U3** | 是否按「**改注释不改逻辑**」修 `factor_graveyard.py:30` 那句过度概括 | **是** —— 逻辑那半站得住（`:26` 已给口径「42 因子 × 短线规则交易 × 扣费后 ≤0」），要改的只是 `:30` 与 `docs/ai-agent-structure-audit-20260923.md:68` 的**转述**。零行为变更 |
| **U6** | 「10+ 闸门从未触发」是否按账本自述「**只是定性、不必动、只改口径**」收口 | **收口**，但**把口径写实**：实测是 **22 道有落库调用 / 9 道触发 / 16 道零行**（19 个交易日）。⛔ 不要把那 16 道算作「已验证的防线」 |
| **U14** | 「`_SYSTEM` 情感仍偏中性」继续调提示词，还是接受「多数公告对股价中性」 | **先接受、不再调**，但**换判据**：现在只有 n=115（中性 65.2%），无任何「人标基线」可比 ⇒ 「62.9%/65.2% 偏高」这句话本身**没有对照**。建议改为「抽样 30 条人标，算与 LLM 的一致性」，有对照再谈调 |
| **U17** | `limit_board_ladder` 三选一：(a) 接消费者 (b) 明确标为**原料层** (c) 退役 | **(b) 标为原料层** —— 数据活的（09-24 13 行）、有存活哨兵与部署验证，退役可惜；而 (a) 要新建信号消费者 = 交易路径，代价与收益不成比例。⚠ 但**别删** |
| **SEC11-3** | 问财三项：(i) **免 key 的资讯 gateway** 接不接 (ii) 代码/文档里把 `IWENCAI_API_KEY` 写成「需求」的**残留引用**清不清 (iii) `query_iwencai_stocks` 工具删不删 | **(i) 接**（免 key 已验证可用，是纯增量）· **(ii) 清**（零行为变更，且不清会让下一个窗口再把它读成「忘了配」—— 本仓已实测发生过一次，见 `docs/plan-20260924-sleep-round.md:12` 的作废声明）· **(iii) ⛔ 暂不删**（挂在 `_stage_ai_select` 上 = 改行为） |

---

## E. T-核 清单（缺什么 + 卡点）—— ⛔ 不是结论

| ID | 我已量到的 | 卡点（缺什么才能判） |
|---|---|---|
| **U7** | `n_buy=0` **成立**（近 30 日 outcome∈(profitable,loss) 的 15 条全是 SELL）· **但** 09-22/09-23 有 **7 条 BUY 决策**，`check_date` = 5×**09-25** + 2×**09-26**，全部 `tn_backfilled` 缺失 ⇒ 属**未到期**，不是「从未记录买入」· 更新口 `orchestrator.py:1984` 要求 `n_buy >= 5` 才动 `momentum` 权重 | **卡在时间上**，不在信息上。⇒ ⭐ **核对日 = 2026-09-26**（T+N 回填在 `evening` 事件、`SCHEDULE` 里是 **20:00**，见 `src/agent/scheduler.py:94`；消费点 `src/web_server.py:2895`）。**核对命令**：`SELECT count(*) FROM agent_memories WHERE category='trade_decision' AND outcome IN ('profitable','loss')` 再按 `context` 里的 `direction` 分组。**若 09-26 后 n_buy 仍为 0 ⇒ 才成立「结构性为空」**，那时再裁 (a)/(b)。⚠ 我的预测：5 条 09-22 的 BUY 会在 **09-25 20:00** 回填 ⇒ `n_buy` 由 0 变 5 ⇒ **恰好达到 `_MIN_N_REPORT` 门槛，权重会动**。**若不成立**，说明回填对 BUY 另有断点（须查 `_compute_tn_change`） |
| **O4** | ①「schtasks 在被打断时记 0」**只读复现不了**（要一次真实中断）②**但它写的危害路径实测不存在**：`check_readiness.py:74` 只判任务存在、**不读** `LastTaskResult`；全仓 `grep -rn "LastTaskResult" --include=*.py` 无读方 ③ 该采集另有独立存活哨兵（`longrun_sentinel.py:145-149`，`tol=50h`，判据是**真游标**不是返回码）④ 上次运行（09-24 23:30）**真跑成功**（产物推进到 09-24） | 要判「schtasks 是否真会在中断时记 0」需要**一次可控中断实验**（杀任务/断电源），**只读做不到**。⇒ 我不写这个结论。⚠ 但若目的是「防误判采全」，③ 已经独立兜住 ⇒ 该条**优先级可降**，不必为它开实验 |

---

## F. 覆盖自查：分配 SEC 逐节条数 → 已读 → 已判（三数必须相等）

| 节 | 分配条数 | 已读 | 已判 | 逐条 ID（已读=已判） |
|---|---|---|---|---|
| SEC00 | 4 | 4 | 4 | 2 · 4 · 5 · 6 |
| SEC03 | 2 | 2 | 2 | N5 · N6 |
| SEC09 | 11 | 11 | 11 | U2 · U3 · U4 · U6 · U7 · U8 · U9 · U13 · U14 · U16 · U17 |
| SEC11 | 2 | 2 | 2 | 3 · 4 |
| SEC14 | 2 | 2 | 2 | H1 · H2 |
| SEC15 | 3 | 3 | 3 | O2 · O3 · O4 |
| SEC18 | 4 | 4 | 4 | D1 · D2 · D3 · E2 |
| **合计** | **28** | **28** | **28** | **无静默跳过、无跳过项** |

⚠ **零跳过的自证**：上表 28 个 ID **逐个**在 §B 有且仅有一行。复算命令（在仓库根跑，**已实跑 = 28**）：
`sed -n '/^## B\./,/^## C\./p' docs/handoff-20260925/DIGEST/TRIAGE-G2.md | grep -cE '^\| \*\*[A-Za-z0-9-]+\*\* \| [^|]+ \| T-(闭|幽|设|真|裁|核) \|'`
（⚠ 别用 `grep -c "^| \*\*"` —— §D/§E 也有 `| **ID**` 行，会多算，实测 39。）
⚠ **编号撞车防护**（本仓已记 `work-style-id-space-collision`）：SEC03 的 `N6` **不是** `e0259d2` 提交里的那个「`longrun_sentinel` 输出从未到达人」的 `N6`；SEC11 的 `3`/`4` 是**该节自己的 1..N**，**不是** `#3`/`#4`；SEC18 的 `D1/D2/D3` **不是** `docs/decision-sheet-20260924.md` §1 的 `D1–D13`，**也不是** `fix-plan-72` 的 `A–F`（`docs/pending-decisions-20260925.md:107-108` 逐字提醒「**别跨文档按编号对齐**」）。全部匹配一律**按原样拼写**、逐字读原节表格。

---

## G. 我认为队长/账本错的地方（附实测）

1. **D2 有【三处记录互相矛盾】，而账本正文那一行仍在会被自动汇总读到的位置。**
   `docs/backlog-master-20260917.md:2042`（守护/调度专项表内）=「**未修**」·
   同文件主索引 `:2312` =「✅ **已修（2026-09-24 订正：`9920292 + 55561b6`）**」·
   `docs/decision-sheet-20260924.md` §6.2 又把它列进「卡在 `watchdog.bat` 前置」的四条之一。
   ⇒ `docs/pending-decisions-20260925.md:88` 已判「幽灵待办」，**但账本正文那行没回写**。
   ⚠ 这与 `docs/decision-sheet-20260924.md:315` 自记的机制**完全同形**（「同一条缺陷有多处记录，唯一没同步的恰好是自动汇总读的那一处」）⇒ 建议**同批回写** `:2042`。

2. **U7 的诊断（「买入侧学习通道结构性为空」）与实测不符，按原样裁会裁错对象。**
   实测：BUY 决策**有记录**（09-22 起 7 条），缺的是 **T+N 未到期**，不是「通道为空」。
   `docs/decision-sheet-20260924.md:138` 自己就问过「`n_buy=0` 是『没买过』还是『买了没记』⇒ **未核**」——
   答案是**两个都不是**，是**第三个**：**买了、记了、回填还没到点**。⇒ 见 §E。

3. **N5 的「8 天」是 09-19 的快照，已腐烂到 13 天**（`docs/backlog-master-20260917.md:392` 与 `:405` 两处都写 8 天）。
   ⚠ 我不建议把「8」改成「13」——那就是把快照换个日期继续腐烂。建议改成**派生命令**（见 §C）。

4. **U14 的「62.9% 中性」也已腐烂**（实测 **65.2%**，n=115）。同上，改成派生式。

5. **N6 的「597 处」与「`pipeline.py:281-286`」两个数都不可复算。**
   · 我用 `grep -rn "or 0" --include="*.py" src/ scripts/ *.py` = **420**；用 `\bor +0\b` 限定 `src/` = **286**。
   · ⚠ 这**不是**「账本错了」——是**跨口径**（我没找到能得出 597 的那条命令）。⇒ 只能叫**口径未标**，建议把命令写进账本而不是写数字。
   · `pipeline.py:281-286` 现行内容是 `fetch_market_data` 的 docstring，**该处已漂**；真位置是 **`:406`**。

6. **【本轮新发现，不在我的 28 条里】`check_readiness.py` 的 [6/8] 定时任务检查有 2/5 恒假阴性。**
   `check_readiness.py:74` 逐字检查 `["FinAgent_Backfill", "FinAgent_Backup", "FinAgent_PreMarket", "FinAgent_PostMarket", "FinAgent_Evening"]`，
   而真实任务名是 `FinAgent_BackfillIdle` / `FinAgent_EveningCollect`。
   实测（`Get-ScheduledTask -TaskName`）：`MISS FinAgent_Backfill` · `MISS FinAgent_Evening` · 其余 3 个 OK
   ⇒ 该步**永久**报 2 个 ❌（与 H2 同族：**健康监控的假阳性**，只是这次是假**阴性**）。
   ⚠ 另：它列的 5 个任务里**没有** `FinAgent_ConceptBoard`/`FinAgent_Watchdog` 等实际在跑的条目。

7. **O2 的路径写错**：账本写 `collect_concept_boards_ths.py:177` 会让人去 `scripts/` 找，
   而该文件在**仓库根**（`./collect_concept_boards_ths.py`）。⚠ 我第一遍就因此 `grep` 一个不存在的路径、**得到空输出**——
   空输出在本仓**看起来像「没有」**（准则 07）⇒ 建议账本把路径写全。
