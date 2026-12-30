# DeepSeek 咨询（2026-10-12 · 第 53 轮）：MC-4 换底座的最优形状（用户裁「要走,确保最优」）

> ⚠ 触发：用户逐字「要走,确保最优」。形状（哪个底座/顺序/与蒸馏的关系）是设计类 ⇒ 动手前问。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ MC-4，接第 52 轮（「容量不是瓶颈，底座先验已饱和」—— ⚠ 那是**断言、未实测**）。
> 本轮只问一件：**用户刚批「换底座，追求最优」，这条线的最优形状是什么。**
> 
> 【A. 现状·逐字】
> · 项目 = 本地 Qwen2.5-3B-Instruct + QLoRA(4bit NF4/double-quant/bf16)，单卡 **RTX 4060 Laptop 8GB**
>   （实测 **8188 MiB 总 / 7435 MiB 空**，串行）。四类任务 tool_call/classify/extract/format，确定性打分。
> · 冻结尺 cf4–cf7（cf5/6/7 = 主判）；基线 = **3B 宏均 164**（macro = 四类准确率均值）。WIN = 宏均 ≥ +1.5pp（4 seed）。
> · ⭐ **已六败**：数据侧【同分布更多数据】整类**三证据判死**（§25 4×算力 · §26 训cf毁指标 · §30 措辞 r≈0）；
>   改尺子题面（tools_hint v2）**对本地 3B 机制性净负**（−8、弄坏 11 条，已回滚）；换名/重复两杠杆净 0；训练路径 §25 收线。
> · ⭐ **§31 容量探针（我实测）**：冻结 cf7 的题**逐字同一 `build_prompt`** 喂 **deepseek-v4-flash** 零样本、
>   同一条 `SCORERS` ⇒ 3B 的 `iwencai_news` **0%→80%** · `cl_tsign` **61%→100%**。
>   ⇒ 残败里有一块 = 【能力/容量】差距（⛔非题错·⛔非尺错）。⚠ 但探针**只证"大模型会"**，⛔ 未证"3B 学得到"。
> · ⭐ **蒸馏 v2 已冻结**（`docs/mc4-distill-v2-frozen-20261010.md`，硬门 G1–G5 + 停手条件 + 旁挂哈希 + 官方入口
>   `scripts/mc4_distill_v2_precheck.py`）：老师**只产 prompt+canonical**，criteria 由确定性脚本编译自证；
>   30 条 pilot 才放大。⚠ **未执行**（冻结件逐字「今夜不执行 / 不是执行许可」）。
> · 用户长设指令（逐字）：**「蒸馏、训练模型一定要做、一定要成功、长期做且不断进步」**。
> · 本期新增裁决（逐字）：**「要走,确保最优」**。
> 
> 【B. 我实测的候选底座（hf-mirror 可达 http 200；本地仅存 3B 快照，huggingface.co 超时 000）】
> · **C1 = Qwen3-4B-Instruct-2507**：4.0B 总/3.6B 非嵌入 · 36 层 · GQA 32Q/8KV · 262K ctx · **仅非思考模式**；
>   官方明列「**tool usage** 显著提升」（2507 代）。4-bit 权重 ≈ **2.5 GB**。
> · **C2 = Qwen3-8B**：8B dense（2504 代）· 思考/非思考可切（须 `enable_thinking=False`）；官方列 agent 能力领先。
>   4-bit 权重 ≈ **4.9 GB**。
> · **C3 = Qwen2.5-7B-Instruct**：与现 3B 同族、成熟；4-bit 权重 ≈ **4.4 GB**。
> ⚠ **我的 VRAM 估算（⛔ 未实测，只是算术）**：NF4 权重 + LoRA(r=16, 7 proj) + PagedAdamW8bit 优化器 + 梯度检查点下
>   seq=1024/bs=1 的激活 + CUDA 上下文/碎片。C2 ≈ **7.4 GB**（**贴 7435 MiB 上限 ⇒ OOM 风险**）；
>   C1 ≈ **4.5 GB**（舒适）；C3 ≈ **7.0 GB**（偏紧）。
> 
> 【C. 我的二次思考 + 怀疑（请逐条裁或推翻；⛔ 别顺着我）】
> · **D1｜"换底座"是不是这条线上最优的那一步？** 我怀疑**蒸馏（老师→3B 学生）可能才是**：它直接搬 §31 探针证的
>   「能力差」，而**不动底盘**（冻结语料/尺子/cf4–cf7 的 164 基线全部保住）；换底座反而**作废 3B 基线**（= 开新线）。
>   ⚠ 但用户对"7B"逐字说了"走"。
> · **D2｜若走容量轴，3B→4B 只 +29% 参数，够吗？** §31 探针用的是**远大于 8B** 的老师 ⇒ 若"容量"是主因，**4B 可能不够**，
>   必须 8B；而 8B 的 VRAM 又贴上限。这是一个**夹逼**。
> · **D3｜顺序**：先（i）8B 冒烟验 VRAM，还是先（ii）跑已冻结的蒸馏 v2 pilot 拿读数，还是（iii）并行？
>   ⚠ 并行 = 两条线抢同一张卡（串行）⇒ 实际顺序执行，但我该先做哪条？
> · **D4｜换底座后什么必须【重新冻结/重新登记】？** 本仓有预注册台账 `docs/v3-preregistry.jsonl`（按【因子】定形，⛔≠训练方法）；
>   蒸馏 v2 用「正文+旁挂 .sha256」。新底座 = 新基线 ⇒ 我该冻结什么、登记什么，才不至于"换完底座与 164 不可比而不自知"？
> · **D5｜我怀疑"确保最优"被我读窄了**：也许正解不是三选一，而是**「换底座 + 蒸馏」共用同一批老师数据**（老师产 4B 也能学的 canonical）。
> 
> ════ 请逐条裁（⛔ 别顺着我；宁可说"你问错了"）════
> 【Q1】**该选哪个底座？** 请点名 C1/C2/C3 之一或给第四选项，并给**唯一判据**（⛔ 不说"看情况"、⛔ 不"都行"）。
> 【Q2】**"换底座"与"蒸馏"哪个是这条线的最优【主】杠杆？** 给**顺序**（先做哪个、另一个做完怎么上）。
> 【Q3】D2 的夹逼：在 8GB + 4-bit QLoRA 下，**容量增益** vs **OOM 风险**怎么裁？给一条**冒烟判据**
>      （什么量到就继续 / 就退 C1），⛔ 不要"跑跑看"。
> 【Q4】D4：换底座时**必须同时冻结/登记什么**？给可执行清单（1 个文件 + 1 条断言级别）。
> 【Q5】⚠ 什么**可观测信号**能证明「换底座这件事本身就是错的」（= 该停手回 3B+蒸馏）？给信号，⛔ 不要"如果效果不好"。
> 
> ════ 共同约束 ════
> · 单卡 8GB 串行 · ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
> · 可引用反制：「可见的阈值会被优化掉」·「代理量当锚点会双向错」·「半个修复比没有修复更误导」·
>   「判据的粒度不得粗于事实的粒度」·「优化类任务没有『完成』，只有『停止』」·
>   「修好一个故障，会移除一条依赖这个故障的隐性路径」·「一条不在自动通路上的断言 = 不存在」·
>   「先读它自己声明的规矩，再下断言」·「在【变化前后】读数相同的证据，判不了这次变化」。

### 结论（`content`）

总裁：**你问“三选一”问浅了一层。**  
这条线的最优形状不是「换底座」或「蒸馏」二选一，而是：**蒸馏是主杠杆，底座是条件杠杆；先跑已冻结的 3B 蒸馏 v2 pilot 做判决，若失败且失败集中在容量，再切 C2，并复用同一批老师 prompt+canonical。**  
若必须现在点名底座：**C2 = Qwen3-8B**。C1 容量不够，C3 只是同族老 7B，不选。

---

## D 逐条裁

