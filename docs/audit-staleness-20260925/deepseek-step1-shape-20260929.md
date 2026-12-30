# DeepSeek 咨询（2026-09-29 · 第二十三轮）：**Step 1 的落地形状**（三件事，全是设计）

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ **我喂它的全是本轮当场查过的**（含两处「零命中」，⛔ 非推断）。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。
> 
> 【场景】单人-单机 A 股量化系统；一个 Agent 主循环；**未上线，paper trading**。
> 
> ════ 一、你已经裁过的（⭐ 供你确认我没跑偏）════
> ⭐ **Step 1 先做** · 形状 = 核查 LLM 输出 ⇒ **若红 ⇒ 拒绝 + 落日志 + 必须进【自动判定】** ✓
> ⭐ **拒绝粒度 = 整批可以，但必须与「正常无候选」可区分** ⇒ 你给的形状：
>    ⭐ **返回 `empty_reason="fact_check_all_rejected"` 并进入 `NO_TRADE_FACT_CHECK_BLOCK`** ✓
> ⭐ **日期不传**，但结果里必须显式记 `freshness="not_requested"` ✓
> 
> ════ 二、我本轮【当场查出来】的三件事（⚠ 全是 grep/读码，⛔ 非推断）════
> 【A】⭐⭐ **一个我没预料到的前提：那段代码【现在根本不会跑】**
>   · 调用点的条件是 `if AI_SELECT_ENABLED and regime in (两个强趋势态) and 工具启用`，
>     ⚠ **而那个开关默认是 `False`**（⚠ 刻意放代码里，注释说"要改就改代码"）✓
>   ⇒ ⚠ **后果：你那条假条件**（「端到端喂假代码，它仍进入策略师投票 / paper 订单」）
>     ⚠ **在开关关闭时【自动满足】—— 那是【空满足】** ✓
>   ⇒ ⚠ **所以端到端测试必须【绕过开关】**（🌰 直接调那个函数，或 monkeypatch 开关）✓
>   ⭐ **请确认这个处理对**，并指出我有没有漏掉别的"恒真"路径。
> 【B】⚠ **`NO_TRADE_FACT_CHECK_BLOCK` 全仓【零命中】**（⚠ 我 grep 了 agent 与 simulation 两层）
>   ⇒ ⭐ **它是你要我【新建】的**，⛔ 不是现成的 ✓
>   ⚠ 而 ⚠ **我有一条自我约束**：⭐ **"机制优化"已经被我【冻结】了**（⭐ 判据：
>     "无解冻事件 ⇒ 该类变更数 = 0"；⭐ 三类解冻 = **人明确指令 / 可复现的任务阻塞 /
>     安全或数据一致性事故**）⚠ ⇒ ⭐ **请判：为 Step 1 新建这个"阻断态"，
>     算不算【可复现的任务阻塞】下的正当解冻？** ⚠ 若不算 ⇒ ⭐ **给我一个不新建机制的等价形状** ✓
> 【C】⚠ **`empty_reason` 这类 key 在本仓【没有先例】**；但有 **`safe_mode_reason` /
>   `safe_mode_skipped`** 两个同类（⚠ 都是"为什么没做那件事"）⇒ ⭐ **我打算沿用那个命名与位置** ✓
> 
> ════ 三、我要你裁的两件事 ════
> 【点 1 ⭐⭐ **拒绝怎么传出去**】那个函数现在的签名是 `-> list[dict]`（返回候选列表）。
>   ⚠ 而"为什么是空的"必须传出去（⭐ 不然就是你点名的那个静默失败）。三个手段：
>   · (a) ⭐ **抛一个具名异常**（🌰 `FactCheckRejected`），调用点**在通用 `except` 之前**捕它 ⇒
>     ⚠ 优点：**不可能被忽略**（⭐ 不捕就崩）；⚠ 缺点：⚠ **它把一个"正常结果"造成了"异常控制流"**
>   · (b) ⚠ **改签名**返回 `(list, reason)` ⇒ ⚠ 优点：显式；⚠ 缺点：**破坏调用方**
>   · (c) ⚠ **让它把原因写进 `context`**（⚠ 一个共享 dict）⇒ ⚠ 优点：不动签名；
>     ⚠ 缺点：⭐ **"写在旁边"是最容易被忽略的一种** ✓
>   ⚠ **我倾向 (a)**（⭐ 判据：**"必须被看见"的东西不该走一条【可以静默不读】的路**）✓ ⭐ 请裁决。
> 【点 2 ⭐ **`NO_TRADE_FACT_CHECK_BLOCK` 的形状**】⚠ 若你判它正当：
>   ⚠ 它是"这一次不交易"的门，⚠ 还是一个**常驻开关**？⚠ 是**当天有效**还是**到人工复位**？
>   ⚠ **我倾向"当天有效 + 落一条可见的状态"**（⭐ 判据：⚠ 一个需要人工复位的东西，
>     如果没人复位，就变成永久静默停摆 —— ⚠ 那与我们要防的静默失败是同一个形状）✓
> 
> ════ 问题 ════
> 【Q1】⭐⭐ **点 1 选哪个？给判据。**
> 【Q2】⭐ **点 2 的形状**；⚠ 并回答【B】里那个"算不算解冻"的问题。
> 【Q3】⚠ **上面【A】我漏掉什么"恒真"路径？**（⭐ 我怀疑：**那个 `regime` 条件本身**
>   —— ⚠ 若它只在两个强趋势态下才跑，那"喂假代码"的测试**平时也是恒真的**）✓
> 【Q4】⚠ **为假条件**：什么观察会证明"现在实现 Step 1"是错的？
> 
> ════ 共同约束 ════
> · ⛔ 不接受"要天天盯"· ⛔ 不接受"靠人自觉"· ⛔ 不许静默降级。
> · ⚠ 我已付代价：「**一条存在但不在任何自动通路上的断言 = 不存在**」·
>   「**判据的粒度不得粗于事实的粒度**」·「**误拦有痛感、漏放无痛感 ⇒ 闸会系统性只治误拦**」·
>   ⭐ 「**完成不可判定，停止可判定**」。

