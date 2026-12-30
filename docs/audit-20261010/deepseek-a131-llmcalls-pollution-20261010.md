# DeepSeek 咨询（2026-10-10）：**离线评估流量与生产共用同一张 LLM 调用审计表**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符、⛔ 不含用户数据）。
> ⚠ 喂进去的实测**本笔已自核**（只读 `mode=ro` 直查生产表：6503 行 / `task IS NULL` 4342 / 其中 ollama 评估 3949 / 10-10 当天生产 0 行）。
> ⚠ 触发点：本条要落的是**设计与口径建议** ⇒ 按本仓规矩动手前先问。

## 我的提问（全文）

> ⭐ 请直接给结论与可执行形状，⛔ 不要长篇推理。我会按你的判据动手，所以请把
> 「动手条件 / 停手条件 / 双向可红的判据 / 为假条件」写清楚。
> 
> 【场景】单人-单机 A 股**模拟盘**（paper，未上线）量化系统，一个 Agent 维护。
> 系统里有一张**LLM 调用审计表**（一行 = 一次 LLM 调用）。它被加入时，设计意图逐字是
> 「**双账户审计**」= 「每笔 LLM 调用都能追到**是哪个账户、哪个任务**发的」；为此加了两列
> （`task` 按次可传；`account` 只能构造时传）。列注释逐字：「**NULL 是诚实，不是错误**」。
> ⭐ 该表的写者是**唯一那个 LLM 客户端类**，它把库路径**硬编码成绝对路径**（⛔ 无环境变量开关、
> ⛔ 无「离线/实验模式」入口）⇒ **仓内任何进程用这个客户端，行就落进这张表**。
> 
> 【已实测（⭐ 只读直查生产表；⛔ 非推断、⛔ 非转述）】
>   · 全表 **6503** 行。`task IS NULL` = **4342（66.8%）**。
>   · ⭐ 这 4342 行里 **3949 行（91%）**来自 `provider='ollama'` 的**本地小模型** ——
>     即**我自己的离线评估**：被评的尺子是 **203 道题**，一次评估按 **203 行/臂** 落库，
>     我跑了多个臂（含若干合并/量化后的检查点、以及若干未微调的对照底模）。
>   · ⭐ 该 3949 行里 `empty_content=1` → **0**、`finish_reason='length'` → **0**
>     ⇒ **评估流量【从不】触发那两个「失败信号」列**。
>   · 逐日污染（当天 ollama 行 / 当天总行）：09-22 95.5% · 10-06 92.5% · 10-08 61.9% · **10-10 100%**。
>   · ⭐⭐ **10-10 当天：总 3051 行，评估 3051 行，生产 = 0 行。**
>   · 另有一个消费点逐字是：`SELECT COUNT(*) FROM llm_calls WHERE ts LIKE '<某天>%'`
>     ⇒ `>0` 报 **ok**、`=0` 报 **bad**（这是一个「**这条通路今天还活着吗**」的部署后验收传感器）。
>     ⇒ ⚠ 因此：**当天生产一次调用都没有（通路死了）但评估跑过 ⇒ 它报 ok 并打印「3051 行」= 假绿**；
>       而**当天什么进程都没跑 ⇒ 它报 bad = 假红**。它量的是「有没有东西写进这张表」，
>       ⛔ 不是「生产 LLM 通路是否工作」。
>   · ⚠ 另一个已发生过的消费者：某次「要不要自建训练」的裁决，**年化 API 成本**就是拿这张表算的
>     （当时取的是两个【未被污染】的交易日；若今天重算，量级会被评估流量抬高约 50×）。
>   · ⚠ 另一条相关现场：**我自己的外部咨询脚本**也读/写过这张表（同族）。
> 
> 【我这一侧的操作约束（⛔ 请当硬约束）】
>   · 我的硬规矩：⛔ 不写生产库（只读可以）· ⛔ 不新增守卫/机制，除非用户逐字点名
>     （本项目有「机制冻结」清单）· ⛔ 不批量关 · 改任何东西前先量「改完那个数变成几」。
>   · 本项目**已有的明文反制**（⛔ 请当成对我的约束，⭐ 它们正对着你的建议）：
>     「**一条存在但不在任何自动通路上的断言 = 不存在**」·
>     「**接线 ≠ 生效**：量『它真的出现在被消费的输出里了吗』」·
>     「**准入 ≠ 清理**：只做准入、没有回收的守卫会单调累积」·
>     「**照你见过的那一次失败造的守卫，只在那个方向上有效**」·
>     「**可见的阈值会被被约束的那一方优化掉**」。
>   · ⚠ 该客户端源码里**已有一条**关于同类问题的注释，逐字：「**不手写名单** —— 『只豁免某一种
>     provider』这种写法会在**下一个本地 provider** 上原样再犯」。
> 
> 【我的初步判断（⭐ 请批判）】
>   ⭐ 判断 = 这是**缺陷**（该表声明的用途是**生产审计**，⛔ 不是全局实验日志），
>     最小正确动作 = **让「实验/离线」与「生产」在这张表里可判别**，
>     ⛔ 而不是去逐个修被污染的消费者。
>   ⭐ 但我**不确定**哪一种分离形状对：给消费侧加过滤？给写侧打标签？还是干脆物理分库？
> 
> 【问题】
> 【Q1】⭐⭐⭐ 这**是不是**缺陷？（⚠ 请正面回答「也许这张表本来就该是全局日志，consumer 自担过滤」这个读法。）
>   ⭐ 若你说不是 ⇒ 请给**可判别的**依据（⛔ 不许用「重要性」）。
>   ⭐ 若你说是 ⇒ 请指出**哪一条被违反的原则**（是「声明用途 ≠ 实际用途」还是别的）。
> 
> 【Q2】⚠ 若分离，请在下面选一个并给**判据**（⚠ 我要能机械判「选对了」的判据，⛔ 不要「更干净」这种话）：
>   (A) **消费侧过滤**：每个读这张表的地方自己排除实验流量
>   (B) **写侧打标签**：给实验流量按次传一个 `task=` 标记（⚠ 而该表 `task` 的语义是「哪个**生产任务**」）
>   (C) **物理分离**：实验/离线流量写另一张表或另一个库（⚠ 而写者路径是硬编码的）
>   (D) 以上都不是 —— 请给你的形状
>   ⚠ 并回答：**(A) 会不会重蹈「消费点 N 处、新增调用点会再漏」**（本仓已被这条咬过）？
>   ⚠ **(B) 会不会污染 `task` 列的语义**（它声明的是「哪个任务」，而「这是一次实验」不是任务）？
> 
> 【Q3】⭐⭐ **判别键**该是什么？⚠ 本仓已明文否定「手写名单」（『只豁免 ollama』会在下一个本地
>   provider 上再犯）。⇒ 请给一个**非名单**的判别键，并回答：
>   「同一个 provider 既可能跑生产、也可能跑实验」时，你的键还成立吗？
> 
> 【Q4】⭐ **双向可红的判据**：那个「通路还活着吗」的传感器，请给一条**两个方向都会红**、
>   且**入口条件不成立时不假装通过**的形状（⚠ 现在：没跑 ⇒ 红；只有实验 ⇒ 假绿）。
>   ⚠ 本项目已被咬过一次的同族坑：「**剔掉失败项出判据域 ⇒ 判据变恒假**」。
> 
> 【Q5】⚠ **该不该由我动手**（我只有「不做生产动作」这条约束，⛔ 没有逐字点名）？
>   ⭐ 请用**改动本身的形状**做判据（⛔ 别用「重要性」）：什么样的改动算「非生产准备」（我该做），
>   什么算「生产动作」（我停下等点名）？
> 
> 【Q6】⚠ **为假条件**：什么观察会证明「按你判的做」是错的？（⛔ 可观测信号，⛔ 别给「出问题就回滚」）
> 
> 【Q7】⭐ 有没有**比我这条路更短的路**？🌰 如果这张表**当前唯一的自动消费者**就是 Q4 那个传感器，
>   ⭐ 那么「分离流量」与「修那一个传感器」，哪个才是真前置？⚠ 请排序并说明「谁阻塞谁」。

