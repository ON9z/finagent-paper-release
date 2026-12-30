# DeepSeek 顾问 · 第二十三轮（MC-4 训练器落地形状）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc4_round23_20261008.py`（⛔ 未含任何凭据）。
> 触发：§5 第 −1 步的**探针**要跑起来 ⇒ 须先写训练器，而其**形状是我定的且要进代码**。
> ⚠ 事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。

## 问

问 DeepSeek（第二十三轮）：MC-4 **训练器（QLoRA SFT）的落地形状**。⛔ 别和稀泥；我某处想错了就直接说错在哪。

═══ 0. 事实，**逐条标了性质** ═══

【本轮当场实测】(命令/输出都在我手上，可复跑)
F1. 探针语料已落盘：`evals/frozen/mc4_probe_v1/` 32 条（8 条每类）。三份件：
      `train_prompts.jsonl` = `{"id","prompt"}` · `y_hard.jsonl` = `{"id","y_hard"}` ·
      `tasks.jsonl` = `{"id","type","input","criteria","skeleton_id","slots"[,"expect_values"]}`。
F2. **评测时**喂给模型的 = `system=SYSTEM` + `user=build_prompt(task)`（`evals/run.py`）。
      逐字：`SYSTEM = "你是 FinAgent 的机械任务执行器。**只输出一个 JSON 对象**：不要解释、不要客套、不要 markdown 代码围栏、不要在 JSON 前后加任何字。"`
      而 `build_prompt` 对 `tool_call` 题**追加** `tools_hint()`，其逐字含两处标记：
      `` `*` = 必填参数；`` 与 `**参数名必须与这里一致**`；对带 `no_tool_contract` 的题追加一句「不需要调用工具就输出 {"tool": null}」。
F3. ⭐⭐ **训练题面（我生成器的 `clean_prompt`，照 §6.5 Q3）≠ 评测题面**：
      它 = `build_prompt` **去掉 `*` 标记/图例** 与 **出口从句**。
      ⇒ 实测差异**只在 `tool_call` 类**（`extract/format/classify` 逐字节相同）。
      ⚠ 逐字对照（同一题，参数名清单已省）：
        · 训练题面首行之后：「可用工具(参数名必须与这里一致)：」
        · 评测题面同处：「可用工具(* = 必填参数；**参数名必须与这里一致**)：」（含反引号与星号）
F4. `y_hard` 四类形状（实测）：`tool_call` `{"tool":..,"args":{..}}` · `extract` `{"fields":{..}}` ·
      `classify` `{"label":".."}` · `format` = 扁平 dict（= 该题 `expect_values`，如 `{"symbol":"600000","entry":12.4,...}`）。
F5. 底座 = `Qwen2.5-3B-Instruct`（本机 HF 缓存齐全，6.18 GB / 2 shard）。tokenizer 实测：
      `chat_template` **有**（ChatML：`<|im_start|>role\n…<|im_end|>`）· `eos="<|im_end|>"` · `pad="<|endoftext|>"` · **无 bos**。
F6. 训练栈 = **QLoRA**（4-bit NF4 + compute bf16）：依据 §3.5 R3「乙 = **训练一致** merge = `merge(dequant_NF4(base), Δ)`」
      + `scripts/mc4_qlora_smoke.py` 硬门禁**已绿**（forward/backward/PagedAdamW8bit 全通，运行期读回 `compute_dtype=bfloat16`）。
F7. 评测通路 = **ollama**（`evals/run.py` 的 `LLMClient(provider="ollama")`；`evals/run_p3.py` 直连 `/api/chat`）。
      要评训练后的模型必须 merge→GGUF→Q4_K_M，而**用户裁决②「不建 llama.cpp」**把这条挡在门外（§7③ 逐字）。
F8. `evals/run.py` 的 `_score_*` 是**纯函数**，可独立 import 直接喂 `(resp, criteria)` → `(ok, why)`。

【转述】(⛔ 本轮未复现)
F9. §6.6 Q4 逐字：探针 = 32 条（8/类）· `r=8, alpha=16, seq=512, lr=2e-4, 2 epoch`；
      过门条件「三选一，须机械可验」：① `adapter_model.safetensors` 存在且 >1 MB；② f16 上 `S(M)−S(base) >= 1`（**≥32 题**）；
      ③ `S(M_merge)−S(base_q4)` 与 `S(M_f16)−S(base_f16)` **差可观测**。
F10. §6.6 Q5 逐字：完整训练 = `r=16, alpha=32, dropout=0.05` · target=`q/k/v/o/gate/up/down_proj` · `seq=1024` · `batch=1` ·
      `grad_accum=16` · `3 epoch` · `lr=1e-4` cosine `warmup=0.03` · `paged_adamw_8bit` · grad checkpointing(`use_reentrant=False`) ·
      **loss 只算 assistant token**；退路 = 独立 venv（`transformers==4.45.2` 等）；仍 OOM ⇒ `seq=768` · `r=8` · `grad_accum=32`。
