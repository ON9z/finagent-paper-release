# P9 · 「买入侧结构性为空」的机械原因候选（只读调查）

- 调查时刻：2026-09-26 23:3x（**非交易日**：`_is_trading_day_cached` 对 09-25/09-26/09-27 实测 `False`，`docs`… 见 §6）
- 手段：只读。库用 `sqlite3.connect("file:…?mode=ro", uri=True)`。⛔ 未改任何被跟踪文件、未写任何库、未跑重活。
- ⚠ 本文件写在 `logs/` 下 —— `.gitignore:159` = `logs/` ⇒ **它不在库里**，只是工作副本。

---

## 0. 先反驳任务前提（准则：先证伪负面结论）

**「`n_buy=0` ⇒ 买入侧结构性为空」在本次调查中已被实测推翻。**

本仓自己的权威口径（不是自编尺子）—— `src/agent/memory.py::AgentMemory.compute_tn_signal_accuracy`，
在 `agent_memory.db` 的**副本**上实跑（原库 `mode=ro` 不可跑，见 §5 通路2）：

```
compute_tn_signal_accuracy(30) = {'n': 20, 'n_buy': 5, 'n_sell': 15,
                                  'overall_accuracy': 0.3, 'buy_accuracy': 0.2,
                                  'sell_accuracy': 0.333, 'window_days': 30}
```

⇒ `n_buy = 5`，**不是 0**；且 `n_buy=5 >= _MIN_N_REPORT=5`、`n=20 >= _MIN_N_WEIGHT=20`
（`src/agent/orchestrator.py:1943-1944`）⇒ **下一次跑到的学习环会真的把 `perf["momentum"]` 填上并调用 `update_strategy_weights`**
（`:1984-1991`）。`n_buy=0` 已经过期。

⚠ 我的**推断**（未实跑，仅读代码路径）：momentum 权重会从现值 **1.25 → 0.85**
（`strategist.py:102` 的 `1.0 + 0.5*(0.2-0.5)`），即 5 条 BUY 样本就会把动量往下拉。

因此要分两层回答，两层的答案**不同**：

| 层 | 「买入侧为空」成立吗 | 原因性质 |
|---|---|---|
| **执行侧**（下单/成交） | ✅ 成立（股票零成交） | **设计**（09-05/09-06 显式收口），且被 `docs/ai-agent-structure-audit-20260923.md:75` 自己裁定过「是设计，不是故障」 |
| **学习侧**（`trade_decision` 样本） | ❌ **不成立**（现 5 条已回填） | **记录口径缺陷 + 到期时滞 + regime 条件**，三条与"学不到"无关 |

⇒ 对 P9 的选项：**(C) 已完成（证伪成功）**；「买入侧学不到东西」不成立。
但 **(A) 仍有一件真事要做**：成交侧记录**确实**没写进学习环能读的字段（§2 候选①）。

---

## 1. 核心机制：学习环有**两条互不相通**的记录口径

学习环唯一读的是 `context.direction`（`memory.py:1148-1167`：`SELECT outcome, context … WHERE category='trade_decision'`
→ `if not ctx.get("tn_backfilled"): continue` → `direction = ctx.get("direction")`）。

| | 口径 A：**成交侧**（真有资金） | 口径 B：**推荐侧**（可能未成交） |
|---|---|---|
| 写入者 | `trading_daemon.py:2445-2452` · `src/simulation/async_orders.py:512-519` | `src/agent/reflector.py:170-183` |
| `context` 实参 | **不传** ⇒ 默认 `None`（`memory.py:435-447` 签名 `context: Optional[str] = None`） | 显式 `json.dumps({... "direction": …})`（`reflector.py:173-180`） |
| 学习环看得见吗 | ❌ **看不见**（且**永不可回填**） | ✅ 唯一可见来源 |
| 内容里有没有方向 | 有，在**自由文本**里：`"[main_paper]BUY 002905 async \| 价格:8.21 量:600 …"` | 有，且结构化 |

