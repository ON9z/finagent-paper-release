# PLAN-TICK-NET-FIX —— tick 线程 2 处无界取价的改单（v2 · 已被 `VERIFY-TICK-NET` 更正方向）

> 只读规划分片产出。**本文件不改任何代码、不连库、不启停进程。**
> 基线：`git HEAD = 9a9092522ae6fee6a6e6ca273c6c565176887d20`（工作树 `trading_daemon.py` /
> `intelligent_sell.py` **均未被修改** ⇒ HEAD 版就是「已知坏版本」）。
> ⚠ **v2 与 v1 的差别**：**通道 1 的方向被 `DIGEST/VERIFY-TICK-NET.md` 更正了** ——
> v1 写的「用 `_bounded_fetch` 包住 `should_sell`」**是错的**，v2 改为**把取数提出循环**（§2-b）。
> 通道 2 的方向不变（§2-a），但补了任务书要求的「风控可接受性」独立一节（§2-c）。
> 复核：`git status --short` 仅 `scripts/_patch_watchdog_72.py`、`tests/test_patch_watchdog_72_atomic.py`
> 两个**别的分片**的在飞文件 —— ⛔ 提交时只 stage 自己的路径。

---

## §0 一句话

**两处都该改，但工具不同**：
- **通道 2（风控止损取价）= 逐调用封顶** —— 一行级，超时落进**本来就有的空报价早退分支**；
- **通道 1（`should_sell` 相对强弱）= 把取数提出 `for pos` 循环** —— 因为它是 **2 账户 × M 仓位 × 2 次**
  的**每次调用**，逐调用设上限正是总账 `backlog-master-20260917.md:4268-4269` 逐字记的那个坑
  （「我原建议用 `_bounded_fetch` 包它 —— 但那是**每次调用**设上限，而这里是 **200 次调用**
  （200 × 15s = 50 分钟）。**幸好量了才改。**」）。
  ⇒ 通道 1 用**本仓已存在的批量接口** `get_relative_strength(list)` 提到循环外，**每组合每 tick 一次**；
  剩下的**那一次**取数**仍然包 `_bounded_fetch`** —— ⚠ **两者互补，不是二选一**（§2-b-3）。
- ⚠ **通道 1 若照 v1 那样包，危害不只是「总时间长」**：`_bounded_fetch` 的准入额度
  **6 个线程是全局共享的**（`_QUOTE_THREADS_MAX`，`trading_daemon.py:2218`；
  在册表 `self._quote_threads` `:2241-2242`）⇒ 2×M 次排队会把额度**吃光**，
  于是**风控通道（通道 2）的取价会被闸门直接拒绝**（`:2243-2245` 逐字「**本次不发起**、按拿不到处理」）
  ⇒ **风控被非风控路径挤出**。这才是「通道 1 不能用逐调用封顶」的**决定性理由**。

---

## §0-前置 两条必须先钉住的事实（任务书要求写进前置）

**P1 —— `_bounded_fetch` 全仓只有 2 个真调用点，我复刻的是哪一处。**
我自己 grep 的结论（`grep -rn "_bounded_fetch" --include=*.py .`）：**调用点只有 2 个** ——
| 调用点 | 符号 | 形状 |
|---|---|---|
| `trading_daemon.py:1183` | `_execute_trading_cycle` 的 chart_math 取日线 | 循环内，`lambda s=sym:` 默认参数绑定 |
| `trading_daemon.py:2295` | `_get_current_price` | **单次调用，`None` 并进调用方既有 guard** |
⇒ **本单通道 2 复刻的是 `:2295` 那一处**（单次批量取价 + 既有空值 guard），
**不是** `:1183` 那一处（循环内 + 晚绑定守卫）。
⚠ `_bounded_fetch` docstring（`trading_daemon.py:2226-2231`）自述「本文件已出现四次」——
**其中前两处当年各自修，用的是别的形状**（逐字：「1. 核心股分钟采集（已修：搬后台线程）」
「2. 批量行情抓取（已修：30s 超时 + 非阻塞 shutdown）」）⇒ **那两处没有 `_bounded_fetch` 调用点**，
所以「docstring 说四次」与「只有 2 个调用点」**不矛盾**，但报告里必须写清是哪一个，
否则接手人会去找不存在的第 3、4 个调用点。

**P2 —— 这不是把已修的报成新发现（未修证据）。**
- `git log --oneline --grep N13` = **8 条**（实测：`39c82f2` `ffe8fff` `d2cb95a` `375f1d5` `ae3c82e`
  `a7b30f4` `af03197` `cc9c721`）。
- `git log --oneline -S"_bounded_fetch"` = **6 条**（⚠ **订正任务书说的「4 条」**；实测 6：
  `9a90925` `dcb6f78` `0647591` `cc9c721` `af03197` `a7b30f4`）。
- 两组**没有任何一条**碰到本单的两个符号：`git log -S"get_relative_strength"` 只有 4 条，
  **全是 docs/基线快照**（`9a90925` `dcb6f78` `0647591` `4686b76`）；
  `git log -S"_check_all_stop_loss"` 同样只有 5 条 docs/基线（`dcb6f78` `0647591` `73ace98`
  `08f213e` `4686b76`）—— **无一条是修复**。
⇒ **这两处是新的，不是已记录结论** ✔（可直接引用本节）

---

## §1 `_bounded_fetch` 的用法（模板 = `_get_current_price:2294-2297`）

```python
            sc = SinaClient(cache_enabled=True, rate_limit_per_minute=300)
            q = self._bounded_fetch(lambda: sc.get_stock_quotes([symbol]), f"quote-{symbol}")
            if q is not None and len(q) > 0:
                return float(q.iloc[0]["price"])
```