F11. §6.5 Q3 逐字（我照它写了 `clean_prompt`）：`(b) 干净题面 —— 训练 prompt 去掉 `*` 标记与出口从句（正是「剔 11」在训练目标上的落地）`。
F12. §6.5 Q4 逐字：`(a) 去掉修复对 —— 全做「请求 ⇒ 合法回复」正例（评测从不出示坏 JSON、也从不要求修）`。

═══ 1. 请你只答这四问，⛔ 别和稀泥 ═══

G1.（训练例的形状）我打算把每条训练实例渲染成 ChatML（用 tokenizer 自带的 chat_template）：

    <|im_start|>system\n{SYSTEM}<|im_end|>\n
    <|im_start|>user\n{clean_prompt}<|im_end|>\n
    <|im_start|>assistant\n{json.dumps(y_hard, ensure_ascii=False)}<|im_end|>

    labels = 除 assistant 段以外全部 -100（含 `<|im_start|>assistant\n` 这几个 token），loss 落在 JSON + `<|im_end|>`。
    请逐项裁：(a) 目标要不要 ` ```json ` 围栏？（评测的 `parse_json_reply` 容忍围栏，但「不算做对」⇒ 我倾向**不带**）
              (b) `<|im_end|>`(eos) **要不要算进 loss**？
              (c) `SYSTEM` 该不该进训练例？（评测时**会**发它；可若进，就等于让模型学会复读那段系统提示——这算不算教偏？）
              (d) 我漏了什么**会静默出错**的点（例如 pad token 与 labels 的 -100 混淆、packing、右填充把 loss 挪位）。

G2. ⭐⭐（**此题我最想要你裁，因为它可能把整个测量弄脏**）**训练题面（clean）≠ 评测题面（dirty）**（F3）。
    若我按 §6.5 Q3 用 **clean** 训练，而评测用的是**带 `*` 的原文**，那么「涨分/不涨分」就**无法归因**
    —— 分不清是「没学会」还是「题面口径不一致」。三条路，请**点名**：
    (a) 训练**就用 `build_prompt` 原样**（训练=评测同分布，⚠ 但那把 `*`/出口从句也教进去了，与 F11 的「剔 11」意图相冲）；
    (b) 训练用 clean（照 F11）—— ⛔ 请说明**评测该不该也换成 clean**（若换，203 的 C0 判据面是不是要整体重跑？那就动了判决口径）；
    (c) 别的形状（请给）。
    ⚠ 请顺带裁：`*` 到底**是不是**「渲染件」（F11 说它属于要剔的东西）；若它其实是**有信息的契约**（标必填），
      去掉它是不是**降低了训练难度**、从而让「涨分」变得更容易达成？

G3.（探针在无 llama.cpp 下可不可跑）用户裁「不建 llama.cpp」⇒ `_q4` 两臂与过门条件③**不可执行**（F7/F9）。
    我打算把探针**在 transformers 里**跑：base 以 **f16 加载** ⇒ 记 `S(base_f16)`；挂上探针 adapter ⇒ `merge_and_unload()` ⇒ `S(M_f16)`；
    逐题用 F8 的 `_score_*` 判分 ⇒ 直接量过门条件②。
    ⛔ 请裁：这算**过门条件②的合法实测**，还是算**绕开**「必须走 convert→GGUF→f16」那条路（= 你说的「同一结果的另一条通路」）？

G4.（探针的评测集）条件②写「≥32 题」。我拿**哪一份**当评测集？
    (a) **就是那 32 条训练实例**（测的是「拟合了没有」，⚠ 对「管线通不通」这个探针目的**足够**，且不需要新造题）；
    (b) 另造一份**不相交**的 ≥32 题（⚠ 更干净，但要再写一批题 + 再验一遍不泄漏）。
    请点名，并说明选 (a) 时**报告里必须怎么写**才不算把「记忆」冒充成「泛化」。


## 答（逐字，⛔ 未改一字）

先点名结论：  
- **G2 选 (a)**：训练必须用 `build_prompt` 原样；`clean_prompt` 训练 + dirty 评测是坏测量。  
- **G3 可跑**，但你的 `load base f16 -> merge_and_unload()` 不一定是 F6 的“训练一致 merge”。  
- **G4 用同一 32 条只能算“训练集拟合门禁”**，不能叫泛化。  
- G1 的 `{clean_prompt}` 在 G2 裁决下应改成 `{build_prompt}`。

## G1

(a) **不带 ` ```json ` 围栏。**  
目标是 raw JSON。评测契约是“只输出一个 JSON 对象”；解析器容忍围栏不等于判据希望围栏。训练目标必须等于希望模型在评测时输出的形状。

