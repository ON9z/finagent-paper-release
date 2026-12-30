# DeepSeek 咨询（2026-10-03 · 轮 177）：**冻结三问** —— ① 自动提示词 ② 三个备份目录 ③ 缺陷条目能不能关

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 用户常设授权逐字：「…遇到：裁决、设计类、**冻结问题**：…**决策最优后执行到底**。（我授权，我全部点头）」
> ⚠ **我喂它的全是实测**（⛔ 非推断）；⭐ 触发 = 用户点名的「冻结问题」= 解冻条件①。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。⛔ 不接受「都对」。三个问题【分别】回答，标号对应。
> 
> 【场景】单人-单机长期项目（一个 Agent 维护 · 多窗口并行），有一套「常驻规则」文件（下称**锚点**）。
> ⭐ 用户刚给的常设授权逐字：「以后遇到：裁决、设计类、**冻结问题**：请你先分析思考…详细内容通过 deepseek 顾问，
> 最终结合你的深度思考，**决策最优后执行到底**。做完继续不间断处理未收口。（我授权，我全部点头）」
> ⇒ ⭐ 其中「**冻结问题**」= 本仓冻结合同三类解冻之①「**人类明确指令**」⇒ **已解冻**（这是实测，⛔ 非我的推断）。
> 
> ════ 问题①：一个【每 30 分钟】触发的自动提示词要不要改、怎么改 ════
> 【实测事实】
> · 它有 1,390 字符，cron = `13,43 * * * *`，recurring=True。
> · 它的**第一句**逐字：「第一件事：读 `<文件X>` 的顶部『三十秒接手』+ 末尾『下一轮入口』」。
> · ⚠ **`<文件X>` 已退役**：它自陈「已不再是入口」（约 986,000 字节 · 190 块 · 每轮 +约 5,200 字节）。
> · ⭐ 替代它的是新的 O(1) 入口：`<状态文件Y>`（**定长 · 硬限 4096 字节**）+ `<指针文件Z>` ⇒ 指向一个 **≤4096 字节**的「块」。
> · 它还给了一份**冻结的 4 条工作入口清单**。⭐ 我实测：其中 **2 条**（逐字关键词）在**当前状态文件 + 最近 20 块**里 grep 命中 **0** ⇒ ⚠ **只活在已退役的文件里**。
> · `<状态文件Y>` 自己写着：「未收口 134/571 —— **已见底**：轮 101·轮 111·09-26 **三路独立 ⇒ 我方可动 ≈ 0** ⇒ ⛔ **别跑第 4 遍**」。
> · 提示词里另有硬规矩：**「⛔ 不询问用户」**；以及出口条款「若这一轮什么都没做成 ⇒ 输出一行说明卡在哪，⛔ 不要为凑动作而动手」。
> · ⚠ **实际观察**：这个提示词已**连续 5 轮**（每 30 分钟一轮）把轮次导向「读旧文件 → 无可动项 → 停」；
>   我逐条核过它点名的入口：2 条已死、1 条正被**别的并行窗口当天修改**（其账本格 53,000 字符、含当天日期戳）。
> 【我要的方案】给我**替换后的提示词全文**（⚠ 保持 ≤1,400 字符），并逐条回答：
>   (a) 那份**冻结的 4 条入口清单**：**整段删掉**、还是保留？——⚠ 我的判断是**删**（凡「清单」都会腐烂，而锚点本来就有「以锚点实际内容为准」的兜底）；⛔ 请反驳我如果不对。
>   (b) 怎么让**替换后的**提示词**不再腐烂**？（⚠ 它自己不能包含任何会过期的具体事实）
>   (c) 「⛔ 不询问用户」与「本轮收在『等用户裁』」**直接冲突**（实测：状态文件里同时有『我方可动≈0』与『这些归用户裁』）⇒ 怎么改这一句？
>   (d) 既然「我方可动 ≈ 0」，**30 分钟的周期**该不该降？还是改成「无事则静默」？
> 
> ════ 问题②：三个同名备份目录，该以哪个为准 ════
> 【实测事实】同一个「记忆目录」（仓外，非 git）的备份，被写进了**三个**不同路径：
> · **A** `<用户级>/memory-backups/` —— 25 个文件 · 816 KB · ⭐ **全局目录**（⛔ 不与项目绑定）
> · **B** `<用户级>/projects/<项目号>/memory-backups/` —— **314** 个文件 · 8.5 MB · ⭐ **项目级**
> · **C** `<用户级>/projects/<项目号>/memory/**memory-backups**/` —— 4 个文件 · ⚠ **在被扫描的记忆命名空间【里面】**
> 【谁能写】
> · 被 git 跟踪的代码里，**只有一行**提到这个名字，指向 **B**（一个清理脚本的常量）。
> · **A** 是**我的历次临时脚本**写的（⛔ 无跟踪代码写它）。
> · **C** 的写者**不在被跟踪的代码里**（⚠ 推断为并行窗口，⛔ 未核）。
> 【规则现状】常驻规则逐字只写「**备份写进 `memory-backups/`**，⛔ 别落 `memory/`」—— ⚠ **没写路径**，
>   而且它旁边自陈「只活在一条注释里 ⇒ **无人执行**」。
> 【我要的方案】选**唯一**一个为准 + 一个**可逆**的过渡（⚠ 本仓规矩：**移动可逆、删除不可逆 ⇒ 不得删**）。
>   并回答：C 在扫描命名空间内，除了「脏」以外，**会不会**造成实际危害？
>   ⚠ 请只根据我给的事实判，⛔ 不要假设你知道扫描器怎么写的 —— 需要我补事实就说。
> 
> ════ 问题③：一个缺陷条目能不能现在关 ════
> 【实测事实】
> · 条目甲 = 「一个『看起来只读』的 `--dry-run` 会**真的写库**」。
> · **修复已落地**（提交日期 T-2），且被 **3 个【双向】测试**锁住（含一个「缺列时**拒绝建列**」的边界）。
> · 条目甲的判据**第二半**（逐字「先核『有没有别的 `--dry-run` 也这样』」）⇒ ⭐ 我**今天实测 5/5**：全仓 5 个入口逐条判完，**无第二例**。
> · ⭐ 但**同一天**的第三方裁决逐字：「**条件性关，不是『现在就关』**」，并给出条件
>   **A** = 新建一个**独立**的「覆盖缺口」条目（理由：原条目混了两件事 —— ㈠「这个缺陷被修好」vs ㈡「这一类缺陷有守卫」）·
>   **B** = 关闭记录要写死「只关缺陷，不代表接线侧有回归保护，缺口见#」·
>   **C** = 关闭前做**最小接线侧验证**（临时库，用生产同参跑一次，断言非 dry 路径的选行/UPDATE/commit 行为）。
>   ⚠ 裁决另写：「**若 C 不做，则原条目最多标『已修复待验证』，⛔ 不翻已关**」，以及「**误关更贵**」。
>   ⚠⚠ **我自己的订正（2026-10-03，提问时写错了）**：本行原写「裁决另**逐字**写：…『**误关比不关更贵**』」——
>     ⛔ **那不是逐字，是转述**。逐字（`deepseek-a117-close-20261003.md` §4）为「**4. 代价比较：误关更贵。**」。
>     ⭐ 两者**同义不同字** ⇒ 我拿【自己的复述】当了【原文】⇒ ⚠ 险些让它变成一条**假引文**（判据见
>     `work-style-*`：引用必须核到源码）。⚠ 本次是在**把引文喂给顾问之前**自查抓到的，⛔ 未流出到顾问。
>     ⭐ **被标「逐字」的另有两处，已核**（源 = `deepseek-a117-close-20261003.md`）：① :5「条件性关，不是“现在就关”」②
>     :28「若 C 不做，则原条目最多标“已修复待验证”，不翻已关」—— **两处逐字为真** ✓（⚠ 我只在①句尾补了句号、②加了 ⛔/换了引号）
>     ⛔ **修正我上一句的措辞**：A·B·C 三条与「条目甲定义」在**我的提问里本来就是转述**（我没给它们标「逐字」）
>     ⇒ ⛔ 不适用「逐字为真」这个判据；⚠ 我只核了**标着「逐字」的那些** ✓
> · ⚠ 另有一条**并发事实**：该条目的账本格**当天**还有并行窗口在追加（格长 15,000+ 字符，含当天日期戳）⇒ ⚠ 我改整份账本有**后写静默覆盖**风险。
> 【我要的方案】在「用户已广义授权」这个新前提下，**该不该做 C 然后关**？还是**维持『已修复待验证』**更优？
>   ⚠ 请给**判据**（我复跑什么命令就能判定），⛔ 不要给「两种都行」。

