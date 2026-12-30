# DeepSeek 顾问 · 第二十四轮（MC-4 探针实测结果：NF4 上训练增益归零）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc4_round24_20261008.py`（⛔ 未含任何凭据）。
> 触发：探针实测出一个**会改变设计/推荐**的现象 ⇒ 落地前必经外部视角。
> ⚠ 事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。

## 问

问 DeepSeek（第二十四轮)：MC-4 探针**实测**出一个设计级现象。⛔ 别和稀泥；我某处想错了就直接说错在哪。

═══ 0. 事实，**逐条标了性质** ═══

【本轮当场实测】(命令/输出都在我手上，可复跑；数字唯一来源 = `logs/tmp/_mc4/probe_eval.json`)
F1. 探针 adapter 已训成（§6.6 Q4 逐字：32 条 / 8 每类 / r=8,alpha=16,seq=512,lr=2e-4,2 epoch）。
      实测：`adapter_model.safetensors` = 59,933,632 B · trainable 14,966,784 (0.4827%) ·
      4 个优化步 · loss 0.0001/0.0059/0.0001/0.0009。
F2. ⭐ 四臂评测（评测集 = 那 32 条训练实例；greedy；max_new_tokens=256；`SCORERS` 原样判分）。
      **臂名以「读回的表示」为准，⛔ 不以我起的名为准**（读回块 `arm_repr_measured`）：
      · `B_bf16`  底模 bf16              → 读回 `n_quant_layers=0`（全精度）      → **S=28/32**
      · `B_nf4`   底模 4-bit NF4         → 读回 `Linear4bit=252/uint8/bnb_quantized=True` → **S=25/32**
      · `T_bf16`  `merge(bf16 底模, Δ)`  → 读回 `n_quant_layers=0`（全精度）      → **S=29/32**
      · `T_nf4`   `merge(dequant_NF4 底模, Δ)` → 读回 `Linear4bit=252/uint8/True` → **S=25/32**
F3. ⭐⭐ **关键对照（逐条，不是计数巧合）**：
      · `T_nf4` 与 `B_nf4` 的 32 条通过/失败**逐条完全一致**（同样 7 条红：
        to_0003/0004/0006/0008 · cl_0006 · fo_0006/0007）⇒ **adapter 的 Δ 在 NF4 上 = 0**。
      · `T_bf16` vs `B_bf16`：**只有 1 条**由红转绿（`tr_to_0006`）、**0 条**转红 ⇒ **f16 增益 = +1 条**。
      · 量化负担：`S(B_bf16)−S(B_nf4)=3` · `S(T_bf16)−S(T_nf4)=4` ⇒ 交互项 **+1**。
F4. ⚠ peft 自己 warn（逐字）：`Merge lora module to 4-bit linear may get different generations due to rounding errors.`
F5. ⚠ 机制（我读源码，⛔ 未独立复核）：peft `tuners/lora/bnb.py:396-402` 先 `kwargs["bnb_quantized"]=False`，
      随后 `self.get_base_layer().weight = bnb.nn.Params4bit(w_data.to("cpu"), **kwargs).to(weight.device)`
      ⇒ `.to(device)` **惰性把合并后的权重重新量化回 NF4**。
F6. ⚠ 量级上限（**必须一起读**）：n=32 · **4 个优化步** · 单 seed · 底模 f16 已 28/32（**天花板效应**，只余 4 条余量）
      ⇒ 这是**信号不是测量**，⛔ 不足以单独改设计。

【转述】(⛔ 本轮未复现)
F7. §6.6 Q4 过门条件逐字（三选一）：① `adapter_model.safetensors` 存在且 >1 MB；② **f16 上 `S(M)−S(base) >= 1`**（≥32 题）；
      ③ `S(M_merge)−S(base_q4)` 与 `S(M_f16)−S(base_f16)` **差可观测**。⇒ 现状：①✅ ②✅（贴线 +1）③⛔未测。
