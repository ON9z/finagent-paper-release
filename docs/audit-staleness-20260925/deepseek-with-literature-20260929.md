# DeepSeek 咨询（2026-09-29 · 第二轮）：带上检索到的文献/开源证据，请复核我的三条映射

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 顺序按用户要求：**先检索（网络/文献/开源）→ 再问 DeepSeek → 最后我的深度思考**。
> ⚠ 检索通路记录：搜索池**降级**（5 引擎仅 1 健康）⇒ 改用**直连 curl**（实测 200 / 1–4 s）
>   取到「Context Rot」与厂商官方「上下文管理」两份；⚠ 一次 `fetch` 的 markdown 返回**空**。

## 我的提问（全文）

> ⭐ 直接给结论与可执行判据，⛔ 不要长篇推理。下面是我**先做了检索**之后带回的证据，
> 请**复核它们**、指出我**读错了什么**，并给取舍。
> 
> 【场景】单人-单机长期自动化系统，一个 Agent 会话式地与用户协作多日。
> 它的「机制」= 一套自动守卫（提交钩子 · 会话启动钩子 · 「断言必须带证据」的闸）+ 一本任务账本
> + 一个**每轮追加**的跨轮锚点 + 一个**数百条的 .md 记忆库**（每条一个事实 + 一个自动加载的索引）。
> 
> ════ 我【实测】的数 ════
> | 项 | 值 | 频率 |
> |---|---|---|
> | 项目指令 | 11.1 KB | 每会话自动加载 |
> | 记忆索引 A | **34.2 KB / 124 行**（均 **276 字节/行**） | 每会话自动加载 |
> | 记忆索引 B | 18.8 KB | 每会话自动加载 |
> | 全量记忆索引 | 96.6 KB | 按需 |
> | 跨轮锚点 | **993.9 KB / 190 块**，**每轮 +5.2 KB** | **接手时读（唯一入口）** |
> | 会话启动钩子输出 | 218 / 92 / 88 / 77 KB | 每次启动（⚠ 但宿主**只把前 2 KB** 放进上下文） |
> | 启动耗时 | 3.6 s | 每次启动 |
> 
> ════ 我刚检索到的两条证据（⚠ 请复核我读得对不对）════
> **① 「Context Rot」（一份公开研究，测的是输入长度对模型表现的影响）**
> 它的原话大意：主流基准（在长文档里放一句"针"让模型取回）上模型已经接近满分，
> **于是人们假定"长上下文任务上表现一致"**；⚠ 但它指出那种基准**本质是简单检索 / 字面匹配**，
> **不能代表真实任务**；⚠ 并且它在**受控的最小条件**下实测到：
> **输入变长 ⇒ 表现下降**，且下降方式**不均匀、常常出人意料**；
> 真实场景比受控实验**更复杂 ⇒ 影响可能更大**。它还列了若干更细的维度
> （针与问题的相似度 · 干扰项的影响 · 针与文档的相似度 · 文档结构 · 长对话记忆基准）。
> 
> **② 一家模型厂商的官方「上下文管理」产品说明**（我逐字摘的）
> 它说用两种手段解决：**(a) 上下文编辑**——接近 token 上限时**自动清掉陈旧的工具调用与结果**，
> **保留对话流**，⚠ 并说这**提升有效模型表现**（因为模型只关注相关上下文）；
> **(b) 记忆工具**——让模型通过**文件系统**在**上下文之外**存取信息（可增删改查一个专门目录，
> **跨会话持久**），⚠ **不必把所有东西留在上下文里**；并提到**上下文感知**（全程跟踪可用 token）。
> 
> ════ ⭐ 由此我做出的三条映射（⚠ 请逐条判对错）════
> (M1) ⭐ 我的「机制全绿」≈ 那个「近满分的简单基准」：⚠ **闸测的是它们**测得到的**那几件事，
> **而真实退化（上下文税 64 KB/会话 · 接手成本随轮次单调上升 · 记忆陈旧）在它们的测量范围之外**。
> (M2) ⭐ (b) 那条**印证了**我昨晚做的一件事：我把「每轮追加的 994 KB 锚点」改成
> **固定指针 + 定长 handoff（≤4 KB）+ 旧内容归档** ⇒ 接手读入从 **993,873 字节降到 1,609 字节**，
> 且**不再随轮次增长**。⚠ 我认为这**正是**官方说的"用文件系统、不把一切放上下文里"的一个实例。
> (M3) ⭐ (a) 那条**部分已自动发生**：我的启动钩子输出 218 KB **被宿主截成 2 KB** 才进上下文
> ⇒ 那一层已经被"清"了；⚠ **但**：旧的 `.bak` 备份、190 块的旧锚点、**124 行×276 字节的超长索引**
> —— 这些是**没有被清的陈旧内容**。
> 
> ════ 问题 ════
> 【Q1】M1/M2/M3 哪几条**我读错了**？⚠ 特别请指出：**我把一条"营销/产品说明"当成了"实践印证"**吗？
>   （⚠ 我担心的正是：厂商文档讲的是**它的产品**，而**我的场景未必是它的场景**。）
> 【Q2】⭐ 那条研究列的**细维度**里，哪几个**能直接套到我这个场景**（**单人会话、无外部 CI、文件系统当记忆**）？
>   ⚠ 请给**可复跑的判据**，⛔ 不要给"注意上下文长度"这种不可执行的话。
> 【Q3】⚠ **我漏了什么**？（请主动列，⛔ 别只答我问的。）
> 【Q4】⭐ 我还**没有**做的（已排好序：防幻觉/权威统一 > 减冗余 > 优化 token > 减时间）：
>   ① 记忆每条加 front matter（`id/domain/key/status/authority/evidence/updated/supersedes`）
>      + 一个"同一 domain+key 多个 active 就阻塞"的闸
>   ② 一个能**机器找出"同一件事有多处判据"**的扫描
>   ③ 把「每会话自动加载 64 KB 索引」压下来（⚠ 平均 276 字节/行 ⇒ 每行是段落）
>   ④ 启动耗时 3.6 s
>   ⇒ ⭐ 请**复核这个顺序**，并给**每一条"改完怎么证明变好了"的那个数**（⚠ 一个可复跑的数）。
> 【Q5】⚠ **为假条件**：什么观察会证明上面某条方向是错的？
> 
> ════ 共同约束 ════
> · 单人系统，注意力是唯一稀缺资源 ⇒ 便宜可维护，⛔ 不接受"要天天盯"。
> · 元规则：**先量再改**·「跑了」≠「数据变了」· ⛔ 不许静默降级。
> · ⚠ 已付代价：**"我自编了尺子"**（旁边有权威判据时我自己造了个未校准的版本）。

