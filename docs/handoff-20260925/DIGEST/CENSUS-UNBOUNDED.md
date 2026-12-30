# CENSUS-UNBOUNDED —— 阻塞路径上的无界网络调用（补做普查）

日期：2026-09-25 · 只读分片 · ⛔ 未改任何仓库文件，未连生产库，无 git 写操作。

## 0. 一句话结论

**这个类没有查完。** 项目自己认定的「已修四处」之外，**tick 线程上还剩 2 处**；
其中 1 处**已被上一轮普查判成「假阳性」并 PINNED 进测试**
（`tests/test_tick_path_network_registry.py`，**当前 4 passed 全绿**）——
**我的实测推翻那条判定**，路径与证据见 §4。

---

## 1. 口径：抄项目自己用过的，不另发明

| 来源 | 项目自己写的话 |
|---|---|
| `trading_daemon.py` `_bounded_fetch` docstring | 不变量 =「**tick 线程不应被无界网络调用卡住**」 |
| 同上 | 「**必须是"调用方侧的截止"**」——因为 `urlopen(timeout=15)` 在 **Windows SSL read 卡死时不生效**（08-25 事故注释） |
| `scripts/unbounded_call_census.py` docstring | 判据是「**网络调用在不在循环里**」——循环把**单次的有界**变成**总量的无界**（N10 形状） |
| 同上 | ⚠「**没有 `timeout=` 不等于无界**」且「**枚举不了**项目自己的包装函数 / 动态派发 / 第三方库内部」⇒ **输出是下界** |

⇒ **本报告采用的口径 = 项目自己的不变量**：
**在 tick 线程上同步发出、且没有「调用方侧截止」（`_bounded_fetch`）的网络调用。**

⚠ 刻意**不**用「有没有 `timeout=`」当判据 —— 项目自己已经证明该判据漏掉 N10（它**传了** timeout）。

### 1b. 全局缓解（准则 20：隐患被默认值挡着）

这些**不是**这类缺陷，但会让「无 `timeout=`」看起来无害，必须先说明，否则会把下面几条误判：

- `baostock_client.py:27` `socket.setdefaulttimeout(30)`（模块级，import 即生效）
- `sina_client.py:84-103` `_install_requests_timeout()`：monkeypatch `HTTPAdapter.send`，
  调用方没给 timeout 时注入 `(8.0, 30.0)` —— **只覆盖 requests，不覆盖 urllib**
- `sina_client._urlopen(req, timeout=15)`：Sina 主路径**显式传了** 15s

⇒ 下面 ① 档两条**都走 urllib `urlopen`**，因此**绕开了 `HTTPAdapter` 那个 monkeypatch**；
而 `urlopen(timeout=15)` 正是项目自己记录「在 Windows SSL read 卡死时不生效」的那个手法。

---

## 2. 分档计数

| 档 | 数量 | 说明 |
|---|---|---|
| **① tick / 交易线程上** | **2** | 见 §3，**两条都实测读过调用链** |
| ② 调度 / 后台线程上 | 0 新增 | 调度线程按设计跑长 subprocess（`scheduler.py:644` 自注「qfq_daily ~2h 阻塞」）；`web_server` 侧候选已被上一轮 PINNED 为「调度线程 + 已 30s 超时」 |
| ③ 离线脚本（无所谓） | 6 | `scripts/` 下 akshare 调用，**全在 backfill/backtest 离线脚本**（如 `backfill_index_daily.py:38`、`backfill_market_cap.py`、`backtest_regime_override.py:34`、`futures_daily_fallback.py:70`）。已核 `futures_daily_fallback` **未被 `src/` 或任何 .py import**（只在 `src/data/universe.py:35` 一句注释里被提到）⇒ 确为离线 |

### 2b. 覆盖面的两个缺口（明说，别当成「查完了」）

1. **`scripts/` 上一轮普查从未扫过** —— `unbounded_call_census.py:491` 只 `(ROOT/"src").rglob`。
   我本轮补扫了（291 文件 / 30 命中），结论如上：全落 ③ 档。
   ⚠ 我补扫用的是**粗前缀匹配**，把 `ts.append` / `ts.min` / `ts.date` / `bs._cells` / `bs.parse`
   当成 tushare/baostock 误报了 9 条（真身是 pandas Series / 局部变量）。**这 9 条是我引入的噪声，已剔除。**