### 结论（`content`）

结论：**是缺陷。**  
不是“这张表本来就该是全局日志”。若硬当全局日志，必须同时满足：表契约明说全局、每行有非 provider 来源键、所有自动消费者强制过滤生产。现在 0/3。  
违反的原则：**声明用途 ≠ 实际用途**。它声明是“生产双账户审计”，但写侧没有“生产/实验”维度，读侧却把它当生产活信号和成本源。

## Q1 是不是缺陷
**是。**  
`10-10：总 3051，评估 3051，生产 0` 且传感器报 ok，这直接证明表已无法支撑其声明用途。  
「NULL 是诚实」只说明缺 task 不是错，**不等于缺 task 就可判为实验**。  
所以不是消费者单点错，是**写入契约缺来源维度**。

## Q2 选哪个形状
选 **(D)**：**写侧显式来源键**，不是 `task`。  
形状：加 `origin` / `run_kind`，值域至少 `production | experiment | unknown`。  
- `task` 仍只表示“哪个生产任务”，可为 NULL。  
- 实验行：`origin='experiment'`，`task` 继续 NULL 或另放实验 run 信息。  
- 生产行：`origin='production'`。  
- 默认必须是 `unknown`，不能默认 production。未知不能假装通过。

判据，机械可判：
1. 在副本回放 10-10：3051 行标 `experiment` → Q4 传感器必须 **BAD**。  
2. 插入 1 条 `origin='production'` 合成行 → Q4 传感器必须 **OK**。  
3. 成本查询加 `origin='production'` → 回到污染前量级；不加 → 仍约 50×。  
4. 新增本地 provider 跑实验 → 不需要改 provider 名单，仍是 `experiment`。

Q2 附加：
- **(A) 会重漏**：消费点 N 处、新调用点会再漏；除非强制所有消费者只走唯一生产视图。本仓没有强制入口。  
- **(B) 会污染 `task` 语义**：`task` 是生产任务，不是运行模式。  
- **(C) 可，但更重**：写者硬编码绝对路径，物理分库必须改客户端/路由。除非要 DB 级强制隔离，否则 D 更小。

## Q3 判别键
**非名单键 = 调用来源上下文，不是 provider。**  
具体：写侧显式 `origin='production'|'experiment'|'unknown'`。  
同一个 provider 既跑生产也跑实验时**仍成立**：生产调用标 production，实验调用标 experiment，键与 provider 正交。  
不要用 `provider='ollama'`，那正是仓内已否定的手写名单。

## Q4 双向可红的传感器
不要 `COUNT(*) > 0`。用：
```sql
SELECT
  SUM(origin='production') AS prod,
  SUM(origin='experiment') AS exp,
  SUM(origin IS NULL OR origin='unknown') AS unknown,
  COUNT(*) AS total
FROM llm_calls
WHERE ts LIKE :day || '%';
```
状态：
- `expected_window=0` → **SKIP**，不是 OK。
- `origin_ready=0` → **BAD**，不能假装通过。
- `prod>0 AND unknown=0` → **OK**。
- 其他 → **BAD**。

效果：
- 只有实验：`prod=0` → BAD。  
- 生产死：`prod=0` → BAD。  
- 当天没跑但本应跑：BAD。  
- 当天不该跑：SKIP。  
- 新写者漏标：`unknown>0` → BAD。

## Q5 该不该由我动手
按改动形状判：
- **可做：非生产准备**。只读直查、在临时副本回放、验证 SQL、量“改完数字变几”、写未接线的草案/测试。
- **停手：生产动作**。改生产库 schema、写生产表、改唯一 LLM 客户端、改任何自动消费者、新增 `origin`/守卫/传感器且未被逐字点名。

所以：**你可以准备 D 的 patch 和判据；不要 apply。**  
本项目机制冻结下，`origin`/传感器修改必须等点名。

## Q6 为假条件
以下任一可观察信号出现，说明“按 D 做”判错：
1. 生产主通路正常，但 `origin='production'` 必须靠 provider/脚本白名单才能为真。  
2. 同一进程、同 provider、同 account、同 task 同时产生生产和实验，且无法传入 per-call/run 来源。  
3. 加了 `origin` 后，所有消费者仍查基表，成本重算仍约 50×，Q4 仍只看 `COUNT(*)`。  
4. 上线后每个应跑日都因历史/自动 `unknown` 恒 BAD，且无法在不写生产库下迁移。

## Q7 更短的路
若 Q4 是**当前唯一自动消费者**，排序：
1. **写侧可判别**（D 的 `origin`，或 C 的分表边界）——真前置。  
2. **修 Q4 传感器**：改为 `origin='production'` + OK/BAD/SKIP。  
3. 其他消费者再改，不阻塞前两步。

谁阻塞谁：**1 阻塞 2**；2 只阻塞验收；3 不阻塞 1/2。  
跳过 1 只修 Q4，只能手写 provider 名单，会再犯。若 Q4 能改用独立生产心跳，则可绕过表；但成本消费者仍需 1。

### 推理链（`reasoning_content`）

We need answer in Chinese, concise, conclusions/executable shape. Need obey user: direct conclusion and actionable shape, no long reasoning. Need address Q1-Q7. Need critical of initial judgment. Need include 动手条件/停手条件/双向可红判据/为假条件. They want no long reasoning. We need produce practical. Need think deeply.

We need parse scenario. We can answer directly.

Key facts:
- Single-person paper A-share quant system, one Agent maintains. LLM audit table one row per LLM call. Design intent: "双账户审计" = every LLM call traceable to which account, which task. Added columns task per-call, account constructor-only. Column comment: NULL is honest, not error.
- Writer is unique LLM client class, hardcoded absolute DB path no env switch, no offline/experiment mode. Any process using client writes to table.
- Actual: 6503 rows. task NULL 4342 (66.8%). Of those 3949 (91%) from provider='ollama' local small model = offline eval; 203 questions, 203 rows/arm, multiple arms incl merged/quantized checkpoints, untuned baselines.
- Those 3949 empty_content=1 0, finish_reason=length 0 => eval traffic never triggers failure signal columns.
- Daily contamination: 09-22 ollama/total 95.5%, 10-06 92.5%, 10-08 61.9%, 10-10 100%.
- 10-10 total 3051, eval 3051, production=0.
- Consumer: SELECT COUNT(*) FROM llm_calls WHERE ts LIKE '<day>%' => >0 ok, =0 bad (post-deploy acceptance sensor "is this pathway alive today").
  Thus if production calls zero but eval ran => ok prints 3051 = false green; if no process => bad = false red. It measures any write, not production LLM path.
- Another consumer: self-build training decision, annualized API cost computed from table (took two uncontaminated trading days; if today recompute, magnitude inflated ~50x by eval traffic).
- External consulting script also read/write table same family.

Constraints: no write production DB (read only) no new guards/mechanisms unless user names exactly. Project mechanism freeze list. No batch close. Before changing anything measure post-change number. Existing countermeasures:
- "An assertion that exists but not on automatic path = nonexistent"
- "Wired ≠ effective: measure did it appear in consumed output"
- "Admission ≠ cleanup: guard only admission no reclamation accumulates monotonically"
- "Guard built from one failure you saw only effective in that direction"
- "Visible threshold optimized away by constrained party"

