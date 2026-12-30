# recon-daemon —— #71 / #169 取证报告

- 取证者: 分身 `daemon`（只读取证任务）
- 时刻: 2026-09-26
- 范围: `src/agent/trading_daemon.py` 的 2 条「缺陷处方」是否指向**真实、可达**的缺陷
- 约束遵守: ⛔ 未编辑任何源码、未 `git add`/`commit`、未打印任何凭据、未跑 pytest、未运行任何写生产库的脚本。
  唯一写盘动作 = 本文件（队长 2026-09-26 明确指定 `docs/handoff-20260926/recon-daemon.md`）。
  库读取一律 `sqlite3.connect('file:<path>?mode=ro', uri=True)`。

---

## #71 「500k 账户学习记录无账户标签」

- **现状**: 仍在（未修）

### 一手证据 —— `_record_trade_memory` 的全部调用点（9 个，逐个读过）

函数定义: `TradingDaemon._record_trade_memory`（`src/agent/trading_daemon.py`，现值 L2394-2443）
函数内标签构造逐字: `acct = f"[{portfolio_name}]" if portfolio_name else ""`

| # | 行 | 所在符号 | portfolio_name | 该作用域内可用的账户变量 |
|---|----|---------|----------------|--------------------------|
| 1 | 781 | `TradingDaemon._tick`（猎豹流动性守卫内 Force-reduce 块） | ✗ 不传 | ✅ 同块 `PaperPortfolio(use_sqlite3=True, name="main_paper")` |
| 2 | 1899 | `TradingDaemon._execute_trading_cycle` | ✅ `portfolio_name=portfolio_name` | ✅ 形参 `portfolio_name` |
| 3 | 1991 | `TradingDaemon._auto_prune_positions` | ✗ 不传 | ✅ 循环变量 `pf_name`（`("portfolio_2",…),("main_paper",…)`） |
| 4 | 2255 | `TradingDaemon._force_liquidate_hunter` | ⚠ 硬编码 `"main_paper"` | ✅ 同函数 `PaperPortfolio(..., name="main_paper")` |
| 5 | 2764 | `TradingDaemon._check_overnight_gap` | ✗ 不传 | ✅ 循环变量 `pf_name`（来自 `SELECT p.name`） |
| 6 | 2794 | `TradingDaemon._reduce_unlock_risk` | ✗ 不传 | ✅ 循环变量 `pf_name` |
| 7 | 2825 | `TradingDaemon._clear_reduction_risk` | ✗ 不传 | ✅ 循环变量 `pf_name` |
| 8 | 2898 | `TradingDaemon._check_t3_exit` | ✗ 不传 | ✅ 循环变量 `pf_name`（来自 `pf.name`） |
| 9 | 3131 | `TradingDaemon._check_stop_loss_portfolio_sqlite` | ✗ 不传 | ✅ 形参 `portfolio_name` |

另有一处**同名但不同函数**（不属这 9 个）：
`src/simulation/async_orders.py:AsyncOrderManager._record_trade_memory`，真 `@staticmethod`，
其调用点 `src/simulation/async_orders.py:395` **传了** `portfolio`，行为正确。

### 复算的数字

处方说 **9 个调用点 / 7 个不传 / 1 个硬编码** → 实测 **9 / 7 / 1**，**三个数字全对**。

- 命令: `grep -rn "_record_trade_memory" --include=*.py src/`
  （排除 `:2394` 定义行 与 `:1897` 注释行）
- 逐个归类: 传对 1 个（`:1899`）· 硬编码 1 个（`:2255`）· 不传 7 个。

### (b) 每个没传的调用点，作用域里到底有没有可用账户变量？

**7 个全部有 —— 没有一个是「改不了」，不存在需要凑数的情形。**
- 5 个是循环变量 `pf_name`（已在 `for` 头或 `SELECT` 里定义）: `_auto_prune_positions` · `_check_overnight_gap` · `_reduce_unlock_risk` · `_clear_reduction_risk` · `_check_t3_exit`
- 1 个是形参: `_check_stop_loss_portfolio_sqlite(self, portfolio_name, price_map)`
- 1 个是同块字面量: `_tick` 的 Force-reduce 块

### (c) 实测复量（只读）

- **数据库路径来源**: `src/agent/memory.py:200` 的返回值
  `"<EXCLUDED_DATA_ROOT>\database\agent_memory.db"`（**非猜测**）
- **完整命令**:
  `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8` + heredoc:
  `sqlite3.connect('file:<EXCLUDED_DATA_ROOT>\database\agent_memory.db?mode=ro', uri=True)`
