# DeepSeek 咨询（2026-10-06）：账本 `#163` 步骤② —— 「LLM 空返回 / 推理吃光」的**修复形状**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含绝对路径/真实标识符）。
> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」。
> ⚠ 由来：账本 `#163` 步骤②（① 的 `task` 传播已于 2026-10-06 实测【已交付】）。
> ⚠ 喂给它的事实**逐条自核过**（见脚本 docstring 的「先量后问」）。

## 我的提问（全文）

> 你是资深 Python 后端 + LLM 应用工程师。请给我一个**修复形状**的裁决与理由。
> 先复述你从我给的事实里读到的约束，再回答。
> 
> ## 背景（一个长期在 Windows 上单机跑的量化系统，单进程；所有 LLM 调用走同一个客户端类）
> 
> 客户端有两个公开入口（其实是一个下层方法加两个薄壳），签名近似：
> 
>     def _completion(self, payload, task=None) -> dict:   # 发 HTTP，返回原始 body
>     def chat(self, prompt, system=None, temperature=None, max_tokens=None,
>              json_mode=False, task=None) -> str:         # 返回 message.content
>     def chat_structured(self, prompt, schema, ..., retry=1) -> dict   # 只对「schema 不合法」重试
> 
> ## 已实测的事实（都在真实运行日志上核实过，不是推测）
> 
> 1. `chat()` 的返回是**逐字透传** `body["choices"][0]["message"]["content"]` ——
>    **没有空值检查、没有长度检查**。
> 
> 2. 下层 `_completion` 的自动重试**只覆盖三类**：超时 / HTTP 5xx（含 429）/ 连接错误。
>    ⇒ **HTTP 200 但内容为空、且 `finish_reason == "length"` 这一类，完全不重试**，
>    直接把空串返回给调用方。
> 
> 3. 只读线上调用日志（2,643 行，跨 15 天）实测：`finish_reason == "length"` 共 10 行，
>    其中 7 行内容为空。⚠ 关键：这 10 行里有 4 行**预算本来已经很大**（2000 / 2000 / 1000 / 3000
>    输出 token），而 `response_chars` 仍然是 **0**。⇒ 「把 max_tokens 抬高」这条处方实测不足
>    （只测到 3000，更高未测）。
> 
> 4. ⚠ 同一个 **182 字符的 prompt**，在相隔 **13 天**的两个时刻**两次完全同形失败**
>    （都是 0 字符输出 / finish_reason=length / empty=1）；而**紧随其后**的 243 字符 prompt
>    一次成功（1312 字符）、一次失败。⇒ 现象上更像「**这批 prompt 让模型推理打转、把预算吃光**」，
>    ⛔ 不是「预算给小了」。
> 
> 5. 这个 provider 的模型是**带思维链的推理模型**：token 先被推理消耗，剩下的才给正文。
> 
> 6. 同一族的上一条账本项曾经以**逐调用点**的方式修过：
>    `if not body or len(body) < 20: body = None`，然后走**那个调用方自己**的降级路径。
> 
> 7. 该客户端有 **26 个调用点**（生产源码 / 一次性脚本 / 评测 harness）。
>    ⚠ 其中**有些本来就该返回很短的东西**（严格 JSON 分类器、yes/no、单个数字）。
> 
> 8. 本项目的硬纪律（我按它提问，也请你把答案落在这个框架里）：
>    · 「**接线的判据是：它真的出现在被消费的输出里了吗**」—— ⛔ 只看「代码里加了守卫」不算。
>    · 「**按你看见过的那一次失败造的守卫，只在那个方向上有效**」。
>    · 加任何「如果 X 就 Y」的守卫/熔断/降级时，必须能回答：**X 是【我见过】的那一种，
>      还是我【定义】的那一类？**
>    · 「**半个修复比没有修复更误导**」。
> 
> ## 请你回答（逐条，给理由，允许说「证据不足，先别改」）
> 
> **Q1 落点**：这条守卫该放在**客户端层**（下层方法里），还是**调用点层**（像第 6 条那样逐个改）？
>    客户端层的**爆炸半径**具体是什么（结合第 7 条）？有没有第三种落点？
> 
> **Q2 动作**：若放在客户端层，遇到「HTTP 200 + 空内容 + finish_reason=length」时应该
>    (a) 重试、(b) 抛异常、(c) 返回哨兵值、(d) 什么都不做只记日志 —— 选哪个？
>    若选重试：**重试什么变了**？（同样的 prompt + 同样的参数重发，凭什么这次不空？
>    如果答案是「抬高 max_tokens」，第 3 条已经把这条路削弱了。）
>    如果有需要改参数的智能重试，请给出**可证伪的失败模式**。
> 
> **Q3 怎么区分**：「本来就该很短」（第 7 条）与「被推理吃光」这两者，在**不引入新元数据**的前提下
>    分得开吗？如果分不开，最小需要加什么？
> 
> **Q4 根因**：结合第 4、5 条，你认为更可能的根因是什么？如果有**比「加兜底」更靠上游**的修法
>    （例如：对推理模型不设 `max_tokens`、或设一个下限、或换一种 prompt 结构、
>    或把「推理 token 与正文 token」在协议层分开），请给出来，并说明它在第 3 条的事实下为何更强/更弱。
> 
> **Q5 判据**：这个修复完成后，**「做完」长什么样**？请给一条**能拿已知坏样本喂进去、
>    它必须变红**的判据（本项目要求：新守卫必须拿已知坏版本喂一遍证明会红，
>    且要区分「它跑了」和「它真的出现在被消费的输出里」）。
> 
> **Q6 反对意见**：如果你认为**现在最该做的其实是「不改客户端」**，请直接说，并给理由
>    （本项目有「机制冻结」纪律：改机制需要触发条件）。

### 结论（`content`）

先复述我从你给的事实里读到的约束：

- 所有 LLM 调用走同一个客户端；`_completion` 发 HTTP 返回 raw body，`chat` 只返回 `message.content` 字符串，`chat_structured` 只在 schema 不合法时重试。
- `chat` 对 content **无空值检查、无长度检查**，逐字透传。
- `_completion` 的自动重试只覆盖 timeout / HTTP 5xx / 429 / 连接错误；**HTTP 200 + 空 content + `finish_reason=length` 完全不重试**。
- 2,643 行日志 / 15 天里，`finish_reason=length` 10 行，其中 7 行 content 为空；其中 4 行 max_tokens 已是 1000/2000/2000/3000，仍然 `response_chars=0`。
- 同一个 182 字符 prompt 相隔 13 天两次同形失败；紧随其后的 243 字符 prompt 一成一败。更像 prompt 让推理模型打转，不是单纯预算给小了。
- 该 provider 是带思维链的推理模型，token 先被推理消耗，剩余才给正文。
- 上一轮同类修复是逐调用点：`if not body or len(body) < 20: body = None`，然后调用方自己降级。
- 客户端有 26 个调用点，有些调用点合法地返回很短：严格 JSON 分类器、yes/no、单个数字。
- 硬纪律：必须出现在被消费输出里才算接线；只按见过的失败造守卫；必须回答 X 是“见过的那一种”还是“定义的那一类”；半个修复比没有修复更误导。

---

## 总裁决

我的裁决是：

> **不要改 `_completion` 的自动重试机制，也不要改 `chat()` 的默认返回契约。**  
> 精确识别应放在客户端的 raw body 边界；行为动作应放在调用点或任务级包装层。  
> 如果确实要加客户端入口，加“严格入口”如 `chat_checked`，让它对 `empty + length` 抛 typed exception；不要让它默认盲重试，也不要返回哨兵污染 26 个调用点。  
> 更靠上游的修法优先：对简单任务禁用/降低 reasoning，对推理任务分离 reasoning 与正文预算，或至少给正文留 reserve。单纯抬高 `max_tokens` 在当前证据下不是主修法。

---

## Q1 落点：客户端层还是调用点层？

**裁决：行为修复放调用点/任务包装层；客户端层只做精确识别与可选严格入口。**

理由：

