# DeepSeek 咨询（2026-10-06）：把「未收口 111 − 观察 18 = 93」推到收口的执行策略

> ⚠ 提问已**抽象化**（⛔ 无凭据 / ⛔ 无绝对路径 / ⛔ 无真实标识符）。
> ⚠ 触发：本仓明规「我自己定的执行形状/顺序，动手前先问」。

## 我的提问（全文）

> 你是资深工程负责人 + 测试基础设施专家。请给【执行策略与顺序】的裁决与理由。
> 先复述你从我给的事实里读到的约束，再回答。允许说「不该做 / 只做一半 / 顺序该反过来」。
> 
> ## 背景
> 一个**单机、单人 + 多 agent 共用同一棵工作树**的中型量化仓库（Windows）。它有一个**待办总账**（Markdown 表，
> 每行 = 一个条目 + 一个「状态格」）。权威计数：575 项 / **未收口 111 项**。
> 
> 我刚做了一次**全覆盖分诊**（111/111 实测覆盖）。结果：
> 
> | bucket | 数量 | 含义 |
> |---|---|---|
> | `CLOSED_VERIFIED` | **0** | 可闭的 |
> | `WORK` | 16 | 剩余动作是**我能做的工程活** |
> | `DECISION_PACK` | **72** | 剩余动作是**「需要裁决」** |
> | `AUTH_PACKET_PROD` | 3 | 剩余动作是**写生产数据库** |
> | `CONDITION` | 18 | **等日期 / 观察**（用户明确要求排除这组） |
> | `QUARANTINE` | 2 | 隔离，需单独看 |
> 
> ⚠ 关键事实：`CLOSED_VERIFIED = 0` —— 且分诊发现**6 个「格内写过『已收口』后被自己撤回」的活样本**
> ⇒ 没有任何一条能靠「格内写着已收口」关掉。
> 
> ## 本项目的硬纪律（请把答案落在这个框架里）
> 1. 「**一条存在但不在任何自动通路上的断言 = 不存在**」。
> 2. 「守卫必须拿**已知坏样本**喂一遍，证明它**会红**」；且要区分「它跑了」与「它真的出现在被消费的输出里」。
> 3. **机制冻结**：改机制需要触发条件（①人类明确指令 ②可复现的任务阻塞 ③安全事故），且**修完自动回冻**；⛔ 不新增闸。
> 4. **⛔ 不批量关**：每条收口必须**逐条**走一个准入脚本（`close_admit.py --id <ID>`），⛔ 无 `--all`。
> 5. ⭐「**显然题 vs 必答题**」：**能从「系统当前阶段 + 已有设计」推出唯一答案的 ⇒ ⛔ 不许问人**，自己判 + 写明依据；
>    只有答不出的才上报。⚠ 理由：混在一起会让真正需裁的被淹没。
> 6. ⭐「**机制自我服务率**」：问「最近 N 笔产出里，有多少笔触及了**这个系统存在的目的**」；答不出 / 趋近 0 ⇒ 机制在自转。
> 7. ⚠ 授权边界：**「写生产库」必须用户本人用自己的话点名【库】+【这次具体改动】**；⚠ 实测：用户说过
>    「我**全部点头**并授权…按你推荐执行」，**仍被一个自动权限分类器拦下**（理由：「blanket 的说法从未点名那个动作」
>    ⇒ [named+specifics] 标准未满足）。⇒ ⭐ 所以那 3 条**结构上只能是用户动手或用户逐条点名**，⛔ 不是我能推的。
> 
> ## 已知的额外事实
> - 16 条 `WORK` 里有数条**自带前置**：① 一条要一个**安静的机器窗口**（要 5–8 GB 内存，而后台跑着交易守护进程）
>   ② 一条的**硬前置是「先产出一份『影子清单』」否则不许开工** ③ 一条改的是**夜间的看门狗**（改坏 = 夜里没人监督，
>   比「多个监督者抢着重启」严重一个量级）⇒ 这几条都**不能顺手做**。
> - 72 条 `DECISION_PACK` 里，**估计只有一部分真需要人**；其余可能是「能从系统现状推出唯一答案」的显然题
>   （本项目已明规：这类**不许问人**）。
> - 用户的口径逐字：「把未收口中（除了观察项目、等日期等等）**全部推完并收口**，不要浪费时间」。
> 
> ## 请你回答（逐条给理由）
> 
> **Q1（真正的瓶颈）**：在「0 条可闭 + 72 条需裁决 + 16 条工作 + 3 条用户动手」这个形状下，
> **瓶颈到底是「工作不够快」还是「决定不够多」**？请给出**可测量的判据**（即：我该量哪个数来回答它）。
> 
> **Q2（把 72 条拆开）**：给一套**可操作**的判据，把 72 条「需裁决」分成
> （甲）**我能自判的显然题** 与（乙）**真需要用户的**。
> ⚠ 关键：请给**判据本身**，而不是「逐条看」这种建议。什么形状的条目算「能从系统现状推出唯一答案」？
> 什么形状的条目（即使看起来技术性）**必须**留给人？⚠ 请特别处理一个陷阱：
> 「**这条要不要改机制**」——在本项目的机制冻结下，它算不算显然题？
> 
> **Q3（16 条工作的顺序）**：按什么排序？我倾向「先做**不需要任何前置 + 判据可复跑 + 失败代价低**的」。
> 请评判这个序，并指出该用什么**可复跑的量**来证明「做完它，某个数真的变了」（⛔ 避免「改完能报『已修』而下一轮没人复查」）。
> 
> **Q4（那 3 条用户动手的）**：我的计划是把决策成本**压成一行**交给用户：贴 dry-run 的关键数字 + `!` 前缀的精确命令
> （用户直接跑，输出进对话）+ 后果 + 回滚。请评判这个做法；⚠ 并指出：如果用户跑完了，**我怎么验证它真的生效**
> （⛔ 不能只看「命令退出码 0」）。
> 
> **Q5（反对意见 + 停止条件）**：这 93 条本质上是一个**优化类任务**（没有「完成」，只有「停止」）。
> 请给一个**停止条件**（长成什么形状），⛔ 不要给「完成条件」。并直接说：**我是不是应该把力气花在别处**
> （例如：不加闸、不接线，只把「需裁决」的清单交出去）？
> 
> **Q6（边界）**：请指出上面「已知事实」里，**哪一条最可能是我自测错了**的。

### 结论（`content`）

先复述我读到的约束：

