# DeepSeek 咨询（2026-10-05）：语义解析段「重试/校验/假成功」是不是真缺陷 + 最小形状 + 优先级

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / 编号 / 凭据）。
> ⚠ 触发：本件作者发现 F1-β 的「顾问判它 P0」是**归因错**（那条 P0 本指**课表层**，⛔ 不是本模块）
> ⇒ β 行动面空出来了 ⇒ 按长期授权「遇设计/裁决 ⇒ 先分析 → 问顾问 → 深想 → 执行」重问。
> ⚠ 输入 = 一手读码 + 2026-10-05 只读实测（含「今天是什么日子」的日历复核：本日为假期，下一个交易日 +3 天）。

---

## ⚠⚠ 2026-10-05 21:0x **输入订正**（准则 02 · [[work-style-facts-fed-to-outsider-need-selfcheck]]）

⭐ **我喂给顾问的事实【有一句是错的】，而顾问的一条子判决正建立在它上面** —— 下文**原文保留**（它记的是
「我实际问了什么」），订正写在这里：

| 我在提问里逐字写的 | 源码实际是什么（一手读原件） |
|---|---|
| 「**没有任何 schema 校验**（不检查 importance 是不是 1..5 的整数、不检查 summary 是不是非空、不检查 sentiment 在不在枚举内）」 | ⚠ **importance 其实【被钳过位】**：旧码是 `imp = int(d.get("importance") or 0); imp = min(5, max(1, imp)) if imp else None` ⇒ 越界值**不会抛**，而是**被夹进 1..5**；⭐ **真正的洞在 `if imp` 那半** —— `importance` 给 `0` 或**不给** ⇒ `imp=None`，**而 `summary` 照写**、**照计成功** ⇒ 半标签行**永久离开重跑集**（与「空 summary」同族，⛔ 但顾问没被告知这一条）。 |

⛔ **所以顾问的哪些输出不能用**：凡把「importance 越界 = 未受保护的缺陷」当独立一项的表述，
其**前提不完整**（越界的后果不是「写进坏值」而是「被静默夹边」，而**更坏的那半它没看见**）。
✅ **哪些仍然成立**：它的**主判决**（真缺陷类是 (b)/(c) **静默成功写入**，绕过自愈；最小形状 = 「校验失败 ⇒
一个标注列都不写、走既有失败路径、保持 NULL、靠既有谓词重跑」；空 summary 判**失败**；⛔ 不引入新状态）
—— ⭐ 因为**洞②落在它已经命名的那一类里**（「不要写**任何**标注成功列」），⇒ 结论方向不变，**未改**。
⭐ 落地形状与喂靶见 `docs/audit-20261005/feedgate-announcement-parser-20261005.md` 与
`tests/test_announcement_parser_contract_gate.py`。

## 我的提问（全文）

> 你是资深可靠性/数据工程顾问。下面是一个「LLM 参与的数据流水线」的一个**事实清单**，请只依据我给的事实回答，不要补充你没被告知的系统细节。
> 
> 【系统形态（抽象）】
> 一个每日自动跑的流水线，分三段，按顺序、同一条管线：
>   ① 采集：逐标的调用外部 API 拉"元数据"，池子 = **当日**的活跃标的集合（按日生成，硬上限 N）。
>   ② 抽取正文：对①里没正文的行，去另一个公开源抓 PDF 并用 pdftotext 转文本（不耗①的配额）。
>   ③ 语义解析：对有正文且正文长度≥阈值的行，调 LLM，让模型只输出一个 JSON，含三个字段：
>        · summary（字符串，截断到 200 字）
>        · importance（1..5 整数）
>        · sentiment（若干枚举之一）
>      然后把这三个字段写回**同一张表**的对应列，并写 parsed_at / parsed_chars / truncated / parse_model。
> 
> 【事实 1：重试的分层】
> 底层 HTTP 客户端**已有**传输层重试：超时 / 连接错误 / HTTP 429 / 5xx，指数退避，次数可配。
> 它**不重试**的是另一类：**HTTP 200 但内容不可用**（响应体为空、或 JSON 被截断）。
> 客户端源码自己的注释逐字承认这一类「不会走到它自己的 raise」——即它把这一类判成成功返回给调用方。
> 
> 【事实 2：调用方的处理】
> 调用方对返回值 `json.loads(raw)` 包了 try/except。异常时：失败计数 +1、打印一行日志、continue。
> **没有任何 schema 校验**（不检查 importance 是不是 1..5 的整数、不检查 summary 是不是非空、
> 不检查 sentiment 在不在枚举内）。
> 
> 【事实 3：一个"假成功"出口】
> 写回时用了 `str(obj.get("summary") or "")[:200]`。如果模型**没给** summary 字段，
> 会写入**空字符串**，并且这一行被计入**成功**数。
> 
> 【事实 4：选行谓词 = 自愈机制】
> ③ 每轮选行的谓词是「该行的标注列为 NULL 且正文够长」。
> ⇒ 任何**失败**的行（异常、没写进去）标注列仍是 NULL ⇒ **下一轮自动被重新选中重跑**。
> ⇒ 这是**天然的、无额外状态的自愈**。
> 
> 【事实 5：两条实测】
> · 失败类（空响应）历史上出现过：某次抽样 **2/37**。
> · 今天实测：所有满足条件的行**全部已标注，未标注 = 0**（零积压）。
> · 那个"假成功"出口（空 summary）**历史上从未触发过**（空字符串行 = 0）。
> 
> 【事实 6：① 段不自愈（与 ②③ 相反）】
> 源码注释逐字：①「无参数默认模式只覆盖「当天」的池子，而池子是按日的 ⇒ 今天没采到，
> 明天跑的是明天的池子 ⇒ **那天不会自动回来**」⇒ 因此 ① 被设计成 fail-loud（抛异常 + 通知）。
> ②③ 是「有就做、没有就跳过」，各自幂等。
> 
> ──────────────────────────────────────────────
> 【问题】
> 
> Q1. 只凭上面的事实，**③ 里到底有没有一个"真缺陷"值得动手修**？请分别判：
>     (a) 「HTTP 200 但内容不可用」不被重试 —— 它是不是缺陷？（注意事实 4 说失败行下一轮自动重来）
>     (b) 「无 schema 校验」是不是缺陷？（注意 importance 的取值会走 `int(...)`，非法值会抛异常
>         ⇒ 落进事实 2 的失败路径 ⇒ 也被事实 4 自愈；而 summary / sentiment **不会抛**、会静默写进去）
>     (c) 「空 summary 记成成功」是不是缺陷？（注意它从未触发过）
>     请对每一项给：**是/否/判不了**，以及你判「是」时，**它在什么输入下会真的造成可见损伤**。
>     如果某一项你判「不是缺陷」，请明说它**为什么只是看起来像**缺陷。
> 
> Q2. 如果我确实要修，**最小形状**是什么？我担心一个具体的反效果，请针对它给判据：
>     ③ 的选行谓词是「标注列为 NULL」。若我为"解析失败"写一个**显式失败标记**（把失败也写进某一列），
>     那一行就**不再满足选行谓词** ⇒ **永久离开重跑集**。
>     ⇒ 即：**准入没有配套的回收，一个失败标记会把"自愈"变成"永久驻留失败态"**。
>     (i) 这个反效果是不是真的？(ii) 有没有一个形状能**不引入新的持久状态**就修好它？
>     (iii) 如果必须引入标记，**回收路径**应该长什么样、判据是什么？
> 
> Q3. **优先级**：事实 6 说 ① 段是**不自愈**的（漏一天就永久丢一天），而 ②③ 是**自愈**的。
>     ⇒ 在"只能先做一件事"的约束下，**加固不自愈的那一段**是否严格优于**加固自愈的那几段**？
>     还是说这个排序有反例（例如：自愈段的自愈是有代价的——它靠"下一轮重跑"，而重跑要花钱/花配额，
>     且如果失败是**系统性的**（例如模型对某类长文稳定返回空），那"下一轮重跑"就变成**永久重试循环**，
>     每一轮都烧钱且永远不成功）？请给判据。
> 
> Q4. 事实 3 那个「空 summary 记成成功」的出口：**不修**的代价 vs **修**的代价，各是什么？
>     请特别回答：如果修，应该判成**失败**（⇒ 自愈重跑）还是判成**另一类状态**？为什么？
> 
> 请给：结论 + 每条的判据（可复跑/可证伪）+ 反方（你结论的最强反面）+ 你不确定的地方。

### 结论（`content`）

## 总判

- **Q1：③ 有真缺陷，但核心不是 (a)，而是 (b)/(c) 的“静默成功写入”。**  
  - (a) 「HTTP 200 但内容不可用」不被重试：**否**，在当前事实下主要不是正确性缺陷，而是延迟/成本/观测问题。  
  - (b) 「无 schema 校验」：**是（局部）**。对能静默写进去的非法 `sentiment`、可 `int` 的越界 `importance`，是真缺陷；对不可 `int` 的 `importance`，会抛异常，落进自愈路径，不算这个子类缺陷。  
  - (c) 「空 summary 记成成功」：**是，但当前低优先**。它是潜在静默坏数据出口；从未触发只说明当前概率低，不说明不是缺陷。