### 结论（`content`）

## 结论先行
- **M1：半对。** 方向对：你的守卫测不到“上下文变长导致模型退化”。但类比错：你的“机制全绿”是合规闸通过，不是 needle 基准满分。
- **M2：半错。** 你的改动符合“别把所有东西放上下文”的一般原则，但**不是厂商文档的实践印证**。厂商说的是它产品里的记忆工具；你做的是本地文件 + 定长 handoff。只能当设计线索。
- **M3：半错。** 启动钩子被截成 2 KB **不等于**官方 context editing；这更像**静默截断**，可能违反“不许静默降级”。旧 `.bak`、旧锚点、长索引是否污染，取决于它们是否被自动加载/检索命中。
- **取舍：** M2 保留，但降级为待验证假设；M3 把“截断”当 bug 修；M1 用来补任务级评测，不用来否定守卫。

---

## 复核两条证据
| 证据 | 你读对 | 你读错/过度 |
|---|---|---|
| ① Context Rot | needle 类基准太简单；受控下输入变长会下降且不均匀；真实任务可能更复杂。 | 不是“所有长上下文必然坏”。你的“机制全绿”≠简单基准满分。守卫测合规，不测模型取回/推理。 |
| ② 厂商上下文管理 | 你摘的 context editing / memory tool 大意基本对。 | 这是**产品说明**，不是独立研究。它清的是工具调用/结果，不是任意头截断。它的 memory tool 是模型可 CRUD 的专用目录，不等于你的 handoff+归档。 |

**Q1 直接答：**  
是，M2/M3 里你把“厂商产品说明”当成“实践印证”了。M1 不是营销证据，但你把两个不同东西等价了。

---

## Q2 可套用维度 + 可复跑判据
原则：**同一冻结集，旧/新配对比较；先记基线，再设非劣 margin。** 默认 margin 可先写 2pp/5pp，但必须写进配置，不能口算。

| 维度 | 套到你的场景 | 可复跑判据 |
|---|---|---|
| 针-问题相似度 | 用户问题 vs 记忆索引/事实 | 冻结 30 条已知记忆，造 3 类查询：原 key、同义改写、仅 domain。跑现有检索，输出 `exact/paraphrase/domain recall@5`。命令示意：`python eval_retrieval.py --queries frozen.jsonl --topk 5 --json metrics.json`。接受：exact 不降；paraphrase/domain 不低于旧基线，或下降 ≤2pp。 |
| 干扰项影响 | 124 行索引、旧归档可被检索 | 同一查询注入 0/10/50/100 条同域无关记忆。测 target recall 与 false fact acceptance。接受：0→50 干扰 recall 下降 ≤5pp；false acceptance=0。 |
| 针-文档相似度 | 同一 domain+key 多条 active、相似措辞 | 扫描所有记忆对：同 domain 内 body 相似度 >0.8，或同 key active>1。接受：`active_conflict_count=0`，`near_dup_pairs=0`。 |
| 文档结构 | 276 B/行段落索引 | A/B：`index_compact`（id/domain/key/status/authority）vs `index_verbose`。同 100 查询。接受：auto-load bytes 降 ≥50%，recall@5 降 ≤2pp。 |
| 长对话记忆 | 每轮追加锚点 → 固定 handoff+归档 | 冻结 20 个历史任务，回放到第 t 轮问第 t-k 轮事实，k=5/20/50。旧 vs 新。接受：old-fact recall 不降 >5pp；false claim 不增；handoff bytes/turn ≤4 KB 且不随轮次增长。 |
| 位置/顺序 | 自动加载内容顺序 | shuffle project instructions / index / handoff 位置，测关键事实 recall。接受：下降 ≤5pp。 |

---

