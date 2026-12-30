# 只读取证：DB 维护簇（`#119` / `#122`）

日期 2026-09-26 · 只读 · 未编辑任何既有文件、未动 git index、未跑 pytest、未跑任何连生产库的脚本。
Python: `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`。所有实验都在 `%TEMP%` 的一次性文件上做。

---

### #119

- **现状：仍在（代码为真）——但处方对【后果】与【可达性】的描述**两处**都不准。**

- **一手证据**：`scripts/optimize_db.py:main`（循环体）

  ```python
  for db in dbs:
      print(f"  [{db.name}]")
      t0 = time.time()
      stats = optimize_database(db)      # ← 无 try/except
  ```

  `scripts/optimize_db.py:optimize_database` 的 `try` 只有 `finally: conn.close()`（`:130-131`），**没有 `except`**
  ⇒ 异常穿透 `optimize_database` → `main` → 进程退出。
  逐条看哪些语句会抛：`CREATE INDEX` **已被单独 catch**（`:114-118` `except sqlite3.OperationalError` → `[WARN]` → 继续）；
  未受保护的只有 `PRAGMA journal_mode=WAL`(`:99`) / `ANALYZE`(`:121`) / `PRAGMA optimize`(`:124`) / `VACUUM`(`:127`) / `commit`(`:129`)。

- **复算（我自己跑的，不是转述）**：

  ```
  # ① 严格照抄 main 的循环形状，喂一个会抛的 DB
  RuntimeError: database is locked      ← A 抛出
  EXITCODE=1                            ← ⭐ 未修版本【已经是】退出码 1
  # "Optimization complete." 未打印 ⇒ B、C 确实没被处理 ⇒ 中止全部【成立】
  ```

  ⇒ **中止全部：成立**（可复现）。**但"静默 / 退出码 0"：不成立。**

- **处方可执行性 + 判据能否区分**：
  - `verify` 断言 ① 「第 2、3 个仍被处理（未修 ⇒ FAIL）」→ ⭐ **能区分**，这一半是好判据。
  - `verify` 断言 ② 「退出码非 0」→ ⛔ **恒真（未修也过）**：我实测未修版本退出码**就是 1**。
    ⇒ 这条断言在**放松**方向失明（准则05/06）。
  - ⚠ 处方 `fix` 括注「而脚本仍以退出码 0 结束，看日志只知道「没打印」」与它自己的 `verify` ② **直接矛盾**，且**实测为假**。
    `note` 说「一个库失败⇒全部跳过是**静默**的」—— 也假：traceback 进 stderr、退出码 1。
    ⚠ 真「静默」的环节在别处：计划任务 Action **无 `WorkingDirectory`、无输出重定向**
    （`Get-ScheduledTask -TaskName 'FinAgent-DB-Optimize'`，实测 `WorkDirectory` 为空、`Args` 仅脚本路径）
    ⇒ traceback 无人看到；且 **`Microsoft-Windows-TaskScheduler/Operational` 实测 `Enabled=False`** ⇒ 连任务历史都没有。

