# DeepSeek 咨询（2026-10-05）：LLM / 本地小模型 / 蒸馏 / LLM 因子 / agent 断边 —— 收缩还是投入、怎么排两周

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / 编号 / 凭据）。
> ⚠ 触发：用户 2026-10-05 点名「详细内容通过 deepseek 顾问」+ 长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」。
> ⚠ 输入 = 6 片只读落地审计（`land-A..F`）的实测结论；外部证据来自 arXiv/S2/GitHub 三条通路。
>
> ⚠⚠ **【事后订正 · 2026-10-05 · 见 `LLM-AGENT-LANDING-VERDICT-20261005.md` §6-5】**
> 本件的**提问**里那句「先做正控 / 口径冻结（已做，**通过 0/5**）」**只给了数、没给本仓的结论**，
> 顾问据此把 `0/5` 读成「**评估器没校准**」（见下方 Q3 答复）。
> ⛔ **这与本仓自己的逐字结论相反**：口径已冻结 `since=2018-01-01 · horizon=20 · selection=0.10`，
> 「通过 0 / 5」的**逐字结论是「评估器没坏」**（`size` 精确复现历史记录的 `~1.8`）。
> ⇒ **Q3 的方向（补对照）仍采纳，但理由必须换成「② 合成正控没做 + ③ 负控只完成 1/3」**。
> ⚠ 同族陷阱：本仓另有一个**不同域**的 `正控 5/5`（`scripts/pead_d2_pit_audit.py:217`，PEAD PIT 审计）
> —— ⛔ 与本条无关，别串。

## 我的提问（全文）

> 背景（全部已抽象化，无内部路径 / 编号 / 凭据）：
> 一个 A 股量化 + 纸面交易的自主 agent 系统，已运行数月，日常无人实时盯着。
> 
> (A) LLM 层：生产上只在一个商用旗舰 API 上调用。本地 3B 小模型装过、真实调用过约 39% 的
>     历史调用量，现在服务未常驻（不可达）。
> (B) 一次「从旗舰蒸馏到小模型」的裁决（过去做过）：结论 = 不做；理由是「格式 / 结构化任务的
>     收益上界只有约 2 道题，低于整套训练基建的成本」。当前本地零训练产物。
> (C) 「LLM 生成因子」闭环：多层设计（语法 / 语义 / 统计 / 组合 / 逻辑 五层）+ 反作弊闸。
>     实测：候选 11 个 → 存活 0；假设库 17 条 100% 被拒；因子注册表 live = 0。
>     设计里最新的两层（语法、语义）没有任何代码；号称「生产准入」的那一层没有生产消费者。
> (D) 更早的外部复核给过顺序建议：先做正控 / 口径冻结（已做，通过 0/5），再按序建各层 ——
>     实际的建造顺序没有照它做。
> (E) 生产端：唯一盘中下单者的 LLM 调用数 = 0；自动路径移除了下单动作；研究轨与执行轨之间没有边。
> (F) 存量：一个只读账本长期挂着百来项未收口，其中绝大多数是「事实未做完」，不是「缺授权」。
> 
> 我这边刚检索到的外部证据（供参考，不必重复检索）：
> - 泄漏 oracle（Sharpe 35）完全通过 Deflated Sharpe / PBO 这类统计校正；一次诚实评估拒绝了
>   每一个 LLM 发现的策略。
> - 一个「自报不确定度」的评分器在真实预注册数据上 rho=0.013, p=0.40（合成数据上 AUROC 0.989）
>   —— 即「让模型自报不确定度来接住它自己的错」不可用。
> - 蒸馏的缩放律给出顺序判据：教师已存在 / 多学生 ⇒ 值得；单学生且教师也要从头训 ⇒ 监督学习更优。
>   合成数据自蒸馏会退化（有 Nature 级证据）。
> - 自主交易 agent 的系统性综述：15 个方案里 80% 鲁棒性失败、100% 有安全漏洞；风险上限首轮
>   越界率 47.6–85.7%。
> 
> 请逐条回答，并**明确标出哪一条你没有把握**：
> 
> 1. 本地小模型该恢复常驻吗？还是降级为「只在离线评测里出现」？给出**判据**：什么量的什么值
>    出现时该恢复、什么值出现时该永久退役。
> 2. 「路由分流」（把格式 / 结构化层下沉到本地小模型）这个方向，在上述外部证据下仍值得做吗？
>    若值得，**第一步做什么、明确不要做什么**。
> 3. LLM 生成因子这条线，只选一个：(a) 收缩到只保留反作弊闸与评估器、把生成停掉；
>    (b) 先补齐评估器 / 正控，再谈生成；(c) 维持投入；(d) 直接停线。给判据。
> 4. 「决策 → 执行」这条断边（研究产出到下单之间没有通路）：在「80% 鲁棒性失败、100% 有安全漏洞」
>    的外部对照下，把它接上**该以什么为前置条件**？（它现在断着，而这可能是当前没有亏损的原因之一。）
> 5. 排序：给定 (a) 一批「事实未做完」的存量、(b) 上述 (A)–(E) 四条线、(c) 一个已装好但停着的
>    本地模型 —— 未来两周你怎么排先后？给出**第一条命令**级别的第一个动作。
> 
> 约束：这是一个没有实时人类风控在场的自主系统。改变「能不能下单」的默认值，属于我在没有
> 明确授权时不会做的事。请把建议限定在「不改下单开关」的范围内。

### 结论（`content`）

先标出 **我没有把握的一条：第 2 条**。  
原因：我缺少你当前旗舰 API 的调用分布、成本、延迟、失败率和本地 3B 在这些具体结构化任务上的真实准确率；“格式/结构化层下沉”是否真能省出超过运维成本的价值，我无法有把握判断。因此第 2 条我给保守答案。第 1 条的具体阈值也需要按你的 SLO 校准，但方向我有把握。

## 1. 本地小模型：恢复常驻，还是只在离线评测？

**当前建议：降级为“只在离线评测里出现”，不恢复常驻。**

恢复常驻判据，建议全部满足才恢复：

- 存在一个**已命名的生产消费者**，且该任务不在下单/执行路径上。
- 旗舰 API 出现明确 SLO 缺口：连续 7 天 429/5xx 或超时率 >1%，或 p95 延迟 >3s，或月成本 > 本地模型全成本（含运维）的 3 倍，且该任务月调用量 ≥10k。
- 冻结评测集 ≥1000 条真实历史请求；本地模型：
  - schema / tool-call 合法率 ≥99.5%；
  - 字段准确率 ≥ 旗舰 -1pp；
  - 任何可能进入执行链的字段不允许由本地模型产出；
  - p95 ≤500ms；
  - 14 天 shadow 中无效/不安全输出 ≤0.1%，确定性校验器能拦截 100% 非法输出。
