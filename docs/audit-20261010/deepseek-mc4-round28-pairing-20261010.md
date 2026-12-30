# DeepSeek 咨询（2026-10-10 · 第 28 轮）：审「配对口径」这个器具改动 + 冻结方式

> ⚠ 触发：实测发现决策门的隐含假设在【两臂都训练过】时不成立，会把真效应判成没效应。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ 接着 MC-4 第 27 轮。这次不是问方向，是**请你审一个我已经动了的器具改动**。⛔ 别护着我上一轮的话。
> 
> 【A. 我发现了什么（实测，不是推断）】
> 我读了判决器具 `scripts/mc4_decision_gate.py` 的源码，它自己注释逐字写着：
>   「配对：B 无训练种子 ⇒ 用其均值当常数；σ_Δ = σ_T」
> ⇒ 这条假设 = 【对照臂是确定性的】。它对「未训练基线 vs 训练臂」成立。
> ⚠ **但 §8.2 要比的是 C0（训练过）vs A（训练过）—— 两臂都带种子方差**，假设被违反。
> 
> 我构造了一个**已知真值**的夹具来量这条假设的代价（真效应 = 同 seed 配对 Δ **恒 +10/类、σ_Δ = 0**）：
>   · 旧口径（非配对）⇒ **95% 下界 = −1.07**、判决 = **「不可区分 / 未胜」** ⇒ **把真效应判成没效应**
>   · 这正是我担心的一类错：**器具本身让 headline 实验失去判决力**。
> 
> 【B. 我改了什么（⛔ 默认路径零改动，已逐字复现旧数）】
> 加 `--pair-by seed`：同 seed 逐对作差，σ_Δ 改用**差值**的 σ。
>   · ⚠ `eval json` **没有 seed 字段**（实测 keys = `n/n_empty/summary/total`）⇒ 配对**只能从路径取**（`…/s20261011/eval_ruler.json` 或 `…/s20261011_eval.json`）；取不到 ⇒ **rc=2 报错**，不静默降级。
>   · 聚合也只用共同 seed；两臂 seed 不齐 ⇒ **列出被丢弃的 seed**（⛔ 不静默丢）。
> 自证（改前记录当基准，⛔ 不取自改动后）：
>   | 自证 | 期望 | 实测 |
>   |---|---|---|
>   | A 零方差 `q4_Tf16_r*` | 硬故障 rc=3 | ✅ rc=3 |
>   | B 真退化 `q4_ctrl_base*` vs `q4_baseB_r*` | extract Δ=−5.33 / 下界 −6.77 / 阈 4.00 | ✅ **逐字复现** |
>   | C 默认口径 `q4_baseB_r*` vs `q4_basef16*` | macro Δ=+0.0157 / 下界 +0.0089 / σ=0.0027 / rc=0 | ✅ **逐字复现**（⇒ 默认零改动） |
>   | P1 配对·真效应 +10/类 | 配对⇒判胜；非配对⇒判不可区分 | ✅ 配对四条件全过；同数据非配对下界=−1.07 |
>   | P2 配对·反向 −10/类 | **也必须否** + 子类否决触发 | ✅ 四条件全 ⛔ + 4 类全 `子类回归` |
> 
> 【C. 我判「不需要问」的地方（⛔ 若判错请直接说）】
> 我原来在 §5.2 里逐字写过「宣布胜利需：1. **配对同 seed 的 Δ 均值 > 0**」。
> ⇒ 我读成：**配对是标准里已经声明的口径**，器具只是没实现它（因为先服务了「无种子对照臂」）。
> 所以我把它当「补上已声明的设计」，⛔ 不是「新立一套判据」。这个读法对吗？
> 
> 【D. 蒸馏 v2 的冻结方式（机制适配问题）】
> 顾问第 27 轮说「蒸馏 v2 冻结」。本仓**已有**预注册机制 `docs/v3-preregistry.jsonl`
> （append-only + 链式哈希，写入器 `src/agent/preregistry.py`），⚠ **但它按【因子】定形**：
> 必填 `factor`/`windows`/`direction`/`construct`，且 `windows` 被强制 `int()`；
> `docs/preregistration-layered-validation.md` 的三层表也是「上组合/过滤器/记录」的**因子**分层。
> 本对象 = **训练/蒸馏方法**，⛔ 不是因子 ⇒ 硬塞要在 `windows` 编一个假值。
> ⇒ 我改用本仓**另一条既有惯例**（`evals/run.py` 旁记 `harness_sha256`；`v3-preregistry.chainhash` 是旁挂哈希）：
>    写 `docs/mc4-distill-v2-frozen-20261010.md`（≤1 页，只含形状+硬门+停手条件）+ **旁挂 `.sha256`**
>    （哈希⛔ 不写进正文 —— 自指结构上不可能；实测哈希 `eba7a157…`，读回核基准 = 旁挂文件）。
> 
> 【E. 正在跑（GPU 串行）】多 seed 补测（4 新 seed，约 2 小时）→ 之后 §8.2 C0 vs A（计划每臂 3 seed）。
>     ⏳ 目前只完成 1 个 seed。**§8.2 的判决将【用】上面这个改过的器具** —— 所以这次问在你看到数之前。
> 
> ════ 请逐条裁（⛔ 别顺着我；我上面哪句读错直接说） ════
> 
> 【Q1】⭐ 我加 `--pair-by seed` 这件事：**该不该做**？若该做，**该不该把它设成"两臂都训练过时【必须】"**？
>       ⚠ 我担心的是：**加了口径 = 多一个能事后挑的东西**（旧口径保守、新口径更易判胜 ⇒ 存在"挑口径"的空间）。
>       请给**防止事后挑口径**的落法（例如：什么时候用哪个口径必须**在跑之前**写死？写在哪？）。
> 【Q2】⚠ 配对统计我用的是**单样本 t**（差值的一样本 CI，`t_{n-1,0.975}`）。k=3/5 时样本极小。
>       这个选择对吗？若对，**k 小到什么程度就该只报"不可区分"**？若不对，请给替代。
> 【Q3】⭐ §8.2 的设计我是否需要改：**每臂 3 个 seed**（共 6 次训练，约 2 小时）够不够？
>       判据该怎么写才**不会**出现「Δ 为正但很小 ⇒ 既不能说胜也不能说负」的悬空结论？
>       ⛔ 请给一个**可执行的停止条件**，别给"看情况"。
> 【Q4】⚠ 什么观察能证明「我这次改器具」是错的？给**可观测信号**，⛔ 别说"出问题就回滚"。
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
> · 可引用反制：「存在≠有意：代码库是沉积层」·「可见的阈值会被优化掉」·「代理量当锚点会双向错」·
>   「半个修复比没有修复更误导」·「判据的粒度不得粗于事实的粒度」·
>   「优化类任务没有『完成』，只有『停止』」·「在变化前后读数相同的证据，判不了这次变化」·
>   「一条不在自动通路上的断言 = 不存在」。

### 结论（`content`）

先裁 C：**半对，不能说全对**。  
「配对同 seed 的 Δ 均值 > 0」如果 §5.2 原文真是这么写的，那“配对”确实是已声明口径，你补实现不叫新立判据。  
但 §5.2 那句话**不蕴含**：用差值 σ、用单样本 t、用 95% 下界、共同 seed 交集、缺失 seed 怎么办、子类否决怎么触发、阈取多少。你这次补的不是一条，而是一组**决策细则**。方向对，但别把它说成“只是把已声明的设计补上”——细则仍然必须跑前冻结。