- **Q2：你担心的反效果条件为真。** 如果失败标记写进“标注列”或选行谓词改成排除失败标记，就会永久离开重跑集。最小修法是：**不新增失败标记，校验失败就不写标注列，保持 NULL，继续用既有自愈。**
- **Q3：① 不严格优于②③。** 默认若目标是“避免不可恢复数据丢失”，先加固①通常合理；但若③存在系统性重试循环、静默坏写、且每轮烧钱/配额，则先修③或给③加熔断可以反超。
- **Q4：若修，最小应判成失败，而不是新增另一类持久状态。** 因为空 `summary` 违反字段契约，且现有自愈机制已足够；另一类状态会引入回收路径问题，当前又从未触发，先引入不划算。

---

# Q1. ③ 里有没有真缺陷？

## (a) HTTP 200 但内容不可用，不被重试：否（当前事实下）

**判定：否。**  
它不是“必须修的数据正确性缺陷”，至多是效率/延迟/成本问题。

**为什么只是看起来像缺陷：**  
空响应或截断 JSON 会让 `json.loads(raw)` 抛异常，进入事实 2 的失败路径：失败计数 +1、日志、`continue`。不写标注列，因此标注列仍为 NULL，下一轮被事实 4 重新选中重跑。也就是说，HTTP 层不重试这一类，并不导致永久丢行；它被上层异常路径兜住，再被 NULL 谓词自愈。

**可见损伤的输入：**  
只有当同一行因为“200 但内容不可用”**连续多轮失败且永远不成功**时，才会变成可见损伤：该行长期 NULL、每轮重跑、如果 LLM 调用有成本/配额则持续消耗。  
例如：模型对某一类长文稳定返回空体或截断 JSON。

**判据/可复跑：**
1. 注入空响应/截断 JSON。
2. 观察：`json.loads` 异常、失败计数 +1、不写标注列、该行仍 NULL。
3. 下一轮选行谓词是否重新选中它。
4. 再给一次有效响应，是否成功写入。
5. 若同一 row 连续 N 轮仍 NULL，则从“否”升级为“系统性重试缺陷”。

**反方：**  
如果 LLM 调用很贵，或者配额按天有限，那么“下一轮重跑”不是免费自愈，而是延迟成本。此时不重试 200 空响应可能只是把成本推到下一天。

**不确定：**  
LLM 调用是否有成本/配额；同一行是否跨日仍保留且满足正文长度阈值；是否有最大尝试次数或死信机制。

---

## (b) 无 schema 校验：是（局部）

**判定：是，但要拆开看。**

- `importance` 如果不可 `int`，会抛异常，落进失败路径，然后自愈。这个子类不是缺陷。
- `importance` 如果可 `int` 但越界，例如 0、6，若无额外范围断言，就会静默写入非法值，并且被计为成功。按事实 2“没有 schema 校验”，我不能假定存在额外范围检查。因此这是缺陷。
- `sentiment` 不在枚举内时不会抛，会静默写入，并被计为成功。这是缺陷。
- `summary` 为空/缺失的问题见 (c)。

**可见损伤的输入：**  
模型返回可解析 JSON，例如：
```json
{"summary":"...", "importance":6, "sentiment":"not_in_enum"}
```
如果 `int(6)` 成功、`sentiment` 不校验，代码会写入这些值，计入成功。该行标注列不再 NULL，下一轮不再被选中。于是非法值永久留在表里。

**为什么它不只是看起来像缺陷：**  
因为事实 4 的自愈只救“没写进去”的行。schema 非法但能写进去的行，已经离开 NULL 集，不会被下一轮重跑。它把“失败”伪装成“成功”。

**判据/可复跑：**
1. 注入 `sentiment="bogus"`。
2. 检查是否写入、是否成功计数 +1、下一轮是否不再选中。
3. 注入 `importance=6`，检查是否写入。
4. 注入 `importance=None` 或 `"abc"`，检查是否抛异常并保持 NULL。
5. 若 `sentiment="bogus"` 或 `importance=6` 被写入且不再重跑，则为真缺陷。

**反方：**  
如果下游从不读 `sentiment`/`importance`，或者容忍任意值，那么没有可见业务损伤。但按字段契约“importance 1..5、sentiment 枚举之一”，这是契约破坏。

**不确定：**  
代码在 `int(...)` 后是否还有范围断言；具体枚举值；下游是否消费这些字段并做校验。

---

## (c) 空 summary 记成成功：是，潜在缺陷，但当前低优先

**判定：是（潜在）。**  
事实 5 说历史上从未触发，所以当前优先级低；但一旦触发，它绕过自愈。

**可见损伤的输入：**  
模型返回可解析 JSON，但没有 `summary`，或 `summary` 为 `null`/空字符串：
```json
{"importance":3, "sentiment":"neutral"}
```
代码写 `summary=""`，并计入成功。该行标注列不再是 NULL，下一轮不会被选中。结果：表里有空 `summary`，却被视为已解析成功；下游读 summary 时得到空白，成功指标虚高。

**为什么它不是“只是看起来像”缺陷：**  
因为它不是失败后等待重跑，而是把无效结果写成成功。事实 4 的自愈救不了它。

**判据/可复跑：**
1. 注入缺失 `summary` 的 JSON。
2. 检查是否写入空字符串、是否成功计数 +1。
3. 检查下一轮选行谓词是否跳过该行。
4. 若空 summary 不符合契约，则真缺陷成立。

**反方：**  
如果业务允许空 summary，那么它不是缺陷。但题面称其为“假成功”出口，说明通常不应视为成功。

**不确定：**  
summary 是否必须非空；实际触发频率；下游是否强依赖 summary。

---

# Q2. 最小修法 & 失败标记反效果

## (i) 失败标记会导致永久离开重跑集吗？

**判定：条件真。**

如果失败标记写进“标注列”中任意一列，或者你把选行谓词改成类似“status IS NULL”，那么该行不再满足“标注列为 NULL”，下一轮不会被选中。  
如果只是新增一个独立审计列，但选行谓词仍然严格是“标注列为 NULL 且正文够长”，那么该行仍会被选中，不会永久离开。

所以反效果不是自动的，取决于你把标记放在哪里、以及是否改谓词。

**判据/可复跑：**
- 写一个失败标记后，跑下一轮选行查询。
- 若该行不再被选中，就是永久离开重跑集。
- 若仍被选中，则标记没有阻断自愈。

**反方：**  
你可以只把失败标记当观测字段，不参与选行谓词。这样不会永久离开，但也就不能用它来停止重试。

**不确定：**  
“标注列”具体包括哪些列；你是否计划修改选行谓词。

---

## (ii) 不引入新持久状态，能不能修好？

**能。最小形状是：**

1. `json.loads` 后立刻做 schema 校验。
2. 校验失败，或 `summary` 为空/缺失，或 `sentiment` 不在枚举，或 `importance` 不在 1..5，**不要写任何标注成功列**。
3. 走事实 2 的既有失败路径：失败计数 +1、日志、`continue`。
4. 标注列保持 NULL。
5. 继续使用事实 4 的谓词：“标注列为 NULL 且正文够长” ⇒ 下一轮自动重跑。

这就是最小修法：**把非法结果从“成功写入”改回“失败不写”**。  
不新增失败标记，不新增状态列，不改变选行谓词。

**代价：**  
如果某个非法结果是系统性的，例如模型对某类长文稳定返回非法 `sentiment`，那么该行会每轮重跑，每轮烧 LLM 调用，永远不成功。这时你才需要额外状态/熔断/死信。

**判据/可复跑：**
- 注入非法 `sentiment` 或空 `summary`。
- 验证：不写标注列、标注列仍 NULL、下一轮重新选中。
- 注入合法 JSON：正常写入、下一轮不选。

**反方：**  
最小修法保护了正确性，但可能制造系统性重试成本。若成本不可接受，就不能只做这个。

**不确定：**  
LLM 调用成本/配额是否显著；系统性失败是否会发生。

---

## (iii) 如果必须引入失败标记，回收路径应是什么样？

**原则：失败标记不能替代 NULL。**  
失败时仍应让标注列为 NULL，或让选行谓词显式包含“可重试的失败状态”。

抽象形状可以是：

- 成功：写标注列 + 状态成功。
- 失败：不写标注列，保持 NULL；另写状态失败、失败次数、最后错误、下次可重试时间。
- 选行谓词：
  - 选中“标注列为 NULL 且正文够长”的行；
  - 或选中“状态失败且满足重试条件”的行。

回收判据：
1. 失败次数 < 上限；
2. 当前时间 >= 退避后的重试时间；
3. 正文仍够长；
4. 或者发生外部变化：模型版本变更、正文更新、阈值变更、人工 requeue。

终态：
- 超过重试上限后进入死信/告警，而不是继续静默重试，也不是写成成功。
- 人工或规则触发后可以重新放回可重试集。

