# DeepSeek 顾问（2026-10-08）：「方向反」类处置 + 本地模型 0 消费者的活路

## 我的提问（全文）

你是资深量化研究审计顾问。⚠ 只回答我问的，⛔ 不要复述背景、⛔ 不要客套。

## 事实（全部一手实测，分母已给）

**A. 系统设计（现状）**
- 因子回测有 11 道判决闸；其中一道是**单边**的：`test超额>0 且 |t|>=2`。
- **方向是【事前】定的**：一张登记表给每个因子写死 high/low，是整套设计里**唯一 a-priori 的部分**；
  一份 OOS 审计逐字写「0 强OOS、0 弱OOS」「没有任何一个因子的『活』结论经得起独立样本外检验」。
- 因子库源码逐字写：「三类死法（**方向反** / **接近** / **窄而真**）的**未来用法完全不同**，
  二值 `dead` 会把它们抹平；① **方向反**（7 个）…**必须单独计价**，不是『无用』」
  「若这批因子有价值，价值在『**反向/回避**』侧」。
- ⚠ 但该分类**只存在于散文注释里**，字段结构是 6 个键、**没有任何机读的类别字段**；
  实测 48 条描述里只有 **2 条**提到「反向/反号」。

**B. 我今天的实测（同一个因子，同一份数据，只改方向）**
| 臂 | test 超额/期 | t | 动态成本后 net_t | Deflated Sharpe(去膨胀,T=45) |
|---|---|---|---|---|
| 原方向 | **−0.004153** | −2.959 | −4.181 | 1.3e−07 |
| 翻转后 | **+0.001492** | **+1.126** | −1.193 | **0.163** |
- 两臂**都 FAIL**；翻转后**失败闸数 3 → 5**（`|t|` 2.96→1.13）。
- ⚠ 注意：翻转**不是取负**。`excess = 多头组合收益 − 全宇宙等权均值`，
  所以「反向」是**另一个组合**（底十分位），不是原组合的镜像 ⇒ 幅度只回收约 **36%**。
- ⚠ **n = 1**：这是该流水里**唯一一个**显著反向的候选。

**C. 外部文献（我检索到的）**
- Benjamini–Yekutieli (2005) 方向 FDR：正确做法是**用双侧 p 做 BH，再用统计量的符号宣布方向**；
  ⛔ 而**按方向分两路各跑一次 FDR（split-tails）会把全零错误率翻倍（趋近 2q）**，除非把水平减半。
- Harvey–Liu–Zhu (2016)：因子动物园下新因子门槛 **t > 3.0**。
- 一份**预注册**的因子动物园审计（SSRN）：事前冻结验证设计（年度切分 / NW t / BH(0.10) 认证门 /
  四桶账本 / 三种校准世界下的定量预测）；实测**符号反转**的 null 份额 ≈ **39%**（一个库）/ **22%**（另一个）。
- RFS 稳健性指南：⛔「子样本符号反转只在脚注里提一句、不解释」被列为**反面模式**。

**D. 本地模型那半（另一条线）**
- 一个 3B 本地模型已部署、评测器已支持它（离线可跑）。基线：本地 24/32 vs 云 31/32。
- 路由层已落地，但**没有任何任务指向本地**，默认档是云端旗舰。
- 一位顾问已裁：**现在训练 = 机制自我服务**（格式层上界 ≈ 2 题、语义层不可蒸馏、无消费者），
  并给了**反例**：「若路由加入『云超时/限流/成本阈值触发切本地』，且写库仍走校验+死信，
  那么本地模型服务的是可用性/成本目的，**不算自我服务**」。

## 请裁四件（⚠ 每条：结论 + 一句话理由 + 一个可执行动作）

**Q1.** 「方向反」这一类，**该不该**从散文变成**机读分类**？若该，**谁**是它的消费者
（⛔ 不许答「先登记着」——那等于零消费者）？给**一个具体的落点**。

