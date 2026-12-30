# VERIFY-PINNED-FP — 独立核验：那条 PINNED 到底是不是假阳性

核验人：独立核验分片（只读，未改任何被跟踪文件）
日期：2026-09-25
被核对象：`census-unbounded` 分片自报的 §7.2（`docs/pending-decisions-20260925.md:349-362` / `DIGEST/CENSUS-UNBOUNDED.md` §4）

---

## §0 一句话判

**那条 PINNED 是判错的假阳性 —— 分片追对了，但它对「后果」的机制说反了。**

拆成三句、三句都能独立站住：

1. **`should_sell` 是真网络路径**（不止一条），`docs/backlog-master-20260917.md:4239` 格2 把它与
   `validate_buy_intent` 合并成「体内无网络」判 FP —— **对 `should_sell` 是错的，对 `validate_buy_intent` 是对的**。
2. **PINNED 里那条 tuple 本身必须留着** —— 它是对候选集的正确枚举，删了才会红。**错的是它的注释**（`# FP: 体内无网络`）。
3. ⚠ **机制说反了**：分片写「将来有人正确报第 5 处 ⇒ 测试会红」。**实测不会红**（`got - PINNED == []`、
   `PINNED - got == []`，两向都空）。真实危害不是「红得挡住你」，而是 **静默全绿** ——
   守卫给了「这一类已覆盖」的**假保证**，而它对**注释对错**完全失明（这是它自己 docstring 声明的边界）。

---

## §1 逐条回答（命令 + 原始输出）

### 1. `docs/backlog-master-20260917.md:4239` 逐字写了什么

该行是一个 4 格表行。**用 `line.split('|')` 拆出来的原始格**（`格0` / `格3` 是首尾 `|` 产生的空串）：

| 格 | 内容 |
|---|---|
| 格0 | `''`（空，首 `|` 前） |
| **格1** | ` **假阳性** ` |
| **格2** | ` `frequency_engine.query`（**SQLAlchemy 本地 ORM**）· `frequency_engine.search`（**`re.search` 正则**）· `should_sell` / `validate_buy_intent`（体内无网络）· `take_snapshot`（本地 SQLite）· `_get_slippage_penalty`（本地配置）· `dual_portfolio.query` / `web_server.query`（SQLAlchemy）· `_tick`（外层循环自身）· 容器条目（`_redeploy_cash` / `_check_stop_loss_portfolio_sqlite`） ` |
| 格3 | `''`（空，尾 `|` 后） |

⇒ **被核的那句话在【格2】**，逐字是：**``should_sell` / `validate_buy_intent`（体内无网络）`**。
⚠ 注意它是**两个符号共用一格的同一句理由** —— 这正是错的来源（见 §1.3）。

复算命令：
```
python -c "import io;[print(j,repr(c)) for j,c in enumerate(io.open('docs/backlog-master-20260917.md',encoding='utf-8').readlines()[4238].rstrip().split('|'))]"
```
（⚠ 我第一遍用 `sed -n '4239p' | cat -A` 读过 —— 输出是 `M-xx` 转义，**不可读**，已弃用该通路。）

### 2. PINNED 的定义、作用，以及里面有没有 `should_sell`

**定义**（`tests/test_tick_path_network_registry.py:47`）：`PINNED = { ... }`，元素类型是
`set[tuple[str, str]]`。tuple 的语义**不是**「被调函数所在的文件」—— 见 `_tick_candidates()` 第 101 行：
```python
out.add((pathlib.Path(rel).name, h["call"].rsplit(".", 1)[-1]))
```
`rel` 是**被 `_LoopWalk` 遍历的那个文件**（即**调用点所在文件**），第二项是**被调叶子名**。
⇒ `("trading_daemon.py", "should_sell")` 的意思是「**trading_daemon.py 里有个循环调了个叫 `should_sell` 的东西**」，不是「`should_sell` 定义在 trading_daemon.py」。

**作用**（三条，都是「集合代数」，**都不判真假**）：
- `test_tick_path_network_candidates_do_not_grow`（:105）—— `assert not (got - PINNED)` ⇒ **新增一条就红**（默认拒绝白名单）。
- `test_registry_has_no_stale_entries`（:118）—— `assert not (PINNED - got)` ⇒ **条目消失了就必须删掉**。
- `test_the_check_itself_can_go_red`（:132）+ `test_detector_sees_a_real_loop_nested_network_call`（:145）—— 自证不恒真 + 端到端喂靶。

