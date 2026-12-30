# DeepSeek 咨询（2026-10-07）：`T7` 残余 —— `global_state.panic_mode` 零生产写者怎么落

> ⚠ 提问**不含**账本正文全文、⛔ 不含凭据、⛔ 不含用户数据；只含路径:行号 + 逐字短引文。
> ⚠ 本份的**外部文献腿是断的**（见提问 §4）⇒ 结论**不依赖**外部检索。

## 我的提问（全文）

> # T7 咨询（2026-10-07）：`global_state.panic_mode` 零生产写者 ⇒ 残余怎么落
> 
> ## 0 你要给我什么
> 
> 1. **一个**处置（⛔ 别给「视情况」）。
> 2. 若选接线：**最小安全落地形状**（改哪一处、凭什么顺序）。
> 3. **怎么自证它真的生效**（本仓准则「接线 ≠ 生效」；今天系统「只产信号不下单」，我担心接完线也看不见差别 ⇒ 怎么排除「接了但没生效」）。
> 4. ⭐ 指出我下面**哪一条事实用错了**（我宁可你驳我）。
> 
> ## 1 一手事实（本会话实测；路径:行号）
> 
> - `src/agent/risk_manager.py:356` `RiskManager.check_market_breadth`。`:393-409` 取窗 =
>   `SELECT date FROM stock_daily WHERE date<=? GROUP BY date ORDER BY date DESC LIMIT 3`
>   （**数据里真实存在的交易日**）；`:411-414` `panic = len(results)>=2 and days_below>=2`。
>   `:418` `global_state.panic_mode = bool(panic)` —— docstring(`:365-368`) 自陈本函数是
>   `panic_mode` 的**唯一写者**，且**双向写**（True/False）。
> - **零生产调用者**：全仓唯一调用方 = `scripts/_test_lastmile.py:35`。
>   （判据：`grep -rn "check_market_breadth" --include=*.py .`）
> - 读者两处（live）：`src/agent/trading_daemon.py:748-754`（`_tick` 内；`_tick` 定义 `:445`，
>   由 `:423` 的循环调）—— `if global_state.panic_mode:` → `logger.warning(...)` →
>   `self._status["status"]="panic_mode_blocked"` → `return`。
>   **紧接着 `:756` 是同形状的 `safe_mode` 早退。**
> - ⭐ `src/agent/trading_daemon.py:847` = `self._check_all_stop_loss()`，**在 `_tick` 的最末尾**；
>   `_check_all_stop_loss`(`:3173`) 内部调 `_check_stop_loss_portfolio_sqlite`(`:3210`)。
>   ⇒ **那两处早退会把止损整段跳过**（`:754` 的 `return` 在 `:847` 之前）。
> - `src/agent/orchestrator.py:215` 逐字自陈 `# True = data stale, only allow SELL/平仓` ——
>   ⚠ 而**同一个早退形状**同时挡掉 SELL ⇒ 注释与实现不一致。⚠ 这一半是**活缺陷**：
>   `safe_mode` 是活的（`orchestrator.py:780` / `:813` 写它）。
> - `src/agent/trading_daemon.py:1653` 逐字 `# ── 组合回撤熔断: 只挡买入(卖出降险放行), 与 panic_mode 互补 ──`
>   ⇒ 作者把「回撤熔断 = 只挡买入」与「panic_mode = 全冻」当**互补**的两层
>   ⇒ ⚠ 「全冻」看起来是**有意**的，⛔ 不是笔误。
> - `src/agent/hunter_strategy.py:126` `if global_state.safe_mode or global_state.panic_mode:` → `_set_defensive`。
>   ⚠ 但 `:84 RECORD_ONLY_AGGRESSIVE = True` ⇒ hunter **恒** defensive
>   ⇒ 接线对 hunter **零变化**。
> - 今天的世界：`src/simulation/paper_broker.py:27 FAST_TRACK_READ_ONLY = True`
>   （`:25` 注释：恢复快轨交易须改代码）⇒ 两账户**只产信号、不下单**。
>   ⇒ ⭐ **接线后今天唯一可观测的变化** = `_tick` 在恐慌日**整段早退**
>   （`status="panic_mode_blocked"` + 一行 warning + 跳过扫描 / 随机探索 / 止损）。
> - 回归锁：`tests/test_t7_breadth_window_is_trading_days.py` **6 passed**（本会话实跑）。
>   「只能置 True、全仓无写回 False」那条单向闩锁**已修**。
> 
> ## 2 我的思考（五步流程第一步）
> 
> - T7 原缺陷的两半（① 格式不匹配 ⇒ 恒触发；② 单向闩锁）**都已修**。残余 = **死闸**
>   （读者活、写者缺）。
> - 接线**不是**「让一个坏东西变好」，而是**把一个从没跑过的风控打开**。今天它不会有任何
>   用户可见效果（不下单）⇒ 接线 = 把风险留到「将来有人把 `READ_ONLY` 关掉」那一刻集中暴露。
> - 我不喜欢的形状：`panic` 早退**含止损**。理由不是「我觉得」，而是**两条本仓自证**：
>   ① 同文件的回撤熔断逐字「只挡买入（卖出降险放行）」；
>   ② `orchestrator` 的 `safe_mode` 自称「only allow SELL」而实现挡 SELL。
>   ⇒ 「降险退出不该被风控挡」这条原则在本仓**已经写了两遍**，只有 `panic` 这一处没照做。
> - 但我**不确定**该不该现在动它：动 = 改交易路径行为；不动 = 留一颗「接线时顺手带出」的雷。
> 
> ## 3 候选
> 
> - **A** 接线**原样**（`panic` ⇒ 全冻，含止损）。
> - **B** 接线 + 把「保护性退出」提到早退**之前**（把 `_check_all_stop_loss()` 移到
>   `panic/safe` 判断之前），使 `panic`/`safe` 只挡新开仓与常规交易，⛔ 不挡降险退出。
> - **C** 不接线：把 `panic_mode` 当**已废弃闩锁**处置（连两个读者分支一起），
>   保持「零写者」但**显式**化。
> - **D** 接线但把判据**显式改成「只挡买入」**（与 `:1653` 回撤熔断对齐）；
>   与 B 的差别是**改读者**而不是**改顺序**。
> 
> 请给：**一个**选择 + 落地形状 + 自证判据；并回答
> 「`safe_mode` 那半（注释自称 only allow SELL、实现挡 SELL）算不算**另一个**决定，
> 该不该和 T7 一起做」。
> 
> ## 4 我明确【未核】（⛔ 别当依据）
> 
> - **外部文献腿【断】**：`wigolo` search 引擎池 **healthy 1/5**（DuckDuckGo / Wikipedia 软超时、
>   Marginalia 429、榜首回的是词典噪声）；Wikipedia 经 `curl` 与 `wigolo fetch` **两路皆超时**
>   （`http=000`）；`investor.gov` 403。
>   ⇒ ⭐ 「熔断 / 恐慌闸的通行设计是否允许退出单」**我没有任何外部依据**。
>   你若知道行业 / 交易所通行做法，**请直接说**，并标明那是你的知识、⛔ 不是本次检索结果。
> - `panic_mode` **历史上从未被生产写入**（由「零写者」必然推出）
>   ⇒ 它**从未在生产触发过**，⛔ 我没有运行期实证。
> 
> ## 5 约束
> 
> - 本项落在 `MECH_FROZEN` 第 4 次解冻面（`docs/anchor/slices.json` S1 的 `T7`）
>   ⇒ 机制 / 生产改动**已授权**；⛔ 不写其它生产库。
> - 本仓现状：两账户只产信号不下单（`FAST_TRACK_READ_ONLY=True`）。

### 结论（`content`）

选 **B**：接线 + 把保护性退出提到 `panic/safe` 早退之前。  
不做 A（把未验证的 `panic` 全冻闸打开且继承“挡止损”错误），不做 C（静默废弃与 `:1653` 互补设计冲突，且不修 `safe_mode` 挡止损的活缺陷），不做 D（要重构 `_tick` 的买/卖分流，改动大于收益）。

## 1. 最小安全落地形状

改 **一处主路径**：`src/agent/trading_daemon.py` 的 `_tick`。  
顺序必须是：

1. 在 `_tick` 内、已有价格/仓位更新之后；
2. 在原 `if global_state.panic_mode:` 之前；
3. 先调用生产写者：`self.risk_manager.check_market_breadth()`；
4. 紧接着调用：`self._check_all_stop_loss()`；
5. 再进入原 `if global_state.panic_mode:` / `if global_state.safe_mode:` 早退；
6. 删除 `:847` 原末尾的 `self._check_all_stop_loss()`，避免重复。

伪形状：

```python
# 在原 `if global_state.panic_mode:` 之前

today = datetime.now().strftime("%Y-%m-%d")
if getattr(self, "_last_breadth_check_date", None) != today:
    self.risk_manager.check_market_breadth()
    self._last_breadth_check_date = today
    logger.info("market breadth checked: panic_mode=%s", global_state.panic_mode)

# 保护性退出优先于任何风控闸
self._check_all_stop_loss()

if global_state.panic_mode:
    ...
    return

if global_state.safe_mode:
    ...
    return
```

若 `TradingDaemon` 当前没有 `self.risk_manager`，只在 `__init__` 注入一次 `RiskManager()`；不要在 `_tick` 里每次 new。

为什么这个顺序：  
先让写者落地 `global_state.panic_mode`，再让止损/保护性退出执行，最后才让 `panic/safe` 决定是否阻止常规扫描、随机探索和新开仓。这样 `panic/safe` 仍然可以挡常规交易，但不挡降险退出。

## 2. 怎么自证「接线 ≠ 生效」

必须从生产入口 `_tick` 证明，而不是只证明 `check_market_breadth` 单测通过。

### 测试层

加一个集成测试，最好直接调用 `TradingDaemon._tick`：

- 用临时 DB 造出「最近 3 个真实交易日中至少 2 天 breadth 低于阈值」；
- spy `check_market_breadth`、`_check_all_stop_loss`、扫描/随机探索；
- 断言：
  - `check_market_breadth` 确实被 `_tick` 调用；
  - `global_state.panic_mode is True`；
  - `_check_all_stop_loss` 被调用，且调用发生在 `_status["status"]="panic_mode_blocked"` 之前；
  - `_status["status"] == "panic_mode_blocked"`；
  - 扫描/随机探索未被调用；
  - 非恐慌日反向：`panic_mode is False`，不因 panic 早退。

