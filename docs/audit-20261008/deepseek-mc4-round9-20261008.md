# DeepSeek 顾问 · 第九轮（训练分支的落地形状：五问）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc4_round9_20261008.py`（⛔ 未含任何凭据）。
> 前八轮问的都是【判据】；本轮问**落地形状**（底座/路线/预算/数据/轮次）——
> 按 [[work-style-ask-deepseek-is-action-triggered]]，这是「按推荐动手」前必须先问的那一类。
> ⚠ 新查外部材料只有 WebSearch 综合（⛔ 数字未一手核）；三条反向证据已一并喂入。

## 问

问 DeepSeek（第九轮 · MC-4 训练分支的**落地形状**：五问，⛔ 各选一个，不要视情况）。

═══ 背景（都是本仓已实测 / 已裁的，⛔ 非我编）═══
· 尺：`evals/frozen/tool_contract_v1/tasks.jsonl`，N=203（tool_call 53 / extract 50 / classify 50 / format 50），判据全确定性。
· 基线（v1 尺，temperature=0）：ollama qwen2.5-3b-instruct = 164/203；deepseek-flash = 192/203。
· 本地 39 个错按【失败面】拆 = **契约面 17 + 语义面 22**（云 11 错 = 契约 3 + 语义 8）。
  ⇒ 例外单只批「格式/契约面」⇒ 训练**上界 = 17/203 = 8.4%**。
· 你第三轮 Q1=(b)：仍走例外单，训练目标只做格式/契约面，上界 17，附 4 条件。
· 你第四轮 Q1=(b)：**本地主判口径剔 `tc32`** ⇒ 干净分子 = **16/203**；原始 17 另报；训练目标集仍列 17，`tc32` 标污染。
· 你第八轮（现行判据）：**通过 iff `net ≥ 3` 且 单侧 exact McNemar `p < 0.05`；否则回滚。**
  `net = b − c`（b=错→对，c=对→错）；`c=0` 不作硬条件；`p = P(Bin(b+c, 0.5) ≥ b)`。
· ⚠ 但**预注册绿线**（出自本项目 `docs/decision-*`，已回溯原文）是 **净提升 ≥ 16/200（8pp）**
  ⇒ 按字面**要修掉 16/17 ≈ 94% 的契约面错题**。⚠ **这两条线差很大，见 Q1。**
· 底座：用户此前落点是 `qwen2.5-3b` **GGUF** —— ⚠ 量化过的 GGUF **不能再训**（要回全精度底座）⇒ 底座要重定。
· 硬件：本机 GPU/显存 **我从未量过**（未核）。有 `ollama serve` 在跑。

═══ 我新查的外部材料（⚠ **只有 WebSearch 综合，⛔ 数字未一手核**，只作机制方向用）═══
  L6 约束解码把 schema 合法率抬到 ~100%，但 content accuracy 不到 1.0；
     **类型强转/结构错位 = 可救回；指令语义错 = 救不回**。
  L7 「约束税/格式税」：硬掩码保合法的同时**降低语义准确**（综合称 10–30%；某日历任务 −43.5 分）。
  L8 JSON-Schema 约束 + 工具调用同开时，开源模型**停止调用工具**（schema 仍合法）。
  L9 QLoRA 反例：某 LLaMA-8B，**QLoRA = JSON 合法 100% 但函数选择 6.15%**；LoRA = 84.62%。
  L10 「Valid JSON, Wrong Answer」：微调后总量变好而**特定字段劣化**，**枚举预测在各尺度都变差**。

═══ 我的自攻击（⚠ 已当场复算，⛔ 非手算）═══
  乙修 17 / 劣 0 ⇒ net=17, p=0.000008 ⇒ 通过
  乙修 8  / 劣 2 ⇒ net=6,  p=0.054688 ⇒ 回滚（差一点）
  乙修 17 / 劣 6 ⇒ net=11, p=0.017345 ⇒ 通过
  乙什么都不做   ⇒ net=0,  p=1.0      ⇒ 回滚

═══ 请你裁（⛔ 各选一个，不要视情况）═══
Q1. **哪条线管事**：预注册 `净提升 ≥ 16/200` 还是你第八轮的 `net ≥ 3 且 p<0.05`？
    ⇒ (a) 用第八轮（net≥3 ∧ p<0.05），预注册 16/200 降为「目标值、不作门」；
    ⇒ (b) 用预注册 16/200（⇒ 还要不要 p<0.05？）；
    ⇒ (c) 两门都要（取更严者）；⇒ (d) 别的（写明）。
Q2. **底座与适配器**（⛔ GGUF 不可训）：给一个**本机可训**的具体底座 + 路线。
    ⇒ (a) 全精度 Qwen2.5-3B-Instruct + LoRA(r=?)；
    ⇒ (b) 同底座 + 4-bit QLoRA（⚠ 但你要给我 L9 反例**不适用**的理由）；
    ⇒ (c) 更小底座（1.5B/1.7B）+ LoRA；(d) 别的（写明 r/alpha/lr/epochs 或给范围）。
Q3. **预算**：给**可抄的** `stop_when` 数值（⛔ 禁 `done_when`）：
    ⇒ 本机单轮墙钟 ≤ ? 小时 · 磁盘 ≤ ? GB · 训练样本数上限 ? · 最多几个 epoch ？
