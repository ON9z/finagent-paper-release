# DeepSeek 顾问 · 第十四轮（短补充：Scale-QLoRA / QA-LoRA 打在设计上）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc4_round14_20261008.py`（⛔ 未含任何凭据）。
> 为什么要问：顾问第十三轮裁完之后，我才拿到 L11 `arXiv 2609.04526`（Scale-QLoRA）与
> L12 `arXiv 2309.14717`（QA-LoRA）—— 前者逐字说「dequantize, add the LoRA delta, re-quantize」
> 这条朴素路径**会删掉适配**（NVFP4 上最多 39 pp）。我原来的 4 臂设计**默认这条路径可用**。
> ⚠ 我不把那两个数搬到本机（本机 Q4_K_M / 3B，格式不同），只搬机制。

## 问

问 DeepSeek（第十四轮 · 短补充）：**你第十三轮答完之后，我才拿到两篇直接打在 MC-4 设计上的文献。
⛔ 我不重开你已经裁过的 Q1/Q2；只问“这两篇改不改你的 Q3/Q5”。**

═══ 1. 新增外部材料（我读的是一手 abstract + HTML 全文，⛔ 不是转述别人的概括）═══

【L11】Scale-QLoRA: Code-Invariant Adapter Merging for Native 4-bit Microscaling LLMs
      arXiv 2609.04526（2026-09-03）。逐字：
      「The obvious recipe (**dequantize, add the LoRA delta, re-quantize**) perturbs every code and scale.
        Under our full-data protocol it costs **37.4 pp** on NVFP4 Llama-8B Banking77 (**93.0 → 55.6**),
        with losses up to **39 pp** across four post-hoc quantizers and tasks.
        ... Done naively the step is worse than fragile: it **deletes the adaptation**, by up to 39 pp,
        because **against an already-on-grid base the reconstruction optimum is that base**.」
      它的解法：**冻结 4-bit code plane，只训 per-block scale 字段** ⇒ 合并成为 bit-exact identity。
      ⚠ 同文自陈：那两个数是 **NVFP4/MXFP4 微缩放格式 + full-data 协议**上的；"whether deployments
        predominantly merge is a claim about practice we did not survey, and we do not assert it"。
      ⇒ ⛔ 我不把那 37.4/39 pp 搬到本机（本机是 **Q4_K_M k-quant、3B**）；我搬的只有**机制**。

【L12】QA-LoRA（arXiv 2309.14717，2023）。逐字动机：
      「the **imbalanced degrees of freedom** of quantization and adaptation」，解法 = group-wise operators
      「increase the degree of freedom of quantization meanwhile decreasing that of adaptation」，
      从而「after fine-tuning, the LLM and auxiliary weights are naturally integrated into a quantized
      model **without loss of accuracy**」。
      ⇒ ⭐ 经典同病灶：**量化底模 + LoRA 合并 = 合并后的权重落不进那条量化网格**。

⭐⭐ **这两篇直接改了我方的一个前提**：我原来的 4 臂设计**默认「朴素 merge→量化」是可用的部署路径**，
   只是要**量出**它吃掉了多少。L11 说它可能**把适配整个吃掉**（极端处净效应 ≈ 0 或负）。

═══ 2. 于是我加了一条【新臂】，请你判它该不该进设计（这是本节唯一的新东西）═══
  ⭐ **M-adapter 臂**：不 merge。把 base 先转 GGUF → 量化成 Q4_K_M（**量化只发生一次，在适配之前**），
     再在推理期挂 LoRA（llama.cpp/ollama 的 `ADAPTER` 机制）。这是 L11「code-invariant」在 k-quant 世界的**类比物**。
  ⇒ 于是部署形状有三条，而**它们的差就是你要的分离**：
     · `M-merge`  ：merge(BF16 base, LoRA) → convert → quantize Q4_K_M      ← L11 警告的那条
     · `M-adapter`：convert(base) → quantize Q4_K_M → **推理期挂 LoRA**      ← code-invariant 类比
     · `M-f16`    ：merge(BF16 base, LoRA) → convert → **f16**（不量化）      ← 你要的 (C) 臂
  ⇒ ⭐ `S(M-adapter) − S(base_q4)` 与 `S(M-merge) − S(base_q4)` 的差 = **「merge 后被重新量化」吃掉的量**，
     而且是**可选的部署路径**（不只是诊断）。

═══ 3. 另一个我当场发现的岔口（请你判）═══
  QLoRA 训练时，模型看到的是 **4-bit NF4 反量化后的底模**（bitsandbytes）。
  ⇒ **merge 进哪一份底模**，是两个不同的模型：
     (甲) merge 进 **BF16 原始底模** ⇒ 产物 = BF16 base + Δ
     (乙) merge 进 **NF4 反量化后的底模** ⇒ 产物 = dequant(base) + Δ（≈ 你 Q3 提的「另一版」）
  ⚠ 而你的 **(B) 空适配器同一性检验** 在这两种下的**预期结果不同**：
     甲 下 merge(零 LoRA) 应 **逐位等于 BF16 base**；
     乙 下 merge(零 LoRA) **必然 ≠ BF16 base**（差 = 那条量化噪声），⚠ 而这不是 bug，是设计。
  ⇒ ⚠ 所以「(B) 该拿谁当基准」这件事，取决于这条岔口怎么选。这是我原来的设计里**没有的**一岔。

═══ 4. 请你只裁下面四问（⛔ 不要重开 Q1/Q2）═══
R1. ⭐ L11/L12 会不会**改变你 Q3 里 (A) 自建量化器 的定位**？
    （我读到的是：如果 M-adapter 臂成立，那「重建基线」就不再只是诊断 —— 它是**另一条部署路径的对照**。）