**D1｜“换底座”是不是最优一步？**  
裁：**只对一半。**  
- 换底座会作废 3B 的 164 基线，等于开新线。  
- 蒸馏 v2 已冻结，且直接测「3B 学不学得到」；这是当前唯一能判「容量是不是主因」的实验。  
- 用户说“7B 走”，不能解释为“跳过 3B 蒸馏 v2 pilot”。  
所以：**蒸馏优先；换底座是蒸馏失败后的容量救援，不是第一动作。**

**D2｜3B→4B 够不够？**  
裁：**不够。**  
若 §31 证明的是容量差，4B 相对 3B 只 +29% 参数，没理由认为能跨过 deepseek-v4-flash 级别的差距。  
C2 8B 才有资格进容量门；C1 是舒适但弱容量，C3 是偏紧且老。  
8B 的 OOM 风险是执行门，不是选型门。

**D3｜顺序？**  
裁：**不能并行；单卡串行下并行是假动作。**  
正确顺序：  
1. 先跑已冻结的 3B 蒸馏 v2 30 条 pilot。  
2. 若过 G1–G5：继续 3B 放大，不换底座。  
3. 若失败且失败集中在 §31 两道容量题：切 C2。  
4. C2 先冒烟验 VRAM，再零样本跑容量门。  
5. 过门后，复用同一批老师 prompt+canonical，重新预注册 C2 训练配置，跑 C2 蒸馏 pilot。  
若用户强制“先换底座”，则把第 1 步替换为 C2 零样本容量门；但主杠杆仍是蒸馏，裸换底座不产生 WIN。

**D4｜换底座后必须重新冻结/登记什么？**  
裁：**必须重新预注册，不能沿用 164 当 WIN 基线。**  
可执行清单见 Q4。

**D5｜“确保最优”是否读窄了？**  
裁：**对。**  
正解不是 C1/C2/C3 三选一，而是：**C2 + 蒸馏 v2 老师数据**。老师数据若只产 prompt+canonical，是学生无关资产；但若冻结件绑定 3B，则换 C2 要新预注册，老师 canonical/prompt 哈希可复用。

---

## Q1｜该选哪个底座？

**选 C2 = Qwen3-8B。**  
不是 C1，不是 C3，除非 C2 连冒烟都 OOM 且你明确接受次优线。

**唯一判据：**  
C2 在冻结 cf7 的 §31 两道诊断题上，零样本必须复现老师增益的 ≥50%：  
- `iwencai_news`：3B 0% → 老师 80%，门槛 **≥40%**  
- `cl_tsign`：3B 61% → 老师 100%，门槛 **≥80%**

不满足：**不换任何底座，回 3B+蒸馏。**  
满足：C2 才有资格进入换底座线。

---

## Q2｜“换底座”与“蒸馏”谁是主杠杆？

**主杠杆 = 蒸馏。换底座 = 条件杠杆/容量放大器。**

顺序：  
1. **先做 3B 蒸馏 v2 pilot。** 它判“3B 学不学得到”。  
2. pilot 过：继续 3B 蒸馏放大，不换底座。  
3. pilot 败，且败因集中在 §31 容量题：换 C2。  
4. C2 过零样本容量门后，复用同一批老师 prompt+canonical，重新预注册，再跑 C2 蒸馏 pilot。  
5. C2 蒸馏若也不能把容量差转成可训收益，停止换底座，回 3B+蒸馏或重定义问题。

裸换底座不是主杠杆；它只是把 164 基线作废，而没证明 8B 学得到。

---

## Q3｜8GB + 4-bit QLoRA 下，容量增益 vs OOM 风险怎么裁？

**裁：OOM 是硬门，容量是选型门。两者不能混。**  
C2 冒烟必须用**精确训练配置**：NF4/double-quant/bf16、QLoRA r=16、7 proj、PagedAdamW8bit、gradient checkpointing、seq=1024、bs=1、真实冻结数据、`enable_thinking=False`。

**继续 C2 的冒烟判据：**  
连续 50 optimizer steps：  
- 无 CUDA OOM；  
- `torch.cuda.max_memory_reserved() ≤ 6900 MiB`；  
- 后 10 step reserved 不相对前 10 step 单调增长 >100 MiB。  

**C2 fail 条件：**  
- 任意 OOM；或  
- `max_memory_reserved() > 6900 MiB`。  

**不允许静默降级**：不准自动降 seq、降 rank、降 bs、关 double-quant。OOM 就记 fail。

**退 C1？**  
我的裁决：**退 C1 不是这条线的合法 fallback。**  
C1 在容量判据上更弱。若 C2 OOM，正确动作是：停止换底座，回 3B+蒸馏，或换硬件。  
若组织上必须给 C1 退路，则 C1 必须同时过：  
- 冒烟 `max_memory_reserved() ≤ 6500 MiB`；  
- 零样本 `iwencai_news ≥20%` 且 `cl_tsign ≥70%`。  
否则停。且 C1 只能标“次优线”，不能叫“确保最优”。

---

## Q4｜换底座时必须同时冻结/登记什么？

**1 个文件：**  
追加到 `docs/v3-preregistry.jsonl`，一条 `event=base_switch_prereg`，至少含：  
- `line_id`  
- `base_model`: `Qwen/Qwen3-8B`  
- `hf_repo`、`revision_commit`（必须可解析；hf-mirror 200 不等于可冻结）  
- `tokenizer_sha256`、`chat_template_sha256`、`enable_thinking=False`  
- `quant_config`、`lora_config`、`optimizer`、`seq_len`、`batch`、`grad_accum`  
- `train_data_sha256`  
- `teacher_data_sha256`，若用蒸馏 v2，登记 prompt+canonical 哈希  
- `cf4–cf7` 各自哈希  
- `build_prompt_sha256`、`SCORERS_sha256`  
- `seeds=[4 seeds]`  
- `baseline`: 新底座零样本宏均  
- `legacy_baseline`: 3B 164  
- `win_rule`: 同底座、同冻结尺、同 prompt/scorer，相对新底座零样本宏均 ≥ +1.5pp  
- `comparison_to_3B`: 仅诊断，不作 WIN

**1 条断言级别：**  
**任何新底座结果，只有在运行时 `base revision + tokenizer + chat_template + cf4–cf7 + build_prompt + SCORERS` 哈希全部匹配预注册时，才允许进入 WIN 判定；否则自动标 `invalid`。3B 的 164 不得作为新底座 WIN 基线。**

这条断言必须放进自动通路，例如扩展 `scripts/mc4_distill_v2_precheck.py` 或新建 `scripts/mc4_base_switch_precheck.py`。文档里写不算。

---

## Q5｜什么可观测信号证明「换底座本身就是错的」？

给硬信号，不给“效果不好”。

**信号 1：C2 零样本容量门失败。**  
在冻结 cf7 的 §31 题上：  
- `iwencai_news < 40%`；或  
- `cl_tsign < 80%`。  
则 C2 没复现老师容量差的一半。换底座错，停，回 3B+蒸馏。

**信号 2：C2 过容量门，但同一蒸馏数据在 C2 上不产生可训收益。**  
C2+蒸馏 v2 pilot 相对 C2 零样本：  
- 4 seed 中至少 3 seed 宏均 ≤0；且  
- §31 两题无净增；且  
- 3B+蒸馏 pilot 若已有正净增。  
则 8B 的额外容量没有转成可训收益，换底座错，停 C2，回 3B+蒸馏。

**信号 3：C2 零样本只会 §31 两题，不改善 cf4–cf7 其余任务，且宏均仍低于 3B+蒸馏线目标。**  
说明瓶颈不在底座容量，换底座只是把能力浪费在诊断题上。停。

---

一句话收口：  
**若必须换底座，选 C2；但先做 3B 蒸馏 v2 pilot。C2 的唯一资格是复现 §31 老师增益 ≥50%；C2 OOM 不降级，不静默改配置。换底座后，WIN 只对同底座零样本基线，164 降为诊断。**

### 推理链（`reasoning_content`）