### 结论（`content`）

① 结论：改；删 4 条入口清单；降频 + 无事静默。替换提示词如下（≤1400 字符；把 `<状态文件Y>`/`<指针文件Z>` 换成实名）：

```text
每轮：入口复位→推进未收口→收口/静默。

入口：读常驻锚点；只从锚点取当前入口与出口规则。无新声明时，读 <状态文件Y>（全量，≤4096B）+ <指针文件Z> 指向的当前块（≤4096B）。不读已退役大文件；除非当前块明确指向。锚点入口若指向已退役/超限物，改用 Y/Z 并报“锚点入口腐烂”。

行动项只取当前锚点/Y/Z中实际存在、未完成、未标“归用户裁”的项。历史清单、冻结清单、旧轮点名，一律不作为行动依据；未在当前入口出现即视为不存在。

遇裁决/设计/冻结：按用户授权先分析，经 deepseek 顾问，再结合深度思考，决策最优后执行到底；若最终只能用户裁，转阻塞报告。

执行前查并发：目标最近被其他窗口改动/账本含当天新增，不覆盖、不抢占，输出“冲突：<目标>”后停。有可动项：执行到底；每完成一项重读入口，继续，直到无可动项或只剩用户裁决。写状态/账本先读后写，只追加或最小 patch。

出口：唯一阻塞是用户裁决时，输出一次“待用户裁：<项/问题>”；无事可做则静默；平台必须输出时仅记内部一行“无事：<依据>”。不催问、不制造动作。⛔ 不向用户提问、不要求选择；允许陈述“待用户裁”。用户已裁则执行；未裁且状态未变，不重复输出。
```

(a) **删。你的判断对。** 清单必腐烂；当前入口才是唯一真相。若某条仍是规则，升格进锚点/当前块，不留在提示词里。

(b) **只留流程，不留事实。** 提示词只写：入口怎么读、行动项怎么判、并发怎么让、出口怎么收。所有具体条目、轮次、字节、日期、死/活清单，全部从锚点/Y/Z 实时读。路径用角色名，实名由锚点当前入口给。

(c) 改这一句：  
`⛔ 不向用户提问、不催办；但允许输出“待用户裁：<项>”作为阻塞状态。`  
即：不“问用户”，但可“报阻塞”。这不冲突。

(d) **降频，并且无事静默。** 30 分钟太密，已被 5 轮空转证明。改成事件触发优先；无事件则低频兜底，如 `13 */2 * * *` 或 `13 */4 * * *`。无事/重复待裁不输出；平台必须输出就只写内部日志一行。

② 结论：**以 B 为准**：`<用户级>/projects/<项目号>/memory-backups/`。  
理由：唯一被 git 跟踪代码指向；项目级；不在 `memory/` 扫描命名空间内；体量最大。A 是临时脚本写的全局目录；C 在被扫描命名空间内且写者不明。

可逆过渡：  
1. 冻结写入：规则写死“唯一写 B，⛔ 不写 A/C”。  
2. `mkdir -p B/.consolidation-YYYYMMDD-HHMM/{A,C}`  
3. `mv A B/.consolidation-.../A/`；`mv C B/.consolidation-.../C/`。不删、不覆盖，重名加后缀。  
4. 生成 manifest：源路径、文件数、字节、sha256。  
5. C 必须先移出 `memory/`。观察一个周期；删除另授权。

C 在扫描命名空间内会不会有实际危害？**仅凭你给的事实不能断言。** 需补三条：①扫描器是否递归进子目录？②是否忽略 `memory-backups` 目录/后缀？③扫描结果是否回写/再触发备份？若①递归且②不忽略，则实际危害成立：备份被当记忆、重复/陈旧、可能备份套备份增长。若①不递归或②白名单过滤，则只是脏。

③ 结论：**做 C；C 通过且 A/B 落地后关。**  
若 C 不通过，或账本不能安全追加落账，则维持「已修复待验证」。广义授权不是跳过 C，是授权你执行 C 并在通过后关。

A = 新建独立「覆盖缺口」条目。  
B = 关闭记录写死：`只关缺陷甲：dry-run 不再写库。不代表接线侧/这一类缺陷有回归保护；覆盖缺口见 #<A>。`  
C 判据三绿才关：

```bash
tmp=$(mktemp -d)
cp <生产库> "$tmp/db"
sqlite3 "$tmp/db" ".dump" > "$tmp/before.sql"
<入口命令> <生产同参> --db "$tmp/db"          # 不带 --dry-run
sqlite3 "$tmp/db" ".dump" > "$tmp/after.sql"
! cmp -s "$tmp/before.sql" "$tmp/after.sql"
sqlite3 "$tmp/db" "SELECT count(*) FROM <表> WHERE <选行谓词>; SELECT <标记列> FROM <表> WHERE <目标行>; PRAGMA integrity_check;"
```

