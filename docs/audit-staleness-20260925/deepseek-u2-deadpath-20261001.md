# DeepSeek 咨询（2026-10-01）：一条「死路径 + 死配置」账本条目怎么处置

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 触发条件：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」。

## 我的提问（全文）

> 你是资深软件架构 / 风控系统审计专家。**只给判断与可执行形状**，⛔ 不复述背景、⛔ 不泛泛而谈。
> 
> 【场景】单人维护、长期自动运行的**纸面交易研究系统**。有一个**风控类**，其中一个门禁函数
> `check_trade()` 实现 **5 条规则**（日内交易数上限 / ST 股排除 / 组合回撤熔断 / 单票仓位上限 / 板块集中度上限）。
> 它**在生产路径上零调用者**（实测：全仓仅本文件与测试引用）。
> 另有一份**风控配置文件**（一组阈值），**在生产路径上零加载器**（实测：带"profile"参数调用配置加载器的地方，
> 全仓只有一处，而那处位于类文档串的用法示例里）。
> 
> 【关键实测】这个类的那 5 条规则，在生产侧**各自都有另一套在跑的实现**：
> · 日内上限 → 一个独立的"频率引擎"模块（主循环里实例化 + 每笔成交后记数；实测活）
> · ST 排除 → 主循环自己的辅助函数（而且比原类更强：它从库里取真实的 ST 标志）
> · 回撤熔断 → 主循环**内联重写**了一遍（带注释「原类规则#3，本处此前缺」）
> · 板块集中度 → 主循环**内联重写**了一遍（注释「原类规则#5」）
> · 单票上限 → 策略层参数（注释逐字「单仓上限」）
> ⚠ 并且：其中**两个数值**（回撤阈值、板块阈值）被主循环**抄成了字面量常量**，
>    而此前一次已裁决的处置是「**加一条断言两侧相等**，⛔ 不碰交易路径」——那条断言已实现并有喂靶自证。
> ⚠ 这些平行实现**不是等价**的：它们各自有自己的取值/分档（如日内上限在主循环是硬编码 5、
>    在频率引擎是按市场状态 10/5/2 分档、在配置里按账户 20/20）。
> 
> 【账本那一条现在这么写着】标题「风控死路径 + 死配置」；严重度标「🔴 **架构级**」；
> 状态格「**待用户裁**（建议**改注释/接线**，不是改逻辑）」。
> 【授权现状】人类长期授权：凡裁决/设计类 ⇒ 先分析 → 问顾问 → 深度思考 → **决策最优后执行到底**。
> 
> 【我的分析（请批判）】
> ① **⛔ 我判「不接线」**。理由：接线会让这 5 条规则各自**再多一个实现**（变成第二事实源），
>    而这正是本项目反复踩的那一类缺陷；且主循环那两处内联就是**为了绕开这个死类**才写的。
> ② **我判这条的严重度写错了**：它**不是「缺」**（五条规则全都在跑），而是「**冗余/沉积**」。
>    原格的「🔴 架构级」把「冗余」写成了「缺口」，会把人引向"去接线"这个**错的动作**。
> ③ **我判真正的隐患是另一个**：那份**死配置**是一个**持续造缺陷的陷阱** ——
>    任何想改风控阈值的人，第一直觉都是去改那份配置文件，而**改了什么也不会发生**（因为零加载器）。
>    ⚠ 且挡住它的只是一个**默认值**（主循环抄的那几个数恰好与配置相等），而这个默认**没有任何判据保护**。
>    ⇒ 我要处置的是**这个陷阱**，⛔ 不是那个类。
> 
> 【请判】
> **Q1.** 我的 ①②③ 哪一条错？⚠ 特别请判：我是不是有**把「平行实现」当「等价实现」**、
> 从而把一条真的缺口说成冗余的风险？请给一条**能证伪**我的判据。
> 
> **Q2.** 针对 ③ 那个「死配置陷阱」，请给**最小落地形状**，并排序。候选：
> 　(a) 在配置文件顶部加一句注释「本文件在生产无加载器」；
> 　(b) 在**那个类**的文档串里写「本类当前生产零调用 + 五条规则各在何处活着」；
> 　(c) 加一条**模块内自带**的测试：断言"这份配置在生产无加载器"——⚠ 但它会在有人**正当**接线时变红；
> 　(d) 加一条测试：断言"若有人接线，两侧阈值必须相等"（与已有那条断言的关系？）；
> 　(e) 只改账本格，⛔ 不碰代码/配置。
> ⚠ 我被告知：⛔ **不许新增任何跑在自动通路上的仓级闸门**；但**模块同址自带**的自证测试是允许的。
> ⚠ 也请判：(a)(b) 这类**纯注释**，会不会是「改了字 ≠ 拔掉了陷阱」（下一个人照样不看注释）？
> 请给一条**不依赖"人会读注释"**的形状（若有）。
> 
> **Q3.** 这条账本的**首标记**该怎么办？它现在标「待用户裁」。我的判断是：
> 「接线」那一半**已被我判为不做并写明理由**（=处理完毕），「只改格」那一半**无授权代价**
> ⇒ 可以**改格并翻标记**。⚠ 但请批判：我是不是在**用「我判了」冒充「用户裁了」**？
> 请给一条判别式，区分「这条真的还需要用户点头」与「它只是在等一个我已经能做的处置」。
> 
> ## 输出要求
> 每问一段：先**结论**，再**一句话理由**，最后**可复跑的判据**。
> ⛔ 不写"建议咨询专业人士"；⚠ 全文 **1200 字以内**。