- **(c) 可达性：处方说「web_server 持锁」，实测被显著高估。**
  我在 `%TEMP%` 造 WAL 库实测（`A` = 模拟 web_server 的连接，`B` = 跑 VACUUM 的 optimize_db）：

  | A 的状态 | WAL 库 | delete(rollback) 库 |
  |---|---|---|
  | 仅打开、空闲 | VACUUM **成功** 0.00s | VACUUM **成功** 0.01s |
  | 持**读**事务 | VACUUM **成功** 0.01s | VACUUM **失败** 3.35s `database is locked` |
  | 持**写**事务 | VACUUM **失败** 3.35s | — |

  ⭐ 即 **WAL 模式下只有"有写者持写事务"才会失败**；「web_server 只是开着库」**不足以**触发。
  ⚠ 这同时**订正了 `vacuum_db.py:30-33` 自己的注释**：「只要 `web_server` 在跑…`VACUUM` 立刻抛」
  —— 实际只有**写事务**才会；`busy_timeout` 这个**处方仍是对的**（它治的正是写者那种）。
  ⚠ 而 `#119` 处方写「当前一个库被 `web_server` 持锁 ⇒ `database is locked`」= 把"持有连接"当成"持锁"。

  ⭐ **真正更脆的是 `journal_mode=delete` 的两个库**：它们**持读事务就会**失败（上表右列）。
  而 `get_db_paths()` 的顺序（我复刻 glob 得到，非推测）是：

  ```
  1. agent_memory.db      1.6 MB   wal
  2. convertible_bond.db 27.5 MB   delete   ← 读事务即失败
  3. insider_trades.db  178.7 MB   delete   ← 读事务即失败
  4. market_data.db   14 793.2 MB  wal
  5. database/minute_bars.db  0.0 MB（0 字节死文件）
  6. <EXCLUDED_DATA_ROOT>/minute_bars.db 10 193.0 MB   ← 真·分钟线
  7. ml_training.db     168.8 MB   wal
  ```

  ⇒ 任一库中止 ⇒ **后面全跳**；`#2`/`#3` 若失败，`#4`(14.8 GB) 与 `#6`(10.2 GB) 这轮都不优化。
  ⚠ 我实测过磁盘：`D:` 余 **403.9 GB** ⇒ **VACUUM 的空间不足不是活性触发源**（排除了这条）。
  ⇒ 现存的持锁/写者：`web_server` PID **42872**（实测在跑，`-m src.web_server`，进程内 `TradingScheduler`）。

- ⭐⭐ **(e) 最重要的一条：在【计划任务】这条路上，`#119` 根本不可达。**
  `FinAgent-DB-Optimize` 实测 `Enabled=True`、`DaysOfWeek=1`（周日）、`StartBoundary 2026-08-08T02:00:00`、`NextRunTime=2026/9/27 02:00:00`、`LastRunTime=2026/9/20 02:00:00`、**`LastTaskResult=0`** ⇒ **任务确实在跑**。
  但 `get_data_dir()` 是 **cwd 依赖**的：`get_config(config_dir="config")` 的默认参数是**相对路径**
  （`src/utils/config_loader.py:get_config` 签名 `config_dir: str|Path = "config"`）；找不到就落到
  `:255 get_data_dir` 的兜底 #6 **`Path(__file__).parent.parent.parent / "data"`**。
  我**分别从两个 cwd 跑了真的 `get_data_dir()`**：

  ```
  cwd = C:/Windows/System32   → get_data_dir() = C:/Users/<USER>\finagent\data
                                database/ exists: False   ⇒ get_db_paths() 走 :25-27 打印 [SKIP] 返回 []
  cwd = C:/Users/<USER>/finagent → get_data_dir() = <EXCLUDED_DATA_ROOT>
                                database/ exists: True    ⇒ 5 个 .db
  ```

  Action 无 `WorkingDirectory` ⇒ Task Scheduler 默认 cwd 是 `%windir%\system32` ⇒ **循环体一次都不执行**，
  `main()` 走 `:143-145`「No databases found」**return，退出码 0** ⇒ **与实测 `LastTaskResult=0` 自洽**。
  独立佐证：`convertible_bond.db` / `insider_trades.db` **三个持久标记全都说 `optimize_database()` 从未在它们上执行过**：
   ① 仍是 `journal_mode=delete`（`:99` 会把它永久改成 WAL）
   ② **无 `sqlite_stat1`**（我实测裸 `ANALYZE` 即便在**无索引**的库上也会建它：`['tblA','tblB','sqlite_stat1']`）
   ③ mtime 仍是 **09-01 / 09-02**（VACUUM 会重写文件）
  而任务自 08-08 起每周跑一次 ⇒ **7 次运行对 #2/#3 零效果**，且退出码 0 —— 只有「循环体没跑」能同时解释。
  ⚠ 已排除混淆项：全仓唯一的 `PRAGMA journal_mode=DELETE` 在 `backup_data.py:59`，作用于**备份目标** `dst`
  （`src_conn` 是 `mode=ro`）⇒ 不可能把源库改回 DELETE。

  ⇒ ⭐ 结论：**该缺陷在"人手动从仓库根跑"时可达；在计划任务路径下被 cwd 兜底挡着**（准则20：隐患被一个默认值挡着）。
  ⇒ 若照处方只加 `try/continue` 而**不修 cwd 依赖**，这条修完**仍然从不生效**。