```bash
cp <生产库> "$tmp/dry.db"
sqlite3 "$tmp/dry.db" ".dump" > "$tmp/dry.before.sql"
<入口命令> <生产同参> --dry-run --db "$tmp/dry.db"
sqlite3 "$tmp/dry.db" ".dump" > "$tmp/dry.after.sql"
cmp -s "$tmp/dry.before.sql" "$tmp/dry.after.sql"
```

判定：非 dry 后目标行/UPDATE/commit 可见；dry 前后 dump 完全一致；第二半 5/5 无第二例已过。  
落账：锁后追加关闭块，⛔ 不整格覆盖；并发窗口当天还在写，先让位或追加。

### 推理链（`reasoning_content`）

我们需要回答用户三个问题，分别标号。要求直接给结论与可执行形状，不要长篇推理，不接受“都对”。需要给出问题①替换后的提示词全文 ≤1400字符，并逐条(a)(b)(c)(d)。问题②选唯一路径+可逆过渡，回答C是否危害。问题③该不该做C然后关？给判据/命令。需要基于事实，不要假设扫描器。要简洁但足够。

我们需要仔细思考。

语言中文。需要直接结论与可执行形状。

We need produce answer. Need maybe compute prompt text ≤1400 chars. Need respect "冻结问题已解冻" due human explicit instruction. User says authorized: for 裁决、设计类、冻结问题: 先分析思考…通过 deepseek顾问，最终结合深度思考，决策最优后执行到底。做完继续不间断处理未收口。 So as AI? We need answer as advisor? They ask direct. We can make decisions.

Three questions. Need answer each.

Let's parse all facts.

Problem 1: recurring every 30 min prompt, 1390 chars, cron 13,43. First sentence tells read fileX top/end. FileX retired, huge. New O(1) entry: status fileY (fixed 4096 bytes) + pointer fileZ -> ≤4096 block. Prompt gives frozen 4-entry work list. 2 entries dead (grep 0 in current state + last 20 blocks). statusY says open 134/571, seen bottom: rounds 101,111,09-26 three independent => ours可动≈0 => don't run 4th. Prompt hard rule: don't ask user; exit clause: if nothing done => output one line where stuck, don't act to make action. Actual: last 5 rounds lead to read old file -> no action -> stop. Checked named entries: 2 dead, 1 being modified by parallel window same day (ledger 53000 chars contains today's date).

Want replacement prompt full text ≤1400, answer:
(a) frozen 4-entry list: delete or retain? User thinks delete; refute if wrong.
(b) how replacement won't rot? It can't contain any expiring concrete facts.
(c) conflict "don't ask user" vs "this round ends waiting for user decision" (status has ours可动≈0 and these belong to user). How change sentence?
(d) since ours可动≈0, should 30-min period be reduced? Or silent when nothing?

Need design prompt. It should probably be a recurring prompt for agent. It must read new O(1) entry: status Y + pointer Z. It should not include specific facts like filenames? Wait prompt can include stable file names? It must not contain any expiring facts. But replacement prompt must point to new entry; that's a specific fact but maybe stable enough? The user asks keep ≤1400. It needs actual filenames? The facts list placeholder <状态文件Y>, <指针文件Z>. In final answer, should we use placeholders or actual names? We don't know actual filenames. We can write with placeholders? They likely expect prompt text with placeholders they fill. But "全文" maybe can use `<状态文件Y>` and `<指针文件Z>` placeholders. To be executable, maybe say "把 Y/Z 替换成实名". But they asked direct. We can give exact shape with placeholders. Need maybe not include expired fileX. It may mention "入口以锚点为准" etc. Need no frozen list. Need no concrete work items. Need no "30分钟" maybe cron.

Prompt should tell:
- 每轮开始：只读锚点/常驻规则（or 状态Y + 指针Z? Need know anchor). Maybe first: 读锚点（常驻规则），再读 Y 顶部/尾部? The new entry is Y + Z. We can say: 入口只认：读 <状态文件Y>（全量，≤4096字节）与 <指针文件Z> 指向的块（≤4096字节）。若指针缺失/块超限，报一行并停。不要读已退役大文件 unless Y/Z explicitly point. But saying "已退役大文件" maybe expiring? Fine.
- Determine current next action from pointer block and status Y. Only do items explicitly in current block and verified present in anchor/Y/Z. Do not use any historical/frozen list. If item not present in current Y/Z or anchor, treat absent.
- Before action: check parallel window conflict: if target ledger/status has today's timestamp or updated within e.g. 30 min? Hmm need avoid conflicting. But shouldn't include expiring facts? Can include rule: 若目标在最近30分钟内被其他窗口修改（日期戳/mtime），不覆盖；改为输出冲突行。 But that's a stable rule. Need be careful.
- If no actionable item or only user decision: output one line "卡点：等待用户裁决 <问题>"?? But prompt says don't ask user? User wants change. Since "不询问用户" conflicts with "等用户裁". How modify? Maybe replace with "⛔ 不向用户提问；但若当前项唯一出口是用户裁决，本轮以『待用户裁：<项>』一行收口，不制造动作。用户未回不需要催问/重复询问。" This resolves conflict: not asking a question, just reporting blocked status. Or "允许陈述『归用户裁/等用户裁』，禁止要求用户立即回答或重复催办." Good.
- If nothing done and no user decision: output "无事可做：<依据>" and exit. If only waiting user: output "待用户裁：<项>" and exit. If actionable: do and continue? The authorization says "做完继续不间断处理未收口." But prompt recurring? Maybe within round continue until no actionable or need user? Need maybe say: 一旦有可动项，按锚点+授权执行到底；每完成一项重新读 Y/Z，直到无可动项或只剩用户裁决。 This aligns.
- It should not include specific entry list. It should be ≤1400 chars. Need count roughly. We can produce maybe ~800 Chinese chars. 1400 chars means characters count including spaces. Chinese char count as 1. Need ensure under 1400.

Need maybe use `recurring` prompt. We can include cron unchanged? The replacement prompt text only.

Possible prompt:

