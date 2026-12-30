# VERIFY-TICK-NET —— 独立核验 `census-unbounded` 自报的「tick 线程上 2 处无界网络调用」

**核验分片** · 2026-09-25 · 工作目录 `C:/Users/<USER>\finagent`
⛔ 只读：未改任何仓库文件（只写本文件）· 无 git 写 · 未启停进程 · **未连任何数据库**

---

## §0 一句话判

**两处都成立：真的在 tick 线程上、真的没有「调用方侧截止」。** `census-unbounded` 的 §7.1 与 §7.2 两条**经我独立复核都站得住**。
但**它的证据链有一处选错了**：§4 把 `should_sell` 的「真网络路径」写成 `→ get_market_temperature → get_stock_daily`，
而那一条用的是 **`cache_enabled=True`**（可能命中缓存）——**真正无条件穿透的是 `get_relative_strength`**（`cache_enabled=False`），
它自己在 §3 ①-1 里写对了，§4 的表格里却换成了弱的那条。**结论不变，证据要换。**（详见 §4.1）

---

## §1 逐条命令与输出

### 1.1 `_bounded_fetch` 是什么

**定义**（符号名必需）：`TradingDaemon._bounded_fetch` —— `src/agent/trading_daemon.py:2220`
**签名**：`def _bounded_fetch(self, fn, label: str, deadline: float | None = None)`
**它给的截止**：默认取 `_QUOTE_DEADLINE_S`，**`trading_daemon.py:2209` = `15`（秒）**；准入上限 `_QUOTE_THREADS_MAX`（`:2218`）= `6`。

**docstring 逐字抄回**（`trading_daemon.py:2221-2239`）：

```
        """在 daemon 线程里跑 `fn()`，最多等 `deadline` 秒。**超时/异常/触顶都返回 `None`**。

        ## 为什么把它抽出来（而不是第四处再抄一遍）

        这个形状（**tick 线程上的同步无界网络调用**）在本文件已经出现**四次**：
          1. 核心股分钟采集（第一处，已修：搬后台线程）
          2. 批量行情抓取（第二处，已修：30s 超时 + 非阻塞 shutdown）
          3. `_get_current_price`（N13，已修）
          4. `chart_math` 取日线（`_execute_trading_cycle` 里 `signals[:3]` 逐个 `get_stock_daily`）
        **逐处复制同样的一段 = 准则 17 说的「半个修复」**：下一处出来时没人知道要去哪加。
        ⇒ 抽成一个复用件，**新调用点只要包一层**，且**共用同一份在册表与上限**。

        ⚠ **必须是"调用方侧的截止"**：`urlopen(timeout=15)` 在 Windows SSL read 卡死时**不生效**
          （本文件 08-25 事故注释），只有另起线程才真能封顶。
        ⚠ **用 daemon 线程而不是 `ThreadPoolExecutor`**：executor 的 worker **默认非 daemon**，
          Python 的 atexit 会 **join** 它们 ⇒ 卡死的 worker 会拖住解释器退出。
        ⚠ **先回收、再准入**（准则 13）：每次调用先把跑完的从在册表划掉；活着的计入上限
          —— 否则"超时就放弃"就是**只准入不回收**，源持续不可用时线程无界累积。
        """
```

**它是本仓对「无界网络调用」的标准修法吗？⇒ 是，而且是明写成不变量的。**
- `docs/fix-plan-n10-daemon-freeze.md:58`（本项目自述）：**「无论如何，tick 线程上做无界网络 I/O 这件事本身就是缺陷」**
- `_bounded_fetch` docstring 自己写「**新调用点只要包一层**」
- 记忆 `finagent-tick-path-unbounded-network.md`：判据三件之一就是 `TradingDaemon._bounded_fetch()`

**已用它修过哪几处**（`grep -rn "_bounded_fetch(" src/`，实测输出）：

```
src/agent/trading_daemon.py:1183:                            daily = self._bounded_fetch(
src/agent/trading_daemon.py:2220:    def _bounded_fetch(self, fn, label: str, deadline: float | None = None):
src/agent/trading_daemon.py:2295:            q = self._bounded_fetch(lambda: sc.get_stock_quotes([symbol]), f"quote-{symbol}")
```

