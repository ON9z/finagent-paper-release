# TRIAGE G6 —— 未收口 30 条

> 分片：**SEC36 / SEC37 / SEC38 / SEC39 / SEC40 / SEC41**。
> 取数口径：`logs/tmp_handoff/open_by_section.md`（222–263 行）逐条 → `docs/backlog-master-20260917.md` 读状态格与正文。
> ⛔ 本次只读：无库写（库一律 `mode=ro`）、无 git 写、未改账本/代码/记忆。
> 实测口径：python = `C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe`（`python` 裸命令在本机无 pandas ⇒ 首个测量曾失败，已改回项目解释器重测）。

## 判类定义（本片显式声明，避免 T-闭/T-幽 边界含糊）

- **T-闭** = 账本正文/代码注释/提交信息**已显式记「修 #N」**，只是**总表那一格没回写**。
- **T-幽** = 账本**通篇无完成记录**，而代码/库测量证明活早已干完。
- 两类共同点：**建议新首标记都是 `✅`**。区别在「账本自己认不认」。

## A. 汇总（与 §B 逐条相加一致）

| 类 | 条数 | 编号 |
|---|---|---|
| T-闭 | **9** | 107 · 108 · 109 · 110 · 111 · 113 · 115 · #1 · #162 |
| T-幽 | **1** | #145 |
| T-设 | **0** | —— |
| T-真 | **20** | 112 · 114 · 116 · 117 · 118 · 119 · 120 · 121 · 122 · 123 · #139 · #147 · #148 · #150 · #151 · #152 · #154 · #158 · #159 · #160 |
| T-裁 | **0** | —— |
| T-核 | **0** | —— |
| **合计** | **30** | = 分配数 30 ✔ |

## B. 建议状态变更表（供队长机械应用）

