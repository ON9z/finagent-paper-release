# 缺口 53 · 片 3 分诊（脚本 / 调度 / 接线 / 可观测性 · 10 项）

> ⛔ 本件**只读**：未改账本、未改源码、未写库、未跑 git 写命令。
> 基准快照：`docs/backlog-master-20260917.md` 共 **4956** 行（与 `exec53-authmap.md §4` 冻结值一致）。
> 所有标「实测」的都是**本分诊会话现跑**，命令与输出摘要在该条 `evidence` 里；标「⚠ 未核/转述」的**没跑**。
> 唯一地址按【账本自带 uid】定位（裸 id 会撞：`4` 在账本里有 11 行、`2` 有 10 行）。

| uid | 行 | class | 那一件事 |
|---|---|---|---|
| `3` | L1706 | **DECIDE** | 问财：接线 / 标不做 / 采购 —— 三选一 |
| `4` | L1707 | **DECIDE** | macro_data 未消费：接法需先裁 |
| `T7` | L2144 | **BLOCKED-AUTH** | 宽度恐慌：代码已修，剩「接线」 |
| `2` | L2265 | **BLOCKED-RESOURCE** | #352：卡在 PandaData 采购 |
| `10` | L2275 | **BLOCKED-AUTH** | daily-check→TradingScheduler |
| `27` | L2297 | **BLOCKED-AUTH** | 14 个长跑作业加代码签名 |
| `38` | L2323 | **BLOCKED-AUTH** | 概念板块裸 PID 锁 |
| `72` | L2387 | **DONE_RECORD** | watchdog 预算网已接线且在跑 |
| `119` | L2461 | **DONE_RECORD** | optimize_db 已修+已部署+已实测 |
| `121` | L2463 | **DECIDE** | launch_backfills：删脚本 / 修判据 |

---

## `3` · L1706 · 问财 iwencai 未接线 · **DECIDE**
`sec = 📄 2026-09-22 晚：孤儿待办回收（建入口，用户点破「做了又丢」）`

- **事**：账本 09-25 已把本格前提否证 ⇒ 现在剩的不是「接线」这一条动作，而是三选一：**接线 / 标不做 / 采购**，且「接线」那支自带一个前置件。
- **本笔实测（两半是分开的）**：
  - 资讯半 **已通**：`search_iwencai` 在 LLM 工具表里（`src/agent/orchestrator.py:1139`），且 `registry.py:132` 逐字「**免 API key**」。
  - 选股半 **被闸**：`grep -n AI_SELECT_ENABLED src/agent/orchestrator.py` ⇒ `:65 AI_SELECT_ENABLED = False`；`:1360` 才是使用点。
  - `.env`：`grep -c IWENCAI_API_KEY .env` ⇒ **0**；`grep -c HITHINK_FINANCE_API_KEY .env` ⇒ **1**（两把 key 不同，符合 09-25 纠偏；⛔ 未读值）。
  - 该开关自己的注释（`orchestrator.py:60-64`）逐字：「要重新启用必须**改代码**，并在改之前先补上 **L0 评估集**与双账户审计」。
- **做完判据（可复跑）**：二选一落格 —— ①「接线」⇒ key 存在 **且** `AI_SELECT_ENABLED` 为 True **且** L0 评估集在仓；②「不做/采购」⇒ 格首改 ⛔ 并写明理由。
- **卡点**：开 `AI_SELECT_ENABLED` = 开交易选股开关（生产行为）· key 未采购 · L0 评估集未建。
- ⚠ 前序审计 `AUDIT-S6.json#3 = stale / update_cell / [K1,K2]`，why 尾句逐字「K1/K2 ⇒ 不许闭」。

## `4` · L1707 · macro_data 落库但 regime.py 未消费 · **DECIDE**
`sec = 同「孤儿待办回收」节`

- **事**：数据已就位且新鲜，**接线是一次设计决定**（账本 10-02 逐字「接法需先裁」）—— 不是一条现成动作。
- **本笔实测**：`grep -c -i macro src/analysis/regime.py` ⇒ **0**（rc=1，未 pipe）· `macro_data` 全仓消费者只有 `collect_macro.py` 自己（:35 建表 / :68,78,96,114 写 / :73,75 自读）· 只读连生产库 `COUNT(*) = `**1781**、`MAX(period) = `**2026-09**（与账本 10-02 笔一致）。
- ⚠ **落点在生产路径上**：`src/analysis/regime.py` 被 `trading_daemon.py:1327`、`orchestrator.py:797`、`market_breadth.py:199`、`cli/analyze_commands.py:155` 消费 ⇒ 一旦裁「接」，执行面属 **BLOCKED-AUTH** 形状。
- **做完判据（审计给的可证伪形式）**：「`regime.py` 出现 macro 消费即闭」⇒ 复跑上一条 grep 由 0 变 ≥1；或裁「不接」并把理由写进格。
- **卡点**：接法待裁 · 落点在 trading_daemon。前序审计 `AUDIT-S6.json#4 = ok / keep / [K1]`。

