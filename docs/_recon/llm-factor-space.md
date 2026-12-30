# 「LLM × 因子」组合空间 —— 系统枚举（⛔ 不是推荐，是清点）

> **枚举时刻**：2026-09-24 13:43 +0800 · **仓库 HEAD**：`13946e5`（2026-09-24 13:38:31 +0800）
> **方法**：只读。⛔ 未改源码/测试 · ⛔ 未 git 写 · ⛔ 未跑写库脚本 · DB 全程只读。
> **唯一写的文件** = 本文件。
> ✅ **本文件所在目录被忽略（实测，且与同侪报告相反）**：
> `git check-ignore -v docs/_recon/llm-factor-space.md` ⇒ `.gitignore:47` · `git status --porcelain --ignored=matching -- docs/_recon/` ⇒ `!! docs/_recon/`
> ⚠ 同侪 `recon-llm-factor-state.md` §六⑤ 断言「`_recon/` **未**被忽略、会被 `git add -A` 收走」—— **该断言是旧读数**（当时报 `.gitignore:138`），**现测已翻转为「被忽略」**。⛔ 我未推断翻转原因（可能是 `.gitignore` 被改过）⇒ 见「未核清单」。

---

## 一、判因（先量了哪一段）

问题不是「哪个组合最好」，而是「**这个空间有几格、每格在本项目里处于什么状态、哪几格没人占**」。
⇒ 我先量的是**接线面**，不是**质量**：① 全仓谁 `import llm_client`（找 LLM 的**出没处**）② 每个 LLM 调用点的 **prompt 组装源**（找因子的**进出**）③ `SCHEDULE` 事件表（找**谁在自动跑**）④ 每个产出物的**消费者**（找**接线≠生效**）。

**量出来的三个结构事实**（这条决定了后面整张表）：

| # | 事实 | 命令 | 读数 |
|---|---|---|---|
| **F1** | 全仓 LLM 调用点**只有 13 个文件 / 24 处** | `grep -rln "\.chat(\|chat_with_tools(\|chat_with_context(" --include=*.py src/` | 13 文件（不含 `llm_client.py`）；24 处调用 |
| **F2** | 自动调度表里**没有任何一条**跑因子生产 | `SCHEDULE` 解析（下 §2.1） | **13 个事件**，因子相关的**只有 `factor_pnl`（16:05，观察层）** |
| **F3** | 「因子→LLM」的**唯一活通道**在研究员循环内部 | `factor_researcher.py:395/446` | 见 §2.4 |

⇒ ⭐ **F2 是这张表最重要的一条**：整个 A 线（LLM 生产因子）**没有任何定时器**。

---

## 二、空间矩阵（我修正后的版本）

图例：🟢 已落地且**有生产消费者** · 🟡 已落地但**零消费者/手工驱动** · 🔴 只有文档或未做 · ⬜ **空位**（该项目里这个组合不存在）

