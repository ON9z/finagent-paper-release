# recon-ws — `src/web_server.py` 5 条缺陷处方的可达性核验（只读取证）

- 日期: 2026-09-26
- 范围: **只读**，未编辑任何源码、未 git add/commit、未连生产库、未起服务
- 解释器: `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8`
- 引用约定: 一律 `文件:符号名`，行号只作附注（行号会漂）
- 结论格式: 每条 = 现状 / 一手证据 / 处方可执行性 / 判据能否区分 / 与工件自述规矩冲突 / 未核项

---

## 0. 三条先说的**符号订正**（否则后面引用会歧义）

1. **#35 / #79 的宿主是 `web_server.py:APIHandler._handle_request`**（`class APIHandler`），
   **不是** `FinAgentAPI._handle_request` —— `FinAgentAPI` 只是被它调用的**静态方法容器**
   （`get_daemon_status` / `get_liveness` / `get_scheduler_status` 都在那边）。
2. **行→函数归属必须用 AST，不能用缩进猜**。我第一遍用「缩进 ≤ 本行」的启发式，把
   `on_schedule_event` 里的 `_post_market_running = False`（finally 那处）误判成**另一个函数**
   —— 若照那个误判读下去，会得出「这个 `False` 是写局部变量 ⇒ 标志永不复位」的**假缺陷**。
   `ast.walk` 实测：置 `True` 与置 `False` **都在** `run_server.on_schedule_event` 同一函数内。
3. 任务书把 `H2` 与 `#35` 当两条 —— 二者**同一处代码、同一结论**（审计 S7 已判「应合并」）。

---

## 1. H2 / #35 —— 「守护未扫描」假阳性（−15）

- **现状**: **仍在**
- **一手证据**（`web_server.py:APIHandler._handle_request` 原文）:
  ```python
  # last_scan 仅盘中扫描时更新; market_closed/午休/未开盘时 None 属正常, 只有 trading 状态该扫未扫才算异常
  elif d.get("last_scan") is None and d.get("status") == "trading": score -= 15; issues.append("守护未扫描")
  ```
  **可达性（写者顺序，双通路 grep）**:
  - `trading_daemon.py:TradingDaemon._tick` **先**写 `self._status["status"] = "trading"`，
    之后才在**同一次 tick 内**调 `_execute_trading_cycle`（调用点位于 `_tick` 内两处）。
  - `last_scan` 的**唯一写点**在 `trading_daemon.py:TradingDaemon._execute_trading_cycle` 末尾。
  - `grep -n last_scan src/agent/trading_daemon.py` → 只有两处：`__init__` 的 `_status` 初值字典 + 那一处写点。
  ⇒ 开盘瞬间：`status=="trading"` 已成、`last_scan` 仍 `None` ⇒ **必扣 15**。可达性成立。
- **`last_tick` 是否与之同源可用**: **不可**。`last_tick` 写在 `_tick` **开头**，**每 tick 都写**
  （不论 status 是否 trading），它衡量的是「心跳新鲜度」，**不是**「status 何时变成 trading」。
  用它当年龄锚点 = **代理量**（在两个方向上都会骗你）。
  `grep -rn status_since src/` → **0 命中** ⇒ 处方要的字段**不存在，必须新增**，且必须由 daemon（唯一写者）写。
- **处方可执行性**: **可，但比「加个门槛」重**。① daemon 侧新增 `status_since`（在 `status` 被写成
  `trading` 的同一处写）②health 侧改成 `status=='trading' and last_scan is None and now-status_since > 300s`。
  不想动 daemon 的唯一替代是「`last_scan is None` 且 `last_tick` 停滞」——那等于复用 #78 的 frozen 分支，
  会把「开盘首扫中」与「真冻结」混为一谈。
- **⚠ 判据能区分吗**: 处方**没给验证步骤**。需两条：
  ① 修后开盘即刻 `GET /api/health` 不再出现 `守护未扫描`（**未修时会 ⇒ 能区分**）；
  ② **必须补反向**：喂已知坏样本（`status` 停在 trading 且 >300s 无 `last_scan`）仍要扣 15 ——
  没有②，新门槛就是**永不触发的守卫**。
  另：`last_scan` 全仓消费者**只有这一处** ⇒ 修复作用域 = 1 处，不存在「半修复」。