```
每轮只做入口复位与未收口推进。

1) 入口只认常驻锚点、<状态文件Y>（全量，≤4096B）、<指针文件Z> 指向的当前块（≤4096B）。不读已退役大文件；若 Y/Z 明确要求才读。
2) 行动项只取当前 Y/Z/锚点中实际存在、且未完成、未标“归用户裁”的项。任何历史清单/冻结清单/旧轮点名一律不作为依据；不在当前入口出现即视为不存在。
3) 执行前核冲突：若目标最近被其他窗口改动（mtime/日期戳/账本新增），不覆盖、不抢占；输出一行“冲突：<目标>”后停。
4) 有可动项：按锚点与用户授权决策最优后执行到底；每完成一项重读 Y/Z，继续下一项，直到无可动项。
5) 无可动项：若唯一出口是用户裁决，输出一行“待用户裁：<项/问题>”；否则输出“无事：<依据>”。两者都停，不制造动作，不催问。
6) ⛔ 不向用户提问、不要求选择；但允许陈述“待用户裁”。若用户已给裁决，按裁决执行；若未给，不重复催办。
7) 收口只写一行：动作/结果/冲突/无事/待裁。若需写状态或账本，先读后写，只追加/最小 patch；遇并发修改则让位并报告。
```

This is maybe 500 Chinese chars, under 1400. Need include "深seek顾问"? The user授权 says for 裁决、设计类、冻结问题: 先分析思考…详细内容通过 deepseek 顾问，最终结合深度思考，决策最优后执行到底. Should the prompt include this? Maybe yes: when遇到裁决/设计/冻结，走授权流程：先分析+deepseek顾问+深度思考，决策最优执行到底；除非最终出口是用户裁决。 But if prompt says no ask user, conflict? We can include. Maybe stable rule.

Need answer (a): Delete entire frozen 4-entry list. Rationale: list rots; anchor says actual content; current Y/Z O(1) is source. If any item still valid, it must be in current Y/Z/pointer. Keeping duplicates creates two truths and stale entries. Agree with user. Maybe mention if some entry is stable? still delete. No need refute.

(b) anti-rot: make prompt procedural and referential only: read live sources, no filenames? Wait it must name Y/Z. The only concrete facts allowed are stable "contracts"/paths? To avoid rotting, use stable role names and "以锚点实际路径为准" if path changes. But prompt itself contains <状态文件Y>/<指针文件Z>; if those change, rots. Better: prompt says "入口=锚点中声明的当前入口；先读锚点，取入口字段；若锚点未声明，读 <状态文件Y> + <指针文件Z>." Hmm still contains Y/Z. Maybe use placeholders and define "Y/Z 是锚点里的角色名，不写死版本/内容/清单". The prompt shouldn't include "current facts" like counts, dates, item names. It can include stable role/path if not expected to change. How to avoid rot: all dynamic info lives in anchor or Y/Z; prompt only references "锚点声明的当前入口". So maybe first line: "入口以锚点当前声明为准；若无声明，默认 <状态文件Y> + <指针文件Z>." This is resilient. But we don't know anchor content. Maybe okay.

(c) conflict: Replace "⛔ 不询问用户" with "⛔ 不向用户提问/不催办；但可输出『待用户裁：<项>』作为阻塞状态。" That resolves. Need maybe mention if only user decision, not "问", just "报". Good.

(d) Since ours可动≈0, should 30 min be reduced? Options: change cron to less frequent, or "无事则静默". Need decide. User asks "该不该降？还是改成『无事则静默』？" Need direct. Since recurring prompt itself can exit with one line; but if no action, every 30 min still wakes model, noise. But if parallel windows are active and user授权 "做完继续不间断处理未收口", maybe automated need catch when new action appears. However "我方可动≈0" and "已见底; 别跑第4遍" means running every 30 min likely waste. But if status changes by parallel windows, need maybe keep a cadence to pick up. Which is best? Could reduce frequency, but not silent? They ask "该不该降？还是改成无事则静默?" We can say: 不要降到0；也不要无条件静默。改为「事件触发 + 低频兜底」：cron 从每30分钟降到每2小时或每4小时；若无可动项，静默不输出（或只写日志不通知）。 But they asked "该不该降？还是无事则静默?" Maybe answer: 降频 + 无事静默 both. Since cron recurring cannot easily know? But prompt can decide. Need direct: 应该降频；同时无事静默。 30分钟太密且已被证明空转5轮。保留一个低频兜底（如 2h 或 4h）以捕获 Y/Z 更新。若系统支持事件触发（文件变更/指针变更），优先事件触发，低频 cron 兜底。 无事则静默（不输出用户可见行；可写内部日志一行）。 But earlier exit clause says output one line. For recurring automation, if silent means no notification. But if no action and no user decision, silent. If waiting user裁, maybe output? Hmm if waiting user, but user already knows? Could be silent? The prompt can output "待用户裁" once? But recurring every 30 min would repeat. Need avoid spam. Maybe if state unchanged since last wait, silent. But that requires state hash. Prompt can say: 若本轮结果与上次相同，静默。 But that's a concrete mechanism. Maybe okay.

Need decide exact answer for (d): 
- 降低频率至 2–4 小时；30分钟取消。
- 若无“新可动项/新冲突/新待裁”，静默，不输出。
- 若待用户裁且与上轮相同，也静默；只有首次或状态变化才输出一行。
- 若执行了动作，输出一行。
This is executable. But the prompt itself maybe should include "无事静默" vs "输出一行". Need reconcile with replacement prompt. We can mention after prompt: 若平台支持静默，把第5条改为“无事/重复待裁不输出；仅首次待裁输出”。 But user wants replacement prompt full text. Need include this behavior in prompt. We can write prompt with "无事则静默（不输出；若平台必须输出，仅记一行内部日志）". However earlier exit clause "输出一行说明卡在哪" in original. User asks c/d. We can modify.

Need maybe provide prompt with placeholders. Need maybe count. Let's craft final prompt carefully.

Potential final prompt:

```
每轮：入口复位→推进未收口→收口/静默。

入口只认常驻锚点当前声明；若无声明，读 <状态文件Y>（全量，≤4096B）+ <指针文件Z> 指向的当前块（≤4096B）。不读已退役大文件；除非 Y/Z 明确指向。任何历史清单、冻结清单、旧轮点名，一律不作为行动依据；未在当前 Y/Z/锚点出现即视为不存在。

行动项：只取当前 Y/Z/锚点中实际存在、未完成、未标“归用户裁”的项。遇到裁决/设计/冻结：按用户授权先分析，经 deepseek 顾问，再结合深度思考，决策最优后执行到底；若最终只能由用户裁，转阻塞报告。

执行前查并发：目标最近被其他窗口改动/账本含当天新增，不覆盖、不抢占，输出“冲突：<目标>”后停。有可动项：执行到底；每完成一项重读 Y/Z，继续，直到无可动项或只剩用户裁决。写状态/账本先读后写，只追加/最小 patch。

出口：若唯一阻塞是用户裁决，输出一次“待用户裁：<项/问题>”；若无事可做，静默（平台必须输出时仅记内部一行“无事：<依据>”）。两者都不催问、不制造动作。⛔ 不向用户提问、不要求选择；允许陈述“待用户裁”。若用户已给裁决，按裁决执行；未给且状态未变，不重复输出。
```