2. **登记簿的覆盖面是「循环里的网络调用」，不是「tick 线程上的网络调用」** —— 见 §5。

---

## 3. ①档清单（⚠ 按危险度排序）

### ①-1 `intelligent_sell.should_sell` —— 每仓位每 tick **2 次无缓存网络**

- **符号**：`src/agent/intelligent_sell.py:127` `should_sell()`
- **调用链（实测，读码）**：
  `_run`(tick 线程, `trading_daemon.py:410`) → `_tick`(`:415`)
  → `_execute_trading_cycle`(`:788/:792` 两账户) → **`for pos in portfolio.get_active_positions():`(`:1285`)**
  → **`decider.should_sell(...)`(`:1337`)**
  → `get_relative_strength([symbol])`(`intelligent_sell.py:107`)
  → `SinaClient(cache_enabled=False, rate_limit_per_minute=300)`(`:111`)
  → **`sc.get_index_quotes(["000001"])`(`:113`)** + **`sc.get_stock_quotes(symbols)`(`:116`)**
- **一句话后果**：**每个持仓、每个 tick** 发 **2 次无缓存网络请求**，每次还带
  `sina → tencent → mootdx` **三源回退链** ⇒ 单 tick 的网络次数 ≈ `2 × N持仓`（两账户各来一遍）。
  这与 N10 是**同一形状**（单次有界 × N = 总量无界），且**没有任何 `_bounded_fetch`**。
- **为什么"无缓存"是实锤不是推断**：`cache_enabled=False` ⇒ `self._cache = None`
  ⇒ `_cache_get()` 第一行 `if not self._cache_enabled or self._cache is None: return None`
  （`sina_client.py` `_cache_get`）⇒ **必然穿透到网络**。
  ⚠ 对比：同函数顶部的 `get_market_temperature()` 用的是 `cache_enabled=True`（走共享
  `get_cache()` SQLite 缓存），**所以那一条相对轻**——两者不可混为一谈。
- **是否实测过它无超时**：**是**（读码，且用机器算了闭包路径，见 §4）。
  它最终落到 `_urlopen(req, timeout=15)`（`sina_client.py:754`）/ `tencent urlopen(timeout=10)`。
  ⇒ 严格说**传了 timeout**，但**没有调用方侧截止**，而项目自己的规矩（§1）认定
  urlopen timeout 在 Windows SSL read 卡死时不生效 —— **这正是 `_bounded_fetch` 存在的理由**。
  ⇒ 按项目自己的不变量，**它是这一类**。
- ⚠ **附带缺陷（同处，顺手记）**：`decider = IntelligentSellDecider()` 建在**每仓位循环体内**
  （`:1302`，缩进 24 > 循环的 16），而 `_index_cache`(`:29`) **全文再无第二次引用**
  ⇒ 该缓存**声明了从未被用**。同时 `_rate_limit()` 的 `_last_request_time` 是**实例字段**，
  每次新建客户端都归零 ⇒ **限流器在多仓位场景下等于不生效**（`min_interval` 0.2s 永不触发）。
  这不是网络无界，但会让 `2×N` 次请求无节流地打向 sina，**提高 456 概率**。

### ①-2 `_check_all_stop_loss` —— 批量行情直调，**未包 `_bounded_fetch`**

- **符号**：`src/agent/trading_daemon.py:2894` `_check_all_stop_loss()`，**关键行 `:2905`**
  `quotes = sc.get_stock_quotes(symbols)`
- **调用链（实测）**：`_tick`(`:812`) → `_check_all_stop_loss` → **`:2905` 直调**
  （**同文件里 `_get_current_price` 已被 `_bounded_fetch` 包起来，这一条没有**）
- **一句话后果**：把所有持仓的行情抓取**放在 tick 线程上同步做**，无调用方侧截止。
  且 `_fetch_quotes_sina` 内**按 50 只一批循环**（`sina_client.py:970`）
  ⇒ 最坏 `ceil(N/50) × 15s`，再叠加三源回退链。