**判据/可复跑：**
- 失败后，验证它在下一次满足条件时重新被选中。
- 超过上限后，验证它不再自动重试，且会告警。
- 人工 requeue 后，验证它重新进入重跑集。

**反方：**  
这已经引入新持久状态和状态机。如果失败只是偶发、成本低，最小修法更好。

---

# Q3. ① 是否严格优于②③？

**结论：不严格优于。默认可先加固①，但存在明确反例。**

**支持①优先的判据：**
- ① 不自愈：今天没采到，明天跑明天池子，那天不会自动回来。
- ②③ 在“没写进去”时是 NULL，可下一轮重跑。
- 如果②③失败是低频、瞬时、成本低，那么①的不可恢复数据丢失更严重。

**反例/使③反超的判据：**
- ③ 的失败是系统性的：同一行/同一类输入连续多轮失败，永远不成功。
- 每次重跑都调用 LLM，有成本/配额消耗。
- ③ 存在静默坏写：非法 `sentiment`、越界 `importance`、空 `summary` 被写成成功。这种错误**不走自愈**，相当于非自愈坏数据。
- 此时“自愈”变成“永久重试循环”或“永久坏数据”，可能比①漏一天更贵或更危险。

**判据/可复跑：**
- 统计①漏采频率与影响：一天池子是否不可恢复丢失。
- 统计③同一 row 连续失败轮数、每轮成本、成功率。
- 若③同一 row 连续 N 轮失败且成本高，或静默坏写数量 > 0，则③优先级可超过①。
- 若③失败瞬时、低频、零积压，则①优先。

**反方：**  
最强反方是：自愈不是免费。系统性失败下，每轮重跑都烧钱且永远不成功。此时先修①可能在经济学上是错的。

**不确定：**  
LLM 成本/配额；① 的实际失败频率；③ 是否存在系统性失败；下游对坏数据的敏感度。

---

# Q4. 空 summary 记成成功：不修 vs 修

## 不修的代价

- 潜在静默坏数据：`summary=""` 被写入，行被计成功，下一轮不再重跑。
- 成功指标虚高：失败被算成成功。
- 下游读 summary 得到空白，可能误判为已解析。
- 当前事实 5 说从未触发，所以当前可见代价接近 0，但潜在风险仍在。

## 修的代价

如果判成失败：
- 不写标注列，保持 NULL，下一轮自愈重跑。
- 代价：如果模型系统性不给 summary，该行会反复调用 LLM，烧成本/配额。
- 收益：不写空 summary，不虚报成功，保留恢复机会。

如果判成另一类状态：
- 新增持久状态。
- 必须配套回收路径，否则可能永久离开重跑集。
- 收益：可区分“失败”与“部分解析”，可停止重试成本，可告警。
- 代价：复杂度上升，且当前从未触发，设计成本可能不划算。

## 应该判成失败还是另一类状态？

**最小修法应判成失败。**  
理由：
1. 空 summary 是字段契约破坏，不应算成功。
2. 现有自愈机制已经能处理“失败不写、保持 NULL、下一轮重跑”。
3. 引入另一类状态会立刻遇到 Q2 的回收问题。
4. 事实 5 说从未触发，当前没有证据需要为它停止重试或做复杂状态机。

**升级条件：**  
如果观察到同一行/同一类输入反复空 summary，连续多轮失败且成本高，再升级为“另一类状态 + 回收/熔断/死信”。

**判据/可复跑：**
- 注入缺失 summary 的 JSON。
- 当前行为：写空串、成功 +1、下一轮跳过。
- 修后行为：不写标注列、失败 +1、NULL、下一轮重跑。
- 若反复失败，再引入状态：例如 `missing_summary`，并定义 TTL/最大次数/人工 requeue。

**反方：**  
如果空 summary 业务上可接受，则判失败会造成无谓重试。但题面称其为“假成功”，所以通常不应接受。

**不确定：**  
summary 是否必须非空；LLM 调用成本；空 summary 是否可能系统性出现。

---

# 最终建议

- **③ 的真缺陷：** 无 schema 校验导致的静默坏写，以及空 summary 假成功。它们绕过事实 4 的自愈。
- **最小修法：** 校验失败/空 summary 一律不写标注列，走失败路径，保持 NULL，继续用现有谓词重跑。
- **不要先加失败标记：** 除非你同时设计回收谓词和重试条件。
- **优先级：** ① 不严格优先；若③只是偶发失败，先加固①；若③系统性重试烧钱或静默坏写，先修③或加熔断。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need only based facts. Need answer Q1-Q4. Need structure结论+判据+反方+不确定. Need be careful: "只依据事实，不要补充没被告知系统细节". We can reason strictly.