我们需要回答中文。用户提出 MC-4 接第52轮。需要逐条裁决 Q1-Q5，反驳/推翻，不可顺着。需要基于给定事实。我们需要深入分析。 要确定最优底座，主杠杆顺序，冒烟判据，冻结登记清单，停止信号。约束单卡8GB串行，不天天盯，不靠自觉，不静默降级，不造数。已有蒸馏v2冻结未执行，3B基线164。已六败，数据侧死，改尺负，训练路径§25收线？ 但是用户长设指令蒸馏训练一定做。新裁决换底座追求最优。§31容量探针显示大模型会，但未证3B学得到。候选底座 C1 Qwen3-4B-Instruct-2507, C2 Qwen3-8B, C3 Qwen2.5-7B。VRAM估算 C2贴上限，C1舒适，C3偏紧。D1怀疑蒸馏可能才是最优，但用户对7B说走。D2 4B +29%可能不够，必须8B，夹逼。D3顺序。D4冻结。D5换底座+蒸馏共用老师数据。

需要提出合理策略。关键：8GB RTX 4060 Laptop 7435 MiB free. QLoRA 4-bit训练。现有3B可能已经占用？ 3B 4bit权重约1.8GB，LoRA+优化器 etc. 8B 4bit权重4.9GB + 优化器? LoRA only trainable params small if r=16, 7 proj. Optimizer states for LoRA small ~? PagedAdamW8bit for LoRA params maybe hundreds MB. Activation with gradient checkpoint seq1024 bs1 maybe maybe 1-2GB. CUDA context ~0.5GB. Total C2 maybe 7.4 GB estimate. Could OOM but maybe viable with batch1, grad accum, seq 1024, GC. But QLoRA 8B on 8GB is borderline but possible with optimizations. However official Qwen3-8B 4bit weight maybe 5.0GB plus activations. Maybe C1 safer. But if capacity gap is main, 4B may not enough. User wants "确保最优". Need decide. Could propose第四选项：C2但用更激进的 memory optimization? Or C1? Need唯一判据.

Let's parse context. They have frozen eval cf4-cf7. Macro baseline 3B 164. WIN macro >= +1.5pp. The task types: tool_call/classify/extract/format. §31 probe: deepseek-v4-flash on same cf7 prompts: iwencai_news 0->80, cl_tsign 61->100. That suggests capacity. But only teacher much larger. Need test if 3B can learn via distillation. Distillation v2 frozen but not executed. User says "换底座，追求最优". But D1 asks whether switching base is optimal vs distillation. They mention user said "7B" "走". Need maybe adjudicate: The optimal is not base swap alone nor distillation alone; it's a staged factorial: first run frozen distillation v2 pilot on 3B because it's pre-registered, cheap, directly tests "3B学得到" and if works you keep baseline; if pilot fails, then switch base. But if user explicitly approved "换底座，追求最优", maybe main lever should be base swap? Need answer Q1 choose C2 or C1. Q2 main lever? Need decide.

We need not just follow. We can say D1 partially right but user instruction "换底座" does not force abandoning distillation. The optimal shape: **C2 (Qwen3-8B) as the capacity ceiling, but only if a hard smoke gate passes; otherwise C1 as fallback, not C3.** Or maybe choose C1 as最佳 because 8B贴上限 OOM risk and single 8GB. But D2 says if capacity main, 4B may insufficient. Need evaluate. The "唯一判据" for choosing底座 should be: can it close §31 gap under QLoRA within 8GB? But no evidence. Need choose based on "能力/容量差距" and "容量不是瓶颈，底座先验已饱和" was assertion未实测. The probe shows large model >8B solves. C2 8B is closer to teacher than 4B. But 8B is older Qwen3-8B (2504) with thinking/non-thinking, agent ability leading. C1 is 4B Instruct-2507, only non-thinking, tool usage improved. Which is better for tool_call/classify/extract/format? Qwen3-4B-2507 is newer; official tool usage improvement. But C2 8B has more capacity. In 8GB, C2 OOM risk. If we can run C2 with 4-bit QLoRA? Need check. Qwen3-8B 4-bit weight ~4.9GB. Dataset seq 1024. LoRA r=16 on 7 projections. Trainable params: for 8B, hidden 4096, layers 36? Qwen3-8B config maybe hidden 4096, layers 36, intermediate 12288, GQA 32Q/8KV. 7 proj: q,k,v,o,gate,up,down. Trainable r=16:
q: 4096*16 + 16*4096 = 131k
k/v: for GQA? k 1024? v 1024? Actually hidden 4096, num kv heads 8, head_dim 128 -> kv proj out 1024. k: 4096*16 + 16*1024 = 81,920; v same.
o: 4096*16+16*4096=131k
gate/up: 4096*16 + 16*12288 = 262k each? down: 12288*16+16*4096=262k. Total per layer ~1.2M. 36 layers ~43M. 8-bit Adam optimizer: 2 states * 1 byte? Actually AdamW8bit stores 2 states 8-bit? Plus fp32 master? PagedAdamW8bit stores 8-bit states and fp32 params? LoRA params maybe 43M * 4 bytes params = 172MB; grad 172MB; optimizer states maybe 86MB? More like <1GB. Activation with gradient checkpointing: for 8B, seq 1024, batch1, hidden 4096. Checkpointing stores layer inputs, roughly 36 * 1024*4096*2 bytes = 302MB if bf16? Plus attention temps during recompute maybe. But QLoRA with gradient checkpointing can fit. C2 7.4GB estimate maybe plausible. 8GB has 7435MiB free; total 8188, OS etc. Need leave margin. Could use 4-bit base, bf16 compute, gradient checkpointing, batch size 1, seq 1024, paged optimizer, maybe offload? No CPU offload? Not mentioned. Could use Unsloth? Not mentioned. Could reduce seq length? The eval prompts may be long? Need not.

"确保最优" maybe means choose C2 if it fits. But if OOM, fallback C1. However Q3 demands smoke判据: what量到继续/退C1. We can define: run a 20-step smoke with **exact training config** on C2: QLoRA NF4 double quant, bf16, seq=1024, bs=1, grad acc=8, r=16, 7 proj, gradient checkpointing, PagedAdamW8bit. Gate: peak reserved < 7000 MiB? Need leave > 435 MiB. Or measured `torch.cuda.max_memory_reserved()` <= 7000 MiB and no OOM over 3 seeds? Actually "什么量到就继续/退 C1". We can set: if peak reserved <= 6900 MiB and no CUDA OOM in 50 steps, continue C2; if > 7000 or OOM,退C1. But if C1 also maybe. Need "唯一判据". Also include no silent降级: if OOM, don't auto reduce seq/bs/rank; record and switch to C1. But user says no静默降级. We can say OOM = fail C2, not modify config.

Need Q4 freeze/register. Need executable list: 1 file + 1 assertion. We need know repo has docs/v3-preregistry.jsonl by factor. Need freeze base identity: model repo commit hash/revision, tokenizer hash, quantization config, chat template hash, dtype, device, package versions, training config, dataset hashes, eval cf4-cf7 hashes, baseline numbers. New baseline = new base. Need register before training: new preregistry entry with factor "base_model" levels, primary metric macro, seeds, WIN threshold +1.5pp. But "1 个文件 + 1 条断言级别". We can propose create `docs/mc4-base-switch-prereg-<date>.json` containing:
- `line_id: mc4-base-switch`
- `base_model`: `Qwen/Qwen3-8B` revision commit
- `teacher_data`: none or distill v2? 
- `eval_suite`: cf4-cf7 paths + sha256
- `scorers`: hash
- `prompt_builder`: hash
- `training_config`: exact
- `baseline`: zero-shot? or 3B? For new base, need establish **new base baseline** under same eval before any training: zero-shot or 4-bit no-LoRA? Actually baseline for new line should be new base with same QLoRA? The WIN criterion macro >= +1.5pp over its own baseline? If switching base, cannot compare to 3B 164? The user asks "换完底座与 164 不可比而不自知". We should freeze: (a) legacy 3B baseline remains 164 for old line; (b) new底座 zero-shot baseline measured under cf4-cf7 with same build_prompt and scorers, before training; (c) trained new base baseline. The primary comparison for WIN should be new base's **zero-shot** or **QLoRA no distill?** Hmm. In distillation, student baseline = 3B base? In current baseline = 3B macro 164 likely zero-shot? They train QLoRA? The project = local Qwen2.5-3B + QLoRA. Baseline = 3B宏均164. Six failures of data-side training. The WIN = macro ≥ +1.5pp (4 seed). So baseline is pretrained 3B under eval? Or current trained? They mention "冻结尺 cf4–cf7; 基线 = 3B 宏均 164". Likely zero-shot baseline. Training aims improve via QLoRA. Distillation v2 would train 3B. If switch base, new baseline = new base zero-shot. Need compare to its own zero-shot, not 164. But user wants keep comparable? The only fair is within-base improvement. Cross-base absolute can be reported but not WIN. Need assert: any claim "换底座成功" must be against **same-base zero-shot** under identical frozen eval; cross-base vs 3B is diagnostic only, not WIN. That's important.