Count? Let's estimate. Chinese chars: first para ~200, second ~150, third ~150, fourth ~150. Total ~650. Under 1400. Good.

Need maybe mention "cron 降频" outside prompt. The prompt includes "静默". Good.

But maybe the prompt must be ≤1400 characters. It is. Need maybe replace placeholders with actual? We can note "把 <状态文件Y>/<指针文件Z> 换成实名；若锚点声明入口，则提示词不写死二者。" That's executable.

Problem 2: Three backup dirs A/B/C. Need choose唯一为准 + reversible transition. Facts:
- Same memory dir backup wrote to three paths:
A `<用户级>/memory-backups/` 25 files 816 KB global dir not project bound. Written by my temp scripts; no tracked code writes it.
B `<用户级>/projects/<项目号>/memory-backups/` 314 files 8.5 MB project-level. Only one line in git tracked code mentions name, points to B (cleanup script constant).
C `<用户级>/projects/<项目号>/memory/**memory-backups**/` 4 files. Inside scanned memory namespace. Writer not in tracked code; inferred parallel window, unverified.
- Rule currently only says "备份写进 `memory-backups/`，别落 `memory/`" no path;旁边自陈 only in comment无人执行.
- Need choose唯一为准 + reversible transition (move reversible, delete不可逆 =>不得删). Answer: C in scan namespace, besides dirty, could cause actual harm? Only based on facts, don't assume scanner. Need if need more facts say.

We need decide B as canonical. Because tracked code points B, project-level, largest/most files, not inside memory scan, likely correct. A is unbound global and temp scripts. C is inside memory namespace and only 4 files, writer unknown, bad. So canonical = B. Transition: don't delete. Move A and C into B under quarantine? But "不得删"; "移动可逆". Need avoid overwriting. Use move to B/_quarantine/... with manifest. But if B already has files with same names, need not overwrite; move to B/.import/YYYY... or B/_orphan/<source>/ with unique suffix. Reversible. But C is inside memory scan; moving it out is reversible (can move back if needed). Need ensure not delete. Then update rule/anchor: path = `<用户级>/projects/<项目号>/memory-backups/` only. But the question asks "选唯一一个为准 + 一个可逆的过渡". So:
- 唯一为准：B.
- 过渡：先冻结写入（所有写者改到 B 或经 B 唯一入口），然后 `mv` A 和 C 到 B/.consolidation-<timestamp>/A/ 和 C/，保留原相对路径、文件、mtime，生成 manifest (source path, count, checksum). Do not merge/overwrite; duplicates remain quarantined. C 移出 `memory/` 扫描命名空间（关键）。A 若可能被临时脚本引用，先 grep/改脚本，再移。 After no new writes to A/C for e.g. 7 days/one cycle, can decide later; deletion separate approval. This is reversible: `mv` back. But wait moving A/C into B makes B contain extra quarantine; but B is canonical. If scanner scans B? B is backup dir, not memory. Fine. If backup system backs up B, quarantine included. Could be okay.

Need answer C actual harm. We can only use facts. C is in scanned memory namespace. Actual harm depends on scanner behavior. From given facts alone: it can be ingested as memory content, causing backup files to be treated as live memory; duplicate/stale memory; possibly amplification because every scan sees backups of memory, then backups of backups? Need not assume scanner. The question says "除了脏以外，会不会造成实际危害？⚠ 请只根据我给的事实判，⛔ 不要假设你知道扫描器怎么写的 —— 需要我补事实就说。" So we must be careful: We don't know scanner. Based only on facts: C is inside namespace that is scanned. Whether that causes actual harm depends on scanner's filters/recursion/semantics. Given facts do not include scanner behavior. Therefore cannot assert actual harm. But can say the risk is not proven; one fact needed: does scanner recursively read directories named `memory-backups` inside `memory/`? If yes, then actual harm likely: backup copies become live memory, can be re-backed up, stale/duplicate entries, potential infinite growth if scanner writes memory and backup writes backup. If scanner ignores directories or only top-level files, then only dirty. Need ask for that fact. But user asked "会不会造成实际危害？" We can answer: 仅凭现有事实不能判定“实际危害”；可判定的是“可能被当作记忆命名空间内容”的入口暴露。要判定，需要补三事实: 扫描器是否递归、是否忽略目录名/后缀、是否对扫描结果有写回。 If any of first two yes/no? Let's phrase: 需要补：①扫描是否递归进入子目录；②是否按文件名/扩展名/目录名过滤；③是否会把扫描内容再写回记忆/生成备份。 在这三未核前，不能断言危害；但 C 必须移出扫描根，这是零成本可逆动作。 This is direct. They said need补事实就说. So final can say "不能判；补这3条可判". But they asked "会不会造成实际危害？" We can say "按你给的事实：不能确认实际危害；只能确认暴露在扫描命名空间内。若扫描器递归且不忽略该目录，则实际危害成立（备份被当记忆、重复备份/增长）；若不递归或白名单过滤，则仅脏。缺扫描器事实，需补①递归？②过滤？③是否回写？" That's okay.

Problem 3: defect item. Should do C then close? Or keep "已修复待验证"? Need decide under broad authorization. Need give判据 (commands to rerun) not "both". Need parse.

Facts:
- Item甲: "looks read-only --dry-run actually writes DB".
- Fix landed T-2, locked by 3 bidirectional tests incl "缺列时拒绝建列" boundary.
- Item甲 criterion second half: "先核『有没有别的 --dry-run 也这样』" => today tested 5/5: all 5 entries no second example.
- Same day third-party adjudication: "条件性关，不是现在就关", conditions:
  A = create independent "coverage gap" item (reason: original mixed two things: (i) defect fixed vs (ii) this class guarded)
  B = close record must state "只关缺陷，不代表接线侧有回归保护，缺口见#"
  C = before close do minimal wiring-side verification (temporary DB, production same args, assert non-dry path row selection/UPDATE/commit behavior).
- Adjudication also: "若 C 不做，则原条目最多标『已修复待验证』，不翻已关", and "误关比不关更贵".
- Concurrent fact: ledger cell same day has parallel window appending (15,000+ chars with today date) => editing whole ledger has last-writer silent overwrite risk.
- Need: under "用户广义授权" new premise, should do C then close? Or keep "已修复待验证" better? Give判据 (what command to rerun to decide). No both.

