# DeepSeek 咨询（2026-10-03）：**「散文提到表名」算不算「有生产者」的证据**

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 喂进去的实测**本笔已自核**（AST 探针先喂正反样本；第一版朴素剥法已被自己证伪并换掉）。
> ⚠ 触发点：红闸 `test_no_producer_guard` 的**清单过期**那一半已修，本条是**另一半**（同一类）。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。
> 
> 【场景】单人-单机 A 股量化系统里**一个只读审计扫描器**（一个 Agent 维护，paper 阶段，未上线）。
> 它回答一个问题：**「某张数据表有没有【自动】写它的生产者？」**
> 
> ⭐ 用途极具体：它是一道「**永久豁免**」闸门的输入 —— 被判「无生产者」的表，会被**永久豁免**
>   「数据不新鲜就告警」这条判据（理由：它本来就**不该**天天更新）。
> ⚠ 而该闸门**出过真实事故**：一张**有生产者**的表被误判成「无生产者」⇒ 它**常年静默停更**、
>   没人发现。⇒ ⭐ **两类错误的代价不对称，这是全部问题的根**：
>   · **假阳性**（把读者 / 无关文字说成生产者）⇒ 那张表**逃过**告警 = **永久豁免** = 事故那一类
>   · **假阴性**（真有生产者却说没有）⇒ 那张表**被误报** = 多一次告警 = 只是噪声
>   ⇒ ⛔ 项目为此建了一份**显式假阴性登记清单**（条数 = 「已知漏了多少」，故意可见）。
> 
> 【扫描器形状】对每个表名，在**三个位置**找证据，规则**故意不同**：
>   ① 调度器 / handler 本体（两个大文件）：表名**出现**即算
>      （⚠ 理由：写者常在**库模块**里、本体只 `import` 它 ⇒ 本体里根本没有 SQL 字样）
>   ② 其余自动入口（`.bat` / 计划任务直接跑的 `.py`）：必须是**写语句**
>      （须含 `INSERT` / `CREATE TABLE` / `DELETE FROM` … 这类关键词）
>   ③ 一跳：①②拉起的 `.py` 脚本：同 ② 的写语句规则
>   ⚠ 匹配窗口 = 命中行 + **前 2 行**（多行 SQL 会把关键词与表名分在两行）
> 
> 【已发生的两次同型事故（实测）】
>   · 事故 1：某表在**入口文件的一句 `#` 注释**里被提到 ⇒ 扫描器把它从「已知假阴性」翻成「命中」
>     ⇒ 闭合式断言变红。修法 = **让扫描器按行剥掉 `#` 注释**。
>     ⚠ 剥完注释后另有 **3 张表在入口里的命中全归零** ⇒ 它们此前**一直靠注释的假命中**维持闭环
>     —— 当时的记录逐字写着「**判据原来在自我欺骗**」，这 3 张**如实改登记为假阴性**。
>   · 事故 2（**今天**）：一张表在**文档字符串（docstring）**里被提到
>     （一句「幂等 `DELETE`+`INSERT`」的描述）⇒ 同样算「命中」。
>     ⛔ 剥 `#` 注释那次**没覆盖 docstring** ⇒ **同一类缺陷的另一半还在**。
> 
> 【我今天的实测（⭐ 探针先喂了正反样本自检；⛔ 非推断）】
>   做法：用 AST 只把**【真正的 docstring】**（模块 / 类 / 函数体的首条字符串）整段置空
>         （**行号保持**，因为下游按行号定位），重跑扫描器与现状对比。
>         ⚠ **保留**三引号里的 **SQL 字符串**（那是真写语句，如 `"""INSERT OR REPLACE INTO <表>`）。
>         ⛔ 我第一版用朴素状态机剥「所有三引号」⇒ 把真 SQL 一起剥了 ⇒ 报出 4 张表假掉队；
>            **换 AST 后这 4 张全部回来了** ⇒ 这一步是本笔的关键纠错。
>   结果（全库 **42** 张受审计表）：
>     · 命中表数 **22 → 21**
>     · ⭐ **0 张表新增命中**（⇒ 说明我没剥错方向）
>     · ⭐ **只有 1 张表掉队**，它的 3 处命中**全是散文**：
>         ① 一行里表名是**另一个函数名的子串**（`fetch_<表名>s_direct`）——⚠ **连表名都不是**
>         ② 一行是描述「**跳过已覆盖日**」的**读者**语义
>         ③ 一行是**隔壁脚本**的「避免阻塞并发的 <表名> 回补」注记
>       ⇒ ⭐ **没有一处是写语句**。而该表**确实有真写者**（`INSERT INTO <表>` 在某个库模块里），
>         只是那个模块**不在①②③任何一级**里 —— 与已知假阴性同型。
>       ⇒ 剥 docstring 后它**如实**变成假阴性（要登记），而它现在那个「命中」是**假的**。
>     · 另有 **6 张表**丢了散文命中但**保留真命中**（🌰 某表 22 处 → 17 处）⇒ 判定不变。
> 
> 【问题】
> 【Q1】⭐⭐⭐ **该不该改？** ⭐ 请给**判据**，并正面回答我的自我质疑：
>   ⭐ 我的初步判断（请批判）= **该改** —— 但理由**不是**「命中数变准了」
>   （⭐ **今天没有任何一张表的最终判定会变**），而是「**剥注释**那次只治了这一类的一半，
>   同类已有**两个实例**，第二个还在」。
>   ⚠ **自我质疑**：本条修复今天**换来 0 个判定变化** ⇒ 这算不算**过度工程**？
>   ⭐ 请正面回答：**在「今天 0 判定变化、只为堵一个已发生过两次的类」的前提下，改还是不改？**
>   ⚠ 并请明确：**「已发生两次」是登记在册的事实**，还是我在**为改动找理由**？两者怎么区分？
> 
> 【Q2】⚠ 若改：**最小形状**是什么？
>   ⚠ 约束：⛔ 不许新增第三方依赖（**只用标准库**）· ⛔ 不许新增守护 / 告警 / 定时 ·
>   ⛔ 不许让扫描器**更吵** · ⚠ 现有取向是「**宁可多告警**」（因两类代价不对称）。
>   ⭐ 有没有比 AST **更便宜**的形状？
>     🌰 我试过的候选「要求写关键词与表名**同一行**」—— ⛔ **被否**：窗口取前 2 行是**刻意的**
>       （多行 SQL 会把两者分在两行）⇒ 这条会**砸掉真命中**。
>   ⭐ 还有别的吗？
> 
> 【Q3】⚠ **判据的机械化**：我怎么**自动**证明「剥 docstring 没把真写语句一起剥掉」？
>   ⚠ 我今天是自己喂正反样本（指定某 docstring 行必须空、某三引号 SQL 行必须留）
>   —— ⭐ 但这只覆盖**我知道的那几处**。
>   ⭐ 有没有一条**可复跑、能覆盖全部**的判据？（🌰 不变量式的：剥前/剥后**集合关系**必须单向？）
> 
> 【Q4】⚠ **为假条件**：什么观察会证明「按你判的做」是错的？
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
> · ⚠ 本项目已付过代价、可供你引用反制的几条：
>   「**一条存在但不在任何自动通路上的断言 = 不存在**」·
>   「**误拦有痛感 / 漏放无痛感 ⇒ 闸会系统性只治误拦**」（⭐ **正对本问题**：假阳性无痛感）·
>   「**闸的出口可能被它要拦的那句话本身满足**」·
>   「**改前先量：改完那个数变成几，与现在相同 ⇒ 你改的是别的东西**」·
>   「**照你看见过的那一次失败造的守卫，只在那个方向上有效**」（⭐ 剥 `#` 注释=只治了一半）

### 结论（`content`）

**Q1 结论：改。**  
判据：不是「命中数更准」，而是**非执行文本污染永久豁免闸门输入**这一类缺陷**已发生两次**（`#` 注释、docstring），且第二次仍在。  
今天 **0 个最终判定变化**不构成反对：它改的是**扫描器真值 + 假阴性登记完整性**。若你只关心今日 gate 输出，那确实无变化；但 gate 事故来自输入真值被污染。

自我质疑正面答：  
- **不是过度工程**，前提是两次事故已登记成可复跑回归样本。  
- 若没登记，只是在为改动找理由；先登记，再改。  
- 「已发生两次」是登记在册的事实 = 有表名/文件/行/旧命中原因/剥后预期，CI 可复跑。不是口头风险推演。