We need assess defects. Key facts:
Pipeline 3 stages sequential same pipeline. Stage 1 collection active symbols daily, hard cap N. Stage 2 fetch PDF for rows without body, pdftotext. Stage 3 parse rows with body length >= threshold, LLM outputs JSON with fields, write back same table columns plus parsed_at/parsed_chars/truncated/parse_model.
Facts:
1 HTTP client retries transport: timeout/connection/429/5xx exp backoff configurable. Does not retry HTTP 200 but content unusable (empty body, truncated JSON). Comment admits no raise, returns success to caller.
2 Caller wraps json.loads(raw) try/except. Exception: failure count +1, log, continue. No schema validation (doesn't check importance integer 1..5, summary nonempty, sentiment enum). But note Q1(b) says importance int(...), illegal value will throw => failure path => self-heal. summary/sentiment no throw silently written.
3 Writeback uses str(obj.get("summary") or "")[:200]. If summary missing, writes empty string, counted success.
4 Row selection predicate = annotation columns NULL and body long enough. Any failed row (exception, not written) annotation cols still NULL => next round automatically reselected rerun. Natural self-heal no extra state.
5 Measurements: failure class empty response historically 2/37. Today all eligible rows annotated, unannotated=0. Empty summary never triggered (empty string rows=0).
6 Stage 1 not self-heal. Source comment: default no-param covers today's pool, pool daily, if missed today, tomorrow runs tomorrow's pool, that day won't auto return. So ① fail-loud (throw + notify). ②③ "if exists do, else skip", idempotent.

Questions.

Q1. Does ③ have a true defect worth fixing? Judge (a)(b)(c) yes/no/cannot. If yes, what input causes visible damage. If not, why looks like defect.

Need decide. Need maybe based only facts, "值得动手修" maybe if true defect. Need distinguish theoretical vs observed. Facts include no current backlog, empty summary never triggered. But defect means condition? We can judge from facts. Need maybe:
(a) HTTP 200 content unusable not retried: Is it a defect? In ③? It affects parsing. Given fact 4 self-heal, any failure due to this? Wait fact 1 says client classifies as success returns to caller. Caller does json.loads(raw). If raw empty or truncated JSON, json.loads throws -> fact 2 failure path -> count failure, log, continue. Annotation columns remain NULL? It doesn't write, so yes. Next round selected if body length >= threshold. Thus it self-heals on next daily run. So not a "hard" data loss defect, but maybe a cost/efficiency defect: same row reattempted each day forever if systemic? For transient empty response, next day succeeds. But if content unavailable for same row every day? Need fact 4 says failure row remains NULL and reruns. If failure is transient, self-heal. If systemic for that row (e.g. API returns empty for that input), it becomes permanent retry loop burning LLM? Wait if empty response from LLM call: It incurs LLM cost each attempt? Need we know LLM call cost? "调 LLM" likely cost. But not explicitly about billing. We can say if LLM invocation has cost/quota, repeated failure burns resources. But no facts about cost? User mentions in Q3 cost/quota. For Q1 we can use "重跑要花钱/花配额" as concern? Need only facts? User includes that as premise in Q3, but asks if true. We can mention not given whether cost/quota, so uncertainty. But "可见损伤": no annotation (NULL) until success. If persistent, row永远未标注; each day retried. That is visible if monitoring expects all eligible annotated? But fact 5 today zero backlog. If failure class 2/37 historical, next day likely retried. But if 2/37 on a given day, did those become backlog? Not stated. Could be next round. So (a) maybe "不是 ③ 的缺陷（至少不是数据正确性缺陷），只是效率/成本缺陷，判据：空响应/截断 JSON 会让 json.loads 抛异常并进入失败路径，因选行谓词不写 NULL，下一轮重跑；若你观测到同一行连续多轮失败且不成功，则升级为缺陷。" The question asks "③ 里到底有没有一个'真缺陷'值得动手修？请分别判 (a)". It may be asking each is defect? We can say (a) 否/判不了? Need decide.

Let's parse (a): "HTTP 200 但内容不可用"不被重试 —— 它是不是缺陷？（注意事实 4 说失败行下一轮自动重来）. Since the lack of retry causes json.loads exception, which is caught, failure count, continue. Row remains NULL. Next round retry. Thus not a correctness defect in ③ because self-heal. It may be a "local retry efficiency" issue, not "data pipeline defect" under given predicate. It can cause visible damage only if the same row's body remains eligible and every future attempt returns unusable content, then it never annotates and may be retried indefinitely. But "visible damage" is backlog for that row, and resource burn. However if content unavailable is due to external API transient? Then no. If systematic? Then yes. But is that defect of not retrying within same run vs next day? It would fail same either way if systematic. Not retry at HTTP layer only affects same-run recovery; next-round self-heal covers. So "不是真缺陷" (or at most cost/observability). Need mention no schema? Hmm.

(b) 无 schema 校验是不是缺陷? Split:
- importance illegal: Q says importance value goes `int(...)`, illegal value throws -> failure path -> self-heal. If importance missing? Need code? "importance (1..5 integer)" but no schema validation. What happens if importance missing? They say "importance 的取值会走 int(...)"—maybe obj.get("importance")? If missing, int(None) throws. If value "3" string, int("3") works but becomes 3; if 0 or 6 or 7, int works, no throw, writes illegal integer. Wait Q statement: "非法值会抛异常" Hmm they specifically say importance 的取值会走 int(...)，非法值会抛异常. But actually if importance = 0 or 6, int(0) doesn't throw. Maybe they mean non-int-like (None, "abc") throws. Need stick to prompt: "注意 importance 的取值会走 int(...)，非法值会抛异常 ⇒ 落进事实2失败路径 ⇒ 也被事实4自愈；而 summary / sentiment 不会抛、会静默写进去". The prompt asserts illegal importance throws. But is that true for out-of-range? If int("6") no throw. Maybe they mean if not coercible. We should not contradict? We can mention "按题设，importance 的非法/不可转换会抛；但若只是 0/6 这类可 int 的越界值，题设未说明会不会抛，我需要标为不确定/需代码确认." But user explicitly says "非法值会抛异常". Maybe "非法值" means None/missing/non-integer causing int(...) exception. For out-of-range maybe no validation so not throw. But initial field definition says importance 1..5 integer. Schema validation would check range. If we don't validate and int(obj.get("importance")) succeeds for 6, writes 6. That is a defect? The prompt says "不检查 importance 是不是 1..5 的整数" and "注意 importance 的取值会走 int(...)，非法值会抛异常" — maybe they want us to note out-of-range? Wait if not check, 6 won't throw. They say "非法值会抛异常" maybe inaccurate? Could be they assume model outputs non-integer string? But schema validation not checking range means 6 accepted. That would be silent bad data. Is that a defect? But maybe downstream expects 1..5. Need judge based facts. Fact 2 says no schema validation. Fact 3 only summary empty false success. For sentiment, if model outputs unknown enum, no exception, written silently. That is likely true defect if downstream consumes sentiment expecting enum. But question asks "无 schema 校验是不是缺陷？" It notes importance illegal throws and self-heals; summary/sentiment don't throw and silently write. So yes, at least for sentiment and summary? But summary handled in (c). For sentiment: no schema validation means unknown value written as success, annotation columns non-NULL, so not reselected. It never self-heals. That is a true defect if sentiment must be in enum. Visible damage: downstream groups by sentiment or filters; unknown value appears as a separate category or breaks expectation. But do we know downstream? Not given. The schema says字段 sentiment（若干枚举之一）. If no check, model can output "neutral" not in enum? Actually "若干枚举之一" but which? Not given. But the field is intended enum. Writing outside enum violates contract. So yes, defect. For importance: if non-coercible, exception -> self-heal. If coercible but out of range (0,6), no exception -> silent invalid written -> not self-healed. But the prompt says illegal value throws? Hmm. We can carefully say: "按题设，非整数/不可 int 的 importance 会抛并自愈；但 '1..5 范围'本身若 int(...) 可成功，则不会被校验也不会抛，这一类会静默写非法值——所以无 schema 校验对 importance 的越界值也可能是缺陷，除非代码在 int 后另有断言（事实未给）。" But user said "非法值会抛异常" maybe they don't want this. However schema validation includes range. The question specifically: "不检查 importance 是不是 1..5 的整数" and "注意 importance 的取值会走 int(...)，非法值会抛异常". Maybe they define "非法值" as non-int, not out-of-range. But "1..5 integer" includes range. Need maybe answer nuanced: For importance, if the only failure mode considered is non-coercible, it's self-healed, not defect. For out-of-range but coercible, because no schema validation, it is a true silent corruption defect. Need not overcomplicate? We can include as uncertainty.

Summary: Fact 3 empty summary false success. (c) Is empty summary defect? It never triggered. But theoretically if model omits summary or returns null/empty, writes empty string, counts success, annotation columns written (summary empty, importance/sentiment maybe set, parsed_at etc.), so row no longer NULL -> not self-healed. That's silent data loss. Is it a defect? "从未触发" lowers priority but still a latent defect. The question asks "是不是缺陷？" I'd say 是 (latent) because condition is possible (model missing summary) and result is silent bad data/permanent non-NULL, not self-healed. But "值得动手修" maybe if never triggered, maybe not urgent? Need distinguish "是缺陷" vs "值得动手修". The initial asks "③ 里到底有没有一个真缺陷值得动手修？" Then (a)(b)(c). If (c) never triggered, maybe still "是缺陷但低优先级，不值得单独先修" unless cheap. Need "可见损伤 under what input": model output JSON without summary (or summary null/empty) and JSON parses. Then writes summary="", counts success, row leaves retry set. Downstream sees empty summary as if parsed. That's visible if summary consumed. Since never observed, expected frequency unknown; no current damage. It is a "潜在缺陷".

Need maybe overall: ③ 有一个真缺陷: 无 schema 校验导致的静默坏值，尤其是 sentiment 不在枚举 / summary 空/缺字段（fact 3）会被当作成功写入并使行离开自愈集。 (a) 不是（因自愈）或不是③的正确性缺陷; (b) 部分是/是（sentiment/out-of-range importance/空 summary via no schema? Wait c separate). (c) 是潜在缺陷但当前优先级低因为从未触发. Need align with "只依据事实". We don't know downstream impact. But contract says fields. If no validation, contract violation. Is that visible? It is visible in table: sentiment value not enum; summary empty. Downstream? Even without downstream, the table has invalid data. That's visible. So yes.

Q2. Minimal shape. Concern: If write explicit failure marker to a column, row no longer satisfies selection predicate "annotation columns NULL" => permanent leave retry set. Need (i) true? (ii) shape without new persistent state to fix? (iii) if marker necessary, recovery path shape and criteria.

We need answer. Let's parse. Current predicate "该行的标注列为 NULL 且正文够长". If failure marker written to "某一列" maybe if that column is among annotation columns? They say "把失败也写进某一列" then row no longer satisfies "标注列为 NULL". If the marker is in one of annotation columns? It says "某一列" maybe separate column? The predicate specifically "标注列为 NULL" not all columns. If add a new column parse_status and leave annotation columns NULL, then row still satisfies? Wait if predicate is exactly annotation columns NULL, then writing to parse_status doesn't affect. But user's concern: "若我为'解析失败'写一个显式失败标记（把失败也写进某一列），那一行就不再满足选行谓词 ⇒ 永久离开重跑集." They might mean writing failure into annotation columns? Or if predicate changed to require parse_status IS NULL? Need interpret. They worry "准入没有配套的回收，一个失败标记会把自愈变成永久驻留失败态". Need answer (i) Is this反效果真的? It depends where marker is written and predicate. If predicate remains only annotation columns NULL, writing a separate failure marker does NOT remove from retry set. But if marker is in one of those annotation columns or predicate includes "status is NULL", then yes. The problem statement says "把失败也写进某一列" and "那一行就不再满足选行谓词" — if "某一列" is part of annotation columns, or if you modify predicate to skip failures. Actually if you add failure marker but don't modify predicate, row still selected because annotation columns NULL. So反效果 not automatic. But if you want to avoid immediate infinite same-run retry? Wait daily pipeline: If row fails, currently annotation columns NULL; next day selected. If you write failure marker to same row, but leave annotation columns NULL, next day selected again, so no permanent. So minimal shape: write failure marker to separate audit/status column, but keep selection predicate exactly "annotation columns NULL and body long enough" or make selection predicate "not success" not "all statuses NULL". Hmm. But if you want to distinguish success/failure, you can add status but selection predicate should be `success IS NOT TRUE`? But that's new persistent state and requires recovery? Need think.

They ask: "如果我确实要修，最小形状是什么？我担心一个具体的反效果... (i) 这个反效果是不是真的？(ii) 有没有一个形状能不引入新的持久状态就修好它？ (iii) 如果必须引入标记，回收路径应该长什么样、判据是什么？"

