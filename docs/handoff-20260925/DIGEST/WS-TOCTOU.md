# WS-TOCTOU — `watchdog.bat :down` 不 kill + `_port_already_serving` TOCTOU 核验

- **核验对象（转述，出处 `docs/decision-sheet-20260924.md:301` ≡ 条目 `D2`）**：
  > `:down` 只 `start` 不 `kill`，叠加 `_port_already_serving` 的 TOCTOU
  > ⇒ 可能两个 `web_server` 各起一个 daemon + scheduler ⇒ 同日 `post_market` 双跑 = 重复下单
- **核验者**：只读分片 · 2026-09-25 约 11:5x
- **⛔ 未改任何文件（本报告除外）· 无 git 写 · 未启停任何进程 · 未碰 watchdog**

---

## ⭐ 一句话判

**前提两条**都真，**结论链不成立**（在当前 HEAD 上）。

- `:down` 只 `start` 不 `kill` —— **逐字为真**（`watchdog.bat:48-53`）。
- `_port_already_serving` 是 check-then-act —— **对该函数自身为真**；
  **但它已不是第一道闸**：2026-09-19 `#76` 修复（提交 `55561b6`）把内核级文件锁
  `_acquire_instance_lock()`（`web_server.py:1618`，`msvcrt.locking(LK_NBLCK)` @`:1644`）
  提到它**之前**（`:1778`），端口探测降为**第二道**（`:1782`）。
- ⇒ 「两个 `web_server` 各起一个 daemon+scheduler」**不可达**（除非锁机制不可用，那条路是**刻意 fail-open** 的 `:1649-1650`）。
- ⇒ 「重复下单」还被**第三层**独立挡住：`FAST_TRACK_READ_ONLY = True`（`paper_broker.py:27`）。

**⚠ 这条 `D2` 描述的是 `#76` 修复【之前】的代码** —— 它的原文逐字出现在
`docs/evidence-20260919-defect-census.md:109`（09-19 普查，该行自标「【子报告】= **未抽验**，仅转述」）。
`#76` 在 09-19 即判「✅ 已修」，`docs/backlog-master-20260917.md:162`（A7 行）逐字：
> `#74`/`#75`/`#76` **早已做完且有回归锁** … `tests/test_single_instance_lock.py` … 均在位
与 `docs/backlog-dupe-map` 同族的**「幽灵待办」**（`A77` 记的就是这个机制；`D2` 是它的**又一实例**）。

---

## 1. `:down` 标签下到底做了什么

**逐字（`watchdog.bat:48-53`）**：

```
:down
echo [%date% %time:~0,5%] Server DOWN - restarting...
echo [%date% %time:~0,5%] Server DOWN - restarting...>> "%LOG%"
start /min "" "%PYTHON%" -m src.web_server
%SystemRoot%\System32\timeout.exe /t 10 /nobreak >nul
goto wait
```

**确认：`:down` 段内没有 `kill` / `taskkill`（0 处）。** 全文件只有 `:killrestart` 有
（`watchdog.bat:77-81`，`taskkill /F /PID %%P`）。

**它靠什么保证「旧的不再服务」**：**不靠自己**，靠**入口条件**——
`:down` 只在 `netstat -ano | findstr ":8888.*LISTENING"` 返回非 0 时到达（`watchdog.bat:39-40`）。
即「端口没人监听」⇒ 不存在一个「在服务的旧实例」可被它漏杀。
「活着但卡住」的那一支走 `:hang`/`:frozen` → `:killrestart`（有 kill）。

```
$ netstat -ano | grep ":8888" | head
  TCP    0.0.0.0:8888           0.0.0.0:0              LISTENING       42044
  TCP    127.0.0.1:8888         127.0.0.1:54021        TIME_WAIT       0
  TCP    127.0.0.1:8888         127.0.0.1:62587        TIME_WAIT       0
```
⇒ **8888 上恰好 1 个 LISTENING（PID 42044）**，无第二实例。