**文件头自己声明的边界**（`:17`，逐字）：
> `- 这里的候选**大多是假阳性**（普查按**裸函数名**做传递闭包 ⇒ `re.search`/SQLAlchemy `query``
> `  都会被吸进来）。**本文件不判真假，只判"有没有新的"**。`

**PINNED 里有没有 `should_sell`** ⇒ **有**，`tests/test_tick_path_network_registry.py:62`：
```python
("trading_daemon.py", "should_sell"),                   # FP: 体内无网络
```
同处 `:64` 是 `("trading_daemon.py", "validate_buy_intent"),  # FP: 体内无网络`。

实测在册（用测试自己的机器算）：
```
in got: True | in PINNED: True
growth diff as-is : []
stale  diff as-is : []
```

### 3. ⭐ 独立复算：`should_sell` → `urllib.request.urlopen` 的完整调用链

**结论：真路径，而且不止一条。逐跳都读了【定义处】+【import 处】，不是只看调用点字面。**

#### 链 A（分片报的那条）—— 真

| # | 符号（文件:行） | 证据（读的是定义处 / import 处） |
|---|---|---|
| 0 | `_execute_trading_cycle`（`trading_daemon.py:814`） | 循环 `for pos in portfolio.get_active_positions():`（**`trading_daemon.py:1285-1353`**） |
| 1 | `decider.should_sell(...)`（`trading_daemon.py:1337`） | `decider = IntelligentSellDecider()`（`:1302`）；`from src.agent.intelligent_sell import IntelligentSellDecider`（`:1301`）⇒ **按名 import** |
| 2 | `should_sell`（`intelligent_sell.py:127`） | `:142` `temperature = self.get_market_temperature()` —— `self` 是同一类 ⇒ **类内真调用** |
| 3 | `get_market_temperature`（`intelligent_sell.py:31`） | `:36` `from src.data.sources.sina_client import SinaClient`（**按名 import**）；`:38` `sc = SinaClient(cache_enabled=True)`；`:40` `idx = sc.get_stock_daily("000001", ...)` ⇒ **真属性调用** |
| 4 | `SinaClient.get_stock_daily`（`sina_client.py:1439`，类 `SinaClient` 起于 `:420`，4 空格缩进 ⇒ 是方法） | `:1467-1470` `from ...source_chain import first_success` + `from ...tencent_client import get_stock_daily as _tencent_daily`（**按名 import**）；`:1529-1535` `first_success([... ("tencent_daily", lambda: _tencent_daily(code, start_date, end_date)) ...])` |
| 5 | `get_stock_daily`（`tencent_client.py:57`） | `:82` `with urllib.request.urlopen(req, timeout=15) as resp:` ⇒ **真出口** |

#### 链 B / C（分片没在 §4 报，但同一函数里就在旁边）—— 真

| 链 | 逐跳 |
|---|---|
| **B** | `should_sell` `:144` `self.get_relative_strength([symbol])` → `get_relative_strength`（`intelligent_sell.py:107`）`:111` `SinaClient(cache_enabled=False, rate_limit_per_minute=300)`（`:110` 按名 import）→ `:116` `sc.get_stock_quotes(symbols)` → `SinaClient.get_stock_quotes`（`sina_client.py:988`）`:1011` `from ...tencent_client import get_stock_quotes as _tencent_quotes` → `tencent_client.get_stock_quotes`（`:198`）`:231` `urllib.request.urlopen(req, timeout=10)` ⇒ **出口** |
| **C** | 同 B 的 `get_relative_strength` `:113` `sc.get_index_quotes(["000001"])` → `SinaClient.get_index_quotes`（`sina_client.py:1024`）`:1056` `raw = self._fetch_sina(batch)` → `_fetch_sina`（`sina_client.py:735`）`:754` `with _urlopen(req, timeout=15) as resp:` → `_urlopen`（`:67`）`:70/:71` `_NO_PROXY_OPENER.open(...)`（opener 建于 `:64`）⇒ **出口** |

