# TRIAGE G3 —— 未收口 29 条

> 分片：SEC19 · SEC21 · SEC22 · SEC23 · SEC24 · SEC25
> 作业口径：`logs/tmp_handoff/TRIAGE_BRIEF.md`；取数：`logs/tmp_handoff/open_by_section.md` + 账本 `docs/backlog-master-20260917.md`（§三/P0·P1·P1可观测性·P2 在 :1891-1919，§十 编号总表在 :2145-2229，§SEC19 T 表在 :2056-2070）
> 全程只读：库连接一律 `sqlite3.connect("file:...?mode=ro", uri=True)`；无 git 写；未改账本/代码/记忆。
> ⚠ 本片产出物**只有本文件**。（中途误写过一个 `logs/tmp_handoff/_g3_dump.txt`，已 `rm` 删除，未留痕。）

## A. 汇总（与逐条表逐项相加一致）

**T-闭 0 · T-幽 10 · T-设 3 · T-真 12 · T-裁 4 · T-核 0 ⇒ 合计 = 29** ✓（= 分配数）

一句话总览：本片 29 条里 **17 条（T-幽 10 + T-设 3 + 部分 T-真）的账本状态已过期或前提不成立**；真正需要动手的 **12 条 T-真**，其中 **P0/P1 级只有 4 条**（SEC21-ID1 · SEC22-ID6 · SEC23-ID10/ID16/ID18）。SEC19 三条（T4/T7/T9）**代码层全部实测成立**，但 T7 生产影响面 = 0。

## B. 建议状态变更表（供队长机械应用）

> ⚠ 单元格内容**不含竖线字符**（需要时写作 U+007C）。首标记只用账本已在用符号（`✅` `⏳` `🚧` `设` `开` `未`）。