**Q2 最小形状：**  
保留现有扫描器，只加一个预处理层：

1. 先跑现扫描器，只拿**当前有命中的 `.py` 候选文件**。  
2. 对候选文件用标准库 `ast.parse`。  
3. 只收集**真 docstring** span：  
   `Module / ClassDef / FunctionDef / AsyncFunctionDef` 的 `body[0]` 是 `Expr(Constant str)` 时，取该字符串节点的 `lineno / col_offset / end_lineno / end_col_offset`。  
4. 只把这些精确 span 用空格替换，**保留换行、保留行号**；不要整行清空，避免同行真代码；不要碰非 docstring 三引号，如 `"""INSERT..."""` 作为参数/赋值时。  
5. 用处理后的文本重跑原规则。  
6. 若因此掉队，同一变更里必须进**显式假阴性登记**，不许静默。

比 AST 更便宜？  
没有更便宜且正确的通用形状。`tokenize` 自写 docstring 判定更贵；状态机会砸真 SQL；「要求同一行」已被否。能省的是：只 AST 解析候选文件，不解析全库。

**Q3 机械化证明：**  
可复跑判据，CI/扫描器自检：

- 必要不变量：`after_hits ⊆ before_hits`。出现新增命中 ⇒ fail。  
- 充分不变量：对每个文件，被修改字符集必须恰好等于 docstring span 集；非 docstring 源文本逐字符不变。  
- 更强检查：原 AST 删除 docstring `Expr` 后，与剥后 AST 忽略位置比较相等；不等 ⇒ fail。  
- 掉队解释：每个丢失 hit，其窗口内至少一个必要组件（表名或写关键词）落在 docstring span 内；若两者都在 span 外仍掉，⇒ fail。

**Q4 为假条件：**  
出现任一即证明我判错：

- 有真写者的表因剥 docstring 丢命中，并变成永久豁免 / 未登记。  
- 非 docstring AST 变化，或真 SQL 三引号字符串消失。  
- 那张掉队表其实在①②③内有可执行写语句，只是被误当散文。  
- 两次事故无法转成已提交失败用例。  
- 改后新增未登记假阴性，或扫描器更吵。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need directly conclusions and executable shape, no lengthy reasoning. Need address Q1-Q4. Need satisfy constraints. We need reason carefully but final concise. We can include criteria, shapes.

Need understand scenario. We need answer Q1 should change? Need judge. Q2 minimal shape, cheaper than AST? Q3 mechanical proof stripping docstrings didn't strip real SQL. Q4 falsifier.

Need maybe propose algorithm. Need think.

We are to act as quant/audit scanner. Need answer.

Let's parse. Scanner checks table has auto writer. Three locations:
1 scheduler/handler body (two big files): table name appears counts (because writer may be in lib module imported)
2 other auto entry (.bat/.py scheduled): must be write statement keywords within hit line + prev 2 lines.
3 one-hop: .py scripts invoked by 1/2: same write statement rule.
Window hit line + previous 2 lines (or line + preceding 2? says 命中行 + 前2行). Need strip # comments. Now docstrings false positives. They used AST blank true docstrings (module/class/function first string) preserving line numbers; keep triple-quoted SQL strings. Result 42 tables, hit 22->21, 0 new, only 1 drops, its 3 hits all prose; table has true writer in lib module not in levels. So after stripping, becomes false negative (registered). 6 tables lose prose hits but keep true.

Q1: Should change? Initial judgment yes but reason not hit count accurate; because strip comments only half, class has two instances, second remains. Self-doubt: 0 decision changes today => overengineering? Need answer: Yes change, because false positive is asymmetric costly (permanent exemption). Today 0 final decisions only because the one table with false hits already has no valid hits? Wait if it drops, it becomes false negative. But current scanner says has producer, so it doesn't need exemption? Let's clarify. The scanner answers "has auto writer?" If judged no producer, table permanently exempt from freshness alarm. False positive (reader/unrelated text said producer) means table escapes alarm = permanent exemption? Wait if scanner says has producer, then not exempt. If no producer, exempt. Wait mistake: The question: "被判「无生产者」的表，会被永久豁免「数据不新鲜就告警」". If scanner false positive (reader/unrelated text said producer) then it says has producer -> NOT exempt -> gets alarm? That seems opposite of given: They said 假阳性（把读者/无关文字说成生产者）⇒ 那张表逃过告警 = 永久豁免 = 事故. Wait "无生产者" gets exempt. If false positive says has producer, then not exempt; how escape? Maybe scanner's output for "no producer" used to exempt? Let's re-read: "它回答：某张数据表有没有【自动】写它的生产者？ 用途：被判「无生产者」的表，会被永久豁免「数据不新鲜就告警」... 两类错误: · 假阳性（把读者/无关文字说成生产者）⇒ 那张表逃过告警 = 永久豁免 = 事故那一类 · 假阴性（真有生产者却说没有）⇒ 那张表被误报 = 多一次告警 = 只是噪声"

This is contradictory if "有生产者" means no exemption. Maybe labels "假阳性" in detection of "no producer"? Let's define positive = has producer? If false positive = says has producer when actually no producer. Then table with no producer is not exempt? Wait if no producer should be exempt (shouldn't update daily). If scanner says has producer, it will not be exempt, so it will alarm stale. But they say escape alarm = permanent exemption. Hmm maybe the gate is "if no producer, permanently exempt from freshness alarm"; if scanner false positive says reader as producer, then table with actual producer? Wait事故: a table with producer was misjudged as "no producer" => permanently exempt => stopped updating silently. That's "false negative" if positive=has producer? They call "有生产者的表被误判成「无生产者」". In their error list: "假阳性（把读者/无关文字说成生产者）⇒ 那张表逃过告警 = 永久豁免 = 事故那一类". Wait reader/unrelated text as producer but table actually no producer? Then no producer should be exempt, so saying has producer would prevent exemption. Not escape.

Maybe the scanner is for "no producer" detection? It scans for evidence of producer; if finds evidence, it considers "has producer". But maybe the exemption gate is: "if scanner says has producer, we assume no need to monitor? Actually if has producer, data should be fresh, so alarm if stale. If no producer, exempt. So saying has producer causes alarm, not escape. Saying no producer causes exemption, escape. Thus false positive as "reader as producer" would cause false alarm. The事故 of table with producer misjudged no producer is false negative (miss producer). But they wrote opposite. Need reconcile.

Maybe "永久豁免" is for "数据不新鲜就告警" when table has no producer? Yes. Accident: table has producer but scanner said no producer -> exempt -> stops updating silently. That is false negative in producer detection (missing producer). They call this "假阳性" maybe positive = "no producer"? They define: "假阳性（把读者 / 无关文字说成生产者）⇒ 那张表逃过告警 = 永久豁免 = 事故那一类". Wait if it says reader as producer, scanner says has producer, not exempt. Unless the gate exempts if it finds "生产者"? No, "被判「无生产者」的表，会被永久豁免". So no.

Maybe there is another layer: Scanner finds evidence of producers to maintain "known false negatives" list. Let's parse the "显式假阴性登记清单（条数 = 「已知漏了多少」". They have list of tables that scanner says no producer but actually have producer. If scanner false positive (unrelated text counts as producer), then table leaves false-negative registry and is considered has producer. But if it actually has no producer? Hmm.

They mention事故1: 某表在入口文件的一句 # 注释里被提到 ⇒ 扫描器把它从「已知假阴性」翻成「命中」⇒ 闭合式断言变红。修法 = 让扫描器按行剥掉 # 注释。剥完注释后另有 3 张表在入口里的命中全归零 ⇒ 它们此前一直靠注释的假命中维持闭环 —— 当时记录逐字写着「判据原来在自我欺骗」，这 3 张如实改登记为假阴性。

This clarifies: The scanner scans for hits (evidence of producer). Tables in "known false negatives" are those scanner has no hit but known actual producer. If a known false negative table gets a hit from comment, scanner "命中" (has producer evidence) and thus closes assertion? It flips from false negative to hit. That makes assertion red because known false negative list expects no hit? Or closure? If it was in false-negative registry, but now scanner finds hit, maybe they thought fixed? But comment false hit caused assertion red? They removed comments; 3 tables lost all hits and were registered as false negatives. So comment hits were fake and had been keeping them "closed" (not in false-negative list?) Wait "它们此前一直靠注释的假命中维持闭环" means they were not registered as false negatives because scanner had fake hits. Removing comments made them drop to no hits; then registered as false negatives. So fake hits can hide false negatives. But in terms of exemption: If scanner has hit, table not exempt? If scanner no hit, table exempt? Wait if no hit means "no producer" -> exempt. False hit means scanner says has producer -> not exempt. That would cause more alarms, not silent stop. But they say事故: table with producer misjudged no producer => exempt => silent. That is missing hit. How do fake hits cause that? Fake hits on some tables hide actual false negatives? Hmm.

