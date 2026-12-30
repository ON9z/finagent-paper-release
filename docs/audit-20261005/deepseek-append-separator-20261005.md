# DeepSeek 咨询（2026-10-05）：唯一写入口的追加不补分隔符 ⇒ 记录静默粘连，该修哪一侧

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 触发条件：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」。

## 我的提问（全文）

> 我在维护一张【只增不改】的记录表（每行 = 一条记录；一行里的「状态格」可被反复追加，追加片段之间约定用 <br> 分隔）。追加**只能**通过一个官方命令行工具（手工编辑被明令禁止，工具是唯一合法写入口）。
> 
> 实测这个工具的行为：它把新文本用**一个空格**接在该格末尾，**⛔ 不自动加分隔符**。
> 
> 后果（已实际发生一次）：
> 1. 使用者若忘记自带分隔符，两次**不同时间**的追加会被**粘成同一段**；
> 2. 任何「读最后一段 = 当前真相」的读取约定，会把两条不同时间的记录**读成一条**；
> 3. 更糟的是**检测器失效**：我原以为可以用「段数变了吗」（段数 = 分隔符数 + 1）来发现追加，而那次追加后段数**没变**（26 → 26）⇒ 我据此写进经验文件的检测器**是坏的**，而它**每一秒都看起来在工作**。
> 
> 补充事实：
> - 表里**历史遗留**大量「一段多记录」的粘连（⛔ 不是这次才有的；⚠ 我只确认了「我读到的那一处」，存量规模未普查）；
> - 另有一道「格数不变」的守卫，但它**看不见**内部分隔符缺失（它只数另一种分隔符）；
> - 该表被多个人/多个会话**并发**写（有版本指纹核对防止整文件覆盖）。
> 
> 请就以下给判据 + 理由 + 风险（⚠ 每一条都要能证伪；⛔ 别说「应该改进」这种不可判的话）：
> 
> ① 该修哪一侧：
>    (a) 工具默认**自动补分隔符**（若文本已自带则⛔ 不重复补）；
>    (b) 只改**读取侧**，不依赖分隔符（例如按每段的固定尾部签名 / 长度指纹 / 内容哈希切）；
>    (c) 两侧都修；
>    (d) 都不修，只把它写成一条「已知边界」并保持现状。
> 
> ② 若选 (a)：那批**历史遗留**的无分隔符粘连段，会不会在改后被新旧混排、反而让「读末段」更乱？存量该怎么处理（一次性补分隔符？留原样并按长度切？）—— ⚠ 注意补分隔符会**改动历史内容**。
> 
> ③ 「段数」这个检测器坏了。替代判据该长什么样？硬要求：
>    - 它必须能对**追加以外的**编辑也判得动（不能只是「追加检测器」）；
>    - ⚠ **两个方向**都必须判得动（既判「发生了追加」，也判「没发生」）；
>    - 它必须能在**没有写入者配合**的情况下被读者使用（读者只能读表本身）。
> 
> ④ 有没有我没想到的第三条路（⛔ 不要重复上面 4 个选项）？以及：**在「唯一写入口」这个约束下**，这属于「该修工具」还是「该修纪律」——判据是什么？

### 结论（`content`）

## 总判断

① 选 **(c) 两侧都修**，但优先级不是对称的：  
- **未来边界必须由唯一写入口保证**，否则错误会继续产生；  
- **读取侧必须承认历史粘连不可靠**，不能继续把“段数=记录数”“末段=当前真相”当强不变量；  
- 历史存量一般**不能靠一次性补 `<br>` 修复**，因为那会改历史且切点可能不可证。

③ “段数”检测器报废。替代判据的核心不是数分隔符，而是：**可信锚点 + 内容哈希 + 前缀/帧校验**。  
严格说，如果“读者只能读当前表、没有旧快照、表内也没有 prev_hash/版本链”，那么**无解**：当前格 `A B` 无法区分“从未追加”与“原本 `A`，后来追加了 ` B`”。

④ 第三条路是：**把状态格改成自描述的事件/帧日志**，例如旁路 append-only 审计表，或同格内写长度前缀/哈希链帧。唯一写入口约束下，这属于**修工具**；只有工具无法判定的语义问题才归纪律。

---

## ① 该修哪一侧

### (a) 工具默认自动补分隔符

**判据（可证伪）**：  
改后，任何通过官方工具发生的追加，都必须使旧内容与新内容之间出现一个可由工具保证、可机械识别的边界；若新文本已自带边界，工具不能重复补成空段。  
若仍能通过官方工具产生“段数不变且无新边界”的合法追加，则 (a) 失败。

**理由**：  
工具是唯一合法写入口，而且它天然知道“旧格内容”和“本次新增文本”的边界。把边界交给使用者记忆，是把可机械保证的事变成纪律问题。多会话并发下，纪律不可审计。

**风险**：  
- 只治未来，不修历史粘连。  
- 若读取侧仍按“段=记录”解析，会造成新旧粒度混排：旧段可能多记录，新段单记录。  
- 若“文本已自带 `<br>` 则不重复补”的去重规则设计错，会产生空段、双分隔符或误吞用户文本。

---

### (b) 只改读取侧，不依赖分隔符

**判据（可证伪）**：  
只有当每个追加片段都存在可靠自描述边界时才行，例如固定尾部签名、长度前缀、内容哈希、时间戳+用户+固定格式尾部。  
找一条历史粘连段 `A B`，若没有外部日志，且无法唯一证明它是 `A` + `B` 还是一个记录 `A B`，则 (b) 作为通用方案失败。

**理由**：  
不改历史，兼容存量，理论上最安全。

**风险**：  
- 对任意自由文本 `A B`，切点不可唯一恢复。  
- 按长度切、按正则切、按哈希切，若元数据不存在，都会静默误切。  
- 没有旧锚点时，它也不能判“没发生追加”，只能猜当前内容是否可疑。

---

### (c) 两侧都修

**判据（可证伪）**：  
必须同时满足：  
1. 未来写入由工具强制产生合法边界；  
2. 读取侧对迁移前无边界内容标记为 `legacy_ambiguous`，不再当原子段；  
3. 检测器改为内容哈希/前缀或帧哈希，而不是段数。  
若改后仍出现新写入粘连，或读取侧仍把 legacy 段当可靠记录，则 (c) 未实现。

**理由**：  
过去不可无歧义恢复，未来可以机械控制。必须分而治之。

**风险**：  
双解析逻辑复杂；迁移边界若没标清，新旧数据会被混读；工具升级期可能出现版本分裂。

---

### (d) 都不修，只写成已知边界

**判据（可证伪）**：  
只有在该表纯归档、任何决策都不依赖“末段=当前真相”、也不依赖“段数=记录数”时成立。  
只要有一个读者或流程按末段做当前判断，(d) 就失败。

**理由**：  
零改动。

**风险**：  
当前真相继续被污染；检测器继续失效；存量规模未普查，风险不可控。

**结论：选 (c)。若只能改一个，优先修写入侧，但读取侧必须同步降级“段=记录”的假设。**

---

## ② 若选 (a)，历史粘连会怎样？存量怎么办？

会形成 **新旧粒度混排**。

例：历史格实际是两次追加 `A`、`B`，但无分隔符，读作：

```text
A B
```

修复工具后追加 `C`，得到：

```text
A B<br>C
```

此时：
- “最后一段 = 当前真相” 对 `C` 是正确的；
- 但第一段 `A B` 仍然是多记录粘连；
- “段数=记录数”仍然错；
- 历史回放、记录计数、按段索引都会混入两种粒度。

所以对新追加的“末段读取”通常不会更乱，反而会变好；但对“全历史解析/记录计数”会更明显暴露问题。

### 存量处理判据

#### 一次性补分隔符

**默认不可。**  
判据：只有存在独立、可验证的外部审计日志，能证明每个粘连段内真实的追加切点，且你明确允许修改历史内容时，才可考虑。  
否则 `A B` 无法证明是 `A`+`B` 还是一个 `A B`。

**风险**：  
- 直接违反“只增不改”。  
- 会伪造历史边界，破坏审计。  
- 可能使版本指纹/哈希失效。  
- 一旦补错，后来读者无法知道哪些 `<br>` 是原始边界、哪些是推测补的。

#### 留原样并按长度切

**仅在每段有固定长度、长度前缀或可靠签名时可行。**  
判据：对任意粘连段，切分必须唯一且可验证。  
若长度不固定、正文含空格、签名可能出现在正文中，则不可。

**风险**：  
静默误切比不切更危险，因为它看起来在工作。

#### 推荐存量策略

1. 源表不改。  
2. 标记迁移点，例如工具版本、迁移时间、迁移批次。  
3. 迁移前状态格统一标为 `legacy_ambiguous`，不解析为原子记录，不用于“末段=当前真相”。  
4. 当前真相只取迁移后由新工具写入的带分隔符或带帧后缀。  
5. 若必须回溯旧记录，用外部审计日志或人工核对，结果放入派生读模型，不写回源格。

---

## ③ “段数”坏了，替代检测器该长什么样？

“段数 = `<br>` 数 + 1”坏在三点：
- 无分隔符追加时，段数不变；
- 替换同段内容、删除同段内容、改分隔符位置时，可能段数不变；
- 它不能区分“追加”与“追加以外的编辑”。

### 最小可行替代判据：锚点 + 内容哈希 + 前缀变换

读者保存上次读到的原始格内容或哈希，例如：

```text
anchor = (row_id, cell_name, raw_old, H_old)
```

下次读到 `raw_new`：

1. **没发生追加/编辑**  
   `H(raw_new) == H_old`  
   则未发生变化。  
   证伪条件：找到内容不同但哈希相同。

2. **发生追加**  
   `H(raw_new) != H_old`，且 `raw_new` 等于 `raw_old` 经过工具已知追加变换再加非空后缀。  
   当前工具可能是：

   ```text
   raw_new = raw_old + " " + x
   ```

   修复后可能是：

   ```text
   raw_new = raw_old + "<br>" + x
   raw_new = raw_old + " <br> " + x
   ```

   若成立，则判“发生了追加”。  
   注意：若工具仍未加分隔符，`x` 可能是一段或多段粘连；你只能判“至少发生了一次追加”，不能判次数。

