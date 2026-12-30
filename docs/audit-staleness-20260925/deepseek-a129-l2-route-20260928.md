# DeepSeek 咨询（2026-09-28 晚）：`A129` —— L2 格式层下沉【去哪】＋【与规则层校验的先后】

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 用户 2026-09-28 授权：「**有什么问题、设计等问题，问 deep seek**」。
> ⚠ 本条的性质：`A129` 是**决策页上挂了 6 天、账本里没有条目**的那个「活的待办」
> （⭐ 即：**决策页不会每轮被读，账本才会**）⇒ 本次一并把它接进帐本可查的记录里。
> ⚠ 本轮**只登记方案与判据，⛔ 未动任何代码**（下沉 = 输出质量变更，需用户点头）。

## 我的提问（全文）

> 请只回结论与要点，不要长篇推理。
> 
> 【背景：一个单人 A 股量化系统】
> 1. 本机已部署一个本地小模型：qwen2.5-3b-instruct（3.4B，q4_k_m 量化，2.1GB），服务在跑。
> 2. 它已被评过（32 题三元组）：本地 72% vs 云端 deepseek-flash 97%（且题目里有 3 条已归因为出题/prompt 问题）。
>    分能力：format 5/6 通过、tool_call 7/10 通过、classify 5/8、extract 6/8。
> 3. 一份设计文档里写着唯一「活的待办」：【L2 的格式层下沉】的路由代码还没写
>    —— 即：把「格式/JSON/工具路由/摘要/草稿抽取」这类**格式层**调用，从云端 deepseek 改走本地小模型；
>    语义层（因子语义、未来函数识别、批评、参数决策、最终接受/拒绝）继续留在云端。这一步还没做。
> 4. 两个候选目标：(A) 下沉到本地 3B（72% 准确率，零 API 费用）；
>    (B) 下沉到云端 qwen-turbo（系统里已有 6 个调用点走这档，仍要付费）。
>    这两条被认定为「同一个决定的两个选项」。
> 5. 另有外部先前给的判据（逐字）：「qwen 可接受 = 格式/JSON/工具路由/摘要/草稿抽取；
>    不可接受 = 因子语义/未来函数识别/批评/参数决策/最终接受拒绝」。
> 6. ⚠ 用户最新的方向是：**先把「规则层的降级/校验/重试」做出来**
>    —— 理由是那一层「零训练成本、不需要 GPU、可立即做」，而且它是「反馈可验证」那条路的前提
>    （没有规则验证器就没有反馈，也就没有标签，也就没有可训练的东西）。
>    ⚠ 用户同时把「训练议题」暂时裁掉了。
> 7. 系统现状：因子挖掘是唯一活着的 alpha 杠杆，但首跑 3 个因子 t = -0.16 / -0.44 / +0.96（阈值 2），
>    假设库 17 行 100% 被拒；最近一次评估器对照显示评估器本身没坏（正控一度 |t|>=2 且复现历史记录）。
> 
> 【请判三件】
> (1) 这个「格式层下沉」现在该做吗？还是应当排在第 6 条（规则层校验/重试）之后？给一个可执行的排序判据，
>     ⛔ 不要只说「都重要」。
> (2) 如果做，选 (A) 本地 3B 还是 (B) 云端 qwen-turbo？请给判据（尤其：72% 与 97% 的差距落在哪些维度
>     才是可接受的？「格式层」本身有多大概率被 72% 拖累，而它的失败是否可被规则层兜住？）
> (3) 下沉带来的【输出质量变更】应当用什么**可复跑的量**去守住（⛔ 不是「跑完看看」）？
>     并指出这个决定里【最容易被忽略的隐藏代价】。

### 结论（`content`）

(1) **格式层下沉现在不该做，排在规则层校验/重试之后。**
- 可执行排序判据：  
  **P0**：是否解除当前唯一 alpha 杠杆阻塞 / 产生可复跑反馈？是→先做。  
  **P1**：是否确定性、零训练、可立即验证？是→先做。  
  **P2**：是否只是降本/降延迟？是→后做。  
- 规则层满足 P0+P1；格式下沉只满足 P2。  
- 执行序：**规则验证器/重试/回退 → 埋点+黄金集 → 格式层影子/灰度 → 再谈下沉/训练**。  
- Gate：无 validator、无 shadow diff、无 cloud fallback，不切流。

