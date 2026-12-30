# 未收口分类 · 分片 slice4（2026-10-03）

> 口径 = `classify-criteria-20261003.md`（派片前冻结）。
> ⛔ 本片**只读**：未改任何文件、未写库、未提交（本文件除外，由队长指派落盘）。
> 置信三值：`一手`（我自己读过那个文件/跑过那条命令）· `转述`（只读了账本格内的话）· `未核`。

| id | class | 判据一句话（含被指对象的名字） | 置信 |
|---|---|---|---|
| 72 | CLOSEABLE | 对象 = `watchdog.bat` 的重启预算（`watchdog_ctl.py::budget`/`pace`）：一手见 `for /f … "%CTL%" budget` + `call :pace`（fail-closed，:127/:136-143），文件 mtime 09-26 18:20 而活进程正是 `cmd /c …watchdog.bat __hidden__`；近两日 `logs/restart_and_verify_*.log` 各 22 行（风暴期 ~190 次/分）⇒ 审计 K1「未部署」的理由已假 | 一手 |
| 77 | OPEN | 对象 = `watchdog.bat` 的两条重启路径：一手 `grep -c post_market watchdog.bat` = **0**，仍不看 `_post_market_running` ⇒ 盘后窗口无上界未修 | 一手 |
| 86 | OPEN | 对象 = `execution_ledger.py::_dividend_tax_rate` 那条 `gross→tax→net`（一手，只扣 1 次）与 `corporate_action.py` 的「税前」口径并存；「是否双扣」取决于 `cash_div` 列本是否税后 ⇒ 需一次 tushare 只读实测（未跑） | 转述 |
| 89 | OPEN | 对象 = `risk_manager.check_market_breadth` 零生产调用者（一手：唯一调用点是 `scripts/_test_lastmile.py`，`panic_mode` 无生产置 True 路径）⇒ 恐慌保护从未生效，「是否接线」未裁 | 一手 |
| 95 | OPEN | 7 项合一行：一手复核子项①（`trading_daemon` 止损 docstring 已与 `max(floor,min(0.10,…))` 一致）＋「`_lot_size` 全仓仅 1 处定义」已修；但「追高闸 fail-open／挂单永久阻塞／`redeem_repos` 双记」三项仍未定位 | 一手 |
| 126 | OPEN | 对象 = `pending_orders` 的 `failed` 终态无回收路径；一手：`failed=0` 且 149 行 `retry_count` 全 0、notes 无「失败」⇒ 是空满足；修法（有年龄上限的保留策略＋计数告警）属新机制、`MECH_FROZEN` 未解冻 | 一手 |
| 127 | OPEN | 「读状态失败⇒静默返回默认值」这一类未治：一手 `frequency_engine.py` 仍有 `except Exception: return 0.02`（≈:329-331）与 `return 0.5`（≈:343-345） | 一手 |
| 103 | CLOSEABLE | 两半都已落定：fund_holdings 半 = `consensus_pool.py` docstring 自陈的**设计约束**（用法定披露截止日保守对齐）、fundamentals 半被推翻（一手 `fundamental_indicators.pub_date` 179,330 行）⇒ 无可执行的活，格亦已订正 | 一手 |
| 106 | OPEN | 6 子项：一手可核 `tests/test_exchange_prefix_census.py` 在，但子项②`datalen=500` 静默截断、⑤北交所地址仍在（K5 只修了部分） | 转述 |
| 112 | OPEN | 对象 = `factor_backtester._load_industry` 读 `stocks.industry_sw_l1` **当前快照**（一手），全库无行业历史表 ⇒ P0 PIT 泄漏仍缺真修法（带生效日的历史表） | 一手 |
| 115 | OPEN | `_UTIL_TOL` 族已带回归锁、`COOLDOWN` 族仍待办（审计 K5 半个修复）⇒ 未收口 | 转述 |
| 116 | OPEN | 5 子项聚合：一手可核 `memory_auditor.check_tn_backfill` 在、`attribution.py` 无 beta 分解；其余 3–4 子项仍未定位 | 一手 |
| 119 | OPEN | 一行两脚本行为**相反**（`optimize_db` 中止全部 / `vacuum_db` 逐库隔离）⇒ 审计要求按脚本拆行；且计划任务（下次 10-04 02:00）未验证 | 转述 |
| 121 | OPEN | 对象 = `launch_backfills.py` 的 `WAIT_PIDS = [27416, 2516]`（一手 :19）等两个**已消失**的 PID ⇒ 指向空处；处置（删脚本 / 修判据）需用户点名 | 一手 |
| 123 | OPEN | 对象 = 死/重复脚本群：判据要换成派生命令（`scripts/_dead_scripts_census.py` 在），但「删不删」是用户决定、D13（哪些已删）未判 | 一手 |
| #148 | OPEN | 与 `#112` **同一对象**（行业分类无 PIT）：一手 `_load_industry` 读当前快照；真修法仍缺带生效日的历史表 | 一手 |
| #152 | OPEN | 三处死因子登记（`DEAD_EVIDENCE` 28 / `factor_graveyard.DEAD_BUY_SOURCES` 6 源名 / `factor-resurrection-registry.json` 32 条）**语义层级不同、无同步无校验**，且「一致」在层级不同时不可判定 ⇒ 先要定「比对到哪一层」 | 一手 |
| #160 | OPEN | 对象 = `sina_learner.learn_from_news` **零调用者**（一手：全仓只有定义处）⇒ 新闻→学习通道是断的；但 (a) 盘点未做、(c) 结论待用户裁 | 一手 |
| #213 | OPEN | 对象 = `policy_position._rolling_net()`→`policy_mult`（一手：读 `observation_policy_events`、`ROLLING_DAYS=7`）；裁决=不清、自然出窗，**自带未来核对点 2026-10-08（net 应回 0）** | 一手 |
| #163 | OPEN | 对象 = `_llm.chat` 各调用点的 `max_tokens`：一手复现 **14 个真实代码位点**仍 200–600（另 4 条是注释），且 2026-10-02 20:01 两笔仍 `finish_reason='length'`+空正文 ⇒ 故障在活路径上复发 | 一手 |
| A131 | OPEN | 对象 = `LLMClient(...)` 的 `task=` 传播：一手 14 个构造点里 **6 带 `task=` / 8 不带**（`web_server.py:2212`、`cli/app.py:226` 属现行路径），`memory.py::consolidate_weekly` 已按次传（一手），但 10-02 20:01 两行仍 `task=NULL` ⇒ 未修完 | 一手 |
| #80 | OPEN | 对象 = `scheduler._stuck_events` 的 24h 尘封：一手 `self._started_at`（:449）已改成「只尘封上个进程的」并在 `_stuck_events`（:955/:1008）用上，但**改了文件≠生效**（web_server 未重启），且「上个进程留下的 `running` 永远不报」是未裁的设计选择 | 一手 |
| #199 | OPEN | 对象 = `watchdog.bat` 的单实例守卫（心跳新鲜度启发式）：一手进程扫描 **恰好 2 个**（`cmd watchdog.bat __hidden__` + helper `watchdog_ctl.py pace 60`）⇒「并存」今日不复现且「风暴」已有 `budget` 网，但「守卫形状是否改 PID 归属」未裁 | 一手 |
| #201 | REBUILD | 对象 = `stocks.is_st` 列**恒 0**（一手：`is_st>=1` = 0 行、NULL 916），全仓 ~12 处读它的闸都是死的 ⇒ 要让它重新工作（回填真值 **或** 改名字前缀＋建 `is_st(symbol, as_of)`） | 一手 |
| #202 | REBUILD | 对象 = `src/ml/minute_collector.py::minute_key = now.strftime("%Y-%m-%d %H:%M")`（一手 :270/:312）**仍在造无秒行** ⇒ 同一列两格式（一手 19,023,843 行 / 无秒 8,549,620 / 并存 778,222），写者回归＋需迁移去重口径 | 一手 |
| #206 | OPEN | 对象 = `generated_factors/generation_audit.jsonl` ＋ `generation_state.json`：一手该流水仍 **11 条 / mtime 09-12** 未再产出，state 文件在但 `trial_index=None`、`prompt_summary=""` ⇒ 判据空满足，等下一次真跑 | 一手 |