**「永不可回填」的依据**（不是推断，是代码路径）：`backfill_tn_outcomes` 要求
`symbol / direction / check_date / signal_date` **四个都存在**才继续，缺任一即 `continue`
（`memory.py:1049-1058`，逐字：`if not symbol or not direction or not check_date or not signal_date: continue`）。
口径 A 的 4 个字段全为空 ⇒ 它**永远进不了 `tn_backfilled`**，也就永远不进 `n_buy`。
这是**结构性**的 —— 与"买不买"无关，与"市场涨不涨"无关。

### 实测（内容文本口径 vs `ctx.direction` 口径）

全量 85 条 `trade_decision`：

```
(content 方向, ctx.direction) 计数
   39  ('SELL', 'None')     ← 成交侧 SELL, 学习环看不见
   21  ('BUY',  'None')     ← 成交侧 BUY, 学习环看不见 ★
   16  ('SELL', 'SELL')
    7  ('BUY',  'BUY')      ← 09-22/09-23 的推荐侧 BUY
    2  (None,   'None')
```

**在 30 天学习窗口内（`date >= 2026-08-27`）**：`('BUY','None')` = **15 条**
（另有 7 条可见 BUY、13 条不可见 SELL、16 条可见 SELL）。

⇒ **「`n_buy=0`」有 15/22（窗口内）的 BUY 样本是被口径吃掉的，不是不存在。**
⇒ 这正是 `docs/decision-sheet-20260924.md:138` 自己问的「是『没买过』还是『买了没记』」的答案：
**第三个** —— **买了、记了，但记在了学习环读不到的字段里**。

---

## 2. 候选清单（逐条给判据）

### ① 成交侧记录不带 `context.direction` ⇒ 学习环结构性失明
- **机制**：口径 A 写 `smart_remember(category="trade_decision", content=…, outcome="executed", …)`，
  **`context` 参数被省略** ⇒ 库里 `context` 为 NULL/无 `direction` 键 ⇒
  `compute_tn_signal_accuracy` 与 `backfill_tn_outcomes` 双双跳过。
- **支持证据**：
  - `src/agent/trading_daemon.py:2445-2452`（`mem.smart_remember(` … 无 `context=`）
  - `src/simulation/async_orders.py:512-519`（`AgentMemory().smart_remember(` … 无 `context=`）
  - 只读查询：`SELECT context FROM agent_memories WHERE category='trade_decision'` ⇒ 62 条无 `direction` 键，其中 21 条内容以 `BUY` 开头
  - `src/agent/memory.py:435-447`（`context: Optional[str] = None` ⇒ 省略即 None）
  - `src/agent/memory.py:1049-1058`（回填的前置四字段）
- **判据：能不能单独解释「买入侧结构性为空」？**
  ⇒ ✅ **能（对学习口径而言）**。只要成交侧是唯一 BUY 来源，`n_buy` 就恒为 0，且**永远**等不到回填。
  **记为：机械原因（真缺陷，且是 P9 选项 (A) 的正主）。**
- **边界（反证）**：它解释的是「**可见性**为空」，不是「买入行为为空」。
  而且它**不是唯一来源**：口径 B 在 09-22 就产出了 7 条可见 BUY ⇒ 单靠它无法解释 09-18 之前的 `n_buy=0`
  （那时口径 B 也是 0 条 BUY，见候选③）。

### ② `block_dead_buys` 生死簿闸门（本轮你给的起点）
- **机制**：`_is_dead_buy` = `direction=="BUY" and (strategy_name or source) in DEAD_BUY_SOURCES`
  （`factor_graveyard.py:71-73`），名单 = `{momentum, anomaly, chart_math, ml_minute, ml_daily, ml_model}`
  （`:46-53`）。**只挡 BUY，SELL 永远放行**（`:9`、`:55`）。
- **闸门是活的（复核你的第 2 条，✅ 成立）**：实跑
  `FACTOR_GRAVEYARD_RECORD_ONLY = False`、`_record_only() = False`（`:33-43`），
  且 `ACTIVATE_DATE="2026-09-06"` 已过期 ⇒ **两档同效、任一档都不 observe**。