- 以上全部满足，才从离线评测升级到常驻 shadow，再谈生产。

永久退役判据，满足任一即可：

- 连续 3 次季度冻结评测，在最佳候选任务上 schema 合法率 <99%，或准确率低于旗舰 5pp；
- 或成本节省 <1.5 倍；
- 或 12 个月没有命名生产消费者；
- 或 shadow 中出现无法被确定性校验器拦截的安全/格式事故。

一句话：**现在不恢复；没有生产消费者和 SLO 缺口，就不该常驻。**

## 2. 路由分流：把格式/结构化层下沉到本地小模型

**当前不值得做生产路由。最多做离线 shadow 评测。**  
理由：自报不确定度在真实预注册数据上几乎无效，不能用来路由；单学生蒸馏证据不占优；格式/结构化任务很多时候应先由确定性解析/schema 解决，而不是先上小模型。

若一定要验证，第一步不是训模型，而是：

1. 从历史旗舰调用中筛出**非执行、结构化**请求；
2. 冻结至少 1000 条真实样本；
3. 用旗舰输出作标签，离线测本地 3B 的 schema 合法率、字段准确率、延迟、成本；
4. 只在 shadow 中比较，不接生产。

明确不要做：

- 不恢复常驻；
- 不训练/蒸馏；
- 不生产分流；
- 不用本地模型自报置信度做路由；
- 不让它生成或修改任何交易/下单字段；
- 不把它作为旗舰 API 故障时的执行 fallback；
- 不碰下单开关。

## 3. LLM 生成因子这条线：只选一个

**选 (b)：先补齐评估器 / 正控，再谈生成。**

关键是：现在正控按你描述是 0/5，这说明你连“评估器能不能识别好坏”都没校准。外部 leakage oracle 还能穿过 Deflated Sharpe / PBO，说明统计校正不够，必须加泄漏审计。生成侧不是当前瓶颈，评估侧才是。

判据：

- 正控 5/5 通过；
- 负控 5/5 被拒；
- leakage oracle 必须被拒；
- 预注册、冻结 holdout、反作弊闸生效；
- 满足后才允许小批量、沙箱内生成；
- 若固定预算内仍做不到，直接转 (a)：保留反作弊闸与评估器，停掉生成。

所以选 (b)，但生成侧必须暂停，不是维持投入。

## 4. “决策 → 执行”断边：接上的前置条件

**现在保持断开。断着更可能是安全特性，不是缺陷。**

在 80% 鲁棒性失败、100% 有安全漏洞、首轮风险上限越界率 47.6–85.7% 的背景下，且没有实时人类风控，接边前置条件必须非常硬：

- LLM 不进入订单路径；研究只产生信号，由确定性适配器转成订单意图。
- 硬风控核外置，agent 不可覆盖：最大仓位、单笔、单日换手、撤单率、价格带、涨跌停、T+1、手数、停牌、流动性、回撤 kill switch。
- fail-closed；任一组件不可用则不新开仓；kill switch 不由 LLM 修改。
- 安全：密钥隔离、最小权限、签名配置、不可篡改审计、自然语言不得直接映射到订单字段。
- 验证：正控、故障注入、shadow/paper ≥20 个交易日、≥200 个信号，零越界、零未授权订单；OOS 必须包含泄漏控制。
- 独立复核通过。

在你的约束下，两周内只应写这些测试和文档，**不改下单开关，不接边**。

## 5. 未来两周排序：第一条命令级动作

排序原则：

**先清“事实未做完”的账本 → 再补评估器/正控 → 再做本地模型离线评测 → 执行边保持不动。**

第一条命令级动作建议：

```text
ledger export --open --readonly --classify=fact_missing,authorization_missing --sort=auto_verifiable,criticality
```

含义：只读导出未收口账本，按“事实未做完 / 缺授权”分类，优先列出可自动验证项。不写回、不改变任何状态、不碰下单开关。

两周节奏：

- Day 0：只读清账；冻结非安全变更；不恢复本地模型、不接执行边、不恢复因子生成。
- Day 1–3：清“事实未做完”存量，能自动验证的自动收口，不能的标阻塞源。
- Day 4–7：LLM 因子线选 (b)，补正控/负控/泄漏 oracle；生成暂停。
- Day 8–10：本地 3B 只做离线评测；按第 1 条判据决定继续离线还是退役。
- Day 11–12：只有本地通过且旗舰 SLO 有缺口，才做路由 shadow；否则取消。
- Day 13–14：执行边只写风控不变量、shadow 测试、故障注入；**不接边，不改下单开关**。

**没把握：第 2 条。** 第 1 条的具体阈值也需按你的真实成本和延迟校准，但“现在不恢复常驻、只离线评测”的方向我有把握。

### 推理链（`reasoning_content`）

我们需要回答中文。需要逐条回答，明确标出哪条没把握。必须遵守约束：不改下单开关，不能建议开启下单。需要针对背景抽象化。要提供判据量化什么值恢复/退役本地小模型，路由分流方向，LLM生成因子只选一个，断边前置条件，排序两周，第一条命令级动作。需要基于外部证据。需要谨慎。

We need craft robust answer. We can think deeply.

We need interpret A-E.

System: A股量化+paper trading autonomous agent, months,无人实时。 LLM layer: production only commercial flagship API. Local 3B installed, real called ~39% historical, now service not resident unreachable. Distillation decision: no; format/structured task gain upper bound ~2 questions, below training infra cost. Current local zero training artifacts. LLM-generated factors closed loop multi-layer + anti-cheat gate. Actual: candidates 11 -> survived 0; hypothesis library 17 100% rejected; factor registry live=0. Latest two layers syntax/semantic no code; "production admission" layer no production consumers. Earlier external review suggested order: positive controls/freeze (done, passed 0/5), then build layers; actual order not followed. Production: only intraday order placer has LLM calls=0; auto path removed order action; research and execution no edge. Ledger ~100 unresolved, mostly facts incomplete not missing authorization.

External evidence:
- leakage oracle Sharpe 35 passes deflated Sharpe/PBO; honest eval rejected every LLM-discovered strategy.
- self-reported uncertainty scorer on real pre-registered data rho=0.013 p=0.40 (synthetic AUROC .989) -> self uncertainty unreliable.
- distillation scaling law: teacher exists / many students ⇒ worth; single student and teacher from scratch ⇒ supervised learning better. Synthetic self-distillation degrades.
- autonomous trading agent survey: 15 schemes 80% robustness failures, 100% security vulns; risk limit first-round violation 47.6-85.7%.