Maybe "永久豁免" is for tables with no producer. If scanner false negative (says no producer though has one) -> exempt -> accident. They want avoid. False positives (says producer though none) -> not exempt -> unnecessary alarms. They said false positives escape alarm? Maybe typo? Let's trust their asymmetry but semantics confusing. They say "假阳性（把读者 / 无关文字说成生产者）⇒ 那张表逃过告警 = 永久豁免 = 事故那一类". Wait if scanner says has producer, why escape? Unless the gate is "if scanner finds evidence of producer, we don't need freshness alarm because producer exists and will update"? Wait freshness alarm is for tables that should be updated. If has producer, you DO need alarm to detect producer stopped. If no producer, exempt. So conversely.

Maybe "数据不新鲜就告警" could be for tables that are expected to be manually updated? No.

Let's focus on given: They define asymmetric cost: false positive (reader as producer) => table escapes alarm = permanent exemption = accident class. So according to them, false positive in producer detection leads to exemption. That implies scanner output "has producer" leads to exemption? Maybe their gate is "if scanner says has producer, then table is auto-managed, so freshness alarm is permanently exempt"? That would be weird: auto-managed should have freshness alarm. But maybe the alarm is for "data not fresh because no producer"? Hmm.

Let's not challenge semantics; use their stated cost: false positives are dangerous; false negatives are noise. They want reduce false positives even if no decision change today? Need answer Q1.

Need interpret "今天 0 判定变化" from their实测: Hit table count 22->21. Only 1 table掉队. That table has true writer in lib module not in scope, so after stripping docstring it becomes false negative (registered). Its current hit is fake. Wait if it becomes false negative, then scanner says no producer though actually has producer. That is a decision change: from hit to no hit. They say "今天没有任何一张表的最终判定会变" perhaps because that table's hit was fake, but actual classification? Wait they say "只有 1 张表掉队...而该表确实有真写者...不在①②③任何一级...与已知假阴性同型. 剥 docstring 后它如实变成假阴性（要登记），而它现在那个「命中」是假的." So final判定 changes from has producer to no producer? If no producer classification leads to permanent exemption, that would cause accident! But they say it's actually false negative, so it should be registered, not exempt? They have explicit false negative registry. So final判定 maybe "known false negative" not "no producer"? Need distinguish scanner hit vs gate. The scanner's output "无生产者" would be exempt. But if table is in explicit false negative registry, it is known to have producer, so maybe not exempt? The registry is for known scanner misses; they probably override to not exempt? Hmm.

They say "该表确实有真写者...只是模块不在①②③任何一级...与已知假阴性同型. 剥 docstring 后它如实变成假阴性（要登记），而它现在那个命中是假的." If it becomes false negative, they register it. But if false negatives are "真有生产者却说没有" -> table被误报 = noise. Wait "被误报" maybe because they use false negative registry to trigger alarms? Actually if scanner says no producer but known false negative, they don't exempt? So it will alarm. So final gate may not change? Let's parse: "显式假阴性登记清单（条数=已知漏了多少，故意可见）". If a table is registered as false negative, it is known scanner misses producer, so maybe they do NOT give permanent exemption; thus it will get freshness alarm. So current fake hit (has producer) also not exempt? Then final gate no change. Ah! That resolves: The gate "permanent exemption for no producer" only applies if scanner says no producer AND not in false-negative registry? Or false-negative registry is used to prevent exemption? They say false negative => table被误报 = more alarms. So if registered as false negative, it gets alarms. If fake hit says has producer, it also gets alarms. So final alarm behavior unchanged. The difference is internal truth/registry: it should be in false negative list. But if not, and later scanner changes? Hmm.

Accident: table with true producer misjudged no producer => exempt => silent. To prevent, they maintain false-negative registry: known misses get alarms. If fake hit prevents registry, then if later fake hit removed, it becomes no producer and maybe exempt? Wait if fake hit currently says has producer, not exempt, so alarms. If fake hit removed and not registered, then no producer -> exempt -> accident. So they must register it when stripping. That is important. The current fake hit masks a false negative; if you remove fake hit without registering, you'd create accident. With registration, final gate remains alarm. Thus today 0 final alarm changes only if you register the dropped table. But the scanner change itself changes hit count; final gate no change because registry compensates. The reason to change is to stop self-deception, ensure false-negative registry truthful. Overengineering? Need answer.

Q1: Should change? Need give判据. Maybe: Change iff (a) defect class is systematic and already produced real false positives, (b) fix can be mechanically validated, (c) no new false negatives unregistered, (d) no extra dependencies/noise. Since already two instances same class (comments/docstrings), and fix is local to scanner pre-processing, not runtime. Even 0 final decision today, because it changes the input to permanent exemption gate and registry: false positives hide unknown false negatives. "已发生两次" is registered fact? They say two real incidents recorded. The distinction: Is it registered? Need answer: It is registered in事故记录/测试 case? If not in code as regression test, still fact but not mechanized. You distinguish by: evidence must be a reproducible test case with before/after and table names, committed to repo; if only memory/verbal, it's rationale not fact. A change is justified by reproducible past incident + regression test, not by "future risk" alone. For this case,事故1 has修法;事故2 today has实测 table and hits. That is registered if you commit fixture. If not, first step is to freeze it as regression fixture. If "已发生两次" only in chat, not registered, then it's rationale. But scenario says "已发生的两次同型事故（实测）" and "当时的记录逐字写着". So likely registered. Need state: if not in test/fixture, treat as not registered; commit it before changing. But Q1 asks正面回答: 改还是不改? We should say 改，但必须带登记/回归测试. If no budget for test, don't改? Hmm.

Need answer Q2 minimal shape. They used AST to blank true docstrings. Need propose minimal shape. Constraints: stdlib only, no new daemons, no noisier, orientation prefer more alarms. They ask "有没有比 AST 更便宜的形状? 候选 same line rejected. 还有别的吗?" Need think.

We need strip docstrings from code before scanning, preserving line numbers and keeping triple-quoted SQL strings. AST is stdlib, not third-party. Is there cheaper than AST? Maybe use `tokenize` module. Standard library `tokenize` can identify STRING tokens and comments. It can distinguish docstring? Not directly but we can identify strings that are docstrings by syntax context: a STRING token that is the first statement in a module/class/function. Tokenize lacks grammar but can track indentation and maybe `def/class` and `:`? Could be complex. AST is robust and stdlib. Cheaper maybe: use `ast.parse` and `ast` only to collect line ranges of docstrings, but that's what they did. Minimal shape: keep AST generation, but only for files in scope? Actually scanner scans three positions. Need apply to all candidate files? It should strip true docstrings in all scanned text (entry files, handlers, one-hop scripts) before matching. Keep comments? Already strips #. Need not blank entire string? Need replace docstring lines with spaces/newlines preserving line count. Need not modify files. Use `ast.parse` per file; walk Module/ClassDef/FunctionDef/AsyncFunctionDef; if body first Expr and value Constant str, get lineno/end_lineno; blank those lines (or columns) preserving newline. Need handle multiline strings? Docstring can be parenthesized? Docstrings are string literal expression as first statement. `ast.get_docstring` can retrieve but need node. Need collect docstring node. Use `ast.walk`? For each node with body. For Module, ClassDef, FunctionDef, AsyncFunctionDef. Check first stmt is Expr and value is Constant str. Then blank the source lines from node.lineno to node.end_lineno. But if docstring has code after on same line? Python allows `def f(): "doc"; x=1`? The docstring is first statement; could share line? `def f(): "doc"; return 1` — AST node lineno/col_offset/end_col_offset. If blank entire line, would erase code on same line. Need preserve columns? To avoid stripping real code on same line. Minimal: blank only the exact span of docstring node, not whole line. Use `ast.get_source_segment`? Or use line offsets. Since downstream line-based, preserving line numbers only, can replace characters from start to end of docstring span with spaces, leave rest of line. Need handle multi-line: replace from start line col to end line col, blank intermediate full lines? Actually docstring span may cover multiple lines; there could be code after closing quotes on same line. Need blank only string literal span. For intermediate lines, entire line is inside string. For first line, blank from col_offset to end of line? For last line, blank from start to end_col_offset. For middle lines, blank entire line. Use source splitlines(keepends=True). Need maintain newlines. Or simpler: use AST to get docstring node, then use `ast.get_source_segment`? To blank exact span:
- lines = source.splitlines(keepends=True)
- For node lineno..end_lineno (1-indexed)
- For first line: keep prefix before col_offset, replace chars from col_offset to len(line without newline) with spaces? But if end_lineno same, replace up to end_col_offset.
- For middle lines: replace all non-newline chars with spaces.
- For last line: replace from 0 to end_col_offset.
Need account indentation? For multi-line docstring, first line starts after indentation. The indentation before docstring is not part of node; keep it. For middle lines, the string content includes indentation? Actually line content includes spaces inside string? AST col offsets for multiline string token: first line col_offset at opening quote; end_col_offset at closing quote end. For lines between, entire physical line is part of string literal? The newline and any characters are inside string? Yes for triple-quoted string, lines between are inside string, but physical line may have leading spaces that are part of string content. So blank entire line except newline. For last line, replace up to end_col_offset. If there is code after closing quote, preserve.

