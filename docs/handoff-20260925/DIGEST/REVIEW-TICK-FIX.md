# REVIEW-TICK-FIX —— tick 两处取数的**独立对抗性复核**

> 复核对象 = 工作区未提交改动（`git status` 4 路径）：`src/agent/trading_daemon.py`(M) ·
> `src/agent/intelligent_sell.py`(M) · `tests/test_tick_path_network_registry.py`(M) ·
> `tests/test_tick_net_bounded.py`(??)。基线 `HEAD = 3084d70a`；改单意图 = `DIGEST/PLAN-TICK-NET-FIX.md` v2。
> ⛔ 只读：未改任何代码、未启停进程、未写 git；生产库仅以 `?mode=ro` 只读连接。
> 本次全部结论都附**命令 + 原始输出**；凡推测均标 `[推测]`。

---

## §0 一句话判

**不能按现状上线** —— 但**不是**因为改动的运行期语义被推翻（提举这件事本身站得住），而是三点：
① 新测试文件在**交付环境上 2/7 必红**，且红因与它要守的判据**无关** ⇒ 两条「已知坏版本喂靶」的自证
**从未加载过前缀版本**（F1，机械可修）；
② `market_temp` 的 `None` 兜底缺失 ⇒ 在**它要治的那个场景**（源挂死）通道 1 退化成 **M 次无界出网，
比不改还差**（F2，修法一行）；
③ 计划自己建议的 D2（让风控跳过**可见**）未实现，且新代码把 4 个非风控取数点**排在风控取数点之前**
⇒ 额度耗尽时**风控最先被拒**（F4）。
**修掉 F1 + F2 后可上线**；F3/F4/F5/F6 是注释与可观测性层面，不阻断但必须记账。

---

## §1 逐条回答（Q1-Q7）

### Q1 语义等价性 —— **不是逐值相同；是口径变化，方向为修正**

- **改前**：`intelligent_sell.get_relative_strength([symbol])` 每仓位一次 ⇒ 每次重取 `idx_chg`。
- **改后**：一次批量 ⇒ `idx_chg` **只取一次**（`intelligent_sell.py:113` 的 `get_index_quotes(["000001"])`）。
- ⇒ **这是一个可观测的口径变化**，两个独立漂移源：(a) `idx_chg` 单次 vs 逐仓位；(b) `stock_chg` 的取数**时刻**不同。
  同一 tick 内同组仓位现在看到**同一份快照**。循环体里没有 sleep ⇒ 正常情况漂移上界 = 几次请求的网络时延；源挂时漂移无界，但那时走超时 → 0。
- **惰性**（`_rel_map is None` / `_temp_taken`）⇒ 出网**时刻不提前**、**没仓位走到该分支时出网次数仍为 0** ✔（与改前一致）。
  后面的仓位用的是同一次取的值 —— **是行为变化**，但它把「同 tick 内 M 份互相矛盾的快照」换成一份自洽 ⇒ **修正**，不是回归。
- ⚠ 但**不许写「逐字节不变」**：`intelligent_sell.py` docstring 只在 `None` **分支**上声明逐字节一致，**那是对的**（表达式逐字相同）；对批量路径它没这样声明 —— 正确。计划 §3-3-2 已自认。
- **`rel_strength` / `temperature` 的全部消费者**（`grep -n "rel_strength\|temperature" src/agent/intelligent_sell.py`）：

  | 消费者 | 行 | 受影响的规则 |
  |---|---|---|
  | `temperature == "BULL"` | `:171` | Rule2 |
  | `temperature == "BEAR"` | `:187` | Rule3（内含 `rel_strength < -2` `:188`） |
  | `temperature == "RANGING"` | `:197` | Rule4 |
  | `temperature == "TRANSITION"` | `:207` | Rule4b |
  | `holding_days > 5 and rel_strength < -2` | `:217` | **Rule5（any market）** |
  | `f"持有观察(市场:{temperature})"` | `:222` | 默认文案（仅措辞） |

- 判定：口径变化**不影响任何规则的分支结构**，只影响边界命中的**时刻**。**可接受**。

### Q2 `should_sell` 体内还有别的网络 I/O 吗 —— **没有，只有 3 个候选**

逐条通读 `should_sell`（`intelligent_sell.py:127-222`，含所有 `return` 分支）：