## Q3 你漏了什么
- **bytes ≠ tokens。** 64 KB/会话的 token 税没量。
- **检索 precision/recall 没量。** 只量了存储和加载。
- **静默截断没日志。** 需要记录 `hook_truncated`、原始大小、进入上下文字节、丢弃字节。判据：`required_hook_fact_recall@2KB = 100%`。
- **`.bak` / 旧锚点是否进检索没隔离。** 应 `status=archived` 或排除出索引。
- **权威/过期/冲突没闸。** 你排了 front matter，但还没量当前冲突数。
- **没有冻结回放集。** 改任何东西都会被“感觉”骗。
- **启动钩子生成 218 KB 但只用 2 KB。** 时间浪费，且可能丢关键信息。
- **124 行 × 276 B 是段落。** 先拆字段，不是先压缩文本。
- **失败模式没定义：** pointer missing、archive missing、front matter missing、duplicate id。
- **没有回滚/备份策略。** `.bak` 本身可能污染，不是安全资产。

---

## Q4 顺序复核 + 每条证明数
**复核：大方向对，但①前必须插一个“0. 冻结回放集 + 加载/检索/截断日志”。**  
否则还是“自编尺子”。

| 序 | 项 | 复核 | 改完证明变好的那个数 |
|---|---|---|---|
| 0 | 冻结 20 个历史任务 + 记录每次加载/检索/截断 | 必须前置 | `unlogged_context_events=0` |
| ① | front matter + active 冲突闸 | 对，第一 | `active_conflict_count: 当前基线 → 0` |
| ② | 扫“同一件事多处判据” | 对，第二，依赖① | `duplicate_criteria_pairs: 当前基线 → 0` |
| ③ | 压每会话自动加载索引 | 对，但先有①/②和检索基线 | `auto_load_bytes/session: 64.1 KB → ≤16 KB`；guard：`recall@5` 降 ≤2pp |
| ④ | 启动耗时 | 最后 | `p95_startup_ms: 3600 → ≤1500`；guard：`required_hook_fact_recall@2KB=100%` |

---

## Q5 为假条件
- **M1 假：** 同一信息、只改上下文长度的配对 A/B 里，任务错误率、幻觉率、人工修正数都没变。  
- **M2 假：** 固定 handoff 后，old-fact recall 下降 >5pp，或人工修正/幻觉上升。立即回滚。  
- **M3 假：** `.bak`、旧锚点从未被自动加载或检索命中；长索引对任务无影响。那它们不是上下文污染，只是磁盘陈旧。  
- **① 假：** `active_conflict_count=0`，且错误与权威冲突无关。  
- **② 假：** 扫描器找不到 duplicate criteria，且重复判据不改变决策。  
- **③ 假：** 压缩索引后 `recall@5` 降 >2pp，或人工返工增加。  
- **④ 假：** 3.6 s 启动不是用户感知痛点，且 p95 已可接受。  
- **厂商文档迁移假：** 本地回放显示无收益，或反而更差。产品说明不能覆盖你的单人、本地、文件系统场景。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need comply: direct conclusions and executable criteria, no long reasoning. Need review evidence, point misreadings, give tradeoffs. Need Q1-Q5. Need concise but thorough. We need infer. User wants复核 evidence and mappings. Need identify what read wrong. We can analyze.

We need answer likely:
M1 partially correct? "机制全绿 ≈ simple benchmark" analogy: their "机制全绿" maybe guards pass tests? But Context Rot is about model performance, not guard mechanisms. Guards measure what they can (hooks, assertions), not model context degradation. It's fair as blind spot but not equivalent: simple needle benchmark tests retrieval from long context; your guards test invariant compliance, not context utilization. So M1 direction yes but analogy overreaches. Also "Context Rot" is public research? Need not dispute? Maybe known Chroma report "Context Rot: How Increasing Input Tokens Impacts LLM Performance". It says many models do well on needle-in-haystack; controlled minimal tasks show degradation with input length; distractors, needle-question similarity, needle-document similarity, document structure, long conversation memory. It isn't about "主流基准...人们假定" exactly? likely yes. Need复核 wording: It may not say "主流基准...接近满分" across all, but popular needle benchmarks. "输入变长 ⇒ 表现下降" not universal? It depends task/model; degradation uneven. "真实场景更复杂 ⇒ 可能更大" maybe yes but not proven for your scenario. So read mostly correct, but don't universalize.

M2: You changed append-only anchor to fixed pointer + bounded handoff + archive. This is an instance of "filesystem as memory", but official doc describes product's memory tool (model can CRUD outside context) and context editing. Your handoff/archive is manual/mechanism, not necessarily same as memory tool because retrieval? It is analogous, not "印证" official product. Also if handoff is fixed and auto-loaded? Need ensure not losing info; need pointer and retrieval. It is a good application of general principle "keep context relevant", but product doc isn't evidence of effectiveness for your exact system. It may be marketing/product docs. So M2: partially misread as "official印证"; treat as design pattern, not proof. The reduction from 993,873 to 1,609 bytes is a real metric; but need measure task performance not just input size. Could be worse if handoff omits needed info. Need criterion: retrieval latency, rework, hallucination, unanswered, false assertions.

