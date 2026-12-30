# `PENDING_TRADING.md` 的影子清单（2026-10-05）

> ⭐ **本文件为什么存在**：`docs/PENDING_TRADING.md` §队列纪律 逐字要求每个涉交易条目在动手前
> **先产出影子清单**（「原本不会发生、修复后会发生」的调用清单：次数 / 参数 / 账户 / 触发条件），
> 且逐字写着「⭐ **未见影子清单，不准真开**」。
> ⚠ 实测（2026-10-05）：**该队列 9 条里一条影子清单都没有落过盘**
> （`ls docs/ | grep -iE "shadow|影子"` rc=1；`grep -rln "影子清单"` 只命中队列自身 + 账本 + 计划文档）。
> ⇒ 本文件补上它。
>
> ⛔ **本文件一个字都没有改生产文件**（队列 `:22-24` 的要求）——
> 它只落「改法 / 判据 / before-after 证据 / 回滚 / 待批准声明」+ **影子清单本身**。
> ⏳ 每条末尾的「待批准声明」**仍归用户**。

---

## §0 一句话结论（⭐ 先读这个）

> **今日（2026-10-05）`T-1`…`T-5` 的影子全部为 0 —— 不是因为没有缺陷，而是因为整条交易执行链
> 被 `paper_broker.py:187` 那道 `FAST_TRACK_READ_ONLY` 总闸挡着，两个生产账户的 `place_order`
> 在任何写库动作之前就 `return` 了。**
>
> ⇒ ⭐ **所以「闸一开」的影子清单比「今日」的更重要** —— 本文件两个都给（§2 给今日，§3 给闸一开）。

⚠⚠ **一条必须同时记住的推论**：影子为 0 是**借来的安全**（借自那道闸）。
⛔ 它**不等于**「修这些条目是安全的」—— 它只意味着「今天修，看不出差别」。
⭐ 一旦 `FAST_TRACK_READ_ONLY` 被设回 `False`（它自己的注释逐字说这是恢复快轨交易的方式），
**所有积压的改动会同时生效** ⇒ §3 就是那一刻的影子。

---

## §1 主发现：交易链上一共有 **5 道** `FAST_TRACK_READ_ONLY` 闸（实测）

| # | 位置（符号名） | 覆盖的写动作 | 证据 |
|---|---|---|---|
| **主闸** | `paper_broker.py::PaperBroker.place_order`（`src/simulation/paper_broker.py:187`） | **所有**经 `PaperBroker` 的下单 ⇒ `portfolio.execute_buy` / `execute_sell` | 见下「载体清单」 |
| 闸② | `trading_daemon.py::TradingDaemon._execute_trading_cycle`（`:1933`） | `main_paper` 的 **BUY async 挂单**（直写 `pending_orders`） | `scripts/_verify_readonly_buy_async_guard.py` rc=0（闸在调用 `:1943`/`:1949` **之前**，结构性证明） |
| 闸③ | `trading_daemon.py::TradingDaemon._check_overnight_gap`（`:2944`） | 直写 `sim_orders` + `sim_trades`（`:2969`/`:2972`） | `scripts/_verify_readonly_sell_guards.py` ✅ |
| 闸④ | `trading_daemon.py::TradingDaemon._check_t3_exit`（`:3081`） | 直写 `sim_orders` + `sim_trades`（`:3109`/`:3113`） | 同上 ✅ |
| 闸⑤ | `trading_daemon.py::TradingDaemon._check_stop_loss_portfolio_sqlite`（`:3231`） | 直写 `sim_orders` + `sim_trades`（`:3333`/`:3336`） | 同上 ✅ |

**常量的值（当场跑的，⛔ 不是抄的）**：

```
FAST_TRACK_READ_ONLY = True
FAST_TRACK_ACCOUNTS  = {'main_paper', 'portfolio_2'}
```

⭐ **主闸的载体清单（全仓 `place_order(` 调用点，`src/` 内）** —— 全部落在被闸的 `PaperBroker` 上：