---

## Q1：`--pair-by seed` 该不该做？该不该“两臂都训练过时必须”？

**该做。**  
旧注释的假设是「对照臂无训练种子 ⇒ 常数」；§8.2 是 C0 trained vs A trained，两臂都有种子方差，旧口径用的是错误误差模型。继续用旧口径，不是“保守”，而是回答了另一个问题：它把 seed 间方差混进 σ_Δ，可能让真效应判成不可区分。

但正确落法不是给一个可选开关。应是：

> **两臂都训练且同一 seed 列表 ⇒ `same_seed` 配对是唯一合法判决口径。**  
> 两臂都训练但 seed 不配对 ⇒ 用两样本 Welch，不是回退旧 `σ_Δ=σ_T`。  
> 对照臂无种子/确定性 ⇒ 才用旧的常数对照口径。

所以不是“两臂训练过时必须”，而是：**由设计元数据决定唯一口径**。官方通路不能让人在旧/新口径之间选。

防止事后挑口径的落法：

1. 跑 §8.2 前写死一个 policy 文件，例如  
   `docs/mc4-analysis-plan-20261010.json` + `.sha256`，字段至少：
   - arms = C0/A
   - seeds = 预注册 seed 列表
   - pairing = same_seed
   - estimator = paired_t_ci
   - alpha = 0.05
   - N = 5
   - delta_min = 你的最小行动阈
   - missing_seed = fail
   - subclass_gate = 预注册子类列表/规则
2. 官方入口脚本/Makefile 硬编码：  
   `--pair-by seed --policy docs/mc4-analysis-plan-...json`
   `--pair-by` 只给测试/遗留分析用，不给 §8.2 人工传。
3. gate 必须读 policy 并校验 hash；policy 缺失、hash 不符、CLI 与 policy 冲突 ⇒ `rc=2`。
4. 两臂 seed 不齐时，你现在“列出被丢弃 seed 后继续聚合共同 seed”仍然危险。  
   对 headline，**丢任何预注册 seed 都应 no decision / rc=2**。列出被丢弃 seed 不是充分防护，因为它仍然允许在子集上出判决。
5. `eval json` 没 seed、从路径取 seed 是临时桥，不是最终锚点。  
   判据粒度不得粗于事实粒度：判决按 seed 配对，数据就必须带 seed。最好写进 eval JSON 或 sidecar run manifest。若暂时只能路径取，policy 必须固定正则，并与训练 manifest 的 seed 核对；否则就是“代理量当锚点”。

---

## Q2：配对用单样本 t 对吗？k=3/5 够吗？

**统计形式对。**  
配对设计下，令 `D_i = score_C0(seed_i) - score_A(seed_i)`，对 `D_i` 做单样本 t CI：

`mean(D) ± t_{n-1,0.975} * s_D / sqrt(n)`

这是标准配对 t 区间。问题不在公式，在 n。

**k=3 不够做 headline 胜判。**  
k=3 时 `t_{2,0.975}=4.303`，区间极宽；即使不看 t，三对全同号，符号检验单侧 p=0.125，也不到 0.05。  
所以：

- k≤4：只报 pilot / 不可区分 / 需更多 seed，不出 confirmatory 胜。
- k=5：最低可接受，能开始出 headline 判决。
- 如效应不预期极大，建议 k=7。
- n 很小时不要幻想 bootstrap/非参数能救；n=5 下它们也不稳。可把 t CI 当主判，同时报告所有 `D_i` 作为透明度检查。

---

## Q3：每臂 3 seed 够不够？停止条件怎么写？

**每臂 3 seed，对 §8.2 headline 不够。改到至少每臂 5 seed；能上 7 更好。**  
如果只能跑 3，那 §8.2 只能算 pilot，不能拿来宣布胜/负。

判决规则建议这样写死：

令 `Δ = mean(D)`，`L/U` 为配对 t 的 95% 下/上界，`δ_min` 是跑前定义的最小行动效应。  
你的旧阈如果是 4.00，且量纲一致，就把 `δ_min=4.00` 写进 policy；不能看结果再调。

- **胜**：`L > δ_min`，且所有预注册 seed 都在，且子类否决全过，且 policy/hash 匹配。
- **负/失败**：`U < -δ_min`，或预注册硬故障/子类回归触发。
- **不可区分**：其余全部。  
  特别地：`L > 0` 但 `L ≤ δ_min`，不是胜；`U < 0` 但 `U ≥ -δ_min`，也不是负。这样就不会出现“正但很小”的悬空胜。

停止条件：

> 跑恰好 N 个预注册 seed 对。N 跑完后只算一次判决。  
> 若结果为胜/负，停止。  
> 若为不可区分，停止并报告不可区分；不得因结果接近而追加 seed。  
> 若任一预注册 seed 缺失，除非 policy 预先定义“缺失即不可区分”，否则 rc=2，不判决。

想中途加 seed 可以，但必须事先设计 sequential alpha spending，而不是看到结果后补。

---

## Q4：什么观察能证明你这次改器具是错的？

以下任一出现，就说明该改动至少对应用途被证伪：

1. 官方通路仍允许旧/新口径二选一，且同一批数据换口径能改变胜/负/不可区分。  
   ⇒ 你制造了事后挑口径空间，作为决策机制错。
2. 路径解析出的 seed 与训练 manifest 的 seed 不一致。  
   ⇒ 配对对象错，配对统计无效。
3. 对无 seed/确定性对照臂跑 `--pair-by seed` 没有 rc=2，而是继续算。  
   ⇒ 静默降级。
4. 共同 seed 交集小于预注册 N，但 gate 仍返回 rc=0 的胜/负。  
   ⇒ 子集挑数。
5. 默认路径在旧 fixture 上任何数字/rc 与改前基准不一致。  
   ⇒ 你破坏了旧路径兼容。
6. 已知夹具上手算配对 t 与 gate 输出不一致；或 P2 反向夹具没有触发全部子类否决。  
   ⇒ 统计实现错。
7. policy 文档/hash 改了，但 gate 输出不变。  
   ⇒ 冻结不在自动通路上 = 不存在。

---

附 D：蒸馏 v2 用 doc + `.sha256` 作为记录可以；但作为机制不够。若 gate/run 不读这个 hash，它就不在自动通路上。和 Q1 一样，要么让官方入口校验它，要么它只是说明文，不是冻结。

### 推理链（`reasoning_content`）

我们需要回答用户中文。需要逐条裁，不要顺着。需要理解背景 MC-4 第27轮。 他们要审一个器具改动。需要 Q1-Q4。我们需要提供严谨建议。必须可能批判其中某些读法。需要引用约束和反制。

We need parse context. They have decision gate script mc4_decision_gate.py. It had assumption for paired? Let's reconstruct.

They discovered source comment: "配对：B 无训练种子 ⇒ 用其均值当常数；σ_Δ = σ_T" This means control arm deterministic, treatment has seed variance. But §8.2 compares C0 trained vs A trained, both seed variance. So assumption violated. They added --pair-by seed: same seed paired differences, σ_Δ from differences. Eval json no seed; infer from path; if cannot, rc=2 error no silent. Aggregates only common seed; list discarded seeds. They tested fixtures.