### 结论（`content`）

Q1 结论：①对；②错；③方向对但“无判据保护”不实。理由：五条只是同名平行实现，取值/分档/数据源不同，故不是冗余而是分裂事实源；且已有两侧相等断言至少保护回撤、板块两值。判据：逐项改配置阈值跑测试；回撤/板块应红，若也绿则你“无保护”成立；再对五条建条件矩阵（市场状态、账户、ST真值、板块权重），比较生产实现与死类 `accept/reject`，任一格不同即证伪“等价/纯冗余”。已知日内 `10/5/2 vs 5 vs 20/20` 已证伪。

Q2 结论：首选“物理降级死配置 + 同址自证”；排序：物理降级+(c) > (c) > (d) > (b) > (a) > (e)。理由：纯注释不拔陷阱；唯一不依赖人读注释的是让生产配置命名空间没有它，并用测试锁“生产零引用”。落地：1 将死配置移出生产配置目录，如 `tests/fixtures/risk_profile.dead.yaml`；2 同址 pytest 静态扫描生产源码，断言无对该路径/profile 的生产加载；若未来正当接线则红，强制同步更新测试；3 (d) 作为升级：若接线，断言五条 effective 阈值等于配置；现有两常量断言只是 d 的局部特例，当前五条非等价，d 不可先落地；4 (a)(b) 仅辅助，(e) 不拔。

Q3 结论：可翻“不接线”子项，但不应整条静默关闭；应改“部分处置：不接线已裁，死配置已降级；阈值分裂另立待裁”。理由：移死配置/加测试不改变生产行为，授权内可做；但在 `10/5/2、5、20/20` 中选权威值会改变风控决策，须用户点头。判据：diff 只触测试/文档/非生产配置/账本，且生产决策快照不变、无新增生产调用，则可翻“已处置”；若需改任一生产阈值、调用链或选择事实源，则保持待裁。你确有“我判了”冒充“用户裁了”的风险，若把非等价阈值一起关掉就是冒充。

### 推理链（`reasoning_content`）

We need answer in Chinese, concise. Need be architecture/risk audit expert. Need judge Q1 Q2 Q3. Must output each question: conclusion, one-sentence reason, reproducible criterion. Under 1200 chars? They said 1200 字以内. Need comply. We need carefully analyze.

We need answer in Chinese. We need not recap background. We need only judgment and executable shapes. Need批判 user's analysis.

Key facts: check_trade dead, config dead. 5 rules have live parallel implementations. Not equivalent: different values/buckets. Existing assertion protects two copied numeric constants? Actually "两个数值（回撤阈值、板块阈值）被主循环抄成字面量常量，而此前裁决 ... 加一条断言两侧相等...已实现并有喂靶自证." So assertion ensures main loop literals equal config values? likely assert literal equals config threshold. But config has no loader? How assert? Maybe test loads config and compares constants. It doesn't connect production. It protects equality between config and inline constants, thereby default equivalence for those two only. Other rules differ (frequency engine buckets, ST stronger, single position strategy param).