**Q2.** 把「反向候选」当**新的事前假设**重新登记、重测：⚠ 这**要不要**计入多重检验的 T？
按上面 B-Y 的 split-tails 结论，**怎么计**才不把全零错误率翻倍？给一个**具体数字方案**
（现在 T = 45，反向后是否 46？还是别的）。

**Q3.** ⭐⭐ 我的 n=1 实测说「**翻转救不活**」（3→5 闸失败）。⚠ 这**支持**还是**反对** Q2 的做法？
⚠ 会不会因为 n=1 就**不该**用它支撑任何类结论？⛔ 请直接说我该把这一个数据点写成什么。

**Q4.** 本地模型：除了「云端不可用/限流/超预算 ⇒ 切本地」，还有**别的真消费者**形状吗？
⚠ 若**一个都没有**，请直说「保持 0 消费者、不训」，并给我**向用户交代的一句话**。

## 输出要求
⭐ 每问先结论、再一次理由、再一个动作。⚠ 全文 ≤900 字。⛔ 不要复述我的数据。


### 结论（`content`）

Q1 结论：该。理由：散文分类进不了门禁，反向侧就没有执行者。动作：登记表加机读枚举 `direction_class`；消费者是回测编排器，读 `reversed_significant` 自动生成带 `parent_id` 的反向预注册候选，组合/风险层只消费已过验证的反向标签。

Q2 结论：不计 46。理由：反向与原方向是同一因子的双侧检验，拆两个单边会把全零错误率推向 2q。动作：发现阶段对 45 个因子做双侧 BH，q=0.10，拒绝后按符号宣布方向；若硬分尾，每尾 q/2=0.05，T 仍按 45 个因子计。OOS 确认阶段只对该反向候选单独预注册，T_OOS=1，不得复用原数据。

Q3 结论：支持“必须重测”，反对“翻转必能救活”；不构成对 Q2 统计计法的证据。理由：n=1 且是唯一显著反向候选，不能推类结论。动作：只写成“单例审计：该候选反向后失败闸数 3→5，未通过；不据此推断反向类整体无效或有效。”

Q4 结论：除云端不可用/限流/超预算外，只有“数据不能出域/隐私合规/断网”是另一类真消费者；若你的任务集没有，则保持 0 消费者、不训。理由：无触发场景，训练只服务机制自身。动作：向用户说：“本地模型暂无真实消费场景（合规出域限制或云端不可用/超预算触发均未出现），因此不训练，只保留评测与路由接口待触发。”

### 推理链（`reasoning_content`）

We need answer in Chinese. Need comply: only answer questions, no background restate, no pleasantries. Each Q: conclusion + one-sentence reason + one executable action. Total ≤900 Chinese chars? "字" likely characters. Need be concise. Need solve.

We need think carefully. Q1: Should direction-reverse class become machine-readable classification? Who consumer? Not "register for later", concrete landing. Need identify consumer. Given system has 11 gates, factor library dead classification only prose, source says direction-reverse must be priced separately, value in reverse/avoid side. Need machine-readable. Consumer could be portfolio construction / risk overlay: negative/avoid sleeve? Or factor library API to route to "reverse candidate" queue for re-registration? But Q2 asks re-register reverse candidates as new ex ante hypothesis. So Q1 likely yes. Consumer: OOS audit / multiple testing ledger? Need concrete落点: a controlled field `direction_class` in factor registry that feeds a "reverse-candidate pre-registration queue" consumed by validation pipeline. But Q1 says who is consumer, not just register. Need a concrete consumer: e.g., portfolio optimizer/execution uses it to short bottom decile? But in A, "方向反（7）必须单独计价，不是无用"; "价值在反向/回避侧". So consumer could be "risk-avoidance book": for original factor, instead of long high, if direction reversed, use bottom decile as an avoid/short overlay. But with n=1 and no OOS significance? Hmm.

