# 自愈机制审计（2026-09-18 00:1x）

> 缘起：用户 09-17 评审 B1（`_daemon_instance is None` ⇒ 永远无守护）时指出
> **「自愈机制的前提是被守护对象存在」是普遍规律** ⇒ 要求逐个核查所有守护路径。
> 本文是核查结果。**每条都经源码核实**（非推断）。

---

## 一、判据

一个自愈机制要成立，必须有一条路径**不依赖被守护对象存在**：
- ✅ 「**若不存在则创建**」（`if X is None: X = create()`）
- ✅ 由**外部**监督者**无条件**拉起（如 `watchdog.bat` 的 `start /min ...`）
- ❌ 「**若存在则检查/重启**」（`if X is not None: <check>`）—— 对象若首次没建起来，永不介入

**固定问法**：**「如果它第一次就没起来，谁会把它建起来？」——答不出就是零自愈。**

---

## 二、核查结果

### ✅ 真自愈（1 处）

| 对象 | 机制 | 证据 |
|---|---|---|
| **web_server 进程** | **外部** `watchdog.bat` | `watchdog.bat:40 :down` / `:57 :killrestart` → `:43/:60 start /min "" "%PYTHON%" -m src.web_server` —— **无条件启动**，不检查对象是否存在 ✓ |

### ❌ 零自愈（2 处 —— 与首版「三处」的订正见 §三）

| 对象 | 创建点 | 失败后果 | 证据 |
|---|---|---|---|
| **`TradingDaemon`** | `web_server.py:1669` | **保持 None ⇒ 健康监控永不介入** | `:1666 try: … :1669 _daemon_instance = TradingDaemon() … :1673 except Exception as e: print("Trading Daemon: skipped ({e})")` ⇒ **异常被吞，只打印** |
| **`TradingScheduler`** | `web_server.py:2658` | 同上 | `:2658` **位于同一个 `try` 块内**（`:1677` 起，`except` 在 `:2662`）⇒ 失败同样被吞 |

**⇒ 后果**：初始化**抛异常**时（如 `TradingDaemon()` 构造期连 DB 失败），
web_server **照常启动、端口照常监听、`/api/liveness` 仍可能返回 `alive`**，
但**交易守护根本不存在**，且 `_health_monitor:1430/:1451` 因为 `is not None` 判空而**永不介入**。
**⇒ 典型症状 =「看起来在跑但实际不工作」。**

### 🔎 非零自愈（1 处 —— 订正首次判断）

| 对象 | 创建点 | 为何**不**属零自愈 |
|---|---|---|
| **`AgentOrchestrator`** | `web_server.py:2013` | **每次 daily cycle 事件处理里都重新构造**（`:2010-2014`），**不是一次性启动** ⇒ 下次事件自动重建 ⇒ 它 `None` 是**未在跑 cycle 的正常态**，不是缺陷 |

---

## 三、订正：首版「三处同一模式」是**错的**

首版基于 `grep "if .*_instance is not None"` 命中 3 处（`:115`/`:488`/`:1430`）就下结论「三处守护同一模式」。
**逐处读创建点后**：
- `:1430 _daemon_instance` ⇒ 一次性创建 + try 吞异常 ⇒ **真零自愈**
- `:1451 _scheduler_instance` ⇒ 同 ⇒ **真零自愈**
- `:115 _orchestrator_instance` ⇒ **每次重建** ⇒ **不是**

**⇒ 教训（同 [[work-style-baseline-snapshot-timing]] 的形状类错误）**：
**`grep` 命中「相同的守卫写法」≠「相同的生命周期」。判自愈必须读**创建点**，不能只看**检查点**。**

---

## 四、纯标志无守护（2 处，另一类）

| 标志 | 初值 | 置 True | 复位 | 风险 |
|---|---|---|---|---|
| `_post_market_running` | `:1317 False` | `:1890` | **仅** `post_market` 事件自身结束时 `:2656` | 若事件异常退出且**未走 `finally`**（如进程内 `os._exit`/段错误）⇒ **卡在 True** ⇒ `:1328 if _post_market_running:` 的守卫会**永久阻塞**后续重活 |
| `_factor_pnl_running` | `:1321 False` | `:2354` | 同类 | 同上 ⇒ **观察层永不更新** |

**⇒ 建议**：加**标志超时自动清除**（如置 True 起 >4h 未见复位 ⇒ 强制 False + 告警）。
**⇒ 现状**：`finally: if event_name == "post_market": _post_market_running = False`（`:2655-2656`）
已处理「异常但走 finally」的情形；**未处理「进程内崩溃不走 finally」**（那种情况需靠进程重启，属可接受 —— 但应显式记录）。

---

## 五、修复方向（供拍板）

| 方案 | 说明 | 代价 |
|---|---|---|
| **A. 改为「若不存在则创建」** | 在 `_health_monitor` 里：`if _daemon_instance is None: _daemon_instance = TradingDaemon(); _daemon_instance.start()` | 中：需处理「构造持续失败」的退避，否则每 30s 重试刷屏 |
| **B. 依赖外部 watchdog 扩展** | 让 watchdog 探测「daemon 不存在」并重启 web_server | 低：但**粗粒度**（重启整个 web_server，代价大） |
| **C. 仅加告警** | 检测到 `_daemon_instance is None` ⇒ 飞书告警，人介入 | 最低：但仍是**人工**自愈 |

**⇒ 建议 C 先落地（立即、零风险），A 作为下一步**（需配退避 + 失败计数）。

---

## 六、待写入总账

- **新条目**：自愈模式 =「存在才检查」⇒ web_server 内部**两处零自愈**（daemon + scheduler）
- **新条目**：纯标志 `_post_market_running` / `_factor_pnl_running` 无超时清除