Q1: Are ①②③ wrong? Specifically risk of treating parallel implementations as equivalent and thus calling real gap redundant. Need assess. User says not wiring. I think likely correct not to wire? But Q1 asks which of ①②③ is wrong, especially whether I mistake parallel as equivalent. Need provide falsifiable criterion. Let's examine.

① "不接线": Probably correct. Wiring dead check_trade to production would add another implementation, second source. But maybe not wiring is wrong? Need think: The dead class has 5 rules; live implementations are scattered and not equivalent. Is it a real gap? There are two possible issues:
- If the dead class is intended as canonical risk control but not used, and live implementations differ, then there's no single source of truth. Not "缺" because rules run, but inconsistent thresholds across components. That's a gap in governance/invariant (which threshold is authoritative). However, the specific dead class is not needed. Wiring it would override/double enforce with different values, causing conflicts. So ① likely correct.
- ② "不是缺，是冗余/沉积": Partly wrong. It's not mere redundancy; it's divergent duplicate logic. The dead class is redundant, but the live parallel implementations are not equivalent. There is a real defect: inconsistent risk thresholds across implementations, lack of single source. The "dead class" itself is sediment, but the situation is a gap: no authoritative mapping/invariants for all five rules. Also配置 is dead, so values in config may not govern.
- ③ "真正隐患是死配置陷阱": Correct, but maybe incomplete. The trap is not only config but divergent thresholds. Also the existing equality assertion only covers two thresholds, not all rules. Need dispose config trap without adding production gates. Could convert config file to non-authoritative? But cannot touch trading path. Minimal shapes: rename/move config? Maybe not. Need give minimal landing shape and sort candidates.

Q1 falsifiable criterion: For each rule, build a table: (rule, live implementation, value source, effective value under conditions, config/class value). Then run scenario tests or static extraction: If any same input leads to different decisions between live and dead/config, then "等价" is false and it's a real gap. Specifically use a scenario where frequency engine under market state gives 2/5/10 vs main loop hardcoded 5 vs config 20/20. That proves non-equivalence. If all five produce identical decisions across representative input matrix, then redundancy. Since we know divergent, user's ② wrong if he calls merely冗余. ① still okay. ③ okay.

Need answer Q1 conclusion: ①对，②错一半，③对但不完整. Specifically you are at risk of把平行实现当等价. Because "五条规则全都在跑" does not imply same rule. Falsifiable判据: 对每条规则，取生产实际入参，分别跑 live 与 dead/config，比较 accept/reject; 若存在同输入不同结论/不同阈值，则不是冗余而是分裂事实源. Example market state bucket 10/5/2 vs hardcoded 5 vs config 20/20 yields different. If no divergence in exhaustive boundary matrix, then redundancy. That is runnable.

Q2: Minimal shape for dead config trap, order. Candidates:
(a) comment top "no loader" — weak, not rely.
(b) docstring in class — weak, not rely.
(c) test asserts no production loader — dangerous because legitimate wiring turns red. But maybe useful as tripwire? They forbid new production gates, module-local self-proof tests allowed. However if someone legitimately wires, test red and forces update. Is that bad? It's a "test" asserting no loader, which is negative invariant. It would be obsolete upon correct wiring. But if someone wires correctly, test red; they must remove/update test. That's acceptable? But it may discourage wiring? Need sort.
(d) test asserts if someone wires, thresholds equal. Relationship with existing assertion: existing asserts inline literals equal config for two values; d would generalize to loader wiring? But if config dead, how assert "if wired"? Static test: search for calls to config loader with profile? Assert if production path references profile, then all five thresholds match canonical? Hard to implement. But it's more correct invariant: no生产 wiring unless values unified. It doesn't fail on legitimate wiring if values match. But implementing all five threshold equality is nontrivial because live implementations scattered and non-equivalent. It may be overkill. Minimal: add module-local test that reads config and asserts it is not loaded anywhere in production; plus test that if any production module references config, then it must also import a single canonical constants module? Hmm.

User asks "针对③死配置陷阱，给最小落地形状，并排序。候选 (a)-(e)." Need decide. Also judge whether pure comments are "改了字 ≠ 拔掉陷阱"; give shape not relying on humans reading comments if any.