## `T7` · L2144 · risk_manager 宽度恐慌恒触发并锁存 · **BLOCKED-AUTH**
`sec = 🔴 交易/执行路径 专项（第 1 路）`

- **事**：**「修」半已完成**（首标记「未修」已过期）；剩下的是「**接线**」那半 ⇒ 改交易风控。
- **本笔实测**：`git log --oneline -1 7cbbe48` ⇒ `7cbbe489 T7 修复：宽度恐慌窗口改按【真实交易日】，并松开闩锁`；回归文件 `tests/test_t7_breadth_window_is_trading_days.py` 在（5964 B，10-01 03:03，账本记 6 passed）。
- **零调用者复现**：`grep -rn check_market_breadth src/ scripts/ tests/ --include=*.py` ⇒ 定义 `risk_manager.py:356` · **唯一调用** `scripts/_test_lastmile.py:35` · 另两处**非同物**（`hunter_strategy.py:148` 的 `_check_market_breadth_db` 是另一个方法；`trading_daemon.py:301` 是一条「同名但是另一个对象」的注释）。
- **做完判据（可复跑）**：① `python -X utf8 -m pytest tests/test_t7_breadth_window_is_trading_days.py -q` ⇒ 6 passed（修半）；② 接线半 ⇒ 上一条 grep 不再只剩测试脚本；或裁「不接/删」并写进格。
- **卡点**：接线 = 改交易风控（生产路径）⇒ 需用户点名。`AUDIT-S8#T7` 逐字警告「一旦接进盘前流程即阻断全部交易」。

## `2` · L2265 · #352 死磕因子挖掘（第 0 层输入扩充）· **BLOCKED-RESOURCE**
`sec = 真待办 · P1〔研究/开发 — 原 P0 下移〕`

- **事**：卡点是**资源**：`P0-2` 逐字末尾「依赖 Panda…」（= PandaData），片 6 的 `12` 逐字记「PandaData 模块：采购决定」⇒ 第 0 层输入**要花钱买**。
- **做完判据（账本给的可复跑形式）**：「那份假设队列的 mtime 不是陈旧的」⇒ 判据 = 假设队列 mtime 比 09-27 基线（`2026-09-24 12:13`）更新，或该链假设数不再是 0。⚠ 账本自标「不替它定『扩充到多少算够』」= 设计决定，**未核**。
- ⚠ **未核（转述账本 09-27 笔）**：假设队列陈旧 4 天这一测量，本笔**没有重跑**。
- **卡点**：PandaData 未采购（钱）· 上游 `12` 未闭（`AUDIT-S5#2 = ok/keep/[K2,K6]`）· 次级待裁「29 条字段取哪几条」（K2）。

## `10` · L2275 · daily-check 未接 cron · **BLOCKED-AUTH**
`sec = 真待办 · P1（可观测性 / 静默累积）`

- **事**：账本已把「未接线」这个**框定本身**打了问号（`daily-check` 是**人/agent 调用的 skill 文档**，本脚本是独立一致性检查器）。唯一与 `A22`（别新建入口）相容的形状 = 挂进【已有的】进程内 `TradingScheduler` ——⚠ 但那是**改 daemon 的事件集**。
- **本笔实测（「无入口」在三条通路上成立）**：
  - `Get-ScheduledTask | ? TaskName -like 'FinAgent*'` ⇒ **20 条**，逐条看**无 `FinAgent_DailyCheck`**；
  - `ls scripts/*daily*check*.bat` ⇒ No such file；
  - `grep -rn check_summary_consistency src/ scripts/ --include=*.py` ⇒ 仅 `factor_registry.py` 的 4 条注释 + 脚本自身用法行，**无调度/daemon 调用点**。
- **做完判据（可复跑）**：若「接」⇒ `scheduler.py` 的事件集出现以该脚本为动作的新事件（`SCHEDULE` 事件数由 **14** 变 15，`EVENT_BUDGET_MIN` 键集随之相等）；若「不接」⇒ 把决定写进格。
- **卡点**：改 daemon 事件集 = 生产行为 ⇒ 需用户点名。`AUDIT-S5#10 = ok/keep`。