### 结论（`content`）

结论先给：  
- 【A】处理对，但不止开关：必须同时固定 `AI_SELECT_ENABLED=True` + `regime=强趋势态` + 工具启用，并断言函数被调用。  
- 【Q1】选 **(a) 具名异常**。  
- 【Q2】`NO_TRADE_FACT_CHECK_BLOCK` = **当天有效 gate，交易日日切自动失效**；不是人工复位常驻开关。  
- 【B】算 **“可复现任务阻塞”下的窄解冻**，但只允许新增原因/状态字段，不允许新增独立机制。  
- 【C】同意沿用 `safe_mode_reason` / `safe_mode_skipped` 的命名与位置。

---

## Q1：点 1 选哪个？

**裁决：选 (a) 抛具名异常。**  
判据：必须被看见的东西，不能走“可以不读”的返回路径。异常默认传播，不捕就停，符合“停止可判定”。

**可执行形状：**

```python
class FactCheckRejected(Exception):
    def __init__(self, payload: dict):
        self.payload = payload

try:
    candidates = ai_select(...)
except FactCheckRejected as e:
    p = e.payload
    assert p["empty_reason"] == "fact_check_all_rejected"
    assert p["freshness"] == "not_requested"

    enter_no_trade_fact_check_block(p)
    auto_judge.enqueue(p)
    log.event("NO_TRADE_FACT_CHECK_BLOCK", **p)

    return NO_TRADE_RESULT(p)

except Exception:
    raise   # 禁止宽 except 吞 FactCheckRejected
```

硬条件：
1. `FactCheckRejected` 必须在通用 `except` 之前捕。
2. 通用 `except` 若碰到它，必须重新抛或转 fatal stop，不准吞。
3. 捕获后必须做三件事：落日志、进当天 gate、进自动判定队列。
4. 未捕获时：顶层崩/停止，记录 fatal，不降级继续。

---

## Q2：点 2 形状 +【B】解冻判定

### `NO_TRADE_FACT_CHECK_BLOCK` 形状

**裁决：当天有效 gate，交易日日切自动失效。人工复位只作为提前解除，不是必需。**

形状：

```json
{
  "safe_mode_skipped": true,
  "safe_mode_reason": "NO_TRADE_FACT_CHECK_BLOCK",
  "empty_reason": "fact_check_all_rejected",
  "freshness": "not_requested",
  "scope": "trade_date",
  "trade_date": "YYYY-MM-DD",
  "expires": "next_trade_date_open",
  "manual_reset": "optional_early_only"
}
```

Gate：

```python
if block.active and block.trade_date == current_trade_date:
    return NO_TRADE
else:
    block.active = False
```

硬约束：
- 不人工复位，也会下一交易日自动失效。
- 当天已 block，不能被“正常无候选”覆盖。
- 人工复位只能提前解除，不能是生效/失效的必要条件。

### 【B】算不算解冻？

**算，但窄解冻。**  
理由：不做这个可区分阻断态，Step 1 就无法满足“拒绝 + 落日志 + 必须进自动判定”，且会与“正常无候选”混淆。这是可复现任务阻塞，不是机制优化。

但只允许：
- 新增原因值 / 状态字段 / 日切 gate 判定。
- 不允许新增调度器、常驻开关、外部服务、人工复位依赖。

若你内部审计仍判“不算”，等价不新建机制形状：

```json
{
  "safe_mode_skipped": true,
  "safe_mode_reason": "NO_TRADE_FACT_CHECK_BLOCK",
  "empty_reason": "fact_check_all_rejected",
  "scope": "trade_date",
  "trade_date": "YYYY-MM-DD"
}
```

