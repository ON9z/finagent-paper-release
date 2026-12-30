# DeepSeek 咨询（2026-10-01）：执行层闸门的**三值产出**与「上界」的实现形状

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 触发条件（逐字）：用户长期授权「遇裁决/方向/设计 ⇒ 先分析 → 问顾问 →
>    深度思考 → 决策最优后**执行到底**」；本轮用户再次点名「裁决、设计类请你先分析思考
>    （然后利用一切手段包括但不限于网络、文献\开源社区），详细内容通过 deepseek 顾问」。
> ⚠ 本条是**实现形状**决定 —— 形状类错**测试抓不到**，外部视角是唯一探针。

## 我的提问（全文）

> 你是资深量化系统架构师 + 形式化方法顾问。请**只给判断与可执行形状**，⛔ 不要复述背景、⛔ 不要泛泛而谈。
> 
> 【场景】单人维护的研究系统。有一个「研究准入闸门」模块：判断**一个候选信号在某只标的上是否可执行**（买得到吗）。
> 它要求：纯函数、无 I/O、可喂靶。设计权威明确规定：
> 
> > 「产出必须是【三值】+ 标明拒的是哪个口径 —— 否则会**把执行层问题记成研究结论**（"买不到" 被读成 "因子不成立"）。」
> 
> 三条判据：
> ① 参与率上限：计划量 ≤ P% × 可成交量，超限拒绝。
> ② 冲击成本：impact = k × sqrt(Q/V)，扣掉冲击后的日收益均值 <0 拒绝。
> ③ 按可成交量**折算后**的边际夏普 ≤0 拒绝。⚠ ③ 的输入是**组合层**统计量，本模块**结构上拿不到**
> （设计文档自己写着「组合层不在本模块里」）。
> 
> 【现状】实现返回 `(passed: bool, reasons: list[str])` —— 二值裁决 + 理由向量。
> ⛔ 缺第三态。而三条判据里，③ **在这次调用中根本没被判**，可 `passed` 照样是 True。
> 
> 【我的设计草案】
> - 每条判据一个状态 ∈ {通过, 拒绝, **未判**}；
> - 总体裁定按 Kleene 折叠：有「拒绝」⇒ 拒绝；否则有「未判」⇒ **未知**；否则 ⇒ 通过；
> - 「未知」的来源就是 ③ 未被判（另有一个入口把已算好的数注入后重算裁定）；
> - **删掉那个 `passed` 布尔**（怕有人写 `if v.passed:` 把「未知」静默折成「已拒/未拒」）；
> - 三种处置：通过 ⇒ 准入；拒绝 ⇒ 进**观察池**（⛔ 不进失败库）；未知 ⇒ **挂起**（既不准入也不进池）。
> 
> 【请判】
> Q1. 「未判 ⇒ 未知」这个折叠对吗？还是说**部分裁定**本身就是隐患（应当拒绝输出总体裁定，直到三条全判）？请批判。
> Q2. 删掉那个布尔是否正确？还是保留更安全？
> Q3. 「未知」的正确处置是**挂起**（fail-closed，不积累观测）还是**带标记放行**（fail-open）？两者代价分别是什么？
> Q4. 有没有我没想到的第四种状态 / 第四种处置（比如「判据不适用」 vs 「判据判不了」）？
> 
> 【第二部分】判据 ② 的系数 k 在本项目**不可点识别**（没有真实成交数据）。设计权威写明：
> 
> > 「能给的**是上界不是点**：某个估计量把信息驱动的价变也算成冲击 ⇒ **系统性高估** ⇒ 对成本闸门是**保守正确方向**。」
> 
> 并且列了两行来源：标定出来的上界；兜底上界（= 文献上界 × 一个**任意的** 1.25 倍，⛔ 非标定值）。
> 要求：**参数无默认值**（不传就抛）**且**必须有「上界」这个概念。
> 
> Q5. 怎么让「这是**上界**不是点估计」成为**载荷**（load-bearing）而不是一句注释？我看到的形状：
> 　(a) 必填的来源枚举 {标定上界, 兜底上界}；(b) 必填布尔标志；(c) 用一个值对象顶掉裸浮点；(d) 类型层面**根本不允许**点估计。
> 　请选一个并说理由；并说：**点估计该不该在类型里存在**（本项目造不出点估计，但模块是通用的）？
> Q6. 我的读法：k 是上界 ⇒ 高估成本 ⇒ **拒绝是"保守正确"**、**通过是"强结论"**（最坏情况仍可接受）。
> 　⇒ 那么「拒绝」必须被措辞成「**可能没问题、但证不出来**」，⛔ 不是「这个因子不行」。
> 　这个**不对称**该不该写进**裁决对象本身**（而不是只留在文档里）？
> 
> 【第三部分】判据 ① 是一个参与率上限。实测：本项目单票金额 ≈ 中位股成交额的 1e-4 量级
> ⇒ 参与率比那个上限**低约 400 倍** ⇒ 它**当前永不触发**。设计权威说它的真身是
> 「**资金量级变化的传感器**」，⛔ 不是日常门禁；并警告「留一个抄来的 10% 摆在那里 ⇒ 它会**看起来在工作**」。
> 
> Q7. 我打算把它做成一个纯函数：`定位(单票金额, 可成交额) -> {参与率, 相对上限的倍率, constrains: bool}`，
> 　让闸门与展示路径**共用这一个定义**（现在那个谓词被写了两遍）。够吗？constrains 该**存**还是该**导出**？
> Q8. 自证（喂靶）我打算双向：当前量级 ⇒ False，**且** 400 倍量级 ⇒ True。还有什么方向必须测
> 　（正好等于上限？刚好低于？）才不至于「单向断言」？
> 
> ## 输出要求
> 每问一段：先给**结论**（我该怎么做），再给**一句话理由**，最后给**可复跑的判据**（一句话能跑、能变红的那种）。
> ⛔ 不要写"建议咨询专业人士"；⛔ 不要重复我的背景。⚠ 全文 **1800 字以内**。

