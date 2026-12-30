# 未收口条目核验 · 分片 3（重跑）产出

- 输入：`docs/audit-staleness-20260925/LEFTRIAGE-IN-3.json`（35 条）
- 基线：HEAD = `d8b7701`（2026-09-25 17:32:19 +0800），`git log -1` 实读
- 取证时刻：2026-09-25 17:40–18:00（本文所有行号/实测均在此刻读的）
- 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（⚠ 默认 `python` 是 3.14、无 sqlalchemy ⇒ 任何 `import src.*` 都会 ModuleNotFoundError）
- 三数：**STILL_OPEN 32 / ALREADY_FIXED 1 / UNDECIDABLE 2 = 35**

## ⚠ 判据口径（先声明，免得被误读）

1. 三态只回答「**缺陷在不在代码里**」；状态格只作参考（不因『格像核实记录』判开，也不因『格无标记』判闭）。
2. `STILL_OPEN` 里**多数不是新缺陷**，而是「仍活着的待办 / 未核项 / 带有效期的裁决」—— 我在每条的 `why` 里逐条写明它是哪一种，⛔ 请勿把 32 读成 32 个 bug。
3. 每条 `STILL_OPEN` 都带 `falsifier`（什么证据会推翻我）—— 这是用户要求「证伪时不要下论断」的落地形状。
4. ⛔ 我全文不写全域词；所有「没有」都附搜索面。

## 逐条

| id | 节 | verdict | 符号 |
|---|---|---|---|
| #170 | 21.3 连带查清：fund_holdings 域 | STILL_OPEN | `docs/factor-resurrection-registry.json:factors (32 键) vs src/agent/factor_registry.py:DEAD_EVIDENCE (28)` |
| 37 | Bug · 其他手查 | STILL_OPEN | `src/analysis/chase_filters.py:apply_chase_filters（注释 :35-36）` |
| N8 | C. ⏳ 新待办 | STILL_OPEN | `scripts/freshness_sentinel.py:main（:1043 定义，:1074 退出码）` |
| W7 | E. 分片回交后追加 | STILL_OPEN | `tests/test_tick_path_network_registry.py:PINNED（:87 注释已订正 / :88-89 机制未做）· docs/backlog-master-20260917.md:4234` |
| H1 | H. 健康监控 —— 同一类假阳性，三个实例 | STILL_OPEN | `.githooks/pre-commit（:299-319 处方 / :204-218 另一块）· scripts/audit_write_paths.py:_load_prev（:496）` |
| W36 | H. 分片第三轮 | STILL_OPEN | `src/agent/scheduler.py:is_loop_stuck（:801）· :missing_events（:811）（消费者 = 仅 get_status :974/:976）` |
| W40 | H. 分片第三轮 | STILL_OPEN | `docs/backlog-master-20260917.md:196（A54 行）B②` |
| W45 | H. 分片第三轮 | STILL_OPEN | `docs/backlog-master-20260917.md:265（A72 行）K3` |
| W49 | H. 分片第三轮 | STILL_OPEN | `collect_concept_boards_ths.py:main（:201；fail 计数 :309 / 退出路径缺）` |
| W52 | H. 分片第三轮 | STILL_OPEN | `src/simulation/async_orders.py:_init_table（:75）· :_handle_exec_failure（:467）` |
| W55 | H. 分片第三轮 | STILL_OPEN | `src/agent/trading_daemon.py:215-216 vs src/agent/risk_manager.py:39-40` |
| K1 | 二十四、09-20 追加 | STILL_OPEN | `docs/backlog-master-20260917.md:3061（§24 K1 行）` |
| #154 | 十七、09-18 凌晨追加 | STILL_OPEN | `src/agent/factor_library.py:compute_composite（:1275；校验 :1293-1294）` |
| #147 | 十五、09-18 凌晨新增编号 | STILL_OPEN | `src/web_server.py:_health_monitor（:1552 调度半）· :_spawn_daemon（:42，守护半已修）` |
| #151 | 十五、09-18 凌晨新增编号 | STILL_OPEN | `src/agent/factor_env_map.py:env_map_one（:75）· MECHANISM_FAMILY（:47）` |
| #139 | 十四、09-17 深夜新增编号 | STILL_OPEN | `clean_trades.py（:10 的 DELETE / :6-7 禁调度闸）` |
| 95 | 审计 · 交易/执行 | STILL_OPEN | `trading_daemon.py:2237 / :70-vs-:74 / :2683 / :3554 · goal_ledger.py:81 · execution_ledger.py:60 vs constraints.py:287` |
| 113 | 审计 · 因子研究 / 学习（中低） | STILL_OPEN | `src/agent/constraint_judge.py:612（已修）· src/agent/backtest_overfit.py:9/:155（残留 2 处）` |
| 116 | 审计 · 因子研究 / 学习（中低） | STILL_OPEN | `src/agent/memory.py:_validate_content（:369）· 调用点 :331-333` |
| 82 | 审计 · 守护/调度 | STILL_OPEN | `src/agent/trading_daemon.py:_tick（:564 唯一校验点）· :_execute_trading_cycle（:814）` |
| 103 | 审计 · 数据层 | STILL_OPEN | `market_data.db:fund_holdings（列清单，缺 pub_date）` |
| 64 | 审计 · 最高优先 | STILL_OPEN | `rollback_300438.py:main（:38 兜底常数 / :51 加现金）` |
| 53 | 执行 / 稳定性 | UNDECIDABLE | `market_data.db:sim_trades / sim_positions（净额口径 ≠ 0 的 symbol 数 = 0；持仓 0 行）` |
| 57 | 执行 / 稳定性 | STILL_OPEN | `src/replay/universe.py（:7-11 断言）vs src/agent/trading_daemon.py:_execute_trading_cycle（:867-868）` |
| 33 | 未接线项（记忆库挖出） | ALREADY_FIXED | `src/agent/factor_registry.py:VERDICT_TO_STATE（:359，含 VERDICT_NARROW: OBSERVING）` |
| 119 | 根脚本 · 其余 | STILL_OPEN | `scripts/optimize_db.py:main（:157-160）· optimize_database（:127 VACUUM 无 except）` |
| 123 | 根脚本 · 其余 | STILL_OPEN | `docs/backlog-master-20260917.md:2384（三个数）· AUDIT-S8.json#123（另一个口径）` |
| 12 | 真待办 · P1（可观测性 / 静默累积） | UNDECIDABLE | `scripts/data_source_registry.py:panda_data（:119-131，status=blocked）` |
| 18 | 真待办 · P1（可观测性 / 静默累积） | STILL_OPEN | `src/cli/app.py:schedule run-daily（:90 标记写入；无回收方）` |
| 25 | 真待办 · P2（研究/接线） | STILL_OPEN | `src/agent/composite_definer.py:CompositeSpec.selection（:41）· src/agent/factor_backtester.py:backtest_composite（:1451）` |
| T4 | 🔴 交易/执行路径 专项 | STILL_OPEN | `src/simulation/portfolio.py:PaperPortfolio.__init__（:131 return 早于 :133）· src/agent/trading_daemon.py:1996（吞异常 :2002-2003）` |
| E2 | 🔴 守护/调度 专项 | STILL_OPEN | `src/agent/trading_daemon.py:_tick（:564）· :_execute_trading_cycle（:814-2242）` |
| A27 | 🚧 活动挂起项 | STILL_OPEN | `scripts/defect_claim_gate.py:_CLAIM（:52）· :576（无极性过滤）· _freeze_negated（:295，仅冻结闸）` |
| A71 | 🚧 活动挂起项 | STILL_OPEN | `docs/backlog-master-20260917.md:266（A71 行；残留见其 ⑤）` |
| A80 | 🚧 活动挂起项 | STILL_OPEN | `src/agent/factor_backtester.py:COVERAGE_SPARSE_MIN（:150，值=0.03；条款注释 :1039-1051）` |