M3: Startup hook output truncated to 2 KB: You say layer already "cleared" by host. Careful: truncation is not context editing by relevance; it's silent/abrupt head truncation? If host only puts first 2KB, maybe it's not "clearing stale tool calls/results"; it may drop useful info without control. Also if hook output 218KB and only 2KB enters context, then you paid generation time and wrote huge output to maybe logs, but context tax not 218KB. Old .bak, old anchors, long index: stale content that may be on disk and auto-loaded? If index auto-loaded, 64KB. Old anchors not loaded unless handoff reads them. .bak not loaded unless search tool indexes them. So they are not "context uncleared" unless retrieval can surface them. Need distinguish disk stale vs context stale. M3 correct in spirit: stale disk/memory can pollute retrieval. But "already cleared" mischaracterizes: truncation may cause silent degradation, violates no silent downgrade. Need criterion.

Q1 specifically: did I mistake marketing/product docs as practice proof? Yes for M2/M3? Official context management doc is product docs, not independent evidence. It says their product improves effective model performance; cannot infer your manual archive/handoff will improve. M1 uses research, okay. M2: yes, you used product doc as "印证" of your change. M3: also using product doc's (a) to map truncation. Product doc describes context editing for tool calls/results, not arbitrary hook stdout truncation. So M3 misread. M1 not marketing; but "机制全绿" may be not equivalent to needle benchmark. Need say.

Q2: Which dimensions apply to single-user, no CI, filesystem memory. Need map:
- Needle-question similarity: retrieval queries vs memory index entries. In your system, memory search/auto-load index. Criterion: create N known facts with varying lexical/semantic similarity to user request; measure recall@k and false retrieval. Executable: nightly eval script: sample 30 memory items, generate 3 queries: exact key, paraphrase, domain-only. Run retrieval. Metric: exact/paraphrase/domain recall@5; precision@5; maybe MRR. Pass threshold? e.g. exact >=95%, paraphrase >=80%, domain >=50? But must calibrate. Need "可复跑". For single-person, cheap: a script reads memory dir, queries via same retrieval path, outputs confusion matrix. 
- Distractor impact: memory index has 124 lines, many irrelevant facts. Criterion: same query with 0, 10, 50, 100 unrelated memory entries injected into context; measure answer correctness/retrieval. Metric: accuracy drop per 10 distractors. If >5%? But need baseline. Or "answer contains correct id" vs false. 
- Needle-document similarity: fact wording vs other memories. Criterion: for each domain+key, run duplicate/near-duplicate detector: for all memory pairs in same domain, compute normalized key/body similarity; if >0.8 or same key+status active, block. This is also Q4①. Metric: number of active conflicts per domain+key, target 0; duplicate pairs above threshold, target 0 or ≤N.
- Document structure: your index format one fact per line but 276 bytes/line. Criterion: A/B test index formats: paragraph 276B vs structured fields maybe 80B. Measure auto-load bytes, retrieval accuracy, edit time. But Q4③.
- Long conversation memory: your cross-turn anchor/handoff. Criterion: replay N historical sessions/turns. At turn t, ask for a fact from turn t-k. Compare old append anchor vs fixed handoff+archive. Metrics: recall of facts older than k, false claims, bytes loaded per turn, time. Need define k. For single user: 20 frozen scenarios, 5 ages. Metric: recall@age, hallucination rate, handoff size. 
Also "position/interference" not listed? Need maybe mention.

Need Q2: executable判据. Provide scripts/commands maybe pseudocode. Since user asks direct, no long推理. We can give concrete metrics: e.g. 
1. 检索相似度: `for q in queries: retrieve_path(q); top5 contains target_id?` output exact/paraphrase/domain recall@5. Baseline; change accepted only if non-inferior on exact and improves paraphrase/domain or reduces bytes.
2. 干扰项: `inject_distractors(k=0,10,50,100)` measure target recall and false fact acceptance. Pass: recall drop <5% from 0 to 50; false acceptance 0. 
3. 结构: compare `index_compact` vs `index_verbose` on same 100 queries; metric: auto-load bytes, recall@5, edit/search time. 
4. 长对话: replay frozen scenarios with old vs new anchor; metric: correct old fact rate at age buckets, handoff bytes/turn, time-to-correct. 
Need no "注意长度".

Q3: What missed? Need proactively list. Many:
- Host truncation to 2KB is silent degradation; violates meta. Need log truncation and hash.
- Measuring bytes not tokens; model tokenizer matters. Need count tokens for each auto-load and retrieval.
- Auto-load every session 64KB index may be wasted; most not needed. Need lazy retrieval with query.
- Retrieval path not measured; only storage size.
- Cache/time: 3.6s startup maybe not bottleneck if once per session; optimize after correctness.
- No ground truth/eval set. Need frozen tasks.
- No versioning/supersedes; stale memory can be authoritative. Q4①.
- No authority model: user statement vs model inference vs docs. Need source/evidence.
- No TTL/decay or review for stale facts.
- No conflict detection across files/domain/key.
- No backup retention policy: .bak can be retrieved and contaminate. Need exclude from retrieval/index or mark archived.
- No observability: log what auto-loaded, what retrieved, what truncated.
- Security/privacy? single user maybe.
- Single machine: backup, corruption, git? 
- Context editing not same as truncation: need relevance-based pruning, not head cut.
- If handoff ≤4KB, what happens if complex task? Need overflow pointer and retrieval.
- The .md memory库 may be too many facts; index auto-load is O(N). Need hierarchical index or embeddings? But cheap.
- Model's context window maybe huge; Context Rot not just token limit. 
- Startup hook outputs generated but not in context; time wasted. Need avoid generating 218KB if only 2KB used.
- 124 lines *276 bytes = paragraphs, but maybe lines are long due to descriptions; index should be keys only, bodies on demand.
- Assertions must have evidence: need evidence IDs and staleness check.
- No CI: commit hooks only run locally, can be bypassed? Need not.