### 结论（`content`）

Q1 结论：折叠对，但须拆成「裁定对象」与「放行命令」。有拒绝⇒拒绝；无拒绝且有未判⇒未知；全通过⇒通过。部分裁定不是隐患，把未知当放行才是。  
理由：不知道不是否，也不能让缺失判据洗掉已知拒绝。  
判据：`fold([REJECT,UNJUDGED])==REJECT`；`fold([PASS,UNJUDGED])==UNJUDGED`；`approve(UNJUDGED)` 必须失败。

Q2 结论：删。若兼容必须保留，只能私有且 `require_pass()` 在未知时抛错，公开字段禁止叫 `passed`。  
理由：布尔是静默折叠入口。  
判据：构造 `UNJUDGED` 后 `hasattr(v,"passed")==False`；调用 `approve(v)` 抛 `Indeterminate`。

Q3 结论：未知挂起，fail-closed。拒绝进观察池；未知不积累观测、不进失败库。  
理由：unknown 下执行或计数都会把执行层缺失污染研究样本。  
判据：任何 `UNJUDGED` 只能进 `pending`，不得增 `observation/failure` 计数；`REJECT` 入统计时标 `non_research_failure`。

Q4 结论：有第四态：`NOT_APPLICABLE`（不适用）与 `ERROR`（判不了因输入非法）必须分开。  
理由：N/A 折成通过会藏后门，ERROR 折成未知会掩盖 bug。  
判据：`N/A` 必须由 `applicable(...)==false` 证明；`ERROR` 不进 fold，直接 fail-fast。

Q5 结论：选 d，以 c+a 实现：API 只收 `UpperBound{k, provenance: Calibrated|Fallback}`；本项目不暴露点估计类型。通用时另立 `PointEstimate`，但不能传给本闸门。  
理由：枚举/布尔可伪造，类型边界才让「上界」载荷化。  
判据：`gate(k=0.1)` 与 `gate(PointEstimate(0.1))` 编译/测试均失败；只能 `UpperBound(Calibrated)` 或 `UpperBound(Fallback(lit*1.25))`。

Q6 结论：写进裁决对象。字段如 `reject_kind=NOT_PROVABLY_ADMISSIBLE`、`pass_kind=STRONG_UNDER_UPPER_BOUND`、`attribution=EXECUTION_COST`。  
理由：只在文档写，下游仍会把拒绝读成因子失败。  
判据：所有 impact 拒绝路径必须 `reject_kind != FACTOR_INVALID`；任何写 `FACTOR_INVALID` 的测试变红。

Q7 结论：不够，缺 `limit`。做成 `locate(notional, adv, limit_pct)->Participation{ratio, multiple}`；`constrains` 导出不存：`multiple > 1`。  
理由：存布尔会与阈值或数据版本脱钩。  
判据：属性测试 `gate_reject_1 == (locate(...).multiple > 1)`；全库无第二处 `P%` 谓词。