We need propose minimal shape. Since cannot add production gates. Module-local self-proof tests allowed. We can make trap impossible by changing file name/location? But that touches config, not trading path. Maybe rename config file to `risk_profile.unused.toml` or move to `_dead/`? But if someone wants to edit risk thresholds, they'd see file name? Still comment. Better: put a sentinel at top? Could make config file non-loadable? But if someone tries to load, fails? But we cannot break legitimate future wiring. We want prevent silent no-op. Minimal: Add a module-local test that fails if the config file is referenced by production loader? Wait that is (c). But if someone legitimately wires, test red. That's actually good: forces them to consciously update the test and address thresholds. But user says c will turn red on legitimate wiring. That's not necessarily bad; it's a tripwire. But if the goal is not to prevent wiring, maybe (d) better: test asserts if config is loaded in production, then all effective thresholds equal config values. That turns silent edit into red unless unified. But existing code has divergent values, so d would fail if someone wires without unifying. That's correct. But d is more complex.

Maybe minimal shape:
1. Add a module-local test in risk config directory: `test_config_is_not_production_authority` that statically scans production source for config loader with profile. If found, skip? Hmm.
2. Better: "将死配置降级为非权威样本": rename file to `risk_profile.dead.yaml` and add a top-level field `_authority: none`? But if loader ignores unknown field? It might still load. The trap is someone edits values expecting effect. If file name says dead and no loader, still humans may ignore. But non-human safeguard: a test that fails if file mtime changes? No.

Could use filesystem permissions? Make config read-only? Not enough.

Could add a CI/test that fails if any production file references the config path. This is (c). It doesn't rely on humans reading comments. It turns red on legitimate wiring, which is the point: wiring must be accompanied by removing this tripwire and handling thresholds. Minimal and executable. Sort: (c) first, then (d) as upgrade, then (b), (a), (e). But Q says "并排序". Need order candidates. I think:
1) (c) 模块同址测试: 断言生产路径无 profile 加载器/无本配置路径引用。这是唯一不依赖人读注释的自动陷阱. But caveat: it will red on legitimate wiring; that's desired, forces conscious change. However if we want not block legitimate wiring, combine with (d): if wiring exists, assert thresholds canonical. But since current live parallel not equivalent, d would fail. So c is minimal now. But c might be too negative: it enforces "must not wire" which contradicts if future decision changes. But can update test. It's a tripwire, not production gate.
2) (d) 若接线则两侧阈值相等 (expand existing assertion to all five? But cannot until live implementations unified). Existing assertion covers two. d is a generalization; but not minimal due to five-rule mapping.
3) (b) 类文档串写清死亡/活路径. Helps humans but not enforceable.
4) (a) 配置顶注释. Same weak.
5) (e) 只改账本. No trap removal.

But maybe the best minimal shape is not (c) alone but "模块同址自带一个 pytest：静态扫描生产代码里对配置文件的引用；若引用存在，则断言所有风控阈值的 effective source 等于该配置。若尚未建立统一映射，则先只允许白名单等式（回撤/板块）." Hmm.

Need answer "a/b pure comments: yes, changed text not pull trap; next person won't read. Non-comment shape: a test that reads the filesystem/static scan and fails when config is referenced but values are not authoritative, or when config file changes without corresponding production constant changes. But if no loader, how detect config changes? A test can hash config and production constants? Existing assertion already compares two constants. To protect all, add module-local test that parses config and compares against live effective thresholds? But live thresholds scattered and non-equivalent. It would fail, revealing divergence. But that might be desired? It might be too heavy.

Maybe propose "把配置降级为只读 fixture": move from `config/risk_profile.yml` to `tests/fixtures/risk_profile.dead.yml` and delete production config path. Then anyone editing production config won't find it. But if production code expects path? It has zero loader, so safe. This is a code/config change but not trading path. This makes trap physically outside production config directory. Minimal? It touches file location. If someone wants to change risk, they look in config dir, not tests/fixtures. But they might still find. This doesn't rely on comments. Could be best. But is it allowed? They said "⛔ 不碰交易路径"; moving dead config is not trading path. Could do. But if config loader in future expects path, they must move it back. That's okay. The trap is removed: there is no production config file to edit. This is stronger than comment. Candidate not listed. They ask if any non-comment shape. Yes: relocate/rename the dead config out of production config namespace (e.g., `tests/fixtures/risk_profile.dead.yaml`) and add a module-local test that asserts no production file references that path. This is (c)+(rename). It doesn't rely on reading comments. But it's more than minimal? It's executable and static.