| ID | 现首标记 | 判类 | 建议新首标记 | 一句话依据 | 出处（sha / 文件:符号名 / 命令） |
|---|---|---|---|---|---|
| 107 | 开 | T-闭 | ✅ | 两处手写签名已改调唯一事实源 `cost_caliber_signature()`，漏的两常量进签名 | `src/agent/param_tuner.py:143-150`（逐字「★ #107 修复(2026-09-20)」）· `scripts/reverify_nw_t.py:108-124` `_caliber_key()` · `src/agent/factor_backtester.py:114` `cost_caliber_hash()` · commit `f1ea685` |
| 108 | 开 | T-闭 | ✅ | `bh_adjust` 已去 `break`，改为扫全表取最大 rank | commit `bd17d2f` 提交信息逐字「#108 bh_adjust 不是 BH step-up —— 在首次未通过处 break…修法: 去掉 break」 |
| 109 | 开 | T-闭 | ✅ | 三处已定性为「2 合法 + 1 绕过」，那 1 处已修 fail-closed；`_UTIL_TOL` 已换同量纲（= #149 OPT-A） | `src/agent/constraint_judge.py:549-552`（逐字「09-17 修 #109(信任级)」）· `:453` `pass_ = sharpe_fc >= sharpe_f - _UTIL_TOL` · commit `bd17d2f` |
| 110 | 开 | T-闭 | ✅ | keep 的 bootstrap 已从 i.i.d. 改为块 bootstrap（块长 = max(1,h)），CI 宽度中位 0.0564→0.2112 | commit `bd17d2f`（含 before/after 与 61 条单边翻转记录） |
| 111 | 开 | T-闭 | ✅ | 重跑 judge 不再前移 `attempted_at`，只另存 `last_attempted_at`（不参与判定） | `src/agent/constraint_judge.py:298-307`（逐字「09-17 修 #111(信任级)」） |
| 112 | 开 | T-真 | 开 | 行业分类仍读**当前快照**（`SELECT code, industry_sw_l1 FROM stocks`，无行业日期列） | `src/agent/factor_backtester.py:632` `_load_industry`（实测 grep 全库 0 张 industry 历史表；详见 §C-112） |
| 113 | 开 | T-闭 | ✅ | 账本自己已裁「并入 #22，非独立缺陷」，且两处旧口径注释已改 | `src/agent/constraint_judge.py:612`（逐字「09-17 修 #113: 原写『前60%/后40%』是 0.6 时代旧口径」）· `src/agent/factor_backtester.py:1377-1381` 明写「`train` 实际覆盖**前 70%**」· 并见 `docs/backlog-master-20260917.md:2400-2406`（09-17 复核订正②） |
| 114 | 开 | T-真 | 开 | `_screening` 对 `components` 组合**提前 return**，跳过相关性新颖性闸门；且批内 `past` 不追加 | `src/agent/factor_researcher.py:285-295`（`if h.get("components"): … return True, ""`）· `:585` `past = _load_past(c)` 在循环外、循环内**无 append** |
| 115 | 开 | T-闭 | ✅ | 字面量副本改为派生引用单一事实源（`pt.TOL["sharpe"]` / `fb.ROUNDTRIP_COST`），数值恒等 | commit `bd17d2f`（含 monkeypatch 源的活性守卫） |
| 116 | 开 | T-真 | 开 | 抽查 3 个子项全部仍未做（未逐项核完，见 §C-116） | `src/agent/memory.py:330-332`（静默丢记忆，只 `logger.debug`）· `grep -n "beta" src/agent/attribution.py` → **0 命中**（归因无 beta 分解） |
| 117 | 开 | T-真 | 开 | 仅 (a)「四处 `subprocess.run` 无一传 `timeout=`」仍成立；(b)(c) **已被裁为「设计如此」** | `weekend_pipeline.py:67/95/104/124` 无 `timeout=`；裁据 `docs/evidence-20260919-defect-guardian.md §4` 逐字列 `#117(b)`/`#117(c)` ⇒ ⛔ 见 §G-4 |
| 118 | 开 | T-真 | 开 | 删源校验只数**条数**、且**把过期与被跳过的源也一并删** | `migrate_cache.py:61-72`（`if imported > 0 and stats['entry_count'] >= imported:` 即删**全部** `json_files`，含 `skipped_expired` 与 `errors`） |
| 119 | 开 | T-真 | 开 | **半个成立**：`optimize_db` 无 per-db `except` ⇒ 锁失败中止全轮；`vacuum_db` **有** per-db `except` ⇒ 不成立 | `scripts/optimize_db.py:152-155` 裸调 `optimize_database(db)`（全文件仅 1 处 `except`，在 `:117` 的建索引内层）· `vacuum_db.py:40/45` 有两条 `except` ⇒ 循环继续 |
| 120 | 开 | T-真 | 开 | `.bat` 全文 3 行，无交易日守卫；名「backfill_task」未点明只跑资金流 | `backfill_task.bat`（逐字 `python.exe backfill_money_standalone.py >> backfill_log.txt 2>&1`，无日期/交易日判断） |
| 121 | 开 | T-真 | 开 | 等待的是**硬编码 PID 字面量**，Windows 会复用 PID | `launch_backfills.py:19` `WAIT_PIDS = [27416, 2516]` · `:24` `tasklist /FI "PID eq {pid}"` |
| 122 | 开 | T-真 | 开 | 只读检查器仍对**生产库**取写锁 | `check_fetch_status.py:107` `c.execute("BEGIN IMMEDIATE")`（紧接 `ROLLBACK`，但仍是一次写锁尝试） |
| 123 | 开 | T-真 | 开 | 死/重复脚本规模未减 | 实测 `ls *backfill*.py scripts/*backfill*.py` → **64** 个 backfill 变体；`ls check_*.py` → 36+（含 `check_readiness.py` 出现 2 次） |
| #1 | ⏳ | T-闭 | ✅ | 重活路径已用 60s 长 `busy_timeout`，代码注释自认「修 #1」 | `src/agent/factor_pnl_tracker.py:230` `_BUSY_TIMEOUT_MS_HEAVY = 60000` · `:235` 消费 · `:298` `_conn(heavy=True)`（逐字「修 #1: 26min 反复拿写锁, 需要长 busy_timeout」） |
| #139 | 开 | T-真 | 开 | 「防重演」半**已成立**（手动脚本 + 禁调度守卫）；「**标注不可归因**」半在代码里**无任何机器可读标记** | `clean_trades.py:1`（docstring「⚠ 禁止接入调度(.bat/计划任务), 手动运行」）+ `:5-6` `FINAGENT_SCHEDULED` 守卫；`grep -rn "2026-08-10" src/ scripts/ --include=*.py` → **0 处相关命中**（标注只在 `docs/verify-round4-20260917.md:30-32` 的散文里） |
| #145 | 开 | T-幽 | ✅ | 账本残留判据「需补 09-15/09-16」**实测已补齐到基线**（09-15=5205、09-16=5206 vs 09-08~09-21 基线 5205–5209） | 实测 SQL（`mode=ro`，见 §C-#145）：09-15 6868 行/5205 有值、09-16 6873/5206 ⚠ **但同表出现 09-22~09-24 新缺口，见 §G-3** |
| #147 | 开 | T-真 | 🚧 | **半个修复**：daemon 半已修（唯一创建点 + 退避）；scheduler 半**一行未动** | 已修：`src/web_server.py:42-77` `_spawn_daemon()`（commit `9920292`，见记忆 `finagent-a7-guardian-landing-state`）· 未修：`src/web_server.py:3050-3062` 仍 `_scheduler_instance = TradingScheduler()` 一次创建 + `except: print("Scheduler: skipped")`，而 `_health_monitor` 对 scheduler **只判 `is not None`**（`:1553`），无重建分支 |
| #148 | 开 | T-真 | 开 | 同 112 第一半：行业分类无 PIT | `src/agent/factor_backtester.py:632`（与 112 同处）⚠ 提交搜索撞车，见 §G-7 |
| #150 | 开 | T-真 | 开 | 仍是裸布尔 + 无界忙等，无超时强清 | `src/web_server.py:1394`/`:1398` 裸布尔定义 · `:2719` `while _post_market_running: time.sleep(30)`（无上界）· `grep -n "_post_market_since" src/web_server.py` → 0 命中（即 09-19 那份补丁仍未落盘） |
| #151 | 开 | T-真 | 开 | 缺登记**比账本记的严重得多**：实测缺 **12** 个（账本记缺 1 个） | 项目解释器实测（见 §C-#151）：`FACTORS=44`、`MECHANISM_FAMILY=32`、`FACTORS−MECH=12`（`holder_change` + 11 个新因子）、反向差集为空；静默点 `src/agent/factor_env_map.py:75` `.get(factor, "")`，对照 `:76` 的 `direction_defaulted` 会外传 |
| #152 | 开 | T-真 | 开 | 三处计数与键集**与 09-18 记录逐位相同** ⇒ 09-18 之后零动作 | 实测（见 §C-#152）：`DEAD_EVIDENCE=28` · resurrection JSON `n=32`、`updated=2026-09-12` · `JSON−DEAD_EVIDENCE=[analyst_upside, dt_inst_net, insider_net, size, smart_analyst]`、`DEAD_EVIDENCE−JSON=[holder_change]` |
| #154 | 开 | T-真 | 开 | 组合权重仍被硬性限为符号集 `{-1,0,1}`，`raise ValueError` 在 | `src/agent/factor_library.py:1294` `raise ValueError(f"权重必须 ∈ {{-1,0,1}}, 得 {w}")`（`compute_composite` 现同在 `:1275`，账本写的 `:925` 已漂） |
| #158 | 开 | T-真 | 开 | 晨报仍只在 `body is None` 兜底，**兜不住空串**；且代码注释**自认未修** | `src/agent/briefing.py:480` `if body is None:` · `:494` `return body + ALLOCATION_FORWARD_RISK + …` · `:521-525` 逐字「`#158` 的 1 行修法**修不到这里**」「morning 的 `is None` 本身也**兜不住空串**（那也是 #158 的洞，**另行处理**）」 |
| #159 | 开 | T-真 | 开 | 前向风险段仍是硬编码常量并**无条件**拼进每天晨报 | `src/agent/briefing.py:155` `ALLOCATION_FORWARD_RISK = (` 常量 · `:494` 无条件拼接（无首日/变更判断） |
| #160 | 开 | T-真 | 开 | 新闻链路价值评估**未做**（`docs/` 无对应产出）；且「现有链路」比账本写的多一条**活消费者** | 实测 `ls docs/` 无 news/消息 评估文档；⚠ 记忆 `finagent-news-position-fork` 证明另有活链路 `news_mult = macro_mult × policy_mult → BUY 仓位幅`（`trading_daemon.py` 1236-1255，record-only）⇒ 盘点口径见 §G-6 |
| #162 | 开 | T-闭 | ✅ | 已按账本要求的「动态判断而非模式匹配」实现并被消费（代码里有 `#162:` 显式标记 ⇒ 按本片定义归 T-闭 而非 T-幽） | `scripts/pull_itick_all.py:106` `_already_in_index_daily()`（docstring 逐字「#162 … ⚠ **不能按『纯数字』一刀切** —— 实测 `000680` … itick 独有 149 行」）· 消费点 `:341-342`、`:358` |