## `27` · L2297 · 长跑脚本应写代码签名 · **BLOCKED-AUTH**
`sec = 真待办 · P2（研究/接线）`

- **事**：**子项 A（定义对象集）已落定**，剩下**子项 B（实施签名）** = 给 14 个生产调度作业各加「脚本名 + git rev + 启动时刻」⇒ 改代码 ⇒ 账本逐字「归用户点名」。
- **本笔实测（对象集，用 ast 取、⛔ 不猜正则）**：`src/agent/scheduler.py:91` 的 `SCHEDULE`（list of tuples）= **14** 个唯一事件名；`:200` 的 `EVENT_BUDGET_MIN` = **14** 键；**`S-E = []` · `E-S = []`**（这条不变量**能变假**：有人加 SCHEDULE 项却忘了加预算就红）。
- **做完判据（可复跑）**：子项 A ⇒ 断言两张表键集相等；子项 B ⇒ 14 个作业启动时每个至少写一行签名（清单外 ⛔ 不要求）。
- **卡点**：改 14 个生产调度作业的代码 ⇒ 需用户点名。⚠ 账本自记弱点：对象集的时长依据是**人写注释**（非机器可读）。`AUDIT-S5#27 = ok/keep`。

## `38` · L2323 · 概念板块锁是裸 PID 文件 → PID 复用静默跳过采集 · **BLOCKED-AUTH**
`sec = Bug · 其他手查`（判词在**同对象的别名 `O2`** 那一行，本行只是编号入口）

- **事**：**修它 = 改一个写生产库的脚本** ⇒ 按用户指令「凡涉生产库一律不动」⇒ 只判不动、等用户点头。
- **本笔实测**：脚本在**仓根** `collect_concept_boards_ths.py`（18003 B）—— `:46 DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"` · `:57 LOCK_FILE = …\_concept_board_backfill.lock` · `:176 def _acquire_lock()`（`:177 os.path.exists` + `:179 int(open(LOCK_FILE).read().strip())` = **裸 PID、无身份校验**）· `:196 open(LOCK_FILE, "x")`。仓内引用只有 `scripts/longrun_sentinel.py:133,146`（哨兵登记，非修复）。
- **做完判据（可复跑）**：用**临时**锁文件喂「锁存在但 PID 已被无关进程占用」的样本 ⇒ `_acquire_lock()` 必须为 False **且必须出声**（⛔ 不静默跳过）。修法形状已记在 `O2` 格内（`open(...,"x")` + 属主校验）。
- **卡点**：写生产库 ⇒ 用户指令禁动 · 处置口径待点名 · 与 `121` 应**同批裁**。`AUDIT-S7#38 = ok/keep`；`AUDIT-S6#O2 = ok/keep/[K1]`。

## `72` · L2387 · watchdog 重启风暴（timeout.exe 秒退 → 单分钟 190 次）· **DONE_RECORD**
`sec = 审计 · 守护/调度`

- **事**：把重启预算安全网接进 `watchdog.bat` 并部署 —— **已满足**；只剩关闭动作（归用户）。
- **本笔实测（接线在生产文件里活着）**：
  - `watchdog.bat:18 set CTL=…\scripts\watchdog_ctl.py` · `:127 for /f … ('call "%PYTHON%" -X utf8 "%CTL%" budget')` · `:141-142` pace 子例程 · `call :prestart`×2（:52,:70）· `call :pace`×4（:54,:87,:89,:92）；
  - `sed -n '108,135p'` ⇒ 注释逐字「ALLOW / BACKOFF <sec> / **TRIP**（a human runs `watchdog_ctl.py reset`）… unparseable budget ⇒ **fail CLOSED**」；
  - `ls logs/restart_and_verify_*.log` ⇒ 每天一份（最近 2026-10-05 08:00），单份 **22 行**（对照风暴期「单分钟 ~190 次」）。
- **为什么不是「仍开」**：本行首标记的依据是「判据是『**已部署**』而不是『文件里有』」（审计 09-25 的 K1/K2）—— 而部署发生在 **09-26 18:23**（`watchdog.bat` mtime 09-26 18:20:58、活进程 CreationDate 2026/10/1 14:51:23、提交 `bb21053`），**晚于**那次审计 ⇒ K1 的事实前提已被时间推翻。
- **照实保留两条边界（账本明写）**：㈠ 预算 TRIP 后要**人跑** `watchdog_ctl.py reset`（fail-closed 的设计代价）；㈡「**谁触发停守护 / 预算被谁用光**」仍**未核**。
- ⚠ **附一条本笔发现（⛔ 只报未改）**：切片提案 `row 26`（`72`）的「要你点头的那一件事」写的是「批准「把补丁 3 提上台面」（跨进程锁 job_lock.py）」—— 本笔复量 **`补丁 3` 全账本只出现在 L2231（uid=`1`）**（出处 `docs/evidence-20260919-p01.md:336`）⇒ 该 row 的 one_action 疑为**从 uid=`1` 串过来**。

