# DeepSeek 咨询（2026-10-10 · 第 29 轮）：B 臂（Dolly 回放）的落地形状

> ⚠ 触发：用户点名「B 臂 Dolly 跑」；侦察后发现它撞在训练器三处硬约束上 ⇒ 动手前问。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ 接着 MC-4 第 28 轮。这次**不是**问方向，是问一个**落地形状**：B 臂（Dolly 通用回放）该长什么样。
> 
> 【A. 背景】§8.2 的三臂：C0（原配比）· A（重配比到尺子）· **B（原配比 + ~15% 通用指令回放）**。
>     C0 vs A 已于 2026-10-10 06:55 判完 ⇒ **【不可区分】**（Δmacro=+0.91pp · 95%CI=[+0.10,+1.71] ·
>     δ_min=1.5pp ⇒ 未跨过；无子类否决）。用户随后点名「B 臂 Dolly 跑」。
> 
> 【B. 我实测到的四件事实（⛔ 不是推断，都是当场量的）】
> 
> （1）Dolly 已到手：`hf-mirror.com` 拉到 `databricks-dolly-15k.jsonl`，**15,011 行 / 0 坏行**。
>     ⚠ 完整性：下载字节 sha256 = `2df9083338b4abd6bceb…`，**恰好等于**响应头 `X-Linked-Etag`（HF 的 LFS oid）。
>     ⚠⚠ 但 `huggingface.co` 直连 **000**（不可达）⇒ **hash 只是镜像自述**，我**没有第二条独立通路**核它。
>     类别：open_qa 3742 · general_qa 2191 · classification 2136 · closed_qa 1773 · brainstorming 1766 ·
>     information_extraction 1506 · summarization 1188 · creative_writing 709；带 context 的 4467 行。
>     response 长度 中位 186 字符 / 最大 26,018 字符。
> 
> （2）**训练器的预算我已经量成两个数**（`logs/tmp/_mc4/_arm_token_budget.py`，用训练器自己的 `load_corpus`+`encode`）：
>       arm  rows  steps  label_tok  tok/row
>       C0   330   61     6857       20.8
>       A    330   61     7326       22.2     ← ⚠ A 的监督 token 比 C0 多 **+6.8%**（已在 §10 记为混杂）
>     ⭐ 步数公式实测 = `(rows*3)//16` ⇒ **步数相等 ⇔ rows ∈ {326,...,330}**。
>     ⇒ ⚠⚠ **"加 ~15% 回放"与"同步数"在算术上互斥**：加 ~58 行 ⇒ (388*3)//16 = **72 步**，不是 61。
> 
> （3）`mc4_qlora_train.load_corpus`（源码逐字，⛔ 不改这个文件——它被跟踪）：
>       · 要三份件 `tasks.jsonl` / `y_hard.jsonl` / `train_prompts.jsonl`，**id 集合必须相等**；
>       · 对**每一行**断言 `prompt == build_prompt(task)` —— 不逐字节相等 ⇒ **SystemExit**；
>       · 而 `build_prompt(task)`（`evals/run.py:236`）**硬取** `task["criteria"]`、`task["input"]`、
>         `task["type"] ∈ CONTRACTS`（四个契约类型之一）。
>       ⇒ ⭐ **一条 Dolly 行在结构上不可能满足这个断言**（它没有 criteria、类型不在四类里）。
> 
> （4）`encode()` 把答案写成 `json.dumps(row["answer"], ensure_ascii=False)` ⇒ 助手段恒是 **JSON**；
>     且 **答案本身超 `seq=1024` 的样本会被丢弃**（返回 None，由上层数出来）。Dolly response 中位 186 字符、
>     最长 26,018 ⇒ 不筛长度就会有一大批被丢。
> 
> 【C. 我的思考（⛔ 若错请直接推翻）】
> 
> · **C1 表示法**：既然不许改被跟踪的训练器，我打算**只猴补 `load_corpus`**（写一个
>   `run_seed_replay.py`，照 `run_seed.py` 已有的做法**只换 seed**那样，只换语料加载器），
>   训练循环/遮罩/loss/优化器**逐字不动** ⇒ 唯一变量 = 语料。Dolly 行的 `prompt` 直接给（不再过 `build_prompt`）。
>   ⚠ 副作用：那些行的题面**不含** MC-4 的契约串 ⇒ 回放行的"形状"与主训练行不同。
> · **C2 答案格式**：`encode()` 会 `json.dumps` 一切。Dolly 是自由文本 ⇒ 会被包成 **JSON 字符串**
>   （`"Virgin Australia commenced..."`）。我倾向**接受它**：理由是「回放句教模型"有时用散文答"会直接
>   侵蚀冻结尺子的输出契约，而那个契约是我们要保的东西」。但我不确定——请裁。
> · **C3 预算**：步数等不了（B2 已量）。我倾向 **保留 C0 的 330 行原样 + 再加 Dolly 行**（⇒ B ⊃ C0，
>   B 与 C0 的**唯一差别就是回放**），并**把步数/ token 增量写成混杂**（照 A 的先例办）。
>   ⛔ 另一条路是「砍 MC-4 行凑回 330」，那样 B 相对 C0 **同时**动了两个东西 ⇒ 我判断更坏。
> · **C4 通用 holdout**：§8.2 要「一个通用指令 holdout（防回放只刷契约分）」。⚠ 问题：Dolly 的
>   参考答案是**自由文本**，本仓的评分器全是**契约判分**（`_score_tool_call/_classify/_extract/_format`），
>   **一条都用不上**。我的候选：⒜ 留出 summarization+information_extraction（doc 点名的那两类），
>   在这些 **held-out 行上算 NLL**（客观、便宜、可预注册；⚠ 但它是**代理量**）⒝ 用 LLM 当裁判做成对比较
>   （更贴"能力"，但多一个活动部件+一套评分口径要预注册）⒞ 本轮不做 holdout、写下来。
> · **C5 判据落地**：B 需要**自己的冻结计划**（`baseline=C0, treat=B`，同 5 预注册 seed，
>   同 δ_min=1.5pp / 子类否决 4 题），⛔ 且必须在**任何一条 B 读数产生之前**冻结 + 旁挂哈希
>   （照 C0/A 那份 `docs/mc4-analysis-plan-20261010.json` 的形状）。
>   ⚠ 我担心的是：**用同一批 seed 复用同一套阈值**会不会构成"第二发子弹"（打两次总有一次过）——
>   如果你认为会，请给防它的落法。
> 
> ════ 请逐条裁（⛔ 别顺着我） ════
> 
> 【Q1】C1/C2：Dolly 行**该怎么进这个训练器**？特别是 **JSON 包不包**？（请给可执行判据，⛔ 不要说"看情况"）
> 【Q2】C3：预算该保「步数」还是保「MC-4 部分不动」？若都不保，请给第三条路。
>       ⛔ 并请明说：**B 赢的话，能把多少归给"回放"** —— 在步数 +16% 的既成事实下。
> 【Q3】C4：通用 holdout 选哪条？若选 ⒜（NLL），请给**预注册的阈值形状**（什么叫"下降不超噪声"）；
>       若选 ⒝，请给评分口径的最小可用形状；⛔ 若你认为本轮该 ⒞，直接说。
> 【Q4】C5：同一批 5 个 seed 跑第二个对照（B vs C0），**算不算多重比较**？
>       若算，请给一个**现在就能写死**的修正（例如阈值怎么调、或要不要换一批 seed）。
> 【Q5】⚠ 什么观察能证明我这次**做 B 这件事本身**是错的？给**可观测信号**（可据此提前停手）。
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
> · 可引用反制：「可见的阈值会被优化掉」·「代理量当锚点会双向错」·「半个修复比没有修复更误导」·
>   「判据的粒度不得粗于事实的粒度」·「优化类任务没有『完成』，只有『停止』」·
>   「在变化前后读数相同的证据，判不了这次变化」·「一条不在自动通路上的断言 = 不存在」·
>   「照你看见过的那一次失败造的守卫，只在那个方向上有效」。

### 结论（`content`）

总判：**按你现在的 C1+C2+C3，B 不能跑。**它不是“原配比 + Dolly 回放”，而是同时改了：目标格式、步数、监督 token 数。这三件事一起动，B 赢了/输了都不可解释。下面逐条裁。

---

## Q1：Dolly 行怎么进？JSON 包不包？

**裁决：不包 JSON。必须让 assistant target 是原始 `response` 的 token 化序列。C2 的倾向是错的。**

理由很硬：

- `encode()` 里 `json.dumps(row["answer"])` 不是“中立包装”。你一旦接受它，Dolly 行教的是：**assistant 有时输出一个 JSON 字符串字面量**，带引号、转义、换行 `\n`。这不是“有时用散文答”，这是第三种输出语法。
- 如果你怕“散文答侵蚀冻结尺子”，那正确做法不是把散文包成 JSON，而是承认：**Dolly 回放如果有效，它本来就应包含这种格式侵蚀；你要测的就是这个 trade-off。**包成 JSON 等于把 treatment 拆掉一半，还引入新污染。
- 更关键：B 与 C0 的“唯一变量=语料”会立刻破产。你同时变了目标格式。

**可执行判据：**

1. 对任一条 Dolly 训练样本，取出 assistant label span，detokenize 后必须满足  
   `decoded == response`，允许去掉末尾 EOS。  
   ⛔ 不能是 `json.dumps(response, ensure_ascii=False)`。
2. 对全部 330 条 C0 行，在加上回放适配器前后，`input_ids` 和 `labels` 的哈希必须逐条相同。
3. 若你只能猴补 `load_corpus`，做不到第 1 条。你必须加一个**显式的 answer 序列化适配器**，只对带标记的 Dolly 行跳过 `json.dumps`。这个适配器要哈希、要测试。若不愿加，B 按定义不成立。
4. 若你仍决定 JSON 包装，则改名叫 **B_json**，作为另一个实验预注册。⛔ 不能叫“Dolly 通用指令回放”。

Dolly prompt 也要预注册一个固定模板，例如有 context 时 `instruction + "\n\n" + context`，无 context 时 `instruction`。不要加 MC-4 契约串。

---

## Q2：保步数还是保 MC-4 不动？

**裁决：保 MC-4 不动 + 加 Dolly 是唯一符合“加回放”定义的路；但它单独跑不能归因。你必须加一个 step/token-matched 控制 B0。第三条路就是这个。**

你已量的算术是对的：

- B = C0 330 行 + 58 行 Dolly ⇒ rows=388 ⇒ `(388*3)//16 = 72` 步，不是 61。
- 所以 B vs C0 天然混杂：回放 + 额外 11 步 + 额外监督 token。

另两条路：

- 砍 MC-4 行凑回 330 行：B vs C0 同时动了回放和 MC-4 配比。更坏。
- 只跑 B vs C0：**回放归因 = 0**。最多只能说“B bundle 比 C0 如何”，不能说“回放贡献多少”。

**可执行第三路：**