- ⚠ **自查——本对象自己声明的规矩**：`scripts/optimize_db.py:1` docstring
  「Run weekly via Windows Task Scheduler or cron」「**Safe to run while FinAgent is idle** (WAL mode handles concurrent reads)」。
  ⛔ **全文没有一句说「失败即中止是有意的」** ⇒ 定性站得住（不是"按设计"）。
  ⚠ （我一度在草稿里写"`.claude/CLAUDE.md` 有只读诊断的明文"—— **实测 grep 零命中，已删**：那是我想当然。）
  ⚠ 另有既有裁决记录把它当**已知项**：`src/agent/data_lifecycle.py:_post_close_cleanup`（`:264-272` 注释）
  已把 `vacuum_db.py:35` / `scripts/optimize_db.py:102,127` 列为**三条裸 VACUUM 路径**，并写
  「⚠ **残留（如实记，⛔ 未做）**：三条路径之间**仍无互斥**（没有跨进程锁）」⇒ 属 **`#131` 的另一半**，**已登记**。
  ⇒ ⇒ **`#119` 与 `#131` 有重叠：修 `#119` 前需先裁「是否并入 `#131`」**，否则同一处会改两遍。

- ⭐ **(b) `vacuum_db.py` 同形？—— 处方并列它是错的（APPLY-G6 已实测，我独立复核：成立）。**
  `vacuum_db.py:vacuum` 把 `sqlite3.connect` **放在 try 内**（`:28`），锁失败被 `:40 except sqlite3.OperationalError`
  捕获 → `:42` 打印「数据库被占用，跳过」→ **返回**，而 `:55-57` 的循环**继续下一个**。
  ⇒ **它就是"跳过并继续"的正确范本**，与 `optimize_db.py` 不一致。处方 `verify` 已自己标注
  「⚠ APPLY-G6 已实测「vacuum_db 侧不成立」⇒ 本条只动 `scripts/optimize_db.py`，⛔ 不要顺手改 `vacuum_db.py`」——
  **这一句是对的，我复核通过**。

- **额外发现（不在处方内，供裁）**：被并列进 `DBS` 的是**两个** `minute_bars.db`：
  `<EXCLUDED_DATA_ROOT>\database\minute_bars.db` 是 **0 字节死文件**（`:35` 第二段 `data_dir.glob` 会同时收根目录那个真库）。
  `vacuum_db.py:14-16` 已为 `agent_memory.db` 修过同名坑（注明"活库在 `database/`"），**`optimize_db.py` 的 glob 未修**。
  另：`<EXCLUDED_DATA_ROOT>\minute_bars.db`（`minute_bars` 表 **17 829 911 行**）**缺** `idx_minute_bars_code_time`，
  而 `idx_daily_factor_trade_date` **存在**——该名字全仓**只有 `scripts/optimize_db.py:61` 会建**（我 grep 过）
  ⇒ 说明 optimize_db 确实曾在**根 cwd**下跑到过那个库，却**没建成** `minute_bars` 的索引（`:117` 会把它吞成 `[WARN]`）。
  ⚠ **这是推断不是实测**：`[WARN]` 无重定向 ⇒ 无法回证。附带风险：`CREATE INDEX` 在 1780 万行上耗时可观，
  期间它**自己持写锁** ⇒ 方向反过来会挡 `backfill_minute.py:184` / `src/ml/minute_collector.py:47`。

---

### #122

- **现状：仍在（代码为真）。但处方对【可达性】未作说明，实测 = 无人调用。**

- **一手证据**：`check_fetch_status.py`（**仓库根，不在 `scripts/`**）
  - `:18 c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")` —— **字面量硬编码生产库**（⇒ 按规矩我**没有运行它**）
  - `:105-111`：
    ```python
    # 3. 检查数据库是否被锁定（有进程在写）
    try:
        c.execute("BEGIN IMMEDIATE")
        c.execute("ROLLBACK")
        print("数据库: 可写（无进程正在写入）")
    except Exception as e:
        print(f"数据库: 被锁定（可能有进程在写）: {e}")
    ```
  ⇒ 事务类型 = **`BEGIN IMMEDIATE`**，在 WAL 库上**立即取写锁**（RESERVED）——**确认处方描述为真**。

