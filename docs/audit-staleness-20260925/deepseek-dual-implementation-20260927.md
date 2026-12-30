# DeepSeek 咨询（第四轮，2026-09-27）：「同一个概念被实现了两次」的形状与普查法

> ⚠ 提问已抽象化。⭐ 用户：「继续推…有什么问题问 deep seek」

## 我的提问

```
你是资深**工程治理**架构师。请**深度思考**，**只给结论，不超过 1200 字**，⛔ 不展示推理过程。

## 背景（已抽象化）

单人维护的日频数据 + 模拟交易系统。⭐ 我照你上两轮给的方法（**修复传播扫描** + **义务存在 = 操作原语 ∧ 风险条件 ∧ 保护缺失**）连做了 6 件修复。

## ⭐⭐ 而我今天所有【真缺陷】都是【同一个形状】——请重点答这一条

把它们摆在一起，我发现**它们不是 6 个不同的 bug，而是 1 个形状的 6 个实例**：

| # | 同一个概念 | 它在【A 处】的实现 | 它在【B 处】的实现 | 后果 |
|---|---|---|---|---|
| ① | 「取多少条」 | `limit = 0` 表示 **全量**（该文件里写了三遍，含注释 `0 = ALL`） | 同一个 `0` 被原样传进 SQL 的 `LIMIT` ⇒ ⭐ **零行** | ⛔ 池子永远空，而调用方报「全都做完了」= **假成功** |
| ② | 「盘后时段结束了吗」 | 函数 `f()` **含 TTL**（我今天加的） | 同一文件另一处**直接读裸标志**（⛔ 绕过 TTL） | ⛔ 同一次运行里两处答案不同 ⇒ 一个不再等、另一个**无限等** |
| ③ | 「随机取样」 | 函数 docstring 自称「**防过拟合的疫苗**」 | 调用方给的池子是「固定序 `LIMIT 500`」⇒ **不是随机** | ⛔ 疫苗只覆盖 **5.8%**，而它**每一秒都看起来在工作** |
| ④ | 「失败要留痕」 | 一半修了（加告警） | 另一半仍是裸 `except: pass` | ⛔ 「失败」与「本来就没信号」不可区分 |
| ⑤ | 「VACUUM 要能等锁」 | 一处加了超时 | 另两处没有 | ⛔ 不等锁 = **从来没生效过** |
| ⑥ | 「未做」的含义 | 注释里「我这半没做」= **待办** | 注释里「未接线」= **有意**（接线是另一件事、要授权） | ⚠ 我把后者也当待办 ⇒ **去查一个刻意不做的东西** |

⇒ ⭐ **我给的共同形状是**：**一个概念在系统里有【两个实现】，两者对「同一个输入」给出不同语义，
而两条路径都「看起来正常」。**

## 请答三问（⚠ 要可执行，⛔ 不要原则）

**① 这个形状有没有【名字】、有没有【已被命名的普查法】？**
⚠ 我给它起的名字是「**双实现语义漂移**」。⭐ 若业界已有更强的名字/方法，请给出来（⚠ 我要能搜前提）。

**② 有没有一条【客观、可批量】的判据，能找出「同一个概念被实现了两次」？**
⚠ 我现在的做法是**靠事故倒推**（⚠ 出一件、查一件），⛔ 这不是普查。
⭐ 我试过按「同一 API 调用点」聚类（⚠ 太宽：一处告警就 711 个）、
⭐ 也试过按「注释自述」（⚠ 精度崩：全仓 78 个候选、抽到的全是「描述已修」）。
**问：有没有第三条路** —— 比如按「**同一个名字/同一个常量/同一个哨兵值**出现在几个地方」聚类？
⚠ 或者按「**同一份契约的两个消费者**」？

**③ 若我只能做一件事来【预防】第 7、8、9 个实例**，那件事是什么？**
⚠ 前提：这套系统里**没有**类型系统、**没有**契约测试、**没有** CI 强制（单人维护）。

## ⚠ 最后一条（⚠ 请你直说）

⭐ 我今天另外学到一条：**「我自己加的注释满足了我自己的判据」** ——
⭐ 我为某处修复加了一段注释，而注释里写着那个参数名；⚠ 然后我把代码里的修复删掉、注释留着 ⇒ **我的闸照样绿**。
⇒ 我改成「判据先剥掉注释再判」。
**问：按你这个思路，我今天这几种「假绿」（注释满足判据 / 喂靶只喂旁支 / 判据读错介质）——
它们是不是也是【同一个形状】的实例？如果是，那个形状是什么？**

```