- `src/agent/trading_daemon.py`：`:796` `:1959` `:2062` `:2191` `:2359` `:3002` `:3034` `:3412` `:3434`
- `src/agent/orchestrator.py`：`:1639` `:1887` `:1990`（载体 `:1621` / `:1711` / `:1916` 均为 `PaperBroker`）
- `src/simulation/async_orders.py`：`:391` `:395`
- ⛔ **不在此列的只有** `src/replay/driver.py`（`replay_*` 账户）—— ⭐ 那是**有意不闸**的，
  逐字写在常量上方：「注意: `replay_*` 账户(`replay/driver.py` 回放引擎)不受此闸, 回测照常成交」

⭐ **账户名怎么进闸**（`paper_broker.py::_portfolio_name`）：
sqlite 路径取 `_pf_name` · ORM 路径取 `_portfolio.name` · ⚠ **两者都取不到时兜底 `'main_paper'`**
⇒ ⭐ **未知账户默认落进被闸集合**（fail-closed）✓

**复跑命令（本文件的每个数都由它产生）**：

```bash
PY="C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"
"$PY" -X utf8 scripts/_verify_readonly_sell_guards.py      # 闸③④⑤：RO=0/0 vs 对照 1/1
"$PY" -X utf8 scripts/_verify_readonly_buy_async_guard.py  # 闸②：运行时真值 + 结构定位
grep -n "FAST_TRACK_READ_ONLY\|FAST_TRACK_ACCOUNTS" src/simulation/paper_broker.py
```

⚠ **本发现的独立性**：本仓**已有**一处测试逐字记着同一件事
（`tests/test_no_wrongly_closed_items.py:619`：「⚠ 且运行期今日仍被 `FAST_TRACK_READ_ONLY=True`
挡着（准则 20），⛔ 别读成「所以不是缺陷」」）⇒ ⭐ **两条互不知情的通路给出同判**。

---

## §2 逐条影子清单

### T-1 · `pf._session` 无守卫

| 项 | 内容 |
|---|---|
| **影子（今日）** | ⛔ **空集** —— `_auto_prune_positions` 的两条腿**都不会走** |
| 腿① 平仓单 | `:2062` `broker.place_order(...)` ⇒ 主闸返回 `{"success": False, "status": "SKIPPED"}` ⇒ 下一行逐字 `if result and result.get("success"):` **假** ⇒ `cash_freed` 恒为 **0** |
| 腿② 补仓 | `:2088-2090` `if cash_freed > total_value * 0.02:` ⇒ `0 > 正数` **假** ⇒ `self._redeploy_cash(...)` 不调用 |
| **影子（闸一开）** | ⭐ **非空，且这是全队列最重的一条**：`_redeploy_cash` **全仓只有一个调用点**（`:2090`），而它**至今从未执行过** ⇒ ⭐ 闸一开 **= 「从未发生过的动作开始发生」** ⇒ 新增 **BUY 订单**。⚠ 清单（次数 / 参数 / 账户 / 触发条件）**在闸开之前无法产出** —— 因为它取决于届时的持仓与现金，⛔ **这正是本条的待批理由** |
| ⭐ **对队列原描述的订正** | 队列 `T-1` 的影子要求逐字写「必产出『**本次会多平掉哪些仓位**』的清单」—— ⚠ **实测：那份清单是空集**（平仓单被主闸挡掉，一笔都下不去）。⭐ **真正的影子不是「多平仓」，是「`_redeploy_cash` 首次可达 ⇒ 多出 BUY」** ✓ |
| **双闸（两条独立理由）** | 就算主闸打开，`:2085 pf._session.commit()` 仍会先抛 `AttributeError`（`PaperPortfolio.__init__` 在 `:132` `return`，`:133 self._session = get_session()` **只在非 sqlite 分支**）⇒ `:2088-2090` 仍被跳过。⭐ **改法①（加 `getattr` 守卫）单独生效时，行为仍是零变化** ✓ |
| 改法 | ① `trading_daemon.py::_auto_prune_positions` 的 `pf._session.commit()` → `getattr(pf, "_session", None)` 守卫；或 ② `portfolio.py::PaperPortfolio.__init__` 的 `if use_sqlite3:` 分支补 `self._session =` |
| 判据 | 隔离实跑脚本**不再抛 `AttributeError`**；⭐ 且新增 AST 闸：该文件里不许出现**无守卫**的 `pf._session` |
| before/after 证据 | 现存：队列 `:56` 逐字「隔离实跑：`hasattr(_session)=False` / `commit raised AttributeError`」 |
| ⭐ 回滚 | **无状态可回滚**（不改盘上数据）⇒ `git revert` 即复原 |
| 待批准声明 | ⏳ **等用户点头** —— ⚠ 理由**不是**「今日有影子」（今日没有），而是**「闸一开就有影子」**，而闸的开合**不在授权面内** |