| ID | 现首标记 | 判类 | 建议新首标记 | 一句话依据 | 出处（sha / 文件:符号名 / 命令） |
|---|---|---|---|---|---|
| T4 | 未 | T-真 | 未（保持） | 实测成立：`PaperPortfolio.__init__` 在 sqlite3 分支 `:131 return`，`_session` **只在 `:133` 赋值** ⇒ daemon `:1996 pf._session.commit()` 必抛 AttributeError，被 `:2002 except` 的 `logger.debug` 吞掉 ⇒ 其后 `:2001 _redeploy_cash` 不可达 | `src/simulation/portfolio.py:131` vs `:133`；`src/agent/trading_daemon.py:1996` `:2001`；`grep -n _session src/simulation/portfolio.py` ⇒ 赋值仅 :133 |
| T7 | 未 | T-真 | 未（保持） | 实测成立**但生产影响面=0**：`strftime("%Y%m%d")` 比 ISO 列 ⇒ 3 天全 0 行 ⇒ ratio=0 ⇒ days_below=3 ⇒ panic 锁存；⚠ 全仓唯一调用方是手工脚本 | `src/agent/risk_manager.py:369` `:376` `:380-386`；实库 `SELECT DISTINCT date FROM stock_daily ORDER BY date DESC LIMIT 3` ⇒ `2026-09-24/23/22`（ISO），`date='20260924'` ⇒ **0**、`date='2026-09-24'` ⇒ 7069；`grep -rn check_market_breadth` ⇒ 定义 + `scripts/_test_lastmile.py:35` |
| T9 | 未 | T-真 | 未（保持） | 实测成立：daemon **豁免** T+0 ETF（511/513/518），而 sqlite 卖路径**无条件**卡 `available_qty` ⇒ 当日回转被拒；且该失败分支**无 else**（静默丢弃） | `src/agent/trading_daemon.py:1631` `:1633-1634`（`is_t0_etf` 豁免）vs `src/simulation/portfolio.py:639`；`awk 'NR>=1900 && NR<=1975'` 内无 `else`／无 `_log_gate_rejection` |
| 1 | 🚧 | T-真 | 🚧（保持） | 实测**仍在复发**：09-24 当日 **0** 行；09-23 仅 **8** 个 factor（09-22 为 12）；治本补丁 3（跨进程锁）**文件不存在** | `observation_factor_pnl` 实查：`GROUP BY date` ⇒ `09-23=8 / 09-22=12 / 09-21=12 …`；`date='2026-09-24'` ⇒ **0**；`ls src/utils/job_lock.py` ⇒ No such file |
| 2 | 开 | T-裁 | ⏳ | 前提已变：P0-2 的下一步**不是写代码**，是**从 A53 给的 29 条候选字段里选**（A54 §E 已列为「用户裁决」）；另依赖 PandaData（见 ID 12） | 账本 A54 `:196` §E 逐字「#352 的 29 条字段取哪几条 ｜ 用户裁决 ｜ ⏳ 待办」；A53 `:244` §④；`git diff HEAD -- src/agent/factor_generator.py` ⇒ **空**（「相对 HEAD 仅 1 行」已提交） |
| 3 | 开 | T-幽 | ✅ | 前提**已死**：scheduler **已有** theme/limitup 两条目，且两张表都在写 | `src/agent/scheduler.py:72` `("zzshare_semantic", time(18,30))` · `:81` `("mairui_ztgc", time(18,40), "mairui涨停池(T+1)")`；实库 `limitup_pool_mairui` ⇒ 100567 行 / max `2026-09-23`；`observation_ths_hot` ⇒ max `2026-09-24` |
| 4 | 设 | T-设 | 设（保持） | 有意：`seed()` **唯一调用方是 CLI**（`:439-440`），且本模块 docstring 自陈 `factor_registry.state` **没有任何行为消费者** ⇒ 自动同步只改一张无消费方的表 | `src/agent/factor_registry.py:250` `:439`；module docstring `:26-32` 逐字「`factor_registry.state` **没有任何行为消费者**」；账本 P0-4 自写「**有意为之**，但需排期决定」 |
| 5 | 开 | T-裁 | ⏳ | A53 已**定案为「拆名」**（时序维翻号已被 PBO 吸收、干预轴维走 `_gate5_signflip`）；残留 ① 明写待用户裁 | 账本 A53 `:244` 逐字「**禁止再用裸词「翻号」**」+「①「翻号」是否按他建议落到「PBO + Prob[OOS<0]」…（我倾向采纳）…用户裁决」；`src/agent/constraint_judge.py:500-517`（软闸 docstring） |
| 6 | 开 | T-真 | 开（保持） | 实测成立：`t3_band.py` **全文无 INSERT** | `grep -n "INSERT" src/agent/t3_band.py` ⇒ 0 命中；`select_t3_candidates` 定义在 `:36` |
| 10 | 开 | T-真 | 开（保持） | 实测成立：无 launcher、无计划任务、preflight 跑的也不是 7c | `ls *.bat *.ps1` 无 daily-check；`schtasks //query //fo CSV` 的 FinAgent 任务表**无** daily-check；`scripts/preflight_0730.bat` → `preflight_0730.py`，其 `grep consistency` ⇒ 0；`src/agent/scheduler.py:43-94` 无该项 |
| 11 | 开 | T-幽 | ✅ | 已修（A22，09-23）且用户 09-25 裁「按实质判已解、可关」 | `scripts/check_pending.py:539 check_source_expiry()`（内调 `data_source_registry.check()`）与调用点 `:839`；账本 A22 `:248` 逐字「⭐ 2026-09-25 用户裁决「按实质判已解、可关」」 |
| 12 | 开 | T-裁 | ⏳ | 采购决策属用户；⚠ 我**未核**当下模块数（需登录 API） | 账本 P1-3 `:1911` 「panda_data 登录 OK 但 **0 模块**」+ `docs/pandadata-gap-shortlist.md`；`grep -rn "panda_data" src/` 无消费方 |
| 13 | 进 | T-幽 | ✅ | **已跑完**：88/88 品种，56633983 根 | `scripts/_pull_all_futures_minute.log` 末行逐字「[15:50:36] 完成: 56633983 根, 耗时 167.6min」（09-19）；实库 `futures_minute` ⇒ 56632579 行 / 88 symbols / max collected_at `2026-09-19T15:50:34` |
| 14 | 开 | T-裁 | ⏳ | 「无人消费」**仍成立**（0 消费者），但动作是**立项决策**；⚠ 账本数字已过时 699 万 → **5663 万** | `grep -rn futures src/agent/factor_backtester.py` ⇒ 0；`factor_library`/`factor_env_map` 无 futures 因子；实库行数见 ID13 行 |
| 15 | 开 | T-幽 | ✅ | 前提「空表 0 行」**已死**：现 2 行（均 09-23），写方在活路径上 | 实库 `observation_policy_events` ⇒ 2 行；写方 `src/data/policy_position.py:138 INSERT OR IGNORE`；活调用链 `src/agent/trading_daemon.py:663 get_policy_multiplier` |
| 16 | 开 | T-真 | 开（保持，**缩小范围**） | 4 项里 **3 项已追上**，只剩 `plate_boom` 仍落后（max `2026-09-22`，缺 09-23/09-24） | 实库实查：`observation_plate_boom` max `09-22` ｜ `observation_daban_opportunity` max `09-24` ｜ `observation_seal_quality` max `09-24` ｜ `observation_sentiment` max `09-24` ｜ `observation_overseas_macro` **4 行** max `09-24`（账本原写「仅 1 行 09-12」） |
| 17 | 开 | T-幽 | ✅ | 前提**证据不足**：全序列方差本就极大（3~553），09-16 的 67 **在常态带内**，且近两日 411/329 说明写方活着 | 实库 `pre_gate_signals` 全序列（09-01 起）：283 · 47 · 205 · **3** · 80 · 133 · 553 · 286 · 289 · 161 · 318 · **67** · 155 · **40** · **5** · **37** · 411 · 329 |
| 18 | 开 | T-真 | 开（保持） | 实测成立：标记停在 **09-09**（我核到的最后一个是 `_2026-09-09_pre` 与 `_post`） | `ls -la /d/FinAgentData/` 的 `.pipeline_done_*` 序列，末两条 `Sep 9 15:06 _2026-09-09_post` · `Sep 9 09:22 _2026-09-09_pre`；机制仍在 `src/cli/app.py:90` |
| 19 | 开 | T-设 | 设 | **不是「落后」，是「月末节奏」**：写方被 `_is_month_end` 门控，09-07 那次是手工跑；下一个自然触发点是 09-30 | `src/agent/execution_pipeline.py:563-567` 逐字「结构校验闭环(Track D): **月末**在再平衡后复测三支柱…失效只告警+建议降权(observe-first)」；活调用链 `src/web_server.py:2330-2331 run_daily(today)`；实查文件 mtime `Sep 7 02:16`，内容 `last_date=2026-09-07` |
| 24 | 开 | T-真 | 开（保持） | 实测成立：落盘件仍是 **09-16** 那 10 行，且**缺 `cost_model` 键** ⇒ 按脚本自己的签名逻辑就是「不视为已跑、强制重跑」 | `ls -la scripts/_split07_rerun_results.jsonl` ⇒ `Sep 16 03:28`；逐行 keys 无 `cost_model`；`scripts/reverify_split_0.7.py:143-152 _row_caliber_key`（缺任一 ⇒ None）+ `:228` 逐字「**缺口径签名**(无 cost_model/split) → 不视为已跑, 将强制重跑」 |
| 25 | 开 | T-真 | 开（保持） | 实测成立：全仓**无任何权重方案**代码；`selection` 默认就是 `0.10` 写死在签名里 | `grep -n "weight" src/agent/factor_backtester.py` ⇒ 只有 composite 的 ±1 分量号（`:1509-1541`），**无** 市值权/逆波动率权；`selection: float = 0.10` 见 `:1451`，`backtest_generated(..., selection=0.10, ...)` 见 `:1481` |
| 26 | 开 | T-幽 | ✅ | **5 个 direction 全部已登记**（并带完整性检查函数） | 项目 python 实跑：`from src.agent import factor_library as fl; fl.FACTOR_DIRECTION` ⇒ `n=44`，`sector_ret=high` · `sector_rel_ret=high` · `block_premium=high` · `block_inst_net=high` · `holder_change=low`；表在 `src/agent/factor_library.py:1085`，检查器 `:1121` |
| 27 | 开 | T-真 | 开（保持） | 实测成立：**无**任何长跑脚本写代码版本签名；只有「口径签名」这一半（且只在 2 个 reverify 脚本里） | `grep -rn "rev-parse HEAD" src/ scripts/` ⇒ 仅 `scripts/collect_evidence.py:58`（取证脚本，非长跑作业）；`scripts/pull_all_futures_minute.py` 内 `grep sha/signature/HEAD` ⇒ **0**；口径签名见 `scripts/reverify_nw_t.py:111` + `scripts/reverify_split_0.7.py:252-253` |
| 28 | 开 | T-幽 | ✅ | 「未接线」**已不成立**：主回测器读 `rating_change` 造 upgrade/downgrade 因子，事件研究回测器也已存在，且是账本在册因子 | `src/agent/factor_backtester.py:576-582`（`SELECT … rating_change … WHERE rating_change IN ('调高','调低')` → `upgrade`/`downgrade`）；`scripts/backtest_rating_change.py`（docstring 逐字「研报评级变化(rating_change)事件因子 — 事件研究回测器」）；`src/agent/factor_registry.py:98` 有 `rating_upgrade` 的死因证据 ⇒ 说明**已评过**；`scripts/backfill_analyst_rating_akshare.py:94` 幂等加列 |
| 30 | 开 | T-幽 | ✅ | `check_multiaxis` **已接**（接在判官与 env_map 上）；而「没接 `factor_backtester`」是**它自己文档化的分层** | `src/agent/constraint_judge.py:529`（`_gate5_signflip` 内调）· `src/agent/factor_env_map.py:82`；`src/agent/factor_backtester.py:153-154` 逐字「本模块是基座(**不 import** param_tuner/constraint_judge, 避免循环导入)」；记忆 `finagent-env-encoder-multiaxis`（09-11 落地） |
| 31 | 开 | T-幽 | ✅ | 「只覆盖 `dt_inst_net`」**已不成立**：判官本身是因子无关的，且有 5 个异机制因子的 sweep | `src/agent/constraint_judge.py:668-676 SWEEP_PAIRS`（dt_inst_net · size · analyst_upside · sector_rel_ret · revenue_growth），方向取 `fl.factor_direction()`；`judge(constraint_id, factor_id=…)` 签名泛化见 `:584` |
| 32 | 开 | T-设 | 设 | docstring **逐字**自陈死代码 + **前置条件**（先回测，勿贸然挂调度） | `src/agent/memory.py:945-948` 逐字「⚠️ 当前**零调用者**(死代码): 「遗忘曲线」实际未生效。…**接线前需回测**(会压低长期教训的 importance, 可能弱化已沉淀的规则), **勿在无回测下贸然挂进调度**。」 |
| 33 | 开 | T-幽 | ✅ | 映射**已存在且被消费**（`3f2b519`），账本行已过期；「从未落库」的原因被就地写明为**零对象**（设计） | `src/agent/factor_registry.py:357 VERDICT_TO_STATE`（`NARROW: OBSERVING`）+ 消费点 `:387 record_verdict`；`git show --stat 3f2b519`（feat(factor): …F2 verdict→registry 映射）；就地注记 `:365-372` 逐字「本映射当前是**零对象**的桥」 |