---

## 2. `_port_already_serving` 逐字实现

**`src/web_server.py:1653-1670`**：

```python
def _port_already_serving(port: int = PORT) -> Optional[int]:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1.0)
    try:
        s.connect(("127.0.0.1", port))
        return port  # 能连上 = 有人已经在服务
    except OSError:
        return None
    finally:
        s.close()
```

**判断方式是「探测」（`connect()`），不是「绑定」。** 它自己 `:1656-1660` 的 docstring 写明了为什么
不用 bind：Windows 的 `SO_REUSEADDR` 允许两个进程同时 bind 同一端口、而 `HTTPServer` 默认
`allow_reuse_address=True` ⇒ **bind 不抛错、不兜底**。

⚠ **附带的 doc/码不一致（本次新发现，未改）**：docstring 首行写「返回其 **PID**」，
而函数体 `return port` 返回的是**端口号 8888**。当前唯一消费者 `:1782` 只用真值性，无害；
但**把 8888 当 PID 传给 `taskkill` 会杀错进程**（正是 `watchdog.bat:77` 那种用法）。
⇒ 建议：要么改 docstring，要么改 `return` 语义（任选其一，**本次未动**）。

---

## 3. TOCTOU 是否真实 —— 读代码路径，不靠命名猜

**在 `_port_already_serving` 内部：窗口真实存在**（connect 返回 → 到本进程 `bind` @`:3062`
之间）。**但它已不是决定性的那一步。**

`run_server()` 的**闸序**（`src/web_server.py:1769-1786` 逐字）：

```python
def run_server():
    _redirect_stdout_to_file()
    if not _acquire_instance_lock():          # :1778  ← 第一道：内核级真锁
        print("[FATAL] 已被另一个 web_server 实例持有单实例锁 —— 拒绝启动。")
        return
    if _port_already_serving(PORT):           # :1782  ← 第二道：探测兜底
        print(f"[FATAL] 端口 {PORT} 已被占用 —— 已有一个 web_server 在跑。")
        return
    ...
    ok, err = _spawn_daemon()                 # :1806  （锁内、闸后）
```

`:1618-1650` 的锁：

```python
fd = os.open(str(_LOCK_PATH), os.O_CREAT | os.O_RDWR)
msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)   # 非阻塞；已被占则抛 OSError
_instance_lock_fd = fd                    # 持有到进程结束，不关
```
失败方向：`except OSError: return False`（拒绝启动）；`except Exception: return True`
（**锁机制不可用 ⇒ fail-open，交给端口探测**，`:1637-1638` 明写这是刻意的）。

⇒ **窗口里另一个实例进不来**：它必须在**更早**的 `:1778` 拿锁，而那是 `LK_NBLCK` **原子**
且**进程死由 OS 自动释放**（无陈旧锁）。两个进程**不可能都通过** `:1778`。
`:1782` 的 TOCTOU 因此只影响「第一道失效时」的兜底强度，**不构成结论链的一环**。

**锁的粒度 = 整个 web_server 进程** —— `_spawn_daemon()`（TradingDaemon）与
`TradingScheduler`（`:3036-3038`）**都在这道闸之后**创建。

**存活证据（零进程操作）**：
```
$ ls -la .web_server.lock        →  -rw-r--r-- 0 Sep 19 21:43 .web_server.lock
$ cat .web_server.lock           →  cat: .web_server.lock: Device or resource busy
```
0 字节文件被 cat 报「resource busy」= **确有一进程持着它的强制锁区**。
`_acquire_instance_lock` 的调用点全仓只有 `web_server.py:1778`（+ 测试），
⇒ 持有者只能是正在跑的 `web_server`。

---

## 4. 第二道防线（逐项）