**机器复算**（用普查自己的机器，BFS 全路径）：
```
membership: {'should_sell': (in_net=True, is_DIRECT=False), 'get_market_temperature': (True, False),
 'get_relative_strength': (True, False), 'get_stock_daily': (True, True), 'get_stock_quotes': (True, True),
 'get_index_quotes': (True, False), '_fetch_sina': (True, True), '_urlopen': (True, True)}

ALL shortest paths should_sell -> egress:
    should_sell -> get_market_temperature -> get_stock_daily
    should_sell -> get_relative_strength -> get_stock_quotes
    should_sell -> get_relative_strength -> get_index_quotes -> _fetch_sina
    should_sell -> get_relative_strength -> get_index_quotes -> _cache_get -> load -> _fetch_akshare
```
⚠ **第 4 条是裸名碰撞，不是真路径**（这正是同一份闭包里混着的噪声，我核了）：
```
load          -> ['agent/grid_backtester.py', 'agent/sentiment_extreme_backtester.py',
                  'agent/valuation_timing_backtester.py', 'utils/calendar.py', 'utils/config_loader.py']
_fetch_akshare-> ['utils/calendar.py']
```
`load` 与 `_fetch_akshare` **都不在 `sina_client.py` 里定义** ⇒ 那条是纯裸名碰撞。
⇒ **前 3 条真、第 4 条假** —— 说明「闭包里有一条真路径」和「闭包每条都真」是两回事，
判断必须落到**定义处**（我逐跳读了，见上表）。

#### 对照组：`validate_buy_intent` 那条确实是裸名碰撞（**原判成立**）—— 真 FP

- `validate_buy_intent`（`goal_ledger.py:66`），函数体里唯一与网络沾边的是 `:81` `m = re.search(r"([+-]?\d+\.?\d*)%", reason)` ⇒ **`re.search`，正则，不是网络**。
- 它的闭包叶子集合（机器算）：`['float', 'group', 'record', 'search', 'str']`。
  - `record` **不在** net（`record in net = False`；`record` 的叶子是 `_init_table/commit/connect/execute/...`，**本地 SQLite**）。
  - `search` 在 net，但定义处只有 `iwencai_client.py` 与 `storage/repositories.py` 两个 `search`（`grep` 结果）⇒ 与 `re.search` **同名不同物**。
⇒ 链 `validate_buy_intent -> search -> _post -> DIRECT` 是**裸名碰撞**，`validate_buy_intent` 体内无网络。**原判对。**

#### ⚠ 对分片的一处实质修正（不是推翻，是收紧）

分片 §4 把「最短路径」选成链 A（经 `get_market_temperature`）。**链 A 在稳态下几乎不发网络**：
`get_market_temperature`（`intelligent_sell.py:38`）用的是 `SinaClient(cache_enabled=True)`
⇒ `self._cache = get_cache()`（`sina_client.py:449`），而 `get_cache()` 是**进程级单例**（`src/utils/cache.py:152` → `get_sqlite_cache(cache_dir)`）
⇒ `get_stock_daily("000001")` 命中缓存（`sina_client.py` 尾部 `_cache_set(cache_key, df, TTL_24H)`）⇒ **当天只需真正发一次**。

而**链 B/C 才是稳态的活跃源头**：`get_relative_strength`（`intelligent_sell.py:112`）用 `cache_enabled=False`
⇒ `self._cache = None` ⇒ `_cache_get()` 第一行 `if not self._cache_enabled or self._cache is None: return None`（`sina_client.py:485`）
⇒ **每次必穿透** ⇒ 每持仓每 tick **2 次真网络**（链 B + 链 C），与分片 §3 ①-1 的「2 次无缓存网络」**一致**。
⇒ 分片 §3 是对的；§4 选链 A 当代表**没说到点子上**（判 FP 错这件事仍然成立，因为链 B/C 也在闭包里）。

### 4. 这个测试现在几个 passed；它拦什么；报第 5 处会不会红

**4 passed**（实测）：
```
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -m pytest tests/test_tick_path_network_registry.py -v --no-header -p no:cacheprovider
tests/...::test_tick_path_network_candidates_do_not_grow PASSED
tests/...::test_registry_has_no_stale_entries PASSED
tests/...::test_the_check_itself_can_go_red PASSED
tests/...::test_detector_sees_a_real_loop_nested_network_call PASSED
============================== 4 passed in 4.67s ==============================
```
⚠ 注意：默认 `python` 是 **3.14**（`No module named pytest`）—— 必须用 CLAUDE.md 里那个 3.11。