- **(b) 连的哪个库**：静态检查（`grep -n "connect(\|open(\|Path("`）— `:18` 字面量 `<EXCLUDED_DATA_ROOT>\database\market_data.db`；
  `:42 MARKER_DIR = Path(r"<EXCLUDED_DATA_ROOT>")`；`:115` 又是同一个字面量。⇒ **生产库，已按要求未运行。**

- **(c) 后果 + 可达性**：后果=对生产库取写锁（持有到 `:108 ROLLBACK`，窗口极短）；失败方向是**它自己等 5s**
  （`sqlite3.connect` 默认 `timeout=5.0`，它没设 `busy_timeout`）后打印「被锁定」。
  ⭐ **可达性：我查到的通路 = 空。**
  - 全树 grep（**不加 include 过滤**，排除 `.git`）`grep -rln "check_fetch_status" .` ⇒ 命中**只有 `docs/` 下的报告/账本**，
    **零** `.py` / `.bat` / `.ps1` / 测试 / 调度器引用。
  - `git ls-files` 确认它**被跟踪**；`git log -- check_fetch_status.py` 只有 2 条（基线 + `dcf8ca1`）。
  - `Get-CimInstance Win32_Process` 实测**当前无该进程在跑**；20 个 `FinAgent*` 计划任务里无它。
  ⇒ **它是纯手工诊断脚本**，危害需要"人恰好想起它"才发生（同 `MANUAL_ONEOFF_ENTRYPOINTS` 那一类）。
  ⚠ 但这**不否定**处方：它是**对生产库取写锁**，属"零收益的风险"。

- **(d) 自查——它自己声明的规矩**：文件头 `:1` 只有一行 `"""检查是否有进程正在拉取日线数据。"""`
  —— ⛔ **未声明任何"只读"约束**。
  ⚠⚠ **但 `:105` 那行注释 `# 3. 检查数据库是否被锁定（有进程在写）` 是它自己声明的意图**：
  取写锁**是刻意的探针**，不是手滑。⇒ 这**部分站不住**处方里「一个**只读诊断**不该对生产库取写锁」的措辞——
  它自己把这一步定义成"可写性探针"。（⚠ 但"刻意"≠"正确"：`fix` 里那句「拿到写锁只证明『此刻没有写者持写锁』，
  不证明『没有写者』」是**对的**，`:109` 打印的「可写（无进程正在写入）」确实是**过度断言**。）

- **(e) 判据能否区分**：
  - **结构判据** `assert 'BEGIN IMMEDIATE' not in s` ⇒ 当前在 ⇒ 未修时 **FAIL** ⇒ ⭐ **能区分**（好判据）。
  - **行为判据** 断言①「脚本**不阻塞**（<3s 退出）」⇒ 未修时该动作会等 `timeout=5.0` 才抛 ⇒ **约 5s** ⇒ 未修 **FAIL** ⇒ ⭐ **能区分**。
  - 断言②「输出里不再有『可写』这一行」⇒ ⛔ **恒真**：未修版本在被锁定路径下**本来就不打印**「可写」（走 `:111` 的 except 分支）
    ⇒ 这条**未修也通过**（准则06 空满足）。⚠ 但它**抓不到**真正要治的那句**过度断言**（`:109` 的措辞）——
    因为那句只在**未被锁定**时才打印，而喂靶恰恰是"先持写锁" ⇒ **判据与它要证明的事错位**。
  - ⚠ **可执行性风险（处方未提）**：行为判据必须**真跑该脚本**，而 `:18` 是**硬编码生产库**
    ⇒ 照处方原样执行，测试会在**未修版本上对生产库取一次写锁**。而该脚本**没有** DB 路径的注入开关
    （它有 `--date`/`--dir`，但**只作用于标记目录**，不作用于 `:18` 的连接）。
    ⇒ ⭐ **应当先让 DB 路径可注入，再谈行为喂靶**；否则"为验证一个取写锁的缺陷而在生产库上取写锁"。

- **⚠ 与 `#119` 的交叉**：两者都指向"DB 维护脚本对锁的处理"，但 `#122` 是"**我**去取写锁"（主动），
  `#119` 是"**我被**别人的锁挡住"（被动）。⛔ 不要合成一条改。

