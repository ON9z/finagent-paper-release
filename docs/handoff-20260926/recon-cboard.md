# 只读取证：`collect_concept_boards_ths.py` 锁簇（O2 / #38 与 W49）

- 取证者: 分片 `recon-cboard`（只读，⛔ 未编辑任何文件、⛔ 未 git add/commit、⛔ 未运行该脚本）
- 日期: 2026-09-26
- 目标文件: `C:/Users/<USER>\finagent\collect_concept_boards_ths.py`（仓根独立脚本）
- 被核对象: `docs/openitems-triage-20260926/bugfix-1.json` 的 `O2`/`#38` · `bugfix-2.json` 的 `W49`
  与 `docs/backlog-master-20260917.md` 的自带记录（`:2014` O2 · `:4569` W49）

---

## O2 / #38 — 概念板块锁是裸 PID 文件

**现状: 未修**（源码与处方描述的结构逐字对得上；症状当前未发作，但锁跳过分支**在日志里已真实触发过 1 次**）

### 一手证据（源码 `collect_concept_boards_ths.py`）
- `::_pid_running` 原文：
  `r = subprocess.run(f'tasklist /FI "PID eq {pid}" /NH', shell=True, capture_output=True, text=True, errors="replace")`
  → `return str(pid) in r.stdout`（`except Exception: return False`）
- `::_acquire_lock` 原文：`if os.path.exists(LOCK_FILE):` → `try: pid = int(open(LOCK_FILE, encoding="utf-8").read().strip())` / `if _pid_running(pid): print(f"[锁] 已有回补进程 PID={pid} 在跑, 本次退出。"); return False` / `except Exception: pass`
  → 之后 `try: os.remove(LOCK_FILE) except OSError: pass`
  → 最后 `with open(LOCK_FILE, "w", encoding="utf-8") as f: f.write(str(os.getpid()))` → `return True`
- `::_release_lock` 存在：`os.remove(LOCK_FILE)`，**无条件、无属主校验**；调用点在 `main()` 的 `finally: conn.close(); _release_lock()`
- `main()` 锁分支：`if not _acquire_lock(): sys.exit(0)`（**注意：退 0**）

### 调用链（一手）
- 计划任务 `\FinAgent_ConceptBoard`：`State=Ready`、`LastRunTime 2026/9/25 23:30:30`、`LastTaskResult 0`、`NextRunTime 2026/9/26 23:30:30`、`NumberOfMissedRuns 0`
- 任务 XML：`<Command>C:/Users/<USER>\finagent\concept_board_daily.bat</Command>`；`<Settings>` 全量 =
  `DisallowStartIfOnBatteries=false / StopIfGoingOnBatteries=false / ExecutionTimeLimit=PT4H / MultipleInstancesPolicy=IgnoreNew / StartWhenAvailable=true / IdleSettings(Duration=PT10M,WaitTimeout=PT1H,StopOnIdleEnd=true,RestartOnIdle=false) / UseUnifiedSchedulingEngine=true`
- `.bat` 动作行：`python -X utf8 collect_concept_boards_ths.py --snapshot --limit 20 --max-pages 5 >> concept_board_ths.log 2>&1`（**无** `exit /b %ERRORLEVEL%`）
- 第二调用者 `launch_concept_boards.py`：`subprocess.Popen(..., DETACHED_PROCESS|CREATE_NEW_PROCESS_GROUP|CREATE_NO_WINDOW)` ⇒ **不接收子进程退出码**
- 只读查库：`MAX(concept_member_snapshot.snapshot_date)=2026-09-25`（当日 914 行）、`MAX(_concept_snapshot_state.last_snapshot_date)=2026-09-25`；`<EXCLUDED_DATA_ROOT>\database\_concept_board_backfill.lock` **当前不存在**
- **日志一手**：`concept_board_ths.log:897` 出现 **1 次** 逐字 `[锁] 已有回补进程 PID=19960 在跑, 本次退出。`（同一行前面是一段 tqdm 进度条 + `^C`）⇒ **该分支不是死代码，真实触发过**