Need infer desired. They want fix for schema validation / empty summary? Minimal shape maybe:
- For validation: after json.loads, validate fields. On schema violation, raise/continue without writing any annotation columns, so row remains NULL and self-heals. For empty summary: treat empty/missing summary as failure (exception/continue) rather than success, so row remains NULL and self-heals. This uses existing predicate, no new persistent state. That is likely minimal shape. It doesn't add failure marker. It fixes silent bad values by routing them into existing failure path. However for sentiment unknown enum, if treat as failure, row remains NULL and retries. If model systematically returns unknown sentiment, then permanent retry loop (cost). But no persistent failure marker, so it never leaves retry set. That matches "self-heal" but could be costly. If want avoid permanent retry for systematic invalid, need failure marker + recovery. But minimal no new state = fail closed: don't write, leave NULL. It fixes correctness by not corrupting data; cost is repeated attempts. That's likely Q2(ii). For (i): The反效果 is real only if you both write failure marker and make selection predicate exclude rows with failure marker. If you just add marker and don't change predicate, it's not real. If you write failure into annotation column (e.g., importance=-1) then yes, row leaves retry set and not self-heal. So answer: conditionally true. Need state under what design. (iii): If must introduce marker, recovery path should have a way to re-enter retry set. Criteria: e.g., failure marker has TTL/attempt count/reset on new body or new model/version; selection predicate selects `annotation IS NULL OR (status='failed' AND retry_eligible)`. But this introduces state. Need define "回收路径" maybe daily job scans failed rows and resets status to NULL under conditions: transient failure? But how know transient vs permanent? Facts don't provide. Could use attempt count and backoff; manual requeue; reset when model version changes; if failure class changes. But must be based on facts? We can propose. Need maybe not introduce new system details? We can describe generic.

Q3. Priority. Fact 6: stage ① not self-heal; ②③ self-heal. Constraint one thing first. Is hardening non-self-healing strictly superior? Or counterexample: self-heal has cost, reruns cost/quota, systemic failure => permanent retry loop burning money and never success. Need give criteria.

We need answer: Not strictly superior. Need compare expected loss. Stage 1 non-self-heal means data loss for a day if missed; stage 2/3 self-heal but may have retry cost and systemic stuck rows. If stage 3 failures are transient/low rate, self-heal is acceptable, lower priority. If stage 3 has systemic failure for a subset, then self-heal becomes recurring cost and backlog; but data correctness? If failure rows remain NULL, they may eventually be annotated if fixed; but until then no bad data (except silent false success). For stage 1, missing one day is unrecoverable and maybe affects pool for that day? Wait stage 1采集 metadata for active symbols daily. If missed, that day's pool not collected. Tomorrow runs tomorrow's pool, so that day won't return. That is permanent data loss. If downstream needs daily coverage, high priority. But if cost of stage 3 permanent retry is high, maybe fixing stage 3 systemic failure first prevents unbounded cost. Need criteria:
- Recoverability: If missed, can it be reconstructed later? Stage 1 no (by design). Stage 2/3 yes if row still eligible? Wait stage 2/3 rows are in table? If row from stage 1 was collected, body/annotation can be retried. If stage 1 missed, row absent. So non-self-heal data loss is worse for correctness.
- Frequency/impact: if stage 1 failure rare but catastrophic? Stage 3 failure frequent? Need expected value = P(failure)*impact*cost. Stage 3 systemic failure can be high cost if many rows and daily retries. But if zero backlog today, maybe low.
- Criticality: Is stage 1 output needed for downstream daily? If not, maybe lower.
- Cost/quota: If stage 3 retries cost money and fail systematically, then it is not "self-healing" but "self-burning". However fact 5 says today zero backlog; empty summary never triggered; empty response 2/37 historically. So no evidence of systemic stage 3 failure. But Q3 asks hypothetical. Criteria: if same row fails across consecutive runs with same failure signature, and attempt count grows, and no success, then self-heal becomes permanent retry; then fixing that systemic failure or adding terminal failure state might outrank stage 1. But if failure is transient, stage 1 first.
- Also stage 1 fail-loud: it throws + notify. So failure is visible. Stage 3 silent false success is dangerous. But self-healing failures are visible via NULL backlog? Maybe.

Need answer "在只能先做一件事约束下，加固①是否严格优于②③?" No, not strictly. Need state: Default/under given facts? Fact 5 zero backlog and no empty summary -> no current evidence of stage 3 systemic retry burning. Stage 1 design permanently loses day. If only one thing, harden ① is likely first for correctness/recoverability. But "strictly superior" false because counterexample: if ③ has a systemic high-cost failure loop (same subset fails every day, each attempt costs, never succeeds) or if ③ has silent bad writes that are not self-healed (sentiment invalid, empty summary false success) then fixing ③ may be higher priority despite self-heal. Need give判据: Compare (a) unrecoverable loss per failure vs (b) recurring cost/backlog per failure. If stage 3 failure is transient and low cost, ① first. If stage 3 failure is systemic, high-frequency, high-cost, and can be detected by same rows failing N consecutive days/attempt count, then ③ or a circuit breaker may outrank ①. Also if stage 3 silent corruption writes non-NULL, it's not self-healing at all; that segment is effectively non-self-heal for those errors. Fact 3/empty summary and sentiment invalid are silent success, so they don't get self-heal. Thus hardening those might compete with ①. Good point.

Q4. Fact 3 empty summary false success: cost of not fixing vs fixing. Especially if fix, judge as failure (self-heal) or another state? Why.

Need answer. Not fixing:
- Cost: latent silent data corruption/loss. If model omits summary, row gets summary='' and counted success; row no longer selected; no retry. Downstream sees empty summary as valid annotated. Damage visible when summary consumed/expected non-empty. Since historically never triggered, current expected damage low/unknown. Also metrics misleading: success count includes empty summary.
- Benefit of not fixing: no code change, no risk of changing behavior; avoids potential retry loops if model systematically omits summary? Wait not fixing also avoids? If we fix as failure, rows with missing summary will retry every day; if systemic, cost. If we leave as success, no retry cost but bad data. Need compare.

Fixing:
Option 1 judge as failure (do not write, leave annotation NULL). Cost: self-heal repeats; if model systematically omits summary for certain inputs, row never succeeds, burns LLM/API each day; no bad empty summary data; metrics failure count. Benefit: no silent corruption; row can recover if model fixed. 
Option 2 another state (e.g., parsed but summary empty/missing, status='partial' or 'invalid_summary'). Cost: introduces persistent state, need recovery path; row leaves NULL predicate unless predicate includes this state; if no recovery, permanent. Benefit: avoids repeated cost; distinguishes "parsed but incomplete" from failure. But if downstream treats as success? Need decide.
The question asks "如果修，应该判成失败（⇒ 自愈重跑）还是判成另一类状态？为什么？" Based on facts. Need choose. Since empty summary is a contract violation (summary string, truncated to 200; probably non-empty? Fact 3 says if missing, writes empty string and counted success; it implies empty summary is not desired). The minimal fix without new state is to treat missing/empty summary as failure, not write success, leave annotation columns NULL, self-heal. That aligns with existing mechanism and doesn't add persistent state. But if we are concerned about permanent retry loop, then another state with recovery might be better. Which is recommended? The question asks "应该判成失败还是另一类状态？为什么？" We need decide. Given fact 4 and minimal shape, I'd say for minimal fix: judge as failure (or at least do not count as success and do not write annotation as complete). Because empty summary means LLM did not produce required field; it's not a valid parse. Treating as failure lets current predicate retry. It avoids new state. But if systemic, retry loop cost. However fact 5 says never triggered; if it does trigger, likely model anomaly; retry may fix. If it persists, that indicates systemic issue requiring separate circuit breaker/status, not first minimal fix. So answer: For minimal, judge failure. If after observing repeated same-row empty-summary failures, introduce another state with recovery/TTL/alert, not just success. Why not another state immediately? Because it introduces persistent state and the exact反效果 in Q2; without回收 path it can permanently leave retry set. Another state only justified if you need to stop retry cost or differentiate partial data for downstream. Since empty summary is invalid for summary contract, it should not be counted success. But "failure" vs "另一类状态" maybe if we want not to write partial? If some fields valid, could write partial? But then row non-NULL? Need if write importance/sentiment but summary empty, annotation columns not all NULL, so no retry. Unless predicate changed to check summary empty. Another state could store parsed_at and status, but selection predicate must include status. That's more complex. Minimal: failure/no write.

Need also mention "truncated" field? Fact 3 uses truncation. If summary too long, truncated flag should be set? Not relevant.

Need include Q1 each item with 是/否/判不了. Need decide exact labels.

Let's formulate carefully.

