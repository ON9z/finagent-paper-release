# DeepSeek 咨询（2026-09-26 深夜）：索引「定义表」的四态判据、坏定义与低价值索引

> ⚠ 提问已**抽象化**（⛔ 不含项目内部细节、⛔ 不含任何凭据）。
> ⚠ 两个字段都收（`content` 与 `reasoning_content`）。
> ⭐ 提问原因：`A-5e` 前置①「修坏定义」在实测中长出了三个**设计问题**
> （四态判据 / 坏定义改还是删 / 低价值索引建还是删）⇒ 按用户要求（遇到设计、
> 按推荐等要「问 + 结合 + 一切手段」）问一次。

## 我的提问

```
你是一位资深的数据基础设施 / 数据库运维架构师。请**深度思考**，并**主动指出我没想到的维度**。

## 背景（已抽象化，无项目细节）

单机、单人维护的一套本地数据库。有一个**每周运行一次的维护脚本**（建索引 -> ANALYZE）。
它建哪些索引，由代码里一张**硬编码的「定义表」**决定（表名 -> [(索引名, 列清单)]）。
脚本已经在跑（不是假成功），但我这次**只读地**拿真库 schema 把每条定义校了一遍，发现：

- 它报告「缺 13 个索引」，逐条查清后其实是：
  · **3 条定义永远建不出来** —— 它们引用的列在真库里**不存在**。
    ⚠ 根因可追：定义写的是**别的表的列名 / 一个函数参数名**，不是本表的列。
    脚本对每条有 try/except 打印警告 ⇒ **不崩**，但「只读预演」**永远把它们报成「缺」**而执行时永远建不上
    ⇒ **报表与结果不一致**（这被当成一个真缺陷记下来了）。
  · **6 条已被等价索引覆盖** —— 本表**已经有**列集相同（或前缀相同）的索引，只是**名字不同**
    （其中几条是 UNIQUE 约束自动建的隐藏索引）。
  · **剩下 4 条真的缺** —— 但它们所在的表只有 **0 到 342 行**。
- 唯一被反复担心的那个大索引（某张 **1700 万行**表上的复合索引）实测**已被隐藏索引覆盖**，
  且查询规划器的 EXPLAIN 显示**它早就在用**它了 ⇒ 「大表一直在全表扫」这个结论是**错的**。

## 我打算做的改动

把「有 / 没有」这个二分判据，换成**四态**：`invalid`（定义引用的列不存在）/ `present`（同名已有）
/ `covered`（本表已有等价索引）/ `missing`（真缺且可建）。
**只读预演**与**执行路径**共用这同一个判据；执行**只对 `missing` 动手**；
且「建了几条」改成**事后回读系统表核实**，⛔ 不再数「我调用了几次建索引」。

## 请只给结论，不超过 600 字，不要展示推理过程。回答：

(1) 这个「四态」设计是对的吗，还是**过度设计**？最强的**反对**理由是什么（一句话）。
(2) 那 3 条「永远建不出来」的定义：应当**改成真列**、还是**直接删掉**？**由什么决定**？
(3) 那 4 条「真缺但在 0–342 行小表上」的索引：**照建**（求与定义表一致）还是**删掉**（零收益）？
   判据是什么？
(4) 「硬编码的定义表当权威」 vs 「从 schema 现算」—— 对**单机单人**系统，哪个更对？为什么？
(5) 一个我**没想到**的风险维度（一句话）。
```

### 结论（`content`）

(1) 对，不算过度设计；最强反对：若定义表本身会腐化，四态只是把错误分类，`invalid` 应硬失败到人，而非成为正常状态。

(2) 由“意图是否仍成立”决定：仍有查询/约束需求→改成真列并加 schema 校验；无需求/纯误抄→删。列不存在不是删的唯一理由。

(3) 不由行数决定。判据是查询模式、约束、未来增长和维护成本：有真实收益或定义表是承诺→建；无证据且表小→从定义表删/标 optional，别为“一致”建死索引。

(4) 单机单人应采取“硬编码声明期望态 + schema 回读现实态”的混合；纯 schema 现算只能得现状，不能表达意图；纯硬编码不校验会腐化。硬编码作权威，但必须可验证、可阻断。

(5) 未想到：`covered` 不能只看列集/前缀；必须校验唯一性、谓词、表达式、INCLUDE、opclass/collation/排序；尤其 UNIQUE 约束的隐藏索引会随约束变更而消失，覆盖会假阳性。

### 推理链（`reasoning_content`）

We need answer in Chinese, <=600 chars? User says 不超过600字. Need only conclusions, no reasoning. Need answer (1)-(5). Need deep, proactive. Must be concise. Need include strongest objection, decisions criteria, etc. We can craft within 600 Chinese characters. Need maybe 5 items. Ensure no reasoning process. Need likely mention invalid should be source-of-truth decision: 改成真列 if intent still valid and query needs; otherwise delete. The 3 definitions root cause likely copy-paste. For small indexes: 建 if definition table is intended desired state and future growth/consistency; delete if no query uses and maintenance cost. Criterion: query workload/constraints/DDL source of truth, not row count. Hardcoded vs schema compute: single human, hardcoded as desired state with validation is better? Or schema-compute? Need decide. For single-machine single-person, declarative desired-state table + schema introspection for reconciliation is right. Pure schema-compute lacks intent; hardcoded without validation rots. So hybrid. Risk dimension not thought: index name collisions/concurrent DDL/autovacuum/ANALYZE? Or hidden unique indexes depend on constraint, dropping constraint drops index; equivalence detection must include uniqueness, partial, opclass, collation, include columns, predicate, expression, order, nulls, tablespace, validity, readiness. Also "equivalent index" can be misleading: prefix equality? For query planner, prefix isn't full equivalent for all queries; UNIQUE vs non-unique affects constraints and write cost. Another risk: "covered" by hidden index tied to constraint—can't drop/reuse independently; if constraint removed, coverage vanishes. Also read-only preview vs execute with locks. Need one dimension not thought: privilege/lock/timeout? Single user. Maybe index bloat and redundant indexes write amplification. But the prompt explicitly says "主动指出我没想到的维度". Need one risk dimension likely "等价索引的覆盖不是集合相等，而是规划器语义等价：唯一性、部分索引谓词、表达式、排序、包含列、opclass/collation、INCLUDE、NULLS、统计目标；否则会误判 covered". That's strong. But asked one sentence. Could be.