- 单机 Windows，单人 + 多 agent 共用同一棵工作树；中型量化仓库。
- 总账 575 项，未收口 111 项。分诊后：`CLOSED_VERIFIED=0`，`WORK=16`，`DECISION_PACK=72`，`AUTH_PACKET_PROD=3`，`CONDITION=18`（用户明确排除：等日期/观察），`QUARANTINE=2`。
- 0 条可闭；且有 6 条“格内写已收口又被撤回”的活样本 ⇒ 不能靠状态格文字关。
- 硬纪律：断言必须出现在自动通路/被消费输出；守卫必须用已知坏样本证明会红；机制冻结，改机制必须有触发条件且修完回冻，不新增闸；不批量关，逐条 `close_admit.py --id <ID>`，无 `--all`；能唯一推出的显然题不许问人；要量机制自我服务率；写生产库必须用户本人用自己的话点名【库】+【具体改动】。
- 16 条 `WORK` 里有多条带硬前置/高风险：安静机器窗口、先产影子清单、夜间看门狗。
- 72 条 `DECISION_PACK` 里“只有一部分真需要人”目前只是估计。
- 用户口径：除观察/等日期外，全部推完并收口，不要浪费时间。

总裁决我先给一句：**顺序该反过来。不要先推 16 条 WORK；先把 72 条拆成“我能自判”与“必须人裁”，同时把 3 条生产授权打成用户包。机制类默认不做；16 条只做安全、解阻、可复跑验证的。**

---

## Q1：真正瓶颈是“决定不够多”还是“工作不够快”？

**裁决：瓶颈是决定吞吐/决定清晰度，不是工程工作速度。**  
更精确地说：瓶颈是“把 `DECISION_PACK` 转成可执行判定”的速度。因为 72 条需裁决，16 条工作；且 0 条可闭、3 条生产授权结构上卡用户。你不是缺人写代码，你缺的是把大量“看起来要裁决”的东西变成唯一答案或一页决策包。

可测量判据：

1. `D_block`：未收口条目中，关键路径下一步是 decision 或 auth，或被 decision/auth 阻塞的条目数。  
2. `W_ready`：16 条 WORK 中，真正 ready 的条目数：无前置、无硬依赖、低失败代价、已有可复跑验证。  
3. `DecisionAgeP50/P90`：条目进入 `DECISION_PACK` 到被解决的时间。  
4. `ClosureRateByBucket`：每周/每轮各 bucket 的收口数。  
5. `CoreTouchRatio`：最近 N 笔产出中，触及系统核心目的（交易正确性、风控、PnL、数据完整性）的比例。接近 0 ⇒ 机制在自转。  
6. `SelfJudgeableRatio`：72 条里按 Q2 判据能自判的比例。

判断规则：  
若 `D_block / max(1, W_ready) > 3`，且 `DecisionAgeP90` 连续两轮上升，则瓶颈是决定。这里 72/16≈4.5，已经强烈偏向决定。若拆完发现多数是甲类显然题，则瓶颈不是“用户决定”，而是“你还没做决定分诊”。

---

## Q2：72 条 `DECISION_PACK` 怎么拆？

**判据本身：把每条看成一个函数 `f(item, repo) -> next_action`。如果 `next_action` 不依赖 repo 外的偏好、风险、授权、预算、审美、业务策略，就是甲；否则乙。**

### 甲：我能自判的显然题

满足以下大多数条件：

- 答案由已有权威推出：代码、测试、ADR、schema、总账规则、现有 guard 规格。
- 不改变机制、闸、守卫阈值、策略，不新增闸。
- 不写生产库，不需要用户授权，不涉及外部合同/钱/法务。
- 局部、可逆、低爆炸半径。
- 能引用具体文件/行/规则，说明“为什么只有这个答案”。
- 能构造已知坏样本，让关联 guard 红；修完后它出现在被消费输出里。
- 典型形状：
  - 状态与事实不一致：代码/测试说 X，条目说 Y，改成 X。
  - 断言存在但不在自动通路上：接到已有通路。
  - 重复/过期：被新 ADR 或已关条目取代。
  - 纯证据补齐：补 commit hash、trace、receipt 以满足 `close_admit.py`。
  - 测试基础设施维护：flaky 隔离、确定性种子、路径规范化。

### 乙：真需要用户

任一条件成立即乙：

- 改机制、改闸、改守卫阈值、改策略、加新闸。
- 写生产库、动授权、动钱、动法务/外部沟通。
- 依赖风险偏好、优先级、排期、命名、UX、业务策略。
- 多个方案都能过现有闸，但取舍不同。
- 正确性依赖 repo 外事实：市场、供应商、用户偏好。
- 失败代价不可逆，或触及夜间交易/看门狗/生产数据。即使逻辑唯一，也只做 packet，不自动执行。

### 陷阱：“这条要不要改机制”算显然题吗？

**不算普通显然题。**  
在机制冻结下，要分两种：

- 如果条目结论是“不改进制”，且没有任何触发条件 ⇒ 这可以是甲：按冻结规则，唯一答案是保持冻结、记录 no-change。
- 如果条目结论是“要改机制” ⇒ 一律乙，除非三项触发之一已有证据：人类明确指令、可复现任务阻塞、安全事故。即使有触发，也只做机制变更包，不自己批。且不允许顺手新增闸。
- 一句话：**“无触发时保持冻结”是显然题；“有触发时改机制”不是显然题。**

---

## Q3：16 条 `WORK` 的顺序怎么排？

你的倾向“先做不需要前置 + 判据可复跑 + 失败代价低”**方向对，但只适用于 WORK 内部；全局顺序要反过来：先拆 72，再排 16。**

WORK 内部排序用：

`S = 解阻能力 + 减少决定数 + 可复跑验证强度 + 可逆性 - 前置风险 - 爆炸半径`

推荐顺序：

1. **硬前置生产者**：若“影子清单”是某条硬前置，先做它。它不是顺手活，是闸。
2. **无前置、低代价、可复跑、已有自动通路**：先清这类。
3. **能减少 `DECISION_PACK` 或给 72 条提供证据的 WORK**：优先，因为它们打瓶颈。
4. **需要安静机器窗口的**：单独排维护窗，别和交易守护进程抢。
5. **夜间看门狗**：最后，且要有回滚、dry-run、已知坏样本、人工监督；若涉及机制改动，按机制冻结走。

“做完它，某个数真的变了”的可复跑量，不能是“已修”：

- `close_admit.py --id <ID>` 成功，且该 ID 从 open 变 `CLOSED_VERIFIED`。
- 关联 guard 的 known bad sample 修前红、修后绿，且 guard id 出现在被消费输出里。
- `DECISION_PACK` 计数下降。
- 依赖该条的 `blocked_by` 计数下降。
- 下游消费者查询/报告能看到变化。
- 每个 WORK 开工前先写验收卡；没有验收卡不做。另起一个 agent 复跑一次，避免“自己报已修”。

---

## Q4：3 条用户动手的生产库操作，怎么交？