Q4: Review order. User order: ① front matter + active conflict block; ② scan same thing multiple criteria; ③ compress auto-load 64KB; ④ startup 3.6s. Need复核. Likely order is correct? Need consider "先量再改": Before ① and ②, need establish eval set/ground truth and observability. But among listed, ① is foundation for ② and authority. ② depends on ①? Actually conflict scanner can be before front matter but better after id/domain/key/status/authority. ③ can be cheap but if you don't know retrieval accuracy, compressing may hurt. ④ last because 3.6s per session low and not correctness. So order is broadly correct. But maybe insert "0. 冻结核对集 + 日志" before ①. User constraints "先量再改": need first add measurement. But they already measured bytes; need task metrics. So say: ① > ② > ③ > ④, but prepend "0. 冻结20个历史和10个当前任务 + 记录每次加载/检索/截断" before ①. If must choose, do 0 and ① in parallel. Also ③ before ②? No, redundancy/conflicts affect correctness. Startup 3.6s last. Need maybe "② after ① but before ③" yes.

For each item, "改完怎么证明变好了" with one numeric metric. Need provide one可复跑数:
① Front matter + conflict gate: 
- 指标: `active_conflict_count = count(domain+key with >1 status=active)`; baseline compute now; target 0. Run script `scan_conflicts.py --dir memory` daily/commit hook. 
- Also `missing_front_matter_count` target 0.
② Scanner for same thing multiple criteria:
- 指标: `duplicate_judgment_pairs@domain` = number of pairs in same domain with similarity ≥0.8 or same key different files; baseline; target 0 after merge/mark supersedes. Or `redundant_evidence_paths_per_decision` median? Use count.
③ Compress auto-load index:
- 指标: `auto_load_index_bytes` per session (currently 34.2+18.8+11.1? Actually 64.1 KB) target e.g. ≤16 KB; and `retrieval_recall@5` on frozen query set must not drop >2 percentage points. Need one number? They ask "那个数" singular. Maybe choose `每会话自动加载索引字节数` from 64.1 KB to ≤16 KB with non-inferior recall. But "proof变好" one number: bytes. But must include guard: recall. We can state primary数 = auto-load bytes; guard = recall@5 non-inferior. 
④ Startup time:
- 指标: `p50/p95 startup_ms` from 3.6s to ≤1.0s? But one number: p95 startup ≤1.5s. Need baseline 3.6s. Ensure no correctness loss. 
Maybe for Q4 each: 
① active_conflict_count (target 0)
② duplicate_criteria_pairs (target 0)
③ auto_load_bytes_per_session (target ≤16 KiB) + recall@5 delta ≤2pp.
④ p95_startup_ms (target ≤1000 ms) + truncation_count=0.

Q5: For falsifying conditions:
- For M1: If long-context model in your actual tasks shows no degradation vs shorter context after controlling task difficulty (A/B old vs new context with same info), then context length concern wrong.
- For M2: If fixed handoff causes more hallucinations/missed old facts/rework than old append anchor, then M2 wrong. Specifically: replay tasks; old fact recall drops >10% or false claims increase, or human corrections increase; revert.
- For M3: If stale .bak/old anchors/long index never retrieved and not auto-loaded, then not polluting. Or if truncation to 2KB loses critical info and causes failures, then "already cleared" false. Need observe: `missed_required_hook_fact` >0.
- For Q4 order:
  - ① If no conflicts found and front matter doesn't reduce errors, lower priority.
  - ② If duplicate criteria don't affect decisions, lower priority.
  - ③ If compressing index reduces recall@5 >2pp or increases rework, stop.
  - ④ If startup not correlated with user-perceived pain and p95 already <1s after ③? Actually if 3.6s once per session acceptable, don't optimize.
- For general: If adding memory files increases accuracy but retrieval latency not issue, then not need reduce.
- If authority conflicts not causing errors, maybe not priority.

Need also review evidence ① and ②. We can structure:
【复核证据】
① Context Rot: 你读对大部分：它确实说 needle 类基准过于简单；受控最小条件显示随输入增长性能下降，且不均匀；真实任务可能更复杂。但注意：它不是"所有长上下文任务必然下降"，而是"不能由简单检索满分外推"。你的机制全绿是守卫通过，不是检索满分。所以不能直接等价；只能说明你的守卫无法覆盖模型上下文退化。
② 官方文档: 你摘的两点基本准确。但它是产品说明，不是独立研究；它说"提升有效模型表现"是其产品/在其支持场景。上下文编辑清的是工具调用/结果，保留对话流；不是任意截断。记忆工具是模型可 CRUD 的专用目录，不等于你的手工 handoff+归档。不能当实践印证，只能当设计模式。

