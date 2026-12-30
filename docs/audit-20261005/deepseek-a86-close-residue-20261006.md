# DeepSeek 咨询（2026-10-06）：收口闸「残余为零」的**口径**该怎么落地

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。
> ⚠ 触发：本仓明规「我自己定的实现形状/口径边界，动手前先问」。
> ⚠ 喂给它的事实**逐条自核过**（303/208 为当场 `grep` 式实数量；见提问内的编号事实）。

## 我的提问（全文）

> 你是资深工程治理/配置管理工程师。请先复述你从我给的事实里读到的约束，再给一个**裁决 + 理由 + 反例**。
> 
> ## 背景
> 
> 一个长期单人自主运行的项目，用**单一 Markdown 台账**记录全部待办与已办。台账是「表格」，每行形如
> 
>     | <编号> | <正文/历史> | <状态格> |
> 
> - 一条目 = 一行。**「已办/未办」由【状态格的第一个字符】决定**（一个 emoji 标记）。
> - 状态格里**累积着历史**（很多行 5000–17000 字符），有些行把历史放在中间的「正文」格、
>   状态格则很短；有些行历史直接堆在状态格里。两种并存，是长期沉积的结果。
> - ⛔ 手工编辑台账被**禁止**；只能通过仓库里的一个命令行工具改（append = 在末格后追加并保留原文；
>   update-cell = **替换**末格）。
> 
> ## 现有的两道「形状」检查（都是本仓自己写的）
> 
> **闸 1（写在改台账的那个工具里）**：当一次修改会**造出**「完成类首标记 + 待办词」的形状时拒收。
> 它的实现是：只取**状态格的开头**（正则锚定在 `^`，形如 `<标记><空白><待办词>`），
> 并且**只拦「新造」**（台账里已存在的同类形状 21 条，明确声明「不碰」）。
> 
> **闸 2（写在另一个「收口准入器」里）**：它是四条的**合取**，全绿才准收口：
>   A0 归属唯一 · A1 证据可复跑（当场跑一个探针命令、退出码 0）·
>   A2 证据绑定（探针输出里必须出现该条目编号）·
>   A3 **残余为零 —— 拟写入的【收口格文本】里不得含待办词**
>   （词表：「待 / 未 / 尚未 / TODO / 下次 / 还需要 / 仍需」）。
> A3 的 docstring 解释动机：「『已收口』与『还需 X』同格 = 假收口」。
> ⚠ A3 的**实现**是：`[w for w in 词表 if w in 收口格全文]` —— **整格朴素子串扫描**。
> ⚠ 该工具的说明里另有一句：「未给收口格文本 ⇒ 只检查前三 clause（仍可判通过）」。
> 
> ## 我实测出来的事实（都在同一份台账上数过）
> 
> 1. 台账里**已经**被标为「已办」的行共 **303** 行。
> 2. 其中**末格含上述待办词的 = 208 行（69%）**。含词的包括 11859 字符与 17678 字符的大格。
>    抽样看，这些词绝大多数**不是**「还没做」，而是**诚实边界陈述**：
>    「本轮未复跑」「我未核」「本笔未查」「该字段是否携带税率信息」标着「合理但未验证」……，
>    以及**引用历史**（引用一段 09-19 的旧结论时写「原话如此」）。
> 3. 本项目**另有一条明文准则**要求产物写出「未核」边界（不许把「判不了」写成结论）。
>    ⇒ 于是「已收口」的格子里**写「未核」是合规甚至被要求的**。
> 4. 最近一次真正用闸 2 收口的那个条目（唯一一例），它的**状态格很短且不含待办词**
>    （历史搬去了中间的「正文」格）。
> 5. 我现在要收的这条目：A0/A1/A2 **全绿**（探针当场跑、退出码 0、输出里含该编号）。
>    它的状态格 5551 字符，内含 **9 处**「未」（全是边界陈述/引用历史）
>    和 **1 处「仍需」**——而那一处恰好是**上一轮留下的真实残留**
>    （原文：「……语义层的最终判定**仍需一次代码级复核**」），**而这一次我做完了它**。
> 6. 台账的编辑工具对**保留原文**有明文要求：处方写「把格首那个『待办』一并改成『已处置』之类
>    （**其余逐字保留**）」。
> 7. 本项目的机制改动**处于冻结期**：除三类事件（人类明确指令 / 可复现阻塞 / 安全·数据一致性·事故）外，
>    机制类提交数应为 0。
> 
> ## 我要你裁的问题
> 
> **A3 应该按哪个口径落地？请选一个，并说明为什么其他选项更差。**
> 
>   (甲) 维持 A3 原样（整格扫描）。⇒ 那么「逐字保留历史」与「收口」**结构性不可兼得**，
>        且本台账 69% 的已办行在它面前是**不合格**的。
>        请说明：既然如此，正确的动作是「把历史从状态格搬走」还是「把这条目判为不收口」？
>   (乙) 把 A3 的**扫描面收到「首标记之后紧邻的那一小段」**（与闸 1 同口径：只问
>        『这一格**开头**是不是在说「做完了，但还有事」』），其余历史不参与。
>   (丙) 把 A3 的**词表换成「残余的**语法形状**」**（例如「仍需/待办/下一步…」这类**指向未来的动词短语**），
>        而**不**收「未核/未复跑/本笔未查」这类**指向过去的证据边界**。
>   (丁) 不动 A3，改用「不提供收口格文本」这条**工具自己声明的**路径（即跳过 A3，靠 A0–A2 判通过），
>        并在台账里**显式写明**「A3 未跑 + 为什么」。
>   (戊) 别的形状（请给出）。
> 
> 请特别回答：
> 
>   i.  「残余为零」这个检查，**它的靶子**到底是「格子里还有没有字面待办词」，还是
>       「这一格**读起来**像不像『做完了但还有事』」？如果靶子是后者（A3 的 docstring 正是这么说的），
>       那「朴素子串扫描」是不是一把**量错对象的尺**？请给出你判断的**依据**。
>   ii. 一个检查在**它自己的总体**上（303 行已办行）有 69% 的假阳性率，这说明了什么？
>       是「检查该改」还是「总体本来就脏」？两者怎么区分？
>   iii. 若选 (乙)/(丙)：这是一次**改检查**的动作。冻结期里，改检查算不算「机制改动」？
>       「我因为被它挡了所以改它」与「它有一处可测的口径错所以修它」，
>       在**授权**上是不是同一件事？请给判据。
>   iv. 若选 (丁)：一个「因为我不给输入，所以它不检查」的路径，
>       与「把这条检查登记进豁免表」——两者在**污染闸的数据**这件事上是不是等价的？
>       还是前者更干净？为什么？
>   v.  请给一条**可复跑**的判据（能跑出红/绿），用来证明「本条的收口不是假收口」；
>       以及一条「**不收口**」时该写进台账的那一句。
> 
> ⛔ 不要给我泛泛的最佳实践清单；我要的是**在这个约束集下的一个选择 + 反例**。

### 结论（`content`）

## 1. 我先复述我读到的约束

- 台账是单一 Markdown 表格；一行一条目；**已办/未办只看状态格第一个字符**。  
- 手工编辑禁止；只能 `append`（保留原文追加）或 `update-cell`（替换末格）。  
- 状态格长期沉积历史，很多格 5000–17000 字符；历史也可能在正文格，两种并存。  
- 闸 1：只拦**新造**的「完成类首标记 + 待办词」，且只看状态格 `^` 开头；已有 21 条同类形状不碰。  
- 闸 2：A0/A1/A2/A3 合取。A3 的 docstring 靶子是「『已收口』与『还需 X』同格 = 假收口」，但实现是**整格朴素子串扫描**词表：待/未/尚未/TODO/下次/还需要/仍需。  
- 闸 2 另有一条路径：**未给收口格文本 ⇒ 只检查前三 clause，仍可判通过**。  
- 已办 303 行；其中末格含待办词的 208 行（69%）。样本里多数是「未核/未复跑/本笔未查/引用历史」，不是「还没做」。  
- 项目另有明文准则：产物必须写「未核」边界，不许把「判不了」写成结论。  
- 最近真正收口的唯一条目：状态格短且不含待办词，历史搬去正文格。  
- 当前条目：A0/A1/A2 全绿；状态格 5551 字符，含 9 处「未」（边界/引用）和 1 处「仍需」，而该「仍需」是上一轮真实残留，本轮已做完。  
- 编辑工具要求逐字保留原文；机制改动处于冻结期，除人类明确指令 / 可复现阻塞 / 安全·数据一致性·事故外，机制提交应为 0。