**它拦的是「新增条目」，不是「判错的条目」。** 两个集合判据都只读 `PINNED` 的**元素集合**，
注释是 Python 注释 ⇒ **永远不进任何断言**。

**「如果我今天正确地报第 5 处，会不会红、红在哪一行」—— 分两种情况，实测结论不同：**

| 情形 | 结果 | 证据 |
|---|---|---|
| 第 5 处 = **`should_sell`**（已在 PINNED，注释写 FP） | **❌ 不会红，两向都空** | `growth diff as-is: []` / `stale diff as-is: []` ⇒ 4 passed 保持全绿，**没有任何测试为你的报告背书，也没有任何测试反驳你** |
| 第 5 处 = **一个全新的候选**（不在 PINNED） | ✅ 会红 | 红在 `tests/test_tick_path_network_registry.py:109` `assert not new`；这是**设计意图**（逼人看一眼） |
| （对照）若把那条 tuple **从 PINNED 删掉** | ✅ 会红 | 红在同一条 `:109`。实测：`growth diff if tuple REMOVED : [('trading_daemon.py', 'should_sell')]` |

⇒ **结论**：分片写的「测试会红、并且理由是『它是已知假阳性』」**与实测不符**。
真实危害是 **静默全绿 = 假保证**，不是「红得把你挡住」。
⭐ 而且**正确的处置动作（改注释、tuple 留着）不会红** —— 所以「守卫会反过来挡住正确的修复」这句**过度断言了**。
真正无解的是第三件事：**没有任何机制能发现注释写错了**（`stale` 只管「还在不在」，不管「判得对不对」—— 这句分片说对了）。

### 5. `_build_net_closure()`：在哪、当初治什么、有没有被调用

- **在哪**：`scripts/unbounded_call_census.py:257`。
- **当初治什么**（docstring 逐字，`:195-200` 挂在被取代的 `_module_net_funcs` 上）：
  > `⚠ 边界：只认同模块的 `def`。跨模块 / 动态派发 / 类方法继承一律看不到 ⇒ **是下界**。`
  > `⚠⚠ **这条边界挡掉过一个真实实例**（实测）：`trading_daemon._apply_money_flow_filter``
  > `  走 `from src.data.money_flow import get_money_flow_fetcher; mf.get_flow(symbol)``
  > `  —— **跨模块 + 属性调用**，本函数解析不了 ⇒ 最要紧的那条 0 命中。`
  > `  **⇒ 正式判据改用下面的 `_build_net_closure()`（全仓 + 传递闭包）。**`

  ⇒ 它治的**正是「只看直接函数体/只看同模块 ⇒ 0 命中」这个盲区**，
  **而 `should_sell` 被判「体内无网络」正是同一个盲区的复发**（探测器的结论被人的判词覆盖）。
- **有没有被调用** ⇒ **有**（不是死代码），4 处：
  - `scripts/unbounded_call_census.py:407`（合成自证）
  - `scripts/unbounded_call_census.py:460`（真实靶自证，喂 `_apply_money_flow_filter`）
  - `scripts/unbounded_call_census.py:510`（`main`，即 `--loops` 正式通路）
  - ⭐ **`tests/test_tick_path_network_registry.py:93`** —— 经 `_tick_candidates()`，**每次跑测试都在调它**

### 6. ⭐ 一句话判 + 最小修法

**判**：那条 PINNED 是**判错的假阳性**（分片追对了）；错在**注释与总账的判词**，不错在 tuple 本身。

**最小修法（按优先级，第 1 条是必须的）**：

1. **改判词、别动 tuple**（`docs/backlog-master-20260917.md:4239` 格2 + `tests/...:62` 注释）。
   把「`should_sell` / `validate_buy_intent`（体内无网络）」**拆成两条**：
   - `validate_buy_intent` ⇒ **FP（裸名碰撞：`re.search` 撞 `iwencai_client.search`）** —— 原判成立，保留。
   - `should_sell` ⇒ **真、未修**（体内无网络对直接函数体成立、对传递闭包不成立；
     稳态活跃源 = `get_relative_strength` 的 `cache_enabled=False` ⇒ 每持仓每 tick 2 次真网络）。
   PINNED 里那条 tuple 的注释从 `# FP: 体内无网络` 改成 `# **真**：未修（N14）`（与 `:57`/`:60` 两条真缺陷同格式）。
   ⇒ **tuple 留着 ⇒ 集合代数不变 ⇒ 4 条测试仍全绿**（注释不进断言；这是读码结论，见 §3 未核）。