Q5 observable signals that换底座本身就是错的. Need specific signals. Possibilities:
- After C2 smoke passes but training on distilled v2 data shows **zero-shot capacity gap does not translate to learnability**: e.g., on pilot 30, student's eval improvement ≤0 across all seeds and training loss reaches deterministic lower bound? Hmm.
- More specific: If C2 (8B) zero-shot on cf7 is already ≥ teacher? No, not.
- If C2 zero-shot macro is lower than 3B 164? Then capacity prior not aligned; switching base loses. But maybe 8B zero-shot should be higher. If C2 zero-shot macro < 164 (3B) on same eval, that's a red flag: base change not capacity gain. But due prompt/template differences? Need compare after applying same chat template? Still observable. But Qwen3 non-thinking vs Qwen2.5 different. If C2 zero-shot macro < 164, stop and return 3B+distillation? Maybe.
- If the failure is not capacity but **prompt format / tool-call syntax / scorer mismatch**: C2 zero-shot fails on same tasks not because capacity, but because its output format different (e.g., Qwen3 uses different tool call tags) and QLoRA can't fix? Need maybe.
- If the residual errors are **deterministic data/尺子/prompt** not capacity: After C2 zero-shot on cf7, if the same cases that failed in 3B still fail? Wait §31 already shows deepseek solved iwencai_news and cl_tsign. So those are capacity. But other tasks? If C2 zero-shot still fails same cases as 3B, then capacity not bottleneck for those; switching base won't help. But Q5 asks signal that换底座本身错 = should stop and return 3B+distill. Could be: C2 zero-shot on cf7 does **not** recover the §31老师净胜 cases beyond threshold. Specifically if C2 zero-shot on the exact §31 probe cases (iwencai_news, cl_tsign) fails to improve over 3B by at least e.g., +20pp absolute on iwencai_news or +15pp on cl_tsign, then the 8B base does not capture the capacity gap. But C2 is 8B, teacher deepseek-v4-flash much larger. If 8B doesn't show capacity gain, 4B won't. Then switching base is wrong; use distillation from large teacher into 3B. This is a good observable signal. Need define exact signal before training: zero-shot C2 on cf7 must reproduce at least half the teacher delta on the two §31 diagnostic tasks: iwencai_news ≥ (0+80)/2 = 40% and cl_tsign ≥ (61+100)/2 = 80.5%? Or maybe if C2 fails to beat 3B on those by ≥20pp, stop. But Q3 smoke is VRAM; Q5 is after base switch. We can propose "capacity transfer gate": C2 zero-shot on §31 probe set: `iwencai_news` ≥ 40% and `cl_tsign` ≥ 80%, and macro cf7 ≥ 3B cf7 + 5pp. If not, switching base is wrong; stop and return 3B+distillation. Need ensure not "效果不好" vague. This is concrete.

Need address D1-D5. The user asks "请逐条裁（⛔ 别顺着我；宁可说'你问错了'）". We need explicitly adjudicate each D and Q. We can say some questions are malformed. E.g., Q1 "该选哪个底座" if no smoke, cannot choose? But they demand唯一判据. We can choose C2 as primary with hard gate; C1 as fallback. But Q1 asks 点名 C1/C2/C3之一或第四选项，并给唯一判据. We can answer: **C2（Qwen3-8B）**，不是 C1/C3；唯一判据 = 在冻结 cf7 的 §31 探针题上，C2 零样本必须把 `iwencai_news` 从 0 拉到 ≥40% 且 `cl_tsign` 从 61% 拉到 ≥80%，并且 cf4–cf7 宏均不低于 3B+5pp；否则不换。 But if C2 OOM, fallback C1? But Q1 asks choose one. We can say primary C2; C1 only as OOM fallback after C2 fails smoke, but if Q1 must点名, C2. However if C2 OOM risk, maybe C1 is safer and can run distillation. But D2 says 4B may不够. Since "追求最优" not "最稳", choose C2. The unique判据 for selection should be capacity gain, not VRAM. VRAM is gate. But if C2 OOM, cannot. Hmm.

Maybe better: Q1 choose **C2 = Qwen3-8B** as the only底座候选，因为唯一判据是"在8GB上能通过§31容量探针的零样本复现率"，而C1 4B无法满足D2的容量夹逼，C3同族但无2507/2504代工具能力增益。C1是退路，不是候选。 But if smoke fail OOM, then C1? That contradicts "C1不是候选". Could say if C2 OOM, the correct action is not C1; it's stop base-switch and return 3B+distill, because C1 doesn't pass capacity判据. But Q3 asks "什么量到就继续/就退 C1" — user expects C1 fallback. But we can reject premise: 退C1不是合理退路，退C1会落入夹逼的弱侧。 Should we? The prompt says Q3: "在8GB + 4-bit QLoRA下，容量增益 vs OOM风险怎么裁？给一条冒烟判据（什么量到就继续 / 就退 C1）". They explicitly ask退C1. We can overturn: 退C1是错误选项；若C2 OOM，退到蒸馏，不是C1。 But maybe they want a decision. Need decide.

Let's think from optimization. The user's stated new裁决: "要走,确保最优". They have long instruction: distillation/training must do, succeed, long-term. They have frozen distillation v2. They have a strong signal that large teacher can solve. The optimal line might be:
1. Do **not** switch base yet. First execute frozen distillation v2 pilot on 3B. Because it is already frozen, cheap, directly tests "3B学得到", preserves baseline. If pilot passes G1-G5, continue to scale; no base switch needed. If pilot fails due to capacity, then switch to C2 and use the same teacher data (or re-run teacher data for C2). But user explicitly approved换底座. Hmm.
2. If "换底座" is approved, the optimal is **C2 + distillation v2 teacher data**, not C2 + new data. Base switch is the capacity lever; distillation is the data/transfer lever. They are complementary, not either/or. Order: first run C2 zero-shot + smoke to establish new baseline and VRAM. In parallel? Single card serial. We should first run C2 smoke and zero-shot eval (cheap inference) before any training. Then run frozen distillation v2 pilot on C2? But distillation v2 frozen was for 3B? The frozen doc likely defines student? If it's for 3B, using C2 student may violate freeze? Need check. Distillation v2 frozen: teacher only produces prompt+canonical; criteria compiled. It may be student-agnostic? It says 30条 pilot才放大. It may target 3B. If new底座, can reuse teacher data but need re-freeze student-specific config. The user D5 asks maybe换底座+蒸馏共用同一批老师数据. We can say yes, teacher data is student-agnostic if prompt/canonical are frozen; but v2 freeze binds student=3B? Need not know. The doc "mc4-distill-v2-frozen" likely includes student? It says 老师只产 prompt+canonical, criteria确定性编译; 30 pilot. Could be training recipe for 3B. Changing student to 8B requires new prereg and new baseline, but teacher data can be reused if prompt/canonical hashes same. However "冻结件逐字 今夜不执行/不是执行许可" means need user execution许可. The new裁决 "换底座，追求最优" may not authorize distillation execution. We need be careful. The user asks this round only what is optimal shape of this line. We can propose.