### T-2 · T+0 品种的卖出用了通用口径

| 项 | 内容 |
|---|---|
| **影子（今日）** | ⛔ **空集**（主闸 + `execute_sell` 在闸后） |
| **影子（闸一开）** | 增加的**同日卖出笔数** = 「当日买入、当日又想卖」的 `511/513/518` 笔数 ⇒ ⚠ 与 T-1 同因，**闸开前不可产出** |
| ⭐ **状态订正（本文件最重要的订正之一）** | ⛔ **本条已被裁决过，方向是「不做」** —— `src/simulation/portfolio.py:642-648` 逐字：<br>「⚠⚠ 2026-09-29 `T9`（用户常设授权后的裁决 · 外部复核判 **(b) 只修归因**）…<br>⭐ 判据（外部复核逐字）：「**当前意图取『不做 T+0』**；授权是流程裁决，⛔ 不是风险偏好变更」⇒ ⭐ **⛔ 不改行为，只把归因说清** ✓」<br>⇒ ⭐ 队列 `T-2` 的改法（「改用 `total_qty`」= 让同日可卖）**与这条裁决相反** ⇒ **该条目应记「已裁决 = 不做」并闭**，⛔ 不是「等批准」 |
| 待批准声明 | ✅ **无需批准** —— 已有裁决（不做）。⚠ 若用户要**推翻**它，那才是新的一件待裁事 |

### T-3 · 下单派发前缺一次代际校验

| 项 | 内容 |
|---|---|
| **影子（今日）** | ⛔ **空集** —— 派发本身被闸挡死 ⇒ 「少下一笔本该取消的单」**今日观测不到** |
| 队列自己的方向声明 | 逐字：「⭐ 走「减少误单」方向 ⇒ 影子期**不应**看到新增订单；⚠ 若看到 ⇒ 说明判断错了，停」 |
| **影子（闸一开）** | ⭐ **预期仍为空集**（减少方向）—— ⚠ 但那句话**只有在闸开之后才能被检验** ⇒ 本条是「**闸一开才可测**」 |
| ⚠ 一条如实边界 | 影子期「不应看到新增订单」是**单向判据**（准则 5）：⛔ 看到新增订单 ⇒ 判错；**看不到 ≠ 一定对**（闸还挡着时，两种情形同形） |
| 待批准声明 | ⏳ 等用户点头 |

### T-4 · 交易记忆 9 个调用点里 7 个不带账户名