Alternatively simpler: For each docstring node, replace the substring from start to end with spaces and newlines. Since line numbers preserved. Need not use AST to parse all? Yes.

But Q2 asks "有没有比 AST 更便宜的形状?" Maybe answer: No cheaper robust shape than AST; `tokenize` can be cheaper runtime but more code/logic to disambiguate docstrings, so not cheaper in maintenance. Minimal shape is AST-based, not AST to strip all triple quotes. But maybe "更便宜" can be "只对命中候选文件做 docstring 剥离，而不是全库文件" to reduce cost. But scanner already scans all? Could first run current scanner to get candidate lines, then only parse files with hits? Need ensure no new hits? Stripping docstrings cannot add hits, only remove. To avoid false positives, you only need apply to files that have hits. So minimal: keep current scanner, then for each hit in a file, determine if hit line is inside a true docstring; if yes, drop. This requires AST per file with hits. That is minimal and avoids changing scanner pipeline? Need preserve window. But hit line may be table name in docstring; window includes preceding lines. Need if table name line is in docstring, drop. What if write keyword is in docstring and table name outside? The rule: table name命中 line +前2行; if any of those lines are in docstring, should we ignore that part? Need strip docstrings before matching because keywords in docstring can combine with table name outside? Example docstring contains INSERT, next line code contains table name? Window includes前2行, so docstring keyword might false-positive with table name in code. So need strip docstrings from entire scanned text before matching, not just drop hits whose table-name line is docstring. But if you only remove docstring lines, then keyword in docstring gone. So yes preprocess file text.

Could use `tokenize` to remove comments and docstrings? `tokenize` can identify COMMENT and STRING tokens. But cannot know docstring without AST. However maybe heuristic: remove all triple-quoted strings that are not SQL. They tried state machine removed all triple quotes, lost SQL. We need keep SQL. Could identify SQL strings by content containing write keywords? But that would be circular and could keep docstrings that mention SQL. Not safe. AST is correct.

Could use `ast.get_docstring`? Need node. AST stdlib.

Potential cheaper than AST: Use `tokenize` to blank `COMMENT` and also blank `STRING` tokens that are at statement start? Need identify statement start via previous significant tokens. For module/class/function body, a STRING token is docstring if it is the first token after INDENT/DEDENT/colon/newline at body start. But tokenize alone can track? Complex. Not cheaper. AST is simpler and stdlib.