Q8 结论：必须测边界与非法。测 `multiple={1-ε,1,1+ε,0,∞,NaN}`；`adv=0`、`limit=0`、负值应 `ERROR`，不得 False。  
理由：等号规则是 `≤`，`>1` 才拒绝；单向断言测不出翻转错误。  
判据：表驱动 `1.0 => constrains=False`，`nextafter(1,∞) => True`，`volume=0 => ERROR`。

### 推理链（`reasoning_content`）

We need answer in Chinese, concise, per question conclusion, one-sentence reason, runnable criterion. <=1800 chars? User says 1800字以内. Need obey. Need only judgments and executable shapes. Need answer Q1-Q8. Need likely include code shapes maybe. Need not restate background. Need critical. Let's craft.

Need think deeply.

Q1: Is "未判 ⇒ 未知" fold correct? Or partial adjudication itself hazard; should refuse overall verdict until all three judged? Need judge. Since module structurally can't get ③, cannot output pass. But can output "unknown due to missing input". Is partial verdict okay? Need Kleene strong? For safety, overall must be three-valued. Partial adjudication not hazard if verdict carries missing criteria and cannot be coerced to bool. But there is nuance: If a criterion rejects, overall reject regardless of missing. Is that okay? Yes if reject means "not executable under known conservative bound"; missing doesn't rescue. If no reject, unknown. So "未判=>未知 unless already reject" is correct. But must prohibit "unknown as pass"; needs top-level type. If policy requires full adjudication for release, then output can be verdict with unknown, not abstain. But "should refuse overall verdict until all judged" only for final execution approval; internal gate should produce partial verdict. Design authority says produce three-valued + which criterion. So answer: keep partial, but separate "裁定对象" from "放行命令". Overall verdict unknown is allowed; no pass unless all pass. Criteria: `fold(statuses) != PASS when any UNJUDGED and no REJECT`; and `assert not hasattr(verdict,'passed')`.

Q2: Delete bool correct? Yes. But maybe keep `is_admissible()` returning bool? No, if it collapses unknown. Safer delete public bool. Internal pattern match only. If compatibility needed, provide `require_admissible()` that raises on unknown. Criterion: constructing verdict with unknown and passed True should be type error / test fails. In Python maybe no passed attr.

Q3: Unknown handling: hang/fail-closed vs tagged pass/fail-open. For research admission? If unknown is due missing portfolio criterion, fail-closed: do not execute, do not count as factor failure. Do not enter observation pool? "挂起" means no accumulation. But maybe if no execution, can still collect market data? Need cost. Fail-closed costs false negatives/opportunity, stuck queue, starvation; fail-open costs silent execution-layer losses and pollutes research conclusions. Since purpose avoid execution issues as research conclusions, unknown must not enter failure/observation as factor evidence. Hang as "pending execution decision"; maybe record metadata for later injection, not performance sample. Criterion: any `UNJUDGED` cannot increment observation/failure counters; only `PENDING` queue. If fail-open, need tag and exclude from factor stats. Choose fail-closed.

Q4: Fourth state/disposition: Not Applicable vs Cannot Judge. Yes. Need distinguish `NOT_APPLICABLE` (criterion structurally irrelevant, e.g. no participation limit for cash?) from `UNJUDGED` (applicable but missing input). Also `ERROR`? invalid/malformed input? K missing should throw not verdict? "判不了" due unavailable input vs "不适用" due domain. Dispositions: pass, reject/observation pool, unknown/hang, not_applicable? Fold: not_applicable neutral only if justified by predicate. But for safety, N/A shouldn't be pass unless criterion is truly out of scope; else hidden bypass. Maybe fourth disposition: "deferred until input injected" vs "not applicable". Also "out of scope" at criterion level. Another state: "rejected but non-binding"? Maybe no. Answer includes N/A and ERROR (invalid input) separate from UNJUDGED. ERROR throw/fail-fast, not verdict. Criterion: `N/A` requires `applicable(...) == false`; otherwise invalid.

Q5: k upper bound load-bearing. Options. Need choose. I'd choose (d) type-level no point estimates for this project, or (c)+(a). Need parse: module generic but project cannot produce point. Requirement: parameter no default and must have upper bound concept. How make load-bearing? Use value object `UpperBound` with provenance enum calibrated/fallback, not bare float. Type-level disallow point estimates for this module. But if generic? Could have two types: `ImpactCoefficient::Point` and `UpperBound`; gate accepts only `UpperBound`. For project, constructor for Point unavailable? Since module generic maybe allow Point only via explicit conversion? But if allow point, someone may pass point as bound. Better parameter type `UpperBound` and no `Point` in this module's API. If generic future, define type parameter/policy requiring bound; don't expose bare float. Option (a) enum alone can be forged with any value; (b) bool flag is weak; (c) value object good; (d) type-level is strongest. Pick d implemented via c+a. Point estimates should not exist in this module's type; if generic, point requires explicit `LowerBound`? Actually for cost gate, point k is not a bound; cannot be used. If need generic, point can exist elsewhere but cannot satisfy `ImpactBound`. Criterion: compile/test fail when `Gate::new(k=0.1)` or `PointK` passed; only `UpperBound::calibrated(x)` or `UpperBound::fallback(lit, 1.25)`.