- **与工件自述规矩冲突**: **无**。但同块注释（#78 的修）自述「复用 `/api/liveness` 的 `frozen`……
  **不在这里再定一套阈值**（那会造第二个事实源）」⇒ 若 #35 的修法在 health 里自造 300s 常量，
  而 daemon 里另有一个 `status_since`，就与这句自述相抵。贴合自述的做法：阈值只由 daemon 暴露、health 只读。
- **未核项**: 我没有起服务抓 `/api/health` 的 −15 实例；「开盘必扣」由写者顺序 + 符号唯一性推出，非线上实测。

---

## 2. D3 / #77 —— 盘后窗口无上界（crashed / frozen 无豁免）

- **现状**: **仍在**（两支确实没有豁免）
- **一手证据**（`web_server.py:_health_monitor` 原文）:
  ```python
  crashed = (th is not None and not th.is_alive()
             and _daemon_instance._running)
  frozen = _daemon_frozen(_daemon_instance)
  stopped_stale = (not _daemon_instance._running
                   and _daemon_stopped_stale(_daemon_instance)
                   and not _post_market_active())
  if crashed or frozen or stopped_stale:
  ```
  ⇒ 只有 `stopped_stale` 带 `and not _post_market_active()`。① **成立**。

### ② 同块注释是否**逐字**警告过「不要给盘后窗口加硬上界」
**没有逐字这么写。** 紧贴 `_post_market_running = False` 的注释原文：
> 「盘后流水线是否正在运行（跨线程: scheduler 线程写, health_monitor 线程读）。
> **用显式标志而非硬编码 15:00-16:00 窗口: stock_daily 全市场串行采集常跑过 16:00 (09-03 曾到 19:22),
> 硬窗口一过 health_monitor 就把「为盘后 stop 的 daemon」误判为「停止未重启」而 start(),
> 与还在跑的盘后采集并发写库 → database is locked(09-04)。**」

它警告的是「**硬窗口作为唯一判据**会造成误重启」，并**据此刻意引入显式标志**。
⇒ 处方①（把那两支也加上 `_post_market_active()`）**与这段自述一致、不冲突**；
冲突的是「把窗口改回硬上界」那种修法。
⚠ 审计 `AUDIT-S8.json#D3` 的 `§8 追加` 把「条目隐含的修法」写成「**给盘后窗口加上界**」——
与本次给我的处方①**不是同一条** ⇒ **这处处方本身有两个互不兼容的版本，需先裁定再动手**。

### ③ `_post_market_active()` 与 `_post_market_running` 是同一个东西吗
**不是。** `_post_market_active()` = `_post_market_running or (weekday<5 and 15:00<=now<=16:00)`。
前者是「**时段判定**」，后者是「**流水线是否在跑**」。
⇒ 「把同一谓词加到那两支」这句话**没说是哪个**：用 `_post_market_active()` 会**顺带**引入
15:00–16:00 硬窗口豁免（那段时间 crashed/frozen 也不再重启）。语义上可接受（那段时间 daemon 本就该停），
但处方必须点名，否则**实施不到唯一结果**。

- **处方可执行性**: **可**（加谓词是一行改动）。
- **⚠ 判据能区分吗**: **正常盘后路径上观测不到差别**。`post_market` handler 一开始就
  `_daemon_instance.stop()`（置 `_running=False`）⇒ `crashed` 与 `frozen` **结构上都为假**
  （`frozen` = `_daemon_frozen` 要求 `_running` 为真）。这两支只在**竞态窗**（flag 已置 True 而
  `stop()` 尚未生效 / `stop()` 未真正杀掉线程）下才可能为真。
  ⇒ 判据必须**显式构造那个窗**（测试里设 `_post_market_running=True` + `_running=True` + 线程已死），
  断言不再重启；否则「修了」与「没修」在正常日**完全同形**。**这是本条最大的实践陷阱。**