### 运行期

在调用点保留一条**同日一次**的 INFO：

```python
logger.info("market breadth checked: panic_mode=%s", global_state.panic_mode)
```

今天 READ_ONLY 下，用户可见交易不变，但日志可见：

- 每天首次 tick 必出现 `market breadth checked: ...`；
- 若出现 `panic_mode=True`，随后应出现 `panic_mode_blocked` warning/status；
- 如果从没出现日检行 ⇒ 接线没跑；
- 有日检行但没有 blocked ⇒ 写者生效但未触发；
- 有日检行且随后 blocked ⇒ 写者→读者链路生效。

这就把「接了但没生效」和「生效但今天没触发」区分开了。

## 3. 你哪一条事实用错了

你最该撤回的是：

> `orchestrator.py:215` 注释 `only allow SELL/平仓`，而同一个早退形状同时挡掉 SELL ⇒ 注释与实现不一致。

这条不是一手事实，而是跨模块推断。  
`orchestrator.py:215` 是 **orchestrator 层**对 `safe_mode` 的语义承诺；`trading_daemon.py:756` 的 `return` 只证明 **daemon `_tick` 后续被跳过**。要推出“实现挡 SELL”，你必须再证明：SELL/平仓的唯一执行入口就在 `_tick` 这个 `return` 之后，或者 orchestrator 也走同一早退。你当前给的事实链没有证明这一点。

所以：`safe_mode` 那半可能确实是活缺陷，但你现在拿 `orchestrator` 注释去判 `trading_daemon._tick` 早退，证据不成立。

## 4. `safe_mode` 那半算不算另一个决定？

算。  
`safe_mode` 的「only allow SELL/平仓」是产品语义，涉及 orchestrator 与 trading_daemon 的职责边界：到底谁执行 SELL、谁只扫描、谁早退。  
它不应该和 T7 一起顺手改成“允许常规 SELL”。

但 B 里的顺序修复会让 `safe_mode` 也不再挡止损。这不是在改 `safe_mode` 的“允许 SELL”语义，而是在落实一条更底层的原则：**任何风控闸都不该挡保护性退出**。这部分可以和 T7 一起做，因为 T7 接线后 `panic` 会立刻继承同一个错误。

若确认 `safe_mode` 真的在实现层挡掉常规 SELL，那是另一个切片：先查清 SELL/平仓执行路径，再决定是改 `_tick` 的分流、还是改 orchestrator 的注释/语义。不要塞进 T7。

### 推理链（`reasoning_content`）

我们需要回答用户中文问题。需要给一个处置，不能视情况。需要选 A/B/C/D 一个。要最小安全落地形状，改哪一处凭什么顺序。怎么自证生效。指出哪一条事实用错。回答 safe_mode 那半是否另一个决定，该不该和 T7 一起做。

我们需要深入分析。用户给了很多一手事实。需要检查是否有事实错误。我们需要基于代码事实。注意用户问 T7 咨询 2026-10-07。需要选一个。要考虑风险。需要严谨。

首先理解背景：T7 原缺陷：panic_mode 唯一写者 RiskManager.check_market_breadth，零生产调用者。读者在 trading_daemon _tick 早退，跳过扫描/止损。safe_mode 同样早退，但 safe_mode 活写者。orchestrator 注释 True=data stale, only allow SELL/平仓 但实现挡 SELL。组合回撤熔断只挡买入。

候选：
A 接线原样，panic 全冻含止损。
B 接线 + 把保护性退出提到早退之前（_check_all_stop_loss 移到 panic/safe 判断之前），使 panic/safe 只挡新开仓与常规交易，不挡降险退出。
C 不接线，把 panic_mode 当废弃闩锁，连两个读者分支一起，保持零写者但显式化。
D 接线但把判据显式改成只挡买入（与回撤熔断对齐）；与 B 差别是改读者而不是改顺序。

需要选一个。需要判断哪个最安全、最小。今天只产信号不下单，接线无用户可见，只导致 _tick 早退跳过止损。危险：如果接线，一旦 panic_mode 触发，会跳过止损。虽然现在只读，无持仓? paper broker read-only 只产信号不下单，可能没有真实仓位。但将来关闭 READ_ONLY，会出问题。用户担心。B 将保护性退出提前，解决 panic/safe 挡止损。但 B 改动交易路径顺序，影响 safe_mode 行为（活的）立即改变。可能风险：将止损检查提前到所有其他逻辑之前，即使 safe_mode/panic 也运行止损，应该是合理的。但需注意 _check_all_stop_loss 可能依赖 _tick 前序状态？需要检查 trading_daemon 代码。用户未给完整。我们需要从已知事实推断。 _tick 定义 :445，panic 判断 :748-754，safe :756，_check_all_stop_loss :847 末尾。把 _check_all_stop_loss 移到 panic/safe 判断之前，即在 :748 前调用。需要确保不重复调用？如果移动，原 :847 删除。顺序：在 _tick 开头？但 _tick 前面可能更新价格、仓位？需要知道 :445 到 :748 之间做了什么。如果止损依赖价格更新，必须放在价格更新之后，但在 panic/safe 早退之前。最小改动：在 `if global_state.panic_mode:` 前插入 `self._check_all_stop_loss()`，并删除末尾 :847 的调用。这样保护性退出在风控闸之前。但还要考虑 safe_mode 早退。这样 panic/safe 都不挡止损。与 B 一致。

但 B 还使 panic/safe 只挡新开仓与常规交易？实际上 _tick 中早退后跳过扫描/随机探索等，但止损已做。是否只挡买入？可能 _tick 还包含卖出/平仓？需要看。用户说今天唯一可观测变化= _tick 在恐慌日整段早退（status + warning + 跳过扫描/随机探索/止损）。所以 _tick 是交易决策循环。若把止损提前，则 panic 只挡扫描/随机探索，可能包含开仓/常规交易。但 safe_mode 原本挡 SELL？用户说同形状早退同时挡掉 SELL。在 _tick 内可能不直接下单 SELL？但 orchestrator 有 only allow SELL 注释。需要小心。

D：接线但把判据显式改成只挡买入。改读者。如何实现？需要知道 _tick 中如何知道买入 vs 卖出。可能复杂。而且 panic 早退是整段，若只挡买入，需要重构 _tick 允许卖出路径。改动更大。B 是顺序调整，更小。

A：接线原样，风险是 panic 触发时跳过止损。但 panic 写者 check_market_breadth 需要数据里最近 3 个交易日有 >=2 天低于 breadth threshold。如果接线，可能触发。今天只读，但未来关闭后风险。用户明确担心。所以不应 A。

C：不接线，废弃 panic_mode，删除读者分支。这样保持零写者显式化。但 T7 已授权机制改动，接线是目标？T7 原缺陷两半修了，残余死闸。用户问处置。如果选 C，意味着放弃 panic_mode 风险闸。但 `safe_mode` 仍活且挡止损，问题仍在。C 不解决 safe_mode 挡止损。而且 `panic_mode` 可能是有意设计。但零生产写者，从未触发，接线会打开未验证风控。今天只读，接线无可见效果，但为未来埋雷。C 可以避免打开未验证闸，但删除读者分支会改变代码，也许保留 safe_mode。然而 `panic_mode` 在 hunter 也有读者，虽然恒 defensive。删除需改多处。且用户问 T7 残余怎么落。T7 是 panic_mode 零写者。处置 C 是显式废弃。但约束 MECH_FROZEN 第4次解冻面 T7，机制/生产改动已授权。可能期望接线？但需要选最安全。

需要权衡：B 接线 + 顺序调整。它既打开风控，又修复保护性退出被挡的问题。但 B 改动了 safe_mode 行为（活），立即影响生产：即使 safe_mode 触发，止损仍运行。这可能是好事，但也是生产行为改动，超出 T7 接线？T7 授权机制/生产改动已授权。但 safe_mode 那半用户问是否另一个决定，该不该一起做。B 会把 safe_mode 也一起改（因为顺序提到 panic/safe 之前）。用户问 safe_mode 那半算不算另一个决定，该不该和 T7 一起做。我认为 safe_mode 注释与实现不一致是另一个缺陷，不应与 T7 捆绑？但 B 会一起改变 safe_mode 对止损的阻挡。这是否可接受？B 的描述：把 `_check_all_stop_loss()` 移到 `panic/safe` 判断之前，使 `panic`/`safe` 只挡新开仓与常规交易，不挡降险退出。这就改变了 safe_mode 的行为。用户问 safe_mode 那半算不算另一个决定，该不该和 T7 一起做。如果选 B，等于一起做。但用户要求一个选择，且回答 safe_mode。也许可以说：safe_mode 的“注释 vs 实现”是另一个决定，但“保护性退出不应被任何风控闸挡”是同一个根因，应在 T7 接线时用同一处顺序修复，因为如果不修，T7 接线会立即继承活缺陷。但 safe_mode 的“是否允许 SELL”具体语义（注释 only allow SELL）是另一个产品决定，不应在 T7 里顺手改 orchestrator 注释或卖出逻辑。B 只保证止损不被挡，不改变 safe_mode 是否允许 SELL 的其余行为。需要区分。

但 B 中把 `_check_all_stop_loss()` 提前，safe_mode 早退仍会挡后续的卖出逻辑（如果 _tick 中有常规卖出）。所以 safe_mode 注释“only allow SELL”仍不一致，因为早退挡了 SELL。B 只挡新开仓与常规交易？实际上 B 让止损先执行，但 safe_mode 早退后，常规 SELL 仍被挡。如果 _tick 中有常规卖出（非止损），safe_mode 仍挡 SELL。所以 safe_mode 注释不一致仍未完全修复。B 只确保保护性退出（止损）不被挡。用户问 safe_mode 那半算不算另一个决定，该不该和 T7 一起做。答案：算另一个决定；不应在 T7 里改 safe_mode 的“only allow SELL”语义/注释，但应在 T7 接线时用同一个顺序修复让所有风控闸不挡保护性退出。这样区分。

但候选 B 明确“使 panic/safe 只挡新开仓与常规交易，不挡降险退出”。这已经是改变 safe_mode 行为（对止损）。但它不解决 safe_mode 挡常规 SELL。所以 safe_mode 的注释问题仍存在。但保护性退出优先是跨风控原则。