We need decide. Broad authorization says for 裁决/设计/冻结: analyze, deepseek, final deep think, decision optimal then execute. But third-party adjudication says conditional close. We can satisfy conditions A/B/C and then close. Should we do C? C is minimal wiring-side verification. If we can do it safely, yes. Under broad authorization, we can do C and close if passes. If C fails, keep. But user asks "该不该做C然后关？还是维持已修复待验证更优？" Need direct. I'd say: 做 C；只有 C 通过且 A/B 落地后，才关。若 C 不做或不能安全做（并发覆盖风险），维持“已修复待验证”，不关。 Since they ask should do C then close? We can say "该做 C 然后关" if conditions can be met. But need be careful with concurrency: editing whole ledger risk. Use append-only patch or coordinate. If can't safely write ledger without overwrite, then don't close? But we can do C and prepare close patch, but not edit whole ledger. The concurrency risk is manageable by appending? They say ledger cell same day has parallel window appending; editing whole ledger has last-writer silent overwrite. Need avoid overwriting. We can write to separate close record or use lock/append. If no safe write, maintain status. But question likely wants decision. Under broad authorization, we can do C. Then if passes, close with A/B. Need give commands to run for C.

Need design C. Minimal wiring-side verification: temporary DB, use production same args, assert non-dry path's row selection/UPDATE/commit behavior. We need give "判据（我复跑什么命令就能判定）". We don't know codebase, entry names. Need use generic placeholders. Could provide shell commands with placeholders:
- Identify dry-run flag and the 5 entrypoints? But for C just one fixed entry? Need assert non-dry path selection/UPDATE/commit.
- Use temp DB snapshot or schema. Run the command with `--dry-run` and without? Wait C is "最小接线侧验证：临时库，用生产同参跑一次，断言非 dry 路径的选行/UPDATE/commit 行为". Need verify that after fix, non-dry path still does write as intended? Actually defect is dry-run writing. C is wiring side: ensure non-dry path does select/UPDATE/commit, so not disconnected. It verifies the fix didn't just neuter write path or dry-run guard? Need run production-like command without --dry-run on temp DB and assert row selection/UPDATE/commit. Maybe also run with --dry-run and assert no write. But C specifically non-dry path. We can give commands:
1. Create temp DB copy: `tmp=$(mktemp -d); cp <prod_db> "$tmp/db.sqlite"` or use schema.
2. Snapshot before: `sqlite3 "$tmp/db" '.dump' > before.sql` or count/selected rows.
3. Run entrypoint with production args but DB pointed to temp, without `--dry-run` (non-dry): `<cmd> --db "$tmp/db" <prod args>`; capture exit code.
4. After: compute `after.sql`; assert expected UPDATE/commit via SQL: e.g., `sqlite3 "$tmp/db" "SELECT changes();"`? Need actual tables/columns unknown. Use placeholder: `SELECT <expected rows>;` and `SELECT <updated marker>;` and check not equal before. Also check `PRAGMA integrity_check`.
5. Also run with `--dry-run` on another temp copy: assert before/after identical (`cmp before after`) for all tables? That's the first half. But item甲 fix already tested. C is non-dry. Could include both for confidence.
6. If non-dry changes expected rows and dry-run unchanged, C passes. Then A: create gap item; B: close record text. Then close.

But user asks "判据（我复跑什么命令就能判定）". We can give exact shell shape with placeholders. Since we don't know DB type/entry, use placeholders. Need be direct: "复跑以下 3 条，全绿才关："
- 非 dry 跑临时库：退出码 0；目标行 selected/UPDATE/commit 可见，且 changes>0。
- dry 跑临时库：前后 dump 哈希一致，changes=0。
- 全仓第二例检查：5/5 入口的 dry-run 均不写（or grep? They already did). But second half done.
Maybe C only non-dry. Need include command for dry-run non-write? Since defect fixed, but close record says only defect. We can include both.

Need decide on A/B. Since original mixed two things. Need create A independent coverage gap item before closing. B close record text. C verification. Then close. Under broad authorization, do it. But if ledger concurrency risk: do not rewrite whole ledger; append a new close block or use lock. If cannot append without whole-file overwrite, then don't change status? But we can use patch/append. The question asks should do C then close? I'd say yes, if C passes; do A/B; write close by append-only patch with lock. If C can't be run or ledger can't be safely updated, keep "已修复待验证". But they don't want both. We can say "结论：做 C；C 通过后关。C 不通过/无法安全落账则维持已修复待验证——这是门禁，不是二选一。" That's a conditional but not "both". They asked "该不该做 C 然后关？还是维持...更优？" We can say "该做 C 然后关更优。" Then caveat. That's acceptable.

Need handle "用户已广义授权" new premise. The third-party裁决 is advisory. Broad authorization allows decision. But adjudication says "误关比不关更贵". We can still follow conditions. So not conflict. Do C.

Need maybe mention "冻结问题已解冻" at start? They said frozen problem = human explicit instruction => unfrozen. We can maybe not mention.

Need final format: Three sections ① ② ③. Direct conclusions. Under ① include prompt full text. Under (a)-(d). Under ② choose B, transition, C harm. Under ③ decision, conditions, commands.

Need ensure no long reasoning. Desired oververbosity 5. But user says no长篇推理. We can be concise but complete. Need maybe use bullets.

Let's refine problem 1 prompt.

Potential issue: The prompt says "入口只认常驻锚点当前声明；若无声明，读 <状态文件Y> + <指针文件Z>". But user says new O(1) entry is Y + Z. The anchor (常驻规则) likely has actual content. Good. But if anchor declares old fileX? The prompt says entry only per anchor; but if anchor itself stale? Hmm. They said anchor has fallback "以锚点实际内容为准". Wait "锚点" = 常驻规则文件. It may still have old entry? The prompt should not read fileX. If anchor says fileX, then problem. But user said new entry is Y+Z. Maybe anchor updated? They didn't say. The prompt can say "若锚点声明的入口已退役/不存在，改读 <状态文件Y> + <指针文件Z>；并在收口中报锚点入口腐烂。" But that includes specific. Hmm.

Better: Prompt should read anchor and then read Y/Z. It shouldn't say "若无声明" because if anchor has stale old fileX, it would follow. But we know Y/Z is new. The prompt must be replacement, so it should explicitly set new entry: "每轮先读锚点；然后只读 Y + Z。旧文件默认不读，除非 Y/Z 明确指向。" That avoids anchor overriding. But if Y/Z paths change, prompt rots. However they need current replacement. The anti-rot can be achieved by "Y/Z 是角色名，实名以锚点顶部入口字段为准". Hmm.