- **跨条交互（本次新发现）**: 若同时采纳 #150 的「超时强制 False」，则在 TTL 触发那天
  `_post_market_active()` 变假 ⇒ D3 的修在这天**变成无豁免** ⇒ 精确复现 09-04。两条处方不能各自单独上线。
- **与工件自述规矩冲突**: 处方①无；处方②（加上界）有。
- **未核项**: 我没有实跑 `_health_monitor`；三支条件为源码直读。

---

## 3. #79 —— 数据新鲜度 `days_old > 2`（**已从结构推导变成只读实测**）

- **现状**: **仍在**
- **① 原文**（`web_server.py:APIHandler._handle_request`）:
  ```python
  days_old = (_d.today() - _d.fromisoformat(str(latest))).days
  if days_old > 2: score -= 20; issues.append(f"数据{days_old}天未更新")
  ```
- **② `src/utils/calendar.py` 确有**（均在 `class TradingCalendar`）:
  - `prev_trading_day(self, d: Optional[date] = None) -> date` —— docstring「Get the previous
    trading day **on or before** d」
  - `most_recent_trading_day(self) -> date` = `self.prev_trading_day(date.today())`
  - `is_trading_day(self, d: date) -> bool`
  - 入口 `src/utils/calendar.py:get_calendar() -> TradingCalendar`
- **③ 实测（只读：无网络、无写库、无写缓存）**:
  用 `TradingCalendar()` + `_load_cache()`（只读 `<EXCLUDED_DATA_ROOT>\trading_calendar.json`，8797 个交易日），
  按 `days_old = 周一 − 上一个交易日` 模拟**未来 8 个周一**:
  ```
  4 / 5 / 3 / 3 / 3 / 3 / 3 / 3   → 8/8 全部 >2 ⇒ 全部触发 −20
  ```
  下一个周一 **2026-09-28 是 4 天**（因 2026-09-25 周五为**中秋休市**，`most_recent_trading_day()` 实测 = `2026-09-24`）。
  ⇒ **「周一必报」成立（实测，非推断）**。
- **处方可执行性**: 「改按交易日计 / 比上一个交易日旧才报」**可执行 —— 但照字面用本仓现成 helper 会踩坑**：
  `prev_trading_day(today)` 与 `most_recent_trading_day()` 在**周一返回周一自己**（"on or before"）
  ⇒ `days_old` 恒 0 ⇒ **扣分永不触发**（把恒真判据换成**恒空**判据）。
  正确写法必须显式回退一天：`prev_trading_day(today - timedelta(days=1))`。**这句必须写进处方。**
- **⚠ 判据能区分吗**: 单看「周一早上不再 −20」在两种写法下都能区分修/未修 ⇒ **单向断言对放松方向失明**：
  错误写法下「数据真滞后 5 个交易日」也**不报**。⇒ 判据必须**双向**:
  周一早上不扣 **且** 喂「latest 停在 5 个交易日前」要扣。
- **与工件自述规矩冲突**: 无。但同块 #78 注释自述「不在这里再定一套阈值」⇒ 若新判据要数交易日，
  锚点必须取 `src/utils/calendar.py`（同一真相源），**不要**在 web_server 里另写节假日表。
- **未核项**: 我没有连库读 `stock_daily` 的 `MAX(date)`（用日历推的）；「3 天」只在**非节假日**周一成立
  （本周一是 4 天）——「必报」这个结论不变。

---

## 4. #147 —— 自愈模式「存在才检查」⇒ **「两处」现在是「一处」**