### ⚠ 处方描述本身对不对
- **「子串」那半：不成立（对抗性构造，不只是复算账本）**。机制：`/FI "PID eq N"` 是 PID 列的**精确相等**过滤，至多返回 1 行；「无匹配」讯息实测 `repr` = `'��Ϣ: û�����е�����ƥ��ָ����\u05fc��\n'`，`re.search(r'[0-9]')` = **False**（一个数字都没有）。构造：从 279 个活 PID 里枚举出 **769 个「不存活、但其字符串是某个活 PID 子串」的候选 P**（`1,2,3,5,6,7,8,9,10,...` 全在列），逐个跑 `/FI "PID eq P" /NH` ⇒ `str(P) in stdout` 为真的 = **0 个**。⇒ **「pid=123 被 1234 命中」构造不出来**。与账本那条一致（独立复算，非转述）。
- **账本「修法①仍值得采纳、但理由要换」认同**：`/FO CSV /NH` 解析列的价值是**不依赖本地化讯息文本**（换 locale 讯息文本会变），**不是**防子串。
- **「PID 复用」那半：成立**。
- **TOCTOU：成立，且处方没修它**。`_acquire_lock` 是「`exists` → 读 → 判活 → `os.remove` → `open(w)`」五步，`open(...,"w")` **不是 `O_EXCL`**，四步之间无原子性 ⇒ 两进程可同时通过检查、同时写、同时开跑。
  ⚠ **但可达性受限**：唯一调度调用者 `FinAgent_ConceptBoard` 的 XML 是 `<MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>` ⇒ **计划任务自己已串行化**；并发只能来自 `launch_concept_boards.py`（detached、无去重）。
- ⚠ **账本漏、我补的一条**：`_release_lock` **无属主校验**（无条件 `os.remove`）。TOCTOU 得逞时先跑完的 A 会删掉 B 仍持有的锁。而处方**明说「`_release_lock` 不动」** ⇒ **照处方做完，TOCTOU + 属主盲都还在**，「修完即串行化」不成立；要真串行化须在 `_acquire_lock` 用 `open(LOCK_FILE, "x")`。

### 真问题 + 可达性论证
- 真问题 = **PID 复用 ⇒ 锁永不释放 ⇒ 当日采集整体静默跳过**（`:215` `sys.exit(0)`，退 0，`LastTaskResult=0`）。
- 可达路径：`<ExecutionTimeLimit>PT4H</ExecutionTimeLimit>` ⇒ 进程被杀（或 O4 记的蓝屏）⇒ `finally` 不执行 ⇒ **锁文件残留**。
  ⚠ 是否真会超 4h 我**未实测**（推断：20 概念 ×5 页 ×每页最多 3 次重试 ×90s 冷却 ≈ 6h 上界；但日志 146 次 `完成:` 耗时 31–73min ⇒ 正常夜远低于此）。次夜该 PID 被无关进程复用 ⇒ `_pid_running` True ⇒ 跳过。
- **但「无人知」不成立**：`scripts/longrun_sentinel.py::JOBS` 的 `concept_boards_ths`（`col=last_snapshot_date, tol=50`，**单位=小时**）已盯真游标；`tests/test_longrun_sentinel.py::test_date_marker_daily_job_stopped_is_stalled` 明确断言「漏跑一整天(61h>50h) ⇒ STALLED 且进 `stalled`」。哨兵经 `scripts/check_pending.py` 挂在 `backup_task.bat`（每日跑）⇒ 静默跳过**约 2 天内**被哨兵抓到。受损是当日 20 概念快照缺口（可补），非永久。
- ⚠ 日志那次 `[锁]` 是**真阳性还是 PID 复用假阳性，从日志判不出来**（无进程身份信息）——**如实标未核**。

### 处方可执行性 + 判据能否区分
- 修法②（三元组）与修法①的 CSV 解析**都可执行**（理由须改写为「不依赖本地化文本」）。
- ⚠ **处方自带的 verify 靶是坏的、不区分修与未修**：它要求「锁文件写 `"1"`（1 是 Windows 上大量进程的子串）⇒ **改前 `_pid_running` 返回 True**」。实测 `/FI "PID eq 1" /NH`：PID 1 不存活、返回无匹配讯息、**无数字** ⇒ 改前**就返回 False**。⇒ 对同一输入，**修与未修都给 False** ⇒ 该「已知坏样本」不是坏样本，**对照第一步就不成立**。
- ✅ **可用的坏样本**：写一个**存活的非 python 进程**的 PID（如 explorer 的）⇒ 改前 True（静默跳过整次采集）、改后（三元组解析失败判为 stale）False。双向那半（喂真在跑的 python PID ⇒ 改后仍须 True）**有效**。