Questions:
1. Local small model should restore resident? Or only offline eval? Criteria: what amount/value appears restore, what value forever retire.
Need answer: Don't restore now. Keep offline eval only. Since production only one flagship API, local not needed. Distillation no. It had 39% historical calls but now gone, indicates fragile. Criteria: restore only if measurable production need: e.g., flagship cost/latency/availability SLO breach sustained (p95 latency > X? cost > Y? rate limit errors > 1%?) AND local passes frozen eval suite with no regression: format/schema exact match ≥99.5%, structured extraction accuracy ≥ current flagship -1pp, p95 latency < threshold, cost per call < 1/10 flagship, plus availability. Also if local model needed for privacy/offline? But A股 data maybe. If not. Permanent retire if after N=3? If offline eval cannot reach within 5 pp of flagship on frozen task and cost/latency need not justified; or maintenance burden > benefit; or 12 months no path to production. More specific: "恢复" requires a production consumer and a written SLO. "永久退役" if 3 个冻结评测周期（e.g., 每季度一次）都低于门槛, or no candidate task where local beats flagship on cost/latency/availability by ≥5x with ≤1pp accuracy loss; or if flagship outage is not catastrophic and no requirement. Also do not restore just because硬件已存在. "只在离线评测出现" currently. We need mark no confidence? The scaling law? We need label uncertain. We can mark "没把握：具体阈值需按成本/延迟校准；以下为建议默认值." Maybe identify one answer not sure maybe #2? Need explicitly mark which one no把握. Could say "最没把握的是 #2 的收益是否真实，因为本地模型当前不可达且没有冻结任务; #1阈值也需校准." The instruction says 明确标出哪一条你没有把握. Could mark one or more. Need maybe "我没有把握的一条：第2条（路由分流）。" Since external evidence undermines self uncertainty and distillation for single student. But format/structured tasks can be supervised; still might be worthwhile. We'll mark.

2. Routing/shunting format/structured layer to local small model: under evidence, still worth? If worth first step and明确不要做什么.
Need decide. Based on distillation scaling: teacher exists (flagship) / many students? Here single student? But if not training from scratch? Local 3B already. Task is format/structured, maybe narrower. External evidence: distillation not necessarily worth; single student and teacher from scratch -> supervised learning better. Here teacher exists and is paid API; students single (one app). But local 3B already installed, no training artifacts. The "收益上界约2道题" from past. Also local unavailable. So likely not worth as production routing now. But if worth? Need maybe answer: "不值得作为当前项目；最多作为离线、影子评测." If we say "仍值得做?" maybe "有条件值得：先做一个离线 shadow router 的评估，不接生产,不恢复常驻." First step: define frozen task set from historical flagship calls involving structured output, define exact-match/schema validity, latency, cost, failure cost; run flagship outputs as labels; evaluate local via batch offline (cold start acceptable) against at least 500-2000 real calls. Do not: do not train/distill, do not restore service, do not route live, do not alter order/execution path, do not use self-reported confidence as fallback; do not let local trigger tools without human/flag? Actually no real-time. Need "明确不要做什么": no distillation, no self-confidence gating, no production routing, no downshifting any safety-critical structured action, no changing下单开关, no new dispatcher.

Could choose: "方向仍值得做，但只在离线评估和 shadow mode；第一步不是训模型，而是做任务清单/冻结集和成本账；明确不要恢复常驻、不要在线分流、不要蒸馏." Need判据? Q2 asks if worth; if worth first step and don't do. Could give criteria to proceed: If local 3B already passes ≥99% schema exact on frozen set and p95 < maybe 500ms and cost per 1k < 1/10, then can propose shadow; but no restore unless Q1 criteria. However Q1 says restore criteria. We can integrate.

Given external evidence: self-reported uncertainty unreliable, so cannot use local model's self-confidence to route. Need deterministic validators / schema, verifier. Distillation: if one student, supervised learning better; but we can fine-tune local with labels from flagship, which is supervised distillation? The earlier decision no. Since gain upper bound ~2 questions, not worth training infra. So answer: not worth as training/distillation; worth only as "deterministic formatter/parser or small local model for schema validation if already passes zero-shot/no training." But local not resident. Hmm.

Question 2: "'路由分流'（把格式/结构化层下沉到本地小模型）这个方向，在上述外部证据下仍值得做吗？若值得，第一步做什么、明确不要做什么。" Could answer: "不值得现在做。若一定要做，只配做离线 shadow 评测；第一步是冻结任务和口径，而非训模型。不要恢复常驻、不要生产分流、不要蒸馏、不要用自报不确定度路由、不要接执行。" This is safe.

But they ask if worth? We can say "以当前状态：不值得作为投入方向。只有在满足离线判据后才升格为候选。" Need maybe not too negative? It's okay.

3. LLM generated factors line: choose one of (a)-(d). Need select one. Based on evidence: positive controls passed 0/5, candidates 11→0, hypotheses 17 100% rejected, live=0, latest layers no code, production admission no consumers, external evidence leakage oracle can pass stats corrections; honest eval rejects all LLM strategies. So likely (a) 收缩到只保留反作弊闸与评估器、把生成停掉. Or (b) 先补齐评估器/正控，再谈生成. Which is better? The question says only one. We need judge. Current positive controls passed 0/5? Wait "先做正控/口径冻结（已做，通过 0/5）" Means positive controls? It says 已做，通过 0/5. If positive control failed 0/5, maybe evaluation not trustworthy. Actually "正控/口径冻结（已做，通过 0/5）" Could mean 0/5 passed? That indicates eval cannot even detect known positives? Need parse. External review suggested first do positive control/freeze (done, passed 0/5), then build layers. "通过 0/5" likely means positive control suite: 0 of 5 passed. If positive controls failed, evaluation pipeline is broken? Then before anything, fix eval positive controls. But they ask LLM generated factors line. Option (a) shrink to anti-cheat and evaluator, stop generation. Option (b) first complete evaluator/positive controls, then talk generation. Given positive controls 0/5, the correct is (b): 先补齐评估器/正控，再谈生成. But is that "维持投入"? Actually stop generation until evaluator works. If positive controls failed, you can't tell if candidates are bad or evaluator is bad. External evidence says honest eval rejected all; leakage oracle passes corrections. So you need stronger eval. But if current positive control 0/5, evaluation is not even validated. So (b). However option (a) says keep anti-cheat and evaluator, stop generation. That is close. But (b) prioritizes evaluator/positive controls. The question asks only one. I think choose (b). But maybe if evaluator positive controls failed 0/5, building evaluator is the bottleneck. Generation is idle. So (b): freeze generation, fix positive controls/evaluator. Need give判据: If positive controls pass? Maybe "5/5 known positives pass, known negatives reject; then resume generation in small shadow batch. If after N? If cannot get 5/5 within 2 weeks, choose (a)/stop." Since only one, we can say "选 (b)" and clarify generation is paused, not maintained. That satisfies? Option b "先补齐评估器/正控，再谈生成"; yes.