需要确定选择。B 似乎最合理。但也要考虑是否现在接线。用户指出接线今天不会有用户可见效果，只会把风险留到未来。B 接线+顺序修复可以在今天无交易时安全落地，并通过测试证明。今天只读，接线后 panic 触发时 _tick 会早退，但止损已提前，且无持仓，所以无副作用。但接线后，如果 `check_market_breadth` 生产调用加入，需要确保它被正确调用。零生产调用者，需要接线。改哪一处？需要在生产流程中调用 `RiskManager.check_market_breadth`。哪里？可能是 trading_daemon 的 _tick 开头？或 orchestrator？需要最小安全落地形状。用户说唯一调用方是 scripts/_test_lastmile.py。我们需要找到生产合适调用点。从已知：RiskManager.check_market_breadth 是方法。trading_daemon 有 RiskManager 实例？需要检查。但用户未提供。需要推断。在 trading_daemon 中可能 `self.risk_manager`。或者 orchestrator 中。调用应该每 tick 或每日？check_market_breadth 查数据库，使用日线。应该每天/每 tick 更新。最小安全：在 `_tick` 的最开头（或价格更新后、风控判断前）调用 `self.risk_manager.check_market_breadth()`。但要避免频繁 DB 查询？可以加缓存，但最小改动。需要知道 `_tick` 中是否已有 RiskManager。用户说读者两处 live：trading_daemon _tick 内。写者 RiskManager。可能 trading_daemon 有 `self.risk_manager`。需要确认。未给。可以建议在 `_tick` 中 panic 判断之前调用 `self.risk_manager.check_market_breadth()`，如果 `self.risk_manager` 存在。但如果命名不同？需要搜索。用户只给 grep 结果。我们可以说“在 `trading_daemon._tick` 进入风控判断前，调用已有的 `RiskManager` 实例（按仓内现有命名，通常是 `self.risk_manager`；若没有则实例化一次）”。但最小安全落地形状需要具体。或许 orchestrator 有 RiskManager。需要从上下文。

`src/agent/risk_manager.py` 有 RiskManager 类。`trading_daemon.py` 可能导入并实例化。用户提到 `global_state.panic_mode`。`orchestrator` 写 safe_mode。`trading_daemon` 读 panic/safe。也许 `TradingDaemon` 有 `self.risk_manager`。我们可假设。但需要自证。可以设计调用点：在 `_tick` 内、`if global_state.panic_mode:` 之前调用 `self.risk_manager.check_market_breadth()`。由于 `check_market_breadth` 自己会写 `global_state.panic_mode`，然后紧接着读取。顺序：先更新恐慌状态，再做止损保护性退出，再检查 panic/safe 早退。等等 B 要求把 `_check_all_stop_loss` 移到 panic/safe 判断之前。那接线调用 `check_market_breadth` 应放在哪里？顺序很关键：
1. 更新市场价格/仓位？需要确保止损用最新价格。
2. 调用 `check_market_breadth()` 更新 `panic_mode`。
3. 调用 `_check_all_stop_loss()` 做保护性退出。
4. 然后检查 `if global_state.panic_mode:` 早退。
5. 再检查 `safe_mode` 早退。
6. 原末尾 `_check_all_stop_loss()` 删除。

这样 panic 更新后，保护性退出先执行，再早退。如果止损本身会改变仓位，没问题。但 check_market_breadth 可能频繁 DB 查询。可以加节流（例如每天一次）。最小安全落地形状可能需要加缓存，避免每 tick 查询。但“最小”可能不加缓存，如果 _tick 频率不高？交易 daemon tick 可能秒级/分钟级。查 sqlite 每日线，每次三行，可能可接受？但生产最好缓存。用户要求最小安全落地形状，改哪一处、凭什么顺序。可以建议在 `_tick` 开头（价格更新后）调用，且 `check_market_breadth` 内已经有查询。若担心性能，加“同日只算一次”的 memo，但那是额外改动。最小安全可能是在 `_tick` 内调用。但自证生效需要可观测。

自证判据：今天只读，接后唯一可观测变化 = 恐慌日 _tick 整段早退（status panic_mode_blocked + warning + 跳过扫描/随机探索/止损）。但 B 把止损提前，所以恐慌日不再跳过止损。可观测变化：在恐慌日，日志出现 `panic_mode_blocked` warning，`status` 变 `panic_mode_blocked`，且扫描/随机探索被跳过；同时如果构造持仓，止损检查仍在之前运行（日志/状态）。但今天只读，无持仓，可能看不到止损差异。如何排除“接了但没生效”？

需要设计自证：
- 单元测试：`check_market_breadth` 写 `global_state.panic_mode` 双向 True/False，已有 T7 回归。但接线测试：调用生产入口 `_tick` 或 daemon 后，`global_state.panic_mode` 从 False 变 True（用伪造 DB 使最近 3 交易日有 >=2 天低于阈值）。
- 生产/集成测试：用 paper broker read-only，在 `_tick` 前后断言 `global_state.panic_mode` 变化，并断言 `_status["status"]=="panic_mode_blocked"` 与 warning 日志。因为即使不下单，早退路径可观测。
- 排除“接了但没生效”：需要看 `_tick` 是否真实调用了写者。可以在 `check_market_breadth` 打一个一次性 INFO 日志或设置 `last_breadth_check` 时间戳，或者测试里 monkeypatch spy 调用。但生产自证不能只靠测试。用户担心接完线看不见差别。可以加一个只读可观测信号：`global_state.panic_mode` 在状态输出中？或者 `_status` 中记录 `panic_mode`？但最小改动？或许已有 `_status`。可以建议在 `_tick` 进入 panic 分支时 warning 包含 `panic_mode` 来源。但若没触发，无法知道是否运行。可加一次 `logger.info` 当 `check_market_breadth` 返回时（节流），或记录 `last_panic_check_date`。但这增加改动。自证可以用现有：在恐慌日触发时 warning。如果长期不触发，无法确认。为排除“接了但没生效”，可以主动构造恐慌日数据或测试环境，在 `scripts/_test_lastmile.py` 扩展为调用生产 `_tick` 并断言。生产今天只读，可以手动运行一个诊断脚本，让 `check_market_breadth` 写 True，然后调用 `_tick`，观察日志和 status。但这不在生产路径？需要。

用户要求“怎么自证它真的生效（本仓准则「接线 ≠ 生效」；今天系统「只产信号不下单」，我担心接完线也看不见差别 ⇒ 怎么排除「接了但没生效」）”。所以需要给出可操作验证：
1. 单测/集成测试：在 `tests` 中添加/修改测试，直接调用 `TradingDaemon._tick` 或 `_tick` 内风控段，使用临时 sqlite，插入最近 3 个交易日中 2 天低于阈值，断言 `_tick` 后 `global_state.panic_mode is True` 且 `_status["status"]=="panic_mode_blocked"`，并且 `_check_all_stop_loss` 被调用（通过 spy）且在 panic 分支之前。再插入不满足数据，断言 `panic_mode is False` 且 `_status` 不因 panic 改变。
2. 运行期可观测：在 `_tick` panic 分支的 warning 中保留，并确保 `_status` 可被 API/日志读取。今天只读，如果看到 `status="panic_mode_blocked"` 就证明读者生效；但要证明写者被调用，需要在 `check_market_breadth` 调用点加一个轻量运行期标记，例如 `global_state.last_panic_check_at` 或 `_status["panic_check"]`。但用户不想改太多？可以建议在 `check_market_breadth` 返回时写 `global_state.last_panic_check_date = date` 和 `last_panic_mode = panic`。或者既然 `check_market_breadth` 已经写 `panic_mode`，只要在测试中 spy 调用即可。生产自证：主动把 `FAST_TRACK_READ_ONLY` 保持 True，注入/等待一个真实恐慌日？不能等待。可以手动运行 `python -c` 调用 daemon 的 `_tick` 一次，并查询 `global_state.panic_mode` 与日志。但这需要知道如何构造。

可能更好：在接线点加“调用证据”：`logger.info("breadth check: panic_mode=%s", global_state.panic_mode)` 节流到每天一次。这样生产日志每天出现一次，证明写者被调用；当 panic_mode 变 True，随后出现 panic_mode_blocked warning。若没有每天日志，说明接线没生效。这符合本仓准则。但增加日志是生产改动，安全。最小自证形状：在 `_tick` 调用 `check_market_breadth` 后，如果当天首次检查，记录 `logger.info("market breadth panic_mode=%s", global_state.panic_mode)`。这可以排除“接了但没生效”。但用户要求“最小安全落地形状”，可能日志算额外。可以建议自证判据包括：`check_market_breadth` 内已有 docstring，但未记录。我们可以建议加一个 `global_state` 时间戳。但不确定 `global_state` 结构。

需要指出用户哪一条事实用错了。用户给了很多事实。需要找错。可能错误：`src/agent/orchestrator.py:215` 逐字自陈 `# True = data stale, only allow SELL/平仓` —— 而同一个早退形状同时挡掉 SELL ⇒ 注释与实现不一致。但用户说“同一个早退形状”可能指的是 `trading_daemon.py:756` safe_mode 早退。但 `orchestrator.py:215` 的注释是关于 `global_state.safe_mode` 的语义。`safe_mode` 写者在 orchestrator.py:780/:813。读者在 trading_daemon.py:756。orchestrator 注释说 safe_mode True = data stale, only allow SELL/平仓。但 trading_daemon 的早退是 `if global_state.safe_mode: ... return`。它确实挡掉 _tick 后续，可能包括 SELL。但有没有可能 _tick 早退之前已经处理了 SELL？需要看 `_tick` 中 safe_mode 判断在 :756，之前 :748 panic。如果 :756 早退，它后面的扫描/随机探索/止损被跳过。但 SELL 可能在更早？用户说“同一个早退形状同时挡掉 SELL”。如果 _tick 内的 SELL 逻辑在 :756 之前？不确定。但 orchestrator 的注释“only allow SELL/平仓”可能指的是 orchestrator 层面的交易决策，而不是 trading_daemon._tick。`safe_mode` 读者可能在 orchestrator 中也有，允许 SELL。用户说“同一个早退形状同时挡掉 SELL”可能不准确，因为 orchestrator 注释不是关于 trading_daemon._tick 的早退，而是关于 orchestrator 中 safe_mode 的处理。需要检查。用户给的事实：`src/agent/orchestrator.py:215` 逐字自陈 `# True = data stale, only allow SELL/平仓` —— ⚠ 而同一个早退形状同时挡掉 SELL ⇒ 注释与实现不一致。⚠ 这一半是活缺陷：safe_mode 是活的（orchestrator.py:780 / :813 写它）。这里可能错误：`orchestrator.py:215` 的注释可能说的是 orchestrator 中 `safe_mode` 的语义，但 `trading_daemon.py:756` 的早退不一定挡掉 orchestrator 的 SELL 逻辑，因为 orchestrator 可能独立运行。`trading_daemon._tick` 可能负责扫描/开仓，而 orchestrator 负责执行 SELL？需要知道架构。但用户说“同一个早退形状同时挡掉 SELL”。如果 `_tick` 内有 SELL，可能。但 orchestrator 注释不是 `_tick` 的。需要判断哪个事实用错。