- **运行时实测（`market_data.db::gate_rejections`，只读）**：

  | gate | 条数 | 其中 BUY |
  |---|---|---|
  | `factor_graveyard` | **3084** | **3084（100%）** |
  | 其余 8 道闸门合计 | 496 | **87**（`chase_tail_filter` 82 · `chase_filter` 3 · `circuit_breaker` 1 · `min_trade_value_shrink` 1） |

  `factor_graveyard` 按日期：09-07 起、09-24 止，**逐日大量**（09-18：anomaly 197 + momentum 392；
  09-24：anomaly 116 + momentum 88 + chart_math 3）。**零条 SELL** —— 与 `:9` 逐字相符。
- **判据：能不能单独解释「买入侧结构性为空」？**
  ⇒ **部分**。它**能**解释**执行侧** BUY 归零（daemon 的信号在此全灭）；
  ⛔ **不能**解释**学习侧** `n_buy=0` —— 理由有二，且都是实测：
  1. 生死簿只在 **daemon 的信号链**上（唯一调用点 `trading_daemon.py:1243`），
     而口径 B（推荐侧）根本**不经过这道闸门**（`orchestrator.py:2578` 的信号 → `reflector` → 记忆），
     它在 09-22 照样产出了 7 条 BUY。
  2. 闸门**不是**成交侧 BUY 断流的时点：成交侧最后一笔 BUY 在 **09-03**，
     闸门 09-06 才生效（§3 时间线）。⇒ **差 3 天，它俩不是同一件事。**
  **记为：机械原因（对执行侧成立）；对学习侧「不解释」。**

### ③ ⭐ 名字默认耦合：`_scan_signals` 的 BUY **全部无名**，被默认成 `"momentum"` ⇒ 全被挡
- **机制**：`_scan_signals` 里 5 个 `signals.append` 位点（`trading_daemon.py:3365 / 3366 / 3368 / 3369 / 3373`）
  **没有一处写 `source` 或 `strategy_name`**（逐行核过：这些 dict 的键只有 symbol/name/code/chg/direction/price/confidence/reason/score）。
  随后 normalize：`:1231-1232` `if "strategy_name" not in sig: sig["strategy_name"] = sig.get("source", "momentum")`
  ⇒ **默认值恰好是死名单成员**。
- **双向自证（喂已知好/坏样本，实跑）**：

  ```
  RECORD_ONLY = False | _record_only() = False
  scan BUY after normalize default   kept=0 dead=1     ← 被挡
  scan BUY, no name at all           kept=1 dead=0     ← 闸门自己不填默认名
  news_event BUY                     kept=1 dead=0     ← 反方向不红 ⇒ 不是恒真
  SELL labelled momentum             kept=1 dead=0     ← SELL 永远放行
  normalize(:1231-1232) -> strategy_name = 'momentum'
  ```
- **判据：能不能单独解释「买入侧结构性为空」？**
  ⇒ ✅ **能（对 daemon 的信号侧而言），且比①/②更靠前**：daemon 的**三个** BUY 分支
  （BULL 追涨 `:3365`、BEAR 超跌抄底 `:3369`、RANGING 震荡突 `:3373`）**无一例外**全变成 `"momentum"` ⇒
  **无论什么 regime，scanner 的 BUY 输出 100% 被挡**。
  ⇒ ⚠ 这**不是**「死因子不该买」这条裁决想要的形状：被挡的是**没有名字的信号**，
  而不是**被证明已死的动量因子**。本仓准则 18/21 的同族病：**判据按"名字"生效，而名字是个默认值**。
  **记为：机械原因（且是"按名字挡"的真缺陷候选 —— ⛔ 它让「已证伪」这条理由对无名信号恒真）。**
- **反证/边界**：`anomaly`(`:1152-1153`)、`chart_math`(`:1204-1205`) 是**显式**命名，被挡是名实相符；
  本条的"默认名"只命中 scanner 那三支。另：`panic_rebalance`（恐慌时机 BUY）**有意不走此闸门**
  （`factor_graveyard.py:31` 逐字「恐慌时机 BUY(走执行轨 panic_rebalance, 不经此闸门)」）⇒ 闸门不是全覆盖。

### ④ 信号生成侧：**BUY 是 regime 条件的**，不是"没产出"
- **机制**：推荐侧生成器 `orchestrator.py:2578::_generate_signals_from_snapshot` 只在
  `STRONG_BULL/WEAK_BULL`（`chg>1`，`:2612-2617`）、`RANGING`（`chg>1.5`，`:2629-2633`）、
  **熊市 ETF 深跌**（`chg<-5 and is_etf`，`:2646-2650`）产 BUY；**熊市默认只产 SELL**（`:2639-2644`）。