## C. T-真 的「做完判据」清单（每条一行命令 + 期望）

- **112 / #148（行业分类无 PIT）** — `grep -n "industry_sw_l1" src/agent/factor_backtester.py` 期望 **不再** 命中 `FROM stocks` 这种无日期列读法；或 `grep -rn "industry_history\|industry_sw_l1.*as_of" src/` 期望有非空产出。**当前实测 = `:632` 仍 `SELECT code, industry_sw_l1 FROM stocks`**，且全库 0 张 industry 历史表。
- **114（组合免新颖性闸门 + 批内不去重）** — `grep -n "if h.get(\"components\")" -A 4 src/agent/factor_researcher.py` 期望组合分支**不再**直接 `return True, ""`；`grep -n "past.append\|past_series.append" src/agent/factor_researcher.py` 期望**出现在 `for h in hyps:` 循环体内**。当前两者皆否。
- **116（学习层中低包）** — ⚠ **未逐项核完**（只抽 3 项）。建议**先拆成 5 个独立编号**再各自给判据；已核未做项：`memory.py:_validate_content` 丢弃只走 `logger.debug`（期望 `WARNING` + 计数落库）；`attribution` 无 beta 分解（期望 `grep -n "beta" src/agent/attribution.py` 非空）。
- **117（仅 (a) 无 timeout）** — `grep -n "subprocess.run" -A 3 weekend_pipeline.py` 期望 4 处均带 `timeout=`。**当前 4 处全无**。⛔ (b)(c) 勿改。
- **118（弱校验删源）** — 判据双向：① 期望删除集合 = **实际导入成功**的集合（不含 `skipped_expired`/`errors`）；② 喂一个 `JSONDecodeError` 源，期望它**不被删**且报错。
- **119（optimize_db 中止全轮）** — `grep -c "except" scripts/optimize_db.py` 当前 = **1**（在 `:117` 内层建索引）；期望主循环 `optimize_database(db)` 调用处被 `try/except` 包住 + `continue`。喂法：`python scripts/optimize_db.py` 时另开连接持锁，期望**其余库仍被处理**。
- **120（backfill_task.bat 无交易日守卫）** — 期望 bat 内含交易日判断（或改名为 `backfill_money_task.bat` 并在 `FINAGENT_SCHEDULED` 类守卫下跳过非交易日）。当前全文 3 行。
- **121（硬编码 PID）** — 期望 `WAIT_PIDS` 不再出现字面量；改为按**映像名 + 启动时刻**或 pid 文件 + 父进程校验。当前 `launch_backfills.py:19` 仍是 `[27416, 2516]`。
- **122（读检查器取写锁）** — 期望该检查改用 `file:...?mode=ro`（或 `PRAGMA query_only=1`）后仍能得出「是否被占用」结论。当前 `check_fetch_status.py:107` 仍 `BEGIN IMMEDIATE`。
- **123（死/重复脚本）** — 派生命令（⛔ 别写死数字）：`ls *backfill*.py scripts/*backfill*.py 2>/dev/null | grep -v __pycache__ | wc -l`；期望处置后**显著下降**且有「保留清单 + 归档去向」。当前 = **64**。
- **#139（标注不可归因）** — 「防重演」半已达成（`clean_trades.py:1` docstring + `:5-6` 环境守卫）。剩余判据：期望出现**机器可读**的已知不可归因日清单（如 `src/` 下常量 `UNATTRIBUTABLE_DATES = {"2026-08-10": "…"}`），并有一个消费方据此在日频分析上告警。当前 `grep -rn "2026-08-10" src/ scripts/ --include=*.py` → 0 处相关命中。
- **#147（scheduler 半）** — 对称判据（照 daemon 半）：期望存在 `_spawn_scheduler()` 唯一创建点 + `_health_monitor` 里 `if _scheduler_instance is None:` **有重建分支**。当前 daemon 有、scheduler 无（`web_server.py:1553` 只判非空）。喂法：把 `TradingScheduler()` 构造改成必抛，期望 ① 报出可见告警 ② 退避后重建成功。
- **#150（纯标志无超时）** — 期望 `_post_market_running`/`_factor_pnl_running` 带起始时刻，且 `:2719`/`:2438` 两处忙等有上界（>4h 强清 + 告警）。喂法：手工把标志置 True 后不触发 `finally`，期望 4h 内被强清并写告警。
- **#151（MECHANISM_FAMILY 缺登记）** — 判据命令（可直接复跑）：项目解释器执行 `from src.agent import factor_env_map as fem, factor_library as fl; print(len(fl.FACTORS), len(fem.MECHANISM_FAMILY), sorted(set(fl.FACTORS)-set(fem.MECHANISM_FAMILY)))`。期望差集 **为空**；并在 `.get` 处加 `mechanism_family_defaulted` 布尔（对称 `direction_defaulted`）。当前实测 `44 32 [12 个]`。
- **#152（三处不一致）** — 判据（可复跑，见 §C 末）：`JSON 键集 == DEAD_EVIDENCE`，且 `check_summary_consistency.py` 的导入清单**含全部三者**。当前 `scripts/check_summary_consistency.py:111-118` 只对账 DEAD_EVIDENCE（`:30-39` 无另两者）。
- **#154（跨因子权重）** — 期望 `grep -n "raise ValueError" src/agent/factor_library.py` 中那条 `{-1,0,1}` 约束**不再拦截**连续权重（或新增独立 `compute_composite_weighted`）。当前 `:1294` 仍在。
- **#158（晨报空返回）** — 同一行修法：`if not body or len(body.strip()) < 20: body = None`（与 `except` 同列，在 `:480` 之前）。**判据双向**：喂 `body=""` 与 `body="【盘"` 都要落 data-only 兜底**且告警**；喂 `body=180 字正常文本` 必须**不被降级**。
- **#159（前向风险段每天重发）** — 期望 `briefing.py:494` 处**不再无条件**拼接；改为首日/内容变更时发（或移出正文 + 只放一行指针）。喂法：连续两天生成，期望第二天正文**不含**该段。
- **#160（新闻链路价值评估）** — 产出判据：① 一份 `docs/` 下的链路盘点（每条注明**消费者 + 可验证产物**）② 对「降级为只读参考」的**证伪尝试**（⛔ 见 `negative-claim-gate`）③ 与 `finagent-news-position-fork` 合并。⚠ 盘点必须含 `news_mult` 活链路（§G-6）。