2. **删掉「注释即判词」这个失明面**：PINNED 的值从「无值」改成**闭集标签**
   （`{"FP","REAL_FIXED","REAL_OPEN"}`），加一条 `test_pinned_tags_are_closed_set`。
   ⚠ 这**只能防打错字，不能防判错** —— 但它把「判词」从注释搬到数据结构里，
   下一个改的人**必须显式选一个标签**，不能再含糊写「体内无网络」把两个符号合并。
3. **把「怎么推翻一条判词」写进 docstring**（一行命令即可复现）：
   `python scripts/unbounded_call_census.py --loops` 看候选 → 对该叶子**读定义处**（不是调用点字面）。
   ⇒ 这正是本次核验用的通路，且**证明它一次就够**（我一次跑出 4 条路径，读 3 跳就分清了真/碰撞）。
4. ⛔ **不要**因为第 1 条就把它从 PINNED 删掉（会红在 `:109`，且那也不是处置）。

---

## §2 四处核查

### ① 文件自身声明的规矩（逐字抄回）

**`tests/test_tick_path_network_registry.py` 文件头/docstring（`:2-26`，逐字）**：
```
"""登记簿：**tick 路径上的网络调用候选不得增长**（默认拒绝）。

## 为什么有它（2026-09-23）

"tick 线程上的同步无界网络调用"这个形状在本仓已经出现**四次**（核心股采集 · 批量抓取 ·
`_get_current_price`(N13) · `chart_math` 取日线），**每次都是先出事再逐处修**。
普查工具 `scripts/unbounded_call_census.py --loops` 能列出来 —— **但它是手工跑的**
（「接了线但从未被看见」的同一族：工具存在 ≠ 有人会跑它）。

⇒ 本文件把当前候选集**钉住**：**新增一个就红**，逼人去看一眼是不是第五处 N13。
⇒ **判据是"集合不增长"**（默认拒绝），不是"已知的都是好的"。

## ⚠ 诚实边界（必读）

- 这里的候选**大多是假阳性**（普查按**裸函数名**做传递闭包 ⇒ `re.search`/SQLAlchemy `query`
  都会被吸进来）。**本文件不判真假，只判"有没有新的"**。
- **它的召回率未知**：闭包漏掉的（跨模块动态派发、第三方库内部循环）它看不见
  ⇒ **"没红"不等于"tick 路径干净"**。真正的类别守卫是**人读** `--loops` 的输出。
- 新增一条**假阳性**也会红 —— **这是有意的**（安全方向：红了有人看一眼，绿了没人看）。

## 判完之后做什么

逐条判 → 把结论写进 `docs/backlog-master-20260917.md`（真缺陷建 N 号；假阳性标 FP）
→ 更新下面的 `PINNED` 并写清每条为什么可以留在里面。
"""
```
⛔ **按这条 docstring，改口径**：本文件**明确声明「不判真假」**，
⇒ 所以**不能报「这个守卫坏了」**。它按自己的声明工作。
要被处置的是**另外两处**：① `docs/backlog-...:4239` 的判词错了；② PINNED 的**注释**（注释不是该文件声明的判据，但它在那里、且是错的、且被下游当判据读）。
⚠ 另注 `:20` 逐字：「**"没红"不等于"tick 路径干净"**」 —— **绿色本身不代表覆盖**，这一条它写对了。

**`docs/backlog-master-20260917.md` 那一节自己的规矩**：该节（`:4230` 起「### ✅ 普查 tick 子集：**一遍判完**」）**未声明「只增不改」**。
相反 `:4249-4250` 自己要求「**登记簿不得有僵尸条目：修好一处后要删掉**」，且 `:4247` 写着「（3 条，全过）」
—— ⚠ **该数已腐烂（现为 4 条）**，属已知的「文档里的数字会腐烂」族，**不是本次缺陷**。
该文件首部（`:1-40`）声明自己是**总账**、明说首节是**快照不是索引**、并已按 `A84①` 把 `docs/_digest/` 缺失改判为「**有意排除，不是缺陷**」。

### ② 设计文档