也就是：**不新建独立 block 实体，只把 `NO_TRADE_FACT_CHECK_BLOCK` 当成现有 `safe_mode_reason` 的枚举值。**

---

## 【C】命名与位置

同意沿用 `safe_mode_reason` / `safe_mode_skipped` 的命名与位置。  
不要另起平行状态机。`empty_reason` 可以存在，但必须放在同一结果结构里，并被自动判定读取。

推荐：

```json
{
  "safe_mode_skipped": true,
  "safe_mode_reason": "NO_TRADE_FACT_CHECK_BLOCK",
  "empty_reason": "fact_check_all_rejected",
  "freshness": "not_requested"
}
```

---

## Q3：【A】还漏掉哪些“恒真”路径？

你怀疑的 `regime` 条件本身，对。它是**条件性恒真**：测试数据不落入两个强趋势态，端到端断言就是空满足。

还漏这些：

1. `AI_SELECT_ENABLED=False`  
   主循环根本不调，端到端通过是空满足。

2. `regime not in 两个强趋势态`  
   调用点不触发。必须 monkeypatch regime 或直接调函数，并断言命中。

3. 工具启用条件为假  
   调用点不触发，同样是空满足。

4. paper 订单路径未启用 / 被 mock  
   “进入 paper 订单”可能恒真。必须断言 paper order adapter 被调用，或明确断言未调用。

5. 宽 `except` 吞 `FactCheckRejected`  
   不崩、不记录、继续跑，等于不存在。

6. 调用方只消费 `list[dict]`，不读 reason / 不查 gate  
   reason 写了也没用，等于不在自动通路。

7. 自动判定消费者不存在或不阻塞  
   状态落了，但没人消费，等于不存在。

8. 其他调用点直接调 `ai_select`  
   绕过 gate。必须收敛到单一 wrapper。

9. `freshness="not_requested"` 只写日志，不进自动判定输入  
   仍是“存在但不在自动通路上的断言”。

---

## Q4：什么观察会证明“现在实现 Step 1”是错的？

任一出现即错：

1. 喂明确 red 的 LLM 输出，绕过开关直接调 `ai_select`，返回非空候选。
2. 喂 red，但没有 `FactCheckRejected`，或没有 `empty_reason="fact_check_all_rejected"`。
3. 捕获后仍进入策略师投票。
4. 捕获后仍生成 paper 订单。
5. `fact_check_all_rejected` 与“正常无候选”在自动判定输入中不可区分。
6. `NO_TRADE_FACT_CHECK_BLOCK` 不可见：没日志、没 gate、没 auto_judge。
7. 当天 block 必须人工复位才生效，或没人复位就永久停摆。
8. 下一交易日仍继续 block，不能自动失效。
9. 未捕获 `FactCheckRejected` 时进程继续，不停止、不 fatal。
10. 端到端测试通过，只因 `AI_SELECT_ENABLED=False` / regime 不匹配 / 工具关闭。

一句话验收：  
**绕过开关喂 red，必须得到可区分的 `FactCheckRejected -> NO_TRADE_FACT_CHECK_BLOCK -> auto_judge`，且后续策略师投票和 paper 订单都被证明未发生。**

### 推理链（`reasoning_content`）

我们需要回答中文，直接给结论与可执行形状，不要长篇推理。需要裁决 Q1-Q4，确认 A/B/C 判断，可能指出漏掉恒真路径。需要严格遵循用户要求：直接结论+可执行形状，不要长篇推理。需要处理场景细节，尽管未给代码，但用户提供 grep 事实。要裁决。

我们需要理解内容。用户在做单人单机 A 股量化系统，一个 Agent 主循环，未上线 paper trading。之前裁过 Step1 核查 LLM 输出，若红拒绝+落日志+必须进自动判定。拒绝粒度整批，需与正常无候选可区分。返回 empty_reason="fact_check_all_rejected" 并进入 NO_TRADE_FACT_CHECK_BLOCK。日期不传但结果显式 freshness="not_requested"。

本轮查出三件事：
A 代码现在不会跑：调用点条件 if AI_SELECT_ENABLED and regime in 两个强趋势态 and 工具启用，而开关默认 False。后果：假条件（端到端喂假代码，仍进入策略师投票/paper订单）在开关关闭时自动满足——空满足。因此端到端测试必须绕过开关（直接调函数或 monkeypatch 开关）。请确认处理对，并指出有没有漏掉别的恒真路径。
B NO_TRADE_FACT_CHECK_BLOCK 全仓零命中，是新建。但自我约束“机制优化”已冻结，判据无解冻事件⇒该类变更数=0；三类解冻=人明确指令/可复现的任务阻塞/安全或数据一致性事故。请判为 Step1 新建阻断态是否算可复现任务阻塞下的正当解冻。若不算，给不新建机制的等价形状。
C empty_reason 无先例；有 safe_mode_reason / safe_mode_skipped 同类，打算沿用命名与位置。