| 格 | 组合 | 状态 | 证据（`路径:行号`） | 判据（怎么知道它成了） | 撞本项目死路？ |
|---|---|---|---|---|---|
| **A1** | LLM 出**因子代码** | 🟡 已落地·手工 | `factor_generator.py:320` `_llm_propose` · `:339` `_run_sandbox` · `:96/123` AST 扫描 · `:413` `generate` | 手工 `python -m scripts.run_factor_generation --count N`；产物落 `generated_factors/generation_audit.jsonl` | ⚠ **撞**：生成面=原子库（`ret/turnover/...`），即已死家族 |
| **A2** | LLM 出**假设/经济逻辑**（不写码） | 🟡 已落地·手工·**唯一活杠杆** | `factor_researcher.py:446` `build_prompt` · `:502` `propose` · `:564` `run` | 落 `factor_hypotheses` 表；CLAUDE.md 称「唯一 live alpha lever」 | ⚠ **撞**：库里 27/32 原子死 ⇒ `zzshare_semantic_collector.py:3` 逐字「factor_researcher 只能重排已死因子的排列组合」 |
| **A3** | LLM 出**参数/权重** | ⬜ **空位（算法占座）** | `param_tuner.py:671` `run`（sweep/plateau/greedy）· `composite_definer.py:116` — ⛔ 两者**均不 import LLM** | — | 否 |
| **A4** | LLM 出**因子族/正交化方案** | ⬜ **半空位** | LLM **只提议**（`build_prompt:461` 要它避开 |r|≥0.7 对）；**度量**在算法侧 `factor_researcher.py:318` `NOVELTY_CORR_THRESHOLD=0.95` · `proxy_family.py:102`（无 LLM） | — | 否 |
| **A5** | 从**研报/公告文本**抽**因子原料** | 🔴 **原料侧已落地，→因子侧为空** | 产出侧 🟢：`announcement_parser.py:84` `parse_pending`（DeepSeek 出 `summary/importance/sentiment_ai`）**已在调度**：`web_server.py:2061`（`announcements` 事件 19:10）· 消费侧 ⛔ **只进简报散文**：`briefing.py:141` | 判据 = 有一个**因子**读 `sentiment_ai/importance`；实测 **0 个**（`grep -rn "sentiment_ai" --include=*.py src/ scripts/` ⇒ 消费者只有 `briefing.py:143` + 展示/自检脚本） | ⚠ 部分 |
| **A6** | LLM 产**语义先验**喂因子生产 | 🟢 **已落地·已调度** | `factor_researcher.py:395` `_semantic_context_text` → 读 `zzshare_semantic_collector.recent_semantic_context` + `short_term_sentiment`；写侧调度：`scheduler.py:70` `("zzshare_semantic", time(18,30))` | 18:30 采集 ⇒ 下次 `run()` 的 prompt 里出现该行 | ⚠ 见 §3 边界 |
| **B1** | 因子值进 **选股 prompt** | ⬜ **空位** | `orchestrator.py:1116` `_stage_ai_select` ⛔ 用的是**第三方问财工具**（`tools/iwencai_query.py:39` `query_iwencai_stocks`），**本项目自己的因子一个都没进 prompt** | 判据 = prompt 里出现本项目因子名/值；实测 0 | ⚠ **撞**：见 §3 |
| **B2** | 因子值进 **预测 prompt** | ⬜ **空位（不存在）** | `grep -rn "预测\|predict" src/agent/{deep_thinker,strategist,orchestrator}.py` 过滤 prompt 组装 ⇒ **0 处** | — | ⚠ **撞**：日频方向预测 08-30 closed |
| **B3** | 因子值进 **交易决策** | 🟡 **已接线·开关关** | 交易路径确实吃 `ai_select` 信号（`orchestrator.py:1193` `SignalEngine` 四层），但 ⚠ `:64` `AI_SELECT_ENABLED = False` · `:1299` 短路 ⇒ 生产上 `_stage_ai_select`（`:1116`）从不被调用 | 判据 = `llm_calls` 表里出现 `task='ai_select'` 的行；或 `pre_gate_signals` 里 `strategy_name='ai_select'` 非空 | 否（是开关问题，⛔ 不是缺件） |
| **B4** | 因子**暴露**进组合/风险叙述 | 🟡 **零消费者** | 算得出：`src/analysis/attribution.py:96` 返回 `industry_weights`（申万一级行业暴露）· ⛔ **全仓 0 个读者**：`grep -rn "industry_weights" --include=*.py src/ scripts/` ⇒ 仅定义处 | 判据 = 有一个 LLM prompt 含 `industry_weights` | ⚠ **`work-style-wired-but-never-seen` 的形状** |
| **B5** | 因子/收益**历史**进归因复盘 | 🟢 **已落地** | `attribution.py:803` `synthesize_review`（确定性数字喂 LLM）· 调用点 `orchestrator.py:2078`（注入 `self.llm`）· 幻觉守卫 `:785` `_validate_review` | 落 `result["attribution_review"]`（⚠ 下游读者见 §4 未核） | 否 ✔（防幻觉做得好） |
| **B6** | **因子统计**（IC/t/超额）进假设 prompt | 🟢 **已落地·且做了信息隔离** | `factor_researcher.py:351` `_past_results_text` · 隔离注释 `:377-380`「只喂拟合段（前 70% train+tune），不喂 validate 段」 | 判据 = prompt 里有 `train超额/IC/t`，且无 validate 段数字 | 否 ✔ |
| **C1a** | LLM 输出走**统计审判** | 🟢 **已落地·生产路径** | `factor_backtester.py:938` `_verdict`（**8 关**：切分/OOS · 置换 · `DSR_N_TRIALS=44`@`:215` · 覆盖≥20% · 中性化告警）· `family_wise.py:114` `adjust`（读 `factor_hypotheses` 做跨假设 BH） | 判据 = `factor_hypotheses.metrics` + `failed_gates` 非空 | ⚠ **撞 DSR 固定 T**，见 §3 |
| **C1b** | LLM 输出走**事实/格式审判** | 🟢 **已落地** | `fact_checker.py:3`「Validates LLM outputs against real market data」· `:102` `calibrate_confidence` · `attribution.py:785` `_validate_review`（数字白名单）· `factor_generator.py:96/123/155` AST+契约 · `factor_researcher.py:158/180` schema+语义卡 | 判据 = 喂编造数字/禁用调用，必须红 | 否 ✔ |
| **C1c** | LLM 输出走**六关审判** | 🔴 **对象不匹配** | `constraint_judge.py:584` `judge` 的输入是 `CONSTRAINT_REGISTRY` 里的**人工约束**（`:566` `c.mechanism`），**不是 LLM 因子**；生产调用者 **0**（全仓只有 `scripts/run_factor_evolution_weekly.py:71-72` 的 CLI 子进程） | 判据 = `judge(constraint_id=<LLM因子>)`；实测对象域不含 LLM 因子 | 否 |
| **C2** | LLM 输出**作为新因子进池** | 🔴 **未做·人工闸** | `run_factor_generation.py:4` 逐字「**不自动接线** factor_hypotheses（那是 P3 人审动作）」· 桥接是**一次性手工脚本** `scripts/migrate_357_bridge.py` | 判据 = 有一条非人工路径从 jsonl/表 → `factor_registry`；实测 0 | 否 |
| **C3** | LLM 自身当**门禁/否决者** | ⬜ **空位（座位在、LLM 没坐）** | 交易路径**确有**否决点：`trading_daemon.py:1540` `DeepThinker()` → `:1544` `blocked` → `_log_gate_rejection`；⚠ 但它**没注入 LLM**（`dt = DeepThinker()` 空参 ⇒ `:30 self._llm = None`），只调 `monte_carlo_risk_check`（**纯数学**）⇒ 该模块**唯一**的 LLM 调用 `:232` **在此路径上不可达** | 判据 = 传入 llm_client 后 `evaluate()` 的 Skeptic 段能拒；实测该路径只跑 MC | ⚠ 相关：`red_flag_guard.py:1` 09-03 **已把 LLM 从「选股打分器」降级为规则护栏** |
| **D1** | LLM 产**非因子的决策输入**（语义/经验/叙事） | 🟢 **已落地（多处）** | `briefing.py:141` 公告语义→简报（LLM→LLM）· `orchestrator.py:901` `memory.get_wisdom` → `:902` `context["wisdom"]` → 进 prompt · `learning_officer/reflector/review_system` 均写 `agent_memories` | 判据 = 有 LLM 产的文本**回喂**下一个 LLM prompt（闭环） | ⚠ 部分（见 §3） |
| **D2** | LLM 当**采集/运维执行体** | ⚠ **未核** | `bilibili_learner.py`/`web_learner.py`/`sina_learner.py`/`knowledge_graph.py` 未逐个读 | — | — |