Client source already comment: "don't handwrite lists — 'only exempt certain provider' will repeat on next local provider."

Initial judgment: It's defect (table declared purpose production audit, not global experiment log). Minimal correct action = make experiment/offline vs production distinguishable in table, not fix each contaminated consumer. Unsure shape: consumer filter? writer tag? physical split?

Need answer Q1: Is it defect? Address reading "maybe table should be global log, consumers filter". We need decide. Based on facts, likely yes defect because declared purpose is production audit, but actual includes experiments untraceable. The violated principle: "声明用途 ≠ 实际用途" / single source of truth? Maybe also "审计表 must be write-only append with provenance"? Need be clear. But need consider if table could be global log? We need give discriminable evidence. If global log reading, then column task NULL comment "NULL is honest" supports that missing task is not error, so experiments can have NULL. But design intent says "每笔 LLM 调用都能追到是哪个账户、哪个任务发的". The eval calls are LLM calls too, but do they have account/task? They are from same client? They have account? task NULL. If table intended only production audit, then eval writes are out-of-scope and pollute. If table intended global log, then consumers must filter; but then design intent "双账户审计" is not global log. Also column `account` can only be constructor; maybe eval has an account? If not, account NULL? Not given. The defect is not necessarily "eval writes" if table is global. But the consumer false green and cost miscalc are consequences. Need decide if defect from declared purpose. The user wants positive answer. I'd say yes, defect. Violated principle: 声明用途 ≠ 实际用途 (write scope/read contract mismatch). Specifically the writer has no way to satisfy declared invariant for non-production calls; table cannot distinguish provenance, so it cannot fulfill "每笔调用追到账户/任务" for all rows, and consumers cannot know whether count is production. Also "NULL 是诚实" means task NULL is honest, but not sufficient: honest missing task doesn't distinguish experiment vs production. The defect is not that eval rows exist; it's that rows have no production/experiment discriminator while table is consumed as production audit.

Need Q2 choose shape. Need mechanical criteria. Options A/B/C/D. Need consider constraints: writer hardcoded; no env switch; no new mechanism unless named. We need recommend shape maybe (D) with a non-list discriminator, perhaps change table contract to include `source`/`kind` or `run_id`/`session_id`? But constraint says no new guards/mechanisms unless named. However question asks if separation, choose one. Need maybe choose (D): "写侧打来源标签（不是 task） + 保留 task 语义；标签由调用方上下文决定，不由 provider 决定；默认生产? or default unknown?" But adding column is mechanism? They said no new guards/mechanisms unless user names exactly. But user asks Q2, maybe we propose shape but not execute until named. Need answer with shape and judge.

Let's analyze options:
(A) Consumer-side filter: Each read filters experiment. Problem: N consumers, new call sites leak. This repo bitten. So not choose as primary. Could be supplemental after writer labels.
(B) Writer-side task= experiment marker: pollutes task semantics because task means production task. Also if task is per-call and already nullable, using task='eval' conflates. Not good.
(C) Physical separation: experiment writes another table/db. But writer path hardcoded, so requires modifying client to route or parameterize DB path. That's bigger, and if no env switch, need explicit constructor param maybe. Also if "any process using this client writes table" then to separate must change client or have separate client. But maybe physical separation is cleanest for production audit? However it may be a production action? Also no new mechanisms? But if approved, yes.
(D) Something else: Add an explicit provenance column/table metadata? e.g., `call_origin` or `run_kind` with values `production`, `experiment`, `unknown` not derived from provider. Writer must require/accept `origin`? But writer currently only task per-call, account constructor. Need if experiment can pass task? If `origin` per-call, then experiments can label themselves. But if existing clients don't pass, default? Need default must not silently mark as production. Perhaps default `origin='unknown'` and production consumers require `origin='production'`. But then production path must pass production. That's a write-side tag but not `task`. It avoids polluting task. It is a new column/semantic. Mechanical criterion: after label rollout, for a known experiment run, query `SELECT origin, COUNT(*) ...` should show 100% experiment; for a known production call, 100% production; for unknown older rows, origin='unknown' and excluded from production counts. "选对了" if production acceptance sensor queries `origin='production'` and returns 0 when only eval runs, >0 when production call. Cost consumer queries `origin='production'`. If some new local provider appears, it still falls into unknown unless it explicitly declares origin, not based on provider list. But "same provider both production and experiment" holds because origin is per-call/context, not provider. This seems good.

But user asks "若分离，选一个并给判据". We can answer: 不选 A/B/C 单独；选 D：写侧显式 provenance，字段名不要叫 task，叫 `origin`/`run_kind`/`channel`? Need be careful with mechanism freeze. We can say shape: 在写入侧加一个**调用来源**（不是 provider，不是 task）字段/表，值域 `production|experiment|unknown`；`task` 仍只表示生产任务，实验行 `task` 继续 NULL 或实验任务名放在 `run_id`? Hmm.

Could also propose "两张表视图" maybe: same physical table but a view `llm_calls_production` that filters `origin='production'`. But that's consumer side? It centralizes filter. But if view is not on automatic path? "An assertion exists but not on automatic path = nonexistent." Need consumers use view. But new consumers could query base table. So writer label is more fundamental.

Need answer (A) will re-leak? Yes, if each consumer filters, any new consumer of base table leaks; it repeats "consumer N, new call site漏". Unless all consumers are forced through a view and base table not accessible? But SQLite? Not specified. If can revoke? Maybe paper single machine. But hard to enforce. So A alone not chosen.
(B) pollutes task semantics? Yes. `task` means production task. Using `task='experiment'` makes task column mixed. Also `NULL is honest` maybe but not enough. So no.
(C) physical separation? It is robust for production audit but writer path hardcoded; requires modifying writer/routing. Also doesn't solve same client if no origin; but if separate writer, maybe. But if experiments use same client, they still write production table. Need change client. Could be okay if approved. But "any process using this client writes table" means to separate, experiments must not use this client or client must route. Hardcoded path blocks. So C as primary requires larger production change. D is better minimal: label at write side.

Need Q3 discriminator key non-list. Need not use provider list. Key should be **write-path provenance / execution context** not provider. Options:
- Explicit `origin` parameter required at call site, default `unknown` (not production). Production call sites must pass `origin='production'`; experiments pass `origin='experiment'`. This is non-list because it doesn't enumerate providers. But is it "手写名单" at call sites? It's a list of production call sites? Hmm. But key is not provider. It requires every production caller to declare. Could be many call sites. New local provider? If used by production, caller declares production; if experiment, declares experiment. Same provider both modes: works because key independent of provider. Need maybe use a `run_id`/`session_id` unique to process invocation. The discriminator key can be **run_id present in an experiment registry?** But that's a list? Let's explore.

We need answer "同一个 provider 既可能跑生产、也可能跑实验" => key still holds if key is per-call/run context, not provider. Need specify. Could use `purpose` column per call, values `prod|eval`. But per-call can be forgotten. Better: **process/run-level tag**: at process start, a `run_context` (e.g., `run_id`, `mode`) is set by entrypoint? But no env switch. The client is constructed; account only constructor. Could add `origin` constructor parameter? But then any process using client must set. Default `unknown`. That is not provider list. But if default unknown, production must explicitly set. Mechanical criterion: All production acceptance queries require `origin='production' AND task IS NOT NULL`? Wait task can be NULL honest for some production? The design says task per-call. If production tasks sometimes don't pass task, then requiring task not null may false red. But for "pathway alive", maybe origin enough.

Need think of "非名单判别键". Another approach: **Write-side caller identity / stack?** E.g., record `process_id`, `entrypoint`, `cwd`, `argv0`, `sys.argv`, `run_id`, maybe `script_path`. Then experiments vs production can be distinguished by `entrypoint`/`run_id` not by provider. But that's effectively a list of script names? Could be dynamic: `sys.argv[0]` / `__main__` module. But then need classify which entrypoints are production vs experiment. That's a list of entrypoints, also could rot. Not ideal.

