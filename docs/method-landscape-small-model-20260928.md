# 方法面扫描：**小模型 / 可验证反馈 / 结构化抽取**（2026-09-28）

> ⭐ 用户指示：「**利用一切手段**结合 deepseek 等（包括**网络搜索、文献、开源社区**等等这些有必要）」
> ＋「**基于设备情况优化提升修改**，以及**别的方法（请你去寻找方法）**」
> ⚠ 本文件是**方法面**的记录。⚠ 用途面（哪些落点可行）见 `small-model-plan-hardware-20260928.md`。

---

## 〇、⚠ 通路现状（⚠ 先说清「哪些通路坏了」，⛔ 免得下一轮把「查不到」读成「没有」）

| 通路 | 实测 | 结论 |
|---|---|---|
| `wigolo` **搜索引擎池** | ⛔ `healthy 1/5` · `pool_collapsed`（duckduckgo/wikipedia/marginalia/mojeek 全 `breaker_open`）· 唯一活着的 bing 返回噪声 | ⛔ **不可用** |
| **`arxiv.org/abs/...`** | ✅ **200 / 0.9 s** | ⭐ **可用** |
| **`export.arxiv.org/api/query`** | ⚠ `http://` ⇒ **406**；⭐ **`https://` + 带 `User-Agent` ⇒ 200** | ⭐ **可用（⚠ 必须 https + UA）** |
| **`hf-mirror.com`** | ✅ **200 / 1.4 s**（`huggingface.co` 主站 ⇒ ⛔ `WinError 10061` 拒绝） | ⭐ **可用** |

---

## 一、⭐⭐ 落在本项目【真瓶颈】上的三条（⚠ ⛔ 不是已证伪的 alpha 路）

### 1. `arXiv:2603.03305` —— **DCCD（Draft-Conditioned Constrained Decoding）**
- **它说的问题**：逐字「**constrained decoding** enforces validity token-by-token via masking and
  renormalization, but it **can distort generation when the model assigns low probability mass to
  valid continuations**, pushing decoding toward **locally valid yet semantically incorrect** trajectories」
- ⭐ **修法**：**两步、`training-free`** —— 「an **unconstrained draft** is generated first, and
  constrained decoding is then applied, **conditioned on this draft**, to guarantee validity」
  ⚠ 可选的 **best-of-K draft selection**
- ⭐ **效果**：逐字「improves strict structured accuracy by **up to +24 percentage points**
  (e.g., **15.2% → 39.0% on GSM8K with a 1B model**), and enables **smaller model pairs to match or
  exceed much larger** constrained baselines, yielding substantial gains in **parameter efficiency**」
- ⭐⭐ **为什么对本项目重要**：**不需要训练** ⇒ ⚠ **与 8 GB 显存无关**；且它是**小模型也能打**的增益
  ⇒ ⭐ **正好是外部顾问说的「把小模型用在外部 API 的不稳定处」** ✓

### 2. `arXiv:2603.03306` —— **TOON vs JSON（⚠ 结论反直觉）**
- ⭐ 逐字：「**Plain JSON generation shows the best one-shot and final accuracy, even compared with
  constrained decoding structured output**, where the only significant advantage is the lowest token
  usage as a trade-off for slightly d…」
- ⚠ 而 TOON 的优势「often reduced by the **"prompt tax"** of instructional overhead in shorter contexts」
- ⭐ **对本项目的含义**：**换格式/加约束不一定更好** ⇒ ⭐ **先量，别先改** ✓

### 3. `arXiv:2509.04753` —— **结构化抽取的架构/PEFT/多任务实证**
- 逐字：「focusing on LLM **architectures**, **fine-tuning strategies**, and **multi-task instruction
  tuning**」；对比 **encoder-only vs decoder-only** · **full-size fine-tuning vs prompt-based PEFT** ·
  **多任务指令微调** 在 few-shot 上的表现
- ⭐ **对本项目的含义**：⚠ 「**结构化抽取用小模型**」这条路**有域内实证**（⚠ 而它**不依赖 alpha**）✓

---

## 二、方法族（⚠ 已检索到的，按与本项目的相关度排）

| 家族 | 代表 | ⭐ 与本项目 |
|---|---|---|
| **约束解码的失真与修法** | `2603.03305` DCCD · `2603.03306` TOON/JSON | ⭐⭐ **最相关**（治输出可靠性，⛔ 不涉训练） |
| **过程奖励 / 验证器（PRM）** | `2412.11006` Entropy-Regularized PRM · `2508.01682` Bidirectional PRM · `2510.24803` MASPRM | ⚠ **概念相关**（「验证器」= 外部顾问说的反馈来源），⚠ 但**训练 PRM 在本机不可行** |
| **拒绝采样（verifiable filter → SFT）** | `2602.04391` Beyond Rejection Sampling · `2309.06657` Statistical RS | ⭐ **形状对**（「**保留正确轨迹**」= 只有**可验证**任务才有的筛法）⚠ 但需先有反馈源 |
| **强模型/开源蒸馏 + 合成数据** | ⭐ `2410.18588` **KD Using Frontier Open-source LLMs: Generalizability and the Role of Synthetic Data** | ⭐ **正中「MiMo 那条路」**（⚠ 待读全文） |
| **自合成指令数据** | `2406.08464` **Magpie** | ⚠ **纯本地不成立**（没有已对齐强 LLM）⇒ ⭐ **用 API 当教师 = 变形为「API 蒸馏 + 规则过滤」** |

---

## 三、⚠ 边界（⛔ 不写成「已扫全」）

1. ⚠ **只用了 4 条检索式**（PRM · small-LM+extraction · synth-distill · rejection-sampling），
   ⭐ 其中 `small language model + structured extraction` **0 命中** ⇒ ⭐ 换词后（`information extraction`
   + `fine-tuning`）才出来 ⇒ ⛔ **「一次查不到」≠「没有」** ✓
2. ⚠ **只读了摘要**（⚠ 除 `2406.08464` 取到部分正文），⛔ **全文未读**
3. ⚠ **搜索池是坏的**（见 §〇）⇒ ⭐ **本轮没有覆盖非 arXiv 的来源**（⚠ 博客/开源社区/文档面**未扫**）
4. ⚠ 所有「效果数字」是**论文自报**，⛔ **本机未复现任何一条**

---

## 四、⭐ 由此得出的**可执行结论**（⚠ 且它不涉训练）

⭐ **对「结构化抽取/输出可靠性」这一类问题，优先级应当是**：
1. ⭐ **先量**（账本 `U8` 的判据 —— ⚠ **本会话已落判据甲**，见 `scripts/degenerate_llm_response_report.py`）
2. ⭐ **再试「训练-free 的推理层修法」**：**DCCD（先草稿后约束）** 或 **裸 JSON + 校验重试**
   —— ⚠ **文献两条都支持**（`2603.03305` / `2603.03306`），⛔ **都不需要 GPU、不需要训练**
3. ⚠ **只有在 1–2 都跑出稳定反馈之后**，「训一个小模型替代规则」才有意义
   （⚠ 这正是 MiMo 那条路的形状：**先有可验证的反馈，才谈训练**）

## 五、关联
- `docs/small-model-plan-hardware-20260928.md`（本机可行边界 + 用途面）
- `docs/mimo-training-methodology-20260928.md`（MiMo 方法本体）
- `scripts/degenerate_llm_response_report.py`（`U8` 判据甲的落地）