Q1: "方向反" category from prose to machine-readable. If yes, who consumes? Could be factor selection gate: gate 4? Actually if factor's test excess < 0 and t <= -2, it's direction-reversed. Currently single-sided gate fails it. Machine-readable class allows a pre-registration trigger: when a candidate is direction-reversed, it automatically enters a separate reverse-hypothesis queue with its own signed direction and new T accounting. Consumer is validation pipeline (the gate itself) + capital allocation ledger. Concrete落点: factor registry schema add enum `dir_status ∈ {as_registered, reversed_significant, near_zero, narrow_true, dead}`; the validation orchestrator reads `reversed_significant` and creates a registered reverse hypothesis with `parent_id`, `direction=low`, `alpha_spent=...`. But Q1 asks "谁 consumer" - validation orchestrator is a real consumer. Action: modify registry schema and gate config.

Q2: Treat reverse candidate as new ex ante hypothesis, retest. Does it count into multiple testing T? Need according B-Y split-tails. Correct direction FDR: use two-sided p for BH, use sign to declare direction. If we re-register reverse as new hypothesis, we must account for both original and reverse as two one-sided directions from same two-sided test, not independent? Need T counting.

Current T=45. If we flip original factor as new hypothesis, is T=46? Need determine. Because reverse hypothesis is not independent; it's the opposite tail of same test. If you test original direction and then flip and test again, you are effectively doing a two-sided test? Let's formalize.

We have 45 factors, each has pre-registered direction. The single-sided gate tests H0: excess<=0 vs H1: excess>0? Actually condition `test超额>0 且 |t|>=2` weird: single-sided? They mention "单边：test超额>0 且 |t|>=2". If t negative significant, it fails. That's one-sided positive. But using |t|? It says |t|>=2 with excess>0. Equivalent positive t>=2. So each factor has one one-sided test. T=45 one-sided tests? If we now consider reverse as new hypothesis for the same factor, we are testing H0: excess>=0 vs H1: excess<0? Actually reverse means low-high? If original high/low, reverse is low minus high? Wait B says flipping not negative because excess = long portfolio return − universe mean. Original is top decile? Reverse is bottom decile. Not mirror. So it's a different portfolio, not same test opposite tail. This is important.

If reverse is another portfolio, it is a new hypothesis, not just opposite sign of same statistic. Then T should increase. But B-Y split-tails conclusion about direction FDR: if you have two-sided p and declare direction, don't split tails. If you re-register reverse as new hypothesis, you are selecting direction based on observed sign. That's post-hoc. To avoid inflating FDR, you need account for selection. Options: include it in T as +1? Or use BH on two-sided p with T=45? Let's parse.

B-Y (2005) direction FDR: Correct: use two-sided p for BH, then sign. Wrong: split tails (separate FDR for positive and negative) doubles all-zero error rate ~2q unless halve level. So for each factor, if you want direction discovery, perform BH on two-sided p-values at q, then for rejected ones declare direction by sign. That means you don't have separate tests for original and reverse; the two-sided test is one hypothesis with two possible directions. Thus T remains 45, not 46. If you re-register reverse as new ex ante hypothesis after observing sign, that's data-dependent. To maintain validity, you can't just add to T=46. Need either: (a) treat as direction discovery under B-Y: use two-sided p for all 45, BH q=0.10, then sign; no extra count. But the reverse hypothesis is selected, so if you want it as a new pre-registered hypothesis, it must be tested on independent data, and its p-value must be included in the family. If same data, it's not new ex ante. If new data (OOS), T for that family? The 45 original were already tested on in-sample; the reverse candidate is selected from them. For OOS validation, the family size for OOS could be number of selected candidates. But if you re-register one reverse, T? Need concrete number.

Question: "把「反向候选」当新的事前假设重新登记、重测：⚠ 这要不要计入多重检验的 T？按上面 B-Y 的 split-tails 结论，怎么计才不把全零错误率翻倍？给一个具体数字方案（现在 T = 45，反向后是否 46？还是别的）。"

We need answer: Do not simply 46. Because reverse is not independent and selected by sign. Use two-sided p for original 45, BH at q, then sign. If you still want a separate reverse hypothesis on same data, count it as 45 families? Let's think.