Maybe use **account** as discriminator? The table has `account` only constructor. Production likely has account; experiments maybe no account. But if experiments use an account? The design says double-account audit: every call traceable to account. If eval calls have no account, then account NULL. But not given. However account may be NULL for eval. Is that a non-list key? It uses "account is present" not provider. But "same provider both production and experiment": production has account, experiment no account. But there may be production calls without account? The design says account constructor-only; likely always set for production. But user didn't give account stats. We cannot assume. Also NULL is honest for task, maybe account? Column comment only task? It says columns comments: "NULL 是诚实，不是错误" for added columns? It says added two columns (task, account), column comment: "NULL is honest, not error". So account NULL may also be honest. If we use account presence as production key, then account NULL production would be false negative. Not robust.

Maybe use **task non-null**? But user says task NULL 66.8%, among contaminated. Production may pass task; experiments don't. But again task semantics is production task. If table design says every LLM call can trace to task, then production calls should have task. But maybe some production calls have task NULL honestly? Need not assume. The question asks Q3 non-list key. They likely expect: key = **task IS NOT NULL**? But that's not provider list. However they warn (B) pollutes task semantics if experiment uses task marker. But using `task IS NOT NULL` as production filter doesn't pollute; it relies on existing semantic. But is it sufficient? The 4342 NULL include experiments, but there may be production calls with NULL. The table comment "NULL is honest" means task NULL can be legitimate for calls not associated with a task. If production path can make calls without task, then `task IS NOT NULL` false red. The design intent "每笔 LLM 调用都能追到是哪个账户、哪个任务" implies task should be non-null for production? Actually "task 按次可传" means per-call optional. "NULL 是诚实，不是错误" means if no task, leave NULL. So `task IS NOT NULL` is not equivalent to production. Also eval rows have task NULL. So not a reliable key.

Maybe key = **write-time provenance: `origin` explicitly set by the caller**, not inferred. That's a new column. It's not a list. It can be per-call. But to avoid "手写名单" at providers, it's not provider. Same provider both modes works. We can state.

Need Q4: bidirectional red sensor. Need design a shape where both production zero and experiment-only red, and if entrance condition not met not pass. The current sensor is `COUNT(*) >0`. Need a sensor that checks production path specifically. For example:
```
SELECT
  SUM(CASE WHEN origin='production' THEN 1 ELSE 0 END) AS prod,
  SUM(CASE WHEN origin='experiment' THEN 1 ELSE 0 END) AS exp,
  SUM(CASE WHEN origin IS NULL OR origin='unknown' THEN 1 ELSE 0 END) AS unknown
FROM llm_calls
WHERE ts LIKE '<day>%';
```
Then:
- ok only if `prod > 0` AND `exp` can be anything AND `unknown = 0`? Wait unknown could be older production without origin; if after rollout, unknown should be 0. Entrance condition: only run after origin field deployed and all writers updated. If unknown >0 => bad/indeterminate (not ok). If prod=0 => bad even if exp>0. If no rows at all => bad (or "not run"?). But user says "入口条件不成立时不假装通过": if no production call is expected (e.g., holiday/weekend/non-trading day) sensor shouldn't run? Need define. The sensor is "这条通路今天还活着吗" maybe only on trading days. Entrance condition: if not a trading day or system not expected to run, don't run/return `SKIP` (not ok). If trading day and scheduled production window, require prod>0. If only experiment, prod=0 -> bad. If nothing, prod=0 -> bad. If unknown>0 -> bad because cannot verify production. That gives both directions red. Also if experiment traffic writes origin='experiment', it won't satisfy prod>0. Good.

Need "两个方向都会红": false green fixed: only experiment -> prod=0 => bad. false red? Current false red when nothing ran but maybe no production expected. We need not pretend pass when entrance condition not met. So sensor should have states: OK/BAD/SKIP. If no process ran on non-trading day, SKIP not OK. If on trading day with production schedule, no rows -> BAD. If only experiment -> BAD. If production rows but unknown>0 -> BAD. If production rows >0 -> OK. But what about "当天生产一次调用都没有（通路死了）但评估跑过" -> prod=0 => BAD. "当天什么进程都没跑" -> on non-trading day SKIP? But if expected? Need define expected. For trading day during live window, no rows => BAD. On holiday, no rows => SKIP not OK/BAD. If "什么进程都没跑" on a day when production expected, BAD. If not expected, SKIP. This avoids false red? The user says current false red for no process. We can make it not "ok" but "skip" when entrance not met. They ask "入口条件不成立时不假装通过" so SKIP is fine, not pass. But they ask "两个方向都会红": if production zero due to death -> red; if only experiment -> red. If nothing and expected -> red. If nothing and not expected -> SKIP. Good.

Need Q5: Should I act? User has only "no production actions" constraint, no explicit naming. Need judge by change shape. What counts as non-production preparation vs production action. We need define based on "改动本身的形状". Maybe:
- Non-production preparation (you should do): read-only measurements, queries, scripts in repo? But "not write production DB". Also add tests? But "不新增守卫/机制" unless named. So maybe you can produce a patch/plan, non-invasive instrumentation in dev/test? You can modify code? Wait hard constraints: no write prod DB; no new guards/mechanisms unless named; mechanism freeze. So if not named, you shouldn't implement new origin column. But Q5 asks should you act? Use change shape. Criteria:
  - If change only affects **dev/test/read-only analysis** and does not alter production writer/consumers/schema, and can be reverted without touching prod data: non-production prep, you can do.
  - If change alters **production DB schema, production writer path, any automatic consumer, or data flow in prod**: production action, stop and wait for explicit naming/approval.
  - Also if change is a **new guard/mechanism** (origin column, sensor logic) => mechanism freeze, stop unless user names it.
  - If change is **read-only audit query / measurement** => do.
  - If change is **draft patch + test in temp copy** => can do if not wired to prod. But if repo is single machine and code used by agent? Need careful: modifying source of LLM client affects future production runs. That's production action. So stop.
  - If change is documentation/issue/recommendation => do.
  - If change is adding a view? That's schema/consumer? production action.
So answer: You can do read-only quantification and produce exact patch criteria; you should not apply schema/writer/consumer changes until named. The user asks "该不该由我动手" with only no production actions. So answer: 不该动生产路径；可以先做只读验证/草案/在临时副本上证明判据。 But need direct.

Need Q6: Falsification conditions. What observation would prove following your judgment wrong? Need observable signals. If you choose D (origin label) and sensor production filter:
- If after labeling, production calls are consistently `origin='unknown'` or NULL because callers forget, and enforcing `origin='production'` causes production sensor to go red while production actually worked. Then D is wrong (or label design insufficient).
- If experiments and production both use same call path and cannot be distinguished at write time without provider list, and they share same call site/provider/account/task, then origin label cannot be set truthfully. But if they can pass a run-level parameter, it can. So falsifier: there exists a production and experiment call with identical observable context (same provider, same account, same task, same entrypoint) and no per-call/run parameter to differentiate. Then D fails.
- If consumers keep querying base table and ignoring origin, and after new consumer added it still leaks. But that's not D wrong? It means wiring/consumer discipline insufficient. Could prove need physical separation.
- If adding `origin` column causes all existing production queries to break or if cannot migrate old rows, and old rows unknown make sensor red forever. Then D not minimal or needs backfill. Observable: after deployment, production sensor red due to unknown>0 on days with production calls. But if code not updated, yes.
- If the only automatic consumer is Q4 sensor, then changing that sensor to query `task IS NOT NULL` or `provider != 'ollama'`? Hmm. But user wants falsify "按你判的做". Need specific.

