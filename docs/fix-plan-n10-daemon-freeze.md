# N10 修法提案：daemon 冻结 —— `_grade_signals` 每信号一次同步 HTTPS

> **状态：⏳ 待用户授权（交易路径）。本文件只是提案，未改任何源码。**
> 对应总账 `docs/backlog-master-20260917.md` 的 **N10**（2026-09-22 实测）。

---

## 1. 现象与证据（三条独立）

| # | 证据 | 出处 |
|---|---|---|
| 1 | watchdog 当天杀进程 **2 次**，原因均为 `Daemon FROZEN (stale last_tick)` | `watchdog.log` 14:43 / 14:56 |
| 2 | py-spy 现场，**两段栈顶同一处** | `logs/watchdog_stacks.log`（watchdog.bat:77-81 杀前抓的） |
| 3 | 阈值 = 停滞 **>300s** | `scripts/watchdog_probe.py:6` |

栈（两段一致，自下而上）：

```
_run (trading_daemon.py:375)
 └ _tick (:754)
    └ _execute_trading_cycle (:1041)
       └ _scan_signals (:3200)
          └ _grade_signals (:3305)
             └ get_control (src/data/control.py:68)
                └ urlopen → read (ssl.py:1166)      ← 卡在这里
```

**慢而非瞬死**（旧进程日志尾部，`web_server.stdout.2026-09-21.log`）：

```
14:37:31  最后一次正常活动
14:39:34  仍出一个周期日志（说明在「慢」，不是立刻死）
14:42:34  [error] force_restart 拒绝: 旧线程 Thread-2 (_run) 未在 5s 内退出 (leaked=1)
14:43:05  [warning] force_restart skipped (cooldown 264s left)
14:43      watchdog 杀进程
```

---

## 2. 机制

`trading_daemon.py:3300-3315` 在**每个信号**上做一次：

```python
from src.data.control import get_control_fetcher
control = get_control_fetcher().get_control(sym)     # ← 同步 HTTPS，冷缓存必走网络
```

`ControlFetcher.get_control`（`control.py:56-116`）`CACHE_TTL = 86400`，未命中就走
`urllib.request.urlopen(req, timeout=10)`。

**两条路都能触发冻结，本次证据无法区分，故不宣称是哪一条**：

- **(a) 累加**：日志显示当日「涨停候选 **184~224** 只」。若全部未命中，串行 10s 超时 ⇒ 累加远超 300s。
- **(b) 单次卡死**：本项目 08-25/09-03 已实测记载 —— **Windows SSL read 卡死时 `urlopen(timeout=)` 不生效**
  （曾卡 21 分钟）。单次即可冻结。

⚠ **判据**：无论如何，**tick 线程上做无界网络 I/O** 这件事本身就是缺陷；(a)/(b) 只影响修法的取舍。

---

## 3. 影响

- 尾盘 14:37→15:00 的 22 分钟里，约 **10 分钟 daemon 是死的**（两次冻结窗口）。
- 当日 `exec_orders` = 1 行 ⇒ **未见漏单/误单的直接证据**，但那段时间没有做任何决策。
- ⚠ **更靠上的副作用**：冻结在**压低信号产出** —— `pre_gate_signals` 逐日
  `09-22=37`（冻结 2 次）· `09-21=5`（重启 10 次）· `09-18=40` · `09-17=155` · `09-16=67` · `09-15=318`。
  ⇒ 它**已卡住 D-B 复核**（先决判据要求 ≥40，连续两天不通过）。

---

## 4. 候选修法

### 方案 A（推荐）：tick **只读缓存**，网络挪到后台预热线程

**改动面**：`src/data/control.py` 加三样；`trading_daemon.py:3300-3315` 换一次调用。