F8. §5 第 0 步的三臂 + 核心问题逐字：三臂 = `S(base_q4)` · `S(M-merge)` · `S(M-f16)`；
      核心问题 = `S(M-merge) − S(base_q4)  ≟  S(M-f16) − S(base_f16)`。
F9. §3.5 甲/乙逐字：甲 = `merge(BF16 base, Δ)`（底模替换对照）；乙 = `merge(dequant_NF4(base), Δ)`（训练一致 merge）；
      R3=丙 ⇒ **两个都做**；并记 `dequant_NF4(base) − BF16 base` 当噪声尺。
F10. §3.2 L11（逐字大意）：训练增益可能被**再量化**吃掉。
F11. ⛔ `_q4` 两臂 / 条件③ 仍被「用户裁『不建 llama.cpp』」挡住，须用户点名才能跑（§7③）。

═══ 1. 请你只答这四问，⛔ 别和稀泥 ═══

G1.（这现象是真的吗）F3 的「NF4 上逐条相同、f16 上 +1」——请裁它是**真信号**还是**假象**，并**点名判据**。
    我脑子里有两个互相竞争的机制，请判哪个对（或都说不对）：
      (i) **「Δ 小于 NF4 的取整格」**：LoRA 的 Δ 本来就小（4 步、r=8），merge 进 4-bit 底模后被取整抹平 ⇒ 0 是**真**；
      (ii) **「合并路径有 bug」**：peft 那句 warn（F4）说明 4-bit merge 本来就是「may get different generations」
           ⇒ 我量到的 0 可能只是**这条特定实现路径的产物**，⛔ 不能推广成「量化会吃掉训练增益」。
    ⭐ 请给一个**便宜且能区分 (i) 与 (ii) 的实测**（我手上只有一张 8GB 4060 笔记本 + 本机 HF 缓存 + 无 llama.cpp）。

G2.（要不要改 §5 第 0 步）F8 那个等式，现在已知右边（f16）≈ +1、而 NF4 侧 = 0。
    请裁：§5 第 0 步**照原样跑**（等用户点名 llama.cpp 再补 `_q4`），还是**先加一条新臂**？
    若要加，请给**臂的定义**（例如「f16 底模 + **不 merge**、运行期直接挂 adapter」）。

G3.（服务侧分叉）**服务/服务格式**这件事现在有两路：
    (a) `merge` 进底模再量化（= 我现在的 `T_nf4`，F2）—— 实测训练增益 = 0；
    (b) f16 + 挂 adapter **不合并**（或 f16 合并、⛔ 不量化）—— 实测训练增益 = +1。
    ⭐ 请裁 MC-4 **该按哪一路**继续推，并说明：这算不算**改了 §3.5 甲的语义**（甲原来是「底模替换对照」，
      现在被我用成「f16 服务臂」）？如果要改语义，请给**新的臂名与定义**，⛔ 别让我自己起。

G4.（诚实的上限）在 F6 那个量级（n=32 / 4 步 / 单 seed / 天花板 28/32）下，
    ⭐ 什么**才够**支撑「训练增益被再量化吃掉」这句话？请给**可执行的最低实验**（会话数/样本数/重复数/判据），
    ⛔ 不要「多跑点」这种没有数字的要求。若你认为**在当前硬件 + 无 llama.cpp 约束下根本不够**，请直说。


## 答（逐字，⛔ 未改一字）

先判决，不绕：

- **G1：F3 是“真观察、假推广”。** 你能复现的是：在这条 peft/BNB merge 路径上、这 32 条、greedy、这个 scorer 下，`T_nf4` 与 `B_nf4` 的**二元通过/失败不可区分**。  
  你错在把它写成 **“adapter 的 Δ 在 NF4 上 = 0”**。通过/失败逐条一致 ≠ 生成逐字一致，更 ≠ Δ 张量为零，更 ≠ 最终 NF4 权重逐位相同。  
  机制上：**(i) 是当前主假设，但未证；(ii) 说成 “bug” 是错的。** peft 那句 warn 是预期内的 requantization rounding，不是 bug 证据。若最终权重确实被再量化回同一组 NF4 code，那是 (i)；若没有，再看是不是 merge 路径实现问题。

