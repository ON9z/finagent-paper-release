# DeepSeek 咨询（2026-10-09）：MC-4 老师答案双条件闸在 `tool_call` 上的形状

> ⚠ 触发：本仓明规「我自己定的实现形状/口径边界，动手前先问」。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ 直接给结论 + 可执行形状。我会照着动手，所以请写清「动手条件 / 停手条件 / 什么观察算我错了」。
> 
> 【场景】为一个小本地模型（0.5–1.5B，SFT）造训练语料。任务分 4 类：
> `tool_call`（选工具+填参数）/ `classify` / `extract` / `format`。
> 每题都自带 `criteria`（标准答案），且有一个**确定性函数** `good_of(task)` 把 criteria 归一成
> 「规范答案」（JSON，键排序后比字符串）。
> 
> 【你已经冻结过的形状（第 21 轮 · H4）】老师（一个云端强模型）答卷，**只有同时满足**
>   ① `score_*(task, 老师答) == 1`（判分器通过）
>   ② `canonical(老师答) == canonical(good_of(task))`（**逐字等价**）
> 才采纳 `teacher_answer`；否则写 `null`。**且**：某一类的采纳率 < 0.70 ⇒ **该类整体不接入**（全写 null）。
> 你当时的理由逐字：「缓解是双条件：只过 `score_*` 不够」（怕判分器太松，教出错的标签）。
> 
> 【我实测到的（32 题探针，8 题/类；⛔ 不是推测）】
> ```
>   tool_call 采纳 0/8  (score_ok 8 · eq 5)  ⛔ 整体不接入
>   classify  采纳 6/8  (score_ok 6 · eq 6)
>   extract   采纳 8/8  (score_ok 8 · eq 8)
>   format    采纳 8/8  (score_ok 8 · eq 8)
> ```
> ⭐ 注意 `tool_call`：**判分器 8/8 全过**，但 `eq` 只过 5/8 ⇒ 5/8 = 0.625 < 0.70 ⇒ **整类清零**。
> 
> 【我查到的根因（复现过，⛔ 不是猜）】两个判据的**作用域不一样**：
>   · `score_*` 只要求：工具名对 · **必填**参数都在且值对 · 无「禁止参数」。**多给的参数不管**。
>   · `good_of` 返回的是 criteria 里那几个键的**最小集**；`eq` 比的是**整个 args 字典逐字相等**。
>   ⇒ 老师只要**多给一个可选参数**（哪怕完全合法），就 `score=1 而 eq=0`。
>   逐字实例（我复跑抓到的原始输出）：
> ```
> criteria      = {"tool":"search_iwencai","args":{"query":"高股息 破净","channel":"news"}}
> 老师 raw      = {"tool":"search_iwencai","args":{"query":"高股息 破净"}}                      <- 少了 channel
> good_of       = {"tool":"search_iwencai","args":{"query":"高股息 破净","channel":"news"}}
> 另一题：
> criteria      = {"tool":"query_index_data","args":{"index_code":"000016"}}
> 老师 raw      = {"tool":"query_index_data","args":{"index_code":"000016","days":30}}          <- 多给了 days
> ```
> ⭐ 而且提示词里给模型看的工具清单是**从工具注册表自动生成**的，可选参数**不带必填星号**
>   ⇒ 老师**没有理由知道** `channel` 是必填、`days` 是不该给的。
> 
> 【我实测到的第二件事（同一次探针）】老师**不是确定性的**（`temperature=0`）：
> 同一道题、**同一份 prompt**，连问 4 次 ⇒
>   · 题 A：**3 种不同输出**（差异全在可选参数上：`size` 10 / 20 / 缺省）
>   · 题 B：**4/4 完全一致**
> ⇒ ⚠ 你冻的那道闸是**单次采样**的 ⇒ 它量的可能**不是「这题难不难」，是「这一次抽到什么」**。
> 
> 【我在权衡的四条路 —— 请批判，⛔ 别顺着我说】
> 
> (A) **把 `eq` 的作用域缩到「criteria 里那几个键」**（老师多给的可选参数不参与比较）
>     ⇒ 于是 `eq` 与 `score_*` 对 `tool_call` **变成同一条判据**（双条件退化为单条件）。
>     ⚠ 我看见的反论：那你就白提了「只过 `score_*` 不够」这条 —— 对 `tool_call` 它**结构上无法**不同。
> 
> (B) **保留双条件，但把采样改成 R 次多数票**（R=5，与你早先冻过的多数票口径一致），
>     多数票通过才采纳。⚠ 反论：它**只治噪声，不治 (A) 那条结构矛盾** ——
>     若老师**每次都**多给 `days`，5 次也全 `eq=0`。
> 
> (C) **改题而不是改闸**：让 `good_of` 也把工具声明为可选的那些参数**写进期望值**（用注册表的默认值）。
>     ⚠ 反论：那 `good_of` 就不再是 criteria 的函数，而要读工具注册表 ⇒ 多一个耦合面。
> 
> (D) **`tool_call` 这一类整体不用老师**：训练目标直接就是 `good_of` 的**最小集**（确定性、永远可得），
>     老师只用来**确认能答对**（`score_*`），不进语料。
>     ⚠ 反论：那我到底在「蒸馏」什么？如果目标是确定性函数，直接写规则即可，训小模型的意义在哪？
> 
> 【问题】
> 【Q1】⭐⭐⭐ (A)/(B)/(C)/(D) 选哪个（可组合）？请给**判据**，⛔ 别用「看情况」。
>       并正面回答我卡住的那个点：**`tool_call` 这一类的「训练目标」到底是什么** ——
>       是 `good_of` 的最小集，还是老师的自然输出？若是前者，蒸馏的意义在哪？
> 【Q2】⚠ 「某类采纳率 < 0.70 ⇒ 整类清零」这条门，在 **n=8/类**（探针）上成立吗？
>       请你算：真值 0.75 的一类，在 n=8 上被误杀的概率是多少？⇒ 该不该**只在完整语料（n=128/类）上**应用它？
> 【Q3】⭐ 「老师非确定性」这件事，**该不该写进语料的元数据**（例如记下每题的采样次数与一致率）？
>       还是说它只是噪声、记了反而是负担？
> 【Q4】⭐ 如果只能做**一件事**，你选哪件？为什么？
> 【Q5】⚠ **什么观察会证明「按你判的做」是错的**？请给**可观测信号**，⛔ 别给「出问题就回滚」。
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
> · 本项目的可引用反制（若相关请引用）：
>   「**存在 ≠ 有意**：代码库是沉积层，不是考古现场」·
>   「**隐患被一个默认值挡着：它看起来像不存在**」·
>   「**判据的粒度不得粗于事实的粒度** —— 否则你只能输出候选，不能输出计数」·
>   「**优化类任务没有『完成』，只有『停止』**」·
>   「**可见的阈值会被优化掉**」·
>   「**在变化前后读数相同的证据，判不了这次变化**」。

### 结论（`content`）

## 总判决

选 **D + A + B**。  
**C 默认不选**，除非部署端强制要求“完整 schema 默认值必须由模型显式输出”。

`tool_call` 的**训练目标不是老师的自然输出**，而是：**`good_of(task)` 的规范最小集**。  
老师只做两件事：**验题**、**暴露任务/schema 缺陷**；不要让老师的可选参数偏好进入标签。

---

## Q1 — 选哪条，`tool_call` 到底训什么？

### 结论

- **D：`tool_call` 不用老师答案当标签。**
- **A：老师准入时，`eq` 改成“策略等价”，不是整个 args 逐字相等。**
- **B：采样用 R=5 多数票，但只治噪声，不治 scope 错位。**
- **C：默认拒绝。** 它把 `good_of` 从 criteria 函数变成 criteria + 注册表函数，新增版本耦合面。

### 可执行判据

对 `tool_call`：

```text
target = canonical(good_of(task)).args   # 训练目标
teacher_answer 不写入 corpus
```

老师准入用：

```text
accept_attempt(y, task):
  score_tool(task, y) == 1
  AND y.tool == good.tool
  AND 对每个 k ∈ good.args:
        y.args[k] == good.args[k]          # criteria 里的键必须对
  AND 对每个 k ∈ y.args - good.args:
        k 是工具注册表声明的 optional
        AND k 不在 forbidden 集合里         # 多给的可选参数可忽略
```

注意：**A 不是让 `eq` 和 `score` 必然同一条判据。**  
如果 `good.args` 里有关键在 `score` 里不是必填，那么 A 仍然比 `score` 强。  
真正的反论只在这种情况下成立：`good.args` 全部是 `score` 已检查的必填键。那时双条件退化成单条件，不是问题，是判据终于对齐了。

### `tool_call` 的训练目标是什么？

**是 `good_of` 的规范最小集。**

如果 `good_of` 里某个键：
- 不是注册表 required；
- 任务输入也没明确决定它的值；

那这个键就不该作为训练目标。否则你是在教小模型猜隐藏可选参数。  
这种题应写 `null` 或回改 schema/criteria，而不是靠老师自然输出救。

### 蒸馏的意义在哪？

在这个设定里，`tool_call` 实际上是**程序化监督 / 规则蒸馏**，不是“抄老师答案”。  
小模型仍必须训练，因为它要学的是：

> 从自然语言任务 + 工具 schema → 规范 tool call 的映射函数。

规则能造标签，但不能替代小模型执行。老师的作用是：
- 确认题从 prompt 可解；
- 发现 schema/criteria 与 prompt 不一致；
- 生成/筛选更自然的输入分布。

不是决定标签。

---

## Q2 — n=8 上 `<0.70` 整类清零成立吗？

不成立。

真值采纳率 `p = 0.75`，n=8，阈值 `<0.70`，则只要 `k/8 < 0.70`，即 `k ≤ 5`，整类被杀。

误杀概率：

```text
P(k ≤ 5)
= 1 - [P(k=6) + P(k=7) + P(k=8)]
= 1 - [0.3114624 + 0.2669678 + 0.1001129]
= 0.3214569
≈ 32.1%
```

也就是说：**一个真实 0.75 采纳率的类，在 n=8 上有 32% 概率被整类清零。**

所以：