(b) **`<|im_end|>` 要进 loss。**  
它就是 Qwen2.5 的 eos / assistant turn 终止符。不进 loss，模型学不会什么时候停。注意：模板末尾若还有 `<|im_end|>` 后的 `\n`，这个换行应 mask，不要进 loss。

(c) **`SYSTEM` 要进训练例，但 system 段 labels 全是 -100。**  
进 system 不等于“让模型复读系统提示”；只有你把 system token 也设为 labels 才会。评测会发 `SYSTEM`，训练不发就是分布不一致。正确做法：system + user + `<|im_start|>assistant\n` 全 -100，loss 只落 JSON + `<|im_end|>`。

(d) **会静默出错的点：**
- 已含 ChatML 特殊 token 的串，tokenize 时用 `add_special_tokens=False`，否则可能重复加 eos/bos。
- `labels.shape == input_ids.shape`；pad 位置 labels 必须 `-100`，`attention_mask=0`，`pad_token_id` 明确。
- 训练用右填充；不要左填充。不要 packing，除非你非常确定 attention reset 和 response template 定位都对。
- 截断不能切掉 assistant JSON 或 `<|im_end|>`；超长宁可丢样本或截 prompt 左侧，也别让 labels 全 -100。
- `<|im_start|>assistant\n` 必须整体 mask。定位用 tokenizer 的 prompt token 长度，不要用字符长度。
- 如果用 TRL / `DataCollatorForLanguageModeling`，必须验证它没有把 prompt 也复制进 labels，且 response template token ids 找对。
- 不要额外再 append 一个 eos；ChatML 模板已经带 `<|im_end|>`。

## G2

**选 (a)：训练就用 `build_prompt` 原样，不要用 `clean_prompt`。**  
F3 差异虽然只在 `tool_call` 类，但足以污染归因。你无法区分“没学会”和“训练/评测题面口径不一致”。

`*` **不是渲染件**，它是有信息的契约：标必填参数。  
`` **参数名必须与这里一致** `` 也是契约；`no_tool_contract` 的出口从句也是契约——评测时告诉你“不调用工具就输出 {"tool": null}”。  
去掉它们不是单纯“降低训练难度”，而是改变任务定义。若训练去掉、评测保留，尤其 no_tool 题在评测时反而多了一个出口提示，分数可能被抬高，归因更乱。

若你坚持 clean：  
必须把**评测也换成 clean**，冻结新 probe 版本，并重跑 base 和所有 C0/203 对照。否则不能拿旧 dirty 判据说“涨分”。  
所以本轮探针：**训练 = `SYSTEM` + `build_prompt` + raw JSON + `<|im_end|>`，loss 只算 JSON 与 `<|im_end|>`。**

## G3

**在 transformers 里跑 f16 可以算过门条件②的合法实测，不算绕开，前提是条件②只要求 f16 上 `S(M)-S(base)>=1`，不要求 GGUF/llama.cpp。**  
但它只是“同一 f16 数学的另一条本地通路”，不是 ollama/Q4 端到端评测。

坑在这里：  
F6 说训练一致 merge = `merge(dequant_NF4(base), Δ)`。  
你写的是：base 以 **f16** 加载，再挂 adapter，`merge_and_unload()`。  
这得到的是 `merge(base_f16, Δ)`，不是 `merge(dequant_NF4(base), Δ)`。  
如果条件②里的 `M_f16` 本来就定义为 `merge(base_f16, Δ)`，那可以；如果它指训练一致 merge，那你的写法不对。不要默认 `merge_and_unload()` 在 4-bit 模型上等价于 dequant_NF4 merge。

结论：  
- 作为条件②的本地 f16 实测：**可以**。  
- 作为训练一致 merge：**要看 M 定义，你的默认写法有风险**。  
- 不能过条件③；Q4/GGUF/ollama 仍不可执行。  
- 必须复用同一 prompt、chat template、生成参数、stop、max tokens、F8 判分；报告里写明 `provider=transformers f16`，不是 ollama。

## G4

**选 (a) 可以，但只能把它写成“训练集拟合门禁”，不能写成泛化。**  
条件②只写“≥32 题”，没写必须 held-out；所以同一 32 条在字面上满足。但它的科学含义是：模型有没有拟合/记住这 32 条，以及 QLoRA SFT→merge→推理→判分链路能不能把 adapter 的变化反映出来。

报告必须这样写，才不算把记忆冒充泛化：

> 评测集 = 训练集，N=32（8/类）。以下 S(base) 与 S(M) 均为训练集分数。`S(M)-S(base) >= 1` 只证明 QLoRA SFT→merge→推理→判分链路能让 adapter 改变输出，并至少多对 1 条训练样本；这不代表 held-out 泛化，也不代表模型能力整体提升。

如果你要写“涨分/泛化/变好”，就选 (b)：另造不相交的 ≥32 题，冻结，且绝不训练。