- **现状**: **部分仍在 —— Daemon 半已修，Scheduler 半原样**
- **① 那个模式在源码里具体是哪两处**（= `TradingDaemon` 与 `TradingScheduler`）:
  - **Daemon 半 —— 已修（∈HEAD）**: `web_server.py:_spawn_daemon()` 是**唯一**创建点
    （`_state_lock` 下先确认无活实例 + 连续 3 次失败退避 600s + 失败写 `_health_status["daemon_spawn"]`）；
    启动路径 `run_server` 调它；`_health_monitor` 里 `if _daemon_instance is None: _ok, _why = _spawn_daemon()`
    —— **有重建分支**。⇒ #147 关于 daemon 的断言**已过期**。
  - **Scheduler 半 —— 仍在**: `_health_monitor` 内原文 `if _scheduler_instance is not None:` ——
    **无 else、无重建**；`grep -n _spawn_scheduler src/web_server.py` → **0 命中**；
    `_scheduler_instance = TradingScheduler()` 只在 `run_server` 出现一次，且位于 `try:` 内、
    `except Exception as e: print(f"  Scheduler: skipped ({e})")` ⇒ 构造抛异常则**永久 None 且静默**。
  - **第三处 `_orchestrator_instance` 从来不是**: 它在每个 daily cycle 事件里**重新构造**
    （`agent = AgentOrchestrator(); _orchestrator_instance = agent`）⇒ `selfheal-audit.md §三` 的订正成立。
- **② 有没有已在跑的自愈覆盖它**: **没有。**
  - 唯一**无条件外部**拉起是 `watchdog.bat`，它只看**进程级**：`:down`（端口不通 → `start /min`）·
    `:frozen`/hang（探针 `scripts/watchdog_probe.py` 打 `/api/liveness` → `:killrestart`）。
    「**进程活着、但 `_scheduler_instance` 为 None**」不对应任何一条 ⇒ **不覆盖**。
  - A7 守护簇（#72/#74/#75/#76）覆盖的是 daemon 与单实例闸门，**不含 scheduler**。
  - ⚠ 且 `finagent-a7-guardian-landing-state` 自陈「§5 的 #74 验收实为 FAIL（daemon 缺失时
    `get_liveness()` 返回 `alive:False` 而 `watchdog_probe.py` 仍 exit 0）」⇒ **连「daemon 缺失」
    这种外部告警都还没生效**，「scheduler 缺失」完全没有外部可见性。
- **处方可执行性**: **可** —— 照 `_spawn_daemon` 复制 `_spawn_scheduler`（同 `_state_lock` + 退避 +
  写 `_health_status` + 日志）。
  ⚠ 必须遵守 `_spawn_daemon` docstring 的自述规矩「**唯一**创建/启动的地方……另一处创建点 =
  可能存在第二个交易实例 = **重复下单**」⇒ 创建点必须同样收敛成一处，否则启动路径与守护各建一个
  scheduler ⇒ 同一事件被派发两次（重复下单同族）。
  ⚠ 并注意 A7 的记忆教训：**「文件落盘」≠「安全网生效」**。
- **⚠ 判据能区分吗**: 必须**注入构造失败**：monkeypatch 让 `TradingScheduler()` 抛异常（或使 import 失败），
  断言 ①`_health_status` 留 FAIL 痕迹 ②后续 tick 里它被重建。**未修代码下该测试必然失败**
  （无痕迹、永不重建）⇒ **能区分**。
  ⚠ 若判据写成「起服务后日志里有 scheduler 启动」，**未修时也会通过**（正常路径本来就成功）⇒ 那不是判据。
- **与工件自述规矩冲突**: 无（「唯一创建点」是**必须遵守**，不是冲突）。
- **未核项**: 我没有真让 `TradingScheduler()` 构造失败去实测「永久无调度」，也没跑起服务；
  结论来自「`if ... is not None` 无 else」+ `except` 只 print 的源码直读。

---

## 5. #150 —— 纯标志无超时清除

- **现状**: **仍在**
- **① 模块级变量在哪**: `src/web_server.py:_post_market_running`（模块级，初值 `False`）；
  同族 `src/web_server.py:_factor_pnl_running`。