3. **发生追加以外的编辑**  
   `H(raw_new) != H_old`，但 `raw_old` 不是 `raw_new` 的前缀。  
   则判替换、删除、重排、并发覆盖，或追加+编辑混合。

这个判据的好处：
- 段数不变也能检测追加：`A B` → `A B C`，段数仍 1，但哈希变且旧内容是前缀。  
- 能判“没发生”：哈希不变。  
- 能判“非追加”：前缀关系失败。  
- 不依赖写入者手工配合，只要读者有上次锚点，或表内有 prev_hash/版本链。

### 硬限制

严格按“读者只能读当前表、无旧锚点、表内无 prev_hash/版本链”解释，**无解**。  
反例：当前格是 `A B`。  
世界 1：从未追加，原本就是 `A B`。  
世界 2：原本 `A`，后来工具追加了 ` B`，无分隔符。  
两种世界当前表完全一样，读者无法判“没发生”还是“发生”。

因此，若要求无写入者配合且读者只读当前表，则表本身必须带自描述链，例如：
- 每行有 `prev_cell_hash`、`cell_hash`、`version`；
- 或每次追加写成带 `prev_hash` 的帧；
- 或旁路 append-only 审计表。

### 风险

- 必须信任锚点；锚点错则检测错。
- 哈希碰撞理论存在，实际可忽略，但要有算法版本。
- 若有人先删改再追加，最终态恰好等于某个合法 `old + suffix`，则仅靠前缀无法区分“合法追加”和“伪造追加”；需要帧哈希/签名链。

---

## ④ 第三条路；该修工具还是修纪律？

### 第三条路：事件化/帧化日志

不要继续把语义寄存在“自由文本 + `<br>`”里。让每次追加变成自描述事件。

方案 A：旁路 append-only 审计表  
工具每次追加写新行：

```text
record_id, append_id, ts, actor, fragment, prev_cell_hash, new_cell_hash, tool_version
```

状态格可保留为派生缓存或只读展示。  
读取者按 `append_id` 重建。  
- 发生追加：有新事件行。  
- 没发生：无新事件行。  
- 追加以外编辑：缓存格哈希与事件链不符，或链断。

方案 B：同格帧化  
工具写成：

```text
<<APPEND id=... len=... prev=...>>正文<<END>>
```

读取器按帧解析。  
缺边界不可能，因为每次追加都有帧头/帧尾/长度/前哈希。

这不是 (a)-(d) 的重复：不是简单补 `<br>`，也不是读侧猜切点，而是把“边界”和“变更证据”变成数据模型的一部分。

### 唯一写入口约束下：该修工具还是修纪律？

**这里应修工具。**  
判据：

1. **错误是否由人忘记机械动作导致？**  
   是。忘记加 `<br>` 是机械边界问题。

2. **唯一写入口能否在原子写中机械保证？**  
   能。工具知道旧内容和新文本，能自动插边界、写帧、更新哈希链。

3. **多会话并发下纪律是否可审计？**  
   不可。纪律依赖记忆，无法证明每次都对。

4. **读者能否无手工配合验证？**  
   能。只要工具写帧/哈希链，读者可自证。

5. **哪些必须归纪律？**  
   只有工具无法判定的语义，例如“新文本里的 `<br>` 是正文还是分隔符”“两条记录是否应合并”。即便如此，也应尽量转成工具校验：禁止裸 `<br>`、要求转义、要求结构化字段。

**结论**：  
边界缺失属于修工具；历史语义不可恢复属于读取侧兼容和审计问题；纪律只处理不可机械化的语义，且应尽量编码成工具校验。

### 推理链（`reasoning_content`）

我们需要回答中文。需要仔细思考。用户给场景：只增不改记录表，每行记录，状态格可反复追加，追加片段约定用 <br> 分隔。唯一合法写入口官方 CLI，手工禁止。工具行为：新文本用一个空格接在该格末尾，不自动加分隔符。后果：忘记分隔符，两次不同时间追加粘成同一段；读最后一段=当前真相失效；检测器段数没变坏；历史遗留大量粘连；格数守卫看不见内部分隔符；并发写有版本指纹。

要求：就对以下给判据 + 理由 + 风险。每一条都要能证伪；别说应该改进不可判。① 该修哪侧 options (a)(b)(c)(d). ② 若选 a，历史无分隔符粘连段改后会不会新旧混排、让读末段更乱？存量处理：一次性补分隔符？留原样按长度切？注意补分隔符改动历史。③ 段数检测器坏。替代判据长什么样？硬要求：能对追加以外编辑判得动；两个方向都判得动（发生追加/没发生）；读者无写入者配合，只读表。④ 第三条路？以及唯一写入口约束下，该修工具还是修纪律——判据是什么。

需要构建判据、理由、风险，可证伪。要具体。可能涉及数据模型：追加只增，状态格内部历史，分隔符缺失意味着无法从内容本身唯一恢复边界，除非每段有签名/长度/哈希。但工具只加空格，没签名。历史粘连可能不可逆：比如 "A B" 是两次追加 A 和 B 还是一次追加 "A B"？如果不知道，无法唯一切分。若每段有固定尾部签名，可选 b。若没有，则不可靠。读最后一段当前真相依赖分隔符；若缺失，无法知道最后一段是从哪开始。要修工具默认补分隔符是唯一能阻止未来歧义，但不能修复过去。读取侧不依赖分隔符只能对已知格式（签名/长度指纹/哈希）有效；若没有，不可证伪？需要说在现有事实下不可行或需要元数据。

需要 answer as diagnostic/decision matrix. 每选项判据、理由、风险。 maybe choose (c) 两侧都修？ 但需要根据约束。唯一写入口意味着工具是控制点，应该修工具，使其拒绝/自动补分隔符，并在写入侧记录追加边界/元数据，但从问题看只能改工具？ "该修哪一侧" 可能期望：如果工具行为可改，修工具是根治；读取侧兼容历史。两侧都修 (c) 最稳，但若只能改一侧，优先 a? Need be precise. 唯一合法写入口使工具修 possible? They ask "在唯一写入口约束下，这属于该修工具还是该修纪律——判据是什么？" 既然工具是唯一写入口，纪律不可验证且并发/多会话，修工具更可靠。判据：错误是否可被工具在写入时判定/阻止/规范化；是否依赖人类记忆；是否能通过读者无配合检测。若可以，则工具；若不可（语义边界无法自动判定，比如是否真的两次追加还是文本内空格），则纪律或数据格式/签署。

Need address "每一条都要能证伪": define observable conditions. For options: if chosen condition holds/fails. Need perhaps state "判据" like: 是否存在可机读的段边界标识？未来写入能否被强制规范化？历史能否无歧义恢复？读者是否必须知道末段？ etc.

Let's parse details:
- Table append-only, each row record; status cell can be repeatedly appended. Append fragments separated by <br>. Official CLI appends new text with a space at cell end, no auto separator.
- If user forgets delimiter, two appends at different times concatenate as same segment.
- Any "read last segment = current truth" reading convention reads two different time records as one.
- Detector failed: used segment count = delimiter count +1 to detect append; after append segment count unchanged 26->26.
- History has many "one segment multiple records"粘连, not new. Only confirmed one place read, scale unknown.
- Another guard "格数不变" counts another delimiter, can't see internal delimiter missing.
- Multi concurrent writes, version fingerprint prevents whole-file overwrite.

Need answer each.

Let's conceptualize possible solutions:
(a) Tool auto-adds separator. If text already includes separator at beginning/end? Need handle exactly: new text maybe user includes <br> somewhere. Tool should ensure boundary between old cell content and new text separated by exactly one <br>, not duplicate. Behavior: append " " + text? Change to append "<br>" + text or " <br> "? If text already starts with <br> or whitespace + <br>, don't duplicate. Ensure delimiter is not inside user text? But text can contain <br> intentionally? The convention says fragments separated by <br>; if a single appended fragment contains internal <br>, that's ambiguous. Tool can treat any <br> in new text as internal? Hmm. If auto-add separator at boundary, then any <br> inside new text still creates more segments. But if user forgets, tool adds. If user includes, avoid duplicate. Need define.
- Pros: prevents future粘连, central, enforceable, concurrency safe; no need reader infer. Cons: doesn't repair past; if historical remains, readers must handle both old ambiguous and new separated. "read last segment" after change: for rows where past had粘连 and new append gets separator, last segment = new text only, which may actually improve current truth (last appended fragment) but historical previous record may remain glued with earlier. However if "last segment" before append conflated two old appends, after new append with delimiter, last segment becomes the new append only, not including the old conflated? Wait old cell: "A B" (two records A and B no delimiter). Tool appends C with auto delimiter: "A B<br>C". Segment count goes 1->2. Last segment C, correct current truth. But the previous segment "A B" still conflates A/B. Reading last segment for before C would have read "A B" as one, but after C, last is C. So new writes are isolated. But if someone reads all history, old "A B" still ambiguous. If later D appended: "A B<br>C<br>D". Last D. So new old混排? It doesn't make "read末段" more乱 for latest, but it makes segment list contain mixed granularity: segments 1 is multiple historical records, segments 2+ are single. Analysts may misinterpret segment count as number of records; still wrong. Also if some old last segment was actually current truth and then new append auto-separated, good. But if old last segment contains multiple records including current truth, after new append, last segment becomes new; no issue for latest. But for "what was current before this append" you lose? It was already ambiguous. If you need full timeline, cannot reconstruct.
- Historical treatment: one-time補分隔符 changes historical content; not allowed because table只增不改 and manual editing prohibited. Also cannot know where to split (A B could be one record with space or two records). So one-time补分隔符 is generally not sound. If there is external log/metadata, can repair by append-only correction? But modifying cell violates. Alternative leave原样 and mark unparseable; use length fingerprint? Need decide. Since補分隔符会改动历史内容 and may be wrong, don't blindly. Options:
  1. Keep raw; define parser: only new segments after migration date are reliable; historical segments are "possibly multi-record" and cannot be used as atomic records. For latest truth, rely on new separated segments; for old, require external evidence.
  2. If some history can be unambiguously split by known signatures/timestamps/user names, do an append-only correction table? But table只增不改: could add a correction/audit side table or append a note? But not change cell. Or versioned read model. But user asks存量该怎么处理（一次性补分隔符？留原样并按长度切？） We can say: 不能一次性补分隔符 unless 可证明分割点且允许改历史；一般留原样，并在读取/检测层标注 "legacy ambiguous"; 若有外部日志，用外部日志重建；长度切只在每段有固定长度/签名时可用，否则不能证伪。