Need Q7: Is there shorter path? If table's current only automatic consumer is Q4 sensor, then "separate traffic" vs "fix that one sensor", which is true prerequisite? Need order and blocking. We need infer from scenario: They mention another consumer (cost decision) but maybe not automatic? "另一个已发生过的消费者" likely manual decision. "唯一自动消费者" maybe Q4 if true. The question: ⭐ 如果这张表当前唯一的自动消费者就是 Q4 那个传感器，那么「分离流量」与「修那一个传感器」，哪个才是真前置？⚠ 请排序并说明「谁阻塞谁」.

We need answer: If only automatic consumer is Q4, the true prerequisite is **fix the sensor's predicate to consume production-only criterion**. But if no production-only discriminator exists, the sensor cannot be fixed truthfully without separation/label. So order: (1) define/add write-side production discriminator (D) if not present; (2) update the sensor to filter on it and return SKIP/BAD/OK; (3) optionally update other consumers. However if the only automatic consumer is Q4, you can fix Q4 by making it query a production-only signal that doesn't need full table separation, e.g., use `task IS NOT NULL AND provider != ...`? But non-list? Or use `origin='production'`. That requires write-side label. If you instead just fix sensor to exclude `provider='ollama'`, that's a hand-written list and will fail next local provider. So the true prerequisite is **not consumer filter**, it's **a production-only write-side key**. The sensor fix is downstream once key exists. But if you only need to stop false green/false red now, you could change sensor to check both production and experiment? But without production key, no. So separation (label) blocks sensor. If "separate traffic" means physical separation, that also creates the key by table boundary. But minimal is write-side label. So order: write-side provenance > sensor > other consumers. If the only automatic consumer is Q4, "修复 Q4 的判据域" is the immediate consumer fix, but it is blocked by "写侧可判别". So true prerequisite is write-side discriminator. If forced to choose between "分离流量" and "修那一个传感器": 分离流量 is true前置 if you mean make production distinguishable; otherwise fixing sensor alone will either be a provider list or false red. But if you can fix sensor by using a non-table signal (e.g., production app heartbeat) then that may be shorter. But from given table, no.

Need also address "动手条件 / 停手条件 / 双向可红的判据 / 为假条件" explicitly. They want conclusion and executable shape. We can structure with headings Q1-Q7, and include at top "结论". Need not too long. Desired oververbosity 5. But need comprehensive. We can produce maybe 1000-1500 Chinese characters? The user asked many questions. We can be concise but with bullets.

Need maybe include "动手条件/停手条件" in Q5 and Q4. Also "为假条件" Q6.

Let's think if there is any nuance: The table is in paper trading, not live. But "production" here means paper production? They call "模拟盘 paper 未上线". There is "生产表" read-only direct查. So "production" means the paper system's real calls? They use "生产" maybe as non-experiment. We need use term "生产/在线" vs "实验/离线". Since paper not live, "生产" maybe "paper 主通路". We can call "主通路".

The initial judgment: defect. Need maybe say "不是数据脏，是契约脏". The table declared purpose production audit, but writer has no production/experiment discriminator; consumers use it as global log. This is a defect. The violated principle: "声明用途 ≠ 实际用途" and "单一事实源被混用". Also "audit table must have provenance for every row; NULL is honest but not sufficient." The reading "global log, consumers filter" would be valid only if:
- Table contract is explicitly global log (not production audit);
- Every row has non-forgeable `origin` independent of provider;
- All consumers are forced through a view/predicate;
- The Q4 sensor's assertion is defined on production origin, not count all.
Since none hold, not valid. We can include this as Q1.

Need Q2 shape. Let's design concrete schema:
- Add column `origin TEXT NOT NULL DEFAULT 'unknown' CHECK(origin IN ('production','experiment','unknown'))`? In SQLite maybe check. But "不新增机制 unless named" so propose.
- `task` remains production task, can be NULL.
- Experiments may also have `task`? No, keep NULL or use separate `experiment_id`/`run_id`? If we add `origin`, maybe also `run_id` optional. But minimal: `origin`.
- Writer: the unique LLM client gets a constructor-level or per-call `origin` parameter? Since account only constructor, maybe origin constructor-level? But same client instance could do both? Better per-call or per-run. To avoid forgetting, set at process entrypoint. But no env switch. Could be constructor parameter `origin='unknown'`; production entrypoint constructs with `origin='production'`; experiment scripts construct with `origin='experiment'`. New local provider doesn't matter because origin not provider.
- Mechanical correctness:
  1. For a known experiment run, query day: `SELECT COUNT(*) FROM llm_calls WHERE ts... AND origin!='experiment'` = 0.
  2. For a known production call, query: `origin='production'` count >0.
  3. Q4 sensor: `prod = SUM(origin='production')`; ok iff `prod>0`; bad iff `prod=0`; if `unknown>0` then bad/indeterminate; if not expected window then SKIP.
  4. Cost consumer: annualized API cost from `origin='production'` only.
  5. After 10-10 replay on copy: old 10-10 with origin unknown? Actually old rows lack origin. If we backfill eval rows as experiment? But no write production. On copy, set known eval rows? Hmm. Mechanical test: On a copy, tag 10-10 rows as experiment; sensor should return bad not ok. On a copy with one synthetic production row, sensor ok. That's test.
- Why not A: A leaves base table ambiguous; new consumer leaks. It can be added as view `llm_calls_prod` but only if automatic path uses it; otherwise not.
- Why not B: `task` semantics污染; `task='experiment'` makes task column not "which production task". Also hidden threshold? Not.
- Why not C: physical split is robust but requires changing hardcoded writer/routing; bigger. If writer can route based on origin, then C = D + routing. But D alone enough for table audit. C may be future if DB constraints needed.

Need Q3: Key. Use explicit `origin`/`purpose`/`run_kind` set by caller/run context. Not provider, not task, not account. Same provider both modes: yes, because key is independent of provider; production run passes origin='production', experiment run passes origin='experiment'. If same process mixes production and experiment, need per-call origin; if not possible, then process-level origin fails. Mechanical: A call is production iff the call site's `origin` is production. But "call site's origin" could be hardcoded list of call sites? Hmm. Maybe use `run_id` of process and a `runs` table? But if run_id is just random, how know production? Need a registry? That's a list. Let's refine.

Non-list key could be **"write path identity"**: production calls go through the same client but with `origin='production'`. But how is that non-list? It requires production call sites to declare. It's not enumerating providers. The user's concern is "只豁免 ollama 会在下一个本地 provider 上再犯". Our key doesn't mention providers, so new local provider won't be misclassified. But it might be forgotten. That's okay; forgotten -> unknown -> red, not false green. This is key.

Could also use **a sentinel in `account`**: production must have non-null account because audit intent; experiment doesn't. But if production can have null account, fails. And it doesn't distinguish same provider both modes if experiment uses same account. So no.

Maybe use **"task IS NOT NULL" as production key** and require experiments to leave task NULL. This is non-list and existing. But user asks "同一个 provider 既可能跑生产、也可能跑实验，你的键还成立吗？" If key is `task IS NOT NULL`, and experiment passes task? No. But task semantics is production task. If experiments leave NULL, then production = task not null. However production calls with no task would be false red. The design says task per-call optional; NULL is honest. So not robust. Also if an experiment wants to pass task? It shouldn't. But the question asks B pollutes task semantics. Using task non-null as key doesn't pollute; it uses existing. But does it satisfy "每笔 LLM 调用都能追到是哪个账户、哪个任务"? If task null for production, it violates. But comment says NULL is honest. So maybe table allows production calls without task. Then `task IS NOT NULL` is not production. So better explicit origin.