## D. T-裁 清单

**本片为 0 条。** 理由：30 条里没有任何一条的下一步动作需要用户裁决——`T-闭/T-幽`（10 条）是无争议回写；`T-真`（20 条）的判据都在项目自己的设计文档/代码注释里，不需授权。
⚠ 唯一**近似**待裁但本片判为 T-真的两条，队长若想升级请自行决定：
- **#160** —— 用户 09-18 已给方向（「学习价值偏低，基本都是污染」），但条目自己要求**先证伪「无价值」**⇒ 裁决不成熟，判 T-真。若队长认为方向已足够，可升 T-裁。
- **#117(a)** —— 补 `timeout=` 会改变周末流水线的中止行为（现由任务计划 6h 强杀兜底）⇒ 若队长要动，属行为变更。

## E. T-核 清单

**本片为 0 条。** 30 条全部取得了可复核的出处（代码行 / 实测数字 / 被引文档行）。
⚠ 但有一条**部分未核**，如实标出（⛔ 不写成结论）：
- **116** —— 该条目是一个 5 子项**打包**行（`_validate_content` 静默丢记忆 / T+N 永久 WARN / 归因无 beta 分解 / 双计 dimension / `trade_learner` 单位与榜单错标）。我**只抽核了 3 项**（前两之一定性、beta 缺席），**T+N WARN、双计 dimension、trade_learner 单位**三项**未核**。建议队长先拆包再逐项定性。