| # | 行 | 取数点 | 出网？ | 依据 |
|---|---|---|---|---|
| 1 | `:149` | `get_market_temperature()` | **是** | `:38` `SinaClient(cache_enabled=True)` + `:40` `get_stock_daily`（可缓存 ⇒ 每天首次未命中那次无界） |
| 2 | `:150` | `get_model_confidence(symbol)` | **否** | `:88` `if not predictor.minute_ready: return None`；实测 `src/ml/predictor.py:31 MINUTE_MODEL_ENABLED=False`、`:48 self.minute_ready=False`，且脚本运行日志打印 `Minute model disabled` |
| 3 | `:151-154` | `get_relative_strength(...)` | **是** | `:112` `cache_enabled=False` ⇒ 无条件穿透（`_cache_get` 恒 None） |

⇒ **没有第 4 个**。另：`break_even_recovery`（`:224`）在**同一个 `for pos` 循环里、`should_sell` 之前**被调用，其体内网络引用 grep **零命中** ⇒ 计划「体内无网络」的说法成立 ✔

### Q3 `_bounded_fetch` 用法

**Q3-a 默认参数绑定能防晚绑定吗 —— 实测：能。**

```
③ 迟到线程【裸闭包】读到的 _syms3   = [['ZZZ']]  ← 晚绑定：读到被改后的 ZZZ
④ 迟到线程【默认参数】读到的        = [['AAA']]  ← 绑死：读到当时的 AAA
```
⇒ 手法正确。⚠ 但见 F6-5：**本处并不存在这个风险**（`_syms` 不是循环变量、只赋值一次）⇒ 默认参数是无害冗余。

**Q3-b 额度会被吃光吗 / 会不会饿死风控 —— 会，且风控排最后 ⇒ 最先死（F4）。**
`_QUOTE_THREADS_MAX=6` 全局共享，全部 5 个 `_bounded_fetch` 调用点共用一张在册表。`_tick` 内的**顺序**：

`_auto_prune_positions`（`_get_current_price`，≤3）→ `_execute_trading_cycle(main_paper)`（chart 取日线 ≤3 + rel 1 + temp 1）→ `_execute_trading_cycle(portfolio_2)`（同上 ≤5）→ **`_check_all_stop_loss`（1）**

实测（`_bounded_fetch` 真实现 + 7 个挂死调用）：
```
取数线程已积压 6/6 ⇒ **本次不发起**、按拿不到处理: stop-loss-quotes（源很可能持续不可用）
  stop-loss-quotes       -> None   在册=6
```
⇒ 唯一的风控取数点**被准入闸门拒绝**（不是超时），返回 `None` ⇒ 静默跳过整轮风控。
**在册表本身不单调累积** ✔（裁剪 + 上限，最终长度 6）—— 这一点改单的判断是对的。

**Q3-c 在册表裁剪逻辑（`trading_daemon.py:2260-2272`，逐字机制）**：
`live = [t for t in self._quote_threads if t.is_alive()]` → `self._quote_threads = live`（**每次调用先回收**）
→ `if len(live) >= MAX: return None`（**先回收、再准入**）。
⇒ 追加只在 `len(live) < 6` 时发生 ⇒ **上界 6，无累积** ✔ 判「谁清、什么时候清、上限挡住没有」：**每次调用清 / 上限挡住**。

### Q4 测试能不能真抓回归

**7 条逐条判决**（`tests/test_tick_net_bounded.py`）：

| # | 测试 | 守什么 | 什么输入下会红 | 判定 |
|---|---|---|---|---|
| 1 | `test_should_sell_uses_provided_map_and_does_not_fetch` | 给了就别取 | 实现改成「总是自己取」 | ✔ 真 |
| 2 | `test_should_sell_falls_back_when_not_provided` | 没给必须取 | 实现改成「恒回退不取」 | ✔ 真 |
| 3 | `test_should_sell_none_sentinel_distinguishes_empty_string` | 哨兵必须是 `None` | 实现改成 `if not market_temp:` | ✔ 真 |
| 4 | `test_stop_loss_returns_within_deadline_when_quote_hangs` | 挂死⇒截止内返回且不碰下游 | 去掉 `_bounded_fetch`（实测：改前版本 `elapsed≈1.2s`） | ✔ 真 |
| 5 | `test_stop_loss_reaches_downstream_on_happy_path` | 正常⇒**必须**走到两个下游 | 早退分支被误扩大到正常路径 | ✔ 真（`==2` / `==1` 也钉住了组合数，见下） |
| 6 | `test_prefix_should_sell_has_no_such_kwarg` | 自证：改前无该形参 | —— | ❌ **从未执行**（F1） |
| 7 | `test_prefix_stop_loss_blocks_past_the_deadline` | 自证：改前会越过截止 | —— | ❌ **从未执行**（F1） |