- **n=8 探针不能触发整类清零。**
- 探针只用于诊断机制问题，例如你抓到的 `score` 与 `eq` scope 不一致。
- **整类 `<0.70` 门只应在完整语料 n=128/类 上应用。**
- 但即使 n=128，真值 0.75 时，`P(k ≤ 89) ≈ 9.2%`。仍非零误杀。
- 若要把误杀降到约 5%，需要 n 约 204，或预先调低阈值。不能看到结果后改。

---

## Q3 — 老师非确定性要不要写进元数据？

要写，但写进 **manifest / 元数据**，不要写进 SFT 输入或目标。

最小字段建议：

```json
{
  "task_id": "...",
  "class": "tool_call",
  "teacher_model": "...",
  "prompt_hash": "...",
  "temperature": 0,
  "R": 5,
  "score_pass_count": 5,
  "equiv_pass_count": 3,
  "modal_canonical_hash": "...",
  "modal_count": 3,
  "distinct_canonical_count": 2,
  "agreement_rate": 0.6,
  "failure_reasons": {
    "extra_optional": 2,
    "missing_criteria_key": 0,
    "forbidden_arg": 0
  },
  "accepted": true,
  "target_source": "good_of"
}
```

理由：  
单次采样闸会把“这次抽到什么”误判成“这类题难不难”。没有元数据，你无法审计误杀，也无法区分：

- 真不会；
- 抽到非法可选参数；
- 少给 criteria 键；
- 多给合法可选键。

它不是噪声，是判据置信度。

---

## Q4 — 如果只能做一件事

**把 `tool_call` 从“老师答案蒸馏”改成“规则目标 + 老师验题”。**

具体就是：

```text
tool_call 训练目标 = good_of(task) 的规范最小集
老师只负责 score=1 + relaxed equiv 准入
老师 raw 不进入 corpus
```

这一件直接解决当前 0/8 的结构性清零。  
B 和元数据是辅助；C 默认不做。

---

## Q5 — 什么观察会证明按我判的做是错的？

给可观测信号：

1. **完整 n=128 上，`tool_call` 用 relaxed equiv 后采纳率仍 <0.70，且失败原因主要是 `missing_criteria_key`，这些键既不是 registry required，也没有 prompt 明确证据。**  
   ⇒ 那说明 `good_of` 目标包含不可学隐藏键；D+A 单独不够，必须先改 schema/criteria 或删题。

2. **生产端 exact canonical 判分中，出现大量 `missing_optional_default` 失败，而你的目标是最小集。**  
   ⇒ 说明部署端要求 C：必须显式输出默认可选参数。此时 C 不是可选项，而是契约。

3. **对 teacher-as-target 的类，比较“只收 R/R 共识”和“收 3/5 多数票”两版语料。若多数票版在 held-out exact match 上更低，或相同但标签噪声更高。**  
   ⇒ 那 B 的多数票口径错了，应只收全票。

4. **`tool_call` 上 R=5 的多次采样差异全部只是额外合法可选参数，relaxed equiv 每次相同。**  
   ⇒ 那 B 对 `tool_call` 是多余成本，只需单次 score + relaxed equiv。

5. **元数据里的 `agreement_rate` 与后续学生模型 held-out 正确率按四分位分组后无显著差异。**  
   ⇒ 那 Q3 的一致性元数据作为质量信号没用；保留最小审计字段即可，不要用它筛数据。

6. **n=128 类别采纳率在不同 seed / R=5 重采样下在 0.70 附近来回翻转超过约 0.03。**  
   ⇒ 那这个门仍在量采样噪声，不在量类别质量；需要提高 R 或增加 n，不能直接硬清零。

### 推理链（`reasoning_content`）

我们需要回答用户中文。需要直接结论+可执行形状，批判不要顺着。需要 Q1-Q5。要选 (A)-(D) 可组合，给判据，正面回答 tool_call 训练目标是什么，蒸馏意义。Q2 算真值0.75 n=8 误杀概率（采纳率<0.70 整类清零）。注意阈值 <0.70。n=8, 整数 k 采纳。误杀 if k/8 <0.70 => k <5.6 => k<=5。真值 p=0.75, 假设每次独立 Bernoulli? 计算 P(k<=5)=sum_{k=0}^5 C(8,k) .75^k .25^(8-k). Let's compute. p=.75 q=.25 n=8. P(k=8)=.75^8 = 0.100112915? .75^2=.5625, ^4=.31640625, ^8=.100112915. k=7: C8=8 * .75^7 * .25. .75^7=.1334838867? .75^6=.1779785, *.75=.1334839. *8*.25=2*.1334839=0.26696777. k=6: C(8,6)=28 * .75^6(.1779785)*.25^2(.0625) =28*.01112366=0.3114624? compute .1779785*.0625=.01112366; *28=.3114624. Sum k>=6 = .1001129+.2669678+.3114624=.6785431. So P(k<=5)=0.3214569.约32.1%。如果 threshold <=? 条件 <0.70, k/8=5/8=0.625 kill; 6/8=0.75 not kill. Yes 32.15%. If true采纳率 actually 0.70? kill k<=5; success p=0.7 P(k>=6)=? C8,6 .7^6 .3^2=28*.117649*.09=0.2965; k7=8*.0823543*.3=.19765; k8=.05765; sum=.5518, P kill=.4482. But asked 0.75. Need mention n=8 huge. Should apply only on full n=128/类? Need maybe calculate for n=128 p=.75 kill if <.70 => k <89.6 => k<=89. P(k<=89). Need maybe feasible via normal approx with continuity: mean 96, sd sqrt(128*.75*.25)=sqrt24=4.899. z=(89.5-96)/4.899=-1.327. P≈0.092. Exact maybe 8.6-9.3%. So n=128 reduces false kill ~9%, still nontrivial. But if threshold just arbitrary <0.70 and true p=0.75, 9% type I. Need decide. User asks "该不该只在完整语料（n=128/类）上应用它？" We can answer: 探针 n=8 不用应用清零门；探针只做诊断/根因，不做整类拦截。完整语料也最好不是硬清零 if p 接近 .75? Need with constraints no silent degrade. Could apply at n=128 but need pre-registered CI? The original gate: class adoption rate <0.70 => null. If using full n=128, false kill p=0.75 ~9%; maybe acceptable? But "可见阈值会被优化掉" if threshold on data used for training? If at corpus construction, not model optimization. Need maybe use Wilson/CP lower bound? Let's think.

Q1 central. Need decide among A/B/C/D. Need determine tool_call training target. Let's parse.

Scenario: small local model SFT corpus. Tasks 4 categories: tool_call (choose tool+fill params)/classify/extract/format. Each item has criteria canonical answer. Teacher cloud strong. They froze H4: accept only if score=1 and canonical(teacher)==canonical(good). Class adoption rate <0.70 => entire class null. Measured: tool_call 0/8 due eq only 5/8, score 8/8. Root cause scope mismatch: score only checks required params and no forbidden; extra optional not penalized. good_of returns minimal set criteria. eq compares entire args. Teacher non-deterministic temp 0; same prompt 4 times differences optional. They consider A reduce eq scope to criteria keys; B majority vote R=5; C make good_of include optional defaults from registry; D tool_call no teacher, train target good_of minimal; teacher only confirm score.

Need answer Q1: choose? Need critical, not顺着. We need decide likely combination. Let's reason deeply.

We need build SFT corpus. For each task, target should be canonical "规范答案" according to criteria? For tool_call, what should model learn? It should choose tool and fill parameters. The criteria has expected tool and args including required? But prompt tool registry doesn't mark optional? Actually if registry auto generated, optional params not marked required? Wait user says "可选参数不带必填星号 ⇒ 老师没有理由知道 channel 是必填、days 是不该给". Let's parse: criteria = {"tool":"search_iwencai","args":{"query":"高股息 破净","channel":"news"}}. Teacher raw omitted channel. This is not extra optional; it omitted channel. They say score_* only requires tool name and required params; no forbidden params. Maybe channel is required? But prompt registry optional not marked? They say optional parameters don't have required star, so teacher has no reason to know channel is required, days shouldn't be given. Wait first example teacher omitted channel, score=1? If score only requires required parameters, and channel not required? But criteria includes channel. Maybe channel in criteria but not required? Hmm. Let's reread: root cause: score only requires: 工具名对 · 必填参数都在且值对 · 无「禁止参数」。多给的参数不管。 good_of returns criteria 里那几个键的最小集; eq compares entire args dict. Example criteria includes channel:"news"; teacher raw omits channel. That is missing parameter, not extra. But score_ok 8/8, eq 5/8. If channel is optional? Maybe criteria includes optional expected? "可选参数不带必填星号" meaning tool registry lists channel as optional? Wait "老师没有理由知道 channel 是必填、days 是不该给" If channel is in criteria, maybe it is optional in tool registry? They say "channel 是必填" but prompt optional参数不带必填星号? Contradiction. Let's parse original: "而且提示词里给模型看的工具清单是从工具注册表自动生成的，可选参数不带必填星号 ⇒ 老师没有理由知道 channel 是必填、days 是不该给。" Maybe means registry marks required params with star, optional without. Teacher doesn't know which optional params criteria expects or forbids. In first example, criteria includes channel:"news"; teacher omitted it. If channel is required in registry, it should have star, teacher would know. They say optional参数不带必填星号, so channel maybe optional? But then score doesn't require it. Yet criteria includes it as expected? Hmm. They say "老师没有理由知道 `channel` 是必填、`days` 是不该给" implies channel is必填 in criteria maybe but not in prompt? Or "channel" maybe is required by criteria but optional by registry? The first example: score_ok 8/8 despite missing channel. So score didn't require channel. Thus channel is not required by score. But criteria includes channel. So criteria can include optional param with specific value. The teacher cannot know it should include channel=news. That is exactly A: eq scope to criteria keys. If teacher omitted channel, reduced eq to criteria keys still fails because missing key. Wait A "把 eq 的作用域缩到「criteria 里那几个键」（老师多给的可选参数不参与比较）" — if criteria keys include channel, then teacher missing channel still eq=0. So in first example A doesn't fix omission. But the measured eq 5/8; root cause maybe both extra and missing? They gave two examples: first missing channel (criteria has channel, raw lacks); second extra days (criteria lacks days). For extra days, A fixes. For missing channel, A doesn't. But they say "老师只要多给一个可选参数 ... 就 score=1 eq=0." Then example with missing channel doesn't fit. Wait maybe first example: criteria includes channel, teacher raw omits channel; score=1 because channel optional. good_of includes channel. eq fails due missing. A doesn't fix. Hmm.