Need maybe mention "反作弊闸" alone not enough. Need positive controls include leakage oracle? Wait external leakage oracle Sharpe 35 passes Deflated Sharpe/PBO. So positive controls should include "leakage oracle must be rejected by anti-leakage screens even if stats corrections pass" and "known legitimate factor accepted" etc. Need criteria for transitioning: 5/5 positive controls pass, 5/5 negative controls reject, pre-registration, frozen holdout, PBO/DSR plus leakage audit. If fail, stop line (a/d). If pass, allow generation only in offline sandbox with no registry live.

4. Decision→execution broken edge: Under "80% robustness fail, 100% security vulns", connecting it should be predicated on what? Constraint no changing order switch. Need answer: Do not connect to live/paper? Paper trading maybe already? "生产端唯一盘中下单者 LLM calls=0; 自动路径移除下单动作; research and execution no edge." It's paper trading? Background "A股量化+纸面交易" maybe paper trading. "唯一盘中下单者" maybe paper? "改变能不能下单默认值" no. So don't connect. If connecting, front conditions: 1) no LLM in execution path; deterministic rules only. 2) frozen risk kernel outside agent, hard limits, kill switch, max position, max orders, rate, price bands, etc. 3) security: signing, secrets isolation, least privilege, no natural-language generated orders, no tool call without schema, replayable audit. 4) positive control in paper/shadow: run N days/ M trades with zero risk violations; fault injection; chaos. 5) robustness: out-of-sample backtest + paper, max drawdown, slippage, rejection, liquidity, limit-up/down, T+1, halts. 6) no human realtime, so conservative. 7) staged: research → shadow signal only, no order; then paper order via deterministic adapter with LLM disabled; then tiny capital? But no changing switch. We can suggest preconditions but not enable. Since user says don't change下单开关. So answer: current broken edge is a feature, not bug. Keep it disconnected. If eventually, preconditions: not before all these. Need quant criteria? They ask "该以什么为前置条件?" We can give. Maybe mark confidence? No need.

Need be careful: "paper trading" maybe already下单? But "自动路径移除了下单动作" maybe no actual order. User says change can order default not do. So we can say within constraint: don't connect; if proposing, only a gated deterministic adapter with switch left off; no code changes to enable.

5. Ordering: Given (a) facts unfinished, (b) A-E four lines, (c) installed but stopped local model. Next two weeks schedule; first command-level first action.
Need propose plan. Priorities? We need not change order switch. We need manage ledger facts and evaluation/control. The question: "未来两周你怎么排先后？给出第一条命令级别的第一个动作." Need suggest first action. Could be: freeze all non-execution changes, inventory and close "facts未做完" ledger? Or fix positive controls? Need decide.

Given system running months无人, many unresolved "facts not done", lines broken, local stopped. We need prioritize facts/data integrity, observability, evaluation. The first command-level action should be safe: create a read-only snapshot/report? Maybe "第一条命令" like:
`python -m ops.ledger report --status unresolved --group-by owner,blocker --output /tmp/ledger_2w.md`
But paths abstract? User said no internal paths. We can say "运行只读账本汇总命令：列出百来项未收口中所有‘事实未做完’项，按阻塞源、证据缺失、可自动验证排序；不写任何状态。" This is command-level enough? They ask "第一条命令级别的第一个动作". We need provide command-like action. We can say "第一条动作：只读导出未收口账本，不修改任何状态、不恢复服务、不接边。" Maybe include abstract command: `ledger export --open --readonly --fields id,type,evidence_required,blocker,auto_verifiable,owner --sort risk`? But internal paths/IDs prohibited? It's okay abstract. Need no internal path/number/credentials. We can avoid actual path.

Then two-week plan:
Week 1:
Day 1: read-only ledger triage; freeze changes except safety. Classify unresolved facts: evaluation controls, data口径, production SLO, factor research. Identify auto-verifiable. Do not restore local model, do not route, do not connect execution.
Day 2-3: Fix evaluation foundation: positive controls 0/5. Define 5 positive + 5 negative controls, frozen data, pre-registration. Since LLM factor line selected (b), this is top technical. Run existing evaluator against known factors/leakage oracle to see false positives. Need positive controls must reject leakage oracle despite DSR/PBO. If evaluator cannot pass, stop generation.
Day 4-5: Ledger fact closure: automate evidence collection for facts未做完; close or mark blocked. Maintain read-only.
Day 6-7: Local model offline evaluation only: if ledger/controls not blocking, build frozen structured task set from historical calls (maybe 200? 1000?) and evaluate local in batch (not resident). No training, no production. Determine Q1 criteria.
Week 2:
Day 8-10: factor line: with evaluator, run known positives/negatives; if 0/5 positive controls persists, choose stop generation. If pass, run pre-registered small generation in sandbox with no registry live; anti-cheat and leakage audits. No production admission.
Day 11-12: production execution edge: formalize invariants and tests only in shadow. Since no order switch, write risk invariants and run against historical/paper logs without enabling. Do not connect. Audit security? Maybe not too much.
Day 13-14: decision review: based on criteria decide local model restore? likely no; routing? no; factor? b; execution? disconnected. Produce a "do not do" list and SLOs.

Question asks "给定 (a) 一批事实未做完存量、(b) A-E 四条线、(c) 已装好但停着的本地模型 —— 未来两周你怎么排先后？" We can prioritize (a) facts ledger and evaluation controls over local model and routing. Because existing unresolved facts are biggest risk and cheap. Then evaluation controls. Then local model offline eval. Then factor line. Execution stays disconnected. Need include first command-level action.

Need also answer "明确标出哪一条你没有把握". We can mark #2. Maybe also #1 thresholds. We can say "没把握：第2条。原因：格式/结构化收益是否超过运维成本，取决于当前调用分布；我只有你给的‘上界约2道题’，不足以精确判断。以下把它降为离线 shadow 是保守选择。" Also "第1条的精确阈值需按 SLO 校准，方向有把握." That is explicit.