## F. 覆盖自查（三数必须相等）

| SEC | 节标题 | 分配条数 | 已读 | 已判 |
|---|---|---|---|---|
| SEC36 | 审计 · 因子研究 / 学习 | 10 | 10 | 10 |
| SEC37 | 根脚本 · 其余 | 7 | 7 | 7 |
| SEC38 | 十一、P0 判决级修复执行记录 | 1 | 1 | 1 |
| SEC39 | 十四、09-17 深夜新增编号（只增不改） | 2 | 2 | 2 |
| SEC40 | 十五、09-18 凌晨新增编号（只增不改） | 5 | 5 | 5 |
| SEC41 | 十七、09-18 凌晨追加（只增不改） | 5 | 5 | 5 |
| **合计** | | **30** | **30** | **30** ✔ |

逐条「已读/已判」清单（⛔ 一个都没有静默跳过）：SEC36 = 107,108,109,110,111,112,113,114,115,116 ·
SEC37 = 117,118,119,120,121,122,123 · SEC38 = #1 · SEC39 = #139,#145 ·
SEC40 = #147,#148,#150,#151,#152 · SEC41 = #154,#158,#159,#160,#162。

⚠ **但「已判」≠「逐项证据都足」**：**116 只抽核 3/5 子项**（见 §E），已在表里如实标。