Need understand their H4: accept if teacher answer canonical equals good_of. good_of returns criteria minimal. For tool_call, if criteria includes optional channel, then target includes channel. But prompt doesn't tell teacher to include optional channel? Maybe task prompt/criteria? Actually each题自带 criteria (standard answer), but maybe teacher doesn't see criteria. It sees task input and tool registry. If criteria includes channel:"news", it's because input implies channel? Maybe teacher should infer. But if not, eq fails.

They propose A to shrink eq to criteria keys: "老师多给的可选参数不参与比较". If teacher omits a criteria key, still fail. So A only solves extra params, not omissions. But their example of missing channel would remain 0. Unless they mean criteria keys are required? Wait "老师 raw = {"tool":"search_iwencai","args":{"query":"高股息 破净"}} <- 少了 channel" and "good_of = ... channel:news". They might have included to show eq strict entire dict; but A wouldn't accept missing channel. They might not have realized? Need call out. The root cause is not just scope mismatch; there are two mismatches:
- score checks required-only, ignores extra and maybe optional omission.
- eq checks exact args including optional expected keys, penalizes extra and missing optional.
A "eq only criteria keys" still requires all criteria keys; if teacher omitted channel, fail. So A does not restore tool_call if omissions are due optional criteria not inferable. But measured eq 5/8: maybe 5 have exact criteria, 3 differ. Among 3, at least one missing channel, one extra days. So A might fix extra but not missing; adoption maybe 6/8? Need not.

Need decide. We need answer robustly: The training target for tool_call should not be teacher's natural output. It should be a deterministic canonical action under a specified policy: tool name + args that satisfy criteria. If criteria allows multiple equivalent outputs (extra optional params, omitted optional defaults), then "canonical(good)" must define equivalence. You cannot use teacher output as target unless it conforms to canonical equivalence. The purpose of distillation is not to learn labels from teacher for deterministic tasks; it's to learn mapping from prompt to canonical action, and teacher can be used to generate candidate rationales? For SFT on tool_call, if the target is deterministic function of criteria, then teacher is unnecessary for labels; but teacher may be useful to:
- validate that task is solvable from prompt alone (score=1) and that model can produce valid action.
- generate natural language rationales? But if training target is only action JSON, rules suffice for labels; distillation意义 is in prompt-response behavior: small model learns to map varied natural language inputs to canonical schema, not learn hidden criteria. If you generate training data from templates, rules generate labels; teacher can generate diverse prompts? Wait scenario: "造训练语料" tasks have criteria. The input tasks likely from some generation; criteria standard. Need SFT to make small model follow instructions. For tool_call, target should be canonical minimal set from good_of, not teacher answer. Teacher's extra optional args are not "wrong" under score but are wrong under exact canonical. If you train on teacher extras, you teach a non-canonical policy; evaluation? If evaluation uses score only, extra ok; if uses exact canonical, fail. Need align train target with eval/eval? They want "规范答案". If production downstream tolerates extra optional, maybe canonical should allow it. But if canonical is exact, extra fails.

Need choose among A/B/C/D. Let's evaluate.

Option A: Reduce eq scope to criteria keys. This is correct only if semantics: extra optional args are equivalent/ignored. But it makes eq == score for tool_call? Not necessarily: score checks required only and no forbidden; reduced eq checks criteria keys values exactly (including optional expected). If criteria keys include optional expected, reduced eq is stricter than score because it checks those. However if good_of criteria keys are exactly required? In examples, channel maybe optional expected; then reduced eq checks it. So not same as score. But user says "于是 eq 与 score_* 对 tool_call 变成同一条判据" maybe if criteria only required keys. But example contradicts. Need mention. A also doesn't handle missing criteria keys. So A alone not enough. But A can be part: define acceptance/canonical as "teacher must match good_of on keys in good_of, extras allowed if registry-valid and not forbidden". But if training target is good_of minimal, extras in teacher should be stripped before training? If we accept teacher extra by reducing eq, then what target do we train on? Teacher output with extra? That would still differ from canonical; if training on teacher extra, model learns extras. Need if acceptance but target set to good_of, then teacher answer not used except confirm. That's D-ish. Or if target is teacher answer, must canonicalize teacher answer by stripping extras to good_of? Then you're not using teacher's extra. Hmm.

Option B: R majority. Need treat non-determinism. But if teacher systematically omits/includes optional, majority doesn't fix. Should still do multi-sample? For data quality, yes, for all classes? Non-determinism at temp 0 means single sample gate is noisy. But majority vote doesn't define target for tool_call. We can use R=5 and require consensus (all or majority) on canonical answer. But if teacher has valid multiple outputs, majority may pick one. However for SFT, if multiple valid outputs, any is okay if evaluation allows. If canonical exact, need canonicalize. For tool_call, use R to estimate per-item stability and perhaps accept if majority canonical matches good_of? Wait H4 acceptance requires equality to good_of. If teacher sometimes missing channel, majority may still fail. B only treats noise. So B as auxiliary quality metric, not primary fix. Also R=5 increases cost. Need include in metadata maybe.

Option C: good_of includes optional defaults from registry. This makes canonical answer include all optional params with default values. Then teacher? If prompt doesn't tell defaults, teacher won't include them, eq fails. Unless you also change prompt to show defaults and require include? But then training target huge and brittle. Or if good_of expands criteria with defaults, teacher extra days maybe? Let's think: C says let good_of also write tool-declared optional params into expected (using registry defaults). That means expected answer includes all optional params? Then teacher must output entire args including defaults. But prompt currently doesn't show defaults? Could show defaults. But if optional params many, target noisy. Also criteria channel=news vs default? If default not news, conflict. And if teacher omits defaults, eq fails. It couples good_of to registry and version. Bad. But maybe C can be used differently: For extra optional params, canonicalize by filling missing optionals with defaults before comparison. Then teacher missing channel would be filled with registry default; if default=news, eq passes; if teacher gives days=30, if default=30? It would canonicalize? Hmm. But if criteria expects channel=news and registry default=news, then teacher can omit and canonical equals good_of if good_of also fills default. This aligns. But if criteria intentionally overrides optional, then teacher must output it. This could work if every criteria value is either required or default. But it requires registry default values and prompt maybe not. However question's C "让 good_of 也把工具声明为可选的那些参数写进期望值（用注册表的默认值）" means expected includes all optional defaults. That makes expected deterministic from criteria+registry. But teacher raw omits optional, so eq fails unless teacher also trained to output all optionals. Need prompt include defaults. Could be too much. Also "隐患被默认值挡着" quote relevant: defaults hide differences. I'd reject C as primary, maybe use if tool registry has defaults and you decide full-schema canonical. But for SFT, training small model to output every optional default is fragile; if optional not needed, why? It couples.

Option D: tool_call class no teacher; training target directly good_of minimal set; teacher only confirms score. This seems most robust for labels. Then what is distillation? For tool_call, no distillation from teacher answer; you are rule-distilling (programmatic supervision). But small model training is still needed to map natural language to tool calls. The "teacher" can be used for task generation/validation, not labels. But if tasks inputs are generated by rules/templates, maybe rules can produce labels; small model learns to solve. Distillation from strong model might be useful for tasks where criteria are hard to map (classify/extract/format) or for diversity. For tool_call, because canonical is deterministic and teacher optional args create false negatives/positives, use good_of as target. If teacher score passes, that confirms prompt+task is answerable; if not, task may be impossible or teacher weak. But if only score passes and target good_of, train target may include channel that teacher omitted. The small model must learn to output channel from task; if teacher couldn't infer, maybe task lacks info? Wait if criteria includes channel=news and teacher omitted, score passes because channel optional. If training target includes channel, but prompt doesn't require/inform? Then target may be unlearnable/unfair. Need decide canonical policy: If channel is not required by score and not inferable, should it be in target? If criteria says yes, then task should include enough info or prompt tool registry should indicate expected optional. If not, using good_of as target teaches model to guess. So D requires criteria canonical be consistent with prompt. If not, fix tasks/criteria (C-ish) or drop items where teacher cannot infer but good_of expects. This is important. D doesn't mean blindly train good_of; it means training target is the canonical action under a declared policy. If good_of's minimal set includes arbitrary optional params not inferable, the task is under-specified; drop or amend. Teacher score=1 only ensures required; not enough to ensure canonical. Hmm.

Maybe the correct answer is combination: D + B + fix task/canonical. Specifically:
- For tool_call, do not use teacher natural answer as target. Use good_of canonical as target.
- Use teacher as admission/verification: require score=1 (valid tool call) and maybe multi-sample? But if target is good_of, do we require teacher eq? No, because eq mismatch due optional. But we need ensure task is solvable and canonical target is reachable. Teacher score=1 says at least one valid call. But if teacher misses optional criteria key that target includes, small model may fail unless task specifies. Need require teacher can produce canonical? If not, either task under-specified or canonical over-specified. So a gate: teacher must, under a relaxed equivalence that matches policy, produce an answer equivalent to good_of; if not, item null. But that's A if relaxed equivalence allows extra optional. If teacher omits a criteria key, relaxed eq still fails => item null or fix criteria. This avoids training on under-specified items. So combine A (policy-level equivalence, not score) + D (target is good_of, teacher only gate) + B (R majority for gate). C maybe only if you decide optional defaults are part of canonical and update prompt; otherwise no.