你的方案“压成一行 + dry-run 数字 + `!` 命令 + 后果 + 回滚”**可保留，但必须把授权和执行分开。**  
原因：授权边界要求用户本人用自己的话点名【库】+【这次具体改动】。你给命令、用户跑，不等于用户本人授权；自动权限分类器仍可能按 blanket 拦。

应该交的是“一行决策 + 一张授权卡”：

- 库名：精确到生产库/实例/表。
- 改动：精确到 SQL/迁移/行过滤/字段/值。
- dry-run 关键数字：预计影响行数、前后 checksum/sum/count。
- 后果：影响哪些消费者、是否有停机/锁、时间窗。
- 回滚：具体命令 + 备份位置。
- 用户必须用自己的话回一句：  
  “授权对生产库 `<DB_NAME>` 执行 `<具体改动>`，仅此一次。”
- 然后才跑 `!` 精确命令。

验证不能只看退出码 0：

1. 独立只读连接复查：行数、checksum、sum、样本行、迁移账本。
2. 对比 dry-run 预计影响行数和实际影响行数。
3. 跑下游消费者/报表，确认它真的读到新状态。
4. 查审计日志/事务号/用户/时间戳。
5. schema 变更则查 app health 和数据对账。
6. 回滚路径必须在副本上试过，或至少有可恢复快照。
7. 退出码 0 只证明进程没崩，不证明提交、生效、被消费。

---

## Q5：反对意见 + 停止条件

**反对意见：不该把力气花在“把 93 条全部推完并收口”这个目标上。**  
它本质是优化/清账任务，没有完成，只有停止。而且其中 3 条结构上要用户动手，72 条里真需人的必须用户裁，机制类默认冻结。你硬推只会制造“机制自我服务”：改闸、接线、写报告，但不碰系统核心目的。

该把力气花在：

- 自判甲类，直接收口。
- 把乙类压成“一屏决策包”，每条只留一个选择。
- 把 3 条生产操作压成授权卡，不执行。
- 16 条 WORK 只做安全、解阻、可复跑验证的；高风险排期。
- 不加闸、不接线、不为进度改机制。

停止条件长这样，不是完成条件：

- 72 条全部已分类；未解决甲类 = 0。
- 剩余 open 全部落入允许的终态队列：`CONDITION` 有下次复查日期；`QUARANTINE` 有 owner/日期；`USER_DECISION` 每条一页/一行；`USER_AUTH` 每条 named+specifics；`HIGH_RISK_SCHEDULED` 有排期。
- `W_ready=0`，或所有 ready WORK 都已做/已排期，且每条都有前后可复跑量。
- 无触发的机制变更 = 0；新增闸 = 0。
- 最近 N 笔产出中，触及系统核心目的比例回到阈值以上。
- 连续两轮边际收口速度低于阈值，且剩余项都依赖外部输入 ⇒ 停。

---

## Q6：哪条“已知事实”最可能自测错了？

**最可能是：“72 条 `DECISION_PACK` 里估计只有一部分真需要人。”**  
它是“估计”，不是实测，而且是你整个策略的支点。技术性条目很容易被误判成显然题，但只要它改机制、改闸、改守卫阈值，或依赖风险偏好，就必须留给人。反过来也可能有大量其实能自判的被你误留。要验证：抽样 10–20 条，按 Q2 判据分类，让另一个 agent 盲判，量分歧率。分歧高，说明这条“估计”不成立，Q2 判据需要先固化。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need comply. Need first restate constraints from facts. Then answer Q1-Q6. Need be senior eng + test infra. Need adjudicate execution strategy and order. Need allow say shouldn't do/only half/reverse order.

We must reason carefully. Need maybe construct framework.

Let's parse problem.

Single-machine, single-user + multi-agent same working tree medium quant repo Windows. Todo ledger Markdown table, each row entry+status cell. Authoritative counts 575 items / 111 open. Full triage 111/111. Buckets:
CLOSED_VERIFIED 0
WORK 16 (remaining action eng work I can do)
DECISION_PACK 72 (remaining action needs adjudication)
AUTH_PACKET_PROD 3 (remaining action write production DB)
CONDITION 18 (wait date/observe; user explicitly excluded)
QUARANTINE 2 (isolated, separate)

Key: CLOSED_VERIFIED=0; 6 live samples where status cell wrote "closed" then retracted ⇒ none can close by cell text.

Hard disciplines:
1 assertion exists but not on any automatic path = nonexistent.
2 Guard must be fed known bad sample, prove it turns red; distinguish "it ran" vs "it really appears in consumed output".
3 Mechanism freeze: changing mechanism needs trigger (human explicit, reproducible task block, safety incident), auto re-freeze after fix; no new gates.
4 No batch close: each closure must individually go through close_admit.py --id <ID>, no --all.
5 Obvious vs must-ask: can derive unique answer from current system stage + existing design ⇒ don't ask human; self-judge + write basis; only unanswerable escalate. Mixing drowns real asks.
6 Mechanism self-service rate: ask "of recent N outputs, how many touched purpose of system"; can't answer/near 0 ⇒ mechanism spinning.
7 Authorization boundary: "write prod DB" requires user personally in own words name [DB] + [specific change]; blanket authorization blocked by classifier; so those 3 structurally user action or user per-item naming, not me.

Extra facts:
- 16 WORK have prerequisites: ① one needs quiet machine window (5-8 GB memory, background trading daemon) ② one hard prerequisite is "first produce shadow list" otherwise not allowed ③ one changes night watchdog (break = no supervision at night, worse than multiple supervisors competing restart) ⇒ these cannot be done casually.
- 72 DECISION_PACK: estimate only some truly need human; rest obvious from current state; project rule no asking.
- User: "把未收口中（除了观察项目、等日期等等）全部推完并收口，不要浪费时间".

Need answer Q1 bottleneck measurable criterion. Q2 split 72 with operational criteria, including mechanism change trap. Q3 order 16 work, judge tendency. Q4 3 user actions plan, verification not just exit code 0. Q5 opposition + stop condition not completion; should I spend elsewhere e.g. not add gates/wire, just hand over decision list? Q6 boundary: which known fact most likely self-test wrong.

Need maybe mention first restate constraints.

Need be precise, not too long but enough. Desired oververbosity 5. But question complex. Could structure.

Need think deeply.