```python
# control.py —— ① 只读缓存，绝不发网络
def get_cached(self, code: str) -> Optional[dict]:
    """只读缓存；未命中/过期 ⇒ None。供**不可阻塞**的 tick 路径使用。"""
    now = time.time()
    with self._lock:
        if code in self._cache and now - self._cache_time.get(code, 0) < CACHE_TTL:
            return self._cache[code]
    return None

# control.py —— ② 后台预热队列（有界认领 + 回收，避免单调累积）
#   ⚠ 必须带「最近尝试过」集合（TTL，如 1h）：否则一直取不到的代码会被每个 tick 重复入队，
#     队列单调增长而「每一秒都看起来在工作」（教训 work-style-*: 准入≠清理）。
_prefetch_q: queue.Queue = queue.Queue()
_recent: dict[str, float] = {}          # code -> last attempt ts
_RECENT_TTL = 3600
_PREFETCH_WORKERS = 3                   # 卡住一个不拖垮整条队列

def request_prefetch(codes) -> None:
    now = time.time()
    for c in codes:
        if now - _recent.get(c, 0) < _RECENT_TTL:
            continue
        _recent[c] = now
        _prefetch_q.put(c)

def _prefetch_worker():                 # daemon=True，卡死不阻塞进程退出
    while True:
        code = _prefetch_q.get()
        try:
            get_control_fetcher().get_control(code)   # 这里允许慢
        except Exception:
            pass
        finally:
            _prefetch_q.task_done()
```

```python
# trading_daemon.py:3300-3315 —— tick 路径不再发网络
cf = get_control_fetcher()
control = cf.get_cached(sym)            # ← 只读，绝不阻塞
if control is None:
    _ctrl_miss.append(sym)              # 本 tick 不调整 conf
else:
    cscore = control.get("control_score", 0.5)
    if   cscore < 0.4: conf -= 0.10
    elif cscore > 0.7: conf += 0.05
...
# 循环之后
request_prefetch(_ctrl_miss)
```

**✅ 好处**：tick 路径上**再无网络 I/O**，(a)(b) 两种机制**同时**被消除。

**⚠ 必须如实说明的行为差异**：**冷缓存的首轮**里，未命中信号**不参与控盘微调**
（原本是 ±0.05 / −0.10）。因为 A 级门槛 `conf ≥ 0.70`、B 级 `0.50~0.70`，
**0.10 的调整确实可能翻转一个档位** ⇒ 冷启动首轮的分级与改动前**不完全一致**。
预热跑起来之后即恢复。
**⇒ 若这个差异不可接受，选方案 B。**

### 方案 B（最小改动，但**不治单次卡死**）：给 `_grade_signals` 加每 tick 网络预算

```python
_budget_end = time.monotonic() + CONTROL_BUDGET_S      # 例如 20s
...
control = get_control(sym) if time.monotonic() < _budget_end else None
```

**✅ 行为几乎不变**（只是超预算后本 tick 不再调）。
**❌ 治不了 (b)**：第一条调用若卡死，`timeout=10` 不生效 ⇒ 仍然冻。
⇒ **只在前述「(a) 累加」才是主因时才够。**

### 方案 C（不推荐）：`daemon=True` 线程 + `join(timeout)`
每次都新建线程 ⇒ 卡死线程累积泄漏（08-25 已记载该坑）。**排除。**

---

## 5. 任何方案都必须保住的两件事

1. **`replay/driver.py:46-66` 的 `_NullControlFetcher` 注入点** —— 回放引擎靠替换
   `get_control_fetcher` 来关掉网络。新加的函数若绕过 `get_control_fetcher()`，
   回放会**真的发网络请求**。⇒ 预热线程也必须走 `get_control_fetcher()`。
2. **`get_control` 的既有语义**（`force=` 参数、`CACHE_TTL`）不得改 —— 其它潜在读者依赖它。

---

## 6. 验收（修完后怎么知道真的好了）

| 判据 | 命令 | 期望 |
|---|---|---|
| 无冻结 | `grep -c "Daemon FROZEN" watchdog.log`（次日） | **0** |
| 信号产出恢复 | `SELECT COUNT(*) FROM pre_gate_signals WHERE date LIKE '<次日>%'` | **≥ 40** |
| tick 不再等网络 | py-spy 抽查 daemon 线程栈 | 不出现 `ssl.py` 读栈 |
| 回放未破 | 跑一次 replay 驱动 | 无网络调用、结果与基线一致 |

⚠ **双向**：不能只验「没冻结」—— 还要验**信号量没有因为改动而变差**（冷启动首轮的分级差异）。

---

## 7. 关联

- 总账 **N10** · `finagent-open-freeze-root-fix`（09-03 根治的是**另外两处**调用点；
  该记忆自列的「残留风险 #2 次生调用点」**不含**此处 —— 这是第三次换点）
- `docs/backlog-master-20260917.md`「⏰ 下次收盘后必做」块（D-B 复核被此项卡住）
- 教训：`work-style-edited-is-not-loaded`（改完要重启才生效）·
  `work-style-long-txn-across-io-starves-writers`（同类：网络 I/O 与锁边界）