Need answer Q1 "选哪个（可组合）？请给判据". We can say:
Primary: D + A? Wait A says shrink eq to criteria keys; D says tool_call no teacher target. If using D, A is acceptance equivalence? You still need gate for whether to include item. If teacher must produce canonical under equivalence, define equivalence:
`canonical_equiv(y, good) = (y.tool == good.tool) AND ∀k∈good.args: y.args[k] == good.args[k] AND y.args \ good.args are registry-valid optional and not forbidden`
This is A. Then teacher gate uses this, not exact eq. But target remains good.args. That combination D+A+B. C not unless you need defaults. B maybe R=5 majority for teacher gate because non-determinism; but if D target not teacher, non-determinism affects gate only. Use R=5 to reduce false null; require e.g. at least 3/5? But if teacher systematically omits optional, no. For tool_call, if relaxed equivalence allows extra but not missing, R helps with noisy extra. For classes where target is teacher answer (classify/extract/format), use B plus exact eq? For those, if teacher non-deterministic and you train on teacher answer, majority vote to choose target. But if exact eq to good, any sample must equal good. If not, item null. For extract/format maybe exact. For classify maybe exact. For tool_call, target good. So Q1 answer: choose (D + A) as主, (B) as采样审计/去噪, reject C as default. But need be careful: A "reduce eq scope" could be part of gate, but H4 double condition? The double condition for tool_call becomes:
① score=1 (valid)
② canonical_relaxed(teacher) == canonical(good) where canonical_relaxed ignores extra registry-valid optional args. Then target = good_of minimal. This is not single condition; score still catches invalid required/forbidden; eq catches criteria keys. Extra optional ignored. If criteria keys are required? Then eq stricter. Good.
But user's A says eq scope to criteria keys, teacher extra not compare. That indeed with D target good. So combine A+D. B maybe all classes, but not primary.

Need also answer "tool_call 训练目标到底是什么 — good_of 最小集，还是老师自然输出？若是前者，蒸馏意义在哪？"
Answer: For tool_call, 训练目标 = 由部署时判据定义的规范动作，即 `good_of(task)` 的最小集（或你重新定义的 canonical 政策，例如“criteria键必须出现，注册表合法额外键可不出现/可出现但训练不教”）。不是老师自然输出。老师自然输出只用于准入验证/生成候选/发现任务缺陷，不作为标签。蒸馏意义：
- 不是“把老师答案抄进语料”本身；蒸馏是在缺少足够高质量自然语言监督时，用强模型把“从自然指令到规范动作”的映射显现出来。但对 tool_call，映射可由规则生成标签；蒸馏只保留在“输入分布/失败模式/鲁棒性”——如果输入 prompt 是自然语言、多样表达，teacher 可生成/筛选难题，但标签仍由 good_of 决定。
- 小模型训练意义在推理时泛化：它要学的是从任意用户 utterance + 工具 schema 到规范调用的函数，而不是记住 criteria。规则可以造标签，但不能替代小模型执行；SFT 是把这个函数装进模型。
- 如果输入和 criteria 一一对应且规则可解，teacher 不提供额外标签信息；此时 tool_call 就是程序化蒸馏（programmatic supervision），不是老师蒸馏。接受这个定义。

Q2: Compute. Need maybe exact P for p=0.75 n=8 false kill. We computed 0.3214569. Need show formula. Also maybe if true p=0.70, false kill? They ask true 0.75. Show. Then "该不该只在完整语料（n=128/类）上应用它?" We can answer: 探针 n=8 绝对不能应用整类清零门；n=8 只能用于发现机制问题（如 tool_call 的 score/eq scope mismatch），不能估计采纳率到 0.70。完整 n=128 上可以应用，但要预注册，且阈值 0.70 对真值 0.75 仍有约 9% 误杀。如果类别价值高，硬清零代价大。建议：
- 门只在完整语料上应用，且记录置信区间/Wilson lower bound? If threshold using point estimate <0.70, false kill ~9%. If use lower confidence bound? More kills. Need maybe choose threshold based on risk. Since constraint no silent降级, if below threshold write null and log reason. Maybe use two-stage: at n=8 only诊断，不写 null；at n=128 use point estimate <0.70 => null; if 0.70-0.75, don't silently accept? Need no silent. Could set a gray zone requiring manual? But "不接受靠人自觉". Better: predefine exact rule. For n=128, use Bayesian/Beta? Hmm.

They ask "该不该只在完整语料（n=128/类）上应用它？" Direct answer: 应该。探针 n=8 上不应用清零门；探针只做根因诊断和修改方案。完整语料 n=128 上应用，但要知道 0.75 真值仍有 ~9% 误杀；若要降低误杀，可把门改为 Wilson 95% 下限? That would increase false kill. Or require p<0.70 at n=128. Maybe acceptable. Or if want false kill <5%, need threshold lower or n bigger. Let's compute n needed for p=.75, P(point<0.70)<0.05. Need n? Approx condition mean np, threshold 0.70n. Want z = (0.70n -0.5? -0.75n)/sqrt(.1875n) < -1.645. Difference .05n. z = .05n / sqrt(.1875n)= .05 sqrt(n)/sqrt(.1875)=0.11547 sqrt(n). For z>1.645 => sqrt(n)>14.245 => n>203. So n~204. For <0.10 z>1.28 => n>123. So n=128 gives ~9%. Good. Could mention.

But maybe exact P n=128? Let's calculate maybe to support. We can approximate. Let's attempt exact or normal with continuity. p=.75 n=128, kill k<=89 because <0.70 => k <89.6. P(k<=89). Mean 96, sd sqrt(24)=4.89898. Continuity z=(89.5-96)/4.89898=-1.3269. P=0.0923. If k<=89. Since threshold <0.70, 89/128=0.6953 kill; 90/128=0.703125 not. So P(k<=89). Normal .092. Exact maybe 0.091? Fine. Mention approx 9%.

Q3: Teacher non-determinism metadata. Should record? Yes. Need actionable shape: per item per class? Record:
- task_id, class, sampling_R, seed (if available), temperature=0, model_version, prompt_hash, attempts outputs hash, canonical outputs, score vector, eq vector, majority_canonical, agreement_rate = max_vote/R or count of modal canonical, distinct_canonical_count, accepted_attempt_count, rejection_reasons.
- For accepted teacher answers, store `teacher_source`: modal count/R, maybe `teacher_consensus` enum (R/R, >=R/2+1, no consensus).
- For tool_call if target is good_of, still record teacher validation stats: `teacher_valid_rate`, `teacher_equivalent_rate`, `teacher_optional_arg_diffs` counts? But don't let metadata bloat training data? It's okay in corpus manifest, not in SFT prompt/target. It is not noise; it's the measurement of gate reliability. But don't condition training loss on it unless you want. Do not include in model input/target. Record because non-determinism means single sample gate is stochastic; without metadata you can't audit false kills. If metadata not used, it becomes dead weight; but for data pipeline, it's required.

Need address "记了反而是负担" - record only compact deterministic fields, not every raw sample. Raw outputs stored separately maybe content-addressable; manifest stores counts. Since constraints no silent degrade, metadata is audit trail. If storage painful, at least store `R`, `modal_count`, `distinct_count`, `score_pass_count`, `equiv_pass_count`. This is enough to recompute acceptance under rules. But if you only store final accepted, you can't debug later. So yes.

Q5: What observations would prove my judgment wrong? Need observable signals. We need provide specific signals. For chosen plan (D+A+B, gate at n=128, metadata). Need list conditions that would falsify. They ask "什么观察会证明「按你判的做」是错的」？给可观测信号，别给「出问题就回滚」". Need be concrete:
- If after training on good_of minimal set for tool_call, held-out eval using exact canonical (same as good_of) shows extra optional args from model? Wait if target minimal, model may still emit extras. If eval exact, extras fail. If we chose target minimal but production evaluator accepts extras (score), then no issue. But if exact canonical is used, model should learn minimal. If it emits extras, maybe target not enough? But SFT on minimal should reduce. Hmm.
- If item-level analysis shows teacher omissions of criteria keys are common and task prompt lacks information to infer them; then D target good_of is teaching guesses, so plan D+A fails. Observable: for items where teacher score=1 but relaxed eq=0 due missing criteria keys, human/automated ablation shows removing the missing key from target doesn't change score and no prompt evidence mentions it. Then those items are under-specified; must drop/fix, not just target good_of.
- If teacher's extra optional args are actually required by downstream evaluator (e.g., exact canonical) and our A ignoring extras leads to training/accepted data that fails exact eval. Observable: evaluate accepted teacher/good target under exact canonical? Actually target is good minimal, so if exact eval requires optional defaults, target fails. If production eval exact canonical includes defaults, then good minimal is wrong. Signal: a sample of production evaluator returns fail on accepted corpus due missing optional defaults that registry declares default but exact compare expects. Then C needed.
- If R=5 majority has low agreement but the modal answer equals good; accepting with simple majority creates noisy target for classes where target=teacher. Observable: per-item agreement rate distribution; if accepted items have agreement <0.8, SFT loss/eval? Maybe if held-out performance degrades vs only R/R items. Need concrete threshold? Could say if class with teacher-as-target has accepted items where modal_count/R < 0.8 and training on them increases student's exact-match variance / lowers held-out exact match by >? But that's vague. Need "可观测信号". We can give: compare two corpora: (i) accept only R/R consensus, (ii) accept majority ≥3/5. If (ii) student exact-match on held-out canonical is not better and label noise estimated by repeated teacher samples is higher, then majority acceptance was wrong. But that's an experiment.
- If n=128 gate false kill: observe with seeded simulation? Actually after full corpus, class adoption rate near threshold 0.70-0.75. If you re-run teacher sampling R? The true rate can be estimated. If tool_call adoption under relaxed eq is, say, 0.72 but after training with class included student performance is high, then clearing entire class would have been overkill. But our plan says apply at n=128; if class cleared at 0.69 but teacher valid rate 0.90 and only optional diffs, then gate is killing valuable class. Observable: breakdown of failures: >50% of rejected items fail only due extra optional args (not missing/forbidden), and score=1. Then eq gate at full corpus is mis-scoped. We already know. If after A, rejection only due missing criteria keys, and those keys not inferable, then items under-specified.
- If recording metadata R/agreement shows no correlation between agreement and downstream student accuracy / label correctness, then metadata is burden; drop. Observable: for accepted teacher-as-target classes, items stratified by agreement quartiles show no statistically significant difference in held-out correctness (e.g., top vs bottom quartile CI overlap, n sufficient). Then Q3 "record metadata" as training filter is not useful; keep only audit? But question asks if record at all. If no correlation, maybe still audit but not training feature.
- If teacher non-determinism differences are only allowed optional args and do not affect score/exact canonical after A, then multi-sample B has no effect. Observable: R=5 modal acceptance rate equals single-sample acceptance rate within binomial noise, and all disagreements are extra optional. Then B is unnecessary cost for tool_call. For other classes, if single vs R majority yield same accepted set, B not needed.
- If good_of target from rules produces student that performs worse on natural language tool calls than teacher natural outputs (because teacher outputs include useful optional params that improve downstream task success), then D is wrong. Observable: held-out task success (not exact canonical) of student trained on good minimal vs teacher accepted extras; if extras improve success and are allowed by downstream, target should include them or evaluator should accept extras. But if criteria exact, this may not apply. Need phrase.