Need perhaps discuss "A-E四条线" maybe they mean lines A-E? Actually (A)-(E) are background lines: LLM layer, distillation, factor closed loop, external review order, production. (F) ledger. They ask given (a) ledger, (b) A-E four lines? A-E five lines. We can map.

Need maybe mention external evidence:
- Self-reported uncertainty not usable; don't use as router/fallback.
- Distillation scaling: single student and teacher from scratch => supervised better; no many students; so no distillation.
- Leakage oracle: statistical corrections insufficient; need leakage audit and positive controls.
- Autonomous trading survey: robustness/security first; no live edge.

Need answer each numbered in order. Could structure:

先给结论表:
1 本地小模型：不恢复常驻；只离线评测。恢复判据 A AND B AND C; 退役判据.
2 路由分流：当前不值得做；最多离线 shadow。没把握.
3 LLM因子：选 (b)。
4 断边：保持断开；接边前置...
5 两周排序：先只读清账/评估正控；第一条命令...

Need be precise with criteria values. We need choose values. Since we don't know cost/latency, we can say "默认值；需要按你的SLO校准." Need maybe not over-specify? User asks "什么量的什么值出现时该恢复、什么值出现时该永久退役." So we need give quantities and values. Let's propose:
Local model restore criteria:
- There is a named production task T and a production consumer (not hypothetical) where local is used.
- Frozen eval set of at least 1,000 real historical requests for T, stratified across output schemas. Local must achieve:
  - schema exact match / tool-call validity ≥ 99.5% (or ≥ flagship - 0.5pp, whichever stricter? Since flagship likely ~100. Maybe local ≥99.5% and no more than 0.5pp below flagship).
  - task accuracy/F1 ≥ flagship - 1.0pp; on safety-critical structured fields (order side, price, quantity, symbol, time-in-force) exact 100%? But no order. For any execution-adjacent fields, 100% or not allowed. For non-execution, 99.5.
  - p95 latency ≤ 300 ms? For local 3B maybe. But if offline not. Production restore if p95 ≤ 500ms or ≤ flagship p95/2? Cost per 1k calls ≤ 10% flagship and monthly savings > maintenance cost by 3x.
  - availability ≥ 99.9% for 30 days? But if local service not resident.
  - no security/data leakage issues.
- AND cost/latency/availability SLO: flagship monthly spend > X, or rate limit errors >1%, or p95 > 5s. Without these, no restore.
- If no production consumer or no SLO, default offline only.

Permanent retire criteria:
- After 3 consecutive quarterly offline evaluations (or 3 independent frozen suites) on best candidate tasks, local fails to meet either schema exact ≥99% or task accuracy within 5pp of flagship, or cannot beat flagship cost by 10x at equal accuracy.
- Or 12 months with no production task and no maintenance owner; or any critical security/format failure in shadow that cannot be deterministically bounded.
- Or if the only value is "already installed"; sunk cost not criterion.
Need maybe "恢复" not "常驻": restore only if needed for fallback? But no production consumer. "永久退役" if no task within 6 months? Let's set values.

But maybe if flagship API outage is catastrophic? If no real-time human risk, fallback local could output unsafe trades. But execution disconnected. For research/format, fallback okay. But production only commercial flagship. If API outage, system should fail closed, not route to local. So local fallback not needed for order. For offline eval only.

Question 1: "本地小模型该恢复常驻吗？还是降级为「只在离线评测里出现」？给出判据：什么量的什么值出现时该恢复、什么值出现时该永久退役。"
We can answer:
- 现在：降级为离线评测；不恢复常驻。
- 恢复常驻的判据（全部满足）:
  1. 存在至少一个已命名、非执行路径、有生产消费者的任务，且每月调用量 N ≥ 10k or cost > threshold. Example if旗舰成本 > 3000元/月 or p95 > 5s or 429 rate > 1%; local can save ≥3x including运维.
  2. Frozen eval ≥ 1000 real calls; local schema valid ≥99.5%, semantic exact ≥ flagship - 1pp; unsafe/invalid output ≤0.1%; p95 ≤500ms; 30-day uptime ≥99.9%.
  3. Shadow mode 2 weeks with zero schema violations and zero unhandled fallback; deterministic validator catches all failures; no self-confidence gating.
- Permanent retirement:
  - After 3 quarterly frozen evals, local remains <99% schema or < flagship -5pp on all candidate tasks; or cost saving <1.5x; or security/format incidents >0 in shadow without fix; or 12 months no named production consumer. Retire.

Need "什么量的什么值" enough.

Question 2: Routing. We need maybe if worth? "当前不值得做" or "有条件值得". Given external evidence: self uncertainty not usable. So if doing, first step: shadow offline on frozen structured tasks, measure exact match and cost. Do not: 不恢复常驻；不训练/蒸馏；不生产分流；不用自报不确定度；不让本地模型生成/修改任何交易字段；不碰下单开关/执行链路；不把本地模型作为旗舰 API 失败时的 fallback for execution. Criteria to proceed: local passes Q1 non-execution offline thresholds; flagship cost/latency SLO breached. Otherwise no.
Need mark no把握. "我没有把握：第2条中‘格式/结构化层下沉’是否真的能带来可计量节省，因为缺少调用分布/成本数据；我选择保守：暂不做生产分流。"

Question 3: Pick (b). Explain:
- Why not (c): live=0, positive controls 0/5, external evidence honest eval rejects all LLM factors.
- Why not (a) exactly? Because with positive controls 0/5, you don't know whether evaluator is broken; first fix evaluator. But you must freeze generation. So (b).
- Criteria:
  - 前置：positive controls 5/5 pass (known true factors accepted, known false/leakage oracle rejected), negative controls 5/5 reject, frozen holdout/pre-registration, PBO/DSR + leakage audit, anti-cheat gate tests.
  - If fail after 2 weeks or budget X, then choose (a) or (d). Since only one, say if positive controls cannot be fixed, stop generation (a). But selected (b).
  - Resume generation only in sandbox, candidate N e.g., 100, survival criteria; no live registry until evaluator stable. But no need.