`grep -rn "tick_path_network\|net_closure\|PINNED" docs/*.md` 命中 2 个文件、共 5 行：
- `docs/backlog-master-20260917.md:4247 / :4249` —— 见上（登记簿的设立理由与两条判据）。
- `docs/pending-decisions-20260925.md:339 / :351 / :355 / :356` —— ⭐ **这是本轮被核对象的出处**。
  `:336-340` 明确自述：
  > `> 口径说明：本节全部是**队员报告**，我**没有**逐条复核。`
  > `> **设计文档已查 / 记忆库已查**：本节涉及的文件（`src/agent/intelligent_sell.py`、`
  > `> `trading_daemon.py`、`tests/test_tick_path_network_registry.py`）我**没有**逐段读；`
  > `> ⇒ 本节的缺陷类断言**一律按「待核线索」处理，⛔ 不按「已确认缺陷」处理**。`

  ⇒ **队长已自己标了「未核」** ⇒ 本次核验是把它转成「已核」，**不是**报「新发现」。
  ⛔ 因此 §0 的结论**必须**标成「**证实（对分片的复核）**」，**不许**写成「全貌出来了」/「我刚发现」。

### ③ 记忆库

`grep -rln "tick_path_network\|net_closure\|无界\|_bounded_fetch" ~/.claude/projects/C--Users-<USER>/memory/` 命中 4 个：
- ⭐ **`finagent-tick-path-unbounded-network.md`（type: project，modified 2026-09-22，2 天前）—— 已记录同一结论族**：
  - `:26-28` 已记「`_bounded_fetch()` = 截止 + 在册 + **上限**」；
    「`tests/test_tick_path_network_registry.py`（**4 条**：候选集不得增长 + 无僵尸条目 + 端到端喂真样本）」。
    ⚠ 该记忆写 **4 条**，与实测 **4 passed** 一致（总账 `:4247` 写 3 条 = 陈旧）。
  - `:30-32` 已记「闭包按裸名 ⇒ 假阳性多（`re.search`、SQLAlchemy `query`）且**召回率未知**。
    准确说法 = **「被它标出的 21 条都判过了」**」。
  - `:34-37` 已记「未修的残余：`money_flow.get_flow` 的冷却只对 `RemoteDisconnected` 置位…**单向守卫**（开源准则 18）」。
  - ⛔ **但该记忆未记 `should_sell` 被判 FP 这件事** ⇒ 本次结论**不是**「已记录的既有结论」，
    而是对 `finagent-tick-path-unbounded-network` 的**补充**（它的表里 4 处 + 1 处残余，**没有 `should_sell` 这一处**）。
- 另 3 个命中（`finagent-a7-guardian-landing-state.md` / `MEMORY-FULL-INDEX.md` / `MEMORY.md.bak-*`）是**索引或备份**，
  非独立结论；`MEMORY-FULL-INDEX.md` 是索引 ⇒ 按记忆规则不入结论。

### ④ 引用

本报告每条结论都给了**符号名（文件:行）**，行号只作附注。核心引用的符号名清单：
`_execute_trading_cycle` · `IntelligentSellDecider.should_sell` · `get_market_temperature` ·
`get_relative_strength` · `SinaClient.get_stock_daily` · `SinaClient.get_stock_quotes` ·
`SinaClient.get_index_quotes` · `SinaClient._fetch_sina` · `_urlopen` (`sina_client.py`) ·
`tencent_client.get_stock_daily` · `tencent_client.get_stock_quotes` · `first_success` (`source_chain.py`) ·
`validate_buy_intent` (`goal_ledger.py`) · `_build_net_closure` · `_module_net_funcs` · `_LoopWalk` ·
`_collect_defs` · `PINNED` · `_tick_candidates` · `get_cache` (`utils/cache.py`) · `SinaClient._cache_get`。

---

## §3 未核清单（⛔ 不许把「判不了」写成结论）

1. **「tuple 留着 ⇒ 4 条测试仍全绿」是读码结论，不是实跑** —— 理由：注释不进任何断言
   （`assert not (got - PINNED)` / `assert not (PINNED - got)` 只读集合元素）。
   ⚠ 我**没有**实跑「改注释后的测试」（只读约束：不改被跟踪文件）。
   ⇒ **建议**：改判词那一步落地后，立刻跑一次 `pytest tests/test_tick_path_network_registry.py` 复核（一条命令）。