| # | 规则 | 依据 |
|---|---|---|
| R1 | `label` = `f"<用途>-<key>"`，短、可 grep | `f"quote-{symbol}"`（`:2295`） |
| R2 | **循环变量必须默认参数绑定**（`lambda s=sym:`）—— 超时后线程仍在跑，闭包读的是**变量** | `:1184` 逐字 `lambda s=sym:`；`:2259-2262` 逐字「线程留后台，daemon」 |
| R3 | **`None` 要并进调用方本来就有的「拿不到」分支**，⛔ 不许新写分支 | `:2296` 判断式一字未改 |
| R4 | `_bounded_fetch` **吞异常**（`:2252-2253` `except Exception: pass`）⇒ `None` 同时代表**超时**与**异常**，调用方**分不出**（docstring 逐字「超时/异常/触顶都返回 `None`」） | |
| R5 | **准入额度是全局共享的**（`:2218` `_QUOTE_THREADS_MAX=6`；`:2241-2242` 合并所有 label）⇒ **调用次数多的路径必须改批量，不能靠加截止** | §0 的挤出论证 |

---

## §2 两处改单

### §2-a 通道 2：`TradingDaemon._check_all_stop_loss` 的批量取价

**符号**：`TradingDaemon._check_all_stop_loss`（`src/agent/trading_daemon.py:2894`），关键行 `:2905`

**当前代码逐字（`:2903-2906`）**
```python
            symbols = [r[0] for r in rows]
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            quotes = sc.get_stock_quotes(symbols)
            if quotes is None or len(quotes) == 0: return
```

**改成**
```diff
             symbols = [r[0] for r in rows]
             sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
-            quotes = sc.get_stock_quotes(symbols)
+            # 有界：本段在 tick 线程上，而 get_stock_quotes 无硬超时
+            # （本文件 :531 逐字「Sina 慢时曾卡 21 分钟, 08-25 事故」）。
+            # 形状复刻 _get_current_price:2295（单次批量取价 + 既有空值 guard）。
+            # 超时返回 None ⇒ 落进下一行**本来就有的**空报价分支（模板 R3）⇒ 不新增分支。
+            quotes = self._bounded_fetch(
+                lambda: sc.get_stock_quotes(symbols), "stop-loss-quotes")
             if quotes is None or len(quotes) == 0: return
```

**`None` 返回时的行为**：`None` ⇒ `:2906` 当场早退 ⇒ **本 tick 整轮止损/止盈/移动止盈跳过**
（`:2911-2912` 不执行），且 **`:2914` 的 `_check_t3_exit()` 也不执行**（它排在这个 `return` 之后）。
⚠ **这不是新行为**：今天 `len(quotes) == 0` 走的是**同一条早退**。
**会不会改变现有行为**：正常路径（取价按时返回）**完全不变** —— `_bounded_fetch` 原样透出
`fn()` 的返回值（`:2263` `return holder[0] if holder else None`），DataFrame 对象身份都不变，
`:2908-2910` 的 `iterrows()` 读取逐字不变。唯一差异在「下游无响应」时：**无限等待 → 15s 后跳过**。

### §2-c ⭐ 风控可接受性 —— **独立论证（任务书要求：不得照搬 `_get_current_price` 的语义）**

⚠ **两处的代价根本不同**，必须分开说：
| | `_get_current_price` 超时 | **通道 2 超时** |
|---|---|---|
| 后果 | **跳过一个再投资候选**（不下单） | **整轮止损被跳过** —— 这是**风控动作** |
| 方向 | 少做一笔**可能**的买入（不动已有仓位） | 少做一次**已经该做**的卖出（**已持仓暴露延续**） |
| 谁受影响 | 现金 | **在险资金** |

**结论：可接受，但理由是「替代方案严格更差」，不是「与 N13 同款」：**
1. 不加界时，下游挂 21 分钟（`:531` 逐字）⇒ `last_tick` 停滞 > 300s ⇒ **watchdog 杀进程重启**
   （`scripts/watchdog_probe.py:6` 逐字「last_tick 停滞 >300s」）⇒ **整个 daemon 停摆**：
   止损在**更长**的窗口全缺、且**所有**仓位无人管。
   ⇒ **「15s 内跳过一轮」严格优于「停摆 21 分钟」** ✔
2. ⚠ 但 **「静默少做一次止损」本身是要否掉的**（任务书原话）。⇒ **推荐的降级策略 = D0 + D2**：
   - **D0（本单做的）**：**不做价降级** —— `None` ⇒ 既有的空报价早退。**零新决策逻辑**。
     ⛔ 理由：把「用最近缓存价」搬进来（`:2144` 确有先例
     `price_map.get(pos.symbol, pos.current_price or pos.avg_cost or 0)`）会**同时改掉今天就在跑的
     `len(quotes)==0` 路径** —— 那是**另一次改口径**（旧价可能**漏**真跌、也可能**误**触发），
     必须单独立项、单独由用户点名。
   - **D2（本单建议一并做，加法式、不改决策）**：**让跳过可见，而不是静默**。
     ① 日志：`_bounded_fetch` 已经免费给了（`:2260-2261` 逐字
     「取数超时(15s) ⇒ 按拿不到处理: <label>」）—— **`label="stop-loss-quotes"` 会直接出现在那行**；
     ② 状态位：在早退前打一个显式标记（例如 `self._status["stop_loss_skipped_ts"] = time.time()`），
     供 `/api/liveness` / `_health_monitor` 观测。⇒ 风控降级**可被看见**，不是「静默少做一次」。
   - ⛔ **不推荐 D3（价降级）**：见 D0 的理由。若要，**单独立项**，且必须同时给「旧价有多旧」的判据
     （否则拿 3 天前的价做止损 = 用错误的价做风控）。

### §2-b 通道 1：把相对强弱取数**提出 `for pos` 循环**（⛔ **不要用 `_bounded_fetch` 包 `should_sell`**）

**符号**：`decider.should_sell(...)`（`src/agent/trading_daemon.py:1337`）；
被调方 `IntelligentSellDecider.should_sell`（`src/agent/intelligent_sell.py:127`）；
被提举的取数 `IntelligentSellDecider.get_relative_strength`（同 `:107`）