⇒ **真正走它的只有 2 处**：`chart_math` 取日线（`:1183`）· `_get_current_price`（`:2295`）。
⚠ 与 docstring 里「已出现四次」不矛盾：另两处（核心股分钟采集 / 批量行情抓取）当年是**各自修的**（搬线程 / 30s 超时），
没有回填成 `_bounded_fetch`；第五处 `_apply_money_flow_filter` 用的是另一件工具（只读缓存，见 §1.5）。

### 1.2 通道 1 逐跳：`_tick` → `should_sell` → 真网络 I/O

| 跳 | 符号名（文件:行） | 依据 |
|---|---|---|
| 0 | `TradingDaemon._run`（`trading_daemon.py:410`） | **就是 tick 线程本体**：`:405` `threading.Thread(target=self._run, args=(gen,), daemon=True)` |
| 1 | `_run` → `self._tick()`（`:415`） | 循环体第一个语句 |
| 2 | `_tick`（def `:437`）→ `self._execute_trading_cycle(...)`（`:788` main_paper / `:792` portfolio_2） | **每 tick 两次** |
| 3 | `_execute_trading_cycle`（def `:814`）→ `for pos in portfolio.get_active_positions():`（`:1285`） | 逐仓位 |
| 4 | → `decider.should_sell(...)`（**`:1337`**） | 三岔 `if`（`:1304` 盈亏平衡恢复 / `:1326` 硬退出截止 / **`:1336` else**）的 **else** 分支 |
| 5 | `IntelligentSellDecider.should_sell`（`intelligent_sell.py:127`）→ `:142` `get_market_temperature()` · `:143` `get_model_confidence()` · **`:144` `get_relative_strength([symbol])`** | 三者在决策矩阵之前**无条件调用** |
| 6 | `get_relative_strength`（`intelligent_sell.py:107`）→ `SinaClient(cache_enabled=False, rate_limit_per_minute=300)`（**`:112`**） | |
| 7 | → `sc.get_index_quotes(["000001"])`（`:113`）**+** `sc.get_stock_quotes(symbols)`（`:116`） | |
| 8 | `SinaClient.get_index_quotes`（`sina_client.py:1024`）→ `_fetch_sina(batch)`（`:1060`）→ `_urlopen(req, timeout=15)`（`sina_client.py:754`） | **网络** |
| 9 | `SinaClient.get_stock_quotes`（`sina_client.py:988`）→ `first_success([sina, tencent, mootdx])`（`:1012`）→ 网络 | **网络**，链深 3 |

**⚠ 特别核：`cache_enabled=False` 是真的写在里面吗 —— 是，且读的是赋值上下文不是调用点。**
- `intelligent_sell.py:112`：`sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)`
- `SinaClient.__init__`（`sina_client.py:436-449`）：`self._cache_enabled = cache_enabled`（`:441`）；
  **`:449` `self._cache = get_cache() if cache_enabled else None`**
- ⇒ **`_cache_get()` 是否必然返回 None：是，必然。** `sina_client.py:476-486` 第一句就是
  `if not self._cache_enabled or self._cache is None: return None` ⇒ 双条件都为真，**在读取缓存之前就返回**。
- 落到调用点：`get_index_quotes` 的缓存检查在 `:1049-1051` ⇒ 必 miss；`get_stock_quotes` 在 `:1002-1004` ⇒ 必 miss。
**⇒ 两次都必然穿透到网络。**（`get_model_confidence` 不触网：`:88` `if not predictor.minute_ready: return None`，
分钟模型已下线；用普查自己的机器算的闭包也证实 `get_model_confidence` **不在** net 闭包里。）

### 1.3 通道 2 逐跳：`_check_all_stop_loss`

**入口是谁（整仓 grep，只有一处）**：

```
$ grep -rn "_check_all_stop_loss\|_check_stop_loss(" --include=*.py . | grep -v "\.pyc"
./hunter_today.py:51:# 7. Check _check_all_stop_loss triggered?      ← 注释
./src/agent/trading_daemon.py:812:        self._check_all_stop_loss()          ← **唯一调用者**
./src/agent/trading_daemon.py:2894:    def _check_all_stop_loss(self):      ← 定义
./src/agent/trading_daemon.py:3064:    def _check_stop_loss(self, portfolio_name: str = "main_paper"):
```