(2) **若做，现阶段主选 B（qwen-turbo）；A 只做纯格式子集影子/降级，且必须规则兜底。工具路由不选 A。**
- 可接受差距：JSON 语法、schema、字段缺失、非法工具名/参数类型。这些可被规则层检出、重试、回退。  
- 不可接受差距：合法 JSON 但工具选错、分类错、抽取语义错、摘要事实错。规则层兜不住。  
- 本地数据：format 5/6≈83%，tool_call 7/10=70%。纯格式约 17% 需兜；工具路由约 30% 风险，不应下沉。  
- 若规则层成熟，且 A 在冻结金集上达到：tool exact≥98%、schema after retry≥99.5%、语义错<0.5%，再把 A 升为主。  
- 强制：A 上线必须有 **1 次重试 + 云端 fallback + 自动回滚**。

(3) 守输出质量的可复跑量：
- 冻结黄金集 + 同输入 shadow + 5–10% canary + 自动回滚。  
- 指标：JSON parse 率、schema pass 率、tool exact、arg F1、字段 recall、语义 F1、非法/幻觉率、重试次数、fallback 率、P95 延迟、每千次成本、下游规则层异常率。  
- 门槛例：schema after ≤1 retry ≥99.5%；tool exact ≥98% 或较云端低≤0.5pp；语义错<0.5%；fallback≤5%；任一窗口不达标自动回退。  
- 最易忽略隐藏代价：**本地输出“合法但语义错”会静默污染反馈、标签、缓存和后续评估/训练**；省下的 API 费可能小于清洗污染与双路径维护成本。

### 推理链（`reasoning_content`）

We need answer in Chinese, concise conclusions/key points only. Need judge three. Need obey no long reasoning. Need include executable sorting criterion, don't just both important. Need maybe define priority. Need consider context.

We need formulate: (1) format layer downshift now? Should be after rule-layer validation/retry. Because rule layer prerequisite creates feedback, verifiable. Format downshift is optimization of cost/latency, not alpha. Current alpha bottleneck: factor mining failing, no labels. If no rule validator, downshift failures undetectable/unrecoverable, and no feedback loop. Sorting criterion: prioritize by "是否解除当前唯一活 alpha 杠杆的阻塞 / 是否产生可复跑反馈标签". Rule layer yes; format downshift no. So sequence: rule layer first (min viable validator, schema/JSON/tool retry/fallback), then format downshift. Exception: if cloud cost/latency blocks running rule-layer feedback loops? But likely not. Also if format downshift is needed to reduce cost of high-volume calls in rule layer? But still rule layer can use deterministic parsers local no model. So after.

(2) If do, A vs B? Need criteria. The 72 vs 97 gap: dimension-specific. For format layer acceptable only if failures are syntactic/schema/tool-arg, deterministic, recoverable, detectable by validators, non-semantic. 72% on 32 tasks with 5/6 format, 7/10 tool_call, 5/8 classify, 6/8 extract. For format layer, relevant: format 83%, tool_call 70%. That's high risk: tool route 30% fail. But if rules validate/retry/fallback to cloud, can be acceptable. Classify/extract may be semantic-ish; if used for draft extraction/classification maybe not pure format. Need choose? Given user's latest direction: after rule layer, if volume/cost justifies, A local 3B for pure format/JSON/schema repair/draft extraction with deterministic validation + fallback to B/cloud. But if no robust rule layer, B. If rule layer exists, A can be piloted shadow/canary. Candidate B qwen-turbo has higher likely reliability but still paid. Need decide maybe: (A) for pure format calls only with rule layer and fallback; (B) for tool routing / ambiguous extraction / tool_call until local pass rate on that subset > threshold. But question asks if do choose A or B. We can say: don't globally choose; route by subtask. For "格式/JSON/摘要/草稿抽取" pure, choose A after validator; for "工具路由" choose B now unless validator + fallback and local tool_call accuracy after prompt/constrained decoding reaches threshold. The external prior says qwen can acceptable for tool route but 72 local? Need.