- **`_PREFIX_REV` 的 sha 真的存在吗 —— 存在，内容也取得到。**
```
git merge-base --is-ancestor 9a9092522ae6fee6a6e6ca273c6c565176887d20 HEAD   → rc=0
git show 9a9092522ae6fee6a6e6ca273c6c565176887d20:src/agent/trading_daemon.py → rc=0, 3553 行
git diff --stat 9a90925 HEAD -- src/agent/trading_daemon.py src/agent/intelligent_sell.py → 空
```
⇒ 该 sha 是 HEAD 的祖先，且这两个文件在它与 HEAD 之间**逐字节相同** ⇒ **它是合法的「改前版本」** ✔
（也就是说：**取得到**，是**测试的取法**坏掉了，见 F1。）

- **至少一条空满足？** —— **5 条可执行的，未发现严格空满足**（判据：每条都能答出「什么输入下为假」）。
  但有一个**近空满足**，我实测过：T2 的三条断言只判「快 + 不调下游」这个**行为**，不判**机制**。
  我造了个 `_bounded_fetch` **抛异常**（而非超时）的变异体，**三条断言全绿**：
```
started.wait(2.0)          = True
elapsed                    = 0.00s  (断言 < 3.0)
calls['stop_loss'] == 0 ?  = True
calls['t3'] == 0 ?         = True
=> 三条断言全绿？          = True
```
  原因：`_check_all_stop_loss` 的**外层 `except Exception` 把异常吞了**（日志 `Stop-loss batch check error`），
  而 `started` 只证明「取数被发起过」，不证明「走的是超时分支」。
  ⚠ **我不判它是缺陷**：该变异体行为上**仍满足 T2 的契约**，且「永久返回 None」会被配对的反向测试（#5）抓住。
  只记边界：**这组断言分不出「超时跳过」与「异常吞掉」。**

- **环境依赖**：**有，而且是致命的** —— #6/#7 依赖 `locale.getpreferredencoding()`（本机 = `cp936`），
  在 UTF-8 的 Linux 上会**通过** ⇒ 这两条自证**只在本机红**。另 #5 `import pandas` ⇒ 依赖 pandas 版本。

### Q5 登记簿判定 —— **站得住，但代价必须写明**

用**普查自己的**机器实测（`ucc._build_net_closure` + `ucc._LoopWalk`）：

```
utf-8   candidates = 21
utf-8-sig candidates = 21
DIFF sig minus utf8: []
   ('trading_daemon.py', 'get_relative_strength')   ← 在候选集里 ✔
```
- 候选集 = **21**，与 `PINNED` **双向空**（`got-PINNED` 与 `PINNED-got`）⇒ 那条 PINNED **不是虚占**，
  `test_registry_has_no_stale_entries` 也不会删它 ✔ **判定站得住**。
- `decider.get_market_temperature` 是 `ast.Attribute` **不是 `ast.Call`** ⇒ 普查**确实**看不见它 ✔ 注释说得对。
- **还有没有别的新候选我没看见** —— **没有**（21 条逐条列出，与 PINNED 一一对应）。
- ⚠ **代价**：新增的 PINNED 行**永久**给 `get_relative_strength` 开白名单，而登记簿自述**看不出有没有包
  `_bounded_fetch`** ⇒ 这个动作把守卫的生效面**消耗掉一格**（注释已自认，属设计如此，⛔ 不报缺陷，但记账）。
- ⚠ **附带发现**：普查对 **BOM 文件静默跳过** —— `src/` 有 **8 个带 BOM 的 `.py`**（全是 `__init__.py`），
  `ast.parse(read_text(encoding="utf-8"))` 抛 `SyntaxError` → 被 `except SyntaxError: continue` 吞掉。
  今天不影响结论（这些文件无 tick 候选），但它是「静默失败与正常不可区分」的**同族**。
  命令：`python -c "import pathlib as P; print([str(f) for f in P.Path('src').rglob('*.py') if f.read_bytes().startswith(b'\xef\xbb\xbf')])"` → 8 个。