⇒ 入口 = `_tick`（`trading_daemon.py:812`，`_tick` def `:437`，同 §1.2 跳 0-2 的 tick 线程）。

**`:2905` 到底走不走网络 —— 走，且无调用方侧截止：**
- `:2904` `sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)` ⇒ 同 §1.2 的论证，**缓存必 miss**
- `:2905` `quotes = sc.get_stock_quotes(symbols)` ⇒ `sina_client.py:1012` `first_success([...])` ⇒ 网络
- 三个源各自的 timeout（实测 grep）：
  - sina：`_urlopen(req, timeout=15)`（`sina_client.py:754`；另两处 `:634`/`:1646` 同）
  - tencent：`urllib.request.urlopen(req, timeout=15)`（`tencent_client.py:82`）· 另两处 `timeout=10`（`:165`/`:231`）
  - mootdx：`Quotes.factory(market="std", bestip=False, timeout=8)`（`mootdx_client.py:34`）
  ⇒ **三个源都传了 timeout，但都不是「调用方侧截止」** —— 而本项目自己的规矩（`_bounded_fetch` docstring）写着
  `urlopen(timeout=15)` **在 Windows SSL read 卡死时不生效**（08-25 事故）。

**同文件的 `_get_current_price` 是怎么包的（修法模板，逐字抄回）** —— `trading_daemon.py:2292-2300`：

```python
        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=True, rate_limit_per_minute=300)
            q = self._bounded_fetch(lambda: sc.get_stock_quotes([symbol]), f"quote-{symbol}")
            if q is not None and len(q) > 0:
                return float(q.iloc[0]["price"])
        except Exception:
            pass
        return 0.0
```

⚠ 注意模板的两点：① `_get_current_price` 用的是 **`cache_enabled=True`**（！），通道 2 的 `:2904` 是 `False`；
② 超时返回 `None` ⇒ `if q is not None` 落到 `return 0.0`，而**调用点 `:1974` 本来就有 `if not price or price <= 0: continue`** ⇒ 超时=跳过，不引入新失败模式。

### 1.4 量级（⛔ 按代码结构算，不猜）

**通道 1 = 每仓位、每账户、每 tick。**
- 每次 `should_sell` 的无条件出网次数 **≥ 2**：`get_index_quotes(["000001"])` 1 次
  （`sina_client.py:1058` 按 `_MAX_SYMBOLS_PER_REQUEST` 分批，1 个指数 ⇒ 1 批 ⇒ 1 次）
  + `get_stock_quotes([symbol])` **1~3 次**（`first_success` 三源回退链，sina 成功=1，失败才往后走）。
- 每次 `should_sell` **还会新建 1 个 `IntelligentSellDecider`**（`:1302`，在 `for pos` 循环体内）⇒
  `_rate_limit()` 的 `_last_request_time` 是实例字段（`sina_client.py:448`），新实例恒为 `0.0`
  ⇒ **限流器实际不生效**（不会给 tick 加 0.2s 节流）。⚠ 这条是 census 报的，我核了机制，**成立**。
- `_execute_trading_cycle` **每 tick 调两次**（`:788` main_paper + `:792` portfolio_2）
  ⇒ 倍数 = **2 账户 × M 仓位**，`M` = 走到 `:1336` else 分支的活跃仓位数。
⇒ **每次 tick ≥ `2 × 2 × M` = `4M` 次出网。M 依赖持仓数。**

**通道 2 = 每 tick 1 次调用，但**不是**每仓位。**
- `:2900` `SELECT DISTINCT symbol FROM sim_positions WHERE total_qty>0` ⇒ **两个账户的全部持仓一次性取**，
  再 `:2905` **一次** `get_stock_quotes(symbols)` 批量取价 ⇒ 出网次数 = `ceil(N/50)`
  （`_MAX_SYMBOLS_PER_REQUEST = 50`，`sina_client.py:310`；`:970` 分批循环）× 链深（≤3）。
  ⇒ 常态 N ≤ 50 时 = **1 次 sina 请求 / tick**。
- **⚠ 但「次数有界」≠「有时限」**：这 1 次请求**没有调用方侧截止**，单次可挂 21 分钟（08-25 实测形态）
  ⇒ 按项目自己的不变量（`fix-plan-n10:58`），**它就是这一类**。