2. **`should_sell` 的真实**网络量**未测**：持仓数 N 未连库；`get_index_quotes`/`get_stock_quotes`
   每次是否真的都到出口（`first_success` 的主源 `_fetch_quotes_sina` 若命中则 tencent 不跑）
   **未在跑着的进程上量**。⇒ 我只断言**静态可达性**，**不断言**实测请求数。
3. **`_fetch_sina` 的出口未在运行期确认**：`sina_client.py:754` `_urlopen` → `:70/:71` `_NO_PROXY_OPENER.open`
   是**读码**得到的，`_NO_PROXY_OPENER`（`:64`）是否在某些环境被替换**未查**。
4. **闭包深度 3 这个界未验证充分性**：`_build_net_closure(..., depth=3)`（`:257`）的 docstring 自己写
   「深度 3 是**任选的界**，不是推导出来的」。⇒ 我的「3 条真路径」是**下界**，**可能不止 3 条**。
5. **`money_flow.get_flow` 冷却的单向性**（记忆 `finagent-tick-path-unbounded-network.md:34-37`）**本轮未复核** ——
   它不在本次问题清单内，我**没有**读 `money_flow.py:110`。
6. **PINNED 其余 19 条注释是否也有判错**：**未逐条核**。本次只核了 `should_sell` / `validate_buy_intent` 两条
   （因为分片只报了这两条）。⇒ ⛔ **不许**据本报告说「PINNED 里只有这 1 条错」。
   ⚠ 已知可疑族：`take_snapshot` / `_get_slippage_penalty` 这类「本地 X」判词与 `should_sell` 的判词**同形**
   （都是「体内无网络/本地 ⇒ FP」的**直接函数体**理由），**同一盲区可能复发** —— 我**没量**。
7. **`docs/handoff-20260925/DIGEST/CENSUS-UNBOUNDED.md` 的其余断言未核**：我只核了 §4 + §3 ①-1；
   该文件 §4 之后（`:141` 起，含「单文件 0 命中 / 全仓 35」那条）**未读**。

---

## §4 我认为队长/分片判断错的地方

1. ⭐ **「守卫会反过来挡住正确的修复」（`pending-decisions-20260925.md:356` / `CENSUS-UNBOUNDED.md:134`）—— 过度断言。**
   实测：正确报 `should_sell` ⇒ **两向差集都空 ⇒ 不会红**。守卫**不挡**，它**沉默**。
   方向搞反了：危害是「**假保证（绿得让人以为这一类已覆盖）**」，不是「红得挡住你」。
   ⇒ 措辞应从「挡住」改成「**不背书**」/「**静默失明**」。
2. **「若将来有人正确地把 `should_sell` 报成第 5 处，测试会红、并且理由是『它是已知假阳性』」
   （`CENSUS-UNBOUNDED.md:134`）—— 后半句无出处**：测试的失败消息（`:110-115`）里
   **没有任何「已知假阳性」这句话**；它只会打印「出现了新的候选」。
   ⇒ 这句是把**人的措辞**安到了**测试的输出**上。
3. **选链 A 当「到真实出口的最短路径」是误导性代表**（`CENSUS-UNBOUNDED.md:124`）：
   链 A 经 `cache_enabled=True` ⇒ 进程级缓存 + `TTL_24H` ⇒ **稳态几乎不发网络**。
   活跃源头是链 B/C（`get_relative_strength` 的 `cache_enabled=False` ⇒ `:485` 恒返回 None ⇒ 必穿透）。
   ⇒ 分片 §3 ①-1 说得对（2 次无缓存），§4 却挑了**被缓存挡掉的那条**当证据。
   ⚠ 判 FP 错这件事**仍然成立**（链 B/C 也在闭包里），但**证据选错了**。
4. **分片 §4 把 `get_index_quotes` 漏在「最短路径」表里**：BFS 显示
   `should_sell → get_relative_strength → get_index_quotes → _fetch_sina` 是**独立第三条**，
   ⇒ 真实源是**3 条**（2 条活跃 + 1 条缓存缓解）。
5. **总账 `:4247` 的「（3 条，全过）」是陈旧数字**（实测 4 条，记忆 `:28` 也写 4 条）
   ⇒ 同族「文档里的数字会腐烂」。**非本次缺陷**，但既然读到就记一笔。