| 项 | 内容 |
|---|---|
| ⭐⭐ **状态订正** | **已经做完，2026-09-30（提交 `d02b6047` 10:40）** —— 队列条目**陈旧** |
| **复量（本文件当场跑的，AST）** | **9 个调用点全部带 `portfolio_name`（0 处不带）** ⇒ 队列 `T-4` 说的「7 处不带」**已不成立** |
| 九个调用点（符号级，⛔ 用函数名不用行号） | `_tick` · `_execute_trading_cycle` · `_auto_prune_positions` · `_force_liquidate_hunter` · `_check_overnight_gap` · `_reduce_unlock_risk` · `_clear_reduction_risk` · `_check_t3_exit` · `_check_stop_loss_portfolio_sqlite` |
| **影子（今日）** | ⛔ **空集** —— 复量记忆库（只读）：`agent_memories` 总 **706** 行 · `category='trade_decision'` **87** 行 · 内容标签 **`[main_paper]`=21 · `[portfolio_2]`=0 · `[execution_track]`=0**（⚠ 另有 `[ETF]`=8，是**品种**标签、另一族）⇒ ⭐ **`[portfolio_2]` 仍是 0** —— 与改动**前**逐位相同 ⇒ **该修复至今零可观测效果** |
| ⭐ 为什么是 0（两条，各自独立成立） | ① 两个研究轨账户**当前空仓** ⇒ 无新成交 ⇒ 不产生新行；② 就算有成交，写它的 7 条路径**今天全在闸后** ⇒ ⛔ 影子不是「小」，是**结构性为空** |
| 判据（可复跑） | AST 断言**所有 9 处**都传了 `portfolio_name`（本文件已跑，9/9 ✓）。⚠ **不**用「出现了两个标签」当判据（账本已记它**单向失明**：`[main_paper]` 未改时本就 >0） |
| 回滚 | `git revert d02b6047`（⚠ 但会让 7 处退回无名状态 ⇒ 不必要） |
| 待批准声明 | ✅ **已执行完毕** —— 遗留的只有一条**超出授权面**的：⭐ 旧记录的空账户标签**不迁移**（要写生产库 `agent_memory.db`）⇒ ⏳ 那一条等用户 |

### T-5 · 健康评分的门槛没有时长维度

| 项 | 内容 |
|---|---|
| **影子** | ✅ **天然为空** —— 队列自己的判据 ① 已逐字判「**✅ 已判（2026-10-01，一手）：只展示、不门控 ⇒ 可自主**」，四条证据在队列 `:98` |
| 现状 | 「已实现 · ⛔ 未生效」（要重启才生效，而重启按指令延后） |
| ⛔ 必须补反向（队列逐字） | 喂「**真停摆**」样本仍要扣 15 —— 否则新门槛会变成**永不触发** |
| 待批准声明 | ✅ 可自主（已判）；⚠ 生效需重启 ⇒ 重启那一步归用户 |

### 其余条目（一句话）

- **T-0**（`watchdog.bat` 三条重启路）：⛔ **不是交易链**，但按判据①**会变**（改变「守护何时被重启」）⇒ **必须上报**，已有实证（3 条交易日盘后开火）+ 量具 `scripts/probe_watchdog_postmarket.py`。
- **T-6 / T-7 / T-8**：均已决策/实现（各自段落有逐字记录）；⚠ `T-7` 的**迁移动作**（`resource_lock` 0/5）仍是**待做**，且它自己要求「先影子期（只记 `would-block` 不阻断）」。
- **两个 `T-1`**：⚠ 本文件引用的是 **2026-09-27 的「`pf._session`」那条**；另一条是 **2026-09-30 的「`volatility_regime`」**（账本 `A101`）。⭐ 按号引用请带上这句。

---

## §3 「闸一开」的影子清单（⭐ 实测，由本仓自己的量具产出）

> 量具：`scripts/_verify_readonly_sell_guards.py` —— ⭐ 它做的正是**双向夹逼**
> （RO 必须 0 写 **且** 对照必须 >0 写，逐字防「场景不触发所以没写」的假阴性）。

**实测输出（2026-10-05 22:45:36–37，本文件当场跑的）**：

```
method          READ_ONLY=True                 READ_ONLY=False(对照)            结论
stop_loss       trades=0 filled=0               trades=1 filled=1                PASS
t3_exit         trades=0 filled=0               trades=1 filled=1                PASS
overnight_gap   trades=0 filled=0               trades=1 filled=1                PASS
RESULT: ALL_PASS   (rc=0)
```

⇒ ⭐ **闸一开，这三条路径各自立刻开始写 `sim_orders` + `sim_trades`。**

⚠⚠ **量级口径（⛔ 不许外推）**：那个 `1` 是**夹具的最小值**（临时库 1 账户 1 持仓 1 行），
⛔ **不是**生产里会多出的笔数。⭐ 生产量级**闸开前不可测**
（它是「届时的持仓 × 触发的风控条件」的函数，而两端都随行情变）。