【逐条映射】
M1: 半对/方向对，等价错。 
M2: 半对。你的改动符合"不把所有东西留上下文"的一般原则，但"官方印证"是过度解读；需用你自己的回放指标证明。
M3: 部分错。启动钩子被截成 2KB 不是官方 context editing；可能是静默降级。旧 .bak/旧锚点/长索引只有在被自动加载或检索命中时才是上下文污染；否则是磁盘陈旧。长索引若自动加载，是真实上下文税。

Q1 answer: M2/M3 有把产品说明当实践印证。M1 不是营销，但类比过度。取舍: 把厂商文档降级为设计线索，不作为证据；用本地 A/B 回放作为判据。

Q2: Need list dimensions and executable criteria. Let's craft table:

维度 | 套用 | 判据（可复跑）
1 针-问题相似度 | 记忆检索：用户问题 vs 索引行/事实 | 冻结 30 个已知记忆，生成 3 类查询（原 key、同义改写、仅 domain）。运行现有检索，输出 exact/paraphrase/domain recall@5。命令示意 `python eval_retrieval.py --queries frozen.jsonl --topk 5 --out metrics.json`。接受：exact ≥95%，paraphrase ≥80%，domain ≥50%（先基线校准）。若低于基线则不改索引。
2 干扰项影响 | 124+ 行索引、旧归档可被检索 | 对同一查询注入 0/10/50/100 条同域无关记忆，测 target recall 与 false fact acceptance。接受：0→50 干扰 recall 下降 ≤5 个百分点，false acceptance=0。
3 针-文档相似度 | 同一 domain+key 多条 active、相似措辞 | 扫描所有记忆对，同 domain 内 key/body 相似度 >0.8 或同 key active>1。接受：`active_conflict_count=0`，`near_dup_pairs=0`。
4 文档结构 | 276 B/行段落索引 | A/B：`index_compact`（id/domain/key/status/authority）vs `index_verbose`。同 100 查询。接受：auto-load bytes 降 ≥50%，recall@5 下降 ≤2pp，编辑/检索耗时不变差。
5 长对话记忆 | 每轮追加锚点 → 固定 handoff+归档 | 冻结 20 个历史任务，回放到第 t 轮问 t-k 事实（k=5/20/50）。旧 vs 新。接受：新方案 old-fact recall 不低 >5pp，false claim 不增，handoff bytes/turn 不增长（≤4KB）。
6 上下文位置/顺序? Not listed but relevant: 自动加载内容顺序。 Criterion: shuffle project instructions/index/handoff position; measure critical fact recall. Accept: no >5pp. But user asked listed细维度. Could mention.

Need maybe "单人-无CI" means executable locally via shell scripts and commit hooks. Provide commands? Maybe not too much.

Q3: What missed. Need list maybe 10 bullets. Since desired oververbosity 5, but user asks direct. We can do concise bullets.

Q4: Review order and metrics. Need maybe table:
优先级 | 项 | 复核 | 证明数
0 (插入) | 冻结回放集+加载/检索/截断日志 | 先量再改 | `unlogged_context_events=0`；20 frozen tasks; metrics above
① | front matter + active冲突闸 | 对，第一 | `active_conflict_count=0`（当前先测基线）
② | 同事实多判据扫描 | 对，第二，依赖① | `duplicate_criteria_pairs=0`
③ | 压自动加载索引 | 对，但必须先有①/②和检索基线 | `auto_load_bytes/session` 从 64.1KB 降到 ≤16KB；guard recall@5 降≤2pp
④ | 启动耗时 | 最后 | `p95_startup_ms` 从 3600 降到 ≤1500；guard 输出截断事件=0

Need note actual auto-load sum: Project instructions 11.1 KB + index A 34.2 + index B 18.8 = 64.1 KB per session. They said 64 KB. Full index on demand 96.6. Cross-turn anchor 993.9 KB old. Startup hook outputs only first 2KB in context but generation time 3.6s. Need maybe mention "频率: 每会话自动加载 64.1 KB = 11.1+34.2+18.8; 不是 64 from only A/B? yes."

Q5: Falsifiers:
- M1: A/B with same info, only length varies; if no performance drop and no task errors, Context Rot not operative for your model/tasks.
- M2: If bounded handoff reduces old-fact recall or increases rework/hallucinations, revert.
- M3: If .bak/old anchors never retrieved and long index not auto-loaded? Wait long index is auto-loaded, so not false for index. But if long index doesn't affect retrieval/task, then not priority. If truncation drops required hook facts, then "already cleared" false.
- Q4 order: If active conflicts=0 and duplicates=0, then ①② not worth; if compression causes recall drop >2pp, stop; if startup 3.6s acceptable and not causing missed turns, ④ not priority.
- Also if official doc product scenario differs, its "improves performance" doesn't transfer; observe local.

Need maybe mention "Context Rot" dimensions: needle-question similarity, distractor, needle-document, document structure, long conversation memory. We can map.

Need answer with "直接给结论". We can start with "结论：M1半对，M2半错，M3半错；厂商文档只能当设计线索，不能当证据。"

