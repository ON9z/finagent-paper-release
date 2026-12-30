# DeepSeek 咨询（2026-10-08）MC-4 第十五轮：训练语料怎么造 + 非泄漏判据

- 时间：2026-10-08 17:18:14
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，3485 字符

---

以下把 **MC-4** 读作你的主确认门①：`C0=202, net>=16, p<0.05`。

---

## Q1（语料怎么造）

**判：`good_of` 不能当唯一 SFT 目标。最终方案必须是「`good_of` 硬标签 + deepseek-flash 软解释」双源；主标签以 `good_of` 为准，deepseek 只做过 scorer 的解释/难例扩增。**

(a) **是，用 `good_of` 当训练目标就是拟合裁判答案函数。**
判据：在**模板不重叠**的留出集 H 上重跑同一 gate。
- 若 H 上 `net_H >= 16 且 exact McNemar p < 0.05` ⇒ 可改判为能力涨。
- 若只在 203 上涨、H 不涨 ⇒ 只是拟合裁判，不能算 MC-4 要的能力涨。
你现在没有 H，所以默认结论：**203 分数会涨，但不算能力涨；只能过分数门。**

(b) **在 203 这把尺上，`good_of` 优于蒸馏 deepseek-flash。**
理由：deepseek-flash 本身 192/203，有 11 条错；`good_of` 是 label-exact，直接覆盖 G1–G4。蒸馏只有在“模板不重叠留出集”上才可能赢，而你现在没有这把尺。按可验证目标，选 `good_of`。

(c) **两个都要的正确形状：**
1. 手写 N 条新实例（8 模板，槽位值与 203 不重合）。
2. 每条用 `good_of(task)` 生成 `y_hard`。
3. 每条调 deepseek-flash，用 `run.py._score_*` 解析其最终结构化答案：
   - 若得分 = 1：训练对 = `(prompt, deepseek 的 reasoning + y_hard 的最终答案)`
   - 若得分 = 0：训练对 = `(prompt, y_hard)`
4. ⛔ 禁止把 deepseek 整段输出直接当目标，除非它已过 scorer。

---

## Q2（非泄漏判据）

逐字不重合不够，因为空白/大小写/数字格式/同义槽位会漏。机械判据用下面三项：

| 检查 | 机械定义 | 变红条件 |
|---|---|---|
| 实例泄漏 | `fp(t)=sha256(template_id + canonical(slots) + good_of(t))`；`F_train ∩ F_eval = ∅` | 任何训练实例与 203 任一实例 `fp` 相同 |
| 模板泄漏 | `T_train ∩ T_eval = ∅` | 训练与 203 共用任何 `template_id` |
| 近重泄漏 | 同 `template_id` 下算 `J_slot = |slots_train ∩ slots_eval| / |slots_train ∪ slots_eval|` | 任一配对 `J_slot >= 0.8` 且 `good_of` 相同 |

**会变红的具体输入：**
- 把 `{"template_id":"classify_position","slots":{"before":0,"buy":800,"after":800},"answer":"开仓"}` 写进训练集 ⇒ 实例泄漏红。
- 训练实例仍用 203 的 8 个 `template_id` ⇒ 模板泄漏红。
- 训练槽位与 203 同模板下重合 ≥80% 且答案相同 ⇒ 近重红。

结论：实例检查可以绿；模板检查在你们共用 8 模板时**必然红**。所以 203 不是模板留出，只是槽位留出。

---

## Q3（留出集）

**判：203 不算 held-out，只算同分布测试。** 因为训练模板与 203 模板同一套，模型见过模板族，203 只是新槽位。

真留出集 H 的形状：
- `T_hold ∩ T_train = ∅`，即 H 使用**新模板**，不是 203 的 8 个模板。
- H 手写，至少 2 个新模板，每模板 ≥20 条。
- `task_id(H) ∩ task_id(203) = ∅`。
- `fp(H) ∩ fp(train) = ∅` 且 `fp(H) ∩ fp(203) = ∅`。
- 用 `evals/run.py` 同一套 `_score_*` 打分。
- 报告时：主门仍报 C0=202；能力门报 H。若 H 上 `net < 5` 或 `p >= 0.05`，不能声称能力提升。

如果写不出新模板，就不能造真留出集；此时只能诚实说“203 是同分布测试”。

---

## Q4（机制探针顺序）

**判：必须先跑极小探针 adapter。只有一种情况可跳过：你已有一个真实非空 adapter，且已证明合并不吃适配。**

跳过条件（三选一即成立，但必须机械可验）：
- `adapter_model.safetensors` 存在且 > 1 MB；
- `S(M_f16) - S(base_f16) >= 1` 在至少 32 条探针题上成立；
- `S(M_merge) - S(base_q4)` 与 `S(M_f16) - S(base_f16)` 不相等，差可观测。

否则必须探针。探针形状：
- 32 条新实例，8 条/类；
- `r=8, alpha=16, seq=512, lr=2e-4, 2 epochs`；
- 目标不是分数，是验证 `S(M_f16) != S(base_f16)` 且 `S(M_merge) != S(base_q4)`。
- 若两者差为 0，说明合并/量化管线坏了，**不要上完整语料**。

探针通过后，再按 Q5 上完整语料。

---

## Q5（最小可跑训练形状）

| 项 | 值 |
|---|---|
| base | `Qwen/Qwen2.5-3B-Instruct` |
| 量化 | 4-bit nf4，double quant，compute bf16 |
| LoRA | `r=16, alpha=32, dropout=0.05` |
| target_modules | `q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj` |
| seq len | 1024 |
| batch | `per_device_train_batch_size=1` |
| grad accum | 16 |
| epochs | 3 |
| lr | `1e-4`，cosine，warmup 0.03 |
| optim | `paged_adamw_8bit` |
| gradient checkpointing | True，`use_reentrant=False` |
| packing | False |
| loss mask | 只对 assistant token 算 loss |

**预计墙钟：**
`T_min ≈ N × epochs × 2s / 60`。取 N=512、3 epochs ⇒ 约 **51 分钟**；加评测约 55 分钟。N=1024 ⇒ 约 102 分钟。

**最可能先崩：transformers v5 与 peft/bnb 的兼容。** 8 GB 显存按上表 batch=1 + grad checkpointing 大概率能跑；兼容性错误会在 import / `get_peft_model` / `prepare_model_for_kbit_training` 阶段最先炸。

**崩了怎么退：**
建独立 venv：`transformers==4.45.2`、`peft==0.12.0`、`bitsandbytes==0.44.1`、`accelerate==1.0.1`、`torch==2.6.0`。
若退完仍 OOM：`max_seq_length=768`、`r=8`、`grad_accum=32`、batch 仍为 1。

训完必须 `merge_and_unload()` 到 f16，再转 GGUF q4_k_m；不能指望 ollama 0.34.2 挂 adapter。