### Q6 我改的注释有没有说错 —— **有 5 处**（详见 F6）

### Q7 连锁面

- **`should_sell` 的全部调用者**：`grep -rn "should_sell" --include="*" . | grep -v "^./.git/"`
  ⇒ 全仓（含非 `.py`）**唯一调用者 = `trading_daemon.py:1337`**；其余命中全是 `docs/` 散文（含 6 个 `.bak-*`）
  与 `.pytest_cache/v/cache/nodeids`。新形参**都有默认值** ⇒ **签名向后兼容** ✔
- **`IntelligentSellDecider` 真的无状态吗 —— 是。** `grep -n "self\." src/agent/intelligent_sell.py`：
```
29:        self._index_cache = {}        ← 唯一的属性写入
149/150/152/313: self.<method>(...)   ← 只是方法调用，不是状态
```
  且 `grep -rn "_index_cache" src/` ⇒ **只有 `:29` 这一次赋值 + `trading_daemon.py:1290` 一处注释**，
  **全仓零读取**。⇒ 「提到循环外不改变行为」**成立** ✔

---

## §2 发现的问题（按严重度）

### F1 🔴 BLOCKER —— 2/7 测试在交付环境必红，且红因与判据无关；两条自证**从未加载过前缀版本**

- **符号**：`_load_from_rev`（`tests/test_tick_net_bounded.py:187`），关键行 `:194`
  `subprocess.run(["git","show",...], capture_output=True, text=True, cwd=str(root))` —— **无 `encoding=`**。
- **复现**：
```bash
"<Python311>" -m pytest tests/test_tick_net_bounded.py -v
# → FAILED test_prefix_should_sell_has_no_such_kwarg
# → FAILED test_prefix_stop_loss_blocks_past_the_deadline
# → 2 failed, 5 passed
"<Python311>" -c "import subprocess,locale; print(locale.getpreferredencoding());
  r=subprocess.run(['git','show','9a9092522...:src/agent/intelligent_sell.py'],capture_output=True,text=True);
  print(r.returncode, r.stdout is None)"
# → cp936 / 0 / True
```
- **机制**（三层，逐层可复现）：
  1. `text=True` 不带 `encoding` ⇒ 用 locale（`cp936`）解码子进程 stdout；
  2. reader 线程 `UnicodeDecodeError: 'gbk' codec can't decode byte 0x94 in position 38`（源码含中文/emoji）；
  3. `returncode` 仍是 `0` ⇒ `assert r.returncode == 0, f"拿不到 {rev}:{path}"` **放行**；
     `r.stdout is None` ⇒ `p.write_text(None)` → `TypeError: data must be str, not NoneType`。
- **危害**：这是**假红**（失败信息指向 `pathlib.write_text`，与守卫毫无关系），而它的**实际效果**是
  「已知坏版本喂靶」这一步**从未执行** —— 正是准则 10 的「**没跑 ≠ 通过**」。
  ⚠ 二次危害：下一个人若为「修红」把它裹进 `try/except` 或删掉断言，它就变成**真空绿**。
- **修法**：`subprocess.run(..., text=True, encoding="utf-8")`。
- ⚠ **同族先例**：`scripts/unbounded_call_census.py:47` 已有 `sys.stdout.reconfigure(encoding="utf-8")`
  ⇒ 本仓**知道**这个坑，只是没推广到 `subprocess`。（我本次写复现脚本时**也踩了同一个坑**
  —— `print` emoji 到 cp936 stdout 直接 `UnicodeEncodeError`。）

### F2 🟠 HIGH —— `market_temp` 的 `None` 兜底缺失 ⇒ 超时路径退化成 **M 次无界出网，比改前更差**

- **符号**：`_execute_trading_cycle`（`src/agent/trading_daemon.py:1371-1377`）
  vs `IntelligentSellDecider.should_sell`（`src/agent/intelligent_sell.py:149`）。
- **代码链**：
```python
1371  if not _temp_taken:
1372      _temp_taken = True
1373      _temp_v = self._bounded_fetch(           # 超时/异常/触顶 ⇒ None
1374          decider.get_market_temperature, "market-temperature")
1377      rel_strength_map=_rel_map, market_temp=_temp_v)   # None 原样传出

intelligent_sell.py:149
      temperature = self.get_market_temperature() if market_temp is None else market_temp
```
- **不对称**：`_rel_map` 有 `or {}`（`:1368-1370`）⇒ 结果是**非 None 的 dict** ⇒ 不回退；
  `_temp_v` **没有** `or "RANGING"` ⇒ `None` 就是「没传」的哨兵 ⇒ **回退去取**。