Q4. **数据来源**：训练集从哪来才**同时**满足 ① 不含 203 尺子/原 32 题/隐藏集的 prompt+answer（你第三轮条件 1）
    ② 能覆盖那 17 条契约面？⇒ 合法候选 = 生产 schema（工具 registry 的公开文档）。
    请给一个**可抄的合成规则**（谁产出、怎么去重、怎么防「把答案键抄进反例」）。
Q5. **一轮还是多轮**：第一轮不达线 ⇒
    ⇒ (a) ⛔ 立即回滚、永久停（与 `stop_when` 一致）；
    ⇒ (b) 允许**一次**预注册的配方修正后重跑（若是，请写明「修正」允许动什么、⛔ 不许动什么）。
    ⛔ 二者互斥，请选一个。


## 答（逐字，⛔ 未改一字）

裁：五问各选一个，如下。

## Q1 = (c) 两门都要，取更严者  
通过 iff：`net ≥ 16` **且** `p < 0.05`。  
`net = b − c`，`p = P(Bin(b+c, 0.5) ≥ b)`。  
第八轮 `net ≥ 3` 不再作门，只作诊断。预注册 `净提升 ≥ 16/200` 是门，不是目标值。  
所以你的自攻击里：`17/0` 通过；`8/2` 回滚；`17/6` 虽 `p=0.017`，但 `net=11<16`，也回滚。

## Q2 = (a) 全精度 Qwen2.5-3B-Instruct + LoRA  
固定路线：  
- 底座：`Qwen/Qwen2.5-3B-Instruct`，BF16 全精度，禁止 GGUF、禁止 4-bit。  
- 适配器：LoRA，`r=16`，`alpha=32`，`dropout=0.05`。  
- target modules：`q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj`。  
- 训练：HF Transformers + PEFT；`lr=1e-4`，cosine，warmup=3%，`wd=0.0`，`epochs=2`，`bs=1`，`grad_accum=16`，`max_seq_len=2048`，bf16，gradient checkpointing=true，8-bit AdamW。  
- GGUF 只在训练后 merge adapter、再转换，用于部署/评估；训练阶段绝不碰 GGUF。

不选 QLoRA。L9 的反例方向在本任务里不是“可忽略”，因为本任务上界只有 17 条契约面，任何语义退化都会直接吃掉 `net`。

## Q3 预算 stop_when  
固定数值：  
- 本机单轮墙钟：`≤ 4 h`，含训练+合并+评估。  
- 磁盘峰值：`≤ 30 GB`，含全精度底座快照、adapter、日志、临时 checkpoint。  
- 训练样本数上限：`1200` 条。  
- 最多 epoch：`2`。  

可抄 stop_when：  
```text
stop_when = (wall_clock_total >= 4h)
         or (disk_peak >= 30GB)
         or (train_examples >= 1200)
         or (epoch >= 2)
```
达到任一即停，不再继续调参。禁 `done_when`。

## Q4 数据来源与合成规则  
合法源：`tool_registry` 的公开 JSON Schema / OpenAPI 文档。  
产出者：脚本 `synth_contract_v1.py`，不人工写“像 eval 的题”。  

可抄规则：  
1. 先对本地 39 错做契约面聚类，固定成 `contract_failure_taxonomy_v1.yaml`，共 17 个标签。  
2. 每个标签从生产 schema 生成正例与修复对：  
   - 正例：用户请求模板 + 严格合法 tool_call JSON。  
   - 修复对：对合法 JSON 做单点破坏，如缺 required、类型错、enum 越界、多余键、JSON 围栏、tool_call 包裹错、参数层级错；target 是修复后的合法 JSON。  
3. 去重：对 prompt 和 target 做 canonical hash：NFKC、lower、strip、数字/字符串/enum 占位符化、JSON 键排序。与冻结 203、原 32 题、隐藏集的所有 prompt/answer 哈希求交，命中即丢弃；再做 MinHash/Jaccard >0.9 丢弃。  
4. 防把答案键抄进反例：  
   - target 的键只能来自 registry schema；  
   - target 的值只能来自该样本 prompt 里的槽位或确定性默认器；  
   - 禁止读取冻结集 answer 的任何键/值；  
   - 每个 target 必须过 schema validator；  
   - 若 target canonical hash 与任何冻结 answer 相同，丢弃重采样。  
5. 覆盖：17 个标签分层，每标签 40–80 条，总数 ≤1200；正例/修复对约各半。

## Q5 = (b) 允许一次预注册的配方修正后重跑  
第一轮不达线，不立即永久停；允许一次修正。  

允许动：  
- LoRA 超参：`r/alpha/dropout/lr/epochs`，但仍在 Q3 预算内。  
- 合成数据配比、每标签样本数、模板措辞、变异算子顺序、随机种子。  
- batch / grad_accum / max_seq_len，但不超过 Q3 上限。  

不许动：  
- 底座：仍是全精度 `Qwen2.5-3B-Instruct`。  
- 适配器类型：仍是 LoRA；不得改 QLoRA、全参、换小底座。  
- 训练目标面：只做格式/契约面，不碰语义面。  
- 数据源边界：仍只从生产 schema 合成；仍排除 203 尺子、原 32 题、隐藏集。  
- 判据：仍是 Q1 的 `net ≥ 16 且 p < 0.05`。  
- 尺子、隐藏集协议、stop_when 上限。  

修正必须一次性预注册；修正后无论结果如何永久停。若仍不达线，回滚。