**计数**（⚠ 按格计，⛔ 不按重要性）：**共 19 格** —— 🟢 已落地且有消费 **6**（A6 B5 B6 C1a C1b D1）· 🟡 已落地但零消费/手工驱动/开关关 **4**（A1 A2 B3 B4）· 🔴 未做或对象不匹配 **3**（A5 C1c C2）· ⬜ **空位 5**（A3 A4 B1 B2 C3）· ⚠ 未核 **1**（D2）。
⚠ **A1 另挂一个待裁**：代码管线活着（🟡），但「表达式层」变体卡在「agent 建议不做 vs 用户裁决要做」的冲突上，原文逐字「⛔ 我不单方面推翻用户的裁决 …… 由用户重裁」（`docs/backlog-master-20260917.md:78-100` 我读过原文）。

---

## 三、⚠ 逐格「会不会撞已知死路」（用**我自己的复算**核对，⛔ 未照抄 lead 给的清单）

| 死路 | 我复算到什么 | 命中哪些格 |
|---|---|---|
| **① 日频技术/量价因子已死** | ✅ 成立，且**本条是 A 线的天花板**：`zzshare_semantic_collector.py:3` 逐字「现有 32 原子因子里 **27 死**，factor_researcher 只能重排已死因子的排列组合」 | **A1 A2** —— ⚠ 这不是"实施方式"问题，是**作用对象**问题 |
| **② GBDT/LSTM 方向预测（AUC≈0.50）** | ✅ 死的是**用途**，⛔ 不是**能力**：`strategist.py:28` `DISABLED_STRATEGIES = {"ml_minute","ml_daily"}` 逐字「08-29 / 09-03 核实」⇒ 白名单永久钉 0。⚠ 但 `src/ml/trainer.py` 与 `.pt` 权重在盘上（同侪已核）⇒ **B2 空位的原因是"用途关闭"，⛔ 不是"没这条链"** | **B2** |
| **③ 单变量证伪 / 只认正向选股** | ✅ A2 的 prompt 是**双向**的（`build_prompt` 要求 `direction ∈ {high,low}`，且 SYSTEM_PROMPT 明写「证伪与证实同等有价值」）⇒ A2 未犯。⚠ 但 `_screening` 里 `rejected@res:A4` 的**三档理由全是"防重复"**，⛔ 没有"负结论"档 —— 死结论落库靠 `status=rejected` | A2 ✔ / C1a ⚠ |
| **④ 无作用对象** | ✅ **本项目的头号结构性风险**：`run_factor_evolution_weekly.py:3` 逐字「factor_researcher / param_tuner / constraint_judge 三件套**空转**的根因是**作用对象不存在**」。我复算的独立证据：**SCHEDULE 13 事件里 0 条跑因子研究**（§2.1）⇒ **A1/A2/C1c 没有触发者** | **A1 A2 C1c** |
| **⑤ 搜索面翻倍而 `DSR_N_TRIALS` 固定** | ✅ **确认，且定位到确切形状**：`factor_backtester.py:215` `DSR_N_TRIALS = 44`，而 `tests/test_dsr_trial_count.py:23` 断言 `DSR_N_TRIALS == len(FACTORS)` ⇒ ⚠ **T 锚在「原子库大小」，⛔ 不锚在「LLM 试了多少次」**；LLM 假设是无界的（当前表 17 行）⇒ **去膨胀对 LLM 搜索这一轴失明**。⚠ 部分对冲 = `family_wise.adjust`（跨 `factor_hypotheses` 做 BH） | **C1a** |