**为什么不能逐调用封顶（§0 的量的依据）**：`should_sell` 在 `for pos`（`:1285`）**循环体内**，
由 `_tick:788`/`:792` 两账户各调一次 ⇒ **2×M 次**；每次内部**≥2 次出网**
（`:113` `get_index_quotes` + `:116` `get_stock_quotes`，均 `cache_enabled=False` ⇒ 无条件穿透）
⇒ **总出网 4M 次/tick**。逐调用 15s ⇒ 见 §0 的两条理由（总账 `:4268-4269` 同款坑 + 全局额度挤出）。

#### §2-b-1 提举（`trading_daemon.py`，`for pos` 之前）
在 `:1283` 之后、`:1285` 之前插入（**惰性一次性** —— 谁先需要谁触发）：
```python
                dead_days = DEAD_MONEY_SMALL_DAYS if is_small else DEAD_MONEY_LARGE_DAYS

                # ── 智能卖出的取数**提举**：本轮每组合只出网一次（不再每仓位各出网）──
                # ⚠ 惰性一次性（谁先需要谁触发，之后全组合复用）⇒
                #   ① 「没有任何仓位走到 should_sell」时**一次都不出网**（与改前一致）；
                #   ② 出的那一次**仍包 _bounded_fetch** ⇒ 通道 1 的每个取数依然有界。
                # ⚠ 这是与「封顶」**互补**的动作，不是二选一（§2-b-3）。
                positions = portfolio.get_active_positions()
                decider = IntelligentSellDecider()
                _net_once: dict = {}

                def _rel_all() -> dict:
                    """全组合相对强弱，本轮只算一次。拿不到 ⇒ {}（= 该方法的既有失败语义，:125）。"""
                    if "rel" not in _net_once:
                        _net_once["rel"] = self._bounded_fetch(
                            lambda: decider.get_relative_strength(
                                [p.symbol for p in positions]), "rel-strength-all") or {}
                    return _net_once["rel"]

                def _temp_once() -> str:
                    """市场温度，本轮只算一次。拿不到 ⇒ "RANGING"（= 该方法既有失败默认，:76）。"""
                    if "temp" not in _net_once:
                        _net_once["temp"] = self._bounded_fetch(
                            lambda: decider.get_market_temperature(), "market-temp") or "RANGING"
                    return _net_once["temp"]

                for pos in positions:
```
⚠ 两处**必须跟着删**：`for pos in portfolio.get_active_positions():`（`:1285`）→ `for pos in positions:`；
`:1301-1302` 的 `from src.agent.intelligent_sell import IntelligentSellDecider` + `decider = IntelligentSellDecider()`
（**循环内每仓位新建一次 ⇒ 必须删，否则提举的 `decider` 被遮蔽**）。
⚠ 提举 `decider` **不改变行为**：它唯一的状态 `self._index_cache = {}`（`intelligent_sell.py:32`）**全码无消费者**。

#### §2-b-2 调用点（`trading_daemon.py:1336-1337`）
```diff
                         else:
-                            decision = decider.should_sell(pos.symbol, holding_days, pnl, portfolio_name, session=session)
+                            decision = decider.should_sell(
+                                pos.symbol, holding_days, pnl, portfolio_name,
+                                session=session,
+                                rel_strength=_rel_all().get(pos.symbol, 0),
+                                market_temp=_temp_once())
```
`.get(pos.symbol, 0)` **逐字保留**原 `intelligent_sell.py:144`
`self.get_relative_strength([symbol]).get(symbol, 0)` 的取值语义 ✔

#### §2-b-3 `should_sell` 加形参（`intelligent_sell.py:127-144`）—— **缺省时回退，不破坏其它调用点**
```diff
     def should_sell(self, symbol: str, holding_days: int, gain_pct: float,
                     portfolio_name: str = "main_paper",
-                    session: str = "normal_trading") -> dict:
+                    session: str = "normal_trading",
+                    rel_strength: Optional[dict] = None,
+                    market_temp: Optional[str] = None) -> dict:
         """Intelligent sell decision based on market + model + relative strength.
 
         Args:
             symbol: Stock code
             holding_days: Days held
             gain_pct: Current unrealized P&L percentage
             portfolio_name: Which portfolio
+            rel_strength: 预取的 {symbol: 相对强弱%}。None ⇒ **本方法自己出网**
+                （保持既有单点调用者的行为不变）。⚠ 批量调用方必须传预取值 ——
+                否则在 `for pos` 循环里每仓位出网一次（本仓已踩过同款坑）。
+            market_temp: 预取的市场温度。None ⇒ 自己取。
 
         Returns:
             {sell: bool, reason: str, urgency: str}
         """
         is_small = "main_paper" in portfolio_name
-        temperature = self.get_market_temperature()
+        temperature = self.get_market_temperature() if market_temp is None else market_temp
         confidence = self.get_model_confidence(symbol)
-        rel_strength = self.get_relative_strength([symbol]).get(symbol, 0)
+        if rel_strength is None:
+            rel_strength = self.get_relative_strength([symbol])
+        rel_strength = rel_strength.get(symbol, 0)
```
⚠ **`get_market_temperature` 也必须一起提举**（任务书只点了 `rel_strength`，但只提举它就漏了第三条出网路径）：
它**无 symbol 形参、对全组合恒定**（`:31-76` 只看指数 `000001`），而 `cache_enabled=True`（`:38`）
⇒ 平时缓存命中、**每天首次必然未命中 = 那一次无界** ⇒ 不提举就是**准则 17 的半个修复**。
⚠ ⛔ **不改 `get_model_confidence`**：`:88` `if not predictor.minute_ready: return None`
+ `:85-86` 注释逐字「分钟模型已下线…故此处恒 return None」⇒ **它不出网**，别顺手包。
⚠ `get_market_temperature` 另有一个调用者 `get_summary`（`:301`）—— **零调用者，不在 tick 路径**，不动。