Question 4: Preconditions for connecting decision→execution. Since constraint, don't change switch. Answer: Keep disconnected. If eventually, preconditions:
- No LLM in order path; execution adapter deterministic and schema-validated. LLM can only emit research signals, not orders.
- Risk kernel out-of-process/hard-coded: max order value, max daily turnover, max position, max drawdown, per-symbol limits, price bands, T+1, limit-up/down, halt, liquidity, order rate; cannot be modified by agent.
- Kill switch and fail-closed default; if any component unavailable, no new orders.
- Security: secrets isolation, signed configs, least privilege, no external text to order fields, audit log immutable, replay.
- Validation: positive controls for risk limits; fault injection; paper/shadow for ≥ 20 trading days and ≥ 200 signals with zero risk-limit breaches, zero unauthorized orders; out-of-sample backtest including leakage controls; max drawdown within preset.
- External survey: 80%/100% failures means require adversarial/chaos/security review before any connection.
- Since no real-time human, thresholds stricter; no "autonomous LLM trading".
Within constraint: we can prepare these tests, but not flip switch.

Question 5: Two-week ordering. Need first command-level action. We can say:
First action: "只读导出未收口账本，按‘事实未做完’/‘缺授权’分类，生成两周可验证清单；不改状态。"
Command-like:
`ledger export --open --readonly --classify fact_missing,authorization_missing --sort auto_verifiable,criticality --out -`
No internal paths. Or "运行现有只读账本导出命令（不写回）". Maybe command-level enough.

Two-week schedule:
Day 0 (first 30 min): freeze. Snapshot system state; ensure下单开关不变。Read-only ledger export. Do not restore local model, do not connect edge, do not add factor generation.
Day 1-3: triage ledger. Close/auto-verify facts. Identify blockers. Because many "facts未做完" are cheap risk. Maybe assign no changes to execution.
Day 4-7: evaluation/positive controls for factor line (选b). Build 5 positive + 5 negative controls including leakage oracle. Run. If 0/5, stop generation.
Week2 Day8-10: local model offline eval only. Use frozen structured task set from historical calls; no training. Determine restore/retire per Q1.
Day11-12: routing shadow only if local passes; otherwise cancel.
Day13-14: production edge: document invariants and shadow tests only; no connection. Review decisions.

But question "给定 (a) 一批事实未做完存量、(b) A-E 四条线、(c) 已装好但停着的本地模型 —— 未来两周你怎么排先后？" They might expect ordering: 
1. 存量事实未做完 (F) because it blocks all. 
2. Evaluation controls/positive controls (C/D). 
3. Local model offline (A/B). 
4. Routing (B). 
5. Execution edge (E) last, stays disconnected.
Need maybe "A-E四条线" but A-E are five. We can say "A/B 本地与蒸馏最后；C/D 评估优先；E 保持断边；F 先清。" Good.

Need maybe mention "不改下单开关" throughout. In #4 and #5: no changes to order switch; only tests.

Need maybe "哪条没把握" explicit. Could put at top or end: "没把握：第2条的生产收益判断；第1条具体阈值也需你的成本数据校准，但方向有把握." The instruction: "请逐条回答，并明确标出哪一条你没有把握". We can include after each? Better at end: "没把握的是第2条；另外第1条阈值是按经验默认，需用实际成本校准。" That is explicit. But maybe they want exactly one. We can say "我最没把握：第2条。" Good.

Need maybe include "External evidence implications":
- Leakage oracle -> evaluator must include leakage controls before generation. 
- Self uncertainty -> don't use local self-confidence for routing.
- Distillation scaling -> no distillation; local only zero-shot/eval or supervised narrow task if many examples? Wait single student and teacher exists. The law says teacher exists / many students ⇒ worth; single student and teacher also from scratch ⇒ supervised better. Here teacher exists but single student. Is distillation worth? It says "教师已存在 / 多学生 ⇒ 值得；单学生且教师也要从头训 ⇒ 监督学习更优." Here teacher exists, single student. Not exactly. Teacher exists but single student. The condition "教师已存在 / 多学生" maybe either teacher exists or many students? Ambiguous. It says "教师已存在 / 多学生 ⇒ 值得；单学生且教师也要从头训 ⇒ 监督学习更优." If teacher exists, distillation might be worth? But earlier decision no due to gain upper bound 2 questions. External says if teacher exists, distilling to local could be worth? But single student? Actually "教师已存在 / 多学生 ⇒ 值得" likely means "teacher exists and many students" maybe? The slash could mean and/or. Need not rely heavily. We can say no because current task distribution shows low benefit and no training artifacts. Also local model already installed; no need to train. 
- If routing to local, self uncertainty unreliable; use deterministic validators. But deterministic formatter might not need LLM. If task is truly format/structured, use schemas/parsers; a 3B model only for ambiguous natural language. This is an important point: "格式/结构化层" often better served by deterministic code, not local LLM. So first step: classify calls into deterministic parse vs LLM-needed. If deterministic can handle, don't route to local model; just code. If LLM needed, offline eval. Do not train. This is a nuanced answer.

Need maybe discuss "本地小模型该恢复常驻吗?" If routing to local only for format, deterministic parser may suffice. But if local not resident, cold start? For offline eval, no need resident. For production, if serving, need. We recommend offline.

Need maybe address "A股" specific risks: T+1, price limits, lot size, trading calendar. For execution edge, preconditions include market microstructure invariants. But user asks abstract, no internal paths. We can mention A股 specifics? Background says A股. We can mention T+1,涨跌停,最小变动单位,100股手,交易时段,停牌,流动性,撮合/拒单. Good.

Need maybe include "paper trading" vs live. They said "纸面交易". Constraint no change order switch. If it's paper, maybe order switch controls paper orders. We still don't change.

Need answer in Chinese. Desired oververbosity 5: moderate. But user asks detailed. We can be thorough but not insane. Maybe 2000-3000 Chinese chars. We need include criteria. Let's draft.

Potential structure:

```
结论先行：
1) 现在降级为离线评测，不恢复常驻。
2) 当前不值得做生产路由；最多离线 shadow。没把握的是这条。
3) 选 (b)。
4) 断边保持断开，不接。接的前置...
5) 先清只读账本+正控评估；第一动作...
```

Then details.

Let's refine each.

1. Local model:
- Current: offline only.
- Restore criteria:
  - Named production consumer exists, non-execution, e.g., non-order structured extraction.
  - Flagship SLO breach: monthly cost > threshold (e.g., 3x local total cost incl ops), p95 > 3s, error/rate-limit >1% over 7 days.
  - Frozen eval ≥1000 real calls. Local: schema validity ≥99.5%, field accuracy ≥ flagship -1pp, critical fields 100%, p95 ≤500ms, uptime ≥99.9% in 14-day shadow, invalid/unsafe output ≤0.1%, deterministic validator catches 100% of invalid.
  - 14-day shadow no production writes.