We need give裁决与理由. Maybe conclusion: bottleneck is decisions, not work speed. Q1 measurable: ratio of open items whose next_action_type is "decision" vs "work"; cycle time by type; count of blocked_by_decision; decision WIP queue; aging; closure throughput per type. Need measure: for each open item, define next_action = {work, decision, auth, observe}. Measure "decision-denominated open items": decisions in DECISION_PACK that are unresolved before work can start. Also "work that is gated by decisions" maybe. Need show 72/93 (excluding condition/quarantine? Actually user wants all except observe/date = 93 = 16+72+3+2? Wait 111 - 18 CONDITION = 93; includes 2 QUARANTINE? 16+72+3+2=93. Yes. If excluding quarantine maybe 91? They say 93条本质上优化 task. So 93 excluding CONDITION. Bottleneck likely decisions: 72 needs adjudication, of which some are obvious but still need classification/decision; 16 work. But if 72 mostly obvious, then bottleneck might be *decision triage*, not human decisions. Need answer: "决定不够多" but more precisely "未把决策变成可执行判定". The measurable bottleneck: Count of open items whose critical path passes through an unresolved decision. Since CLOSED_VERIFIED=0, no closure possible until decision/admission. Work can proceed only on 16; 3 blocked by auth; many decisions block work. We can measure:
- Decision critical-path count Dcp = number of open items where next action is decision or where work cannot start until decision.
- Closure rate per week by bucket.
- Average age of DECISION_PACK.
- Rework/retraction count: 6. 
- "decision latency" = time from item entering DECISION_PACK to resolution; if high and WIP high.
- "work starvation": number of WORK ready (no prereq, no decision, low risk) vs total WORK. If ready work < agent capacity, bottleneck decisions.
- "WIP limit": if decision queue > work queue and age increasing, bottleneck decisions.
- Mechanism self-service rate too.

Need answer Q2: criteria to split 72 into self-judgeable obvious vs human-needed. Need shape.

We need define "能从系统现状 + 已有设计推出唯一答案" shapes:
Self-judgeable (甲) if:
1. The item is a pure classification/validation against existing written authority: e.g., ledger status, existing ADR/spec, schema, invariant, test oracle. The answer is entailed by current repo state; no external preference.
2. The item has a pre-existing decision rule/guard/policy in code/docs; you can cite file:line or hash. If applying rule yields exactly one admissible next action.
3. The action is reversible, local, non-mechanism, testable, and within existing mechanism. E.g., add missing assertion to existing automatic path, fix test flake, update stale doc to match current behavior, close duplicate with receipt.
4. It is a "must not ask" because the project already said "obvious from stage + design"; if two engineers reading same repo would converge.
5. It has a known bad sample and a guard can be made red then green without changing mechanism.
6. The decision is "which of these existing allowed states" not "should we change policy". If only one passes existing gates.

Human-needed (乙) if any:
- Changes mechanism/policy/guard threshold/freeze. Trap: "要不要改机制" under mechanism freeze is NOT obvious. It must be human unless one of triggers is already satisfied and evidenced. Even then, "mechanism change" requires explicit trigger; not a self-judged obvious unless trigger is a reproducible blocker or safety incident, and even then maybe only fix+re-freeze, no new gate. If no trigger, answer is no change; but the "要不要" itself? Wait if no trigger, existing rule says no change. So can self-judge "不批准改机制"? Is that obvious? Hmm question asks: "这条要不要改机制——在本项目的机制冻结下，它算不算显然题？" Need parse.

Mechanism freeze rule: changing mechanism requires trigger (human explicit, reproducible task block, safety incident), and after fix auto-refreeze; no new gates. If item asks "should we change mechanism?" then if none of triggers present, the rule yields unique answer: No, don't change. So could be obvious to reject. But if item is actually reporting a reproducible task block/safety incident, then trigger condition exists; but the decision to change mechanism may still require human? Actually rule says trigger includes reproducible task block; so can self-judge? It says needs trigger条件; not necessarily human approval if trigger is reproducible block. But "机制冻结" probably means mechanism changes are high-risk, need trigger. For trap: "要不要改机制" is not a normal obvious题. It is a special must-ask / must-not-self-approve unless the trigger is already demonstrably met. But if trigger absent, safe default is "不改" and can be auto-resolved as "no change"; if trigger present, human or at least explicit incident review. Need be nuanced:
- If the proposed answer is "不新增/不改机制" and there is no trigger, it's self-judgeable (close as rejected/won't do) because freeze says no.
- If the proposed answer is "改机制", it is not self-judgeable merely because it looks technical. It requires evidence of one of the three triggers. If evidence is a reproducible task block or safety incident, you can prepare a mechanism-change packet but still need human explicit instruction? The rule says "改机制需要触发条件（①人类明确指令 ②可复现的任务阻塞 ③安全事故）" — so if ② or ③, maybe trigger exists, no human? But due to risk, likely still must surface to user? Hmm. The question: "这条要不要改机制——在本项目的机制冻结下，它算不算显然题？" I'd answer: 不能算普通显然题。Only if the existing freeze rule itself gives the unique answer "不改"; then it's obvious to not change. But "要不要改" where a change is proposed cannot be self-approved. Because if trigger absent, answer no; if trigger present, you enter mechanism-change workflow and human explicit instruction maybe not required for triggers ②/③? The rule says trigger conditions include reproducible task block; so maybe you can change if blocked. But "机制冻结" aims to prevent self-service mechanism changes. For safety, treat any "改机制" as human-needed unless the item contains a pre-approved trigger and the action is exactly the minimal unfreeze + re-freeze? But ① human explicit; ② reproducible task block; ③ safety incident. If ②/③ are machine-detectable, you could act? But then you're changing mechanism, high stakes. The problem likely expects: Under mechanism freeze, "要不要改机制" is not an obvious题; because the decision itself is about mechanism, which is frozen; need human. But if no trigger, you can auto-reject. Need state both.

Need maybe classify 72 algorithmically:
For each item, extract:
- next_action verb: "改/加/删" vs "查/证/归档/记录/关闭".
- object: mechanism/gate/guard/policy vs test/doc/data/ledger.
- authority: existing ADR/spec? If action changes authority, human.
- reversibility/cost: reversible local vs prod/data/auth.
- trigger presence for mechanism.
- uniqueness: Does current repo imply exactly one acceptable outcome? Check if outcome is "matching existing invariant" vs "choosing preference".
- external side effects: prod DB, money, risk, user preference, naming, budget, schedule, aesthetic.
- ambiguity count: if multiple valid options with tradeoffs not resolved by existing design ⇒ human.
- can produce a red test with known bad sample? If yes, self-judge. If no, human? Actually if no guard, maybe need mechanism change. But not necessarily human if it's a one-off doc.
- Does it require authorization? prod DB => user. But those in AUTH not in 72.
- "No new gates": if solution adds a gate, must be human. If solution wires existing assertion to existing path, self.
- "Mechanism self-service": if action only improves monitoring/reporting not core purpose, maybe defer/drop? Hmm.

Need provide a decision tree maybe:
1. First check if item's proposed action is "change mechanism/gate/guard/policy"? If yes:
   - If no trigger evidence: auto-resolve as "NO CHANGE / frozen" (self-judgeable, but record).
   - If trigger evidence: move to MECHANISM_PACKET for user; not 甲.