- Risk of (a): If tool auto-adds <br> but user text already contains <br> at start, duplicate? Need avoid. If user text itself has trailing <br>? New boundary. Also tools may append to cells that are empty? Should not add leading delimiter. If user intentionally wants to append to same segment? But convention says fragments; if they want same segment, maybe internal <br>? Hmm.

(b) Only read side, not depend on delimiter (e.g., by fixed tail signature / length fingerprint / content hash切). 
- Feasible only if each appended fragment has a deterministic boundary marker at its end/start that is part of the fragment and can be recognized. But current facts: tool just appends text with space; no signature. Historical fragments have no such signature. Thus cannot reliably split arbitrary "A B". If there is a known schema: each record ends with timestamp/user/signature, then can parse by regex; but if a fragment lacks signature or signature appears inside content, false positives/negatives. Length fingerprint requires known lengths; if not stored, impossible. Content hash requires known hashes; not in table. So as a general fix, (b) is not sound. It may be a compatibility layer for rows that have signatures. It cannot detect append if no delimiter/signature. It cannot satisfy two directions: "没发生追加" cannot be proven from raw text if appends can alter content indistinguishable from previous same segment? Actually if no delimiter and new text appended, the string changes, so comparing snapshots can detect change. But reader only reads table itself, no previous snapshot? "读者只能读表本身" may have version fingerprints? They mention version fingerprint核对. But reader can read current row and maybe version? Detection of append vs other edit: append-only table so other edits? But they require can judge追加以外 edits. Without previous state, how to know append occurred? Need metadata like version, audit log, timestamps, row hash history. If reader only reads current table, no previous state, cannot determine if a row changed or if it was always like that. Unless there are embedded signatures/timestamps. So (b) alone impossible under only table. If reader can compare to prior read snapshot, then can detect change but not classify append vs replace? Maybe version fingerprint. But "没有写入者配合" means no new metadata from writer. So current table lacks append events. So (b) cannot detect "没发生" either except absence of change relative to snapshot. But if no snapshot, impossible. Need state.

(c) Both sides. This is likely recommended: tool enforces separator for future; read side uses new unambiguous segments and treats legacy as ambiguous, with migration/audit. But if only one side can be fixed, prioritize tool? The question asks "该修哪一侧" maybe answer c but with rationale: 未来由工具保证边界，读取侧不能假设所有段都是原子；历史无法自动修。 Need be decisive. Since they ask ① 该修哪一侧: (a)(b)(c)(d). I'd choose (c) 两侧都修，但优先级不同：写入侧强制补分隔符是根治未来；读取侧必须改变语义（不再把段数当记录数，不再依赖分隔符推断历史边界），并用外部/嵌入签名/审计来判定变更。 If must choose one side under唯一写入口? Hmm. Let's think.

If tool is唯一合法写入口, then changing tool is possible and enforceable. But reading side also must handle historical. So (c) technically. But maybe they expect "该修工具" because唯一写入口. However ① options include c. We can say 正确答案是 (c)，但若约束只能改一个，选 (a) 优先，且必须把读取侧从「段=记录」降级为「段至多=记录」并标记 legacy。 But the prompt asks "该修哪一侧" singular. We can answer "选 (c) 两侧都修；理由...". Need not be evasive. Then ④ asks "在唯一写入口约束下，这属于该修工具还是该修纪律——判据是什么？" We'll answer: 属于修工具（以及数据格式/读取契约），不是修纪律。判据：如果错误可由唯一写入口在写入时机械判定并规范化/拒绝，就不应依赖纪律；如果边界语义只有人类知道且工具无法区分，则必须改数据格式/纪律/外部元数据。 Here separator missing can be mechanically fixed by tool: always insert boundary; no need human remember. So修工具. Discipline only for content itself (e.g., not including <br> in fragment) maybe. But if user includes <br> intentionally, tool can't know. The convention defines fragments separated by <br>; tool can treat boundary. Actually tool can always add <br> between old and new; if user also includes leading <br>, dedupe. If user text contains internal <br>, then it's multiple fragments in one append; tool can still add boundary before entire text. That doesn't break. If user wanted no new fragment, not allowed by append model. So tool.

③ 替代检测器. Need design. Requirements:
- Must judge edits other than append too.
- Both directions: append occurred / not occurred.
- Reader without writer cooperation, only read table itself.
This is tricky. If reader only reads current table, without prior snapshot, cannot know if append occurred unless table has self-describing timestamps/hashes/counters. But maybe "reader only read table itself" includes reading all rows and version fingerprints? Version fingerprint maybe per row? They mention "有版本指纹核对防止整文件覆盖" but not necessarily audit. Could use row-level "updated_at" or version? If tool appends, maybe row's version/hash changes. But to know append vs other edit, need distinguish operation. Append-only table means other edits are prohibited? They say只增不改, but require detector can对追加以外的编辑也判得动. Maybe they mean detector should detect any change to cell, not just append. But if table is append-only, other edits shouldn't happen; still detector should catch if cell changed in non-append way. How? Need store a cryptographic hash/merkle of cell? Reader without writer cooperation? If reader can persist previous snapshot, then compare. But "读者只能读表本身" might mean cannot rely on writer providing event logs; but reader can keep local previous read? Hmm. They say "它必须能在没有写入者配合的情况下被读者使用（读者只能读表本身）" That suggests detector must be computable from current table alone, not from external logs or writer flags. But detecting "没发生" from current table alone is generally impossible unless table encodes history/version. But maybe because table is append-only, any row's content is history; you can compute segment boundaries and signatures. But append events are not recorded if missing delimiter. Need infer from content? For future, if tool auto-adds separator, then segment count increases, but still not unique to append vs other edit. To detect non-append edits, need compare to a trusted previous state/hash. Without previous state, no. Unless there is a version fingerprint per row stored outside/inside? They mention version fingerprint, maybe available. But "读者只能读表本身" could include version fingerprint column? Let's parse: "该表被多个人/多个会话并发写（有版本指纹核对防止整文件覆盖）。" So there is a version fingerprint mechanism. Maybe reader can use version fingerprint to detect file overwrite. But not per-cell? Could be whole file hash. Still not enough to classify append.

Need maybe propose a robust detector: content-addressed audit chain / append-only log. But that requires writer cooperation to write metadata. However maybe can be implemented in tool (the唯一写入口) so no human discipline. Reader reads table itself including a new "event" column? But table只增不改, adding column? Or append entries to a separate audit sheet? But question says 表 only? They ask alternative判据 under no writer配合? Hmm.

