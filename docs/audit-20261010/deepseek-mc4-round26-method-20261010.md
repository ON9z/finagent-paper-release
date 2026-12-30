# DeepSeek 咨询（2026-10-10 · 第 26 轮）：MC-4 评分标准 / 训练 / 蒸馏 的更新形状

> ⚠ 触发：本仓明规「我自己定的实现形状/口径边界，动手前先问」。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ 直接给结论 + 可执行形状。我会照着动手，所以请写清「动手条件 / 停手条件 / 什么观察算我错了」。
> 
> 【场景】本机微调一个小模型（Qwen2.5-3B-Instruct，QLoRA），让它学会一套**工具调用契约**。全部数字都是本机实测。
> 
> 【① 尺子（评分标准）】= `evals/frozen/tool_contract_v1/tasks.jsonl`，203 题，冻结，
> 由 `evals/run.py` 的 `_score_*` 判分。分 4 类（实测）：
> ```
> tool_call 53 (26.1%) · classify 50 (24.6%) · extract 50 (24.6%) · format 50 (24.6%)
> ```
> 
> 【② 语料（训练）】= `evals/frozen/mc4_corpus_v1`，512 题，目标 = 每题自带的 `good_of(task)`
> （一个**确定性函数**，把 criteria 归一成规范 JSON）。**无老师答案**。分 4 类（实测）：
> ```
> tool_call 208 (40.6%) · classify 160 (31.2%) · extract 96 (18.8%) · format 48 (9.4%)
> ```
> ⇒ ⚠ 我实测出的**配比错位**：`format` 在语料里的权重 = 尺子的 **0.38×**（2.6 倍欠训）；
> `tool_call` = 尺子的 **1.56×**（超训）。
> 
> 【③ 已跑完的马拉松（同工具链、同尺子，全部实测）】
> - **五臂分离**（每臂 3 次，temperature=0，num_ctx=4096）：
>   `A`(基线GGUF)=**164.67** · `B_q4`=155.33 · `B_f16`=158.33 · `T_q4`=**165.00** · `T_f16`=**173.00**
>   ⇒ `Δ训练@f16 = +14.67` · `Δ训练@q4 = +9.67` · 量化负担_B=+3.00 · 量化负担_T=+8.00 · **交互项 +5.00**
> - **上一轮马拉松的分类型**（bf16/NF4 两档）：`classify` **两档都退化**（−4 / −6）；`extract` 两档都涨（+7 / +8）。
> - **训练 loss 降到 ~0.0005** = 512 题被背下来了（3 epoch）。
> - ⚠ 已发现 `T_f16` 三次跑出**完全相同的 173**（零方差）⇒ 那个"3 次"量的是**解码确定性**，⛔ 不是训练种子方差。
>   （训练种子方差**正在补测**：4 个新 seed × 训练+评测，约 2 小时。）
> 
> 【④ 蒸馏（老师）的现状 —— 这是我最想被批判的一段】
> 老师 = 一个云端强模型。**采纳规则**（已冻结）：
> - `tool_call` 类：训练目标**永远是 `good_of`**，老师只用来**验题**（不进语料）。全类 208 题。
> - 其余三类：老师答案**只有同时满足** `score_*(老师答)==1` **且** `canonical(老师答)==canonical(good_of)`
>   才被采纳为训练目标。⛔ 注意这个 `canonical 等价` 是**采纳的必要条件**
>   ⇒ ⭐ **被采纳的老师目标，按构造就与 `good_of` 规范等价** ⇒ 它换的是**表面形式**，⛔ 不是内容。
> - 采 32 题探针时用了 R=5 ⇒ **32×5 = 160 次调用**（这就是"160 老师调用"的来源）。
> - 另有一条门：某类采纳率 < 0.70 ⇒ **该类整体不接入**；而它**只在 n ≥ 128/类 时才生效**。
>   ⇒ 实测：语料里**只有 `classify`(160) 越过 128**；`extract`(96) 与 `format`(48) **都不触发这条门**。
> 
> 【我查到的外部依据（arXiv 摘要，我读过原文摘要，⛔ 不是搜来的二手话）】
> - **CURLoRA**（arXiv:2408.14572）：用 CUR 分解做 LoRA，U 初始化为零、反向概率选行列当隐式正则
>   ⇒ 在**数据有限**时缓解灾难性遗忘，且**保持基座困惑度不变**。
> - **CF 实证**（arXiv:2308.08747）：1b–7b 模型在持续指令微调中**普遍**发生灾难性遗忘；
>   且 ⭐「**通用指令微调可以缓解后续微调中的遗忘**」。
> 
> 【你怎么看 —— 请逐条裁，⛔ 别顺着我说】
> 
> 【Q1】⭐⭐⭐ 用户的原话是「**160 老师不够我加到 300+**」。但按 ④ 的构造，
>       老师调用买到的似乎是：`tool_call`=**纯验题（对训练零作用）**· 其余三类=**表面形式**。
>       ⇒ **「多加老师调用 ⇒ 更好的蒸馏」在这个设计下成立吗？** 请正面回答。
>       若不成立：⭐ **那 300+ 次调用应该花在哪、以什么形状花**，才能**真的改变训练目标**、
>       而不是只改表面形式？（我看到的一条路：把老师用在**模型答错的题**上，
>       让老师答案**替换** `good_of` 当目标 —— 但这要一个**不碰尺子**的 dev 分裂。
>       ⚠ 请指出这条路的风险，以及它与「`good_of` 是确定性函数」是否冲突。）
> 【Q2】⭐ **评分标准**该怎么改？具体三问：
>   (a) 头条指标用 **4 类宏平均**（每类等权）还是 **总正确数/203**？给判据。
>       （⚠ 我实测到 4 类配比 26.1/24.6/24.6/24.6 ⇒ 二者在**尺子上**几乎相同；
>        但在**语料上**差很多 —— 这影响吗？）
>   (b) 训练种子方差（正在补测）该做成**报告里的一个带**（mean±std），还是**一条硬门**
>       （Δ 不超过噪声带 ⇒ ⛔ 不许宣布为胜利）？给判据。
>   (c) `classify` 两档都退化 —— 评分标准**该不该**加一条「**任一子类退化 ⇒ 不许宣布整体提升**」的否决项？
> 【Q3】⭐⭐ **防、减**（用户点名：「n 次后的防、减交给你了」）。我看到四条候选，
>       请**选并给判据**，⛔ 别全都要：
>       (A) **语料重新配比**，照尺子（把 `format` 从 9.4% 提到 ~24.6%，`tool_call` 从 40.6% 压到 ~26%）；
>       (B) **掺一条通用/回放切片**（文献说的"通用指令微调缓解遗忘"）；
>       (C) **CURLoRA 式初始化**（换 LoRA 初始化，治有限数据下的遗忘）；
>       (D) **分类损失加权**（给弱类更高权重）。
>       ⚠ 并回答：`classify` 的退化，**根因**更可能是「配比」（A/D）还是「遗忘」（B/C）？
>       你怎么**用一个实验**把这两个根因分开？（⭐ 设计里请给出可观测的判别信号。）
> 【Q4】⚠ 语料与尺子**实例级零重叠**已核，但**模板级未核**（MANIFEST 自述 `heldout_template: "unverified"`）。
>       ⇒ **怎么量"模板级泛化 vs 记忆"**？给一条**可执行的判据**（能跑出一个数的那种）。
> 【Q5】⭐ 如果这一夜只能做**一件事**，你选哪件？为什么？
> 【Q6】⚠ **什么观察会证明「按你判的做」是错的**？给**可观测信号**，⛔ 别给「出问题就回滚」。
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
> · 本项目的可引用反制（若相关请引用）：
>   「**存在 ≠ 有意**：代码库是沉积层，不是考古现场」·
>   「**隐患被一个默认值挡着：它看起来像不存在**」·
>   「**判据的粒度不得粗于事实的粒度**」·
>   「**优化类任务没有『完成』，只有『停止』**」·
>   「**可见的阈值会被优化掉**」·
>   「**在变化前后读数相同的证据，判不了这次变化**」·
>   「**代理量当锚点会双向错：能直接量，就别用代理**」。

### 结论（`content`）

总判：**Q1 不成立**——当前设计下，160→300+ 不会自动买到“更好的蒸馏”。你买到的是：`tool_call` 纯验题、其余三类表面改写。要改变训练目标，必须改采纳规则，让 `score==1` 但 `canonical(老师答)!=canonical(good_of)` 的答案能进目标；否则不要加老师调用。

---

## Q1｜「160 老师不够，加到 300+」成立吗？

**结论：不成立。**  
按你 ④ 的构造：

- `tool_call`：目标永远 `good_of`，老师不进语料 ⇒ **对训练零作用**，只能验题。
- 其余三类：采纳必要条件是 `canonical(老师答)==canonical(good_of)` ⇒ 被采纳目标按构造与 `good_of` 规范等价 ⇒ 换的是表面形式，不是内容。
- 所以 160→300 只增加“同义改写覆盖/验题覆盖”，不增加目标函数的信息量。loss 已到 0.0005 时，这更像给模型加老师风格过拟合。

**若要真的改变训练目标，唯一干净路径：**

动手条件：
1. 先做**模板隔离三分**，不碰 frozen eval：
   - `train_fit` 70% 模板
   - `mine` 15% 模板
   - `local_test` 15% 模板
   - 三者模板不重叠；最好与 frozen eval 也模板不重叠。
2. 跑当前最佳 `T_f16` 在 `mine` 上，只收 `_score_*==0` 的题。
3. 只对这些错题调老师，`R=3`。300 次预算的形状应是：**100 道错题 × 3 = 300**，不是全量题再打一遍。
4. 采纳规则改成：
   - `R=3` 全部 `score==1`；
   - 多数 `canonical` 稳定；
   - 若多数 `canonical != canonical(good_of)` ⇒ 标记 `alternative_target`，权重 0.3–0.5 加入 `train_fit`；
   - 若 `canonical == canonical(good_of)` ⇒ 只算 surface-only，权重 ≤0.1 或直接丢。
5. `tool_call` 因目标恒 `good_of`，最多留 ≤20 次用于验 `good_of` bug，不计入蒸馏收益。
6. `extract`/`format` 的 n<128 门是隐患：默认值挡着，看起来像门不存在。改成 Wilson lower bound 或小样本最小采纳率，否则不要静默接入。

停手条件：
- `alternative_target` 采纳率 < 错题的 5%；
- 所有被采纳老师答案仍然 `canonical==good_of`；
- `local_test` 在 2 个训练种子下 macro 提升不超过噪声带；
- 任一子类退化超过噪声。