---

## 2. 裁决

**选（戊）：A3 应改成「扫描当前收口断言段中的未来残余谓词」，即（乙）的扫描面 +（丙）的词表。**

具体口径：

> A3 不看整格字面词，也不只看裸词。  
> 它只看状态格首标记之后、当前收口断言结束之前的这一段；历史区、引用区、证据边界区不参与。  
> 它匹配的是「指向未来、表示仍未处置的义务」的谓词：`仍需 / 还需要 / 待办 / 待做 / 下一步 / 下次 / TODO / 尚未完成 / 需要一次 / 须再 / 还要`。  
> 它不匹配 `未核 / 未复跑 / 本笔未查 / 未验证 / 未确认` 这类**指向过去的证据边界**，也不匹配单字「未」。

理由一句话：  
A3 的靶子是「这一格**当前**读起来像不像『做完了但还有事』」，不是「这一格里有没有出现过某个汉字」。整格子串扫描把历史、引用、边界陈述和当前残余混成一个布尔值，量错了对象。

其他选项为什么更差：

- **（甲）维持整格扫描**：它会让「逐字保留历史」与「收口」结构性不可兼得。当前条目 A0/A1/A2 全绿，却因为历史里保留的「仍需」被判假收口；303 行里 208 行已办行也会被判不合格。若硬按甲走，正确动作不是搬历史，也不是把真做完的条目标成不收口，而是承认 A3 口径错，先登记缺陷/临时 A3 未跑。搬历史违反逐字保留、编辑工具能力和冻结期；判不收口则是把口径错误伪装成工程事实。
- **（乙）只收扫描面，不改词表**：方向对，但不够。它仍可能把当前收口语里的 `未核：本轮未复跑` 判红，而项目明文要求写这种边界。  
  **反例**：`✅ 已处置；未核：本轮未复跑旧探针；原话如此。` 这是合规收口，但乙若沿用 A3 原词表仍会红。
- **（丙）只换词表，不修扫描面**：也不够。整格扫描下，历史里的未来短语仍会假红。  
  **反例**：`✅ 已处置。上一轮：“仍需一次代码级复核”；本轮已复跑，退出 0，输出含 #123。` 这是真收口，但丙整格扫描仍会因历史里的「仍需」红。
- **（丁）不提供收口格文本跳过 A3**：这不是 A3 的正确口径，只是一个临时逃生门。若工具因此输出总体通过，它比豁免表更脏，因为把「A3 未跑」洗成了「通过」。  
  **反例**：拟写入 `✅ 已收口；仍需复核`，只要调用时不传收口格文本，A3 就不跑，A0–A2 仍可能绿。这是假收口可过。

---

## 3. 逐问回答

### i. 「残余为零」的靶子到底是什么？

靶子是后者：**当前收口断言里还有没有未被处置的未来义务**。  
不是「格子里还有没有字面待办词」。

依据：

1. A3 自己的 docstring 就写的是「『已收口』与『还需 X』同格 = 假收口」。  
2. 项目明文要求写出「未核」边界；因此闭合格里出现「未核」不能自动等于假收口。  
3. 实测样本里 208 行含词，多数是「未核/未复跑/本笔未查/引用历史」，不是未办。  
4. 当前条目的「仍需」是上一轮残留，且本轮已复跑完成；它出现在历史语境里，不是当前残余。  
5. 闸 1 本身只看状态格开头的新造形状；A3 整格扫描等于对历史做追溯性惩罚，口径不一致。

所以，**朴素子串扫描是一把量错对象的尺**：它不区分当前/历史、未来义务/过去边界、断言/引用、已消解/未消解。

---

### ii. 69% 假阳性说明什么？

说明至少两者之一：

- 尺子量错对象；或
- 总体本身脏。

怎么区分？看被命中的词是否在**该检查声称要管的语义**下应当出现。

这里的事实组合已经给出答案：

- 项目要求闭合格写「未核」边界；
- 样本多数不是「还没做」，而是诚实边界和引用；
- 最近真收口把历史搬去正文格，说明状态格混装历史才是问题源；
- A3 docstring 的靶子是「假收口」，不是「禁止未字」。

因此，208/303 主要不是「69% 的已办行都是假收口」，而是「A3 这把尺把历史沉积和证据边界误算成残余」。

但要承认：总体也确实脏，脏在**状态格混装当前状态与历史**。正确修法是让 A3 只看当前断言段，而不是把 303 行重判为未办，也不是批量搬历史。

---

### iii. 改检查算不算冻结期里的机制改动？

算。改 A3 的扫描面或词表，都是机制改动。

授权上，「我被它挡了所以改它」和「它有一处可测口径错所以修它」**不是同一件事**。判据是：

1. 是否存在一个独立于当前条目的最小红测试？  
   例如：`✅ 已处置；未核：本轮未复跑` 按 docstring 和项目边界准则应绿，但现实现红。
2. 期望结果是否来自既有 docstring / 项目准则，而不是来自「我想让这条过」？
3. 修复是否只是让实现回到已声明靶子，而不是扩大/缩小验收政策？
4. 是否保留真假收口的红灯？  
   例如：`✅ 已处置；仍需一次代码级复核` 必须仍红。
5. 若没有独立红测试，只是当前条目被挡，就不得顺手改；只能登记 A3 未跑/走豁免，或请人类明确授权。

冻结期里，**可复现阻塞**可以构成例外，但必须先登记缺陷和测试，不能把「我要收口」写成修复理由。若你作为人类负责人采纳本裁决，那才构成「人类明确指令」；否则本条应先临时按（丁）记录 A3 未跑，再申请解冻修 A3。

---

### iv. （丁）「不提供收口格文本」和「登记豁免表」是否等价？

不等价，而且在污染闸数据上，(丁) 可能更差。

- 如果「不提供文本」导致工具输出**总体通过**，那它把「A3 未跑」洗成「通过」，这是污染数据。  
- 如果工具明确输出 `A3 = NOT_RUN` 且总体只是 `conditional/未完全通过`，那它类似临时豁免，但更隐蔽、更依赖调用者自觉。
- 正式豁免表更干净：有原因、责任人、期限、退出条件、可审计。
- 「我不给输入，所以它不检查」本质上是修改输入来绕开检查，天然可被游戏化，不能当正常口径。

结论：丁只能作为事故/冻结期的显式临时动作，并写清「A3 未跑 + 为什么」；不能把它说成 A3 落地。

---

### v. 可复跑判据，以及不收口时写进台账的一句

**可复跑判据（红/绿）**：

用一个语义 A3 脚本检查拟写入状态格：

```bash
python tools/a3_semantic.py \
  --cell-file proposed_status_cell.txt \
  --item <编号> \
  --future-regex '仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|需要一次|须再|还要' \
  --history-anchor-regex '历史[:：]|原话|引用|上一轮|此前|09-[0-9]{2}|当时|附[:：]'
```

规则：

- 取首标记之后、第一个历史锚点之前的当前段；无锚点时只取首个收口句。  
- 当前段命中未来残余谓词 ⇒ `RED`。  
- 当前段没有未来残余谓词 ⇒ `GREEN`。  
- 同时再跑上一轮残留对应的复核探针：退出码 0，输出含该条目编号。

本条应绿的条件是：  
`仍需一次代码级复核` 已被明确放在「上一轮/历史/原话」语境中，且本轮复核探针退出 0 且输出含 `<编号>`；当前收口段本身没有未来残余谓词。

**不收口时写进台账的一句：**

```text
| <编号> | <正文> | ⏳ 未收口：A0/A1/A2 绿；A3 口径待裁/未跑。拟收口格含历史“仍需一次代码级复核”，该残留已由 <复核命令> 复跑，退出 0 且输出含 <编号>；按冻结期不改 A3，保留未办待授权。 |
```

核心就是：  
**A3 要抓的是当前断言里的未来残余，不是整格里的历史字面。当前条目不该因为保留历史而假红；若不能修口径，就不收口并显式记录 A3 未跑，而不是偷偷跳过。**

### 推理链（`reasoning_content`）

我们需要回答中文。需要先复述从事实读到的约束，再裁决+理由+反例。必须针对 A3 口径选择，回答 i-v。要资深工程治理/配置管理。不能泛泛。需要理解上下文。 Need choose one likely (乙) or (丙)? We need deeply analyze. Need not edit. We are advisor. Need decide.