Current setup: 11 gates, one gate is one-sided. They have 45 factors. If we change to direction-agnostic, we should replace the one-sided gate with two-sided p for BH. For each factor, one two-sided test. T=45. Direction declared after BH. That avoids split-tails doubling. If a factor is significant in reverse, you can label it reversed. Then if you "re-register reverse as new ex ante hypothesis" and retest on same data, that's double dipping: you are testing the same null again in opposite direction. To avoid doubling all-zero error, you must either not count it as new (it's the same two-sided test) or if counted, apply a correction. Specifically, split-tails wrong: if you run BH on original one-sided at q and separately BH on reverse one-sided at q, the all-zero rate goes to ~2q. To fix, use q/2 for each tail, or equivalently keep one BH on two-sided p at q. So if you must have separate directional families, set each tail's FDR level to q/2 = 0.05 for q=0.10. Then T? T remains 45 per tail? Wait split-tails: you have 45 original directions and 45 reverse directions = 90 one-sided tests? But they are paired. B-Y says correct is two-sided. If you insist on split-tails, halve q. So for T=45 factors, you have 90 one-sided hypotheses? But original and reverse are not independent; for each factor, if you test both directions, that's two one-sided tests equivalent to one two-sided test. T_effective = 45 two-sided tests. If you use BH on two-sided p, T=45. If you use split-tails with q/2, each tail family has m=45, but q=0.05. That controls? The paper says split-tails doubles all-zero error unless level halved. So concrete: keep T=45 (two-sided), q=0.10. Do not make T=46. If you re-register only the observed reverse as a new hypothesis and test on fresh OOS data, then for that OOS family, T = number of pre-registered reverse candidates, not 46. For n=1, T=1? But if you selected it from 45, you must account selection: use the original two-sided p for selection, then OOS test is confirmatory. Maybe family T=1 for that OOS? But selection effect? Better: T remains 45 for discovery; reverse candidate is a direction label, not a new test. If you re-test on OOS, you can use T=1 for that candidate but it must be truly independent and pre-registered. However, the question asks "现在 T = 45，反向后是否 46？还是别的". Answer: 不是 46；在发现阶段 T 仍为 45（双侧 BH），方向只作为符号；若分尾，则每尾 BH 用 q/2=0.05，等效 T=45/尾，不是 90? Hmm.

Let's read B-Y: Direction FDR. Suppose m hypotheses, each has two-sided p. BH at q. Reject, declare sign. This controls directional FDR. If instead split tails: test positive and negative separately with BH at q. All-zero error rate approaches 2q. To fix, use q/2 in each tail. So if you have m=45 two-sided, split into 45 positive and 45 negative one-sided? Actually each factor has a pre-registered direction, so only one tail per factor. The reverse candidate is the other tail for the same factor. If you now test both original and reverse, you have 90 one-sided tests. But they are not independent. B-Y says correct is 45 two-sided tests. So T_effective=45. If you insist on 90 one-sided, use q/2. But the number T? The multiple testing count should be 45, not 46. Because the reverse hypothesis is the same two-sided null, same factor, same data. Adding it as 46 undercounts the dependence and selection. So answer: T=45 two-sided; q=0.10. If you re-register reverse as a new hypothesis in a separate confirmatory OOS, then T_OOS = number of such pre-registered reverse hypotheses (for this one, 1), but that OOS must not reuse the same data and must include the selection step in the pre-registration. For the current in-sample retest, it is not a new hypothesis; T stays 45.

Q3: My n=1 says flip doesn't save (3→5 gates fail). Does this support or oppose Q2? Does n=1 mean shouldn't use to support any class conclusion? What should I write this data point as?