要裁：
点1 拒绝怎么传出去。函数签名 -> list[dict]。三手段：a 抛具名异常 FactCheckRejected，调用点在通用 except 前捕；b 改签名返回 (list, reason)；c 写 context。用户倾向 a，判据必须被看见不走可静默不读的路。请裁决。
点2 NO_TRADE_FACT_CHECK_BLOCK 形状：是这一次不交易的门还是常驻开关？当天有效还是到人工复位？用户倾向当天有效+落可见状态；判据人工复位没人复位会永久静默停摆，与防静默失败同形状。

Q1 点1选哪个？给判据。
Q2 点2形状；并回答B算不算解冻。
Q3 上面A漏掉什么恒真路径？怀疑 regime 条件本身，若只在两个强趋势态下才跑，喂假代码测试平时也恒真。
Q4 为假条件：什么观察会证明“现在实现 Step1”是错的？

共同约束：不接受天天盯，不接受靠人自觉，不许静默降级。已付代价：「存在但不在自动通路上的断言=不存在」，「判据粒度不得粗于事实粒度」，「误拦有痛感、漏放无痛感⇒闸会系统性只治误拦」，「完成不可判定，停止可判定」。

需要直接给结论与可执行形状。可能最终要包含：
Q1 选 (a) 具名异常，但加限定：异常必须携带结构化 payload/reason；调用点捕获后转换为显式结果/状态，不允许裸 except 吞；在通用 except 前捕获，且通用 except 若捕获到它要重新抛出或记 fatal。可执行形状：定义 class FactCheckRejected(Exception): def __init__(..., rejected_count, empty_reason="fact_check_all_rejected", freshness="not_requested", batch_id) 等。调用点：
try:
  candidates = select(...)
except FactCheckRejected as e:
  record_fact_check_block(e)
  return NO_TRADE_FACT_CHECK_BLOCK result
except Exception:
  ...
但还要保证“必须进自动判定”：在捕获块里写状态、日志、自动判定队列。若调用点未捕，进程崩，算可判定停止吗？但异常未捕则崩，可能不可接受？但“不捕就崩”确保不被忽略。不过如果通用 except 在它之前，可能被吞。要求捕获顺序。

为什么不是 b/c：b 破坏调用方；c 可静默不读。判据：必须被看见，异常是唯一默认不忽略的控制流；正常结果不该异常？这里拒绝是业务正常结果，但当前粒度下它是“闸动作”，需要强制处理；若未来多调用方，可改签名，但现在选异常。或者可以选(b) 因为异常控制流不合适？用户倾向a。需要裁决。可能选 (a)，因为“必须被看见”优先，且异常不捕即停止符合“停止可判定”。但要注意异常传播到主循环时不能静默，应转成 NO_TRADE 状态并停止本轮/当日交易。可执行形状：FactCheckRejected 不从 select 直接抛？从 select 抛出。调用点必须捕获并调用 enter_block。若未捕获，主循环顶层 except 记录 fatal + 停止，不继续交易。

点2 形状：NO_TRADE_FACT_CHECK_BLOCK 应作为“本次/当天有效”的 gate，不是常驻人工复位。当天有效，按交易日/自然日？A股量化，paper，应交易日 effective date，自动在下一交易日开始失效（但需要检查？）。落一条可见状态。人工复位只作为提前解除，不是必需。实现：状态表/context 字段 no_trade_fact_check_block={active: true, reason, scope: "trading_day", date: YYYY-MM-DD, created_at, expires_at_next_session, source: "fact_check_all_rejected", batch_id}。每次主循环开始检查当前交易日 if active_date == current_trading_date and reason... => NO_TRADE。过日自动失效，写状态。若跨日不自动失效怎么实现？不需要人工复位，避免永久静默停摆。可见状态：日志 + 监控状态 + 自动判定输入。若同一天再次有正常无候选，不能覆盖 block？需要区分。若当天被 block，后续继续 block 直到日切。若人工要解除，必须显式命令并记录；不是依赖。