### 结论

**① 名字与普查法**
- 业界可搜：**SSOT violation / Single Source of Truth 被破坏**；**semantic duplication / business-rule duplication**；**semantic drift**；**dual source of truth**；**parallel/shadow implementation**；**sentinel value antipattern**；**contract drift**。
- 普查法可搜：**SSOT audit**、**semantic clone detection（Type-4 clone）**、**contract/consumer-driven consistency audit**、**sentinel/magic-value audit**、**invariant mining**。
- 你的「双实现语义漂移」可保留，但检索词用：`SSOT violation + semantic drift + duplicate business rule + sentinel`。

**② 客观、可批量判据**
有第三条路：**按跨边界语义令牌聚类，不按 API 调用点，也不按注释自述。**

令牌范围：哨兵值/默认值/边界值/空值/异常/TTL/超时/锁/随机/排序/单位/时区/权限标志。例：`0, -1, None, "", True/False, LIMIT, TTL, timeout, VACUUM, lock, random, shuffle, except, status`。

执行：
1. 扫全仓，标注每个令牌的**定义点、翻译点、消费点**。
2. 若同一令牌在 ≥2 个可执行位置被赋予不同语义，或同一概念有多个消费入口，列为候选。
3. 对候选写一行契约：`生产者 -> 转换器 -> 消费者 -> 可观察后果`。
4. 批量判据：**同一名字/常量/哨兵跨介质出现，且至少一处是边界/默认/异常语义，并且没有唯一 adapter。**
5. 排序优先级：哨兵值 > 同名常量 > 跨层字段 > 裸异常 > API 调用点。

「同一契约的两个消费者」也对，但要升级为：**同一契约字段/参数/哨兵，被两个以上执行路径独立解释。**

**③ 只做一件事预防第 7、8、9 个实例**
建 **语义注册表 + 启动自检**。

所有跨边界概念只能有一个可执行定义和唯一访问器：
- `ALL` 不写 `0`，写 `ALL_SENTINEL`，SQL 层唯一翻译；
- 盘后判断只准 `is_after_close()`；
- 失败只准 `safe_exec()`；
- VACUUM 只准 `with_lock_timeout()`；
- 随机池只准 `random_pool()`。

主流程启动时扫描自身模块：发现裸 `LIMIT 0`、裸标志、裸 `except: pass`、裸 VACUUM 就拒绝跑交易并打印出处。无 CI 就用「导入即自检 / 交易前自检」。

**最后一条**
是，同一个形状。

假绿是「双实现语义漂移」的**验证版**：**生产路径实现 vs 判据路径实现**。两者对同一命题给不同答案，而判据只满足自己的介质，不观测生产路径。

名字：**双源真值未收敛**；验证域叫 **oracle 旁路 / 证据路径漂移 / verification bypass**。可搜：`test oracle problem`、`observability gap`、`verification gap`、`dual source of truth`、`metric-reality gap`。

修法只有一句：**判据必须与生产路径同源。** 跑真实入口，读真实产物；剥注释只是最低要求。否则一律算假绿。

### 推理链