**⛔ 未核：`M` 与 `N` 的绝对值。** 我**没连库**（`sim_positions` / `sim_portfolios`），
⇒ 只给倍数，不给绝对值。若 `sim_positions` 为空则 `:2902 if not rows: return` 早退（另见 §3）。

### 1.5 是否已经在修（⛔ 别把已修的报成新发现）

```
$ git log --oneline --grep="N13"
cc9c721 fix(N13-4): _apply_money_flow_filter 改读缓存 —— N10 漏掉的最后一处（用户授权）
af03197 test: tick 路径网络调用**登记簿** —— 候选集不得增长（默认拒绝）+ 无僵尸条目 + 判据自证
a7b30f4 refactor(N13): 抽成 _bounded_fetch —— 这个形状本文件已出现四次，不再各修各的
ae3c82e fix(N13): 截止只管"不卡 tick"，补上"漏出去的线程谁清"—— 我自己的修复复现了准则 13
375f1d5 fix(N13): _get_current_price 加硬截止 —— tick 线程上第三处无界网络调用（用户授权）
d2cb95a chore(audit): 刷新写面快照 …
ffe8fff docs: N13 上待裁页（一页纸入口）—— tick 线程第三处无界网络调用
39c82f2 docs: N13 —— tick 线程上第三次同步无界网络调用（_get_current_price），普查查出的第一个真缺陷

$ git log --oneline -S"_bounded_fetch"
0647591 docs(接手): 并进 16 个分片回交后的新增（§7）—— 含 3 条会改判决的
cc9c721 fix(N13-4): _apply_money_flow_filter 改读缓存 —— N10 漏掉的最后一处（用户授权）
af03197 test: tick 路径网络调用**登记簿** —— 候选集不得增长（默认拒绝）+ 无僵尸条目 + 判据自证
a7b30f4 refactor(N13): 抽成 _bounded_fetch —— 这个形状本文件已出现四次，不再各修各的
```

**结论：这些提交改的是 `_get_current_price` · `chart_math` 取日线 · `_apply_money_flow_filter`（改读缓存，
不是 `_bounded_fetch`）· 以及登记簿测试。`git log -S` 全量 4 条、`--grep N13` 全量 8 条里，
没有任何一条碰到 `should_sell` 或 `_check_all_stop_loss`。**
记忆 `finagent-tick-path-unbounded-network.md` 的「五处已修」表也**不含**这两处。
⇒ **不是「把已修的报成新发现」。**

### 1.6 登记簿守卫的实测状态（`pending-decisions` §7.2 的核心）

```
$ "C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -m pytest tests/test_tick_path_network_registry.py -q
....                                                                     [100%]
4 passed in 4.92s
```

**用登记簿自己的机器（`_tick_candidates()`）算候选集，实测：**

```
candidate set size = 20   PINNED size = 20
candidates in trading_daemon.py / intelligent_sell.py:
    trading_daemon.py :: _check_stop_loss_portfolio_sqlite
    trading_daemon.py :: _get_current_price
    trading_daemon.py :: _redeploy_cash
    trading_daemon.py :: _tick
    trading_daemon.py :: get_stock_daily
    trading_daemon.py :: send
    trading_daemon.py :: should_sell
    trading_daemon.py :: take_snapshot
    trading_daemon.py :: validate_buy_intent

_check_all_stop_loss in candidates?  False
get_stock_quotes    in candidates?  False
should_sell         in candidates?  True

PINNED entry for should_sell: [('trading_daemon.py', 'should_sell')]
PINNED entry for _check_all_stop_loss: []
```

**同时用普查自己的机器（`_build_net_closure`）算闭包，实测：**

```
net_funcs size: 426
  should_sell                      in_net_closure = True
  get_relative_strength            in_net_closure = True
  get_market_temperature           in_net_closure = True
  get_model_confidence             in_net_closure = False
  _check_all_stop_loss             in_net_closure = True
  get_stock_quotes                 in_net_closure = True
  get_index_quotes                 in_net_closure = True
  get_stock_daily                  in_net_closure = True
  _fetch_sina                      in_net_closure = True

intelligent_sell.py::should_sell direct callees = ['get', 'get_market_temperature', 'get_model_confidence', 'get_relative_strength']
  of which in net closure: ['get', 'get_market_temperature', 'get_relative_strength']
```