Need answer: It neither supports nor opposes Q2 as class-level; it supports only that this specific flip is not a rescue. n=1 cannot support any class conclusion. Write it as a case study / counterexample: "For one candidate, flipping direction increased gate failures and did not save it; do not infer that reverse class is worthless." It opposes the naive "flip any failed factor to save it" but supports Q2's principle? Q2 is about accounting, not about flipping saving. It supports Q2's caution? Actually Q2 says if treating reverse as new hypothesis, account correctly. The n=1 shows flipping not miracle, so you shouldn't inflate T by adding every flip? Wait Q2: should reverse candidate be counted as new hypothesis? If you do, T? The n=1 says flipping doesn't save; so maybe you don't need to add it as new hypothesis because it's not a new viable hypothesis? But that's not a statistical reason. The question: "我的 n=1 实测说「翻转救不活」（3→5 闸失败）。这支持还是反对 Q2 的做法？会不会因为 n=1 就不该用它支撑任何类结论？请直接说我该把这一个数据点写成什么。"

Q2's做法: treat reverse candidate as new ex ante hypothesis and re-test. Does n=1 support or oppose? It is one instance where reverse failed. It supports the *practice of actually retesting* rather than assuming reverse is valuable; it does not oppose the multiple-testing accounting. But as class conclusion, n=1 cannot. So write: "单例结果：该因子反向重测后失败闸数由3增至5，未通过；不能据此推断反向类整体无效。" That is a case note in audit ledger, not a class-level claim. Also note it is the only significant reverse candidate in pipeline, so it is not a sample of reverse class; it's the selected extreme, so even less generalizable.

Q4: Local model: besides cloud unavailable/rate limit/over budget => switch local, any other real consumer shapes? If none, say keep 0 consumers, don't train. Give one sentence to user.

Need think of other real consumer shapes for local model. The local model half: 3B local deployed, evaluator supports it, baseline 24/32 vs cloud 31/32. Routing layer landed, no tasks指向本地, default cloud flagship. Consultant: now training = mechanism self-serving (format layer upper bound ~2 questions, semantic layer not distillable, no consumer), gave counterexample: if routing adds "cloud timeout/rate-limit/cost threshold trigger local", and writing DB still goes through validation+dead letter, then local serves availability/cost, not self-serving.

Question: "除了「云端不可用/限流/超预算 ⇒ 切本地」，还有别的真消费者形状吗？若一个都没有，请直说「保持 0 消费者、不训」，并给我向用户交代的一句话。"

Need identify other real consumer shapes. Possibilities:
- Privacy/compliance: data cannot leave premise / PII redaction / sensitive data local. That's a real consumer shape: data residency, privacy, offline/air-gapped. If tasks involve sensitive data, local model is required. Does that exist? Not mentioned. But question asks "还有别的真消费者形状吗？" Could be any real consumer shape. We can say: data residency/隐私合规（不能出域）是唯一可能的其他形状；若你的任务集没有这类数据，则没有。 Also maybe deterministic batch high volume where cloud cost too high? That's cost threshold already. Latency? Local can reduce latency for small model if cloud network latency dominates, but baseline local worse 24/32 vs 31/32; for simple classification/extraction, local could be faster/cheaper. But if quality matters, not. "真消费者" means actual use case where local model's output is consumed and validated. The counterexample includes routing trigger and validation. Another shape: local as fallback for cloud soft-failure? Already. Privacy/regulated data is distinct.

If none, say keep 0 consumers, don't train. Provide one sentence to user: "本地模型目前没有合规/隐私或可用性/成本触发等真实消费场景，故不投入训练，仅保留现有离线评测；待出现不可出域或云端不可用/超预算的 SLO 时再启用。" But that's more than one sentence? Need one sentence. Also must be direct.

Need ensure total ≤900字. We can write concise. Need no restate background. Structure:
Q1 结论：该。理由：... 动作：...
Q2 结论：不计 46；T 仍 45 双侧 BH，方向只宣布；若硬分尾，每尾 q/2=0.05。理由：... 动作：...
Q3 结论：不支撑也不反对 Q2 的统计计法；只证明该例翻转无效。n=1 不能推类结论。动作：写成“单例：该候选反向重测失败闸数 3→5，未通过；不作反向类整体结论。”
Q4 结论：除云不可用/限流/超预算外，只有“数据不能出域/隐私合规”是可能真消费者；若你没有此类任务，保持 0 消费者、不训。理由：... 动作/交代：给用户一句。