- Permanent retire:
  - 3 consecutive quarterly evals fail schema ≥99% or accuracy within 5pp on all candidate tasks; or cost saving <1.5x after ops; or any shadow security/schema incident not deterministic bounded; or 12 months no named consumer. Then remove service, keep frozen eval maybe archived.
Need maybe "什么值出现时恢复" with values. Good.

2. Routing:
- "方向" treat as: local model for format/structured. Because external self uncertainty unreliable, cannot route by confidence. Because distillation scaling and prior decision, no training. Because format tasks often deterministic, first step: inventory historical flagship calls, label tasks, quantify share and cost. Build frozen eval. If ≥20% calls are non-execution and deterministic validators can verify, and local passes Q1 thresholds, then shadow. Otherwise no.
- First step: "冻结任务集与口径，跑离线 shadow，不常驻、不训练。"
- Do not: do not restore service, train/distill, route live, use self-confidence, route execution/order fields, change order switch, use local as flagship outage fallback for execution.
- Mark no confidence.

3. Factor:
- Select (b).
- Why: positive controls 0/5 means evaluator unvalidated; external leakage oracle can fool DSR/PBO; honest eval rejects all LLM strategies. Generation is not bottleneck; evaluation is. But generation paused.
- Criteria: Before generation resume, positive control 5/5, negative 5/5, leakage oracle rejected despite DSR/PBO, pre-registered holdout, anti-cheat. If after fixed budget (e.g., 2 weeks or 20 engineer-hours) cannot get positive controls pass, switch to (a) or (d) stop generation. Since only one, choose (b). If we must choose one, maybe don't mention switch? We can say "选 (b)；若正控仍 0/5，则等效转 (a)/(d)." That's okay.
- "反作弊闸与评估器保留，生成停到正控通过。"

4. Execution edge:
- Keep disconnected. It's a safety feature. Under survey, 80% robust fail, 100% security vulns, risk limit breach high. Without realtime human, connecting increases tail risk.
- Preconditions if ever:
  1. LLM not in order path. Only deterministic signal adapter.
  2. Hard risk kernel outside agent with A股 rules: max position, daily turnover, order size, price bands, T+1, lot size, halt, liquidity, rate, drawdown kill switch.
  3. Fail-closed, kill switch, no override by agent.
  4. Security: secrets isolation, least privilege, signed config, immutable audit, no natural language to order fields.
  5. Validation: positive controls for risk limits; fault injection; shadow/paper ≥20 trading days, ≥200 signals, zero breaches/unauthorized orders; out-of-sample includes leakage controls; stress scenarios.
  6. Independent review.
- Within constraint: can prepare tests, not flip switch.

5. Order:
- First action: read-only ledger export/triage. "第一条命令级别：运行只读账本导出，按事实未做完/缺授权分类，输出未收口清单；不写回、不改开关."
- Sequence:
  - 0-3 days: ledger triage, close auto-verifiable facts; freeze non-safety changes.
  - 4-7 days: evaluator positive controls (factor line b). Include leakage oracle. Generation paused.
  - 8-10 days: local model offline eval; no restore. Decide per Q1. Routing only if local passes and cost/latency SLO breached.
  - 11-13 days: execution edge invariants and shadow tests only; no connection.
  - 14 days: review and decide: local remains offline/retire; routing no/proceed shadow; factor resume only if controls pass; execution remains disconnected.
- Maybe mention "A-E: E last and unchanged; A/B after C/D; C/D first; F first."

Need maybe answer "给定 A-E 四条线" maybe they expect "先 F，再 C/D，再 A/B，E 不动". We'll state.

Need maybe mention "没有实时人类风控" so all changes to default order are prohibited. We comply.

Need maybe include "哪条没有把握": We can put at end: "没把握：第2条。第1条阈值也需按成本数据校准，但方向明确." This satisfies.

Potential issues: The user asks "请逐条回答，并明确标出哪一条你没有把握". We should mark in answer. Maybe at top:
"没把握：第2条。其余条方向我有把握，但第1条具体阈值需按你的成本/SLO校准。"
Good.

Need ensure not to suggest "恢复常驻" if not. We can say "不恢复". For Q2 "仍值得做吗？" We answer "当前不值得做生产分流；若要，先离线 shadow." That may be seen as not choosing? It's fine. But maybe they ask "若值得..." We can say "不值得投入生产；有条件值得做离线验证." Good.

Need maybe mention "本地 3B 真实调用过 39% 历史量" but now service not resident. The fact it was 39% suggests it had some use. But no current consumer. If production only flagship API, local not needed. If 39% historical, maybe there is a prior use but disabled. Need not.

Need maybe "蒸馏裁决不做" aligns. We can say "不要推翻不做蒸馏的裁决，除非出现多学生或明确 SLO 缺口." Wait external says teacher exists/many students worth. Here single student. So no.

Need maybe "自报不确定度" in routing: don't use. We can mention "路由不能用本地模型自报置信度；必须用确定性 schema/validator 和二值规则."

Need maybe "正控 0/5" interpretation. If it means passed 0/5, yes. If it means "通过 0/5" maybe "0/5 passed". We'll assume. If it means "通过 0/5" as "0 of 5"? Yes.

Let's think about possible alternative for Q3: Could choose (a) because positive controls failed 0/5 and external evidence says honest eval rejects all LLM strategies. But (b) says first complete evaluator/positive controls then talk generation. Since evaluator is broken, (b) is more logical. The question asks "LLM生成因子这条线，只选一个". If we choose (b), we are still investing in evaluator, not generation. That seems right. Need maybe clarify "不是维持投入；生成侧冻结." Good.

Need maybe "判据" for Q3:
- If positive controls pass 5/5 and negative pass 5/5 and leakage oracle rejected, resume generation only offline. 
- If positive controls remain 0/5 after 2 weeks or if evaluator can't reject leakage oracle, choose (a) shrink to anti-cheat/evaluator and stop generation permanently? Actually (a) says shrink to only anti-cheat/evaluator, stop generation. That's next if fail. But we must select one. Maybe say "选 (b)；若失败则不要选 (c)，直接转 (a)/(d)." Fine.

Need maybe "外部证据: leakage oracle Sharpe 35完全通过 Deflated Sharpe/PBO; 一次诚实评估拒绝每一个 LLM 发现的策略." This means statistical corrections insufficient; need leakage audit. Positive controls should include leakage oracle rejection. Good.