2. If action requires prod DB / auth / money / legal / external communication: 乙.
3. If action's correctness depends on user preference / priority / risk appetite / schedule / naming / UI: 乙.
4. If action can be decided by existing written design: find rule (ADR/spec/schema/test oracle). If rule yields exactly one admissible action, 甲. Else 乙.
5. If action is reversible, local, no new gates, and can be verified by existing automatic path: 甲.
6. If multiple options all pass existing gates but differ in tradeoff: 乙.
7. If action is "what to do with quarantine": 乙 or separate? Quarantine 2 excluded? Actually Q2 72. But quarantine separate.

Need maybe give criteria "什么形状的条目算显然题":
- "状态与事实不一致": current code/test/authoritative table says X, item says Y. Fix to X. Unique.
- "遗漏的接线": existing assertion exists but not on automatic path; wire it to existing path. This is discipline 1. Unique if path already exists.
- "已知坏样本可复现": create/repair guard, feed bad sample, red. Unique if guard spec already exists.
- "重复/过期": duplicate of closed item or superseded by ADR. Unique.
- "纯证据补齐": add receipt/commit hash/trace to satisfy close_admit; no behavior change.
- "测试基础设施维护": flaky test isolation, deterministic seed, path normalization; no mechanism change, low risk.

Must留给人:
- Policy/mechanism/gate threshold changes.
- Any "should we prioritize/accept risk" decisions.
- Prod DB writes/auth (already 3).
- External contracts (broker, vendor, data schema) if not specified.
- Anything requiring naming/UX/legal.
- Anything where two options satisfy existing design but trade off.
- Anything that changes night watchdog or trading daemon behavior? If it's mechanism change, human. If it's bug fix with existing invariant and can be tested offline, maybe self but high risk ⇒ maybe 乙 due to failure cost? The criterion says "能从现状推出唯一答案" doesn't automatically include risk. But high blast radius may require human even if unique. The project rule says obvious题 not ask. But if high risk, maybe need authorization. We can add: even if logically unique, if action touches production trading/night supervision, it's not self-merge; it can be prepared as packet. But Q2 for 72 decision packs, not 16 work. Yet some DECISION_PACK might be "should we change night watchdog"? Then human.

Need Q3: 16 work order. User倾向 "先做不需要任何前置 + 判据可复跑 + 失败代价低". Need judge. I think mostly correct but needs amendment: first do "unblocking/decision-reducing" work? Let's analyze.

16 WORK includes some with prerequisites:
① needs quiet machine window 5-8 GB while trading daemon runs.
② hard prerequisite: first produce shadow list otherwise not allowed.
③ changes night watchdog; break worse.

User tendency: prioritize no prereq + rerunnable + low failure cost. That is good for safe throughput and avoiding self-service. But in this project, because bottleneck is decisions, maybe work order should prioritize:
- First: items that reduce decision queue (produce shadow list, evidence for 72, decision packets).
- Second: safe no-prereq low-cost work that yields measurable closure via close_admit.
- Third: items that unblock other work (shadow list item) even if not low cost? It is hard prerequisite, should do early if it unblocks.
- Then quiet window item scheduled explicitly, not "顺手".
- Night watchdog last/human-supervised, because failure cost high and mechanism freeze maybe.
- Any mechanism changes only after trigger.

So order: 
1. Zero-risk admin/evidence/decision-reduction: generate shadow list if it's prerequisite; classify 72 with criteria; build decision packets; maybe run close_admit on obvious ones. But Q3 asks 16 WORK order. We can say before doing 16, do decision triage of 72 because it determines what work remains. For 16, order by:
   - unblocking power: does it unblock other items / reduce decision count?
   - prerequisites ready? No quiet window, no missing shadow list.
   - verification: can produce a before/after metric in automatic path, with known bad sample red.
   - blast radius: failure cost low.
   - reversibility.
   - duration.
   Score = (unblocks + verifiability) / (prereq + blast + irreversibility). 
2. User's proposed order is okay as "safe default" but incomplete if there's a prerequisite item (shadow list) that blocks others; do that first. Also if a low-cost item doesn't change any consumed output, it's a trap. Need measure "做完它，某个数真的变了". Use a "closure receipt": for each item, define one of:
   - open count decreases by 1 via close_admit.py --id.
   - guard count on automatic path increases by 1; known bad sample red before, green after; the assertion appears in consumed output (e.g., CI log, runtime check, pre-commit?).
   - decision queue count decreases: item moved from DECISION_PACK to WORK/CLOSED with basis.
   - blocker count decreases: dependent items become ready.
   - self-service rate? maybe.
Need not just "已修". The metric must be re-runnable: run same query before/after. Examples:
   - `close_admit.py --id <ID>` exits 0 and ledger status becomes CLOSED_VERIFIED.
   - `pytest tests/... -k guard` red on bad sample, green after; output line contains guard id.
   - `open_items_count --bucket DECISION_PACK` decreases.
   - `blocked_by --id <ID>` count decreases.
Need avoid "改完能报已修而下一轮没人复查": require second independent run by another agent? Since single user + multi agents. Use a "witness": same command run by another agent or scheduled job; or close_admit itself is the only closure gate. But close_admit might be self-serving? Need verify close_admit has known bad sample? We can say: close_admit itself must be tested with known non-closable item and must reject; otherwise it's a password not a gate. Also closure must be recorded with command output hash.

Need Q4: 3 user actions. Plan: compress decision cost into one line: dry-run key numbers + `!` prefix exact command + consequence + rollback. Judge: Good but incomplete/risky. Need ensure [named+specifics] standard: the line must have user's own words naming database and exact change. If you provide `!` command and user runs it, is that "user personally using own words"? The classifier issue says blanket statement failed. Running a command you wrote may not satisfy "用户本人用自己的话点名【库】+【这次具体改动】". Need have user explicitly reply with their own sentence: "我授权对生产库 <DB_NAME> 执行 <具体改动>，仅此一次" before command. The command alone is not authorization; it is execution. Need include DB name, action, table/schema, row filter, expected rows, backup/snapshot, dry-run output, rollback command. Need separate read-only dry-run from write.
"压成一行" may be too compressed. Maybe a one-line decision plus an attached packet. For auth boundary, must not bury specifics. The user can say "同意" but classifier needs named+specifics. So require a one-line authorization with required fields. The `!` command is good for execution after authorization. Also beware `!` prefix in chat may execute on user's machine? In many chat interfaces `!` runs shell? We need mention if the environment supports it; otherwise use exact command block. But likely okay.