Need give criterion especially 72 vs 97 gap落在哪些维度可接受. "格式层本身有多大概率被 72% 拖累，而失败是否可被规则层兜住?" We can quantify roughly:
- 本地 format 5/6=83.3%, tool_call 7/10=70%, classify 5/8=62.5%, extract 6/8=75%. Overall 72. If format-layer tasks are exactly those, local mixed pass maybe 70-83%. If tool routing included, 30% fail. If pure JSON/schema/format repair, maybe ~83%, insufficient alone; with retry 2-3 times? If independent, 0.833^? But not independent. With validator+repair+fallback, residual error can be near 0 for syntactic, but routing semantic errors may slip if validator only checks schema not correct tool. Need mention.
- Rule layer can catch: invalid JSON, schema mismatch, missing required fields, hallucinated tool name, invalid args, timeout, empty. Cannot catch: valid JSON but wrong tool/field meaning, semantically wrong extraction/summary. So if local fail mode is syntactically invalid,兜住; if wrong content in valid format, not兜住.
- 72 vs 97: gap most dangerous in classify/extract/tool_call semantics. Acceptable if the gap is concentrated in surface format? Actually local format 83 vs cloud maybe high; still 17% format fail but rules can兜. Unacceptable if gap in classify/tool routing semantics or extract meaning. For pure JSON repair, acceptable with fallback. For tool routing, local 70% means 30% wrong; if validator checks only JSON schema, wrong tool is valid, not caught. Need tool registry + allowlist + exact schema + maybe dry-run/typed args, and fallback when confidence/ambiguity. But correct route semantics may not be caught by rule layer unless there is deterministic expected tool mapping or canary.

Maybe choose B for tool routing? The prompt: "格式/JSON/工具路由/摘要/草稿抽取" format layer. qwen-turbo candidate. External prior: qwen acceptable for these. But local qwen 3B 72. If question: if do, A or B? Need answer with criterion. Could say: Default now: don't choose A as primary. If forced to下沉 now, choose B for tool routing, A only for non-semantic JSON repair/format/summarization/draft extraction with validator; or choose B overall because paid but reliable, then later A after rule layer and shadow metrics. But "零 API 费用" may be attractive. Need decide.

Given user latest: first do rule layer, training cut. So answer likely: format downshift should be after rule layer. If after rule layer, do A as canary for pure format, B for tool routing/ambiguous. But the question asks if do choose A or B. We can state: overall decision: after rule layer, prefer (A) local 3B only for the deterministic format subset; for tool routing keep (B)/cloud until local tool_call passes threshold. If forced single: choose (A) with mandatory rule validator+cloud fallback, because format layer is exactly where local is acceptable per外部判据 and cost is zero; but don't include tool routing unless validator can catch wrong tool. Hmm.

Need maybe provide executable sorting criterion. Could be:
Priority score = (是否阻塞唯一 alpha 杠杆) × (是否产生可复跑反馈/标签) × (是否无需模型能力) / (实现成本+风险). 
Rule layer: blocks/creates feedback, deterministic, high. Format downshift: cost optimization, no alpha, higher risk if before validator. Therefore P0 rule layer, P1 instrument/metrics, P2 format downshift, P3 training. Exception: only if cloud format calls are >X% cost or latency and rule layer cannot run due to quota; then minimal A with fallback. Need concrete threshold? Maybe "若云端格式调用占月度 token 成本 >30% 或 P95 延迟 >2s 且规则层已上线，则启动下沉；否则不做." But not specified. We can define.

(3) Output quality changes: need measurable replayable quantities. Need not "run and see". Define offline golden set + shadow/canary + metrics:
- Build frozen test set of real historical format-layer calls with expected schema/tool/args/summary/extraction (maybe 100-300 cases) from cloud logs, including edge cases.
- For each candidate model, run N repeats (e.g., 3-5) with same prompt/params, record:
  * JSON parse success rate
  * schema validation pass rate
  * tool name exact match / arg exact/F1
  * required field recall/precision
  * semantic extraction F1 (if expected)
  * invalid tool/hallucination rate
  * retry count to success, fallback rate
  * latency P50/P95, cost per 1k calls
  * output diff distribution (critical fields)
  * downstream acceptance/rejection? Since alpha pipeline, maybe rule-layer pass rate, factor evaluation? But downstream currently fails; maybe use evaluator metrics as control.
- Canary: route 5-10% calls to local, compare with cloud twin/reference on same input (shadow). Metrics over rolling window: exact-match, schema pass, tool route accuracy, fallback rate, downstream errors. Gate: e.g., tool routing exact match >=98%? For format, parse+schema pass after one retry >=99.5%, semantic wrong in valid JSON <0.5%, no increase in downstream error, latency/cost improvement. If below, auto rollback.
- Need maybe "可复跑的量" not "跑完看看": define fixed dataset hash, prompt hash, model version, temperature, seed, n, metric formulas, acceptance thresholds, rollback. Use "golden set + shadow diff + canary + auto gate".