Need answer Q1 with a "可执行形状": e.g. pipeline:
1. Pre-register policy for tool_call:
   - canonical policy `C_good(task)` = `good_of(task)` as minimal args.
   - equivalence for teacher gate `equiv_tc(y, task)`:
      tool equal; for every key in good.args, y.args has same value; for keys in y.args not in good.args, they must be declared optional by tool registry and not in forbidden set. If extra is forbidden -> fail. If missing key -> fail.
   - target = good.args (not teacher raw). Teacher raw never written to target for tool_call.
2. Sampling:
   - R=5 at temp 0, same prompt. For gate, use modal canonical among attempts? But if equivalence is not canonical? Need compute per attempt score and equiv. Accept item for tool_call if at least m attempts (e.g., 3? or all?) satisfy score+equiv? Since target is good, teacher only confirms solvability. To avoid non-determinism, require majority of attempts valid and equivalent to good under relaxed eq. If not, item null. But if target is good, why require teacher equivalent? It ensures task solvable. For tool_call, if teacher score=1 but eq fails due extra, relaxed eq passes. If teacher missing channel, relaxed eq fails; item null unless you decide channel not part of target (then good_of wrong). So yes.
   - For classes where target=teacher (classify/extract/format), accept if majority canonical equals good and score passes for that majority. Write that canonical as target. If no majority, null.
3. Class gate:
   - Do not apply <0.70 on n=8. Apply on full n=128 per class. If class adoption <0.70, all null. Log counts by failure reason.
4. Metadata:
   - manifest per item: R, score_pass_count, equiv_pass_count, modal_count, distinct_canonical, agreement_rate, accepted_attempt_count, failure_reason histogram, model_version, prompt_hash.
5. Q4 one thing: If only one, choose D? Or maybe choose "改 tool_call 的训练目标为 good_of，并把 eq 改成策略等价（A+D）；其余先不动"? They ask if only one thing. Need choose one. Which is most important? The immediate blocker is tool_call 0/8 due scope mismatch and gate on n=8? The most leveraged: separate "训练目标" from "老师准入" for tool_call: target=good_of, teacher only gate. If only one, do D. But D alone without A? If D: tool_call class整体不用老师；训练目标 good_of. Then no need eq gate for tool_call. But class won't be cleared? They said class adoption <0.70 => null. D would bypass teacher answer but still maybe use teacher confirm score. If only one, perhaps "把 tool_call 从老师蒸馏改成规则蒸馏：target=good_of，teacher只做 score 准入，不参与 eq/采纳率清零". That's D. This immediately unblocks 8/8 score and avoids optional noise. But need ensure tasks solvable. If only one, yes D. However if tasks under-specified (teacher missing channel), training target may be unlearnable. But D plus inspect missing? Hmm. We can say if只能做一件事：D。理由：它直接消除 tool_call 的结构矛盾（老师自然输出 vs 规范答案）。A 是 D 的等价判据补充；B/C 不是主因。 But Q1 asks choose combination. So Q4 choose D as single.

Need maybe challenge user's premises. They said "老师没有理由知道 channel 是必填、days 是不该给". If prompt doesn't tell, then expecting exact canonical is unfair. This suggests problem is task/criteria/prompt alignment, not just gate. For tool_call, if criteria includes optional args not inferable from prompt/tool schema, then no model can learn to output them. So either:
- Make canonical policy ignore optional args not required (A), and target minimal of required/criteria? But if criteria includes channel=news, it's not required by score, so ignore? Then good_of should not include it. If channel is semantically required for task, mark it required in tool registry/prompt and score. If not, remove from criteria. This is task fix (C? Actually not C defaults, but fix schema/required marks). The quote "隐患被一个默认值挡着" maybe: optional params hidden by defaults. Need call out.
Thus Q1 answer maybe: Don't choose C default expansion. Choose D + A, but only after you define the canonical policy at the task-schema level: criteria keys are either required (must be in prompt/score) or optional with equivalence ignoring them. If a criteria key is neither inferable nor required, the item is invalid; drop. Teacher non-determinism (B) is a sampling quality control, not a fix. This is robust.

Need maybe discuss "双条件退化为单条件" concern. For tool_call under A, if `good.args` contains only required keys and `score` checks exactly those, then eq and score same. But that's not a loss if tool_call semantics has no hidden canonical constraints. The original "只过 score 不够" was a general guard; for tool_call, after aligning scope, there is no extra hidden dimension. If there is a hidden dimension (forbidden params/optional expected), score should encode it or canonical equivalence should. Don't keep a redundant condition just for symmetry. Quote "判据的粒度不得粗于事实的粒度" maybe: score too coarse; eq too fine. Need align.

Let's compute Q2 exact. Need maybe formula:
P(k≤5) = Σ_{k=0}^5 C(8,k)(0.75)^k(0.25)^{8-k}
= 1 - [C(8,6)(.75)^6(.25)^2 + C(8,7)(.75)^7(.25) + C(8,8)(.75)^8]
= 1 - (0.3114624+0.2669678+0.1001129) = 0.3214569.
So 32.1%. If class truly 0.75, one third chance killed at n=8. Thus n=8 gate useless. At n=128, P(k≤89) ≈ 9.2%. If use threshold <0.70. Should only apply at n=128. But even there nonzero. Could mention if you want <5% false kill for p=.75, need n≈204 or lower threshold to .68? Let's compute threshold maybe. At n=128, if threshold <0.65, kill k<83.2 => k<=83. Mean 96, sd 4.899. z=(83.5-96)/4.899=-2.552, P=.0053. So threshold .65 gives <1%. But threshold .70 false kill 9%. If the cost of false kill is high, pre-register lower threshold or use CI. But original threshold 0.70 maybe arbitrary. We can say at full n=128, apply exactly as frozen, but know 9% false kill. If you want no silent degradation, record when class in 0.68-0.72? Hmm.

Need maybe mention n=8 per class not enough to distinguish p=0.70 from p=0.80? Let's maybe not.

Q3 metadata: Need maybe propose schema. Example:
```
{
 "task_id": "...",
 "class": "tool_call",
 "teacher": {"model":"...", "temp":0, "R":5, "prompt_hash":"..."},
 "attempts": [
   {"canonical_hash":"...", "score":1, "equiv":1, "args_diff":{"extra":["days"],"missing":[]}},
   ...
 ],
 "summary": {
   "score_pass":5,
   "equiv_pass":3,
   "modal_canonical_hash":"...",
   "modal_count":3,
   "distinct_canonical":2,
   "agreement":0.6,
   "failure_reasons": {"extra_optional":2,"missing_required":0}
 },
 "accepted": true/false,
 "target_source": "good_of" | "teacher_modal" | null
}
```
For tool_call target_source=good_of. Do not put this in SFT sample; store in manifest joined by task_id. Raw attempts maybe compressed content-addressed. This is not noise because without it you cannot distinguish "class hard" from "sampling noise" and cannot audit. But don't train on metadata.

Q4 one thing: D. Need explain.

Q5 observable signals:
Let's formulate as "if you do my plan, these observations falsify it":
1. After implementing D+A, on full n=128 tool_call, relaxed equiv pass rate is <0.70 and failure breakdown shows >X% missing criteria keys that are not mentioned in prompt/tool schema. Then target good_of includes unlearnable keys; D+A alone wrong; must fix tasks/criteria or drop those items. Observable: for rejected items, `missing_key` count by key; for each key, prompt evidence boolean (does prompt/tool schema mark required or mention value). If >0 item accepted target has a key with no prompt evidence and score doesn't require it, student cannot learn except guess. Signal: student exact-match on that key in held-out is ~base rate, not >? Hmm.
2. If production evaluator exact canonical expects optional defaults (C), then D+A target good minimal will fail. Observable: run held-out accepted tool_call through production evaluator; failure reason `missing_optional_default` >0. Then C/task-schema fix needed.
3. If multi-sample metadata shows agreement_rate for accepted teacher-as-target items is low (e.g., median <0.8) and student trained on them has worse held-out exact match than student trained only on R/R consensus; then B (majority) was insufficient/wrong. Observable: compare two corpora; top quartile agreement vs bottom quartile student correctness? But student per-item not direct. Could evaluate label noise: bottom quartile labels differ across R samples; if training on them, validation exact match drops. Need concrete.
4. If R=5 majority changes accepted set vs single sample by more than binomial? Actually if tool_call relaxed gate with R majority, and you find all disagreements are extra optional ignored by A, then B is unnecessary overhead. Observable: `equiv_pass` per attempt identical across all 5 for >95% items; distinct_canonical >1 only due extras. Then drop B for tool_call.
5. If n=128 class adoption rate is 0.69 but re-sampling the same items with different seed gives ≥0.71, then the 0.70 hard gate is measuring sampling, not class; plan "apply at n=128" still wrong unless R/consensus. Observable: seed-to-seed class adoption variance >0.03. We can say use R=5 modal per item; if class rate still flips across seeds, gate unstable. But with R=5 maybe stable. If flips, need more samples or lower gate.
6. If metadata fields are never read/altered decisions in an audit over e.g. 1 month, then Q3 recording was burden. Observable: manifest fields all constant/null or no decision uses them. But that's operational.

Need maybe answer "什么观察算我错了" for each Q. Could structure final.

Need ensure final not too long but desired oververbosity 5. User asks detailed. We can write in Chinese, direct结论, actionable. Use headings Q1-Q5.

Need maybe mention "本轮不要用 n=8 的采纳率做整类清零". Q2.