## G. 我认为队长 / 账本错的地方（附实测）

1. **`SEC39/40/41` 带「只增不改」标记 ⇒ 本片有 3 条建议**（`#145` 改状态格、`#147` 改首标记、`#162` 改状态格）**触到那条规矩**。
   我的读法：**「只增不改」约束的是「该节正文不许改写」**，而**状态格回写**是账本自己的状态机（`scripts/backlog_status.py` 走 SessionStart）所必需，不是正文编辑。
   ⇒ **请队长裁决这一处**：若「只增不改」也含状态格，则 `#145/#147/#162` 三条只能**追加新行**说明，⛔ 不能就地改格。⚠ 我**没有改账本**，两种做法都留给你。

2. **#151 的量级已腐烂，且差得不是一个量级**。账本（`docs/backlog-master-20260917.md:2730`）记「实测因子 33 vs 登记 32，缺 `holder_change`」；**现量 = FACTORS 44 / MECH 32 / 缺 12 个**（含 `holder_change` + `accrual_proxy`·`amihud_illiq`·`asset_growth`·`current_ratio`·`equity_growth`·`idio_skewness`·`idio_vol`·`max_ret_20`·`operating_margin`·`quick_ratio`·`updown_vol_ratio`）。
   溯源：记忆 `finagent-factor-registry-sync.md` 记 09-15 时 `factor_library 33 原子` ⇒ **09-18 之后又加了 11 个因子，一个都没进 `MECHANISM_FAMILY`** —— 正是那条记忆自己警告的「**新增因子进 factor_library 后不会自动重跑**」的复发。
   ⇒ 建议：`#151` 的重开判据**改成派生命令**（我给的 `print(len(fl.FACTORS), len(fem.MECHANISM_FAMILY), …)`），⛔ 别在账本里再写死一个数字（本项目自己的规矩：「**人手维护的数必然腐烂 ⇒ 写命令别写数字**」）。

3. **⚠ 新缺口（本片测量副产物，不在我 30 条里）：`stock_daily_qfq` 连续 3 日缺 ~4,650 行/日**。
   实测（库 `mode=ro`）：`stock_daily` 09-21..09-24 = **7072 / 7078 / 7075 / 7069**；`stock_daily_qfq` 同日 = **6882 / 2231 / 2234 / 2234**。
   ⇒ 09-22 起 qfq 表少了 **4,651 / 4,841 / 4,835** 行，且**跨 3 日未自愈**；缺的 code 前缀集中在 `60`(1696) · `30`(1404) · `68`(617) · `51`(446)。
   ⚠ **成因我未核**（我只量了行数与集合差，没查写者/日志）⇒ ⛔ 这是**未核**，不是结论。但它落在 **`#145` 的同一张表**上，且 `#145` 正被当作「已合并」处理 ⇒ 建议队长**先立账再谈关闭**。

4. **#117 是「被裁过一半的条目」—— 照原描述全改会踩已裁决项**。`docs/evidence-20260919-defect-guardian.md §4` 已把 `#117(b)`（交易日 fallback）与 `#117(c)`（按端口杀进程）**逐字列为「设计如此」并附 docstring 原文**。而 `open_by_section.md` 给的那 60 字摘要**把三条并列**，读摘要会以为三条都要改。
   ⇒ 建议队长在派工单里显式写「**#117 只动 (a) 的 `timeout=`**」。