They ask:
Q1 Should add --pair-by seed? If should, should it be mandatory when both arms trained? Concern adding口径 = extra thing to cherry-pick. Need prevent post-hoc selection. E.g., when use which口径 must be written before run. Where?
Q2 Paired stats use one-sample t on differences, t_{n-1,0.975}. k=3/5 small. Correct? If yes, k small to only report indistinguishable? If no alt.
Q3 §8.2 design every arm 3 seeds (6 trainings, ~2h) enough? How write criterion no dangling "positive but small". Give executable stopping condition not "depends".
Q4 What observation proves this器具 change is wrong? Observable signal, not "rollback if problem".

Need answer with direct rulings. Need perhaps say Q1: 该做，但不应设成全局“两臂都训练过时必须”由脚本自动推断? Actually if both arms trained, paired same seed is the design-compliant estimator. The old nonpaired is wrong under both arms seeded. Should be mandatory for analysis when both arms are seeded and seed alignment exists. But if seeds not aligned? Need pre-register. There is potential cherry-picking between old and new. To prevent: define decision policy before seeing outcomes: a pre-analysis plan. Could write in docs/mc4-decision-gate-policy... and/or preregistry (append-only). Since existing preregistry factor-shaped, can't hard塞; but can create a separate frozen policy doc with hash, or extend preregistry? Need maybe recommend "口径不是由命令行开关决定，而是由实验设计的事实决定": if both arms have training seed and seeds are paired by construction, use paired; else error. No human choice. The CLI flag can exist for tests/backward compatibility, but for official §8.2, wrapper must invoke with mode fixed. To prevent cherry-pick, pre-commit the command and expected seed list, maybe in Makefile/run manifest. "一条不在自动通路上的断言 = 不存在": so policy must be in automated pipeline. Better: add a meta field in run config? Existing eval json lacks seed. Need fix data schema: each arm's run manifest includes seed, arm, training method, code hash; decision gate consumes manifest, not path. If no seed in eval json, path parsing is fragile. Should maybe require a sidecar manifest per eval. But they already added path extraction. Need critique: using path to infer seed violates "判据的粒度不得粗于事实的粒度"? Actually seed is fact; path is proxy. "代理量当锚点会双向错." Need say: path inference is a bridge, not final. Should write seed into eval JSON or sidecar manifest. Otherwise if path changes or naming convention, error. But since rc=2 no silent, acceptable interim. However for official decision, we should require explicit seed metadata.

Q1 ruling: 改动正确? Yes, because old assumption violated; paired same-seed is standard. But "必须" not just when both trained? It should be mandatory when the experimental unit is seed and both arms are trained; if not pair possible, cannot compute valid σ_Δ; must not fall back to old nonpaired. Old nonpaired is only valid when one arm deterministic/no seed. So decision gate should enforce by design metadata: `variance_model` or `pairing` derived from arm metadata. For §8.2, pair-by seed mandatory. For old baseline comparisons where B no seed, unpaired/deterministic control. The gate should not allow `--pair-by none` on two seeded arms. It can allow for legacy only if explicitly `--legacy-unpaired` and mark inconclusive? Better: For official, reject. For tests, fixture can force. Need mention "旧口径保守" is not safe: conservative only in this fixture, but wrong estimator can be anti-conservative in others (e.g., correlated seeds or unequal variance). "半个修复比没有修复更误导" if only CLI flag exists but not wired.