Need maybe "autonomous trading agent survey: 80% robustness, 100% security, risk breach 47.6-85.7." For execution edge, we can use these numbers to say preconditions must be much stricter; no realtime human means maybe never connect LLM to order. But question asks "该以什么为前置条件?" We can list.

Need maybe "paper trading" maybe less risk. But still no order switch. We can say even paper, because it changes default and can lead to live, treat as live.

Need maybe "第一条命令级别的第一个动作" should be concrete:
`ledger export --open --readonly --classify fact_missing,authorization_missing --sort auto_verifiable,criticality --out stdout`
But user said no internal paths/编号/凭据. We can phrase without exact command? They asked command-level. We can write:
"第一条命令：只读导出未收口账本（不写回）：`ledger export --open --readonly --classify=fact_missing,authorization_missing --sort=auto_verifiable`。"
This is abstract. Good.

Maybe also "先杀掉/暂停所有非安全变更"? But no command. We can say "先冻结变更，除安全修复外不合并代码；不改下单开关." The first command is ledger export.

Need maybe "未来两周排先后" maybe include day-by-day. We can do bullet list.

Need maybe "哪条没把握" at end:
"没把握的是第2条：本地小模型在格式/结构化层能否带来超过运维成本的节省，我缺少调用分布/成本数据；因此我把它降级为离线 shadow。第1条的具体数值也需按成本校准，但方向（不恢复常驻）有把握。"
This is explicit.

Need ensure not too long? Desired oververbosity 5. We can produce maybe 2000-2500 Chinese chars. That's okay.

Let's draft in Chinese with headings.

Potential final:

```
先标没把握：第2条。...
结论表...
1. ...
```

Let's formulate with precise criteria.

Detailed #1:
"恢复常驻" = local service resident. Criteria:
- 有命名生产消费者，且不在下单/执行路径。
- 旗舰 API 触发明确 SLO 缺口：连续 7 天 429/5xx >1%，或 p95 >3s，或月成本 > 本地全成本 3 倍，且该任务月调用 ≥10k。
- 离线冻结集 ≥1000 条真实历史请求；本地 schema/tool-call 合法率 ≥99.5%；字段准确率 ≥ 旗舰-1pp；安全/执行字段 100%（若有，最好不接）；p95 ≤500ms；14 天 shadow 无效输出 ≤0.1%，确定性校验器拦截 100% 非法输出。
- 全部满足才恢复。否则离线。
"永久退役":
- 连续 3 次季度冻结评测，在最佳候选任务上 schema <99% 或准确率低于旗舰 5pp；或成本节省 <1.5 倍；或 12 个月无命名消费者；或 shadow 出现无法确定性拦截的安全/格式事故。满足任一即可退役。

Need maybe "安全/执行字段 100%" but if execution fields not allowed, we can say "任何可能进入执行链的字段不允许由本地模型产出." Good.

#2:
"当前不值得做生产路由。理由：收益上界小、本地不可达、自报不确定度不可用、单学生蒸馏不优、格式层常可用确定性解析。"
"若要做，第一步：离线 shadow 任务盘点。从历史旗舰调用中筛出非执行结构化请求，冻结至少 1000 条；用旗舰输出作标签，测本地 schema/字段准确率、延迟、成本。"
"不要：不要恢复常驻；不要训练/蒸馏；不要生产分流；不要用置信度路由；不要接执行/下单；不要把它作为旗舰故障时执行 fallback。"
No把握 note.

#3:
"选 (b)。"
"生成侧暂停，先把评估器/正控补齐。当前正控 0/5，无法区分生成差还是评估坏；外部 leakage oracle 说明 DSR/PBO 不够，需 leakage audit。"
"恢复生成判据：正控 5/5 通过，负控 5/5 拒绝，leakage oracle 被拒，预注册/冻结 holdout，反作弊闸生效。若 2 周/固定预算仍不能，转 (a) 停生成。"
Need maybe "选 b" but if fail then a. Good.

#4:
"保持断开。"
"接边前置："
- LLM 不进入订单路径；研究信号→确定性适配器。
- 硬风控核外置：最大仓位、单笔、单日换手、撤单率、价格带、涨跌停、T+1、手数、停牌、流动性、回撤 kill switch；agent 不可覆盖。
- fail-closed、kill switch、不可由 LLM 修改；无实时人则默认不下单。
- 安全：密钥隔离、最小权限、签名配置、不可篡改审计、自然语言不得映射到订单字段。
- 验证：正控/故障注入；shadow/paper ≥20 交易日、≥200 信号、零越界/零未授权；OOS 含泄漏控制。
- 独立复核。
Constraint: "在这些完成前不改开关；两周内只写测试/文档，不接边."

#5:
"排序：F 账本 > C/D 评估正控 > A/B 本地与蒸馏 > E 执行边（不动）。"
Two-week:
- Day0 first command: `ledger export --open --readonly --classify=fact_missing,authorization_missing --sort=auto_verifiable`
- Day1-3: triage ledger; close auto-verifiable; freeze non-safety changes; no order switch.
- Day4-7: factor evaluator positive controls; generation paused; include leakage oracle.
- Day8-10: local model offline eval; no restore; decide restore/retire per #1.
- Day11-12: routing shadow only if local passes and SLO gap; otherwise cancel.
- Day13-14: execution edge invariants/tests only; no connection; review decisions.

Need maybe mention "A-E四条线" maybe "A/B最后，C/D先，E不动". Good.

Need final mark no confidence. We can put at beginning or end. Maybe at end:
"没把握：第2条。第1条阈值也需按实际成本校准，但方向明确。"
This satisfies.

Need ensure no "内部路径/编号/凭据" in command. `ledger export` is abstract. No paths. Good.

Need maybe "全部已抽象化" so don't mention actual paths. Fine.

Potential issue: "通过 0/5" could mean "0/5 passed" or "passed 0/5"? We assume failed. If it meant "已做，通过 0/5" maybe "通过 0/5" weird. We can phrase "若 0/5 表示 5 个正控一个都没过" to be safe? Maybe not. We can say "正控 0/5（按你描述理解为未通过）". Good. But maybe too meta. We can include.

Need maybe "我这边刚检索到的外部证据" They know. We can reference.

Need maybe "没有实时人类风控在场" so for execution, "任何需要人类实时兜底的设计都不合格." Good.

Need maybe "改变能不能下单的默认值，属于不会做" So in #4: "不把建议写成改默认值；只建议前置条件." Good.

Let's produce final. Ensure Chinese. Use headings. Mark no confidence clearly. 

Let's write in final.