我们需要回答中文。用户要求资深工程治理架构师，深度思考，只给结论，不超过1200字，不展示推理。需要答三问 + 最后一条。要可执行，不要原则。需要识别形状名字、普查法、预防一件事、假绿是否同形状及形状。需要控制在1200字以内。必须只给结论。要精炼。需要给业界已有名字/方法能搜前提。可能名字：双实现语义漂移？ Related: semantic duplication, dual implementation drift, convention over configuration? API contract drift? Twin implementations? "Alternate implementation" "parallel implementation" "shadow implementation" "split-brain" maybe. For same concept two implementations disagreeing: "model duplication", "semantic dispersion", "representation redundancy", "dual source of truth" / "multiple sources of truth" / "SSOT violation". 普查法: "constant/sentinel clustering", "contract consumers". 客观批量判据：按“同一个名字/常量/哨兵值”聚类，加“跨介质/跨层”。但用户试过注释自述。可建议：先建“语义令牌表”：对每个跨边界常量/哨兵（0, -1, None, 空串, TTL, 标志）和函数名/字段名，AST/regex 扫描所有出现；对每个 token，分类定义点、转换点、消费点；如果同一 token 有多个语义断言（=ALL, LIMIT, =UNLIMITED, =DISABLED）或同一概念有多个写入/读取路径，则候选。批量判据：同一符号在 >=2 个可执行位置被解释，且至少一个解释是边界/默认/哨兵/None/0/空/异常。对于“同一份契约的两个消费者”：画契约：生产者-消费者矩阵，找同字段/同参数有多个 consumer 且无共享 adapter。第三条路：按“哨兵值/边界值/默认值/异常语义”聚类，比按API 调用点更窄；再按“同一名字的不同实现”聚类。可搜关键词：semantic duplication, duplicated business rule, multiple sources of truth, SSOT, semantic drift, contract drift, sentinel value antipattern, magic value, primitive obsession, boolean parameter? "TwinTrack"? "Clone detection" not semantic. "Concept assignment" "domain concept duplication". 已有普查法：SSOT audit / Single Source of Truth gap analysis; "contract testing" but not available; "Semantic Clone Detection" (Type-3/4 clones), "Concept Location" "Concern mining" "Identifier-based clone detection". "constant folding"? "Sentinel value" antipattern. "Dual implementation" maybe "双轨实现" / "并行实现" / "影子实现". 业界名字 "dual source of truth" / "second system"? For two implementations of same concept: "Semantic duplication" or "business rule duplication"; if divergent: "semantic drift". 普查法 "semantic clone detection" or "Type-4 clone detection" searches for semantically equivalent code, not exactly dual implementations. Also "SSOT (Single Source of Truth) violation audit". "Consistency checking across duplicate representations" "Invariant mining / Daikon". But single maintainer no CI. Need executable.

③ 预防第7,8,9: 只做一件事：对所有跨边界语义（哨兵值/默认值/时区/TTL/limit/异常）建立唯一“语义注册表”，并在代码中强制通过唯一函数/常量访问；每次新增或改动，先找该概念的所有出现点，改一处必须改注册表；用启动时/测试运行时断言检查：例如 `LIMIT_ALL` 常量=0 只能被翻译成 SQL 的 `LIMIT NULL` / 不拼 LIMIT；TTL 只能通过 `is_after_close()`；VACUUM 超时只能通过 `with_lock_timeout()`。在无 CI 下，做“导入即自检”或主流程启动时自检：扫描自身模块，若发现裸 read flag/裸 LIMIT/裸 except 则记 fatal 日志并拒绝跑交易。但用户问若只做一件事，最好：给每个跨边界概念设唯一实现 + 启动自检。可执行：建 `semantics.py` 定义 `ALL = object()`? 或者常量 enum，禁止 `0`。然后 `grep` 检查。但“预防第7,8,9”是事前，不是事后。可能一件事：把“概念”变成“唯一可执行定义 + 启动自检”。 即 SSOT + guardrail.

最后：假绿（注释满足判据 / 喂靶只喂旁支 / 判据读错介质）是不是同一形状？ 是。形状：判据与被判对象之间有两个实现/两个介质，判据的“证据路径”并非执行路径；即“判据不是对生产路径的观测，而是对旁路/影子/注释/介质的生产”。可以命名为“观测双实现”或“证据路径漂移” / “判据旁路” / “代理指标替代真实信号”。与双实现语义漂移同构：概念（修复存在/信号覆盖）有两个实现（生产路径 vs 判据路径），两者对同输入给不同结论，都看起来正常。更通用形状：**双源真相（双路径/双介质）未绑定**，即“同一命题有多个可被当真的来源，且没有一条路径能证明另一条”。假绿是“验证的双实现漂移”：真实行为 vs 验证证据。可以名 "verification bypass" / "green-washing" / "oracle mismatch" / "test oracle problem"? 注释满足判据 = oracle reads text not behavior. 喂靶只喂旁支 = 判据路径和实际路径不同. 判据读错介质 = observation medium mismatch. Common: **判据与生产路径未同源** = "oracle path != execution path" / "证据链旁路". 可搜 "oracle problem", "observability gap", "verification gap", "test oracle", "false positive", "metric mismatch". 但更精确： "two implementations of truth" / "dual source of truth". 用户问“那个形状是什么？” 答：同一形状 = **双源真值未收敛** / **双实现语义漂移**，扩大到验证域就是 **双实现证据漂移**：生产实现与判据实现是两个实现；判据实现被满足≠生产实现被满足。假绿三例都是判据实现和生产实现不同源。修复：判据必须走生产路径或观测生产路径产物；剥注释只是其中一例。