Maybe answer: impossible as stated. Need state impossibility and minimal required additional state. The hard requirements conflict: from current table alone, with no writer cooperation, you cannot prove "没发生追加" or distinguish append from arbitrary edit, unless the table itself already contains a self-verifying append-only history (timestamps, counters, signatures, hash chain). If that exists, use it. If not, no substitute can satisfy all three. This is an important point. But user wants alternative判据 "该长什么样". We can say: it must be a **行级内容指纹 + 上次读取快照** or **写入侧产生的事件元数据**. Since no writer cooperation, the only way is reader keeps snapshots (but that's not "只读表本身"? It uses previous read). Alternatively, if the table has immutable append-only rows and each record is a row? Wait they said each row = record; status cell can be appended. If status cell appends, row changes. But table只增不改 means rows added, but status cell append violates? Maybe "只增不改" means records only added; but status格可反复追加? Contradiction. Perhaps table rows are records; status格 can be appended, so row modified. They mean no deletion/overwrite? Need not dwell.

Could design detector based on **Merkleized cell content plus version counter**. Reader computes hash of cell and compares to previous stored hash. If hash unchanged => no edit. If changed => some edit. To classify append: if new content has old content as prefix (modulo the tool's one space) and suffix non-empty, then append occurred. If new content not old prefix => non-append edit. This satisfies both directions if reader has previous snapshot. But "读者只能读表本身" fails because needs previous hash. Unless the previous hash is embedded in the table from last read? No. But maybe the table itself contains version fingerprint from previous write? If tool updates version fingerprint, reader can compare to row's previous version? Still needs previous version.

Could use **版本指纹列** stored in row: if each write increments a counter and stores hash of previous content, then reader can verify chain from current row? For append-only cell, you could append not only text but also a metadata fragment? Tool could append `...<br>v:123 hash:abc`. Then reader can parse chain. But that's writer cooperation via tool, and reader reads table. This is a third/fourth path. It also solves detection: each append adds a new segment with version/hash/timestamp; missing delimiters less likely. But question says no writer配合? For alternative detector, "没有写入者配合" maybe means cannot require humans/writers to do extra; but can change tool? ④ asks third path. We can propose **写入侧在追加内容中注入不可混淆的边界令牌/元数据（由工具自动做）**，读取侧按令牌切分。 That's not exactly (a) auto delimiter? It is more than delimiter: each append gets UUID/timestamp/hash chain. But they said don't repeat options. Third path: treat the cell as an **append-only log with framed records** (length-prefix or sentinel escaping) rather than delimiter-separated prose. Tool writes frame header (timestamp, length, hash of prior cell) with new text. Reader can parse frames; missing delimiter impossible; detection/audit possible. This is distinct from just auto <br>. Under唯一写入口, this is修工具. It doesn't fix legacy unless frames start after migration. This might be a good ④ answer.

Need answer ③ with a concrete alternative detector. Maybe propose **三重判据**:
1. **内容指纹**：计算整个状态格的规范化哈希 H_cell。读者保存上次读取的 H_cell（或表内每行有版本指纹）。H 不变 ⇒ 未发生任何编辑（包括追加）。H 变 ⇒ 至少发生一次编辑。
2. **前缀/后缀判据**：H 变后，检查 new_cell 是否以 old_cell 为前缀（允许工具固定加一个空格/分隔符）。若是且长度增加，则为追加；若不是，则为非追加编辑（替换、删除、重排、并发覆盖）。
3. **追加边界判据**：对追加，解析新增后缀。若工具已保证分隔符/帧头，则新增后缀中应出现合法帧；其数量和内容哈希可验证。若没有分隔符，则只能判定“发生了追加”，不能判定“新增了几个逻辑记录”，因为旧粘连不可分。
This satisfies:
- 对追加以外的编辑：前缀校验失败 ⇒ 判非追加。
- 两个方向：H 不变 ⇒ 没发生追加/编辑；H 变且 old 是 new 前缀 ⇒ 发生追加。
- 无写入者配合？ 这个判据需要读者有上次快照。如果严格无快照、只读当前表，则不可满足。需要说明。 If table itself stores previous hash/version, then reader can use that. Example: each row has `cell_hash` updated by tool? But if tool updates hash, writer cooperation? It's tool. Reader reads hash and content; can recompute hash. But to know previous, need chain. If each append includes `prev_hash` in new text, reader can verify chain. That's writer cooperation via tool. If no writer cooperation at all, current table alone cannot. So answer: 在“只读当前表且无任何写入侧元数据”下，不存在满足三条件的检测器；可证伪：任意当前字符串 S，无法区分它一直就是 S，还是刚从 S' 追加后得到 S。 Therefore minimal viable is snapshot+hash or self-describing frames. The user asks "替代判据该长什么样？硬要求..." We can present it as "必须是：可验证的旧状态锚点 + 新状态前缀关系；锚点可由读者上次快照或表内嵌链提供。若没有锚点，硬要求无解。" That is rigorous and证伪. Then give implementation.

Need include risks for each. Need maybe mention "段数" detector is坏 because it assumes every append adds a delimiter. It also cannot detect non-append edits: if someone replaces `<br>` with space, count changes? Actually it might detect but not classify. It cannot detect append without delimiter. It cannot prove no append if count same. It also cannot detect delimiter replacement. New detector must be content hash + prefix. It must use normalized content? Need handle tool's one space. If tool appends " " + text without delimiter, old content becomes new prefix plus " " + text. If with delimiter, old content plus delimiter + text. Normalize known boundary insertion rules. To avoid whitespace ambiguity, maybe hash raw cell bytes and compare. For append classification: new_cell == old_cell + tool_inserted_separator? But if tool has variable behavior or user text can contain same, need exact. Use raw bytes to avoid normalization hiding edits. For semantic, allow only one of known append transforms: `old + " " + text` (old buggy tool) or `old + "<br>" + text` or `old + " <br> " + text`. If new_cell equals any, append. If not, non-append. This can detect even missing separator because raw prefix relation still holds: old "A B" and new "A B C" (old + space + C) => append. Wait their detector based on segment count failed, but a content hash/prefix detector would have detected append because cell content changed and old is prefix. Yes! Good. It doesn't need delimiter. It detects append even if segment count unchanged. It can detect non-append if content changed not prefix. It can detect no append if hash unchanged. So this is the core. Need note it requires previous snapshot/hash. If reader only reads table itself, can they know previous? They can maintain their own last-read hash. That's not "写入者配合" but not "只读表本身"? It uses table + reader's local state. The prompt says "它必须能在没有写入者配合的情况下被读者使用（读者只能读表本身）". Hmm "读者只能读表本身" might preclude local snapshot? But reader can compute current hash from table. To know no append, need compare to what? Maybe if table has version fingerprint per row. Let's read Chinese: "它必须能在没有写入者配合的情况下被读者使用（读者只能读表本身）。" Means the detector should not require writer to mark "I appended"; reader has access only to the table. It may have previous reads? "只能读表本身" likely means no external logs. It could have its own previous observation? It says "读者只能读表本身" maybe no. But "没有写入者配合" means writer doesn't add special metadata. If reader can keep previous snapshot, that's not writer cooperation. But "只能读表本身" excludes previous snapshot? It says "读者只能读表本身" = reader can only read the table itself. But a reader at time t can read current table; without previous, impossible. We should call out that this part is impossible unless "表本身" includes history/version metadata. If it doesn't, no detector can satisfy. Then propose minimal: either reader caches last hash (no writer cooperation but not only table) or table includes previous hash/version (writer/tool cooperation). The question likely expects us to identify impossibility and propose hash+prefix with snapshot. Need be explicit.

Maybe we can frame: "严格按‘只读当前表、无任何旧状态、无写入侧元数据’解释，③无解。反例：任意当前单元格 S 都可与一个只追加过 S 的世界一致，也可与一个从未追加、原本就是 S 的世界一致；无法判‘没发生’。因此可行的替代判据必须增加一个锚点。锚点有两种合法来源：读者上次读取的哈希/快照；或工具写入时嵌入的 prev_hash/版本。二者都不是写入者手工配合，前者是读者自持，后者是工具自动。若你禁止两者，就不存在满足三个硬要求的检测器。" This is strong and falsifiable.

Then describe the detector:
- 对每个单元格维护 `H_t = SHA256(规范化行ID || 原始单元格字节)`? Maybe include row ID and cell name to prevent swap.
- 比较 `H_t` vs `H_{t-1}`.
  - 相同 ⇒ 未发生追加/编辑（在哈希碰撞假设下）。
  - 不同 ⇒ 有变化。
- 若 `raw_new` 严格等于 `raw_old + " " + X` 或 `raw_old + "<br>" + X` 或 `raw_old + " <br> " + X`（X非空，按工具已知规则允许的变换），则为追加大于0条；X 可再按 `<br>` 分成新段。若 `raw_old` 不是 `raw_new` 前缀，则为非追加编辑（替换/删除/插入/重排/并发覆盖）。
- If `raw_new` equals raw_old plus only whitespace? Depending. Need treat empty append? Tool may append empty? If no content, no change. If appends space only, hash changes but semantic empty; classify as whitespace-only append.
- To prove "没发生追加" between two reads: H unchanged. To prove "发生追加": H changed and prefix relation holds with non-empty suffix. To prove non-append: H changed and prefix relation fails.
- To detect within a single read with no previous state: impossible. If table has per-row version+prev_hash chain, reader can verify: each append segment/frame includes `prev_hash` equal to hash of previous content. Then current content and embedded chain allow checking; if chain broken => non-append edit. If chain intact and length increases per frames => appends. If no frame => legacy ambiguous. But if writer manually edits content inside an old frame, hash mismatch detected. This requires tool writes metadata. It can be automatic, not human.

Need consider "段数" detector: It detects only delimiter count. It fails for append without delimiter. It also fails for append with delimiter? It would detect count change. But non-append edits can also change count. It cannot distinguish. It cannot detect "no append" if count same but text changed? Actually if text appended without delimiter, count same. If someone replaces text with same delimiter count, detector says no append? It looks at count only. So bad.

③ alternative判据 should also handle "追加以外的编辑" e.g., someone deletes a character within segment, changes a timestamp, reorders segments, replaces delimiter with space. Hash+prefix catches all content changes; prefix relation classifies append vs not. But if someone appends and also edits old content in same interval, new is not prefix of old, so classify non-append; good. If someone truncates then appends exactly to match old+something? Could evade if adversary can choose new content that has old as prefix but actually performed non-append edits? If append-only policy, but if malicious, any non-append edit that results in old+text is indistinguishable from a legitimate append. That's inherent. Need mention risk: detector detects state changes and prefix-compatible appends, not author intent. It cannot detect "delete then append to recreate old+new" if final state equals a valid append. But table只增不改 and version fingerprint maybe. If adversary can rewrite entire row and update version? With hash chain, cannot without recomputing prev_hash; if tool signs? Need not.

Need answer ② in detail:
If choose (a), historical粘连 after change: It will not "新旧混排" in the sense of new writes being glued; but segmentation granularity becomes mixed. Consequences:
- For rows with legacy粘连, after first new append with separator, the last segment becomes new append; so "读末段=当前真相" becomes correct for future latest. But all earlier segments remain unreliable; segment count no longer equals record count; segment i may contain multiple records. So any analytic reading all segments will produce mixed granularity: old segments can be multi-record, new segments single-record. This can make "读末段" better for current truth, but "读第 n 段" or "record count" worse/misleading.
- If a row has no new append after migration, nothing changes; last segment still ambiguous.
- If tool auto-adds separator and user's text also starts with delimiter, need dedupe; if not, empty segments and segment count inflation. Risk.

Handling存量:
- 一次性补分隔符: Only if there is an independent, verifiable source of truth for original append events (e.g., audit log, timestamps/signatures per record, external version history). Without that, split points are not uniquely recoverable: `"A B"` could be one append `"A B"` or two appends `"A"` and `"B"`. Inserting `<br>` is both修改历史 (violates只增不改) and may create false history. So generally **不可做**. Risk if done: irreversible falsification, breaks audit, can create false current truth.
- 留原样并按长度切: Length切 only if every fragment has fixed known length or length prefix. Current facts say no such metadata. So length切 cannot be证伪; it will silently mis-split. If there is a known固定尾部签名/长度指纹 per record, then read-side can parse; otherwise not.
- Recommended存量处理: 
   1. Don't edit historical cell. Mark migration boundary (e.g., in a separate read-model or appended note? But appending note changes cell; maybe add a new record? Need be careful). The table只增不改; adding a new row/column? "只增不改" maybe rows can be added. Could add a "已知边界" row? But status cell? Hmm.
   2. Treat pre-migration status cell as opaque/legacy: do not claim atomic segments; for current truth, use only post-migration delimited suffix. If you must parse old, require external audit log; if absent, mark `legacy_ambiguous`.
   3. For rows where external log allows unambiguous reconstruction, create a separate derived read model (not modify source) with confidence; never backfill source.
   4. If you must change source, do append-only correction: append a machine-readable correction record/frame with parsed history? But that also relies on tool and delimiter. But "补分隔符" directly is not append-only. Maybe append a correction note in a separate audit row. But not asked.

Need mention "补分隔符会改动历史内容": Yes, violates append-only and destroys ability to audit original粘连. Also if future reader sees `<br>` inserted, they may think it was original separator; you lose the fact that boundary was inferred. If you do, need mark as inferred, e.g., `<br data-inferred="...">`, but table schema maybe.

① Decide. Let's formulate:
- 判据:
  1. 未来写入的边界是否可由唯一写入口无歧义地规范化？ Yes (a) feasible.
  2. 现有读取侧是否能从当前数据无歧义恢复边界？ No, because missing delimiters are not self-describing.
  3. 是否存在可靠外部审计？ Unknown/only one confirmed. If yes, can repair derived; if no, legacy must remain ambiguous.
  4. 是否允许修改历史？ No (只增不改).
- 结论: 选 (c) 两侧都修，但性质不同：写入侧修**未来**，读取侧修**语义和兼容**。单选项 (a) 不足 because readers still misread存量; (b) 不足 because no signatures/hashes for arbitrary old text; (d) unacceptable if current truth used for decisions because future粘连 continues and detector broken. If只能动一个，优先 (a) + 将读取侧强制拒绝/标记 legacy? Hmm "两侧都修" is safest.
- Risk: (a) alone: legacy混排; readers may still count segments. (b) alone: false splits if no signatures; silent errors. (c): complexity, migration boundary, dual parser. (d): known boundary but continues to corrupt future and undermines current truth; only acceptable if table is archival-only and no decisions depend on last segment.

Need maybe answer ④ third path:
Third path beyond options: **把状态格从“自由文本+分隔符”升级为“带帧的追加日志”**，由工具在每次追加时写入一个不可与正文混淆的帧头/帧尾，例如 `<<APPEND id=... ts=... len=... prev=sha256(...)>>正文<<END>>` 或长度前缀。读取器按帧解析；如果缺帧/哈希不符则判非法编辑；段数不再被需要。 This is a third path because not just auto separator (a), not just reader infer (b), not both same (c), not no fix (d). It combines writer tool and reader but changes data format. Under唯一写入口, this is feasible: tool always writes frames. Legacy remains legacy; frames start after migration. Detection: frame header includes prev_hash/len; reader can verify no writer cooperation beyond tool. This also directly satisfies ③ if frames include prev hash chain. But if no writer cooperation? Tool is writer; it's automatic. If "no writer配合" means no human, okay. If no tool change, impossible.
- Another third path: **分离“当前真相”与“历史日志”**：状态格只保留当前摘要，所有追加写入一个 append-only 行表/审计表，每行一个追加事件（时间、行ID、片段、前哈希、后哈希）。 Then current status derived. But table只增不改? Maybe adding rows allowed. This avoids cell concatenation ambiguity. Under唯一写入口, tool writes new row. Reader reads audit table. This is distinct. However user's table has status cell; maybe not. But it's a third path. Need not repeat options. We can mention both: "帧化日志" and "旁路审计表". The question asks "有没有我没想到的第三条路（不要重复上面4个选项）？以及：在唯一写入口约束下，这属于该修工具还是该修纪律——判据是什么？" We can propose third path: **旁路 append-only 审计表/事件日志**，状态格降为派生视图。 Tool writes each append as new row: record_id, fragment, timestamp, prev_hash, new_hash. Reader reconstructs. This solves all: no missing delimiter inside cell, detection via event rows and hash chain, no historical ambiguity (only future; historical events absent). It doesn't modify source history. It may require schema change but not manual editing. Is this "third path" beyond (a)(b)(c)(d)? Yes, because not just fixing separator/read side; it changes the write model. Under唯一写入口, tool can enforce. Need maybe include "若不能新增表/列，则帧化同一格" as alternative.
- Judgment: If the official tool is truly the only legal writer and can be changed, this is修工具 (and schema/contract), not修纪律. 判据:
   1. **可机械判定/规范化**：工具能否在不知道业务语义的情况下保证边界？能（总是插入分隔符/帧/事件）。所以不应靠纪律。
   2. **人类记忆是否在错误路径上**：当前错误正是“忘记分隔符”；如果正确行为需要每次人工记得，且并发多会话，纪律不可靠且不可审计。所以修工具。
   3. **可否由读者无配合检测**：工具产生的帧/hash可让读者验证；纪律不能。
   4. **不可判定部分才归纪律**：例如“新文本本身是否包含不应作为分隔符的 `<br>`”或“两条记录是否应该合并”。工具无法知道时，需要格式禁用/转义或人工语义审核。但边界插入可自动，归工具。
- Risk: 工具修改需要发布/版本兼容; legacy frames absent; if tool has bugs, all writes affected. But can be tested.

Need ensure "每一条都要能证伪" means for each claim, give falsification condition. We can write in each section: "判据（可证伪）: ... 若观察不到 X，则此结论为假." Maybe not every sentence, but at least each option and decision.

Let's structure answer:
- 开头：先给总判断：选 (c) 两侧都修；未来靠工具强制边界，读取侧必须放弃“段=记录/末段=真相”的强假设；历史不能无歧义补。检测器必须是锚点+前缀/哈希链。若严格只能读当前表且无锚点，③无解。唯一写入口下，首选修工具（及数据格式），纪律只在语义不可判时用。
- Then sections ①-④.

Need maybe use a table for ① options with 判据, 理由, 风险, 结论. Let's draft.

①
Option (a):
- 判据: 工具能否在每次 append 时保证 old 与 new 之间恰好一个合法分隔符，且对已带分隔符去重；并且不修改旧内容。若能，则 a 对“未来”成立。
- 理由: 边界由唯一写入口生成，消除忘记分隔符；并发下仍原子。
- 风险: 旧粘连未修复；读取侧若仍把段当记录，会新旧粒度混排；如果去重逻辑错，会重复 `<br>` 或吞掉用户文本；如果文本本身允许 `<br>`，分隔符语义仍混淆。
- 证伪: 若改后仍能通过官方工具产生两个不同时间追加在无新 `<br>` 边界的情况下粘于同一段，则 a 失败；若工具无法区分用户自带 `<br>` 是边界还是正文，也失败。

Option (b):
- 判据: 每段是否存在固定尾部签名/长度指纹/内容哈希等自描述边界，且这些标记在历史数据中可靠存在。若有，可读侧切；若无，不可。
- 理由: 对已存在的数据无需改历史。
- 风险: 对任意 "A B" 无法唯一切；正则/长度切会静默误切；无法检测“没发生” without anchor；签名可能出现在正文中造成假边界。
- 证伪: 找一条历史粘连段，若无外部日志且无法唯一确定切点，则 b 作为通用方案失败。若某行有可靠签名，则 b 对该行成立。

Option (c):
- 判据: 同时满足：未来写入被工具规范化；读取侧把无标记历史标为 legacy/不解析；有迁移边界。若仅改读取侧或仅改工具，则不满足。
- 理由: 未来可控，过去不可恢复；必须分而治之。
- 风险: 双解析逻辑复杂；迁移边界遗漏；legacy 误当新数据；工具升级与并发版本冲突。
- 证伪: 若改后仍出现新写入边界缺失，或读取器仍对 legacy 段作原子断言，则 c 未实现。

Option (d):
- 判据: 只有在该表是纯归档、不用于当前真相、所有读者都接受段不可原子、且未来粘连代价可接受时成立。
- 理由: 避免改工具/读取侧。
- 风险: 当前真相继续被污染；检测器继续失效；历史粘连规模未知导致不可控。
- 证伪: 若任何决策依赖“最后一段=当前真相”，d 失败。

Conclusion: c.

②
- 如果选 a:
  - 新旧混排: 会，但具体是“粒度混排”，不是新追加互相粘连。举例: old "A B" -> after C with sep "A B<br>C". Last segment C correct; segment 1 still multi. So "读末段" for latest improves, "读全部/段数" remains wrong.
  - 存量处理:
     * 一次性补分隔符: 默认不可。判据: 有独立审计事件可证明每个切点；且允许修改历史/可标记 inferred。否则不要。风险: 伪造历史、违反只增不改、破坏审计。
     * 留原样并按长度切: 仅当每段有固定长度/长度前缀/可靠签名。判据: 对任意粘连段能给出唯一且可验证切分，且切分结果不依赖猜测。否则不可。风险: 静默错误。
     * 推荐: 源表不改；设置迁移时间/版本；读取器对迁移前状态格标 `legacy_ambiguous`，不生成原子段，不用于末段真相；当前真相只取迁移后带分隔符/帧的末段；若必须回溯，建旁路审计/人工核对，结果放派生表。
- Mention补分隔符改动历史: yes, and if you do, need append-only correction rather than in-place; but direct补违反约束.

③
- State impossibility: Under strict "reader only current table, no anchor, no writer metadata", no detector can satisfy. Proof: For any current cell S, two worlds: (i) never appended, originally S; (ii) originally S_minus_suffix, tool appended suffix. Same current table. Cannot decide "没发生" vs "发生". Need anchor.
- Minimal viable detector with anchor:
  - 读者维护每个单元格上次原始内容/哈希 (or table has per-row version hash).
  - 计算 `H(raw_cell, row_id, cell_name)`.
  - Compare:
     1. H same => no edit/append. (证伪: 若内容变但hash同 impossible except collision)
     2. H changed and `raw_new` under one of known append transforms equals `raw_old + sep? + suffix` with non-empty suffix => append occurred; suffix length/frames = new records.
     3. H changed and old not prefix => non-append edit (replace/delete/reorder/concurrent overwrite) or append+edit mixed; flag.
  - For "two directions": unchanged hash判没发生；changed+prefix判发生追加；changed+非prefix判追加以外编辑.
  - To be robust to whitespace: compare raw bytes; define allowed transforms exactly as tool spec, e.g., old + " " + new (current), old + "<br>" + new (fixed). Do not normalize away whitespace before comparison because that hides edits. But maybe need normalize line endings? Use canonical encoding.
  - If want reader-only without previous snapshot: embed chain. Tool writes frame:
    `<<A|ts|id|len|prev=H(prev_raw)|h=H(text)>>text<<END>>`
    Reader recomputes prev hash from prior frame/legacy anchor. If mismatch => non-append edit. If frame absent in new suffix => boundary missing. If current hash equals last frame hash and no new frames => no append. This uses writer/tool to produce metadata. If no writer cooperation, impossible.
- Need mention "段数" replacement: not count delimiters; use hash+prefix. It can detect append even when段数不变 because raw content changed and old is prefix. It can detect non-append because prefix fails. It can detect no append because hash same.

Risk of detector:
- Hash collision (cryptographic negligible but证伪 by collision).
- Needs trusted previous anchor; if anchor is wrong, false.
- Cannot detect delete-then-append-to-recreate valid prefix. But if final equals valid append, indistinguishable; require signature/hash chain to prevent.
- If tool appends exactly old+something, any non-append edit that yields same final state is indistinguishable. That's inherent.

④
- Third path: event-sourced/append-only audit table or framed log.
  - Option 4a: 旁路审计表：每次追加写新行 `(record_id, append_id, ts, user/session, fragment, prev_cell_hash, new_cell_hash, tool_version)`. 状态格可变为派生缓存或保留但不再解析。 Reader reconstructs by sorting append_id; detects gaps/hash mismatch. This avoids in-cell delimiter ambiguity entirely.
  - Option 4b: 同格帧化：工具把每次追加写成带长度前缀/签名的帧，例如 `<<APPEND id=... len=... prev=...>>...<<END>>`. Reader parse frames. Missing separator impossible; non-append edits cause hash/len mismatch. Legacy remains legacy.
  - This is not (a)-(d) because it changes data model to self-describing events, not just adding `<br>`.
- Under唯一写入口: 该修工具，不是纪律。判据:
  1. 可由工具机械保证：边界插入、帧/审计行写入、哈希链更新。能 => 工具责任。
  2. 失败模式是否依赖人记得：当前是“忘记分隔符”；多会话并发，人类记忆不可审计。依赖 => 纪律必然脆弱。
  3. 读者能否无写入者手工配合验证：工具自动产生的帧/审计行/哈希链可以；纪律不行。
  4. 语义不可判部分：例如新文本内部 `<br>` 是否代表子片段、两条记录是否应合并。工具无法知道时才需纪律/协议/转义规则。
- Risk: 工具版本兼容、迁移期旧数据无帧；若工具本身有权限被绕过，唯一写入口假设失效。 证伪: 若官方工具无法修改/发布，或存在合法旁路写入，那么修工具不可行，只能修纪律/读取侧。 If tool can be changed and is sole writer, tool.

Need be careful with "只增不改" and "补分隔符" contradiction. We should explicitly say: 一次性补 `<br>` 是修改历史格，违反“只增不改”和唯一写入口（除非工具也提供迁移且被允许改历史，但那就不是只增不改了）。 So default not allowed. If they decide to allow migration, it's a schema migration, not append. Need mark.

Need maybe discuss "格数不变守卫" invisible. The new detector with raw hash would see change even if internal delimiter missing. "格数" guard counts another delimiter maybe row/column? Not relevant.

Need maybe mention "版本指纹核对防止整文件覆盖" is not enough: whole-file version fingerprint detects overwrite but not in-cell missing delimiter? If tool appends, version changes. But if concurrent writes, version fingerprint ensures no lost update. It doesn't classify append. For detection, per-cell hash/prefix is needed.

Potential nuance: The tool appends new text with one space at cell end, no auto delimiter. If user includes `<br>` at beginning, then new cell is old + " " + "<br>新". That creates segment? old + " <br>新" has delimiter with spaces. Segment count increases? Maybe. If user includes `<br>` at end of previous? Not relevant. Tool should auto补分隔符 "若文本已自带则不重复补". Need specify exact normalization: If new_text starts with optional whitespace then `<br>`, tool should trim? This could alter user text. Better: define canonical append transform: `cell := cell + "<br>" + new_text` regardless; if new_text starts with `<br>`, you get double `<br>` (empty segment). To avoid, tool can check if `new_text` begins with `<br>` or `" <br>"`; if so, append `" " + new_text`? Hmm. Need not dive too deep but mention risk.

Let's think deeper about ②: "若选 (a)：那批历史遗留的无分隔符粘连段，会不会在改后被新旧混排、反而让「读末段」更乱？" There is a subtle scenario: Suppose old cell has "A B" (actually two records A and B). Reader's convention: last segment = current truth. Before fix, last segment = "A B", reader thinks current truth is "A B" (wrong, should be B). After fix, if new append C, cell "A B<br>C". Last segment = C, correct current. But if reader wants to know "what was current before C", it would look at previous segment "A B", still wrong. So "读末段" for current is not more乱; it becomes more correct after each new append. However, if the old粘连's last record is actually B and then new C, the new separator between B and C is present but the missing separator between A and B remains. The last segment C is clean. So no new混排 in末段. But if old cell ends with a fragment and user appends without delimiter before migration, then after migration auto delimiter, you get "A B<br>C": B and C separated; A/B not. Thus mixed granularity. It might make "段数" increase by 1 for C, but if someone counts segments as records since start, it undercounts by one (A/B missing). It doesn't make last segment worse. But if the tool's auto-separator is added at the boundary before new text, and historical last segment was "A B" where B is current. Then after C, the last segment becomes C. If someone expects last segment to include all since previous delimiter, fine. If someone expects last segment to be "B C" because A/B were same? No, convention says fragments separated by delimiter. Missing delimiter means B and C should be separate. So auto is good.
But what if old historical粘连 includes the current truth as part of a multi-record segment, and then a new append occurs that is not a new record but a continuation of the same record? By convention, any append is new fragment, so separated. If user intended continuation, they should not use append? The tool appends; convention says fragments. So okay.
Could there be "new-old混排" because after adding separator, the reader might interpret old粘连 as a single new segment and the new append as another, but the old粘连 may contain a `<br>` if user had included? No, missing. So mixed granularity. The "read末段" is robust for latest after at least one new append, but for rows with no new append, remains wrong. For rows where the latest record is in the old粘连 and no new append yet, still wrong. After fix, if no new append, unchanged. So not worse; just not fully fixed.

存量处理: Could we "一次性补分隔符" only for the last boundary? If historical cell "A B" and we know B is current from external? We could append `<br>` before B? That's editing. If we don't know, no. Could use length切 if records have known fixed length. But facts say no. So leave原样. Maybe "留原样并按长度切" is worse than leave原样 without cutting because length切 creates false atomicity. Unless length fingerprints exist. So recommend not切; mark ambiguous.

Need maybe include "可证伪" for historical: If you can find external audit log for each append with timestamps and exact text, then one-time补 is possible in a derived model; but direct source edit still violates. If no such log, claim "无法唯一恢复" can be falsified by exhibiting a粘连段 that has self-describing boundaries (e.g., timestamps at fixed positions) allowing unique split. Since they said historical遗留大量, likely no.

③ "替代判据该长什么样" maybe they want a formula. Let's define:
For each cell c, reader stores anchor `A = (row_id, cell_name, raw_old, H_old, version_seen)`. On next read:
- `raw_new` read.
- If `H(raw_new) = H_old`: 未发生追加（也无编辑，除碰撞）。
- Else if `raw_new = raw_old + " " + x` and `x != ""`: 发生至少一次追加（当前工具行为），但 `x` 内的记录数不可由分隔符确定；若 x 含 `<br>` 则按分隔符；若不含，则 x 可能是一条或多条粘连，不能判“几条”。
- Else if `raw_new = raw_old + "<br>" + x` or `raw_new = raw_old + " <br> " + x`: 发生一次规范化追加，x 为新增段（若 x 内再有 `<br>`，则多段）。
- Else: 发生追加以外编辑（或追加与编辑混合），因为旧内容不是新内容前缀。
This uses raw prefix. It can detect append even when segment count unchanged: old "A B", new "A B C" -> raw_new = raw_old + " " + "C", H changed, prefix holds. Segment count unchanged but detected. It can detect non-append: old "A B", new "A C" -> not prefix. It can detect no append: H same.
- For concurrent writes, if two appends happen between reads: old -> old + " " + x + " " + y (if both forgot) or with separators. Prefix still holds; detector sees append occurred but maybe count if separators. If one append with separator and one without, mixed. If concurrent version prevents lost update, final is serialized by tool. Detector can parse known transforms if tool logs all. If no delimiter between two appends within same interval, cannot know there were two. Hash+prefix only says at least one append; cannot count missing-boundary appends. This is important: It satisfies "发生了追加" vs "没发生", but not "几次". The requirement only says判「发生了追加」/「没发生」, not count. Good.
- To judge追加以外的编辑: If any edit is also a prefix extension? Example replace last char then append to make old+new? If final equals old+some suffix, it is indistinguishable from append. But if table只增不改 and adversary not malicious, okay. With hash chain/signature, can detect.
- Need "没有写入者配合": As above, if reader has previous hash, no writer cooperation. But if reader only current table, impossible. We can phrase: "这个判据的最小锚点是读者上次的 H/raw。若你连这个都不允许，则无解；表本身必须带 prev_hash/version 链，否则无法判没发生。"

Maybe we can also propose a "per-row version fingerprint" as the anchor if reader can't keep state: The table already has version fingerprint? If it's whole-file, reader can compare version to previous? Still needs previous. If version is stored per row and updated by tool, reader can see version number. But without previous version, can't know changed? Actually if row has `version` column, reader can read it now but doesn't know if it changed. Unless version is compared to a known expected from elsewhere. So still need anchor. If table has append-only history rows, reader can read all events. So the anchor must be in table or reader.

Need maybe mention "段数检测器坏" because:
- It only uses delimiter count, not raw content; missing delimiter append changes raw content but not count.
- It cannot distinguish "append with delimiter" from "replace text and add same delimiter".
- It cannot detect deletion of a segment if delimiter count preserved? Actually deletion can reduce count; but replacing segment content with same count not detected.
- It cannot prove no append if count same but content changed.

Need maybe discuss "格数不变守卫" not relevant but can mention it counts rows/columns? It can't see internal delimiter.

Need maybe answer "该修工具还是该修纪律" with判据:
- 修工具 if:
  * 正确行为可由工具机械执行，不需要业务语义。
  * 错误模式是“漏写边界”，而工具已经知道每次 append 的边界（old vs new）。
  * 多人与并发，纪律无法审计，工具可原子更新。
- 修纪律 if:
  * 工具无法知道语义：比如新文本中的 `<br>` 是分隔符还是内容；两条追加是否应合并；历史粘连的真实切点。
  * 但即使修纪律，也应把纪律编码为工具校验/拒绝（例如禁止文本包含裸 `<br>`，必须转义），否则不可证伪。
So under唯一写入口: 边界缺失属于修工具；内容语义属于修纪律/协议。

Need maybe include "风险" for修工具: 如果工具更新后自动加分隔符，但历史粘连未标记，误把旧段当新段? If readers parse all segments as records, yes. Need introduce migration marker. How to mark without editing history? Could use version/date in a separate column or row; if table only status cell, maybe append a sentinel frame at migration? But appending to every row would create extra segment "MIGRATION" that readers must ignore. That's modifying via allowed append. Could be okay? But it adds noise. Better external config: migration timestamp/tool version in filename/version fingerprint. Reader knows。

Need maybe mention "补分隔符会改动历史内容" risk: It can also break "只增不改" audit and version fingerprints; if version fingerprint is cryptographic, editing old cell invalidates whole-file fingerprint. If you do migration, need version bump and audit.

Need maybe use examples:
- old `A B` (unknown if one record "A B" or two records A, B).
- After a auto: `A B<br>C`. Last segment C; segment1 still ambiguous.
- Detector: old raw `A B`, new raw `A B C`. Hash changes, old is prefix, so append detected despite段数 1→1. Non-append: new `A C` not prefix. No append: hash same.
- Hash chain: `A B` legacy; frame for C: `<<APPEND id=1 ts=... prev=H(A B)>>C<<END>>`. If someone changes A to X, prev hash mismatch.

Need decide final format. Desired oververbosity 5, but user asks detailed. We can be moderately detailed, maybe 2000-3000 Chinese words? Need not excessively long. But must cover all. Oververbosity 5. Let's aim comprehensive but concise.

Let's draft in Chinese.

Potential final structure:

```
总判断
- ① 选 (c) 两侧都修；未来边界由工具强制，读取侧把“段=记录/末段=真相”降级。
- ② 若只 a，历史粒度混排，不能直接补；默认留原样标 legacy。
- ③ 段数判据报废；替代最小判据是“锚点哈希 + 前缀变换”。严格只读当前表无锚点则无解。
- ④ 第三路：事件化/帧化日志；唯一写入口下优先修工具，纪律只在语义不可判时。
```

Then sections.

① 表格:
```
(a) 判据... 理由... 风险... 结论...
```
Maybe combine.

Let's write ① in prose with bullets.

Need be careful: "每一条都要能证伪" We can add "证伪条件" to each option.

Let's formulate ①:

选 (c) 两侧都修。但若问题是“根因在哪侧”，根因在未来写入侧：工具是唯一写入口且知道 old/new 边界，却把边界交给调用者记忆。读取侧必须修是因为历史存量不可靠。单靠 (a) 不能修历史；单靠 (b) 在没有签名/长度/哈希的历史上不可判定；单靠 (d) 只在归档、不依赖当前真相时成立。

For options:
- (a) 判据：改后，任何通过官方工具写入的新文本，在 old 与 new 之间可被机械验证为恰好有合法边界；且不会重复补。证伪：仍可产生无边界粘连。风险：旧粘连仍在；用户自带 `<br>` 去重歧义；读取侧若仍按段数解析会混排。
- (b) 判据：每个追加片段有自描述尾部/头部签名、长度或哈希，且历史数据中也存在。证伪：任一无外部日志的 `A B` 粘连段无法唯一切分。风险：静默误切；签名误命中；无法判“没发生” unless anchor.
- (c) 判据：a+b+迁移边界。证伪：新写入仍缺边界，或 legacy 被当原子段。风险：复杂度。
- (d) 判据：表只用于归档，任何决策不依赖末段/记录数。证伪：有任一读者按末段=真相使用则失败。风险：当前真相继续污染。

② in detail.

③ in detail.

④ in detail.

Need maybe mention "版本指纹核对防止整文件覆盖" in ③: Whole-file fingerprint can tell file changed but not classify in-cell append. Need per-cell content hash. If version fingerprint is cryptographic and reader has previous version, it can detect change; then prefix relation classifies. If only file hash, missing delimiter append changes file hash, so you know file changed; but not which cell or append vs other edit unless compare cell. So per-cell.

Let's also mention "两个方向" in detector:
- 判发生追加: `H_new != H_old` AND `raw_new` is `raw_old + S + x` for known append transform S, x非空.
- 判没发生: `H_new == H_old` (and no version change). This is exact under hash assumption.
- 判非追加: `H_new != H_old` AND prefix fails.
This satisfies.

Need maybe mention "追加以外的编辑" includes concurrent overwrite. If version fingerprint prevents lost update, still someone could in-cell edit via allowed tool? Tool only appends, so other edits illegal. But detector can catch if final state not prefix.

Need maybe mention "段数" cannot be fixed; remove it. Use raw cell hash.

Need maybe mention "可证伪" for detector: If you find two different raw_new states with same hash, hash broken. If you find an append that is not old+known transform, tool behavior changed. If you find non-append edit that still yields old+some suffix, then it is indistinguishable from append; require signature/hash chain to distinguish. This is honest.

Need maybe discuss "没有写入者配合": 
- If reader can keep previous `H_old`, no writer cooperation needed. But if "只能读表本身" literally means no previous state, then impossible. We can write:
```
严格版“只读当前表、无旧锚点”下，③无解。反例：当前格为 "A B"。世界1：从未追加，原本就是 "A B"；世界2：原本 "A"，工具追加 " B"（无分隔符）。两张表完全相同。因此无法判“没发生”还是“发生”。所以替代判据必须包含锚点；锚点要么在表内（prev_hash/version/事件行），要么在读者侧（上次快照）。没有锚点就不是检测器，只是猜测。
```
This is a key point.

Need maybe mention "表内 prev_hash/version" is writer/tool cooperation. If requirement says no writer配合, then only reader-side anchor. But reader only reads table? Contradiction. We can say "没有写入者配合" 可以理解为不需要写入者手工标记；工具自动写帧不算手工配合。 If strictly no tool change either, impossible.

④ third path:
- Event-sourced audit table. Let's describe:
```
每次追加不是把文本拼进状态格，而是由工具向 append-only 事件表写一行：
record_id, append_id, ts, actor, fragment, prev_cell_hash, new_cell_hash, frame_hash
状态格变成派生缓存/可丢弃。
```
Reader reads events sorted by append_id; reconstructs cell. Detection:
- If event sequence hash chain matches, no非法编辑.
- If missing event or hash mismatch, detected.
- Append occurred iff new event row exists; not occurred iff no new event beyond last seen append_id.
- Non-append edit of cached status cell detected by recomputing hash.
This satisfies all requirements, no in-cell delimiter reliance. Legacy old events absent; mark legacy.
- Alternatively if cannot add table, frame in same cell:
```
<<APPEND id=... len=... prev=...>>正文<<END>>
```
Tool writes frames. Reader parses. This is not just auto `<br>`; it's self-describing framing.
Risk: schema/tool migration; legacy no frames; frame text must escape `<<END>>`.

Then "唯一写入口约束下，该修工具还是纪律":
- 修工具 if error is mechanical and tool knows boundary. Here yes.
- 修纪律 if tool cannot know semantic (e.g., whether `<br>` in new text is delimiter). Even then, encode as tool validation/escaping if possible.
- 判据: 
   1. 错误是否由“人忘记做机械动作”导致？是 -> 工具。
   2. 正确动作是否可由唯一写入口在原子操作中完成？是 -> 工具。
   3. 是否可被读者无手工配合验证？工具产生帧/哈希 -> 是。
   4. 若工具无法判定语义，则需要纪律/协议，但必须可证伪（如禁止裸 `<br>`，工具拒绝）。
Conclusion: 这里属于修工具；纪律只负责不可机械化的语义，且应尽量转成工具校验。

Need maybe mention "risk of修工具": if tool change not possible due to official/procurement, then options b/d; but under given constraint, if唯一写入口 can be changed, tool.

Let's think if there is any hidden trick: The tool appends with a space, not auto separator. "追加只能通过官方 CLI，手工编辑禁止，工具唯一合法写入口." So if we choose修工具, we need permission to modify official tool. If not, then maybe修纪律: users must include `<br>` manually. But the question asks "在唯一写入口约束下，这属于该修工具还是该修纪律——判据是什么？" They might expect: Since tool is唯一合法写入口, the invariant should be enforced at that boundary; relying on使用者记得 is纪律, but唯一写入口 means you can enforce mechanically. So修工具. But if tool cannot be changed, then discipline is only option. But the判据: if the rule can be enforced by the unique writer without semantic loss, fix tool; if not, fix discipline. Here the rule "ensure separator between old and new" can be enforced by tool because it knows old/new. The rule "do not include `<br>` in fragment" maybe discipline/escaping. So answer.

Need maybe mention "只增不改" and tool auto補 delimiter: If tool adds `<br>` automatically, does that violate "只增不改"? It only appends to status cell; adding separator is part of append. It doesn't modify old content. Good. If it checks if text already has delimiter, it may need inspect new text, not old. Fine.

Need maybe discuss "若文本已自带则不重复补" risk: If new text starts with `<br>`, then appending old + " " + "<br>text" yields old + " <br>text"; there is a delimiter but with leading space. Segment split by `<br>` gives first segment old + " " (trailing space) and second "text". That may be acceptable. If tool instead appends old + "<br>" + "<br>text", double delimiter creates empty segment. So dedupe rule should canonicalize: if new text after optional whitespace starts with `<br>`, append `" " + new_text` to preserve? Hmm. We can just note risk.

Need maybe mention "格数守卫" in ③: It counts another delimiter, maybe columns? It can't see internal `<br>`. The new detector should not be a "格数" or "段数" counter; it should be content-based.

Let's now plan final text.

Potential final:

```
结论先行：
① 选(c)，但根因在未来写入侧；历史侧不能靠补分隔符修。
② 只做(a)会让新旧粒度混排；存量默认不改、标 legacy；只有外部审计可证明切点才可派生切分。
③ 段数报废。替代：读者保存旧内容哈希/快照，或表内 prev_hash 链；用 H + 前缀变换判。严格只读当前表且无锚点：无解。
④ 第三路：把状态格改成自描述事件/帧日志（旁路审计表或长度前缀帧）。唯一写入口下该修工具；纪律只处理语义不可判且应转为工具校验。
```

Then sections.

Let's craft detailed content.

Section ①:
Use bullets with "判据/理由/风险/证伪". Maybe a compact table.

Markdown table might be clear. But Chinese text with long cells may be unwieldy. Bullets better.

① options:

```
(a) 判据：改后官方工具写出的每次追加，old 与 new 之间可由工具保证恰好一个合法边界；重复运行/已有分隔符不会产生空段。证伪：仍存在一次合法追加使段数不变且无新边界。理由：工具知道 old/new 边界，是唯一写入口。风险：只治未来；历史粘连仍在；若读取侧仍把段当记录，新旧粒度混排。
(b) 判据：每段有固定尾部签名/长度/哈希，且历史中可靠存在；否则不可。证伪：给一条无外部日志的 "A B"，若无法唯一确定是 "A"+"B" 还是一个 "A B"，则通用 b 失败。理由：不改历史。风险：静默误切；无锚点不能判没发生。
(c) 判据：同时有写入侧强制边界、读取侧 legacy 标记/迁移边界、检测器换为哈希+前缀/帧。证伪：新写入仍可粘连，或 legacy 仍被当原子。理由：过去不可恢复，未来可控。风险：双解析复杂。
(d) 判据：表仅供归档，所有读者不依赖末段/记录数/追加检测。证伪：任一决策依赖末段即失败。理由：不改。风险：当前真相继续污染。
结论：c。
```

②:
```
会“粒度混排”。例：历史 "A B"（实际 A、B 两次）追加 C 后变 "A B<br>C"。末段 C 正确；第一段仍是 A+B。对“读末段=最新”是改善，对“段=记录/总数/历史回放”仍错。
存量：
- 一次性补 <br>：默认不可。判据：有独立审计日志能证明每个切点，且允许迁移改历史。证伪：找不到证明。风险：伪造历史、违反只增不改、破坏版本指纹。
- 留原样按长度切：只在每段有固定长度/长度前缀/可靠签名时可行。判据：切分唯一且可验证。证伪：长度不定或正文含空格。风险：静默错误。
- 推荐：源表不改；设迁移时间/tool_version；迁移前状态格标 legacy_ambiguous，不解析为原子段，不用于当前真相；当前真相只取迁移后带分隔符/帧的末段；需回溯则用外部日志建派生表。
```

③:
```
段数坏因：只看 `<br>` 数，不看原始内容；漏无分隔符追加；不能分类非追加编辑。
替代最小判据：
锚点 + 内容哈希 + 追加变换前缀。
读者保存上次 raw_old/H_old（或表内 prev_hash/version）。
每次读 raw_new：
1 H_new=H_old => 没发生追加/编辑（除碰撞）。
2 H_new≠H_old 且 raw_new = raw_old + T + x，x非空，T 是工具已知追加变换（当前 T=" "，修后 T="<br>" 或 " <br> "）=> 发生追加。x 内按新工具分隔符再分；无分隔符时只能判“至少一次”，不能判次数。
3 H_new≠H_old 且 raw_old 不是 raw_new 前缀 => 追加以外编辑（替换/删除/重排/覆盖/混合）。
这满足：段数不变也能检测追加；hash 不变判没发生；非前缀判非追加。
严格“只读当前表、无旧锚点、无表内 prev_hash”无解：当前 "A B" 无法区分从未追加 vs A 后追加 " B"。
如要读者无本地快照，表/工具必须写 prev_hash 链或事件帧。
风险：需可信锚点；哈希碰撞；若非追加编辑伪造出合法 old+suffix，最终态与追加不可区分，需签名/链。
```

④:
```
第三路：事件化/帧化。
- 旁路审计表：每次追加写新行 record_id, append_id, ts, actor, fragment, prev_cell_hash, new_cell_hash, tool_version。状态格降为派生缓存。读者按 append_id 重建；append 发生=有新事件；没发生=无新事件；非追加编辑=缓存哈希不符/链断。
- 或同格帧：工具写 <<APPEND id len prev>>...<<END>>。按帧解析。
这不是(a)-(d)：不是简单补分隔符或读侧猜，而是把边界和变更证据变成自描述数据。
唯一写入口下：该修工具。判据：错误是“漏写机械边界”；工具知道 old/new，能在原子写中保证；多会话并发下纪律不可审计；读者可无手工配合验证工具写的帧/链。若工具不可改或存在合法旁路，则修工具不可行，只能修纪律/读侧。语义不可判部分（如新文本内 <br> 是否正文）才归纪律，且应转成工具转义/拒绝规则。
```

Need maybe mention "版本指纹核对防止整文件覆盖" in ③ or ④: Whole-file version not enough. Per-cell hash/frame needed. We can add sentence:
"整文件版本指纹只能判文件变过，不能告诉你哪个格追加还是被替换；所以检测器要下沉到行/格。"

Need maybe mention "格数守卫" not relevant. Add:
"格数守卫只数另一种分隔符，所以对它而言内部分隔符缺失是盲区；不要把它当追加检测器。"

Need ensure "每一条都要能证伪": In final, we have "证伪" for options and detector. Maybe enough. Could add to ③ "证伪：找到 H 相同但 raw 不同则哈希假设失败；找到 raw_new=raw_old+T+x 但实际不是追加，则 T 设计有歧义；找到非追加编辑也满足前缀，则需链。" Good.

Need maybe mention "风险" for each option. We have.

Let's refine some points for correctness.

About (b): "按每段的固定尾部签名 / 长度指纹 / 内容哈希切" If each appended fragment has a fixed tail signature, then read side can split. But if missing delimiters, how to know where a segment starts? If each record ends with signature, you can scan for signature and split after. This works if signatures are reliable and not in content. Length fingerprint: if each record has known length, you can parse sequentially. Content hash: if you have hash of each segment, you can find segment boundaries by matching? Actually content hash doesn't help if you don't know boundaries; but if each segment includes its own hash at end, you can verify. So b only if such metadata exists. Current facts: tool just appends text with space, no signature. So b alone cannot fix future unless you change writer to include signatures. But b says "只改读取侧，不依赖分隔符" maybe could use existing content patterns (timestamps). If existing content has timestamps per record, maybe. But historical遗留大量; unknown. We say generally not.

About (a) "若文本已自带则不重复补": The tool appends new text with a space. If new text already starts with `<br>`, then old + " " + "<br>new" produces delimiter preceded by space. The segment count increases. If tool also auto-adds `<br>`, old + "<br>" + "<br>new" double. To avoid duplicate, tool can check if new text begins with optional whitespace + `<br>` and if so, append `" " + new_text` (no extra). But if new text is exactly `<br>`? Then appends separator only, no new content. Should treat as invalid or empty append. Risk. We can just mention de-dup logic must be specified; otherwise empty segments.

About "只增不改": Auto-adding separator modifies old? No, it appends separator+new text. But if it checks old text and removes trailing spaces? Should not. Only append. If tool currently appends a space, changing to append `<br>` plus new text may still append a space after `<br>`? e.g., old + "<br> " + new. That's okay. It doesn't change old. If text already starts with delimiter, to avoid duplicate, might choose not to insert, but then it just appends space+new text. That may not create a new boundary if new text starts with `<br>`? Actually old + " " + "<br>new" has boundary at `<br>`. Good.

About historical "one-time补分隔符": If you insert `<br>` into existing cell, that's modifying old. If you append a correction frame indicating where historical boundaries were, that's append but doesn't change old string; readers can use correction metadata. But if they parse raw string, they still see粘连. Could append `<br>` at end? That doesn't split old. So not fix old. To split old, need edit old or use side metadata. We can mention "若允许派生修正，不要写回源格；在旁路修正表标记切点。"

Need maybe mention "留原样并按长度切": If you don't change source but reader length切, it's a read-side transformation. It may be wrong; if length切 is based on known fixed length per record, it's okay. But if not, it silently misreads. So recommend only if verifiable.

Need maybe mention "concurrent writes": Version fingerprint prevents whole-file overwrite, but if two sessions append to same cell, tool serializes? If not, version fingerprint may cause conflict. Auto separator in tool should be inside same atomic read-modify-write. If two appends, each adds delimiter. Good. If tool currently appends with space, concurrent writes may be serialized. For detector, if two appends between reads, prefix still holds if final is old + " " + x + " " + y. If both forgot delimiter, raw_new = old + " " + x + " " + y. Prefix holds; detector says append occurred but cannot count two. If one has delimiter, can parse. So concurrency doesn't break hash+prefix unless lost update; version fingerprint prevents.

Need maybe mention "段数检测器" two directions:
- It cannot判没发生 if content edited within same segment but count same. E.g., replace "A" with "B" no delimiter count change. So even non-append edits invisible.
- It cannot判发生 if append without delimiter. So both directions fail. Our hash+prefix fixes.

Need maybe mention "格数不变守卫" "only counts another delimiter" so irrelevant.

Now final composition.

Let's write in Chinese, with markdown headings. Ensure not too verbose but complete. Desired oververbosity 5. We'll include equations and examples.

Potential final answer:

```
先给结论...
```

Let's produce final. 
Need ensure no mention "应该改进" without判据. We provide判据.

Let's draft full final:

---

**总判断**:
① (c) 两侧都修；根因在未来写入侧。
② ...
③ ...
④ ...

Then sections.

Let's make each bullet concise but detailed.

Use "可证伪" labels.

Let's now write final answer.