- **原始输出**:
```
total agent_memories                       = 660
category='trade_decision'                  = 85
trade_decision LIKE '%[portfolio_2]%'      = 0
trade_decision LIKE '%[main_paper]%'       = 21
trade_decision LIKE '%[%'                  = 29
trade_decision 同时含两标签                = 0
含 '[ETF]'                                 = 8
journal_mode                               = wal
date 范围                                  = ('2026-07-24', '2026-09-24')
```
- **21 条 `[main_paper]` 的来源拆分**:
  - **18 条含 `async`** → 走孪生函数 `src/simulation/async_orders.py:489`（它本来就传 `portfolio`）
  - **另 3 条** → `2026-09-04` 的 `force_liquidate_14:50_*`，走 `trading_daemon.py:2255` 的**硬编码**路径
  - ⇒ **daemon 侧唯一在正常出货的标签路径，就是那条硬编码。**

### (d) ⚠ 判据能区分吗 —— 直说：**不能，是单向的**

`[main_paper]` **未改时 = 21 > 0**。因此「改后两个标签都要出现」有两个独立缺陷:

1. **main_paper 半边未修时已为真** ⇒ 对「daemon 侧 main_paper 路径改没改」**失明**；
   只有 `[portfolio_2]` 半边有区分度。
2. ⭐ **改 7 处中的 1 处即可让判据通过** ——
   `TradingDaemon._auto_prune_positions` 的
   `for pf_name, max_pos in [("portfolio_2", …), ("main_paper", …)]`
   **同一行**改动就同时产出两个标签（前提是两账户都真的触发过 prune）；
   `_check_overnight_gap` / `_check_t3_exit` 按行循环跨两账户，同性质。
   ⇒「两标签都出现」**不是**「7 处改完」的充分条件。
3. ⇒ **未修时会不会也通过**：会。

**建议替判据**: 对 9 个调用点逐个做**静态**断言（AST 级：每个调用点必须出现
`portfolio_name=` 关键字）＋ 一条**动态**断言（`[portfolio_2]` 由 0 转正 **且**
新产出中不含「不带账户标签的 daemon 行」）。

### 与工件自述规矩冲突: **无**

`TradingDaemon._record_trade_memory` 的 docstring 逐字:
> 「3. **内容带账户标签**, 否则回看无法区分是哪只策略干的。」

⇒ 自述与处方**同向**，修它正是落实该 docstring。

---

## #169 「`_record_trade_memory` 失败静默」

- **现状**: 仍在（未修）

### (a) 那个 `except` 的原文

`src/agent/trading_daemon.py:TradingDaemon._record_trade_memory`，现值 **L2442-2443**:
```python
        except Exception:
            pass
```
**吞掉之后没有任何出声** —— 无 `logger.*`、无 `print`、函数无 `return`（返回 `None`）。

⚠ 同函数内**另有**一个内层 `except` 带注释：
```python
                except Exception:
                    pass  # 回查失败退回信号价, 不阻断
```
那是**回查成交价**那条，**不是**外层。

⚠ 总账 `docs/backlog-master-20260917.md:2827` 引的行号 `trading_daemon.py:2155-2191` **已过期**，
现值是 **L2394-2443**。

### (b) “它自己声明的规矩” —— 有没有逐字声明「这里刻意静默」？

- `TradingDaemon._record_trade_memory` **自己的 docstring 没有**逐字声明刻意静默
  （只有「Store trade decision with reasoning for later reflection.」+「08-27 修三处…」）。
- ⚠ **但同模块三个兄弟辅助函数逐字声明了**:
  - `TradingDaemon._persist_pre_gate_signals` —— 「失败静默(绝不阻断交易)」
  - `TradingDaemon._log_gate_rejection` —— 「失败静默, 绝不阻断交易」
  - `TradingDaemon._log_gate_rejections_bulk` —— 「⚠ 同样**失败静默**（绝不阻断交易）」
- ⭐ **更强的一条 —— 同名孪生函数** `src/simulation/async_orders.py:AsyncOrderManager._record_trade_memory`
  docstring **逐字**:
  > 「成交后写 trade_decision 记忆(原因 + 信号源), **失败静默不阻断撮合**。」

**结论**: 「安静」这个定性**站不住的是「缺陷」的一半** —— 该函数**自己在模块内没有**声明，
但「按设计静默」在这一类写里**被逐字声明过三次（+ 孪生一次）**。
它**不推翻** #169（本函数确实完全无声），但把修法边界钉死了：
**只能加「出声」，不能改成「阻断」**。若处方写成「别吞」而实现成向上抛，
会**违反**孪生与三个兄弟的逐字自述。

### (c) 可达性 —— 什么输入会让它抛异常？

1. **最现实**: `agent_memory.db` 写锁竞争。
   `AgentMemory._get_conn` 用 `sqlite3.connect(self.db_path, check_same_thread=False)`，
   **未传 `timeout`**（Python 默认 5s）；WAL 已开（实测 `journal_mode=wal`）。
   该库有多个写者（`memory_auditor` / 学习循环 / scheduler）
   ⇒ 超时抛 `sqlite3.OperationalError: database is locked`。