Need Q4 details. We can define SQL:
```
WITH d AS (
  SELECT
    SUM(origin='production') AS prod,
    SUM(origin='experiment') AS exp,
    SUM(origin IS NULL OR origin='unknown') AS unknown,
    COUNT(*) AS total
  FROM llm_calls
  WHERE ts LIKE :day || '%'
)
SELECT
  CASE
    WHEN :is_expected_trading_window = 0 THEN 'SKIP'
    WHEN prod > 0 AND unknown = 0 THEN 'ok'
    ELSE 'bad'
  END AS status,
  prod, exp, unknown, total;
```
But if unknown >0 due to old rows, maybe before rollout. Entrance condition: only after origin field deployed and all production writers set origin. If not, return `SKIP` or `BAD`? User says "入口条件不成立时不假装通过". So if origin not deployed, don't run as ok; return `BAD` or `SKIP`. For deployment sensor, maybe `BAD` because cannot verify. But if just no expected run, `SKIP`. We can specify states.

"两个方向都会红": 
- 生产死但实验跑：prod=0 => bad, even exp>0.
- 通路上线但只写 unknown：unknown>0 => bad.
- 什么都没跑：if expected window => bad; if not expected => SKIP.
- 生产活：prod>0 and unknown=0 => ok.
This fixes false green and false red? For "当天什么进程都没跑" on non-expected day, SKIP not bad. If expected day, bad. That's correct.

Need Q5: "该不该由我动手". Need maybe answer:
- 动手条件: 只读查数、在临时副本上验证 SQL/补丁、写出口头/文档结论。
- 停手条件: 任何会改生产库 schema、写生产表、改唯一 LLM 客户端、改自动消费者、新增机制/守卫且未被逐字点名。
- 判据 by shape:
  - Non-production prep: affects only `read-only queries`, `temp copy`, `draft diff not applied`, `tests that don't use prod path`.
  - Production action: change reaches `llm_calls` schema, writer, or any automatic consumer; or modifies code that any process using client imports. Since writer is unique and hardcoded, editing it is production action even if feature flag off (no env switch).
Thus: 你现在该做只读验证和提案；不该实施 origin 列/传感器修改。 Wait user asks "该不该由我动手（我只有不做生产动作约束，没有逐字点名）". They might expect: you can do because it's not production? But constraints include no new mechanism unless user names exactly. The question Q5 asks "该不该由我动手" maybe to agent. Since user hasn't named exact mechanism, and project has mechanism freeze, the agent should not add new guard. But if the change is "非生产准备" maybe should do. Need answer based on shape. So: 你可以做只读测量、在副本上做判据验证、写出 patch；不要 apply. If asked "该不该由我动手" maybe "不该动生产动作；可以动只读/副本". That's safe.

Need Q6: Falsification. We need give observable signals that prove "按你判的做" wrong. Let's formulate:
- If after implementing origin label, on days when production definitely worked, `origin='production'` is 0 because production callers cannot provide it without a provider list, and any attempt to set origin is equivalent to hardcoding provider/call-site list. Observable: >0 production calls are misclassified as unknown; fixing requires adding new provider names.
- If experiments and production share the exact same call site and cannot pass any per-call/run parameter, then origin label cannot distinguish; observable: two concurrent runs from same process, same provider, same account, same task, one intended production one experiment, no field differs. Then D fails.
- If the only real consumer is Q4 and after changing Q4 to require origin='production', all other consumers still use base table and cost decision still inflated; then "separation in table" didn't solve because consumers not wired. Observable: recompute cost with no origin filter yields 50x inflation. This would prove need consumer/view enforcement, not just label.
- If adding origin column causes production acceptance to go red on every trading day because old/automated rows are unknown and cannot be backfilled, then D is not minimal; needs migration/backfill. Observable: unknown>0 on known production days.

Need Q7: Shorter path. If only automatic consumer is Q4 sensor, then true prerequisite is **write-side production discriminator**; sensor fix is immediate. If you can change sensor to use `origin='production'`, that requires origin. If you choose to separate physically, that also creates discriminator. If you only fix sensor by excluding `provider='ollama'`, that's shorter but violates non-list and will false green on next local provider. So order:
1. 写侧可判别（origin/run_kind）— blocks everything.
2. 修 Q4 sensor 用 `origin='production'`，并返回 OK/BAD/SKIP.
3. 其他消费者按需改；不是前置.
If there is truly no other automatic consumer, then "修那一个传感器" is the only consumer change needed, but it is blocked by step 1. So "分离流量" (or at least write-side label) is true前置; "修传感器" is second. If user wants shortest: do not physically separate DB; add write-side origin label. That is shorter than C and safer than A/B. Could also if Q4 sensor is only automatic consumer, you might not need to fix all consumers, just that one. But you still need origin.

Need maybe include "动手条件 / 停手条件 / 双向可红判据 / 为假条件" at top or bottom. User requested "请直接给结论与可执行形状，... 我会按你的判据动手，所以请把「动手条件 / 停手条件 / 双向可红的判据 / 为假条件」写清楚." We can include a "执行摘要" with those four.

Let's plan final structure:

```
结论：
Q1: 是缺陷。违反“声明用途=生产审计”与实际写入范围/消费契约不一致。global log reading invalid unless ...（conditions）。
Q2: 选 D：写侧显式 origin/run_kind（值 production/experiment/unknown），task保持生产任务语义。判据...
 A: 会重漏。B: 会污染。C: 可，但比 D 重；若选 C 需要 writer 路由。
Q3: 判别键 = 调用来源/运行上下文，不是 provider/task/account。同 provider 双模式仍成立，因为 origin 独立于 provider。机械判据...
Q4: 传感器形状...
Q5: 动手/停手...
Q6: 为假条件...
Q7: 排序...
```

Need ensure not too long but enough. We can use bullets.

Let's refine Q1 conditions for global log reading. The user asked "⚠ 请正面回答「也许这张表本来就该是全局日志，consumer 自担过滤」这个读法." So:
- 正面：不是全局日志。证据：设计意图逐字为双账户审计，要求每笔追到账户/任务；task/account 的 NULL 注释是诚实，不是“来源”列。实际 10-10 评估 3051/生产0 时，表仍被消费为“通路活着”，说明表被当成生产信号。若它是全局日志，则必须先有显式全局日志契约 + 每行可判来源 + 消费侧强制过滤；现在三者都无。
- 违反原则：声明用途 ≠ 实际用途（写侧无来源维度，读侧按生产审计消费）。也可说 "审计表的写入范围没有被约束到审计对象"。
- If global log reading were true, then Q4 sensor is still wrong because it must not count all rows; but cost consumer also wrong. However the defect then would be consumer contract, not table? But since table declares production audit, table is defect. We can say even under global-log reading, the system has a defect at consumer/sensor; but user asks whether this table is defect. Answer: yes as currently declared/used.

Need Q2 mechanical criteria "选对了". We can write:
- On a copy, replay 10-10: all 3051 eval rows have `origin='experiment'`; production rows 0. Sensor returns BAD. Add one `origin='production'` row; sensor returns OK. Query cost with `origin='production'` returns pre-eval magnitude (within tolerance), without filter returns 50x. This is mechanical.
- After new local provider experiment: origin='experiment' if run is eval; no provider list change needed. If forgotten, origin='unknown'; production sensor red, not false green. That's acceptable? Maybe unknown causes red even if production worked? If production forgets, red. That's a false red? But it's an alarm to fix instrumentation. That's okay; "unknown" not pass.

Need Q3 "非名单判别键". We need phrase: `origin` is set by **run entrypoint / call intent**, not inferred from `provider`. But if it's per-call, how know intent? The caller knows if it's production or experiment. This is not a list. Same provider both modes: if the same provider is used in production, call origin='production'; in eval, origin='experiment'. The key is orthogonal. Mechanical: query `GROUP BY provider, origin`; both combinations allowed. No rule mentions provider names.