- **复现**（从真文件**逐字抽取** `1359-1377`，用**真** `IntelligentSellDecider`，`_bounded_fetch` 返回 `None`）：
```
仓位 M                         = 5
_bounded_fetch 调用次数/label  = 2 ['rel-strength-batch', 'market-temperature']
get_relative_strength 调用次数 = 0   <- 受 `or {}` 保护，不回退重取
get_market_temperature 调用次数= 5   <- 无兜底 => 逐仓位 unbounded 重取
```
- **危害**：源持续不可用（**正是本改单要治的场景**）时，通道 1 每次 `_execute_trading_cycle` =
  **先烧 15s 有界尝试 + 再 M 次无界 `get_market_temperature`**。改前是 M 次无界、**没有那 15s**。
  ⇒ 在目标场景下 tick 阻塞**严格长于改前**，冻结风险**回退**（不是「不回来」）。
  每 tick 2 个账户 ⇒ 最坏 ≈ `2×(15s + M×无界)`。
- **偏离自己的规划**：`PLAN-TICK-NET-FIX.md` §2-b-1 写的是 `... or "RANGING"`，§4 表格第 5 行**同样**写 `or "RANGING"`。
  实现把它丢了 ⇒ **改单与自己的意图书不一致**。
- **修法（一行）**：`_temp_v = self._bounded_fetch(decider.get_market_temperature, "market-temperature") or "RANGING"`
  —— 语义与 `intelligent_sell.py:76` 的既有失败默认逐字一致（计划 §4 第 5 行已论证）。

### F3 🟠 MEDIUM —— 登记簿那条注释宣称的保护**不成立**，会误导下一轮复核

- **符号**：`tests/test_tick_path_network_registry.py:65-68`（PINNED 上方注释）逐字：
  「⚠ 同一改动还引入了 `decider.get_market_temperature`（**也已包 `_bounded_fetch`**）… 这是本登记簿的一条**已知盲区**，如实记下。」
- **问题**：**包是包了，但包不生效**（F2）—— `None` 被当哨兵穿过去，`should_sell` 逐仓位**无界重取**。
  注释把「有包裹」等同成「有保护」，只把它记为「普查看不见」，**漏掉了「实际上没兜住」**。
  下一个人读到这行会**跳过**这个点 ⇒ 与「守卫形状：默认拒绝」同族（对外永远沉默）。

### F4 🟠 MEDIUM —— 风控取数点在 `_tick` 里**排最后**，改动在它**前面**新增 4 个取数点 ⇒ 额度耗尽时**风控最先被拒**

- **符号**：`TradingDaemon._check_all_stop_loss`（`src/agent/trading_daemon.py:2955`）· `_tick`（同 `:812`）。
- **顺序实测**（`awk 'NR>=437 && NR<=820' … | grep -n "self\._[a-z_]*("`）：
  `:207 _auto_prune_positions` → `:352 _execute_trading_cycle(main_paper)` → `:356 (portfolio_2)` → `:376 _check_all_stop_loss`。
- **复现**：7 个挂死调用点按上序喂真 `_bounded_fetch` ⇒ 输出 `取数线程已积压 6/6 ⇒ **本次不发起**`，
  `stop-loss-quotes -> None`。⇒ 风控**被拒绝**（不是超时）⇒ 静默跳过整轮风控。
- **判定**：改单 §0 用「2×M 次排队会把额度吃光 ⇒ **风控通道被挤出**」论证「必须提举」——
  该论证**只对被否掉的替代方案成立**；相对**基线**，风控被拒的概率**升高**（新增 4 点全在它前面，0 点在它后面）。
- ⚠ **D2 未实现**：计划 §2-c 建议「让跳过可见」= `self._status["stop_loss_skipped_ts"]`。
  实测 `grep -rn "stop_loss_skipped\|skipped_ts\|stop_loss_skip" src/ scripts/` ⇒ **零命中**。
  今天风控降级仍**只有一行 `logger.warning`**（`:2269-2270`）⇒ 用户原话要否掉的「静默少做一次止损」仍在。

### F5 🟡 MEDIUM —— 两处改动在**当前生产数据上是惰性的**（0 仓位）⇒ 无收益