Hidden cost most easily ignored:
- Not API cost; it's "语义错误伪装成格式正确" and "反馈污染/标签污染": local model produces valid JSON/schema but wrong tool/field/summary; rule validator passes; these wrong outputs become logs/training labels/feedback, poisoning future evaluation/training. Also hidden cost: added routing/retry/fallback complexity and dual-path divergence; local model version/prompt drift; silent failures; increased debugging; cloud fallback still paid; local GPU contention/ops; evaluation set overfit; false confidence from 72% overall. Most hidden: failure modes change from detectable parse errors to undetectable semantic errors; rule layer can only catch syntactic, not semantic. Also "zero API费用" hides maintenance and mislabel cost. Need mention maybe "本地 3B 输出分布与云端不同，导致下游 prompt/规则被过拟合到本地怪癖" or "fallback path rare so untested". Also "qwen-turbo paid still not free; option B's cost may be small vs engineering time".

Need answer only conclusions/key points. No long reasoning. Desired oververbosity 5. Need maybe structured with headings. Must be concise. The user says "请只回结论与要点，不要长篇推理." So final should be bullets, direct. We can include decisions and criteria. Need not explain extensively.

Need maybe answer each (1)(2)(3). Let's craft.

Need maybe mention if "格式层下沉" now? Conclusion: No,先做规则层校验/重试。 Format downshift排后。 Because rule layer is prerequisite for feedback/labels and can兜住下沉失败; downshift is cost optimization not alpha unblock. If cloud cost/latency is blocking rule layer? But rule layer deterministic no model. Exception only if云端格式调用已卡住运行成本/配额 and rule layer can't run, then minimal A with fallback. But likely no.

Sorting criterion executable:
- P0: 是否解除唯一活 alpha 杠杆的阻塞/产生可复跑反馈（yes -> 先做）
- P1: 是否低成本、确定性、可验证（yes -> 先做）
- P2: 是否只是降本/降延迟且可延后（yes -> 后做）
- P3: 是否需要训练/GPU（先裁）
Concrete: 规则层 -> 埋点/黄金集 -> 下沉试点 -> 训练. Gate: 当且仅当规则层已有 schema validator、tool allowlist、失败重试/云回退，并能在 shadow 中记录 local/cloud diff，才启动下沉。

(2) A vs B:
- 不按整体 72/97 选，按子任务选。
- 可接受差距维度：JSON 语法、schema、字段缺失、纯摘要/草稿抽取；因为可用确定性规则检测/重试/回退。 Unacceptable: tool routing 语义错、classify/extract 语义错，因为可能输出合法 JSON 但内容错。
- 本地相关通过：format 5/6≈83%，tool_call 7/10=70%。纯格式可试，tool routing 70% 风险高，不应单独下沉。
- 结论：若规则层已就绪，A 只用于纯格式/JSON/摘要/草稿抽取，且强制 validator+retry+cloud fallback；tool routing/分类/抽取语义仍用 B/云端，直到 local 在冻结金集上 tool exact≥98%、语义错<0.5%。若必须整体二选一且无规则层，选 B。若有规则层且只覆盖纯格式，选 A 作为默认，B 作 fallback? Wait "若规则层已就绪，A 只用于..." This is not choosing single. Maybe answer: 主选 B，局部 A? Need align with user asking "如果做，选 (A) 本地 3B 还是 (B) 云端 qwen-turbo？" We can say: 默认选 (B) 作为下沉目标/主路由；仅把 (A) 作为纯格式子集的实验/降级，占流量不超过 X%，通过 shadow gate 后逐步提。 But if they want zero API, maybe prefer A? Let's think.

External prior: "qwen 可接受 = 格式/JSON/工具路由/摘要/草稿抽取；不可接受 = 语义..." This likely means qwen models (including local?) can do format layer. But local 72% overall; format 5/6, tool 7/10. B qwen-turbo likely higher. The decision: A local 3B zero API vs B cloud qwen-turbo paid. Since user最新 direction: rules before training. If after rule layer, local can be兜住. But tool routing local 70% fail; rule layer can catch schema but not wrong tool unless allowlist? Actually tool name wrong but valid allowlisted? If hallucinated tool name not in allowlist, caught. If picks wrong valid tool, not caught by schema. Could add deterministic context mapping? Maybe not. So tool routing should not go local unless accuracy high.