⚠ **我新加一条 lead 没列的**：
| **⑥ LLM 产出的「语义声明」没有人自动核对** | `factor_researcher.py:158` `_validate_semantic` **只校验**「字段填了 + enum 合法」，⛔ **不校验「声明 vs 实现」**；prompt `:474` 逐字把它交给「**人审**拿 event 对照实现」。`_gate6_mechanism`（`constraint_judge.py:560`）查的是**人工约束**的 mechanism，**读不到** LLM 的语义卡 | **A2** —— ⚠ 属「挂了钩子但消费者是人」的**观察层**，不是缺陷，但**别把它数成"已审判"** |

---

## 四、⚠ 我认为 lead（你）给的骨架有错的地方

**① 「方向 A 的 A5 = 从研报/公告抽新因子原料（metadata provider）」—— 半对。**
实测：**原料**侧真的已落地且**已进调度**（`web_server.py:2061`，`announcements` 事件 19:10，三步管线逐字在 `:2053-2063`）。**但它的产品没有一条走到「因子」**（消费者只有 `briefing.py:143` 的散文）。⇒ 正确说法不是「A5 未做」，而是「**A5 的『→因子』那一半是空的，而『抽取』那一半是活的且有调度**」。⚠ 这有后果：**它不撞"无作用对象"，它有作用对象，只是作用对象是简报**。

**② 「方向 C1 = LLM 的输出用既有审判台验（`constraint_judge` 六关 + `family_wise` + `backtest_overfit`）」—— 把三个不同对象域的东西并列了。**
实测三者**不是一套**：
- `constraint_judge` 六关的输入 = **人工约束**（`CONSTRAINT_REGISTRY`），**生产调用者 0**；
- **真正审判 LLM 因子**的是 `factor_backtester._verdict`（8 关，另一套词汇：切分/置换/DSR/覆盖/中性化）；
- `backtest_overfit.pbo_single` 在 `_verdict:1026-1028` 里**只产一条 warning 字符串**，⛔ 不是闸门。
⇒ 我把它拆成 **C1a（统计·真在跑）/ C1b（事实格式）/ C1c（六关·对象不匹配）**。⚠ 这不是措辞问题：按你的写法会得出「LLM 因子已经被六关审过了」的错结论。

**③ 骨架**漏了整整一个方向 D**（LLM 产**非因子**的决策输入），而且它**已经在生产里跑**。**
证据三条：`briefing.py:141`（公告语义→简报）、`orchestrator.py:901-902`（`get_wisdom` → `context["wisdom"]` → 进 prompt）、`scheduler.py:70`（18:30 语义采集→18:30 之后的研究员 prompt）。⇒ ⭐ **D 的定义性特征**：产物**既不是因子也不是裁判**，而是**改变 LLM 自己下一次行为的上下文**（LLM→LLM 闭环）。
⚠ **而且 D 与 A 是咬合的**：`A6`（语义先验→因子生产）就是 D 的一条支线。⇒ 你给我的「三方向」应改为**四方向**，且 A6 归 D。