---

## 我推翻的处方或描述

1. **推翻**（`#119` `fix` 括注 + `note`）：「脚本仍以**退出码 0** 结束」「一个库失败 ⇒ 全部跳过是**静默**的」
   ⇒ **实测未修版本退出码 = 1**（`EXITCODE=1`），traceback 进 stderr。「静默」的**真因**是计划任务
   **无重定向 + 任务历史日志 `Enabled=False`**，与退出码无关。
2. **推翻**（`#119` `verify` 断言②）：「断言**退出码非 0**」⇒ 恒真，未修也过（同 1 的实测）。
3. **推翻**（`#119` `fix` 叙述）：「当前一个库被 `web_server` **持锁** ⇒ `database is locked`」
   ⇒ 实测 **WAL 下 web_server 只是持有连接/持读事务都不会**让 VACUUM 失败；**只有写事务**会。
   真正脆的是 `journal_mode=delete` 的两个库（持**读**事务即失败）。处方把机制说宽了。
4. **推翻**（处方把 `vacuum_db.py` 与 `optimize_db.py` **并列**）⇒ `vacuum_db.py` 已是"跳过并继续"，
   **无同形问题**（处方 `verify` 自己已订正，我独立复核确认）。这一半**不是缺陷**。
5. **削弱**（`#122` 措辞）：「一个**只读诊断**不该取写锁」⇒ 该行**自己声明**了这是刻意的可写性探针
   （`:105` 注释）。⇒ 定性应从「手滑取写锁」改为「**探针结论过度断言 + 对生产库取写锁无收益**」。
6. **新增限制**（两条处方均未提，且会改变"修完有没有用"）：
   - `#119` 在**计划任务路径下根本不可达**（`get_data_dir()` 的 **cwd 兜底**把 `get_db_paths()` 变成 `[]`，
     退出码 0）⇒ 只加 `try/continue` 而不修 cwd 依赖 ⇒ **修了也不生效**。
   - `#122` 的行为喂靶会在**未修版本上对生产库取写锁**，而 DB 路径不可注入 ⇒ 需先加注入开关。

---

## 未核项（逐条列，含原因）

| # | 未核项 | 原因 |
|---|---|---|
| 1 | `FinAgent-DB-Optimize` **历史各周**的退出码 | `Microsoft-Windows-TaskScheduler/Operational` 实测 `Enabled=False`、`Get-WinEvent` 返回"未找到匹配事件" ⇒ 只有 `LastTaskResult` 一个值（09-20 = 0）。⇒ 我只核了**最近一次**。 |
| 2 | 计划任务**实际 cwd** | 只能静态确认 `WorkingDirectory` **为空**（`Get-ScheduledTask`），"默认 `%windir%\system32`" 是文档语义，**未在任务进程上直接观测**。我用「两个 cwd 跑真 `get_data_dir()` + `LastTaskResult=0` + `#2/#3` 三个持久标记全未动」三路互证，但**不是**直接观测到它的 cwd。 |
| 3 | `CREATE INDEX` 在 `minute_bars`(17.8M 行) 上失败的具体原因 | 无重定向、无任务历史 ⇒ `:118` 的 `[WARN]` 无法回证。我只核到"索引不存在"这个**结果**，"被吞成 WARN"是**推断**（已标注）。 |
| 4 | `#122` 行为判据的实跑 | 需运行硬编码生产库的脚本 ⇒ **按规矩不运行**（准则：字面量路径出现在 `connect()` 里就不跑）。我只做**静态**核对 + 用同一套 sqlite 语义在 `%TEMP%` 复现锁行为。 |
| 5 | `#119` 与 `#131` 的重叠应如何裁 | 属**决策**，超出只读取证范围；我只报"`data_lifecycle.py:264-272` 已把三条裸 VACUUM 路径登记为 `#131` 未做的一半"。 |
| 6 | 全仓是否还有**第四**条裸 VACUUM 路径 | 处方与 `data_lifecycle` 都只说"三条"。我**未做**全仓 `VACUUM` 普查 ⇒ 不下"只有三条"的断言。 |