用户要求“⭐ 指出我下面哪一条事实用错了（我宁可你驳我）。” 可能用户故意埋了一个错误。我们需要找。

候选错误：
1. `src/agent/trading_daemon.py:847` = `self._check_all_stop_loss()`，在 `_tick` 的最末尾；`_check_all_stop_loss`(:3173) 内部调 `_check_stop_loss_portfolio_sqlite`(:3210)。⇒ 那两处早退会把止损整段跳过（`:754` 的 `return` 在 `:847` 之前）。这个事实看起来正确。但 B 移动需要确认 `_check_all_stop_loss` 是否依赖 `_tick` 之前的执行？可能不会。但“最末尾”意味着如果 panic/safe 早退，确实跳过。正确。

2. `src/agent/orchestrator.py:215` 逐字自陈 `# True = data stale, only allow SELL/平仓` —— 而同一个早退形状同时挡掉 SELL ⇒ 注释与实现不一致。这里可能错误：`orchestrator.py:215` 的注释可能不是 `safe_mode` 的定义，而是 `panic_mode`？用户说 `safe_mode` 是活的（orchestrator.py:780 / :813 写它）。需要检查行号。没有代码。可能 `orchestrator.py:215` 实际是 `global_state.safe_mode` 的注释。但 `trading_daemon.py:756` 的 `safe_mode` 早退可能只挡 `_tick` 的“自动扫描/开仓”，而 orchestrator 中的 SELL 由其他路径执行，不受 `_tick` 早退影响。所以“同一个早退形状同时挡掉 SELL”可能不成立。但用户说“同一个早退形状”可能指 `_tick` 内 `safe_mode` 早退。如果 `_tick` 内有 SELL 逻辑，则挡。但 orchestrator 注释是另一个模块的承诺。需要知道 `_tick` 是否执行 SELL。从 `hunter_strategy` 看，`_tick` 可能调用 hunter 扫描，产生信号，可能包含卖出。paper_broker read-only 只产信号。所以 `_tick` 可能负责产生信号，包括 SELL。早退会跳过整个扫描，包括 SELL 信号。因此注释“only allow SELL”在 orchestrator 层面可能仍成立？因为 orchestrator 可能有独立的风险管理/执行。不能确定。

3. `src/agent/hunter_strategy.py:126` `if global_state.safe_mode or global_state.panic_mode:` → `_set_defensive`。⚠ 但 `:84 RECORD_ONLY_AGGRESSIVE = True` ⇒ hunter **恒** defensive ⇒ 接线对 hunter **零变化**。这里可能错误：`RECORD_ONLY_AGGRESSIVE = True` 是否意味着 hunter 恒 defensive？可能 `RECORD_ONLY_AGGRESSIVE` 只是记录模式，不改变 defensive 状态？需要看代码。用户说 `:84 RECORD_ONLY_AGGRESSIVE = True`。如果常量为 True，可能在 `hunter_strategy` 中 `_set_defensive` 被调用无论状态，或者 aggressive 被记录为 True 但实际策略仍 aggressive？名字“RECORD_ONLY_AGGRESSIVE”可能意味着只记录 aggressive，不实际开仓？需要检查。可能用户误判：`RECORD_ONLY_AGGRESSIVE=True` 表示“只记录，不下单”的 aggressive 模式，hunter 可能仍然会在 safe/panic 时进 defensive，但平时 aggressive 信号仍产生？用户说恒 defensive，接线对 hunter 零变化。这可能错误。因为如果 `RECORD_ONLY_AGGRESSIVE` 控制的是是否实际执行 aggressive，而不是 `_set_defensive` 的状态。`hunter_strategy.py:126` 的 if 仍会改变 defensive 状态。但若平时已经 defensive，确实零变化。需要看上下文。`RECORD_ONLY_AGGRESSIVE = True` 可能只是说 aggressive 模式只记录，不实际交易，但 hunter 的状态可能不是 defensive。用户断言“hunter 恒 defensive”可能错误。如果常量 True，可能 `_set_defensive` 在初始化时被调用，但之后可以切换？不确定。

4. `src/simulation/paper_broker.py:27 FAST_TRACK_READ_ONLY = True` ⇒ 两账户只产信号、不下单。可能错误：FAST_TRACK_READ_ONLY 只影响 fast track，不一定两个账户都不下单。用户说两账户只产信号不下单。可能另有账户？但用户明确。可能不是错误。

5. `panic_mode` 历史上从未被生产写入（由零写者必然推出）⇒ 它从未在生产触发过。正确。

6. `safe_mode` 是活的（orchestrator.py:780 / :813 写它）。可能写的是 `safe_mode`？需要检查。可能 `orchestrator.py` 写的是 `global_state.safe_mode = True` 在某些错误时，但重置为 False 吗？可能单向？如果 safe_mode 只置 True 无 False，那它也是闩锁？但用户说活的。也许有写 False。不确定。

7. `src/agent/trading_daemon.py:1653` 逐字 `# ── 组合回撤熔断: 只挡买入(卖出降险放行), 与 panic_mode 互补 ──` ⇒ 作者把「回撤熔断 = 只挡买入」与「panic_mode = 全冻」当互补的两层 ⇒ ⚠ 「全冻」看起来是有意的。这个推断可能错误：注释说“与 panic_mode 互补”可能只是说回撤熔断只挡买入，而 panic_mode 可能全冻，但“互补”不一定表示作者有意让 panic 全冻含止损。但看起来合理。

用户要求指出哪一条事实用错。也许最可能是：`orchestrator.py:215` 注释“only allow SELL/平仓”与 `trading_daemon.py:756` 早退挡 SELL 不是同一个模块，不能直接比较。或者 `safe_mode` 早退并不挡 `orchestrator` 的 SELL，因为 orchestrator 可能在其他路径执行。用户说“同一个早退形状同时挡掉 SELL”可能是错误。需要更具体。

让我们从代码结构推断：`trading_daemon.py` 的 `_tick` 是交易守护进程的 tick。它可能负责：更新状态、检查 panic/safe、扫描机会、随机探索、止损。`orchestrator.py` 是另一个模块，可能负责协调策略/订单。`safe_mode` 写者在 orchestrator。`trading_daemon` 读 `global_state.safe_mode`。如果 `safe_mode` 为 True，`_tick` 早退，跳过扫描和探索。但 `orchestrator` 可能有自己的循环，独立于 `_tick`，允许 SELL。所以 `orchestrator.py:215` 注释可能描述的是 orchestrator 的行为，而 `trading_daemon._tick` 的早退可能只挡 `trading_daemon` 的自动交易，不挡 orchestrator 的 SELL。因此“注释与实现不一致”这一条可能用错。用户说“同一个早退形状”可能指 `_tick` 中 panic 和 safe 早退形状相同，但 orchestrator 注释不是 `_tick` 的读者。需要确认。

但用户说“读者两处（live）：`src/agent/trading_daemon.py:748-754`（`_tick` 内）... 紧接着 `:756` 是同形状的 `safe_mode` 早退。”然后“`src/agent/orchestrator.py:215` 逐字自陈 `# True = data stale, only allow SELL/平仓` —— ⚠ 而同一个早退形状同时挡掉 SELL ⇒ 注释与实现不一致。” 这里“同一个早退形状”指 `trading_daemon.py:756` 的 safe_mode 早退与 orchestrator 注释。但 `orchestrator.py:215` 注释可能是在 orchestrator 中读取 `safe_mode` 时写的，而不是关于 trading_daemon 的早退。如果 orchestrator 在收到 `safe_mode` 时允许 SELL，而 trading_daemon 早退只影响自动扫描，那么不矛盾。所以用户可能用错了模块边界。

另一个可能的错误：`_check_all_stop_loss()` 在 `_tick` 最末尾，但 `_check_all_stop_loss` 可能也在其他地方被调用（例如 orchestrator 或独立定时器），所以 panic 早退不一定整段跳过止损。用户说“内部调 `_check_stop_loss_portfolio_sqlite`”。如果 `_check_all_stop_loss` 只在 `_tick` 末尾，那么早退跳过。但也许有独立止损监控。需要 grep `_check_all_stop_loss` 调用。用户未给。可能唯一调用在 `_tick` 末尾。用户说 `:847 = self._check_all_stop_loss()`，在 `_tick` 最末尾。可能正确。

另一个错误：`FAST_TRACK_READ_ONLY = True` ⇒ 两账户只产信号、不下单。但 `FAST_TRACK_READ_ONLY` 可能只影响 fast track 账户，另一个账户可能实盘？用户说两账户。可能不是错误。

另一个错误：`panic_mode` 是 `check_market_breadth` 唯一写者，且双向写。但 `global_state` 可能在其他地方初始化 `panic_mode=False`，或者有 reset。用户说 docstring 自陈唯一写者。可能正确。

另一个错误：`check_market_breadth` 的窗口取 `SELECT date FROM stock_daily WHERE date<=? GROUP BY date ORDER BY date DESC LIMIT 3`（数据里真实存在的交易日）；`:411-414` `panic = len(results)>=2 and days_below>=2`。但“数据里真实存在的交易日”可能不是最近 3 个交易日，而是 `stock_daily` 中存在的日期，可能包含未来？`date<=?` 所以不会未来。但可能缺少某些交易日。正确。