Another shape: Run scanner in two passes:
- Pass A current scanner (with # stripped).
- Pass B same but additionally blank docstrings using AST.
- Compare B hits subset of A hits. If not subset, fail closed (do not apply) or alert. This is invariant for Q3. But minimal shape for change? The actual scanner should use B. For self-check, use A as oracle? Since stripping docstrings can only remove text, hit set should be subset (no new hits). But not sufficient: could remove real SQL. Need check SQL preservation. Need Q3.

Q3: Mechanically prove/Automate that stripping docstrings didn't strip real write statements. Need cover all. They tried positive/negative samples. Need invariant.

We can propose:
1. Subset invariant: For every table, `hits_after_docstring_strip ⊆ hits_before_docstring_strip` (because only removing characters). If any new hit appears, bug/false negative? Actually stripping can't add hits, so if new hit appears, bug. This they already observed 0 new.
2. Preservation invariant for write statements: For every matched write statement in before set that is not inside a true docstring, it must remain. How to prove mechanically? Need compare token streams? We can use AST to identify all string literals that are not docstrings and contain SQL write keywords? Or better: The stripping operation only blanks AST nodes that are true docstrings. Need prove by construction: AST identifies docstrings by language rules; any triple-quoted SQL string not a docstring is not blanked. But to mechanically verify implementation, use an oracle:
   - Parse file with AST. Collect docstring spans.
   - For every hit in before, determine if its "write keyword" token / table name occurrence lies within a docstring span.
   - If hit remains after stripping iff at least one required component (table occurrence and write keyword within window) lies outside docstring spans? Actually if both table and keyword outside, hit remains. If one inside docstring and one outside, stripping removes that component, so hit may drop. That's intended if docstring supplied false component. But if a real SQL string is inside docstring? Wait true docstring can contain SQL text, but it is not executed. So should be stripped. If a docstring contains `INSERT INTO table`, that's prose, not real write. Should drop. If a real SQL string is assigned or executed, not a docstring, kept.
   - Need ensure no actual write statement is inside a true docstring. By Python semantics, a docstring is an expression statement with no effect. It cannot execute SQL. So any SQL text inside true docstring is not a write statement. Thus stripping true docstrings cannot remove real write statements. This is a language-level invariant. But implementation could misclassify non-docstring as docstring. To verify implementation, compare AST docstring spans against a conservative lexer? Maybe use Python's own `ast.get_docstring`? Actually if we use AST correctly, it's by definition. Need mechanical proof: write a test that for every STRING token containing write keyword, assert it is either not in docstring span or if in docstring, the AST node is indeed a docstring. But if implementation uses same AST spans, tautological. Need independent? Could use `tokenize` to list all STRING/ FSTRING tokens with SQL keywords; for each, if it is stripped, assert its start line is the first statement of module/class/function. But that's same AST. Hmm.

Maybe better: Instead of pre-stripping, do scanning at AST level: only consider write statements in executable context. For each candidate hit, use AST to check if line is inside a docstring. This inherently avoids stripping real SQL. But Q3 wants prove no real write statements stripped. We can define invariant:
- Let D be set of spans identified as docstrings by `ast` node types Module/ClassDef/FunctionDef/AsyncFunctionDef first Expr Constant str.
- For every write-keyword occurrence in a string literal that is NOT in D, the stripped text must still contain it. This is guaranteed by implementation if it only blanks D.
- Mechanically check: After stripping, for each file, tokenize both original and stripped; for every STRING token in original containing any write keyword, if its span does not intersect D, there must be a corresponding STRING token in stripped at same coordinates with identical content modulo spaces? Actually if we blank only D, non-D strings unchanged. So we can assert non-D source segments unchanged. Simpler: Build a mask of characters to blank. Assert every AST node that is not a docstring (or at least all `ast.Call`/`ast.Expr` with string? no) is outside mask. But if we blank exact docstring spans, by construction.

Need answer likely: Use AST to collect docstring spans; then invariant:
- Before/after hit set: `B ⊆ A`. If `B - A` nonempty, fail.
- For every file, collect all AST `Constant` string nodes that are not docstrings and whose value contains any write keyword (`INSERT`, etc.). Assert none of their source lines are blanked. This covers all SQL strings, not just known table names. Mechanical and global. Also collect all table-name occurrences? Need table names in non-docstring strings? Could assert if table name appears in original at a line that is blanked, it must be inside a true docstring node. But that's by mask. To ensure real SQL with table name not stripped: For every table name occurrence outside docstring spans, the stripped text still contains it at same line/col. This is by construction.
- Additionally, run scanner before/after and compare hit reasons: For each table that loses hits, require every lost hit was due to a keyword/table occurrence inside a docstring span; log the docstring snippet and table. No lost hit can have all required components outside docstring spans. If any lost hit has a write keyword outside docstrings, fail closed (do not exempt/change).
- Broader: Use property-based tests over synthetic snippets? But constraints no third-party. Could generate stdlib random? Maybe not needed.

Need Q3 asks "有没有一条可复跑、能覆盖全部的判据？（不变量式的：剥前/剥后集合关系必须单向？）" Yes. The subset invariant is necessary but not sufficient. Add "write-token preservation invariant": For every file, after stripping, all non-docstring string literal tokens that contain write keywords are byte-identical in normalized form. Or more directly: The set of all AST nodes that are not docstrings must have identical `ast.dump` before/after? If we blank docstrings with spaces, AST might change? Non-docstring AST unchanged. We can parse original and stripped; assert `ast.dump` of stripped with docstrings removed? Hmm.

A robust mechanical check:
- For each scanned file, parse original with AST.
- Compute docstring spans D.
- Generate stripped source S' by blanking only D.
- Parse S' with AST. Since docstrings blanked, AST may remove docstring Expr nodes. We can compare original AST and stripped AST after deleting docstring Expr nodes from original. They must be identical (module/class/function bodies). This proves stripping did not alter any executable code structure. This is strong. Need handle line numbers? We can compare a canonical dump ignoring positions and ignoring docstring Expr nodes. If identical, no executable code (including real SQL strings in assignments/calls) was removed. This is excellent.
- Also collect all string constants not docstrings and assert their values are present in S' (or AST non-docstring constants identical). The AST comparison covers this.
- Then scanner hit set after stripping must be subset of before (necessary). If a table loses hits, use AST to show each lost hit's matched substring was inside D. But if AST comparison passes, any loss is only from removed docstrings. That's enough: because only docstrings removed; if a real write statement was in docstring, by definition it wasn't executable. So okay.

Need mention: Need fail-closed. If AST parse fails for any file (syntax error, non-Python?), scanner should treat as "cannot strip" and? Since false positive dangerous? Wait false positive dangerous; if parse fails, not stripping docstrings could allow false positives. But scanning non-Python? Only .py. If parse fails, the file may not be valid Python? If scheduled .py should parse. Fail-closed in terms of avoiding false positives: if can't determine docstrings, should either not count hits from that file? But that could create false negatives (noise). Given asymmetry, prefer not count? Wait false positive dangerous, false negative noise. So fail-closed against false positives means if cannot strip, drop questionable hits? But dropping all hits could cause false negatives (noise) and maybe if unregistered accident? Need careful. They say "不许静默降级". So on parse failure, raise loud, not silently count. For gate, if a table's hit depends on a file that can't be docstring-stripped, don't give exemption? Hmm.

Maybe not needed.

Q2 minimal shape: Use AST only to collect docstring spans, blank exact spans, keep rest. No new dependencies. Use current scanner unchanged after pre-processing. Do not add daemons. Not noisier: if anything reduces false positives; but must log/register dropped table. Since one table drops to false negative, add it to explicit false-negative registry (so not silent, not exempt). The change should be accompanied by regression tests using two incidents and the one table's 3 prose hits; and AST comparison invariant. Also maybe keep a "shadow mode" for one run? They said no天天盯. But can run scanner twice in same process and assert? Not a daemon. For paper phase, can implement and run tests. Need no new alarm. But maybe changing scanner is enough.

Need maybe propose a cheaper shape than AST: `ast` is stdlib and code is short. "更便宜" in runtime? If needed, parse only files that produced hits. Because stripping can only remove hits. Workflow:
1. Run current scanner (with # stripped) to get candidate hits per file/table.
2. For each file with any candidate hit, parse AST, compute docstring spans, remove those lines, re-run only that file's hits. This avoids AST parsing every file. But if a docstring contains table name and keyword spanning window with code outside, current scanner has hit; so file is candidate. If a docstring contains keyword but table name in code outside, current scanner hit; file candidate. If table name in docstring but keyword outside, candidate. So any false positive from docstring will produce a hit in current scanner, so file will be parsed. Good. If no current hit, no need to strip because stripping cannot add hits. Thus minimal cost: only parse files with hits. This is cheaper than full AST pass. Need ensure if current scanner misses due to comments? Comments already stripped. If a table has no hit now, stripping docstrings cannot create new hit, so no need. So implement as second filter on candidate files.
3. For each candidate file, use AST to blank true docstrings; rerun scanner for that file. This is minimal and avoids changing global pipeline.
But if a hit's keyword is in docstring and table name in docstring? Candidate. If both in docstring, candidate. Good.

Could even avoid AST by using `ast.parse` on candidate file. That's fine.

Need Q3 mechanical proof:
- In tests/CI: For every scanned file, compare AST before/after stripping ignoring docstring Expr nodes. If mismatch -> fail. This proves no executable code removed.
- For every table, hit set after ⊆ before. If not, fail. This is necessary but not sufficient; combined with AST equality sufficient.
- For each table that loses hits, assert every lost hit's matched table/keyword line is inside a docstring span. If any lost hit has both components outside docstring spans, fail.
- Also assert no table in explicit false-negative registry is silently removed? Actually if a table drops to false negative, it must be added to registry in same change; assert registry contains all tables with no hits but known producer? That's existing.

Need Q4: What observation would prove "按你判的做" is wrong? Need give falsifiers. If any of these occur:
1. After applying fix, a table that was previously correctly non-exempt (has real producer) becomes permanently exempt (or drops out of false-negative registry and alarm off) without being registered. That would create事故. More specifically: any table with a real executable write statement in scanned scope loses its hit due to docstring stripping. That proves stripping removed real write evidence.
2. AST invariant fails: after stripping, non-docstring AST differs / a real SQL string in non-docstring context disappears. Or hit set after not subset? New hits? Actually new hits would be weird.
3. The second incident's table is not actually false positive: if its three hits include a real write statement or executable path after all, then it shouldn't be registered as false negative. If true writer is actually in scope but scanner missed due to window/algorithm, then fix alone misclassifies.
4. If the "two incidents" cannot be reproduced as committed fixtures; if they are just verbal, then justification collapses to overengineering? But question asks observation proving wrong. Maybe "if you cannot turn incident into a regression test that fails on old scanner and passes on new, then '已发生两次' is not registered fact; changing based on it is rationalization."
5. If the AST implementation requires third-party or adds maintenance/noise beyond constraints. If fix makes scanner noisier (e.g., produces new false negatives not registered) or silently drops hits, then wrong.
6. If after fix, the permanent exemption gate output changes for any table in the dangerous direction (no producer/exempt) without explicit registry entry. That is direct falsifier.

Need address Q1 self-doubt: overengineering? Need distinguish. The fix doesn't change final判定 today, but it changes scanner's truthfulness and false-negative registry. Is it overengineering? If the only goal is today's final gate, yes. But the goal is "permanent exemption" gate and the system has asymmetric cost. A class of false positives that has already produced two accidents is not speculative. It also caused three tables to have been kept closed by fake hits after comment fix? Wait事故1 after stripping comments, 3 tables dropped and were registered. Now docstring fix drops 1 more. So it's same class. "已发生两次" is registered if there is test or incident record. If not, commit fixture. The distinction: "登记在册" means reproducible, named table, before/after counts, a failing regression test/fixture committed. "找理由" is memory/verbal "未来可能". So in this scenario, today's实测 with 42 tables, 22->21, 0 new, 1掉队, 3 prose hits is a registered fact if committed. Accident1 record is also registered. Thus change.

Need maybe mention "改判据" vs "改实现". The判据 should be: A hit is valid iff after removing comments and true docstrings, within the window there is a table-name occurrence and a write-statement keyword in executable source (or in位置① table name occurrence in executable source? For position①, table name appears in scheduler/handler body; need strip comments/docstrings there too. Does position① require write keyword? No, table name appears counts. But if table name in docstring, should not count. So strip docstrings for all positions, including position①. Yes.

Need maybe define "true docstring" precisely: module/class/function/async function first statement if it is a string literal expression. Not all triple-quoted strings. Keep assigned or called triple-quoted SQL.

Need Q2 minimal shape code? User asks "直接给结论与可执行形状". We can provide pseudocode/steps. Maybe include a small code snippet using stdlib `ast`. Need not too long. Desired oververbosity 5. We can give concise but enough. The user said no long推理. We can structure Q1-Q4. Need direct conclusions.

Let's craft final in Chinese. Need ensure not too long. But must answer all.

Let's design final:

```
结论：
Q1 改。判据 = 同类假阳性已两次；修复只删非执行文本；能机械化验证；有回归测试；若掉队表如实登记假阴性。今天0判定变化不构成反对：它改的是永久豁免闸门的输入真值/登记完整性，不是命中数。若唯一目标是今日 gate 输出，则可不改；但目标是防止永久豁免事故，所以改。
自我质疑正面：不是过度工程，前提是事故已作为 fixture 登记；若没有 fixture，则先登记再改，否则就是找理由。
"已发生两次"区分：登记在册 = 可复跑测试/事故单含表名、行号、旧/新命中、剥后结果；不是口头/记忆/风险推演。
```

Q2:
```
最小形状：保留现有扫描器。加一个预处理过滤层，仅对当前已有命中的 .py 文件跑 AST。
1. 用 ast.parse 找 Module/ClassDef/FunctionDef/AsyncFunctionDef 的 body[0] 若为 Expr(Constant str)，收集 docstring 节点 (lineno, col_offset, end_lineno, end_col_offset)。
2. 只把这些精确 span 用空格替换，保留换行和行号；不要整行置空，避免同行真代码；不要碰非 docstring 三引号字符串。
3. 用处理后的文本重跑现有规则。
4. 掉队表必须在同一变更里进显式假阴性登记，不能静默。
```
"比 AST 更便宜？" 
```
没有更便宜且正确的通用形状。tokenize 要自己重建语法层级，代码/维护更贵；状态机已证明会剥真 SQL。可做的是省 AST：只解析当前有命中的文件，无命中文件不解析。同线候选否，因多行 SQL 会掉。
```

Q3:
```
可复跑全覆盖判据（CI/扫描器自检）：
A. 对每个被处理文件，原AST 删除 docstring Expr 后，与剥后AST（忽略位置/空白）必须相同。不同 -> fail closed。
B. 剥后命中集合 ⊆ 剥前命中集合。出现新增 -> fail。
C. 对每个掉队表/丢失命中，证明其窗口内至少一个必要组件（表名或写关键词）落在 docstring span 内；若两者都在 span 外仍掉，fail。
D. 对原文件中所有非 docstring 字符串常量含写关键词的，剥后必须仍存在（A 已覆盖，可单独断言便于报错）。
```
Maybe "单向集合关系" necessary but not sufficient; combine with A.

Q4:
```
会证明做错：
1. 任何有真实可执行写语句的表因剥 docstring 丢命中，且未登记/变成永久豁免。
2. AST不变量失败：非docstring AST变化、真SQL字符串消失。
3. 掉队表其实在①②③中有真写语句，只是被误当散文；则不应登记为假阴性，而应修窗口/路径。
4. 两次事故无法转成已提交回归样本，或改后新增假阴性未登记/更吵。
5. 永久豁免闸门输出发生危险变化（有生产者表被永久豁免）且非显式登记。
```

Need maybe mention "假阳性无痛感" and "漏放无痛感 ⇒ 闸会系统性只治误拦". Wait their project quote: "误拦有痛感 / 漏放无痛感 ⇒ 闸会系统性只治误拦". In our scenario, false positive (reader as producer) is漏放? Actually they say false positive escapes alarm = permanent exemption. So false positive is漏放 (not catching no producer? hmm). Anyway.

Need maybe mention "宁可多告警" orientation: If unsure whether a string is docstring, err on not stripping? Wait false positive dangerous; to avoid false positives, you want strip. But if unsure, stripping could remove real SQL -> false negative (noise). Given cost, prefer strip? But must not remove real SQL. AST is exact. If parse fails, maybe treat as not auto? Hmm.

Need maybe answer "改还是不改" with nuance: If no regression fixture, don't改 yet; first登记. But final answer: 改. The user asks "在「今天 0 判定变化、只为堵一个已发生过两次的类」的前提下，改还是不改？" We answer: 改，但必须带登记 and tests. Not overengineering because class already two instances. If only zero today's decision and no incident registry, then don't. But scenario says incident registry. Maybe phrase: "在你说的事故1记录+今天实测可复跑并提交的前提下：改。若未提交成 fixture，则先别改，先登记。"

Need maybe include "判据机械化" maybe use `ast.dump` with ignoring attributes. Need outline.

Let's think of potential pitfalls. Q2 asks "最小形状" maybe they want actual code? We can include pseudocode snippet. "可执行形状" maybe enough.

Let's maybe include a small Python snippet for AST docstring span collection and blanking. But final desired oververbosity 5; not too long. Could include concise code:

```python
import ast

def docstring_spans(src):
    tree = ast.parse(src)
    spans = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr):
                v = node.body[0].value
                if isinstance(v, ast.Constant) and isinstance(v.value, str):
                    spans.append((v.lineno, v.col_offset, v.end_lineno, v.end_col_offset))
    return spans

def blank_spans(src, spans):
    lines = src.splitlines(keepends=True)
    for (l1,c1,l2,c2) in spans:
        for ln in range(l1, l2+1):
            s = lines[ln-1]
            # need handle newline
            # replace chars in [start,end) with spaces, preserve \n
            ...
    return ''.join(lines)
```

Need be careful with col offsets: `col_offset` and `end_col_offset` are UTF-8 byte offsets? In Python AST, col_offset is byte offset? Actually ast col_offset is UTF-8 byte offset of first token? It counts bytes? Let's recall: ast uses UTF-8 byte offsets? For Python 3, col_offset is byte offset? It is offset in bytes? The docs say "UTF-8 byte offset of the first token that generated the node". Hmm. If source has non-ASCII, using string index with col_offset may be wrong. Need maybe not include code to avoid subtle bug. But if we do, we can say use `ast.get_source_segment`? That uses line/col with UTF-8? Actually `ast.get_source_segment` handles? It uses lines and col_offset? It may assume UTF-8? Let's check: Python's `ast.get_source_segment(source, node)` uses `node.lineno`, `node.end_lineno`, `node.col_offset`, `node.end_col_offset` and splits lines. It accounts for UTF-8? It uses `_splitlines_no_ff` and then slices by `col_offset`? I think col_offset is UTF-8 byte offset, but source string indices are code points. `ast.get_source_segment` likely handles by encoding? Not sure. To avoid code snippet with bugs, describe.

Maybe we can include pseudocode not full. The user asked "可执行形状" maybe wants shape, not code. We can say "用 ast 收集 docstring 节点的精确 span，按 span 置空格；不要整行置空；保留换行." That's enough.

Need maybe address "有没有比 AST 更便宜的形状?" Could mention `tokenize` + `ast`? `tokenize` alone not. Maybe "先跑现有扫描器取候选文件，再 AST" is cheaper than full AST. That's key.

Need Q3 "怎么自动证明剥 docstring 没把真写语句一起剥掉?" We can propose AST equivalence. Let's refine AST invariant:

For each file:
- `T0 = ast.parse(original)`
- Compute `T0_no_doc = copy of T0 with docstring Expr nodes removed from bodies`.
- `T1 = ast.parse(stripped)`
- Compare `ast.dump(T0_no_doc, include_attributes=False)` == `ast.dump(T1, include_attributes=False)`.
But `ast.parse(stripped)` might still have string constants where docstrings were? We blanked docstrings to spaces, so those Expr nodes become? Actually if we replace docstring string with spaces, the first statement becomes empty? Example:
```
def f():
    "doc"
    return 1
```
Blank the `"doc"` line to spaces:
```
def f():
        
    return 1
```
`ast.parse` sees an empty line, so body first statement is Return. So T1 has no docstring. T0_no_doc also has no docstring. If there are multiple docstrings? Only first. Good.
If docstring is on same line as def: `def f(): "doc"; return 1` blanking span yields `def f():      ; return 1`? That has an empty statement before semicolon? Python allows? `def f(): ; return 1` is syntax error? Actually `def f(): ; return 1` invalid? Semicolon after colon with no statement? Let's test mentally: `def f(): ; return 1` maybe invalid syntax. Blanking exact span on same line could break syntax, making AST parse fail. Need handle same-line docstring. How to blank without breaking? If docstring shares line with function def and code, e.g., `def f(): "doc"; return 1` is valid? Actually compound statement body can be simple_stmt list on same line: `def f(): "doc"; return 1`. Docstring is first string expression. If we replace `"doc"` with spaces, we get `def f():      ; return 1`. Is that valid? Let's think: `def f(): ; return 1` — a semicolon immediately after colon? The grammar for simple_stmt: `small_stmt (';' small_stmt)* [';'] NEWLINE`. Empty before semicolon is not a small_stmt. So invalid. But such code is rare. To preserve syntax, if docstring shares line with code, we could replace docstring span with `pass`? But then line numbers and AST equivalence? Hmm. But typical docstrings are on own line. For mechanical robust, need handle. Could replace docstring with `0` or `None`? For module/class/function first statement, if it shares line, blanking may break. Better replace docstring string literal with `""`? That would still be a docstring? If we replace with `None`? Actually if first statement is `"doc"`, replacing with `None` yields first statement `None`, not docstring, but AST not same as removing docstring? T0_no_doc removes it, so extra `None` Expr remains. Could compare ignoring no-op Expr? Hmm. But same-line docstrings are rare. We can require docstrings are on their own line? But code may not. Need not overcomplicate for answer. But maybe mention "若同行有代码，置为 `pass`? But line numbers?" Wait if same line, to preserve syntax and remove docstring, replace docstring span with `0`? Then AST has Expr(Constant 0) which is not a docstring? Actually module/class/function first statement can be any expression, but docstring only if string. If we replace with `0`, it's not docstring but still an expression statement. It may affect AST equivalence if we expect removal. But we can compare original AST with docstring nodes changed to Constant 0? Hmm.

Maybe simpler: Use AST to collect docstring spans, then replace with `pass` if entire line? But if same line, `def f(): pass; return 1` is valid. If replace `"doc"` with `pass`, AST first stmt Pass, not removed. But it doesn't affect scanning? It removes string content. For scanner, any non-string token is fine. For AST equivalence, we can compare original with docstring nodes replaced by `Pass` vs stripped. But our goal is to prove no executable code removed; extra Pass is harmless. We don't need exact AST equality if we use a tree transformation that replaces docstring Expr with Pass in both? Let's think.

For mechanical proof, we can instead assert that every AST node outside docstring spans has identical source text. Since we only modify docstring spans, this is by construction. We can use a mask. That avoids AST reparse issues. But Q3 wants automated proof. The mask approach:
- Compute docstring spans D.
- For every character offset not in D, stripped source equals original. Therefore any non-docstring code is unchanged. That's trivial but proves no real write statement outside docstring removed. To prove real write statements inside D are not real? By Python semantics, any string literal in D is a docstring expression; it is not executed as SQL. So okay.
- To verify implementation, assert the set of modified character offsets equals union of D. This is a unit test of blank_spans.
- Then for each lost hit, assert its matched components lie in D. This covers all.

Maybe that's enough. The AST equivalence is stronger but may have edge cases. We can mention both.

Need maybe mention "保留三引号 SQL" specifically: AST docstring detection won't classify assigned/called strings as docstrings. Example:
```
conn.execute("""INSERT INTO t ...""")
```
is a Call arg, not first Expr, so kept.
```
SQL = """INSERT INTO t ..."""
```
is Assign, kept.
```
def f():
    """doc"""
```
blanked.

Need Q2 "no new dependencies": AST stdlib. "No new daemons": preprocessing in scanner. "No noisier": only removes false positives; the one掉队 table goes to explicit false-negative registry, which may increase known count, but not new alarm? Actually false-negative registry might cause more alarms? They said false negative = table被误报 = noise. If the table currently fake hit, it may not be in false-negative registry, so maybe no alarm? Wait if fake hit says has producer, it is not exempt, so it alarms if stale. If registered as false negative, it also alarms? So no new alarm. If current fake hit means not exempt, and registered also not exempt, same. If current fake hit means exempt? Then registering prevents exemption -> more alarm. But orientation "宁可多告警" allows. The constraint "不许让扫描器更吵" means don't add new false negatives. But this change reduces false positives; the one table becomes false negative and must be registered. That may be "more known misses" but not new alarm if registry already used for alarms? Hmm. We can say "不新增未经登记的告警；掉队表进登记清单，属于显式看到，不是静默变吵."

Need maybe answer "该不该改" with "改，但不是因为命中数变准；是因为永久豁免闸门的输入必须去除非执行文本。今天0判定变化只说明该假阳性此前被其他假阳性/登记补偿掉了，不说明缺陷不存在."

Let's also consider if there is a possibility that docstring false positive can actually cause a dangerous exemption? According to their stated asymmetry yes. So we should align: false positive dangerous. Stripping docstrings reduces false positives. Good.

Let's maybe include "判据" for future similar changes:
A change to scanner is justified iff:
1. It removes a class of非执行文本 that can satisfy scanner.
2. The class has at least one reproducible past false positive (or would directly affect permanent exemption).
3. The fix only removes non-executable text, proven by AST/mask invariant.
4. It doesn't add new unregistered false negatives; any dropped table is explicitly registered.
5. It does not require new dependency/daemon/noise.
If today 0 final decisions but conditions hold, change. If only "might happen" and no incident/fixture, don't.

Need "已发生两次" vs "找理由": 
- Registered: there is a committed regression test or incident log with exact table, file, line, old hit reason, new expected. The test fails on old scanner and passes on new.
- Rationalization: only narrative "同类风险存在"; no named table/line; no reproducible failing test; no count change.
In this case, accident1 record + today's实测 with named table and 3 prose hits satisfy registered if committed. If not committed, commit first.

Need Q4: "什么观察会证明按你判的做是错的?" 
- If after running fix, any table that has an executable write in levels ①②③ loses hit and is not in false-negative registry -> wrong.
- If AST/mask invariant fails: a non-docstring string containing `INSERT` is blanked.
- If the one table's 3 hits include a real write statement in executable code (not prose) -> it shouldn't be dropped; the correct fix is path/window not docstring.
- If "two incidents" can't be turned into failing tests; then the premise "registered" is false.
- If final exemption gate changes for a table with real producer to exempt -> catastrophic falsifier.
- If change increases false negatives beyond explicit registry or makes scanner noisier.

Need maybe mention "闭合式断言" etc. Could reference their quotes:
- "改前先量：改完那个数变成几，与现在相同 ⇒ 你改的是别的东西" Here final gate 0变化, so we are changing scanner truth/registry, not gate. That's intentional. Need say "如果目标是 gate 输出，那确实是改别的东西；如果目标是审计器不自我欺骗，那正是目标."
- "照你看见过的那一次失败造的守卫，只在那个方向上有效" => strip comments only half. Docstring fix completes the class. Need maybe mention not just docstrings? Are there other non-executable text? F-strings? Comments handled. What about type comments? `# type:` already comments. What about string annotations? They are executable? Under `from __future__ import annotations`? String annotations are not executed? They are metadata. Could mention future class: any non-executable string context (annotations? `typing.Literal`? Not docstrings). But Q asks docstring. Maybe mention after docstrings, next same-class candidate is string literals in type annotations/`__all__`? Actually `__all__` list of strings containing table names could be false positive. But scanner only table names? If `__all__` contains table name? Not likely. But if we want robustness, define "executable source" not "all strings." But minimal fix only docstrings. Should we mention "后续同类：字符串注解、`__all__`、日志模板等非执行字符串"? The user likely expects awareness. But they asked Q2 minimal shape. Could say "只做 docstring；不要扩大到所有字符串；其他非执行字符串等到有第二个实例/可证明影响再处理." However they already have two instances of comments/docstrings. There may be other non-executable text like string annotations. But constraints: minimal.

Need maybe discuss `#` comments and docstrings are both non-executable. What about `if False:`? That's executable dead code but not static. Not asked.

Need maybe mention "AST only for true docstrings" is correct because Python docstring is specifically first statement. They already did. We can affirm.

Let's maybe formulate final answer with headings.

Potential final:

```
Q1. 结论：改。判据：...
自我质疑：不是过度工程，前提是事故登记为可复跑 fixture。若未登记，先登记再改。区分：登记=可复跑失败用例；找理由=口头风险。
```

```
Q2. 最小形状：
- 不替换扫描器，只加一个预处理：先跑现扫描器拿候选 .py；对候选文件 ast.parse。
- 收集 module/class/function/async function 的 body[0] 为 Expr(Constant str) 的节点 span。
- 按 span 置空格，保留换行/行号/非 docstring 三引号。不要整行置空；不要剥所有三引号。
- 重跑原规则。
- 掉队表进显式假阴性登记，不静默。
比 AST 更便宜：只解析候选文件；tokenize 自写不是更便宜；同线规则砸真命中。
```

```
Q3. 机械化证明：
- 必要：after_hits ⊆ before_hits；出现新增 fail。
- 充分：对每文件，记录被修改的字符位置 = docstring span；非 docstring 字符不变。可断言所有非 docstring 字符串常量（含 INSERT 等）在剥后仍存在。
- 更强：原 AST 删除 docstring Expr 后，与剥后 AST 忽略位置比较相等；不等 fail。
- 对每个掉队 hit，证明窗口内表名或写关键词至少一个落在 docstring span；若两者都在 span 外仍掉，fail。
```

```
Q4. 反证：
- 有真写者表丢命中并永久豁免/未登记。
- 非 docstring AST 变化或真 SQL 字符串消失。
- 那个掉队表其实有可执行写语句在①②③内。
- 两次事故无法变成已提交失败用例。
- 改后新增未登记假阴性/更吵。
```

Need maybe answer "该不该改" in one sentence: "改；但先把它变成回归测试，再改。" If no test, don't改.

Let's ensure not contradict "假阳性假阴性" labels. They said false positive dangerous. We can avoid using their labels? Use "把读者/散文当生产者" as dangerous. "真有生产者却说没有" as noise. Then our Q4 uses "有真写者表丢命中" which is false negative (noise) but if it leads to永久豁免 then accident. Wait their asymmetry says false positive dangerous. Our fix removes false positives (reader as producer). But the one table drops from hit to no hit, which is false negative (真有写者却说没有). They say false negative is just noise. But wait if it drops to no hit, scanner says no producer, which leads to permanent exemption? That would be accident. But they will register it as false negative. So false negative registry prevents exemption? Or maybe false negative is noise because it triggers alarm. Need be precise.

Let's revisit: They say "假阴性（真有生产者却说没有）⇒ 那张表被误报 = 多一次告警 = 只是噪声". So if scanner says no producer, but table is in false-negative registry, it gets误报? Actually if scanner says no producer, the gate would exempt. But because it's in false-negative registry, they know scanner misses, so they don't exempt; they alarm. So false negative leads to extra alarm, not accident. Good. So our掉队表 becomes false negative and is registered -> extra known alarm, not accident. That's fine. The dangerous false positive is if scanner says has producer due to prose, then table is not in false-negative registry, so if actual producer stops, maybe? Wait if scanner says has producer, it should alarm if stale. That's not exemption. Hmm still confused. But we can follow their statement: false positive dangerous. Our fix reduces false positives. The掉队 table's current hit is false positive (prose as producer). Removing it makes it false negative (registered). That's okay because false negative noise. So we can phrase: "今天最终判定不变" maybe because掉队表进假阴性登记后，gate仍按有生产者/告警处理. So no dangerous change.

Need maybe mention "如果掉队表不进登记，则改后可能变成永久豁免，这是禁止的." Good.

Let's maybe answer Q1: "该改，但必须同时登记掉队表；若做不到登记，则不改." This is crisp.

Need maybe include "不是过度工程，因为这不是预测风险，而是已发生两次的同一类缺陷；但若没有登记，就是找理由." Good.

Let's think if there is a hidden trick: The scanner's current rule for position①: table name出现即算, because writer may be in lib module imported. If we strip docstrings, the掉队 table's hit in entry docstring removed. But it has true writer in lib module not in any level. That means scanner already misses it. The fake hit was masking a false negative. After stripping, it becomes false negative and must be registered. But wait if it becomes false negative, then it's in registry. That is a final判定 change? They said no final判定 changes. Maybe because the table's true writer is known? Hmm.

Could there be a reason not to change? Because the掉队 table's fake hit was preventing it from being exempt? If you strip, and if you forget to register, it becomes exempt -> accident. But if you register, no change. The change only improves truth of false-negative registry. The self-doubt "0 decision changes" might be because the one table's fake hit was already known? Actually they say "该表确实有真写者...与已知假阴性同型. 剥 docstring 后它如实变成假阴性（要登记）". So it wasn't in registry before? If it was not in registry, then final gate? Current fake hit -> not exempt. After strip and register -> not exempt. So final gate same. So 0 final判定 changes. Yes.

So Q1 answer: 改 because it moves one table from hidden false positive to explicit false negative. Hidden false positive is dangerous because it can mask a false negative? Actually hidden false positive means scanner says has producer but it's fake. If the table's real writer is outside scope, scanner already missing. The fake hit masks that miss from registry. If later the fake hit is removed by another change, it would become no producer and exempt unless registered. So the registry is the safety net. The fix now corrects the registry. That's valuable.

Need maybe mention "闭合式断言" maybe they have assertion that all known false negatives should not have hits? The fake hit made assertion red? Not sure.

Need maybe include "Q2 minimal shape" maybe "use `ast` to compute docstring spans, not to rewrite AST. Keep original scanner exactly; only preprocess source before matching." Good.

Need maybe answer "有没有比 AST 更便宜的形状？" 
- "先 scanner 后 AST 过滤候选文件" is cheaper.
- "用 `tokenize` 只去 COMMENT 和 STRING 如果前一个非空 token 是 `def/class/...`? Not robust; more expensive in correctness."
- "正则匹配三引号" no, already failed.
- "要求同一行" no.
- "要求写关键词和表名都出现在非注释非docstring的 token 中" is what AST does.
- "用 `compile`? no."

Need maybe mention "不新增守护/告警/定时" satisfied: it's pure function.

Need maybe include "判据机械化" with "可复跑" maybe "CI 脚本; no third-party; fail closed". "Fail closed" here: if invariant fails, scanner should raise error and use old result? Wait if invariant fails, you cannot trust fix. To avoid false positives, maybe use old result? But old result has false positives. Hmm. For implementation, if AST parse fails, what to do? Given false positive dangerous, maybe treat file as "cannot validate" and drop? That could create false negative noise. But "不许静默降级". So on invariant failure, hard fail and no gate update. That's safe operationally? If scanner fails, no exemption changes. But if it fails, you might not run. The constraint says no silent degradation. So fail loud. We can say "失败就中止扫描/断言红，不静默回退".

Need maybe mention "Q4 为假条件" maybe "若出现以下之一，则我的判断错". Good.

Let's prepare final. Need not too long. But user asked "直接给结论与可执行形状，⛔ 不要长篇推理." So final should be crisp, maybe bullets. Desired oververbosity 5. We can keep headings and bullets. Maybe around 1000-1500 Chinese chars? That's okay.

Let's draft final:

```
结论：
Q1 改。判据：...
```

Let's ensure we directly answer self-doubt: "不算过度工程 iff ...; 若没有登记，就是找理由." Need phrase.

Let's maybe include a compact code shape? The final can include pseudocode. Use no third-party.

Potential final text:

```
Q2 最小形状（可执行）：
1. 现有扫描器不动；先拿当前命中涉及的 .py 文件集合 C。
2. 对每个 f in C：用 stdlib ast.parse(f.read())。
3. 只收集 docstring span：Module/ClassDef/FunctionDef/AsyncFunctionDef 的 body[0] 是 Expr(Constant str) 时，取该 Constant 的 lineno/col_offset/end_lineno/end_col_offset。
4. 把这四个坐标围成的字符替换为空格，保留所有 \n；不要整行清空；不要碰非 body[0] 的三引号字符串。
5. 用处理后的文本重跑原规则。
6. 若某表因此掉队，必须在同一变更进假阴性登记。
```
Need be careful: "body[0] 是 Expr(Constant str)" but for `ast.Str` in older Python? Python 3.8+ Constant. Use `isinstance(value, ast.Constant) and isinstance(value.value, str)` or `ast.Str` for compatibility. Fine.

Q3:
```
机械判据：
- 必要：after_hits ⊆ before_hits；有新增 -> fail。
- 充分：对每个文件，修改字符集 == docstring span 集；非 docstring 源文本逐字符不变。可再跑：原AST删除docstring Expr == 剥后AST（忽略位置）。不等 -> fail。
- 掉队解释：每个丢失 hit 的窗口内，表名或写关键词至少一个在 docstring span；否则 fail。
```
Maybe "充分" not exactly but okay.

Q4:
```
反证：
- 有真写者表因剥docstring丢命中并变成永久豁免/未登记。
- 非docstring AST变化或真SQL三引号消失。
- 掉队表其实含可执行写语句在①②③内。
- 两次事故不能转成已提交失败用例。
- 改后新增未登记假阴性/更吵。
```

Let's include "区分登记 vs 找理由":
```
登记=有提交的失败用例/事故单：表名、文件、行、旧命中原因、剥后预期、CI 可复跑。没有这个，先别改。
```

Need maybe mention "0 判定变化" nuance:
```
今天 0 判定变化不反对改：它改的是永久豁免闸门的输入真值与假阴性登记完整性。若你只关心今日 gate 输出，那确实无变化；但闸门事故来自输入真值被非执行文本污染。
```
Good.

Let's final.
