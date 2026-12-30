# FACT_STILL_OPEN 只读复核 —— 分片 **S5**

只读复核。⛔ 未改任何被跟踪文件 · ⛔ 未写账本 · ⛔ 未跑 git 写命令 · ⛔ 未打印任何凭据 · ⛔ 未动生产库（`<EXCLUDED_DATA_ROOT>/**` 只读访问）· ⛔ 未跑采集/回补脚本。
Python = `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8`。

## 0. 分母与出处（⚠ 与任务消息里的数字不符，先钉住）

- 任务消息写「**指定的 19 条**」，而**实际点名的条目 = 14 条**。
- 我实测 `docs/keep-reason-taxonomy-20260926/keepclass.json`：`shard` 以 `S5` 开头的记录 **22** 条，其中 `reason_type == FACT_STILL_OPEN` **14** 条。
- 这 14 条的 `id`/`rec_idx` 与任务消息里的点名单**逐字一致**（含 `S5(rec21)/6`、`S5(rec28)/6` 两个同 id 不同 rec 的条目）。
- ⇒ ⭐ **我按 14 条执行**；「19」既不等于 14（消息自己的点名单）也不等于 22（S5 全部 keep），**该数字无出处，已标未核**。

```
python -X utf8 -c "import json;d=json.load(open('docs/keep-reason-taxonomy-20260926/keepclass.json',encoding='utf-8'));s5=[r for r in d if str(r.get('shard','')).startswith('S5')];print(len(s5), len([r for r in s5 if r['reason_type']=='FACT_STILL_OPEN']))"
→ 22 14
```

## 1. 判决汇总（14/14）

| 判决 | 条数 | 条目 |
|---|---|---|
| **已闭** | **2** | `S5/79` · `S5/114`（⚠ 后者账本首标记仍是 `🚧`，未同步） |
| **仍开** | **11** | `S5/77`（半）· `S5/82` · `S5/112` · `S5/10` · `S5/12` · `S5/18` · `S5/19` · `S5/25` · `S5/27` · `S5(rec21)/6` · `S5(rec28)/6` |
| **非待办** | **1** | `S5(rec5)/5`（首标记 `📝`） |
| **判不了** | 0 | — |

⚠ 与 09-25 快照相比：**只有 1 条（`S5/79`）在这 14 条里是被真正收口的**。任务消息里点名的「已被收口」例子 `#150`/`#169`/`#117`/`#122` **都不在 S5 这一片**（它们在 S7/S8）。

## 2. 逐条（条目 · 账本当前首标记 · 判决 · 证据 · 修法 · 做完判据）

### S5/77 —— 盘后窗口无上界，重启路径两条不看 `_post_market_running`

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `✅`（编号行 :2380 与表行 D3 :2110 都写「收口 2026-09-27 · 提交 65f8e70」） |
| **判决** | ⚠ **仍开（半）** —— 收口的是**另一个层** |
| **已闭的那半（我独立核过）** | `src/web_server.py:1713-1720`：`crashed` / `frozen` / `stopped_stale` 三支**都**带 `and not _post_market_active()`；`tests/test_post_market_ttl_and_restart_exemption.py` 有源码级断言 `test_three_restart_paths_all_consult_the_predicate`；我跑该文件 + 两个 freshness 文件 = **21 passed**；提交 `65f8e70`（`git show --stat` 含 `src/web_server.py` +52、新测试 +124） |
| **仍开的那半 —— 而它是危害证据所在层** | `watchdog.bat` 的 `:down`(:49) 与 `:killrestart`(:67) **全文 0 处** post_market 判定（我 `cat -n watchdog.bat` 通读 160 行）；`scripts/watchdog_probe.py`、`scripts/watchdog_ctl.py` grep `post_market` = **0 / 0**。⭐ 更关键：账本 D3 行自己引的三次实测误重启 —— **09-04 15:01 / 09-15 15:46 / 09-16 15:04** —— 我逐行核 `watchdog.log:232/250/252`，**三条全是 `watchdog.bat` 自己 echo 的行**：`Daemon FROZEN (stale last_tick) - killing and restarting web_server...` 与 `Server DOWN - restarting...`（= `.bat` 的 `:59`/`:51`）⇒ ⭐ **危害发生在一个层，收口落在另一个层** |
| **修法** | 按审计 D8 已指明的「换通路」：让 `watchdog_probe.py` 把 `/api/liveness` 里的盘后状态透出（web_server 已有 `_post_market_active()`，加一个只读字段即可），`.bat` 在 `:down`/`:frozen`/`:hang` 三处先问它，命中即跳过重启本 tick。⚠ 改 `.bat` 前须先停守护（A78：cmd.exe 按字节偏移读 `.bat`，边跑边改会跳进垃圾）⇒ 那一步归用户点名（K2）；`watchdog_probe.py` 那一半无此约束，**可先做**。 |
| **做完判据** | `grep -c post_market watchdog.bat scripts/watchdog_probe.py` —— **现在实测 `0` 与 `0`**；判据 = 合计 ≥1 **且**喂靶成立：mock `/api/liveness` 返回 `{"frozen": true, "post_market_active": true}` ⇒ 探针**不得**返回 1/2（即不得触发重启），**反向**：`{"frozen": true, "post_market_active": false}` ⇒ 仍须返回 1（真冻结仍要重启）。⚠ 单向断言对「放松」方向失明，故必须双向。 |