## 详表

### #170 — STILL_OPEN

- **节**：21.3 连带查清：fund_holdings 域
- **符号**：`docs/factor-resurrection-registry.json:factors (32 键) vs src/agent/factor_registry.py:DEAD_EVIDENCE (28)`
- **依据（命令 + 输出摘要）**：python -X utf8: from src.agent.factor_library import FACTORS; from src.agent.factor_registry import DEAD_EVIDENCE; json.load(docs/factor-resurrection-registry.json)[factors] => len(FACTORS)=44 len(DEAD_EVIDENCE)=28 len(JSON)=32; JSON-DEAD_EVIDENCE=[analyst_upside, dt_inst_net, insider_net, size, smart_analyst]; DEAD_EVIDENCE-JSON=[holder_change]; FACTORS-JSON=12 条。与账本 :2948/:2950-2953 记的差集逐字一致。
- **什么证据会推翻我**：若 registry 的 factors 键集被补到与 DEAD_EVIDENCE/FACTORS 对齐（或 _note 改成不再自称全量覆盖），则本条不成立。
- **判词**：键集漂移实测仍在：5 个非 dead 因子混入 + 漏 holder_change，FACTORS 侧差 12 条。JSON 的 _note 仍自称全覆盖。

### 37 — STILL_OPEN

- **节**：Bug · 其他手查
- **符号**：`src/analysis/chase_filters.py:apply_chase_filters（注释 :35-36）`
- **依据（命令 + 输出摘要）**：读 src/analysis/chase_filters.py:35-37 逐字『鳄鱼多日持仓(时间止损最长15天)』；grep 全仓 *.py：`时间止损` 7 处、`TIME_STOP` 0、`MAX_HOLD` 0；真正强制的是 trading_daemon.py:211-213 DEAD_MONEY_SMALL_DAYS=5 / DEAD_MONEY_LARGE_DAYS=20 与 :3063 注释『持有>10日』⇒ 无 15 天常量。
- **什么证据会推翻我**：若代码里存在一个 15 天时间止损常量（任何名字），或该注释被改成引用真实常量，则本条不成立。
- **判词**：注释仍写「时间止损最长15天」，而全仓无此常量。『已标 skill』那半已完成：.claude/skills/chase-filter.md:47 已逐字注明该数字来自注释、非强制常量。

### N8 — STILL_OPEN

- **节**：C. ⏳ 新待办
- **符号**：`scripts/freshness_sentinel.py:main（:1043 定义，:1074 退出码）`
- **依据（命令 + 输出摘要）**：读 scripts/freshness_sentinel.py:1043-1076：argparse 只有 --db/--clock/--strict/--json（无按 job 的口径）；:1074 `if a.strict and (res[fails] or res[unclassified]): return 1` ⇒ 退出码是全局布尔。
- **什么证据会推翻我**：若新增了 per-job 退出码或 --only <job> 类口径（或 --strict 改为按 job 分组报告），则本条不成立。
- **判词**：退出码确为全局 any-FAIL 布尔；无任何按 job 分组的开关。一个长期停摆项即让 RC 恒 1。

### W7 — STILL_OPEN

- **节**：E. 分片回交后追加
- **符号**：`tests/test_tick_path_network_registry.py:PINNED（:87 注释已订正 / :88-89 机制未做）· docs/backlog-master-20260917.md:4234`
- **依据（命令 + 输出摘要）**：① 账本那处文字现位于 docs/backlog-master-20260917.md:4234（非 :4239，行已漂 5 行），逐字仍把 should_sell 与 validate_buy_intent 合并成『体内无网络』判 FP。② 注释那半已修：tests/test_tick_path_network_registry.py:87 `(trading_daemon.py, should_sell)  # **真**：未修（总账 W8；原写 FP 是错的）`（W11/74140f0）。③ 机制那半未做：同文件 :88-89 自陈『核验分片没有逐条复核这 19 条注释 ⇒ 别把它们当已核』。
- **什么证据会推翻我**：若 PINNED 有了可被推翻的机制（例如按传递闭包重判并留判词出处，或测试能对错判注释变红），则本条可关。
- **判词**：『改注释』已由 W11/74140f0 落地；『让判错条目可被推翻』的机制未做，另 19 条同形注释仍未核 ⇒ 静默全绿的假保证仍在。

### H1 — STILL_OPEN