Alternatively, mark it with `.unused` extension so loader won't pick by glob? If loader by explicit path, still. But no loader. Renaming to `risk_profile.yaml.dead` ensures accidental config glob won't load? But future explicit loader can. Move to tests.

Need consider "不许新增任何跑在自动通路上的仓级闸门；但模块同址自带的自证测试是允许的." So a test is allowed. We can propose module-local test in the same directory as the dead config? It asserts "no production source references this config path." That is (c). If someone wires legitimately, it fails and they must update test. That's okay. But to not rely on comments, c is enough. But if someone edits config, test still passes because no loader. The trap remains: they edit values, nothing happens. The test doesn't fail on editing dead config. It only fails if someone wires. It doesn't prevent the first intuitive edit. To prevent editing dead config, we need make it not look like production config. Move/rename. So shape: move dead config to test fixture / archive dir and delete from config namespace. Then test asserts production config path has no file? Or asserts no production loader references it. That prevents intuitive edit because production config dir doesn't contain it. If someone edits fixture, it's clearly fixture. Still maybe human reads path. But less trap.

Could also add a wrapper file in original location? No, that would be a production file but no loader. Not helpful.

Maybe best minimal: (1) 移动/改名死配置到 `tests/fixtures/risk_profile.dead.yaml`（或 `.unused`），并在原目录留一个空 README? But no, comments weak. (2) 模块同址测试：断言生产源码中没有任何 `load(..., profile=...)` 引用该路径；若未来接线，测试红，强制更新测试与阈值统一。 (3) 保留已有断言，扩展到所有已抄常量？ But not all.

Need answer Q2 sorted:
- 首选：**物理降级 + 同址自证**：把死配置移出生产配置命名空间（如 `tests/fixtures/risk_profile.dead.yaml`），同目录测试静态扫描生产代码无引用；若未来引用则红，要求同步更新测试。这是不依赖人读注释的最小形状。
- 次选：(c) 单用，即测试断言生产无加载器；缺点是仍留原路径，改值无效果。
- 再次：(d) 接线时阈值相等；应作为 c 的升级，不是现在，因为五条平行实现未统一，d 会立即暴露分裂但需要大改。
- (b)(a) 只作辅助，不单用。
- (e) 仅账本，不拔陷阱。

Maybe mention existing assertion relation: 已有断言是 d 的一个局部特例（两个数值）；d 要扩展成全五条，但当前不可落地，因为五条来源不同且非等价。先做 c/物理降级，等统一事实源后再做 d。

Q3: Ledger first mark. Current "待用户裁"; user thinks 接线 half done by him, 只改格 no authorization cost -> can change and flip. Asked: am I using "I judged" as "user adjudicated"? Need give criterion distinguishing truly needs user nod vs just waiting for action I can do.

Need determine: Should he flip? The decision "不接线" is a design decision? It affects architecture/risk? Human long authorization: "凡裁决/设计类 ⇒ 先分析 → 问顾问 → 深度思考 → 决策最优后执行到底." So he is authorized to make design decisions after process. So can flip? But maybe "待用户裁" because it involves trade path? But not touching trade path. If he decides no wiring and only ledger/comment/test, that's within authorization. However if there's actual risk threshold divergence, maybe need user attention? The Q asks: is he using "我判了" to impersonate "用户裁了"? Need criterion. If the action is reversible, non-production, no threshold change, no trading behavior, then no user nod required; flip to "已处置/不接线 + 陷阱已降级". If action would change production behavior, risk limits, or require choosing authoritative thresholds among divergent values, then needs user. Since he is not changing production, not choosing one of 10/5/2 vs 5 vs 20, then no user nod needed. But maybe "不接线" is an architecture decision with long-term consequence. Under authorization, he can decide. But if it changes ledger severity from architecture to redundancy, maybe user? Hmm.

Need answer Q3 conclusion: 可以翻，但要把"待用户裁"改成"已裁：不接线；处置=拔死配置陷阱"，并注明所依赖判据。你确实有把"我判了"冒充"用户裁了"的风险，但只要裁决范围被授权且不改变生产行为，就不是冒充。判别式: 若处置会改变生产交易/风控的 accept/reject、阈值、或需要在多个非等价实现中择一作为权威，则需要用户点头；若仅消除静默陷阱/文档/测试且不触碰交易路径，则你已能执行并翻标记。可复跑判据: diff 只涉及非生产路径/测试/文档/账本；运行回测/生产决策快照不变；未新增生产调用。 Then flip.