**B0 = 同 58 行 Dolly，同 prompt，同类别，response 用同类别长度匹配的另一行 response 替换**，用预注册 shuffle seed。  
这样：

- rows=388，steps=72；
- label_tok 与 B 几乎相同；
- 格式相同，都是 raw prose；
- 唯一差别是 prompt-response 是否正确配对。

如果拒绝合成控制，退而求其次：  
**B0 = C0 + 58 行 MC-4 补样/重复**，匹配 steps 和 label_tok 到预注册容差内。  
这时 B vs B0 的解释变成“Dolly 回放 vs 更多 MC-4”，不是“回放 vs 什么都不加”。

归因规则现在写死：

- 只有 B vs C0：回放贡献不可识别。
- B vs B0：才是回放效应。
- 若 B 赢 C0 但不赢 B0，增益归给额外步数/token/更多 MC-4，不归给回放。

---

## Q3：通用 holdout 选哪条？

**裁决：选 ⒜，NLL。但不是直接 B vs C0，而是 B vs B0。⛔ 本轮不要用 LLM 裁判，也⛔ 不要不做 holdout。**

Holdout 设计：

- 把 `summarization` + `information_extraction` 全部留出，**不进入回放池**。
- 回放只从其余六类采样。
- 先按训练器实际丢弃规则过滤长度。若 raw prompt+response+EOS 会被丢，就先剔掉。
- 预注册最小样本量：holdout 过滤后总数 ≥300，每类 ≥100。达不到就停手，不要静默降级。

NLL 口径：

- 只在 holdout 上算 raw response token 的 token-level NLL。
- 每个 seed 先算 holdout 总平均 NLL。
- 主比较 `Δ_s = NLL_B_s - NLL_B0_s`，正数表示 B 更差。

**预注册阈值形状：**

- 非劣边界：`δ_NLL = 0.05 nats/token`。
- 5 个 seed 配对，算 `Δ` 的 95% CI。
- **通过 guard：Δ 的 95% CI 上界 < +0.05。**
- **否决：上界 ≥ +0.05。**
- 子类 guard：`summarization` 或 `information_extraction` 任一类的 CI 上界 ≥ +0.10，直接否决。
- NLL 只作 guard/veto，⛔ 不能单独拿来宣布 B 成功。主判据仍是 MC-4 契约分。

如果 NLL 脚本不能在 B 读数前写好、哈希、自动跑，停。

---

## Q4：同一批 5 seed 跑 B vs C0，算多重比较吗？

**算。而且是“第二发子弹”的典型场景。**

现在就能写死的修正，按优先顺序：

1. **首选：换新 seed。**  
   预注册一组新的 5 个 seed，B 和 B0 用新 seed；同时把 C0 在新 seed 上重跑。B vs C0 的确认性比较只活在这次新 seed family 里。旧 C0/A 的 5 seed 不参与 B 的确认性判断。

2. **若坚持复用旧 seed：B vs C0 只能算探索性。**  
   不能宣布确认性胜负。

3. **若必须复用且要做确认：Bonferroni。**  
   - 把 95% CI 改成 97.5% CI，或单侧 α 从 0.05 降到 0.025。  
   - `δ_min=1.5pp` 不要放宽，子类否决仍作为 AND gate。  
   - 若同时做 B vs B0，纳入同一个 family；或把 B vs B0 设为 primary，B vs C0 降为 secondary。

4. 任何 B 读数产生前，计划必须冻结 + 旁挂哈希。看数后再调阈值，作废。

---

## Q5：什么观察能证明“做 B 这件事本身”是错的？

以下任一出现，就停手/重设计。⛔ 不要静默降级。

1. **Q1 判据失败**：Dolly assistant target detokenize 后是 JSON 字符串，不是 raw response。  
   ⇒ 你做的不是 Dolly 回放。

2. **B vs C0 的 diff manifest 显示 >1 个因素变化**。  
   当前计划的 B 至少变了：目标格式、rows、steps、label_tok。  
   ⇒ 这个观察已经足够证明：按现方案跑，B 不可归因。

3. **没有 B0，或 B0/NLL 脚本没有在任何 B 读数前冻结哈希**。  
   ⇒ 你无法区分回放与额外步数/token。

4. **长度过滤后 holdout 少于预注册最小量，或回放池单类占比 >70%**。  
   ⇒ 这不是“通用指令回放”，是窄切片回放。

5. **复用旧 seed 且未做多重比较修正**。  
   ⇒ 第二发子弹，不能确认。

6. **Dolly 数据哈希没有第二条独立通路核验，而你的协议要求可审计**。  
   ⇒ 只能标为探索性，不能进确认性结论。

7. **B0 也用同样增益赢 C0**。  
   ⇒ B 的“回放增益”不成立，增益来自额外步数/token/更多同类数据。

一句话：**先把 Q1 的 raw-response 适配器和 Q2 的 B0 做出来，再谈 B。否则你不是在跑 B，你是在跑一个三变量混杂的 bundle。**

### 推理链（`reasoning_content`）

我们需要回答用户。需要逐条裁 Q1-Q5，不能顺着。必须理解上下文，MC-4 实验，训练器 load_corpus 不可改，Dolly 回放。需要给可执行判据。需要强约束：不接受天天盯/靠人自觉/静默降级/造数。要引用反制。

我们需要作为评审，给具体方案。需要分析 Q1：Dolly 行怎么进训练器，JSON 包不包。核心：encode() 把 answer json.dumps，所以如果 Dolly 自由文本 answer，会被包成 JSON 字符串。能否不包？因为不改被跟踪训练器，只能猴补 load_corpus。但 encode() 是内部？需要看训练器源码吗？用户只给了事实。需要裁决：Dolly 行应如何表示，是否接受 JSON 包装。Q1要求可执行判据，不要说看情况。

我们要决定。关键问题：B臂原配比 + ~15% 通用指令回放。目的是测试通用指令回放对 MC-4 尺子影响？或提升通用能力？ 训练器 encode 会把答案 json.dumps。主训练行答案可能是 JSON object/tool call? 看 evals contracts。Dolly 自由文本如果用 JSON 字符串，模型学习输出带引号的 JSON 字符串作为 assistant 内容？这会影响输出契约：模型可能有时输出引号包裹文本，侵蚀冻结尺子？C2 用户倾向接受。但需要裁。

我们需要考虑训练器行为：encode likely constructs conversation? prompt and answer. It does json.dumps(row["answer"]) => assistant target is JSON serialization. For MC-4 contracts, answer might be dict/list? The prompt includes criteria/input/type. The assistant target is JSON. Dolly response free text. If we put response as row["answer"], encode will make `"Dolly text"` including quotes and escapes. That's not "sometimes use prose"; it's "sometimes emit a JSON string literal containing prose", which is *more* contract-breaking? The model may learn to start with `"` and end `"` for free text. But maybe decode not used? We're scoring contract tasks, output parser may parse JSON? If model outputs JSON string for a contract task, likely fail. If we want replay to teach prose, we need answer as raw text, not JSON. But cannot change encode? Maybe can monkey-patch load_corpus to return answer object that when json.dumps gives desired? json.dumps of a custom object? But load_corpus returns rows? Need understand. If encode does json.dumps(row["answer"], ensure_ascii=False), and row is dict. If we want assistant target raw text without quotes, impossible via row["answer"] unless answer is a subclass of str with custom __json__? json.dumps doesn't call __json__. It serializes str with quotes. Could use a custom object whose JSON serialization is raw? No, json.dumps only handles basic types; custom object not serializable unless default? It might not pass default. Could patch encode too, but user wants only load_corpus. Or we can pass answer as a dict? Then JSON object, not raw. Or if answer is e.g. list of tokens? No.

Maybe better: Do not use Dolly response as answer. Instead convert Dolly into MC-4 contract-compatible replay? That would violate "通用指令回放"? Or use Dolly only prompt, answer maybe empty? Need think.

Q1 asks "Dolly 行该怎么进这个训练器？特别是 JSON 包不包？" Maybe answer: Do not inject Dolly rows into the same supervised answer channel as unmodified raw text. If you let encode json.dumps, then you are not doing generic instruction replay; you are training a new contract: "assistant output is a JSON string literal". That is a *third* variable and contaminates the frozen ruler. Therefore either (a) discard B as currently specified, or (b) monkey-patch both load_corpus and the minimal encode/answer serialization path? But user says not change tracked trainer, only monkey-patch load_corpus. If monkey-patching encode is allowed? They said only换语料加载器, training loop/mask/loss/optimizer不动. encode is data preprocessing, not training loop. But they said "既然不许改被跟踪的训练器，我打算只猴补 load_corpus". We can rule: To make B meaningful, you need a dataloader-level transform that produces *same final tokenized examples* as if Dolly answer were raw assistant text. If you can't do that without touching encode, then B as "Dolly replay" is not implementable under current constraints. Do not accept JSON wrapping. Because JSON wrapping is not neutral; it changes target syntax and violates the "only variable = corpus" claim. The correct executable criterion: For every Dolly-derived training example, the assistant target token sequence must equal `encode(response_text) + eos`? Wait encode also tokenizes. Need know exact. The assistant segment should be raw response tokenized, not tokenized JSON string with quotes. If that cannot be achieved by only swapping load_corpus, then do not run B; write down blocker. Or run a different B: convert Dolly to MC-4 contract-shaped examples? But then not Dolly replay.

Need provide concrete detection: compute tokenized assistant target for a Dolly row; assert first token is not quote token and last not quote token? Actually tokenizer may include quotes. We can say: assert `detokenize(assistant_target_ids) == response` (maybe plus special tokens) not `json.dumps(response)`. If it fails, stop. Also if assistant target length > seq truncation? Need filter length before.

Also Q1 asks "Dolly 行该怎么进这个训练器？" Maybe propose: add Dolly as *prompt-only*? No, training requires answer. Could use "answer": response as a dict with a key? That changes. Or use Dolly as auxiliary NLL? But B arm is supervised replay. We need decide.

Maybe the best answer: **Q1: 不包 JSON；必须让 Dolly 的 assistant target 是原始 response 的 tokenized 序列。若只能猴补 load_corpus 且 encode 固定 json.dumps，则 B 不能按定义实现；要么停止，要么把 B 改名为 B'=“Dolly-as-JSON-string 回放”，并把它作为独立臂，不能与 C0 比“通用指令回放”。** 但用户要求可执行判据。 So final: Reject C2. JSON wrapping not acceptable. Need implement a `ReplayRow`? Wait can we monkey-patch `load_corpus` to return row with answer as a custom object that json.dumps serializes to raw? Let's investigate Python json.dumps behavior: It serializes `str` with quotes. For custom object, if not basic, raises TypeError unless default provided. It doesn't use `__json__`. Could return a subclass of str overriding `__repr__`? No. Could return a list? It serializes list. Could return a dict? object. Could return an object that is instance of str? json.dumps uses `isinstance(o, str)` and calls encoder. It doesn't call methods. So no.

Could monkey-patch `load_corpus` to return rows where answer is already a JSON string that when json.dumps'd yields raw? No. `json.dumps('"foo"')` -> `"\"foo\""`. So no.