What would a quant system prefer? Cost matters, but alpha is failing. Format layer calls may be many. But correctness critical for feedback. If local errors pollute labels, bad. So choose B for now until local proven. But the question includes "A 72%零费用; B paid". If rule layer done, local failures兜住. Could be A for format layer only. But "工具路由" is part of format layer per design. The 72% gap: local tool_call 70. That is not acceptable for routing. So if format layer includes tool routing, A not acceptable for that subtask. If choose one, B safer. But then why mention local? Maybe expected answer: do rules first; then after rules, choose A for format layer because failures can be兜住, but only with fallback; B for semantic. Hmm.

Let's parse user prompt:
- Candidate targets: (A) 下沉到本地 3B (72% accuracy, zero API); (B) 下沉到云端 qwen-turbo (system has 6 call points, still paid). These two are "same decision two options".
- External prior: "qwen 可接受 = 格式/JSON/工具路由/摘要/草稿抽取; 不可接受 = 因子语义..." It says qwen acceptable. Which qwen? Maybe both local qwen and qwen-turbo. So external says qwen can do tool routing. But local 72 vs cloud 97. The question asks: 72 vs 97 gap落在哪些维度才是可接受? "格式层本身有多大概率被72%拖累，而失败是否可被规则层兜住?" So likely they want nuanced: if gap is in tool_call/classify/extract, maybe not acceptable; but if rule layer catches, maybe. Need answer.

Maybe final: 
(1) 不做，排后。先规则层。判据...
(2) 若做：默认选 B（qwen-turbo）作为主下沉目标；A 仅在“纯 JSON 修复/格式规整/摘要/草稿抽取”子集做影子/灰度，且必须有规则层兜底。工具路由不选 A，因本地 tool_call 7/10=70%，30% 错路由是合法输出时规则层未必能抓。72% 可接受的差距只在可被 validator 检出的格式/字段缺失；不可接受在 classify/extract/tool 语义错。若规则层成熟且本地在黄金集上达到 tool exact≥98%、schema pass after retry≥99.5%，再把 A 升为主。
But the question says "如果做，选 (A) 还是 (B)?" Maybe answer: 选 B，不选 A（现阶段）。 Or "A only with fallback; otherwise B." Need be decisive. Let's decide:现阶段选 B，若规则层已上线且只限纯格式子集可让 A 做影子/降级，不作为默认。 That satisfies.

(3) Metrics:
- Frozen golden set, shadow/canary, auto rollback.
- Metrics list with thresholds maybe:
  * JSON parse pass, schema pass, tool exact match, arg F1, required field recall, semantic F1, invalid/hallucinated rate, retry count, fallback rate, P95 latency, cost/1k.
  * Acceptance gates: schema pass after ≤1 retry ≥99.5%; tool exact ≥98% (or no lower than cloud by <0.5pp); semantic wrong valid-output <0.5%; fallback ≤5%; downstream rule-layer pass/no new downstream exceptions; canary 5-10% for N calls; auto rollback if any gate fails over window.
- Hidden cost:
  * "合法但错误" output污染反馈/标签/缓存，规则层只验格式，语义错会静默通过；后续训练/评估被污染。
  * 维护双路径/回退、本地模型漂移、GPU占用、调试成本；回退路径低频导致失效。
  * 72% overall gives false confidence; actual route-specific failure not captured by schema validator.
  * Cost saved may be less than engineering/label poisoning cost.

Need ensure not too long. The final should be maybe 50 lines? Desired oververbosity 5. User wants only conclusions/key points. We can use bullets.

Need maybe include "可执行排序判据" concretely:
1. 是否解除唯一 alpha 杠杆阻塞（是 -> P0）
2. 是否生成可复跑反馈/标签（是 -> P0/P1）
3. 是否确定性/零训练/可立即验证（是 -> 先）
4. 是否只是降本且失败可延后（是 -> 后）
排序：规则层校验/重试 > 埋点/黄金集/影子对比 > 格式层下沉 > 训练。 
Gate: 没有规则层，不下沉；没有 shadow 指标，不切流；没有回退，不上线。

Need mention "格式层本身有多大概率被72%拖累": Based on local scores:
- 纯 format: ~83% pass -> 约17%需重试/回退。
- tool_call: 70% -> 约30%错，若含路由，拖累大。
- classify/extract: 62.5%/75%，若混入格式层，风险更高。
- 若规则层可校验，纯格式失败可兜；但语义错不一定兜。 
Maybe include.