But if the real issue is threshold divergence and no single source, maybe that needs user to choose authoritative values. User's Q2 maybe should not just拔陷阱; maybe also ledger should record "分裂事实源" as separate item needing user? Hmm. In Q1, I may say ② wrong: it's not just redundancy, it's divergence. Therefore the true issue includes choosing authoritative thresholds. That may require user. So Q3: "不接线" can be your decision, but "阈值分裂" cannot be silently closed; it may need user to decide which values are canonical or at least record as separate open item. So maybe current ledger can be split:
- 死类/死配置：处置=不接线、降级死配置、加自证；可翻。
- 平行实现非等价/阈值分裂：这是新/剩余风险，严重度? Maybe 🟠/🔴? Needs user/owner to set canonical thresholds? At least not fully closed.
But Q3 only asks this ledger's首标记. Maybe answer: 不能直接整条翻成完成，因为你的②若错，则这条不只是冗余，还含"阈值分裂"未裁。可翻"接线"子项，但整条首标记应改为"部分处置：不接线已裁；阈值分裂待裁/或另立新条". Discriminant: if closure requires choosing among non-equivalent live values, needs user; if only removing dead artifacts, no.

Need align with Q1. If Q1 says ② wrong, then Q3 likely: cannot just flip to closed; because real gap remains. But user asks "这条账本的首标记怎么办？它现在标待用户裁。我的判断是：接线那一半已被我判为不做并写明理由（=处理完毕），只改格那一半无授权代价 ⇒ 可以改格并翻标记。批判：我是不是在用「我判了」冒充「用户裁了」？" We can say: 翻标记可以，但不是翻成"已关闭"，而是翻成"已裁：不接线；已降级死配置；另立/保留阈值分裂为待裁". If the ledger item is specifically "风控死路径 + 死配置", then maybe closing it is okay. But if the ledger item's severity is architecture-level due to dead path, and you reclassify as redundancy, but you discovered divergence. The ledger content may need update to reflect true risk. So maybe flip to "已处置（不接线+降级死配置），但账本需拆出新条：阈值分裂". Need be precise.

Need satisfy output format: each question: conclusion, one-sentence reason, reproducible criterion. Total under 1200 Chinese chars. Need be concise. We can use bullet. Need maybe 1000-1200 chars. We have to include all. Let's draft.

Need ensure "只给判断与可执行形状" no background. No "建议咨询". Under 1200 字. Chinese characters count. Need maybe ~1100. Let's compose.

Q1:
结论：①对；②错；③对但不完整。风险真实存在：你把“规则都在跑”当成了“规则等价”，但三条证据已证非等价。
理由：同名的五条规则在取值/分档/数据源上不同，所以不是冗余，是分裂事实源；死类只是沉积，死配置只是陷阱，真正缺口是“无权威阈值”。
可复跑判据：对每条规则建 5×条件矩阵（市场状态、账户、ST 真值、板块权重），分别喂生产实现与死类/配置，比较 accept/reject 和触发阈值。若任一格不同，则“等价/纯冗余”被证伪。已知日内 10/5/2 vs 5 vs 20/20 即可证伪。

Q2:
结论：首选“物理降级死配置 + 同址自证”，排序：物理降级+(c) > (c) > (d) > (b) > (a) > (e)。
理由：纯注释不拔陷阱，唯一不依赖人读注释的是让生产配置命名空间里没有这份文件，并用测试锁住“生产零引用”。
可复跑判据/形状：
1. 把死配置移出生产配置目录，改名如 `tests/fixtures/risk_profile.dead.yaml`；原生产配置路径不存在该文件。
2. 在模块同址加 pytest：静态扫描生产源码，断言不存在对本配置路径/profile 的生产加载；若未来正当接线，测试红，强制同步更新测试。
3. (d) 作为升级：若存在接线，则断言五条 effective 阈值等于配置；现有“两常量相等”是 d 的局部特例。当前五条非等价，d 不可先落地。
4. (a)(b) 只辅助；单用等于改字不拔陷阱。(e) 不拔。
Maybe mention no new production gate.