Need refine Q1: Who consumer? Let's be specific. "验证编排器 + 资金/风险簿". But maybe "下游的 reverse-candidate 队列" is not consumer? The question says not allowed "先登记着". So consumer must use it. Concrete落点: "在因子登记表加 enum `direction_class`，由回测闸读取：当 `excess<0 且 t<=-2` 时，自动生成 `parent_id` 的 reverse 假设，进入下一轮预注册验证；组合层只消费已通过验证的反向标签，用于回避/反向敞口。" That's two consumers. But Q1 asks "谁 is its consumer? Give one concrete落点." We can say consumer is the validation orchestrator (not human) and portfolio risk overlay. But one concrete落点: "回测闸的方向裁决函数". Maybe better: "消费者是门禁编排器：它读该字段决定是否把该因子送入反向预注册队列；不是研究员的散文。" Action: "在 registry schema 加 `direction_class` 并改 gate 7 为读它。"

Q2 numerical scheme: Need be precise. Current T=45. If we switch to direction-aware: Use two-sided p for each factor, BH q=0.10 over 45. Reject then sign. So T=45, not 46. If you insist on separate reverse family, split-tails must use q/2=0.05 per tail; but that's equivalent to two-sided BH q=0.10? Actually B-Y says correct is two-sided BH at q, then sign. If you do split-tails with q/2, it controls? Yes. But number? If you have original one-sided and reverse one-sided for each factor, you'd have 90 tests. But B-Y says split-tails at q/2 controls directional FDR? Let's verify. In B-Y 2005, if you use BH on two-sided p at q, you control directional FDR. If you split tails, you can use BH at q/2 in each tail? Hmm. The all-zero error rate for split-tails using BH at q is 2q. To control at q, use q/2. So yes. But if you have m=45 factors and you pre-register both directions for each? That would be 90 one-sided tests, but for each factor the two one-sided p-values sum to 1? Actually two-sided p = 2*min(p_positive, p_negative). If you split, you are doing two one-sided tests per factor. The number of hypotheses is 90, but they are dependent. Applying BH at q/2 to each tail might be conservative? The paper's recommendation is use two-sided p. So we can say: "不要按 46 算；按 45 个双侧检验算。若坚持分两路，每路 BH 水平 0.05，T 仍按 45 个因子（不是 90 或 46）。" Is T=45 or 90? The question asks "现在 T=45，反向后是否 46？还是别的". Answer: "不是 46；发现阶段 T=45（双侧）。若分尾，T 仍按 45 个因子、每尾 q/2=0.05；不要新增一个独立计数。" That seems good.

But wait: They currently have T=45. The reverse candidate is one of 45. If you treat it as new ex ante hypothesis, you might think T=46. But because it's derived from same factor, you should not count as 46. However, if you re-register it as a new hypothesis after seeing the data, it is not ex ante. To be ex ante, you must have pre-registered both directions for all 45? Then T? Let's think: Suppose you decide before looking: for each factor, I will test original direction; if it fails, I will test reverse direction. That's a two-stage adaptive procedure. The multiple testing T for the family? The family is 45 original + 45 reverse? But reverse only tested if original fails. This is like a gatekeeping procedure. The total number of hypotheses is 90? But they are not independent. B-Y says correct is two-sided. So if you want to account properly, use two-sided p for all 45. That means you don't need a separate reverse hypothesis. The reverse is just the sign of the significant two-sided result. So T=45. If you want to re-test on OOS, then the OOS family is the number of selected candidates, which is data-dependent. But for the in-sample discovery, T=45.

Q3: n=1. It says flip doesn't save. Write as "单例审计记录：该候选反向重测后失败闸数 3→5，未通过；仅说明此例不可救，不作反向类整体结论。" That satisfies.