Verification after user runs: not just exit code 0. Need:
- Pre/post query in prod: count/rows changed, checksum, sum, schema version, migration ledger, audit log.
- Read-back from production using independent connection/credential/query, not the same script's success message.
- Compare dry-run expected numbers vs actual affected rows.
- Validate downstream consumer: run the actual consumer/query/report that depends on DB, confirm it sees new value and doesn't error.
- Check rollback path exists and is tested on a copy? At least have snapshot before.
- Confirm audit trail: database audit log, transaction id, timestamp, user, statement.
- Maybe run a guard: known bad sample? For DB write, create a verification assertion that would fail if not applied. It must appear in consumed output.
- If no independent verification, treat as unverified. 
- Also ensure no automatic re-apply. 
- If user ran command, capture output including affected rows, and then run read-only verification command. 
- For schema migration, check migration table, app health, and downstream data reconciliation.

Need Q5: 93 items is optimization task no completion only stop. Need stop condition shape, not completion. Should I focus elsewhere? Need answer direct. I think yes: The highest-leverage move is not to "push all 93" mechanically; it's to convert the 72 decision packs into a decision-ready packet and reserve work for only those that are (a) obvious self-judged, (b) low-risk unblocking, (c) user-action packets. Do not add gates or wire new mechanisms just to say progress. If mechanism self-service rate near 0, stop and redirect to core purpose. The user's "全部推完并收口" may be impossible because 3 prod auth and 72 decisions. Need maybe say "只做一半/顺序反过来" allowed. Perhaps: Reverse your order: don't start with 16 WORK; start by splitting 72 DECISION_PACK because it determines what work is real. Also maybe "不该做" any mechanism changes or new gates.

Stop condition shape:
- A stop rule must be measurable and stable. For optimization/backlog, use "marginal value < cost" / WIP cap / aging / core-purpose ratio. 
Possible stop condition:
1. Decision queue is exhausted to a stable set of user-only items: all 72 classified; 甲 resolved/closed; 乙 packaged into <= N decision packets each with one-line choice; zero unclassified.
2. No open item is blocked by an unresolved self-judgeable decision.
3. All ready WORK either done or scheduled with prerequisites; high-risk items are explicitly deferred with owner/date.
4. Auth items are user-owned packets; not counted as your open work.
5. Mechanism self-service rate: last N outputs, at least X% touch core purpose (e.g., trading correctness/risk/PnL/data integrity) rather than ledger/gate self-maintenance. If next cycle would only process ledger/gates, stop.
6. Diminishing returns: for two consecutive cycles, closure count of 甲 items < cost? Actually stop when every remaining open item is either CONDITION, QUARANTINE, user-only, or high-risk scheduled; no item is "ready-for-me".
7. Time-box: e.g., stop when decision packet count reaches 0 and ready work count = 0, or when 2 consecutive cycles yield no new CLOSED_VERIFIED? But that could be failure. Better: stop when marginal closure per hour falls below threshold and remaining items all require external input. 
Need not "完成条件" like all closed. "长成什么形状": a set of predicates on queues: unresolved self-judgeable = 0; user-only packet count finite and each has named action; ready work WIP = 0 or scheduled; mechanism changes = 0 without trigger; core-purpose ratio >= threshold. Then stop and hand off.

Should I spend力气 elsewhere? Yes: after triage, if 72 mostly decisions, the leverage is in making decisions cheap for user and in doing only high-value work. Do not add gates or wire mechanisms to inflate progress. But don't just hand over raw 72. Need "只把需裁决清单交出去" — yes, but filtered and compressed. Hand over 乙 only, not 72; 甲 self-resolve. Also the 3 auth packets. The 16 WORK: do safe ones that reduce queue; defer high-risk. The stop condition above.

Need Q6: which known fact most likely self-tested wrong. Need identify from "known extra facts". Which one is most likely self-test error? Let's inspect.

Known facts:
- 16 WORK have prerequisites: ① quiet machine window (5-8 GB memory, background trading daemon) ② hard prerequisite shadow list ③ changes night watchdog.
- 72 DECISION_PACK estimate only part truly need human; rest obvious.
- User quote.

Which is most likely self-test wrong? The estimate "72里只有一部分真需要人" is an estimate, not measured. It may be wrong in both directions. But question asks "上面『已知事实』里，哪一条最可能是我自测错了的." They want boundary, likely the estimate. Because it's an estimate, not a test. The count 72 is authoritative? Actually full triage. The "估计只有一部分真需要人" is subjective estimate. Could be self-test error. But maybe "6 个格内写过已收口后被撤回" is a fact, but maybe the classifier? Hmm.

Need think: They gave "已知的额外事实" includes: "72 条 DECISION_PACK 里，估计只有一部分真需要人；其余可能是..." That is explicitly an estimate. Most likely wrong because it hasn't been measured. Also "本项目的硬纪律" includes "实测：用户说过...仍被自动权限分类器拦下" — that's an empirical observation. Could be self-test wrong? Maybe the automatic permission classifier behavior might be environment-specific; if you assume it always blocks, you might over-attribute to auth boundary. But they say实测. 

Question Q6: "请指出上面「已知事实」里，哪一条最可能是我自测错了的。" It asks among known facts, which is most likely self-tested wrong. We need choose. I'd say the "72条里估计只有一部分真需要人" because it's an estimate and likely misclassified due to judging "technical-looking" vs "preference/mechanism"; it's the number that drives strategy. But also the 16 WORK prerequisites: "5–8 GB memory" might be wrong if trading daemon memory fluctuates; "quiet window" might be too strict. The "night watchdog break worse" is a risk judgment not self-test. The "user quote" is not self-test. The "all coverage 111/111" could be self-test wrong if triage itself not verified. But they claim实测覆盖. 

Need maybe answer: Most likely wrong is the assumption "72 DECISION_PACK 中只有一部分真需要人" because it's an estimate, not a measurement, and it's exactly the thing your Q2 is trying to operationalize. To test it, sample 10 items, apply criteria, see inter-rater agreement. Second likely: "5–8 GB quiet window" because resource measurement can be stale; measure peak RSS and daemon tolerance. But question asks "哪一条最可能". Give one and why.

Need also mention if the 6 retracted closures are "活样本" maybe you might have misread status cell vs actual closure; but they say triage found. The most likely self-test error could be "CLOSED_VERIFIED=0" because maybe there are closable items that don't have cell text but satisfy close_admit? Wait CLOSED_VERIFIED is defined as "可闭的" from triage. If 0, maybe triage too strict? But they say 111/111 actual coverage. Hmm.

Let's read: "权威计数：575 项 / 未收口 111 项。我刚做了一次全覆盖分诊（111/111 实测覆盖）。结果: CLOSED_VERIFIED 0". Key fact: "CLOSED_VERIFIED = 0 —— 且分诊发现6个「格内写过『已收口』后被自己撤回」的活样本 ⇒ 没有任何一条能靠「格内写着已收口」关掉." This implies they checked status text. But CLOSED_VERIFIED 0 might be because they only looked at status text? They say "可闭的" maybe after triage. Could be self-test wrong: maybe some items are closable via close_admit but not marked. But Q6 asks "已知事实里哪条最可能自测错". The estimate is explicitly "估计", so definitely.