**能区分 (i)/(ii) 的便宜实测**，不用 llama.cpp：

1. **加运行期臂 `R_nf4`**：  
   `B_nf4` 原样加载，挂上同一个 LoRA adapter，**不 merge**，直接 forward 时加 `BAx`，同 32 条评测。  
   - 若 `S(R_nf4) > S(B_nf4)`，说明 adapter 本身在 NF4 底模上还有信号，是 **merge→requant 路径吃掉**。  
   - 若 `S(R_nf4) = S(B_nf4)`，说明在这套评测上，即使不 requant，Δ 对 NF4 底模也无可观测增益。

2. **权重层审计，这是判 (i) 的决定性判据**：  
   对每个目标 `Linear4bit`：
   ```python
   Wq, qs = B_nf4_layer.weight.data, B_nf4_layer.weight.quant_state
   W = dequantize_4bit(Wq, qs)
   Δ = scaling * (lora_B @ lora_A)
   Wm = W + Δ
   Qm = quantize_4bit(Wm, quant_type="nf4", blocksize=qs.blocksize)
   ```
   比较：
   - `Qm.packed == B_nf4_layer.weight.data` 且 `T_nf4` 最终权重也 == `B_nf4`：**(i) 成立**，Δ 被最终 NF4 取整抹到同一 code。
   - `Qm != B_nf4` 但 `T_nf4 == B_nf4`：**merge 路径没按你想的方式落权重**，类似 (ii)。
   - `Qm == T_nf4 != B_nf4` 但分数仍一样：不是 (i)，是评测/输出不敏感，或样本噪声。

一句话：**先跑 `R_nf4` + 权重审计。** 在这之前，不能把 F3 解释成“NF4 吃掉训练增益”。

---

- **G2：§5 第 0 步不要照原样单跑；先加臂。**
  
  原三臂 `S(base_q4)` / `S(M-merge)` / `S(M-f16)` 把 “adapter 是否被 merge 路径处理掉” 和 “最终量化是否吃掉 Δ” 混在一起。必须先加：

  **必须加：`R_nf4`**  
  = `B_nf4` + 运行期挂 adapter，不 merge。  
  定义：`PeftModel.from_pretrained(B_nf4, adapter)`，不要 `merge_and_unload()`，adapter 保持 active，同评测。

  **强烈建议同时加：`R_bf16`**  
  = `B_bf16` + 运行期挂 adapter，不 merge。用来确认 f16 的 +1 不是 merge 路径造成的。

  **如果显存允许，再加：`M_dqnf4_fp16`**  
  = `merge(dequant_NF4(base), Δ)`，但保持在 fp16/bf16 里评测，**不 requant 回 NF4**。这条直接隔离“dequant NF4 底模替换”与“最终 NF4 requant”。

  裁决：**先加 `R_nf4` 再跑 §5。不要等 `_q4` / llama.cpp。** `_q4` 是另一个量化器问题，不是这里诊断 BNB NF4 merge 的必要条件。

---