另一个错误：`panic = len(results)>=2 and days_below>=2`。如果 `results` 是日期列表，`len(results)>=2` 和 `days_below>=2` 冗余？不一定。如果只有 2 个交易日且都低于阈值，panic True。如果 3 个交易日中 2 个低于，True。正确。

另一个错误：`days_below` 计算可能基于 `market_breadth` 表？不确定。

用户要求“⭐ 指出我下面哪一条事实用错了”。也许只有一条。可能他们期望我们识别：`orchestrator.py:215` 的 `safe_mode` 注释与 `trading_daemon.py:756` 早退不是同一层，不能断定挡 SELL；或者 `hunter_strategy` 的 `RECORD_ONLY_AGGRESSIVE=True` 不等于 hunter 恒 defensive。我们需要选择最可能且可证明的。

从用户文本看，他们强调“今天唯一可观测变化 = `_tick` 在恐慌日整段早退（status + warning + 跳过扫描 / 随机探索 / 止损）”。但紧接着他们又说“接线后今天唯一可观测的变化 = _tick 在恐慌日整段早退 ... 跳过扫描 / 随机探索 / 止损”。如果选 B，接线后不再跳过止损，所以“唯一可观测变化”在 B 下不成立。但这是他们在候选之前的思考，可能不是事实错误，而是假设。他们问“哪一条事实用错了”。也许错误是：`FAST_TRACK_READ_ONLY=True` ⇒ 两账户只产信号、不下单。但 `FAST_TRACK_READ_ONLY` 可能只限制 fast-track 账户，而 `paper_broker` 可能还有其他账户/真实账户。但用户说今天系统只产信号不下单。可能正确。

我们再看候选 B：把 `_check_all_stop_loss()` 移到 `panic/safe` 判断之前。用户说 `_check_all_stop_loss` 在 `_tick` 最末尾。如果移到 panic/safe 之前，那么 panic/safe 早退不再跳过止损。但 `_check_all_stop_loss` 可能依赖于 `_tick` 前面执行的“更新持仓价格”等。如果移到 panic 判断之前，仍然在那些更新之后吗？需要知道 :748 之前有什么。如果 :445 到 :748 包括更新价格、检查止损所需数据，那么移到 :748 前安全。如果 `_check_all_stop_loss` 需要 :748 之后的某些准备，则不行。但通常止损检查应在价格更新后。用户说 `_check_all_stop_loss` 在 `_tick` 最末尾，意味着它可能依赖前面所有逻辑。但止损通常独立。需要验证。最小改动可以放在 `if global_state.panic_mode:` 之前，但必须在所有价格更新之后。如果 :748 之前没有价格更新，可能需要在更合适位置。但根据用户描述，早退在 :748，止损在 :847，中间有扫描/随机探索等。价格更新可能在 :445 到 :748 之间。所以放在 :748 前合理。

现在选择。我认为 B 是最佳。但需要回答 safe_mode 那半。需要明确：safe_mode 注释与实现不一致是另一个决定，不应和 T7 一起做“改注释/改 SELL 语义”；但“保护性退出优先于风控闸”应在 T7 接线时一起做，因为它不是 safe_mode 专属，而是所有早退闸的顺序修复。或者可以选 D？D 是接线但把判据显式改成只挡买入。D 与 B 差别是改读者而不是改顺序。D 可能更符合注释？但 D 需要区分买入/卖出，复杂。B 更小且安全。所以选 B。

但需要小心：B 改变了 `safe_mode` 的行为（止损不再被挡），这可能是生产行为改变。用户问 safe_mode 那半算不算另一个决定，该不该和 T7 一起做。我们可以说：算另一个决定，但可以且应该一起做“顺序修复”，因为活缺陷 safe_mode 已经会挡止损；如果 T7 接线而不修，panic 会继承同一个错误。但 safe_mode 的“only allow SELL”注释与实现不一致（常规 SELL 被挡）是另一个决定，不应在 T7 里偷偷改。需要单独 ticket/切片，先决定 safe_mode 到底应该只允许 SELL 还是也挡 SELL。B 只保证保护性退出（止损）不被任何闸挡，不声称 safe_mode 允许常规 SELL。这区分了。

现在需要构建最小安全落地形状：
- 在 `trading_daemon.py` 的 `_tick` 内，风控判断之前调用 `self.risk_manager.check_market_breadth()`（或已有实例）。确保生产写者接入。
- 将 `self._check_all_stop_loss()` 从 `_tick` 末尾（:847）移动到 `panic/safe` 判断之前、`check_market_breadth` 之后（或在 `check_market_breadth` 之前？顺序：先更新价格，再更新 panic，再止损，再早退）。为什么顺序：先更新 `panic_mode`，让止损看到最新风控状态？但止损不应依赖 panic。先做止损可确保即使 panic 状态更新后立即早退，保护性退出已执行。`check_market_breadth` 可放在止损之前或之后。如果放在止损之后，止损执行时 `panic_mode` 还是旧值，但止损不依赖它。然后更新 panic，再早退。但自证需要看到 panic 分支。顺序：
  1. 已有价格/仓位更新。
  2. `self._check_all_stop_loss()` 保护性退出。
  3. `self.risk_manager.check_market_breadth()` 更新 `global_state.panic_mode`。
  4. `if global_state.panic_mode: ... return`
  5. `if global_state.safe_mode: ... return`
  6. 其余扫描/随机探索。
  删除末尾的 `_check_all_stop_loss()`。
这样保护性退出在风控闸之前。但 `check_market_breadth` 在止损之后，意味着如果今天有持仓，恐慌日出现时止损已经执行，但 `panic_mode` 可能还未更新。这没关系。但用户希望接线后恐慌日早退可观测。warning 会出现。
  或者顺序：更新 panic -> 止损 -> 早退。这样更直观：先计算风控状态，再执行保护性退出，再根据风控状态决定是否常规交易。这确保止损在早退前，且 panic 状态已更新。如果 `_check_all_stop_loss` 内部也读 `global_state.panic_mode`，可能行为不同。但通常不。可以选：在 `_tick` 进入 `if global_state.panic_mode:` 之前，先 `self.risk_manager.check_market_breadth()`，然后 `self._check_all_stop_loss()`，再进入原 panic/safe 判断。原末尾删除。这样顺序：更新恐慌 -> 保护性退出 -> 风控早退。如果 `check_market_breadth` 需要 DB，可能耗时，但每天一次可缓存。最小改动可以不加缓存，但为了安全，建议在 `check_market_breadth` 内或调用点加“同一交易日只写一次”的节流。为什么？`_tick` 可能高频，每次查 sqlite 三行，可能可接受但浪费。但“最小安全落地形状”可能包括节流，因为生产调用需要避免性能问题。但用户要求改哪一处。我们可以说：在 `_tick` 内调用一次，但 `check_market_breadth` 本身应该做日级 memo（如果还没有）。但用户说 `check_market_breadth` 是唯一写者，可能没有 memo。加 memo 会改 risk_manager。最小：在调用点加 `if global_state.last_breadth_check_date != today:` 但 global_state 可能没有字段。这增加改动。可以建议先不加，因为查 3 行 SQLite 很便宜，且 `_tick` 频率未知。但安全起见，可以加一个 `_last_breadth_check_date` 实例变量在 TradingDaemon。但用户要求最小。我们可提“若 `_tick` 高频，在调用点加同日节流；否则不必须”。但要求一个处置，不要视情况。我们应给确定形状。可以确定：在 `_tick` 内每 tick 调用 `check_market_breadth`，因为 `check_market_breadth` 查询轻量且已有 LIMIT 3。但每 tick 可能几秒，DB 查询可能可接受？不确定。可以接受。

- 删除 `:847` 的 `self._check_all_stop_loss()`，因为已提前。
- 不改 `orchestrator` 注释，不改 `safe_mode` 写入，不改 hunter。这是 T7 单独。

自证：
1. 测试：新增/修改集成测试，构造 `stock_daily` 最近 3 个交易日 2 天 breadth 低于阈值，调用生产 `_tick`（或直接调用 daemon 的 `_tick`）并 spy `check_market_breadth` 与 `_check_all_stop_loss`。断言：
   - `check_market_breadth` 被调用一次；
   - `global_state.panic_mode is True`；
   - `_check_all_stop_loss` 被调用（且在 `panic_mode_blocked` 状态设置之前）；
   - `_status["status"] == "panic_mode_blocked"`；
   - warning 日志包含 panic；
   - 扫描/随机探索未调用（spy）。
   再构造非恐慌日，断言 `panic_mode is False` 且 status 不因 panic 改变。
2. 运行期：今天只读下，保持 `FAST_TRACK_READ_ONLY=True`，在 paper 环境运行 daemon 一个 tick，日志出现 `panic_mode_blocked` 或 `market breadth panic_mode=False` 的日检日志。为了排除“接了没生效”，建议在调用点加一行节流 INFO：`logger.info("breadth check: panic_mode=%s", global_state.panic_mode)` 每个交易日首次。若没有这行，说明写者没被调用；若有且为 True，随后出现 blocked warning，说明接线生效。若担心改代码，可在测试中用 monkeypatch spy 证明生产入口调用。生产自证最好有日志。用户准则“接线 ≠ 生效”，所以加一个可观测证据是合理的。但最小安全落地形状可能不包括日志？可以建议：在 `check_market_breadth` 返回前或调用点加一次 `logger.info`（节流）。这是额外但小。若不加，无法在生产中区分“没触发”和“没接线”。所以应该加。用户要求“怎么自证它真的生效”，所以可以把这个作为自证的一部分。

指出事实错误：
我们需要确定哪一条。我认为最可能的是：`orchestrator.py:215` 的注释与 `trading_daemon.py:756` 早退不是同一个执行路径，不能据此说实现挡 SELL。或者用户说“同一个早退形状同时挡掉 SELL”可能错误。让我再读：`src/agent/orchestrator.py:215` 逐字自陈 `# True = data stale, only allow SELL/平仓` —— ⚠ 而**同一个早退形状**同时挡掉 SELL ⇒ 注释与实现不一致。⚠ 这一半是**活缺陷**：`safe_mode` 是活的（`orchestrator.py:780` / `:813` 写它）。