Need ensure no long推理. We can use tables. That satisfies.

Need maybe mention "元规则：先量再改". We can say "在①前加0".

Need maybe answer "我把一条营销/产品说明当成了实践印证吗？" Direct: 是，M2/M3。M1不是，但你把"守卫通过"等价于"简单基准满分"不严谨。

Need maybe mention "厂商文档讲的是它的产品，而我的场景未必是它的场景" yes. It describes automatic context editing near token limit, and memory tool with model CRUD. Your system: local hooks, file system, single user, no CI. Not same. So cannot infer "印证".

Need maybe "取舍": For M2 keep change because it reduces growth and aligns with general principle, but don't cite product doc; validate with replay. For M3 treat truncation as bug/silent degradation; add truncation log; archive .bak/old anchors out of retrieval or mark status=archived; compress index only after conflict/authority. For M1 use as warning to build task-level evals; don't abandon guards.

Need maybe "可执行判据" with thresholds. Thresholds must be calibrated; can propose initial. Need mention "先跑基线再设阈值" because otherwise arbitrary. But user wants concrete. We can give default thresholds and note calibrate. Since they hate self-made uncalibrated ruler. Important: they already paid cost "我自编了尺子". So we should not invent thresholds without calibration. Instead say use paired A/B and pre-register non-inferiority margins. But they ask executable criteria. We can say "阈值先由基线分布定：取当前系统在冻结集上的 p50；改动后要求非劣 margin ≤2pp/≤5pp". But that's still self-made? We can ground in paired comparison. Maybe criteria: "同一冻结集配对比较；不接受无配对的历史比较." Good.

Need formulate thresholds as defaults but require calibration against authoritative sources if available. For Q2, "判决用配对差异，不用绝对分". Example:
- 检索维度：同一查询集，旧 vs 新；接受条件：正确记忆命中率下降 ≤2pp，且自动加载字节下降 ≥50%。 If no authoritative threshold, use non-inferiority margin 2pp based on binomial CI? Could be self-made. But it's a decision rule. We can say "先记录基线；阈值 = 业务可接受的最大退化，需你显式设定；默认 2pp/5pp 只是起点，必须写进配置." But user wants direct. Maybe acceptable.

Need maybe include commands? Could include pseudocode:
`python eval_retrieval.py --queries frozen.jsonl --index A --index B --topk 5 --json baseline.json`
`python replay.py --scenario old_anchor --scenario fixed_handoff --ages 5,20,50 --json replay.json`
`python scan_memory.py --check frontmatter --check active_conflict --check near_dup --out report.json`
`python measure_context.py --session-start --log loaded_bytes.jsonl`
`python bench_startup.py --n 20 --percentile p95`

Need maybe mention "别拿字节当上下文税；先算 token". Add Q3. Auto-load bytes not tokens; 64KB may be 16k tokens? Depends. Need measure tokens. Add.

Need maybe mention "启动钩子输出被截成 2KB" if host truncates first 2KB, the hook generation still costs 3.6s and may produce huge logs. If the first 2KB is arbitrary, it's not "clearing stale"; it's silent truncation. Need log `hook_truncated=true` and include hash of full output, first 2KB, dropped bytes. If critical info after 2KB, failure. Criterion: `required_hook_fact_recall@2KB` on frozen starts = 100%; if <100%, fix hook or disable. Good.

Need maybe answer Q3 "漏了什么" with maybe "你没量命中率/误报率/回滚率". Include:
- Context Rot dimensions include distractors; your auto-load index is a distractor generator. Need measure.
- Token budget vs bytes. 
- Retrieval precision/recall, not just size.
- Authority and supersedes; stale content can be retrieved. 
- Truncation silent. 
- Backup files in retrieval. 
- Startup hook output generation time vs context insertion. 
- No frozen eval/regression suite. 
- No log of which memory was used in each turn. 
- No cost of user attention: approvals, manual corrections. 
- No data lifecycle: archive, TTL, delete, encryption? 
- No concurrency? single user but multiple sessions? 
- No failure modes: corrupted index, missing front matter, duplicate IDs.
- No "token-aware" context management: host may have context awareness, but your local system doesn't know available tokens? 
- No "what if handoff pointer points to archived file not found" handling. 
- No "versioning of hooks/guards" maybe.

Need maybe "Q5 for false condition" include "If old append anchor actually had better recall and rework lower despite bigger context, then M2 wrong." "If startup hook truncation never drops required info and full output not needed, then M3 worry is low." "If long index auto-load is irrelevant because model ignores it, then compressing may not improve; but it still costs tokens/time." "If product doc's context editing only for tool calls, your truncation isn't that."

Need maybe mention "Context Rot evidence is about model performance, not guard mechanisms; your guards can still be all green while model degrades." Good.

Need maybe final "取舍": 
- Keep M2 change, but mark as hypothesis; add replay.
- Treat M3 as bug: replace silent truncation with logged bounded hook; archive .bak/old anchors out of auto-load/retrieval; compress index after conflict scan.
- M1: use as reason to build task evals, not to distrust all "green".