- **是否实测过它无超时**：**是**（读码）。落点是 `_urlopen(req, timeout=15)` / tencent `timeout=10`
  ⇒ 同 ①-1，**无调用方侧截止**。
- ⚠ **与 ①-1 的区别**：这条**不在任何循环里**，所以 **`--loops` 看不见它**（见 §5）。

---

## 4. ⭐ 本轮最重要发现：上一轮把 ①-1 判成了「假阳性」

`docs/backlog-master-20260917.md:4239`（上一轮普查 tick 子集判定表）：

> **假阳性** | … `should_sell` / `validate_buy_intent`（**体内无网络**）…

并且该判定已被**钉进测试** `tests/test_tick_path_network_registry.py`：

```python
("trading_daemon.py", "should_sell"),      # FP: 体内无网络
("trading_daemon.py", "validate_buy_intent"),  # FP: 体内无网络
```

**实测结果（用普查自己的机器算，未重新实现）：**

| 符号 | 到真实出口的最短路径 | 判定 |
|---|---|---|
| `validate_buy_intent` | `validate_buy_intent → search → _post` | **真 FP** —— `search` 是 `re.search` 正则，撞上某网络函数，**裸名碰撞** ✔ 原判成立 |
| `should_sell` | `should_sell → get_market_temperature → get_stock_daily` → `urllib.request.urlopen`（`tencent_client.py:82`） | ❌ **原判错**：**真网络路径，无碰撞** |

**错在哪（机制，不是措辞）**：
两个符号被**合并成同一句「体内无网络」**，但它们的入网方式**根本不同** ——
一个是裸名碰撞（该判 FP），一个是**真实跨模块路径**（不该判 FP）。
**「体内无网络」是对 `should_sell` 的直接函数体成立、对其传递闭包不成立** ——
而这正是 `_build_net_closure()` 当初被造出来要治的那个盲区（该函数 docstring 自己写着
「只看同模块或只看一层 ⇒ **0 命中**（实测）」）。**探测器当时是对的，是人把它的结论覆盖掉了。**

**⚠ 后果（准则 13/17 同族）**：这条 FP **进了 PINNED**，而 PINNED 的作用是「**新增一条就红**」。
⇒ **若将来有人正确地把 `should_sell` 报成第 5 处，测试会红、并且理由是「它是已知假阳性」**
⇒ 守卫会**反过来挡住正确的修复**。而 `test_registry_has_no_stale_entries` 只管
「条目是否还在候选集里」，**不管「条目判得对不对」** ⇒ **判错的条目会永久驻留**。

**当前状态（实测）**：`tests/test_tick_path_network_registry.py` **4 passed 全绿**
⇒ **守卫全绿，而它所针对的那一类缺陷在 tick 线程上是活的。**

---

## 5. 判据的覆盖面缺口（⚠ 这条比上面单条缺陷更结构性）

登记簿的候选集**只来自 `--loops`**（`test_tick_path_network_registry.py` 的
`_tick_candidates()` 用的是 `ucc._LoopWalk`）。`_LoopWalk` **只报词法上落在循环里的调用**。
⇒ **判据实际是「循环里的网络调用」，而不是「tick 线程上的网络调用」。**

**实测证明**：`_check_all_stop_loss` 里 `:2905` 那个**未包 `_bounded_fetch` 的网络调用，
`--loops` 看不见**。我用机器列了 trading_daemon.py 被 `_LoopWalk` 命中的 enclosing：
`_check_all_stop_loss` **确实出现了**，但命中的是 `:2912` 的 `_check_stop_loss_portfolio_sqlite`
（容器条目，被判「其内 send 有界」），**`:2905` 的 `sc.get_stock_quotes` 一次都没上榜** ——
因为它不在循环里。**容器被看见了，容器里的真源头没被看见。**

⇒ ①-2 属于「**判据结构性看不见**」，不是「判过判错了」。要覆盖它，得单独跑
`unbounded_call_census.py`（不带 `--loops`）那份 33 条 no-timeout 清单，
**而那份清单没有进任何测试、也没有人跑**（「接了线但从未被看见」同族）。