We need parse facts. Single Markdown ledger, table rows: |编号|正文/历史|状态格|. One item one row. Completion determined by first char of status cell emoji. Status cell accumulates history, many long; history can be in middle or status. Manual editing forbidden; CLI append preserves original, update-cell replaces last cell. Two checks:
Gate1 in tool: when modification would create "completion-like first marker + todo word" shape reject. Implementation: only status cell beginning anchored ^, shape <marker><whitespace><todo word>. Only block newly created; existing 21 same shapes explicitly not touched.
Gate2 in acceptance: four conjuncts: A0 unique ownership, A1 probe rerunnable exit 0, A2 evidence binds (probe output contains item ID), A3 residual zero—proposed closure cell text must not contain todo words. Word list ["待","未","尚未","TODO","下次","还需要","仍需"]. Docstring says motivation "已收口 and 还需 X same cell = fake closure." But implementation scans whole cell substring.

Facts: 303 completed rows. 208 (69%) last cell contains todo words. Includes huge cells. Sample words mostly not "not yet done" but honest boundary statements and references. Project明文准则 requires products write "未核" boundaries; so "已收口" cells writing "未核" compliant/required. Recent real closure via gate2: status cell short and no todo words (history moved to middle 正文 cell). Now item: A0/A1/A2 green. Status cell 5551 chars, contains 9 "未" (all boundary statements/references) and 1 "仍需" that is previous real residual; this round completed it. Editing tool明文要求 preserve original: prescription says "把格首那个『待办』一并改成『已处置』之类（其余逐字保留）". Mechanism changes frozen: except human explicit instruction / reproducible blocker / safety-data consistency-incident, mechanism commits count 0.

Question: A3 should be which? Options:
甲 maintain A3, then preserve history vs closure structurally incompatible and 69% existing completed rows fail. Need say correct action? Move history out of status cell or judge item not closed?
乙 scan only immediately after first marker (same as gate1: only ask if cell beginning says "done but still has tasks"), rest history not involved.
丙 replace wordlist with "residual grammatical shape" e.g. future-oriented verb phrases, not past evidence boundaries (未核/未复跑/本笔未查).
丁 don't change A3, use no closure cell text path (skip A3, rely A0-A2), and ledger explicitly writes A3 not run + why.
戊 other shape.

Need answer i-v.

Need decide. We need under constraints. Let's think.

A3 target? The docstring says target is semantic shape: closure cell reads like "done but still has X". "残余为零" in closure cell means no future obligations/residual actions; not no literal words. Therefore whole-cell naive substring scan is measuring wrong object. Evidence: 69% false positive if target semantic; project mandates "未核" boundaries in closed products; prior real closure had short status and history moved; current has "仍需" real residual resolved but text retained. Gate1 already uses anchored beginning for "new completion + todo word"; A3 should align with semantic shape. But option (乙) scans only first marker after first marker. Is that enough? If status cell is long with history, future residual might be buried not at start? But if cell accumulates history, the current closure status maybe at beginning? Need understand update-cell replaces last cell. append appends and preserves. For closure, "拟写入的【收口格文本】" maybe entire new status cell. update-cell replaces last cell, but tool prescription "把格首那个『待办』一并改成『已处置』之类（其余逐字保留）" implies status cell begins with a todo marker? Wait status first char determines done/undone. For closure, they update status cell, likely first char from pending emoji to done emoji, and maybe change a "待办" phrase at beginning to "已处置", rest preserved. So A3 should inspect the new status cell. If entire cell has historical residuals, but the current header at beginning says "已处置" and maybe no future phrase. The target "这一格读起来像不像『做完了但还有事』" is about current state, likely at opening. But if old history contains "仍需" in middle that has been completed, it's not current residual. So scan only "首标记之后紧邻的一小段" may be correct: check the current closure assertion/status not historical body.

But option (丙) changes词表 to future-oriented syntax, not past evidence. Which is better? Could combine (乙)+(丙)? The question says choose one, and (戊) other shape. We can choose (戊) as sharper: A3 should be "首标记 + 当前收口断言段" scan against residual predicate phrases, excluding history/evidence boundaries; or implement as parse of the first sentence/clause after status marker, and/or require explicit `残余: 无` field? But must be within constraints. Need decide. The prompt options: (乙) scan面收到首标记之后紧邻的一小段 (same as gate1). (丙)词表换成残余的语法形状. Which one is best? It asks "A3应该按哪个口径落地？请选一个". Could choose (丙)? Let's analyze.

Current item has 9 "未" boundary and 1 "仍需" previous residual in status cell. If we choose (乙), if the "仍需" is not in the first small段, passes. If it is in first small段? Need know. It says status cell 5551 chars, contains 9 "未" and 1 "仍需"—那一处恰好是上一轮留下的真实残留（原文：「……语义层的最终判定仍需一次代码级复核」），而这一次我做完了它. If we preserve original and change格首待办 to已处置, the "仍需" remains in history. If A3 scans entire cell, fails. If A3 scans first段, if the "仍需" appears later, passes. But we need be careful: If current closure assertion at start says "已处置：... 仍需..."? It says "上一轮留下" likely not at first. Also the prescription says change格首那个待办. So (乙) works. But is (乙) sufficient to catch fake closure? Consider a cell begins "✅ 已收口。仍需一次复核..." It catches if in first段. But if it begins "✅ 已收口。历史：... 仍需..." maybe not. If current residual is buried after a long historical intro, not caught. But the target is "这一格读起来像不像『做完了但还有事』"—a human reading entire cell might see a future "仍需" not marked as historical. However if status cell is entire record with history, you need distinguish current vs historical. The first immediate段 is current status. But not all entries arrange current status at beginning? The status cell first char determines state, so first char is current marker. It likely begins with current status. "格首那个待办" suggests current todo phrase at start. So (乙) aligns with gate1 and existing structure. But wordlist still includes "未", so if first段 contains "未核" (required) it would false reject. For current item, 9 "未" maybe not in first段? It has "未" maybe throughout. But project requires "未核" boundaries; A3 with wordlist "未" would reject legitimate closure if the current closure statement itself says "未核"? Fact 3: "已收口"的格子里写「未核」是合规甚至被要求的. If current closure assertion includes "本轮未复跑" (boundary) in the status cell near start, (乙) with same wordlist would still reject. But if boundary is historical? The project requires products write "未核" boundaries; the closure cell may itself need to state boundaries. A3 wordlist "未" is too broad. So (丙) addresses this. But (丙) alone with whole-cell scan? It says "把 A3 的词表换成残余的语法形状，而不收未核/未复跑/本笔未查这类指向过去的证据边界." If we only change词表 but keep whole-cell scan, current item's "仍需" previous residual remains and fails even though resolved. It says previous real residual but this round done. It is historical. So (丙) alone not enough unless "仍需" is reinterpreted? Wait if词表 is future-oriented verb phrases, the historical "仍需一次代码级复核" is still a future-oriented phrase in the cell, even if historical. So whole-cell scan still false positive. Need combine scan surface + semantic词表. The options: (乙) scan surface to first段, (丙)词表 shape. Which one should落地? Maybe choose (戊): A3 should be two-dimensional: scan the **current closure assertion region** (首标记后到首个历史分隔/正文迁出点?) and match **future residual predicates**, not past boundary words. This is more precise. But question asks choose one; can choose (戊) other shape. Need provide explicit. Maybe the best is (戊) "A3 = 首标记后的当前状态句/收口句，且只匹配未来未完成义务的谓词；历史区、引用区、证据边界词不参与." This combines 乙+丙. But if options include 乙 and 丙, maybe they expect choose one. We can choose (戊) and explain why 乙/丙 insufficient? The prompt says "请选一个，并说明为什么其他选项更差." It allows 戊. We can choose 戊. But we need be decisive. Which is most defensible under constraints?