## `119` · L2461 · optimize_db/vacuum_db 单库锁失败即中止全部 · **DONE_RECORD**
`sec = 根脚本 · 其余`

- **事**：cwd 依赖已修（10-01，走**降级档** `--apply --analyze-only`）、计划任务已改、**判据④已实测**（10-05，已 append 进账本）⇒ 事已做完，只差关闭。
- **本笔独立复核两件**：
  - `powershell Get-ScheduledTaskInfo -TaskName FinAgent-DB-Optimize` ⇒ LastRunTime **2026/10/4 2:00:00** · LastTaskResult **0** · NextRunTime **2026/10/11 2:00:00**（本笔现跑）；
  - `git log --oneline -1 fad2790c` ⇒ `fad2790c 账本: 落两条本轮实测（W29 判据反向分支「该重判」/ **119 判据④已实测**）`，`git show --stat` 含 `docs/backlog-master-20260917.md | 6 +-`；
  - `_cells.py 119` 读到 10-05 append 段逐字存在。
- ⚠ **未重跑（转述账本 10-05 笔）**：`sqlite_stat1` 行数（10-01 基线 minute_bars 8→15 · market_data 18→115）。
- **关闭前必须保留一句**：「**vacuum_db 半不是缺陷**」（09-27 已判其腐烂；`AUDIT-S8#119 = stale / split / [K5]`，账本**未 split**，改成就地订正）。

## `121` · L2463 · launch_backfills.py 硬编码 PID 等待 · **DECIDE**
`sec = 根脚本 · 其余`

- **事**：审计 `action=update_cell` 且 `why` 明写「处置（**删脚本** or **修判据**）需点名」⇒ 是**方向选择**，不是一条现成动作。
- **本笔实测（机制逐字成立）**：`launch_backfills.py`（**仓根**）`:19 WAIT_PIDS = [27416, 2516]` · `:22 def _running(pid)` · `:33 while any(_running(p) for p in WAIT_PIDS) and waited < 25 * 60:` · `:36 still = [p for p in WAIT_PIDS if _running(p)]`。
- **为什么仍开**：那两个对象**已消失**（账本 09-27 用 python `subprocess` 跑 `tasklist /FI "PID eq …"` 复验，逐字「没有运行的任务匹配指定标准」）⇒ 本条指的是**空处**；但隐患（PID 复用 ⇒ 空转 25 分钟 / 误判退出）不因对象消失而消失。
- **做完判据（可复跑）**：二选一 —— ①删除 ⇒ `ls launch_backfills.py` ⇒ No such file；②保留/修判据 ⇒ `WAIT_PIDS` 改为身份可证的方式，且让「跳过/误判」**变响**。
- **卡点**：处置口径待点名 · 与 `38`/`O2` **同病根、应同批裁**（账本 09-29 已补反向交叉引用）。`AUDIT-S8#121 = ok/update_cell/[K9,K2]`。

---

## 汇总（给队长）
- **可闭（只差关）2 条**：`72`、`119` —— 两条都有**本笔现场复量**的产物级证据（`72`：`%CTL% budget` + `:pace` 在生产 `.bat` 里；`119`：`LastTaskResult=0` + 账本 append + 提交 `fad2790c`）。
- **待裁 3 条**：`3`（三选一）、`4`（接法）、`121`（删/修方向）。
- **待授权动生产 4 条**：`T7`、`10`、`27`、`38`（其中 `38` 撞「凡涉生产库一律不动」硬指令）。
- **卡资源 1 条**：`2`（PandaData 采购）。
- ⚠ **两条结构性发现**（本笔只报，未改任何文件）：
  1. 提案 `row 26`（`72`）的 one_action 疑从 uid=`1` 串过来（「补丁 3」全账本只在 uid=`1` 的行里）。
  2. `T7` 的首标记「未修」与账本自己 10-01 的复核（「已过期」）**已知不同步**，而按本仓裁决「首标记是本条自己的声明、不许靠改它改计数」⇒ 它的不一致**结构性存在**，只能靠关闭动作消除。