- **节**：H. 健康监控 —— 同一类假阳性，三个实例
- **符号**：`.githooks/pre-commit（:299-319 处方 / :204-218 另一块）· scripts/audit_write_paths.py:_load_prev（:496）`
- **依据（命令 + 输出摘要）**：core.hooksPath=.githooks（git config 实测）。读 .githooks/pre-commit:299-319 与 scripts/audit_write_paths.py:496-513：_load_prev 只读 `git show HEAD:<snapshot>`（:503），无 staged 读法；拦截后的处方 :303-306 逐字三步『① python scripts/audit_write_paths.py --no-diff ② git add <snapshot> ③ git commit again』⇒ 第③步重跑钩子时基准仍是 HEAD 里那份旧快照 ⇒ diff 仍非空 ⇒ 再拦 ⇒ 环。唯一提 --no-verify 的处方在 :204-218『快照与 .py 同批』那块，而只暂存快照时它不触发。
- **什么证据会推翻我**：若 _load_prev 改为优先读 staged（git show :path）或钩子把基准改成工作副本，或拦截处方里写上 --no-verify，则本条不成立。
- **判词**：比账本原话更强：不只是『刷新快照的提交过不了』，而是它自己打印的三步处方会无限循环，且唯一含 --no-verify 的说明只在另一种暂存形状下才出现。

### W36 — STILL_OPEN