需要不超过1200字。中文字数。要直接结论。可结构化。用户要求不展示推理过程。只给结论。

We need ensure answer includes ① name and search terms ② objective batch criterion third path ③ one preventive action 最后 direct. Keep under 1200 Chinese characters. Need count roughly. We can write concise.

Let's draft.

Title maybe 结论。

① 名字：业界可搜：Single Source of Truth (SSOT) violation；semantic duplication / business rule duplication；semantic drift；dual implementation drift；sentinel value antipattern；contract drift；parallel implementation / shadow implementation。普查法：SSOT audit；semantic clone detection (Type-4)；contract/consumer-driven consistency audit；sentinel/magic-value audit；invariant mining。你的“双实现语义漂移”可保留，但搜“SSOT violation + semantic drift + duplicate business rule + sentinel”更易命中。

② 第三条路：有。不要按 API 调用点，不要按注释自述；按**跨边界语义令牌**聚类：哨兵值、默认值、边界值、空值、异常、TTL、权限标志、幂等键、单位、时区、排序/随机性。步骤：
- 抽 token：`0,-1,None,"",True/False,limit,offset,ttl,timeout,random,shuffle,except,VACUUM,lock,order by,status`。
- AST/regex 标注每个出现：定义点、翻译点、消费点。若同一 token 在≥2个可执行位置被赋予不同语义，或同一概念有多个消费入口，即候选。
- 对每个候选写一行契约：生产者→转换器→消费者→可观察后果。只查“两个消费者”也不够宽；查“**同一契约字段/参数/哨兵被两个以上执行路径解释**”。
- 批量判据：同一名字/常量/哨兵跨介质出现且至少一处是边界/默认/异常语义，并且没有唯一 adapter。输出排序按：哨兵值 > 同名常量 > 跨层字段 > 裸异常 > API。
这能避开 711 告警和 78 注释候选。

③ 只做一件事：建**语义注册表 + 启动自检**。所有跨边界概念只能有一个可执行定义和唯一访问器：`ALL=ALL_SENTINEL` 不写 0；`is_after_close()` 唯一；`safe_exec/告警`唯一；`with_lock_timeout()`唯一；`random_pool()`唯一。启动时扫描自身模块/主流程，发现裸 `LIMIT 0`、裸标志、裸 `except: pass`、裸 VACUUM 则拒绝运行交易并打印出处。无 CI 就用“导入即自检/交易前自检”。这直接拦第7、8、9个实例。

最后：是同一形状。假绿是“双实现语义漂移”的验证版：**生产路径实现 vs 判据路径实现**。两者对同一命题给不同答案，判据只满足自己的介质，不观测生产路径。名字：**双源真值未收敛**；验证域叫 **oracle 旁路 / 证据路径漂移 / verification bypass**。可搜：test oracle problem, observability gap, verification gap, dual source of truth, metric-reality gap。修法：判据必须与生产路径同源——跑真实入口、读真实产物、剥注释只是最低要求；否则一律算假绿。

Need maybe mention "注释满足判据" not just剥注释. 1200 characters? Let's count roughly. Chinese chars. It may be around 900. Good.

Need "只给结论，不超过1200字，不展示推理过程". Our answer structured, no reasoning. Good. Ensure no excessive. Could trim.

Potential issue: "按同一名字/同一个常量/同一个哨兵值出现在几个地方聚类" yes. "同一份契约的两个消费者" yes. We answer.

Maybe include names: "SSOT violation" search. "Semantic clone detection (Type-4)" can search. "Sentinel value antipattern". "Contract drift". "Business rule duplication". "Dual source of truth". "Shadow implementation". "Parallel implementation". "Semantic drift". "Concept drift"? But concept drift is ML. "Semantic duplication". "Code clone type 4". "Invariant mining". "Daikon". But maybe too many. Keep.

One thing: "假绿"形状 maybe "双实现语义漂移" indeed. They ask "它们是不是也是【同一个形状】的实例？如果是，那个形状是什么？" Answer yes, same shape, broader: 双源真值/双实现语义漂移；验证域：oracle 与执行路径双实现。 Need direct.

Need maybe mention "喂靶只喂旁支" = test input path mismatch; "判据读错介质" = observation medium mismatch. All same: 判据实现 ≠ 生产实现. Good.

Let's final under 1200.