Need also consider freeze period. If choose 乙/丙/戊, that's mechanism change. Is it allowed? Fact 7: mechanism changes frozen except human explicit instruction / reproducible blocker / safety-data consistency-incident. We are the human? The user asks us to adjudicate. Is that human explicit instruction? The user likely wants decision. But as engineer, maybe cannot authorize mechanism change unless condition. The condition: A3 has measurable口径 error causing current real closure blocked? Is that "可复现阻塞"? The current item A0/A1/A2 green but A3 false positive due to historical "仍需". That is a reproducible blocker? It blocks closure of a legitimate completed task. But is it mechanism change allowed? Need distinguish "I am blocked so change it" vs "there is a testable口径 error." The A3 docstring says target semantic shape but implementation whole-cell substring. This is a defect: implementation doesn't match stated target; false positives on mandated boundary words. We can demonstrate with a red test: a synthetic closure cell starting "✅ 已处置；未核：..." passes? Actually with current A3 fails. If target is semantic, it should pass. Or current real row fails. This is a reproducible blocker. Also safety/data consistency? Not exactly. But "可复现阻塞" maybe yes: legitimate close cannot be recorded without either violating preservation or misclassifying. However freeze exceptions are for mechanism changes. "Reproducible blocker" maybe not just any check failure; it must be blocking work. This is a real closure blocked. But need be careful: The user's instruction "我要你裁" may be human explicit instruction? They didn't explicitly say "我授权改机制". They ask which口径. Could choose (丁) to avoid mechanism change during freeze, using tool's declared path "未给收口格文本⇒只检查前三". But (丁) seems polluting gate data? It skips A3, not fixing check; writes A3 not run. Is that equivalent to exemption? Need answer. Also fact 7 freeze: (丁) doesn't change mechanism, so allowed. But it sets precedent? It uses a declared path, not exception? But "不提供收口格文本" may not be appropriate because update-cell must provide text? Need understand. Gate2 is "收口准入器" separate; it takes proposed closure cell text. It says "未给收口格文本 ⇒ 只检查前三 clause（仍可判通过）". If you don't provide text, you can pass A0-A2. But then the actual ledger update still requires updating status cell? Maybe gate2 checks before writing; if no text, it doesn't inspect what will be written. That is a hole. Using it to close a row with known historical待办词 means A3 not run, so the gate's data remains green? It could pollute gate data because a closure approved without A3. But it is explicit "A3 未跑". Is that cleaner than exemption? The prompt asks iv. We need answer.

Which option is best? Let's map.