与 `good_of` 冲突吗？
- 如果 scorer 的接受集是唯一 canonical，则 `score==1 && canonical!=good_of` 不存在，这条路自动死。
- 如果 scorer 接受多解，则 `good_of` 只是一个代表，冲突不是逻辑冲突，而是你把目标从“确定函数”改成“有效输出集合”。这是契约漂移，必须显式记录。
- 风险：模板重叠会泄露；老师非 canonical 目标会伤 canonical 一致性；错题主动挖掘会过拟合 `mine` 模板。

**反证信号：** 如果你只加 canonical 等价的老师表面变体，在模板隔离 `local_test` 上 macro 超过噪声提升，且无类退化，那我判“表面形式不改变训练目标”就错了。

---

## Q2｜评分标准怎么改？

### (a) 头条用宏平均还是总正确数？

**结论：头条用 4 类宏平均，总正确数并列报告。**  
判据：只要四个契约子类被当作不同能力，就用宏平均；它防止 `tool_call` 多 3 题掩盖 `classify` 退化。这里尺子 53/50/50/50 很均衡，宏平均和总正确数几乎同分，所以二者差异小，但**语料配比不影响尺子指标选择**。语料错位是训练问题，不是评分权重问题。不要用语料比例给尺子加权，否则是在把训练错位正当化。

动手形状：
- 每次评测输出：`{macro, total, per_class, seed}`。
- 模型选择用 `macro`；发布说明同时给 `total`。
- 若 `total` 升但 macro 降，先走子类否决，不许直接宣布整体提升。

**反证：** 如果业务明确只优化总正确数，且接受 `classify` 退化换 `tool_call` 大涨，则宏平均作为头条就是错的。

### (b) 训练种子方差：报告带还是硬门？

**结论：报告里必须有 mean±std；宣布胜利必须是硬门。**  
你已发现 `T_f16` 三次 173 是解码确定性，不是训练种子方差。没有种子噪声带，`+14.67`、`classify -6` 都不可判。

判据：
- 至少 4 个真实训练 seed，同数据、同超参、同 `temperature=0` 评测。
- 计算每类、macro 的 `mean±std`。
- 宣布胜利需同时满足：
  1. 配对同 seed 的 Δ 均值 > 0；
  2. 95% 下界 > 0；
  3. `mean Δ_macro > max(2σ_Δ, 1.5pp)`，203 题里约 3 题；
  4. 无子类否决。
- 不满足就写“不可区分/未胜”，不是“微胜”。

停手条件：若 95% CI 宽度 >10 分，4 个 seed 不够，不能判小效应；要么加到 8 seed，要么只追大效应。

### (c) `classify` 退化：加“任一子类退化 ⇒ 否决赛”吗？

**结论：该加，但加在决策门，不改 frozen scorer。**  
而且是噪声感知版：任一子类 `mean 回归 > max(2σ_class, 4题)` 且配对 CI<0 ⇒ 不许宣布整体提升。  
`classify` 只有 50 题，-1 是噪声；literal “任一负就否决”会常驻误杀。但 -6 若跨 seed 稳定，就必须否决赛。

**反证：** 如果某子类回归在更多 seed 后消失，配对 CI 包含 0，那是噪声，不是否决项。

---

## Q3｜防、减选哪个？`classify` 根因是配比还是遗忘？

**结论：选 B，通用/回放切片。**  
A 是配比修复，不是 `classify` 主因；D 风险高；C 是二线。

判据：
- `classify` 在语料里 31.2%，已经高于尺子的 24.6%，仍然两档退化；
- `extract` 在语料里 18.8%，低于尺子的 24.6%，却两档上升；
- loss 0.0005，512 题被背下；
- 这说明简单“配比错位”解释力弱。`classify` 根因更可能是**窄域微调遗忘/模板过拟合**，不是欠训。

**一个实验分开配比 vs 遗忘：**

三臂，同 base、同 QLoRA 超参、同训练 token/步数、至少 4 seed：

- `C0`：原配比。
- `A`：重配比到尺子：`tool_call` 压低、`format` 提高、`classify/extract` 到约 24.6%。注意 `format` 原只有 48，重配比会过采样，可能记忆。
- `B`：原配比 + 10–20% tokens 通用指令回放。先 15%。

评测：
- frozen ruler：per-class + macro；
- 一个通用指令 holdout，防止回放只刷契约分；
- 模板隔离 corpus dev，看 seen/unseen gap。

判别信号：
- A 修好 `classify`，通用 holdout 不降 ⇒ 根因是配比/拥挤。
- B 修好 `classify`，通用 holdout 不降 ⇒ 根因是遗忘。
- 都修好 ⇒ 两者都有。
- 都不修，但 seen/unseen gap 大 ⇒ 模板过拟合/标签问题，不是 A/B/C/D。

阈值：
- `classify` 恢复需 ≥ +4/50，即 8pp，且 >2σ_class；
- `tool_call`/`format` 下降不超过噪声；
- 通用 holdout 下降不超过噪声。

停手条件：B 让任一子类退化超噪声，或通用 holdout 不升，停。  
**反证信号：** 如果 A-only 修好 `classify`，而 B 不修，那我判“根因更可能是遗忘”就错了。

---

## Q4｜怎么量“模板级泛化 vs 记忆”？

**结论：先算模板签名重叠率，再做模板隔离 seen/unseen gap。** `heldout_template: "unverified"` 不是中性状态，是活跃风险。

动手形状：
1. 写 `template_sha(task)`：
   - 归一空白、大小写；
   - 数字 → `<N>`；
   - 字符串值 → `<S>`；
   - UUID/email/URL → `<ID>`；
   - 保留 key、工具名、标签名等契约字段；另跑一版也掩码工具名，作为“新工具名泛化”上界。
2. 计算：
   - `instance_overlap = |ID_eval ∩ ID_corpus| / |eval|`
   - `template_overlap = |T_eval ∩ T_corpus| / |T_eval|`
   - 分 4 类各报。
3. 从 corpus 按 template hash 做 80/20 模板隔离，训练 2–3 seed，评 dev unseen templates。
   输出：
   - `seen_acc`
   - `unseen_acc`
   - `template_gap = seen_acc - unseen_acc`

判据：
- `template_overlap=0` 且 `template_gap ≤ max(2σ_seed, 5pp)` ⇒ 无 exact-template 记忆证据。
- `template_gap > max(2σ_seed, 10pp)` ⇒ 记忆/模板过拟合。
- 最终 eval 也可报 `seen_template_acc` vs `unseen_template_acc`。若 unseen 接近 seen 且都高于基线，支持模板级泛化。

停手：`template_overlap>0` 或 gap 超阈值 ⇒ 不许宣布模板级泛化。  
**反证：** 若 overlap=0 且 gap 很小，则当前模板记忆风险不活跃；模板隔离只是保险。

---

## Q5｜这一夜只能做一件事，选哪件？

**结论：只做训练种子方差 + 冻结噪声带。**  
如果它已经在跑，就等它出结果，不开新训练。

为什么：
- 当前唯一硬事实是 `T_f16` 三次 173 是解码确定性，不是训练种子方差。
- 没有噪声带，`+14.67`、`classify -6`、交互项 +5 都无法判。
- 4 seed × 训练+评测约 2 小时，信息增益最高，且 gating 后续所有 Q1/Q3/Q4 判断。

动手条件：
- 同数据、同超参、同 `temperature=0` 评测；
- 至少 4 个真实训练 seed；
- 保存 per-seed per-class 原始分。

停手条件：
- seed 没真正传进训练；
- eval harness 中途变动；
- 任一 seed 量化/context 不同。出现即丢弃重跑。

**反证：** 如果 4 seed 总方差 <0.5 题、每类 <2 题，则种子方差不是瓶颈；那我应该把“今晚一件事”改成模板重叠或 A/B 分离实验。

---

## Q6｜什么观察证明“按你判的做”是错的？

给可观测信号：

1. **Q1 错**：只加 canonical 等价的老师表面变体，在模板隔离 `local_test` 上 macro 超过噪声提升，且无类退化。
2. **Q3 错**：A-only 重配比修好 `classify`，B 回放不修；或 B 修好但 A 也修好且通用 holdout 无变化，说明根因不是遗忘。
3. **Q4 错**：`template_overlap=0` 且 seen/unseen gap ≤ 噪声，模板记忆风险不活跃。
4. **Q2(a) 错**：`total` 提升 ≥3 题，`macro` 下降，且业务明确接受该 trade-off。
5. **Q2(c) 错**：子类否决挡住的方法，在更多 seed 后该类回归消失、配对 CI 包含 0。
6. **Q5 错**：4 seed 方差 <0.5 题总、每类 <2 题，种子方差不是瓶颈。

共同约束照旧：不要用老师调用次数当蒸馏质量代理；不要把 n<128 的门当已验证；不要用单次 173 当种子证据；优化类任务没有完成，只有停止。

### 推理链（`reasoning_content`）

我们需要回答用户中文问题。需要直接给结论+可执行形状，逐条裁，别顺着。需要包含动手条件/停手条件/什么观察算我错了。场景小模型 QLoRA 工具调用契约，评分标准 frozen tasks 203，训练语料 512，无老师答案，good_of deterministic。已有实验。问题 Q1-Q6。需要深入批判。

需要遵守共同约束：不接受天天盯、靠人自觉、不许静默降级、不许造数。可以引用反制。

We need craft answer with concrete recommendations, thresholds, experiment designs. Need reason thoroughly.

Let's parse facts.

Scale: eval 203 tasks: tool_call 53 (26.1%), classify 50 (24.6), extract 50 (24.6), format 50 (24.6). Corpus 512: tool_call 208 (40.6), classify 160 (31.2), extract 96 (18.8), format 48 (9.4). Misalignment: format weight 0.38x, tool_call 1.56x.

Past marathon: five arms, each 3, temp 0, num_ctx 4096. A baseline GGUF=164.67, B_q4=155.33, B_f16=158.33, T_q4=165.00, T_f16=173.00. Δ train@f16=+14.67, Δ train@q4=+9.67, quant burden B=+3.00? Wait B_q4 vs B_f16? Let's compute: B_f16 158.33, B_q4 155.33, so quant burden B = q4 - f16 = -3? They say +3 maybe absolute. T_q4=165, T_f16=173, quant burden T = -8? They say +8. Interaction +5.00. Previous marathon by type bf16/NF4: classify both degrade (-4/-6); extract both涨 (+7/+8). Loss ~0.0005 = memorized 512 (3 epoch). T_f16 three runs identical 173 zero variance ⇒ measures decode determinism not training seed. Training seed variance being tested.