Q6: Asymmetry in verdict object? Yes. "Reject" must mean "cannot prove acceptable under conservative bound", not "factor false". Put into verdict object as `decision_basis: ConservativeBound`, `reject_reason: NotProvablyAdmissible`? Actually reject due cost bound high. Need not just doc. The object should have `epistemic_status`/`reject_kind`: `EvidenceAgainst` vs `CannotRuleOut`? Wait with upper bound high: If impact upper bound makes post-cost mean <0, then actual impact <= bound? Let's check: k upper bound means estimated impact >= actual? If impact = k*sqrt(Q/V), k upper bound => computed impact is upper bound on true impact (assuming sqrt known). If even with upper bound deduction mean <0, then true post-cost mean <= computed <0, so reject is strong against admissibility? Wait the user says "k 是上界 ⇒ 高估成本 ⇒ 拒绝是'保守正确'、通过是'强结论'（最坏情况仍可接受）". Hmm opposite? Let's parse: If k upper bound, impact computed is too high. If computed impact causes post-cost mean <0, reject. But since true cost lower, true post-cost might be positive. So rejection is conservative false negative: "possibly okay but cannot prove". If computed impact still post-cost mean >=0, then true cost <= computed, so true post-cost >= computed >=0: pass is strong. So user phrasing correct. So reject should be "not proven admissible under conservative cost", not "factor invalid". Need write asymmetry into verdict object. E.g. fields `pass_strength = StrongUnderUpperBound`, `reject_strength = ConservativeFalseNegative`, `failure_attribution = ExecutionPolicyNotResearch`. Criterion: `verdict.reject.kind == NOT_PROVABLY_ADMISSIBLE` and no code path writes `FACTOR_INVALID` for impact reject. Also observation pool? Earlier reject -> observation pool, not failure library. Need maybe "reject" disposition should be "cost-blocked/observation pool" not "factor failed". Good.

Q7: Participation function. Pure function `locate(notional, volume) -> {participation, multiple_of_limit, constrains}`. Is enough? Need constrains stored or derived? It should be derived, not stored, to avoid stale threshold. But if threshold is parameter, derive from limit too. The function should take limit as parameter? Current signature missing limit. Need `locate(notional, adv, limit_pct) -> Participation` and `constrains = ratio > 1`. `constrains` should be derived, not stored. Sharing definition: one canonical `participation_ratio` and `limit_multiple`; gate uses `multiple > 1`, display uses same. Need avoid two predicates. Criterion: property test: for all x, `gate.reject_1 == (loc.multiple > 1)` and `loc.constrains == loc.multiple > 1`; no duplicate `P%` literals. Also ratio relative to limit. Maybe "constrains" is boolean derived at call. Store? No, because threshold changes. If frozen? Store only if object bound to limit and immutable. But generally derive.