**⇒ 三件事同时成立，全部实测：**
1. `should_sell` **在**候选集里，且**在** PINNED 里，注释写着 `# FP: 体内无网络` —— **而它在 net 闭包里是 True**。
2. `--loops` 自己的输出就与那条注释矛盾（普查原始输出，第 100-101 行）：
   ```
   1  should_sell()
        src/agent/trading_daemon.py:1337  循环内调用 should_sell()（其函数体含网络出口）  in _execute_trading_cycle
   ```
   ⇒ **探测器说「其函数体含网络出口」，人写的注释说「体内无网络」。是两个直接冲突的断言，不是措辞差异。**
3. `_check_all_stop_loss` **不在**候选集里（`False`），叶子 `get_stock_quotes` 也**不在**（`False`）
   ⇒ **`:2905` 一次都没上榜** —— 因为 `_LoopWalk` 只报**词法上落在循环里**的调用，而它不在循环里。

**⇒ 守卫 4 passed 全绿，而它所针对的那一类缺陷在 tick 线程上是活的。** ✔ `pending-decisions` §7.2 成立。

**顺带核了它说 `validate_buy_intent` 那条 FP「原判成立」** —— 成立：
```
goal_ledger.py::validate_buy_intent callees = ['float','get','group','record','search','str']
in net closure: ['get','search']
```
`get` 是 `dict.get`（`signal.get("symbol")`）、`search` 是 `re.search(r"([+-]?\d+\.?\d*)%", reason)`
（`goal_ledger.py:80`）—— **两条都是裸名碰撞，真身 `record` 不在闭包里**。⇒ 这条 FP 判得对。

### 1.7 最小修法（⛔ 我未动手，只给到符号名）

**通道 2（照 `_get_current_price` 模板，一行级）**：把 `trading_daemon.py:2905`
`quotes = sc.get_stock_quotes(symbols)` 改成
`quotes = self._bounded_fetch(lambda: sc.get_stock_quotes(symbols), "stop-loss-quotes")`。
超时返回 `None` ⇒ 落到 `:2906 if quotes is None or len(quotes) == 0: return` ⇒ 本轮止损跳过
（= 已被容忍的「拿不到」状态，与 N13 同款；但 **⚠ 止损跳过是风控动作，改前要单独确认这个状态可接受**，
别照搬 `_get_current_price` 的「跳过候选」语义 —— 两者代价不同）。

**通道 1（⚠ 不要用 `_bounded_fetch` 包 `should_sell`）**：
`_bounded_fetch` 是**每次调用**设上限，而这里是 **`2×M` 次调用** —— 总账 `:4263` 已经踩过这个坑
（「200 × 15s = 50 分钟。**幸好量了才改**」）。正确工具是**把取数提出循环**：
在 `_execute_trading_cycle`（`trading_daemon.py:814`）里、`for pos`（`:1285`）**之前**，
一次性 `decider.get_relative_strength([所有持仓 symbol])`（它是批量接口，签名本就收 list），
再把结果 map 传进 `should_sell`（需给 `should_sell` 加一个 `rel_strength: dict | None` 形参，
缺省时回退到内部调用 ⇒ 不破坏其它调用点）。
⚠ 剩余的单次 `get_index_quotes` + `get_stock_quotes`（每 tick 各 1 次）**仍应包 `_bounded_fetch`** ——
两个动作是互补的，不是二选一（准则 17）。

---

## §2 四处核查

### ① 文件自身声明的规矩（⛔ 先读，且读在动手之前）

- `_check_all_stop_loss`（`trading_daemon.py:2895`）docstring **逐字**：
  `"""Check stop-loss on both portfolios — raw sqlite3, no SQLAlchemy."""`
  ⇒ **无「有意 / 限速 / 可接受」字样。**
- `should_sell`（`intelligent_sell.py:130-140`）docstring：模块三行说明 + `Args`/`Returns`，描述**决策矩阵**，
  ⇒ **未声明任何「接受无界 I/O」的意图。**
- `get_relative_strength`（`intelligent_sell.py:108-109`）docstring **逐字**：
  `"""Compare each stock's return vs index return.\nReturns {symbol: relative_strength_pct}."""` ⇒ 无。
- `_execute_trading_cycle`（`trading_daemon.py:816`）docstring **逐字**：
  `"""Execute one trading scan on a specific portfolio with risk-based sizing."""` ⇒ 无。