#### §2-b-4 ⚠ **两者互补，不是二选一（必须写清，别让读者以为只做 §2-b-1）**
| 动作 | 解决什么 | 不解决什么 |
|---|---|---|
| §2-b-1 **提举** | **次数** 4M → **2**（每 tick 每组合） | 那 2 次**仍然无界** |
| §2-b-3 里的 **`_bounded_fetch` 包住提举后的那一次** | 那 2 次**每次封顶 15s** | 若只做它（不提举）⇒ 退化成 4M×15s（§0 的坑） |
⇒ **两个一起做才闭环**：提举把**次数**降到常数，封顶把**单次**封住。
**总效果**：通道 1 每 tick 阻塞上界 **≤2×15s = 30s**（每组合各 1 次），**而非 4M×15s**。

**`None` 语义**：拿不到 ⇒ `_rel_all()` 返回 `{}` ⇒ `.get(sym, 0)` ⇒ **`rel_strength = 0`** ——
这**正是** `intelligent_sell.py:125` `return {}` 的既有失败语义（异常时本方法就返回 `{}`）
⇒ **与今天的失败路径逐值一致** ✔ ⇒ **不引入新失败模式**。

---

## §3 连锁面（逐条读码，⛔ 无猜测）

### §3-1 通道 2 的**全部**调用者（任务书要求逐个列出）
**穷尽检索**（不限于 `*.py`，含文档/技能/缓存）：
```
grep -rn "_check_all_stop_loss" --include="*" . | grep -v "^./.git/"
```
结果分类：
| 位置 | 性质 |
|---|---|
| `src/agent/trading_daemon.py:812` `self._check_all_stop_loss()` | ✅ **唯一调用者** |
| `src/agent/trading_daemon.py:2894` `def _check_all_stop_loss` | 定义 |
| `src/agent/trading_daemon.py:3066` | **注释**（legacy docstring 提及） |
| `hunter_today.py:51` | **注释** |
| `src/agent/__pycache__/trading_daemon.cpython-31{1,4}.pyc` | 编译产物 |
| 其余 ~25 处 | 全在 `docs/`、`docs/**/*.bak-*`、`logs/tmp_*/`、`scripts/_evidence_*.txt` |
⇒ **唯一的运行时调用者是 `_tick:812`** ✔
**动态派发复核（准则 07 换通路）**：`grep -rn "getattr(.*daemon\|getattr(self, *[\"']_" --include=*.py src/`
按 `stop_loss`/`should_sell` 过滤 ⇒ **零命中** ⇒ 无 `getattr` 动态调用 ✔

**`None` 是否向上传播**：`_tick:812` **不接返回值**（`_check_all_stop_loss` 无 `return` 语句 ⇒ 恒返回 `None`）
⇒ **`None` 到不了调用者** ✔

### §3-2 通道 2 内部：`None` 到不到下游
`quotes` 的唯一消费者是 `:2908-2910`（立刻折成 `price_map` dict）；`:2911-2912` 只传 `price_map`
（`:2918` 签名收 `price_map: dict`）⇒ **`None` 到不了 `_check_stop_loss_portfolio_sqlite`** ✔
（`_check_stop_loss_portfolio_sqlite` 内部 `:2948` `_price_info = price_map.get(sym)` + `:2949` `if not _price_info: continue`
⇒ 即使传空 dict 也走「跳过该仓位」，不是异常 ⇒ **降级路径已存在**）

### §3-3 通道 1 的连锁面
- **`should_sell` 的调用者**：只有 `trading_daemon.py:1337`（`grep -rn "should_sell" --include=*.py .` 实测）
  ⇒ 加缺省形参**零破坏**，且只有一处要更新 ✔
- **`get_relative_strength` 的调用者**：只有 `intelligent_sell.py:144`（在 `should_sell` 内）
  ⇒ 提举后**该方法本身一行不改**（它已经是批量接口） ✔
- ⚠ **`_execute_trading_cycle` 的两处 `None` 出口**（`:1300 try` / `:1345 except`）：
  本单**不新增** `None`/异常出口 —— 提举后的取数用 `or {}` / `or "RANGING"` **就地兜底**，
  `should_sell` 仍**恒返回 dict** ⇒ `:1338` `decision["sell"]` **不会 TypeError** ✔
  （⚠ 对比 v1 的写法：v1 让 `_bounded_fetch` 返回 `None` 直落 `:1338` ⇒ `None["sell"]` **TypeError**
  ⇒ 被 `:1345` **静默**转成死资金兜底 —— v2 已消除这个风险）
- ⚠ **提举带来的两处真实行为差异（必须写明，别声称「逐字节不变」）**：
  1. **出网时刻提前**：报价由「第一个走到 else 分支的仓位那一刻」提前到「该仓位那一刻」（**惰性** ⇒
     其实**只在首次需要时才发**，与改前**同一时刻**）。⇒ **选惰性而非前置无条件，正是为了保住这一条** ✔
  2. **取数次数**：M×2 → 2（每组合）。⇒ **次数变了**，`should_sell` 收到的 `rel_strength` **值**
     由「每仓位各自一次网络」变成「全组合同一次快照」⇒ **同一 tick 内各仓位看到的相对强弱现在是同一份**。
     ⚠ 这是**有意的**（本来就不该同 tick 查 M 次）；但严格说**不是逐字节不变** —— 若市场在瞬间跳动，
     改后是自洽的一份快照，改前是 M 份不同快照。**这正是修正**，不是回归。