Q4: Need maybe mention "数据不能出域/隐私合规" as other real consumer. If none, keep 0. The question says "除了...还有别的真消费者形状吗？若一个都没有，请直说..." So we can answer: "有，且只有一类：合规/隐私/断网场景（数据不能出域、必须本地推理）。若你的任务集没有这类数据，则没有其他真消费者。" Then action: "保持 0 消费者、不训。" Then user sentence. Need ensure "向用户交代的一句话" maybe: "本地模型暂无真实消费场景（合规出域限制或云端不可用/超预算触发均未出现），因此不训练，只保留评测与路由接口待触发。" That's one sentence.

Need keep under 900 Chinese characters. Let's draft.

Potential final:

Q1 结论：该。理由：散文分类无法进入门禁，方向反的“单独计价”就没有执行者。动作：在因子登记表加机读枚举 `direction_class`，消费者是回测编排器：它读 `reversed_significant` 自动生成带 `parent_id` 的反向预注册候选；组合/风险层只消费已过验证的反向标签做回避或反向敞口。

Q2 结论：不计 46。理由：反向与原方向是同一因子的双侧检验，拆成两个单边会把全零错误率推向 2q。动作：发现阶段改为对 45 个因子做双侧 BH，q=0.10，拒绝后按符号宣布方向；若硬分尾，每尾 q/2=0.05，T 仍按 45 个因子计。OOS 确认阶段只对该反向候选单独预注册，T_OOS=1，且不得复用原数据。

Q3 结论：不支撑也不反对 Q2 的统计计法；只反对“翻转必能救活”。理由：n=1 且是唯一显著反向候选，不能推类结论。动作：写成“单例审计：该候选反向后失败闸数 3→5，未通过；不据此推断反向类整体无效或有效。”

Q4 结论：除云端不可用/限流/超预算外，只有“数据不能出域/隐私合规/断网”是另一类真消费者；若你的任务集没有，则保持 0 消费者、不训。理由：没有触发场景，训练只服务机制自身。动作：向用户说：“本地模型暂无真实消费场景（合规出域限制或云端不可用/超预算触发均未出现），因此不训练，只保留评测与路由接口待触发。”

Check total chars: roughly 500-600. Good.

Need ensure Q1 "谁 consumer" explicitly. I said 回测编排器. Also组合/风险层. That's two. The question says "谁是它的消费者（不许答先登记着——那等于零消费者）？给一个具体落点。" My action: registry schema and gate. Consumer is回测编排器. Good.

Q2 "具体数字方案" I gave: T=45, q=0.10, if split q/2=0.05. OOS T=1. Good.

Q3 "支持还是反对 Q2 的做法？" I said neither; only opposes naive flip. But maybe they want: Does n=1 support Q2's practice of re-testing? It supports re-testing but not counting as new? Hmm. Let's parse: Q2 is "把反向候选当新的事前假设重新登记、重测". The n=1实测 says flipping doesn't save. Does this support or oppose Q2's做法? If Q2 says treat reverse as new hypothesis and retest, then n=1 supports the need to retest (because it failed), but it does not support the idea that reverse candidates are valuable. It doesn't provide evidence on multiple testing accounting. So "不支撑也不反对 Q2 的统计计法" is safe. But maybe they ask "支持还是反对 Q2 的做法?" We can say "支持『必须重测』，反对『把翻转当救援』；不构成对 T 计法的证据." That's more direct. Let's adjust.

Q4: "若一个都没有，请直说..." I said if no compliance tasks, none. That satisfies. But maybe they want "保持 0 消费者、不训" exactly. I can bold that.

Need final with no restating background. Ensure no fluff. No "结论：" repeated? It's okay.

Need maybe mention "Deflated Sharpe" etc? Not needed.

Let's final in Chinese. Keep ≤900. Ensure no Markdown table? Fine.

Final answer should be exactly four sections. Use Q1 etc. No intro. No pleasantries. Use concise bullet lines.

Let's final.