### S5/79 —— `days_old > 2` 压在周循环上 ⇒ 每周一恒定 -20

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `✅`（:2585，「收口 2026-09-27，我独立实测」） |
| **判决** | ✅ **已闭（我独立复现，双向）** |
| **证据** | `src/web_server.py:1408 def data_freshness_stale(...)`；调用点 `:1283`；`:1477 return (days_old > 2, …)` 是 docstring `:1428-1430` 明说的**有意保留**降级兜底 ⇒ 不是残留原 bug。⭐ 我自己跑（⛔ 非转述格内自述）：`data_freshness_stale('2026-09-25','2026-09-28')`（周一，latest=上周五）⇒ **`(False, …)`**，而旧口径 `days_old=3>2` ⇒ **True**（误报）；反向：`('2026-09-18','2026-09-28')` ⇒ True · `('2026-08-28','2026-09-28')` ⇒ True ⇒ **不是「永远不报」的实现**。测试 2 文件 **11 passed** |
| **修法** | —（已闭） |
| **做完判据** | 复跑：周一 `latest=上一交易日` ⇒ False **且** `latest=一周/一月前` ⇒ True。（现在量出：False / True / True ✔） |

### S5/114 —— `_screening` 对组合不跑新颖性闸门；批内不去重

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `🚧`（⚠ **与格内文字不同步**：格内 09-26 后半段逐字写「另一半也做完了 ⇒ 本行可闭」） |
| **判决** | ✅ **已闭（代码级）** ⚠ 账本首标记未翻 ⇒ 属「**已做完的还写着待做**」 |
| **证据** | ① 批内去重：`src/agent/factor_researcher.py:300-308`（`for p_ in (batch or [])` 比对本批）；② 相关级闸门：`:316 cv = bt.composite_series(h["components"], …)` → `:325`/`:332` `if abs(r) >= NOVELTY_CORR_THRESHOLD: return False`；算不出序列时 `:319` **出声** print `[combo_novelty_gate=skipped]`（⛔ 不静默放行）；③ 入口：`src/agent/factor_backtester.py:1708 def composite_series`。我跑 `tests/test_screening_batch_dedup.py` ⇒ **5 passed**，含 `test_combo_correlation_gate_NOW_WORKS` 与 `test_uncomputable_combo_series_still_speaks_up` |
| **修法** | ⛔ 代码不用动；**要动的是账本首标记**（`🚧` → `✅`，或按本仓新符号表判 `🧊`/`📝` 中合适的一枚）。⚠ 同批另一个本仓规矩：改前先在**正确总体**上量 delta。 |
| **做完判据** | 复跑 `pytest tests/test_screening_batch_dedup.py -q` = 5 passed（现在 ✔）；**且** `grep -n "combo_novelty_gate=skipped" src/agent/factor_researcher.py` 命中 1 处（守「算不出时必须出声」）。|