B 解冻问题：为 Step1 新建阻断态是否算可复现任务阻塞？我认为算，但窄：不是“机制优化”，而是 Step1 的必要输出通道/状态；因为 Step1 要求“若红⇒拒绝+落日志+必须进自动判定”，没有可区分的阻断态则无法满足，且会静默失败/与正常无候选混淆。判据：可复现：喂假代码，开关绕过，命中 fact_check_all_rejected；若没有阻断态，结果与正常无候选不可区分。因此属于“可复现的任务阻塞”解冻。但必须限制：只新建最小状态/字段，不扩展机制，不改默认开关，不引入新调度/新策略。复用 safe_mode_reason/safe_mode_skipped 命名位置。若你判不算，等价形状：不新建 block 名，复用现有 safe_mode 机制，设置 safe_mode_reason="fact_check_all_rejected"，safe_mode_skipped=True，scope=trading_day，自动日切；但用户说 NO_TRADE_FACT_CHECK_BLOCK 零命中，所以新建字段/状态名。也许可视为新建一个枚举值/原因，而不是机制。可将 “NO_TRADE_FACT_CHECK_BLOCK” 作为 safe_mode_reason 的枚举值，而不是新建独立状态机。这样不算新建机制？需要看。B 回答：算正当解冻，但只允许“新增状态值/结果字段”，不允许新增独立控制器。若严格冻结，等价形状：复用 safe_mode_reason + safe_mode_skipped + 现有 day-scope gate。但用户要 empty_reason 并进入 NO_TRADE_FACT_CHECK_BLOCK。我们可以裁决：算，理由可复现阻塞。但若你的冻结定义把“新增枚举”也算机制变更，则用现有 safe_mode_reason 承载，不新建 NO_TRADE_FACT_CHECK_BLOCK 实体，只把字符串作为 reason。

C 命名与位置：同意沿用 safe_mode_reason/safe_mode_skipped 的命名与位置。形状：结果中同时有 empty_reason="fact_check_all_rejected" 和 safe_mode_reason="NO_TRADE_FACT_CHECK_BLOCK"？ 用户之前要求返回 empty_reason 并进入 NO_TRADE_FACT_CHECK_BLOCK。C 说 empty_reason 无先例，有 safe_mode_reason/safe_mode_skipped 同类。打算沿用那个命名与位置。可裁：同意。不要发明新顶层 key？但之前要求 empty_reason。可以：在现有 safe_mode_* 所在的位置/结构中，加 empty_reason 字段，或令 safe_mode_reason="NO_TRADE_FACT_CHECK_BLOCK"，safe_mode_skipped=True，并带 detail.empty_reason="fact_check_all_rejected"。如果 empty_reason 必须存在，则作为同层子字段。可执行形状：
result = {
  ...,
  "safe_mode_skipped": True,
  "safe_mode_reason": "NO_TRADE_FACT_CHECK_BLOCK",
  "empty_reason": "fact_check_all_rejected",
  "freshness": "not_requested",
  "scope": "trading_day",
  "effective_date": current_trading_date
}
这样与同类命名位置一致。

Q3：A漏掉什么恒真路径？用户怀疑 regime 条件本身。需要分析。调用点条件：AI_SELECT_ENABLED and regime in (两个强趋势态) and 工具启用。开关默认 False。因此当开关 False，整个 if 不成立，那段代码不会跑。但“端到端喂假代码，它仍进入策略师投票/paper订单”在开关关闭时自动满足——因为代码不跑，所以假代码不影响，系统继续走别的路径？ 这是空满足。需要指出其他恒真路径：
1. AI_SELECT_ENABLED=False 导致“绕过开关直接调函数”的测试是唯一真路径；任何端到端通过主循环的测试都测不到该函数，恒真。
2. regime in (两个强趋势态) 条件本身：若测试数据/回放从未落入这两个强趋势态，则调用点根本不触发，测试通过是恒真。需要 monkeypatch regime 或直接调函数。
3. 工具启用条件：若工具开关默认 False/未注册，则同样不触发。测试若只检查主循环，也空满足。
4. 通用 except 吞异常路径：若 FactCheckRejected 在通用 except 之后/被宽 except 捕获，则异常被吞，变成“不捕也不崩”的恒真？这是点1相关。
5. 调用点返回 list 被忽略/未检查 empty_reason：如果调用方只消费候选列表，不读 reason，那么即使传出去也不在自动通路。需要断言调用方结果进入 gate。
6. freshness="not_requested" 可能只写在日志，不在自动判定输入，则也是存在但不在通路。
7. paper trading 无真实订单，订单函数可能被 mock/禁用，测试“进入 paper 订单”可能恒真（永远没有订单）。需要检查 paper order 适配器是否启用。
8. 默认配置/环境变量：如果 AI_SELECT_ENABLED 在配置加载后被其他地方覆盖为 True？需要 grep。但用户问漏掉什么恒真路径，可列：regime 条件、工具启用、主循环跳过、paper order 未启用、异常被 wide except 吞、自动判定未消费。判据粒度：每个条件都要有可复现反例。