Q1:
(a) 不是（正确性缺陷）；至多是效率/观测缺陷。理由: 空/截断 JSON => json.loads raises => fact2 failure path => no write => annotation NULL => fact4 next round reselected. Visible damage only if same row's failure is persistent/systemic: it remains NULL and retried each run; if LLM call costs/quota, burns resources; if not monitored, backlog hidden. But under given facts, failure class historical 2/37 and today zero backlog; no evidence of permanent. So judge: 否（在事实4存在的条件下，不构成必须修的数据正确性缺陷）；判据: 引入一列/日志记录同一 row 的 failure count; if count increases across N days without success, then it's a defect of retry policy/terminal state, not because HTTP layer didn't retry.
(b) 是（局部/潜在）; Need split:
- For sentiment: no schema validation is a true defect. Input: model returns valid JSON but sentiment not in enum. Code writes it, counts success, row leaves retry set. Visible damage: downstream enumerates/filtering sees unknown value; contract violated. Since no exception, self-heal not triggered.
- For summary: overlaps (c).
- For importance: if non-int/missing -> int throws -> failure path -> self-heal (not defect for that subcase). If int(...) succeeds but value outside 1..5 (e.g., 0, 6) and no range check, writes invalid and row leaves retry set; true defect. But if code has range check not in facts? Fact says no schema validation. Need mention. However user's note "非法值会抛异常" maybe I can say "按题设，不可转换的非法值会抛并自愈；但范围越界若仍可 int 则不会抛，事实未说明有额外断言，所以这一类按事实是无校验缺陷." But to avoid contradicting, phrase: "无 schema 校验整体：是，但 importance 的非整数子类会被现有 int(...) 意外纳入失败路径而自愈；真正静默的是可 int 的越界值（若存在）、sentiment 非法枚举、以及空 summary（见 c）。"
Need maybe if importance=6: Is that "非法值"? Yes. It won't throw with int(6). So true defect. But the prompt said "非法值会抛异常" maybe they think int("6")? No. Hmm. We need be accurate to code: int(6) no throw. But we don't know if code does `int(obj["importance"])` and then maybe check? Fact says no schema validation. So 6 accepted. This is important. I should mention this nuance. But if they consider "非法值" as "None/"abc"", then okay. I'll write: "如果题设中的‘非法值’仅指不可 int 的值，那么该子类会抛并自愈；但 1..5 的范围越界不是由 int 保证的，若无额外范围检查就会静默写入。因此‘无 schema 校验’仍应判是（至少对 sentiment 和可 int 的越界 importance）。"
(c) 是（潜在缺陷），但当前优先级低/不触发不代表无缺陷。 Input: model returns parseable JSON without summary, or summary null/empty. Code writes empty string, counts success, sets parsed_at etc. Annotation columns non-NULL => row leaves retry set. Visible damage: empty summary in table; downstream summary consumer gets blank; metrics overcount success. Since fact 5 says never triggered, expected current damage zero/unknown; but if model changes/edge input, it will happen silently.

Overall Q1: ③ has a true defect worth fixing? Yes, the silent bad-write path: no schema validation for sentiment and empty summary false success; maybe out-of-range importance. (a) not by itself. Prioritization: if only one in ③, fix empty summary/sentiment validation as failure/no write. But Q3 says ① maybe first. Need answer Q1 "③里到底有没有一个真缺陷值得动手修?" I can say: 有，但不是 (a) 本身；是 (b)/(c) 的静默成功写入，因为它不被事实4自愈，会造成合同破坏/永久坏数据。 (a) 不值得单独先修，除非观测到系统性重复失败. Need maybe "真缺陷值得动手修" depends on impact. Since c never triggered, maybe "值得修" if low cost; but if only one thing maybe Q3. I can state: 以事实看，③最值得修的是把“解析成功”的判定收紧为非空 summary 且 sentiment 合法（以及 importance 范围），否则失败路径。 (a) 不优先.

Q2:
(i) 反效果是不是真的? 
Answer: 条件真. If you write failure marker into a column that is part of/checked by selection predicate, or change predicate to require status IS NULL, then yes row leaves retry set. If you merely add a separate status column and leave predicate unchanged, no. If you overwrite annotation columns with sentinel (e.g., summary='', importance=-1), then yes and also may make downstream see bad data. Need state.

(ii) Shape without new persistent state:
- Minimal: Don't add failure marker; on validation failure/empty summary, raise/continue before writing any annotation columns. Keep annotation columns NULL. Let existing predicate reselect. Also count failure/log. This uses existing self-heal. For schema validation, validate immediately after json.loads; if invalid, treat as failure. For sentiment enum, summary non-empty, importance int in 1..5. This prevents bad writes. No new state.
- If want to avoid same-run repeated? Not relevant daily. Could add in-run retry? But no persistent state. But "不引入新的持久状态" means no new columns/status. The existing NULL is state. So yes.
- Caveat: if failure is systemic, this causes repeated LLM calls each round. That's cost; if unacceptable, you need new state/circuit breaker, which is beyond minimal.

(iii) If must introduce marker, recovery path:
- Need selection predicate include both "unparsed" and "retryable failed" rows. E.g., `(annotation IS NULL) OR (status='failed' AND retry_after <= now AND attempt_count < max_attempts)` or similar. But that's detailed. Since facts don't give columns, describe shape.
- Recovery criteria:
  1. Transient failure: retry after backoff/TTL; attempt count increments; reset status to NULL/eligible after cooling.
  2. New input/body/model version: if body changed or parse_model/threshold changed, reset failed rows to eligible.
  3. Manual/ops requeue.
  4. If max attempts exceeded, move to terminal/dead-letter and alert; do not silently count success.
  5. Selection predicate must not be "all annotation NULL"; it must explicitly include failed-retryable.
- Need "不引入新的持久状态" vs "必须引入标记". If must, you can't avoid persistent state. Recovery path should be a state machine. Criteria: success writes annotation columns and status=success; failure writes status=failed, attempt_count+1, last_error; retryable if attempt_count < cap and (now - last_attempt) > backoff; terminal after cap requires manual/fix-triggered requeue. But this is "new state". Need maybe mention to avoid permanent leave, never write failure into the same NULL-checked annotation columns. Keep annotation columns NULL on failure; status separate; predicate selects annotation NULL regardless status. That actually avoids needing recovery because NULL remains. Wait if marker separate and predicate remains annotation NULL, failure rows still retry. But then marker doesn't prevent retry. If you want marker to prevent immediate retry, you need recovery. If not, no need. So if must introduce marker for observability only, don't couple it to selection. If must use marker to gate retries, need recovery.

Q3:
Need answer strict superiority? No. Criteria. Let's formulate:
- Default under given facts: ① is non-self-heal and fail-loud; ②③ have self-heal and today zero backlog. If the objective is maximize durable data coverage and minimize unrecoverable loss, harden ① first is defensible/likely. But not strictly superior.
- Counterexample: ③ has a systemic silent-error or retry-loop: e.g., model returns invalid sentiment/empty summary for a class of long texts, causing either bad writes (if not fixed) or repeated LLM spend every day (if fixed as failure) and never success. Then fixing/circuit-breaking ③ can outrank ① because cost is unbounded and data integrity at risk. Also if ③ silent success writes non-NULL, it's not self-healing for that failure mode. Fact 3 is exactly a non-self-healing bad write.
- Criteria to decide:
  * Can loss be recovered later? ① no; ②③ yes if row still NULL/retryable. If not (silent success), treat as non-self-heal.
  * Frequency and expected cost: P(fail)*cost per run. For ③, if same row fails K consecutive runs, attempt_count grows; if K*rows*cost high, priority.
  * Detectability: ① fail-loud; ③ failures may be silent/overcount success. Silent non-self-heal may outrank loud self-heal.
  * Blast radius: ① loses entire day's pool; ③ loses/poisons subset of rows.
  * Recovery cost: if ③ self-heal costs money/quota, add cost to failure.
  * Systemic vs transient signature: same error/row repeats; then retry loop. If transient, self-heal acceptable.
- So判据: If ① failure probability > 0 and impact = unrecoverable day, and ③ failures are transient/low-volume/low-cost, do ① first. If ③ has observed repeated same-row failures across N rounds or silent invalid writes, do ③ first or add circuit breaker.

Q4:
Need answer cost. Let's structure:
- 不修代价:
  * If triggered: empty summary written as success; row no longer NULL; no retry; silent loss/invalid summary. Downstream blank summaries, metrics wrong. Because never triggered historically, current expected cost low/unknown; but latent.
  * Positive: no code change, no extra retry cost, no new state.
- 修代价:
  * If treat as failure: missing/empty summary routes to failure path; row remains NULL; self-heal retry. Cost: repeated LLM calls if systemic; failure count/log noise; delay until success. Benefit: no silent bad data; uses existing self-heal.
  * If treat as another state: adds persistent status; must define recovery; if predicate doesn't include it, row permanently leaves retry set (Q2). Benefit: can stop retry cost/alert, preserve partial output if needed. But not minimal.
- Recommendation: For minimal fix, judge as failure (do not count success, do not write annotation complete) because it is a contract violation and existing self-heal can handle transient model omission. If after observing repeated same-row empty-summary failures, escalate to separate state with recovery/TTL/circuit breaker, not success.
- Why not another state first? Because another state introduces the exact permanent-failure risk; needs more design. Since empty summary never observed, no evidence requires stopping retries. So failure path is sufficient and minimal.