1. **客户端层的爆炸半径是 26 个调用点。**
   - 生产源码、一次性脚本、评测 harness 全都会被同一个 `chat()` 或 `_completion` 行为变化影响。
   - 如果客户端抛异常，未捕获的脚本/eval 会直接崩。
   - 如果客户端返回哨兵如 `None`，`chat()` 的 `-> str` 契约被破坏，下游可能把 `None` 拼进字符串、写进日志、喂给解析器，形成半个修复。
   - 如果客户端盲重试，所有调用点的延迟和成本一起上升，且当前证据不支持“重发就能好”。
   - 如果只记日志，没有进入被消费输出，按你的纪律不算修复。

2. **第 7 条说明不能全局收窄“短输出”。**
   - 严格 JSON 分类器、yes/no、单个数字本来就可能短。
   - 如果使用 `len(content) < 20` 这类全局守卫，就是你在纪律里说的“我定义的那一类”，不是“我见过的那一种”。
   - 你见过的失败是更窄的：`HTTP 200 + content == "" + finish_reason == "length"`。这个 X 比 `len < 20` 安全得多。

3. **但纯调用点层也有一个现实问题：`chat()` 只返回 content，丢掉了 `finish_reason`。**
   - 调用点如果只用 `chat()`，它只能看到空串，分不清“空串 + length”还是别的空。
   - 所以更合理的落点是：客户端 raw body 层提供精确分类，调用点决定动作。
   - 第三种落点就是：`chat_checked` / `chat_with_meta` / 任务级 wrapper。
     - `chat_checked(..., allow_empty=False)`：对 `empty + length` 抛 `EmptyCompletionError`。
     - 调用点捕获后走自己的降级路径。
     - 对结构化调用点，`chat_structured` 天然要求非空且 schema 合法，可以把 `empty + length` 视为 schema 失败的一种。
     - 对 yes/no、单数字、短 JSON 分类器，继续用 `chat()` 或显式 `allow_empty=True`，不要被全局守卫误伤。

所以：  
**不要全局改 `chat()` 默认行为；新增严格入口；动作在调用点。**

---

## Q2 动作：重试、抛异常、哨兵、还是只记日志？

**裁决：若落在客户端严格入口，选 (b) 抛异常，typ 是 `EmptyCompletionError` 之类；调用点捕获后走本地降级。**

为什么不选其他：

- **(a) 盲重试不成立。**
  - 同样 prompt + 同样参数重发，凭什么这次不空？
  - 你的事实 4 已经给出反例：同一个 182 字符 prompt 相隔 13 天两次同形失败。
  - 如果温度 > 0，重试可能靠随机性碰巧成功，但这不是机制修复，成本也不可控。
  - 如果温度 = 0，重试基本是复现。
  - 如果改成“抬高 max_tokens”，事实 3 已经削弱：1000/2000/2000/3000 仍然 `response_chars=0`。至少到 3000 为止，抬高预算不是充分条件。

- **(c) 返回哨兵不选。**
  - `chat()` 返回 `str`。返回 `None`、`""`、特殊对象都会破坏调用点预期。
  - 如果哨兵最终被 f-string 或日志消费，等于把空串换了个名字，仍然污染输出。
  - 如果要严格，抛异常比哨兵更早暴露。

- **(d) 只记日志不选。**
  - 日志不会进入被消费输出。
  - 按你的纪律，“代码里加了守卫”不算，必须真的改变下游消费结果。

**如果未来要做智能重试，重试必须改变可证伪的变量，而不是同 prompt 同参数。**

可考虑的改变：

1. 降低或关闭 reasoning effort。
   - 失败模式：关闭 reasoning 后仍 `empty + length`，说明不是推理预算问题。
   - 失败模式：正文出来了，但 JSON/schema 坏了，说明该任务不能简单关推理。

2. 如果 API 暴露 reasoning_tokens / reasoning_content，按 reasoning 消耗动态加正文 reserve。
   - 失败模式：重试后 reasoning_tokens 再次等于 `max_tokens`，content 仍为空。
   - 失败模式：提高到 2 倍预算后仍 `empty + length`，说明是打转/不收敛，不是预算不足。

3. 修改 prompt 结构，例如要求只输出最终答案、限定 schema、消歧。
   - 失败模式：同 182 字符 prompt 加约束后仍 `empty + length`，说明不是 prompt 歧义导致。

但这些都应在任务包装层做，因为客户端不知道“这个 prompt 改法是否安全”。

---

## Q3 怎么区分“本来就该很短”和“被推理吃光”？

**已见失败可以分开，不引入新 provider 元数据也能分开。**

你见过的失败是：

```text
HTTP 200
content == ""
finish_reason == "length"
```

本来就该很短的输出：

```text
yes / no / 1 / {"label":"x"}
```

它们通常是：

```text
content != ""
finish_reason == "stop"
```

所以精确守卫应该是：

```python
if finish_reason == "length" and content == "":
    ...
```

而不是：

```python
if len(content) < 20:
    ...
```

后者是你“定义”的短输出类，会误伤合法短输出，尤其是第 7 条里的分类器、yes/no、单数字。

但如果你问的是更一般的区分：

- “content 非空但很短，且 `finish_reason=length`”到底是合法短输出，还是被推理吃光后只挤出一个 token？
- 这个仅靠 content 长度分不开。
- 例如 `max_tokens=1` 时输出 `"1"` 也可能 `finish_reason=length`。

这时最小需要加的是以下之一：

1. 捕获 provider 已有的 usage 细节：
   - `usage.completion_tokens_details.reasoning_tokens`
   - `usage.completion_tokens`
   - 如果有 `message.reasoning_content`，也记录。
2. 或者每个调用点声明契约：
   - `allow_empty`
   - `allow_truncated`
   - `min_content_chars`
   - `schema`
   - `expected_finish_reasons`

结论：

- 对当前已见失败，`empty + length` 足够区分。
- 对一般性“短但合法 vs 被截断”，需要 per-call 契约或 reasoning token 元数据。
- 当前 `chat()` 丢掉了 `finish_reason`，所以要在客户端严格入口里检查 raw body，或者让调用点拿到元数据。

---

## Q4 根因：更可能是什么？有没有比加兜底更靠上游的修法？

**更可能的根因：特定 prompt 触发推理模型在思维链里打转/不收敛，把总 completion budget 全部消耗在 reasoning tokens 上，导致最终正文 0 token。**

支持：

- 同一个 182 字符 prompt 相隔 13 天两次同形失败。
- 243 字符 prompt 一次成功一次失败。
- 预算 1000/2000/2000/3000 仍然 0 字符。
- provider 是带思维链的推理模型，token 先给推理，再给正文。

所以这不是简单的“预算给小了”。更像“这类 prompt 让模型不收敛”。

比“加兜底”更靠上游的修法，按强弱排序：

1. **协议层分离 reasoning 与正文预算。**
   - 如果 API 支持 `reasoning_effort`、thinking budget、`max_completion_tokens`、或 reasoning/content 分离字段，优先用。
   - 关键是保证最终正文至少有 reserve，而不是让推理把总预算吃光。
   - 这比客户端兜底强，因为它直接解决“正文 0 token”的机制。
   - 但如果 provider 只暴露一个总 `max_tokens`，这个修法不成立。

2. **对不需要推理的任务禁用 reasoning 或降到最低。**
   - 严格 JSON 分类器、yes/no、单个数字，本来不需要 CoT。
   - 第 7 条的合法短输出调用点最适合这条。
   - 强，因为这些任务既不需要推理，也不会被“合法短输出”问题困扰。

3. **改 prompt 结构。**
   - 明确要求只输出最终答案。
   - 给出 schema 或枚举。
   - 对 182 字符那类 prompt 做消歧、加约束、加“无法判断时输出 X”。
   - 如果失败是 prompt-induced loop，这条很强；否则弱。
   - 可证伪：同 prompt 加约束后仍 `empty + length`。

4. **两阶段调用。**
   - 第一阶段让推理模型输出短结论/计划。
   - 第二阶段用非推理模型或结构化生成最终答案。
   - 强在隔离预算，弱在增加调用、延迟、成本。