### §3-4 ⚠ 范围外同族（改这两处 ≠ 治好这一类）
| 位置 | 状态 | 为什么普查看不见 |
|---|---|---|
| `_force_liquidate_hunter` 取价 `:2132-2133` | ⛔ 未包；`_tick:614` 可达（14:50 门控） | **不在循环里** |
| `_check_overnight_gap` 取价 `:2647-2648` | ⛔ 未包；`_tick:627` 可达（每天一次 + 窗口门控） | **不在循环里** |
| `_check_t3_exit` 取价 `:2785-2786` | ⛔ 未包；被 `_check_all_stop_loss:2914` 调 | **不在循环里**（容器在册、源头不在册） |
| `_check_stop_loss`（legacy）取价 `:3077-3078` | ⛔ 未包 | **零调用者 = 死代码**，优先级最低 |
| `tests/test_tick_path_network_registry.py:57` 的注释 | ⚠ **须改** | `("trading_daemon.py","should_sell"), # FP: 体内无网络` —— **该判定是错的**（§6-③） |

---

## §4 `_bounded_fetch` 的 `None` 语义 —— **逐调用点列清**（任务书要求）

| # | 调用点 | 拿不到值时做什么 | 属于哪一类 | 会不会改变现有行为 |
|---|---|---|---|---|
| 1 | `_get_current_price`（`:2295`）**已存在** | `:2296` `if q is not None and len(q)>0` ⇒ 否则 `return 0.0` ⇒ `:1974` `if not price or price<=0: continue` | **跳过这个候选** | ✅ 不改（既有） |
| 2 | chart_math 取日线（`:1183`）**已存在** | `:1190` `if daily is not None and len(daily)>=20` ⇒ 否则跳过该 symbol 的形态信号 | **跳过该 symbol** | ✅ 不改（既有） |
| 3 | **通道 2 新增**：`stop-loss-quotes`（`:2905`） | `:2906` 既有 `if quotes is None or len(quotes)==0: return` | **跳过本 tick 整轮止损**（风控，见 §2-c） | ✅ 超时走**已有**分支；正常路径逐值不变 |
| 4 | **通道 1 新增**：`rel-strength-all`（提举处） | `or {}` ⇒ `.get(sym,0)` ⇒ `rel_strength=0` | **继续**（用中性值），与 `:125` `return {}` 既有语义逐值一致 | ✅ 失败语义不变；**成功路径次数 M→1**（§3-3-2） |
| 5 | **通道 1 新增**：`market-temp`（提举处） | `or "RANGING"` | **继续**（用该方法 `:76` 既有失败默认） | ✅ 同上 |
| — | `get_model_confidence`（`:143`） | ⛔ **不包**：不出网（`:88` + `:85-86` 注释） | — | ✅ |

⚠ **没有任何一处「用旧价」** —— 唯一有旧价先例的是 `_force_liquidate_hunter:2144`
（本单范围外，§3-4）。**通道 2 是否要引入旧价 = 用户未裁决**（§2-c 的 D0/D2/D3）。

---

## §5 测试方案（双向判据 + 已知坏喂靶）

### §5-1 喂靶怎么拿「已知坏版本」（⛔ 无 `sed -i` 生产文件）
两处在 HEAD 上**都还是坏的** ⇒ **HEAD 版本身即已知坏版本**：
```bash
git show HEAD:src/agent/trading_daemon.py > "$TMP/td_head.py"
git show HEAD:src/agent/intelligent_sell.py > "$TMP/is_head.py"
```
（实测可用：`git rev-parse --is-inside-work-tree` → `true`；HEAD = `9a9092522`。）
⚠ **提交后改用钉死的 commit**（`git show 9a9092522:...`），⛔ 别用 `HEAD`
—— 否则提交后它指向修好的版本，**喂靶会静默失效，且看起来仍在工作**（准则 13/18 同族）。

### §5-2 判据① 「下游卡死时必须在截止内返回」（机制）
复用 `tests/test_get_current_price_deadline.py:36` 的 `_hang`（`time.sleep(600)`）：
- **通道 2**：挂 `SinaClient.get_stock_quotes` → `_hang`；`d._QUOTE_DEADLINE_S = 1`；
  调 `d._check_all_stop_loss()`；**断言** `t < 3.0s` **且** `_check_stop_loss_portfolio_sqlite`
  **一次都没被调用**（计数桩）⇒ 证明是「跳过」不是「继续」。
- **通道 1**：挂 `SinaClient.get_stock_quotes` **与** `get_index_quotes`（`:113` 那条也要挂，
  否则只测到一半）**与** `get_stock_daily`（`:40` 那条）；断言 `should_sell` 调用点 15s 内返回，
  **未**产出 `source == "intelligent_sell"` 的信号。
- **双向夹逼（准则 5）+ 夹具自证（准则 10）**：同 `_hang` 喂给**未包**的调用
  （直接 `sc.get_stock_quotes(...)`，daemon 线程 + `Event.wait(0.5)`），
  **断言它 0.5s 内确实没返回** —— 逐字照抄 `:57-77 test_known_bad_baseline_actually_hangs`。
  ⛔ 没有这条，「上一个测试通过」可能只是因为**夹具根本没坏**。

### §5-3 ⭐ 判据①的**次数**部分（新增，针对通道 1 —— 只测「有界」测不出 v1 的错）
```python
# 断言：本 tick 内 get_relative_strength 只被调用 **1 次**（不是 M 次）
calls = []
monkeypatch.setattr(SinaClient, "get_stock_quotes", lambda *a, **k: (calls.append(a) or df))
# ...跑 _execute_trading_cycle（或直接调提举闭包）...
assert len(calls) == 1, f"提举失败：取了 {len(calls)} 次 ⇒ 又回到 4M 次/tick"
```
⚠ **这条是必须的**：它把「提举」这个动作**变成可判的** —— 只测「15s 内返回」，
v1 的错法（逐调用封顶）**也能通过**（准则 6：判据会不会恒真）。
⚠ **喂靶**：把 `calls` 计数改成对 HEAD 版的调用路径 ⇒ 应当得到 `len(calls) == M`（>1）⇒ 断言确实会红。