Need include "判据（可复跑/可证伪）" for each. We can propose tests/queries:
Q1:
(a) Test: inject empty/truncated LLM response for a row with NULL annotation. Run pipeline. Check: json.loads exception logged, failure count +1, annotation remains NULL, next run selects row again. If next run with valid response writes, self-heal proven. If same row fails N consecutive runs, then retry-loop defect. 
(b) Test: inject JSON with sentiment="not_enum" and parseable. Run. Check: row written and counted success; annotation no longer NULL; next run not selected. If downstream/table sees invalid enum, defect. For importance=6 (if int succeeds) check whether written; if yes defect. For importance=None, check exception/self-heal.
(c) Test: inject JSON without summary but valid other fields. Run. Check: summary='', success count +1, annotation non-NULL, next run skipped. If empty summary is invalid, defect.
Q2:
(i) Test: write failure marker into a column used by selection predicate or modify predicate to exclude status='failed'. Run. Check row not selected next round. If marker separate and predicate unchanged, row selected. 
(ii) Test: invalid parse leaves annotation columns NULL; next round selected; valid parse writes. No new columns.
(iii) Recovery test: after failure marker, create eligibility condition; verify row returns after TTL/new model/body/manual and not before. 
Q3:
Criteria tests: measure ① missed-day data loss; ③ same-row failure count across runs; cost per retry; if same row fails K consecutive runs and attempt cost > threshold, then ③ not lower. 
Q4:
Test: inject missing summary; with current code, row success/empty. With fix as failure, row NULL and retried. If repeated, observe retry cost; then consider state.

Need include "反方（你结论的最强反面）" for each maybe overall. The user asks "请给：结论 + 每条的判据（可复跑/可证伪）+ 反方（你结论的最强反面）+ 你不确定的地方。" Could structure per Q with 结论, 判据, 反方, 不确定. Need not per subitem? Better include.

Need be mindful not to add system details not given. But we can mention "if LLM call costs" as conditional. User mentioned cost/quota in Q3, so okay. Avoid inventing exact columns names? We can refer abstractly.

Need maybe define terms:
- "真缺陷" = can cause incorrect persistent state or unbounded cost, not just transient failure. 
- "可见损伤" = table contains invalid/empty field counted success, or unrecoverable missing data, or budget/quota burn.

Let's plan final answer.

Start with short overall conclusion:
- Q1: ③ 有真缺陷，但不在 (a) 本身；在 (b) 的静默写入和 (c) 空 summary 假成功。它们绕过事实4自愈，因为写入后标注列非 NULL，行不再被选中。 (a) 因 json.loads 抛异常 + NULL 自愈，不构成必须修的正确性缺陷，至多是成本/观测问题。
- Q2: 反效果条件真；最小修法是不要新增失败标记，直接让校验失败/空 summary 走现有失败路径（不写标注列，保持 NULL）。若必须标记，标记不能替代 NULL；回收需显式 retry 状态/谓词。
- Q3: ①不严格优于②③；若③有系统性重试循环或静默坏写，优先级可反超。判据看可恢复性、频率、成本、系统性。
- Q4: 不修=潜在静默坏数据/误报成功；修=额外重试成本。最小应判失败，不是另一类状态；另一类状态需回收路径，当前无触发无必要。

Then Q1 detailed.

Let's craft Q1 subitems.

Q1(a):
- 结论：否（不是必须修的正确性缺陷）；若出现连续多轮同错，则转“是（重试/终态缺陷）”。 Maybe label "否（在当前事实下）".
- 判据: inject empty/truncated body; check json.loads exception, no write, NULL, next run reselected. Re-run with valid body; if success, self-heal. If failure persists N rounds for same row, then visible damage = row never annotated + repeated cost.
- 反方: If LLM calls cost money and the same 2/37 rows fail every day, then not retrying at HTTP layer? Wait retry at HTTP layer maybe wouldn't fix if 200 empty? It might retry same request and get non-empty. Not retrying within run means delay to next day and extra full-pipeline cost. If current day is only chance? But row remains in table? Fact 4 says next round. If next round daily, yes. If row's body later deleted? Not given. So strongest opposite: If stage ③ is the only chance before data retention/pool changes? But fact 4 says selected next round if row remains. Are rows from previous day still in table? Fact 4 implies yes? It says next round automatically selected. So yes.
- 不确定: Whether LLM call has cost/quota; whether same row remains eligible across days; whether there is max attempts.

Q1(b):
- 结论：是，至少对 sentiment 和可 int 的越界 importance/缺失 summary? Wait summary is c. Let's write:
  - 无 schema 校验整体：是。
  - importance 非整数/不可 int：不是（会抛，走失败，自愈）。
  - importance 可 int 但越界（0,6）：是（若代码没有额外范围检查；事实2说没有 schema 校验）。
  - sentiment 非法枚举：是。
- 判据: Inject valid JSON with sentiment outside enum, importance 6. Run. Check row written, counted success, annotation non-NULL, next run not selected. That's persistent contract violation. Inject importance=None; check exception and NULL self-heal.
- 反方: If downstream never reads sentiment or tolerates any string, and if importance range is not enforced downstream, then no visible damage; it's just weak validation. But contract says enum/1..5, so if contract matters, defect.
- 不确定: Exact code: does int() convert strings? Does any later range check? Whether sentiment enum is enforced downstream.

Q1(c):
- 结论：是潜在缺陷，但当前优先级低（从未触发）。
- 判据: Inject JSON parseable without summary or summary null/empty. Current code writes '', success count +1, parsed_at etc. Annotation non-NULL; next run skips. If summary is consumed, visible blank. If you require non-empty summary, defect.
- 反方: If empty summary is semantically acceptable for some rows (e.g., no summary possible), then not defect; but fact says summary string truncated; doesn't explicitly say non-empty? Fact 3 calls it "假成功" and "空 summary", Q asks. So likely invalid. Also never triggered => maybe not worth immediate.
- 不确定: Whether empty summary is allowed by product contract; frequency under model changes.

Overall Q1: ③ has true defect worth fixing: tighten success definition. But (a) alone not.

Q2:
(i) 结论：条件真。 If failure marker is written into a column included in "标注列为 NULL" or if selection predicate becomes "status IS NULL", then row leaves retry set. If marker is separate and predicate unchanged, not true. If you write sentinel into annotation columns, true and worse (bad data).
- 判据: Simulate failure marker; run selection query; check count. If row not selected next day, permanent.
- 反方: You could keep predicate as annotation columns NULL and only write audit status; then no permanent. But then marker doesn't gate retry.
- 不确定: Exact definition of "标注列"; whether you plan to modify predicate.

(ii) 最小形状 without new persistent state:
- Do not add failure marker. After json.loads, validate. If invalid or summary empty, raise/continue before any write. Keep annotation columns NULL. Existing predicate reselects. This fixes silent bad writes and uses existing self-heal.
- For importance range: check `1 <= int(obj["importance"]) <= 5`; if fail, treat as failure. For sentiment, check in enum. For summary, check non-empty before truncation. 
- This is minimal; no new columns/status. Cost: repeated attempts if systemic.
- 判据: Inject invalid sentiment/empty summary; verify no annotation write, row NULL; next run selected. Valid input writes.
- 反方: If systemic failures frequent, this creates retry loop burning LLM each day. Then you need state/circuit breaker; minimal fails cost objective.
- 不确定: If LLM cost/quota significant; if daily rerun is acceptable.

(iii) If must introduce marker:
- Shape: Keep annotation columns NULL on failure. Add separate parse_status/attempt_count/last_error/retry_after (abstract). Selection predicate must be `annotation IS NULL AND body_len >= threshold` (unchanged) OR `status='failed' AND retry_eligible`. But if annotation NULL remains, it's already selected; marker can be for observability. If you want marker to pause retries, include retry eligibility.
- Recovery path/criteria:
  * On failure: increment attempt_count, set last_error, set retry_after = now + backoff. Do not write annotation success columns.
  * Retry if attempt_count < max_attempts AND now >= retry_after AND body still eligible. Reset status to pending/eligible.
  * Reset/requeue on new model version, changed body, threshold change, or manual ops.
  * Terminal after max attempts -> dead-letter + alert, not silent success; manual requeue only.
  * Success writes annotation columns and status=success; then row stops.
- 判据: Verify failed row returns exactly when criteria true; after cap, doesn't retry unless reset; no permanent silent failure.
- 反方: This is new state; more complexity. If you don't need to pause retries, don't add marker.
- 不确定: Max attempts/backoff/TTL not given.

Q3:
结论: 不是严格优于. Default likely ① first if objective is durable data coverage, but counterexamples.
判据:
- If stage ① failure causes unrecoverable loss of one day's pool and stage ③ failures are transient/low-volume/low-cost, harden ① first.
- If stage ③ has same row/class failing repeatedly across N runs, or silent bad writes (sentiment invalid/empty summary) that bypass self-heal, or retry cost/quota per run high, then fixing ③/circuit breaker can outrank ①.
- Define metrics: unrecoverable rows/day for ①; retry attempts/cost/day and persistent NULL backlog for ③; silent-success count for ③.
- Systemic failure detection: same failure signature/row over consecutive runs; attempt_count increasing; success rate ~0 for subset.
反方: Strongest opposite: Even if ③ self-heals, self-healing is not free; a systemic model issue can burn budget every day and still never succeed. If cost is high, fixing ③ first may be economically superior. Also ① is fail-loud and maybe already monitored; ③ silent false success may be more dangerous.
不确定: Actual cost/quota, failure frequency, whether rows remain eligible across days, monitoring.