5. **抬高 max_tokens 或设下限。**
   - 当前证据下最弱。
   - 事实 3 说明至少到 3000 不够。
   - 如果要做，必须基于 reasoning_tokens 分布设置，而不是拍脑袋设下限。
   - 对打转类 prompt，任何有限预算都可能被吃光。

所以：  
**优先修 reasoning 预算/effort 和 prompt 结构；客户端兜底只应是最后防线，不应是主修法。**

---

## Q5 判据：修复完成后，“做完”长什么样？

**判据必须落在被消费输出上，不能只看客户端日志或守卫计数。**

给一个可操作的判据：

拿已知坏样本，也就是那个 182 字符 prompt，或者日志里 `finish_reason=length` 且 `response_chars=0` 的 raw body，喂进真实调用点。

构造 fake provider 返回：

```python
{
    "choices": [{
        "finish_reason": "length",
        "message": {"content": ""}
    }]
}
```

然后跑真实消费者：

```python
def consume():
    out = client.chat(prompt)
    return downstream_decision(out)
```

旧代码必须变红：

- 旧代码会让 `out == ""`。
- `downstream_decision("")` 会拿到空串，或者解析出非法/默认值。
- 测试断言“下游决策必须是 fallback 决策，且带 degraded 原因，例如 `source="fallback:empty_length"`”时，旧代码失败。

新代码必须通过：

- 如果策略是抛异常：`consume()` 抛出 `EmptyCompletionError`，调用点捕获后走 fallback。
- 断言下游真正消费的是 fallback 结果，例如：

```python
assert result.source == "fallback:empty_length"
assert result.value in valid_fallback_values
```

- 不能只断言 `guard_triggered == 1`。
- 要断言“空串没有进入 downstream_decision 的输入”。
- 如果你只加了日志，但仍然把 `""` 传给下游，这个测试仍然红。

同时加反向控制：

- 喂 `finish_reason="stop", content="yes"`。
- 喂 `finish_reason="stop", content="1"`。
- 喂 `finish_reason="stop", content='{"label":"x"}'`。
- 这些必须不触发新守卫。

这样能证明两件事：

1. 新守卫真的出现在被消费输出里。
2. 它不是用 `len < 20` 这种定义类守卫误伤合法短输出。

---

## Q6 反对意见：现在最该做的是不改客户端吗？

**直接说：是的，现在最该做的是不改客户端默认机制。**

理由：

1. **爆炸半径太大。**
   - 26 个调用点，生产、脚本、eval 混在一起。
   - 改 `_completion` 重试或 `chat()` 默认返回，会同时影响所有调用点。
   - 客户端不知道哪个调用点可以空、哪个不能空、降级应该是什么。

2. **当前证据不支持盲重试或全局抬高预算。**
   - 同 182 字符 prompt 两次同形失败。
   - 3000 输出 token 仍然 0 字符。
   - 盲重试很可能只是重复烧钱。

3. **哨兵和全局异常都会制造半个修复。**
   - 哨兵破坏 `str` 契约，可能被下游继续消费。
   - 全局异常会让未捕获的脚本/eval 崩溃，或者迫使所有调用点写通用 try/except。
   - 只记日志则没有接线。

4. **机制冻结下，触发条件不足。**
   - 现在有真实失败，但还不足以证明“改公共客户端默认行为”是安全且必要的。
   - 更合理的是：
     - 客户端加非行为性 telemetry，记录 `empty + length` 按调用点分布。
     - 新增 additive 严格入口 `chat_checked`。
     - 对已确认“空串会被消费且不能为空”的调用点，加精确守卫并走本地降级。
     - 对简单任务禁 reasoning 或降 effort。
     - 对推理任务分离 reasoning/answer 预算。

如果未来出现这些触发条件，再考虑改客户端默认机制：

- 同一个精确 `empty + length` 守卫在多个调用点重复出现。
- 多个调用点都因为空串污染了被消费输出。
- provider 侧提供了统一可配置的 reasoning 预算，客户端可以安全统一处理。
- 有回放测试证明客户端默认抛异常或严格入口不会误伤合法短输出。

在那之前，**客户端默认行为冻结；修复落在调用点、任务包装层和上游推理预算上。**

### 推理链（`reasoning_content`）

我们需要回答中文。需要先复述从事实读到的约束，然后逐条 Q1-Q6。需要资深 Python 后端 + LLM 应用工程师。必须遵守框架：接线判据、按见过失败造守卫只在方向有效、X 是见过还是定义、半个修复更误导。需要裁决与理由。用户要求“修复形状”的裁决与理由。要允许证据不足先别改。需要仔细分析。

我们需要 parse facts.

背景：Windows 单机量化系统，单进程；所有 LLM 调用走同一个客户端类。公开入口：_completion(payload, task=None)->dict raw body; chat(prompt,...)->str content; chat_structured prompt schema retry=1 only schema invalid retry.

事实：
1 chat returns content verbatim no empty/length check.
2 _completion auto retry only timeout/HTTP 5xx incl 429/conn errors. HTTP 200 empty with finish_reason length no retry.
3 logs 2643 lines 15 days: finish_reason length 10 rows, 7 empty. 4 rows budget large (2000/2000/1000/3000 output tokens) and response_chars 0. So increasing max_tokens insufficient up to 3000.
4 same 182-char prompt 13 days apart two same-shape failures (0 chars output / finish_reason=length / empty=1); next 243-char prompt once success (1312 chars) once failure. Suggests prompt makes model reasoning loop and consumes budget, not budget too small.
5 provider model is reasoning with CoT: tokens first consumed by reasoning, remainder for content.
6 same family previous ledger item fixed per call site: if not body or len(body)<20: body=None then caller own fallback.
7 client has 26 call sites (production/temporary scripts/eval harness). Some legitimately return very short: strict JSON classifier, yes/no, single number.
8 hard discipline:
- wiring criterion: did it actually appear in consumed output? Adding guard in code doesn't count.
- guard made from one observed failure only effective in that direction.
- any if X then Y guard/circuit/fallback must answer: X is "I have seen" kind or "I define" class?
- half fix worse than no fix.

Need answer Q1-Q6.

We need decide location. Likely client layer? Need consider explosion radius: client has 26 call sites, some legit short. If client-layer rejects empty only? The specific condition HTTP 200 + empty content + finish_reason=length. That condition is observed. But "empty content" may legitimately be empty? Some call sites yes/no/single number could be empty? Not likely legitimate empty, but strict JSON classifier might return `{}` not empty. yes/no likely nonempty. Single number nonempty. However, if `finish_reason=length` and content empty, it's almost certainly not legitimate short? Could a yes/no with max_tokens too low be truncated before content? But if content empty with length, it's not a valid short output. If content length <20 but finish_reason=stop maybe legitimate. The previous guard `if not body or len(body)<20` at call site was per-call. If we put at client layer `if finish_reason == length and content == ""` then action? But returning None would break chat() return type str and 26 call sites. Throwing exception might break all unless catch. Retrying? Need decide. Explosion radius: 26 call sites, some expect str. Client layer guard that changes return to sentinel/exception affects all. If only log no behavior, wiring not in consumed output. If only for empty + length, legitimate short unaffected because they have stop and non-empty. But call sites may not handle exception. Per-call fallback knows semantics. Third location: wrapper/decorator at selected call sites? Or at a higher "task profile" layer? Or introduce new method `chat_checked`? Or middleware in call graph? Need propose.

We need answer Q2 action. If client layer, choose? Options: retry, raise, sentinel, log. Need reason. If retry same prompt same params? Evidence says same prompt two times both fail 13 days apart. Same prompt + same params likely deterministic-ish but not fully; maybe temperature causes variance? But 0 chars length means reasoning consumed all; retry may repeat. If answer "raise max_tokens", Q3 weakened; especially large 3000 still 0. If intelligent retry changes params, what changes? Could disable reasoning? Not in signature. Could set max_tokens higher? Weak. Could retry with prompt modification? Need not at client layer because doesn't know task semantics. Could retry with `max_tokens` increased if not already at cap, but for observed failures at 3000 no. Could retry with temperature lower? Doesn't address reasoning loop. Could retry with a directive "Do not include reasoning, answer directly" or "Return final answer now" appended? That changes prompt; may work but provider reasoning model may still. Need falsifiable failure mode: after retry with increased max_tokens, if still `finish_reason=length` and empty, or reasoning token count still consumes all; specifically for known 182-char prompt, N retries with max_tokens=2x/4x still 0 content or finish_reason=length. If no reasoning token metadata, can't isolate. Or retry with "final answer only" may produce content but degrade JSON? Need per task.