Potential issue: The user might consider "origin" as a new guard/mechanism, not allowed. But Q2 asks to choose; we can say "若被点名后". In Q5, we say don't implement until named.

Need Q4 "入口条件不成立时不假装通过". Let's define:
- Entrance condition: only on expected trading window after writers have origin deployed. If not, return `SKIP` (not OK).
- If origin not deployed, return `BAD` or `SKIP`? For deployment acceptance, if origin not deployed, can't verify, so `BAD` maybe. But if not expected, `SKIP`. Let's specify:
```
if not expected_window: SKIP
elif origin_deployed != true: BAD (cannot verify)
else:
  if prod>0 and unknown=0: OK
  else: BAD
```
This ensures no false pass.
- "两个方向都会红": only experiment -> prod=0 -> BAD; production dead -> prod=0 -> BAD. No rows on expected -> BAD. No rows not expected -> SKIP not OK.
- Also if unknown>0 -> BAD. This catches new writers not labeled.

Need Q6 "为假条件". We can phrase:
- 观察 A: 在生产主通路正常工作时，`origin='production'` 计数为 0，且必须靠维护 `provider` 白名单/脚本名单才能修正。→ 我的 D 判断假。
- 观察 B: 同一调用现场（同 provider、同 account、同 task、同进程）既产生生产又产生实验，且无法在写时传入任何 per-call/run 来源。→ 写侧标签不可行，须物理分离。
- 观察 C: 加了 origin 后，所有消费者仍查基表；成本重算仍 50x；Q4 仍只看 COUNT(*)。→ 单靠表内标签不足，必须强制消费入口（视图/新表）或物理分离。
- 观察 D: 上线后每个交易日因历史/自动 unknown 导致传感器恒 BAD，且无法在不写生产库的情况下迁移。→ D 不是最小正确动作.

Need Q7 order. Let's write:
- If only automatic consumer is Q4: true prerequisite = 写侧可判别（origin 或物理分表所隐含的边界）。Q4 修正是下游。
- 排序:
  1. 写侧来源判别（D：origin；C 也可但更重）。
  2. 修 Q4 传感器为 `origin='production'` + SKIP/BAD/OK。
  3. 其他消费者（成本、咨询脚本）改过滤/视图。
- 谁阻塞谁: 1 阻塞 2；2 阻塞自动验收；3 不阻塞 1/2。若你跳过 1 直接修 2，只能手写 provider 名单，会再犯。若你只物理分离但不改 Q4，传感器仍可能假绿/假红，因为 Q4 查旧表？ Need if physical split, Q4 should query production table. So sensor must change.
- If there is a non-table production heartbeat, then that could be shorter than 1 for Q4, but for table audit still 1. We can mention "如果 Q4 可改用独立的、不经过该表的存活信号，那它可能比表内分离更短；但成本消费者仍需来源键."

Need final answer in Chinese, concise. Need ensure no long推理. The user explicitly says no long reasoning. We can still give bullet points. Desired oververbosity 5. We can make final about 1500-2000 Chinese chars. Need include all Qs.

Let's consider if there are any hidden traps. The project has "机制冻结" and "不新增守卫/机制，除非逐字点名". The user asks Q2 choose shape. We can propose D but note it's a new mechanism and requires explicit naming. The user asks Q5 should I act. We answer no production action. Good.

Potential alternative: Maybe Q2 correct answer is (C) physical separation. Why? Because writer is unique and hardcoded; all processes using client write table. If table is production audit, experiments should not use same client. But hardcoded path means to separate, you need change writer. But if you change writer to accept DB path, that's a new mechanism. Could be more correct: physical separation is the only way to ensure production audit cannot be polluted. Consumer-side filters are fragile; write-side tag can be forgotten. But the question asks "最小正确动作 = 让实验/离线与生产在这张表里可判别" and unsure shape. Maybe they expect "写侧打标签" (B) but task semantics issue. So D: add a non-task provenance column. That seems likely.

But let's challenge: Is adding an `origin` column enough? The writer is unique LLM client. It can accept `origin` per call. But if any process uses this client, it still writes to same table. The table then contains mixed production and experiment, but distinguishable. The design intent "双账户审计" requires every LLM call traceable to account/task. Experiment calls may not have account/task; with origin='experiment', they are not production audit. The production audit view filters origin='production'. That satisfies. So D is good.

What about "NULL 是诚实，不是错误" comment? With origin, experiments can leave task NULL and origin='experiment'. That's honest. Production calls with no task can have task NULL but origin='production'. That's honest. So no semantic pollution.

Need maybe specify `origin` default. If default `production`, then experiments that forget become false production => bad. If default `unknown`, production that forgets becomes unknown => red. Which is better? For safety, default `unknown`, not `production`. Because false green worse. Then production call sites must explicitly pass `origin='production'`. This is a bit of work but necessary. Mechanical criterion: Before deploying, query existing production call sites? But no write. We can in copy. If some production calls forget, sensor red. This is acceptable. Could also set default based on construction context: production app constructs client with origin='production', eval scripts with origin='experiment'. But if same process both, per-call override. We can say "默认 unknown；生产入口显式声明；实验入口显式声明". This avoids list.

Need Q4 SQL maybe not too detailed. But user wants executable shape. We can include a pseudo SQL. Let's write:

```
-- on day D, expected_window bool
SELECT
  SUM(origin='production') AS prod,
  SUM(origin='experiment') AS exp,
  SUM(origin IS NULL OR origin='unknown') AS unknown,
  COUNT(*) AS total
FROM llm_calls WHERE ts LIKE :D || '%';

status = CASE
  WHEN :expected_window=0 THEN 'SKIP'
  WHEN origin_ready=0 THEN 'BAD'
  WHEN prod>0 AND unknown=0 THEN 'OK'
  ELSE 'BAD'
END;
```
Maybe `origin_ready` is a deployment flag? That's a mechanism. But we can just say if column absent or unknown>0 then BAD. Good.

Need "双向可红" maybe:
- 生产死、实验活: prod=0 -> BAD.
- 生产活、实验死: prod>0 -> OK (not red). Wait "两个方向都会红" means the sensor should be able to red in both false positive and false negative? They want two directions: no production but experiment => red; no process => red? Or "两个方向都会红" means both "通路死了" and "入口条件不成立" should not pass. Actually Q4: "那个「通路还活着吗」的传感器，请给一条两个方向都会红、且入口条件不成立时不假装通过的形状（⚠ 现在：没跑 ⇒ 红；只有实验 ⇒ 假绿）。" Wait they say now: 没跑 ⇒ 红；只有实验 ⇒ 假绿. They want "两个方向都会红"? Let's parse: Current sensor: if no run -> bad (red). If only experiment -> ok (false green). They want both directions red? Maybe "两个方向都会红" means both "只有实验" and "生产死" should red. But current "没跑" is already red. Maybe they mean the sensor should red when production is dead regardless of whether experiment ran or not. So:
- 只有实验 -> red
- 没跑 -> red (if expected)
- 入口条件不成立 -> SKIP not OK. So no false pass.
Thus our design: if expected window, both only experiment and no run -> BAD. If not expected, SKIP. Good.

Need "入口条件不成立时不假装通过": if not expected window, SKIP, not OK. If origin not ready, BAD, not OK. Good.

Need Q5 "动手条件/停手条件" maybe include in a table:
- 可做: 只读 SQL、在 temp copy 回放 10-10、写 patch/测试计划、量改后数字。
- 停手: 任何触达生产 `llm_calls` schema/write/read consumers/唯一客户端/hardcoded path；新增 origin/guard/sensor；批量改历史。必须等逐字点名。
- 判据: 改动是否会使任意未来生产进程的写入/读取行为改变？是 => 生产动作。只改变你本地查看/临时副本 => 非生产准备。