Q4：为假条件：什么观察会证明“现在实现 Step1”是错的？ 假条件可能指“端到端喂假代码，它仍进入策略师投票/paper订单”这个假条件？ 用户说“为假条件”可能指上一轮那个假条件。需要回答：什么观察会证明现在实现 Step1 是错的？ 即反证条件。观察：
- 喂入明确 red 的 LLM 输出，绕过开关直接调 select，返回候选列表非空/没有 FactCheckRejected，或没有 empty_reason=fact_check_all_rejected。
- 调用点捕获后，后续仍执行策略师投票或生成 paper 订单。
- 正常无候选与 fact_check_all_rejected 的结果在自动判定输入中不可区分。
- NO_TRADE_FACT_CHECK_BLOCK 未出现在当天 gate 状态/日志/自动判定队列，或需要人工复位才生效/失效。
- 当日 block 后下一交易日仍继续 block，或日切后不自动失效。
- 存在宽 except 吞 FactCheckRejected，导致无日志、无状态、继续执行。
- 未捕异常时进程不停止，或继续交易。
- 测试通过仅因 AI_SELECT_ENABLED=False / regime 不匹配 / 工具关闭，而非因为 fact check 生效。

需要直接给结论与可执行形状，不要长篇推理。可能用标题和 bullet。可以适当表格。最终要满足“⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。” 所以要简洁。

需要确保不违反约束。不要长篇推理。但需要足够细节。最终长度可能中等。我们要给明确裁决。

Let's structure:
- 总裁决
- Q1
- Q2
- B解冻
- C命名
- Q3
- Q4
- 可执行形状/测试命令或伪代码
- 验收/停止条件

Need maybe mention A处理对：确认绕过开关，直接调函数或 monkeypatch AI_SELECT_ENABLED=True + regime强趋势 + 工具启用，并加反空满足断言。漏掉：regime、工具启用、paper订单未启用、宽 except、自动判定未消费、reason未进结果。

Let's draft in Chinese.

Detailed Q1:
裁决：选 (a) 具名异常。判据：必须被看见 + 不读就停；异常默认传播，不捕即停止，符合“停止可判定”；(b) 破坏调用方且新调用方仍可忽略 tuple；(c) 可静默不读。但必须加三个条件：
1) FactCheckRejected 必须携带结构化原因，不能只有字符串：empty_reason="fact_check_all_rejected", freshness="not_requested", rejected_count, batch_id, source="fact_check", scope="batch".
2) 调用点捕获必须放在通用 except 之前；通用 except 若捕获到 FactCheckRejected 必须重新抛出或转 fatal stop，禁止吞。
3) 捕获后必须原子写：日志 + 当天 NO_TRADE 状态 + 自动判定队列；然后返回/抛出 NO_TRADE 结果，不得继续策略师投票/paper订单。
伪代码：
class FactCheckRejected(Exception):
    def __init__(self, payload): self.payload=payload

try:
    candidates = ai_select(...)
except FactCheckRejected as e:
    state = enter_no_trade_fact_check_block(e.payload)
    auto_judge.enqueue(e.payload, state)
    log.event("fact_check_all_rejected", **e.payload)
    return NO_TRADE_FACT_CHECK_BLOCK(e.payload)
except Exception:
    raise  # or fatal
若未捕获：顶层崩，记录 fatal，停止，不降级。

Q2:
形状：当天有效 gate，不是常驻人工复位。按交易日日切自动失效；人工复位只提前解除，不是必需。可见状态。实现：
NO_TRADE_FACT_CHECK_BLOCK = {
 active: true,
 scope: "trade_date",
 trade_date: current_trade_date,
 reason: "fact_check_all_rejected",
 source_function: ...,
 batch_id: ...,
 created_at: ...,
 expires: "next_trade_date_open",
 reset: "auto_at_next_trade_date; manual_clear_optional"
}
主循环每次先查 active && trade_date==current => no trade。日切自动写 expired/inactive。若同一天再次正常无候选，不得覆盖 block；若同一天人工复位，必须记录 actor/time/reason，且只解除当前。

B: 算可复现任务阻塞下的正当解冻，但窄：只允许新增“结果字段/原因枚举/日切 gate 判定”，不允许新增调度、外部服务、常驻开关、人工复位依赖。可复现阻塞：绕过开关喂红 fact check，若没有可区分 block，则无法满足 Step1 的拒绝+自动判定，且静默。若你坚持冻结，等价不新建机制：复用 safe_mode_reason/safe_mode_skipped，令 safe_mode_skipped=true, safe_mode_reason="NO_TRADE_FACT_CHECK_BLOCK"，detail.empty_reason="fact_check_all_rejected"，scope=trade_date 日切。即把 NO_TRADE_FACT_CHECK_BLOCK 作为现有 safe_mode 的枚举值，而不是新状态机。

C: 同意沿用 safe_mode_reason/safe_mode_skipped 的命名与位置。不要另起顶层结构。形状：
{
  "safe_mode_skipped": true,
  "safe_mode_reason": "NO_TRADE_FACT_CHECK_BLOCK",
  "empty_reason": "fact_check_all_rejected",
  "freshness": "not_requested",
  "scope": "trade_date",
  "trade_date": ...
}
如果 empty_reason 无先例，把它放在同一层或 detail 下，但必须被自动判定读取。