### S5/82 —— 代际校验只在采集块后一个点 ⇒ stale tick 仍可带旧价下单

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `开`（格内只有一条交叉引用：与 E2 同对象两编号） |
| **判决** | **仍开** |
| **证据** | `src/agent/trading_daemon.py`：`gen_at_entry` 定义 `:446`，**唯一校验** `:571 if gen_at_entry != self._generation: return`。我实测区间：`awk 'NR>=571 && NR<=1700 && (/gen_at_entry/||/_generation/)'` ⇒ **输出恰好 1 行（就是 :571）** ⇒「只有一个校验点」成立。⚠ 审计原文引 `:439/:564`，现码已漂到 `:446/:571`（本仓规矩：引用写符号名） |
| **修法** | 在下单调用之前（`_execute_trading_cycle` 内、实际 `place_order`/`portfolio.buy|sell` 之前）再放一次代际校验；最小形状 = 把 `:571` 那个谓词抽成 `_gen_ok(gen)` 并在下单点复用（⛔ 不复制字面量） |
| **做完判据** | `awk 'NR>=571 && NR<=1700 && (/gen_at_entry/||/_generation/)' src/agent/trading_daemon.py \| wc -l` —— **现在 = 1**；判据 = ≥2，**且**新增那处的行号 < 第一个下单调用点。喂靶：构造 generation 变化 ⇒ 旧 tick 必须在下单前 `return`（可 monkeypatch 计数下单调用 = 0）。 |

### S5/112 —— PIT 泄漏两处（行业分类用当前快照；ST 用今天的名字判历史）

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `开` |
| **判决** | **仍开**（两半我都在源码里逐字核到） |
| **证据** | ① `src/agent/factor_backtester.py:716` 逐字 `return {r[0] for r in c.execute("SELECT code FROM stocks WHERE name LIKE '%ST%'").fetchall()}`（用 `name` = 今天的名字）；② `:729 def _load_industry` → `:732` 逐字 `"SELECT code, industry_sw_l1 FROM stocks"`（当前快照、无生效日）。⭐ 两处都读 `stocks` 当前表 ⇒ **换列（`is_st`）只改准确度、不改时间性**，cell 的判断我复核成立 |
| **修法** | cell 自己给的唯一真修法：建**带生效日**的行业/ST 历史（`industry_history(...)` 或加 `industry_sw_l1_effective_date`），两处查询按 `asof` 取。⚠ 属数据依赖的设计决定（⛔ 不是「顺手修」） |
| **做完判据** | cell 给的 `grep -n "name LIKE '%ST%'" src/agent/factor_backtester.py` 命中 0 **是必要不充分**（cell 自己逐字写了「只改到 0 而不建历史表 = 未闭合本条」）⇒ 判据应为：`grep -c "effective_date\|industry_history" src/agent/factor_backtester.py` ≥1 **且** 两处查询带 `asof` 参数。现在实测 = 0。 |

### S5/10 —— `daily-check` 未接 cron；7c 检测每天不会被跑

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `开` |
| **判决** | **仍开**（⚠ 残余本质是**用户决定**，见下） |
| **证据** | ① 计划任务：`schtasks /query /fo CSV /nh`（PowerShell 通路亦可）⇒ `FinAgent_*` **20 个名字 / 21 行**（`FinAgent_Watchdog` 重复两行），**无任何 `DailyCheck`**；② 仓里**没有** `scripts/*daily*check*.bat\|.ps1`（`find -iname "*daily*check*"` 只命中 `.claude/skills/daily-check.md` 与一次性件 `scripts/_daily_check_20260825.py` + `_daily_check_out.txt`）；③ `check_summary_consistency.py` **无调度入口**（grep 只命中 `src/agent/factor_registry.py` 的注释 4 处 + `tests/test_summary_consistency_guard.py`）⇒「无入口」成立。⚠ **一处与审计措辞不符（很小）**：审计写「无程序化调用者（只在 skills/docs 被提及）」，而 `tests/test_summary_consistency_guard.py:44` 用 `importlib` 载入并调 `csc.main()` ⇒ **有一个 pytest 消费者**（但那不是调度入口，不推翻结论） |
| **修法** | ⭐ cell 已推出唯一与已裁设计相容的形状：按 **A22**（别新建入口、挂已有通道）挂进**已有的**进程内 `TradingScheduler`（`src/agent/scheduler.py:152-173` 的 14 事件表）⇒ ⚠ 改 daemon 事件集 = 行为变更 ⇒ **归用户点名** |
| **做完判据** | `src/agent/scheduler.py` 的调度表中出现该检查（或 `schtasks` 里出现该任务）—— **现在两条通路都量到 0**。⚠ 只读检查，风险低，但它改的是 daemon 行为 ⇒ 判据成立 ≠ 可自行做。 |