- **节**：H. 分片第三轮
- **符号**：`src/agent/scheduler.py:is_loop_stuck（:801）· :missing_events（:811）（消费者 = 仅 get_status :974/:976）`
- **依据（命令 + 输出摘要）**：全仓（*.py/*.js/*.html/*.bat/*.ps1/*.md/*.json）搜 loop_stuck|missing_today|missing_events：生产侧只有 src/agent/scheduler.py:801/:811（定义）与 :974/:976（get_status 的 JSON 字段），其余命中全是 tests/ 与 logs/ 与文档。另读 check_full.py:40-41（把 /api/scheduler 输出截断到 600 字符打印）、check_briefing.py:57-68（只读 running/events_today/next_event）⇒ 都不读这两个键；web_server 的 health 块与 watchdog 亦无一命中。
- **什么证据会推翻我**：若 health 的扣分逻辑或 watchdog 读了这两个键（或新增了自动消费方），则本条不成立。
- **判词**：两个探针只出现在 /api/scheduler 的 JSON 里，health 与 watchdog 都不读。scheduler.py:956-958 自己声明这类字段『是可观测，不是会告警』（该声明写的是 empty_today/unverified_today，同形）。

### W40 — STILL_OPEN

- **节**：H. 分片第三轮
- **符号**：`docs/backlog-master-20260917.md:196（A54 行）B②`
- **依据（命令 + 输出摘要）**：读账本 A54 行（docs/backlog-master-20260917.md:196）B 段逐字：『② **A51 的真问题**：`异常` 行为何没进日志（`wc -l` 16 行 / `grep 异常` 0 条，而 failed=211）—— **未查明**』；该行 09-25 订正附注亦把它列为『未核：B① … / B② A51「异常」为何没进日志』。
- **什么证据会推翻我**：若 A51 的『异常没进日志』被查明并落盘（或判定为设计如此并写明理由），则本条可关。
- **判词**：子项正文逐字『未查明』，09-25 订正仍标未核 ⇒ 活着的未核项。⚠ 账本自陈本条『没有现成判据可继承』⇒ 接手必须先回 A54 原文取判据。

### W45 — STILL_OPEN

- **节**：H. 分片第三轮
- **符号**：`docs/backlog-master-20260917.md:265（A72 行）K3`
- **依据（命令 + 输出摘要）**：读账本 A72 行（docs/backlog-master-20260917.md:265）末段逐字：『16:25 那一刻没有 daemon 线程（原因【未核】）；20:23 有』⇒ K3 即『原因未核』那一半。
- **什么证据会推翻我**：若『16:25 无 daemon 线程』的原因被实测查明并落盘（含 py-spy 证据），则本条可关。
- **判词**：K3 的原文要求就是查明原因，而原行自陈『未核』且 09-25 无新证据 ⇒ 仍开。

### W49 — STILL_OPEN

- **节**：H. 分片第三轮
- **符号**：`collect_concept_boards_ths.py:main（:201；fail 计数 :309 / 退出路径缺）`
- **依据（命令 + 输出摘要）**：读 collect_concept_boards_ths.py（仓根，330 行）：main() 定义在 :201，唯一的 sys.exit 在 :215（if not _acquire_lock(): sys.exit(0)），结束于 :323-325 finally；fail 只出现在 :258(初始化)/:309(自增)/:306,:320,:322(打印)，无 return、无第二个 sys.exit；:328-329 if __name__ == __main__: main()。
- **什么证据会推翻我**：若 main() 末尾加了 sys.exit(1 if fail else 0) 或等价返回，则本条不成立。⚠ 我未构造 fail>0 实跑（会写生产库/需出网）—— 结论是结构性读码。
- **判词**：读码确认 fail 不进任何退出路径，失败单仍报 rc=0。⚠ 未做实跑，故只写我量到的范围：本文件内无任何按 fail 的退出码。

### W52 — STILL_OPEN

- **节**：H. 分片第三轮
- **符号**：`src/simulation/async_orders.py:_init_table（:75）· :_handle_exec_failure（:467）`
- **依据（命令 + 输出摘要）**：只读 PRAGMA（sqlite3.connect(file:...?mode=ro, uri=True)）：market_data.db 的 pending_orders 15 列 = [id,symbol,direction,quantity,limit_price,order_type,status,portfolio,confidence,created_at,execute_at,parent_id,notes,signal_id,strategy_name] —— 无 retry_count；signal_id/strategy_name 在（另两条 ALTER 生效）。149 行，status 分布 {cancelled:68, filled:81}，failed=0；索引只有 idx_po_status；其余 4 个 .db 无该表。代码侧：src/simulation/async_orders.py:75 的 ALTER 被 :76-77 except Exception: pass 包着；_handle_exec_failure :467 SELECT COALESCE(retry_count,0) …。
- **什么证据会推翻我**：到期核对日 = 2026-09-28（周一）：若当日盘后 PRAGMA table_info(pending_orders) 出现 retry_count，则『没试』坐实、本条降为部署时序产物；若仍不出现，则『吞掉』是运行时真因且不可自愈。
- **判词**：两半都实测：列不在生产库（15 列）+ failed 恒 0（149 行里 0 条）+ 写 failed 的路径依赖该列且其迁移被 except:pass 吞。

### W55 — STILL_OPEN

- **节**：H. 分片第三轮
- **符号**：`src/agent/trading_daemon.py:215-216 vs src/agent/risk_manager.py:39-40`
- **依据（命令 + 输出摘要）**：读 src/agent/trading_daemon.py:215-216 逐字 MAX_DRAWDOWN_HALT = 0.15 / MAX_SECTOR_PCT = 0.40（注释自称是 RiskManager 默认）；读唯一事实源 src/agent/risk_manager.py:39-40 self.max_sector_pct = risk_cfg.get(max_sector_pct, 0.40) / self.max_drawdown_halt = risk_cfg.get(max_drawdown_halt, 0.15)。⇒ 两份当前值相等（0.15/0.40），但无机制保证。
- **什么证据会推翻我**：若两处改为派生（字面量从 RiskManager 取）或加了两边相等的断言，则本条不成立。
- **判词**：⚠ 我复算了账本标『未核』的那一问：RiskManager 那份当前值与字面量相等 ⇒ 危害是『漂移无机制』，不是『当下不一致』。⛔ 别把本条读成现有 bug。

### K1 — STILL_OPEN

- **节**：二十四、09-20 追加
- **符号**：`docs/backlog-master-20260917.md:3061（§24 K1 行）`
- **依据（命令 + 输出摘要）**：读账本 §24（docs/backlog-master-20260917.md:3051-3067）：K1 判据逐字『至少覆盖「Alpha 因子月报 / Level-2 系列 / CogAlpha」三类正文』，状态 ⏳ 待办；同节 :3055-3057 覆盖度自陈『公众号全文 1 篇（19,146 字符）+ 百度摘要约 10 条 + 慧博标题 86 条（只有标题，正文付费墙不绕）』⇒ 三类正文未覆盖。
- **什么证据会推翻我**：若出现覆盖了那三类正文的落盘产物（如 docs/knowledge-gf-quant-sources.md 内逐篇正文摘录/对照表），则本条可关。
- **判词**：判据要求三类正文全量阅读，而现状仍是 1 篇全文 + 86 条标题 ⇒ 未达标。⚠ 这是外部阅读任务，我只能按仓库内落盘产物判。

### #154 — STILL_OPEN

- **节**：十七、09-18 凌晨追加
- **符号**：`src/agent/factor_library.py:compute_composite（:1275；校验 :1293-1294）`
- **依据（命令 + 输出摘要）**：读 src/agent/factor_library.py:1275-1300：compute_composite 签名 weights: list[int]，:1293-1294 if w not in (-1,1): raise ValueError(权重必须 ∈ {-1,0,1}, 得 {w})；:1287 if not any(w != 0 for w in weights): raise ValueError(…)。全仓未见任何『跨因子权重分配』实现（composite_definer.py:41 的 selection 是选股宽度、不是因子权重）。
- **什么证据会推翻我**：若出现按 IC / 波动率 / 市值等派生因子权重的分配器（或 compute_composite 接受非 ±1 权重），则本条不成立。
- **判词**：组合只能 ±1 等权/反号，无权重分配器。⚠ 该限制是本函数 docstring :1277 自陈的口径 ⇒ 就本函数是设计如此；本条记的是『分配能力缺失』，不是『该函数写错』。

### #147 — STILL_OPEN

- **节**：十五、09-18 凌晨新增编号
- **符号**：`src/web_server.py:_health_monitor（:1552 调度半）· :_spawn_daemon（:42，守护半已修）`
- **依据（命令 + 输出摘要）**：读 src/web_server.py：守护半已修 —— _health_monitor :1521-1530 if _daemon_instance is None: _spawn_daemon()（:42 唯一创建点 + 退避 :37-39，#74 修复）。调度半未修 —— :1552 if _scheduler_instance is not None: 才检查/重启，而创建点 :3050 _scheduler_instance = TradingScheduler() 落在 :3058-3059 except Exception as e: print(Scheduler: skipped) 里 ⇒ 构造失败则永久 None、无人重建。
- **什么证据会推翻我**：若 health_monitor 里 _scheduler_instance is None 也有重建分支（同 _spawn_daemon 模式），或 :3050 的 except 改成重试/留痕+重建，则本条不成立。
- **判词**：经典『半个修复』：同一段自愈里守护那半已按 #74 改成『None ⇒ 重建』，调度这半仍是旧形状『None ⇒ 整块跳过』⇒ 两条路径不对称。

### #151 — STILL_OPEN

- **节**：十五、09-18 凌晨新增编号
- **符号**：`src/agent/factor_env_map.py:env_map_one（:75）· MECHANISM_FAMILY（:47）`
- **依据（命令 + 输出摘要）**：python -X utf8: from src.agent.factor_library import FACTORS / from src.agent.factor_env_map import MECHANISM_FAMILY ⇒ len(FACTORS)=44 · len(MECHANISM_FAMILY)=32 · FACTORS−MECHANISM_FAMILY = 12 条 = [accrual_proxy, amihud_illiq, asset_growth, current_ratio, equity_growth, holder_change, idio_skewness, idio_vol, max_ret_20, operating_margin, quick_ratio, updown_vol_ratio]；反向差集 = []。代码侧 src/agent/factor_env_map.py:75 MECHANISM_FAMILY.get(factor, ) 无告警。
- **什么证据会推翻我**：若 env_map_one 对未登记机制族给出显式标记（同文件 :73 的 direction_defaulted 那种），或 MECHANISM_FAMILY 补齐，则本条不成立。
- **判词**：⚠ 数字已腐烂：账本写『因子 33 vs 登记 32，缺 holder_change』，现量是 44 vs 32、缺 12 条。静默返回空串那行未变；同文件对方向漏登记有显式标记、机制族没有。

### #139 — STILL_OPEN

- **节**：十四、09-17 深夜新增编号
- **符号**：`clean_trades.py（:10 的 DELETE / :6-7 禁调度闸）`
- **依据（命令 + 输出摘要）**：只读查询（mode=ro）：sim_trades WHERE executed_at LIKE 2026-08-10% = 0 行；sim_orders WHERE placed_at LIKE 2026-08-10 15:1% = 0 行；全表 sim_trades=342 行，最早可见 2026-08-11。脚本仍在：clean_trades.py:10 DELETE … LIKE 2026-08-10 15:14%，:6-7 有 FINAGENT_SCHEDULED 禁调度闸。
- **什么证据会推翻我**：若 08-10 那批成交行其实还在（换了个 executed_at 写法），则『已删』这一半不成立。
- **判词**：删除已执行且不可逆（实测 0 行），归因信息永久丢失 ⇒ 无修复动作。⚠ 可执行的一半（禁止入调度）已在 :6-7 落地 ⇒ 建议 lead 评估改判为『记录』（W30②/W35① 的系统性虚高）。

### 95 — STILL_OPEN

- **节**：审计 · 交易/执行
- **符号**：`trading_daemon.py:2237 / :70-vs-:74 / :2683 / :3554 · goal_ledger.py:81 · execution_ledger.py:60 vs constraints.py:287`
- **依据（命令 + 输出摘要）**：7 项逐项读码（子项清单在 docs/backlog-master-20260917.md:2072）：① trading_daemon.py:2237 qty = int(pos.available_qty or pos.total_qty or 0) 回退仍在 ⇒ 开；② trading_daemon.py:70 docstring whichever is tighter vs :74 max(floor, min(0.10, atr*1.5))（max 取更松）⇒ 开；③ goal_ledger.py:81-82 从人类可读 reason 正则取百分数、取不到则 chg=0.0 ⇒ 追高硬否决 :85 恒不触发（fail-open）⇒ 开；④ trading_daemon.py:3529 取 conf、:3554 conf += 0.05 只改局部，sig[confidence] 未写回（站位 sizing 在 :1581/:1745 读它）⇒ 开；⑤ trading_daemon.py:2683 _has_pending_buy 只判 status=pending，无年龄过滤 ⇒ 开；⑥ 已闭：execution_ledger.py:478 AND redeemed=0 已在；⑦ execution_ledger.py:60 _lot_size 返回 200/100（当整数倍用）vs constraints.py:287-291 get_board_lot_rule 返回 (200,1)/(100,1) ⇒ 两套仍在。
- **什么证据会推翻我**：若上列 6 处任一被改（回退去掉 / docstring 与 max 对齐 / 改读 sig[chg] / 写回 sig / 加年龄上限 / 统一手数实现），对应子项即不成立。
- **判词**：7 项里 1 项已闭（redeem_repos 双记）、6 项读码确认仍在。⚠ 该格只有一个总状态、无子项级标记 ⇒ 无法只关其中几条。

### 113 — STILL_OPEN

- **节**：审计 · 因子研究 / 学习（中低）
- **符号**：`src/agent/constraint_judge.py:612（已修）· src/agent/backtest_overfit.py:9/:155（残留 2 处）`
- **依据（命令 + 输出摘要）**：① 主线已修且落痕：src/agent/constraint_judge.py:612 逐字『Val 切分(前 70% 拟合视角 / 后 30% 验证) —— 09-17 修 #113: 原写「前60%/后40%」是 0.6 时代旧口径』。② 残留注释实测仍在：src/agent/backtest_overfit.py 里 60/40 恰 2 处（:9 docstring『Gate 3(单次 60/40)』、:155 注释『单次 60/40 切分可能漏判』）。③ 两段/三段口径另见 src/ml/trainer.py:682-683 train_end=int(n*0.6); val_end=int(n*0.8)（与该条讲的 constraint_judge 不是同一处）。
- **什么证据会推翻我**：若 backtest_overfit.py 那 2 处 60/40 被改（或确认它们描述的是历史口径而非现行切分），则本条可关。
- **判词**：『修两处 60/40』只落到一部分：主口径注释已改，backtest_overfit.py 仍 2 处写 60/40 且 git 未动过 ⇒ 半个修复，⛔ 不许 close。

### 116 — STILL_OPEN

- **节**：审计 · 因子研究 / 学习（中低）
- **符号**：`src/agent/memory.py:_validate_content（:369）· 调用点 :331-333`
- **依据（命令 + 输出摘要）**：子项①实测：src/agent/memory.py:369-387 _validate_content（bogus/stale 词表 + 零值资金流正则）返回 False 时，调用点 :331-333 logger.debug(Rejected bogus data: %s, …) + return -1 —— debug 级 ⇒ 默认不可见、且只返回 -1 无计数。其余子项（T+N 永久 WARN / 归因无 beta 分解 / 双计 dimension / trade_learner 单位与榜单错标）在该格未点名到符号，我按名字搜未定位到逐条对象。
- **什么证据会推翻我**：若拒绝路径改成 warning/带计数（或另有可见的丢弃统计），则① 不成立；其余 4 子项需先拿到点名清单才能判。
- **判词**：① 静默丢记忆读码确认（debug + return -1）。⚠ 该格是 5 个子项的聚合、未点名符号 ⇒ 我重跑不出 ②③④⑤ 的判据面，按『一个名字都没点 ⇒ 无法判定』处理。

### 82 — STILL_OPEN

- **节**：审计 · 守护/调度
- **符号**：`src/agent/trading_daemon.py:_tick（:564 唯一校验点）· :_execute_trading_cycle（:814）`
- **依据（命令 + 输出摘要）**：读 src/agent/trading_daemon.py：代际校验只有一处 —— _tick :564 if gen_at_entry != self._generation: … return（gen_at_entry 取自 :439）；而真正的下单在 _execute_trading_cycle（:814 定义，由 _tick :788/:792 调用），其内多处出网（:995 get_stock_quotes as_completed、:2201）与下单（:1871/:1974/:2102/:2242 place_order），全函数无 _generation 重校验（全文件 _generation 只见 :284/:338/:339/:346/:384/:385/:413/:439/:564）。
- **什么证据会推翻我**：若 _execute_trading_cycle 内在每次 place_order 前（或阻塞 I/O 后）重校验 self._generation，或 force_restart 另有机制阻断在飞的旧 tick 下单，则本条不成立。
- **判词**：代际校验确在采集块后一个点；其后整段（含全部下单点）无重校验。⚠ :560-563 注释声明这里是 08-25 幽灵单事故的修复 —— 就它覆盖的那一处成立，⛔ 不覆盖其后。

### 103 — STILL_OPEN

- **节**：审计 · 数据层
- **符号**：`market_data.db:fund_holdings（列清单，缺 pub_date）`
- **依据（命令 + 输出摘要）**：只读 PRAGMA（mode=ro）：fund_holdings 2,172,948 行，列 = [id,fund_code,fund_name,manager,stock_code,stock_name,ratio,shares,market_value,quarter,created_at] —— 无公告日/pub_date，只有采集时刻 created_at；fundamentals 表不存在（no such table）；fundamental_indicators 211,842 行有 pub_date。
- **什么证据会推翻我**：若 fund_holdings 补上公告日列（或改用另一张带 pub_date 的表），则 fund_holdings 这半不成立。
- **判词**：fund_holdings 半成立（只有 created_at=采集时间）：实测列清单 + 行数。fundamentals 半不成立（表不存在、另表有 pub_date）⇒ 本条只剩一半，⛔ 不许整条 close。

### 64 — STILL_OPEN

- **节**：审计 · 最高优先
- **符号**：`rollback_300438.py:main（:38 兜底常数 / :51 加现金）`
- **依据（命令 + 输出摘要）**：读 rollback_300438.py：:38 amount = sum(r[2] for r in trades) if trades else 19832.67；:51 UPDATE sim_portfolios SET cash=cash+? WHERE name=portfolio_2；:55-56 删除本次的 sim_orders/sim_trades。⇒ 重跑时 :31-35 的 trades 查询已被上次删除清空 ⇒ 走 :38 兜底常数 ⇒ 现金再加 ¥19,832.67。:6-7 只有禁调度闸（FINAGENT_SCHEDULED），无幂等/重跑闸。
- **什么证据会推翻我**：若脚本加幂等标记（或 :38 的兜底改为 0 / 抛错 / 先查是否已回滚），则本条不成立。
- **判词**：读码确认：重跑路径 = trades 空 ⇒ 用硬编码 19832.67 ⇒ 现金再加一次。手动重跑无任何拦截。

### 53 — UNDECIDABLE

- **节**：执行 / 稳定性
- **符号**：`market_data.db:sim_trades / sim_positions（净额口径 ≠ 0 的 symbol 数 = 0；持仓 0 行）`
- **依据（命令 + 输出摘要）**：只读查询（mode=ro）：sim_positions = 0 行；sim_trades = 342 行；按数量口径 GROUP BY symbol HAVING SUM(BUY qty)−SUM(SELL qty) <> 0 ⇒ 0 个 symbol（『26 只净额≠0』复现不出）。另读 AUDIT-S8.json#53（class D3/D9/D12）称两种口径都复现不出、且 sim_positions 空使判据空满足。
- **什么证据会推翻我**：若出现 26 只净额≠0 的 symbol（或该判据被换成非空满足的形状），本条即可判。
- **判词**：卡在：我复现不出症状（数量口径 0 个 symbol），而持仓表为空的零对象使『净额≠0 且无持仓』既不能证实也不能否证 ⇒ 判不了开还是闭。⚠ AUDIT-S8 的金额口径数字我是转述、未复跑。

### 57 — STILL_OPEN

- **节**：执行 / 稳定性
- **符号**：`src/replay/universe.py（:7-11 断言）vs src/agent/trading_daemon.py:_execute_trading_cycle（:867-868）`
- **依据（命令 + 输出摘要）**：读 src/replay/universe.py:1-19（模型自述），其 :7-9 逐字『_tick_counter += 1 在 _execute_trading_cycle 内 → 猎豹看到奇数 counter，%10==0 全量扫描落在偶数 → 750 轮转是鳄鱼(portfolio_2)行为，猎豹稳态只跑核心扫描』。而实盘 src/agent/trading_daemon.py:859 self._tick_counter += 1、:867 _full_phase = 0 if portfolio_name==portfolio_2 else FULL_SCAN_EVERY_N//2、:868 _is_full_scan = (_at % FULL_SCAN_EVERY_N) == _full_phase ⇒ 两账户各有一相位、猎豹也会命中全量扫描；:313-315 注释自陈『_tick_counter % 10 == 0 只有其中一个账户能命中，另一个永远轮不到全扫』。
- **什么证据会推翻我**：若 replay 宇宙模型已更新为『两账户各有相位的 750 轮转』（或猎豹确实不跑全量），则本条不成立。
- **判词**：我用实盘源码独立复核了 AUDIT-S8 那条：猎豹现码也会走全量（按 _full_phase 分相位），而 replay 模型仍断言『猎豹只跑核心扫描』⇒ 该模型作废 ⇒ 用它的 replay 回测测不到这个行为变更。

### 33 — ALREADY_FIXED

- **节**：未接线项（记忆库挖出）
- **符号**：`src/agent/factor_registry.py:VERDICT_TO_STATE（:359，含 VERDICT_NARROW: OBSERVING）`
- **依据（命令 + 输出摘要）**：提交 3f2b519（2026-09-19 20:36，git merge-base --is-ancestor 3f2b519 HEAD 为真）『feat(factor): F3 B/C 翻转维度单一事实源 + F2 verdict→registry 映射』；git log -S VERDICT_NARROW -- src/agent/factor_registry.py 与 -S NARROW_OBJECTS_OBSERVED 首次命中都是它。代码现况：factor_registry.py:353-359 有 VERDICT_NARROW 且 VERDICT_TO_STATE 含 VERDICT_NARROW: OBSERVING；:395 有 if verdict == VERDICT_NARROW: 分支。
- **什么证据会推翻我**：若映射只存在于常量而 record_verdict 实际不消费它，则本条不成立（我未逐行走 record_verdict 的写库路径）。
- **判词**：『无映射』这一前提已被推翻：映射 + 分支都在，由 09-19 提交 3f2b519 引入。⚠ 残留是另一件事（NARROW_OBJECTS_OBSERVED=0 的零对象 + :349 自陈 record-only/未接线 ⇒ 设计如此），⛔ 不并进本条。

### 119 — STILL_OPEN

- **节**：根脚本 · 其余
- **符号**：`scripts/optimize_db.py:main（:157-160）· optimize_database（:127 VACUUM 无 except）`
- **依据（命令 + 输出摘要）**：读 scripts/optimize_db.py:main（:137-182）：for db in dbs: stats = optimize_database(db)（:157-160）无 try/except；被调函数里 conn.execute(VACUUM)(:127) 只被 try/finally 包着（:97/:130-131，无 except）⇒ 单库 database is locked 会穿出 main ⇒ 后续库不再处理。对侧 vacuum_db.py 不是这样：vacuum() 内 :40-46 逐个 except（OperationalError/locked + 通用）⇒ 不中止。
- **什么证据会推翻我**：若 main 的循环体加了 per-db try/except（或用 vacuum_db 那种形状），则本条不成立。⚠ 我只读码 + 比较两脚本形状，未构造锁实跑。
- **判词**：optimize_db 那半成立（单库锁失败穿出 for ⇒ 中止全部），vacuum_db 那半不成立（逐库 try/except）⇒ 本条是『两脚本里的一个』，⛔ 别按『两个都坏』读。

### 123 — STILL_OPEN

- **节**：根脚本 · 其余
- **符号**：`docs/backlog-master-20260917.md:2384（三个数）· AUDIT-S8.json#123（另一个口径）`
- **依据（命令 + 输出摘要）**：我按自己的口径复算（口径：仓根 *.py + scripts/*.py 前 4000 字符内正则命中）得到 readiness/ready-check 命中 1 · money-flow 命中 44 · backfill 命中 71 —— 与账本的 6/5/7 和 AUDIT-S8 的 38/7/12 都不同 ⇒ 该数随口径剧烈变化，账本那三个数在任一给定口径下都复现不出。
- **什么证据会推翻我**：若把判据改成一条带口径的派生命令（并按它点名到文件）且据此删除，则本条可关；否则下一轮还会照 6/5/7 去核。
- **判词**：方向成立但数量不可复算：三种口径三个答案（6/5/7 · 38/7/12 · 我的 1/44/71）⇒ 真残余是『判据腐烂』。⚠ AUDIT-S8 说『一个名字都没点 ⇒ 判不了删干净没有』，我认同并实测了不可复算。

### 12 — UNDECIDABLE

- **节**：真待办 · P1（可观测性 / 静默累积）
- **符号**：`scripts/data_source_registry.py:panda_data（:119-131，status=blocked）`
- **依据（命令 + 输出摘要）**：查了：scripts/data_source_registry.py:119-131（panda_data 条目）—— :122-126 逐字记『09-16 实测: init_token 登录 OK, 但 get_stock_daily/get_future_daily/… 全报「API访问权限不足」→ 0 数据模块。数据模块…需单独购买』、:127 scripts: []（未接线）、:130 status: blocked；另 docs/data-source-map.md:53/:151-155、docs/daily-source-pull-plan.md:20/:57/:84 亦记『0 模块/需购模块』。
- **什么证据会推翻我**：若用户已购买模块并在某处更新（registry status 改 active / scripts 非空 / 新增取数脚本），则本条不成立。
- **判词**：卡在：『买没买』是用户侧事实，离线无从核。仓库侧一切记录（status=blocked + 三份文档）都与『未购买』相容，但那只证明『没人回写变更』，不证明世界没变。

### 18 — STILL_OPEN

- **节**：真待办 · P1（可观测性 / 静默累积）
- **符号**：`src/cli/app.py:schedule run-daily（:90 标记写入；无回收方）`
- **依据（命令 + 输出摘要）**：实测盘上：<EXCLUDED_DATA_ROOT> 下 .pipeline_done_* 共 44 个，最后一个 = .pipeline_done_2026-09-09_post（mtime 1788937564）⇒ 与账本『停在 09-09』一致。写者 src/cli/app.py:90 marker = marker_dir / (.pipeline_done_ + dt + _ + _session)。全仓搜 pipeline_done 无任何清理/回收代码：唯一另一处是 check_fetch_status.py:74 的只读 glob。
- **什么证据会推翻我**：若出现清理这些标记的代码（或该机制被移除），则本条不成立。
- **判词**：标记实测停在 09-09（44 个文件，最后一个 09-09_post），且全仓无回收者 ⇒ 只增不减的残留机制。⚠ 『为何停』（CLI 三个计划任务 Disabled）我是转述 CLAUDE.md，未独立核。

### 25 — STILL_OPEN

- **节**：真待办 · P2（研究/接线）
- **符号**：`src/agent/composite_definer.py:CompositeSpec.selection（:41）· src/agent/factor_backtester.py:backtest_composite（:1451）`
- **依据（命令 + 输出摘要）**：读 src/agent/composite_definer.py:41 selection: float = 0.10（:77/:88 透传）；src/agent/factor_backtester.py:1451 selection: float = 0.10（:1510/:1546 同）；权重侧见 src/agent/factor_library.py:1293-1294 只接受 ±1/0 ⇒ 组合＝等权。全仓未见市值权/逆波动率权的实现。
- **什么证据会推翻我**：若出现非 0.10 的 selection 或按市值/波动率加权的组合路径，则本条不成立。
- **判词**：两处 selection 均仍写死 0.10，权重侧只支持 ±1/0 ⇒ 等权 + 固定选宽都在。⚠ 本条与 #154 指向同一处权重限制（同对象，建议合并核对）。

### T4 — STILL_OPEN

- **节**：🔴 交易/执行路径 专项
- **符号**：`src/simulation/portfolio.py:PaperPortfolio.__init__（:131 return 早于 :133）· src/agent/trading_daemon.py:1996（吞异常 :2002-2003）`
- **依据（命令 + 输出摘要）**：实测复现（项目解释器 Python311，临时库）：PaperPortfolio(use_sqlite3=True, name=li3_probe, db_path=<temp>) ⇒ hasattr(pf,_session) = False、_session in vars(type(pf)) = False、取属性抛 AttributeError: PaperPortfolio object has no attribute _session（实例 __dict__ 只有 _conn）。源码：src/simulation/portfolio.py __init__ 在 :88 if use_sqlite3: 内 :131 return，而 self._session 在 :133 才赋值。调用点现位于 src/agent/trading_daemon.py:1996（原记 :1743，已漂 +253），它在 :1932 with PaperPortfolio(use_sqlite3=True, name=pf_name) 内，且被 :2002-2003 except Exception as e: logger.debug(Auto-prune %s: %s, …) 吞掉。
- **什么证据会推翻我**：若 __init__ 在 sqlite 路径也给 _session（或调用点改成 sqlite 路径的接口），则本条不成立。
- **判词**：两向都实测：sqlite 路径确无 _session（临时库复现 AttributeError），且调用点就在该路径的 with 块里、异常被 debug 吞 ⇒ 该行永不执行成功、且静默。

### E2 — STILL_OPEN

- **节**：🔴 守护/调度 专项
- **符号**：`src/agent/trading_daemon.py:_tick（:564）· :_execute_trading_cycle（:814-2242）`
- **依据（命令 + 输出摘要）**：与 82 同一条、同一处源码，我独立读过：src/agent/trading_daemon.py:_tick :564 是唯一代际校验点；下单集中在 _execute_trading_cycle（:814，由 _tick :788/:792 调用），其内 place_order 见 :1871/:1974/:2102/:2242，全文件 _generation 命中仅 :284/:338/:339/:346/:384/:385/:413/:439/:564。
- **什么证据会推翻我**：若交易周期内在下单前重校验代际（或旧 tick 被另一机制阻断），则本条不成立。
- **判词**：与 82 同源同证；本行只是 §九 的另一份记录 ⇒ 我判为『两个编号同一对象』，⛔ 不当作两条独立缺陷计数。

### A27 — STILL_OPEN

- **节**：🚧 活动挂起项
- **符号**：`scripts/defect_claim_gate.py:_CLAIM（:52）· :576（无极性过滤）· _freeze_negated（:295，仅冻结闸）`
- **依据（命令 + 输出摘要）**：读 scripts/defect_claim_gate.py：:52 定义 _CLAIM = (缺陷, 故障, 停摆, 失效, 死代码, 死分支, 坏了, 异常停, …)；:576 claimed = [w for w in _CLAIM if w in text] —— 全文无任何否定/极性问题过滤（claimed 只在 :651 判空、:678 拼消息）；_freeze_negated（:295）只服务冻结闸 _freeze_claim（:454-455）。⇒『本轮无新增缺陷』仍会被主缺陷闸命中。
- **什么证据会推翻我**：若主缺陷闸在命中前加了否定相邻判据（照 _freeze_negated 先例，且双向夹逼『确有缺陷仍须红』），则本条不成立。
- **判词**：极性盲在主缺陷闸上仍在（读码 + AUDIT-S1.json#A27 独立同结论）。⚠ 与冻结闸不对称：那半边 09-23 已有 _freeze_negated。

### A71 — STILL_OPEN

- **节**：🚧 活动挂起项
- **符号**：`docs/backlog-master-20260917.md:266（A71 行；残留见其 ⑤）`
- **依据（命令 + 输出摘要）**：读账本 A71 行（docs/backlog-master-20260917.md:266）：正文 ①②③④⑤ 逐条列出，残留自陈两项 —— ⑤『vs_best_single 增量【未完成】（backtest_composite 那条路 OOM）⇒ 不得读成「无增量」』与『裸 Sharpe 未报』；③ 注明 factor_units ③ 不是现成仪器（差三处）。状态格 = ⏳ 待办（2026-09-24 登记）。
- **什么证据会推翻我**：若 vs_best_single 增量跑出结果并落盘（或该残留被明确判为不做并写明理由），则本条可关。
- **判词**：残留点名且未做（vs_best_single 未完成 / 裸 Sharpe 未报）⇒ 仍是活待办。⚠ 它是研究记录式条目、无二值判决（正文自陈），⛔ 我没有验证其任何数字。

### A80 — STILL_OPEN

- **节**：🚧 活动挂起项
- **符号**：`src/agent/factor_backtester.py:COVERAGE_SPARSE_MIN（:150，值=0.03；条款注释 :1039-1051）`
- **依据（命令 + 输出摘要）**：读 src/agent/factor_backtester.py:150 COVERAGE_SPARSE_MIN = 0.03（5%→3% 已改）与 :1039-1051 的审查条款注释；docs/decision-coverage-floor-20260919.md:7 逐字『审查条款（到期必须重评，⛔ 不许静默固化）：有效期至 2027-03-31，或下一个 NARROW 因子通过时间门禁，先到者』。
- **什么证据会推翻我**：若条款被重评并落盘（或 2027-03-31 到期后处理），本条才可关。⚠ 这个方向不是缺陷消失，而是条款被提前执行。
- **判词**：设计如此（带有效期的裁决），⛔ 不许当普通待办关（关掉=销毁提醒，K14）。我实测值仍是 0.03、条款仍在代码注释里 ⇒ 按登记状态活着，未到期。

## 我认为 lead 给的输入/判据可能有错的地方（附实测）

1. **`.githooks/pre-commit` 才是本仓的钩子**（`git config core.hooksPath = .githooks`），而 `.git/hooks/` 下只有 `*.sample`。H1 那条的整条因果链只有读 `.githooks/pre-commit` + `scripts/audit_write_paths.py` 才能判 —— 若有人只看 `.git/hooks/` 会得出『本仓没有 pre-commit 钩子』的相反结论。
2. **输入 desc 的行号已漂**：T4 记 `trading_daemon.py:1743`，实际在 `:1996`（+253）；H1/W7 引的 `backlog:4239` 实际在 `:4234`（-5，与 W38 记的『#163 修复删了 3 行』同向）。⛔ 按编号/行号回溯会取到错行 —— 我全部用**符号名**定位。
3. **输入里多条的数字已腐烂**：#151 记『因子 33 vs 登记 32，缺 holder_change』→ 实测 **44 vs 32，缺 12 条**；#170 记的差集仍对，但 FACTORS 侧差 12（原文未给）。⇒ 建议此后判据写**派生命令**，别写数。
4. **两条 `UNDECIDABLE` 是输入本身不可判，不是我偷懒**：`53`（判据在 `sim_positions` 空表下**不可否证** —— 我按数量口径复现出 0 个 net≠0 的 symbol，测不出症状也关不掉）；`12`（PandaData『买没买』是用户侧事实，离线只能证明仓库记录仍写 `blocked`）。
5. **一片里 4 条应当改判为「记录/设计」而非待办**：#139（删除已执行、不可逆，可动的一半『禁入调度』已在 `clean_trades.py:6-7`）· A71（研究记录，无二值判决）· A80（带 **2027-03-31** 有效期的审查条款，关掉=销毁提醒）· W55（两份阈值**当前相等**，危害是『无机制保证不漂移』，⛔ 不是现有 bug）。这 4 条会长期挂在『未收口』里，正是 W30②/W35① 实测的系统性虚高。
6. **两处「半个修复」值得单列**：#147（守护半已按 #74 改成 `None⇒重建`，调度半仍是 `None⇒跳过`）· #119（`optimize_db` 会中止全部，而 `vacuum_db` **不会** —— 逐库 try/except 已在）。⛔ 别按『两个都坏』读。
7. **两处同一对象两份编号**：`82` 与 `E2` 是同一处（`trading_daemon.py:564` 唯一代际校验点）；`#154` 与 `25` 指向同一处权重限制（`factor_library.py:1293-1294`）。⛔ 不宜按两条独立缺陷计数。
8. **W7 的『改注释』那半已完成**（`tests/test_tick_path_network_registry.py:87`，提交 `74140f0`，∈HEAD）⇒ 若 lead 的表里 W7 仍是『全未修』，那半要订正；但**机制那半确实没做**（同文件 `:88-89` 自陈另 19 条注释未核）⇒ 我判仍开。