Maybe best: at client layer, do not silently retry same; raise a typed exception or return sentinel? But chat returns str, call sites not expecting. If we choose raise, it's visible in consumed output? The call site must catch. At client layer raising affects all 26. If not caught, process crashes. In quant single process, crashing maybe unacceptable. If caught generically, maybe fallback. But "wiring criterion" requires it appears in consumed output. A raise only if callers catch and take fallback. Need per-call. If client layer returns sentinel e.g. None, then type break; call sites may treat as string and propagate `None` to output? Half fix. If return empty string with logged flag, no fix. If raise only on empty+length, call sites can catch? But 26 call sites need handle? Explosion.

Could choose client layer: raise a dedicated exception `EmptyCompletionError` only for `finish_reason == "length" and content == ""`. Then call sites that need fallback catch it. But if many don't, production crash. Alternatively, client layer logs and raises? Hmm.

Maybe third location: add a new public method `chat_or_raise`/`chat_checked` and migrate only call sites where empty is invalid and has fallback. Keep `chat` unchanged for short-output call sites and scripts. Or add a parameter `allow_empty=False` default? But default changes behavior. Or add an adapter at "consumption boundary" for each call site. Because only call site knows whether empty is valid. But condition empty+length is not "short", it's invalid. However Q1 asks if client layer or call point. We can say: client layer only for detection/classification/telemetry, not final action. Final action must be call-site or a new wrapper at call site. The third location: a thin "task-specific adapter" or wrapper method with explicit policy per call site, e.g., `call_json_classifier`, `call_signal`, etc. Or a decorator at the boundary where output is consumed. Need answer.

Q3: distinguish "legitimately short" vs "reasoning ate budget" without new metadata. Using existing response metadata: finish_reason. Legit short yes/no/single number typically finish_reason == "stop" and content non-empty. Reasoning ate budget has finish_reason == "length" and content == "". But what about legit short truncated? If max_tokens too low and finish_reason length with content maybe partial. For strict JSON classifier, if length and content not empty but invalid JSON, chat_structured retries. For empty+length, no legitimate short because a valid yes/no/number cannot be empty. So the specific X "HTTP 200 + content empty + finish_reason=length" separates from "legitimately short" without new metadata. But if question is "本来就该很短" vs "被推理吃光" in general for short content, finish_reason may distinguish: short but complete = stop; reasoning ate = length and empty. However if model consumes reasoning and then emits a one-token answer just as length? finish_reason length with content "1"? Could be truncated? But legitimate single number "1" with finish_reason length? If max_tokens exactly enough for "1" but not stop? Actually finish_reason length means generation hit max_tokens. A single number with finish_reason length could be legitimate if max_tokens=1. But if configured max_tokens=1 and output "1", finish_reason length. That would be legitimate short. So empty+length is safe. If content non-empty+length could be legitimate or truncated. To distinguish reasoning ate budget from legit short generally, need reasoning token counts or allow max_tokens. But for observed failure, empty+length is enough to classify as abnormal. Minimum add if want robust: capture provider's `usage.completion_tokens_details.reasoning_tokens` or raw `reasoning_content` if available; or set a minimum max_tokens for reasoning models; or separate reasoning and content budgets. But no new metadata? Existing finish_reason and content length. For empty+length, yes distinguishable.

Q4 root cause: reasoning model spends all tokens on CoT, leaves none for final content. The same 182-char prompt failed identically 13 days apart, likely prompt triggers reasoning loop / no termination. Not budget too small; raising to 3000 didn't help. More upstream fix: for reasoning models, don't set `max_tokens`? But if no max_tokens, provider may use default or allow model to finish; risk unbounded cost/latency. Or set max_tokens lower? Wait if no max_tokens, model can generate reasoning and then content. If provider default enough, solves. But for quant system, unbounded cost. Could set max_tokens as upper bound but also set reasoning budget separately if API supports `reasoning_effort`, `thinking.budget_tokens`, `max_completion_tokens` vs `max_tokens`? Need be generic. The prompt says provider model is reasoning with CoT, tokens first consumed by reasoning. Maybe API has `max_tokens` including reasoning. If no separate field, setting max_tokens high enough. But facts show 3000 still 0 for some. Could set a floor e.g., minimum 4096/8192? But only tested up to 3000; not verified. Stronger: use provider's reasoning control: disable reasoning for tasks that don't need it; set `reasoning_effort` low; use `max_completion_tokens` if it excludes reasoning? Need know provider? Not specified. Could be OpenAI o-series? They use `max_completion_tokens` includes reasoning? Actually OpenAI o1 uses `max_completion_tokens` to bound total completion incl reasoning? Hmm. Some providers return `reasoning_content` separate (DeepSeek, Anthropic). For reasoning models, often `max_tokens` limits final answer? In Anthropic extended thinking, `max_tokens` includes both thinking and answer? Actually Claude extended thinking: `max_tokens` is max total tokens for thinking + answer? Thinking budget separate `thinking.budget_tokens`, but total must be less than max_tokens. If thinking budget consumes all max_tokens, no answer, stop_reason max_tokens. Could set `max_tokens` > `thinking.budget_tokens` by margin. DeepSeek reasoner: `max_tokens` is final answer max? reasoning tokens separate? Not sure.

We should avoid provider-specific unless can phrase. More upstream: separate budgets or ensure answer reserve: set total max_tokens = reasoning_budget + answer_reserve, or if API only total, set total to higher than observed reasoning token count; monitor reasoning_tokens; for prompts that loop, change prompt. Also prompt structure: ask model to produce concise plan, or provide final answer first? But with CoT models, forcing answer may hurt. For classification/yes/no, disable reasoning. For quant tasks, maybe use non-reasoning model for simple extraction. Also add a lower bound? Wait if problem is reasoning loop, raising max_tokens only delays; but if model eventually exits after 4000 reasoning tokens, then 3000 empty but 8000 works. Fact: 4 rows budget large 2000/2000/1000/3000 still 0. It only says up to 3000 insufficient. Could be 8000 works. But fact 4 same prompt 13 days apart 0; "更像推理打转". So raising is weak. Need evidence: measure reasoning_tokens vs content_tokens. If reasoning_tokens reaches max_tokens and no content, it's a loop/no-answer. Then more budget may or may not solve. If with 2x budget it still empty and reasoning_tokens also doubles to max, then loop. If it emits content at 3500, then budget issue. Falsifiable.

Q5 criteria: After fix, "done" looks like: For known bad samples (the 182-char prompt and maybe 7 empty length logs), the system must no longer deliver empty string as if valid. Specifically a regression test/replay harness feeding known bad samples into the same client path, assert consumed output: if policy is fallback, final consumed artifact is either valid fallback with explicit degraded flag, or raises/retries until non-empty; never empty string. Need red with old version: run test against current code and it fails: `chat()` returns "" and consumer uses it. The test must check at consumption boundary, not just client logs. E.g., for a call site that consumes `chat()`, monkeypatch provider to replay raw body with `finish_reason=length`, content "". Old code: consumer receives "" and test detects invalid output consumed (e.g., parser returns None? Actually test should assert "consumer output is non-empty valid answer or fallback"; old code fails because it passes ""). New code: consumer either returns fallback sentinel or raises `EmptyCompletionError` and the call site's fallback is invoked; assert fallback output is what downstream uses. Also ensure legitimate short outputs still pass: feed raw body with `finish_reason=stop`, content "yes" or "1" or `{"label":"x"}`; new guard must not red. Need distinguish "it ran" vs "it appeared in consumed output": inject a tracing flag/counter? The test should inspect the actual downstream return/decision, not just exception/log. For fallback, check downstream decision variable equals fallback. For retry, check final answer is non-empty and the raw empty body did not reach consumer. Also maybe add telemetry: `empty_length_events` count plus `guard_recovered` count, but wiring criterion requires consumed output.