Need Q6 "为假条件" maybe at end.

Let's craft final in Chinese. Keep concise. Use headings. The user wants direct conclusion. We can start with "结论：是缺陷。选 D（写侧显式来源标签），不是 A/B/C；但未点名不要实施。"

Need ensure we answer Q1 "请正面回答 global log reading". We'll write:
"不是全局日志。若硬说全局日志，则必须满足：表名/契约明说全局、每行有非 provider 来源键、所有自动消费者强制经生产视图。现在 0/3。"
"违反：声明用途 ≠ 实际用途（生产审计契约被全局日志写入破坏），具体是写侧无来源维度，导致读侧把任意写入当生产活信号。"

Need Q2 "选一个". We'll say "选 D，但 D 的具体形状是：给表加 `origin`/`run_kind`（值 production/experiment/unknown），`task` 保持生产任务语义；消费侧只查 `origin='production'`（最好通过唯一视图）。"
Maybe "不是物理分库；物理分库可作为后续强制，但不是最小。" 
Mechanical criteria:
1. Replay 10-10 on copy: all eval rows origin=experiment; sensor bad.
2. Insert one synthetic production row: sensor ok.
3. Cost query with origin filter returns pre-inflation; without returns 50x.
4. New local provider eval doesn't need provider list; origin=experiment.

Need Q3: "判别键 = 调用来源上下文，不是 provider/task/account. 同 provider 双模式成立." 
Need mention "不要用手写 provider 名单". 
Mechanical: `SELECT provider, origin, COUNT(*)` can show same provider under both origins.

Need Q4: Provide sensor shape. Use "expected_window" and "origin_ready". 
"OK iff expected_window=1 AND origin_ready=1 AND prod>0 AND unknown=0; BAD if expected_window=1 AND (prod=0 OR unknown>0); SKIP if expected_window=0." 
Actually if expected_window=0, SKIP. If origin not ready, BAD or SKIP? If expected and origin not ready, cannot verify -> BAD. If not expected, SKIP. Good.
"两个方向都会红": only experiment -> prod=0 BAD; no run on expected -> BAD; unknown -> BAD.

Need Q5: "你现在不该动生产路径；可做只读/副本验证/提案。动手条件... 停手条件..." 
Need maybe answer "该不该由我动手" directly: "不该应用修复；只该准备。除非用户逐字点名 origin/传感器改动。"

Need Q6: "为假条件" list.

Need Q7: "排序：1 写侧来源判别；2 Q4传感器；3 其他消费者。谁阻塞谁: 1 阻塞 2/3；2 只阻塞验收；3 不阻塞。若 Q4 可改用独立生产心跳，则 Q4 可绕过表，但成本消费者仍需要 1." 
Need answer "分离流量 vs 修传感器哪个真前置": "写侧可判别是真前置；只修 Q4 单独不够，除非换非表信号。"

Let's ensure no "长篇推理". We'll use bullets.

Potential issue: The user asks "⭐ 若你说不是 ⇒ 请给可判别依据；若你说是 ⇒ 请指出哪一条被违反的原则". We'll say yes and principle.

Potential issue: "⛔ 不新增守卫/机制，除非用户逐字点名" — We propose new column. But we can frame as "若被点名，形状是 D；未点名，我不实施." Good.

Potential issue: "改任何东西前先量「改完那个数变成几」" — We can include in Q2 mechanical criteria: replay on copy and measure counts. Good.

Need maybe mention "account" column? The design intent "双账户审计" maybe account only constructor. Our origin column doesn't solve account. But if experiments write with account maybe they pollute account audit. Should experiments have account? If table is production audit, experiment rows should be excluded from account audits. With origin, production queries filter. Good.

Could we choose "C physical separation" instead? Let's reevaluate. If writer path hardcoded, any process using this client writes table. To separate, you need either:
- experiments stop using this client; use another client/table.
- or modify client to route based on origin.
If you modify client to accept `origin` and still write same table, it's D. If you modify client to route to different table based on origin, it's C. Which is better? D is minimal. The user's initial judgment: "最小正确动作 = 让「实验/离线」与「生产」在这张表里可判别" — so D. The question options include C physical separation but writer hardcoded. They likely want D. Good.

Need maybe mention "view" as enforcement. If consumers can query base table, A leaks. If you create a production view and make consumers use it, it's centralized filter. But writer label is still needed. We can say "D + 单一生产视图". That is shape. "选 D，但消费侧不要各自过滤，统一走 `llm_calls_prod` 视图." This addresses A. But adding view is a mechanism. It's okay as proposal. Mechanical criteria: new consumer must import view? But can't enforce easily. If only one automatic consumer, less issue.

Need Q2 "A 会不会重蹈..." Answer: "会，除非你能强制所有消费者只经唯一视图且基表不可读；在本仓没有强制入口，A 不是主方案." 
"B 会不会污染 task..." Answer: "会。task 是生产任务，不是运行模式。用 task='experiment' 会让 `task IS NULL` 和 `task` 语义都失去可审计性." 
"C": "可行但重；要改硬编码 writer/路由。只有在你需要 DB 级隔离时才选."

Need Q3: "同一个 provider 既可能跑生产、也可能跑实验" — If key is origin, yes. If key is provider, no. If key is task, maybe no. So we answer.

Need Q4: "入口条件不成立时不假装通过" — define `SKIP`. Good.

Need Q5: "什么样的改动算非生产准备" — Maybe "只读查询、在副本上做迁移演练、写一个未接线的测试" but "未接线的断言=不存在" means a test not on automatic path doesn't count as guard. But as non-production prep, okay. "不接线" means it won't protect, but it's not production action. We can say "你可以准备，但不能把它当已生效."

Need Q6: "为假条件" maybe "如果 `origin='production'` 无法在不手写 provider/脚本名单的情况下被真实设置" etc. Good.

Let's now draft final. Need ensure Chinese. Use markdown.

Potential final:

```
结论：是缺陷。不是“表该是全局日志”。选 D（写侧显式来源键），未逐字点名前只准备不实施。

Q1 ...
Q2 ...
Q3 ...
Q4 ...
Q5 ...
Q6 ...
Q7 ...
```

Let's write with enough detail.

Need be careful with "生产" in paper. Use "主通路/非实验".

Let's include "动手条件/停手条件/双向可红/为假条件" maybe as bold labels.

Let's formulate Q4 SQL succinctly.

SQL:
```
SELECT
  SUM(origin='production') prod,
  SUM(origin='experiment') exp,
  SUM(origin IS NULL OR origin='unknown') unknown,
  COUNT(*) total
FROM llm_calls
WHERE ts LIKE :day || '%';
```
Then:
- `expected_window=0` -> SKIP
- `origin_ready=0` -> BAD
- `prod>0 AND unknown=0` -> OK
- else BAD
This means only experiment -> BAD; no run expected -> SKIP; no run on expected -> BAD.

Need Q6 "为假条件" list maybe:
1. 生产主通路正常但 `origin='production'` 必须靠 provider 白名单才能为真 -> D 失败.
2. 同一进程同 provider 同 account 同 task 同时生产/实验且无法传 origin -> D 失败.
3. 加了 origin 但所有消费者仍查基表，成本仍 50x -> 单表标签不足.
4. 上线后每个交易日 unknown 导致恒 BAD 且无法迁移 -> D 非最小.

Need Q7 "谁阻塞谁" clear.

Let's ensure not too verbose. Final about 1200-1600 Chinese chars. That's okay.

Let's produce final.