### (a) 单实例锁
- **位置**：`src/web_server.py:1618` `_acquire_instance_lock()`；锁原语 `msvcrt.locking(fd, LK_NBLCK, 1)` @`:1644`；锁路径常量 `_LOCK_PATH` @`:1615` = 仓库根 `.web_server.lock`。
- **粒度**：**进程**（一个 web_server 进程 = 至多 1 个 TradingDaemon + 1 个 TradingScheduler）。
- **拿不到锁的行为**：`:1778-1781` **打印 FATAL 并 `return`（拒绝启动，进程退出）** —— 不静默、不降级。
  方向选择在 `:1636` 明写：「宁可 dashboard 挂，也不双实例下单」。
- **反向纪律**：`except Exception: return True` ⇒ 锁机制不可用时**放行**（`:1637-1638`，刻意的 fail-open）。
- **回归锁**：`tests/test_single_instance_lock.py`（4 条：另一进程持锁⇒必须 False · 持有者死⇒必须可拿 · 测试锁路径≠生产锁路径 · 无 msvcrt⇒放行）。⚠ **本次未自跑，见「未核清单」**。

### (b) `_spawn_daemon()` 自己的去重
**有。** `web_server.py:42-77`：`with _state_lock:` 内先查「已有活着的实例」⇒
`return True, "already-running"`（`:54-58`）；并带连续失败退避（`:59-61`，`#72`）。
docstring `:45` 逐字：「另一处创建点 = **可能存在第二个交易实例 = 重复下单**」。
`TradingDaemon()` 的其余创建点全部在**非 web_server 通路**：`trading_daemon.py:275`（docstring）、
`replay/driver.py:210`+`:582`、`scripts/verify_determinism.py:75`。
⚠ **`replay` 与 web_server/scheduler 无接线**：`grep -n "replay" src/web_server.py src/agent/scheduler.py → 无输出`。

### (c) 调度器「同一事件当天只跑一次」的持久化判据
**有，且是落盘的。**
- 状态文件：`src/agent/scheduler.py:32` `_STATE_FILE = r"<EXCLUDED_DATA_ROOT>\database\scheduler_state.json"`。
- 读侧：`_load_state()`（`:400`）在 `__init__`（`:389`）里调，`self._last_run = self._load_state()` ⇒ **跨重启/跨进程生效**。
- 判据：`:629`（启动补跑）与 `:679`（主循环）都是 `if self._last_run.get(event_name) == today_str: continue`。
- **派发前就标记**（`:697-708`，`:707` 先写 `_last_run` 再 `_mark(running)`），注释逐字说明为何**故意**如此（重跑 = 重复下单，比漏跑更危险）。
- **写是原子的 + 跨进程锁**：`:474-479` 走 `atomic_state.write_state`（tmp+fsync+`os.replace`），`backlog #7(2026-09-25)` 加了跨进程旁路锁。
- ⚠ **已自报的残留**（`:470-472` 逐字）：「锁只让**写**不交错，⛔ 不阻止**丢失更新**（各持自己内存里的 `_last_run`，后写覆盖先写）。根治要『锁内重读 + 合并』，那是**语义改动**，⛔ 未获授权不动。」
- ⚠ **同进程双实例**：`:466-469` 提到本进程有两个 `TradingScheduler` 构造点（`web_server.py:3036` 与 `orchestrator.scheduler` 惰性属性）。
  **实测：`orchestrator.scheduler` 属性全仓无消费者** —— `grep -rn "\.scheduler\b" src/ scripts/ tools/`（排除 scheduler.py 自身）只命中属性定义与 import 行 ⇒ 那个实例**从未被创建/启动**。故同进程双 tick 当前不可达（属 `work-style-wired-but-never-seen` 形状）。
- **实测状态文件（11:5x 读）**：`_last_run.post_market = 2026-09-24`（今天尚未到 15:05）、`pre_market = 2026-09-25`、`_status.post_market = {"date":"2026-09-24","status":"ok","ts":"17:39:14",...}`。

---

## 5. 真能重复下单吗 —— 最后一道幂等闸