- **实测（逐条读 `context.reason`）**：
  - 09-11 / 09-14 / 09-16 / 09-17 / 09-18 / 09-24 的**全部**记录理由 = 逐字
    `熊市反弹+X%，散户宜减仓` ⇒ 命中 `orchestrator.py:2643` 的 **BEAR 分支** ⇒ **那几天 regime = 熊市**，生成器本就不出 BUY。
  - 09-22 / 09-23 的记录理由 = 逐字 `强势上涨+X%，趋势跟踪` ⇒ 命中 `:2616` 的 **BULL 分支** ⇒ 出了 7 条 BUY。
- **判据：能不能单独解释「买入侧结构性为空」？**
  ⇒ ⛔ **不解释「结构性」**。它解释「**某几天没有 BUY**」（regime 相关、时变的），
  而 09-22 一转 BULL 就出 BUY ⇒ 证明通道**通**。
  ⇒ ⚠ 但**它解释了为什么"看起来结构性"**：09-11→09-18 连续 6 个交易日 **0 条 BUY**（全是熊市 SELL），
  叠加 §1 的成交侧失明，两件事一起把 `n_buy` 压在 0 上整整两周。**记为：不解释（但解释"为什么误判为结构性"）。**

### ⑤ 执行侧开关（你点名的 `FAST_TRACK_READ_ONLY` 等）——⛔ **不是信号为空的原因**
- `src/simulation/paper_broker.py:27` `FAST_TRACK_READ_ONLY = True`、`:28` `FAST_TRACK_ACCOUNTS = {"main_paper","portfolio_2"}`，
  `:22-26` 逐字：「**只产信号、不下单、不改持仓**。`place_order` 入口在此闸死」。
- 同类（都在**执行**层，不在信号层）：`orchestrator.py:1640` `if self.safe_mode and direction == "BUY": rejected`；
  `orchestrator.py:1648` `if direction == "BUY" and not _is_trading_time(): rejected`（`_is_trading_time` 定义 `:21-29`，
  仅 9:30-11:30/13:00-14:57 ⇒ **盘后/晚间跑的日循环对 BUY 恒拒**）。
- **判据：能不能单独解释「买入侧结构性为空」？**
  ⇒ ⛔ **不解释信号/记录**：`compute_tn_signal_accuracy` **不按 `executed` 过滤**
  （只看 `outcome in ('profitable','loss')` + `tn_backfilled`，`memory.py:1148-1167`），
  未成交样本照样进 `n_buy`（`reflector.py:155-156` 只是把 `importance` 压到 ≤0.35）。
  ⇒ ✅ **但它解释了两件真事**：(a) 为什么 09-22/09-23 的 7 条 BUY 全是"未成交"；
  (b) ⭐ **成交侧 BUY 记录为什么停在 09-03** —— `FAST_TRACK_READ_ONLY` 的生效日 **09-05**
  与成交侧记录断流（最后一笔 09-03）**只差一个交易日**，比生死簿的 09-06 更贴。
  **记为：不解释（信号为空）；但它是"成交侧样本断流"的第一候选。**

### ⑥ `_MIN_N_WEIGHT=20` 的**作用域口径**问题（附带发现）
- `orchestrator.py:1943-1944`：`_MIN_N_REPORT = 5`（写记忆）、`_MIN_N_WEIGHT = 20`（动权重）。
- `:1973` 用 **`n`（= `n_buy + n_sell`）** 守门，`:1984` 却用 **`n_buy`** 单独够不够 5 来填 `perf["momentum"]`。
- 实测后果：**15 条 SELL 样本「解锁」了只有 5 条 BUY 样本的动量权重更新**（n 刚好 = 20）。
- **判据**：⛔ 不解释 `n_buy=0`（它是另一回事）。**记为：不解释；但是"学习环为什么看起来没动"的第二解释**
  —— 09-04→09-25 之间 `n<20`，所以 `config/learning_params.yaml` 的 mtime 停在 **09-03 23:48**，
  看上去"学习死了"，其实只是没到阈值。