### §5-4 判据② 「正常路径行为不变」（验**值**，不验行数 —— 准则 12）
- **通道 2**：`get_stock_quotes` 返回固定 DataFrame（含 `code`/`price`/`prev_close`）；
  断言 ① 传入的 `symbols` 实参逐字等于改前；② 传给 `_check_stop_loss_portfolio_sqlite` 的
  `price_map` **逐键逐值相等**（含 `prev_close` —— `:2910` 注释逐字「存 (现价, 前收盘) 用于跌停校验」）。
- **通道 1**：断言 `should_sell` 收到的 `rel_strength` 与**直接调** `get_relative_strength([sym])[sym]`
  **值相等**；且 `decision` **逐键相等**（`sell`/`reason`/`urgency`，尤其 `reason` 字符串）。
- ⛔ **两个方向必须成对**：只测「超时⇒跳过」会被「干脆永远跳过」满足（准则 6 恒真）；
  只测「正常⇒不变」测不到超时。

### §5-5 静态判据（形状闸 —— **须扩到这两处**）
`tests/test_get_current_price_deadline.py:170 test_tick_path_sites_route_through_the_helper`
现为 2 条 `in src` 断言。**加**：`"quotes = self._bounded_fetch(" in src`（通道 2）、
`'"rel-strength-all"' in src` 与 `'"market-temp"' in src`（通道 1 提举）。
**拿 §5-1 的坏版本喂一遍证明会红**（贴出那次运行输出，准则 10）。
⚠ **它是形状判据不是类别判据**（该测试 docstring `:173-174` 自己承认）—— 防「有人改回裸调用」，
**不是**判定「tick 路径干净」。

---

## §6 四处核查结果

### ① 文件自身声明的规矩（**逐字抄**）
| 对象 | 逐字 | 判定 |
|---|---|---|
| `_check_all_stop_loss` docstring（`trading_daemon.py:2895`） | `"""Check stop-loss on both portfolios — raw sqlite3, no SQLAlchemy."""` | ⚠ **无「有意/限流/可接受」字样** ⇒ 不适用「设计如此」豁免；且**上方无独立注释块** |
| `get_relative_strength` docstring（`intelligent_sell.py:108-109`） | `"""Compare each stock's return vs index return.` / `Returns {symbol: relative_strength_pct}."""` | 无；但 `:125` `return {}` **自己声明了失败语义**（§4 第 4 行靠它） |
| `should_sell` docstring（`:130-140`） | 只列决策矩阵 + `Args`/`Returns` | **无任何时延/网络约束声明** |
| `get_market_temperature`（`:32-34`） | `"""P1: Use ADX trend strength instead of simple moving average.` / `ADX > 25 = strong trend…"""` | 无；`:76` `return "RANGING"` 是它的**既有失败默认**（§4 第 5 行靠它） |
| `_execute_trading_cycle`（`trading_daemon.py:816`） | `"""Execute one trading scan on a specific portfolio with risk-based sizing."""` | 无 |
| `intelligent_sell.py:1-12` 模块 docstring | 三维度 + 决策矩阵表 | 无 |
| **反面对照** | `_bounded_fetch` 自己的 docstring（`:2222-2247`）才是声明不变量与取舍的地方 | ⇒ **没有一处写着「设计如此」** |

### ② 设计文档（`grep -rn "_bounded_fetch\|无界\|tick 线程" docs/*.md`，已读）
- `docs/backlog-master-20260917.md:4215` —— 抽 `_bounded_fetch` 的收口决定（逐字：
  「⇒ 收口方式：不再第 4 次各修各的（准则 17「半个修复」），抽成 `_bounded_fetch()`」）
- 同 `:4221-4222` —— 静态判据 + **喂坏样本自证**的既有先例（逐字「我**喂了坏样本**…⇒ 断言确实会红 ✔」）
- 同 `:4236` —— 判定表：`_get_current_price`(N13) / `get_stock_daily`(第 4 处) **已修**
- ⭐ 同 **`:4268-4269`** —— **本单通道 1 方向的直接依据**（逐字：
  「**我上一条推荐是错的**：我原建议用 `_bounded_fetch` 包它 —— 但那是**每次调用**设上限，
  而这里是 **200 次调用**（200 × 15s = 50 分钟）。**幸好量了才改。**」
  ⇒ ⚠ **订正任务书引的 `:4263`**：那句在 `:4263` 说的是「N10 漏了这里」；
  **「200×15s 的坑」在 `:4268-4269`**。
- 同 `:4455` —— 本任务书的原始来源（`W8`），逐字含「⚠ 这两个文件都在交易路径上
  ⇒ 改它需用户点名那个动作，⛔ 我不自行改」⇒ **本单与之一致：只出改单**
- `docs/fix-plan-n10-daemon-freeze.md:58` —— 判据来源（逐字：「⚠ **判据**：无论如何，
  **tick 线程上做无界网络 I/O** 这件事本身就是缺陷；(a)/(b) 只影响修法的取舍。」
  ⇒ ⭐ **这条直接支持本单把两处都判为缺陷**，且「(a)/(b) 只影响修法的取舍」正是 §2-a/§2-b 用不同工具的依据）
- `docs/pending-decisions-20260925.md:344-345` —— 两处的独立记载
- `docs/decisions-pending-20260922.md:27` —— `N13 ✅ 已修`，**未覆盖本次两处**

### ③ 记忆库
`grep -rln "_bounded_fetch\|N13\|无界" ~/.claude/projects/C--Users-<USER>/memory/` 命中 4 个文件，
**其中 2 个是 `.bak`**（`MEMORY.md.bak-20260924-precompact`、`MEMORY.md.bak-layered-20260924`）
⇒ 有效记忆文件 **2 个**：
- ⭐ **`finagent-tick-path-unbounded-network.md`** —— 同主题。机制：「`last_tick` 是在 `_tick` **内部**更新的
  ⇒ tick 一卡，心跳即停 ⇒ 300s 后 watchdog 判 FROZEN 杀进程」；表里列「同一形状出现过四次」+
  `_apply_money_flow_filter` = 五次，**⛔ 不含 `should_sell`、不含 `_check_all_stop_loss`**
  ⇒ **这两处是新的** ✔（与 §0-前置 P2 的 git 证据独立吻合）