2. `from src.agent.memory import AgentMemory` 的 ImportError。
3. `symbol[0]` 在 `symbol` 为空串时 IndexError。
4. `f"{fill_price:.2f}"` 在 `fill_price is None` 时 TypeError —— ⚠ **弱可达**：
   9 个调用点**无一**会传 None（`price or 0` / 纯数值 / 且此前已 `price * qty` 用过）。
   ⇒ **不要当主因。**

### ⭐ (c-补) 改 `except` 治不到的**第二条静默路**

`AgentMemory.smart_remember` 在 `_validate_content` 不通过时 **`return -1`**
（`src/agent/memory.py:431-432`），**不抛异常**。
`_validate_content` 会因 content 短于 5 字符、或含 `-100%` / `平盘日` / 零值资金流正则等被拒。

⇒ 只往 `except` 加 `logger.warning` **覆盖不到这条**；要覆盖必须**检查返回值**
（且注意 `-1` 与合法 id 不可混）。

### (d) 与 ① 的关系

**是同一个函数的两面**。① 改 `content` 里的标签；② 改 `except` 的出声方式。
**可以且应该一起改**（同一处 diff、同一批收件人），但**判据必须各写各的**:
① 判「content 有标签」，② 判「异常路径有声」，⛔ 不可用 ① 的判据代验 ②。

### 与工件自述规矩冲突: **有**（见 (b) 两条引文）

冲突点在**修法**，不在**定性**。

---

## 未核项

1. `_validate_content` 在生产里实际拒过多少条 `trade_decision` —— 需写侧埋点才能量，本轮只读不改。
2. 21 条 `[main_paper]` 里是否有无法从 content 归因的残余 —— 已按 `async` 拆分，
   3 条残差已定位为 `trading_daemon.py:2255`。
3. 未核 `docs/audit-staleness-20260925/` 相关分片是否已独立记录同批结论（跨分片合账不在本任务范围）。

---

## 我推翻的处方或描述

1. ⭐ **处方称 `_force_liquidate_hunter` 硬编码 `portfolio_name="main_paper"`（账户可变, 同样错）
   —— 「账户可变」不成立。**
   该函数**自己**在其体内 `with PaperPortfolio(use_sqlite3=True, name="main_paper") as pf:`，
   且 docstring 逐字：「Force-liquidate all hunter (**main_paper**) stock positions at 14:50」。
   作用域里账户是**按构造固定**的 ⇒ 硬编码与该函数作用域**自洽**，现值**不是错**，
   只是未来重命名时会静默分叉。
   ⛔ **不要把它和另外 7 处并列成「错」**（第 4 行应标「硬编码但当前自洽」）。
2. ⭐ **处方把第一个不传的调用点叫 `_force_reduce` —— 全仓没有这个符号**
   （`grep -rn "def _force_reduce\|_force_reduce" --include=*.py src/` = **0 命中**）。
   它实际是 `TradingDaemon._tick` 里猎豹流动性守卫内部的
   "Force-reduce positions held > 7 days" 块。
   按「引用一律用 文件:符号名」，这个引用**指向不存在的符号**，会让执行者 grep 不到。
3. **总账数字 stale**: `docs/backlog-master-20260917.md:2077`（B8 行）写
   「**7 个 daemon 调用点中 5 个不传**」—— 与实测 **9 / 7** 不符。
   （交给本分身的处方给的 9/7 是对的，总账那行是旧的。）
4. **总账行号过期**: `docs/backlog-master-20260917.md:2827`（#169）引
   `trading_daemon.py:2155-2191`，现值 **L2394-2443**。
   （同页 `:2105` 的 T2′ 引 `:1643` / `:1647` 同为旧行号。）
5. ⭐ **处方 (d) 的判据「改后两个标签都要出现」是单向的、且可空满足**
   （未修时 `[main_paper]`=21 已为真；改 7 处中 1 处 `_auto_prune_positions` 即可让两标签同时出现）。
   替判据见 #71 节。
6. **一处旁证**（非本轮目标，未展开）: `tests/test_t6_filled_no_inflation.py:200` 注释称
   「生产里 `_record_trade_memory` 自己吞异常（它是 **staticmethod** + try/except）」
   —— 该测试 import 的是 `src.simulation.async_orders as ao`，那句描述的是**孪生**函数；
   **daemon 那一个是实例方法（有 `self`，无 `@staticmethod`）**。
   不要把它当作 daemon 的性质引用。

---

## 关键文件（绝对路径）

- `C:/Users/<USER>\finagent\src\agent\trading_daemon.py`
- `C:/Users/<USER>\finagent\src\simulation\async_orders.py`
- `C:/Users/<USER>\finagent\src\agent\memory.py`
- `C:/Users/<USER>\finagent\docs\backlog-master-20260917.md`
- `<EXCLUDED_DATA_ROOT>\database\agent_memory.db`