## C. T-真 的「做完判据」清单（每条一行命令 + 期望）

| ID | 判据命令 | 期望 |
|---|---|---|
| T4 | `grep -n "pf\._session" src/agent/trading_daemon.py` | 0 命中（或改为按 sqlite3 分支取 session）；加一个测试：以 `PaperPortfolio(use_sqlite3=True)` 跑 `_auto_prune_positions`，断言日志出现 `Redeploy <pf>` |
| T7 | `"…Python311/python.exe" -X utf8 -c "from src.agent.risk_manager import RiskManager; print(RiskManager.check_market_breadth())"` | 正常市况下 `panic: False` 且 `up_ratio > 0`；`grep -n "%Y-%m-%d" src/agent/risk_manager.py` 非空 |
| T9 | 测试：sqlite3 路径下先买 511010 再同日 SELL | `result["success"] is True`（且 `available_qty` 不再卡它）；反向：非 T+0 股票同日 SELL 仍 `False` |
| 1 | `SELECT date, COUNT(DISTINCT factor) FROM observation_factor_pnl WHERE date=strftime('%Y-%m-%d','now','localtime')` | ≥ 12；且 `ls src/utils/job_lock.py` 存在（跨进程锁落了盘） |
| 6 | `grep -c "INSERT" src/agent/t3_band.py` | ≥ 1；且一次实跑后「该卖被拦」在观察层有 1 行可查；⚠ 需重跑 `scripts/audit_write_paths.py` |
| 10 | `schtasks //query //tn FinAgent_DailyCheck` + `ls scripts/*daily*check*.bat` | 两条都命中；且该任务**真的**跑到了 7c（`check_summary_consistency.py` 有当日输出） |
| 16 | `SELECT MAX(date) FROM observation_plate_boom` | == 最近交易日（现为 2026-09-22 ⇒ 缺 2 天） |
| 18 | `ls /d/FinAgentData/.pipeline_done_<今日>_post` | 存在；或**删掉** `src/cli/app.py:90` 的标记机制（二选一，别让它半活） |
| 24 | `python -c "import json;print([ 'cost_model' in json.loads(l) for l in open('scripts/_split07_rerun_results.jsonl',encoding='utf-8') if l.strip()])"` | 全为 `True`（且 `_row_caliber_key` 非 None） |
| 25 | `grep -nE "market_cap_weight\|inv_vol\|weight_scheme" src/agent/factor_backtester.py` | 非空；且一条回测结果行里能读到所用权重方案 |
| 27 | `grep -nE "rev-parse\|code_sha256" scripts/pull_all_futures_minute.py` | 非空；且该脚本**每次启动**把 `git rev-parse HEAD` 写进 log/输出行 |
| 29 | `grep -n "macro_data" src/analysis/regime.py` | 非空；且 regime 输出里能看到流动性/货币维度 |