这里 `orchestrator.py:215` 是 orchestrator 的注释。`trading_daemon.py:756` 是 trading_daemon 的早退。它们是不同模块。`orchestrator` 可能在 `safe_mode` 为 True 时仍然允许 SELL，而 `trading_daemon._tick` 的早退可能只影响 daemon 自己的自动扫描，不影响 orchestrator 的 SELL。因此“注释与实现不一致”可能不成立。用户说“同一个早退形状”可能指 `trading_daemon` 中 panic 和 safe 早退形状相同，但 `orchestrator` 注释不是关于 `trading_daemon` 的。所以这条事实用错了：把 `orchestrator` 对 `safe_mode` 的语义承诺套到 `trading_daemon._tick` 的早退上。

但用户可能反驳：`trading_daemon` 是 live 读者，`safe_mode` 早退挡掉 `_tick` 后续，包括 SELL 信号。但如果 `orchestrator` 独立执行 SELL，则不影响。需要看架构。没有代码，但模块名暗示 orchestrator 是编排器，可能负责执行交易。`trading_daemon` 是守护进程，可能负责监控。`orchestrator` 有 `safe_mode` 写者，可能也有读者。所以很有可能。

另一个可能的错误：`src/agent/hunter_strategy.py:126` `if global_state.safe_mode or global_state.panic_mode:` → `_set_defensive`。⚠ 但 `:84 RECORD_ONLY_AGGRESSIVE = True` ⇒ hunter **恒** defensive ⇒ 接线对 hunter **零变化**。`RECORD_ONLY_AGGRESSIVE=True` 可能不是恒 defensive。这个名字可能意味着“只记录激进模式”，但 hunter 仍可能根据市场状态切换 aggressive/defensive。如果 `RECORD_ONLY_AGGRESSIVE` 只是记录而不是执行，那么 `_set_defensive` 仍会被调用。但“恒 defensive”需要 `_set_defensive` 在初始化时被调用或 `RECORD_ONLY_AGGRESSIVE` 强制。不清楚。可能用户误判。但 `RECORD_ONLY_AGGRESSIVE = True` 字面“只记录激进”并不等于“恒 defensive”。它可能表示所有激进信号只记录不下单，但策略状态仍可能是 aggressive。如果 `hunter_strategy.py:126` 在 panic/safe 时 `_set_defensive`，平时可能 `_set_aggressive`，但 `RECORD_ONLY_AGGRESSIVE` 只影响执行。所以接线对 hunter 可能有变化（从 aggressive 信号变为 defensive 信号），即使不下单，信号类型变化可观测。用户说“接线对 hunter 零变化”可能错误。但用户说“RECORD_ONLY_AGGRESSIVE = True ⇒ hunter 恒 defensive”。这个推断有跳跃。需要看代码。也许 `RECORD_ONLY_AGGRESSIVE` 是 hunter 的一个配置，如果 True，则 hunter 只在 aggressive 模式下记录，不实际交易，但状态仍可能 defensive。所以“恒 defensive”不一定。这个可能是错误。

但用户要求“指出我下面哪一条事实用错了”，可能期望一个明确的。从文本看，他们用“⭐”标记了几个。事实错误可能是“今天唯一可观测变化 = _tick 在恐慌日整段早退（跳过扫描/随机探索/止损）”。如果选 B，接线后止损不再跳过，所以“唯一可观测变化”不包括止损。但这是他们的思考，不是一手事实。他们在一手事实中说“⇒ 那两处早退会把止损整段跳过”。这是事实。但“今天唯一可观测的变化”是推论。可能不是错误。

另一个可能是：`src/agent/trading_daemon.py:847` = `self._check_all_stop_loss()`，在 `_tick` 的最末尾；`_check_all_stop_loss`(:3173) 内部调 `_check_stop_loss_portfolio_sqlite`(:3210)。⇒ 那两处早退会把止损整段跳过（`:754` 的 `return` 在 `:847` 之前）。这个事实正确，但用户说“那两处早退”包括 `safe_mode` 和 `panic_mode`。如果 `_check_all_stop_loss` 也在其他地方被调用，则早退不一定“整段跳过”。但用户说在 `_tick` 最末尾，可能唯一调用。正确。

另一个可能是：`panic = len(results)>=2 and days_below>=2`。如果 `results` 是最近 3 个交易日，`len(results)>=2` 和 `days_below>=2` 可能逻辑错误？如果只有 2 天数据且都低于阈值，panic True。如果只有 1 天数据且低于阈值，panic False。正确。

另一个可能是：`src/agent/orchestrator.py:215` 注释 `# True = data stale, only allow SELL/平仓` 中“平仓”可能指平仓单，不是 SELL。而 `_tick` 早退挡掉的是扫描/随机探索，不是 orchestrator 的平仓。所以不矛盾。

我倾向于指出 `orchestrator.py:215` 注释与 `trading_daemon.py:756` 早退的模块混淆。但需要谨慎：用户说“同一个早退形状同时挡掉 SELL”。如果 `_tick` 内的 SELL 信号是唯一 SELL 来源，那么确实挡。但 `orchestrator` 也可能执行 SELL。没有足够信息。也许更安全的错误是：`hunter_strategy.py:84 RECORD_ONLY_AGGRESSIVE = True ⇒ hunter 恒 defensive`。因为“只记录激进”不等于“恒 defensive”。这是一个逻辑错误。但用户可能知道上下文。我们需要根据代码命名判断。

让我们检查 `hunter_strategy.py` 的可能结构。第 84 行 `RECORD_ONLY_AGGRESSIVE = True`。第 126 行 `if global_state.safe_mode or global_state.panic_mode: _set_defensive`。如果 `RECORD_ONLY_AGGRESSIVE` 是全局常量，它可能控制是否允许 aggressive 模式。如果 True，可能意味着“只记录，不执行 aggressive”，但 hunter 仍可能在非 safe/panic 时调用 `_set_aggressive`。所以不是恒 defensive。用户说“hunter 恒 defensive”可能错误。接线后，如果 `panic_mode` 为 True，hunter 会调用 `_set_defensive`，但如果它平时已经是 aggressive（但只记录），状态会变 defensive，信号行为可能改变。所以“接线对 hunter 零变化”可能错误。这个错误很具体，且基于常量名。值得指出。

但用户说“⚠ 但 `:84 RECORD_ONLY_AGGRESSIVE = True` ⇒ hunter **恒** defensive”。如果 `RECORD_ONLY_AGGRESSIVE = True` 是常量，它可能只是“记录激进”，并不阻止 `_set_aggressive`。除非代码中有 `if not RECORD_ONLY_AGGRESSIVE: _set_aggressive`。用户可能已经检查过，`RECORD_ONLY_AGGRESSIVE=True` 导致 hunter 进入 defensive。我们不知道。但“RECORD_ONLY_AGGRESSIVE”字面是“只记录激进”，不是“只防御”。所以这个推断可疑。

另一个候选错误：`FAST_TRACK_READ_ONLY = True` ⇒ 两账户只产信号、不下单。但 `FAST_TRACK_READ_ONLY` 只影响 fast track，可能另一个账户仍然下单。用户说“两账户只产信号不下单”可能不对。但用户说“今天的世界：`src/simulation/paper_broker.py:27 FAST_TRACK_READ_ONLY = True`（`:25` 注释：恢复快轨交易须改代码）⇒ 两账户**只产信号、不下单**。” 如果 `FAST_TRACK_READ_ONLY` 是 paper_broker 的全局，可能影响所有模拟账户。但名字“FAST_TRACK”暗示只影响快轨。可能错误。但用户说“两账户”，可能他们知道。

需要选择一个错误。也许我们可以回答时指出多个“疑似”，但用户要求“哪一条事实用错了”。可以明确一条，并说其他我不同意。最好选最确定。

让我们分析 `orchestrator.py:215` 注释。行号 215 可能是一个变量定义：
```python
# True = data stale, only allow SELL/平仓
global_state.safe_mode = False
```
在 orchestrator 中。`orchestrator.py:780 / :813` 写它。`trading_daemon.py:756` 读它并早退。`trading_daemon._tick` 是交易守护进程的 tick，可能负责“扫描机会、随机探索、止损”。它可能不负责执行 SELL。`orchestrator` 可能是一个独立的执行器，负责根据信号下单。因此 `safe_mode` 在 orchestrator 中可能确实只允许 SELL/平仓；而 `trading_daemon` 的早退只是阻止 daemon 产生新信号/开仓，不阻止 orchestrator 的 SELL。所以“实现挡 SELL”可能是错误的。这个错误影响候选 B 的理由：如果 safe_mode 早退不挡 SELL，那么“注释与实现不一致”的活缺陷可能不存在。用户说“这一半是活缺陷”。我们需要驳斥。这可能是关键。

但用户说“同一个早退形状同时挡掉 SELL”。如果 `trading_daemon._tick` 是唯一产生 SELL 信号的地方，那么它确实挡。但 `orchestrator` 是 orchestrator，可能负责执行。没有代码，不能确定。但用户说“读者两处（live）：trading_daemon.py:748-754 ... 紧接着 :756 是同形状的 safe_mode 早退。” 这说明 `safe_mode` 在 trading_daemon 中是读者。`orchestrator` 中写 `safe_mode`，但可能也读。如果 orchestrator 读 `safe_mode` 并允许 SELL，那么 trading_daemon 的早退不影响 orchestrator。所以“同一个早退形状同时挡掉 SELL”是把两个模块混为一谈。这个错误很合理。

但用户问“safe_mode 那半（注释自称 only allow SELL、实现挡 SELL）算不算另一个决定”。如果我们指出他们的事实用错，那么 safe_mode 那半可能不是“实现挡 SELL”，而是“trading_daemon 的自动扫描被挡，不一定是 SELL 实现被挡”。那么 safe_mode 那半更应单独调查。我们可以说：你这条事实用错了——`orchestrator.py:215` 的承诺是 orchestrator 层，不是 `trading_daemon._tick` 早退。不能由 `_tick` 早退推出“实现挡 SELL”。要证明实现挡 SELL，必须找到 SELL/平仓的唯一执行路径在 `_tick` 的 `return` 之后，或 orchestrator 也受同一早退影响。你没有给出这个证据。所以这不是已证事实，只是跨模块推断。这样回答。