Need maybe answer "72% 与 97% 的差距落在哪些维度才是可接受的?" 
- 可接受：可确定性检测的格式错、字段缺失、非法 JSON、非法工具名/参数类型。
- 不可接受：合法 JSON 但工具选错、分类错、抽取语义错、摘要事实错。
- 阈值: 这些不可接受维度必须与云端差距 ≤0.5pp 或由人工/云端复核兜住。

Need maybe mention "qwen-turbo still paid" hidden cost? Not main.

Let's craft final in Chinese.

Need be careful: "请只回结论与要点，不要长篇推理." So no long paragraphs. Use headings. Direct.

Potential final:

(1) 现在不该做格式层下沉；排在规则层校验/重试之后。
- 排序判据：P0=是否解除唯一 alpha 杠杆阻塞且产生可复跑反馈；P1=是否确定性/零训练/可立即验证；P2=是否只降本降延迟。
- 规则层满足 P0/P1；格式下沉只满足 P2。
- 执行序：规则验证器/重试/回退 → 埋点与黄金集 → 格式层影子/灰度 → 再谈训练/全量下沉。
- Gate：无 validator、无 shadow diff、无 cloud fallback，不切流。

(2) 若做，现阶段主选 B（qwen-turbo）；A 只做纯格式子集影子/降级，且必须有规则兜底。工具路由不选 A。
- 可接受差距：JSON 语法、schema、字段缺失、非法工具名/参数类型；这些可被规则层检出/重试/回退。
- 不可接受差距：合法 JSON 但工具选错、分类错、抽取语义错、摘要事实错；规则层兜不住。
- 数据：本地 format 5/6≈83%，tool_call 7/10=70%。纯格式约 17% 需兜；工具路由约 30% 风险，不应下沉。
- 若规则层已成熟且 A 在冻结金集上 tool exact≥98%、schema after retry≥99.5%、语义错<0.5%，再把 A 升为主。

(3) 守输出质量的可复跑量：
- 冻结黄金集 + 同输入 shadow + 5–10% canary + 自动回滚。
- 指标：JSON parse 率、schema pass 率、tool exact、arg F1、字段 recall、语义 F1、非法/幻觉率、重试次数、fallback 率、P95 延迟、每千次成本、下游规则层异常率。
- 门槛例：schema after ≤1 retry ≥99.5%；tool exact ≥98% 或较云端低 ≤0.5pp；语义错<0.5%；fallback ≤5%；任一窗口不达标自动回退。
- 最易忽略隐藏代价：本地输出“合法但语义错”会静默污染反馈、标签、缓存和后续评估/训练；省下的 API 费可能小于清洗污染和双路径维护成本。

This is good. Need maybe mention "摘要/草稿抽取" are semantic? External says acceptable. But hidden semantic errors in summary/draft extraction can be caught by human? For feedback maybe. But rule layer cannot catch factual. Maybe include "摘要/草稿抽取若允许人工复核/非关键路径，A 可试；若直接入库，不选 A." Could add.

Need final only. Ensure no markdown table? It's okay. Use bullets. 
Need maybe mention "if forced single now: B" clearly. The final says main选B. Good.

Double-check if "A 72% vs B 97%" maybe B is deepseek-flash? Wait context: local 72 vs cloud deepseek-flash 97. Candidate B is qwen-turbo, not deepseek-flash. We don't have qwen-turbo accuracy. We assume qwen-turbo higher. Need not overstate. Could say "B 更可能接近云端质量，但需用同一金集验证". If B not measured, choose B as safer. But maybe qwen-turbo could be lower than deepseek-flash? It might be higher than 3B. We can say "B 未给分，需先跑金集；在未验证前，不选 A 做默认." Hmm.

Maybe final: "若必须现在二选一：选 B（qwen-turbo）作为主路由；A 不做默认。" This is decisive.

Need mention "格式层下沉现在该做吗？还是排在规则层之后？" Answer: after. Good.

Need maybe "可执行的排序判据" should be not just criteria but decision. Include "用 3 个 yes/no gate: 1 是否阻塞 alpha? 2 是否产生可复跑反馈? 3 是否确定性可立即验证? 任一 yes -> 先做。格式下沉三项均 no/只 cost -> 后做." That's executable.

Let's final.