---

## 3. 时间线（全部为实测；口径 A = 内容文本，口径 B = `ctx.direction`）

| 日期 | 成交侧 BUY(口径A) | 可见 BUY(口径B) | `factor_graveyard` BUY 拒绝数 | 该日为什么 |
|---|---|---|---|---|
| 08-25 ~ 08-27 | 8 | 0 | —（闸门 09-06 才生效） | 成交侧在产 BUY，但学习环看不见 |
| 08-28 ~ 09-03 | 13 | 0 | — | 同上（async 分批入场） |
| **09-03** | 1（**最后一笔**成交侧 BUY） | 0 | — | |
| **09-05** | 0 | 0 | — | ⭐ `FAST_TRACK_READ_ONLY=True`（`paper_broker.py:27`）⇒ 成交侧记录**断流** |
| **09-06** | 0 | 0 | — | ⭐ 生死簿 `ACTIVATE_DATE`（`factor_graveyard.py:34`） |
| 09-07 ~ 09-10 | 0 | 0 | 271 / 227 / 113 / 91 | |
| 09-11 ~ 09-18 | 0 | **0** | 108 / 208 / 249 / 295 / 110 / 589 | 口径 B **全 SELL**（熊市）⇒ 可见 BUY 无来源 |
| 09-21 | 0 | 0 | 16 | |
| **09-22** | 0 | **5** | 321 | regime 转 BULL ⇒ 口径 B 首次产 BUY |
| 09-23 | 0 | 2 | 279 | |
| 09-24 | 0 | 0 | 207 | 回熊市（口径 B 该日 1 条 SELL） |
| **09-25** | 0 | 0 | **0**（仅 1 条 `chase_tail_filter`） | ⚠ **非交易日**（日历实测 False） |
| 09-26（今日） | 0 | 2（**pending，未回填**） | 0 | ⚠ **非交易日** |

⇒ `n_buy` 从 0 变 5 的确切时刻 = **09-25 20:00 那次 evening 回填**
（09-22 的 BUY `check_date=2026-09-25`，`memory.py:1057` 到期才回填）。
这与账本 `W31` 落盘的预测逐字吻合（预测 `n_buy: 0 → 5`，核对日 09-26 上午）。

---

## 4. 我复核后推翻/订正的说法

1. **「`n_buy=0` ⇒ 学不到」**：❌ 前提过期。现 `n_buy=5`、`buy_accuracy=0.2`，下一次运行就会动权重。
2. **「`momentum` 权重永不更新」**：❌ 与文件实测不符 —— `config/learning_params.yaml` 里
   `momentum: 1.25`（且 mtime 2026-09-03 23:48）⇒ **历史上有被更新过**；
   现在的停顿是 `_MIN_N_WEIGHT` 阈值 + 回填时滞，不是"永不"。⚠ 且 `momentum` **不在**
   `strategist.py:32` 的 `DISABLED_STRATEGIES = {ml_minute, ml_daily}` 里 ⇒ 它有资格被更新。
3. **「生死簿闸门 = 买入侧为空的原因」**（本轮起点）：⚠ 对**执行侧**成立（3084 条、100% BUY 的实测），
   但对**学习侧不成立**（闸门只在 daemon 链上；成交侧断流早 3 天；口径 B 不经闸门）。
   ⇒ **两个现象时间相邻、成因不同**（准则 15/16 的同族：拿相邻当因果）。
4. **「买入侧归零 12 天」**：✅ 在**执行侧**成立，且 `docs/ai-agent-structure-audit-20260923.md:75` 自己已裁定
   「是设计，不是故障」（该文 §七.6 已把这句列为它自己的误判）。
   ⛔ 我不重复把它当新发现（准则：已裁决的结论不得写成「我刚发现」）。

---

## 5. 两条**不含共因**的通路（否定结论的复核要求）