Could monkey-patch `json.dumps` globally in run script? That is more than load_corpus but maybe not tracked file. If you monkey-patch `json.dumps` to pass through for a marker type, then training code unchanged. Is that allowed? It changes encoding behavior for Dolly only. But then it's a hack. Is it acceptable? It doesn't change tracked file. But "唯一变量=语料" still? It changes data preprocessing for replay rows, but that's necessary to represent raw text. As long as MC-4 rows unchanged, it's okay. Need mention. But if monkey-patching global json.dumps, risk affecting other code. Better wrap encode? But user said only load_corpus. We can rule: If you need raw assistant target, the minimal monkey-patch is not load_corpus alone; it's a data adapter that overrides answer serialization for replay rows. That is allowed only if it is explicit, hashed, and tested that MC-4 rows tokenize byte-identically to C0. If not, don't run.

Need Q2: Budget: keep steps vs keep MC-4 part unchanged. They measured steps formula. Add 58 Dolly rows -> 388 rows -> 72 steps (since (388*3)//16 = 72.75? Actually integer floor: 388*3=1164, //16=72). 61 steps corresponds rows 326-330. C0 330 rows 61 steps. A 330 rows 61. B if C0 330 + Dolly ~58 = 388 rows -> 72 steps, +18% steps? They say ~15% replay but step +16%. Need choose. User倾向 keep C0 330 + Dolly, accept confound. They ask: budget should保步数还是保MC-4部分不动？若都不保，第三条路。并明说 B赢能把多少归给回放 in step +16%既成事实.

We need decide. Key: If we change both rows composition and steps, cannot attribute. If keep steps equal (61) by reducing Dolly rows so total rows 326-330, then if B = C0 + Dolly, must remove 0-4 C0 rows to make room. If add 58 Dolly and keep total 330, need remove 58 C0 rows. That changes MC-4 part, so B vs C0 differs by +Dolly -58 MC4. Not good for isolating replay. If keep MC-4 part unchanged and add Dolly, steps increase. Then B vs C0 confounds replay with extra training steps/tokens. Which confound is worse? The purpose? "原配比 + ~15% 通用指令回放" implies same optimizer steps? "原配比" might mean MC-4 examples per epoch? They want add replay. If steps increase, model sees more gradient updates and more tokens. Could cause improvement even without replay. Need control for steps/tokens. Standard approach: Create a **step-matched control** (C0-extended) with same total rows/steps as B but no Dolly, by adding extra MC-4 rows? But extra MC-4 rows may alter mix. Or repeat C0 rows to fill to same steps? Repeating MC-4 rows also changes distribution and epochs. Could create C0' = C0 repeated/duplicated to 388 rows? But that changes MC-4 exposure. Better: B = C0 + Dolly, and control C0+ = C0 + generic non-replay filler? But no filler.

Third path: Run two controls: C0 (61 steps) and C0-long (72 steps, C0 rows + extra MC-4? or C0 repeated?) to isolate step effect. But if C0-long adds MC-4 rows, then B vs C0-long isolates Dolly substitution? Let's think.

We want estimate effect of adding ~15% Dolly replay to MC-4 training. If we hold total steps/tokens equal to B, control should have same total steps/tokens and same MC-4 rows as C0? Impossible because B has C0 + Dolly; to match total steps, control must add something non-Dolly. That something will also add training. Could be "C0 + padding" with masked tokens? If we can add Dolly rows but mask them in loss? That would match steps? Wait steps are based on rows count, not tokens? steps = (rows*3)//16. Training steps determined by dataset length? If we add rows with all labels masked? Loss maybe? But model still forward? If loss masked, no gradient? Maybe could add rows with answer masked? But then not replay. For step-match control, you could add Dolly prompts with labels ignored, so same rows/steps but no supervised replay. That isolates supervised replay tokens from additional steps. But if labels masked, loss zero? Training loop may still compute. This is a good third path: B = C0 + Dolly(supervised). Control C0+blank = C0 + same Dolly rows but with assistant labels masked (or answer replaced by empty? no, mask). Then step count, number of forward/backward steps, and prompts are identical; only difference is whether Dolly responses contribute to loss. But if loss zero for those rows, gradient maybe zero? The model still processes them but no supervised target. That isolates the supervised replay effect. However, does it match "generic instruction replay"? It measures the effect of *training on Dolly responses*, not merely seeing Dolly prompts. Good. But implementing masked Dolly rows may require modifying collator/mask? They said training loop/mask/loss not move. But could set answer to special ignored? Need know mask logic. If mask relies on prompt vs answer? Hmm.

Alternatively control C0 + Dolly with labels shuffled? No.

Third path: **step-matched ablation**: B = C0 + Dolly (supervised). Control B0 = C0 + Dolly with response replaced by empty string or constant, so same rows/steps but no useful replay. But empty answer may train model to output empty? If loss on empty eos? Still a target. Better mask. But if cannot mask without touching training loop, use answer as JSON of empty string? That trains empty. Not good.

Could run C0 at 72 steps by repeating 58 MC-4 rows (or adding held-out? no). Then compare B (C0 330 + 58 Dolly) vs C0-long (C0 330 + 58 repeats of MC-4 rows). Difference: Dolly vs repeated MC-4. This isolates *replay vs more MC-4*, not replay vs nothing. But if question is "should we add Dolly to existing C0?" then relevant control is C0-long. However, if C0-long improves due to more MC-4, then B may not. This is a proper active control. But it changes total steps and MC-4 exposure. The estimand becomes "effect of replacing 58 extra MC-4 repeats with 58 Dolly rows in a 388-row training set." Is that what §8.2 wants? Maybe "原配比 + ~15% 通用指令回放" means exactly that: add Dolly to original mix, not replace MC-4. If steps increase, the counterfactual is "same extra steps but with MC-4 repeats"? Not exactly.

The user's C3: keep C0 330 + Dolly, accept step/token increment as confound. Alternative: cut MC-4 to keep 330, B vs C0 changes two things. They ask which. We need rule. Given constraints, I'd say **neither C3's two options as stated; do not run B without a step/token-matched control**. The correct design: B1 = C0 + Dolly (supervised, ~58 rows). B0 = C0 + 58 rows of *same Dolly prompts but response labels masked* (or a fixed non-informative target) to match steps/forward compute but not supervised replay. Or if masking impossible, B0 = C0 + 58 MC-4 rows (from C0 or held-out? not held-out) to match steps and supervision. Then B vs B0 isolates Dolly replay at equal step/token budget. You can also include C0 as third arm to report total effect. Then B vs C0 is descriptive, not causal for replay. If B wins vs C0, cannot attribute to replay; if B does not beat B0, stop. This is third path.

Need discuss "B 赢的话，能把多少归给回放？" In step +16% fact, B vs C0 cannot identify replay. At most you can say total bundle. If you add B0 step-matched control, B vs B0 can attribute to replay under assumptions. Without B0, zero causal attribution to replay; any positive effect could be extra steps/tokens/epochs. If B wins but B0 also wins same, no replay. If B wins over B0, estimate replay effect under equal steps. We can say cannot quantify "how much" beyond this comparison; if no B0, don't claim.

Q3: General holdout. Options: (a) hold out summarization+information_extraction, compute NLL. (b) LLM judge pairwise. (c) no holdout. Need choose. Need consider constraints: no daily monitoring, no human, no silent degradation, no fake. We need pre-registered threshold shape if NLL. LLM judge adds moving part and scoring rubric; can be automated? But "LLM as judge" may be unreliable, needs pre-registration, maybe allowed? But they ask minimum shape. We need decide.

Given the goal: Prevent replay from only improving contract score. Dolly has free text; contract scorer unusable. We need generic instruction holdout. NLL on held-out Dolly categories is objective, cheap, pre-registerable, automatic. But it's a proxy. Is it valid? NLL measures likelihood of reference responses, not generation quality. It can improve by learning style/format, not capability. But it's a proxy. User worries proxy as anchor can双向错. However, for "not only刷契约分", NLL can show whether replay generalizes to held-out Dolly responses. It doesn't prove capability, but it's an observable guard. LLM judge measures generation, but introduces judge bias, prompt sensitivity, cost, and requires scoring rubric. Could use both? But need minimal.

Question: "若选 ⒜（NLL），请给预注册的阈值形状（什么叫下降不超噪声）；若选 ⒝，请给评分口径的最小可用形状；⛔ 若你认为本轮该 ⒞，直接说。"

We need decide. I think choose ⒜ NLL on held-out Dolly categories summarization+information_extraction, because it's objective and can be automated. Need give threshold shape. "下降不超噪声" - define noise. Need pre-register threshold. Could compute NLL on held-out rows for C0 and B. But C0 never trained on Dolly, B trained on other Dolly rows. Held-out by category to avoid same examples? Need split Dolly: reserve e.g. 20% stratified by category for holdout; use rest for replay. But user already has full Dolly. Need pre-register split. For summarization+information_extraction? They mention doc点名的那两类. Wait C4 candidate ⒜: 留出 summarization+information_extraction（doc 点名的那两类），在这些 held-out 行上算 NLL. But if we hold out entire categories, then replay doesn't include them, so B is trained on other Dolly categories. Then NLL on held-out categories measures cross-category generalization. That's good: if replay only helps trained categories, not generic. But if we hold out summarization+info_extraction, B lacks those capabilities from Dolly. Is that intended? "通用指令 holdout（防回放只刷契约分）" yes, holdout should not be in replay. Use all other Dolly categories for replay. Then NLL on held-out categories. But Dolly answers free text, NLL of response tokens given prompt. Need compare B vs C0? C0 has no Dolly training, so any Dolly NLL improvement might be due to general language modeling? But C0 trained on MC-4, not Dolly. We need control for extra steps. Again B0 step-matched control. The holdout NLL should compare B vs B0 (step-matched control) to isolate Dolly replay effect. If no B0, compare B vs C0 confounded. So Q3 ties to Q2.

Threshold shape for NLL: We need define non-inferiority vs improvement. "什么叫下降不超噪声". They want if NLL doesn't degrade beyond noise. We can pre-register a non-inferiority margin based on seed variability. Use 5 seeds. Compute per-seed mean NLL on held-out set. Let Δ = NLL_B - NLL_control (positive = worse). We want B not worse than control? Or B should improve? The purpose is guard: if B's generic holdout NLL is worse, then replay hurt generic. So pre-register: non-inferiority margin δ_NLL = max(0.05 nats/token, 1.5 * SD of seed-paired differences under C0? But cannot compute before? We can pre-register a fixed number. Need not "看情况". Could define using a calibration run? But must be before B readings. We have C0/A? We can estimate noise from C0 vs A? But not for NLL. Maybe use bootstrap CI. "下降不超噪声" can be: compute 95% CI of paired difference across 5 seeds. If upper bound of Δ < 0.05 nats/token, declare non-inferior. But if CI wide, not good. Also require point estimate not worse than +0.02? Need robust.

Maybe better: Pre-register **TOST non-inferiority**: For held-out NLL, compare B vs step-matched control. Margin δ_NLL = 0.05 nats/token (or 2.5% relative). If 95% CI upper bound for Δ (B - control) < +0.05, generic NLL not degraded. If CI upper bound > +0.05, veto/stop. If B improves (upper < 0), okay but not primary. Also use paired by seed and by row? Need account for seed. Compute per seed mean NLL over held-out rows. Paired differences. With n=5, t CI? Use t_{0.95,4}=2.132. CI = mean ± 2.132*SE. Or bootstrap over rows within seed? For pre-reg, simple: per-seed mean, paired t CI. Need also row-level bootstrap? But n=5 seeds only. Could use mixed bootstrap but complex. Minimal: paired t. Threshold fixed.

What is noise? They ask "什么叫下降不超噪声". We can define noise as seed-paired SD. But if we set margin based on observed SD, that's post hoc. Better pre-register margin: δ_NLL = 0.05 nats/token. Justify: 0.05 nats/token corresponds ~5% perplexity? Actually exp(0.05)=1.051, 5% perplexity. For median response length ~? NLL per token. 0.05 is small. Could choose 0.02? Need not arbitrary? We can say since no prior, use a *hard non-inferiority margin* of 0.05 nats/token, and additionally require upper bound of 95% CI < margin. But if CI is too wide, it won't pass, which is conservative. The margin is not noise; it's the smallest meaningful degradation. To call "不超噪声", maybe use CI including zero. But "not worse than noise" means upper bound of CI < 0? Actually if 95% CI of Δ includes 0 and is within ±0.05, we can't say degradation beyond noise. But for guard, we want not fail if CI includes 0. So: pre-register two numbers: δ_practical=0.05 nats/token; δ_noise = 2*SD of seed differences? But that's observed. Hmm.

Maybe define: "下降不超噪声" = the 95% CI upper bound of B−control NLL difference is below +0.05 nats/token. That's a non-inferiority test. If upper bound > +0.05, holdout veto. If upper bound < -0.05, improvement. If between, inconclusive but not veto? The user wants threshold shape. We can say: pre-register δ=0.05; if Δ_upper ≥ δ => stop/fail. If Δ_upper < δ and Δ_point ≤ 0 => pass. If Δ_point > 0 but Δ_upper < δ => weak pass? To avoid "half fix", maybe require both: point estimate ≤ +0.02 and upper < +0.05. But that's two thresholds. Hmm.

Also need holdout split: Use all summarization+information_extraction as held-out? That's 1188+1506=2694 rows, huge. Replay uses remaining 12317 rows. ~15% of 330 = 50 rows. Wait replay rows count ~58, from Dolly. If we hold out two categories, replay pool still large. But 58 rows is tiny. We can select replay rows stratified from non-heldout categories. Holdout NLL on all heldout rows (2694) may be expensive but okay. But if B trained on other categories, NLL on heldout categories might not improve much. That's okay. But if we only use 58 replay rows, effect tiny. Need maybe more? B wanted ~15% of 330 = 50. So yes.

But wait Dolly response lengths: max 26018, seq=1024. encode drops answer > seq. Need filter Dolly rows to those that fit in seq before sampling. Must do before splitting. Also if we hold out summarization+information_extraction, some have context and long answers; many may be dropped. Need count. The user has 4467 with context. Summarization/info extraction likely context. Need ensure enough heldout rows after length filter. If too few, holdout noisy. Need pre-register minimum: require ≥200 held-out rows after filtering and ≥50 per category? Else no NLL? We can state.

But also NLL computation: Need implement evaluation that uses same encode? Since encode json.dumps answer, for Dolly NLL if we use raw text, we need a custom eval that tokenizes prompt and response raw, applies same loss mask. If evaluation uses encode, it would compute NLL of JSON string, not raw. Need define. We can monkey-patch or write separate eval. The holdout must be computed with the same target representation as replay. If replay uses raw response, holdout NLL must be raw response NLL. If replay uses JSON-wrapped, holdout NLL of JSON-wrapped is meaningless. So Q1 decision affects Q3.

Q4: Multiple comparisons. Same 5 seeds for second contrast B vs C0. Does it count? Yes, family-wise error if you already tested C0 vs A and now B vs C0 on same seeds and same endpoints. Need correction now. Options: pre-register a hierarchical gate: B vs C0 only tested if C0 vs A was not? But already done. They want防"第二发子弹". Need give correction. Could use Bonferroni: adjust δ_min? Wait δ_min=1.5pp non-inferiority? Actually C0 vs A was non-inferiority? They judged不可区分 with Δmacro=+0.91pp, CI upper +1.71, δ_min=1.5pp => CI crossed? Wait "未跨过" means A not inferior? Let's parse: C0 vs A compared, Δmacro +0.91pp (A-C0?), 95%CI [0.10,1.71], δ_min=1.5pp ⇒ 未跨过; no subclass veto. They concluded不可区分. It sounds non-inferiority: if lower bound > -δ_min? Here CI [0.10,1.71] entirely >? δ_min=1.5? Hmm. Maybe they require lower bound > -δ_min, so A not worse than C0 by more than 1.5pp. +0.91 means A slightly better. Anyway.

Now B vs C0. Same seeds. If we test multiple arms against common control, alpha inflation. Need correction. Could split seeds into discovery/validation. Since 5 seeds used for C0 vs A. To avoid second bullet, use **fresh seeds** for B vs C0? But C0 already run on 5 seeds. To compare B vs C0 with fresh seeds, need run C0 again on same fresh seeds. That's possible: use a new pre-registered seed set for B and C0 (same new 5 seeds). This avoids reusing same seed outcomes? But C0 is same code, can rerun. Then B vs C0 is a new family. However if we use same task distribution and same endpoints, it's still multiple comparisons across experiments? If pre-registered as a separate family with fresh seeds, FWER across the whole program still inflated. But at least not "second shot" on same noise. We can also use a **gatekeeping** procedure: B can only be declared positive if it beats a Bonferroni-adjusted threshold or if it replicates on held-out seeds. Since user asks "现在就能写死". We can propose: For B vs C0, use new seed set {5 seeds not used in C0/A}, rerun C0 on those seeds. Pre-register δ_min=1.5pp unchanged? But multiple comparisons across B vs C0 and C0 vs A? If separate seed sets, the tests are independent under seed randomness? Not fully because same code/data, but noise independent. Family-wise across two tests: Bonferroni α=0.05/2 => 97.5% CI instead of 95%. But δ_min is non-inferiority margin? They want threshold adjust. Could require 97.5% CI lower bound > -δ_min? Wait for B winning, maybe superiority? Let's infer.

C0 vs A: They used Δmacro=+0.91pp, 95%CI=[+0.10,+1.71], δ_min=1.5pp ⇒ 未跨过; no subclass veto. They concluded不可区分. That suggests A was intended to match C0 within δ_min? Actually if Δ=A-C0, +0.91, CI upper 1.71. δ_min=1.5. If criterion was non-inferiority: lower bound > -1.5, yes CI lower 0.10 > -1.5, so not inferior. But "未跨过" maybe means not crossed δ_min to be superior? If they wanted A > C0 by 1.5, upper 1.71 crossed 1.5? But they said未跨过? Hmm. Maybe "未跨过" means CI did not cross δ_min? Wait upper 1.71 > 1.5, so it crossed. Unless δ_min=1.5 and CI [0.10,1.71] includes? It is above 1.5 at upper. "未跨过" could mean lower bound did not cross? Unclear.

Let's not dwell. Q4: If same 5 seeds and same thresholds, yes it's multiple comparison. Need correction now. Simplest: **Use a new pre-registered set of 5 seeds for B vs C0, and rerun C0 on those seeds. Do not use C0-A seeds for B's confirmatory contrast.** If cannot rerun C0, then B vs C0 on old seeds is exploratory only; no confirmatory claim. For confirmatory, require an independent seed set. Additionally, if you keep old seeds, apply Bonferroni: use 97.5% CI and raise δ? Actually for superiority, adjust alpha to 0.025; for non-inferiority, maybe need 97.5% CI. But δ_min remains 1.5pp; using 97.5% CI widens, making harder. Or raise δ_min to 1.5*(1+?)? No, non-inferiority margin shouldn't be adjusted? We can say: If forced to reuse, pre-register a **Bonferroni-corrected alpha=0.025 one-sided** and a **hard gate**: B must beat C0 on the macro endpoint with 97.5% CI lower bound > 0 (or > -δ_min depending direction) AND no subclass veto. But that doesn't fully prevent second shot. Better: fresh seeds.

Also endpoints: same 5 seeds, same endpoints, same threshold. The probability of at least one false positive across C0-A and B-C0 is inflated. Since C0-A already passed/failed? It was不可区分. B is second. If B tests multiple subclass endpoints too, more. Need pre-register hierarchical: first primary macro, then subclasses only if primary passes. They mention subclass veto 4题. Already likely. We can say: Use **gatekeeping**: B vs C0 primary macro at α=0.025 one-sided (or 97.5% CI). Subclass veto only as AND gate, not a separate chance to declare success. If any subclass degeneration >? It can only veto, not promote. That controls.

Q5: What observation would prove doing B is wrong? Need observable signals to stop early. They ask: "什么观察能证明我这次做 B 这件事本身是错的？给可观测信号（可据此提前停手）。" We need provide pre-registered stop signals. Could be:
- Data provenance: cannot verify Dolly hash via independent path; if hash cannot be verified, B is not admissible? But they already have mirror only. Is that enough to stop? They said hash only mirror self-report, no second independent path. For auditability, maybe yes: if you cannot verify dataset integrity, any conclusion is unverifiable. But they can still run? The constraint "不许造数". If data source unverifiable, B's external validity weak. Could stop? Maybe too strong. But Q5 asks what observation proves B itself wrong. We can say: if after Q1 adapter test, Dolly rows cannot be represented as raw response without touching tracked files, then B as specified is impossible. That's already known? They can monkey-patch. Another: if Dolly replay examples are JSON-wrapped, then B is not testing generic instruction replay; stop/rename. But they ask observable signals to stop early.

Potential stop signals:
1. **Representation failure**: The Dolly rows' assistant target detokenizes to JSON string literal (starts/ends with quote, escaped newlines) instead of raw response. Then the intervention is not "generic instruction replay"; it is "JSON-string output training". Stop B.
2. **Budget impossibility**: If to keep MC-4 part unchanged, added Dolly rows force steps from 61 to 72; and you have no step-matched control. If you cannot run a step-matched control (masked or MC-4 repeat), then B cannot answer causal question. Stop/relabel.
3. **Holdout not automatable**: If NLL on held-out Dolly categories cannot be computed by an automated script before any B readings, then there is no guard against contract-only overfitting. Stop until implemented.
4. **Contamination/overlap**: If Dolly rows overlap with MC-4 tasks or eval tasks? Need check. If any Dolly prompt/response matches MC-4 eval? Dolly likely not. But if Dolly contains tool-call-like examples? Need detect. If Dolly replay rows leak evaluation contracts or contain the four contract types? Actually Dolly types not in CONTRACTS. But if any Dolly row has criteria/input/type? No. Could still have questions similar to MC-4? Unlikely.
5. **Token filtering drops too many**: If after length filtering, the available Dolly rows for chosen categories are too few or biased (e.g., summarization/info_extraction mostly dropped, leaving only open_qa/creative). Then B is not "generic instruction replay"; it's a narrow slice. Stop or redefine.
6. **Pre-registration not frozen**: If plan not hashed before B readings. Stop.
7. **Multiple comparison unresolved**: If using same seeds without correction/fresh seeds. Stop.
8. **Early performance signal**: If B's held-out NLL is worse than control by > δ_NLL at first checkpoint? But they said no天天盯. We can define automated stop after run. "提前停手" maybe at design stage.

But Q5 specifically: "什么观察能证明我这次做 B 这件事本身是错的？" Meaning what would falsify the premise that B is a good experiment. We can say: if the B arm's only difference from C0 is not Dolly replay but JSON-wrapping + step increase + MC-4 composition changes, then B is not an experiment; it's an unidentifiable bundle. Observable: diff of tokenized datasets shows three simultaneous changes. Stop. To be concrete: Compute a "diff manifest" between C0 and B: rows_count, steps, label_tokens, assistant-target format, prompt distribution. If >1 of these change, B as designed is dead. Since you already know steps and label tokens change, and JSON wrapping changes format, that's already >1. Therefore as currently planned, B is wrong; you need B0 control or rename. That's a strong answer.

Need structure final:逐条 Q1-Q5 with verdicts. We need be decisive, not顺着. Use Chinese. Mention constraints. We can include executable criteria, thresholds. Need not overly long but enough. Desired oververbosity 5. But need detailed.

Let's plan final answer.

Start with a short "总判" maybe: 这次 B 不能按 C1+C2+C3 原样跑。至少 Q1 的 JSON 包装不可接受；Q2 无 step-matched control 不可归因；Q3 选 NLL 但必须绑定 B0；Q4 算多重比较，用新 seed 或 Bonferroni；Q5 有硬停信号。

Then Q1:
- Verdict: 不接受 JSON 包。Dolly 行必须让 assistant target 是原始 response tokenized，不能是 `json.dumps(response)`。
- Why: JSON包装不是"散文 vs 契约"的中性选择；它教的是第三个输出语法：引号包裹的 JSON 字符串。会污染冻结尺子，且 B vs C0 同时变语料+目标格式。
- Executable: 写 `assert_raw_replay()`:
  - For a sampled Dolly row, build the exact training example for B.
  - Detokenize assistant-label span (or the target part) with tokenizer.
  - Assert `decoded == row["response"]` (allow EOS/special maybe strip) and not `decoded == json.dumps(row["response"], ensure_ascii=False)`.
  - Also assert no leading `"`/trailing `"` as JSON string literal? Better detokenize equality.
  - If using load_corpus-only and encode fixed, this assertion fails. Then either stop, or add a minimal monkey-patch to the data adapter that overrides answer serialization for replay rows. The patch must be explicit, hashed, and MC-4 rows must tokenize byte-identical to C0. If you can't do that, don't run B.
- Also: prompt for Dolly should be its raw instruction/context; do not pass build_prompt. That's fine. But answer raw.
- What about if you decide to test JSON wrapping? Then rename B' and pre-register separate; cannot claim generic replay.

Q2:
- Verdict: 保步数 or 保 MC-4 不动 both bad? Actually user asks which. We say: **保 MC-4 部分不动 + 加 Dolly 是唯一与"加回放"定义一致的；但它单独跑不能归因**。需要第三路：加 step-matched control B0.
- Explain: If keep steps equal by cutting MC-4, B vs C0 changes both replay and MC-4 mix. If keep MC-4 unchanged and add Dolly, steps/tokens increase. So no single B vs C0 causal. Third path: B = C0 + Dolly (raw, filtered). B0 = C0 + same number of Dolly rows but **labels masked** (ideal) or same number of extra MC-4 rows (less ideal but executable). Then B vs B0 at equal steps/tokens isolates supervised Dolly replay. C0 is used for descriptive total effect.
- If cannot implement B0 masking without touching tracked trainer, then use B0 = C0 + 58 MC-4 rows (from C0, repeat? Need be careful; repeating C0 rows changes epochs but same distribution). But if B0 uses extra MC-4, B vs B0 isolates Dolly vs extra MC-4. That's a valid active control for "is Dolly better than more MC-4?" But not "effect of adding Dolly vs nothing at same steps". If the question is "should we add Dolly?", B0 with extra MC-4 is the right counterfactual. But if extra MC-4 rows are repeats, might overfit. Could use held-out MC-4? No, can't train on eval. Could use augmentation? Not available. Masked prompts is clean. We can say prefer masked.
- How many rows? Need compute exactly: C0 rows=330. To get ~15% replay, add `round(330*0.15)=50`? User says ~58 rows because steps? Wait 58/330=17.6%. Why 58? They said 加 ~58 行 ⇒ (388*3)//16=72. If want 15% of 388? 15% of total = 58.2. So B total 388, Dolly 58. That's 58/330=17.6% extra. If "原配比 + ~15% 通用指令回放" maybe 15% of total. So Dolly rows = 58. Use 58. B0 same 58 rows masked. Steps 72. Label tokens increase by Dolly response tokens. Need compute. 
- Attribution: If B vs C0 only, with steps +16%, **zero causal attribution to replay**. You can say "B bundle (C0 + Dolly + extra steps/tokens) beat C0 by X" or not. If B wins vs B0, you can attribute to supervised Dolly replay under equal step/token budget. If B ties B0, any gain is extra steps/MC4. If B loses B0, replay hurt. The exact share cannot be decomposed without more arms; you can report incremental effect vs B0.

Q3:
- Verdict: Choose ⒜ NLL, not LLM judge, not none. But it must compare B vs B0, not B vs C0, and must be automated/pre-registered.
- Holdout: Use summarization + information_extraction as held-out categories. Exclude them from replay. Use remaining Dolly categories for replay sampling. Filter length first (fits seq=1024 after raw answer encoding). Require min heldout count e.g. ≥300 rows total and ≥100 per category after filter; else stop/redefine. Sample replay stratified to match Dolly category proportions? If categories held out, proportions shift. Just stratify across remaining categories.
- NLL computation: For each heldout row, compute token-level NLL of raw response tokens conditioned on raw prompt, using same tokenizer/model, same position/mask as training (only answer tokens contribute). Average NLL per token. For each seed, compute mean. Compare paired seeds B vs B0 (or B vs C0 if no B0, but then confounded).
- Pre-registered threshold shape: Let Δ = NLL_B - NLL_B0 (positive = worse). Primary guard: non-inferiority margin δ_NLL = 0.05 nats/token. Pre-register:
  - Compute per-seed mean NLL over heldout rows.
  - Paired across 5 seeds: mean Δ, 95% CI (t with df=4, t=2.132) or bootstrap by seed.
  - Pass guard iff upper bound of 95% CI < +0.05 nats/token. Veto/stop if upper bound ≥ +0.05.
  - Additionally, if point estimate Δ > +0.02 and lower bound > 0? Hmm. To avoid weak pass, maybe two-tier: "pass" requires upper < +0.05; "warning" if point > 0.02. But the question asks "什么叫下降不超噪声". I can define: "下降不超噪声" = 95% CI upper bound < δ_NLL. δ_NLL fixed at 0.05. Noise is quantified by the seed-paired CI; not by observed SD as a threshold. This is pre-registered and conservative.
  - If you want tighter: use δ_NLL = 0.02 nats/token. Which is better? 0.05 nats/token ~5% perplexity. Is that too loose? Maybe. For a guard against degradation, 5% perplexity is meaningful. Could set 0.03. Let's choose 0.05 and explain. But maybe "下降不超噪声" means if CI includes 0? Hmm.
  - Also require no category-level veto: neither summarization nor info_extraction category mean Δ upper bound ≥ +0.10 nats/token? Could add subclass veto analogous to 4题. But overcomplicate. Maybe mention if one category degrades >0.10, veto. But user wants threshold shape. We can give primary and category guard.
- If cannot compute NLL before B readings, stop.

Q3 if they insisted ⒝? We can mention LLM judge is reject because it adds moving part; not needed. ⒞ no holdout is not acceptable because then B can only be judged by contract score, exactly the failure mode. So choose ⒜.

Q4:
- Verdict: Yes, same 5 seeds + same endpoints + same thresholds = multiple comparison / second shot. If you reuse, alpha inflation and "second bullet".
- Correction now:
  - Preferred: Pre-register a **new seed set** for B vs C0, and rerun C0 on those same new seeds. B's confirmatory test lives in a new family; do not use C0/A seeds for B. If C0 rerun cost high, then B vs old C0 is exploratory only, no confirmatory claim.
  - If you must reuse old seeds: Bonferroni within the planned family. Since C0 vs A already used one shot, B vs C0 is second. Use one-sided α=0.025 (97.5% CI) for B vs C0 primary. For non-inferiority, the 97.5% CI must clear δ_min? Wait if B is supposed to beat C0? Need specify. The user's plan: B needs frozen plan baseline=C0, treat=B, same δ_min=1.5pp / subclass veto. Likely they test B non-inferior/superior? They want B vs C0. "B 赢的话..." suggests B might be better. The criterion maybe B not worse? Actually §8.2 three arms: C0 original, A rebalanced to ruler, B original + ~15% replay. They already judged C0 vs A不可区分. User点名跑 B. Maybe they want B to see if replay improves? They ask "B 赢的话，能把多少归给回放". So B is treatment. Need pre-register B vs C0. The threshold δ_min=1.5pp / subclass veto 4题. For superiority, δ_min might be minimum meaningful improvement? If Δmacro=B-C0, require lower bound of 95% CI > δ_min? Wait C0 vs A Δmacro=+0.91, CI [0.10,1.71], δ_min=1.5 ⇒ 未跨过. If δ_min=1.5, lower bound 0.10 <1.5, so not superior. They said不可区分. So yes, to declare B better, lower bound > δ_min? Or maybe upper < δ_min? If Δ=+0.91 and CI upper 1.71, if δ_min=1.5, upper crosses, so not equivalent. Hmm.

Let's parse: "C0 vs A 已于 ... 判完 ⇒ 【不可区分】（Δmacro=+0.91pp · 95%CI=[+0.10,+1.71] · δ_min=1.5pp ⇒ 未跨过；无子类否决）." If δ_min=1.5, and CI [0.10,1.71], the CI crosses 1.5? Actually it includes values below and above? Lower 0.10 <1.5, upper 1.71 >1.5. So if criterion is "CI entirely > δ_min" for superiority, it fails because lower <1.5. If criterion is "CI entirely within [-δ_min, +δ_min]" for equivalence, it fails because upper >1.5. They call不可区分 maybe means not superior? "未跨过" maybe means did not cross δ_min threshold for superiority. So yes, B vs C0 likely requires lower bound > δ_min? Wait if δ_min=1.5pp is minimum improvement to care, then to declare B beats C0, need 95% CI lower bound > 1.5pp. But their C0 vs A: Δ=+0.91, lower 0.10, so not. They concluded不可区分 (not better). So B vs C0 confirmatory would require lower bound > δ_min. That's a high bar. 
  - If Bonferroni, use 97.5% CI lower bound > δ_min (or α=0.025 one-sided). Or if δ_min is non-inferiority margin, different. We can phrase generically: use the same direction but 97.5% CI and keep δ_min=1.5pp; do not loosen δ_min. This makes it harder, not easier. For subclass veto, keep as AND gate.
  - Also: pre-register B vs B0 as primary for replay attribution? Actually Q4 about B vs C0. If B vs C0 is second comparison, adjust. But if we add B0, that's third arm. Multiple comparisons more. Need pre-register family: C0 vs A already complete; B vs C0 and B vs B0? To avoid inflation, define primary contrast B vs B0 (replay effect) and secondary B vs C0 (total bundle). Or if B vs C0 is the confirmatory, then adjust. We can say: If you run B0, the primary replay test is B vs B0; B vs C0 is secondary descriptive. Use Bonferroni for two new contrasts? Maybe.
  - Fresh seeds solves if rerun C0 and B0 on new seeds. Then B vs C0 in new family is still one confirmatory test. But B vs B0 also same seeds; that's two tests. Use hierarchical gate: B vs B0 must pass for B vs C0 to be interpreted as replay. Or adjust. Need not overcomplicate.

Q5:
- List observable stop signals. We can format as "如果看到以下任一，停手/重设计".
1. Q1 assertion fails: assistant target is JSON string, not raw response. Stop.
2. Diff manifest shows B vs C0 changes more than one thing: rows/steps/label_tokens/target_format. Since currently it changes steps + target format, stop. (This is key: proves B as planned wrong.)
3. No step-matched control B0 implemented and hashed before B readings. Stop.
4. Dolly holdout cannot be computed automatically; or heldout counts after seq filter < pre-registered minimum. Stop.
5. Pre-registration not frozen before B run; or same old seeds without correction. Stop.
6. Data provenance: no independent verification of Dolly hash. This doesn't necessarily prove B wrong, but if auditability required, stop. We can mention: if the only copy is mirror and hash is self-reported, you cannot rule out dataset substitution; any positive result is unverifiable. But maybe too strict. They said "hash只是镜像自述，我没有第二条独立通路核它". For a research experiment, maybe acceptable but note. Q5 asks what observation proves B itself wrong. This is not about B design but data. Could include as a hard provenance stop if the protocol demands independent hash. But they might not want to stop due to that. Hmm.
7. If Dolly filter leaves no meaningful generic diversity: after length filtering and excluding heldout categories, the replay set is dominated by one category (e.g., open_qa >80%). Then B is not "通用指令回放"; stop/redefine.
8. If B's early (pre-registered at first checkpoint) heldout NLL is worse than B0 by >0.10 nats/token? But they don't want天天盯. Could set an automated early-stop after run? Actually "提前停手" could be after a quick pilot? They said no daily monitoring. We can say no mid-run peeking; only design-time signals. But if you must, one pre-registered checkpoint after X steps with automatic rule. But maybe not needed. The question wants observable signals to stop. We can include design-time signals, not performance peeking.

Need also address "可见的阈值会被优化掉". We should be careful not to give thresholds that can be gamed? But pre-registration prevents. We can mention: thresholds must be in hashed plan before any B readings.

Need maybe discuss "代理量当锚点会双向错". For NLL, acknowledge it's a proxy; use as guard/veto only, not as primary success. It can veto, but cannot prove capability. The primary remains MC-4 contract score. The NLL guard only prevents "only刷契约分". That aligns with "代理量当锚点会双向错": don't let NLL replace main endpoint; use as guard.

Need discuss "半个修复比没有修复更误导": If we only fix JSON but not step control, it's half fix. So need all.

Need maybe mention "判据的粒度不得粗于事实的粒度": Steps formula exact; if you add 58 rows, steps=72. So cannot claim step equal. Need write confound at same granularity.

Let's think deeper about Q1 implementation. Is it possible to monkey-patch load_corpus only to produce raw text? Suppose load_corpus returns rows with keys prompt, answer. encode does json.dumps(row["answer"]). If we set row["answer"] to a string that is already a JSON object? No. If we set answer to a dict `{"text": response}` then encode outputs `{"text": "..."}`. Model learns to output JSON object with text key. That's also not raw. If we set answer to a list of tokens? outputs JSON array. Not raw. So only way is to patch encode or json.dumps. The user said "只猴补 load_corpus" but also "训练循环/遮罩/loss/优化器逐字不动". encode is part of data loading? It may be in trainer. If they patch `json.dumps` globally, training loop unchanged. But is that acceptable? We can propose a minimal adapter: In `run_seed_replay.py`, wrap `mc4_qlora_train.encode` or monkey-patch `json.dumps` with a guard: if `row` is `ReplayRow`, return raw string. But encode calls `json.dumps(row["answer"])` not row. We can make `row["answer"]` a subclass of `str` with a marker, and monkey-patch `json.dumps` to check `isinstance(obj, RawReplayText)` and return `obj` (without quotes). But then `encode` expects string? It will use the result as answer text. This works. But it changes global json.dumps. Must ensure only during data loading. Alternatively monkey-patch `mc4_qlora_train.encode` to handle replay rows, but that's touching encode behavior. Is that "training loop"? No, encode is preprocessing. But user said only load_corpus. We can rule: To keep only-variable claim, you need an explicit **data serialization adapter**. It is allowed only if:
  - It is in run script, not tracked trainer.
  - It is hashed.
  - It only affects rows with a replay marker.
  - It is tested: MC-4 rows tokenized exactly equal to C0 (hash of input_ids/labels for all 330 rows).
  - It is tested: Dolly rows' assistant label detokenizes to raw response.
If you insist on load_corpus-only, B is not implementable. So answer Q1: either do raw adapter or don't run.

What about Dolly prompts? The training example structure likely has `prompt` and `answer`. For Dolly, prompt should include instruction and context. Dolly JSONL has `instruction`, `context`, `response`, `category`. Need format prompt: e.g., `instruction\n\ncontext`? But if we want generic instruction, we should use Dolly's original instruction/context as prompt, maybe with a minimal template? The user says "Dolly 行的 prompt 直接给（不再过 build_prompt）". But what exactly? If we just concatenate instruction+context, that's a choice. Is it a variable? Yes. Need pre-register. To avoid extra variable, use Dolly's standard format? Dolly-15k is for instruction tuning. Common format: `### Instruction:\n{instruction}\n\n### Context:\n{context}\n\n### Response:\n`? But the trainer likely expects prompt string. If we use a template, that's extra. But any prompt formatting is necessary. Could use `instruction` + (context if present) with newline. Need pre-register. The user didn't ask specifically, but Q1 "Dolly 行该怎么进这个训练器" includes prompt. We should specify: Use a single pre-registered template, same for all Dolly rows, e.g., if context empty: `instruction`; else `instruction + "\n\n" + context`. Do not add contract strings. This is a third variable? Actually it's part of replay definition. Must be hashed. But the main issue is answer. We can mention.

Also length filtering: Dolly response > seq=1024 will be dropped. Need filter before sampling. But if we filter based on answer length, we are selecting shorter responses. This biases replay. Must pre-register filter: only rows where raw tokenized prompt+response+EOS ≤1024 (or answer ≤1024? The encode drops answer > seq? It says "答案本身超 seq=1024 的样本会被丢弃（返回 None）". Actually if answer itself >1024, dropped. If prompt+answer >1024? Maybe truncation? Need not. We should filter to those that the trainer would keep. Then sample 58 from eligible. This changes Dolly distribution (drops long responses). Must record counts and category proportions. If too many dropped, B is not "Dolly-15k replay" but "short Dolly replay". This is observable. Could be Q5 signal.

Need think about Q2 step formula. They measured steps = (rows*3)//16. C0 rows=330 -> 61. B total 388 -> 72. If we add 58 rows, step +11 (18%). Token increment: label_tok increase by Dolly answer tokens. Need compute. If we use B0 masked, steps same 72, but label_tok for B0? If masked, label_tok maybe 0 for those rows. Then B vs B0 differs in label_tok too. But steps same. If we use B0 with extra MC-4, label_tok also increases. To isolate Dolly replay, we want same steps and same label token count? Actually B has Dolly label tokens; B0 masked has no label tokens for those rows. So B has more supervised tokens. That's part of replay. If we want isolate replay, that's fine. But if we want control for extra forward compute, B0 masked matches forward steps but not label tokens. The effect of replay includes extra supervised tokens. If we want control for extra supervised tokens, B0 with extra MC-4 matches label token count? Not exactly. But the intervention is "add Dolly replay", which includes both extra steps and extra supervised tokens. The question is whether adding Dolly replay to C0 improves. If B0 masked matches steps but not supervised tokens, B vs B0 isolates the addition of supervised Dolly tokens (at same steps). That seems relevant. If B0 with extra MC-4 matches supervised token count approximately, B vs B0 isolates Dolly vs MC-4. Both are useful. Which is better? The user's concern is step/token confound. They want know if B wins, how much归给回放. To attribute to "replay" vs "extra training", B0 masked controls for extra steps but not extra supervised tokens. But extra supervised tokens are part of replay. To separate "extra steps" from "extra supervised tokens", need B0 masked vs C0. But B vs B0 tells if Dolly targets help beyond just seeing prompts. That's probably the right causal contrast for "generic instruction replay" (supervised response replay). Extra steps without labels (masked) may still change model? If loss is zero for those rows, forward pass but no gradient? If loss masked, no gradient from those rows, so model updates only from C0 rows. But training loop still runs 72 steps: first 61? Actually if dataset has 388 rows, each epoch? Wait steps formula (rows*3)//16. If we add masked rows, each step batches 16 rows. Some batches contain C0 and masked Dolly. Gradients from C0 rows averaged over batch; masked rows contribute zero loss but may affect batch composition. The number of gradient updates from C0 rows per epoch? With 330 C0 + 58 masked, each epoch has 388 rows. C0 rows are spread across 72 steps instead of 61. Over 3 epochs, C0 rows still seen 3 times, but in more batches. So C0 gradient updates are 72 steps, but some steps have fewer C0 rows. The total C0 tokens same, but number of optimizer steps increases from 61 to 72. This is a confound: extra steps even with masked rows. To control for extra steps while keeping C0 token count same, you'd need to pad batches? Not trivial. If B0 = C0 + 58 extra MC-4 rows, total MC-4 rows = 388, steps 72, label tokens increase. Then B vs B0: same steps, same row count, similar supervised token count, difference is Dolly vs extra MC-4. This controls for extra steps and extra supervised tokens (assuming MC-4 label tokens similar). That might be the best executable control without modifying trainer. It asks: compare adding Dolly to adding more of the same MC-4. If B beats C0 but not B0, then Dolly doesn't help beyond more MC-4. If B beats B0, Dolly helps beyond more MC-4. This is a proper active control. But if extra MC-4 rows are repeats of C0, it's not a true "more data" but "more exposure". Still, it matches steps/tokens. If we have extra MC-4 rows outside C0? MC-4 has 330 rows? Maybe the full dataset is larger? They use 330 rows. If there are held-out MC-4? Not for training. Could sample more from same distribution? If not, repeat. Repeating may cause overfitting, making B look better. But if B beats repeated MC-4, that's meaningful. If B loses, inconclusive? Hmm.

Alternative B0 = C0 + 58 Dolly rows with **shuffled responses**? That controls for format and steps, but not semantic. B vs B0 isolates semantic alignment. But if shuffled responses come from other Dolly rows, it's still generic text. That might be better than masked: same label token count, same format, same steps; only difference is whether response matches prompt. This isolates "instruction-following" from "extra language modeling". But if you shuffle responses, model learns mismatched pairs, could harm. But as a control, it's valid. B vs B0 = correct response vs mismatched response. That's a strong control. However, it introduces a weird training signal. But for causal attribution to instruction-following, it's good. But implementing shuffle is easy. Yet if B beats shuffled, it's due to correct pairing. If B doesn't, then Dolly replay is just extra tokens. This is an active control. But maybe too complex.

The user's C3 only considered two options. We can propose third: **step/token-matched active control** B0 = C0 + 58 Dolly rows with responses replaced by a length-matched non-answer (e.g., shuffle responses within category) OR extra MC-4 rows. The choice depends on what you want to isolate. To answer "does replay help beyond extra steps?", B0 should match steps and tokens. Shuffled Dolly matches format and length. Extra MC-4 matches steps/tokens but not format. Since the intervention includes format (raw prose), shuffled Dolly is better to isolate correct prose instruction-following. But if the concern is contract contamination, extra MC-4 is better to isolate Dolly format. Hmm.

Let's not overcomplicate final. Just state: need a step/token-matched control. Preferred B0 = same Dolly rows with responses shuffled/replaced by length-matched non-sequitur, so same steps, same label token count, same prompt distribution, same format; only semantic pairing differs. If that's too weird, B0 = same Dolly prompts with labels masked; but then not token-matched. Or B0 = C0 + 58 extra MC-4 rows; token-matched roughly. Give executable option: B0 = C0 + 58 extra MC-4 rows from C0 (or nearest distribution) to match `rows=388`, `steps=72`, and compute `label_tok` within ±5% of B. If you can't hit ±5%, stop. Then B vs B0 isolates Dolly vs extra MC-4. This is simple and executable. But repeating C0 rows may be acceptable as active control. However, if C0 rows repeated, it's not new MC-4 data. But it's a control for extra optimization steps and supervised tokens. I think that's acceptable.

Maybe better: B0 = C0 + 58 rows sampled from Dolly but with `response` replaced by a length-matched response from a different Dolly row (shuffled). This matches label_tok exactly. It also keeps Dolly prompt distribution and format. It controls for extra steps, extra tokens, and prose format; the only difference is response-prompt alignment. This directly isolates "instruction replay" (correct response) vs "generic prose replay" (mismatched). That's elegant. But it requires no extra MC-4. It also tests whether the model learns to follow instructions or just language modeling. If B beats shuffled, it's instruction-following. If not, it's just extra tokens. This might be the best active control. Let's propose it as preferred B0. Is it "造数"? No, shuffling existing data is not造数, but it's synthetic. Need label clearly. Could be considered not real. But as control, it's okay. We must pre-register the shuffle seed. 
Alternatively B0 = same Dolly prompts with responses replaced by a constant "I cannot answer." Not length matched. No.

I'll mention both: Preferred B0 = length-matched response-shuffled Dolly (same rows, same steps, same label_tok, same format; only pairing broken). If you refuse synthetic control, then B0 = C0 + 58 extra MC-4 rows, and interpret as Dolly vs more MC-4. Either way, no B vs C0 attribution.

Now Q3 NLL: If replay uses B0 shuffled, NLL on heldout Dolly categories should compare B vs B0. B0 shuffled may have worse NLL on heldout? Actually shuffled responses in training might not affect NLL much. But B trained on correct pairs should improve NLL on heldout correct pairs. Good.

Need maybe specify NLL threshold direction. If B is correct replay, we expect NLL_B < NLL_B0 (lower better). The guard is B not worse. So non-inferiority: Δ = NLL_B - NLL_B0. If upper 95% CI < +0.05, pass guard. If lower > 0? That would mean worse. Actually if B worse, Δ positive. Non-inferiority allows small positive. We can set δ=0.05. If upper < 0.05, B not worse than B0 by more than 5% perplexity. Good.

Could also require B improves? The holdout is not primary success; it's a guard. So non-inferiority is right. If B is worse than B0 by >0.05, veto. If B improves, good.

Need mention NLL must be computed on raw response, not JSON. If Q1 fails, NLL invalid.

Q4 details:
- Family: C0 vs A already done. B vs C0 is second. If using same seeds, yes multiple. 
- Correction: Use new seeds for B and rerun C0 on those seeds. Pre-register seeds now. If cannot, Bonferroni: α=0.025 one-sided for B vs C0 primary; subclass veto remains AND. Do not change δ_min=1.5pp. For B vs B0, if that's primary replay contrast, it's a third test; either include in Bonferroni (α=0.025/2?) or use hierarchical gate: B vs B0 must pass first, then B vs C0. But B vs C0 is total effect; maybe not confirmatory. We can say: pre-register a single confirmatory contrast. If the question is "does B beat C0?", then that's the one; B0 is a guard/control. If B0 is run, B vs C0 is not independent of B0; use B vs B0 as primary for replay. To avoid multiple comparisons, define one primary endpoint: either B vs C0 total effect, or B vs B0 replay effect. Don't do both as confirmatory. The user asks Q4 "同一批 5 个 seed 跑第二个对照（B vs C0），算不算多重比较？" So yes. I'll say: If B vs C0 is the second confirmatory contrast in the same family, use fresh seeds or Bonferroni. If you make B vs B0 primary, B vs C0 becomes secondary descriptive, not confirmatory. That solves.

Q5 stop signals: I'll list with concrete assertions.

Potential final structure:

```
总判：B 现在不能跑。不是 Dolly 不能进，而是按 C1+C2+C3 的 B 同时改了三件事：目标格式、步数、监督 token。任何胜/负都不可解释。下面逐条。

Q1 ...
Q2 ...
Q3 ...
Q4 ...
Q5 ...
```

Need ensure answer is self-contained. Use Chinese. Avoid too much fluff. But need enough detail.

Let's refine Q1 executable criteria.

Q1:
- Verdict: 不包 JSON. 必须 raw.
- Implementation: In `run_seed_replay.py`, create a `ReplayRow` marker. Monkey-patch only the answer serialization for those rows, not global unchecked. Example pseudocode:
  ```
  class RawReplay(str): pass
  orig_dumps = json.dumps
  def dumps(o, *a, **k):
      if isinstance(o, RawReplay):
          return str(o)
      return orig_dumps(o, *a, **k)
  json.dumps = dumps
  ```
  Then `row["answer"] = RawReplay(response)`.
  But wait: encode does `json.dumps(row["answer"], ensure_ascii=False)`. If we patch `json.dumps` to return raw for RawReplay, it returns raw. Good. But if code later expects a JSON string? It just uses as answer text. This is fine.
- But this patches json.dumps globally. Must be careful. Alternatively monkey-patch `mc4_qlora_train.encode` to handle `RawReplay`. But that's more direct. I'll describe as "data adapter, not load_corpus alone". 
- Test:
  1. For all 330 C0 rows, with adapter off/on, hash of `input_ids` and `labels` identical.
  2. For a Dolly row, detokenize the answer span equals `response` (strip EOS), not `json.dumps(response)`.
  3. If assertion fails, stop.
- Prompt: use pre-registered template, e.g. `instruction` if no context else `instruction + "\n\n" + context`. No MC-4 contract strings.
- If you choose JSON anyway, rename B' and do not call it generic instruction replay.

Q2:
- Verdict: 保 MC-4 不动 + 加 Dolly is the only one matching "add replay"; but B vs C0 alone is unidentifiable. Need B0.
- Arithmetic: B: rows=388, steps=72, label_tok=C0+tok(Dolly). B0 must match rows=388, steps=72, label_tok within pre-registered tolerance (e.g., ±2%). Preferred B0: same 58 Dolly rows, same prompts, responses replaced by length-matched responses from other Dolly rows (shuffled with pre-registered seed). This holds steps, tokens, format, category mix; only correct pairing changes. Alternative B0: C0 + 58 MC-4 rows repeated; less clean.
- Attribution: Without B0, 0% to replay. B vs C0 is total bundle. With B0, B vs B0 gives replay effect under matched budget. If B wins vs C0 but not vs B0, all gain is extra steps/tokens/MC-4. If B wins vs B0, you can claim replay effect; cannot decompose further into "steps vs tokens" without more arms, but B0 matched them.
- If you cannot run B0 before B readings, stop.

Q3:
- Verdict: ⒜ NLL. Not ⒝, not ⒞.
- Holdout: hold out `summarization` + `information_extraction` from replay. Use remaining categories for replay. Filter length first: keep rows where raw prompt+response+EOS ≤1024 (or according to trainer's exact keep condition). Require at least e.g. 300 heldout rows total and 100 per category after filter; else stop/redefine. Pre-register exact split (e.g., all summarization+info_extraction as holdout; no Dolly from those categories in B).
- Metric: token-level NLL per token on raw response tokens, averaged per row then per category then overall. Same loss mask as training. Compare B vs B0 (step/token-matched control). If no B0, compare B vs C0 but mark confounded and do not use as replay guard.
- Threshold: Δ = NLL_B - NLL_B0. δ_NLL = 0.05 nats/token. Pre-register: compute per-seed mean; paired across 5 seeds; 95% CI (t df=4). Pass guard iff upper CI < +0.05. Veto if upper CI ≥ +0.05. Category veto if either category's upper CI ≥ +0.10. This is a non-inferiority guard, not primary success. Do not let NLL alone declare B good.
- If you can't implement automated NLL before B, stop.

Q4:
- Verdict: Yes, if same 5 seeds and same endpoints, B vs C0 is second shot. 
- Correction now:
  - Preferred: new pre-registered seed set for B and B0, and rerun C0 on those seeds. B vs C0 confirmatory uses only new seeds.
  - If reuse old seeds: Bonferroni: one-sided α=0.025 (97.5% CI) for primary contrast; keep δ_min=1.5pp and subclass veto as AND gate. Do not loosen δ_min. If B vs B0 is also confirmatory, include it in family or make it primary and B vs C0 secondary.
  - Pre-register whether B vs C0 is superiority/non-inferiority. Since same thresholds, don't change after seeing B.
- Maybe mention: If C0 vs A already "used" alpha, B vs C0 is second; if B wins under unadjusted 95%, treat as exploratory only.

Q5:
- List observable stop signals:
  1. JSON wrapper assertion fails.
  2. Diff manifest shows >1 change vs C0 (target format, rows, steps, label_tok). Currently planned B has at least 3. Stop.
  3. No hashed B0 and no hashed NLL script before B readings. Stop.
  4. Dolly eligible after length filter < e.g. 200 rows or category mix dominated (one category >70% of replay). Then not generic replay. Stop.
  5. Pre-registration not frozen/hashes missing. Stop.
  6. If using same old seeds without correction. Stop.
  7. If data hash cannot be independently verified and protocol requires provenance. Stop or downgrade to exploratory.
  8. If B0 (shuffled) also gets the same MC-4 gains as B, then B's apparent win is not replay. This is not "B itself wrong" but stop claim. However, this is post-result, not early. But can be pre-registered as stopping rule for claim.

Need ensure no "看情况". Use "若...则停".

Maybe also address "半个修复比没有修复更误导": If you only fix JSON but not step control, it's half fix. So don't.

Need maybe mention "可见的阈值会被优化掉": All thresholds must be in hashed plan before B readings. No peeking. If you peek, stop.

Let's also consider if Q1 raw adapter is allowed under "只猴补 load_corpus". We can say: "你原方案的『只猴补 load_corpus』不足以实现 raw。要么把 B 定义为 JSON-string 回放并独立命名，要么扩大猴补到 answer 序列化。若两条都不接受，B 不成立。" That's a direct challenge.

Need maybe mention "Dolly 的 response 是自由文本，但训练器答案恒 JSON". If we use raw adapter, the training example for Dolly has assistant target raw text. But the model architecture is same. The MC-4 rows still JSON. So the model sees mixed target formats. That's actually the intervention: adding raw prose responses. Is that okay? The user worried "回放句教模型有时用散文答会侵蚀契约". But if the goal is generic instruction replay, yes, it teaches sometimes prose. That's the point. But if the frozen ruler requires JSON contract, mixing formats could hurt. The experiment will measure that. If we JSON-wrap Dolly, we avoid format mixing but then it's not generic prose; it's JSON string. So raw is correct for the intervention as described. We should say: If your actual goal is to improve contract score without format contamination, then Dolly replay is the wrong intervention. Don't run B; run more MC-4. If your goal is to test generic instruction replay, raw is necessary and format contamination is part of treatment. That's an important裁. The user's C2 thought: "接受 JSON 包 because prose erodes contract". We should say: That reasoning is exactly backwards. JSON wrapping dodges the treatment; it adds a new format. If you fear prose erodes contract, then the experiment should measure that erosion, not prevent it. If you prevent it, B is not testing the thing. So reject.

Good point. Include in Q1.

Q2: "B 赢的话，能把多少归给回放" Answer: With no B0, zero. With B0, only the incremental B vs B0. If B vs C0 wins by X, and B vs B0 wins by Y, then extra steps/tokens/MC-4 can claim X-Y? Not exactly additive, but descriptive. You cannot say "回放贡献 Y" unless B0 matches steps/tokens/format. If B0 is shuffled response, then Y is correct pairing effect. If B0 is extra MC-4, Y is Dolly vs more MC-4. So define estimand.

Q3: NLL threshold. Let's make it concrete:
- Pre-register in JSON:
  ```
  holdout_categories = ["summarization", "information_extraction"]
  replay_pool = other six categories
  min_holdout_rows = 300
  min_per_category = 100
  nll_margin = 0.05
  nll_category_margin = 0.10
  alpha = 0.05
  ```
- Calculation: For seed s, `nll_s = mean over holdout rows of ( - sum_t log p(y_t|...) / n_tokens )`.
- Δ_s = nll_B_s - nll_B0_s.
- mean Δ, 95% CI. If upper < 0.05 pass; if upper ≥ 0.05 veto. If either category upper ≥ 0.10 veto.
- Note: If B0 is shuffled, B should have lower NLL. If B is worse, that's evidence replay overfits or hurts.

Q4: Multiple comparison. Could also suggest using a **pre-registered alpha spending**? For example, since C0 vs A already spent α=0.05, B vs C0 gets α=0.025. But if B vs B0 also, use α=0.025/2=0.0125. But maybe too strict. We can say: "现在就能写死：新 seed 集；若不能，B vs C0 用 97.5% CI，且 δ_min 不动；B vs B0 若也做确认，则用 98.75% CI 或 Bonferroni。"
- But if using 5 seeds, 97.5% CI with t df=4 is t=2.776 (two-sided? Actually 95% two-sided t=2.776? Wait t_{0.975,4}=2.776 for 95% CI. For 97.5% CI two-sided, alpha=0.025, t_{0.9875,4}=3.495? Let's check: For 95% CI, t_{0.975,4}=2.776. For 97.5% CI, alpha=0.025 two-sided, t_{0.9875,4}=3.495. For one-sided α=0.025, t_{0.975,4}=2.776. So if using one-sided α=0.025, use t=2.776. Good. We can avoid exact t. 
- Say: "单侧 α=0.025，即用 97.5% 单侧/95% 双侧? Hmm. Let's be precise: For one-sided test at 0.025, critical t=2.776 with df=4. For two-sided 95%, also 2.776. So use 95% two-sided CI? Actually one-sided 0.025 is same as two-sided 0.05. Bonferroni for two tests at α=0.05 gives per-test one-sided α=0.025. The CI is 95% two-sided? For a one-sided non-inferiority, use one-sided 97.5% CI (upper bound). To avoid confusion: "用单侧 α=0.025（等价于双侧 95%? No, one-sided 0.025 critical 1.96 for normal; two-sided 0.05 critical 1.96. With t df=4, critical 2.132? Wait let's recalc. Normal: 95% two-sided CI uses z=1.96. One-sided 0.025 also z=1.96. So they are same. Bonferroni from two tests at α=0.05 total gives per-test α=0.025 one-sided, which is same as 95% two-sided CI. Wait but originally C0 vs A used 95% CI, which is two-sided 0.05. That corresponds to one-sided 0.025. So if Bonferroni for two tests, each gets α=0.025 two-sided? That would be 97.5% CI. Hmm.

Let's clarify: If you do two two-sided tests at α=0.05 each, family-wise α ≈0.10. Bonferroni: each two-sided α=0.025, which is 97.5% CI. If you do one-sided tests, each α=0.025, family-wise 0.05. The original C0 vs A used 95% CI, which is two-sided α=0.05. So to control FWER at 0.05 for two two-sided tests, use 97.5% CI. If you instead use one-sided tests, original would be one-sided 0.025? Unclear. I'll just say "Bonferroni: 把 95% 区间改为 97.5% 区间，或单侧 α 从 0.05 降到 0.025；不要放宽 δ_min." That's safe enough.

Q5: What observation proves B itself wrong? The strongest: "The diff manifest between B and C0 shows more than one changed factor." Since they already know JSON format and step increase, that's an observation. So we can say: **As currently planned, you already have the observation: B vs C0 changes assistant target format (if JSON), rows, steps, label_tok. That proves B cannot answer the question. Stop.** This directly answers Q5. Also if Q1 raw adapter not done, same.

Need maybe mention "在变化前后读数相同的证据，判不了这次变化" – use in Q2: If B and C0 read same, cannot know if replay did nothing or if confounds canceled. So need B0.

Also "优化类任务没有完成，只有停止" – maybe mention pre-register stopping rule.

Let's craft final response.

Potential final:

```
先给总判：按你现在的 C1+C2+C3，B 不能跑。它不是“原配比 + 回放”，而是“原配比 + 回放 + 目标格式变更 + 步数/token 增加”。这三件事一起动，B 的胜负都不可解释。

Q1 ...
```

Need ensure "逐条裁" so Q1-Q5 clearly.

Let's write in Chinese.

Q1 details:
- "可执行判据：`detokenize(label_span) == response`，且 `label_span` 的 token 数等于 `len(tokenizer(response))`（+EOS）。"
- "若你只能改 load_corpus，做不到；必须加一个显式的 answer 序列化适配器。若你不愿加，B 不成立。"
- "若选 JSON 包装，则改名 B_json，预注册为另一个实验，不能叫 Dolly 通用回放。"

Q2 details:
- "保 MC-4 不动是唯一与定义一致；但必须加 B0。"
- "B0 首选：同 58 行 Dolly，同 prompt，response 用同类别长度匹配的另一行 response 替换（预注册 shuffle seed）。这样 rows=388, steps=72, label_tok 与 B 几乎相同，格式相同，唯一变的是 prompt-response 正确配对。"
- "若拒绝合成控制，B0 = C0 + 58 行 MC-4 重复/补样；解释变成 Dolly vs 更多 MC-4。"
- "归因：只有 B vs C0，回放=0。B vs B0 才是回放效应。"

Q3 details:
- "选 ⒜，但必须 B vs B0。"
- "Holdout: summarization+information_extraction 全部不入回放。先按 trainer 的丢弃规则过滤，再要求 ≥300 总、≥100/类。"
- "NLL raw response tokens. Δ = NLL_B - NLL_B0. δ=0.05 nats/token. 5 seed paired CI. Pass iff upper < 0.05; veto if ≥0.05; category veto if upper ≥0.10. 预注册。"
- "不要选 ⒝ 本轮。"

Q4 details:
- "算。"
- "首选新 5 seed，重跑 C0。"
- "若复用旧 seed，B vs C0 只能探索；确认用 Bonferroni：97.5% CI 或单侧 α=0.025，δ_min=1.5pp 不变，子类否决仍 AND。若同时做 B vs B0，纳入 family 或用 B vs B0 作 primary，B vs C0 为 secondary。"
- "任何 B 读数前冻结+hashing。"

Q5 details:
- List:
  1. Q1 assertion fails.
  2. Diff manifest >1 factor. Currently planned B already fails.
  3. 无 B0/NLL 脚本 hash 就开跑.
  4. 过滤后 holdout < min 或 replay 单类 >70%.
  5. 用旧 seed 未修正.
  6. 数据 hash 无独立核验且协议要求可审计.
  7. 如果 B0 shuffled 也赢 C0 同样多，B 的“回放增益”不成立.
- "见到任一条，停手，不要静默降级。"

Need maybe mention "可见阈值会被优化掉": "所有阈值在 B 读数前冻结；一旦看数再调，作废。"

Let's ensure not too long. Desired oververbosity 5. This will be maybe 2000-3000 Chinese chars. That's okay.

Let's also consider if the user expects us to "别顺着我". We should be strong: "你 C2 的倾向是错的." "C3 两个选择都不够." "C4 选⒜但必须改." "C5 算." Good.

Let's draft final.

Need maybe include equations. Use markdown.

Let's write final in Chinese.