Let's think more about Q1 in depth. Need choose (A)/(B)/(C)/(D). Could there be an alternative: For tool_call, use A + C? Let's evaluate if A alone maybe enough if criteria keys are exactly required? But measured eq 5/8, score 8/8. If A shrinks eq to criteria keys, and teacher extra days ignored, then for second example eq passes. For first example teacher missing channel, A fails. But maybe first example teacher raw missing channel, but criteria includes channel; if channel is optional and omitted, A fails. Could instead define equivalence as: teacher must be score=1 and for each criteria key, if teacher provides it, value must match; missing optional criteria keys allowed? That would further shrink eq to intersection? Then eq becomes score. That's user's A反论. But if criteria includes optional expected, ignoring missing optional means target? If target teacher raw, then model learns to omit channel. If production exact canonical expects channel, fail. If production accepts omission, then channel shouldn't be in good_of. So the issue is canonical policy. Need define at schema level. So my Q1 can say:
- A is not "reduce eq to criteria keys"; it's "separate required vs optional in the canonical policy":
  - If a param is required for task semantics, it must be marked required in tool schema and score checks it.
  - If a param is optional, it is not part of exact training target unless the task input explicitly determines it; extra valid optional params are ignored for acceptance and stripped from target.
  - If a criteria key is optional but task input determines it, mark it as required for that task? Hmm, SFT task-specific required. The prompt/tool schema should say? The criteria is standard answer; if input says "use news channel", teacher should include. If input doesn't, don't expect.
This is more than A. D uses good_of minimal but if good_of includes optional non-required, need fix. The canonical target should be "minimal args that satisfy task semantics under criteria", not "whatever criteria JSON has arbitrary optional keys". If criteria has channel=news but score doesn't require, then either task semantics requires channel and score/prompt should say so, or channel should be removed from canonical. Otherwise no consistent target. This addresses root cause.

Need maybe call out C: C writes optional defaults into expected. This is exactly "隐患被一个默认值挡着": defaults hide whether param matters. It increases coupling and teaches model to emit parameters that don't matter. Reject unless downstream consumer requires full schema. If downstream requires full schema, then good_of must include defaults and prompt must expose defaults; but then teacher gate should compare after canonicalization including defaults. However for SFT, full-schema targets are noisier and model may overfit. Defaults should be applied at runtime by tool layer, not by model. I lean reject C.

B: Keep as quality control. But not primary. For classes where target=teacher, B is necessary because single sample gate noisy. For tool_call target=good, B only for admission. R=5 majority. But "与早先冻过的多数票口径一致" maybe use R=5. Need define majority: modal canonical among R attempts; require modal_count >= ceil(R/2)+? For R=5 majority >=3. Also require score for those attempts? For acceptance, require the modal answer passes score and eq; if modal_count <3, null. For tool_call with A+D, require at least 3/5 attempts satisfy relaxed equivalence and score; target good. If 2/5? null. This reduces sampling false negatives. But if teacher systematically omits, 0/5, null. Good.
For classify, extract, format, if teacher target, use modal canonical; if modal canonical equals good and score=1 for modal, accept. If ties/no majority, null.

Need maybe mention "确定性函数 good_of" vs "teacher natural" for classify etc. For classify, if criteria is label, teacher natural output may be a string; exact eq to good. If non-deterministic, majority. For extract/format, target likely canonical. Teacher natural output if exact eq to good, so okay. For tool_call, because args schema has optional dimensions, teacher natural output has extra degrees of freedom. So special handling.

Need maybe consider if training target for tool_call as good_of minimal set but teacher only confirms score: If teacher score=1 with omitted required? Wait score checks required. If criteria channel is required but score fails? But measured score 8/8, so channel not required by score. Thus target good includes channel not required. If we train target including channel, model must infer from prompt. If prompt doesn't say, bad. So we must fix criteria: if channel matters, mark required in score and prompt; if not, remove from target. This is important. We can include in actionable shape:
- For tool_call, run a one-time schema audit (deterministic, no human eyeball? Maybe automated):
  For each item, for each key in `good_of.args`:
   - if key appears in tool registry required set: keep.
   - else if task input (or criteria evidence) explicitly assigns value: keep.
   - else: this item is under-specified; set null or regenerate prompt. Do not silently ignore.
  This uses criteria and prompt? Need maybe not "靠人自觉". Could be rule: optional keys in good that are not required must have a value that is also the registry default and not distinguishable? Hmm. If we ignore optional keys, then they don't matter. If they matter, make required. So action: For tool_call canonical target = required args + task-specified optional args. To avoid human, define task-specified optional by criteria? That's circular. Hmm. Maybe input parser? This might be overcomplicating.

Let's step back. The user's context: They have tasks with criteria. good_of(task) returns规范答案 from criteria. They want to build SFT corpus. For tool_call, criteria includes args. The teacher may omit optional and extra. The prompt tool list from registry marks required with star. If criteria includes a param not starred, teacher may omit. If score passes, it's not required. So if we train target including it, we're asking model to output an optional param that neither score nor prompt requires. That's unfair. So the fix is either:
- Remove non-required params from good_of for tool_call (target minimal required/semantic).
- Or mark them required in registry/score if they are truly required.
- Or if task input explicitly says channel=news, then teacher should include; prompt has that info. But then score should check? Maybe not. For SFT, target includes because input says. Teacher should be able. If teacher omitted, maybe teacher weak. Then eq gate can reject item.
So need classify optional keys into:
1. Task-determined: input mentions/value can be inferred. Then it's effectively required for this task; include in target and gate.
2. Tool-default: not mentioned; if omitted, tool uses default. Then exclude from target and ignore in gate. If included and equals default, harmless; if included different, invalid? Actually if not mentioned, teacher shouldn't choose arbitrary. If extra optional not in criteria, ignore if valid? For training target, exclude.
This is A/C mix: use registry defaults to canonicalize optional not mentioned. If teacher gives days=30 and default=30, canonicalize to omit or include? If target minimal, omit. If teacher gives days=5 different from default and criteria doesn't mention, score may still pass if optional; but that's a hallucinated parameter that changes behavior. Should not accept? Score doesn't check optional. H4 eq would reject. A ignoring extras would accept days=5, which may be dangerous. Ah! Important! User's A says teacher多给可选参数不参与比较. But if teacher gives an optional param not in criteria with a non-default value, it changes tool behavior. Score doesn't care. Should we accept? For training target good minimal, if we ignore teacher extras, we still train minimal, so teacher extra doesn't affect target. But for gate, if teacher extra non-default, does it matter? We only need teacher confirm score; target good. The teacher extra doesn't enter corpus. So we can ignore. But if using teacher as gate for solvability, extra non-default doesn't invalidate target; it's just a different valid call. However if target minimal omits days and default is 30, while teacher gave days=30, same. If teacher gave days=5, target omits days -> default maybe 30, different behavior. But criteria didn't specify days, so target should omit; teacher's call with days=5 is not equivalent. Score passes but not equivalent. If we ignore all extras, we might accept an item where teacher's call is not equivalent to target. But target is generated by good_of, not teacher. We don't use teacher answer. We only need some valid call? If target good_of omits days, is it valid? If days optional, yes. Teacher's days=5 is also valid but not same. We don't care? For SFT target, good_of minimal is valid. So teacher extra non-default doesn't affect. But if teacher score=1 with extra days=5, it confirms task solvable? Maybe yes, but the target minimal also solvable. So ignore extras okay for gate as long as score=1. But if we want teacher to confirm canonical target specifically, we need compare criteria keys only. Extra non-default ignored. But target minimal is defined by criteria; if criteria doesn't include days, target omits. Good.
What if teacher omits criteria key channel=news? If channel is task-determined and criteria includes it, target includes. Teacher score=1 (channel optional) but target different. Ignoring extras doesn't fix omission. Need reject item or mark channel required. So A+D still requires teacher to match criteria keys. If teacher cannot, item under-specified or teacher weak. Since target includes channel, small model must learn; if teacher can't, maybe prompt lacks info. Drop/fix.

So A must be "extra args outside good_of ignored; missing keys in good_of fail". That's exactly A. Good.

But user's A反论 "eq与score变成同一条判据" only if good_of has no optional expected beyond score. If good_of includes optional channel, reduced eq still stricter than score. But if channel is optional and score doesn't check, then eq checks it. If teacher omitted, fail. So not same. We can point out.

Now, what about extra optional param in teacher that is in criteria? No, criteria keys. If teacher gives extra not in criteria, ignore. If teacher omits criteria key, fail. Good.

Thus Q1: choose A+D+B, reject C. A defines gate equivalence; D sets target; B handles non-determinism. More precisely:
- For `tool_call`: target = `good_of(task).args` (minimal criteria set). Teacher raw never written. Admission: R=5 samples; require at least 3/5 satisfy `score=1` and `equiv_relaxed(y, good)` where `equiv_relaxed` = same tool; for every k in good.args, y.args[k]==good.args[k]; extra y.args keys allowed iff declared optional by registry and not forbidden. If pass, item accepted; if fail, null. This is D+A+B.
- For other classes: keep H4 double condition but use R=5 majority. Target = modal teacher answer that equals good. If no majority, null.
- Class gate <0.70 only at n=128, not n=8.
This is clear.

Need answer "判据" for choosing: 
- If task's correct answer under deployment is deterministic function of criteria, don't distill teacher's stochastic surface form. Use rule target. (D)
- If teacher output has extra surface variation that deployment ignores, compare only policy-relevant fields. (A)
- If teacher output is the target (no deterministic canonical beyond exact eq), use R majority to reduce sampling noise. (B)
- Reject C because it adds registry coupling and makes default values part of target; only if deployment requires full schema/default materialization.

Need maybe mention "优化类任务没有完成只有停止" maybe in Q5? Not necessary.

Need maybe address "可见的阈值会被优化掉" in Q2? If teacher/model pipeline can see threshold, they might optimize? The threshold is for data acceptance not model. But if prompts/teachers adapt? Not relevant. Could mention don't tune threshold on same 32 probe.