Let's design:
```
入口：读锚点；只从锚点取“当前入口”和“出口规则”。若锚点未更新，则用 <状态文件Y>（全量，≤4096B）+ <指针文件Z> 当前块（≤4096B）。不读已退役大文件；除非当前块明确要求。
```
This uses Y/Z as fallback if anchor not updated. But if anchor updated to something else, follow anchor. That's robust. But if anchor has old, fallback. But if anchor says old fileX, we'd follow anchor? It says "只从锚点取当前入口"; if anchor hasn't updated, fallback. But how know "未更新"? Could be if anchor points to retired file. Prompt can say "若锚点入口指向已退役/超限文件，直接改用 Y/Z，并报锚点入口腐烂。" That's a stable rule.

Maybe keep prompt not too complex. The user wants replacement prompt; likely they want it to use new O(1) entry. We can write:
```
每轮入口：锚点 + <状态文件Y>(≤4096B,全量) + <指针文件Z>→当前块(≤4096B)。不读已退役大文件，除非当前块明确指向。若锚点另有声明，以锚点当前入口为准；锚点入口若指向已退役/超限物，改用 Y/Z 并报“锚点入口腐烂”。
```
This has some logic.

Need maybe mention "4条入口清单" deleted. The prompt says no historical lists. Good.

Need include "deepseek顾问" in prompt? Maybe not necessary for automatic prompt? The authorization is for 裁决/设计/冻结. The prompt can include:
```
遇裁决/设计/冻结：按已授权流程（先分析→de seek顾问→深思考→最优执行到底）；若最终只能用户裁，转阻塞。
```
But if every round does this, maybe too heavy. It's fine.

Need maybe avoid "deepseek" if not available? User授权 says use deepseek顾问. Include.

Need maybe include "不询问用户" conflict. Our prompt says "不向用户提问、不要求选择；允许陈述待用户裁". Good.

Need maybe include "无事则静默" in prompt. Yes.

Let's count final prompt. I'll draft:

```
每轮：入口复位→推进未收口→收口/静默。

入口：读常驻锚点；只从锚点取当前入口与出口规则。无新声明时，读 <状态文件Y>（全量，≤4096B）+ <指针文件Z> 指向的当前块（≤4096B）。不读已退役大文件；除非当前块明确指向。锚点入口若指向已退役/超限物，改用 Y/Z 并报“锚点入口腐烂”。

行动项只取当前锚点/Y/Z中实际存在、未完成、未标“归用户裁”的项。历史清单、冻结清单、旧轮点名，一律不作为行动依据；未在当前入口出现即视为不存在。

遇裁决/设计/冻结：按用户授权先分析，经 deepseek 顾问，再结合深度思考，决策最优后执行到底；若最终只能用户裁，转阻塞报告。

执行前查并发：目标最近被其他窗口改动/账本含当天新增，不覆盖、不抢占，输出“冲突：<目标>”后停。有可动项：执行到底；每完成一项重读入口，继续，直到无可动项或只剩用户裁决。写状态/账本先读后写，只追加或最小 patch。

出口：唯一阻塞是用户裁决时，输出一次“待用户裁：<项/问题>”；无事可做则静默；平台必须输出时仅记内部一行“无事：<依据>”。不催问、不制造动作。⛔ 不向用户提问、不要求选择；允许陈述“待用户裁”。用户已裁则执行；未裁且状态未变，不重复输出。
```

Character count roughly:
每轮... 20
入口... ~200
行动项... ~100
遇裁决... ~100
执行前... ~150
出口... ~150
Total ~720. Good.

Need maybe "deepseek" spelled. Fine.

For (a): 整段删。理由: 清单会腐烂; 当前入口才是真相; 保留会制造第二真相. If a frozen entry is a stable contract, move it to anchor as a rule not prompt? Actually they ask "整段删掉、还是保留？" We can say: 删。若某条仍是规则，把它升格到锚点/当前块，而不是留在提示词。 Good.

(b): 不再腐烂: 提示词只含流程/角色/出口，不含具体条目、轮次、字节、日期、清单；所有动态事实从锚点/Y/Z实时读；路径用角色名，实名由锚点当前入口提供。 Good.

(c): 改法: 将「⛔ 不询问用户」改为「⛔ 不向用户提问/不催办；可输出『待用户裁：<项>』作为阻塞状态」。 If user already given授权, "待用户裁" only for真正保留给用户的项. Good.

(d): 降频 + 无事静默。 30m -> 2–4h or event triggered. 无事/重复待裁静默。 If platform cannot silent, write internal log only. Keep a low-frequency fallback. Direct.

Problem 2 details:
Canonical B. Why: B project-level, tracked code唯一指向, largest, outside memory scan. A global temp scripts, C inside scan and unknown writer. Transition:
1. 冻结写入: 更新锚点/规则: 唯一写 `<用户级>/projects/<项目号>/memory-backups/`。⛔ 禁止写 A/C。
2. 可逆归并: 创建 `B/.consolidation-YYYYMMDD-HHMM/`，用 `mv` 将 A 和 C 整个目录移入对应子目录（不删、不覆盖；重名加后缀）。记录 manifest: source, file count, bytes, sha256.
3. C 必须先从 `memory/` 命名空间移出。 
4. 观察一个周期（例如 7天或直到无新 A/C 写入），再决定是否清理；删除需另授权。
This is reversible: `mv` back. If C writer still writes after move, it recreates C; then find writer. Good.

C harm: Based on facts, cannot assert actual harm without scanner facts. Need补: ①递归扫描子目录？②忽略 `memory-backups` 目录/文件后缀？③扫描结果是否回写/再触发备份？ If recursive and no ignore, then actual harm: backups become memory, stale/duplicate, possible recursive backup growth. If not recursive/ignored, only dirty. Until verified, treat as quarantine and move out. This is direct.

Problem 3:
Decision: 做 C，然后关；但顺序门禁: A/B 落地 + C 通过 + 安全落账. If C fails or cannot safely write ledger due concurrency, keep "已修复待验证". Under broad authorization, this is optimal and respects "误关更贵". Need maybe mention "条件性关" is compatible; we are now satisfying conditions. "用户广义授权" doesn't bypass C; it authorizes doing C and closing if pass.

Judgment commands:
We need give commands. Let's create generic shell block.