- **② 是否真的只在 `finally` 里复位 —— 所有赋值点已枚举（符号名，非行号）**:
  - `_post_market_running` —— 赋值**仅 3 处**: 模块级初值 `False` ·
    `run_server.on_schedule_event` 的 `post_market` 分支内置 `True` ·
    `on_schedule_event` 的 `finally` 内**且仅当** `event_name == "post_market"` 置 `False`。
    其余命中全是**读**（`_post_market_active` 一处 + 两处 `while` 轮询）。
  - `_factor_pnl_running` —— 初值 `False` · handler 置 `True` · 其 `finally` 置 `False`。
  - ⇒ **是**，`_post_market_running` 只在 `finally` 复位。
  - ⚠ **`global` 作用域已核（AST）**: 置 `True` 与置 `False` **都在同一个** `on_schedule_event`，
    函数体里已有 `global _post_market_running` ⇒ 那个 `False` **确实**复位模块级变量，
    **不存在**「写成本地变量 ⇒ 永不复位」的额外缺陷。
  - ⚠ **危害不止账本写的那半（本次新发现）**: 卡 `True` 时 `_health_monitor` 的 `stopped_stale` 分支
    被 `and not _post_market_active()` **永久豁免** ⇒ **daemon 从此不再被自动拉起**；
    同时 factor_pnl 的 `while _post_market_running: time.sleep(30)` 是**无 timeout 无限等待**
    （受害的是该事件线程，不是账本写的「重活被阻塞」）。
- **③ 处方（给它加上界）会不会与注释声明的设计冲突**: **会 —— 而且冲突就在同一块注释里**:
  > 「**用显式标志而非硬编码 15:00-16:00 窗口**: stock_daily 全市场串行采集常跑过 16:00
  > (**09-03 曾到 19:22**), 硬窗口一过 health_monitor 就把「为盘后 stop 的 daemon」误判为
  > 「停止未重启」而 start(), 与还在跑的盘后采集并发写库 → database is locked(09-04)。」

  `post_market` 的排程时刻是 **15:05**（`src/agent/scheduler.py` 的 SCHEDULE）
  ⇒ 注释记的 09-03 那次是 **15:05→19:22 = 4h17m**，而「>4h TTL」会在 **19:05** 触发
  ⇒ 在流水线**还在跑**时把标志翻 `False`；19:05 已过 16:00，`_post_market_active()` 的硬窗口
  **兜底也已失效** ⇒ `stopped_stale` 立刻为真 ⇒ 重启 daemon 与还在跑的采集并发写库
  = **复现 09-04 的 database is locked**。
  ⚠ **「4h」这个数恰好把注释自己记的最坏情况卡在刀口上（余量 0）** ⇒ 要加 TTL，阈值必须
  **显著大于**该注释记录的最坏时长并写明依据，**不能取 4h**。
  另：审计 `AUDIT-S7.json#150` 的 `D9③` 指出该处方**只守一个方向**；同文件注释自记 09-09 有过
  **反方向**实伤（并发事件的 `finally` 误清 `post_market` ⇒ health 提前重启 daemon(gen=5) +
  qfq_daily 撞库）⇒ 这是**双向**权衡，单边守卫会让人误以为已安全。
- **⚠ 判据能区分吗**: 处方**没给验证步骤**，且**未修代码上「跑一天看看」也会通过**
  （正常日 `finally` 一定会复位）。⇒ 必须**主动构造**：测试里置 `_post_market_running = True`
  且不触发 `finally`，推进假时钟越过 TTL，断言 ①被强制 `False` ②有告警 ③**且同一天内真事件结束时
  仍能正常复位**（准入≠清理）。
- **与工件自述规矩冲突**: **有**（`4h` TTL 与最坏记录 `4h17m` 的冲突）。
- **未核项**: 我没有复现「进程内崩溃卡 `True`」（需杀线程/`os._exit`）；
  结论来自「所有赋值点已枚举 + `finally` 守卫条件」。

---

## 6. 我推翻的处方或描述

1. **#147 的「两处零自愈」——现在是一处。** Daemon 半已由 `#74` 的 `_spawn_daemon()` 修复
   （∈HEAD，`_health_monitor` 有重建分支 + 退避 + 告警）；第三处 `AgentOrchestrator` 每次
   daily cycle 重建，**从来不是**零自愈。剩余真缺陷**只有 `TradingScheduler` 那一半**。