Distillation teacher: cloud strong. Adoption rule frozen:
- tool_call: training target always good_of, teacher only verify (not in corpus). All 208.
- other three: teacher answer adopted only if score==1 and canonical(teacher)==canonical(good_of). This canonical equivalence necessary ⇒ adopted teacher target by construction canonically equivalent to good_of ⇒ swaps surface form, not content.
- 32 probe with R=5 = 160 calls.
- Gate: class adoption rate <0.70 ⇒ class not connected; only effective n>=128/class. Only classify 160 >128; extract 96 and format 48 don't trigger.
External: CURLoRA, CF empirical.

Questions:
Q1: user says 160 teacher not enough add to 300+. By construction, teacher calls buy: tool_call pure verification zero training effect; other classes surface form. Does "more teacher calls ⇒ better distillation" hold? Need正面. Likely not under design. If not, where to spend 300+ calls, shape, to truly change training target, not surface. One path: use teacher on model mistakes, let teacher answer replace good_of as target—requires dev split not touching ruler. Point risks, conflict with good_of deterministic.

Need answer: No, not as currently specified. More teacher calls only increase coverage of verification/adoption but adoption necessary canonical equivalence ⇒ target equivalence class unchanged. For tool_call, zero training. For other classes, if teacher canonical equals good_of, target content identical; only style/token distribution. If training loss already ~0.0005, model can memorize canonical answers; surface variants may not teach new function because scoring likely checks canonical? Actually eval _score_* maybe exact? Need infer. If scoring checks criteria/canonical? They say good_of deterministic function normalizes criteria into canonical JSON. Scoring likely uses _score_* maybe scores by criteria? Teacher answer adopted if score ==1 and canonical equivalent. It can change surface form. If eval scoring accepts equivalent canonical, surface variation might improve robustness? But if teacher canonical equivalent, not new content. More calls might help if teacher produces diverse surface forms for same good_of, but not better distillation. If scoring exact canonical? Then surface variation could hurt/help? But adoption requires score==1, so it passes eval. Hmm.

Path: Need dev split. Since frozen eval must not be touched, split corpus into train/dev by template? Use model errors on dev. Teacher answer replaces good_of only where student fails and teacher correct and not canonical equivalent? But if good_of is deterministic canonical target, replacing with teacher answer that is not canonical equivalent to good_of could conflict with eval scoring if eval expects canonical. The teacher's answer may be a different valid form accepted by score_*? They said good_of normalizes criteria into canonical JSON. If teacher answer score==1 but canonical != good_of, maybe score accepts noncanonical? That is possible. But training target could be teacher's valid but noncanonical answer. However if scoring requires canonical, then teacher answer with canonical != good_of and score==1 means scoring accepts alternative. Need be precise.

Conflict with "good_of deterministic": good_of is target function for given task criteria. If eval score has unique canonical, teacher cannot change content. If score accepts multiple canonical forms, good_of is one canonical representative; teacher can provide alternative valid target. But then "deterministic" doesn't conflict if teacher answer is another valid output; but you lose consistency. Need risk: teacher noise, label leakage? If using teacher on dev, you need held-out dev not same as eval; if dev from corpus, you can overfit dev. Need template-level split. Need "不碰尺子" means use corpus's tasks and good_of, split by template into train/dev; never train on eval frozen. Teacher calls only for dev errors. But if dev used to select teacher replacements, then when training on train, you need include those replaced targets? Actually teacher answers for dev tasks can be added to training, but then dev becomes train for next model; you need iterative? For one-shot, split train into train_fit and train_dev. Use current/previous model to identify errors on train_dev; ask teacher for corrections; add corrected examples to train_fit. But then train_dev becomes training data; its evaluation is no longer heldout. Need future dev. For contract learning, use k-fold by template: ask teacher for all model-error examples in each fold? Wait if you train on teacher corrections for errors, you are using dev items in training. That's standard active learning; the "dev" is not held out for final evaluation. But here final eval is frozen, so okay if no eval overlap. Need not touch eval. The risk is if train_dev distribution overlaps templates with eval, active learning can overfit to templates in eval? But eval is heldout instances maybe same templates? They mentioned template-level unverified. If eval and corpus zero instance, template may overlap. If active learn on corpus templates that overlap eval, could inflate. Need template-level split for measuring, but for training you can use all corpus. To assess method, hold out template split from corpus; final eval frozen.

Alternative to use teacher to generate different content: Use teacher to "验题" for tool_call? Maybe ask teacher to solve, and if teacher differs from good_of, inspect if good_of is wrong? But good_of deterministic from criteria, maybe teacher verifies. For training effect, use teacher only to create targets for cases where good_of is ambiguous? But if good_of deterministic, no ambiguity. Could ask teacher to generate counterfactuals/perturbations and their correct targets, but then it's data augmentation, not "adopt existing answers". Need "teacher-generated new tasks" with labels from good_of? Wait no teacher has no access to good_of? Could use teacher to generate new task/criteria and deterministic function computes target. But if criteria generated by teacher, good_of computes target. That changes training distribution. But user wants tool contract. Maybe spend 300 calls on generating hard negatives/perturbations with deterministic labels, not on answering existing tasks. But Q1 specifically "把老师用在模型答错的题上，让老师答案替换 good_of 当目标 —— 但这要一个不碰尺子的 dev 分裂" They ask risks and conflict. We can endorse this but with design: use only where teacher answer score==1 and canonical != good_of? Wait if canonical == good_of, replacing target doesn't change content. To truly change target, need teacher answer that is accepted by scorer but not canonical equivalent. If scorer has unique canonical, impossible. Then path is not replace good_of; it's add hard negatives/contrastive pairs where teacher explains why student output wrong? But if no teacher answers used as target, maybe use teacher as verifier to mine student errors and then apply deterministic good_of to those tasks (not new content). Hmm.

Let's understand data. Training corpus has tasks with criteria and good_of(task) deterministic. No teacher answers. They tried distill teacher for other classes, but adoption requires canonical equivalence. So teacher only provides surface variants. To change training target, you can use teacher on model-error tasks and replace good_of with teacher answer. But if teacher answer canonical equivalent, no content change. If not canonical equivalent but score==1, then it changes target content. But if canonical is defined as normalization to good_of? Wait "canonical(老师答)==canonical(good_of)" where good_of is canonical? They call "规范 JSON". If score==1 and canonical != canonical(good_of), then scoring accepts noncanonical? The rule would reject. If you relax rule to accept such answers, you are changing training target. But does it conflict with good_of deterministic? Only if good_of is supposed to be the unique correct target. If eval scorer accepts multiple, then good_of is one canonical label; teacher can provide another valid label. But then target is not deterministic function? The target for one sample may become teacher-dependent. That could be okay for robustness but breaks reproducibility. Need require two teachers? Hmm.

Maybe answer Q1: Current "300+" not worth. If you insist spend, spend on:
1. **Active error mining + teacher as generator of contrastive negatives/explanations, not target replacement**? But training target needs labels. For tool_call, use teacher to propose new tool schemas/tasks? Deterministic good_of can label if criteria provided. For classify/extract/format, use teacher to generate hard examples and adversarial surface forms; label with good_of. That changes input distribution, not target content. Does that "change training target"? It changes dataset distribution and model learns robustness. But not target. The question asks "才能真的改变训练目标、而不是只改表面形式". So need target change. The only target change is to allow teacher-valid noncanonical outputs as targets. So design:
- Freeze eval, make **train_dev split by template hash** from corpus, e.g., 20% templates. Do not use eval.
- Run current best checkpoint (T_f16 or base?) on train_dev, collect failures where score==0.
- For those failures only, call teacher once (maybe R=3 self-consistency? But need not). Keep teacher answer only if score==1. Do **not** require canonical==good_of. Instead, require:
  - score_teacher==1;
  - if canonical==good_of, discard as no target change (or keep as surface augmentation but not counted for content);
  - if canonical!=good_of, mark as "alternative valid"; include only if a second independent check/teacher or deterministic re-score confirms score==1 and canonical stable across R=3? But teacher is same? Need avoid noise. Could use two teachers? Not available maybe. Use R=3 and require majority canonical, all score==1. But if only one teacher, still risk.
  - Train on mix: original good_of for train_fit, teacher alternative for dev errors, maybe weight low (e.g., 0.3) because noncanonical target may confuse canonical contract.
- Risk: If eval scorer is stricter than teacher? score_teacher==1 on dev uses same scorer, so okay for dev. But hidden eval frozen uses same scorer. If canonical differs, eval accepts. So not conflict with scorer. It conflicts with "good_of is deterministic" as the only target function; you're expanding acceptable target set. Need document: you are no longer training to good_of; you're training to "any scorer-valid output", which is a **set**, not a function. This may reduce canonical consistency and harm format/classify if they expect exact canonical. Also if dev split has template overlap with eval, active mining can leak. Need template-level split.
- Another risk: model errors are correlated; training on them fixes those but can overfit to dev templates. Use k-fold and only evaluate on heldout templates not used for teacher/training. But final eval no overlap? Need check.
- Conflict with good_of deterministic: If scorer's accept set is singleton canonical, teacher alternative cannot be score==1 and canonical!=good_of; so path degenerates to no-op. If scorer accepts multiple, good_of is just one representative, and deterministic function is not the full target. So no logical conflict, but you must state target space changed.
- If you want true content change without changing target space, teacher can't. Need new tasks/criteria.

Maybe Q1 answer: 不成立. More teacher calls under current rule is "coverage theater": for tool_call zero training; for other classes canonical-equivalent surface variants. If loss ~0.0005, surface variants just add memorization pressure; might increase variance. 300+ should be spent only after changing adoption rule and splitting dev. Shape:
- 300 calls budget: 200 on active errors from template-heldout dev, 50 on template perturbation generation labeled by good_of, 50 on double-check/repair of ambiguous noncanonical accepted answers. But need not all? The user asks if not成立, 300+ should spend where and shape. We can propose exact allocation. Need "可执行形状": JSONL fields, conditions, stop.
- For tool_call, because target always good_of, teacher doesn't help training. Spend teacher on **verification only if adjudicating good_of bugs**. But if good_of deterministic and tested, skip. Or use teacher to generate new tool_call tasks? But target from good_of. The 208 tool_call are overrepresented; don't add more tool_call teacher calls. Instead rebalance corpus.
- For classify/extract/format, use teacher on **student failures** under dev split. But target replacement only if teacher's canonical differs. Need allow noncanonical? If not, no content change. So yes relax adoption rule to "score==1, canonical != good_of, and R=3 canonical stable" for up to e.g. 30% of class? Need thresholds.
- But if canonical differs, the training target is no longer good_of. That may be acceptable if eval scorer accepts it. But the contract might require canonical JSON; if eval score accepts, fine. Need measure.