**④ 「LLM 出表达式」这条路的状态，比"未做"复杂 —— 它现在卡在【建议 vs 裁决】的冲突上，⛔ 不是"没开工"。**
我读了 `docs/backlog-master-20260917.md:78-100` 原文（⛔ 未转述）：agent 判定「**不做表达式层**」（依据：`factor_generator._build_prompt:254-264` 的组装源**只有三样**（数据字典 / 因子名 / 静态铁律）⇒ **注入面为零** ⇒ 那条管线的「防误不防敌」口径自洽），**但明确写「⛔ 我不单方面推翻用户的裁决 …… 由用户重裁」**。⇒ 格 A1 的准确状态 = **代码管线活着（🟡）· 表达式层变体 = 待用户重裁（⏸）**。
⚠ 同处还立了一条**边界判据**（原文）：「**一旦将来把『研究员的素材』（研报/公告/新闻）也喂进这个 prompt，本判定的前提立刻失效**」⇒ ⭐ **这直接约束我上面 A5 那条**：若把 A5 的原料接进 A1 的 prompt，**必须回来重判**。

---

## 五、未核清单（⛔ 不把「判不了」写成结论）

| # | 项 | 卡点 | 我做到哪一步 |
|---|---|---|---|
| **U1** | **方向 D2（LLM 当采集/运维执行体）** 是否成立 | 未逐个读 `bilibili_learner.py`/`web_learner.py`/`sina_learner.py`/`knowledge_graph.py` | ⛔ **完全未核**。⚠ **不许据此说"没有"** |
| **U2** | `docs/_recon/` 的忽略状态**为何**从同侪的「未忽略」翻成「已忽略」 | `.gitignore` 无版本历史可比（我未读其 git log）；同侪报的是 `.gitignore:138`，现测是 `:47` | 只测到**当前**状态。⚠ **未推断原因** |
| **U3** | `result["attribution_review"]`（B5 的产物）下游有没有读者 | 只在 `orchestrator.py:2080` 见到写入；`result` 是否落库/进简报/进 memory 未追 | ⚠ **未核**。⇒ B5 标 🟢 是基于**「调用点在生产路径上」**，⛔ 不是「产物被消费」 |
| **U4** | `_stage_ai_select` 的**产出**到底有没有进 `pre_gate_signals` | 记忆/同侪都读的是**当前**表（`ai_select` 子集 0 行），而开关是 `False` ⇒ 0 行**可能是开关所致，⛔ 不是接线坏** | 未做「开开关后跑一次」的对照（属行为变更，⛔ 不越界） |
| **U5** | `factor_generator` 未登记进 `TASK_TIERS` 的**后果** | `llm_router.py:322` 调 `route_model("factor_generator")`，而该键**不在 `TASK_TIERS`** ⇒ 落 `DEFAULT_TIER`（恰好同 provider） | 只测到「未登记」；⚠ **未核**它是否因此绕过了 `require_off_peak`（实测该文件**无** `require_off_peak` 调用，而 `announcement_parser`/`factor_researcher` 都有） |
| **U6** | A2 的 `factor_hypotheses` 17 行里，**有几行是 LLM 真生成的** | 表无「写入者」列；`migrate_357_bridge.py` 曾批量塞入 11 行（来源=generator 的 jsonl，⛔ 非 researcher） | ⚠ **未核**。⇒ 我**不写**「LLM 提了 17 条」这种数 |
| **U7** | 全量测试是否仍绿 | 本任务只读，未跑全量（成本高） | **未核** |

---

## 六、一句话回答「这个空间里有几格、哪几格没人占过」

**19 格。没人占过的空位 = 5 格：A3（LLM 出参数/权重 —— 被 `param_tuner` 的搜索算法占座，⛔ 不是没人）、A4（LLM 出正交化方案 —— 只出"提议"，度量全在算法侧）、B1（本项目因子值进选股 prompt —— 现在进去的是**问财第三方**的结果）、B2（因子值进预测 prompt —— **该项目不存在任何 LLM 预测提示**）、C3（LLM 当否决者 —— **座位在 `trading_daemon.py:1540`，坐上的是蒙特卡洛数学**）。**
**已占且在生产跑的只有 6 格**，其中**只有 1 格（A2）是"因子生产"**，而它**没有定时器**（`SCHEDULE` 13 事件里 0 条跑因子研究）。
⚠ **最该被看见的一条**：**A 线的天花板不是实施方式，是作用对象** —— 32 个原子里 27 个已死，研究员只能重排死因子（`zzshare_semantic_collector.py:3` 原文）。⇒ 加 A3/A4/B1/B2/C3 这几格**都不会改变这条**，因为它们是**放大器，不是发生器**。