R2. ⭐ **M-adapter 臂该不该进设计**？⇒ (a) 进（它是 code-invariant 类比，且可能直接成为**上线形状**）
    / (b) 不进（llama.cpp 的 runtime LoRA 有自己的近似，会引入**第三条**混淆）
    / (c) 进，但只作**诊断**，不作部署候选。⛔ 请说理由。
R3. ⭐ merge 进哪一份底模：(甲) BF16 原始 / (乙) NF4 反量化后 / (丙) **两条都做**（它就是一条臂）？
    ⇒ 并明说：**(B) 空适配器同一性检验** 的**基准**在每种下分别该是什么。
R4. ⭐ 加上 L11 之后，你 Q5「只能做一件事」的答案**变不变**？还是仍是 (B)？
    ⛔ 如果变，请说新的那一件是什么。

⛔ 别写「视情况」。⛔ 不知道的写「不知道」并说差什么。⛔ 独立判断，不要附和。


## 答（逐字，⛔ 未改一字）

只裁 R1–R4。先给结论：**R1 改；R2 选 (c)；R3 选 丙；R4 改，不再是 (B)。**

## R1 — L11/L12 改不改 Q3(A) 自建量化器的定位？

**改，但不是把 (A) 升成部署臂，而是把它从“可选诊断”升成“受控量化算子 Q / 对照基线”。**

L11/L12 把问题从“LoRA merge 实现好不好”移到：**量化网格 Q 是否保留 Δ**。要比较：

- `M-merge`：`Q(merge(W, Δ))`
- `M-adapter`：`Q(W)` 上再挂 runtime Δ

你必须固定同一个 Q。否则 `M-merge` 与 `M-adapter` 的差里混入“不同量化器/转换器”的差异，不能归因于 merge→requant。

所以 (A) 的正确定位是：**受控 Q**。若你的自建量化器就是复刻 llama.cpp Q4_K_M，它可以兼任部署算子；若不是，它就只能当受控对照，不能当上线形状。

L11 的 37.4/39 pp 不搬到本机。本机 Q4_K_M / 3B 的 effect size：**不知道**，差的是本机实测。

## R2 — M-adapter 臂该不该进设计？

**选 (c)：进，但只作诊断，不作部署候选。在当前 QLoRA-NF4 训练出的 LoRA 上，是这样。**

理由：

1. 它确实断开 `merge → requantize` 链，能测“不把 Δ 压回 Q4_K_M 网格时，适配还剩多少”。
2. 但 llama.cpp/ollama 的 `ADAPTER` **不是 L11 的 code-invariant**。L11 是冻结 code plane、只训 per-block scale；你的 runtime LoRA 是另一套 runtime 算子，精度、顺序、scale 处理都不同。
3. 它还有 base mismatch：LoRA 训练时看到的是 NF4-dequant base，runtime 却挂在 Q4_K_M base 上。你看到差异时，分不清是“不 merge 好”“runtime LoRA 实现差”，还是“base 不匹配”。
4. 因此它只能作诊断。要让它成为部署候选，必须重训/校准 adapter against Q4_K_M base——那是另一条训练臂。

我不知道 llama.cpp/ollama 当前版本 `ADAPTER` 的确切数值路径；差的是源码/版本/后端规格。因此更不能当干净部署候选。

## R3 — merge 进哪一份底模？

**选 丙：甲、乙都做，作为显式因子/臂。**

QLoRA 训练时看到的是 NF4-dequant base，所以：

- **乙**：`merge(dequant_NF4(base), Δ)` 是训练一致 merge。
- **甲**：`merge(BF16 base, Δ)` 是 base-substitution control。

只做甲会掩盖 NF4 噪声；只做乙会把 NF4 底模噪声和最终 Q4_K_M 效应混在一起。两者差就是“换底模”效应。

**(B) 空适配器同一性检验的基准：**

- **甲**：merge 阶段，`merge(BF16 base, 0)` 应逐位等于 BF16 base。下游 `f16/Q4_K_M` 空适配器应与 `convert(BF16 base) -> f16/Q4_K_M` 比，不是与原 BF16 逐位比。
- **乙**：merge 阶段，`merge(dequant_NF4(base), 0)` 应逐位等于 `dequant_NF4(base)`。下游应与 `convert(dequant_NF4(base)) -> f16/Q4_K_M` 比。乙下与 BF16 不等是**预期**，差 = NF4 量化噪声，不是 bug。
- **丙**：两套都跑；另记 `dequant_NF4(base) − BF16 base` 作为噪声标尺。若拿 BF16 当乙的基准而失败，判为基准误用。

附注：M-adapter 的 `base_q4` 来源也要记录是 BF16 还是 NF4-dequant，否则 R2 的混淆更大。

## R4 — 加上 L11 后，Q5“只能做一件事”还仍是 (B) 吗？

**变。不再是 (B)。**

原因：L11 下，(B) 即使通过，也不能排除非零 Δ 被 requant 吃掉。空适配器时，base 本身就在网格上，requant 的最优解就是 base。它只证明 merge/convert 管线不坏，不证明适配能存活。

**新的一件事：用同一个真实、非空 LoRA，测：**

`S(base_q4)`、`S(M-merge)`、`S(M-f16)`

核心看：

`S(M-merge) − S(base_q4)` 是否接近 `S(M-f16) − S(base_f16)`

若只能两臂，就做：`M-merge vs M-f16`。

这直接判 L11 机制在本机 Q4_K_M / 3B 上是否成立。**(B) 降为内部 sanity check，不再是 Q5 的 one thing。**
