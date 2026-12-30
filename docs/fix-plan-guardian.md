# 守护簇修复方案（A7）— 待授权执行

> 来源：2026-09-17 分身专项审计（**准备态，未改任何文件**）。涉及 #72 #74 #75 #76。
> **分身同时更正了我先前引用的证据**（见 §1）—— 这部分比修法本身更重要。

## 1. ⚠️ 对先前判断的更正（实测推翻断言）

| 我之前的说法 | 分身实测 | 结论 |
|---|---|---|
| #72：`timeout.exe` 失效 → 循环退化 → **单分钟 190 次重启** | `timeout` 在**生产启动路径下正常睡满 5.03s**（`wscript.exe → cmd.exe → watchdog.bat` 实测）；那 190 行**恰落在一次 OS 关机窗口**（事件 `1074@07:58:30 → 6006@07:58:43 → 109@07:58:48`），190 轮/≤13s ≈ 0.07s/轮 —— 比 `netstat\|findstr` 单次耗时还短，是控制台/handle 拆除而非稳态问题 | ❌ **我把证据归错因** |

**机制仍是真的**（无控制台 stdin 时 `timeout /t 2 /nobreak` 实测 0.06s / RC=1），**但当前没在发生**。
**真正的持久缺陷 = 重启没有预算** —— 任何节拍失效都会退化成热重启，而热重启**正是 #76 双实例的弹药**。

**#75 的进程级/线程级澄清（本轮补的代码证据）**：

```
watchdog.bat:58       taskkill /F /PID <pid>     ← 进程级
watchdog_probe.py:25  return 2  # HANG = 进程级冻结
```

→ **watchdog 做的是进程级 kill**。故**今天 14:39/14:49/14:57 三次不是 #75 的机制**；
反而说明健康监控的线程级 `force_restart` **没有**介入（若介入过，`last_tick` 会被重置，watchdog 就看不见 stale）。
**#75 仍是真缺陷，但要与"watchdog 进程级 kill"分开评估** —— 它的独有证据是
08-31 09:35→10:00 与 09-03 14:34→15:00 那两条**精确 5 分钟间隔**的 6 连重启链（`last_tick=now` 的算术指纹）。

## 2. 四缺陷的统一根因

> **没有任何一层是"X 存在多少个实例、它们是否是应该存在的那些、守护已经对它们做过什么"的 owner。**
> 每层都用**不同且可伪造的代理量**推断存活，且都不与 ground truth 对账：

| 层 | 代理量 | 看不见 |
|---|---|---|
| `watchdog.bat:31` | `netstat \| findstr :8888 LISTENING` | 端口活但 daemon 死 |
| `watchdog_probe.py:26` | `data.get("frozen")` | **daemon 从未创建（#74）** |
| `_health_monitor` | `th.is_alive()` + `_running` | daemon 对象缺失；自己的重启回路 |
| `/api/health:1189` | `status in (...)` | 无时间维度 |

**各缺陷严重度（分身口径）**：
- **#75 是唯一当前真在造成损失的**（08-31/09-03 各 25 分钟"冻结被掩盖"，盘中）
- **#74 latent**（日志里没发生过）
- **#76 对下单 latent**（两账户都在 `FAST_TRACK_READ_ONLY=True` 后），**对 post_market 是活的**（重复流水线）
- **#72 只发生过一次**，真实危险是"武装 #76"

## 3. 统一设计（四层，各一个 owner）

新增状态：进程身份（`.web_server.lock` + `msvcrt` 字节锁，持到进程退出）、
daemon 心跳与重启预算（`last_tick` / `last_restart` **分离** / `grace_until` / `restart_exhausted`）、
post_market 落盘标志（`.runtime_state.json`，HTTP 挂起时也能读）、watchdog 认领与预算（`.watchdog_state.json`）。

**升级梯**：`tick 停滞 300s` → 健康监控 `force_restart`（冷却 300s、窗口上限 5 次）
→ 宽限期 120s 内不报 frozen（**不与 watchdog 抢**）→ 预算耗尽 → `restart_exhausted` 永久 frozen
→ probe 非零 → watchdog `budget` 判决 → `kill-listeners` 确认端口空出 → 才 start。