Q3:
结论：可翻“不接线”子项，但不应整条静默关闭；应拆出“阈值分裂”另立/保留待裁。你有用“我判了”冒充“用户裁了”的风险，若把非等价阈值也一起关掉就是冒充。
理由：不接线/移死配置/加测试不改变生产行为，授权内可做；在 10/5/2、5、20/20 中选权威值会改变风控 accept/reject，必须用户点头。
可复跑判据：diff 若只触测试/文档/非生产配置/账本，且生产决策快照不变、无新增生产调用，则可翻“已处置”；若需改任一生产阈值、调用链或选择事实源，则保持“待用户裁/待裁”。 首标记建议改“部分处置：不接线已裁，死配置已降级；阈值分裂待裁”。

Need maybe address Q1 "哪一条错" explicitly: ②错. ①③ not错? But ③ incomplete. Also if ② wrong, maybe ①? I think ① correct. Need maybe mention "不接线" still对, but because live非等价，接线会导致双闸门/冲突. Good.

Need maybe mention "能证伪我的判据" for Q1. Done.

Need check word count. Let's count roughly. Chinese chars maybe 1100. We need under 1200. We can tighten. Also output requirement: each question paragraph: first conclusion, then one-sentence reason, then criterion. We can format with labels.

Let's ensure no extra background. Good.

Potential issue: "物理降级" not among candidates. They asked "候选 (a)-(e)" and "若有非注释形状". Good.

Need maybe mention "模块同址自带的自证测试" allowed. We propose static scan test. Good.

Need maybe say (c) "断言生产无加载器" might red on legitimate wiring; but that's not bug, it's tripwire. However if future wiring is correct, they must update test. That's acceptable. But if they wire, red; they can modify test. This is not production gate. Good.

Need maybe mention existing assertion relation: d extends existing two-threshold equality to all five. Existing assertion only protects two copied constants from drift; it doesn't protect config trap because no loader; it does make those two silent edits fail? Wait if someone edits config, existing assertion compares inline literal to config, so it would fail! Wait important. Earlier: "两个数值（回撤阈值、板块阈值）被主循环抄成字面量常量，而此前一次已裁决的处置是「加一条断言两侧相等」... 已实现并有喂靶自证." That means if someone changes config for those two, assertion fails, alerting that inline constant differs. So for those two, editing dead config does not silently do nothing; it causes test failure. But for other three? Frequency engine buckets vs config account 20/20; ST stronger; single position strategy param. Existing assertion only covers two. So dead config trap is partially protected for two values. The user's claim "挡住它的只是一个默认值，而这个默认没有任何判据保护" is false for two values. Need mention in Q1/Q2? Important. The user's analysis ③ says "挡住它的只是一个默认值（主循环抄的那几个数恰好与配置相等），而这个默认没有任何判据保护." But fact says an assertion exists for two values. So ③ is partially wrong: there is a判据 for two of them. Need incorporate. Good catch.

Q1 asks which of ①②③ wrong. ③ maybe wrong in saying no判据保护; actually two are protected by existing assertion. But still true there is trap for other values. Need say ③方向对，事实错一半：已有断言保护回撤/板块两值，非全无；但其他三值/分档仍无保护. This is important. Let's adjust.

So Q1 conclusion: ①对；②错；③方向对但事实不完整/部分错. "没有任何判据保护" 错：已实现两侧相等断言覆盖两个数值。但配置整体仍是陷阱，因为五条非等价且只护两个。

Falsifiable criterion: compare config edits: change each threshold in config; run tests. For回撤/板块，应红（已有断言）；若也绿，则你的"无保护"成立? Actually existing assertion should red. For日内/单票/ST，若测试全绿且生产无变化，则陷阱实存. This is a very concrete criterion. Great.

Q2 minimal shape: Since existing assertion covers two, we need cover the rest without production gate. Physical downgrade + tests. Maybe also extend existing equality to all? But not possible due non-equivalence. So physical downgrade is best. Also add test: for each config key, either assert a production reference/effective mapping or assert file is not in production config namespace. Hmm.

Maybe create a "dead config manifest" test: if config file exists in production config dir, every key must be referenced by a production loader or have an equality assertion to live constant. If not, fail. That would force moving dead config or wiring. But that's a repo-level test? Module-local allowed? It might be仓级. They said不许新增任何跑在自动通路上的仓级闸门；但模块同址自带的自证测试 allowed. A test in same config module is okay. It can scan only this config. This is a good shape: a module-local test asserts "本配置每个阈值要么有生产加载器，要么有等式断言；否则视为死配置，必须移出生产配置目录." But if no loader and no assertion for three, it fails until moved. After moving, it can pass. This doesn't rely on comments. But maybe too complex.