- `finagent-a7-guardian-landing-state.md` —— 含「无界」，A7 守护簇落地状态
- ⚠ 我另跑了 `ls memory/ | grep -iE "无界|bounded|N13|tick"` 做**名字索引兜底**
  （本仓记忆自己写着「约半数记忆不在索引里」+「进新域先 `ls` 出文件名」）
- `MEMORY-FULL-INDEX.md` / `MEMORY-INDEX-B.md` 也命中 —— 它们是**索引**不是记忆，不重复读

### ④ 引用（**符号名必需，行号只作附注**）
| 符号 | 位置（附注） |
|---|---|
| `TradingDaemon._bounded_fetch` | `src/agent/trading_daemon.py:2220`；docstring 自述「四次」 `:2226-2231` |
| `TradingDaemon._QUOTE_DEADLINE_S` | 同 `:2209`（`= 15`） |
| `TradingDaemon._QUOTE_THREADS_MAX` | 同 `:2218`（`= 6`）；准入/回收 `:2241-2245`；超时日志 `:2260-2261`；返回 `:2263` |
| `TradingDaemon._check_all_stop_loss` | 同 `:2894`；docstring `:2895`；裸取价 `:2905`；早退 `:2906`；`_check_t3_exit()` `:2914` |
| `TradingDaemon._check_stop_loss_portfolio_sqlite` | 同 `:2918`；`_price_info` 降级 `:2948-2949` |
| `TradingDaemon._tick` | 同 `:437`；`_force_liquidate_hunter()` `:614`；`_check_overnight_gap()` `:627`；`_check_all_stop_loss()` `:812` |
| `TradingDaemon._execute_trading_cycle` | 同 `:814`；docstring `:816`；`with PaperPortfolio` `:1278`；`for pos` `:1285`；`try` `:1300`；`decider=` `:1301-1302`；`should_sell` 调用 `:1337`；`decision["sell"]` `:1338`；`except Exception:` `:1345` |
| `TradingDaemon._get_current_price` | 同 `:2265`；已修调用 `:2295`（**本单复刻的模板**） |
| `TradingDaemon._force_liquidate_hunter` | 同 `:2113`；裸取价 `:2132-2133`；**旧价兜底先例** `:2144` |
| `TradingDaemon._check_overnight_gap` / `_check_t3_exit` / `_check_stop_loss`(legacy) | 同 `:2623` / `:2763` / `:3064`；裸取价 `:2647-2648` / `:2785-2786` / `:3077-3078` |
| `IntelligentSellDecider.should_sell` | `src/agent/intelligent_sell.py:127`；docstring `:130-140`；三条取数 `:142/:143/:144` |
| `IntelligentSellDecider.get_relative_strength` | 同 `:107`；docstring `:108-109`；`cache_enabled=False` `:112`；`get_index_quotes` `:113`；`get_stock_quotes` `:116`；`return {}` `:125` |
| `IntelligentSellDecider.get_market_temperature` | 同 `:31`；docstring `:32-34`；`cache_enabled=True` `:38`；`get_stock_daily` `:40`；失败默认 `return "RANGING"` `:76` |
| `IntelligentSellDecider.get_model_confidence` | 同 `:78`；**不出网**（`:88` + 注释 `:85-86`） |
| `should_sell` 里 `rel_strength` 的**两个**消费者 | 同 `:178`（Rule3 BEAR）· `:207`（**Rule5 any market**） |
| `IntelligentSellDecider.get_summary` | 同 `:301`（**零调用者**） |
| `IntelligentSellDecider.break_even_recovery` | 同 `:214`（**体内无网络**，实测 grep 零命中） |
| `_LoopWalk.visit_Call`（**结构性失明的机制**） | `scripts/unbounded_call_census.py:334`，判据 `:335` `if self.loop_depth > 0` |
| `_tick_candidates` / `PINNED` | `tests/test_tick_path_network_registry.py:91` / `:47`；`should_sell` 条目 `:57` |
| watchdog FROZEN 线 | `scripts/watchdog_probe.py:6`（逐字「last_tick 停滞 >300s」） |
| `SCAN_INTERVAL` / `SCAN_INTERVAL_ACTIVE` | `src/agent/trading_daemon.py:37` / `:38` |
| 持仓上限 | `src/agent/frequency_engine.py:68`/`:73`/`:78`（12/6/3） |

**⚠ 两处实测订正（我跑出来的）**
1. **`should_sell` 被钉成 `FP: 体内无网络`（`:57`），但普查机器自己判它有网** ——
   我用**普查自己的** `_build_net_closure()` 实测：`"should_sell" in net → True`；
   同批 `"validate_buy_intent"` 与 `"get_model_confidence"` 为 `False`
   ⇒ **机器判它有网，是人把机器的结论覆盖成「无网络」**。
   ⚠ **订正 v1 里我写的机制**：v1 说「将来有人正确报它会红、理由却是已知假阳性 ⇒ 守卫反过来挡修复」
   —— **这是错的**。`should_sell` **已经在候选集里且已被 `PINNED` 吸收**
   （实测 `candidate set = PINNED = 20`，`got - pinned` 为空）⇒ `got - PINNED` 永远不含它
   ⇒ **将来根本不会红**（守卫**没有「报」这个通道**，只在**新叶子**出现时才红）。
   ⇒ **实际危害 = 静默放行 + 注释误导下一个读者**，不是反向拦截。
   （与 `DIGEST/VERIFY-TICK-NET.md` §4.2 独立同结论 —— 它先发现，我复核后改为一致。）
2. **结构性失明的机制（我补的）**：`scripts/unbounded_call_census.py:334-335` 的 `visit_Call`
   判据是 `if self.loop_depth > 0` ⇒ **判据实为「循环里的网络调用」而非「tick 线程上的网络调用」**
   ⇒ **通道 2 的 `:2905` 整条不在候选集里**（它不在任何循环），
   而 `:2912` 容器**所在循环**被看见了 ⇒ **容器进了册，真源头没进册**。