### S5/12 —— PandaData 模块未购买 / 未接线

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `开`（格内⚠ 仍只有「开」一个字，无判据） |
| **判决** | **仍开**（本仓侧我实证；**账户侧那一半判不了**） |
| **证据** | `scripts/data_source_registry.py:127` 逐字 `"scripts": [],  # 未接线; 契约 doc-only 已 clone 到 ~/.pandadata_skill(...)`；`:120-126` 的 `quota` 字段逐字记着「09-16 实测: init_token 登录 OK, 但 get_stock_daily/... 全报「ServiceError: API访问权限不足」→ T0 入门=纯流量配额, 0 数据模块」。⭐ 我实测 `grep -rn "pandadata\|panda_data" src/ --include=*.py` ⇒ **零命中** |
| **修法** | 本仓侧无可修（它就是「未接线」的记录）；**账户侧**须登第三方控制台看模块清单 —— 本片工具池无此通路 ⇒ 那一半**判不了** |
| **做完判据** | `scripts/data_source_registry.py` 的 `panda_data.scripts` 非空 **且** `grep -rn pandadata src/` 非 0 —— **现在 = `[]` 与 0** ⇒ 判据明确地「未满足」。 |

### S5/18 —— `.pipeline_done_*` 标记停在 09-09

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `开`（格内 09-27 16:0x 补了机制 + 一条判据） |
| **判决** | **仍开（事实仍在）** ⚠⚠ **但 cell 自己给的那条判据是恒真的** |
| **证据** | 我实测：`ls -1 /d/FinAgentData/.pipeline_done_* \| wc -l` = **43**；`sort \| tail -4` 末两个 = `.pipeline_done_2026-09-09_post` / `_pre` ⇒ 「停在 09-09」成立。机制我复核 cell 的读法：`src/cli/app.py:101-104` 的幂等闸（`marker.exists() ⇒ 打印 already completed ⇒ return`）|
| **⚠⚠ 判据问题（本条最该看的一点）** | cell 给的做完判据 = 「**这个数不再增长**」⇒ ⭐ **它今天就已经满足**（数现在没长）⇒ 按它自己的判据本条**可闭**，而 cell 的结论却是「⛔ 本条仍 ⏳ 开」⇒ **两者矛盾** ⇒ 这是一条**恒真判据**（准则 06：问「它在什么输入下会为假」—— 答案是「只有调度复活」，而那正是**要保留本条**的理由，不是闭它的理由）。|
| **修法** | 二选一：① 若按 cell 09-27 的论证（CLI 自动调度是**已记录的**停机状态，`CLAUDE.md` 自己写着三个计划任务全部 Disabled）⇒ 本条**不是缺陷**，正确处置是换一枚**登记标记**（`🧊` 已裁决 / `📝` 记录），⛔ 不是留 `开`；② 若要留 `开`，判据必须**有向**（例：标记数**恢复增长** ⇒ 提醒「调度被复活」，本条转为核对） |
| **做完判据** | ① 的判据 = 首标记不再落在 `_LEAD_OPEN`；② 的判据 = 「标记数 > 43 时告警」这类**可变假**的谓词。现在这条「数不再增长」在 43 上**恒真**。 |