- `intelligent_sell.py:1-15` 模块 docstring：决策矩阵表 + 三维度说明 ⇒ 无。
- **反面对照**（有「有意」字样的例子）：`_bounded_fetch` 自己的 docstring 才是声明不变量与取舍的地方。
**⇒ 没有一处写着「设计如此」⇒ 不适用「有意/设计」豁免。**

### ② 设计文档

- **`docs/fix-plan-n10-daemon-freeze.md:58`**（判据来源）：
  「⚠ **判据**：无论如何，**tick 线程上做无界网络 I/O** 这件事本身就是缺陷；(a)/(b) 只影响修法的取舍。」
- **`docs/decisions-pending-20260922.md:27`**：`N13 ✅ 已修 2026-09-23` —— 修的是 `_get_current_price`，
  并已明确写下同一不变量；**未覆盖本次两处**。
- **`docs/backlog-master-20260917.md:4239`**（⭐ 错判出处，逐字）：
  `| **假阳性** | frequency_engine.query（SQLAlchemy 本地 ORM）· frequency_engine.search（re.search 正则）· **should_sell / validate_buy_intent（体内无网络）** · take_snapshot（本地 SQLite）· …`
  ⇒ **两个符号被合并成同一句「体内无网络」**，而 §1.6 证明二者入网方式**根本不同**。
- **`docs/backlog-master-20260917.md:4221-4225`**：N13 收口时已**如实标注**「静态判据是**形状判据**不是类别判据」，
  真正的类别守卫是 `scripts/unbounded_call_census.py --loops`（人读）—— 本次错判正是「人读」这一步出的。
- **`docs/pending-decisions-20260925.md:342-360`**：即被核对象本身（§7.1 / §7.2）。

### ③ 记忆库

`grep -rln "无界\|unbounded\|bounded_fetch\|tick.*网络" ~/.claude/projects/C--Users-<USER>/memory/` 命中 13 个文件，
**逐条判后只有 1 个是同一件事**：

- ⭐ **`finagent-tick-path-unbounded-network.md`**（`type: project`，2026-09-22 写）—— **同一主题**：
  - 机制：「`last_tick` 是在 `_tick` **内部**更新的 ⇒ tick 一卡，心跳即停 ⇒ 300s 后 watchdog 判 FROZEN 杀进程」
  - 表里列「**同一形状出现过四次**」+ `_apply_money_flow_filter` = **五次**，
    **⛔ 不含 `should_sell`、不含 `_check_all_stop_loss`** ⇒ **这两处是新的，不是已记录结论。**
  - 它自己已写明边界：「**不能据此说「tick 路径干净」**」「准确说法 = **「被它标出的 21 条都判过了」**」
    ⇒ 与本次核查结论一致，**不相矛盾**。
- 其余 12 个命中是**同词不同事**：`finagent-restart-window-unbounded`（post_market 时长无上界，与网络无关）·
  `work-style-alarm-inside-writer` · `finagent-open-freeze-root-fix`（N10 本体）· `MEMORY*.md.bak`（备份索引）等。

### ④ 引用

本文件所有引用一律 **`符号名（文件:行）`**，行号只作附注（行号在本仓已实测漂移过；`CLAUDE.md` 亦如此要求）。

---

## §3 未核清单（⛔ 不许当成已核）

1. **`M`（走到 `:1336` else 分支的活跃仓位数）与 `N`（`sim_positions` 去重 symbol 数）的绝对值未核** ——
   我没连库。⇒ 通道 1 只给倍数 `4M`，通道 2 只给 `ceil(N/50)`。「实盘中这两处是否真的在跑」未核。
2. **`_check_all_stop_loss` 的早退分支实际走不走**：`:2902 if not rows: return`（无持仓）·
   `:2906 if quotes is None or len(quotes) == 0: return`（取不到价）—— 若常态命中，暴露面远小于静态描述。
3. **`mootdx` 内部是否尊重 `timeout=8`**：我只读到 `mootdx_client.py:34` 传了 `timeout=8` 这个 kwarg，
   **第三方库内部是否真的用它封顶未核**（`mootdx` 走裸 socket，是本报告里唯一没读到出口的一环）。
   ⇒ census 把它列为未核项，**我部分收窄（有 timeout=8），但未完全证否**。