Need answer Q2: "换底座" vs "蒸馏"哪个是主杠杆? I think **蒸馏是主杠杆，换底座是容量保险/上限扩展**? But user said换底座. Let's reason. They have 3B baseline 164, six failures. §31 shows large model solves iwencai_news and cl_tsign. Distillation v2 aims to move that capability into 3B. If 3B can learn, no need base switch. If 3B cannot learn (capacity), base switch needed. The optimal shape is not choose one; it's **先蒸馏 v2 pilot 在 3B 上拿可学习性读数；若 pilot 失败且失败模式集中在容量，才换 C2，并把同一批老师数据用于 C2**. But user approved换底座. Which is main? Maybe "换底座" is the **enabling lever** because D2 says 3B may not learn; distillation into 3B might fail due capacity. If capacity gap is real, no amount of distillation can make 3B learn things it cannot represent? But 3B can learn a lot; 0->80 might require capacity. The probe only shows teacher can. Distillation can sometimes teach smaller models. Need empirical. The frozen distillation v2 pilot is exactly designed to test. It is already frozen, no new base. Running it first is **falsification of "3B学得到"**. If it passes, base switch unnecessary. If it fails, base switch justified. This is the most rational order. But user says "换底座，追求最优"; maybe we can say "用户批的换底座不等于现在切C2。最优形状是先执行已冻结的3B蒸馏pilot；它是唯一能决定换不换底座的判决实验。换底座不是主杠杆，而是蒸馏失败后的容量救援。主杠杆是蒸馏；底座是条件杠杆。" But D1 says user对7B逐字说走. We should not ignore. Maybe phrase: "你要换底座可以，但本轮不能把换底座当主杠杆；主杠杆必须是蒸馏。若你把换底座当主杠杆，你作废164且未证8B学得到，违反'在变化前后读数相同的证据判不了这次变化'。" Hmm.

Let's examine constraints/reversals. They mention "容量不是瓶颈，底座先验已饱和——⚠那是断言、未实测". So previous claim capacity not bottleneck. §31 probe contradicts. New user says换底座追求最优. They want to know optimal shape. They ask Q2: "换底座与蒸馏哪个是这条线的最优主杠杆？给顺序". I can answer: **主杠杆=蒸馏，底座=条件放大器**。顺序:
0. 不改底座，先执行已冻结的 distillation v2 的 30条 pilot（若用户未给执行许可，则把它作为第一步请求许可；本轮不执行）。 This tests learnability on 3B.
- If pilot passes G1-G5: continue v2 scaling on 3B; do not switch base.
- If pilot fails with capacity signature (teacher solves, 3B student cannot fit even after canonical distillation; errors concentrated on §31 tasks; training loss plateau?): then switch to C2, re-freeze new-base prereg, measure C2 zero-shot baseline, reuse same teacher prompt+canonical hashes, run pilot on C2.
This order avoids作废3B基线 before evidence. It respects "一定要做蒸馏训练", "确保最优". But user explicitly says "要走,确保最优" maybe wants base switch. Hmm.

Alternatively, if user insists "换底座" now, order:
1. C2 smoke VRAM.
2. C2 zero-shot baseline + §31 capacity gate.
3. C2 QLoRA with distillation v2 teacher data.
But then distillation is still main? Actually base switch first because it changes capacity; distillation data then trains. But if C2 fails capacity gate, stop. This is also plausible.

Which is more "最优"? We need decide. The phrase "本轮只问一件：用户刚批「换底座，追求最优」，这条线的最优形状是什么。" They likely want to plan the base switch. They ask Q1 which base. Q2 which main lever. They suspect D1 distillation may be optimal. They want us to adjudicate. We can say "你问错了：把'换底座'和'蒸馏'当二选一/主次是错。它们不是同一因子。底座=容量先验，蒸馏=把老师能力变成学生可学信号。最优形状是 C2 + 蒸馏 v2 老师数据；但执行顺序必须先用已冻结蒸馏 v2 在 3B 上做判决 pilot，除非用户明确放弃3B线。" Hmm.

Need be decisive. Let's plan final structure:
- Opening: 裁决总览: 不要现在三选一；先判 D1。若必须点名底座，Q1=C2。主杠杆=蒸馏，底座=条件杠杆。顺序：先3B蒸馏v2 pilot（判决实验），再决定换不换；若用户裁决不可违抗要换，则 C2 冒烟→零样本容量门→C2蒸馏pilot。C1/C3不选。
- Then逐条 D1-D5 and Q1-Q5.

Need justify each.

Let's reason deeply about Q1. Which base? C2 Qwen3-8B. Why not C1? Because §31 teacher is far larger than 8B; 4B only +29% over 3B, likely insufficient to close 0->80. C3 Qwen2.5-7B is older, no 2507 tool usage, and 7B VRAM close but capacity less than 8B. C2 has 8B dense, 2504, agent capability, tool/non-thinking switch. 4-bit weight 4.9GB; VRAM estimate 7.4GB贴上限 but with exact config may pass. Unique判据: C2 must pass a **capacity gate** on §31 probe before being adopted: zero-shot C2 on frozen cf7 same build_prompt/scorers must achieve `iwencai_news` ≥ 40% (half teacher delta) and `cl_tsign` ≥ 80% (half teacher delta) and macro cf4–cf7 ≥ 3B macro +5.0pp. If not, don't switch; return to 3B+distillation. Wait Q1 asks "该选哪个底座？并给唯一判据". The unique判据 for selecting C2 is "在8GB QLoRA冒烟中不OOM且零样本容量门通过". But "唯一" maybe should be single metric: `peak reserved <= 7000 MiB`? No, selection between bases should be capacity, not VRAM. VRAM is feasibility. Could give unique判据: "选 C2 的唯一判据 = 在冻结 cf7 的 §31 两道诊断题上零样本复现老师增益的一半；不满足就无底座可换。" This is capacity. For OOM, Q3.

But if C2 OOM, can we still choose C2? No. So unique判据 must include feasibility? Maybe "唯一判据是：C2 在 exact 4-bit QLoRA 配置下通过 50-step smoke 且零样本 cf7 增益达门；两个条件缺一不换。" But that's two. User asks唯一判据. We can define composite gate? Hmm.

Maybe choose C1? If C1 comfortably fits, and Qwen3-4B-2507 has tool usage improved. But D2 says 4B may not enough. If capacity is main, 4B insufficient. So C2 is the only one with chance. If C2 OOM, then no base switch is justified; go 3B+distillation. So Q1: C2,唯一判据 = "C2 必须在同一 cf7 探针上零样本把 iwencai_news 从 0 拉到 ≥40% 且 cl_tsign 从 61% 拉到 ≥80%；否则不选任何底座，回 3B+蒸馏。" That doesn't address OOM. Q3 handles OOM: if OOM,退到蒸馏 not C1. We can say C1 is not a fallback for capacity; it's only a fallback if C2 OOM and the capacity gate is relaxed? But user asks Q3 "退 C1". We can say "我拒绝'退C1'这个动作：若C2 OOM，退C1是静默降级到弱容量，违反'确保最优'。正确动作是停止换底座，回3B+蒸馏，或改硬件。若你硬要C1，需先证明C1也过同一容量门，否则不选。" That is strong, not顺着. But the user specifically asks "什么量到就继续/就退 C1". We can answer: 冒烟判据: 继续C2 if peak reserved ≤ 7000 MiB and no OOM over 50 steps and one full seq=1024 forward/backward; 退C1 if OOM? But we just said not. Maybe "若必须给退路，C1 不是退路；退路是 3B+蒸馏。若组织上必须二选一，则 C1 只在 C2 OOM 且 C1 也过容量门时才允许，否则停。" But Q3 wants direct. We can frame: "若你坚持要给 '退C1' 条件：仅当 C2 OOM 且 C1 在同一零样本容量门上达到 iwencai_news ≥20%、cl_tsign ≥70% 时，才退 C1；否则停。但这已经不是'最优'，只是次优。"