Need answer Q2 with minimal落地形状 and排序. Let's propose:
1. 物理降级：把死配置移到 `tests/fixtures/` 或改名 `.dead`，生产配置目录不再有它。
2. 同址 pytest：扫描生产源码，断言无生产路径引用该文件；若未来引用，红，要求同时补 d。
3. 对仍留配置键，若在主循环有字面量，扩展已有等式断言到所有抄写常量；但当前五条非等价，只能对已抄两值，其余三值先不建等式，避免假等价。
4. (a)(b) 辅助注释；(e) 仅账本。

This is executable.

Q3: With this, can flip? Since Q1 reveals threshold divergence. The ledger item "风控死路径+死配置" can be partially closed. But threshold divergence is separate. Maybe answer: 首标记不能整条翻"已关闭"；应改"部分处置：不接线已裁；死配置已降级；另立阈值分裂待裁". Because choosing authoritative values needs user. That seems robust.

Need ensure final under 1200 chars. Let's write in Chinese with sections. Use semicolons. Let's count approximate.

Draft:

Q1 结论：①对；②错；③方向对但“无判据保护”不实。理由：五条只是同名平行实现，取值/分档/数据源不同，故不是冗余而是分裂事实源；且已有两侧相等断言至少保护回撤、板块两值。判据：逐项改配置文件阈值跑测试；回撤/板块应红，若也绿则你“无保护”成立；再对五条建条件矩阵（市场状态、账户、ST真值、板块权重）比较生产实现与死类 accept/reject，任一格不同即证伪“等价/纯冗余”。已知日内 10/5/2 vs 5 vs 20/20 已证伪。

Q2 结论：首选“物理降级死配置+同址自证”；排序：物理降级+(c) > (c) > (d) > (b) > (a) > (e)。理由：纯注释不拔陷阱；唯一不依赖人读注释的是让生产配置命名空间没有它，并用测试锁“生产零引用”。落地：1 将死配置移出生产配置目录，如 `tests/fixtures/risk_profile.dead.yaml`；2 同址 pytest 静态扫描生产源码，断言无对该路径/profile 的生产加载；若未来正当接线则红，强制同步更新测试；3 (d) 作为升级：若接线，断言五条 effective 阈值等于配置；现有两常量断言只是 d 的局部特例，当前五条非等价，d 不可先落地；4 (a)(b) 仅辅助，(e) 不拔。

Q3 结论：可翻“不接线”子项，但不应整条静默关闭；应改“部分处置：不接线已裁，死配置已降级；阈值分裂另立待裁”。理由：移死配置/加测试不改变生产行为，授权内可做；但在 10/5/2、5、20/20 中选权威值会改变风控决策，须用户点头。判据：diff 只触测试/文档/非生产配置/账本，且生产决策快照不变、无新增生产调用，则可翻“已处置”；若需改任一生产阈值、调用链或选择事实源，则保持待裁。你确有“我判了”冒充“用户裁了”的风险，若把非等价阈值一起关掉就是冒充。

This is about 650 Chinese chars? Actually maybe 700. Good. Need maybe include Q1 "特别请判：我是不是有把平行实现当等价实现..." We addressed. Good.

Need maybe mention Q2 (c) red on legitimate wiring: We say that's desired tripwire. Good.

Potential issue: "物理降级" maybe not candidate. Good.

Need maybe mention "不新增自动通路闸门" We say pytest module-local. Good.

Need final with exactly each question paragraph: conclusion, reason, criterion. We have. Good.

But let's double-check if any contradiction: In Q1, ③方向对但“无判据保护”不实. User's ③ says "这个默认没有任何判据保护". Actually existing assertion protects two values. So yes. But also "挡住它的只是一个默认值" false. Good.

Need maybe mention "②错" because if user says "不是缺，是冗余/沉积" but actually there is gap: threshold divergence. Yes.

Need maybe mention "①对": not wiring. But if there is divergence, maybe not wiring still correct because wiring would add implementation. Good.

Need maybe answer Q1 "哪一条错" explicitly: ②错，③事实不全，①对. Good.

Need final. Ensure no "建议咨询专业人士". Good.

Need maybe no markdown? Fine.

Let's final.