**关键**：`last_tick` 与 `last_restart` **分离** —— `force_restart` **绝不许碰 `last_tick`**；
一个线程更新 `last_tick` 的唯一资格是"真跑了一个 tick"。

## 3.5 ⚠️ 用户评审抓出的**方案级缺陷**（已订正）

**原方案的 `force_restart` 写成**：`old.join(timeout=5)` **超时后照样起新线程** ——
**这会在旧线程仍活着时启动第二个交易线程 = 两个线程同时下单 = 重复下单**。
即：**修 bug 引入了比原 bug 更严重的缺陷**（原缺陷只是"冻结被掩盖"，新缺陷是"重复下单"）。

**订正后的线程回收（硬规则：回收不了就拒绝重启）**：
```python
    old = self._thread
    self._running = False
    self._generation += 1
    if old is not None and old.is_alive():
        self._stop_evt.set()          # 协作停止信号(线程循环里检查)
        old.join(timeout=5)
        if old.is_alive():
            # ⚠ 回收失败 ⇒ **拒绝重启**，宁可继续报 frozen 交进程级, 也不开第二个交易线程。
            self._leaked_threads += 1
            self._running = True      # 谨慎回滚: 保持"有线程在跑"的诚实状态
            logger.error("force_restart 拒绝: 旧线程 %s 未在 5s 内退出 "
                         "(leaked=%d) —— 不开第二线程以免重复下单",
                         old.name, self._leaked_threads)
            self._restart_exhausted = False   # 不算预算耗尽, 但本次拒绝
            return False
    # 只有确认旧线程已死, 才起新线程
    self._thread = threading.Thread(target=self._run, args=(gen,), daemon=True)
    self._thread.start()
```
**并加不变量测试**：`threading.active_count()` 在 N 次重启后**不得增长**；
且**构造一个永不退出的假线程** → 断言 `force_restart` **返回 False 且未起新线程**。
（这是"回收不了就拒绝"的直接回归；原方案缺这条 ⇒ 会静默双线程。）

> **同族检查**：`_run` 里除 `gen != self._generation` 外，还需在**下单前**再校验一次代际
> （对应 #82「代际校验只在采集块后一个点」）——否则即便回收成功，stale tick 仍可能带旧价下单。

## 4. 落地顺序（**硬约束，顺序错了会造出更糟的风暴**）

1. **`scripts/watchdog_ctl.py`（新文件）先落** —— 纯新增，在 .bat 调用它之前不改变任何行为。
   **`budget` 必须是所有其他改动之前就活着的安全网。**
2. **`web_server.py` 的 (d)(e)(f)(g)(h)(j) 必须作为**一次原子编辑**一起落** ——
   单独落 (h)「liveness 诚实化」而不落 (f)「daemon 重建路径」= 把 #74 变成
   `kill→restart→仍不可用` 的循环。