Need (1)四态对否/overdesign? It is not overdesign; but strongest objection: 若定义表本身是脏数据，四态只是给脏数据分类，没解决权威来源；或 "invalid 应阻断/告警到人，而不是静默四态". Need answer: 基本正确，不是过度设计，但 strongest objection: 把无效定义降级为状态会掩盖配置腐化，正确应让 invalid 成为硬失败/CI 阻断，否则只是把 bug 变成报表。 Hmm.

Question (1) "这个四态设计是对的吗，还是过度设计？最强的反对理由是什么（一句话）。" We can say: 对的，不是过度设计；最强反对：invalid/covered 应由 schema/规划器判定，四态若仍以硬编码表为权威，只是把配置错误包装成状态，可能掩盖腐化。 That's one sentence.

(2) 3条永远建不出来: 改成真列还是删掉？由什么决定？由 "定义意图是否仍对应真实查询/约束需求" 决定；不是由列名像不像。若需求仍存在，改成真列并加校验；若需求消失或只是错抄，删。其实如果定义引用别的表/函数参数名，说明误抄。 Need maybe distinguish: If that column is needed, correct to actual column and confirm query uses index; else delete. Also if table small? no.

(3) 4条小表缺索引: 照建 vs 删掉? Criterion: 是否有真实查询/约束/未来增长/一致性需求. Row count is not decisive. If definition table is desired-state contract, build now if cheap; if no workload and no growth, delete from definition table. For 0-342 rows, index可能 still useful for FK/lookup/unique? But missing indexes not covered. Need mention small表建索引成本低但维护/写放大仍在; 0 row no stats? ANALYZE? If table 0-342 rows, query likely seq scan anyway. But if frequent point lookup on 342 rows, index may not help. Criterion: 查询模式与约束，不是行数。 If no evidence, remove to keep definition table honest. But if table will grow, build. Since single maintainer, simplest: build if definition table is intended target; otherwise delete from desired state. Need maybe state "先删定义/或标注 optional，而不是照建以求一致；一致性应服从意图。"

(4) hardcoded definition table vs schema compute. For single machine single person, which more correct? I think declarative desired state (hardcoded) is more correct for intent and reproducibility, but must be validated against schema and workload. Schema compute alone can only tell existing, not intended; cannot decide missing/invalid/covered. So hybrid: hardcoded as desired state, schema as reality, reconciliation. Why: single maintainer needs explicit, reviewable, versioned intent; schema compute drifts with accidental indexes and constraints. But if hardcoded rots without validation. So answer.

(5) risk dimension: "covered"误判 from unique constraints hidden indexes: dropping/changing constraint silently removes coverage; also prefix equivalent not always equivalent. Which one to choose? Prompt says one. I can mention "等价/covered 必须按规划器语义校验（唯一性、谓词、表达式、排序、INCLUDE、opclass/collation），否则唯一约束隐藏索引会在约束变更时让覆盖消失。" That's a sentence, but maybe two clauses. Need within 600 chars. Let's count.

Need final in Chinese. We can format:

(1) 对，不算过度设计；最强反对：若定义表本身会腐化，四态只是把错误分类，invalid 应硬失败到人，而非成为正常状态。

(2) 由“意图是否仍成立”决定：仍有查询/约束需求→改成真列并加 schema 校验；无需求/纯误抄→删。列不存在不是删的唯一理由。

(3) 不由行数决定。判据是查询模式、约束、未来增长和维护成本：有真实收益或定义表是承诺→建；无证据且表小→从定义表删/标 optional，别为“一致”建死索引。

(4) 单机单人应采取“硬编码声明期望态 + schema 回读现实态”的混合；纯 schema 现算只能得现状，不能表达意图；纯硬编码不校验会腐化。硬编码作权威，但必须可验证、可阻断。

(5) 未想到：covered 不能只看列集/前缀；必须校验唯一性、谓词、表达式、INCLUDE、opclass/collation/排序；尤其 UNIQUE 约束的隐藏索引会随约束变更而消失，覆盖会假阳性。

Need count. That's around maybe 350 Chinese chars. Good. Need ensure "不超过600字". Good.

But maybe (1) strongest objection: "四态把 invalid 正常化，而不是 fail fast" Good.

Need maybe mention "执行只对 missing 动手" and "事后回读系统表核实" is correct. Could include in (1) or (4). But asked only 5. We can mention "事务/并发/锁" risk? The one risk dimension I gave is covered semantics. Is that "没想到"? They did mention equivalent indexes, hidden unique. But maybe they didn't think about constraint dependency. That's good. Could also mention "ANALYZE after index build" maybe not. Need one sentence.

Need maybe answer "四态设计是对的吗，还是过度设计?" I said 对. Strongest objection one sentence. Good.

Need maybe avoid "推理过程" but final is conclusions. Fine.

Need final only. Ensure no extra. 

Let's produce final.