Need maybe provide a concrete smoke判据:
- Use exact training config. Warmup 50 optimizer steps with real batch from frozen training set, not random. Record `torch.cuda.max_memory_reserved()` after step 50.
- Continue C2 if `max_memory_reserved() ≤ 7000 MiB` (leaves 435 MiB headroom) and no OOM and `torch.cuda.memory_allocated()` stable (no monotonic growth) and step time not >? Maybe not needed.
- If OOM or reserved > 7000 MiB at any of 50 steps: C2 fail. Do not reduce seq/rank/bs silently. Record config hash. Then either stop base-switch or if pre-approved fallback C1, repeat exact smoke on C1.
- Why 7000? 7435 free - 435 margin. Could set 7200? Need leave room for CUDA context/fragmentation. 7435 total free. 7000 leaves 435 MiB. Maybe too tight? 8GB total, free 7435. If reserved 7000, actual might OOM due fragmentation. Better set ≤6900 MiB. But 7.4GB estimate = 7577 MiB, so if estimate true, OOM. Need gate. 6900 leaves 535 MiB. We can choose 6900. But if C2 needs 7.4GB (7577 MiB), it will fail. That may mean C2 not feasible. Then what? If C2 not feasible, "确保最优" maybe impossible on hardware. Could use C1. But D2 says 4B may not enough. Maybe the optimal is not C2 due hardware. Hmm.

Let's estimate more accurately. RTX 4060 Laptop 8GB: total 8188 MiB, free 7435 MiB. If PyTorch CUDA context uses ~300-500 MiB. Model 4-bit weights Qwen3-8B ~5.0GB = 5120 MiB. LoRA params/grad/optimizer maybe 500 MiB. Activations with gradient checkpointing seq1024 bs1: For 8B, hidden 4096, layers 36. Checkpointing saves input to each layer: 36 * 1024 * 4096 * 2 bytes = 302 MiB. Plus attention during recompute: per layer maybe batch*heads*seq*seq? For 32 heads, seq1024, bf16: 32*1024*1024*2 = 67 MB per layer? But with flash attention? If using SDPA, memory maybe not full matrix. If not, huge. QLoRA likely uses gradient checkpointing. During forward, logits: seq* vocab (151k) * 2 = 309 MB. During backward, some. Total maybe 6.5-7.5GB. Could fit if using flash attention and paged optimizer. But Qwen3-8B with 262k vocab? Actually Qwen3 vocab 151k. Logits 1024*151k*2=309MB. If seq 2048, 618MB. So 7.4GB estimate plausible. 8GB might be feasible with batch1 and GC. Many people run QLoRA 7B on 8GB with seq 512-1024. 8B maybe okay. So C2 not crazy.

Need mention "8-bit PagedAdamW" only optimizer states for LoRA, not full. C2 weight 4.9GB, activations 1.5GB, overhead 0.7, total ~7.1. Could pass. Good.

Q4: freeze/register. Need design executable. We can propose:
- File: `docs/mc4-base-switch-prereg-<UTC>.json` (or append to `docs/v3-preregistry.jsonl`). But user asks 1 file + 1 assertion. Maybe one file = `docs/v3-preregistry.jsonl` append entry. Assertion = "任何新底座训练结果只有在 `base_model.revision` + `tokenizer.sha256` + `chat_template.sha256` + `eval cf4-cf7.sha256` + `build_prompt.sha256` + `SCORERS.sha256` 与 prereg一致时才可进入 WIN 判定；否则标记 `unregistered` 不得比较." That's a single assertion. But they ask "必须同时冻结/登记什么？给可执行清单（1 个文件 + 1 条断言级别）". So list contents and the assertion. We can say:
  - 文件：追加到 `docs/v3-preregistry.jsonl` 一条 `event=base_switch_prereg`，字段:
    `line_id`, `base_model`, `hf_repo`, `revision_commit`, `tokenizer_sha256`, `chat_template_sha256`, `quant_config`, `lora_config`, `optimizer`, `seq_len`, `batch`, `grad_accum`, `seeds[4]`, `train_data_sha256`, `teacher_data_sha256` (if distill), `eval_suite cf4-cf7` each sha256, `build_prompt_sha256`, `SCORERS_sha256`, `baseline`: new base zero-shot macro, `legacy_baseline`: 3B 164, `win_rule`: same-base macro >= zero-shot +1.5pp, `comparison_to_3B`: diagnostic only.
  - 断言: "若上述任一 sha256 与运行时不一致，训练结果不得写入结果表，不得与164或新基线比较；自动置 `invalid`." This is one assertion. Also "cross-base vs 3B not WIN". Maybe two assertions? We can phrase as one: "只有同底座、同冻结尺、同 prompt/scorer 的零样本基线才是 WIN 基线；3B 的164只作诊断，不得作新底座 WIN 比较." That's important.

Q5: observable signals that换底座本身就是错的. We can propose exact gate:
- If after C2 zero-shot under same eval, §31 diagnostic tasks do **not** show capacity recovery: `iwencai_news < 20%` or `cl_tsign < 70%` or cf4-cf7 macro < 3B macro (164) +? Actually if C2 zero-shot doesn't beat 3B, capacity hypothesis false. Then stop base switch.
- If C2 passes zero-shot capacity but after QLoRA distillation pilot (30条) over 4 seeds, **no seed** improves over C2 zero-shot by ≥1.5pp on cf4-cf7 macro, and failures are still on the same cases, then base switch is wrong: the bottleneck is not base capacity but distillation/training ability. Return to 3B+distillation? Wait if C2 can't learn, maybe 3B also can't. But signal "换底座本身错" = capacity gain did not translate into trainability. Stop and return 3B+distillation? But if C2 can't learn, 3B likely can't. Maybe return to diagnosis. However Q5 asks "该停手回 3B+蒸馏". So signal could be: C2 zero-shot capacity gate fails; then换底座错，回3B+蒸馏. That's before training. Another signal: C2 zero-shot passes but **only on tasks not in cf4-cf7?** Hmm.
- Also if the training data/teacher canonical is unchanged and C2 learns nothing more than 3B (delta between C2+distill and C2 zero-shot is ≤0), then the issue is not base. But would that mean换底座错? Yes, because extra capacity didn't help learn. Stop base switch, return 3B+distill? But if 3B+distill also failed, then neither. But user asks signal. We can give two-stage: first signal before training: C2 zero-shot fails §31 half-delta. Second after pilot: C2+distill vs C2 zero-shot fails to reproduce 3B+distill vs 3B zero-shot? Hmm.

Need also address "容量不是瓶颈，底座先验已饱和" assertion. We can say that assertion is dead: §31 probe already falsifies "底座先验已饱和" for those two tasks, but does not prove "3B学得到". So capacity is a candidate, not established.

Need maybe talk about "可见的阈值会被优化掉". If we set threshold 40% on iwencai_news, the system might optimize to it? But it's a gate, not training objective. Need ensure thresholds are not used for model selection after seeing results? Pre-register before. We can say thresholds must be pre-registered in file before any C2 run. "可见阈值会被优化掉" means don't let training see gate. So gate file and eval not used in training. Also "代理量当锚点会双向错": don't use VRAM estimate as capacity; use measured zero-shot. "半个修复比没有修复更误导": don't half switch base without re-freeze. "判据粒度不得粗于事实粒度": per-task not macro only. "优化类任务没有完成只有停止": define stop conditions. "修好一个故障，会移除依赖它的隐性路径": maybe when fixing VRAM, you might remove fallback? Not sure. "一条不在自动通路上的断言=不存在": assertion must be in CI/precheck script. So Q4 must place assertion in official entry `scripts/mc4_distill_v2_precheck.py` or new script. We can mention the assertion must be executable in precheck, not doc-only.