- **只读复核**（`sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro', uri=True)`）：
```
sim_positions total rows = 0
sim_portfolios = [(1, 'main_paper', 46651.96), (2, 'portfolio_2', 509954.59)]
exec_positions rows = 0
```
- ⇒ `_check_all_stop_loss` 在 `if not rows: return`（`:2902`）**早退于取价之前**；
  `for pos in positions:` **零次迭代**（`portfolio.py:279-284` 的 `get_active_positions` 与 `:283` 同表同谓词）。
- ⇒ **两处新 `_bounded_fetch` 当前一次都不会执行。**
- **对「能不能上线」的含义**：**不会回归现状，但也不产生任何收益** —— 价值是「有仓位时不再挂死 tick」的**预备**。
- ⚠ 计划 §7-3-1 把它列为「**未核**：`_check_all_stop_loss` 是否真在实盘触发」。**我核了：暴露面为 0。**
  ⇒ 这条应升为**已知事实**，它会直接改变优先级排序。

### F6 🟡 LOW —— 注释与代码不符（Q6 逐条）

| # | 位置（符号:行） | 逐字 | 问题 |
|---|---|---|---|
| 1 | `_execute_trading_cycle` `trading_daemon.py:1288` | 「⇒ 2 账户 × M 仓位 次出网/tick」 | **偏小 ≥2×**：`get_relative_strength` 自身是 **2** 次出网（`:113` index + `:116` stock），再加 `get_market_temperature` ⇒ 每仓位 ≥2 次。计划 §6 自己写的是 **4M**。**同一改单两处数字不一致** |
| 2 | 同上 `:1291` | 「⇒ 批量调用**不会静默丢股**（已核）」 | **超出「已核」范围**：分片（`sina_client.py:970-974`，`_MAX_SYMBOLS_PER_REQUEST=50`）**没有 per-batch try** —— 某片 `_fetch_sina` 返回空时该批 symbol **静默缺失**，`get_relative_strength` 无感 ⇒ `.get(sym,0)` ⇒ `rel_strength=0`。只核到「分片存在」，未核「不丢股」 |
| 3 | 同上 `:1356` | 「⛔ 用【即时列表推导】取符号，**不用 lambda**」 | **字面自相矛盾** —— 下一行 `:1369` 就是 `lambda`。原意（符号要**立即**算好，别放进 lambda 惰性算）是对的，措辞错 |
| 4 | 同上 `:1357` | 「只收集 `available_qty >= 100` 的（= 循环体真正会处理的那些）」 | **是超集**：走 `break_even_recovery`（`:1318`）/ `_hard_exit_deadlines`（`:1337`）分支的仓位**不会**调 `should_sell`，但**会**被收进 `_syms`。无害（批量），但「=」应改为「⊇」 |
| 5 | 同上 `:1366-1367` | 「超时后线程仍在跑，闭包若读外层变量会晚绑定到循环的下一个值」 | **本代码形态里不存在该风险**：`_syms` 不是循环变量（只在 `if _rel_map is None:` 内赋值一次）⇒ 默认参数是无害冗余。注释把「通用坑」写成了「本处的坑」 |

- 反面对照（**说对了的**，逐条核过）：`:1290` 「该类无实例状态（`__init__` 只声明 `_index_cache`，从不使用）」✔ ·
  `:1295-1296` 「`positions` 按值取出 ⇒ 可安全遍历两次」✔（`get_active_positions` 两分支都返回 list）·
  `:2950` 「超时返回 None ⇒ 落进下一行本来就有的空报价早退」✔ · `:2956` 「与今天『Sina 返回空表』同一条路径、零新失败模式」✔ ·
  `:2962` 「`_tick:812` 是唯一调用者」✔（实测行号正是 812）·
  `intelligent_sell.py:141-142` 「传 None ⇒ 回退 ⇒ 与改前逐字节一致」✔（表达式逐字相同）。

---

## §3 未核清单（⛔ 不许当成已核）

1. **有仓位时的 M（每账户仓位数的运行期真值）** —— 我拿到的是 **0**（当前空仓）。批次大小 ⇒ 是否跨越 50 的分片边界 ⇒
   「批量单元越大、原子失败面越广」这条**新**的关联失败模式的影响幅度，**未量**。
   `[推测]` 若受 `frequency_engine.py:68-78` 的 `max_positions`=12/6/3 约束，则批次 ≤12 ⇒ 单分片 ⇒ 影响可忽略。