### S5/19 —— `structural_validation_state.json` 停在 09-07（红利低波防御 consec_fail=2）

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `开`（格内 09-27 12:3x 补了机制 + 三出口判据 + 核对日 **2026-10-01**） |
| **判决** | **仍开**（⏳ 3 天后才有答案） |
| **证据** | 我实测 `cat /d/FinAgentData/database/structural_validation_state.json` 逐字 `{"国债负相关": {"consec_fail": 0, "last_date": "2026-09-07"}, "红利低波防御": {"consec_fail": 2, "last_date": "2026-09-07"}, "恐慌反弹": {"consec_fail": 0, "last_date": "2026-09-07"}}`；`ls -la` ⇒ 198 B、mtime **Sep 7 02:16** ⇒「停在 09-07」成立。通路我核到：`src/web_server.py:2558-2559` `from src.agent.execution_pipeline import run_daily` → `exec_report = run_daily(today)`；`src/agent/execution_pipeline.py:562 if _is_month_end(asof):` → `:566 structural_validator.check_and_alert(asof)` |
| **修法** | ⛔ 本条无需改代码（机制实测是好的）⇒ 要做的是**盯 09-30**（9 月最后一个交易日）。⚠ 附带一条 cell 已记的真缺陷：状态文件分不出「月末钩子跑的」与「手动 CLI 跑的」（两条路都写同一个 `_STATE_FILE`），且告警被两层 `try/except` 吞（`execution_pipeline.py:568` `logger.exception` 后**继续跑**；`check_and_alert` 内层 `get_notifier().send` 失败只 `logger.warning`）|
| **做完判据** | 读该 JSON 的「红利低波防御」(last_date, consec_fail) ⇒ 出口① `last_date=2026-09-30` 且 `consec_fail` 2→3（钩子跑了，转人工确认）· 出口② `2026-09-30` 且 `consec_fail=0`（转 PASS，无事项）· 出口③ `last_date` 仍是 `2026-09-07` ⇒ ⛔ 钩子没跑 ⇒ 去 logs 找 `结构校验失败(不阻断盘后流水线)`。**现在实测：`2026-09-07` / `2`（= 出口③ 尚不能排除）**。 |

### S5/25 —— 等权偏小盘 + `selection=0.10` 固定；市值权/逆波动率权未做全

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `开`（格内只有「开」一个字，无判据） |
| **判决** | **仍开** |
| **证据** | `src/agent/factor_backtester.py:1583` `selection: float = 0.10`（`backtest_series` 定义处默认值，与审计逐字一致）；`:1613`/`:1642` 亦为 `0.10`。市值权/逆波动率权：`grep -n "market_cap\|逆波动\|等权"` ⇒ 只命中 `:26` 模块 docstring 的「基准=当日全市场**等权**均值 fwd_ret」与 `:495` 注释、`:1771` smoke 打印 ⇒ **无任何实现** ✔ |
| **修法** | ⚠ 审计自己标了 D12：「未做**全**」是**程度词** ⇒ **先定义「全」**。建议定成可验的形状：加权方式可配置（`weights_mode ∈ {equal, market_cap, inv_vol}`）且后两种各有测试 |
| **做完判据** | `grep -c "inv_vol\|逆波动率权" src/agent/factor_backtester.py` ≥1 **且** 对应分支有断言测试。**现在 = 0**。⚠ 另：cell 自记「#198 部分扫」这一半**仍未核**（本片亦未核）。 |

### S5/27 —— `_fix_366_split_field` 教训未沉淀（长跑脚本应写代码签名）

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `开`（格内 09-26 已标「这只是**记录**，⛔ 不是**修**」） |
| **判决** | **仍开**（我实证 09-26 那条自述成立） |
| **证据** | 我实测 `grep -rn "rev-parse HEAD" src/ scripts/` ⇒ 只命中 `scripts/collect_evidence.py:58`（取证脚本，非长跑作业）+ 它的 `.pyc`；`grep -rln "代码签名" src/ scripts/` ⇒ **0 个文件**（那条沉淀落在**记忆库**，不在代码里）⇒ 代码层「没有任何长跑脚本写代码版本签名」成立 ✔ |
| **修法** | 在一个真正的长跑作业（`run_daily` 或 `collect_*`）启动时把 `git rev-parse HEAD` + 启动时刻写进它的输出/日志头（⛔ 不是再写一条记忆） |
| **做完判据** | `grep -rn "rev-parse HEAD" src/ scripts/ \| grep -v collect_evidence` 命中 ≥1，且被命中的是长跑作业。**现在 = 0**。 |