Need maybe produce a final answer with sections:
1. 总裁决（一句话）
2. D1-D5 逐条裁
3. Q1-Q5 逐条裁
4. 可执行清单/门

Let's decide final positions firmly.

Possible final stance:
- **D1**: 对一半。蒸馏不是与换底座并列的二选一，而是必须先做的判决实验。换底座作废3B基线且未证8B学得到；因此把它当主杠杆违反"在变化前后读数相同判不了变化"。但用户说"7B走"不能解释为"跳过冻结的3B蒸馏v2 pilot"。
- **D2**: 成立。3B→4B +29% 不够；若容量是主因，必须8B或更大；4B/C3是弱侧。C3同族但老，不选。
- **D3**: 顺序：先3B蒸馏v2 pilot（若已获执行许可）；若未获，先写执行许可？本轮不执行。若用户强制换底座，则先 C2 VRAM smoke + zero-shot capacity gate，再 C2蒸馏pilot。不能并行，单卡串行；但"并行"在这里等于无意义。
- **D4**: 必须重新冻结新底座身份、tokenizer/chat template、量化/LoRA/优化器、数据集/老师数据、cf4-cf7/build_prompt/SCORERS、四 seed、新零样本基线。写入 `docs/v3-preregistry.jsonl`。断言：非同底座零样本基线不得作 WIN 比较；3B 164降级为诊断，不是新底座 WIN 基线。必须在自动 precheck 中执行。
- **D5**: 对。正解不是三选一，而是 C2 + 蒸馏 v2 老师数据。但老师数据必须 student-agnostic；若冻结件绑定3B，需新预注册但不改老师 canonical/prompt 哈希。先3B pilot 若过则不需要换底座；若不过再 C2 复用同一老师数据。

Q1: **C2**. 唯一判据: C2 在冻结 cf7 的 §31 两道诊断题上零样本复现老师增益的 ≥50%：`iwencai_news ≥40%`、`cl_tsign ≥80%`；否则不换任何底座。 Maybe also cf macro? But Q1 wants unique. We can say "唯一判据是这道容量门；VRAM只是执行门，不是选型判据。" But if C2 fails VRAM, it can't be selected. We can include in Q3. Hmm. The unique selection judge should be capacity. We'll say "唯一判据：半老师增益容量门。VRAM不参与选型，只参与是否执行。" Good.

Q2: **主杠杆=蒸馏；换底座=条件杠杆/放大器**。顺序:
1. 先跑 3B 的已冻结蒸馏 v2 30条 pilot（若未获执行许可，先申请；不执行本轮）。
2. 若 G1-G5 过：继续 3B 放大；不换底座。
3. 若 pilot 失败且失败集中在 §31 容量题：换 C2，按 Q1 容量门验零样本；过门后复用同一老师 prompt+canonical，重新预注册 C2 训练配置，跑 C2 蒸馏 pilot。
4. 若 C2 容量门不过：停止换底座，回 3B+蒸馏或重新定义问题。
This gives order. But user said "用户对7B走". We can say "若用户把'换底座'设为不可协商，则把上述 1 替换为 C2 零样本容量门；但主杠杆仍是蒸馏，不是裸换底座。裸换底座不产生 WIN，只会作废基线。"

Q3: 夹逼裁:
- 容量增益优先于OOM？ No, OOM是硬门。若C2 OOM，不能选。 But C1是弱容量，不能解决夹逼。 So:
  - 冒烟: exact config, 50 steps, real data, seq=1024, bs=1, grad_accum maybe 8, GC on, PagedAdamW8bit, r=16, 7 proj, NF4 double quant bf16.
  - Continue C2 iff `torch.cuda.max_memory_reserved() ≤ 6900 MiB` AND no OOM AND no monotonic memory growth (last 10 step reserved - first 10 <= 100 MiB). 
  - Fail C2 if OOM or reserved > 6900. 不允许静默降 seq/rank/bs. 
  - 退 C1? 我的裁决：**不退 C1**，除非 C1 先过同一容量门（iwencai_news ≥20? cl_tsign ≥70?）。否则退 3B+蒸馏/停。 If forced: C1 only if C2 OOM and C1 passes capacity gate at half? Wait C1 is 4B; if C2 fails capacity gate, C1 likely fails. So退C1是错误。 We can state "退C1不是这条线的合法 fallback；它会在容量判据上更差。正确 fallback 是停止换底座，回 3B+蒸馏。若组织上必须用C1，需重新预注册并把它标为次优线，不得称'确保最优'." This is strong.

But user explicitly Q3 asks "什么量到就继续 / 就退 C1". We can answer with both: continue if ≤6900; if >6900/OOM, C2 fail. If a fallback is required, only then run C1 smoke; C1 continue if ≤6900 and zero-shot capacity gate (lower? same?) But we said same gate; C1 likely fails. Hmm. Let's include "退 C1" condition: C2 OOM and C1 冒烟 ≤6500 MiB (since 4.5GB estimate, should be comfortable) and C1 zero-shot iwencai_news ≥20% / cl_tsign ≥70% (if not,停). But this contradicts "C1 not optimal". We can label as "次优退路，不叫确保最优". Maybe fine.

Q4: as above.

Q5: Signals:
- Pre-training: C2 zero-shot fails capacity gate: `iwencai_news < 40%` or `cl_tsign < 80%` on exact §31 prompts. Then换底座本身错；停，回3B+蒸馏.
- Post-pilot: C2+distill v2 vs C2 zero-shot on cf4–cf7 macro improvement across 4 seeds: `median_delta < +1.5pp` and at least 3/4 seeds ≤0, while 3B+distill pilot showed positive? Hmm. If C2 does not improve, capacity didn't translate. Stop and回3B+蒸馏? But if 3B+distill also failed, maybe stop all. We can phrase: "C2+蒸馏 pilot 相对 C2 零样本的增益，不高于 3B+蒸馏 pilot 相对 3B 零样本的增益 + 0.5pp" then extra capacity is not buying learning;换底座错. Return to 3B+蒸馏. But we may not have 3B pilot result if skipped. Hmm.
- Another signal: C2 zero-shot solves §31 tasks but **not** cf4-cf7 other tasks; the base switch only moves capability to tasks already solved? Actually if it solves diagnostic but no macro improvement, then capacity not bottleneck for macro. Stop.
- Also if C2 QLoRA training loss goes down but eval macro not up (memorization?); not necessarily base wrong.
- Specific: If C2 zero-shot already passes capacity门, but C2+distill fails to beat C2 zero-shot by +1.5pp on **the same diagnostic tasks**, then training/data lever is weak, not base. But Q5 asks换底座本身错. Pre-training gate is clean.

Need mention "可见阈值会被优化掉": Pre-register gates before running C2; don't allow gate to be used as training target; eval not in training. "代理量当锚点会双向错": VRAM estimate not capacity; use measured zero-shot. "一条不在自动通路上的断言=不存在": put assertion in `scripts/mc4_distill_v2_precheck.py` or new `scripts/mc4_base_switch_precheck.py`; CI fails if missing. We can recommend adding to official entry script.

Need maybe mention "hf-mirror http 200" not enough. Need pin commit hash via mirror? HuggingFace.co timeout. Need use hf-mirror. But freezing requires revision. We can say before download, resolve commit hash via mirror API; if cannot, the base is not freezeable and cannot enter pre-registry. This is important. C2 and C1 have no local snapshot. Need download. But Q1 maybe.

Need maybe discuss C2's thinking mode. Qwen3-8B 2504 has thinking/non-thinking. For tool_call/classify/extract/format deterministic scoring, enable_thinking=False. Must freeze chat template with `enable_thinking=False`. C1 only non-thinking. C2's thinking mode could produce long CoT and break format. So training/inference must disable thinking. Include in prereg.