### 未核项
换 Windows 版本 / locale 时「无匹配」讯息是否仍不含数字（只实测本机）；PT4H 被杀的实际发生次数（未查 schtasks 历史）；日志那次 `[锁]` 属真阳性还是假阳性；`backfill_fund_holdings_2016.py` 里同形的 `_pid_running`/锁是否同一份拷贝（grep 命中过该名字，未读）。

---

## W49 — `fail > 0` 仍退出 0

**现状: 未修**（账本那条「已实证、仍开着」复核**成立**；且该缺陷在 146 次运行历史里**一次都没发生过**）

### 一手证据（退出路径机械枚举，非抽样）
- 全脚本 `return` / `sys.exit` 机械列表：`:102 :107 :114 :121 :137 :154 :163 :171 :173 :182 :191` 全在**辅助函数**内；`main()` 辖区（`:201`–`:325`）内 **0 个 `return`**，**唯一** `sys.exit` 是 `:215` 的 `sys.exit(0)`（锁分支，且在 `fail` 定义之前）
- `fail` 绑定点：`main()` 内 `total_rows = fail = 0`（`:258`，**在 `try:` 之内**）；自增在 `:309`；其余出现处只有 `:306`/`:320`/`:322` 的 `print`
- 文件尾：`if __name__ == "__main__": main()`（**不是** `sys.exit(main())`）
- ⇒ **`fail > 0` 仍退 0 成立**：CPython 下 `main()` 返回 `None` 后脚本正常结束即为 0
- ⚠ **边界（我补，账本与原处方都未写）**：**未捕获异常仍会退 1** —— 如 `_concept_list(ak)`（`:239`，在 `try` 内但不在 per-concept 的 `except` 覆盖里）抛异常 ⇒ 逃出 `try` ⇒ traceback ⇒ rc=1。⇒ 缺陷作用域是「**部分失败**被报成成功」，**不是**「任何失败都报成功」
- **日志一手**：`grep -oE "失败 [0-9]+ "` ⇒ **146 行全部是 `失败 0`**；per-concept `: 失败 ` 行 **0 条** ⇒ **`fail>0` 在本日志覆盖的全部历史里从未发生** ⇒ 缺陷真实但**从未发作**（latent）

### 处方给的修法（`bugfix-2.json` W49）
`verdict=fixable, risk=logic`。修法① `main()` 签名改 `-> int`，在 `finally: conn.close(); _release_lock()` **之后（函数末尾、`finally` 之外）** 加 `return 1 if fail else 0`；修法② 文件尾改 `sys.exit(main())`。阈值口径处方**自己已披露争议**（`fail>0` 即退 1 会让偶发单只失败报红；若要容忍须显式给常量，⛔ 不留隐式阈值）。

### 判据能否区分修与未修 —— 能（双向都区分）
- 未修时 `main()` 返回 `None`：`assert main() == 1` ⇒ `None == 1` 失败（红）✓；反向 `assert main() == 0`（构造 `fail==0`）⇒ `None == 0` 也失败 ✓ ⇒ **两个方向都区分**。
- ⚠ **但处方有一处实现风险它没写**：`fail` 绑定在 `try` **之内**（`:258`）。若 `_concept_list` 等在其之前抛异常，则 `finally` 之后的 `return 1 if fail else 0` 会 `UnboundLocalError` ⇒ 结果是 **traceback + rc=1**，走**异常通路**而非 `return 1` ⇒ 一个 `assert main() == 1` 的测试会变 **ERROR 而非 FAIL**。⇒ 应在 `try` 之前显式 `fail = 0`。
- ⚠ **须与 W49 区分**：**锁跳过仍退 0**（`:215`）——W49 的修法**不碰**它。⇒ 修完 W49，「静默跳过整次采集」照样退 0；O2 与 W49 是**两个方向**，互不覆盖。