Q6: If think should not change client now? Need decide. The prompt asks "If you think now most should actually be 'don't change client', say directly". We need maybe recommend "don't change client layer as first move; do instrument + call-site fix only where consumed." Is that "不改客户端"? We can say: 现在最该做的不是改客户端 `_completion`/`chat` 的通用行为，而是先不改客户端机制；在客户端加只读分类/日志? But "机制冻结" says changing mechanism needs trigger. The trigger? We have 7 empty rows in 15 days. Is that enough? It's a real production failure. But not all call sites affected? Need maybe not change client because explosion radius and half fix. Instead add per-call guard at known consumed call sites? But Q1 asks location. We can conclude: detection/classification in client (non-behavioral) + action at call-site/wrapper. If "不改客户端" means no behavior change in client, yes. But if they require fix shape, maybe choose client layer detection + call-site action.

Need craft final answer: First restate constraints. Then Q1-Q6.

Let's deeply reason each.

Q1 落点:
- The failure fact: HTTP 200, content "", finish_reason "length". This is a transport-success but semantic-failure. `_completion` deals with HTTP/transport; it can classify. `chat` is thin shell, returns str. 26 call sites. Some legitimate short outputs. If client layer injects global guard, it cannot know whether empty is acceptable. But condition empty+length is likely never acceptable? Wait could a call site legitimately return empty? Suppose strict JSON classifier with max_tokens maybe if no label? Shouldn't. Yes/no/single number shouldn't be empty. But maybe some call site expects empty string as "no comment"? Not listed. Still, client layer cannot know what fallback to use; it only can raise/retry/sentinel. Any of these changes contract for all 26. Explosion radius: all call sites, production scripts, eval harness; scripts may not catch exceptions; eval harness may crash; short-output call sites may be affected if guard too broad (e.g., len<20) but if condition empty+length, short-output with stop unaffected. However if a legitimate short output with `finish_reason=length` and content empty? Not likely. But if max_tokens=1 and model outputs ""? Not legitimate. Still, if guard raises, all call sites need handling. If sentinel, type violation. If retry, global cost/latency, may loop. If log only, not wiring.

- Call-point layer: knows expected shape and fallback. Existing ledger item did per-call `if not body or len<body<20: body=None` then caller fallback. But that guard was based on `len<20`, not finish_reason. It can affect legitimate short outputs. That's a caution: the previous guard's X was "I define a class" (len<20) not "I have seen" (empty+length). It may already be a half fix at those call sites. For new fix, use precise X: empty+length. But action at call site.

- Third location: shared wrapper/adapter per task family or policy layer. E.g., `chat_checked(prompt, ..., allow_empty=False, on_empty='raise')` used by call sites that need non-empty; or a `CompletionPolicy` object. Or a decorator `@require_non_empty` around only the call sites where empty is invalid. This centralizes detection but action remains at consumption boundary. Another third location: `chat_structured` already has retry for schema invalid; could treat empty+length as schema invalid? But only for structured call sites. That could be a third: extend `chat_structured` to raise/retry on empty length because structured outputs are never legitimately empty. But unstructured call sites still. And note chat_structured retry only schema invalid; if content empty, JSON parsing fails, so it already retries? Wait fact 2 says chat_structured only retries schema invalid. If content empty, `json.loads("")` raises JSONDecodeError. Does that count as schema invalid? Likely yes? The description says "只对「schema 不合法」重试". Empty string is invalid JSON/schema. So chat_structured may already retry? But maybe not if it doesn't parse? Hmm. But facts mention chat() no empty check. chat_structured might catch. Not central. Could mention structured path is separate.

Need answer "该放在客户端层，还是调用点层？" Maybe verdict: Put "识别与抛错" in client layer at `chat`/`_completion` only as classification, but "降级/重试/补救" at call point or task wrapper. If forced single落点: call-point layer for behavior; client layer only telemetry/exception if you can update all. But Q2 asks "若放在客户端层..." We can say if you insist on client layer, raise typed exception (b) for exact condition, not retry/sentinel. But better: client layer can raise `EmptyReasoningExhausted` only when exact condition; call sites that can tolerate empty must opt out (`allow_empty=True`). However default change affects 26. Maybe default should be current behavior for backward compat; new checked wrapper uses strict. Hmm.

Maybe final recommendation: 
- 客户端层：只做精确分类和可观测性，不改 `chat()` 默认返回；或者新增 `chat_checked(..., on_empty="raise")`。
- 调用点层：对已知会被消费且不能为空的调用点，使用 `chat_checked` 或捕获异常走本地降级。
- 对本来就该很短的调用点：继续用 `chat()`，但可加断言 `finish_reason != length`? But chat doesn't expose finish_reason. Need new method returning raw body? `_completion` returns body. Could call `_completion`? But public? Hmm. Better `chat_checked` returns str or raises.

Q2 动作:
Given exact condition HTTP 200 + content empty + finish_reason length. Options:
(a) retry
(b) raise
(c) sentinel
(d) log only
Need choose. At client layer, (b) raise typed exception is cleanest: it doesn't invent a fallback, doesn't silently return empty, doesn't incur blind cost. But if not caught, crash. In single-process quant, crashing may be better than using empty. But some call sites may not catch. If we choose raise globally, explosion. So if client layer default, maybe (b) with opt-out for scripts? But 26 call sites. 
If call-point, action can be (b) plus local fallback. The client layer can raise; call point catches. But if client layer raises, all call sites must catch. Alternatively client layer returns raw body? Hmm.

What about sentinel? `None` violates str. Could use `""` with flag? No. Could raise is better.

Retry: same prompt+same params? Evidence: same 182-char prompt failed identically 13 days apart. Temperature? If temperature >0, retry may vary; but 0 chars length means reasoning loop; likely repeats. If temperature=0, even more. If retry with increased max_tokens, fact 3 says 3000 still 0, so not enough. If retry with a modified prompt ("answer directly without reasoning" / "stop thinking and output final JSON"), that's changing task semantics and may be useful for simple tasks, but at client layer cannot know. If retry with lowering reasoning effort, that's provider-specific and not in signature. So retry at client layer is a blind retry, likely futile and costly. If intelligent retry, need explicit failure modes:
- Change: on empty+length, retry once with `max_tokens = min(provider_max, max(max_tokens*2, observed_reasoning_tokens + answer_reserve))` if usage has reasoning tokens. Falsifiable: If new call still returns `finish_reason=length` and empty, or if reasoning_tokens again reaches max_tokens (no content), then "more budget" hypothesis false for that prompt.
- Change: retry with `reasoning_effort="low"` or disable thinking for task categories where CoT not needed (classifier/yes/no). Falsifiable: if after disabling reasoning it returns valid non-empty content, then budget interaction; if still empty, cause elsewhere.
- Change: retry with prompt suffix "You must output only the final answer; do not include chain-of-thought." Falsifiable: if provider still spends all tokens on hidden reasoning, content remains empty; or if it outputs invalid JSON because no reasoning, task-specific. 
But at client layer, cannot know if prompt modification is safe. So don't.

(c) sentinel: if return `None`/`""`? `None` breaks type; `""` is the bug. Could return a sentinel object but call sites expect str, e.g., `""` or `None`; downstream might format into f-string and consume as empty. Half fix. If sentinel is class `EmptyCompletion`, then operations fail loudly. But that's effectively raising later. Not better.

(d) log only: not wired; fails criterion. Could be interim if no fallback. But not a fix.

Thus Q2: If client layer, choose (b) raise typed exception for exact condition. If call point, catch and use local fallback. Do not retry same. If you must retry, only with a falsifiable changed variable and only at call-site/task wrapper, not blind.