**未列进上表、但闸一开同样会活的**（各自已由别处证明）：

| 路径 | 证明方式 |
|---|---|
| `main_paper` BUY async（`pending_orders` 直写） | `_verify_readonly_buy_async_guard.py`（结构：闸 `:1933` < 调用 `:1943`/`:1949`） |
| `PaperBroker.place_order` → `portfolio.execute_buy/execute_sell`（`:262`/`:267`/`:457`/`:470`） | §1 载体清单（全部 `place_order` 调用点都落在这一个方法上） |
| `async_orders._place_verify_after_fill`（`:558` 写 `pending_orders`） | ⭐ **下游**：它只在 BUY 成交后挂次日验证单 ⇒ 前提是闸已开 |
| `orchestrator` 三处（`:1639`/`:1887`/`:1990`） | 载体 `:1621`/`:1711`/`:1916` 均为 `PaperBroker` |

⭐ **完整性依据**：`grep -rn "INSERT INTO sim_orders\|INSERT INTO sim_trades\|INSERT INTO pending_orders" --include=*.py src/`
的全部命中，**除 `replay/driver.py` 外**，都在 §1 的 5 道闸之内。⚠ 边界见 §5。

---

## §4 本文件产生的状态订正（⚠ 两条，都是「已做完却还写着待做」）

| 条目 | 队列原文 | 实测 | 处置 |
|---|---|---|---|
| **T-2** | 「等批准」（改法 = 让同日可卖） | `portfolio.py:642-648` 已裁 **「不做 T+0」「不改行为，只把归因说清」**（2026-09-29 `T9`） | ⭐ 记「**已裁决 = 不做**」并闭；⛔ 不是待批 |
| **T-4** | 「7 处不带账户名」 | **9/9 全带**（提交 `d02b6047`，2026-09-30 10:40） | ⭐ 记「**已执行**」并闭；遗留仅「旧标签不迁移（写生产库，超授权面）」 |

⚠ ⭐ **这两条正是审计裁决 §5 说的那一类**：「**事已做完、只因没人点头而未翻格**」——
它在发明这个口径之前是**结构性不可观测**的。本文件是它第一次被量到。

⚠⚠ **一条如实记录**：`T-4` 的改动（`d02b604`）**是在本队列要求影子清单之后落地的**，
⇒ 它落地时**没有**先产出影子清单。⭐ 结果无害（影子恰好为空，见 §2 T-4），
⛔ 但**流程是绕过的** —— 记在这里，⛔ 不用「反正没出事」给它开脱。

---

## §5 ⚠ 边界与未核（⛔ 别把本文件读成比它更强的东西）

1. ⛔ **本文件没有关闭队列里任何一条**。它只把状态与影子写实。翻格 / 关记录按
   `docs/audit-20261005/authorization-ruling-20261005.md` 的授权面走。
2. ⚠ **「闸一开」的量级【未核】** —— §3 的 `1/1` 是夹具最小值。⭐ 生产量级取决于届时持仓，
   **闸开前不可产出**；本文件**不预测**它。
3. ⚠ **完整性有两处已声明的例外**：`replay/driver.py`（有意不闸）。
   ⚠ 另有 `scripts/post_deploy_verify.py` 里也有 `INSERT INTO sim_orders` ——
   但那是它**自建玩具表**（3 列，与真 schema 不符），⛔ 不在生产路径上。
4. ⚠ **本文件未跑全量测试** ⇒ ⛔ 不声称「全绿」。§1/§3 只跑了两个定点量具 + 一次 AST 普查。
5. ⚠ **`T-1` 的影子要求原文与实测不符**（§2 T-1 的订正行）—— ⛔ 我不改队列原文，
   ⭐ 订正写在这里，**两条并存**，读者自己判（⚠ 沿用本仓「逐字保留原判据」的既有做法）。
6. ⚠ **闸的开合本身不在授权面内**（`FAST_TRACK_READ_ONLY` 逐字「故意不放 config，要恢复快轨交易须改代码」）
   ⇒ ⛔ 本文件提议**不动它**，直到用户明确点名。