Need maybe answer Q2: "真值0.75的一类，在n=8上被误杀概率 32.1%" Show calculation. "该不该只在完整语料 n=128/类上应用？" Answer: 应该；n=8只用于诊断机制，不触发整类清零。完整 n=128 上应用；但 0.75 真值仍有约 9.2% 误杀，若不可接受，需预先加样本或调整门（例如 n≈204 或阈值降到0.68/0.65），不能事后改。 Since constraints no silent degrade, if class killed at n=128 due rate .69, log counts by reason. But if only n=128 and threshold .70, false kill 9%. Is that acceptable? We can say yes if you accept 9% false kill for p=.75; if not, don't freeze .70 as point estimate. To reduce false kill to <5%, n≈204. Actually if threshold remains .70. Or use continuity. Let's compute n=204: z=(.70n - .75n)/sqrt(.1875n)= -.05*204 / sqrt(38.25)= -10.2/6.184 = -1.649. P≈.0495. So n≈204. For n=128, 9.2%. Mention.

Need maybe calculate P n=128 exact? Normal approx. Could say ≈9.2%. If exact maybe .090? Let's maybe not give exact. Use normal with continuity. Good.

Need Q3: Yes record. Provide fields and reason. "不是噪声；它是判据的置信度。但不要把它塞进 SFT 输入/目标；放 manifest，按 task_id join。若只存最终 accepted，单次采样闸的误杀不可审计。" Also record `target_source` (`good_of` vs `teacher_modal`). This also helps Q1. Don't record every raw output in training data, but keep hashes/counts. If storage, R small.

Need Q4: If only one: D? Or Q2? The immediate issue: tool_call class zero due eq. If only one, "对 tool_call 改成规则目标：target=good_of，老师只过 score，不参与采纳率清零" (D). But wait if target=good_of and teacher only score, then we ignore eq gate for tool_call. But if good_of includes optional non-required, model learns it. Hmm. Maybe A+D combined. But if only one thing, choose "D+A 作为一条：tool_call 的训练目标改为 good_of 的规范最小集；老师的 eq 不再决定语料标签，只做 score 准入和诊断". That is one coherent action. Is that allowed? They said if only one. Yes.

Need Q5: Observable falsifiers. Let's craft specific signals.

Maybe final structure:

```
结论先行：
Q1: 选 D + A + B；拒绝 C（除非部署强制全 schema 默认展开）。
  tool_call 目标 = good_of(task) 的规范最小集，不是老师自然输出。
  老师对 tool_call 只做准入：score=1 + relaxed equiv (criteria keys match, extra registry-valid optional ignored)，R=5 至少3票。
...
```

Then details.

Need maybe include "可执行形状" with pseudo-code:
```
def tool_call_accept(task, samples):
    good = canonical(good_of(task))
    ok = 0
    for y in samples:
        if score_tool(task, y) != 1: continue
        if y["tool"] != good["tool"]: continue
        if any(y["args"].get(k, MISSING) != v for k,v in good["args"].items()):
            continue
        extra = set(y["args"]) - set(good["args"])
        if any(k in forbidden(task, good["tool"]) for k in extra):
            continue
        # extra must be declared optional? if not declared -> fail
        if any(k not in optional_args(good["tool"]) for k in extra):
            continue
        ok += 1
    if ok >= 3:  # R=5
        return {"target": good, "target_source": "good_of"}
    return null
```
For other classes:
```
samples canonical; modal = mode(canonical(y) for y in samples if score==1 and canonical(y)==good)
if modal_count >= 3: target=good (or teacher modal=good)
else null
```
Actually if target=teacher for classify, canonical teacher must equal good; so target=good anyway. Hmm. If exact eq to good, teacher answer canonical equals good, so target same as good. Then why teacher? The teacher output natural may include formatting? But canonical target is good. For classify/extract/format, if exact eq required, target also good_of. So teacher only gate. Wait H4: accept teacher_answer if score=1 and canonical(teacher)==canonical(good). Then teacher_answer written as target? They said 采纳 `teacher_answer`; if canonical equals good, but teacher_answer may differ surface? canonical strips? If canonical(teacher)==canonical(good), then for SFT maybe target is teacher_answer? But if canonical equality, surface may differ? They said canonical(老师答)==canonical(good) 逐字等价. Actually canonical normalizes JSON sorted. If equal, teacher_answer canonical equals good. For SFT, they might use teacher raw? If raw equals canonical? Not sure. They wrote "采纳 teacher_answer"; if canonical equality, teacher_answer maybe still not exactly good? But canonical equality means after normalization same. For target, probably use teacher_answer? Hmm. If canonical equality, either is same canonical. The teacher natural output could have whitespace/order differences? For JSON, canonical sorts. But for classify, maybe output label string. If exact canonical equal, target same. So teacher only confirms. But for extract/format, canonical equality means target is good. So teacher answer not needed as label. Wait then distillation? The teacher is used to validate that strong model can solve; but label from good. If so, all tasks are programmatic supervision. But user's H4 says accept teacher_answer, implying they want teacher-generated answers for SFT. If canonical equal to good, then teacher_answer's content equals good. So target is good anyway. The only difference is teacher may provide reasoning? Not mentioned. Hmm.

Actually maybe `score_*` is task-specific judge; `good_of` is standard. They accept teacher_answer if both. They write teacher_answer into corpus. If canonical equality, the teacher answer is semantically identical to good. So no difference. Why use teacher? To get natural output? Maybe teacher_answer may include reasoning? Not specified. They likely use teacher answer as target, but if canonical equal, it's same as good. So teacher is redundant for label if exact eq. The "distillation" meaning might be to get teacher's answer to tasks where good_of not available? But here every task has criteria. So all labels can be generated by good_of if score can be computed. Teacher only validates? Hmm.

This is a key philosophical point: If every task has criteria and good_of, why distill teacher at all? The answer: They may not trust good_of? Or they want teacher to solve tasks that are generated from criteria? But if good_of deterministic, target always available. So teacher is not needed for labels. But maybe the SFT input includes only task prompt, not criteria. The good_of is hidden. For training, you can use good_of as target. That is rule supervision, not distillation. It is valid. Distillation from teacher would matter if teacher can produce better answers than good_of or if criteria only judges but doesn't fully specify target? But here good_of returns canonical answer. So teacher is not needed for labels. The only use of teacher is to validate that the task is solvable from prompt and the model capacity? For small model, you need training; labels can be rules. So the "distillation" in tool_call is programmatic. That is okay. For classify/extract/format, if good_of returns exact canonical, same. Then why teacher? To ensure the prompt contains enough info? Teacher as a solvability oracle. But if teacher passes exact eq, good_of already label. If teacher fails, maybe task bad. So teacher is a filter, not label source. This is important. We can state: In this setup, all four classes are actually programmatic supervision if `good_of` is total and trusted. Teacher is a data validator/solvability oracle, not necessary label source. If you insist on teacher as label source, you must have tasks where `good_of` doesn't determine the target or you want teacher's natural language surface. You haven't described that. So for tool_call, D is not a special case; it's the honest description. Distillation意义: You are distilling the *task-solving function* into a small model, not distilling teacher labels. The teacher's role is QA. If you need teacher diversity, use it for prompt generation, not target.

This is a strong answer. Need include in Q1 "正面回答". Good.

Need maybe challenge H4 double condition: If good_of is trusted, teacher eq is only a solvability check. If score and eq disagree, that's a schema bug. Don't create a gate that kills class because teacher can't guess hidden optional. Fix schema or use good_of target. The original reason "只过 score 不够" is valid only when score is too loose and eq encodes real constraints. For tool_call, extra optional args are not real constraints per score. If eq treats them as real, then either score is missing constraints or eq overconstrains. Align them.

Need maybe discuss "老师非确定性" and "temperature=0" - temp 0 doesn't guarantee deterministic due floating point, batching, MoE, API. So single sample gate is stochastic. R=5 majority is reasonable but not universal. For tool_call target good, non-determinism only affects validation. For classes where teacher is label source, majority vote must be stored and target should be canonical majority. If no majority, null. If teacher output has multiple valid canonical forms, exact eq gate is invalid; need equivalence relation. This ties Q3.

Need maybe mention "可见的阈值会被优化掉" in Q2: If you use n=8 to decide class on/off, the threshold 0.70 is visible and the class adoption rate is noisy; you can accidentally optimize by re-sampling until pass. Don't do that. Pre-register full n=128 and sampling R. Good.

Need maybe mention "判据的粒度不得粗于事实的粒度" in Q1/Q3: score is coarse (required-only), eq is fine (whole args). Need match granularity to policy: required vs optional. The metadata should record failure reasons at arg-key granularity, not just accept/reject. That's actionable.

Need maybe formulate Q5 as "可观测信号" in bullet list:
- `tool_call`: after A+D, full n=128 relaxed equiv pass <0.70 with failure_reasons `missing_criteria_key`; for those missing keys, registry required=false and prompt evidence=false. Then target good_of includes unlearnable optional keys. This falsifies D+A unless you fix criteria/schema.
- `format/extract/classify`: if R=5 modal agreement is low and accepted items with modal_count=3 have teacher canonical not stable across seeds; training on them yields worse exact match than R/R only. Observable: A/B test accepted-all vs consensus-only; if consensus-only wins by >? Need maybe set threshold: held-out exact match difference > 2 absolute points with n≥500. This is an observable signal. But maybe too experiment.
- If production evaluator exact canonical accepts extra optional? Wait if evaluator score only, then eq gate is overstrict; if full corpus tool_call class cleared under exact eq but score pass high, and downstream success after training on good target is high, then H4 gate was wrong. Observable: class adoption under exact eq <0.70, but score adoption >0.90 and post-training downstream success (tool execution success) ≥ baseline. Then eq gate killed a usable class.
- If R=5 majority changes acceptance: compare single sample vs R majority on same items. If acceptance flips by > binomial noise (e.g., >10% items) and the flipped items are the ones where teacher has multiple optional args, then single-sample gate was noise. We already know. If not, B overhead.
- If metadata fields (agreement) do not correlate with label correctness: for teacher-as-target classes, items with agreement 3/5 vs 5/5 have same held-out student exact match (CI overlap). Then recording agreement as a quality signal is not useful; keep only audit.
- If C (defaults) is tested: If including registry defaults in good_of causes prompt/tool schema versions to change many targets (e.g., default changes alter >1% corpus), then C coupling is harmful. Observable: registry diff replay changes canonical hash for >0 accepted items. This would falsify C. But we reject C anyway.

Need not too many. Maybe 5 bullets.