Q3:
Without new metadata, exact condition empty + finish_reason=length distinguishes from legitimate short outputs because legitimate short outputs are non-empty and usually finish_reason=stop. But if you ask "本来就该很短" vs "被推理吃光" for non-empty short outputs, finish_reason=length + content length 1 could be ambiguous if max_tokens=1. Need new metadata to robustly distinguish: reasoning token count / `reasoning_content` / usage details, or a per-call expected max length and finish_reason. Minimum to add: record and inspect provider raw body fields: `finish_reason`, `usage.completion_tokens_details.reasoning_tokens`, `usage.completion_tokens`, maybe `message.reasoning_content` if available. Or add per-call policy: `allow_empty`, `allow_truncated`, `min_content_chars`, `expected_finish_reasons`. But "不引入新元数据" maybe ask within response metadata? Existing metadata includes finish_reason, response_chars. We can say for the observed failure, yes: empty+length is enough. For general "short but valid vs truncated by reasoning", no, not without new metadata or per-call schema. Min: capture provider usage reasoning tokens and set per-call expected non-empty schema. If provider doesn't expose, need per-call contract: "this call must be non-empty and match schema"; then empty+length is invalid. That's not new metadata in response, but new config at call sites. 
Need phrase: X = "HTTP 200 + content=='' + finish_reason=='length'" is an observed event, not a defined len<20 class. It does not collide with yes/no/1/JSON because those are non-empty. So don't use len<20 global guard.

Q4 root cause:
Likely reasoning model burns all completion budget on hidden CoT for certain prompts; prompt induces loop/no final answer. The exact same 182-char prompt failed 13 days apart. Not simply max_tokens too low because 3000 still 0. More upstream fixes:
1. For reasoning models, avoid using total `max_tokens` as combined reasoning+answer if API separates; set `max_tokens` (or `max_completion_tokens`) with an answer reserve: total = thinking_budget + expected_answer_tokens + safety. If no separate thinking budget, set a floor but not just "raise"; need measure reasoning_tokens. Under fact 3, a floor of 3000 is insufficient; a floor without reasoning isolation is weaker. Need test 8k/16k? But unknown. If the model loops, any finite budget may be consumed.
2. Disable reasoning / use lower reasoning effort for tasks that don't need CoT (strict JSON classifier, yes/no, single number). Stronger because those tasks don't need reasoning and are in legit-short call sites. But not all 26.
3. Change prompt structure for the problematic prompts: constrain output, ask for answer first, provide a schema, add "If uncertain, output X" or "Do not deliberate; answer concisely"; or reduce ambiguity. Stronger if failure is prompt-induced loop. Falsifiable: replay same 182-char prompt with prompt modification and see finish_reason stop and non-empty; if still length/empty, not prompt structure.
4. For heavy reasoning tasks, use a two-stage pattern: first call reasoning model to produce a compact conclusion / plan (bounded), then second call non-reasoning or structured to produce final answer. Or separate reasoning and answer in protocol if provider supports `reasoning_content` and `content`; ensure final content is generated after reasoning. Stronger? It avoids mixing budgets if protocol separates. But if provider already separates, then empty content means final answer budget zero? Need.
5. Upgrade client to expose raw finish_reason and usage to call sites; then call-site can decide fallback. This is not root cause but prerequisite.
Under fact 3: no max_tokens raise without evidence; 3000 already failed. No-set max_tokens may solve by letting model finish, but cost/latency and provider default unknown; it's stronger than raising only if provider actually allows enough total and model terminates. But in production, need cap. Better: set reasoning budget separately and reserve answer tokens. If provider doesn't support, measure and set total > observed max reasoning for these prompts; but if loop unbounded, fail.

Q5 判据:
Need one criterion that known bad sample fed in, it must turn red. Project requires new guard must be fed known bad version to prove red, and distinguish "it ran" vs "it really appeared in consumed output".
We can propose:
- Build/replay test at the actual consumer of one affected call site (e.g., a production call site that uses `chat()` for a decision). Use a fake HTTP layer or monkeypatch `_completion` to return raw body:
```
{"choices":[{"message":{"content":""},"finish_reason":"length"}], "usage": {...}}
```
for the known 182-char prompt. Run old code: the consumer receives `""` and, if it formats into decision, e.g., `decision = client.chat(...).strip()`; old code's `decision == ""`, which is invalid. Test asserts `decision` is either a valid fallback sentinel with `degraded=True` or the call raises `EmptyCompletionError` and the call-site fallback is invoked. Old code must fail this assertion: it does not raise and passes `""` downstream. New code must pass: the raw empty string is not what downstream consumes; downstream sees either fallback or exception.
- To distinguish "it ran" vs "appeared in consumed output": instrument the downstream consumption variable / return value. E.g., wrap consumer function and assert its output/decision. Also assert a counter `guard_triggered` increments AND the downstream `used_fallback` flag is true or exception path taken. But counter alone not enough. The test should fail if you only log but still return "" to consumer. Example:
```
def consume():
    out = client.chat(prompt)
    return classify(out)
# old: classify("") -> maybe "unknown" or None consumed
# new: consume returns {"label":"FALLBACK","source":"empty_length_guard"} or raises
```
Need be careful: if fallback also returns some valid label, test must assert the source flag, not just non-empty. Because consumer could return non-empty by chance? For known bad sample, old returns empty; new fallback. The test must assert `source == "fallback"` or exception. But "it really appeared in consumed output" means the fallback result is what downstream uses. We can assert final decision object includes `degraded_reason="empty_length"`. Or if policy is raise, assert exception propagates to consumer and caller catches to fallback. 
- Also include negative controls: legitimate short prompts with `finish_reason="stop"`, content `"yes"`, `"1"`, `{"label":"x"}` must not trigger guard. This prevents global len<20 half-fix.

Q6 反对意见:
Should we say now most should be "不改客户端"? We need decide final stance. The user asks "If you think now most should actually be 'don't change client', please say directly". I think yes: Do not change client-wide behavior yet. Reason: explosion radius 26, some legitimate short, no call-site fallback knowledge; blind retry unsupported; raising globally can crash scripts/eval; sentinel type violation; logging only not fix. Mechanism freeze: trigger to change mechanism? We have a real failure but not enough to choose action. The correct next step: 
1. Add non-behavioral classification/telemetry at client (if allowed) to count empty+length by call site/task, and capture raw body/usage. But "adding guard" not consumed. It doesn't change mechanism. 
2. At call sites where empty is invalid and already have fallback, add exact guard `if finish_reason == length and content == "": fallback` (or use new checked method). This is per-call and wired.
3. For reasoning-heavy calls, upstream fix: disable reasoning for simple tasks / reserve answer tokens / prompt changes. 
But Q1 asks location. We can say final verdict: 
- 不把“空+length”的补救逻辑放进 `_completion` 的自动重试，也不改 `chat()` 默认返回。
- 落点：新增客户端“只读分类 + 可选严格入口”，行为修复在调用点/任务级包装。如果必须选，调用点层优先。 Client layer only for detection and exact exception if using `chat_checked`.

Need maybe mention "第三种落点": task-level policy wrapper / `chat_structured` / call-site adapter. For structured call sites, extend `chat_structured` because empty is always schema invalid. For simple short call sites, use non-reasoning model or strict schema. For production quant calls, maybe wrapper with fallback.

Let's structure final answer:

1. 复述约束 (bullet)
2. Q1 落点
3. Q2 动作
4. Q3 区分
5. Q4 根因
6. Q5 判据
7. Q6 反对意见 / 裁决

Need ensure concise but enough detail. Desired oververbosity 5. We can be thorough.

Let's craft in Chinese.

Need include exact facts. "我读到的约束" list:
- 所有 LLM 调用同一客户端；公开入口 `_completion` raw, `chat` str, `chat_structured` schema retry.
- `chat` 透传 content，无空/长检查。
- `_completion` 重试仅 timeout/5xx/429/连接；200+empty+length 不重试。
- 日志：2643行/15天，length 10，empty 7；4行预算 1000-3000 仍 0。
- 同 182 字符 prompt 13 天两次同形失败；后续 243 字符一成一败。
- 推理模型 CoT 先耗 token。
- 旧修复是逐调用点 `len<20 -> None` + 本地降级。
- 26 调用点，有合法短输出。
- 纪律：消费输出判据；见过 vs 定义；半修复更坏。
Then answer.