Need ensure no long推理. We can write in Chinese with bullets/tables. Oververbosity 5. Should be maybe 1500-2500 Chinese chars? But user asks detailed. We can do ~2000-3000. Need balance. They said ⛔ 不要长篇推理. So concise tables.

Let's draft.

Potential final structure:

结论先行:
- M1：半对。方向对，等价错。
- M2：半错。你的改动符合一般原则，但"官方印证"不成立；厂商文档是产品说明，不是对你场景的证据。
- M3：半错。截断≠context editing；旧文件是否污染取决于是否自动加载/被检索命中；长索引自动加载是真实税。
- 取舍：M2保留但降级为假设；M3把截断当静默降级修；M1用作建任务级评测，不用来否定守卫。

复核证据:
- ① 你读对：needle 基准太简单，受控下输入变长会不均下降，真实可能更复杂。你读错/过度：它不是"所有长上下文必然坏"；你的"机制全绿"不是 needle 满分，守卫测合规，不测模型取回/推理。 
- ② 你摘基本对。但它是厂商产品说明，不是独立验证；context editing 清工具调用/结果并保留对话流，不是任意头截断；memory tool 是模型 CRUD 专用目录，不是手工 handoff+归档。不能当实践印证。

Q2 table with dimensions. Need include thresholds. Let's craft table with columns: 维度 | 套用 | 可复跑判据. Use "配对旧/新，冻结集；默认非劣 margin 2pp/5pp，先写配置。" 
1 针-问题相似度: 30记忆×3查询; exact/paraphrase/domain recall@5. Accept: exact不降，paraphrase ≥80 或旧基线+?; 
2 干扰项: 注入 0/10/50/100 同域无关记忆; recall@5下降≤5pp, false acceptance=0. 
3 针-文档相似度: scan same domain+key active>1, body sim>0.8; active_conflict_count=0, near_dup_pairs=0. 
4 文档结构: A/B compact vs verbose index; auto-load bytes降≥50%, recall@5降≤2pp. 
5 长对话记忆: replay 20 tasks, ages 5/20/50; old fact recall不降>5pp, false claims不增, handoff bytes/turn≤4KB且不随轮次增.
Maybe also "位置/顺序": shuffle auto-load order; critical recall drop≤5pp. But not listed? It listed document structure. Could add as missed.

Q3 漏了什么:
- 未测 token；bytes≠tokens。
- 未测检索 P/R；只测存储/加载。
- 静默截断；需要日志和 required_fact_recall@2KB。
- .bak/旧锚点是否进检索；需要排除或 status=archived。
- 权威/过期/冲突；无 authority/supersedes。
- 无冻结回放集和人工修正计数。
- 启动钩子生成 218KB 但只用 2KB，生成时间浪费且可能丢信息。
- 索引 276B/行是段落；先拆字段，不是压缩文本。
- 无失败模式：pointer missing, archive missing, front matter missing.
- 无回滚/备份策略.

Q4 order table:
0. 插入：冻结回放+日志. 数：`unlogged_context_events=0`；20 frozen tasks.
① front matter+conflict gate. 数：`active_conflict_count` baseline→0.
② duplicate criteria scanner. 数：`duplicate_criteria_pairs`→0.
③ compress auto-load index. 数：`auto_load_bytes/session` 64.1KB→≤16KB; guard recall@5≤2pp drop.
④ startup time. 数：`p95_startup_ms` 3600→≤1500; guard required_hook_fact_recall@2KB=100%.
Verdict: 顺序大方向对；但①前必须加0；③之前必须有检索基线；④最后。 If must not add 0, ①>②>③>④.

Q5 falsifiers:
- M1 false if paired same-info A/B shows no drop and no task errors.
- M2 false if fixed handoff reduces old fact recall >5pp or increases corrections/hallucinations; revert.
- M3 false if .bak/old anchors never retrieved and long index doesn't affect task; or if truncation loses required facts >0 then "已清" is wrong.
- ① false if active_conflict_count=0 and errors not conflict-related.
- ② false if duplicates don't affect decisions; scanner finds none.
- ③ false if compression drops recall >2pp or rework increases.
- ④ false if 3.6s not user-perceived and p95 after ③ <1.5s? Actually if already acceptable, not priority.
- Official doc transfer false if local replay shows no benefit.

Need maybe "Q1 direct answer": 
Q1: M1 不是营销证据，但你把机制全绿等价于简单基准满分，过度。M2/M3 是把产品说明当印证。取舍：厂商文档只作设计线索；你的 M2 改动保留但需本地 A/B；M3 截断按静默降级处理。

Need maybe mention "M3: 旧 .bak、190块旧锚点、124行索引 是否被清？" For old anchors: if not loaded, not context tax; if retrievable, it's retrieval pollution. Long index auto-loaded: yes context tax. .bak: if scanner includes .bak, yes; otherwise disk stale.

Need final. Ensure no long推理. Use markdown.

Let's compose final in Chinese. Use tables. Keep direct. Need no "推理" too long. 

Potential final answer:

> 结论：M1 半对；M2 半错；M3 半错。厂商文档不能当实践印证。

Then details.

Let's ensure "Q2 可复跑判据" includes scripts. Maybe include commands in code? Might be overkill but useful. We can include generic filenames.

Need "可复跑的数" maybe specify `metrics.json`. Good.

Let's write.