Q2:
(a) Headline metric: 4-class macro average vs total correct/203. Since eval class proportions near equal (26/24.6...), macro vs total nearly same on ruler. But corpus imbalance affects training, not metric. For headline, recommend **macro average** because it aligns with "each contract class equal importance" and prevents majority class tool_call from dominating; also future eval changes. But if eval is frozen and near equal, both nearly identical. Judged by **decision sensitivity**: use macro for model selection/stop; also report total for comparability. Criterion: if any class count <20% of total or max/min >2x, use macro. Here max/min=53/50=1.06, so not necessary but harmless. Corpus imbalance doesn't affect metric choice; it affects training loss weighting. So answer: (a) 头条用宏平均，附属总正确数；因为优化目标应等权契约子能力，且宏平均对子类变化更敏感，防止 tool_call 多 3 题掩盖 classify 退化. But since counts near equal, difference negligible; do not use corpus proportion to weight headline.
(b) Training seed variance: make it a **硬门 with noise band**. Use mean±std from 4 seeds. Need define noise band. If Δ ≤ max(2*std pooled, 1 item? maybe 3 points? Actually 203 tasks, each item 0.49%. Need determine. They have 4 new seeds training+eval, each eval deterministic? T_f16 decodes temp=0 deterministic. So seed variance measured across training seeds. Compute per seed total/macro. Let σ = std of T_f16 seed scores. Define MDE = 1.96? For 4 seeds, use 95% interval? Hard gate: a new method is "win" only if its mean minus baseline mean > max(2σ, 3 questions? maybe). But with 4 seeds, std estimate uncertain. Could use bootstrap? Need executable. Since eval deterministic per seed, no eval noise, only training noise. We can say: run baseline and candidate each with same 4 seeds. For paired seeds? Seeds not paired? Use same seed indices. Compute Δ_i = candidate_seed_i - baseline_seed_i. If mean Δ > 0 and lower bound of 95% paired bootstrap/t CI > +2 questions? Need not overcomplicate. They want report band vs hard gate. I'd say hard gate: do not declare victory unless **paired mean Δ > max(2*std(Δ), 2 items)** and at least 3/4 seeds positive. But "std(Δ)" if 4 seeds. Or use total score. "Δ 不超过噪声带 ⇒ 不许宣布为胜利" is good. Also report mean±std. Criterion: Because eval is deterministic, any difference across seeds is training variance; if method effect < seed variance, cannot attribute. Hard门. Use macro Δ. Provide exact: with n=4 seeds, compute mean and sample std. Win if lower one-sided 95% CI > 0 and mean > 2*std? Hmm lower CI with n=4 uses t=2.353. Lower = mean - 2.353*s/2? Wait s of mean = s/√4 = s/2. Lower 95% = mean - 2.353*(s/2) = mean -1.1765 s. That's less stringent than 2s. But small n. Could set practical significance: at least +3 questions (~+1.5%). Need answer: Report mean±std; hard gate for victory: paired Δ mean > 0 and 95% lower bound > +2 questions (≈1% total) OR > 0.5? Need align with eval 203. Since scoring integer, MDE maybe 3 items. I'll propose:
  - Compute per-seed macro and total.
  - Noise band: σ_seed = std of baseline across seeds (and candidate). For 4 seeds, use max(σ_baseline, σ_candidate, 0.5).
  - Declare win only if mean Δ_macro ≥ max(2σ_pooled, 1.0 percentage point? 203 items => 1 item ≈0.49%; 1 pp ≈2.03 items). Use +3 items or +1.5%. Hmm.
  - Also require no class regression > noise? See (c).
Need not exact. But user asks "该做成报告里的一个带，还是一条硬门". I'd answer both: report band always; hard gate for claims. "Δ not exceeding noise band ⇒ no victory" is correct. Need give判据: if new method mean Δ < baseline mean + 2σ (or paired lower CI includes 0), cannot declare. But for continuous improvement, you can still iterate.
(c) classify regression. Should scoring add veto "任一子类退化 ⇒ 不许宣布整体提升"? I'd say yes for **claiming overall improvement**, not for scoring. The ruler should not change; add a **reporting/decision gate**. Because overall +14.67 can hide classify -4/-6. Given contract has 4 classes equal, a regression in any class is a product bug. But if class sample n=50, -4 could be noise. Need gate: regression must exceed noise band for that class. So veto if any class mean regression > max(2σ_class, 3 items? 6%). Actually 4 items out of 50 = 8%. With n=50, binomial std sqrt(0.5*0.5/50)=7.1% ≈3.5 items. So -4 could be noise. But if both quant levels degrade and previous shows same, signal. Need decide. Add veto: if any class lowers by > max(2σ_class, 4 items) and is not recovered by paired seeds, no "overall win". Since classify n=50, 4 items=8pp. They saw -4/-6. With deterministic eval but training seed variance unknown; if noise σ_class maybe 2-3 items. So -6 may exceed. The veto should be "任一子类退化超过该子类噪声带且无补偿" not any negative. But user asks "该不该加一条「任一子类退化 ⇒ 不许宣布整体提升」的否决项？" Strict any negative would be too brittle due noise. I'd say add as **decision gate**: any子类 mean regression with paired 95% CI < 0 and magnitude > MDE ⇒ veto. If just any negative, you'll never declare due noise. Need no silent降级. So answer: yes, but noise-aware. If they want strict product contract, any statistically credible regression is veto. Do not change scorer; add to experiment acceptance criteria.

Q3: 防、减. Four candidates A reweight corpus to ruler, B replay general instruction, C CURLoRA init, D class loss weighting. Need select and give判据, not all. Need choose. Which is root cause classify degradation? Likely corpus imbalance and overtraining/memorization? Let's analyze.

Corpus proportions: tool_call overrepresented, format underrepresented. classify in corpus 31.2% vs eval 24.6%, so classify not underrepresented; actually overrepresented by 1.27x. Yet classify degrades. Why? Could be catastrophic forgetting due QLoRA fine-tuning on narrow contract; general instruction ability lost. But classify is in corpus and eval, so why degrade? Maybe because training loss to 0.0005 memorized 512, but classify examples are too few/different? Actually classify corpus 160 vs eval 50. It might be overfit to training templates, hurting heldout classify instances. Extract improves. Format? Not mentioned. Classify both bf16/NF4 degrade. Could be because classify contract requires nuanced decision boundaries; fine-tuning on MC4 corpus with teacher surface forms maybe not enough. Or class imbalance? classify is 31% corpus, so not欠训. But eval classify 24.6%. A/D about配比 wouldn't directly explain classify because it's not underrepresented. However D class loss weighting could upweight weak class classify if measured. But root cause more likely **遗忘/过拟合到训练模板** or **目标形式/标签噪声**? Let's inspect.

Tool_call in corpus 40.6 but eval 26.1; overtraining tool_call may crowd out classify. But classify still 31.2, so maybe not. Format欠训. Extract corpus 18.8 vs eval 24.6, yet extract improves. So simple配比 not predictive: underweight extract improves, overweight classify degrades. So root cause likely not just配比; maybe data/template quality or forgetting. The previous marathon says classify both degrade. If classify has many examples, yet degrades, maybe because training on canonical good_of for classify causes a shift away from base model's general classification ability. But if eval classify is same contract, should improve. Could be because training corpus classify templates differ from eval? If template-level overlap unverified, maybe training classify templates cause overfitting to certain surface patterns and hurt eval classify. Or teacher surface forms? Adoption rule for classify? classify n=160 >128, gate effective. If adoption rate <0.70, classify not接入 teacher; if >=0.70, teacher surface. But they said only classify crosses gate, so gate may apply. But if adoption rate <0.70, class整体不接入 teacher, so classify targets still good_of. Hmm. The gate may not have changed? Not clear. Degradation of classify could be due to overfitting to good_of canonical JSON and losing base model's pretrained classification? But eval classify likely requires exact labels; maybe base model already good? Hmm.

Need choose among A B C D. The user asks "我看到四条候选，请选并给判据，别全都要" and answer root cause classify. I'd choose **B (replay/general instruction slice) + minimal A reweight?** But says select, not all. Need "防、减" maybe anti-forgetting and mitigation. If root cause is forgetting, B/C. If root cause is配比, A/D. Which is more likely? They have loss ~0.0005 = memorized; classify degrades while extract improves. That suggests catastrophic forgetting/overfitting to training distribution, not simple class weighting. Also literature says continuous instruction tuning causes forgetting; general instruction tuning mitigates. CURLoRA for limited data. But C changes optimizer initialization, may help but more invasive. B is cheap and evidence-backed. A reweight to match ruler addresses format/tool_call imbalance but not classify (classify already overrepresented). D class loss weighting could upweight classify, but if root cause is forgetting, upweighting classify might further overfit and hurt general. So root cause more likely **遗忘/窄域过拟合**, not配比. But we need separate with one experiment.

Design one experiment to separate配比 vs 遗忘: 
- Create two training sets from same 512:
  1. **配比修正版**: reweight/resample to match eval (format up, tool_call down) but no replay. If classify degradation due to crowding from tool_call, it should recover.
  2. **配比不变 + 通用回放切片**: same original proportions plus e.g. 10-20% general instruction/replay (or base model generated? Need no teacher? Use existing general instruction dataset). If classify degradation due to forgetting, it should recover.
- Train both with same seeds (at least 3 seeds), same hyperparams. Evaluate on frozen ruler. Discriminative signal:
  - If A (reweight only) fixes classify and format without hurting tool_call, root cause配比.
  - If B (replay) fixes classify while A doesn't, root cause遗忘.
  - If neither fixes, root cause template mismatch/label issue (not A/B/C/D), investigate split.
  - If both fix, combined.
Need "可观测判别信号": classify delta vs baseline, and maybe general instruction eval? But they have only frozen ruler. Need a heldout general instruction set? If using replay, need measure general ability. Could use a small general eval (e.g., MMLU? too heavy) or heldout instruction-following. But user wants one experiment. We can design:
  - Split corpus by template into train/dev? Hmm.
  - Use **two arms, same base, same seeds**:
    - Arm R: reweighted corpus to ruler proportions.
    - Arm P: original corpus + 15% general instruction replay (from e.g. open Hermes? no teacher). Need no造数. Use existing public dataset. But user may not have. Could use base model's original instruction data? Not specified. If no general data, B not executable. Maybe use a small slice of base model's pretraining? Hmm.
  - Compare classify on frozen eval and on **train-template-heldout corpus dev**. If classify degrades on eval but improves on dev, it's template overfit/memorization; if degrades both, forgetting. If reweight fixes eval classify but not dev,配比? Need signal.

Maybe better one experiment to separate配比 vs遗忘:
- Construct **same number of steps** but two data compositions:
  - C1: reweighted to ruler (A).
  - C2: original + replay (B).
- Also include **C0: original** as baseline.
- Evaluate on frozen ruler and on a **general instruction holdout** (to measure forgetting) and on **template-heldout corpus dev** (to measure contract generalization).
- Signals:
  - If classify regression correlates with general eval drop → forgetting (B/C).
  - If classify regression correlates with training class loss weight/tool_call overexposure, and reweight fixes →配比 (A/D).
  - If classify regression only on eval but not on corpus template-heldout dev → template mismatch/memorization, not配比/遗忘.
This is one experiment with three arms. Need "只选 B or C"? The question Q3 asks select防、减 candidates. I can select **B** as first-line mitigation (replay) and **C** if B fails? But "别全都要" maybe select one. But also asks classify root cause. I can say pick **B (replay) + a minimal A only for format?** Hmm.

Let's read Q3: "防、减（用户点名：「n 次后的防、减交给你了」）。我看到四条候选，请选并给判据，⛔ 别全都要：
      (A) 语料重新配比...
      (B) 掺一条通用/回放切片...
      (C) CURLoRA 式初始化...
      (D) 分类损失加权...
      ⚠ 并回答：classify 的退化，根因更可能是「配比」（A/D）还是「遗忘」（B/C）？
      你怎么用一个实验把这两个根因分开？"

So they want choose among A-D for mitigation. We can choose B as primary. But also maybe need A because format underweight. But "别全都要" means don't recommend all. We can say: Choose **B only** for this night; A is not root cause for classify but is needed for format eventually; D is risky; C is too invasive. But if format is underweight, A seems obvious. However Q3 asks防、减; maybe for classify degradation. We can say for classify, select B. For overall配比, A is separately justified but not as classify root cause. But they said don't all. Hmm.

Could choose **A** because they already measured配比错位; format 0.38x under-trained, tool_call 1.56x over-trained. But classify is not underweight; A doesn't address classify. The question asks classify root cause more likely配比 or遗忘. If we answer遗忘, then B/C. CURLoRA specifically finite data and maintain base perplexity, directly addresses forgetting. B general instruction replay directly addresses forgetting per CF. Which one to select? CURLoRA changes initialization; B changes data. B has external CF evidence and is simpler. C has evidence for limited data and preserving perplexity. But B requires general data and may dilute contract; C may be low cost. Need pick one. "防、减" with n times: if many iterations, replay prevents drift. CURLoRA initialization only once, not per iteration? It initializes LoRA; for iterative n times, need reinit each time? Maybe C is less practical. B is robust. So choose B. Give判据: if classify degradation is forgetting, B should restore classify without dropping tool_call; if B fails while A fixes, then配比. But we need one experiment to separate. I'll recommend run **2-arm experiment**: R = A reweight only, P = B replay only. If can only do one, choose B. But Q5 asks if only one thing tonight, maybe run seed variance? Hmm.

Need Q4: Template-level generalization vs memorization. Need executable judgment producing a number. They have MANIFEST heldout_template unverified. Need measure template-level overlap and generalization. Approach:
- Define template extraction function T(task) deterministic, e.g., canonicalize prompt by removing slot values/entities/numbers/strings; or use n-gram/minhash? Need executable.
- For each eval task and corpus task, compute template signature. Measure instance overlap=0; template overlap = |{T(eval)} ∩ {T(corpus)}| / |{T(eval)}|. But if templates not identical, need similarity threshold. Could use normalization: replace all JSON values/strings/numbers with placeholders, normalize whitespace, maybe strip examples. Compute exact template signature. Number: template_overlap_rate. If >0, eval templates seen in training. But even if 0, model could memorize instance? They need "模板级泛化 vs 记忆". Need run:
  - Split corpus by template into train/dev (template-disjoint). Train on train templates, evaluate on dev templates. Compare dev score to eval score. If dev score ≈ eval score and both > baseline, template generalization. If train-template score high but dev-template score low, memorization.
  - But they already trained on all 512 and eval frozen. Need a post-hoc test: for each eval instance, find nearest training template via embedding? But that's proxy. Better: run **leave-cluster-out**? Too expensive. Could measure **template novelty** by exact normalized signature. If eval template not in train, then high eval score cannot be pure template memorization, but could be instance memorization? Instances zero overlap. If template disjoint and instance disjoint, high score supports generalization. Need produce number: template overlap rate. Judgment: if template_overlap_rate=0 and eval score > baseline, then at least no exact template memorization. But "template-level泛化 vs记忆" maybe need more.
- Executable: 
  1. Write `template_id(task)` that takes prompt, replaces all JSON literals/entities/numbers with `<VAL>`, lowercases? Actually if tool names vary, replacing all might over-normalize. Need define by task schema. Use regex to mask:
     - numbers -> `<NUM>`
     - quoted strings except keys? -> `<STR>`
     - UUID/emails -> `<ID>`
     - whitespace normalize.
     - For tool_call, mask tool names? If mask tool names, templates across tools same. If not, tool name is template. Need decide. For generalization, tool name is part of schema, but new tool names? The contract may require using given tool name, so masking tool names overstates. Better template = prompt skeleton with slot placeholders but keep structural keys and tool names? Hmm.
  2. Compute exact template hash for eval and corpus. Report `template_overlap = |E_t ∩ C_t| / |E_t|` and `instance_overlap = 0`.
  3. If overlap > 0, create a **template-disjoint dev split** from corpus: hash templates, assign 20% templates to dev, 80% to train. Train on train templates for e.g. 3 seeds, evaluate on dev templates. Compare:
     - `generalization_gap = score_on_seen_templates - score_on_unseen_templates` (same eval code on corpus dev).
     - If gap > noise band (e.g., >2σ or >10 points), memorization/template overfit.
     - If gap small and unseen score > baseline, template generalization.
  4. For final eval, compute for each eval task whether its template hash appears in training templates. Report `eval_seen_template_accuracy` vs `eval_unseen_template_accuracy`. The number is the gap. If unseen accuracy ≈ seen accuracy, template-level generalization; if seen >> unseen, memorization.
- Need "能跑出一个数". Provide formula and threshold. Judgment:
  - `template_overlap_rate` must be 0 for heldout claim. If >0, cannot claim template-level heldout.
  - `Δ_template = acc_seen - acc_unseen`. If Δ > max(2σ_seed, 5个百分点), memorization. If Δ ≤ noise and unseen acc > base+? then generalization.
  - Also per class counts.
- Since eval frozen may share templates with corpus. Need compute and freeze template signature function. If overlap >0, then any eval score increase could be template memorization; need template-disjoint corpus dev to disentangle.

Q5: If only one thing tonight, choose which? Need choose. Options: run seed variance? Rebalance? Teacher active learning? Template overlap? Given current uncertainty, I'd choose **measure training seed variance + noise band** before any new training. Because all claimed effects +14.67 may be within seed noise? T_f16 zero variance due deterministic decode but training seeds not measured. Without noise, cannot judge any intervention. They are already补测 4 seeds × train+eval ~2h. So tonight do that. But user asks "如果这一夜只能做一件事，你选哪件？为什么？" Yes choose finish seed variance and compute paired noise bands per class/total. Because if effect not above seed noise, all Q3/Q1 changes are premature. But maybe if already running, choose template overlap? Which is more critical? Let's evaluate.

They already have T_f16 three runs identical, discovered not seed variance. Training seed variance正在补测 4 new seed × train+eval ~2h. So "only one thing" tonight could be that. It is already planned. Need maybe choose **template-level overlap measurement** because it's cheap and can be done while seeds run? But "只能做一件事" if compute resources? The seed variance is more important for declaring victory. The template overlap is also critical for generalization. But if only one, I'd run seed variance because it gates all claims. However they might already be doing it. The question likely expects choose seed variance. But maybe they want "Q5 if only one thing" answer: run seed variance and freeze noise band, not teacher 300. Because without it, any Δ is uninterpretable. We can say if seed variance run is already scheduled, then next is template overlap. But answer one: **补测训练种子方差并冻结噪声带**. Why: current 173 zero variance is fake; +14.67 could be seed. Need mean±std per class, MDE.动手条件/停手条件.

Q6: What observation would prove "按你判的做" wrong? Need observable signals. We need give specific to our recommendations. Our recommendations: Q1 don't add teacher under current rule; if add, active dev target replacement. Q2 macro, seed noise gate, class veto. Q3 choose B replay. Q4 template overlap. Q5 seed variance. Q6: What observations would falsify our judgments?
Need provide observable signals:
- If training seed variance across 4 seeds is > e.g. 7 points total and class σ > 4, then our Q2 hard gate too strict? Actually would prove that existing Δ +14.67 is not meaningful? Wait "按你判的做是错的" means if we say don't spend teacher, then observation that teacher surface-only additions significantly improve eval beyond seed noise and template-disjoint dev would falsify "teacher calls buy zero". So if adding canonical-equivalent teacher surface variants (without changing target content) produces > noise improvement on template-disjoint eval and does not degrade any class, then our Q1 "surface only doesn't help" is wrong.
- If replay (B) does not fix classify while reweight (A) does, then our Q3 root cause遗忘 and choice B is wrong.
- If template overlap exact is 0 and eval score improves only on unseen templates, then Q4 concern not issue.
- If seed variance is small (<2 items) and classify regression is consistent, then Q2(c) veto is justified; if seed variance huge, our veto thresholds wrong? Hmm.
- For Q2 macro vs total: if macro and total disagree in decision (e.g., total +10 but macro -2 due one class), and product cares total, then macro choice wrong? But we can define.
Need "什么观察算我错了" with observable signal, not vague. We can list per major recommendation.

Also need include "动手条件 / 停手条件 / 什么观察算我错了" for each? The prompt: "直接给结论 + 可执行形状。我会照着动手，所以请写清「动手条件 / 停手条件 / 什么观察算我错了」。" Could structure per Q with 结论, 动手条件, 停手条件, 反证信号. Need be concise but thorough.

Need maybe include common constraints and references.

Let's plan final answer structure:

Start with "总判" maybe:
- Q1: 不成立。当前 300+ 老师调用买不到更好蒸馏，最多买验证/表面覆盖。要改变训练目标，必须改采纳规则：允许 score==1 但 canonical != good_of 的老师答案进入目标，并用模板隔离 dev 做主动错误挖掘。否则不要花。
- Q2: 头条用 4 类宏平均；总正确数并列。种子方差做成硬门 + 报告带。子类退化加噪声感知否决项。
- Q3: 选 B（通用/回放切片）作为第一防减；A 是配比修复，不是 classify 根因。classify 根因更可能是遗忘/窄域过拟合，不是配比。用一个两臂实验分开：A-only vs B-only。
- Q4: 模板级用可计算 template hash + 模板隔离 dev，报告 `template_overlap_rate` 和 `seen-unseen gap`。
- Q5: 今晚只做训练种子方差+噪声带（若已在跑，冻结它；不要开新训练）。
- Q6: 给反证信号。

Need maybe answer Q1 in more detail:
Current adoption rule:
- tool_call: teacher only验题, target good_of. Training effect zero. If teacher finds good_of bug, that's not distillation; it's label repair. Need budget separate.
- other: score==1 AND canonical==canonical(good_of) ⇒ target canonical equivalent. It only changes surface realization. If model already memorized 512 at loss 0.0005, adding surface variants might increase robustness to phrasing but not teach new contract content. If eval scoring is canonical/function-based, surface variants may be neutral or harmful. More calls increase adoption coverage but not target entropy. So "160不够加到300" is wrong metric; you need "多少错误被老师修成非 good_of 的有效目标" not "多少调用".
Executable shape for 300+:
- First, split corpus by template hash into train_fit (80%) and dev_mine (20%), ensure no eval overlap. Freeze dev before any teacher call.
- Run current best checkpoint (or base if no current) on dev_mine, collect errors where `_score_*==0` and model confidence? Use no confidence maybe.
- Call teacher only on these errors, R=3 (or R=1 if budget tight) per task. 300 budget: max 100 tasks × 3 calls. Do not call on tasks already correct. For tool_call, if target must be good_of, only call if you suspect good_of bug; cap 20 calls. For classify/extract/format, allow adoption if:
  - all R=3 teacher answers score==1;
  - canonical majority exists;
  - canonical != canonical(good_of) for at least some? Actually to change content, require canonical != good_of. If canonical==good_of, discard from "content" but can keep as surface augmentation with weight 0.1.
  - If R=3 disagree, discard (no silent降级).
- Add adopted alternatives to train_fit with weight e.g. 0.3-0.5 relative to good_of. But then final target set is no longer good_of singleton. Need measure on dev_mine? Wait you trained on dev_mine; cannot use. Need nested: split dev_mine into mine_pool and eval_pool by template. Use mine_pool for teacher and add to train; eval_pool remains untouched. Or use k-fold: for each fold, teacher on other folds. For simplicity: 70% train_fit, 15% mine, 15% local_test (template-disjoint). Teacher only on mine; local_test for validation. Final frozen eval for final.
- Stop conditions: if teacher alternatives adoption rate <5% on errors or all adopted are canonical==good_of, stop; teacher calls don't change target. If local_test no improvement above noise after 2 seeds, stop.
- Risks: noncanonical teacher targets may reduce canonical consistency; if scorer actually requires canonical, adoption rate will be 0 or local_test degrades. If template overlap with eval, active mining leaks. If good_of deterministic and scorer accept set singleton, path is impossible; then don't replace good_of, instead generate new tasks/criteria. Need state.

Maybe Q1 "与 good_of 是否冲突": Not if score accepts multiple valid outputs. But if good_of is the only canonical, then replacing with noncanonical teacher answer is by definition outside target; you're changing contract. Also deterministic good_of means no teacher needed for labels; teacher can only add alternative realizations or new inputs. To get new content, you need new tasks/criteria, not teacher answers to existing tasks.

Q2 details:
(a) Macro vs total:
- Since eval class counts 53/50/50/50, macro ≈ total/203 within 0.1? Compute difference? Not exactly. Macro average of accuracies, total correct. If all classes equal 50 except tool_call 53, difference small. Use macro as headline. Judged by: if class counts balanced within 2x and product treats classes equally, both; if max/min >1.5 or any class <15% total, macro mandatory. Here max/min=1.06, so not affecting metric, but use macro because contract classes are separate capabilities. Corpus proportions affect training, not metric. If you want optimize total, you may let tool_call dominate; but eval tool_call only 26%, so not huge. Still macro aligns.
- Report both: macro and total; decisions use macro; total for regression.
(b) Seed variance:
- Always report mean±std per class and macro across training seeds. Hard gate: no victory unless paired Δ lower 95% bound > 0 and mean Δ_macro > max(2σ_Δ, 1.5 percentage points) (≈3 questions) and no class veto.
- Since eval deterministic, σ is training seed only. With 4 seeds, compute sample std. Use paired same seed indices if possible. If baseline and candidate seeds not paired, use pooled std.
- If Δ within noise band, label "indistinguishable" not "win". Not a hard stop for engineering, but hard stop for claim.
(c) Class veto:
- Yes, add decision gate, not modify scorer. Veto if any class mean regression > max(2σ_class, 4 items) and paired CI below 0. If only 1-2 items negative, treat noise. Because n=50 per class, 4 items=8pp. With seed variance, threshold. This prevents overall +14 hiding classify -6. If product contract says any class regression unacceptable, then strict any negative after 4 seeds? But with noise, need repeated. I'd say "任一子类退化超过噪声带 ⇒ 否决整体提升". If user insists "任一子类退化" literal, then noise will veto randomly; not acceptable. Use noise-aware.

Q3 details:
Choose B. Let's justify:
- A: reweight to ruler is needed for format/tool_call mismatch, but classify is already overrepresented in corpus (31.2% vs 24.6%), so A cannot be primary cause of classify degradation. If classify degrades despite >ruler weight, simple配比 root cause less likely. A may fix format but not classify.
- D: loss weighting could force classify, but if root cause is forgetting, upweighting narrow classify may accelerate forgetting and hurt other classes. D is a treatment for imbalance, not forgetting; classify not underweight. Don't choose.
- C: CURLoRA is plausible for limited data, but it changes optimizer/initialization and is harder to attribute; it is a second-line if B fails and you can control seeds. Not first.
- B: replay/general instruction slice directly targets CF literature. It can be added without changing ruler; measure with general eval and class deltas. Choose B.
- Root cause classify: more likely遗忘/窄域过拟合, not配比. Evidence: classify overrepresented in corpus yet degrades; extract underweight yet improves; loss 0.0005 means memorized training set; bf16/NF4 both degrade. This points to narrow fine-tuning/forgetting or template overfit. But need experiment to separate.
Experiment:
- Four arms? They said one experiment. We can design one experiment with 3 arms:
  - R: original corpus (control)
  - A: reweight to eval proportions (format up, tool_call down, classify maybe keep)
  - B: original + replay slice (e.g., 10-20% general instruction data, same total tokens/steps)
  - Optionally C? Not needed.
- Same base, same QLoRA hyperparams, same 4 training seeds, temp=0 eval. Evaluate frozen ruler and a **general instruction holdout** (e.g., 200 prompts from public general SFT not in training) and template-heldout corpus dev.
- Discriminative signals:
  - If A fixes classify without general eval drop, root cause配比/crowding.
  - If B fixes classify while A doesn't, root cause遗忘.
  - If neither fixes but both hurt general eval, root cause target/template mismatch or label issue.
  - If A improves format but not classify and B improves classify but not format, run both? But "one experiment" can reveal.
- Judgement threshold: classify recovery must be > noise band (e.g., +4 items on classify, 50 questions) and general eval drop ≤ 2σ. If B increases classify by ≥4 and tool_call not down >2 items, accept B. If A does same, accept A. If both fail, stop training and fix data/template.
Need "动手条件 / 停手条件 / 反证": 
- 动手 B if classify regression confirmed > noise band across seeds and general eval drop > noise. Use replay 15% by tokens, not by examples? Need specify. If corpus 512 examples, 15% ≈ 77 examples? But general instructions maybe longer. Match tokens/steps. Cap 20% to avoid diluting contract.
- 停手 if B causes tool_call or format drop > noise, or general eval doesn't improve and classify doesn't recover after 2 seeds. 
- 反证 if A-only fixes classify while B doesn't, our root cause/choice is wrong.

Q4 details:
Template-level generalization vs memorization:
Define template hash function:
- For each task prompt, parse if JSON? Replace:
  - all quoted strings that are values (not keys) with `<S>`
  - all numbers with `<N>`
  - all UUIDs/emails/URLs with `<ID>`
  - all enum labels? Maybe keep keys and structure; for classify, labels in prompt? Need careful. If labels are part of criteria, replacing them may make templates same across labels, over-normalizing. But template means structure independent of content. For "heldout_template", they likely mean task template like the wording pattern, not the semantic label. We can use a conservative signature: keep task type and prompt skeleton after masking only values that are allowed to vary by instance; do not mask label names or tool names if they are part of contract. Document.
- Compute `template_id` using SHA256 of normalized prompt.
- Compute:
  - `instance_overlap = |eval_ids ∩ corpus_ids| / |eval|` (already 0)
  - `template_overlap = |T(E) ∩ T(C)| / |T(E)|`
  - Per class.
- To measure memorization vs generalization, create **template-disjoint corpus dev**:
  - Split corpus templates into 80/20, train on 80% templates, evaluate on 20% unseen templates. Use same scorer. Train 2-3 seeds.
  - Report `seen_acc` (on train templates or a heldout instance within seen templates? Need separate instances) and `unseen_acc`.
  - `template_gap = seen_acc - unseen_acc`.
  - Judgment: If `template_overlap=0` and `|template_gap| ≤ max(2σ_seed, 5pp)`, then no evidence of exact-template memorization; high eval score supports generalization. If `template_gap > max(2σ, 10pp)`, memorization/template overfit. If `template_overlap >0`, heldout claim invalid; report which templates.
- Executable command shape: a script `tools/template_overlap.py` outputs JSON:
```
{"instance_overlap":0.0,"template_overlap":0.0,"per_class":..., "seen_acc":..., "unseen_acc":..., "gap":...}
```
- Stop condition: don't claim template-level generalization if overlap >0 or gap > noise. Fix by template-level split.

Q5:
Choose seed variance. 
- If only one thing tonight: finish 4-seed training variance for T_f16 (and baseline? Need both? They said 4 new seed × training+评测. To get Δ, need same seeds for baseline? Baseline maybe no training? A baseline GGUF no seed? Need training seeds for T and maybe B? They need baseline B trained? Actually B_q4/B_f16 are baseline? Wait A baseline GGUF, B_q4/B_f16? Maybe B = base? T = trained? They say five arms: A baseline GGUF, B_q4, B_f16, T_q4, T_f16. B likely base model quantized? T trained? To measure training seed variance, need retrain T with 4 seeds. Baseline B maybe deterministic? B_f16 is base model f16, no training seed. So Δ per seed = T_seed - B_f16 (same base eval). Good.
- Compute per class and macro. Freeze noise band.
- Why: Without it, +14.67 and classify -6 cannot be judged. It also gates Q1/Q3. 2h cost, highest information.
- Stop: after 4 seeds, if σ_total > 5 points or classify σ > 4 items, any single-run conclusion invalid; only paired mean with CI. If σ small, proceed.
- 动手条件: have T_f16 training script, eval deterministic temp=0, same data. Run seeds 0-3. 
- 停手条件: if eval harness changes, stop; if any seed uses different context/quant, discard. 
- 反证: If seed variance is zero (all 4 seeds exact same) despite different seeds, then training seeds don't affect output (unlikely) or seeds not actually varying; our emphasis wrong.

Q6:
What observations would prove our judgment wrong:
List per:
- Q1: If adding canonical-equivalent teacher surface variants (no target content change) to original corpus improves macro by > noise band and no class regression on template-disjoint eval, then "teacher surface-only is useless" is wrong. Observable: `Δ_macro(teacher_surface vs control) > MDE` and `template_overlap=0`, `classify` not down. Stop/revise.
- Q2: If seed variance band is so wide that no method ever exceeds, then hard gate with 4 seeds is underpowered; need more seeds or paired design. Observable: 95% CI width > 10 points. But that doesn't prove our gate wrong, just underpowered. If macro and total disagree in opposite direction and product decision should follow total, then macro headline wrong. Observable: total +≥3 items while macro ≤ -0.5pp, and business cares total.
- Q2(c): If class veto blocks a method that improves total by large amount and the regressed class is later shown noise (paired CI crosses 0), then veto too strict. Observable: class regression not reproducible across seeds; CI includes 0. But our noise-aware veto avoids.
- Q3: If A-only reweight fixes classify while B replay does not, then classify root cause is配比 not遗忘; our choice B/root cause wrong. Observable: after same seeds, A classify +≥4 items, B classify < +2 items.
- Q4: If exact template overlap is 0 and seen-unseen gap ≤ noise, then template memorization concern is not active; our requirement for template-disjoint split is precaution not blocker.
- Q5: If 4-seed variance is tiny (<1 item total, <2 items per class) and existing +14.67 is robust, then seed variance wasn't the bottleneck; our "one thing" should have been template overlap or teacher active mining. Observable: σ_total < 0.5 items? Hmm.
- Also if teacher active replacement with noncanonical targets improves local_test but frozen eval does not due canonical? Hmm.

Need also mention "共同约束" in answer. We can reference anti-patterns:
- "存在 ≠ 有意": teacher adoption rule exists but doesn't imply it changes target.
- "隐患被默认值挡着": gate only n≥128 means extract/format never trigger; looks like gate exists but not active.
- "判据粒度不得粗于事实": class-level classify regression hidden by total; need per-class.
- "优化类任务没有完成只有停止": define stop conditions.
- "可见阈值会被优化掉": don't use dev same as eval; freeze splits.
- "在变化前后读数相同的证据，判不了这次变化": seed variance.
- "代理量当锚点会双向错": don't use teacher calls count as distillation quality; use target entropy/alternative adoption rate.

Need craft final answer in Chinese, direct, with headings. Desired oververbosity 5, but this is complex. Need be clear and executable. Probably final will be long. We can structure:

```
总判（先给结论）
Q1 ...
Q2 ...
...
```

Need include "动手条件 / 停手条件 / 什么观察算我错了" maybe as bullets under each Q.

Let's flesh each.

Detailed Q1:

结论:
- 不成立。当前 300+ 老师调用不会自动买到更好蒸馏。
- 原因: tool_call 目标恒 good_of，老师不进语料；其他三类采纳必要条件是 canonical 等价，所以被采纳目标与 good_of 规范等价，只换表面形式。调用数 160→300 只增加覆盖/验题/形式多样性，不改变目标内容。若 loss 0.0005，模型已背下 512，表面多样性最多提高渲染鲁棒性，且可能过拟合老师风格。
- 如果要真的改变训练目标，唯一干净路径: 让老师产生 **score==1 且 canonical != canonical(good_of)** 的有效替代目标，并只在这些题上替换/混合。否则不花。

动手条件:
- 先做 template-disjoint dev: 从 corpus 按模板 hash 分 train_fit 70%, mine 15%, local_test 15%，与 frozen eval 零实例且零模板更好。冻结 local_test。
- 跑当前最佳 T_f16 在 mine 上，收集 `_score_*==0`。
- 对错误题调用老师，R=3；全部 score==1，且多数 canonical 一致；若 canonical==good_of，标记 surface-only，权重 0.1；若 canonical!=good_of，标记 alternative-target，权重 0.3-0.5 加入 train_fit。tool_call 若目标必须 good_of，最多 20 次用于验 good_of bug，不计入蒸馏收益。
- 300 次预算形状: 例如 100 道错误题 × R=3 = 300。只打错误，不打全量。若错误题不足 100，不要补打正确题；把剩余预算停掉。
停手:
- 若 alternative-target 采纳率 <5% of errors，或所有采纳 canonical==good_of，停止，说明路径无效。
- 若 local_test 在 2 个训练种子下 macro 提升 < 噪声带，停止。
- 若任一子类退化超噪声，停止。
反证:
- 若 surface-only 老师变体也能在 template-disjoint local_test 上超过噪声地提升 macro 且无类退化，则我判“表面形式不改变训练目标”错了。
风险:
- 与 good_of 冲突？如果 scorer 接受集合是唯一 canonical，则 canonical!=good_of 且 score==1 不存在，路径自动退化；如果 scorer 接受多解，则 good_of 只是代表，冲突不在逻辑，在你把目标从“函数”改成“集合”。必须显式记录，否则是契约漂移。模板重叠会泄露，需模板隔离。

Q2:
(a) 结论: 头条用 4 类宏平均；总正确数作为并列。判据: 只要决策会按类看，就用宏；若类数极不均衡，宏强制。这里尺子几乎均衡，宏/总差异小，但 corpus 不均衡不影响尺子指标选择，只影响训练。不要用 corpus 比例给尺子加权，否则把训练错位正当化。
动手: 报告 JSON `{macro, total, per_class}`；模型选择用 macro；若 total 和 macro 冲突，先按 veto 规则。
停手: 若 macro 提升但任一子类回归超噪声，不能宣布整体提升。
反证: 若业务明确只优化总正确数且 class 等权是错，则宏平均错；可观察: total 提升 ≥3 题而 macro 下降，且产品接受该 trade-off。

(b) 结论: 报告带 + 硬门。必须报告 mean±std；宣布胜利必须过噪声门。
判据: 用 4 seeds，计算每类、macro 的 mean/std。配对同 seed 的 Δ。若 paired 95% lower bound ≤0，或 mean Δ_macro ≤ max(2σ_Δ, 1.5pp≈3题)，或任一子类 veto，则只能说“不可区分/未胜”。不要用单次 173 当证据，它只是 temp=0 解码确定性。
动手: 4 seeds train+eval，保留 per-seed 原始分。 
停手: 若 CI 宽度 > 10 分，说明种子数不够，不能做小效应判断；要么加 seed 到 8，要么只追大效应。
反证: 若 4 seeds 方差为零且不同 seed 文件实际不同，则训练种子对输出无影响，噪声门过强；但先检查 seed 是否真传入。

(c) 结论: 该加，但加在决策门，不改 frozen scorer。噪声感知否决：任一子类 mean 回归 > max(2σ_class, 4题) 且 paired CI<0 ⇒ 不许宣布整体提升。literal “任一负”太脆，50 题里 -1 是噪声，会常驻否决。
动手: 自动脚本 veto，不靠人。
停手: 出现 veto 时停发布，继续训练/改配比。
反证: 若某子类回归重复出现但 paired CI 包含 0，且增加 seeds 后消失，则我的阈值过严/该次是噪声。

Q3:
结论: 选 B（通用/回放切片）作为第一防减。A 不是 classify 主因，D 风险高，C 二线。classify 退化根因更可能遗忘/窄域过拟合或模板过拟合，不是配比。
判据:
- classify 在语料中 31.2% > 尺子 24.6%，仍退化；extract 18.8% < 24.6% 却提升；loss 0.0005 记忆；两档量化都退化。配比解释力弱。
- B 直接对应 CF 文献“通用指令微调缓解后续遗忘”。
实验分开:
- 三臂，同 base/超参/4 seeds: C0 原配比；A 重配比到尺子；B 原配比+15% tokens 通用指令回放。
- 评测: frozen ruler per-class + template-disjoint corpus dev + 一个通用指令 holdout（防回放只刷分）。
- 信号:
  - A 修 classify 且通用 holdout 不降 ⇒ 配比/拥挤。
  - B 修 classify 且通用 holdout 不降 ⇒ 遗忘。
  - 都修 ⇒ 两者都有。
  - 都不修且 seen-unseen gap 大 ⇒ 模板过拟合/标签问题。
- 阈值: classify 恢复需 ≥+4/50（8pp）且 >2σ_class；tool_call 下降 ≤噪声；通用 holdout 下降 ≤噪声。否则不算修好。
动手条件: classify 回归确认超过种子噪声，且通用 holdout 有下降。B 回放比例 10-20% tokens，先 15%，3 epoch? Need match steps? Use tokens/steps equal, not example count. 
停手: B 若让 tool_call/format 任一退化超噪声，或 total token 训练后通用 holdout 不升，停。
反证: A-only 修复 classify 而 B 不修，则根因是配比，我错。

Q4:
结论: 可执行判据=模板签名重叠率 + 模板隔离 seen/unseen gap。
动手:
- 写 `template_sha(task)`：规范化 prompt，掩码实例值：数字→<N>，字符串值→<S>（保留 key、工具名、标签名等契约字段；如果你要测新工具名泛化，则也掩码工具名，并另报一版）。空白/大小写归一。
- 计算:
  - `I = |ID_eval ∩ ID_corpus| / |eval|`
  - `T = |T_eval ∩ T_corpus| / |T_eval|`
  - per class.
- 若 T>0，不能声称模板级 heldout；列出重叠模板。
- 然后从 corpus 按 template hash 做 80/20 模板隔离，训练 2-3 seeds，评 dev unseen templates。报告 `seen_acc`, `unseen_acc`, `gap=seen-unseen`.
判据:
- `T=0` 且 `gap ≤ max(2σ_seed, 5pp)` ⇒ 无 exact-template 记忆证据。
- `gap > max(2σ, 10pp)` ⇒ 记忆/模板过拟合。
- 最终 eval 分 `seen_template_acc` vs `unseen_template_acc`；若 unseen 接近 seen 且都高于基线，支持泛化。
停手: T>0 或 gap 超阈值，不得宣布模板泛化。
反证: 若 T=0 且 unseen 与 seen gap 小，则模板记忆风险不在当前数据；我要求模板隔离只是保险。

Q5:
结论: 今晚只做 **训练种子方差 + 噪声带冻结**。若已在跑，等它出结果，不开新训练。
为什么: 当前唯一硬事实是 T_f16 三次 173 是解码确定性，不是种子方差；没有噪声带，+14.67/-6 都无法判。它成本 ~2h 已计划，信息增益最高。
动手条件: 同数据、同超参、同 eval temp=0，至少 4 个真实训练 seed，保存 per-seed per-class。
停手: 若 seed 参数未真正改变、或 eval harness 变动，丢弃重跑。
反证: 若 4 seed 方差 <0.5题总且每类 <2题，则种子方差不是瓶颈，我应把“今晚一件事”改成模板重叠或 A/B 分离实验。

Q6:
List as above.

Need also include "共同约束" references maybe at end. Could integrate.

Need ensure no造数. We can use placeholders "例如" but not invent actual results. We can cite their numbers.

Need maybe address "量化负担" not asked, but can mention interaction +5 maybe noise? Actually Q2 seed variance. The +5 interaction maybe from single run; need seed variance. Not necessary.

Need maybe mention "T_f16 三次相同 173" as decode determinism, not seed. Yes.

Need maybe answer Q1 "160 老师不够我加到 300+" directly: "不够不是数量问题，是采纳规则让老师买不到目标内容。加到 300 也不会成立。" Good.

Need maybe mention "tool_call=纯验题（对训练零作用）" correct. "其余三类=表面形式" correct by构造. If teacher answers canonical equivalent, they are not content. So yes.

Need maybe discuss "gate n≥128" hidden default: "隐患被默认值挡着": extract/format never trigger. We can mention in Q1: That gate is a default value shielding; don't count it as validation. Only classify crosses, so extract/format teacher data if any would be unguarded? Actually rule: if class adoption rate <0.70, class整体不接入; and it only takes effect when n≥128/class. For n<128, gate doesn't apply, so if you do use teacher for extract/format, you might接入 even if adoption rate low. But currently maybe not using? They said "只有 classify(160) 越过 128；extract(96) 与 format(48) 都不触发这条门." This is a隐患. We can mention: In Q1, don't add teacher calls to extract/format without a gate; the gate is inactive due n<128, so adoption rate could be bad but no stop. Need fix gate: use Bayesian/rule for small n, e.g., require minimum 95% lower bound of adoption rate ≥0.70 or Wilson interval. But question not directly. Could mention under Q1停手: for n<128, replace gate with Wilson lower bound; otherwise silent降级. This is valuable. Let's include.

Need maybe mention "canonical equivalence necessary condition" means teacher answer accepted only if canonical same. If score==1 and canonical==good_of, teacher target is same canonical but different surface. If score==1 and canonical!=good_of, it's rejected. So by construction, adopted teacher targets are canonical-equivalent. Thus "蒸馏" is actually "改写". Good.

Need maybe answer "这条路的风险，以及它与「good_of 是确定性函数」是否冲突" in Q1:
- Risk: If you replace good_of with teacher answer that is score==1 but canonical!=good_of, you no longer have a deterministic target function; you have a set of scorer-valid outputs. The training target becomes teacher-dependent and non-reproducible. If the contract requires canonical JSON, you may teach noncanonical forms and hurt. If scorer actually requires canonical, path impossible. Also dev split leakage if templates overlap frozen eval. Also active learning on errors may overfit to dev errors and hurt general. Need k-fold/template isolation.
- Conflict: No conflict if score accepts multiple valid outputs; good_of is just one representative. Conflict if score's accept set is singleton. Need verify by finding any teacher answer with score==1 and canonical!=good_of; if none, path is dead. That's a concrete动手 condition.

Need maybe mention Q2(a) "语料配比影响吗?" Answer: corpus imbalance affects training, not metric. Don't change ruler weights to match corpus. If you want to optimize macro, you may reweight training loss/classes, but headline remains macro. The fact eval near equal means total and macro nearly same, so class counts don't justify total. Corpus proportions are a training problem, not scoring.

Need maybe mention Q2(b) "训练种子方差正在补测 4 new seed × training+评测约2h". We can say use 4 seeds is minimum; if CI too wide, 8. Hard gate. "mean±std" as report, "lower bound" as gate.

Need maybe mention Q2(c) "任一子类退化 ⇒ 不许宣布整体提升" maybe add "否决项应进 CI 门，不应进 frozen scorer". Because changing scorer after seeing results would be cheating/overfit. Good.

Need maybe mention Q3 "classify 两档都退化" with n=50. The regression -4/-6 maybe noise? With seed variance unknown. We should say confirm after seed variance. If noise σ_class is e.g. 3 items, -4 not veto; -6 maybe. But they saw both quant levels. Need not造数.

Need maybe design Q3 experiment more concretely:
- Data arms:
  C0: original 512.
  A: reweighted: tool_call 26.1%, classify 24.6%, extract 24.6%, format 24.6%. But corpus has only 48 format; to reach 24.6% (126 examples) need duplication/oversampling format 2.6x. Duplication may cause memorization. Alternative: downweight tool_call and use class weights? A as "重采样/损失加权 to target proportions" may duplicate format. Risk. Need mention. If using duplication, format 48×2.6 ≈125. This may memorize format. Better use class weights to avoid duplication? But Q3 A is reweight corpus. We can say A requires oversampling format; watch memorization. D class loss weighting can achieve similar without duplication. But we choose B. 
- B: original + replay. Need general instruction data. If no general data, B not executable. Could use a public general instruction set like Tulu/OpenHermes? But user didn't mention. Don't invent? We can say "你已有的通用指令数据切片；若没有，先不要选 B，选模板重叠测量". But Q5 choose seed variance.
- Match tokens/steps across arms. 
- Evaluate frozen ruler plus general holdout. General holdout must not overlap training. 
- Signal: If B fixes classify and general holdout improves/doesn't drop, root cause遗忘. If A fixes classify, root cause配比. If both fail but template gap large, root cause模板过拟合. 
- Threshold: classify +4 items (8pp) above noise; general holdout drop ≤2σ; tool_call drop ≤2 items.

Need maybe Q4 "template-level未核" with MANIFEST unverified. We can say "unverified is not a neutral state; it's an active risk. Default值挡着". Need compute. Use Wilson? Not needed.

Need maybe Q5 "if only one thing" choose seed variance. But maybe user already running 4 seeds; if only one thing, perhaps compute template overlap because it's cheap and can run in parallel. But they ask "这一夜只能做一件事" likely compute resource. The seed variance run is already about 2h; it's one thing. I'll choose that.

Need maybe Q6 "什么观察会证明「按你判的做」是错的」" We can list global:
- If seed variance band is huge, then our hard gate makes all small improvements invisible; but that doesn't say wrong, just underpowered. Need "按你判的做" includes choices. Observable signals:
  1. Q1: surface-only teacher improves template-disjoint macro > MDE with no class regression. Then Q1 wrong.
  2. Q3: A-only fixes classify; B doesn't. Then Q3 root cause/choice wrong.
  3. Q4: template overlap=0 and seen-unseen gap≤noise, so template concern not active.
  4. Q2: total and macro decisions disagree and product wants total. Then macro headline wrong.
  5. Q5: 4-seed variance <1 item total, <2 per class. Then seed variance not bottleneck; Q5 one thing should be something else.
  6. Q2(c): veto blocks a method that later with more seeds shows no class regression. Then veto threshold too strict.
Need specify "可观测" and "数".

Need maybe include "停手条件" for global: if any of these observed, stop and update.

Need ensure final not too long but comprehensive. Desired oververbosity 5, but this is complex. We can be concise with bullets. Maybe around 3000-4000 Chinese characters? We have token budget. Need not overly huge. But user wants executable. We'll provide structured answer.

Let's draft final.

Potential final:

```
总判：Q1 不成立；Q2 宏平均+种子硬门+子类否决；Q3 选 B；Q4 模板 hash + 模板隔离 gap；Q5 补种子方差；Q6 反证如下。
```

Then per Q.

Let's write carefully.

Q1 text:

- "160 不够加到 300+" 正面回答: 在当前采纳规则下不成立。老师调用买到的是验证和表面改写，不是目标内容。tool_call 零训练作用；其余 canonical 等价必要，所以被采纳目标与 good_of 同一规范类。增加调用只增加同义改写覆盖。若 loss 0.0005，已背下，增加同义改写可能只是老师风格过拟合。
- 要改变目标，必须允许 `score==1 && canonical(teacher)!=canonical(good_of)` 的目标进入。否则老师无法改变内容。
- 可执行形状:
  - 模板隔离三重分裂: train_fit 70%, mine 15%, local_test 15%, frozen eval untouched.
  - 只对 mine 上当前模型 `score==0` 的题调用老师，R=3。
  - 采纳: all R score==1; majority canonical stable; if majority canonical != good_of, weight 0.3-0.5 into train_fit; if == good_of, surface-only weight≤0.1 or discard.
  - 300 calls = 100 error tasks × R=3. 不补打正确题。
  - tool_call 因目标恒 good_of，只留 ≤20 次验 good_of bug，不计蒸馏。
  - n<128 的 extract/format 门要改成 Wilson lower bound 或至少 n=30 看采纳率，否则默认值挡着静默接入。
- 停手: alternative adoption <5% of errors; or local_test经过2 seeds not > noise; or any class regression > noise.
- 风险/冲突: if scorer accept set singleton, canonical!=good_of with score==1 impossible, path dead; if multi, good_of is one representative, conflict is contract drift. Need record target set expansion. Template overlap risk.

Q2:
(a) macro. Report both. Corpus proportions affect training not ruler.
(b) mean±std + hard gate. Define MDE. Use paired seeds. No victory if lower bound ≤0 or mean Δ_macro ≤ max(2σ, 1.5pp) or class veto.
(c) yes noise-aware veto. Threshold: mean regression > max(2σ_class, 4 items) and CI<0.

Q3:
- Choose B. Root cause likely forgetting/narrow overfit, not配比. Evidence.
- Experiment: C0/A/B, same tokens/steps, 4 seeds. Evaluate ruler + general holdout + template dev. Signals. Thresholds.
- 动手/停手/反证.

Q4:
- Template hash function. Compute overlap and gap. Thresholds.

Q5:
- Seed variance. Why. Conditions.反证.

Q6:
- List反证.

Need maybe mention "可见阈值会被优化掉": In Q1, don't use local_test repeatedly as final; use frozen eval. In Q2, freeze decision gate before seeing new results. In Q4, freeze template signature. Good.

Let's include references in bullets:
- "存在 ≠ 有意": teacher gate exists but not active for extract/format.
- "隐患被默认值挡着": n≥128 gate.
- "判据粒度不得粗于事实": per-class veto.
- "优化类任务没有完成只有停止": stop conditions.
- "可见阈值会被优化掉": freeze split and template hash.
- "在变化前后读数相同的证据": seed variance.
- "代理量当锚点": teacher calls count not quality.

Need be careful with "老师调用买到的似乎是" we confirm. Good.

Let's now compose final answer in Chinese. Use markdown.

Need ensure no unsupported numbers. We can use their numbers. For thresholds, we propose not造数. Say "例如 4题/50=8pp" is derived. Fine.

Let's write final.