Prevent post-hoc: pre-register analysis plan before §8.2 run: in append-only file (maybe `docs/mc4-decision-policy-20261010.md` with sha256, or extend preregistry with a `type:method` record? They said existing preregistry factor-shaped. Could append to preregistry? It requires factor/windows/direction/construct and int windows. Hard塞 fake value not good. But maybe create new JSONL `docs/mc4-analysis-preregistry.jsonl` with schema `kind`, `created_at`, `run_ids`, `estimator`, `pairing`, `alpha`, `min_k`, `stopping`, `hash`. But they already used another convention for distill freeze. Need say "写在哪": must be in automatic pipeline config that decision gate reads, not just prose. E.g., a `decision_policy.yaml` or `mc4_analysis_plan.json` committed before outcomes. Include hash in run manifest. The gate refuses if policy hash/plan mismatch. For §8.2, before seeing result, freeze: arms C0/A, seeds list, pairing=same_seed, statistic=one-sample t CI lower bound, alpha=0.05, min k=5? stopping conditions, direction. If seeds not all complete, no decision? Need decide.

Q2: Single-sample t on paired differences is the standard paired t-test/CI under iid normal differences. But with k=3/5, t CI is valid only under normality and independent seeds. Seed variation may not be normal; t quantile huge for k=3 (t_{2,0.975}=4.303). With k=3, CI very wide; likely inconclusive. Is it "对吗"? Yes as default, but with small k, decision power low. Need perhaps recommend using nonparametric? With n=3, no meaningful nonparametric CI. Better use bootstrap? Also tiny. Use t is OK for estimation, but decision rule must account small n. Need define minimum k for confirmatory victory. If k<5? Need maybe say for confirmatory §8.2 require k>=5 per arm? They planned 3. If k=3, only "不可区分" unless effect enormous and all paired differences same sign? But they have P1 k? Their fixture P1 maybe n? They said k=3/5. Need give threshold. We need choose. We can say: For k≤4, t-based 95% lower bound is too unstable for a victory claim; do not allow "胜" unless all differences >0 and lower bound > margin? Wait lower bound with k=3 can be positive if differences huge. But power? The question: "k 小到什么程度就该只报不可区分". Need answer: If k<5? Or k<6? Let's reason.

They plan §8.2 every arm 3 seeds (6 runs). Is 3 enough? With n=3, paired t 95% lower bound = mean - 4.303*s/sqrt(3) = mean - 2.484*s. To exceed 0, mean > 2.484*s. If effect size Cohen's dz = mean/s = 0.4, need n ~? For 80% power paired t one-sided alpha .05, n ~ (2.5/0.4)^2? Actually n=(z_{1-alpha}+z_{1-beta})^2/dz^2 = (1.645+0.84)^2/dz^2 =6.18/dz^2. dz=1 =>7, dz=1.5=>3. To make lower bound >0 with n=3, need t_{2}=4.303, lower=mean - 4.303*s/sqrt3 = mean -2.484s. Need dz>2.484. So only very large effects. Thus 3 seeds only detects huge effects. If expected effect maybe 0.0157 macro with sigma 0.0027 => dz ~5.8? Actually old unpaired macro Δ=0.0157, σ=0.0027, effect size huge. But if paired σ_Δ smaller, maybe okay. But generally 3 is weak. For headline, should use at least 5? For confirmatory, if k=3, cannot claim victory unless lower bound > 0 and all seeds same sign and effect size >? But lower bound already handles. But due to t, if lower bound >0, it's statistically significant. The issue is power, not validity. To avoid "positive but small" dangling, need predefine a minimum practically relevant effect (SESOI) and a decision rule with three outcomes: 胜 if lower bound > δ_min; 负 if upper bound < -δ_min; else 不可区分/停手. But if they only care sign? They mention "Δ 为正但很小 ⇒ 既不能说胜也不能说负". Need stop condition. They want executable stopping. We can propose: Before run, set δ_min (minimum meaningful improvement) in same units (e.g., macro score? per class?). Then after n pre-registered seeds:
- 胜: paired 95% lower bound > δ_min AND no subclass regression (as per P2) AND all required seeds present.
- 负: paired 95% upper bound < -δ_min OR subclass regression triggers? Actually if negative worse.
- 停手/不可区分: CI overlaps [−δ_min, δ_min]. This prevents "positive but small" as victory. But what if Δ positive but lower bound >0 but <δ_min: rule says not胜, no further training? Stop condition: after n seeds, if not胜, stop (do not extend seeds to fish). If they want decide whether to continue, predefine futility: if lower bound < δ_min after interim? But no peeking. They currently only complete 1 seed. They ask stopping condition. Need executable. Could be: Run exactly 5 seeds per arm? They planned 3. If 3 not enough, maybe do sequential? But sequential peeking requires alpha spending. To avoid cherry-picking, predefine fixed n. If after fixed n inconclusive, stop and report inconclusive; do not add seeds based on result. If they can afford, choose n=5 or 7 based on power for δ_min. Need compute? Need maybe recommend: 3 seeds is not enough for confirmatory; raise to at least 5 (or 7) per arm. But they said ~2 hours for 4 new seeds? Actually each training maybe 20 min? 6 trainings ~2h. If 5 per arm = 10 runs ~3.3h. Maybe acceptable. Need give explicit. But we don't know variance. Could do power calculation using pilot variance? But using pilot to set n can be okay if pre-registered after pilot but before outcome? They already have 1 seed. Need not造数. We can say: Use the first completed seed? Can't estimate variance with 1. Can use prior/default: if not known, predefine minimum detectable effect and n=5. For k=3, only detect dz≥2.5. If expected dz<2.5, 3 is underpowered. In their old macro σ=0.0027 and Δ=0.0157, dz=5.8, so 3 maybe enough for that effect. But paired σ_Δ could be small. However if true effect small, 3 inconclusive.

Need maybe answer Q2: t is correct for paired CI if differences iid normal; with k=3, t quantile 4.303. Use exact paired t. But for n<5, I would not allow "胜" except if lower bound > δ_min and all pairs positive? Wait lower bound already. But small n means low power. The decision rule can still allow victory if CI is tight enough. If k=3 and lower bound > δ_min, that's strong evidence under t assumptions. But with n=3, normality is questionable. Could require k≥5 for confirmatory. The question asks "k 小到什么程度就该只报不可区分". I can say: k≤3 cannot produce a confirmatory "胜" in §8.2 unless the effect is so large that all 3 pairs exceed δ_min and a paired t lower bound > δ_min; but because k≤3, I would not accept it as headline; only as pilot. For headline, min k=5. If k=3, result is at most "pilot/不可区分" unless pre-registered as small-n confirmatory with exact sign test? Hmm.

Maybe better: Statistical validity doesn't set a hard k threshold; decision policy does. But if forced: k<5 => no confirmatory victory; report "不可区分/需更多seed" but not automatically run more. However they want stop condition. So set min k=5 for §8.2. That means their planned 3 seeds is insufficient. Should change to 5 per arm. Is 5 enough? With n=5, t_{4,0.975}=2.776; lower=mean -1.242*s. Need dz>1.242. For 80% power one-sided α .05, n=5 detects dz~1.24? Actually power formula n=(1.645+0.84)^2/dz^2=6.18/dz^2; for n=5 dz=1.11. So 5 okay for large effects. If expected dz around 1, 5 borderline. Maybe 6 or 7. They ask 3 seeds enough? I'd say no for confirmatory; minimum 5, preferably 7 if effect plausible. But they can only afford? They have 2h for 4 new seeds; 10 runs ~3.5h. Not huge. I'd recommend 5 per arm. But if time constrained, 3 only as pilot, not decision.

Need Q3: design change: Yes, change per-arm seeds from 3 to at least 5 (or 7) and freeze seed list. Criterion: define δ_min before run. Use paired t lower/upper bound. Decision rule:
Let D_i = Score_C0(seed_i) - Score_A(seed_i)? Need direction. Need know C0 vs A. They said true effect +10/class maybe C0 vs A? Need maybe not specify. We can define improvement direction. Let Δ = mean(D). Lower L = Δ - t_{n-1,0.975} * s_D/√n, upper U = Δ + t...*.
Predefine δ_min >0 as minimum meaningful improvement. 
- 胜: L > δ_min AND no subclass gate violation AND all n seed pairs present AND code/hash/policy match.
- 负/失败: U < -δ_min OR any pre-registered subclass regression (if any) OR hard failure (rc=3).
- 不可区分/停止: L ≤ δ_min ≤ U? More precisely if not胜 and not负, stop and report inconclusive. But if L>0 but <δ_min, not胜; if U<0 but >-δ_min, not负? Actually if effect negative small, maybe also inconclusive. If U< -δ_min then negative. If L > δ_min then positive. If interval entirely below δ_min? Need include negative. Maybe:
   - 胜 if L > δ_min.
   - 负 if U < -δ_min.
   - 否则 不可区分（包括 L>0 but small or U<0 but small）。
This avoids "positive but small" victory.
What if δ_min=0? Then positive significant wins, negative significant loses, overlap inconclusive. But they worry small positive. So δ_min must be pre-set >0. Need set δ_min based on practical significance. How choose? Must not be post hoc. Could use previous MC-4 round? They have §5.2? Need maybe say set δ_min to smallest effect you'd actually act on. If none, then victory is only "sign positive", but then small positive can be victory; that's not悬空. They specifically want no悬空. So require δ_min.

Also stopping condition: "Run exactly N=5 pre-registered seed pairs. After N, apply rule once. If inconclusive, stop; do not add seeds. If you want to add seeds, must pre-register N=10 and sequential alpha before seeing N=5? Or just fixed N=5. Since they are currently mid-run with 1 seed, they can change to N=5 before seeing unblinded results? They have 1 seed completed but maybe not seen? They said currently only completed 1 seed. If they haven't looked at outcome, can freeze N=5. If have looked, then cannot change? But maybe can still extend? Need be careful. They ask before seeing numbers? They said "问在你看到数之前" but they know 1 seed complete. If they haven't inspected, okay. We should say: freeze now, before opening results. If already saw any seed outcomes, then any extension is not clean; report as exploratory. But probably not.

Need Q4: What observation proves器具 change wrong? Need observable signals. They want "what observation can prove my change is wrong". We need give concrete observables. Since change is about pairing. Potential failure modes:
1. Default path changed: old fixture numbers not reproduced (they did reproduce). But observation: default invocation on legacy cases produces different rc or numbers vs baseline. Already checked. If later any legacy default output changes, wrong.
2. Seed extraction from path is wrong: two different runs with same path pattern but different seed or same seed with different path? Observable: seed parsed differs from run manifest/training config; or two eval files with same path basename but different seed. Need compare against authoritative seed stored in training run metadata. If mismatch, change invalid. Since eval json lacks seed, path is proxy. If a run was resumed/renamed/copy, seed parsed might mismatch. So observable: any official run where path-seed != training seed manifest.
3. Pairing changes conclusions in cases where old and new should agree? For cases with deterministic control/no seed, forcing pair-by seed should error rc=2; default should still reproduce old. If pair-by seed on no-seed arm silently? They implemented rc=2. Observable: running `--pair-by seed` on B no seed returns not rc=2 or uses path seed anyway. Then wrong.
4. Aggregation discards seeds: If common seed intersection drops seeds, but the dropped seeds are not listed or if the final n differs from pre-registered N. Observable: decision gate reports success/胜 with fewer than N common seeds without explicit "insufficient_seed_overlap" rc. That proves policy violation.
5. Post-hoc cherry-picking: If any result changes depending on whether old or new口径 selected and selection not fixed by pre-run manifest. Observable: two invocations on same data with different `--pair-by` yield different decision and both are allowed in official path. If official wrapper doesn't pin mode, wrong.
6. Statistical misimplementation: Paired CI not equal to manually computed paired t on differences for fixture. Observable: for fixture with known differences, L/U mismatch by > machine epsilon. Or if σ_Δ uses pooled unpaired variance despite `--pair-by seed`. They tested P1/P2.
7. Direction or sign wrong: In P2 reverse, if not all four conditions ⛔ or subclass not triggered. They tested.

But Q4 asks "什么观察能证明『我这次改器具』是错的？给可观测信号". We can say: not "出问题就回滚"; the falsifiers:
- Official §8.2 with pre-registered seed list: if any pair is matched to wrong seed (verify by training manifests) -> wrong.
- If default legacy fixture no longer byte-for-byte reproduces old outputs -> regression.
- If `--pair-by seed` on an arm lacking seed does not hard fail rc=2 -> silent降级.
- If decision with common seed intersection < pre-registered N can still return 胜/负 instead of rc=2/inconclusive -> wrong.
- If the same frozen data can produce 胜 with one allowed口径 and 不可区分 with another, and the official pipeline doesn't pin the口径 before data -> that's not necessarily implementation wrong but実験 policy invalid; the change enabled cherry-pick. Observable: two gate invocations on same data, different `--pair-by`, both accepted by CI? Need "prove change wrong" if official path allows choosing after seeing results. The fix: pin mode in plan.
- If path-inferred seed disagrees with manifest. Since they rely on path; this is a key observable. Need emphasize: until eval JSON or sidecar manifest carries seed, the change is not fully valid for official decisions. Path parsing is proxy. The observation that proves wrong: any official run path lacks seed or path seed conflicts with training seed. Then gate must rc=2. If it doesn't, wrong.

Need also address their reading in C: They read §5.2 "配对同 seed 的 Δ 均值 > 0" as standard already declared, so adding is补实现 not new判据. Is that correct? We need judge. Need say: 这个读法基本对，但只对一半。§5.2 写的是判据之一，不是完整估计/区间/错误模型。你把它当"已声明口径"可以支持“该实现配对”。但它不等于“实现细节已冻结”：用单样本 t、α、最小 k、δ_min、子类否决、共同 seed 交集、无 seed 时 rc=2，这些都不是那句话自动蕴含的。因此你新增的不是新判据，但你在补齐时必须把未写的部分预先冻结，否则仍是在事后立细则。 Need maybe say "如果你的 §5.2 原文只写 Δ 均值>0，没写区间下界、σ_Δ 用差值、α=0.05，那么当前器具的判决规则（下界>0）本身也是你选择的。你不能说完全不是新立判据。" This is important. They ask "这个读法对吗？" We should not just agree. Say: 方向对，全等不对。配对是已声明的口径；但“配对下如何判决”（CI、t、k、共同 seed、丢弃规则）是新判据的组成部分，必须冻结。 If §5.2 doesn't specify, then you are adding decision rule. That's okay, but must be pre-registered.

Need maybe mention D: They used separate frozen doc with sha256 for distill v2 because preregistry factor-shaped. We may need comment? They included D but ask Q1-Q4. We can mention in Q1/Q3: For口径冻结，same approach: don't hard塞 factor. Use separate append-only analysis plan or extend schema. But if it's "一条不在自动通路上的断言=不存在", a doc+sidecar hash alone is not enough unless gate reads and enforces. Need say: The distill v2 freeze doc with sidecar hash is acceptable only as human-readable record; to be binding it must be referenced by run manifest/gate. For Q1, the analysis policy must be in code path.

Need maybe propose exact files/mechanisms:
- `docs/mc4-analysis-plan-20261010.md` + `.sha256`? But better: `evals/mc4_analysis_plan.json` with schema. 
- Or extend `v3-preregistry.jsonl` schema to support `kind`: `factor` vs `method`? They said existing writer enforces factor/windows. Could add new writer or append via separate file. But adding to existing wrong. They already created distill freeze. For Q1, we can say: create `docs/mc4-decision-gate-policy-20261010.json` (or `.md` + `.sha256`) with exact command and parameters; gate reads `--policy <file>` and validates hash; official wrapper `scripts/mc4_8_2.sh` hardcodes `--pair-by seed --policy ...`. No human CLI selection in official. If policy missing/mismatch, rc=2.
- Include fields: `arms`, `seeds`, `pairing: same_seed`, `estimator: paired_t_lower`, `alpha: 0.05`, `tail: lower`, `min_k: 5`, `delta_min: X`, `subclass_gate: ...`, `missing_seed: fail`, `seed_source: manifest` (not path, if possible). 
- If path seed extraction remains, policy should include allowed path patterns and reject others. But recommend write seed into eval JSON now before §8.2? They may already be running. Could add sidecar manifest for each run now. If not, path is only interim. But for §8.2, since runs are being produced, ensure each training writes a run manifest with seed. If not, gate uses path; but that's fragile. Need say: "在 §8.2 开始前，把 seed 写进 run manifest / eval sidecar；不要让 final decision 依赖路径正则." If already running, at least freeze path patterns.

Need maybe discuss old口径 vs new口径 selection: The old口径 is not just "保守". In paired design, ignoring pairing inflates σ_Δ by including between-seed variance; lower bound can be negative. It is not a valid conservative estimate of paired effect; it answers a different question (unpaired arm means). Using it when design is paired is model misspecification. So "保守" is not a reason to keep as option. The gate should choose based on design: if both arms trained and seeds paired, paired; if one arm deterministic, unpaired. There is no free choice. The CLI flag for tests only. For official, mode determined by arm metadata, not flag. This prevents cherry-pick because no alternate allowed. If someone wants compare unpaired, it's a different analysis, not decision.

Need Q2 more nuanced:
- Paired t CI: D_i = X_C0,i - X_A,i. If D_i iid Normal(μ,σ²). The 95% CI is mean ± t_{n-1,0.975} s/√n. Lower bound as decision. This is correct for paired design. But seeds are not random samples from a population? In ML experiments, seeds are arbitrary; inference to future seeds is questionable. But it's the accepted convention. Use fixed seed list; don't treat as random? Could use hierarchical? Too much. For small k, t exact under normality. If non-normal, bootstrap with n=3 useless. So t is reasonable.
- k threshold: With n=3, t multiplier 4.303, so only very large effects. For confirmatory, require n≥5. If n<5, can only report pilot/inconclusive, not headline victory. If they absolutely must run n=3, then predefine that victory requires L > δ_min and n=3; but it's fragile. Better n=5. If expected σ_Δ unknown, n=5 minimum; if pilot σ_Δ known and δ_min, compute n. But don't use current outcome to decide n.
- Maybe mention "n=3 all pairs same sign" is not enough; sign test p=0.125 one-sided for all 3 positive, not significant at .05. So k=3 cannot even pass a sign test at 5%. k=5 all positive sign test p=0.031. This is a nice concrete threshold. So k=3 cannot claim胜 by nonparametric sign test. Thus require k≥5. Good. If using t, k=3 can be significant with huge effect, but normality assumption. For robustness, min k=5. This is a strong answer.

Need Q3 stopping condition:
Need write executable. Let's propose exact:
Pre-register `N=5` seed pairs: e.g. seeds S = [20261010, ...]? They mentioned s20261011? Need not give actual. 
Pre-register `δ_min` (minimum meaningful improvement). If not already chosen, choose now before outcome. How choose? Use smallest improvement that would change decision/action. For example, if MC-4 macro score, δ_min = 0.005? But we don't know scale. We should not invent. Say "由你在看到 §8.2 结果前写死；不能借用即将看到的结果." But they ask "给可执行停止条件，别给看情况". We can give formula and require fill δ_min. But maybe that's "看情况" if we don't give value. We can say: If you cannot name δ_min, set δ_min=0 and then victory requires L>0; no悬空. But they worry small positive. If δ_min=0, small positive with L>0 is victory. If that's undesirable, choose δ_min. We can give an example template with placeholder `δ_min` must be filled. But they asked executable; maybe we can define default: δ_min = 0.5 * previous expected effect? Hmm. Need not invent. Could use "最小可操作效应" but no value. Maybe acceptable? They asked "判据该怎么写才不会出现...". We can write rule: if L>0 but L≤δ_min, outcome = "不可区分（正但不达行动阈值）". This is executable once δ_min is defined. The stopping condition: after N pre-registered pairs, compute once. If 胜 -> stop success. If 负 -> stop failure. If inconclusive -> stop and report inconclusive; do not add seeds. That's explicit.

But they ask "每臂3个seed够不够?" We can say no, set N=5. If can't afford, then 3 only pilot; §8.2 cannot be headline. But they already planned 3. We should rule: 改设计，至少5。 If the effect is expected huge, 3 might be enough, but because σ_Δ unknown, 3 is underpowered. Use 5. If time/money allows 7, better. The stopping condition after 5. No sequential peek. If you want sequential, predefine alpha spending; not worth.

Need maybe mention "共同 seed 不齐" with N=5: If any pre-registered seed missing in either arm, gate must not compute across available seeds and return decision. It must return rc=2 or `inconclusive_missing_seed`. Because otherwise dropping seeds is post-hoc selection. They said lists discarded seeds but still aggregates common seed. That's dangerous: If one arm missing a seed, common intersection may exclude a seed; if the excluded seed would have changed decision, cherry-pick. So for official §8.2, missing any pre-registered seed = no decision (rc=2), not "list discarded and proceed". They currently "聚合也只用共同 seed；两臂 seed 不齐 ⇒ 列出被丢弃的 seed（不静默丢）". Need critique: Listing discarded seeds is not enough for confirmatory. For exploratory, okay. For §8.2, missing seed must be hard error because N was pre-registered. If seed run failed, cannot substitute. Unless pre-register a rule for missingness (e.g., if >0 missing, inconclusive). This is important. We should include in Q1/Q3. "列出被丢弃" still allows decision on subset. It is not silent, but it's still post-hoc subset. Need say: For headline, common-seed intersection < N ⇒ rc=2/no decision. For legacy/exploratory, list discarded. This aligns with "判据的粒度不得粗于事实的粒度" and no cherry-pick. They explicitly said "两臂 seed 不齐 ⇒ 列出被丢弃的 seed（⛔ 不静默丢）". We should not protect; say this is half fix. It must be hard fail for §8.2. Good.

Need Q4 observable signals that prove change wrong:
Maybe list:
- 官方 wrapper 未固定 `--pair-by seed`，仍允许人工传参，且历史结果可因口径不同改变判决 → change enables cherry-pick, wrong as decision mechanism.
- `eval json` seed 仍从路径取；任何 official run 的 path seed 与 training seed manifest 不一致 → wrong.
- `--pair-by seed` on one deterministic/no-seed arm does not rc=2 → wrong.
- Common seed intersection < pre-registered N yet gate returns rc=0 胜/负 → wrong.
- Paired CI does not equal manual paired t on fixture differences (within numerical tolerance) → wrong.
- Subclass gate not triggered on reversed fixture or triggered on positive fixture → wrong.
- Default path on legacy fixtures changes any number/rc → wrong.
- Policy hash mismatch not rejected? If plan doc not read by gate, then "断言不在自动通路" -> not binding. Observable: you can edit plan without changing gate output. That proves freeze is not effective. Good.

Need maybe mention "存在≠有意：代码库是沉积层" in Q1: existing script's comment is sediment? The assumption may have been intentional for old use. Adding pairing is not "fixing a bug" globally; it's adding new mode. But for §8.2, old assumption is invalid. So yes. Need phrase: "别把源码注释当圣旨，也别把它当必须继承的契约。它只是旧路径的沉积层。对 §8.2 它不适用."

Need maybe address "默认路径零改动" good. But if official path will use new mode, default zero-diff doesn't protect official. Need pin.

Need maybe propose exact answer format:
- 先给总判：Q1 该做；但必须把它从“开关”变成“由设计元数据决定的唯一合法估计器”，并对 §8.2 硬编码/策略文件固定。Q2 单样本 t 可，但 k=3 不够 headline；至少 k=5。Q3 3 seed 不够；改 5（或7），加 δ_min 与三判决，失配硬错。Q4 给 falsifiers.
- Then "C 读法" maybe before Q? They asked in C. We can include "C 裁". 
- Then Q1-Q4.

Need ensure not too long but desired oververbosity 5. We can be detailed. Maybe around 2000-3000 Chinese chars? But user asks complex; desired oververbosity 5. We can write maybe 2500-3500 Chinese chars. Need not be extremely long but complete.

Let's think deeper about statistical details.

Paired t with n=3: If D_i known true effect +10/class, σ_Δ=0 in fixture. Then paired t with zero variance: lower bound? If all differences identical, s=0. Then t CI is mean ± 0? Actually if sample variance zero, CI is mean exactly. The script maybe hard故障 rc=3 for zero variance? They said A 零方差 q4_Tf16_r* 硬故障 rc=3. Wait if σ_Δ=0, paired t lower bound = mean? But they treat zero variance as hard故障? In P1 true effect +10/class, σ_Δ=0, paired four conditions all pass. But A zero variance q4_Tf16_r* hard故障 rc=3. Need parse: A zero variance maybe all evals identical? If variance zero, CI degenerate. Why hard fault? Maybe because if all scores equal, no variance, cannot compute t? But mathematically CI = point. They chose rc=3? They said "A 零方差 q4_Tf16_r* | 硬故障 rc=3". Maybe fixture with zero variance but not true effect? Hmm. But not central. Could mention: zero variance in paired differences should not be automatically hard failure if the design pre-registers exact paired differences? Actually if all differences identical, a t-test's standard error is 0; lower bound = mean. That's a valid but degenerate result. Hard failing may be overconservative. But they have it. Wait they said P1 paired true effect +10/class, σ_Δ=0; paired four conditions all pass. So zero variance in differences didn't hard fail. A zero variance maybe treatment arm zero variance? Need not.

Need consider Q2: "配对统计我用的是单样本 t（差值的一样本 CI，t_{n-1,0.975}）。k=3/5 时样本极小。这个选择对吗？若对，k 小到什么程度就该只报不可区分？若不对，请给替代。"
We should say: For a paired design, one-sample t on differences is the canonical parametric CI. Not "one-sample t" on arm means; it's paired t. That's correct. But with k=3, the t quantile is 4.303; sign test all 3 same sign p=0.125 one-sided, so no nonparametric胜. For confirmatory, k<5 => only inconclusive/pilot. If distribution of differences is clearly non-normal (e.g., one seed dominates), t may mislead; with n=5 no robust nonparametric CI. Alternatives: bootstrap percentile? With n=5 not reliable. Could use permutation/sign test for direction but no CI. Could use Bayesian hierarchical? Not typical. So stick with t, require n≥5, and report D_i + CI, not just mean. If n=5, t multiplier 2.776? Wait t_{4,0.975}=2.776. Actually lower = mean - t * s/√n = mean - 2.776*s/2.236 = mean -1.242*s. Yes. For n=3: t=4.303, /√3=2.484. Good.
Need maybe mention Bonferroni if multiple subclasses? They have subclass gate. If multiple subclasses, need adjust? They have "子类否决触发" maybe not statistical test. Could mention if doing many subclass comparisons, predefine multiple testing correction; otherwise "子类全过" can be cherry-picked. But maybe not asked. Could include in Q3: subclass gate should be pre-registered and not alpha-free? They mention P2 four classes all subclass regression. If they test all subclasses for regression, multiple comparisons. Need maybe mention: "子类否决" should be a hard gate with pre-specified list and correction or not? If it's a veto, no multiple testing needed for safety? But could be over-trigger. The main decision is macro. We can leave.

Need consider direction. They have C0 vs A. They mention true effect +10/类. Need define Δ = C0 - A? In Q3 formula we can define. We'll avoid assuming.

Need maybe propose exact JSON policy example? Could be helpful. But final answer can be text.

Let's outline final:

Start: "先裁 C 的读法：半对。配对是 §5.2 已声明，但估计器细则不是。"
Then Q1:
- 该做。旧假设对照确定性，对 C0 vs A 不成立。继续用旧口径就是把 between-seed variance 当 within-pair error，σ_Δ 错大，下界偏保守，可能丢判决力。
- 但对两臂都训练且 seed 成对：`--pair-by seed` 应是唯一合法口径，不是可选口径。由 arm metadata/run manifest 决定；官方 wrapper 固定；CLI flag 只给测试/遗留。
- 防止事后挑口径：跑之前写死到自动通路读的 policy 文件，例如 `docs/mc4-analysis-plan-20261010.json` + `.sha256`，或 gate 新增 `--policy` 校验 hash。字段：arms, seed list, pairing=same_seed, estimator=paired_t_ci, alpha, tail, N, δ_min, missing_seed=fail, subclass gate. Official script hardcodes path. 若 policy 缺失/hash 不符/seed 不齐 => rc=2。不能只写 doc 旁挂 hash 不读。
- 额外：两臂 seed 不齐时，列出被丢弃 seed 仍可能挑子集。§8.2 必须硬错，除非 policy 预先定义缺失处理（比如缺失任一=不可区分）。 
- 路径取 seed 只是临时桥；最好写进 eval JSON 或 run manifest。若继续路径，必须 policy 固定正则，且与训练 manifest 核对；否则代理量当锚点会错。

Q2:
- 单样本 t on differences correct. Use D_i, s_D, t_{n-1}.
- k<5 不做 confirmatory胜。k=3 即使 t 下界>0 也要求 normality and huge effect; sign test all 3 p=0.125. So 3 only pilot/inconclusive. For §8.2 min k=5, better 7. If k<5, report不可区分 unless pre-registered small-n with exact assumptions and δ_min? I'd say no headline. 
- If non-normal, alternatives not magical at n=5. Use t + report all D_i; maybe sign/permutation as sensitivity, but decision remains pre-registered.

Q3:
- 3 per arm不够 for headline. Change to at least 5, preferably 7. If only 3, §8.2不能作 headline; can only pilot. 
- Criterion: predefine N, δ_min. Compute paired 95% CI [L,U] for mean effect. 
  胜: L > δ_min AND all N pairs present AND subclass gate clean AND policy/hash match.
  负: U < -δ_min OR hard failure/subclass regression as pre-specified.
  否则: 不可区分/停止. Specifically L>0 but ≤δ_min is not胜.
- Stopping: Run exactly N. After N, compute once. If 不可区分, stop and report; do not add seeds. If you want more seeds, must have pre-registered N and alpha spending before any look; not allowed after seeing. Missing any pre-registered seed => no decision (rc=2) unless policy says inconclusive.
- If δ_min not yet chosen, choose before opening §8.2 results. If cannot justify δ_min, set δ_min=0 and accept small positive wins; but then don't complain. To avoid悬空, you need δ_min.

Q4:
- Falsifiers:
  1. Official path still allows both口径 to produce decision on same frozen data, or policy not pinned before run -> wrong.
  2. Path-inferred seed disagrees with training manifest for any official run -> wrong.
  3. `--pair-by seed` on no-seed/deterministic arm doesn't rc=2 -> wrong.
  4. Common seed intersection < pre-registered N but gate returns rc=0胜/负 -> wrong.
  5. Default legacy fixtures change any number/rc vs baseline -> wrong.
  6. Paired CI doesn't equal manual paired t on fixture differences within tolerance; or P2 reverse not all veto -> wrong.
  7. Editing policy doc/hash without changing gate decision -> freeze not binding, wrong.
- Maybe "若出现两个口径在官方通路都可选，且判决不同，则你这次改动至少作为决策机制是错的；作为实现可以保留，但不能用于 §8.2."

Need maybe mention D? They asked in C and D. We can include a short note in Q1: The same principle applies to distill v2 freeze: doc+sha256 is record, not binding unless gate/run manifest references it. But D not asked? They included. We can mention at end "D 的冻结方式：作为记录可以，作为机制不够；要让 gate/run 读 hash，否则不在自动通路上=不存在." But maybe not necessary. However user included D; they may expect comment. They ask Q1-Q4. We can add a small "附：D" if space. But final should not be too long. We can mention in Q1 policy.

Need maybe address "Q1 我担心加口径=多一个能事后挑的东西". We should validate: Yes, exactly. If you leave both as valid options, you created a researcher degree of freedom. The fix is not to remove pairing; it's to remove choice. Use design metadata to force. "旧口径保守" is especially dangerous: a conservative estimator can hide true effects, and if it's allowed when it helps the narrative (e.g., to avoid claiming胜?) it's still selection. Also "保守" can be anti-conservative if seeds are correlated? Actually unpaired variance estimator in paired design is usually conservative for variance of mean difference? Let's check: Var(mean difference unpaired) = (σ_T²+σ_C²)/n. In paired design, Var(mean paired diff) = (σ_T²+σ_C² -2ρσ_Tσ_C)/n. If ρ>0, unpaired variance larger, so CI wider, lower bound lower. So old口径 conservative if positive correlation. But if ρ negative, unpaired variance smaller, anti-conservative. In training seeds, likely positive correlation. But not guaranteed. So "conservative" not safe. We can mention. But main point: it answers different question.

Need maybe discuss "两臂都训练过时【必须】" — Should it be mandatory only when both trained? What if both trained but seeds not paired? If seeds are independent, paired by seed is not possible. But if seeds are not paired, unpaired two-sample t is correct. The design §8.2 says C0 vs A with same seeds? They plan每臂3 seed, likely same seed list. If same seed list, paired. If independent seed sets, unpaired two-sample. So "必须" should be conditioned on same seed identifiers present. If both trained and same seed IDs, paired mandatory. If both trained but different seed IDs, unpaired two-sample is the only correct; but then need account both variances. The old assumption σ_Δ=σ_T is also wrong for two trained independent arms; should use Welch/two-sample. Their script's old comment "B 无训练种子" only for deterministic control. So for both trained but unpaired seeds, need two-sample (Welch) not old. They didn't implement? They added pair-by seed. What if two arms trained but no common seeds? Their code rc=2. But if seeds are not supposed to be common, that would be wrong. However §8.2 likely common seeds. We can mention: If both trained and seeds are not paired by design, do not use old deterministic-control formula; use two-sample Welch. If seeds are paired, use paired. The gate should derive from design: `control_variance: deterministic` vs `paired` vs `independent`. This is more complete. Q1 asks "该不该把它设成两臂都训练过时必须". I'd refine: "不是‘两臂训练过’时必须；是‘两臂训练过且同一 seed 列表/配对设计’时必须。若两臂训练但 seed 不配对，正确的是两样本 Welch，不是旧 σ_Δ=σ_T。绝不能回退旧口径." Good.

Need maybe mention "eval json no seed" — This is a data schema bug. For official decision, seed is part of experimental unit; it must be in data, not path. Path is proxy. "判据的粒度不得粗于事实的粒度": if decision is per-seed, data must carry seed. So recommend: before §8.2, add `seed` to eval JSON or sidecar manifest. The current path extraction is acceptable only if policy locks path patterns and cross-checks. But if not, the change is half. "半个修复比没有修复更误导" – path parsing can fail silently? They made rc=2. But if path naming wrong, it errors. Still proxy. Need say.

Need maybe address "自证改前记录当基准" — Good. We can say "自证 C 复现默认零改动，这是必要证据；但还不够证明新口径正确，需 Q4 的 falsifiers."

Need maybe mention "一条不在自动通路上的断言=不存在": apply to policy and freeze. So if they merely write in doc, not enough. Need gate read.

Need maybe produce final with headings. Let's draft in Chinese.

Potential final:

```
先裁 C：半对。
配对是 §5.2 已声明，所以补实现不是新立“胜”的判据；但 §5.2 只写“配对同 seed 的 Δ 均值 > 0”并不蕴含：用差值 σ、单样本 t、95% 下界、共同 seed 交集、缺失 seed 处理、子类否决。 这些是你现在正在冻结的决策细则。不能因为方向已声明就说全部不是新判据。

Q1 ...
```

Then Q1 details.

Need be careful with "Q1 该不该做": say "该做，且应设为 must for paired seeded comparisons, but as design-derived not switch." 
"防止事后挑口径落法": 
- Write policy before run: `docs/mc4-analysis-plan-20261010.json` with fields. 
- Official wrapper hardcodes `--pair-by seed --policy ...`.
- Gate reads policy and rejects if hash mismatch or CLI conflicts. 
- No `--pair-by` in official CLI; only tests.
- Missing common seed -> rc=2, not list-and-proceed.
- Seed source: add seed to eval JSON or sidecar; if path, fixed regex and cross-check with training manifest.
This is concrete.

Q2:
- Correct canonical.
- k threshold: headline min 5. k=3 only pilot/inconclusive. Sign test rationale.
- If n=5 but non-normal, t still default; report all differences. Bootstrap not useful at n=5. 
Maybe phrase "k≤4 不应出 confirmatory 胜；k=5 起才可，最好7."

Q3:
- 3不够; 改5/7.
- Decision rule formula. Use `δ_min`.
- Stopping: exactly N, compute once; if inconclusive stop. Missing seed no decision. 
- If δ_min cannot be set, use 0 and accept small positive; but to prevent悬空 set positive δ_min.

Q4:
- List signals.

Maybe include D note at end:
```
附 D：freeze doc + .sha256 作为“记录”可以；作为“机制”不够。若 gate/run 不读这个 hash，它就不在自动通路上=不存在。和 Q1 一样，必须让官方入口校验 hash。
```
This is useful.

Need ensure no "看情况". For Q3, we give formula and stop. We don't give actual δ_min value. Is that "看情况"? We can say "δ_min 必须在跑前填一个数；如果你不填，就无法执行。我不能替你造这个数。" But maybe they asked "给可执行停止条件". We can say "模板：N=5，δ_min=你跑前写下的最小行动效应；若未定义，则 δ_min=0." That is executable. But if δ_min=0, no悬空? Wait if Δ positive but small and lower bound >0, it's胜. If lower bound <0, inconclusive. If Δ positive but small and lower bound <0, inconclusive. There is no "positive but small" issue if it's statistically significant; it's胜. If they don't want small wins, set δ_min>0. So we can say if you don't have substantive δ_min, use 0; then small positive significant is a win by definition. The problem "既不能说胜也不能说负" occurs when CI overlaps 0 or when L>0 but they arbitrarily demand practical significance. So define δ_min. Good.

Need maybe mention alpha: One-sided 95% lower bound? They use 95% lower bound. For victory, one-sided 95% lower bound > δ_min corresponds to one-sided 5% test. For negative, use one-sided upper bound? If using same 95% CI, U = mean + t_{n-1,0.975} s/√n. If U < -δ_min, negative. If interval entirely below -δ_min. If interval overlaps, inconclusive. Good.

Need maybe mention "胜 four conditions" they have. We can align: 胜 if paired lower > threshold (maybe 4.00?) and subclass. They mention threshold 4.00 in B. There is a threshold. So δ_min likely 4.00? In B extract Δ=-5.33 / lower -6.77 / threshold 4.00. So there is existing threshold. For P1 true effect +10/class. So for §8.2, maybe threshold 4.00? Need not. We can say use the pre-existing practical threshold, not new. If threshold 4.00, set δ_min=4.00. But if different metric, maybe. They mentioned "阈 4.00" in fixture. So probably decision gate has threshold. We can say "用你已有的 4.00 阈（若是同一量纲）作为 δ_min；不能等看到 §8.2 再调." Good.

Need maybe consider "C0 vs A" direction: They compare C0 trained vs A trained. If true effect +10/类, maybe A better? The threshold sign? Not needed.

Need maybe mention "子类否决" multiple comparisons. Could say "子类否决列表必须在 policy 中固定；不能只看 macro 后再挑子类." They already have P2. We can include in Q1/Q3.

Need maybe mention "代理量当锚点会双向错" in path seed. Good.

Need maybe mention "可见的阈值会被优化掉": If threshold δ_min is visible and people optimize to it, maybe not. But they need threshold. The反制 says visible thresholds get optimized away. Means if you tell models the threshold, they may overfit. But for decision gate, threshold must be visible to gate but not to training? The training could optimize to pass? For human? We can mention: δ_min should be in policy read by gate, but not used as training loss. If it's visible to training, it becomes target. But not central.

Need maybe maybe answer "Q4 什么观察能证明改器具是错的" — We can frame as "只要出现以下任一，就不是回滚问题，而是该改动在对应用途上被证伪". Good.

Need final not too verbose but complete. Let's compose.

Potential final structure:

```
先裁 C。
...
Q1
...
Q2
...
Q3
...
Q4
...
附 D
```

Need ensure Chinese terms. Use "口径" etc.

Let's write with directness.

Need maybe include exact policy fields:
```
{
  "arms": ["C0","A"],
  "seeds": [ ... ],
  "pairing": "same_seed",
  "estimator": "paired_t_ci",
  "alpha": 0.05,
  "tail": "lower",
  "N": 5,
  "delta_min": 4.0,
  "missing_seed": "fail",
  "subclass_gate": [...],
  "gate_sha256": ...
}
```
Maybe not full JSON but enough.

Need mention "官方 wrapper hardcode": `scripts/mc4_8_2.sh` or Makefile target. "CLI flag only for tests." Good.

Need mention "缺失 seed: rc=2/no decision". They said "列出被丢弃 seed" — critique. Good.

Need final.