甲: Keep A3. Then either move history out of status cell (but editing tool requires preserve original; moving is not preserve? update-cell replaces last cell, append? Manual forbidden. Could use tool to move? Tool only append/update-cell, no move? It says append = append末格后追加并保留原文; update-cell = replace末格. To move history from status to middle, would need edit middle cell, maybe tool doesn't support? Manual forbidden. Also fact 6 says preserve original. So cannot. Or judge item not closed despite A0/A1/A2 and actual work done. That creates ledger lying: not complete because historical word. This is worse. Also 69% existing completed rows不合格; to be consistent would have to reopen/mass clean, but manual forbidden and freeze. So 甲 bad unless you declare ledger is dirty. But likely no.

乙: Scan first段. Fixes current item if "仍需" not at start. Also aligns with gate1. But still wordlist includes "未", so if closure statement starts "已处置；未核..." (required) fails. Fact 3 says "已收口" cells写「未核」合规. Current item 9 "未" maybe boundary; if some in first段, still false reject. So 乙 alone insufficient if current first段 has "未". It may pass this item if all "未" not near start. But general correctness still flawed. However the question's current item: 9 "未" and 1 "仍需"; if first段 maybe includes "未"? They didn't specify location. If choose乙, we need assume the current "未" are in history? It says all are boundary/reference; maybe some near start? "状态格 5551 字符，内含 9 处未（全是边界陈述/引用历史）和 1 处仍需...". If A3 scans first段, if first段 is e.g. "✅ 已处置。本轮未复跑..." then fails. But fact 3 says closure cell may require "未核" boundaries. So乙 may still conflict. Unless "首标记之后紧邻的那一小段" only the first line where they change "待办" to "已处置"; boundary details later. But not guaranteed.

丙: Change词表 to future-oriented residual phrases, not past evidence. But if whole-cell scan, current historical "仍需" is future-oriented, so fails. Unless we treat "仍需" as phrase but it's historical; the docstring target "假收口" is about current residual, not any future phrase. So 丙 alone insufficient. It may pass "未" but fail "仍需" even if historical. Fact 5 explicitly says 1 "仍需" previous residual. So 丙 alone fails current item. Unless the closure text modifies that phrase to "已完成该复核" while preserving? But fact 6 says preserve其余逐字保留, and update-cell replaces末格. The prescription says change格首待办 to已处置, rest preserved. So "仍需" remains. Thus 丙 alone not enough. Need scan surface.

戊: combine 乙+丙: scan current status segment and future residual predicates. This likely best. It directly matches target. It excludes historical references and past evidence boundaries. It also can catch true fake closure if current segment says "已处置；仍需代码级复核". It can pass legitimate "已处置；未核：..." because "未核" is past evidence boundary. It can pass historical "仍需" buried in history. This is the right口径.

But the prompt says "若选 (乙)/(丙)：这是一次改检查的动作。冻结期里，改检查算不算机制改动？..." We can answer for 戊 too, since it's改检查. We should discuss freeze and authorization. Need maybe choose (戊) and explain why not (乙)/(丙) alone. Or choose (乙) and mention use (丙) as词表? The question options might expect one of 甲-丁. But 戊 allowed. The final should be clear: I choose 戊: A3 的落地面 = 当前收口断言段（首标记 + 紧邻收口句/当前状态区，直到历史/证据区边界），检查语义 = 未来未完成义务谓词，而非整格字面词表。 Implementation maybe: first take status cell up to first history marker? Hmm need define precisely to be executable. Need provide a concrete rule that can be implemented. We can design.

Need understand ledger format. Each row: |编号|正文/历史|状态格|. Status cell first char emoji. History may be in status or正文. For closure, update-cell replaces last cell. If preserving original, new status cell likely same as old but first char changed and maybe first phrase changed. Thus "current closure assertion" is at the beginning of status cell. The rest after a delimiter? There may not be a clear delimiter. We need propose a reproducible rule. Could be: A3 scans only the **首标记之后到第一个“历史/证据分隔符”之前**? But if no delimiter, how determine? The prompt suggests (乙) same as gate1: "只取状态格的开头（正则锚定在^，形如 <标记><空白><待办词>）" for gate1. For A3, "首标记之后紧邻的那一小段". We can define as the first line of status cell after the leading emoji? But status cells may be one line? In Markdown table, cells cannot contain raw newlines? Actually table rows are one line; cells can contain HTML <br> maybe. So "first line" is entire row? Markdown table each row one line, so status cell is a single line (unless escaped newlines? Markdown tables don't support newlines). Hmm important: The ledger is a Markdown table; each row is a line. Status cell can be 5551 characters within one line. There are no newlines in cell. "格首" means cell beginning. "首标记之后紧邻的那一小段" not line. Need define as a prefix window, e.g., first N characters after marker? But N arbitrary. Gate1 regex anchored at ^ only checks if right after marker there is a todo word. For A3, to check "已收口 but still has X" maybe regex `^<done-marker>\s*(?:已收口|已处置|完成)[:：,，。;\s]*(?:仍需|待|尚未|TODO|下次|还需要)`? But if it says "已处置。语义层...仍需..." with intervening text, anchored immediate may miss. The prompt's (乙) says "首标记之后紧邻的那一小段（与闸1同口径：只问『这一格开头是不是在说「做完了，但还有事」』）" So not just immediate word; a small segment. But need executable. Could define "current status clause" = from start until first occurrence of a **历史/引用标记** such as `历史：`, `原话`, `引用`, `09-19`, `上一轮`, `此前`, or until first `；` after an explicit closure predicate? Hmm.

Maybe better: Since tool prescription says "把格首那个『待办』一并改成『已处置』之类（其余逐字保留）", the current status is exactly the **first occurrence of a待办/完成 phrase at格首**? Actually if old status cell begins "待 X" and now change to "已处置 X"? The remaining text is history. A3 should check the **new格首变更点**, not all. For fake closure, the dangerous shape is at the first token(s): `✅ 已处置，但仍需 X`. If the "仍需" appears later after the current closure statement has ended (e.g., in a quoted history), it is not a current residual. So scan a small prefix: after leading marker, until first sentence-ending punctuation? E.g., `^<marker>\s*([^。；\n]{0,200})` and match future residual predicates. But if closure sentence says "已处置；未核..." with semicolon, may include boundary. Need not match "未核". Future predicates like "仍需", "待", "下一步", "下次", "还需要", "尚未", "TODO". But "未" alone excluded. "未核" excluded. "未复跑" excluded. "尚未" might be future? "尚未完成" maybe current residual; but "尚未核对" is past boundary? The word "尚未" can be boundary. The prompt's 丙 suggests future-oriented verb phrases: "仍需/待办/下一步…" not "未核/未复跑/本笔未查". Need define词表 as regex of future commitment predicates. Could include `仍需`, `还需要`, `待办`, `待做`, `TODO`, `下一步`, `下次`, `尚未完成`? But "尚未完成" is residual. "未核" not. "未复跑" not. "未查" not. "未验证" maybe boundary? But if current closure says "未验证" as honest boundary, allowed? Fact 3 says "未核" boundaries required. "合理但未验证" is boundary. So exclude bare `未` and `未+证据动作` (核/查/复跑/验证/确认? Wait "未确认" could be boundary, not future). Future residual means an uncompleted **work item that must be done** for closure, e.g., "仍需一次复核" (even though "复核" is evidence action, but "仍需" indicates future obligation). If the text says "未复核" (past boundary: we did not re-run), allowed. If it says "仍需复核" (future: need to re-run), fake closure. So the marker is modal future/obligation "仍需/待/下一步/还需要/尚未完成" rather than the action verb.

Could implement A3 as: extract **current header segment** = prefix up to first occurrence of one of historical anchors (`历史[:：]`, `原话`, `引用`, `上一轮`, `此前`, `09-\d\d`, `当时`, `附：`) OR first 200 chars after marker, whichever shorter? But if no anchor, scanning first 200 might catch historical "仍需" if it's early. Hmm. Maybe use explicit convention: For closure cells, require a delimiter between current closure assertion and preserved history, e.g., `<!-- history -->` or `〔历史〕`. But can we introduce? That might be mechanism/data change. The prompt says editing tool preserves original; adding delimiter maybe allowed? But manual editing forbidden; tool can update-cell replacing with added delimiter? It may violate "其余逐字保留"? Adding delimiter is not preserving. Append? Hmm.

Maybe simpler: Choose (乙) exactly: scan only the first **marker + immediate status phrase** as defined by gate1 regex. The current item likely passes because the problematic "仍需" is in history, not immediately after first marker. But the 9 "未" maybe also not immediately. The project's required "未核" boundaries might be elsewhere. But (乙) doesn't fix wordlist; if the first phrase is "已处置；未核..." then it fails. However maybe the closure prescription changes "待办" to "已处置", so first phrase is "已处置" no "未". The boundary statements are later. So (乙) may be sufficient for this item and aligns with gate1. But what about fake closure "已处置。仍需复核..."? If "仍需" is immediately after, (乙) with original wordlist catches because "仍需" in wordlist. If "未核" in first段, it falsely rejects. But fact 3: "已收口"的格子里写「未核」是合规甚至被要求的. Does it require in first段? It says "产物写出未核边界", likely could be anywhere. The status cell may include current closure statement plus boundary. If boundary at start after marker, A3 original/乙 false rejects. To be semantically correct, need exclude "未核". So 戊.

Let's consider freeze: If we choose 戊, we are changing mechanism. Need justify under freeze. The freeze exception: "可复现阻塞" (reproducible blocker). We have a reproducible blocker: the check's implementation contradicts its docstring and blocks a legitimate closure that satisfies A0-A2 and project's own boundary policy. But is that enough? The user asks "我因被挡了所以改它" vs "它有一处可测口径错所以修它"—not same. Need give判据. We can say:
- 不能因为当前条目难过而改。
- 授权成立 iff 存在一个与当前条目无关的、最小可复现测试/反例，显示按 docstring 的靶子应 pass 而实现 fail；并且修复只把实现拉回已声明的靶子，不扩大/缩小验收政策；并且该反例是通用形状（例如 `✅ 已处置；未核：X` 被拒）。这才叫修口径错。
- 如果只是因为这条有历史 `仍需`，要求改词表或扫描面，那是为单条调整闸门，除非先登记为豁免/临时分歧。
- 冻结期机制改动需要人类明确指令或可复现阻塞。这里的可复现阻塞不是“我想收口”，而是“A3 与其 docstring 的靶子不一致，导致所有含合规边界陈述的收口都被 false positive；当前条目只是实例”。修复应附红/绿测试，并保持其他闸不变。若没有人类授权，先按 (丁) 登记 A3 未跑+原因，然后提交缺陷报告请求解冻修复；不要偷偷改。
But the user asks "请选一个"—we can select 戊 as correct target, but recommend under freeze if no human authorization, implement as defect fix only if authorized; otherwise use (丁) temporarily. Hmm. Need not be wishy-washy. We can say "裁决：口径选戊。冻结期动作：不是立即改，而是先登记 A3 口径缺陷；若你是人类负责人，给明确指令后按戊修；否则本条用丁临时收口，不能把修闸作为收口前置。" But the question asks A3 should落地哪个口径. So final: choose 戊. For current item under freeze, maybe we need decide whether to actually close. We can say "本条可以收口，但记录要按 A3 新口径重跑；若冻结期不允许改检查，则本条不能靠甲收口；用丁临时跳过并显式记录 A3 未跑，随后修复。" Need answer v include可复跑判据 and不收口时写什么. We can provide both.

Need craft final answer structure:
1. 复述约束 (bullet).
2. 裁决: 选 (戊) — A3 应变成「当前收口断言段的未来残余谓词扫描」，不是整格字面词表，也不是单纯前半段。Maybe call it (乙+丙) 的合取. If forced among options, closest is (戊). Explain why 甲/乙/丙/丁 worse:
   - 甲: wrong target; makes preservation vs closure impossible; 69% false positive; would force moving history (tool/freeze/preservation prohibits) or false non-closure.
   - 乙: right scan面 but wrong词表; still rejects "已处置；未核..." required boundary; may pass? It only fixes location not semantics.
   - 丙: right词表 but wrong scan面; historical "仍需" still fails; current item has one.
   - 丁: doesn't fix wrong target; skips check, corrupts gate data? It may be acceptable temporary but not A3口径. It is equivalent to exemption unless you record as not-run and keep unknown. But if used as normal path for known residual, it pollutes; if used as explicit temporary exception, less bad.
3. i. 靶子: semantic shape "done but still has X" (future residual). Evidence: docstring, project boundary policy, current item historical "仍需", existing 208. Substring scan is量错对象; "未" is not residual; "仍需" historical is not current. Need distinguish literal vs read.
4. ii. 69% false positive: It means the ruler's unit mismatches object or总体 is dirty. How distinguish? Use orthogonal evidence: (a) docstring states target semantic; (b) project明文准则 requires "未核"; (c) sample shows past boundaries/references; (d) recent real closure moved history to正文. If the words are required/valid in closed products, not dirty. Total dirty would be if independent audit shows 69% actually have unresolved future obligations. We can propose audit: sample 30 rows, ask if any future action remains; if not, false positive. Since fact says sample mostly honest boundaries, evidence points to ruler wrong. But also overall may contain historical pollution (history in status cell) causing scanner issue. The "总体脏" is not same as "未办"; it's "状态格混装历史". That is another defect but not A3's target.
5. iii. Freeze: Changing check is mechanism change. Authorization判据:
   - "我被挡了" alone: no. Need use exemption/未跑 or ask human.
   - "可测口径错": yes if you can produce a minimal red/green test independent of current item, showing docstring target vs implementation mismatch, and fix is minimal to align. But under freeze, even that needs one of exceptions: human explicit instruction or reproducible blocker. Here there is a reproducible blocker if the only way to close a valid item is either violate preservation or skip A3. But if can use temporary (丁), maybe not a blocker? Hmm. The freeze says mechanism commits should be 0 except three events. A "reproducible blocker" can justify. We need be precise: A3 false positive blocking closure of completed work is a reproducible blocker if it prevents the project's required record-keeping. But if (丁) exists, not hard blockage? It allows closure but with A3 unrun. Does that count? The project can continue, but leaves check hole. If the objective is to keep gates meaningful, a known false positive causing 69% of completed rows to fail is a governance defect. I'd say the修复 authorization exists only after you record a defect with test, not as a side effect of wanting to close this row. If no authorization, don't change; use (丁) temporarily and register.
   - Provide判据: (1) independent minimal reproducer; (2) expected result derived from existing docstring/policy, not from desired current outcome; (3) fix doesn't change acceptance criteria, only implementation; (4) if fix changes词表/扫描面, that's policy change, not bug fix; requires human. Wait 戊 changes both scan面 and词表; that's policy change? The docstring already says semantic target; implementation is bug. But词表 change from "未" to future predicates is aligning implementation with stated target; scan面 change from whole cell to current segment is also aligning. However if docstring doesn't define current segment, it's a design change. Need maybe require human explicit instruction. The user (human) is asking us to adjudicate; that may serve as explicit instruction? They haven't said "我授权". But as answer, we can say "裁决给人类决策者；若你以负责人身份采纳，这就是人类明确指令。否则不能自行改." The final can phrase: "作为裁决，我选戊；执行时把它登记为口径修复，而不是为本条让路."
6. iv. (丁) vs exemption table:
   - Equivalent? If you "not provide text" so A3 doesn't run, and then write A3未跑, it is not equivalent if it's explicit as unknown/not-run, because it doesn't mark A3 as passed. It may be cleaner than silent exemption? But in terms of污染闸的数据: A gate's data is polluted if it records a pass for a closure without A3. The tool says "仍可判通过" if no text. That is ambiguous: if it emits overall pass despite A3 not run, then yes it pollutes because consumers see pass. If it emits `A3=not_run` and overall `conditional pass`, then it's a known gap, not a false green. A formal exemption table is also a known gap. Which is cleaner? An exemption is explicit, auditable, time-bound, with reason. The no-input path is an implicit loophole built into the tool; if written in ledger, it becomes an audit note but not in the gate's exemption register. If the tool's output still says "pass", it's worse than exemption because it launders missing evidence as green. If the tool can emit `A3=NOT_RUN`, then it's equivalent to exemption but with less central registry. Better: use explicit exemption/waiver entry or fix. The "don't provide input" path is not cleaner; it's a way to avoid the check by changing inputs, which can be gamed. It should not be used unless the tool's output preserves unknown and a defect ticket exists. 
7. v. Reproducible criterion for this item's closure not fake:
   Need give a command or test that can run red/green. We can propose:
   - Extract current closure assertion segment from proposed new status cell. Use a small script (e.g., Python) that:
     1. Reads proposed status cell text from a file `proposed_status.txt`.
     2. Take `segment = current_segment(cell)` per new A3: after leading marker, up to first history anchor or max first clause? Need be concrete. For criterion, maybe define as the first 300 chars? But "可复跑" needs exact. We can define a regex: `^(\S+)\s*([^]*?)(?=(?:历史|原话|引用|上一轮|此前|09-\d{2}|当时|附)[:：]|$)`? Hmm.
   - Then check no future residual predicates in segment. Predicates regex: `(仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|需要一次|需一次|须再|还要)`? But if it says "仍需" in historical quote, segment should exclude. Need maybe use a marker. Since no convention, we can define current segment as **prefix through the first sentence punctuation after the leading marker and before the first historical anchor**. But if no anchor, maybe first 200 chars. The current item's historical "仍需" likely after. But to be robust, we can require the proposed closure cell to include an explicit delimiter between current status and preserved history, e.g., `⟪历史⟫`. Is that allowed? It changes text (adds delimiter) but maybe not manual? The tool update-cell replaces cell; adding delimiter not "其余逐字保留"? It violates. Hmm.
   
   Maybe use a simpler criterion: "本条的收口不是假收口" can be proven by running A1 probe and checking that the specific previous residual phrase is now satisfied: e.g., run the code-level复核 command that the "仍需一次代码级复核" referred to; exit 0 and output contains the item ID plus the exact check ID. Then the phrase "仍需" is a historical statement that is superseded. We can record: `残余(上一轮): 语义层最终判定仍需一次代码级复核；本轮探针 <cmd> 已复跑，退出 0，输出含 <编号>；该残余已消解。` But A3 scanning whole cell would still fail due to "仍需"; so the criterion must test semantic residual, not A3 old. The question asks "给一条可复跑判据（能跑出红/绿），用来证明『本条的收口不是假收口』". We can provide a command that checks the current segment and also the specific residual. For example:
```
python tools/check_a3_semantic.py --cell proposed_status.txt --residual-regex '仍需|待办|下一步|还需要|尚未完成' --segment-from-marker-first-clause
```
Expected green. But need exact.
Could provide a shell one-liner:
```
CELL="$(sed -n 's/^| *<编号> *|.*| *\(.*\) *|$/\1/p' ledger.md)" # but proposed cell not in ledger yet
SEG="$(printf '%s' "$CELL" | perl -CS -ne 'if(/^(\X)\s*(.*?)(?=(?:历史|原话|引用|上一轮|此前|09-\d{2}|当时|附)[:：]|$)/){print $2}')"
if printf '%s' "$SEG" | grep -Eq '仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成'; then echo RED; else echo GREEN; fi
```
This is not fully defined. Maybe acceptable.

Alternatively, a more precise判据: Since the only real residual in current cell is "语义层的最终判定仍需一次代码级复核", prove that this exact residual is closed by running the specific code-level复核. The probe command must be the one that does that复核, exit 0, output contains item ID. Then "假收口" would be if that command fails or output lacks ID. This is basically A1/A2 already, but A3 asks no residual. We can say:
- Red/green: `tools/closecheck --item <编号> --residual-id code-level-review --require-output <编号>`; green iff exit 0 and output contains `<编号>` and the exact previous residual token? Hmm.
- For generic A3 semantic: run `tools/a3_semantic --cell <proposed>`; green iff current segment has no future residual predicate.
Then combine: The item is not fake if both: (1) old residual phrase is annotated as resolved by a fresh probe; (2) current segment has no future predicate. The exact command could be:
```
tools/check_residual.py --item <编号> --cell-file proposed_status.txt \
  --historical-anchor '上一轮|历史|原话|引用' \
  --residual-regex '仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成'
```
But the tool doesn't exist. The question likely expects conceptual not actual shell? It says "可复跑判据（能跑出红/绿）". We can define a test script.

Need also "不收口时该写进台账的那一句." If not close, write a status cell? Need sentence. Maybe:
`<未完成标记> 未收口：A0/A1/A2 绿；A3 口径未决：拟收口格含历史残留“仍需一次代码级复核”（上一轮已由 <探针/命令> 复跑，退出 0，输出含 <编号>）。按冻结期，暂不修改 A3，待人类裁决口径；本条继续保持未办。`
But if not closing, status first char should remain pending emoji. Need include. The prompt asks "一条『不收口』时该写进台账的那一句." We can give:
`| <编号> | <正文> | ⏳ 未收口：A0/A1/A2 绿；A3 未跑/口径待裁；历史“仍需一次代码级复核”已由 <cmd> 复跑，退出 0 且输出含 <编号>，但按现行 A3 整格扫描会因保留原文而红。冻结期不改机制，保留未办待授权。 |`
Need status first char ⏳ (pending). But careful: if status first char is pending, the row remains未办. The append/update must preserve. The sentence should be concise.

Need also answer "既然如此，正确的动作是把历史从状态格搬走还是把这条目判为不收口？" Under 甲. Since we choose not 甲, we can say if one maintained甲, correct action is neither silently move nor close; either use temporary not-run with defect or don't close. But moving history is prohibited by preservation/edit tool/freeze. Actually "把历史从状态格搬走" would require editing正文格 and status格, manual forbidden, update-cell only replaces末格, append preserves; freeze. Also moving history would change historical record and 69% overall. So not. Judging as not close is more honest than moving history, but if work is done, it creates a false negative. Better to fix A3. For 甲 specifically: correct action is "不在这套规则下收口；先登记口径缺陷/授权，或临时按丁记录 A3 未跑." Not move history. We can mention.

Need include "反例". The prompt: "再给一个裁决 + 理由 + 反例". Need give counterexample. What counterexample? Perhaps a minimal counterexample showing A3整格扫描 false positive:
`✅ 已处置；未核：本轮未复跑 2024-09-19 的原探针；原话如此。` This is a legitimate closure with required boundary, but A3 rejects due to "未". That's a反例 against 甲.
Against 乙: `✅ 已处置；未核：...` if in first段,乙 with same词表 rejects. Or `✅ 已处置。历史：...仍需...` passes but if current segment says "已处置。历史：...仍需..."? Need.
Against 丙: `✅ 已处置。历史：上一轮“仍需一次代码级复核”，本轮已复跑。` Whole-cell 丙 sees "仍需" and rejects despite historical. That's current item.
Against 丁: `未给收口格文本` can make A3 not run even if proposed cell is `✅ 已收口；仍需复核`; tool passes A0-A2, so a true fake closure can pass if no text supplied. That's a counterexample to treating丁 as equivalent to gate. 
Need maybe provide one main反例 for chosen 戊? The user wants "理由+反例" maybe反例 against the rejected alternatives. We'll include 2-3 concise.

Need ensure not too long? Desired oververbosity 5, but question is complex. We can provide detailed but not enormous. We have token budget. Need final answer maybe ~2500-4000 Chinese chars. Let's craft with headings.

Need also discuss A3 implementation: The new rule should be:
- Target: current closure assertion, not entire status cell.
- Define current segment as: after leading completion marker, until the first historical/quote delimiter or first sentence boundary that ends the closure assertion. To be reproducible, we can specify a delimiter convention for future closures: `⟪历史⟫`. But adding delimiter might be problematic. Alternatively, use the existing "首标记之后紧邻的那一小段" as option乙. But if we choose戊, need exact. Let's propose:
  - A3 reads only `cell_after_marker` prefix up to first occurrence of `历史[:：]|原话|引用|上一轮|此前|09-\d{2}|当时|附[:：]` or 200 chars, whichever first? Hmm, if current item's "仍需" is in "上一轮..." then anchor catches. If it's not, it may fail. But in current item, the phrase is likely introduced as上一轮留下的. The text "原文：「……语义层的最终判定仍需一次代码级复核」" maybe could be preceded by "上一轮". Good.
  - Wordlist: future residual predicates: `仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|需要一次|须再|还要`. Exclude `未核|未复跑|本笔未查|未验证|未确认` as boundary. But "未验证" could be current residual? The project says "合理但未验证" is boundary. If closure requires no future action, "未验证" is okay if acknowledged. But if "仍需验证" then caught by仍需. Good.
  - What about bare `待`? It can appear in "待办" but also "期待"? Use phrase `待办|待做|待处理`. Not single char `待`. Avoid false positives.
  - `未` alone excluded. `尚未`? If "尚未完成" caught. If "尚未复跑" boundary? Exclude unless followed by completion? Could include `尚未完成|尚未收口`.
  - `下次` can be in "下次注意" maybe not residual? But okay. `TODO` future.
  - Current segment maybe first 200 chars? But if closure sentence long, could contain boundary. We can define as first **closure clause**: after leading marker, up to first `。` or `；`? If it says `已处置；未核...` then first clause includes未核; but词表 excludes. If it says `已处置；仍需复核` then first clause includes仍需; caught. If it says `已处置。历史...仍需...` first clause ends before history. Good. So maybe scan until first `。` (period) after the leading marker, not include later. But if closure uses semicolon before period: `已处置；本轮完成X；未核：...；历史：...` The current status includes multiple clauses. We want include the current assertion until history delimiter. We can define: scan from marker to first of `历史[:：]|原话|引用|上一轮|此前|09-\d{2}|当时|附[:：]`; if none, scan to first `。` that follows a closure phrase? Too complex.
Maybe simpler: use a **dedicated current-status prefix** in the status cell. For closure, the first 80–200 chars after marker must be the current disposition; everything else is history. A3 scans that prefix. This is effectively (乙). But then词表 semantic. We can say "首标记后紧邻的收口句（实现可取首个句号/分号前的子串，或首个历史锚点前，二者取短）". That is concrete enough.

But the question's option (乙) defines "首标记之后紧邻的那一小段（与闸1同口径：只问『这一格开头是不是在说「做完了，但还有事」』）". So maybe choose (乙) and then in rationale say use (丙) for词表? But they asked choose one. We can choose (戊): "乙的扫描面 + 丙的词表". That's clearly better. Let's do that.

Need discuss "A3 的 docstring 动机『已收口与还需 X 同格 = 假收口』" Actually if history preserved, "已收口" and "还需 X" can be同格 legitimately if X historical. The docstring's phrase "同格" is itself imprecise: same cell is not same current assertion. The target should be "同一当前断言中同时出现已完成和未来义务". So A3 should parse current assertion. Good point.

Need answer i: "它的靶子" = semantic shape. Evidence: docstring says假收口; project requires未核; 208 sample; current item. Substring scan is量错对象 because token "未" can be part of "未核" (past), "仍需" can be quoted historical. It doesn't distinguish current vs historical, future vs past.

ii: 69% false positive. It says either check or population. Distinguish via "conformance to intended policy": If words are required by policy in closed outputs, then check false positive. If independent audit shows future obligations unresolved, population dirty. Here we have direct evidence: project mandates未核 boundaries; sample mostly not未做; previous closure moved history. So ruler wrong. But population is dirty in another sense: status cell mixing current status and history. That dirtiness causes the ruler to fail. Need separate: "总体脏" is not "69%未办"; it's "状态格承载了历史". The correct fix is ruler target, not mass reclassify.

iii: Freeze. Changing check is mechanism change. Authorization:
- "我被挡了" alone = no; use exception/waiver or ask human.
- "可测口径错" = can justify if you can show independent red test: `✅ 已处置；未核：本轮未复跑` should be green under docstring/policy but A3 red. Fix must only align implementation to target, not loosen. In freeze, still need one of exceptions. If current item is blocked from legitimate closure, that's reproducible blocker, but to avoid motivated reasoning, require: defect ticket + test + no change to A0-A2 + not tailored to this row. If not, no.
- If fix changes词表/扫描面, is that "机制改动"? Yes. Even if it's a bug fix. Authorization same only if evidence is independent. The判据: (1) failure exists before current item; (2) expected behavior from existing docs/policy; (3) minimal patch; (4) regression tests include a true fake closure that still fails. If any missing, it's "为了让路改闸".
Need mention user's adjudication may be human explicit instruction. If they adopt, authorized.

iv: 丁 vs exemption. 
- If "不提供文本" causes gate to output overall pass, it is worse than exemption because it records green for unrun A3. It pollutes data.
- If it outputs `A3=NOT_RUN` and overall `not passed` or `conditional`, then it's a temporary audit gap, equivalent to a waiver in effect but less governed unless logged. An exemption table is cleaner: explicit, time-bound, reason, owner, exit. The no-input path is an input manipulation and can be abused. So not cleaner. Use only as emergency with explicit ledger note and defect ticket.

v: Provide red/green判据 and non-closure sentence.
Let's design a precise command. We can define a pseudo-script/check:
```
tools/a3_semantic.py --cell-file proposed_status.txt \
  --future-regex '仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|需要一次|须再|还要' \
  --history-anchor-regex '历史[:：]|原话|引用|上一轮|此前|09-[0-9]{2}|当时|附[:：]'
```
It prints GREEN if no future regex in current segment, RED otherwise. For this item:
- Current segment after leading ✅ and before `上一轮/原话` must not contain future regex. The only `仍需` is inside historical quote; it should be excluded.
- Additionally run the actual code-level复核 probe:
```
<复核命令> && grep -q '<编号>' <(output)
```
Exit 0 and contains编号. The combination proves old residual resolved and no current future residual.
Maybe give a shell one-liner:
```
python tools/a3_semantic.py --cell-file /tmp/proposed_cell.txt --item <编号> \
  --future-regex '仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|需要一次|须再|还要' \
  --history-anchor-regex '历史[:：]|原话|引用|上一轮|此前|09-[0-9]{2}|当时|附[:：]' \
  --require-annotation '上一轮仍需.*已由.*复跑'
```
But too invented. We can say "可复跑判据 = 一个测试脚本输出 GREEN/RED". The user likely wants conceptual. But they said "能跑出红/绿", so define exactly.

Maybe better: Since A1/A2 already run probe. For A3, the red/green can be:
```
! grep -Eq '^✅[^。；]{0,200}.*(仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成)' /tmp/proposed_cell.txt
```
But this only scans first 200 chars. Need exclude历史. Add history anchor:
```
sed 's/（历史.*//' ...
```
Let's formulate:
```
python - <<'PY'
import re, sys
cell = open('/tmp/proposed_cell.txt').read()
seg = re.split(r'(历史[:：]|原话|引用|上一轮|此前|09-\d{2}|当时|附[:：])', cell, maxsplit=1)[0]
seg = seg[:200]  # 或到首个句号
future = r'(仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|需要一次|须再|还要)'
print('RED' if re.search(future, seg) else 'GREEN')
PY
```
But if no history anchor, 200 chars. Maybe okay.

Need also "不收口时写进台账的一句":
```
| <编号> | <正文> | ⏳ 未收口：A0/A1/A2 绿；A3 口径待裁。拟收口格含历史“仍需一次代码级复核”，该残留已由 <复核命令> 复跑，退出0且输出含<编号>；按冻结期不改 A3，保留未办。 |
```
But status first char ⏳; "未收口" after marker. This is a pending row. It contains待办 words? Gate1 only blocks new completion+待办; pending marker okay. Good.

Need answer "若选乙/丙：改检查算不算机制改动？" Since we choose戊, we can say same as乙/丙: any change to A3 is机制改动. Provide判据. Good.

Need maybe mention "A3 未跑 + 为什么" in丁. If use丁, write in ledger? The prompt says "并在台账里显式写明『A3 未跑 + 为什么』". We can say that's better than silent, but not a fix. It still doesn't make A3 green; if tool says pass, it's false.

Need perhaps mention "闸1 only blocks new shapes, existing 21 not touched" relevance. Gate1's口径 is "new creation" and anchored at start. A3 should be aligned with闸1. The difference:闸1 is write-time prevention; A3 is acceptance. Existing 21 shapes are not touched. If A3 scans whole cell, it retroactively fails existing rows. That inconsistency is evidence of wrong口径. Good point.

Need maybe mention "状态格 first char determines done; if we change status first char to done, but keep historical待办 words, the first char says done. The ledger's authoritative completion is first char; A3's semantic target should not override with historical text." But project also requires not假收口. The current assertion after first char matters.

Let's outline final:

```
先复述约束：
- 单人长期项目，Markdown表，一行一条；状态格首字符决定已办/未办；手工编辑禁止，只能 append/update-cell；update-cell替换末格，append保留原文。
- 状态格长期沉积历史，正文格也可能有历史；两种并存。
- 闸1：只拦新造的“完成首标记+待办词”，只看格首正则，不碰已有21条。
- 闸2 A0-A2... A3 docstring target假收口，但实现整格子串扫描；未给收口格文本可跳过A3。
- 303已办，208含词；项目要求未核边界；最近真收口短且搬历史；本条A0-A2绿，状态格5551含9未+1仍需（历史残留已做完）。
- 编辑工具要求逐字保留；机制冻结，除三类。
```
Then 裁决:
```
选戊：A3 = 扫描“当前收口断言段”的未来残余谓词，不扫整格。具体 = 取状态格首标记后到首个历史锚点/首句的当前段；匹配仍需/还需要/待办/待做/下一步/下次/TODO/尚未完成等；不匹配裸“未/未核/未复跑/本笔未查”。历史区/引用区不参与。
```
Why not others:
- 甲 false. If forced, don't move history; don't close? Actually under甲, correct action is "不收口，登记口径缺陷/临时未跑"; moving history violates preservation and freeze, and doesn't fix 69%.
- 乙 insufficient because词表.
- 丙 insufficient because扫描面.
- 丁 not口径; temporary only, not clean.
Include反例:
```
反例1: `✅ 已处置；未核：本轮未复跑旧探针；原话如此。` 合规但甲/乙(同词表)红。
反例2: `✅ 已处置。上一轮：“仍需一次代码级复核”；本轮已复跑，退出0。` 真收口但丙整格红。
反例3: 丁若不提供文本，`✅ 已收口；仍需复核` 可跳过A3，假收口可过。
```
Then i:
```
靶子是后者：读起来像“当前收口仍留有未来义务”。依据：docstring, policy, 303/208 sample, current residual. 子串扫描量错对象：token不区分时态/归属/引用。
```
ii:
```
69%假阳性说明尺子与对象不匹配，或总体脏。区分：独立审计是否有未来义务；这里项目明文要求未核边界，样本多是边界/引用，所以不是69%未办；但总体脏在“状态格混装历史”，修法应是当前段+历史区，不是改判定。
```
iii:
```
改检查=机制改动。授权判据：有独立最小红测试、期望来自既有docstring/准则、补丁不改变验收政策、真假收口仍红。若只是“我被挡了”，不授权。冻结期需人类明确指令或可复现阻塞；当前 A3 口径错是可复现阻塞，但必须先登记缺陷，不能顺手改。若你采纳此裁决，视为人类指令；否则先丁。
```
iv:
```
若丁导致总体 pass，等价或更差于豁免，因为它把未跑伪装成通过。若明确 A3=NOT_RUN/conditional，则类似临时豁免但更不集中。豁免表更干净，有期限、原因、责任人、退出条件。不要用“我不给输入”来让闸绿。
```
v:
```
可复跑判据:
1) 运行语义 A3:
python ... prints GREEN if current segment no future regex; RED otherwise.
2) 运行旧残留探针: <复核命令>; exit 0; output contains <编号>.
Both green => not fake.
不收口句:
| <编号> | <正文> | ⏳ 未收口：A0/A1/A2 绿；A3 口径待裁/未跑；拟收口格含历史“仍需一次代码级复核”，该残留已由 <命令> 复跑，退出0且输出含<编号>；冻结期不改机制，保留未办。 |
```
Need ensure "状态格首个字符" in不收口 sentence: starts with ⏳. Good.

Potential issue: The prompt asks "请特别回答 i-v." We should explicitly label.

Need maybe include "A3 should be in gate2; if no收口格文本, A3 should not be bypassable unless explicit not-run. The gate should not say pass." Could mention.

Need maybe mention "A0/A1/A2 already green; the current item can close under戊. Under old A3, if we preserve原文, red. So if freezing, cannot close under甲; use丁 temporary, but that's not A3落地." Good.

Need final not too verbose but enough. We can write in Chinese.

Let's refine the executable criterion. Need make it credible. We can define a small Python script snippet:
```
python - <<'PY'
import re
cell = open('proposed_status_cell.txt', encoding='utf-8').read()
# 去掉首标记
body = re.sub(r'^\s*\S+\s*', '', cell, count=1)
# 当前段：首标记后到首个历史锚点；无锚点则取到首个句号或前200字
m = re.search(r'(历史[:：]|原话|引用|上一轮|此前|09-\d{2}|当时|附[:：])', body)
seg = body[:m.start()] if m else body[:200]
future = r'(仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|需要一次|须再|还要)'
print('RED' if re.search(future, seg) else 'GREEN')
PY
```
But the current item's "上一轮" anchor may be before "仍需"; then seg excludes. If the anchor is after, maybe includes. We can say "若本条把上一轮原文以「原话/上一轮」锚出，则 GREEN；若没有锚点而把旧残留混在当前段，应判 RED，先加历史锚点再收口." This is good: it forces clear separation. But adding历史锚点 might violate逐字保留? It can be appended? The prescription says change格首待办,其余逐字保留. Adding an anchor before historical quote is not逐字保留. Hmm. But maybe the original already has "上一轮". Fact 5 says "上一轮留下的真实残留（原文：「……」）" The ledger might have "上一轮..." around it. Good.

Maybe we can avoid adding text. If current cell lacks anchor, then the old residual is not clearly historical; A3 should be red until you can show via a separate annotation? But that would block current item. However fact 5 says it's上一轮留下的; likely text says "上一轮...". Fine.

Need maybe mention "A3 词表不应包含单字『未』，因为中文『未核』『未复跑』是过去未做证据边界；如果它是当前未来义务，应写成『仍需核/仍需复跑』，由 future predicate 捕获." This is a key insight. Good.

Need maybe answer "残余为零" target: "残余" means future residual obligations, not literal characters. "零" means no unaddressed future action in current closure assertion. Historical unresolved quotes are not residual if superseded. An unresolved current "未核" boundary? Is that a residual? The project requires writing未核 boundaries. Does "未核" mean there is residual? It might be a known limitation, not a todo. If it requires action, it would be "仍需核". So the distinction is obligation vs boundary. Good.

Potential nuance: The project明文准则 requires products write "未核"边界. If a closure says "未核：该字段是否携带税率信息（合理但未验证）", is that a residual? It might be a known open question, not a future action. It could be considered residual if it affects correctness. But the project says allowed. So A3 must not treat it as假收口. Good.

Need maybe discuss "总体本来就脏" vs check. The 303 rows: 208 contain待办词. If A3's target is semantic, then 69% false positive. If target is literal no待办词, then 208 are non-compliant. But docstring says semantic; project policy says未核 allowed. So the check is wrong. However the ledger is dirty in the sense status cells mix history/current. That dirtiness is why simple checks fail. Correct action: make current/history explicit or scan current段. But not mass reclassify 303 as未办. Good.

Need maybe mention "闸1 already only checks new shapes and doesn't touch existing 21; A3整格 retroactively scans history. This asymmetry is evidence." Good.

Need final answer in Chinese. Let's compose elegantly.

Potential issue: The final answer should not be too long. Desired oververbosity 5. But complex. We can use headings and bullets. Maybe ~3000 Chinese chars. That's okay.

Let's draft final:

Start:
"我读到的事实/约束复述：..." concise bullet.

Then "裁决：选戊（乙的扫描面 + 丙的词表）." Then details.

Let's ensure all prompt points answered.

For iii, mention "若选(乙)/(丙)..." but we choose戊, say "同理，(戊) 也是改检查". Provide判据. Good.

For iv, "若选丁..." answer.

For v, provide command and sentence.

Let's write final now.