2. **「`_post_market_active()` 与 `_post_market_running` 是同一个东西」——不是**
   （前者 = 后者 ∨ 15:00–16:00 硬窗口）。⇒ 任务书里「把同一谓词加到那两支」这句话**欠定**：
   两个候选谓词的语义与影响面不同，实施前必须点名哪一个。
3. **「同块注释逐字警告过不要给盘后窗口加硬上界」——没有逐字这么写。** 注释警告的是
   「硬窗口作为**唯一**判据会误重启」，并**据此刻意引入显式标志**。⇒ 若把这句读成「所以不能给
   crashed/frozen 加 `_post_market_active()`」，就是把警告**读反了**（那条恰恰是**采纳**显式标志）。
   同时：审计 S8 把「条目隐含的修法」写成「给盘后窗口加上界」，与本次给我的处方①不是同一条
   —— **这处处方本身有两个互不兼容的版本**，需先裁定再动手。
4. **#79 处方的字面可执行性被推翻**：「改按交易日计」若用本仓现成的 `prev_trading_day()` /
   `most_recent_trading_day()` 原样调用，**周一返回周一自己**（"on or before"）⇒ `days_old` 恒 0
   ⇒ 扣分**永不触发**。必须写成 `prev_trading_day(today - 1 天)`。
5. **#79「周一 `days_old=3`」这个数在本周的实例是 4**（2026-09-25 周五为中秋休市，
   `most_recent_trading_day()` 实测 = 09-24）；「3」只在非节假日周一成立。
   结论（**周一必报 −20**）不变。
6. **#150 的处方数值被推翻**：「>4h 超时」与工件自己记录的最坏情况（`post_market` 15:05 起、
   采集曾到 19:22 = **4h17m**）在**同一天**冲突 ⇒ 4h TTL 会在流水线仍在跑时翻标志，且 19:05
   已过硬窗口兜底 ⇒ **精确复现**注释记的 09-04 database is locked。
7. **补充（不推翻，但账本漏写的危害）**: `_post_market_running` 卡 `True` 的真正重后果是
   `_health_monitor` 的 `stopped_stale` **永久豁免** ⇒ **daemon 不再被自动拉起**；
   账本原话只写了「观察层永不更新」。
8. **符号名订正**: #35 / #79 的宿主是 `web_server.py:APIHandler._handle_request`，
   **不是** `FinAgentAPI._handle_request`。引用请用符号名，行号会漂。

---

## 7. 本次使用的通路（可复核）

- `sed -n` 直读 `src/web_server.py` 相关块（liveness / health 计分 / `_daemon_frozen` /
  `_daemon_stopped_stale` / `_post_market_active` / `_health_monitor` / `run_server` 启动块 /
  `on_schedule_event` 的 post_market/factor_pnl 分支）
- `grep -n` 全仓搜 `last_scan` / `_post_market_running` / `_factor_pnl_running` /
  `_spawn_scheduler` / `status_since` / `prev_trading_day` / `most_recent_trading_day`
- `python -X utf8` + `ast` 求「行 → 所属函数」（**推翻了我自己的缩进启发式**）
- `python -X utf8` 只读跑 `src/utils/calendar.py:TradingCalendar`（`_load_cache()` 读本地 JSON，
  无网络、无写库、无写缓存）
- 读 `docs/selfheal-audit.md` · `docs/evidence-20260919-defect-guardian.md` ·
  `docs/audit-staleness-20260925/AUDIT-S7.json` · `AUDIT-S8.json` ·
  `docs/backlog-master-20260917.md` · 记忆 `finagent-a7-guardian-landing-state`
- `watchdog.bat` / `scripts/watchdog_probe.py` 的覆盖面（判 #147 是否被外部自愈覆盖）

⛔ **未做**: 未编辑任何源码 · 未 git add/commit · 未连生产库 · 未起服务 · 未跑整套 pytest。