Detailed Q1:
- 客户端层爆炸半径: 所有 26 调用点，包括生产/脚本/eval。`chat()` 返回 str 契约被改。若抛异常，未捕获的脚本/eval 崩；若返回 None/哨兵，f-string/拼接会污染；若重试，所有调用点延迟/成本上升，且对短输出无差别。若只对 `empty+length`，合法短输出（yes/no/1/JSON）通常 finish_reason stop 且非空，不会被命中；但客户端仍不知道 fallback。 
- 调用点层: 知道 empty 是否可接受、降级是什么。旧修复的 `len<20` 是定义类，可能误伤合法短输出；新守卫应精确到 empty+length。
- 第三种: 任务级/策略级包装，例如 `chat_checked(..., allow_empty=False, on_empty='raise')` 或 `call_classifier`/`call_quant_signal`；`chat_structured` 对结构化调用天然不能空，可把 empty+length 当 schema invalid。这样检测共享，动作按消费点。

Q2:
- 选 (b) 抛异常，或调用点捕获后本地降级。若在客户端层默认动作，抛 typed exception 最干净。不要 (c) 哨兵，因为 str 契约；不要 (d) 只日志；不要 (a) 盲重试。
- 重试什么变了？同样 prompt+参数不保证；同 182 字符 prompt 两次同形失败，说明模型/prompt 确实会重复打转。抬高 max_tokens 被 3000 仍 0 削弱。若智能重试：只有改变可证伪变量：`reasoning_effort`/thinking budget、是否启用 reasoning、prompt 结构、或者根据 usage reasoning_tokens 设置 answer reserve。失败模式：重试后仍 `finish_reason=length` 且 content==""，或 reasoning_tokens 再次等于 max_tokens；说明只是把同样的打转延长。另一个失败：禁用 reasoning 后输出不符合 schema/质量下降。这些应在任务包装层做，不在通用客户端。
- 如果必须客户端重试，最多重试一次且只在有 reasoning 分离/可调 effort 时；否则抛。

Q3:
- 对已见失败：不分新元数据也能分。合法短输出是非空且通常 `finish_reason=stop`；已见失败是 content=="" + `finish_reason=length`。所以守卫的 X 应是 `empty and length`，不是 `len<20`。
- 一般性短 vs 被推理吃光：如果 content 非空但很短且 `finish_reason=length`，仅凭 content 长度分不开（例如 max_tokens=1 输出 "1"）。最小需要加：捕获 provider usage 的 reasoning_tokens / completion_tokens_details，或 raw `reasoning_content`，或每个调用点声明 `allow_empty`/`allow_truncated`/schema。若 provider 不暴露，最小是 per-call contract：该调用必须非空/符合 schema；否则 empty+length 即非法。 
- 不引入新元数据的实用判据：对“是否把空串当有效输出消费”只看 `empty+length` 已足够。

Q4:
- 根因更可能：特定 prompt 触发推理模型在 CoT 中打转/不收敛，总 completion budget 被 reasoning tokens 吃光，final content 0。不是单纯 max_tokens 太小；证据 4 同 prompt 两次同形失败、3000 仍 0。
- 上游修复：
  a. 若协议分离 reasoning/content：给 reasoning 和 answer 分开预算，至少给 final answer 留 reserve；不能只设同一个 max_tokens。强于加兜底，因为直接解决 0 正文。但在只有总 max_tokens 的 API 上不成立，只能抬高总预算，且对打转 prompt 可能无效。
  b. 对简单任务（分类/yes/no/数字/严格 JSON）禁用 reasoning 或最低 effort。强，因为这些任务不需要 CoT，合法短输出不应被推理吃光。
  c. 改 prompt 结构：明确输出 schema、最终答案格式、不要求/不展示推理；对 182 字符问题加约束/消歧。强 if prompt-induced；否则弱。可证伪：同 prompt 加约束后仍 length+empty。
  d. 对必须推理的任务采用两阶段：先让模型产出短结论/计划，再用非推理模型或结构化生成最终答案。强在隔离预算；弱在增加调用/延迟。
  e. 监控 reasoning_tokens。若无法调 reasoning，设置动态下限需用数据：观察该 prompt 类成功时 reasoning_tokens 分布，而不是拍 3000。第 3 条说明 3000 下限不够，所以“设下限”必须带监控和失败回退。

Q5:
- 判据例子:
```
def test_known_bad_182_prompt_does_not_consume_empty():
    raw = fake_completion(prompt=KNOWN_182, finish_reason="length", content="")
    result = consumer_that_calls_chat_and_uses_output()
    assert result.source == "empty_length_fallback" or raises EmptyCompletionError
    assert result.value != ""  # and is valid fallback/decision
```
Old code: `consumer` returns `""` or parses to invalid; assertion fails (red). New code: fallback/exception path used; assertion passes.
- "它跑了" vs "出现在被消费输出里": 不要只断言 guard counter/log。要断言 downstream final decision/return has fallback source/degraded flag, or exception propagated and caught to fallback. If guard logs but consumer still receives "", test must fail.
- Negative controls: feed `finish_reason="stop", content="yes"`, `"1"`, `{"label":"x"}`; guard must not trigger. If using global len<20, these would red -> half fix.
- Maybe also integration test with actual call site that previously consumed empty. Replay raw body through client to consumer; verify no empty reaches consumer.

Q6:
- 直接说：现在最该做的是“不改客户端默认行为”。理由：26 调用点爆炸半径；合法短输出；客户端不知道降级；盲重试无证据；抛异常全局可能崩脚本/eval；哨兵破坏 str；只日志不接线。机制冻结下，不要因为 10 条 length/7 空就改公共 `_completion`/`chat` 契约。
- 但要做：在客户端加非行为性分类/telemetry（若允许）和 raw usage；新增严格入口 `chat_checked`；对已确认把空当有效消费且已有降级的调用点，用精确 `empty+length` 守卫；对简单任务禁 reasoning 或拆分预算；对 182 字符样本做复现测试。
- 触发改客户端默认行为的条件：例如同一精确条件在多个调用点被消费且每个调用点都重复写同样守卫，或未捕获异常导致生产数据污染，或有 provider 侧 reasoning budget 可统一配置。到那时再改公共层。

Need maybe answer "裁决" clearly:
- Q1: 行为落点调用点/任务包装；客户端只做分类/严格入口。若必须单层，选调用点层。
- Q2: 抛异常 + 调用点降级；不盲重试。
- Q3: empty+length 可分；一般短 vs 截断需 reasoning_tokens/per-call contract。
- Q4: 根因推理打转吃预算；上游修 reasoning 预算分离/禁用/改 prompt。
- Q5: known bad replay through consumer, old red, new fallback/exception in consumed output; negative short controls.
- Q6: 不改客户端默认行为，冻结机制。

Need maybe mention "第三种落点" explicitly: 任务级 policy wrapper / `chat_checked` / `chat_structured` extension. Also "call graph boundary": at the consumer adapter. Good.

Let's ensure no contradictions. We say Q2 if client layer, choose raise. But Q6 says don't change client default. We can phrase: if you decide to put an action in client layer, the only defensible action is raise, not retry/sentinel/log. But my recommended落点 is not default client. Good.

Potential nuance: `chat_structured` only retries schema invalid. Empty string is schema invalid, so it might already retry. But facts say only schema invalid; empty is invalid JSON. If `chat_structured` parses and sees empty, it likely retries. But we can mention "structured 调用点天然有 schema 作为非空契约；空串会走 schema invalid 重试（如果实现确实在解析前不短路）; 需核实." But not necessary.

Need maybe discuss "重试什么变了" more. If retry with same prompt and same params, only randomness (temperature, seed). Evidence: same prompt 13 days apart same shape; likely not enough. If temperature=0, retry identical. If temperature>0, maybe vary but failure mode is reasoning loop; chance could eventually find path, but not a principled fix and cost. If raise max_tokens, fact 3 says up to 3000 not enough; could retry with much higher but unknown. Need falsifiable failure mode: "increase max_tokens by 2x; if still empty+length, the retry hypothesis is false for that sample." Also "if it succeeds but latency/cost doubles, still may be unacceptable." Good.