```
tmp=$(mktemp -d)
cp <生产库> "$tmp/db"
sqlite3 "$tmp/db" ".dump" > "$tmp/before.sql"
<入口命令> --db "$tmp/db" <生产同参>              # 不带 --dry-run
sqlite3 "$tmp/db" ".dump" > "$tmp/after.sql"
sha256sum "$tmp/before.sql" "$tmp/after.sql"
sqlite3 "$tmp/db" "SELECT changes(); SELECT <目标行谓词>; SELECT <UPDATE标记列>;"
```
Need assert:
- 非 dry: `after.sql != before.sql`; 目标行/UPDATE/commit 可见；`changes()>0`? But `changes()` after new connection returns 0? Actually SQLite `changes()` returns rows changed by most recent statement, not persistent. In new connection, `changes()` is 0. Better use table queries. Use `SELECT count(*) FROM <目标表> WHERE <选择谓词>;` and `SELECT <标记列> FROM <目标行>;` before/after. Or compare dumps. To assert commit, after command exits, query new connection and see changes. That's enough. `PRAGMA integrity_check;`.
- dry: copy fresh DB, run with `--dry-run`, dump after, `cmp` identical; no changes. But C only non-dry. Include both:
```
cp <生产库> "$tmp/dry.db"
<入口命令> --dry-run --db "$tmp/dry.db" <生产同参>
sqlite3 "$tmp/dry.db" ".dump" > "$tmp/dry.after.sql"
cmp "$tmp/before_dry.sql" "$tmp/dry.after.sql"   # 必须相同
```
But if command has --dry-run not --db? We don't know. Use placeholders. We can say "把 <入口命令>、<库参数>、<目标表/谓词/标记列> 换成实名；三绿才关." That's executable enough.

Need maybe include second half check command:
```
grep -R --include='*' -n -- '--dry-run' <5入口> # 人工判 dry 分支不调用写函数
```
But they already did 5/5. For judgment, maybe not needed. But close condition includes second half already passed. We can mention "第二半已过，不需重审；若要复跑：对 5 个入口做 dry 临时库前后 dump 哈希一致". But command placeholder.

Need maybe specify close record B text: "只关缺陷甲：dry-run 不再写库。不代表接线侧/这一类缺陷有回归保护；覆盖缺口见 #<新条目A>。验证：T-2 提交 + 3 双向测试 + C 临时库非 dry 选行/UPDATE/commit 通过 + 5/5 无第二例。" Good.

Need mention concurrency: Do not rewrite 15k ledger. Use append-only or lock. If can't, don't close. "写账本：先锁/读当前格，追加关闭块，保留原内容；禁止整格覆盖." Good.

Need final answer not too long. But must include prompt full text. That's length. Overall maybe 1500-2000 Chinese chars. User wanted no long推理. We can be concise. Let's compose final.

Need ensure we answer all subquestions explicitly.

Let's draft final in Chinese.

Start:
```
① 结论：改。删4条清单。降频+无事静默。替换提示词如下（≤1400）：
```
Then code block with prompt. Then (a)-(d) bullets.

For (a): "删。你的判断对。..." Good.

(b): "只留流程，不留事实。..." Good.

(c): "改这一句：..." Good.

(d): "降。cron 改 0 */2 或 0 */4；无事/重复待裁静默；保留事件触发优先。..." Need maybe mention cron expression: original `13,43 * * * *`. To reduce to every 2h: `13 */2 * * *`? Hmm cron `13 */2 * * *` runs at minute 13 every 2 hours. Every 4h: `13 */4 * * *`. Direct. But user didn't ask exact cron? They asked 30分钟周期该不该降？ We can say 改低频如 `13 */2 * * *` 或 `13 */4 * * *`. Since original at 13,43. Good. "无事则静默" yes. If they want "还是", answer: 两者都做：降频作为兜底，无事静默作为输出策略。 If platform supports event trigger, use it.

Problem 2:
```
② 结论：以 B 为准。过渡：冻结写入 + mv A/C 到 B/.consolidation-.../，不删不覆盖，manifest；C 先移出 memory/。C 危害：仅凭现有事实不能断言；补①递归？②过滤？③回写？若递归且不过滤=>实际危害成立；否则仅脏。
```
Need maybe "唯一可逆命令形状":
```
mkdir -p B/.consolidation-$(date +%Y%m%d-%H%M)/{A,C}
mv A B/.consolidation.../A/
mv C B/.consolidation.../C/
find ... -type f -print0 | xargs -0 sha256sum > manifest
```
Good. But don't need too detailed. Could mention "重名加后缀".

Problem 3:
```
③ 结论：做 C；C 通过且 A/B 落地后关。若 C 不通过或账本不能安全追加，维持已修复待验证。判据三绿：
1. 非dry临时库：...
2. dry临时库：...
3. 并发账本：追加不覆盖...
```
Need maybe commands. Let's write concise shell placeholders:
```
tmp=$(mktemp -d)
cp <生产库> "$tmp/db"
sqlite3 "$tmp/db" ".dump" > "$tmp/before.sql"
<入口命令> <生产同参> --db "$tmp/db"          # 无 --dry-run
sqlite3 "$tmp/db" ".dump" > "$tmp/after.sql"
! cmp -s "$tmp/before.sql" "$tmp/after.sql"
sqlite3 "$tmp/db" "SELECT count(*) FROM <表> WHERE <选行谓词>; SELECT <标记列> FROM <表> WHERE <目标行>; PRAGMA integrity_check;"
```
And dry:
```
cp <生产库> "$tmp/dry.db"
sqlite3 "$tmp/dry.db" ".dump" > "$tmp/dry.before.sql"
<入口命令> <生产同参> --dry-run --db "$tmp/dry.db"
sqlite3 "$tmp/dry.db" ".dump" > "$tmp/dry.after.sql"
cmp -s "$tmp/dry.before.sql" "$tmp/dry.after.sql"
```
Need assert "非 dry 后目标行/UPDATE/commit 可见；dry 前后完全相同；第二半 5/5 已过". Then close record text.

Need mention A/B:
- A: 新建独立覆盖缺口条目。
- B: 关闭记录写死免责声明。
- C: 最小接线验证.
Then "关账本：锁后追加，不整格覆盖."

Need maybe mention "误关比不关更贵" so if any red, don't close.

Need maybe mention "用户广义授权" in ③: "授权不替换 C，授权是允许我执行 C 并在通过后关，不是允许跳过 C." Good.

Potential issue: The final prompt contains "deepseek 顾问" but user授权 says "详细内容通过 deepseek 顾问" maybe "deepseek" not "de seek". Good.

Need maybe ensure prompt ≤1400. The code block plus placeholders. Count maybe under. If final answer includes prompt plus bullets, okay.

Let's ensure no "长篇推理". We'll use direct bullets.

Need maybe mention "冻结问题已解冻" maybe in ①? Not necessary.

Let's now write final. Need be careful with markdown. Use code blocks for prompt and commands. Final answer desired oververbosity 5, so moderate.

Let's produce final.