本片 26 条：REBUILD 2 / OPEN 22 / CLOSEABLE 2

⚠ **条数口径**：作业单写「27 条」，但其清单里实际只列了 **26** 个 id（72/77/86/89/95/126/127/103/106/112/115/116/119/121/123/#148/#152/#160/#213/#163/A131/#80/#199/#201/#202/#206）。差 1 我核不出是哪一个，按 26 交。另：「NEWITEM ⛔ 不适用于本片」已遵守（`#213` 虽是 09-30 新号，但已在账本行内，按行分类）。

## 疑似新立项（本片 incidental 发现，⛔ 未改任何文件/库）

1. **20:00 晚间路径的 LLM 调用既没传 `task=` 又仍在空返回**（一手，只读 `market_data.db::llm_calls`）：`2026-10-02 20:01:14`（prompt 182 / resp 0）与 `20:01:33`（prompt 243 / resp 0）两行，`task=NULL`、`finish_reason='length'`、`empty_content=1`、`model=deepseek-flash`。⇒ ① `A131` 已修的 4 处**没有覆盖**这条路径（正是它边界㈢说的「`web_server`／`cli` 属现行路径、留给下一个人」，但**账本里没有一行点名这两处**）；② 与 `#163` 09-25 的「归不到主」那条 `20:00:36(prompt=182, resp=0)` **prompt 长度逐字相同** ⇒ 同一调用点在 10-02 复发。⚠ 2026-10-02 按本仓日历是假期，仍有人在发 LLM 请求，值得一并核。建议：单列一行，或把它写进 `A131` 的写面边界。
2. **审计对 `#126` 的机制断言在当前树上不复现**（一手）：`AUDIT-S4#126` 逐字说「写 `failed` 的那条路（`_handle_exec_failure`）在第一个 SELECT 就抛 `no such column` 并被吞 ⇒ 订单留在 `pending`」；而一手读 `src/simulation/async_orders.py` 的失败处理（首条 SELECT 是 `COALESCE(retry_count,0)`，列存在）、且 `pending_orders` 149 行 `retry_count` 全 0、notes 无「失败」⇒ **是「从未失败」不是「写了写不进」**。⇒ 要么这条已被悄悄修好（账本无记），要么审计那条断言当时就错。建议 `git log -S` 后再定。
3. ⚠（卫生，低置信）`#163` 那一行（`docs/backlog-master-20260917.md:2846`，26,910 字节）格内**混进了与 `max_tokens` 无关的长篇**（负控/短期反转/size/amihud 打乱、arXiv 因子闭环讨论）；全库 `grep 负控` **只命中这一行** ⇒ 疑似一段别处调研被 append 进了 `#163` 的格。**是否有意未核**，只登记不动。

⚠ 附带一条数字漂移（供 `#201` 判据用）：该行判据列写的 `is_st=0 7709 / NULL 908` 已过期，一手实测 **7713 / 916 / `is_st>=1`=0**（`stocks` 在涨）⇒ 判据应写成「`is_st>=1` 恒 0」而非固定行数。