Q3:
漏掉的恒真路径：
1 regime 条件本身：测试未命中两个强趋势态 => 调用点不执行。必须 monkeypatch regime 或直接调函数，并断言调用点被命中。
2 工具启用：工具开关默认关闭/未注册 => 恒真。必须断言工具 enabled 且函数被调用。
3 AI_SELECT_ENABLED：默认 False => 空满足。绕过开关或 monkeypatch True，且断言不是空满足。
4 宽 except：通用 except 吞 FactCheckRejected => 不崩、不记录、继续。
5 调用方只消费 list，不读 reason/不检查 block => reason 不在自动通路。
6 paper 订单路径未启用/被 mock => “进入 paper 订单”恒真。需要断言 paper order adapter 被调用或明确未调用。
7 自动判定未消费：状态写了但消费者不存在/不阻塞 => 等于不存在。
8 多入口/其他调用点直接调用 select 不走 gate。
9 日期 freshness 只写结果不进入判定。

Q4:
观察证明现在实现 Step1 错：
- 绕过开关喂 red，select 返回非空/无 FactCheckRejected/无 empty_reason=fact_check_all_rejected。
- 捕到后仍执行策略师投票或 paper 订单。
- fact_check_all_rejected 与正常无候选在自动判定输入中不可区分。
- 当天 NO_TRADE 状态不可见/未落日志/未入自动判定，或需人工复位才生效/失效。
- 宽 except 吞异常后继续。
- 测试通过只因开关关闭/regime 不匹配/工具关闭。
- 交易日切换后 block 不自动失效或永久静默停摆。
- 未捕获 FactCheckRejected 时进程继续，不停止或降级。

Need maybe mention Q3 "我怀疑 regime 条件本身...平时也是恒真的" 回答：对，但不止。regime 条件不是恒真，而是“测试未覆盖时对断言恒真”。要区分：在真实运行时，只有两个强趋势态才可能触发，所以 Step1 只在少数状态生效；若 Step1 的目标是保护所有 AI 选择，则这是范围漏洞，不是恒真。若只在强趋势态下需要，则测试必须覆盖那两个态。判据粒度：每个条件都要在测试中成为可观察变量，否则是空满足。

Maybe include "A处理对" at beginning: 对：端到端必须绕过开关。但不要只 monkeypatch 一个开关，要同时固定/断言三条件：AI_SELECT_ENABLED=True、regime in 强趋势、工具启用。并加“反空满足断言”：被调用计数 >0。漏掉的见 Q3。

Need mention "拒绝粒度=整批可以，但必须与正常无候选可区分" — ensure empty_reason and safe_mode_reason.

Need maybe answer "点1选哪个？给判据" — We select a. Judgement: 必须被看见 > 语义纯洁；异常默认不可忽略；未捕即停止符合“停止可判定”；但异常不是正常结果，因此在边界处转换为 NO_TRADE 正常结果，异常只存在于函数边界。This reconciles.

Potential issue: If FactCheckRejected is a normal result, raising exception could crash if not caught; but user says 不捕就崩, which is desired. But in production, top-level should catch and stop. Could mention "只在 select 到调用点这一段用异常；调用点必须转为显式 NO_TRADE 状态。跨过调用点后不再用异常传播，避免全局异常控制流。"

Could also mention alternative if冻结机制: use existing safe_mode. But Q1 point1 not mechanism? It's error handling. Could be okay.

Need maybe mention "Q2 B算不算解冻": We say算，但只算“可复现任务阻塞”的窄口，因为 Step1 的验收条件需要区分 empty_reason。若审计严格，可把 NO_TRADE_FACT_CHECK_BLOCK 降级为 safe_mode_reason 的值，不新建独立机制。 Actually user asks "若不算 ⇒ 给我一个不新建机制的等价形状". We can both: 判算；若你内部审计不认，等价形状是复用 safe_mode_reason/safe_mode_skipped + trade_date gate. That covers.

Need be careful: "机制优化已经被我冻结了；判据：无解冻事件 ⇒ 该类变更数=0；三类解冻=人明确指令/可复现任务阻塞/安全或数据一致性事故" 为 Step1 新建阻断态。 可复现任务阻塞：如果 Step1 不做阻断态，无法满足“拒绝 + 落日志 + 必须进自动判定”，且会与正常无候选混淆。这是任务验收阻塞，不是优化。所以算。但需限制最小变更。 Good.

Need maybe mention "NO_TRADE_FACT_CHECK_BLOCK 全仓零命中" — new. The equivalent shape: 使用 safe_mode_reason="NO_TRADE_FACT_CHECK_BLOCK" 而不是新状态实体；由于 safe_mode 已有位置，也许不算新机制。 But user said no hits for NO_TRADE... If use as string value, still new string but not new mechanism. Good.