3. ⚠ **「2 处」要写清粒度**：按**入口符号**数 = 2（`should_sell` · `_check_all_stop_loss`）；
   按**出网站点**数 = **3**（`get_index_quotes` + `get_stock_quotes` 同属 `get_relative_strength`；
   外加 `get_market_temperature` 那个**可缓存**的）。⚠ 不写清粒度会让接手人把「≥2 次/仓位」与
   「2 处」对不上（`VERIFY-TICK-NET` §4.3 提过同一问题）。

---

## §7 风险与未核（⛔ 不许当成已核）

### §7-1 频次（⚠ **算术 = 我算的**，不是实测；库没连）
- **通道 2**：`_tick:812` **无条件** ⇒ **每 tick 一次**；`SCAN_INTERVAL = 60`（`:37`）、
  活跃期 `SCAN_INTERVAL_ACTIVE = 45`（`:38`）⇒ 一天交易时段约 **240–320 次/天**
  （算术：4h÷60s=240，4h÷45s=320）。
- **通道 1**：**2 账户 × M 仓位 × 2 次出网/仓位 = 4M 次/tick**。
  `M` 未测（⛔ 我没连库）⇒ 只给倍数。上限可引 `frequency_engine.py:68-78` 的 `max_positions` = **12/6/3**
  ⇒ **4M ≤ 48 次/tick**。提举后降到 **2 次/tick/组合 = 4 次/tick**。
- ⚠ **阻塞上界（我算的，可复算）**：`_bounded_fetch` 的准入额度**全局共享**
  （`:2218`/`:2241-2242`）⇒ 无论挂几处，**整个 tick 最多 6 次「等满 15s」⇒ 总等待 ≤ 90s**。
  `90 < 300`（FROZEN）⇒ **冻结风险不回来** ✔；`90 > 60`（`SCAN_INTERVAL`）⇒ **会超 tick 节拍**
  （`:428`/`:433` 每 tick 后 `sleep` ⇒ 是**漂移**不是重入）。
  ⚠ **顺带订正**：`_QUOTE_DEADLINE_S` 注释 `:2211-2213` 的「最坏 3×15=45s < SCAN_INTERVAL ⇒ 不撑爆一个 tick」
  是**按单一调用点**算的，**多处叠加时整体不成立**（今天已如此，非这两处造成）。
  ⛔ 本单**不建议**动该常数（会连带改已修好的 2 个调用点行为）—— 只**如实记录**。

### §7-2 改了会不会让某些信号消失
- **通道 2 会**：超时 ⇒ 本 tick 少一次止损/止盈判定（含 T+3，§3-2）。
  ⚠ 替代方案更糟：不加界时下游挂 21 分钟 ⇒ watchdog 杀进程 ⇒ **停摆**，
  止损在**更长**窗口全缺。⇒ **「15s 内跳过一轮」严格优于「停摆 21 分钟」**（详见 §2-c）。
- **通道 1 会（但方向是修正）**：⚠ `rel_strength` 在 `should_sell` 里有 **两个**消费者（实测 grep）——
  ① `:178` Rule3 BEAR 的 `rel_strength < -2`；② ⭐ **`:207` Rule5「Relative strength check (**any market**)」
  的 `holding_days > 5 and rel_strength < -2`** ⇒ 超时 ⇒ `rel_strength=0` ⇒ **两条都不触发**
  ⇒ 少一次「跑输大盘→止损」。⚠ **只提 Rule3 会低估影响** —— Rule5 **不限市场状态**，触发面更广。
  ⚠ 但这**正是今天任何异常时的行为**（`:125 return {}` ⇒ 同一个 0），**不是新增**。
  ⇒ **反过来说：本单不改变这个失败语义，只是把「等 21 分钟」变成「15s 内走同一条」。**
- ⚠ **必须让用户看到的叠加风险**：源真的挂了时，**通道 1 与通道 2 会同 tick 同时降级**
  ⇒ 两条卖出路径**同时缺席** ⇒ **持仓在那段时间完全不设防**。
  这不是本单引入的（今天两处都无界，缺席**更久**），但**这是本改单的诚实边界**。
- **未核**：`_check_all_stop_loss` 是否**真在实盘触发** —— 若 `sim_positions` 空，
  `:2902 if not rows: return`（**在取价之前**）⇒ **暴露面为 0**（`VERIFY-TICK-NET` §3-2 同）。
  ⇒ **这不动摇「它无调用方侧截止」的静态事实，但影响优先级** —— 用户决定「先改哪个」时要看这条。

### §7-3 其它未核
1. **`M` 与 `N` 的绝对值未测**（未连库）⇒ 通道 1 只给 `4M`、通道 2 只给倍数。
2. **`get_market_temperature` 的缓存命中率未在运行期实测** —— 若 `get_cache()` 运行期未跨实例共享，
   通道 1 会从「≥2 次出网」涨到「≥3 次」；**提举后这条影响归零**（无论是否命中，每 tick 只调一次）。
3. **`mootdx_client` 的超时未读**（回退链第三源，裸 socket）⇒ 若它无界，最坏值还要加
   （`VERIFY-TICK-NET` §3-3 部分收窄：`:34` 传了 `timeout=8`，但第三方库内部是否真用它封顶未核）。
4. **跑着的进程用的是不是这一份代码未核**（准则 14「改了文件 ≠ 行为变了」）——
   本报告全是**静态读码 + 静态工具实测**，未访问在跑进程。
5. **`_QUOTE_DEADLINE_S = 15` 的来源未独立核**（注释说「算出来的」，我复核了 ①②③ 三条算术自洽：
   `15 ≪ 300` ✔、`3×15 < 60` ✔（按单点）、与 `urlopen(timeout=15)` 一致 ✔）。