Q4:
结论: 不修代价 vs 修代价.
- 不修: latent silent bad data; row leaves retry set; success metric inflated. Current cost zero observed. Benefit: no extra retry cost.
- 修 as failure: cost = repeated LLM calls if missing summary systemic; benefit = no empty summary written, row remains retryable, metrics accurate. This is preferred minimal fix.
- 修 as another state: cost = new persistent state + recovery needed; risk permanent leave if predicate excludes; benefit = can stop retry cost/alert/partial. Only if repeated/systemic or need partial data.
判据:
- Inject missing summary. Current: summary='', success+1, not reselected. If fix as failure: no write, NULL, reselected. If fix as state: status='missing_summary', predicate includes retry after TTL/manual.
- Choose failure if missing summary is transient/model anomaly and retry cost acceptable. Choose other state if same row fails repeatedly and you need terminal/dead-letter.
反方: If missing summary is acceptable/only optional, treating as failure may create needless retries. But fact calls it假成功, so not acceptable.
不确定: Whether summary must be non-empty; cost of retry; whether downstream uses summary.

Need maybe mention "Q4: If fix, should judge as failure or another state?" Answer: Minimal: failure. Not another state. Why? Because "another state" is only useful if you need to distinguish retryable vs terminal or preserve partial output; but fact 5 says never triggered, so introducing state now is overkill and risks Q2 permanent. If after triggering and repeated, promote to state with recovery.

Need maybe final summary table. Could be helpful. Desired oververbosity 5, but user asks detailed. We can produce moderate detail.

Need ensure no unsupported system details. We can use conditional "若". The prompt says "不要补充你没被告知的系统细节." We can avoid saying exact columns like retry_after? That's proposed design, not system detail. We can say "例如" or "抽象地". That's okay.

Need maybe mention "可复跑/可证伪" tests. We can list as "注入/回放" but we don't know if test injection possible. But as criteria.

Let's draft final in Chinese with headings.

Potential final structure:

```
先给总判：
Q1: ③有真缺陷，但核心是“静默成功写入”而非(a)。(a)否/(b)是/(c)是(潜在,低优先)。
Q2: 反效果条件真；最小修法=不新增失败标记，非法即失败/不写，保持NULL。
Q3: ①不严格优于②③；默认①优先，但有系统性重试成本/静默坏写时可反超。
Q4: 最小应判失败；另一类状态需回收，当前无触发不建议先引入。
```

Then details.

Q1 details:
Maybe table:
|项|判定|可见损伤输入|判据|反方/不确定|
Need not too long but include.

Let's write Q1:

(a) 判定：否（当前事实下不是必须修的正确性缺陷；仅成本/延迟/观测）。
可见损伤：仅当同一行连续多轮因200空/截断失败且永成功，则永久NULL + 每轮LLM重跑。输入：LLM 对某长文稳定返回空/截断。
判据：注入空响应 -> json.loads异常 -> 失败计数+1、不写、NULL；下一轮选中；有效响应后写入。若同一row连续N轮仍NULL，升级。
反方：若重跑有成本/配额，则每轮重跑就是损伤；若没有跨日保留？但事实4说明有。
不确定：是否有成本/配额、是否有最大尝试次数、跨日行是否一直保留。

(b) 判定：是（对能静默写进去的非法值）；importance不可int子类不是。
可见损伤：parseable JSON with sentiment not enum, or importance=6 if int accepts. Code writes, counts success, row non-NULL, next run skips. Downstream contract broken.
判据：注入 sentiment="bogus"/importance=6；检查是否写入且成功、下一轮不选。注入 importance=None；检查异常且NULL自愈。
反方：若下游不读这些字段/容忍任意值，则无可见损伤；但按字段契约是缺陷。
不确定：是否 int 后还有范围断言；枚举具体值；下游是否校验。

(c) 判定：是（潜在），当前优先级低（事实5从未触发）。
可见损伤：parseable JSON missing/null/empty summary -> summary='' 成功写入、row非NULL、不再重跑。
判据：注入无summary JSON；检查空串、成功计数、下一轮跳过。
反方：若空summary业务允许，则不是缺陷；但题中称假成功。
不确定：summary是否必须非空；触发频率。

Overall: 修 ③ 的核心是把“成功”定义为通过 schema 且 summary 非空；否则走失败路径。 (a) 不核心.

Q2:
(i) 真的条件。
- 真 if failure marker written to annotation columns or predicate uses status IS NULL.
- 不真 if separate marker but predicate remains `annotation IS NULL`.
判据: run selection query after marking; if not selected, permanent. 
反方: You can avoid by not coupling marker to predicate.

(ii) Minimal no new persistent state:
- Validate; invalid -> raise/continue before write. Leave annotation NULL. Existing predicate reselects. No new columns.
- For empty summary, don't write; treat invalid.
判据: inject invalid; verify no write/NULL; next run selected.
反方: systemic invalid => retry loop cost.
不确定: cost tolerance.

(iii) If marker:
- Never use annotation columns for failure. Keep them NULL. Use separate status/attempt. Selection predicate must include retryable failed rows. Recovery criteria: attempt_count<cap, retry_after, new body/model/manual reset. Terminal after cap -> dead-letter/alert. 
判据: failed row returns only when criteria; after cap not retry until reset.
反方: more state; if not needed, don't.

Q3:
- 结论: 不严格优于.
- 判据: compare unrecoverable loss vs recurring cost. ① first if ③ transient/low cost. ③ first if same-row systemic failure, silent bad writes, high cost, no backlog reduction.
- 反方: cost of self-heal can make non-self-heal? Wait non-self-heal loses data; self-heal cost can be unbounded. Strongest opposite to "① first": systemic ③ can burn budget and poison data; fixing it first may be economically superior.
- 不确定: actual costs, frequencies.

Q4:
- 不修代价: latent silent bad data, success metric false, no retry. Current observed cost zero.
- 修 as failure cost: retry cost, log/failure count; benefit: no bad data, self-heal.
- 修 as other state: new state + recovery; risk permanent; benefit stop retry/alert/partial. 
- Recommendation: minimal judge as failure. Why: empty summary is invalid contract; existing self-heal sufficient; no observed trigger; avoid Q2 permanent. If repeated same row -> escalate to state with recovery.
- 判据: inject missing summary; verify behavior.
- 反方: if empty summary acceptable or retry cost high/systemic, failure may be worse; then state/circuit breaker.
- 不确定: summary non-empty requirement, cost.

Need maybe include "可复跑/可证伪" explicitly for each. I can label "判据/复跑". Good.

Need maybe mention "parsed_at/parsed_chars/truncated/parse_model" in empty summary: If missing summary but code still writes these? Fact 3 says those fields? It says "然后把这三个字段写回同一张表... 并写 parsed_at..." In false success, if summary missing, code writes empty string and row counted success. Does it write parsed_at etc.? Likely yes. We can say "标注列不再是 NULL（至少 summary 写了空串）" or "按事实3，该行被计入成功，因此会被视为已标注". But if only summary written empty, annotation columns? The three fields include summary, importance, sentiment. If summary missing, it writes summary='', importance/sentiment maybe present. So row not NULL. If importance missing too? Then int throws before write? But if only summary missing, other fields present, row written. Good.

Need maybe mention "sentiment no schema validation" but if model outputs unknown, code writes. If unknown enum doesn't throw. Row non-NULL. Not self-healed. Good.

Potential issue: Q1(b) "importance 的取值会走 int(...)，非法值会抛异常 ⇒ 也被事实4自愈" The user seems to assert out-of-range? I will phrase: "按题设，不可 int 的非法值会抛；这个子类不是缺陷。但 schema 校验也包括范围；如果 6/0 这类可 int 的越界值也会被接受，那是静默缺陷。事实2只说没有 schema 校验，所以我不能假定有额外范围检查。" This is safe.

Need maybe final "不确定的地方" combined:
- 具体代码中是否有 int 后的范围断言、sentiment枚举、summary是否允许空。
- LLM调用成本/配额、失败是否系统性、跨日行保留/重试上限。
- 下游是否消费这些字段以及 contract。
- ① 的失败频率和影响。

Need maybe not overdo. Desired oververbosity 5. But user asks comprehensive. We can produce maybe 1500-2000 Chinese chars? Actually need detailed. We have enough.

Let's write final elegantly.

Need ensure no Markdown overly complex. Use headings.

Let's draft final.

Check if any "补充没被告知的系统细节" violation. We propose "retry_after/attempt_count" as hypothetical if must introduce marker. That's okay because user asks. Avoid asserting current system has them.

Let's include "判不了" where appropriate? Q1 maybe for (c) "是/否/判不了"? I say 是（潜在，低优先）; not "判不了". Q1(b) maybe "是（但 importance 不可 int 子类不是）". Q1(a) "否". Good.

Could include a table:
```
Q1(a) 否
Q1(b) 是（局部）
Q1(c) 是（潜在，低优先）
```
Need maybe "只凭事实，③ 里到底有没有一个真缺陷值得动手修？" Answer: "有：b 的 sentiment/越界 importance 和 c 的空 summary 静默成功。a 不是核心。" Good.

Let's write final.