## D. T-裁 清单（要用户决定什么 + 我的建议）

| ID | 要用户决定什么 | 我的建议 |
|---|---|---|
| 2 | **#352 的 29 条候选字段取哪几条**进下一步挖掘（A53 已把候选拉齐，A54 §E 挂「用户裁决」） | 先只取**能落到现有表**的（舆情热度 / 分析师预期调整 / 大单成交）——`Alpha101` 那条反证（原文输入只有量价+市值+行业）说明**同字段换算式补不了「第 0 层输入不够」**。⚠ 与 ID 12 是同一决策的两面：不买 PandaData 就只能用免费源。 |
| 5 | 「翻号」是否按 A53 建议落到 **`PBO + Prob[OOS<0]` 两个显式量**（⛔ 不引入新触发词） | **采纳**。A53 已证「时序翻号已被 PBO 吸收」，`_gate4_pbo` 的软闸理由（0.5 是任意切点、无校准 null）也反对升硬闸。残留只是**要不要把 `Prob[OOS<0]` 落成显式字段**。 |
| 12 | **买不买 PandaData 模块**（外部付费 + 到期/额度风险） | 先算清它替代多少东西（期货日线可替 tqsdk？），再决定；⚠ 我**未核**当下模块数（需登录 API），这条的状态是**转述**不是实测。 |
| 14 | **5663 万根期货分钟线要不要立项**（期货日内时序因子） | 建议**先做一个最小可证伪的探针**（1 个品种 + 1 个日内因子 + 现有六关审判），再决定立项——比整块立项便宜，且能回答「值不值得」。⚠ 账本原数字 699 万已过时。 |