**不能。三层都能独立挡住。**

**(i) 全局只读闸**（`src/simulation/paper_broker.py:25-28`）：
```python
FAST_TRACK_READ_ONLY = True
FAST_TRACK_ACCOUNTS = {"main_paper", "portfolio_2"}
```
`:167-175` 在 `place_order` **入口**即 `return {"status": "SKIPPED", "reason": "READ_ONLY (研究轨)"}`。
注释 `:26` 逐字：「**故意不放 config**，要恢复快轨交易须改代码」。

**(ii) 全部下单调用点都经该闸** —— 跑 `scripts/audit_write_paths.py --no-save --no-diff`（只读干跑）：
```
结构判定(自动): 闸是否在 place_order 内且先于 execute_buy/sell
  PASS: def place_order@140 < 闸@167 < execute_buy@242 / execute_sell@206
② 调用图核对  [34 处]
  经闸    src/agent/orchestrator.py:1739 / :1494 / :1842   broker.place_order
  经闸    src/agent/trading_daemon.py:775/1803/1906/2034/2174/2721/2752/3100/3122  broker.place_order
  经闸    src/replay/driver.py:276/286/444/457            broker.place_order
  经闸    src/simulation/async_orders.py:380/384          broker.place_order
```
`broker.place_order` **18/18 全部标「经闸」**，无「绕过」。

**(iii) 绕过 PaperBroker 的 4 条直写路径各自带 READ_ONLY 闸**（这是关键——只看 `place_order` 会漏）：
| 直写方法 | 闸 |
|---|---|
| `_check_overnight_gap`（隔夜跳空止损，`trading_daemon.py:2664`） | `if FAST_TRACK_READ_ONLY and pf_name in FAST_TRACK_ACCOUNTS: continue` |
| `_check_t3_exit`（T+3 到期卖出，`:2794`） | 同上 `continue` |
| `_check_stop_loss_portfolio_sqlite`（死资金止损，`:2924`） | 同上 `return` |
| 猎豹 BUY 异步挂单（直写 `pending_orders`，`:1777`） | 同上 `continue` |

**(iv) 额外的一层**：`orchestrator._safe_reduction_already_done()`（`orchestrator.py:1351`）
—— SAFE-MODE 减仓按 **DB 判据** `SELECT 1 FROM sim_orders WHERE notes LIKE 'SAFE MODE Day%' AND date(placed_at)=date(?)`，
docstring 逐字：「用 DB（而非内存 global_state）判定，因为 global_state 在进程重启后归零」。
⇒ **即使重复进入 ACT，也只会减一次 20%**。

**(v) 实测：真的没有成交**
```
sim_orders  今天: 0   最近一单: 2026-09-14T09:31:05 (513310 SELL)
sim_trades  今天: 0   max(executed_at) = 2026-09-14T09:31:05
pending_orders 今天: 0  max(created_at) = 2026-09-13 ; status 分布 {cancelled:68, filled:81}（无 pending）
```
（末单 09-14 早于 `:1777/:2664/:2794/:2924` 四处「**09-15 补**」的闸，与只读闸时间线自洽。）

⚠ **关于 `FAST_TRACK_READ_ONLY=True` 会不会「天然挡掉」这条风险** —— 答案：**挡掉了「重复下单」，但挡不掉「重复流水线」**。
`docs/fix-plan-guardian.md:42` 逐字已判过：「**#76 对下单 latent**（两账户都在 `FAST_TRACK_READ_ONLY=True` 后），**对 post_market 是活的**（重复流水线）」。
⇒ **残留活风险 = 双份 post_market 流水线**（重复 LLM 调用/重复采集/写库争锁/成本翻倍），**不是**下单。
（`fix-plan-guardian.md:76` 那句「挡不住两个 web_server 各起一个**鳄鱼** daemon」**已过期**：`portfolio_2` 就在 `FAST_TRACK_ACCOUNTS` 里。）