但用户可能希望我们指出“`hunter_strategy` 恒 defensive”错误。我们可以提及两个吗？用户要求“指出我下面哪一条事实用错了”，可以只指一条，但也可补充其他。为了安全，我们可以说“如果只让我驳一条：`orchestrator` 那条不是一手事实，而是跨模块推断，不能成立；另外 `hunter` 恒 defensive 也要重新核，因为 `RECORD_ONLY_AGGRESSIVE` 不等于恒 defensive。” 但用户要求一条。可以主指 `orchestrator` 那条。

现在需要组织答案。结构：
1. 结论：选 B。
2. 为什么不是 A/C/D。
   - A 会把未验证的 panic 闸打开且继承挡止损错误，未来关 READ_ONLY 时危险。
   - C 废弃太急，且不修 safe_mode 活缺陷；但 panic 是有意互补设计，不应静默废弃。
   - D 改读者为只挡买入，需要重构 _tick 的买入/卖出路径，风险大；且本仓已有回撤熔断只挡买入，panic 作为更高级全冻可保留，只需保护性退出优先。
3. 最小安全落地形状：
   - 在 `trading_daemon.py` `_tick` 内、原 `if global_state.panic_mode:` 之前，按顺序：
     a. 确保在已有价格/仓位更新之后；
     b. 调用生产写者 `self.risk_manager.check_market_breadth()`（若实例名不同，用现有 RiskManager 实例；若没有，构造一次并持有）。这是接线。
     c. 调用 `self._check_all_stop_loss()`（从 `:847` 移动到这里）。
     d. 然后进入原 `if global_state.panic_mode:` / `if global_state.safe_mode:` 早退。
     e. 删除 `:847` 处原调用，避免重复。
   - 顺序理由：先更新 panic 状态，再让保护性退出执行，再让风控闸决定是否做常规扫描/随机探索。这样 panic/safe 只挡新开仓与常规交易，不挡止损。不是改卖出逻辑，不碰 orchestrator 注释。
   - 若 `_tick` 高频，调用点加同日节流：只在 `last_breadth_check_date != today` 时调用，避免每 tick SQLite。但为最小，可先不加；如果加，放 `TradingDaemon` 实例变量。但我们需要确定一个形状。可以建议加节流，因为生产安全。如何加？`if getattr(self, "_last_breadth_check_date", None) != today: self.risk_manager.check_market_breadth(); self._last_breadth_check_date = today`。这改一处。但 `check_market_breadth` 内部用 `date<=?`，参数可能今天。需要知道。可以省略节流，说“若 tick 高频则同日节流，否则直接调用”。但用户要求不要视情况。我们可以定：加同日节流，最小安全。因为生产写者不应每 tick 查。但用户要求“改哪一处”，所以可以具体：在 `_tick` 内加：
     ```python
     today = datetime.now().strftime("%Y-%m-%d")
     if getattr(self, "_last_breadth_check_date", None) != today:
         self.risk_manager.check_market_breadth()
         self._last_breadth_check_date = today
         logger.info("market breadth checked: panic_mode=%s", global_state.panic_mode)
     self._check_all_stop_loss()
     if global_state.panic_mode: ...
     ```
     然后删除 :847。这改一处（_tick），加一个实例变量。但 `check_market_breadth` 可能使用交易日，不是自然日。如果今天不是交易日，查询最新交易日。节流用自然日可以，每天一次。但如果跨日交易日，可以。但 `_tick` 可能在非交易日运行，仍查一次。可接受。
   - 注意：如果 `check_market_breadth` 需要传入 `date` 参数？用户说 `:393-409` 取窗 `SELECT date FROM stock_daily WHERE date<=?`，可能方法签名有 date 参数。`scripts/_test_lastmile.py:35` 调用方式未知。如果无参，默认今天。所以调用即可。
4. 自证：
   - 测试层：新增 `tests/test_t7_panic_wiring_and_stop_order.py` 或扩展现有。用临时 DB 注入恐慌数据，调用生产入口 `_tick`（不是直接调 `check_market_breadth`）。Spy `check_market_breadth`、`_check_all_stop_loss`、扫描/随机探索。断言：
     * `check_market_breadth` 被 `_tick` 调用一次；
     * `global_state.panic_mode is True`；
     * `_check_all_stop_loss` 被调用，且调用序号 < `_status["status"]="panic_mode_blocked"` 的序号；
     * `_status["status"] == "panic_mode_blocked"`；
     * warning 日志含 panic；
     * 扫描/随机探索未调用。
     非恐慌数据：`panic_mode is False`，`_status` 不因 panic 变 blocked，扫描继续。
   - 运行期：在调用点加节流 INFO `market breadth checked: panic_mode=%s`。每天首次 tick 必出现；若某天日志出现 `panic_mode=True`，紧接着应出现 `panic_mode_blocked` warning/status。若只有 `panic_mode_blocked` 没有 breadth checked，不可能；若只有 breadth checked 无 blocked，说明写者生效但未触发。若两者都没有，说明接线没跑。今天 READ_ONLY 下，把 `_status` 通过现有状态端点/日志读出来；可手动运行一个 tick 并 grep 日志。
   - 如何排除“接了但没生效”：不要只看 `check_market_breadth` 单测通过；必须从生产入口 `_tick` 断言写者被调用。用 monkeypatch spy 在集成测试里证明调用链；生产用日检日志证明运行期调用链。
5. safe_mode 那半：
   - 是另一个决定。`safe_mode` 的“only allow SELL/平仓”是产品语义，涉及 orchestrator 与 trading_daemon 的职责边界。不应在 T7 里改注释或改 SELL 逻辑。
   - 但 B 的顺序修复会一并让 safe_mode 不挡止损。这是“保护性退出优先”原则，不是 safe_mode 的“允许常规 SELL”语义。应作为 T7 的一部分，因为不做的话 T7 接线后 panic 会继承同一错误。若要把 safe_mode 改为真正 only allow SELL，需另开切片，先查 SELL 执行路径，别混。
   - 如果严格按“一个处置”，我们选 B，但明确 safe_mode 常规 SELL 语义不动。
6. 事实错误：
   - 指出：`orchestrator.py:215` 的注释 vs `trading_daemon.py:756` 早退不是同一层。`orchestrator` 的承诺是它的执行路径；`trading_daemon._tick` 早退只证明 daemon 的扫描/随机探索/止损被跳过，不能直接推出“实现挡 SELL”。要成立，必须证明 SELL/平仓的唯一执行路径在 `_tick` 的 `return` 之后，或 orchestrator 也走同一早退。你没有给这个证据。因此“safe_mode 那半是活缺陷”目前是跨模块推断，不是一手事实。或者，如果 user 说“同一个早退形状同时挡掉 SELL”中的“SELL”指 `_tick` 自己产生的卖出信号，那可能成立；但“orchestrator 注释与实现不一致”仍不能由 `trading_daemon` 早退证明。
   - 也可提：`hunter` 恒 defensive 的推断也需核；`RECORD_ONLY_AGGRESSIVE=True` 不等于恒 defensive，除非代码在初始化/每 tick 无条件 `_set_defensive`。但为避免模糊，主指 orchestrator。

需要确保回答符合用户要求：一个处置，不给视情况。我们选 B。但 B 是“接线 + 把保护性退出提到早退之前”。落地形状要具体。自证判据。指出事实错误。回答 safe_mode。

现在需要深入细节，确保没有遗漏。

关于 B 的“改哪一处、凭什么顺序”：
- 改 `src/agent/trading_daemon.py` 的 `_tick`。具体：
  1. 在 `_tick` 中，原 `if global_state.panic_mode:` 之前插入：
     ```python
     # T7: 生产写者接线；同日一次
     today = datetime.now().strftime("%Y-%m-%d")
     if getattr(self, "_last_breadth_check_date", None) != today:
         self.risk_manager.check_market_breadth()
         self._last_breadth_check_date = today
         logger.info("market breadth checked: panic_mode=%s", global_state.panic_mode)

     # 保护性退出优先于风控闸
     self._check_all_stop_loss()
     ```
  2. 删除原 `:847` 的 `self._check_all_stop_loss()`。
- 如果 `_tick` 中已有 `self.risk_manager`，用它；如果没有，使用现有 RiskManager 实例。若没有，需要在 `__init__` 创建。但用户说唯一调用方是脚本，可能 TradingDaemon 没有 RiskManager 实例。需要检查。我们可以说“用 `TradingDaemon` 已有的 RiskManager 实例；若当前没有，就在 `__init__` 建一个并只建一次”。但“改哪一处”尽量一处。如果实例不存在，接线需要两处（初始化+调用）。但最小安全可能需要。用户没给 `trading_daemon` 是否持有 RiskManager。从 `RiskManager.check_market_breadth` 是一个方法，可能设计为独立类。`TradingDaemon` 可能没有。我们可以建议在 `_tick` 调用点直接 `RiskManager().check_market_breadth()`，但每次 new 不好。最好在 `__init__` 加 `self.risk_manager = RiskManager()`。但增加改动。需要知道。用户说“全仓唯一调用方 = scripts/_test_lastmile.py:35”。这暗示生产代码中没有 RiskManager 实例调用。但 TradingDaemon 可能已有 `self.risk_manager` 用于其他风险检查？不确定。`risk_manager.py` 可能有多个方法，TradingDaemon 可能已使用。用户没提。我们可以写“用 `TradingDaemon` 里已有的 `RiskManager` 实例（若没有，就在 `__init__` 注入一个；不要在 `_tick` 里 new）”。这算落地形状。

- 节流：`_last_breadth_check_date` 实例变量。如果 `_tick` 可能多线程，需锁？可以忽略，或使用全局。最小安全：每 tick 调用可能简单，但节流更好。用户要求最小安全落地形状。我们可以选择不加节流，减少改动。但每 tick 查 SQLite 可能性能问题。然而 `check_market_breadth` 查询 `LIMIT 3`，很快。`_tick` 频率可能 1 分钟。可接受。如果加节流，需要状态变量，增加复杂度。为了“最小”，可以不加节流。但生产写者应每天一次。`check_market_breadth` 本身可能幂等。用户说 docstring 唯一写者，双向写。每 tick 调用会反复写 `panic_mode`，但值相同。可以。今天只读，性能不是关键。但若 `_tick` 每秒，SQLite 查询每秒 3 行，可能还行。但安全起见，可以提“如果 `_tick` 高频，加同日节流；不加也不改变语义”。但用户要一个处置，不要视情况。我们可以定：加同日节流。为什么？因为写者只需日线数据，每天一次足够。节流逻辑简单。最小安全。