Need also maybe mention "授权边界实测：blanket blocked" might be wrong if the classifier was actually blocking because command didn't name DB; but that's exactly the reason. Not self-test error.

Need provide final answer in Chinese. Need first restate constraints. Then Q1-Q6.

Need ensure answer is actionable, with criteria. Could include tables.

Let's plan final structure:

1. 先复述约束:
- 单机 Windows，单人+多 agent 同工作树。
- 575 total, 111 open; buckets: 0 verified closable, 16 work, 72 decision, 3 prod auth, 18 condition excluded, 2 quarantine.
- 0 CLOSED_VERIFIED; no cell-text closure; 6 retracted samples.
- Hard rules: assertion must be on automatic path; guards need known bad sample red and appear in consumed output; mechanism freeze; no new gates; no batch close; close_admit per ID; obvious vs must-ask; self-service rate; prod DB auth named+specifics; prerequisites for some work; user wants push all except observe/date.

Then Q1:
- 裁决：瓶颈不是 work speed，是 decision throughput / decision clarity. 但更精确：瓶颈是"把 DECISION_PACK 转成可执行判定"的速度，不是"人做决定"的总量。因为 72 需裁决 vs 16 work；且 0 可闭，3 auth blocked by user. Work 16 是有限且部分 blocked. Measurable:
   - D_block = # open items whose critical path next action is decision or blocked by decision.
   - R_ready = # WORK ready now (no prereq, no decision, low risk).
   - Decision latency P50/P90 from DECISION_PACK entry to resolution.
   - Closure throughput per bucket.
   - WIP/aging of DECISION_PACK.
   - If D_block >> R_ready and decision latency increasing ⇒ decision bottleneck.
   - Also mechanism self-service: recent N outputs touching core purpose < threshold ⇒ bottleneck is misallocated.
   - Need measure "ready work hours" vs "decision hours".