---

## 6. 「零命中」的复核通路（准则 07）

本轮出现**一次零命中**，我换了通路复核，**并且它翻案了**：

- **零命中**：我对 `trading_daemon.py` **单文件**做网络出口扫描 ⇒ **0 条**。
- **换的通路**：改成**全仓 `src/**/*.py` + 裸名传递闭包**（跨模块 + 传递），从 `_tick` 做可达性。
- **结果**：同一次扫描变成 **35 条可达出口**。
- **为什么单文件必然 0**：trading_daemon 自己**一条 `urlopen` 都没有** ——
  它的网络**全部**经项目包装函数（`sc.get_stock_quotes` / `sc.get_stock_daily`）发出。
  ⇒ **单文件零命中是「判据构造性失明」，不是「真的没有」**。
  ⇒ 这也解释了 §4：只看直接函数体（「体内」）必然看不到 `should_sell` 的网络。

---

## 7. 未核项（⛔ 不许当成已核）

1. **`N`（持仓数）未测**。我对「单 tick 2×N 次网络」只给了**倍数**，没给**绝对值** ——
   当时为避开盘中（11:4x）对生产库 `sim_positions` 的读锁，**我没连库**。要绝对值请另跑只读 SELECT。
2. **共享缓存命中率未在运行期实测**。`get_cache() → get_sqlite_cache(cache_dir)` 是**按目录取实例**，
   我**读了码**判断 `cache_enabled=True` 的那条（`get_market_temperature`）会命中跨仓位共享缓存，
   **但没在跑着的进程上量过命中率**。若该缓存在运行期并未共享，**①-1 会从 2 次/仓位涨到 3 次/仓位**。
3. **`mootdx_client` 的超时未读**。回退链第三源 `mootdx` 走裸 socket，我没读它。
   若它无界，①-1 / ①-2 的最坏值还要加。**这也是上一轮总账 `:4225` 自己标注的「未做」项。**
4. **`web_server` 深层调用链未追**。我只 grepped 到调度线程与 `_LoopWalk` 命中，
   没做从 scheduler 线程出发的可达性分析 ⇒ **②档的 0 是「未发现」，不是「已证否」**。
5. **`scripts/` 的粗匹配噪声**（§2b）已剔除，但**我没有用 `--loops` 那套机器重跑 scripts/ 一遍**，
   所以 ③ 档结论的置信度**低于** ① 档。
6. **`_check_all_stop_loss` 是否真在实盘触发**未核 —— 若 `sim_positions` 为空则 `:2900` 早退。
   我没读库。**这不影响「它无调用方侧截止」这个静态事实，但影响实际暴露面。**

---

## 8. 给接手人的最小动作（不是「去加 timeout」）

1. **先撤销那条错判**：`tests/test_tick_path_network_registry.py` 里
   `("trading_daemon.py", "should_sell")` 的注释「FP: 体内无网络」**是错的**。
   ⚠ 删它会让 `test_registry_has_no_stale_entries` 的行为改变 —— **要两个测试一起看**，
   别只删条目把测试改绿（准则 10：改绿前先问「测试错还是生产错」）—— **这次是注释/判定错了。**
2. **别把「体内无网络」当理由**：判 FP 必须判到**传递闭包**，
   且要**指名是哪条路径**（`validate_buy_intent → search → _post` 是碰撞；
   `should_sell → get_market_temperature → get_stock_daily` 是真路）。
   ⚠ 两个符号被同一条理由覆盖 = 这次错误的直接机制。
3. **`--loops` 不是「tick 线程」的判据**：要覆盖 ①-2，得用无 `--loops` 的 no-timeout 清单。
4. ①-1 的正确修法**不是**把 `_bounded_fetch` 套在 `should_sell` 外层 ——
   那是**每仓位**设上限，而这里是 **2×N 次调用**（N10 收口时**已经踩过这个坑**，
   见总账 `:4263`「200 × 15s = 50 分钟。**幸好量了才改**」）。
   ⇒ 正确工具是**只读缓存**（`get_cached` 那一族），或把 `get_relative_strength` 提出循环**每 tick 只算一次**。