调用顺序：先 `check_market_breadth` 再 `_check_all_stop_loss` 再早退。但 `_check_all_stop_loss` 可能触发下单（平仓），而 `FAST_TRACK_READ_ONLY=True` 阻止实际下单，只产生信号。如果将来关闭，平仓会执行。这符合“保护性退出优先”。注意：如果 `_check_all_stop_loss` 内部调用 `_check_stop_loss_portfolio_sqlite`，可能直接执行卖出。在 panic 早退之前调用，意味着即使 panic_mode=True，也会执行止损卖出。这是 B 的核心。

但需要确认 `_check_all_stop_loss` 是否应该在 `check_market_breadth` 之前？如果 `check_market_breadth` 写 `panic_mode=True`，然后 `_check_all_stop_loss` 可能读取 `panic_mode` 并拒绝卖出？需要检查 `_check_stop_loss_portfolio_sqlite` 是否检查 `panic_mode`。如果它也检查，则顺序无影响。但用户说早退跳过止损，说明止损检查本身不受 panic 影响，只是被早退跳过。所以先更新 panic 再止损，止损仍执行。没问题。

自证细节：
- 集成测试需要构造 `TradingDaemon` 实例。可能复杂。可以写“用 `monkeypatch` 替换 `self.risk_manager.check_market_breadth` 为 spy，同时让 spy 设置 `global_state.panic_mode=True`；调用 `_tick`；断言 spy 被调且 `_check_all_stop_loss` spy 在 `panic` 分支之前。再单独用临时 DB 让真实写者写 True/False。” 这样避免依赖真实 DB。
- 为了证明接线不是单测，生产日志：`market breadth checked: panic_mode=%s` 每天一次。若该行出现，说明 `_tick` 调用链跑到写者。若 `panic_mode=True` 出现，随后 `_status` 变 `panic_mode_blocked`，说明读者也生效。今天只读，用户可见无差异，但这行日志是差异。
- 另外可检查 `global_state.panic_mode` 在状态输出中。若没有，可加。

事实错误：
我们选择指出：`orchestrator.py:215` 的注释与 `trading_daemon.py:756` 的早退不是同一执行路径。用户说“同一个早退形状同时挡掉 SELL”不成立作为一手事实。需要证明 `trading_daemon._tick` 的 `return` 是 SELL/平仓的唯一入口。否则 `orchestrator` 可以在 `safe_mode=True` 时仍执行 SELL。所以“safe_mode 实现挡 SELL”是跨模块推断，不是已证。可以措辞：“你用错的一条是：把 `orchestrator.py:215` 对 `safe_mode` 的语义承诺，拿去判定 `trading_daemon._tick:756` 的早退。前者是 orchestrator 层承诺，后者只影响 daemon 的 `_tick` 后续；两者之间没有你给出的调用链。若 SELL/平仓由 orchestrator 执行，则注释与实现未必冲突。” 这样明确。

但用户可能认为 `trading_daemon._tick` 是唯一交易路径。我们可以补充：“如果 `_tick` 之后没有其它 SELL 执行路径，那你这条才成立；但当前事实清单没有证明这一点。” 这算指出事实用错。

另外，如果 `orchestrator.py:215` 的注释确实写在 `trading_daemon` 也用的 `global_state.safe_mode` 定义处，但 `trading_daemon` 早退只是跳过扫描，可能不影响 orchestrator 的 SELL。所以错误是模块边界。

回答 safe_mode 那半：
- 算另一个决定。`safe_mode` 的“only allow SELL/平仓”是产品语义，涉及哪些单允许、哪些模块执行。B 只做“保护性退出优先”，不改变 safe_mode 是否允许常规 SELL。所以不应和 T7 一起改 orchestrator 注释或 SELL 逻辑。但如果调查后确认 SELL 唯一路径被 `_tick` 早退挡，那是活缺陷，应另开切片修，因为修法可能不同（比如在 `_tick` 内 safe_mode 只挡买入，不 return 整段，或把 SELL 路径提前）。不要混在 T7 的“接线+顺序”里。

现在需要写最终答案。中文。要简洁但足够。用户要求一个处置，不要“视情况”。我们直接说选 B。然后分节。

需要确保没有说“视情况”。可以提及“如果……则……”但可能被视作视情况。避免。我们给确定形状。

可能还需要说明为什么 B 不是 D：D 改读者为只挡买入，需要重构 `_tick` 的买入/卖出路径，风险大；B 用顺序保证保护性退出，最小。

现在写答案。

需要包含：
- 结论：B。
- 落地形状：改 `trading_daemon.py` 一处（`_tick`）。具体顺序。
- 自证判据：测试+运行日志。
- 事实错误：orchestrator 注释跨模块。
- safe_mode：另一个决定，不一起改语义，但顺序修复一起。

让我们细化落地形状代码片段。假设有 `datetime` 导入，`logger` 存在。可以写伪代码：
```python
# _tick 内，价格/仓位更新之后，原 panic 判断之前
today = datetime.now().strftime("%Y-%m-%d")
if getattr(self, "_last_breadth_check_date", None) != today:
    self.risk_manager.check_market_breadth()
    self._last_breadth_check_date = today
    logger.info("market breadth checked: panic_mode=%s", global_state.panic_mode)

self._check_all_stop_loss()   # 从 :847 移来

if global_state.panic_mode:
    ...
```
删除原 :847。若 `RiskManager` 实例不存在，在 `TradingDaemon.__init__` 创建 `self.risk_manager = RiskManager()`（只创建一次）。这算另一处？可以提“用已有实例；没有则在 init 注入一次”。但用户要求改哪一处。可以写“改 `_tick` 这一处；若当前没有 RiskManager 实例，只在 init 加注入，不在 tick 内 new”。这样清楚。

自证：
- 集成测试断言调用顺序。
- 生产日志日检行。

事实错误：指出 `orchestrator.py:215` 与 `trading_daemon.py:756` 不是同一层。可以写“你事实清单里最该撤回的是‘同一个早退形状同时挡掉 SELL ⇒ orchestrator 注释与实现不一致’。`orchestrator.py:215` 是 orchestrator 的语义承诺；`trading_daemon._tick:756` 的 `return` 只证明 daemon 的后续被跳过。要推出挡 SELL，必须证明 SELL/平仓的唯一执行入口在 `_tick` 的这个 `return` 之后，或 orchestrator 也走同一早退。你未给这条链。” 这回答了。

safe_mode：另一个决定。不应和 T7 一起改“only allow SELL”的语义/注释。但 B 的顺序修复会一并让 safe_mode 不挡止损，这是跨闸原则，不是 safe_mode 专属。可以一起做。

需要注意用户说“我宁可你驳我”。我们驳了 orchestrator 那条。好。

现在考虑是否有可能他们期望选 C？不接线，显式废弃。因为今天只读，接线无效果，风险留未来。B 是接线+改顺序，打开未验证风控。但 T7 已授权，且 B 修复保护性退出。如果选 C，删除读者分支，safe_mode 活缺陷仍在。用户担心“接线 = 把风险留到将来 READ_ONLY 关掉集中暴露”。B 通过保护性退出优先减轻风险。但 panic 本身未验证，可能误触发。`check_market_breadth` 已修，回归 6 passed。接线后，如果误触发，会阻止新开仓，但不阻止止损。这在风控上合理。所以 B 好。

但 B 改变 safe_mode 行为立即生效：止损不再被 safe_mode 挡。这是修复活缺陷。好。

现在写最终答案。需要简明。可以分节。

最终答案草稿：

```
选 B。理由：A 把未验证 panic 闸打开且继承挡止损；C 废弃与作者互补设计冲突且不修 safe_mode 挡止损；D 要重构 _tick 买卖分流，改动大。B 最小：接线写者 + 把保护性退出提前。
```

落地：
- 改 `src/agent/trading_daemon.py` `_tick`。在价格/仓位更新后、原 `if global_state.panic_mode:` 前插入：
  ```python
  today = ... 
  if getattr(self, "_last_breadth_check_date", None) != today:
      self.risk_manager.check_market_breadth()
      self._last_breadth_check_date = today
      logger.info("market breadth checked: panic_mode=%s", global_state.panic_mode)
  self._check_all_stop_loss()
  ```
- 删除 `:847` 原调用。
- 顺序：写者先落 `panic_mode`；止损先执行；再 panic/safe 早退。这样 panic/safe 只挡新开仓/扫描/随机探索，不挡保护性退出。
- 不碰 orchestrator 的 safe_mode 写入/注释。

自证：
- 集成测试：临时 DB 造 3 交易日 2 天 breadth 低，调生产 `_tick`；spy 断言 `check_market_breadth` 被调、`panic_mode=True`、`_status=="panic_mode_blocked"`、`_check_all_stop_loss` 在 blocked 前被调、扫描/随机探索未调。非恐慌日反向。
- 运行期：加日检 INFO。每天首次 tick 必出现 `market breadth checked: panic_mode=...`；若为 True，紧跟 `panic_mode_blocked` warning。没有日检行=没接线；有日检行无 blocked=写者生效但未触发；有 blocked=链路生效。
- 排除“接了但没生效”：不要只跑 `check_market_breadth` 单测；必须从 `_tick` 入口断言 spy 调用链，并在生产日志看日检行。

事实错误：
- 用错：`orchestrator.py:215` 注释与 `trading_daemon.py:756` 早退不是同一层。`_tick` 的 return 只证明 daemon 后续被跳过，不能直接证明 SELL/平仓被挡。要证“实现挡 SELL”，需证明 SELL/平仓唯一入口在 return 后或 orchestrator 也走此早退。否则那条“活缺陷”是跨模块推断。
- 可补充：`hunter` 恒 defensive 也需核，`RECORD_ONLY_AGGRESSIVE` 不等于恒 defensive。但主指 orchestrator。

safe_mode：
- 是另一个决定。T7 里只做保护性退出优先，不决定 safe_mode 是否允许常规 SELL。若确认 SELL 唯一入口被 `_tick` 早退挡，另开切片改 safe_mode 的买卖分流/注释。不要和 T7 捆绑改 orchestrator 语义。

需要确保回答“一个处置”明确选 B。可以。

现在写最终。