---

## 6. 今天有没有活着的第二个实例

```
$ tasklist /FI "IMAGENAME eq python.exe" /FO CSV
"python.exe","42044","Console","1","130,096 K"
"python.exe","36024","Console","1","1,687,544 K"

$ powershell Get-CimInstance Win32_Process -Filter "ProcessId=42044" | fl
ProcessId       : 42044
ParentProcessId : 22728
CommandLine     : "C:\...\python.exe"  -m src.web_server

$ powershell Get-CimInstance Win32_Process -Filter "ProcessId=36024" | fl
ProcessId       : 36024  ParentProcessId : 37572
CommandLine     : ...python.exe -X utf8 -m pytest tests/ -q

$ powershell Get-CimInstance Win32_Process -Filter "ProcessId=22728" | fl
ProcessId   : 22728   Name : cmd.exe
CommandLine : "C:\Windows\System32\cmd.exe" /c C:/Users/<USER>\finagent\watchdog.bat __hidden__

$ netstat -ano | grep ":8888"   → 仅 1 个 LISTENING = PID 42044
```

**结论**：`web_server` **恰好 1 个**（PID 42044，父进程 = watchdog PID 22728，watchdog 仍在跑）。
PID 36024 是**正在跑的 `pytest tests/ -q`**（不是 web_server、不监听 8888）。
8888 上 **1 个 LISTENING**，无第二实例。

---

## 未核清单（⛔ 我没有把「判不了」写成结论）

| # | 项目 | 为何未核 | 我拿什么对过 / 谁做的 |
|---|---|---|---|
| U1 | `tests/test_single_instance_lock.py` **实跑是否全绿** | ⛔ 本分片被禁止启停进程，而该测试**必须 spawn 子进程** | 只能转述 `docs/backlog-master-20260917.md:162`（「合计 9 passed」）。**未自跑**。※ 另注：现场有一个 `pytest tests/ -q`（PID 36024）在跑，但我读不到它的结果 |
| U2 | 锁机制在**本机**是否真生效（不靠测试） | 同上（验证需第二进程试锁） | 仅有**间接**证据：`.web_server.lock` 被 cat 报 busy ⇒ 确有进程持强制锁区。**「锁真会拒绝第二个实例」= 未实测** |
| U3 | `_spawn_daemon()` 的 `_state_lock` 去重是否**真能**拒绝跨进程第二实例 | 它只是**进程内** `threading.RLock` ⇒ **结构上不能跨进程**；跨进程依赖的是 (a) 的锁。未做实验 | 读码（`:52`） |
| U4 | 双份 `post_market` 流水线若真发生，**代价多大**（重复 LLM 花费/写库冲突） | 未复现，也无历史实例 | 未量。⚠ 若要量化，需**人为造双实例**——本分片无此授权 |
| U5 | `D2` 的「幽灵」归因（是否同 `A77` 机制 = 读未同步的账本状态格生成） | 我只证「描述的是 09-19 修复前的代码」，**生成机制未取证** | 反证在旁：`docs/backlog-master-20260917.md:260`（A77）记的机制与之同形，但 `D2` 具体从哪一格生成，**未读** |
| U6 | `midday` 在 `_last_run` 里为 `None` 是否异常 | 与本次问题无关，未展开 | 只记现象 |

## 核验用到的命令（可复跑）

```bash
# 逐字读 :down 段
sed -n '48,53p' watchdog.bat
# 锁 + 闸序
sed -n '1769,1786p' src/web_server.py
sed -n '1618,1670p' src/web_server.py
# 全局只读闸
sed -n '25,28p;167,175p' src/simulation/paper_broker.py
# 全部下单调用点是否经闸（只读干跑，不落快照）
python -X utf8 scripts/audit_write_paths.py --no-save --no-diff
# 实况
netstat -ano | grep ":8888"
tasklist /FI "IMAGENAME eq python.exe" /FO CSV
```