- **G3：MC-4 继续按双轨推；服务侧今天不要选 `T_nf4` 作为正增益路线。**
  
  当前证据下：
  - (a) `merge` 进底模再量化：`T_nf4` 训练增益实测 0。
  - (b) f16 + 运行期 adapter / f16 merge 不量化：实测 +1。
  
  所以 **MC-4 不应现在就按 (a) 继续当唯一路线**。应把 `R_nf4` 作为服务候选：  
  “NF4 底模 + 运行期 LoRA adapter，不 merge。”  
  若 `R_nf4` 也保不住增益，才考虑 f16 runtime 或重训。若服务格式强制单文件 4-bit merge，那当前 adapter 不能交付这 +1；要么重训到 merge/requant 路径里，要么承认增益为 0。

  **算不算改了 §3.5 甲的语义？算。**  
  旧甲 `merge(BF16 base, Δ)` 是“底模替换对照”，不是服务臂。你把它当 f16 服务臂用，是语义漂移。新名字建议固定如下：

  | 新臂名 | 定义 | 用途 |
  |---|---|---|
  | `M_bf16` | `merge(BF16 base, Δ)` | 旧甲，底模替换对照 |
  | `M_dqnf4_fp16` | `merge(dequant_NF4(base), Δ)`，保持 fp16/bf16 | 新，隔离 dequant 底模 |
  | `M_nf4` | `merge(dequant_NF4(base), Δ)`，再 requant 回 NF4 | 旧乙 / 你的 `T_nf4` |
  | `R_bf16` | `BF16 base + runtime Δ`，不 merge | f16 运行期对照 |
  | `R_nf4` | `NF4 base + runtime Δ`，不 merge | NF4 服务候选 |

  若要服务命名，直接叫：`S_bf16_rt`、`S_nf4_rt`、`S_nf4_merge`。

---

- **G4：当前量级根本不够支撑“训练增益被再量化吃掉”这句话。**
  
  你现在的 n=32、4 步、单 seed、评测集=训练集、底模 f16 已 28/32，天花板效应严重。+1 只是 32 条里翻了一条，还是训练实例上翻的。这个量级最多是“现象提示”。

  要支持那句话，最低可执行实验：

  **训练/重复**
  - 至少 **3 个独立训练 seed**，即 3 个独立 session。
  - 不要固定 4 步；要训到 f16 held-out 增益明显，最好 ≥10 个百分点。4 步不是训练，是碰运气。

  **评测样本**
  - 必须是 **held-out 评测集**，不能是训练那 32 条。
  - 每个 seed 至少 **512 条 held-out prompts**。若你预期效应只有 5 个百分点，至少 **2048 条/seed**。
  - 若效应只有你现在的 +1/32 ≈ 3 个百分点，需要大约 **3000+ 条/seed** 才有意义。32 条没有统计力。
  - 底模准确率必须在 **50%–80%** 区间。若已是 28/32，先换更难评测集。

  **臂**
  - 至少跑：`B_bf16`、`R_bf16`、`M_bf16`、`B_nf4`、`R_nf4`、`M_dqnf4_fp16`、`M_nf4`。
  - greedy 一次即可；若 sampler，则每 prompt 3 次取均值。

  **判据**
  1. `S(R_bf16) - S(B_bf16) ≥ 10pp`，95% CI 下界 >0。  
  2. `S(R_nf4) - S(B_nf4) ≥ 5pp`，95% CI 下界 >0。  
  3. `S(R_nf4) - S(M_nf4) ≥ 5pp`，95% CI 下界 >0。  
  4. `S(M_nf4) - S(B_nf4)` 的 95% CI 落在 ±2pp 等价区间内，即 merge+requant 没有可见增益。  
  5. 权重审计：`Q_nf4(W_deq + Δ)` 相对 `B_nf4` 的 NF4 code 改变比例 <1%；或 `M_nf4` 最终 packed weights 与 `B_nf4` 逐层基本一致。  
  6. 3 个 seed 中至少 2 个方向一致，最好 3 个一致。

  **当前硬件 + 无 llama.cpp 的诚实结论**：  
  狭义的 “BNB NF4 merge→requant 在这套 adapter 上把 Δ 抹到观测零” 可以在 8GB 4060 + HF 里继续查，加 `R_nf4` 和权重审计即可。  
  广义的 “量化会吃掉训练增益” 或者任何 GGUF/llama.cpp Q4 结论，**当前约束下根本不够，也不该说**。不要把 BNB NF4 的结果冒充 llama.cpp `_q4`。