### S5(rec21)/6 —— #344 研究轨信号日志出口；`t3_band.select_t3_candidates` 全只读无 INSERT

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `开`（格内只有「开」一个字） |
| **判决** | **仍开** |
| **证据** | 我实测 `grep -c INSERT src/agent/t3_band.py` = **0**（「全只读无 INSERT」逐字成立）；`grep -n "def select_t3_candidates" src/agent/t3_band.py` ⇒ `:36` ⇒「无观察层出口」成立 ✔。⚠ 审计原文引 `:36` 仍在，未漂 |
| **修法** | 加一条评估轨信号日志的写路径（cell 已预警：**完成后会新建 INSERT 写路径 ⇒ 须重跑 `audit_write_paths.py`**）|
| **做完判据** | `grep -c INSERT src/agent/t3_band.py` ≥1 **且** `python scripts/audit_write_paths.py` 绿（新写路径已登记）。**现在 = 0**（尚未开始）。 |

### S5(rec28)/6 —— 前向影子实现：数据侧与 D5 挂载点均未做

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `🚧` |
| **判决** | **仍开** |
| **证据** | ① 文件在：`src/agent/forward_shadow_gate.py`（10496 B, mtime 2026-09-24 01:00）· `tests/test_forward_shadow_gate.py`（8460 B）；② `pytest --collect-only` = **13** tests（账本先写 12，其紧接一段已记「+1 = 新锚」⇒ 13 与它自洽）；③ `c_upper: str` `:61` 注释逐字「**无默认值**」+ `:69` 运行期抛错 ✔；④ `grep -rn forward_shadow --include=*.py src/ scripts/`（排除模块自身）⇒ **0** ⇒ 未接生产 ✔。⭐ ⑤ **未做的五项在模块自己的 `:167-171` 逐字列着**（准则 19：先读它自己声明的规矩）：「① 数据接入 ② 悲观填充 ③ 涨停日按未成交不计观测 ④ 剔除 >15%/>30% ⑤ D5 的挂载点」—— 我通读该区间，**五项在模块里都没有实现** ✔ |
| **修法** | 按模块 `:167-171` 的自陈清单逐项做；⚠ 但 cell 更早的 09-24 01:3x 记录指出**前向影子的输入不存在**（17 条假设前 6 条全 `rejected@res:A1`、无 `forward_shadow` 表）⇒ ⛔ 「数据接入」的前置是**先决定接谁**（那是用户的决定） |
| **做完判据** | `grep -rn forward_shadow --include=*.py src/ scripts/ \| grep -v forward_shadow_gate.py \| wc -l` **现在 = 0**；判据 = ≥1（有消费者）**且** `:167-171` 的清单里 ①⑤ 已被划掉（模块 docstring 更新）。 |

### S5(rec5)/5 —— 24 个月样本外测试（「只否证，不证实」）

| 字段 | 内容 |
|---|---|
| **账本当前首标记** | `📝`（= **记录 / 非待办**，按 `backlog_status.NOT_TODO_MARKS`） |
| **判决** | ⚠ **非待办** —— ⛔ 不属未收口；审计把它归 `FACT_STILL_OPEN` 是**误归** |
| **证据** | 该行住在 `docs/backlog-master-20260917.md:85` 的**三列决定表**（`\| # \| 事项 \| 决定 \|`），内容是**刻画**（「筛掉明显不行的 ✔ / ⛔ 不能回答『是否有效』…它去掉的是【模型】的污染，没去掉【人】的」）⇒ **没有动作项**。审计的 `why` 里那两条 K（K1「未部署」+ K7）指的**是夜场 #6（前向影子实现）那个对象**，不是本行 ⇒ ⭐ 本条 = README §2 自己标出的那个 D12 无桶问题的实例 |
| **修法** | ⛔ 无需动作；要改的是**分类**：本行应从 FACT_STILL_OPEN 里移出（它是 `📝`），⛔ 也不该被算成「已完成」 |
| **做完判据** | 不适用（登记类）。可复跑的对账 = `backlog_status.parse()` 里本行首标记 ∈ `NOT_TODO_MARKS` ⇒ 不进 `--open`。 |