Need maybe answer "X 是【我见过】的那一种，还是我【定义】的那一类？" in Q3/Q1. We should explicitly say: For this fix, X must be `content == "" and finish_reason == "length"` — that's the exact observed kind. Do not use `len(content) < 20` global, which is a defined class and may hit legitimate short outputs. If using per-call `len<20`, it's a defined class, only valid if that call site's contract says <20 impossible. But the previous ledger item did that; need not repeat globally.

Need maybe mention "空值检查、长度检查" no. "finish_reason=length" is available in raw body but `chat()` drops it. To implement guard at call site using `chat()`, need raw body or new method. This is important: `chat()` returns only content, so call site cannot see finish_reason. Thus if we want exact X, need client layer expose it or use `_completion` directly. Third落点: client adds `chat_checked` that internally checks raw body and raises; or `chat` optionally returns metadata. This is a key wiring issue. We should include: Current `chat()` cannot at call site distinguish empty+length from empty+stop because it doesn't expose finish_reason. So per-call exact guard requires either calling `_completion` raw or extending client to expose `finish_reason`. That's "minimum metadata" maybe. The question Q3 says 不引入新元数据; but we have finish_reason in raw body already. `chat()` discards it. To use it, we need not new provider metadata, just expose existing. So minimum: have `chat_checked` inspect `body` before returning. Good point.

Need maybe in Q1: If we put guard at call point using `chat()`, it only sees empty string, cannot distinguish empty+length from any other empty. If there are legitimate empty outputs? The listed legit short are non-empty, but still cannot know finish_reason. The exact X needs lower method. So call-point-only without client change can't use finish_reason. Could use `_completion` at call site, but then duplicates HTTP/payload logic. Better third落点: client layer provides checked method that knows raw body; call point chooses policy. This is important.

Let's refine Q1:
- Pure call-point using `chat()` cannot see `finish_reason`, so if we insist exact guard empty+length, either call `_completion` raw (bad duplication) or add `chat_checked`/`chat_with_metadata` at client layer. 
- So落点不是简单二选一：检测在客户端（因为它有 raw body），动作/降级在调用点/任务包装。 
- If forced single: action at call point, detection in client via new checked entry.

This is a strong answer.

Q2 then: If in client layer `chat_checked`, action should be raise typed exception (or return `Result[str, CompletionError]` but that changes type). The call site catches. If pure `chat` default, do nothing.

Q3: Without new metadata, exact condition can be detected inside client because raw body has finish_reason. At call site via `chat()` no. Minimum add: expose `finish_reason`/raw body to checked entry or capture usage. No new provider metadata required for empty+length.

Q5: The test should use `chat_checked` or raw fake body. Old `chat` version red. Good.

Need maybe mention "爆炸半径" specifically:
- If change `_completion` retry: all 26 call sites, including scripts/eval. Retry on empty+length -> those scripts may be slow/hang/cost; eval harness may change results; simple classifiers may retry on valid short? If condition exact, valid short not. But still all empty+length.
- If change `chat` to raise: all call sites that call `chat` now need catch; scripts/eval crash; production maybe crash. If change to sentinel: all call sites may pass None to downstream; f-string gives "None" or TypeError; half fix. If change to retry: all call sites incur cost; if retry fails, still returns empty unless raise. 
- If change `chat` to log: no behavior, no wiring.
- If change `chat` to return fallback: impossible to know fallback.

Q6: "机制冻结" - changing client mechanism requires trigger. I'd say trigger not met for client default because no evidence that client-level action is safe/wired. We have enough to change call-site? Yes. So "不改客户端" as default, but add non-behavioral telemetry and new opt-in strict method. Is adding new method a client change? It's additive, not changing mechanism. We can say "不改现有客户端默认契约；可以加 additive `chat_checked` if needed." That's balanced.

Need final answer in Chinese. Let's draft.

Potential final structure:

```
先复述约束
...
裁决总览
Q1 ...
Q2 ...
...
```

Need ensure each Q answered.

Let's write with headings.

Use bullets. Avoid overly long but detailed.

Let's formulate Q1:

"我建议的落点：精确检测放在客户端 raw body 边界；行为/降级放在调用点或任务级包装。不能把补救默认塞进 `_completion` 重试环。"
Explosion radius:
- `_completion` 自动重试：26 个调用点全被改；脚本/eval 受影响；可能成本/延迟；若重试后仍空还需决定。
- `chat` 默认抛/哨兵/重试：破坏 str 契约；未捕获崩；哨兵下游消费；合法短输出若用宽松条件误伤。
- 精确条件 empty+length 本身不误伤 yes/no/1/JSON（非空），但客户端仍不知道调用点是否允许空/如何降级。
Third落点:
- `chat_checked`/`chat_with_meta` + 调用点策略；或 `chat_structured` 对结构化调用点；或任务级 wrapper `call_classifier` etc.

Q2:
"若客户端层，选 b 抛异常，且仅对 empty+length；调用点捕获走本地降级。不是 a/c/d."
Explain retry.

Q3:
"能分开已见失败：empty+length vs legit short nonempty+stop. 但不能一般地分开非空短内容被截断 vs 合法短。最小加：暴露 finish_reason/usage.reasoning_tokens 或 per-call allow_empty/allow_truncated/schema."
Mention current `chat()` drops finish_reason, so exact guard at call point needs new checked entry or raw `_completion`.

Q4:
"根因：prompt-induced reasoning loop; budget consumed. Upstream: separate reasoning/answer budgets; disable reasoning for simple; prompt constraints; two-stage; monitor reasoning_tokens. Under fact 3, simply raising max_tokens is weak; no max_tokens may work but unbounded. Set floor only with measured distribution."

Q5:
Test code or description. Need "known bad sample feed in, it must turn red". 
Maybe:
```
raw = {"choices":[{"finish_reason":"length","message":{"content":""}}]}
```
Test consumer. Old code: consumer gets ""; new: `EmptyCompletionError` caught -> fallback. Assert `consumer_result.source == "fallback:empty_length"` and `consumer_result.value` valid; old fails because source=="model" and value=="".
Distinguish ran vs consumed: assert downstream decision object/return, not just `guard_triggered`. Also negative controls.
Maybe include "如果你只加日志，测试仍红，因为 downstream 仍拿到空串." Good.

Q6:
"直接说：现在最该做的是不改客户端默认行为。机制冻结。理由... 但要改调用点/上游. 触发条件: 同一 exact guard 在多个调用点重复，或 additive `chat_checked` 成为标准."

Need maybe mention "接线的判据" in Q5/Q6. "加代码不算，必须出现在 consumed output". 

Let's consider if there is any risk: The user asks "请给我一个修复形状的裁决与理由". They may expect a decision. We should be decisive. We can say "裁决：不加全局兜底；新增严格入口；调用点降级；上游对推理预算下手。" That's clear.

Let's maybe include "最终裁决" at top:
- 不改 `_completion` 自动重试，不改 `chat()` 默认返回。
- 在客户端 raw body 层识别 exact `empty+length`，通过 additive `chat_checked` 抛 `EmptyCompletionError`。
- 需要消费非空的调用点捕获并走本地降级；合法短输出调用点保持 `chat()` 或显式 `allow_empty=True`。
- 上游优先：对简单任务禁 reasoning/低 effort；对推理任务分离 reasoning/answer 预算或给 answer reserve；对 182 字符类 prompt 做 prompt 约束。
- 现在没有足够证据支持盲重试/抬高 max_tokens 全局。

This covers.

Need maybe answer "Q2 若选重试：重试什么变了？" We can say "在当前证据下，不选重试。若未来重试，必须变的是 reasoning 预算/effort，而不是同 prompt 同参数；抬高 max_tokens 是弱假设，因为 3000 仍 0." Falsifiable failure mode: "重试后仍 empty+length; or reasoning_tokens 再次等于 max_tokens; or 正文非空但 schema 坏." Good.

Let's write final.

Need keep Chinese. Ensure no markdown table? Tables okay but might be dense. We'll use headings and bullets.

Let's produce final.