4. **`get_market_temperature` 的缓存命中率未在运行期量**：`cache_enabled=True`（`intelligent_sell.py:38`）
   走共享 `get_cache()`，命中与否决定它是第 2 条还是第 3 条出网。⇒ 通道 1 的「≥2 次」是**下界**。
5. **跑着的进程用的是不是这一份代码未核（准则 14「改了文件 ≠ 行为变了」）** —— 我没访问在跑进程，
   `web_server.watchdog` 之类的存活/版本状态我一律未查。**本报告全部是静态读码 + 静态工具实测。**
6. **`sina_client.py:634` / `:1646` 两处 `_urlopen(req, timeout=15)` 是否在本调用链上未逐条追**
   （我只追到 `:754` 这一条；另两条可能属于别的接口）。

---

## §4 我认为你（或 census 分片）判断错的地方

### 4.1 ⭐ census §4 表格里的「真网络路径」选错了那一环

它的表格写：`should_sell → get_market_temperature → get_stock_daily → urllib.request.urlopen`。
**但 `get_market_temperature` 用的是 `cache_enabled=True`（`intelligent_sell.py:38`）⇒ 可能命中缓存 ⇒ 不保证出网。**
而**无条件穿透的那条是 `get_relative_strength`**（`:112` `cache_enabled=False`）——
**census 自己在 §3 ①-1 的调用链里写对了这一条**，§4 的「最短路径」表格却换成了弱的那条。
两条都真实存在（我用普查自己的机器算过：`get_market_temperature` 与 `get_relative_strength` **都在** net 闭包里），
⇒ **这不是假断言，是选证失当**：拿一条「可能命中缓存」的路径去当「实锤真网络」，
**它的 §3 里那条「必然穿透」的实锤反而没进结论表**。
⚠ 这恰好是**记忆 `work-style-authority-source-bypassed` 的同族**：结论对，但**引的那把尺子不是最硬的那把**。
**建议：把 §4 表格的路径换成 `should_sell → get_relative_strength → SinaClient(cache_enabled=False) → get_index_quotes/get_stock_quotes`。**

### 4.2 `pending-decisions` §7.2 的「守卫会反过来挡住」机制写错了

原文：「这条 FP 进了 PINNED，而 PINNED 的作用是「新增一条就红」⇒ 将来有人正确报第 5 处，测试会红、
并且理由是「它是已知假阳性」⇒ 守卫会**反过来挡住正确的修复**」。

**实测机制不是这样**：PINNED 是**对候选叶子集合的默认拒绝白名单**（§1.6 实测 `candidate set = PINNED = 20`）。
`should_sell` **已经在候选集里且已被 PINNED 吸收** ⇒ 将来**根本不会红**（不是「红了并给出假阳性理由」——
守卫没有「报」这个通道，它只在**新叶子**出现时才红）。⇒ **实际危害是「静默放行 + 注释误导下一个读者」，
不是「反向拦截」。** 结论一样（守卫保护不了它），**机制不同** —— 而按准则 01，机制写错会导致修错地方
（去改「红了的理由」，而真正要改的是**判 FP 的流程**）。
⚠ 附注：真正被「挡住」的方向是另一条 —— `test_registry_has_no_stale_entries` 只判「条目还在不在候选集」，
**不判「判得对不对」**，所以错判条目会**永久驻留**（census §4 末句说对了这一点）。

### 4.3 「2 处」的口径要写清是哪个粒度

按**入口符号**数 = 2（`should_sell` · `_check_all_stop_loss`）✔；
按**出网站点**数 = 3（`get_index_quotes` + `get_stock_quotes`，二者同属 `get_relative_strength`；
外加 `get_market_temperature` 那个**可缓存**的）。§7.1 的「2 处」没错，但若不写明粒度，
接手人会把「≥2 次/仓位」与「2 处」对不上（我第一遍就对不上，回读了 §3 ①-1 才确认）。

### 4.4 一点补充（不是错，是缺）

`_check_all_stop_loss` 的**修法代价与通道 1 不同**：它超时后的语义是**整轮止损跳过**（风控动作），
而 `_get_current_price` 超时后只是「跳过一个再投资候选」。**照搬模板但没写这个差别**，
接手人容易直接套 `:2295` 那一行而没意识到风控代价。（census §8 给了修法方向，但没提这一点。）