| 通路 | 做什么 | 结果 |
|---|---|---|
| 1（我自编尺子） | 只读 SQL 拉 `context`/`content`，按 `ctx.direction` 与内容文本各数一遍 | 21/15 条 BUY 不可见 |
| 2（**权威口径**） | 在 db **副本**上跑本仓自己的 `AgentMemory.compute_tn_signal_accuracy` | `n_buy=5, n_sell=15, n=20` |
| 3（**结构性**，与前两条不共因） | 枚举 `_scan_signals` 全部 `append` 位点查 `source` 键 + 双向喂样本实跑 `block_dead_buys` | 3 支 BUY 全无名 ⇒ 全被挡；SELL/`news_event` 不被挡 |
| 4（运行时，替换口径） | 查 `market_data.db::gate_rejections`（**写者自己写的库表**，非我重算） | 3084 条闸门拒绝、100% BUY、逐日分布 |

⚠ **诚实声明**：通路 1 与 2 **共用同一个共因** —— 同一个 db、同一份 `context` 语义
⇒ 它们**不是**彼此独立的通路（准则：换通路必须换掉共因）。所以我把结论的关键部分压在
**通路 3（代码结构，与库无关）**与**通路 4（别人写的运行时库表）**上。

---

## 6. ⚠ 我没量到的 / 判不了的（⛔ 不写成「不存在」）

1. **09-23 那 2 条 BUY 至今未回填**（`check_date=2026-09-26` = 今天，`tn_backfilled` 仍 False）。
   `agent_memory.db` 主文件 mtime = **09-26 13:28**、`-wal` **0 字节** ⇒ 今天 20:00 那次 evening 回填
   **没有落盘**。是「**没跑**」还是「跑了但 `skipped_no_data`」——**未核**（需要 evening 日志/进程观测）。
   ⚠ 若 09-28 20:00 后仍为 pending，那是**真断链**（与本报告的 n_buy 结论不冲突，但会卡住 5→7）。
2. **09-25（日历判定非交易日）仍有一条 `chase_tail_filter` 拒绝** ⇒ daemon 假期跑过某条路径。
   是哪条路径、是否有意——**未核**（我只读调查，未起进程观测）。
3. **我从未观测运行中的 daemon**：所有"运行时"结论都来自**库表**（写者留下的痕迹），
   不是从跑着的进程核对的（准则 14）。⇒ "闸门此刻正在挡"这一句，我只有 09-24 为止的库证据，
   **09-25/09-26 没有**（非交易日，无信号）。
4. **"下一次运行会把 momentum 改成 0.85"** 是**读码推断**，⛔ 未实跑（也不该实跑：会写 `config/`）。
5. 我**没有**去数 `_scan_signals` 之外的其它 BUY 入口（如 `_redeploy_cash`/`_check_overnight_gap`/`panic_rebalance`
   内部是否产 BUY、是否也走默认名）⇒ 「scanner BUY 100% 被挡」的作用域**仅限 `_scan_signals`**，
   我**没有**下「全系统 BUY 都被挡」这个结论（`chase_tail_filter` 那 82 条就说明**有** BUY 走到了 1243 之后，
   即存在绕过该闸门或位置在其后的路径 —— 具体哪条**未核**）。

---

## 7. 给 P9 的建议（仅建议，未动手）

- **(C) 已完成**：证伪成功 —— 「买入侧学不到东西」不成立（`buy_accuracy=0.2`，5 样本已回填）。
- **(A) 仍然要做，且目标已定位**：修的是**口径**，不是"去买"——
  给 `trading_daemon.py:2445` 与 `async_orders.py:512` 两处 `smart_remember` 补 `context`
  （`direction/symbol/entry_price/signal_date/check_date`），否则成交侧样本**永远**进不了学习环，
  且**永远**不可回填（21 条历史样本同理无法补救）。
  ⚠ 注意两处是**双胞胎**（同一段注释自己说"与 daemon._record_trade_memory 同源"）⇒ 准则 17：**两处都要改**。
- **(B) 若选择接受**：触发条件应写成 **`n_buy >= 5` 或 `regime != 熊市`**，
  ⛔ 不要再写成"结构性为空"（该措辞已被实测推翻）。
- **另立项两个（不在 P9 内，但同批被本报告量化）**：
  1. `trading_daemon.py:1231-1232` 的默认名 `"momentum"` 把**无名 BUY** 送进死名单（候选③）。
  2. `orchestrator.py:1973/1984` 的阈值口径错配（候选⑥）。