Q8: Self-test directions. Current False at current scale and True at 400x. Need boundary: exactly equal to limit (not constraining if ≤; constraining if >? Depends rule: 计划量 ≤ P% × volume. So over limit if >. At equal: pass. Need test just below, exactly, just above. Also zero volume? negative/invalid? Missing/NaN? Non-finite. Threshold P=0? volume=0. Very large. Also monotonicity: ratio increasing in notional decreasing in volume. Cross-check gate uses same. Need test `limit_pct` changes constrains without changing participation. Also float tolerance: exact boundary with rational arithmetic? Criterion: table tests for {0, 0.999999, 1, 1.000001, 400} of `multiple`; and `volume=0` returns invalid/undefined not false. Also test `constrains` not stored. Need mention equality semantics.

Need keep under 1800 Chinese chars. Need format each answer with 结论, 理由, 判据. 8 questions. We can compress. Need final.

Let's draft with bullets. Need avoid background. Need "只给判断与可执行形状". We can use code snippets. Need within 1800字. Chinese char count maybe around 1500. Let's craft.

Potential final:

Q1 结论：折叠对，但须拆成“裁定对象”与“放行命令”。有拒绝→拒绝；无拒绝且有未判→未知；全通过→通过。禁止在未知时输出放行。理由：不知道不是否，也不能让缺失判据把已知拒绝洗掉。判据：`assert fold([REJECT,UNJUDGED])==REJECT; assert fold([PASS,UNJUDGED])==UNJUDGED; assert not approve(UNJUDGED)`.

Q2 删。若兼容需保留，只允许私有/抛错 `require_pass()`，禁止 `passed` 字段。理由：布尔是静默折叠入口。判据：构造 UNJUDGED 后 `hasattr(v,'passed')==False`；若调用 `approve(v)` 必须抛 `Indeterminate`。

Q3 挂起 fail-closed。拒绝进观察池，未知挂起不积累观测。理由：unknown 下执行或计数都会把执行层缺失污染研究样本。代价：挂起=机会成本/队列饥饿/选择偏差；放行=亏损+污染结论。判据：任何 UNJUDGED 不能增加 observation/failure 计数，只能进 `pending` 队列；`pass`/`reject` 才可入统计且 reject 标记 `non_research_failure`。

Q4 有：不适用 vs 判不了。加 `NOT_APPLICABLE`（结构上该判据不适用于该标的/策略）与 `ERROR`（输入非法/缺失非“未判”，应抛）。理由：把 N/A 折成通过会藏后门，把 ERROR 折成未知会掩盖 bug。判据：`N/A` 必须由 `applicable(...)==false` 证明；否则非法；`ERROR` 不进 fold，直接 fail-fast。

Q5 选 d，以 c+a 实现：API 只收 `UpperBound{k, provenance}`，本项目不暴露点估计类型；若未来通用，另立 `PointEstimate`，不能传给本闸门。理由：枚举/布尔可伪造，类型边界才让“上界”载荷化。判据：编译/测试 `gate(k=0.1)` 和 `gate(PointEstimate(0.1))` 均失败；只能 `UpperBound(Calibrated)` 或 `UpperBound(Fallback(1.25*lit))`。

Q6 写进裁决对象。字段如 `reject_kind=NOT_PROVABLY_ADMISSIBLE`、`pass_kind=STRONG_UNDER_UPPER_BOUND`、`attribution=EXECUTION_COST`。理由：措辞若只在文档，下游仍会把拒绝当因子失败。判据：所有 impact 拒绝路径必须产出 `reject_kind!=FACTOR_INVALID`；任何写 `FACTOR_INVALID` 的测试变红。

Q7 不够，缺 limit。做成 `locate(notional, adv, limit_pct)->Participation{ratio, multiple}`，`constrains` 导出不存：`multiple > 1`。理由：存布尔会与阈值/数据版本脱钩。判据：属性测试 `gate_reject_1 == (locate(...).multiple > 1)`，且全库无第二处 `P%` 谓词。

Q8 必须测边界与非法。测 `multiple={1-ε,1,1+ε,0,∞,NaN}`；`adv=0`、`limit=0`、负值应 ERROR/未定义，不得 False。理由：等号规则是 ≤，`>1` 才拒绝；单向断言测不出翻转错误。判据：表驱动测试 `1.0 => constrains=False`，`nextafter(1,∞) => True`，`0 volume => ERROR`。

Need ensure Q1 "部分裁定 itself hazard" maybe mention: partial okay for internal verdict but not for final approval. Good.

Need mention Q7 "constrains存还是导出": derived. Good.

Need Q5 point estimates should exist? "本项目造不出点估计，但模块通用": My answer: In this module's type, no. If generic, separate type and explicit adapter proving upper bound. Point estimate should not satisfy bound. Need mention.

Need final under 1800 Chinese chars. This draft around maybe 1200. Good.

Need maybe no background restatement. Fine.

Need ensure "每问一段：先给结论，再给一句话理由，最后给可复跑的判据". Our bullets have 结论/理由/判据. For each Q. Good.

Need maybe Q1: "未判=>未知" fold correct? "还是说部分裁定本身就是隐患" Need explicitly: 部分裁定不是隐患，只要它是“裁定对象”而非“放行命令”；若把未知当总体放行才是。 Good.

Q2: "删掉那个布尔是否正确？还是保留更安全？" Answer delete. Maybe "保留更不安全". Good.

Q3: answer. Good.

Q4: answer. Good.

Q5: answer. Good.

Q6: answer. Good.

Q7: answer. Good.

Q8: answer. Good.

Need final only. Ensure no meta. Use Chinese. Keep concise.