Q2:
- 判据. Maybe present as decision tree. 
   - Define item has proposed next action A. Ask if A is admissible under current authoritative design.
   - 甲 self-judgeable if:
     1. A's correctness is entailed by existing repo state: code, tests, ADR, schema, ledger rule. You can cite source.
     2. A does not change mechanism/gate/policy. (Trap separately)
     3. A does not require prod DB/auth/external preference.
     4. A is reversible/local and verifiable by existing automatic path.
     5. There is exactly one admissible next action after applying existing rules; alternatives are invalid or out of scope.
     6. Known bad sample can make associated guard red, and it appears in consumed output.
   - 乙 human-needed if any:
     - Changes mechanism/gate/guard threshold/policy or adds gate.
     - Requires prod DB/auth/money/legal/external communication.
     - Choice depends on risk appetite, priority, schedule, naming, UX, business policy.
     - Multiple valid options pass existing gates but trade off.
     - Correctness depends on facts not in repo (market, vendor, user preference).
     - High blast radius even if logically unique? Hmm maybe "如果失败代价不可逆/夜间交易/生产数据，即使逻辑唯一，也只自动到 pack，不自动执行" for work; for decision, human.
   - Trap "要不要改机制":
     - Not ordinary obvious. Under freeze, the default is 不改 unless one of three triggers is evidenced. 
     - If item asks "should we change?" and no trigger evidence: 甲 — answer is "否，冻结；记录为 no-change" (or maybe move to CLOSED? But closure? It's a decision resolved).
     - If item proposes a mechanism change and trigger evidence exists: 乙 — must produce mechanism packet for user/human trigger; not self-approve. Do not add gates.
     - If item asks to remove a mechanism? Still mechanism change; human/trigger.
   - Provide examples of shapes.

Q3:
- Judge user tendency: mostly right but order should be reversed at top level: before doing 16, first split 72 because decisions determine work. For 16, use score:
   - S = unblocks_other_items + decision_reduction + verifiability + reversibility - prerequisite_risk - blast_radius.
   - Order:
     1. Prerequisite producer: shadow list if it unblocks the hard-gated work. (This is not "顺手"; it's a gate.)
     2. Safe no-prereq, low-cost, rerunnable, existing automatic path.
     3. Items that reduce DECISION_PACK / produce evidence for 72.
     4. Items needing quiet window: schedule explicit maintenance window; don't run while daemon.
     5. Night watchdog: last, with rollback, dry-run, known bad sample, human supervision; if mechanism change, freeze/human.
   - Re-run metric: For each work item define before/after query:
     - `close_admit.py --id` success and ledger count.
     - guard id appears in consumed output; bad sample red before, green after.
     - decision queue count decreases.
     - dependent item blocked_by count decreases.
     - runtime regression metric.
   - Need independent witness: run by another agent or scheduled job; close_admit itself must reject known bad sample. Avoid "reported fixed".

Q4:
- Judge plan: good for execution, insufficient for authorization. Need separate authorization from command. 
- Required packet fields: DB name, exact change (table/column/filter/values), dry-run expected affected rows, backup/snapshot, rollback, blast radius, time window.
- User must say own words with named DB + specifics. `!` command alone is not authorization; if classifier blocks blanket, it may also block "run this". So ask user to reply: "授权对 <DB> 执行 <具体改动>，仅此一次" then run.
- Verification:
   - Independent read-only query against prod: count/checksum/sum, row samples, migration ledger.
   - Compare actual affected rows to dry-run.
   - Run downstream consumer/query; confirm it sees new state.
   - Check audit log/transaction id/user/timestamp.
   - If schema change, app health and reconciliation.
   - Rollback tested on copy; verify backup restorable.
   - Do not accept exit 0; exit 0 only means command didn't crash. It says nothing about rows affected, permissions, transaction committed, or consumed output.

Q5:
- Should I focus elsewhere? Direct: Yes, don't "push all 93" as if completion. After triage, do decision packaging and self-resolve 甲; hand 乙+auth packets to user. Do not add gates/wire mechanisms just to show progress. Use stop condition, not completion.
- Stop condition shape:
   - All 72 classified; unresolved 甲 = 0.
   - All remaining open items are in allowed terminal queues: CONDITION (with next review date), QUARANTINE (owner/date), USER_DECISION (each one-line packet), USER_AUTH (named+specifics), HIGH_RISK_SCHEDULED.
   - Ready WORK = 0 or scheduled with prerequisites; no work item lacks before/after metric.
   - Mechanism changes without trigger = 0; new gates added = 0.
   - Mechanism self-service rate: last N outputs, >= X% touch core purpose (trading/risk/PnL/data integrity) rather than ledger/gates. If not, stop and redirect.
   - Marginal closure per unit time below threshold for two consecutive cycles.
   - Then stop. Not "all closed".

Q6:
- Most likely self-test wrong: "72条里估计只有一部分真需要人" because it's an estimate, not a measurement; and it's the central assumption. To test, sample 10-20, apply criteria, have second agent classify blind; measure disagreement. Also re-check 16 prerequisites? But answer one. Maybe mention second: "5–8 GB quiet window" if want. But final should choose one. 
- Could say: If forced one: the estimate. Because it's explicitly "估计"; the rest are counts/observations. The phrase "只有一部分" may be wrong in either direction; in mechanism-adjacent items, many technical-looking ones may still require human because they change guard/policy. Need not treat it as fact.

Need maybe mention "不该做/只做一半/顺序该反过来" explicitly:
- 不该做：任何机制改动/新增闸，除非触发；批量关；只看退出码；把 72 全交用户。
- 只做一半：3 条 prod 只做 dry-run+packet，不做执行。
- 顺序该反过来：先拆 72，再排 16；不要先清 16。

Need maybe answer Q1 "可测量的判据" detailed. We can present formulas:
- `D_block = count(open items where next_action ∈ {DECISION, AUTH} OR has dependency on DECISION/AUTH)`
- `W_ready = count(WORK items with prereq_ready=true AND risk<=low AND verifier exists)`
- `DecisionAgeP90`
- `ClosureRateByType`
- `CoreTouchRatio = outputs touching core purpose / total outputs`
- Bottleneck is decisions if `D_block / max(1,W_ready) > 3` and `DecisionAgeP90` increasing over 2 cycles. Actually 72/16 ~4.5. But since many decisions may be obvious, measure after split: `D_human` vs `D_self`. If `D_self` high, bottleneck is your decision processing; if `D_human` high, user decision. Need include.

Q2 "判据本身" maybe provide a checklist. We can phrase: "把每条 72 当作一个函数 f(item, repo) -> next_action。若 f 的值不依赖不在 repo 中的偏好/风险/授权，就是甲；否则乙." Good.

Mechanism trap: "要不要改机制" under freeze:
- If item's outcome is "改机制" -> 乙 regardless of technicality.
- If item's outcome is "不改机制" and no trigger -> 甲 (apply freeze).
- If item has one of triggers -> 乙/mechanism packet; not auto.
Need maybe say "机制冻结下，'要不要改机制'不是显然题；只有'在无触发时是否保持冻结'才是显然题." Nice.

Q3 "可复跑的量" examples:
- `close_admit.py --id <ID>` exit and ledger status.
- `pytest -q -k <guard>` with bad sample: red; after fix: green; output contains `GUARD_ID`.
- `rg "GUARD_ID" logs/` or runtime output.
- `count_open --bucket DECISION_PACK` decreases.
- `blocked_by <ID>` decreases.
- `git diff --stat` not enough.
Need say "每个 WORK 条目开工前先写这张验收卡；没有这张卡就不做."

Q4 verification:
- Maybe provide exact sequence:
  1. Before: snapshot/backup and read-only baseline query.
  2. User runs command; capture output with affected rows.
  3. You run independent read-only verification: count, checksum, sample rows.
  4. Run downstream consumer that reads DB; confirm value appears in its output.
  5. Check audit log.
  6. If mismatch, rollback.
Need mention "命令退出码 0 只证明进程退出，不证明 commit/生效/被消费".

Q5 "停止条件" shape. Need maybe say "不是完成条件". Provide bullet list.

Q6: Maybe mention "如果必须只挑一条，我挑『72 里只有一部分真需要人』". Justify. Could also say "其次要重测 5–8 GB 安静窗口" but final maybe.

Need ensure final answer not too verbose. But complex. We can use headings and bullets. Desired oververbosity 5. We can write around 2500-3500 Chinese characters? Maybe okay. Need include enough.

Let's draft in Chinese.

Start with "先复述我读到的约束". Need list.

Then Q1. Q2. Q3. Q4. Q5. Q6.

Need be careful with "CLOSED_VERIFIED = 0" and "6 samples". Mention.

Potential pitfalls: The user asks "请给【执行策略与顺序】的裁决与理由。先复述你从我给的事实里读到的约束，再回答。允许说「不该做 / 只做一半 / 顺序该反过来」。" So we should be decisive. Maybe include "总裁决" upfront after constraints:
- 总裁决：顺序该反过来：先拆 72 和 3 授权包，再排 16 WORK；机制类不做；3 条只做 dry-run+packet，不执行；不要批量关。
Maybe include before Q1? They want Q1 first. Could include after constraints as "一句话裁决". But Q1 asks bottleneck. We can weave.

Let's formulate.

Q1:
"瓶颈是决定不够多/不够清，不是工作不够快。" But "决定不够多" wording maybe they ask bottleneck到底是「工作不够快」还是「决定不够多」. I'd say "决定不够多" as in not enough decisions have been made; but more precisely "decision throughput/clarity". 
Measurable:
- `D_block`: open items whose critical path next action is decision/auth.
- `W_ready`: work items ready now.
- `DecisionAgeP50/P90`.
- `ClosureRateByBucket`.
- `CoreTouchRatio`.
Judgment: if `D_block/W_ready` > 3 and `DecisionAgeP90` rising, decision bottleneck. Here 72/16 ~4.5 before splitting. After splitting, if `甲` large, bottleneck is your triage throughput; if `乙` large, user decision latency.

Q2:
Provide algorithm. Maybe table columns: 甲, 乙. Include trap.

Q3:
"你的倾向是对的，但只对 WORK 内部排序；全局顺序反过来." Then order.

Q4:
"做法可保留，但把 authorization 和 execution 分开. 一行压成三行/一张卡." Then verification.

Q5:
"不该把力气花在把 93 全部推完. 应该把力气花在：甲自判、乙打成一屏决策包、3 条授权包、16 条中安全/解阻的." Stop condition.

Q6:
"最可能自测错的是『72 里只有一部分真需要人』." Maybe mention "它是估计，且是整个策略的支点."

Need maybe mention "QUARANTINE 2" separate: not in 93? Actually 111 - 18 = 93 includes 2 quarantine. User says 93条本质优化. But quarantine should be separate. In Q5 stop condition, quarantine has owner/date. In Q2 only 72. In Q1 maybe exclude condition. In Q3 16. In Q4 3.

Need maybe mention "CONDITION 18 排除" in constraints.

Need maybe mention "close_admit.py --id <ID> no --all" in Q3. Good.

Need maybe mention "known bad sample" in Q3/Q4. Good.

Need maybe mention "assertion exists but not on automatic path = nonexistent" in Q2/Q3. Good.

Need maybe mention "不新增闸" in Q2 trap. Good.

Need maybe mention "机制自我服务率" in Q1/Q5. Good.

Let's write final. Ensure no markdown overly verbose? It's fine.

Need maybe include formulas in code.

Let's produce final answer in Chinese.