2. **`_bounded_fetch` 的在册表并发安全**：`self._quote_threads = live` 是**读-改-写**（`:2261-2262`）。
   若 tick 线程与 web_server 调度线程**并发**调用，会**丢更新**（表少记 ⇒ 上限失效）。
   未核是否存在这种并发调用。⛔ 属**既有**机制，非本次引入。
3. **作者是否跑过 `tests/test_tick_net_bounded.py`** —— **判不了**：`.pytest_cache/v/cache/lastfailed`
   已被**我本次的运行覆盖**（我跑过 ⇒ 那两条正在里面），不能当证据。
4. **`mootdx` 回退链内部超时**（计划 §7-3-3 同）—— 未读。
5. **跑着的进程用的是不是这一份代码**（计划 §7-3-4 同）—— 本次全是静态读码 + 离线实测，未访问在跑进程。
6. **未跑全量 `tests/`** —— 只跑了 `tests/test_tick_net_bounded.py` 与 `tests/test_tick_path_network_registry.py`
   ⇒ 「没有别的测试因此变红」**未核**。
7. **`test_stop_loss_reaches_downstream_on_happy_path` 的 `== 2`** 依赖 `portfolio` 名单硬编码为 2 个组合
   ⇒ 名单变 3 会红。未核这是否是本仓的既有约定。

---

## §4 我认为队长判断错的地方

1. **「`market-temp` 已包 `_bounded_fetch` ⇒ 有界」—— 错。** 包着但不生效：`None` 被当哨兵穿过去 ⇒
   逐仓位**无界**重取（F2 实测 M=5 次）。这是本次最实质的一条。
2. **「提举 ⇒ 风控通道不被挤出」—— 只在「与被否掉的替代方案相比」成立。** 相对**基线**，新增 4 个取数点
   **全排在**风控取数点**之前**，而风控排 `_tick` 最后 ⇒ 它**最先**被拒（F4 实测）。
3. **注释 `:1288` 的「2 账户 × M 仓位 次出网/tick」与计划 §6 的「4M」不一致**，且注释那处**偏小**（F6-1）。
4. **「批量调用不会静默丢股（已核）」—— 「已核」的范围被扩大了**（F6-2）。
5. **登记簿把 `get_market_temperature` 只记为「普查看不见」—— 不够。** 它是**两件事叠加**：
   「看不见」+「实际上没兜住」（F2/F3）。只记前者会让下一轮**跳过**它。
6. **计划 §7-3-1 把「`_check_all_stop_loss` 是否真在实盘触发」列为未核 —— 我核了，是 0**（F5）。
   这条直接决定「先改哪个」的优先级，应升为**已知事实**。
7. **两条自证测试的红，与「守卫有没有效」无关**（F1）。在报告里把它记为「判据在改前版本上会红」之前，
   必须先有一条**能证明它真的加载了前缀模块**的证据 —— 今天没有（`returncode==0` 的断言恰好放行了）。

---

## §5 复核所用命令（可复跑）

```bash
# F1 复现
"<Python311>" -m pytest tests/test_tick_net_bounded.py -v
"<Python311>" -c "import subprocess,locale; print(locale.getpreferredencoding()); r=subprocess.run(['git','show','9a9092522ae6fee6a6e6ca273c6c565176887d20:src/agent/intelligent_sell.py'],capture_output=True,text=True); print(r.returncode, r.stdout is None)"
# F2 复现
PYTHONIOENCODING=utf-8 PYTHONPATH=<repo> "<Python311>" <temp>/repro_temp.py
# F4 复现：7 个挂死调用喂真 _bounded_fetch
# F5 只读
"<Python311>" -c "import sqlite3; c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True); print(c.execute('SELECT COUNT(*) FROM sim_positions').fetchone())"
# Q5 候选集
"<Python311>" -c "…ucc._build_net_closure + ucc._LoopWalk…"   # 见正文，实测 21 条，与 PINNED 双向空
# F6-1 行号
awk 'NR>=437 && NR<=820' src/agent/trading_daemon.py | grep -n "self\._[a-z_]*("
```
⚠ 本机跑任何含中文/emoji 输出的 Python **必须** `PYTHONIOENCODING=utf-8 PYTHONUTF8=1`（否则 `UnicodeEncodeError`，见 F1 同族）。