5. **#119 的描述本身不准确，而注册簿早已订正过**。条目名「`optimize_db`/`vacuum_db` 单库锁失败即中止全部」——实测 **`vacuum_db` 不成立**（`vacuum_db.py:40/45` 两条 `except`，循环继续）。`docs/evidence-20260919-defect-guardian.md:42` 已经写「部分成立：optimize_db 成立 / vacuum_db 不成立」，但**总账 `#119` 那一行的措辞没同步** ⇒ 又一处「状态列↔正文不同步」。

6. **#160 的「盘点现有新闻链路」若只按表面 grep 会得出错口径 —— 我第一遍就差点写错**。
   我按 `news_sentiments`/`news_articles` 两个表名 grep，只找到 `src/agent/memory.py` 与 `src/data/storage/models.py`；**换通路**（查记忆库文件**名**，按本项目「名字本身就是索引」的规矩）才见 `finagent-news-position-fork.md`：**新闻另有活消费者** `news_mult = macro_mult × policy_mult → 只作用 BUY 的仓位幅`（`trading_daemon.py` 1236-1255，`observation_policy_events` record-only）。
   ⇒ 盘点口径必须含这条，否则会重演「**说『缺 X』之前没枚举已有的 X**」。

7. **按编号搜提交会串味（本片实测 1 例）**：`git log --oneline --all --grep "#148"` 命中 3 条，其中 `c87e16f` 的 `#148` 指的是「**#148a 单次因子回测 >280s**」—— **另一个编号空间**。⇒ 凡用通路 A 命中，必须逐条读上下文确认是不是同一个 #148。

8. **通路 A（`git log --grep`）在本片的召回极低，印证作业单 §2 的警告**。30 条里只有 **9** 条有非 docs-only 的真提交命中；而**实测已修的 `#162` 是 0 命中**（`git log --grep "#162"` 空，但 `scripts/pull_itick_all.py:106` 的 `_already_in_index_daily` 就是修好的实现）。另有 6 条（`#145`/`#148`/`#150`/`#151`/`#152`/`#154`/`#158`/`#160` 等）的「命中」**全是改账本本身的 docs 提交**，不是修复。
   ⇒ ⛔ **不能拿 `git log --grep` 的条数当「做没做完」的代理量**（代理量会双向骗人）。

---

### 附：本片主要实测命令与输出摘要（可复跑）

```text
# #151 —— 集合差（项目解释器；裸 python 无 pandas）
> ...Python311\python.exe -c "import sys;sys.path.insert(0,'.');from src.agent import factor_env_map as fem, factor_library as fl;mf=set(fem.MECHANISM_FAMILY);F=set(fl.FACTORS);print('FACTORS',len(F),'MECH',len(mf));print('F-M =',sorted(F-mf));print('M-F =',sorted(mf-F))"
FACTORS 44 MECH 32
F-M = ['accrual_proxy','amihud_illiq','asset_growth','current_ratio','equity_growth','holder_change','idio_skewness','idio_vol','max_ret_20','operating_margin','quick_ratio','updown_vol_ratio']
M-F = []

# #152 —— 三处计数与键集
DEAD_EVIDENCE 28 · DEAD_BUY_SOURCES 6 · json updated=2026-09-12 n=32
json-DEAD = ['analyst_upside','dt_inst_net','insider_net','size','smart_analyst']
DEAD-json = ['holder_change']

# #145 —— total_mv 覆盖（<EXCLUDED_DATA_ROOT>/database/market_data.db, mode=ro）
2026-09-08 6863 5207 1577 | 09-09 6863 5207 | 09-10 6863 5206 | 09-11 6865 5206
2026-09-14 6870 5207 | 09-15 6868 5205 | 09-16 6873 5206 | 09-17 6879 5209
2026-09-18 6882 5209 | 09-21 6882 5209 | 09-22 2231 1491 | 09-23 2234 1491 | 09-24 2234 1491
⇒ 09-15/09-16 已在基线内（#145 残留判据消）；09-22..09-24 为新缺口 ~4,650 行/日
# 对照 stock_daily：09-21..09-24 = 7072 / 7078 / 7075 / 7069（正常）

# #123 —— 死/重复脚本
ls *backfill*.py scripts/*backfill*.py | grep -v __pycache__ | wc -l   → 64
```