Need maybe discuss chat template differences. Qwen3 vs Qwen2.5. The frozen `build_prompt` may use Qwen2.5 chat template? If switching base, must use new tokenizer/chat template. But eval must remain same? Actually prompt building may depend on tokenizer. The user says §31 used same `build_prompt` with deepseek? Maybe build_prompt returns text prompt not model-specific? If base switch, chat template changes. Need freeze. "同一条 build_prompt" for deepseek maybe just text. For Qwen3, `apply_chat_template` may differ. Need assert: if `build_prompt` includes tokenizer-specific template, it must be re-frozen. But to compare to 164, use same textual prompt and scorer; model-specific tokenization is part of base. The baseline 164 was under Qwen2.5 chat template. Cross-base comparison is diagnostic only. Good.

Need maybe answer "Q1 唯一判据" more concretely:
- Before any training, run zero-shot C2 on cf7's two diagnostic task subsets: `iwencai_news` and `cl_tsign`. Use exact same `build_prompt` text and `SCORERS`. Gate: `iwencai_news >= 40` and `cl_tsign >= 80`. Why half? Because teacher delta: 0→80 half=40; 61→100 delta=39 half=19.5 -> 80.5. Use ≥80.5 maybe. Set ≥80. If passes, C2 captures at least half capacity gap. If fails, C2 doesn't capture large model capacity; switching is wrong. This is unique.
- Also need C2 not OOM? That's Q3. So Q1 selection judge = capacity gate. Q3 execution judge = VRAM smoke. Good.

Need maybe mention "4 seeds" for pilot. Distillation v2 pilot 30条. WIN = macro ≥ +1.5pp (4 seed). For new base, baseline zero-shot. Need per-task? Macro is average. But "判据粒度不得粗于事实粒度": use per-task first, then macro. Could say Q4 assert per-task deltas stored; macro alone insufficient.

Need maybe address "容量不是瓶颈，底座先验已饱和" assertion: We can say this assertion is now retired. It was unmeasured. §31 shows capacity gap on two tasks. But "3B学得到" remains unmeasured. So the correct next measurement is distillation pilot, not base swap. If user insists base swap, C2 capacity gate.

Need maybe mention C3: Qwen2.5-7B-Instruct is same family as 3B; it may allow continuing with Qwen2.5 chat template and baseline? But baseline still different model. It has 7B, older. It might be more compatible with existing prompt/scorer. But capacity less and no 2507 tool improvements. Not optimal. C1: 4B newer tool usage, low VRAM, but +29% capacity. Not enough. C2: 8B, agent, capacity, but OOM risk. So C2.

Need maybe mention "第四选项": C2 but not QLoRA? Maybe full fine-tune? No, 8GB not. Or use GGUF? Not training. Maybe "C2 + CPU offload"? But single card, no. Or "Qwen3-8B with Unsloth/FlashAttention" as fourth? The user asks C1/C2/C3之一或第四选项. We can say "若允许第四选项，C2 的变体：Qwen3-8B + Unsloth/FlashAttention + gradient checkpointing; 但仍算 C2，不是新底座。若 C2 OOM，第四选项不是 C1，而是停止换底座/上更大卡." Good.

Need maybe discuss "单卡8GB串行" and "并行=实际顺序". D3: 不能并行。先做判决实验。 If user wants both, serial order: 3B distill pilot → C2 smoke → C2 zero-shot gate → C2 distill pilot. But if user says换底座 now, order: C2 smoke → C2 zero-shot gate → C2 distill pilot. The 3B distill pilot can run after? But if C2 passes, 3B pilot unnecessary? Hmm. The long instruction says distillation must do. We can say "3B pilot 是判决实验，不是可选。先跑它，能避免作废基线。若用户禁止，则 C2 gate 取代判决实验。"

Need final answer be concise but detailed enough. Desired oververbosity 5. We can structure with headings. We need not be too long but include all.

Let's formulate final.

Potential final text:

> 总裁决：你问“三选一”前问错了一层。换底座不是主杠杆，蒸馏才是；底座是条件杠杆。若必须点名底座：C2。顺序不是 C2 vs 蒸馏，而是先用已冻结蒸馏 v2 在 3B 做判决 pilot；若失败呈容量签名，再 C2，且复用同一批老师 prompt+canonical。C1/C3 不选。

Then D1-D5:
D1 裁：对一半。蒸馏优先，但用户“7B走”不等于放弃3B pilot。换底座会作废164基线；未证8B学得到前不能当主杠杆。
D2 裁：成立。4B +29%不够；若容量主因，C2或更大；C3老，C1弱。8B OOM是执行门，不是选型门。
D3 裁：顺序：3B蒸馏v2 pilot（需执行许可）→若容量失败→C2 smoke→C2零样本容量门→C2蒸馏pilot。不能并行。
D4 裁：必须重新预注册。文件 `docs/v3-preregistry.jsonl` 追加。断言：新底座 WIN 只对同底座零样本基线；164只诊断。
D5 裁：对。正解 C2+蒸馏复用老师数据；但 v2 若绑定3B，需新预注册。

Then Q1-Q5:
Q1: C2. 唯一判据: C2零样本在cf7 §31两题复现老师增益≥50%：iwencai_news ≥40%，cl_tsign ≥80%。不满足不换。
Q2: 主杠杆=蒸馏；换底座=条件杠杆。顺序 as above.
Q3: 冒烟判据: exact config 50 steps; continue if max_memory_reserved ≤6900 MiB and no OOM and stable. If OOM/>6900, C2 fail; 不静默降级。退C1? 不合法，除非C1过同一容量门且标次优；否则回3B+蒸馏/停。
Q4: file+assertion. List fields.
Q5: signals:
- C2 zero-shot capacity gate fail: iwencai_news <40 or cl_tsign <80 => 换底座错，停回3B+蒸馏.
- C2 passes but C2+distill pilot vs C2 zero-shot macro delta median < +1.5pp and per-task diagnostic no improvement, while C2 zero-shot already captured capacity => extra base not buying trainability; stop base switch, return 3B+蒸馏. Actually if C2 zero-shot captured capacity, then base switch might be good; if training doesn't improve, maybe training issue. But signal "换底座本身错" maybe before training. We'll phrase: "若 C2 零样本过容量门，但把同一老师数据放到 C2 上，四 seed 中至少 3 seed 相对 C2 零样本宏均 ≤0 且 §31 两题无净增，而 3B+蒸馏 pilot 有净增，则换底座错（8B容量未转化为可训收益）。停 C2，回 3B+蒸馏." This is specific. But if 3B pilot not run, compare? We can say run 3B pilot first, so you have it.
- Another signal: C2 zero-shot macro on cf4-cf7 < 3B 164 while diagnostic tasks improve? Hmm.

Need ensure "可观测" not vague. Use numbers.

Also mention "不造数": smoke uses real frozen data. "不静默降级": if OOM, no auto reduce seq/rank; fail and record. "不靠人自觉": put gates in `scripts/mc4_base_switch_precheck.py` or extend official entry. "一条不在自动通路上的断言=不存在": assertion must be in precheck script/CI, not doc.

Let's write in Chinese. Use terms "裁". Keep not too verbose but complete.

Need maybe mention "hf-mirror 200" and "revision commit" in Q4. If cannot resolve commit hash, cannot freeze. Add.

Let's ensure no contradictions:
- Q1 choose C2, but Q2 says main lever distillation. Is that okay? Yes: base choice C2 if switching; main lever distillation.
- Q3 says if C2 OOM,退C1 not legal unless C1 passes gate. But Q1 didn't mention C1. Good.

Need maybe include "C3不选" reason: same family Qwen2.5-7B, 7B but older, no tool usage 2507, VRAM偏紧, capacity less than C2. C1 not enough capacity. C2 only.

Need maybe mention "Qwen3-8B enable_thinking=False" in config. Add in Q4 fields.

Potential final answer:

```
总裁：...
【D1】...
...
【Q1】...
```

Let's draft with enough detail.

Need maybe address "第52轮" no need.

Let's write final now.