### ⚠ 谁在调用 + 改退出码会不会让调度器重试/告警（一手）
- 调用链同 O2：`\FinAgent_ConceptBoard`（Ready，每日 23:30）→ `concept_board_daily.bat` → python。`.bat` **最后一条命令**就是 python ⇒ cmd 的 errorlevel = python 的 ⇒ **会被 schtasks 记进 `LastTaskResult`**。
  ⚠ 这条「隐式语义」**未实测**；旁证（**转述、未核**）是仓内 `backup_task.bat:8` 注释记 `FinAgent_Backup LastTaskResult=255`。
- **会不会重试：不会。** 任务 XML 的 `<Settings>` 里**无 `<RestartOnFailure>`**（`Export-ScheduledTask` 全量输出逐行看过）；`MultipleInstancesPolicy=IgnoreNew`、`StartWhenAvailable=true`（那是**漏跑补跑**，不是失败重试）。
- **会不会告警：不会（无消费者）。** 全仓 `grep -rn LastTaskResult` ⇒ 仅 3 处**注释**：`backup_task.bat:8`、`mairui_task.bat:8`、`fix_backup_task.ps1:38`。`check_readiness.py:85` 的判据是 `ok = "ERROR" not in r.stdout and r.returncode == 0`，`r` 来自 `subprocess.run(["schtasks","/QUERY","/TN",tn])` ⇒ 比的是**查询命令**的返回码（查询成功即 0），**与任务自身 `LastTaskResult` 无关**；且该名单（`check_readiness.py:83`）里**没有** `FinAgent_ConceptBoard`。
- **另一条调用者 `launch_concept_boards.py`**：`Popen` + DETACHED，**丢子进程退出码** ⇒ 手动路径完全看不到变化。
- ⇒ **净效果**：改退出码**不会**触发任何重试或告警，只会让 `LastTaskResult` 这个字段变得有信息量（把静默变响）——可观测性收益，但**不带来自动响应**。
- ⚠ 副作用提示：`tests/test_longrun_sentinel.py::test_concept_boards_watches_the_table_the_daily_path_writes` 会**正则解析本脚本源码**取 `INSERT OR REPLACE INTO (\w+)`；W49/O2 的改动位置都在该正则区间之外 ⇒ 预计不影响，但这是**源码形状耦合**，改前值得跑一次该测试确认。

### 未核项
`.bat` 隐式 errorlevel 语义未实测（只有转述旁证）；PT4H 超时被杀的实际次数；`fail>0` 在其它日志/更早历史里是否发生过（只读了 `concept_board_ths.log` 这一个文件）。

---

## 我推翻的处方或描述

1. **推翻 `O2` 修法①的前提（子串假阳性）** —— 自己做了**对抗性构造**：769 个「不存活且是活 PID 子串」的候选，命中 **0**；「无匹配」讯息实测不含任何数字。⇒ 「pid=123 被 1234 命中」**构造不出来**。修法①的**做法**可留（理由换成「不依赖本地化讯息文本」），**前提作废**。
2. **推翻 `O2` 自带的 verify 靶** —— 指定的坏样本「锁文件写 `"1"` ⇒ 改前返回 True」**在未修代码上就返回 False** ⇒ 该靶对同一输入在修与未修下同值，**不区分修与未修**。（有效坏样本：一个**存活的非 python 进程**的 PID。）
3. **推翻 `O2` 的「修完即串行化」暗示** —— 处方明说「`_release_lock` 不动」，而 TOCTOU 与 `_release_lock` 的属主盲都在采集路径上，**照处方做完锁仍不真的串行化**。
4. **补正 `W49` 的结论边界（账本与处方都漏写的半边）** —— 未捕获异常**仍会退 1** ⇒ 缺陷作用域是「**部分失败**报成成功」，不是「任何失败都报成功」。
5. **补正 `W49` 修法的实现风险** —— `fail` 绑定在 `try` 内（`:258`）而处方把它用在 `finally` 之后 ⇒ 该路径会 `UnboundLocalError`（结果是 traceback+rc=1，不是 `return 1`）⇒ 须在 `try` 前显式 `fail = 0`。

**顺带（原始状态，非推翻）**：`O2` 的锁跳过分支在 `concept_board_ths.log` 里**真实触发过 1 次**（`PID=19960`）；`W49` 的 `fail>0` 在 146 次运行记录里**一次都没发生**。两者当前都未在发作（游标 `MAX(snapshot_date)=2026-09-25`、914 行；锁文件当前不存在）。