Need maybe mention "empty_reason 无先例，但 safe_mode_reason/safe_mode_skipped 同类" — 同意沿用。 Actually "empty_reason" might be new key. Could place as `safe_mode_detail.empty_reason` or `empty_reason` alongside. The user originally planned "返回 empty_reason=\"fact_check_all_rejected\" 并进入 NO_TRADE_FACT_CHECK_BLOCK". We can say：位置跟 safe_mode_*，不要新造平行状态机。

Need maybe mention "日期不传，但结果里必须显式记 freshness=\"not_requested\"" — include in payload.

Need maybe mention "自动判定" — need ensure block enters auto_judge. Shape: `auto_judge.enqueue(reason=..., block=...)` and `enter_gate`. If auto_judge not present, then Step1 not done.

Need maybe mention "误拦有痛感、漏放无痛感 ⇒ 闸会系统性只治误拦" — Our design: fact check block has pain? It stops trading for day, visible. But if false positive blocks entire day, pain. Need maybe not overdo. But ensure not silent. Could mention "日切自动失效，避免永久停摆，同时当天阻断有痛感，防止漏放无痛感." Good.

Need answer "Q4 为假条件：什么观察会证明现在实现 Step1 是错的？" We list.

Need maybe include "停止可判定" — exception not caught => process stops. Day block => current trade stops. Good.

Let's craft final with concise bullets. Desired oververbosity 5. We can use headings. Avoid long reasoning. Use direct.

Potential final:

“总裁决：A 处理对；B 算窄解冻；C 同意；Q1 选(a)；Q2 当天有效 gate。”

Then sections.

Let's ensure no "长篇推理". Keep each bullet crisp.

Let's write in Chinese. Use code blocks for shapes.

Need maybe mention "Q3 漏掉恒真路径" with "你怀疑 regime 条件本身" answer: 对，且它是条件性恒真：只要测试数据不落入两个强趋势态，端到端断言就是空满足。要加调用计数断言。 Other paths.

Let's prepare final.

Potential final text:

```
结论先给：
Q1 选 (a)。但不是裸抛；FactCheckRejected 只作为函数边界信号，调用点必须转成显式 NO_TRADE 状态。
Q2 NO_TRADE_FACT_CHECK_BLOCK = 当天有效 gate，交易日日切自动失效；不是人工复位。B：算可复现任务阻塞解冻，限最小变更。
C：沿用 safe_mode_reason/safe_mode_skipped 的命名与位置。
```

Then executable shapes.

Q1 code:
```
class FactCheckRejected(Exception):
    def __init__(self, payload: dict):
        self.payload = payload

try:
    candidates = ai_select(...)
except FactCheckRejected as e:
    p = e.payload
    assert p["empty_reason"] == "fact_check_all_rejected"
    assert p["freshness"] == "not_requested"
    enter_no_trade_fact_check_block(p)
    auto_judge.enqueue(p)
    log.event("NO_TRADE_FACT_CHECK_BLOCK", **p)
    return NO_TRADE_RESULT(p)
except Exception:
    raise
```
Caveat: If generic except before, rethrow. If not caught, top-level fatal.

Q2 state:
```
{
  "safe_mode_skipped": True,
  "safe_mode_reason": "NO_TRADE_FACT_CHECK_BLOCK",
  "empty_reason": "fact_check_all_rejected",
  "freshness": "not_requested",
  "scope": "trade_date",
  "trade_date": current_trade_date,
  "expires": "next_trade_date_open",
  "manual_reset": "optional_early_only"
}
```
Gate:
```
if block.active and block.trade_date == current_trade_date:
    return NO_TRADE
else:
    block.active = False
```
Not permanent. Manual reset optional.

B: as above.

Q3:
- AI_SELECT_ENABLED default False: e2e via main loop empty satisfies. Must bypass/monkeypatch + assert call_count>0.
- regime: if not in two strong trend states, call not hit. Must monkeypatch or direct call; assert regime.
- tool enabled: same.
- paper order adapter disabled/mocked: "进入 paper 订单"恒真. Assert called/not called.
- wide except: swallows FactCheckRejected. Must catch before generic and rethrow.
- auto_judge consumer missing: state exists but not on auto path. Assert enqueue and consumer effect.
- other call sites direct ai_select: bypass gate. Need single wrapper.
- reason only in log/context not read: same as nonexistent.

Q4:
Observations that disprove:
- red feed returns non-empty/no FactCheckRejected/no empty_reason.
- after catch, strategy vote/paper order still runs.
- fact_check_all_rejected indistinguishable from normal empty.
- block not visible in gate/auto_judge; or requires manual reset to start/expire.
- next trade date still blocked.
- uncaught exception continues.
- e2e passes only because switch/regime/tool disabled.

Need mention "A处理对，且不是只 monkeypatch 一个开关；要三条件同时固定并断言被调用". Good.

Potential final maybe too long? It's okay. Desired oververbosity 5. We can keep bullets.

Let's ensure no contradictions: User asked "⛔ 不要长篇推理" so no long rationale. We can give judgement and shape.

Let's final.