Need maybe answer Q2 with exact formula and conclusion. Let's compute exact values:
P(k≤5) = C(8,0)*.25^8 + C(8,1)*.75*.25^7 + ... But using complement easier.
C(8,6)=28. .75^6 = 0.177978515625. .25^2=0.0625. Product 28*0.0111236572266 = 0.311462402? Let's compute: 0.177978515625 * 0.0625 = 0.0111236572265625. *28 = 0.31146240234375.
k=7: .75^7 = 0.13348388671875. *0.25 = 0.0333709716796875. *8 = 0.2669677734375.
k=8: .75^8 = 0.1001129150390625.
Sum = 0.6785430908203125. P(k≤5)=0.3214569091796875. Yes 32.1457%.

At n=128 p=.75 threshold <0.70 -> k≤89. Mean=96, sd=sqrt(128*.75*.25)=sqrt(24)=4.898979. Continuity 89.5. z=(89.5-96)/4.898979=-6.5/4.898979=-1.3268. Normal CDF .0924. So ≈9.2%. If exact maybe around .091? Let's maybe not exact. If using no continuity z=(89-96)/4.899=-1.429 P=.0765; with continuity .092. We'll say ~9%. Good.

Should we mention if true p=0.75 and n=8, false kill 32%; if true p=0.70, false accept? Actually gate <0.70 means class accepted if ≥6/8 = .75. If true p=0.70, P(accept)=P(k≥6) =? Earlier 0.448? Wait P(k≥6) with p=.7: k6 0.2965, k7 0.19765, k8 0.05765 sum .5518. So accept 55.2%, kill 44.8%. So n=8 gate misclassifies often. Not asked but maybe mention.

Need maybe answer "该不该只在完整语料（n=128/类）上应用它？" Maybe "是，但更精确：门只在完整语料上，且采纳率的分母是经过 R=5 多数票后的 item 数，不是单次采样数。探针 n=8 只用于写失败原因的直方图。" Good.

Need maybe mention "类整体不接入" for tool_call if after D+A+B full n=128 still <0.70. If tool_call is target good_of and teacher score pass high, the class adoption rate under relaxed equiv might be high. If still low due under-specified criteria, dropping class is correct. But if score high and relaxed eq low, item-level issues.

Need maybe discuss "C" more: If you choose C, then `good_of` no longer pure criteria; it reads registry. That violates "确定性函数 good_of(task)"? It can still be deterministic if registry frozen, but coupling. Also `good_of` would have to know tool version. If registry changes, corpus target changes. Bad. Reject as default. Only if deployment requires materialized defaults. Also quote "隐患被一个默认值挡着：它看起来像不存在" — C makes defaults explicit, but hides the real question: who owns default? Better runtime tool applies defaults, model outputs minimal. So reject.

Need maybe mention "老师非确定性 metadata" should include `temperature=0` not guarantee; record `model_version` and `prompt_hash` because non-determinism can come from provider changes. Good.

Need final answer style: Direct结论 first, then Q1-Q5. Use markdown. Desired oververbosity 5, but user asks detailed. We can be moderate. Maybe around 2000-3000 Chinese chars? We have enough. Need not overdo. But final should be clear.

Let's draft.

Potential final:

```
结论：
- Q1：选 D + A + B。C 默认不接受。
- tool_call 训练目标 = good_of 的规范最小集（经 schema 审计后的 args），不是老师自然输出。
- 老师只做准入/验题：R=5，至少3次 score=1 且 relaxed equiv 通过；否则该题 null。
- 采纳率<0.70 的整类清零只在 n=128 完整语料上跑；n=8 只诊断，不触发。
- Q3：要记，放 manifest，不塞进 SFT。
- Q4：只做一件：tool_call 改为规则目标 + 老师只验 score/relaxed equiv。
- Q5：下面这些观测会证伪。
```

Then Q1 details:
```
A 的正确写法：不是在 score 上再叠 eq；而是把 eq 改成 policy equivalence:
 equiv(y, good) =
   y.tool == good.tool
   AND ∀k∈good.args: y.args[k] == good.args[k]
   AND ∀k∈y.args\good.args: k is optional in registry and not forbidden
缺 good.args 任一键 => fail.
```
Then explain A反论: 如果 good.args 正好全是 score 必填，则 eq 确实退化；那就接受退化。如果 criteria 有额外键，eq 仍比 score 强，所以不是单条件。C rejects. B details.

Tool_call target:
```
target = canonical(good_of(task))  # minimal criteria args
teacher raw never target
```
Distillation meaning:
```
你蒸馏的是“任务到规范动作的函数”，不是老师的可选参数偏好。若 good_of 总可信且 prompt 足够，teacher只是QA；如果这让你觉得不是蒸馏，对，tool_call这里就是程序化监督。若一定要老师贡献，让它生成/筛选 prompt 和难题，不让它决定标签。
```
Need mention under-specified items:
```
如果 good.args 里有键既非 registry required 也不被 task input 决定，别用它当 target；该题 null 或改 schema。否则你是在教猜。
```
This is important.

Q2:
```
P(k≤5)=1-[...] =0.3215.
所以 n=8 上，真值0.75有32%被整类清零。 n=8 不能应用门。
n=128: P(k≤89)≈9.2%. 仍非零。若需<5%误杀，需 n≈204 或预先调低阈值。结论：只在完整n=128应用；探针只诊断；不要根据探针清零。
```

Q3:
```
要记。字段...
```
Q4:
```
只做一件：D+A for tool_call. 
```
Q5:
```
可观测证伪:
1. Full n=128 tool_call under relaxed equiv <0.70, and failure_reasons missing_criteria_key with no prompt/registry evidence. => target good_of unlearnable; must fix criteria/schema, not just D+A.
2. Production evaluator fails accepted tool_call targets with missing_optional_default. => need C/full schema.
3. Compare R/R vs majority≥3/5 for teacher-as-target classes; if majority corpus gives lower held-out exact match or same with more noise, B wrong.
4. If R=5 disagreement only extra optional and relaxed equiv pass identical across attempts, B is unnecessary for tool_call.
5. If metadata agreement has no relation to student/held-out correctness across quartiles, Q3 metadata as quality signal is burden; keep only audit minimal.
6. If n=128 class rate flips >0.03 across seeds with R=5, gate unstable; need more R/items.
```
Need maybe "什么观察算我错了" maybe "以上任一成立，我对应判断错了". Good.

Need maybe mention "停手条件" maybe in Q1? User asked "直接给结论 + 可执行形状... 动手条件 / 停手条件 / 什么观察算我错了". We should include "动手条件/停手条件" perhaps for chosen plan. We can add under Q1 or Q4:
- 动手条件：full n=128? Actually to implement D+A+B now? You can implement pipeline change now. 停手条件：if after implementation full n=128 tool_call relaxed equiv <0.70, do not接入 tool_call; write null. Or if schema audit finds unlearnable keys, stop and fix tasks.
Let's integrate:
```
动手条件：先 schema 审计；确认每个 good.args 键要么 registry required，要么 task input 明确决定。满足后，tool_call 用 D+A+B。
停手条件：若 full n=128 上 relaxed equiv 采纳率 <0.70，tool_call 整类写 null；若失败原因 >50% 是 missing_criteria_key 且无 prompt evidence，停手改题，不要训练。
```
But if only one thing? Hmm.

Need maybe not too many nested. But user explicitly asks "动手条件 / 停手条件 / 什么观察算我错了". We can include a short "执行形状" after Q1.

Let's write final in Chinese. Ensure not "看情况". Use direct.

Need be careful about "class adoption rate <0.70 ⇒ class整体不接入" and D: If tool_call target good_of and teacher only score, what is adoption rate? The class gate originally on teacher adoption. We can redefine for tool_call: adoption rate = fraction of items where at least 3/5 teacher samples pass score+relaxed equiv. If <0.70, null. This is consistent. Or if teacher only score, adoption rate = score pass? That would be 8/8, class接入. But then no eq. Which is right? If target good_of, teacher eq is not used for label but can be used for solvability. We should still use relaxed equiv to catch under-specified criteria. So adoption rate for tool_call under D+A+B is relaxed equiv+score pass rate. Good.

Need maybe mention "teacher raw never written to target for tool_call" explicitly.

Need maybe mention "for classify/extract/format, if teacher answer exact eq, target still canonical good; if you want teacher surface, use teacher modal but canonical equality means content same." Hmm. Not necessary.

Need maybe address "老师不是确定性" in Q1 B: R=5 majority vote on canonical outputs, not raw. For tool_call, since target good, R is for gate. For others, R is for target if teacher is target. Record.

Let's now draft final.

Potential final text:

```
先说总判决：H4 对 tool_call 的形状错了，不是老师太差。score 和 eq 的 scope 没对齐，且单次采样把噪声当难度。正确组合是 D+A+B；C 默认拒绝。
```

Then Q1.

Let's ensure Q1 answers "A/B/C/D选哪个" explicitly:
"选 D+A+B，C 只在部署强制全 schema 默认展开时作为特例；否则不选。"
Then "A 不是单条件：..." etc.

Q2 formula. Q3. Q4. Q5.

Need maybe include "可执行形状" code snippet. It will help. Let's include concise pseudo.

Pseudo:
```
# tool_call
good = canonical(good_of(task))
votes = 0
for y in R=5 samples:
    if score_tool(task,y)!=1: continue
    if y.tool != good.tool: continue
    if any(y.args.get(k,MISSING)!=v for k,v in good.args.items()): continue
    extra = set(y.args)-set(good.args)
    if any(k not in optional_args(good.tool) or k in forbidden_args(good.tool) for k in extra): continue
    votes += 1
if votes >= 3:
    emit target=good, target_source="good_of"
else:
    emit null
```
For other:
```
modal = mode(canonical(y) for y in R samples if score(y)==1)
if modal.count >=3 and modal.value == canonical(good_of(task)):
    emit target=modal.value if you want teacher else good
else null
```
Class gate at n=128.

Need maybe mention "extra optional must be declared optional"; if extra not declared, fail. If extra declared optional and not forbidden, ignore. Good.

Need Q5 "什么观察算我错了" maybe:
- If relaxed equiv passes but production exact canonical fails due extras? Wait target is good minimal, not teacher. If production exact canonical expects extras? Hmm.
Let's list.

Need final not too long. We can use bullets.

Let's craft final now.