## E. T-核 清单

**本片 0 条 T-核。** 29 条**全部**至少拿到一条实测/读码出处；下两类**子命题**我未核，但**不改变主判类**，如实标在这里（⛔ 不当结论用）：

1. **ID 12 的「0 模块」当下值** —— 需登录 PandaData API 才能量；我只核到「仓内无消费方」。
2. **ID 25 的「#198 部分扫」** —— 账本原话「部分扫」，我**只核到代码里没有权重方案**，没有去核那次历史扫描跑过什么。

## F. 覆盖自查（分配 SEC 逐节条数 → 已读 → 已判，三数必须相等）

| SEC | 节标题 | 分配 | 已读 | 已判 | 逐条 ID |
|---|---|---|---|---|---|
| SEC19 | 交易/执行路径 专项（第 1 路） | 3 | 3 | 3 | T4 · T7 · T9 |
| SEC21 | 真待办 · P0（污染结论） | 1 | 1 | 1 | 1 |
| SEC22 | 真待办 · P1〔研究/开发〕 | 5 | 5 | 5 | 2 · 3 · 4 · 5 · 6 |
| SEC23 | 真待办 · P1（可观测性/静默累积） | 10 | 10 | 10 | 10 · 11 · 12 · 13 · 14 · 15 · 16 · 17 · 18 · 19 |
| SEC24 | 真待办 · P2（研究/接线） | 4 | 4 | 4 | 24 · 25 · 26 · 27 |
| SEC25 | 未接线项（记忆库挖出） | 6 | 6 | 6 | 28 · 29 · 30 · 31 · 32 · 33 |
| **合计** | | **29** | **29** | **29** | 三数相等 ✓ |