## 3. 最有把握 3 条

1. **`S5/79` = 已闭** —— ⭐ 证据是**我跑出来的**，⛔ 不是转述格内自述：旧口径在未来那个周一上误报、新判据不误报、**且反向**（真陈旧仍报）。三个数（False / True / True）一条命令可复跑。
2. **`S5/112` = 仍开** —— 两半都在源码里**逐字**可指（`:716` 与 `:729-732`），且「换列不解 PIT」这一步我自己复核过（`stocks` 没有生效日列 ⇒ 两个候选列都是「今天的值」）。
3. **`S5(rec28)/6` = 仍开** —— 五项未做写在**模块自己**的 `:167-171`（准则 19：先读对象自己声明的规矩）⇒ 不是我替它定的清单。

## 4. 最没把握 3 条

1. **`S5/77` —— 我判「仍开（半）」，而这条你要亲自裁。** 争点是「账本那个对象到底是哪一层」：表行 D3 的**文字**指向 `web_server._health_monitor` 三支（⇒ 已闭），而 D3 行**自己的危害证据**（09-04/09-15/09-16 三次误重启）我逐行核过，**全部是 `watchdog.bat` 打的日志行**（⇒ 仍开）。两个读法都自洽，而它们给出**相反**结论。⚠ 若按「账本对象」判 ⇒ 已闭；若按「危害证据所在的层」判 ⇒ 仍开。**我选了后者并在表里写明了两半。**
2. **`S5(rec5)/5`** —— 我判「非待办（`📝`）」，依据是账本首标记 + 它是决定表的一行；而审计的 K1/K7 依据指向的是**另一个对象**（夜场 #6）。若你要的是「#5 作为待办」的判决，我的答案会变。
3. **`S5/18`** —— 我同时给出两个方向：**事实仍在**（43 个标记、max 09-09 ⇒ 仍开）与 **cell 自给的判据今天已满足**（⇒ 按它可闭）。⭐ 我不确定你要判的是「事实」还是「判据」，两者在这里**分叉**。

## 5. 值得当场做的 2 条（给队长）

1. **`S5/77` 的层错** —— `.bat` 的 `:down`/`:killrestart` 仍是**零** post_market 感知，而它是 09-04 `database is locked` 那类事故的**肇事层**（日志逐行可证）。最小可做件 = `scripts/watchdog_probe.py`（纯 Python，无 `.bat` 字节偏移约束）把 `/api/liveness` 的盘后状态透出；`.bat` 那一半须先停守护 ⇒ 归用户点名。**不修则 09-04 那类会复现**，而账本现在显示它「已收口」。
2. **`S5/18` 的恒真判据** —— 它给的「这个数不再增长」**今天已满足** ⇒ 这条要么闭、要么换一条**可变假**的判据；留着会永久占一个未收口位。⚠ 这正是本仓「只给诊断不给判据的条目结构上永远关不掉」的**镜像新形态**：这次给了一条**恒真**判据，看起来更完备、实际同样关不掉。

⚠ 另记一条**有时限**的（不是「当场做」但别忘）：`S5/19` 的 09-30 是 9 月最后一个交易日，红利低波防御 `consec_fail` 已 2 ⇒ 若无变化会推到 3 触发「连续 3 月 FAIL」告警，而该告警被两层 `try/except` 吞（只留一行日志）。账本已排核对日 2026-10-01。

---
**口径与自证**：本报告 14 条 = `keepclass.json` 里 `shard` 以 `S5` 开头且 `reason_type == FACT_STILL_OPEN` 的全部记录（14/14，无遗漏、无重复计数；`S5(rec21)/6` 与 `S5(rec28)/6` 按 `rec_idx` 分别处理）。
所有「仍开」判决均附**一条我本人跑过的命令 + 它的输出**；所有引用按 **符号名（文件:行）**，行号仅作附注。