3. **`watchdog_probe.py` 必须与第 2 步同批或之后**，绝不提前。
4. **`watchdog.bat` 与第 3 步同批**（新的 probe 退出码 3 对旧 .bat 无意义，会被当成"不 OK"而重启，**语义倒置**）。
5. **`force_restart`(#75) 与 `_daemon_frozen` 必须与 `get_liveness` 同批** ——
   单独去掉 `last_tick` 重置而不带冷却/宽限/exhausted，会让健康监控**每 30s 重启一次**。
6. **⚠️ 最高风险耦合**：`allow_reuse_address = False` **必须**与 `server.server_close()` **同批** ——
   单独改会让既有的崩溃恢复 rebind 路径失效（旧 socket 未关 → rebind 抛错）。
7. **post_market 避让（probe 退出码 3 + `.runtime_state.json`）必须与 (h)/(i) 同批** ——
   否则让 `frozen` 更敏感会**增加**盘后中途被杀（09-15 15:46 那次 `sim_daily_snapshots`=0 会变频繁）。

**部署机制（强制）**：
- **改 `watchdog.bat` 前必须先停 watchdog**（`cmd.exe` 按字节偏移重读 .bat，边跑边改会跳进垃圾）。
- 改 `.py` 需**进程重启**才生效（无热重载）。
- **选窗口**：不要 09:30-15:05，不要盘后（可到 19:22）。用 ≥20:00 或周末。

## 5. 验证（每缺陷）

- **#72**：`watchdog_ctl.py pace 5` 实测睡够；喂 8 次合成重启 → 期望 `ALLOW×6 → BACKOFF 30/60 → TRIP`；
  风暴测试断言 `watchdog.log` **每 10 分钟 ≤ MAX_RESTARTS 行**。
  负测试：把 `time.sleep` 猴子补丁成空操作 → `cmd_pace` 必须 **return 1**（停机而非热转）。
- **#74**：注入 daemon import 失败 → `/api/liveness` 报 `daemon:'missing'` + `boot_error`；
  `watchdog_probe.py` → **exit 1（修前 exit 0）**。
- **#75**：`test_force_restart_does_not_reset_last_tick`（快照 `last_tick` → 调 `force_restart` → **断言未变**）；
  `threading.active_count()` 前后不增长（防泄漏）；预算耗尽后 `frozen` **连续 3 个健康监控周期**为 True
  （**这正是修前被抹掉的那个回归**）。
- **#76**：已实测——无 `SO_REUSEADDR` 时第二个 bind 失败 `WinError 10048`；有则两边都成功。
  `msvcrt.locking(LK_NBLCK)` 独占；持有者被 `Stop-Process -Force` 后锁**立即自动释放**（无陈旧锁）。

## 6. 风险

| 风险 | 缓解 |
|---|---|
| **更严格的 frozen 引发重启风暴**（把要修的搬上一层）| `budget` **最先**落地；6/600s → 退避，12/600s → **watchdog 整体退出**，最坏 = 每 5 分钟 1 次 start |
| 节拍再次静默失效 | `pace` **实测**睡眠时长，<80% 即 `return 1`，所有调用点 `if errorlevel 1 goto pacefail` |
| `allow_reuse_address=False` 破坏崩溃恢复 | 强制同批 `server.server_close()` + 响亮的 `[FATAL] rebind 失败` |
| `kill-listeners` 误杀慢但健康的实例 | 先校验镜像名（只杀 `python.exe`/`pythonw.exe`），端口 8s 未空出则**不起第二个** |
| 编辑正在运行的 .bat | §4 的硬顺序：**先停 watchdog** |

## 7. 未验证 / 留待

- 分身**未端到端跑过**修复（准备态）；§5 是设计好的验证步骤，不是已执行的证据。
- 08-30 那 190 行的**触发条件未能完全复现**（关机窗口内为何 190 轮，而非稳态问题）。

---

## 8. ⚠️ 更正块（2026-09-20 晚，实施队员复核本方案后实测得出）

> 本节为**后续订正**，与上文冲突时**以本节为准**。目的：下一个执行者不必重推。

### 8.1 §5 与 §6 对 TRIP 位置**自相矛盾** —— 以 §6 为准
- §5 写「喂 8 次 → ALLOW×6 → BACKOFF 30/60 → **TRIP**」
- §6 写「**6/600s** → 退避，**12/600s** → 整体退出」
- **任何阈值下 8 次都推不出 TRIP**（8 = 6 ALLOW + 2 BACKOFF，第 9 次才可能 TRIP）⇒ **§5 的措辞自己算不通。**
- **⇒ 实现以 §6 的具体阈值（6 / 12）为准**，`scripts/watchdog_ctl.py` 已按此实现。

### 8.2 §4 把「文件先落盘」与「安全网已生效」**混为一谈** ⇒ 应拆两阶段
§4 第 1 条要求「`budget` 必须是所有其他改动之前**活着**的安全网」。但**「活着」= 被 `.bat` 调用**，而接线**必须改 `watchdog.bat`**（它运行中，改它会跳字节偏移）。**⇒ 第 1 步只完成了「落盘」，不是「生效」。**
**⇒ 订正后的 §4 应是两阶段：**
1. **落盘（随时可做，零行为变更）**：`watchdog_ctl.py` + 测试
2. **接线 + §4 第 2–7 步（全部在同一个 watchdog 停机窗口内一次性完成）**
**⚠ 若在第 2 阶段之前单独落 `(h)`**：probe 0→1 ⇒ `.bat :killrestart` 杀进程；而 **`_DAEMON_SPAWN_FAILS` 是进程内全局、随进程死亡归零** ⇒ 冷却永远重置 ⇒ **无界 kill 风暴**（比 §4 第 2 条警告的还坏，因为连 `(f)` 的重建预算也被进程重启清空）。

### 8.3 🔴 §4 第 6 条（本节自称的「最高风险耦合」）**根本没落地**（实测）
```
grep -rn allow_reuse_address src/ tests/ → 只有 1 命中，且是**注释**(web_server.py:1657)
grep -rn server_close        src/ tests/ → **零命中**
ThreadedHTTPServer 里没有 allow_reuse_address = False
实测: allow_reuse_address=True  ⇒ 第二个 bind **成功**（双实例并存，#76 机制成立）
      allow_reuse_address=False ⇒ 第二个 bind 失败 WinError=10048 ✓（与 §5 预期一致）
      server=None 后立即 rebind ⇒ **成功** —— 是 True 把未关闭的 socket 掩盖了
```
**⚠ 且 `web_server.py:2886` 的注释是假的**：
`` `server = None  # 下次循环重建 server(释放旧 socket, 避免 bind 冲突)` ``
—— `socketserver.BaseServer` **没有 `__del__`**，丢引用**不关 socket**；rebind 能成功只因 `allow_reuse_address` 仍是默认 True。
**⇒ 该注释在说反话，应与 §4 第 6 条同批修掉。**

**影响面（不夸大）**：#76 的**应用层已被 `msvcrt.locking(LK_NBLCK)` 真锁挡住**（`55561b6`）⇒ **不是活缺陷**；缺的是 §4 第 6 条的 **socket 层兜底 + 崩溃恢复同批**。

### 8.4 §3 把**两个不同的「预算」**混记成同一个
- `_DAEMON_SPAWN_FAILS`（`web_server.py:27`）是**进程内**全局 ⇒ 被 watchdog 的**进程级 kill** 后**归零** ⇒ **健康监控侧的退避挡不住进程级 kill 循环**。
- 而 watchdow 侧的 `budget`（`.watchdog_state.json`）是**跨进程**的。
- **⇒ §3 把「daemon 重建退避」记为 #72 的修法之一，但那不是同一个预算** —— 不写清会让人以为装了一个其实没装。

### 8.5 `(d)-(j)` 编号**全仓无定义**（不可恢复）
§4 引用的 `web_server.py` 的 `(d)(e)(f)(g)(h)(j)` 与 `(i)`，在仓库里**任何地方都没有清单**（全类型 grep 0 命中；仅 §4 自己那 3 处提及）。它是 **09-17 那次专项审计的会话上下文产物**。
**⇒ 该方案**不可被独立执行**。** 但因 8.2/8.3 的分析，这些改动**整批被同一个停机窗口门控** ⇒ **编号缺失不再构成阻塞**：把 §3 统一设计里落在 `web_server.py` 的改动**整层一次落**即可。

### 8.6 ✅ 已在 HEAD 落地、不必重排的部分
`#74` 唯一创建点 `_spawn_daemon()` + 退避（`9920292`）· `#76` 单实例真锁 `msvcrt.locking(LK_NBLCK)`（`55561b6`）· 守卫与生产锁路径解耦（`22c963e`）· `#78` health 补查心跳（`86ee1b2`）· §3.5 硬规则（`trading_daemon.py:352` `_leaked_threads += 1` + 拒绝重启 + `return False`）。
**⇒ A7 的剩余 = §8.2 的第 2 阶段（`watchdog.bat` 接线 + 上述各项），且必须一次性完成。**