**逐条已读的来源**（⛔ 不是 60 字开头，是完整状态格/正文）：
SEC19 读 `docs/backlog-master-20260917.md:2062(T4) :2065(T7) :2067(T9)`；SEC21 读 `:2152`（含 🚧 状态格全文）；SEC22 读 `:2186-2190` + 父表 `:1896-1900`；SEC23 读 `:2196-2206` + 父表 `:1909-1919`；SEC24 读 `:2215-2218` + 父表 `:1928-1931`；SEC25 读 `:2224-2229` + `:1939-1944`。
**一个都没跳过**；无静默跳过项。

**两条幽灵通路都用了**：
- 通路 A（`git log --oneline --all --grep "<原样拼写>"`）：T4 → 0；T7 → 1（`f255319`，无关）；T9 → 0。⚠ 对 SEC21-25 的**裸数字编号**（1/2/3/…）我**没有**用 `--grep`——裸数字在提交信息里必然假阳性（`work-style-id-space-collision`）；改用**点名的文件+符号**那条路。
- 通路 B（在点名文件里 `grep -n "修前\|改前\|原实现\|原写"`）：扫了 `trading_daemon.py` · `risk_manager.py` · `portfolio.py` · `t3_band.py` · `factor_generator.py` · `regime.py` · `factor_backtester.py`；命中的 `修前/原实现` 全是**别的条目**（#168 / #140 / DSR 漂移），**没有**扫掉本片任何一条 T-真。
- ⚠ 两条都空 ⇒ 按作业单只记「我没找到出处」，**不当「没做完」**——本片没有这种情况（每条都拿到了正向或反向出处）。

## G. 我认为队长/账本错的地方（附实测）

1. **SEC23-ID 17「`pre_gate_signals` 量骤降」的判据建在短窗口上** —— 账本原话「09-16 仅 67 行（前几日 289~553）」。**实测全序列**（09-01 起 18 个交易日）：283 · 47 · 205 · **3** · 80 · 133 · 553 · 286 · 289 · 161 · 318 · 67 · 155 · **40** · **5** · **37** · 411 · 329 ⇒ **「前几日 289~553」是挑出来的窗口**，方差本来就从 3 到 553。⚠ 这正是 `work-style-short-sample-rate-extrapolation` 的又一例：**结论方向（写方活着）没错，但当初不该由那个窗口支持**。
2. **SEC23-ID 16 的四个数字全部已过时**（daban −2d / sentiment −1d / overseas_macro 1 行 ⇒ 实测三条都已更到 09-24，overseas_macro 已 4 行）；**只剩 `plate_boom` 一条仍成立**。⇒ 建议队长把该行**改写为单一对象**，而不是继续挂 4 个数字。
3. **SEC23-ID 13 与 ID 14 用同一个数字说两件事** —— ID 13「699 万根」在 09-19 已 **5663 万**（且抢拉**已完成**）；ID 14 却仍引 699 万。⚠ 两条要**一起改**，否则「抢完了」与「才 699 万」会并存。
4. **SEC25-ID 28 的「未接线」严重过期 —— 但它背后有一条账本没记的**新**异常**：`analyst_rating` 表 **941623 行**，`MAX(report_date) = 2026-09-08`（`rating_change` 非空 938736 行）⇒ **该源已 17 天没有新报告**。⚠ 我**没有**查它的采集节奏是否为周期批跑 ⇒ **标未核**，不作「停更」结论；但建议队长单开一条去核（本片不擅自建条）。
5. **T7 的措辞风险**：账本 T 表正文写「据此**阻断全部交易**」，而 `evidence-20260919-defect-trading.md:25` 自己写着 **`#89 ｜ 仍成立(代码)/生产影响面=0`**（唯一调用方 `scripts/_test_lastmile.py:35`）。⚠ 同一行里「阻断全部交易」与「影响面=0」并存 ⇒ 建议把 T7 正文改成与 #89 同口径，**否则下一个人会照「全交易被阻断」定优先级**。
6. **SEC23-ID 11 的字面口径与用户裁决冲突**：`backup_task.bat:95` 是**唯一自动入口**且带 `--llm-only` ⇒ 早退在 `check_source_expiry()` **之前** ⇒ **「零调度引用」字面仍真**。但 A22 记着用户 09-25「按实质判已解、可关」。⇒ 我按**裁决**判 T-幽；⚠ 若队长要字面口径，**本仓没有豁免流程可走**（A22 自己已 grep 过「豁免」全域，命中都是业务豁免）。
