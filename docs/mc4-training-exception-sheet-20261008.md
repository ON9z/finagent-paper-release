# MC-4 例外单 · 工具契约层本地微调（2026-10-08）

> **本单是什么**：`MECH_FROZEN` 第六次解冻的**面 ④（MC-4 训练）**的落地授权文书。
> ⛔ **本单不是**「批准接路由」—— 见 §8(乙)、§11。
> **来源链**：用户 2026-10-08 逐字「**MC-4=训练（一定要训练，利用一切办法，穷尽所有手段…）**」
> （`docs/decision-mc-1to4-20261008.md:121-126`）⇒ 五步流程（`docs/mc4-local-model-training-plan.md` §6）
> ⇒ 顾问**第九 / 第十 / 第十一轮**。⛔ 未改一字地沿用顾问的判定行，⛔ 未自行放宽。
> ⚠ **轮次状态**：第十轮的 **Q2=(c) 已由第十一轮废弃**（它建立在我漏报的依赖图 ⇒ 会打断
> `sentence-transformers 6.0.0` 这个活着的消费者）；第十轮的 **Q1/Q3/Q4/Q5 仍有效**。见 §3.3。

---

## §1 目标与域

**目标**：**只做格式/契约面**。⛔ **不碰语义面**（22 条）—— 第三轮条件 3 与 §2 判据共同约束。

| 记号 | 定义 | 值 |
|---|---|---|
| `C` | 尺的全部条目：`evals/frozen/tool_contract_v1/tasks.jsonl` | **203**（tool_call 53 / extract 50 / classify 50 / format 50）|
| `C` 指纹 | `harness_sha256` | `3a1ce11434be5dfe7cf0e4ffafa6e987c2c9070883e0bb082ba58651629fbd2c` |
| `T` | 污染条目 | `{tc32}` |
| `C0` | 主判域 = `C \ T` | **202** |
| `S0` | 甲基线在 `C0` 上答错的条目 | **16** |
| 契约面（含污染，另报） | `fm05 fm19 tc01 tc02 tc03 tc06 tc09 tc14 tc15 tc19 tc26 tc28 tc32 tc34 tc41 tc49 tc52` | **17** |

- ⭐ **训练上界 = 17/203 = 8.4%**（⚠ **不是**「努力就能拿满」—— 修的同时可能**新弄坏**若干条 = `c`）。
- 甲基线（v1 尺，`temperature=0`）：`ollama qwen2.5-3b-instruct` = **164/203**；`deepseek-flash` = **192/203**。
- ⛔ **域是本单唯一的评判面**：⛔ 不得换尺、⛔ 不得换口径、⛔ 不得事后挑 checkpoint。

## §2 判据行（逐字，⛔ 不许简化）

> **通过 iff `net ≥ 16` 且 `单侧 exact McNemar p < 0.05`；否则回滚。**
> 其中 `net = b − c`；`c = 0` **不作硬性要求**，`c` 只参与 `net` 和 `p` 计算。
> `p = P(Bin(b+c, 0.5) ≥ b)`。

```
E = {i ∈ C0 | 乙训练后答错}      // 乙后【剩余】主判错题，排除 tc32
b = |S0 \ E|                     // 错 → 对
c = |E \ S0|                     // 对 → 错
net = b − c
```

- ⚠ **机械化后果**（当场算的，⛔ 非手算转述）：`b ≤ |S0| = 16` ⇒ `net ≥ 16` ⟺ **`c = 0` 且 `b = 16`**
  ⇒ **等价于：干净契约面必须 16/16 全修好**（一条没修好即回滚）。
  此时 `p = P(Bin(16,.5) ≥ 16) = 1/65536 = 1.526e-05` ⇒ `p < 0.05` **恒真**
  ⇒ 「两门」在操作上是**一门**（`p` 冗余；⛔ 无害 —— 生效的是更严的 `net ≥ 16`）。
- ⛔⛔ **不许简化成「净修好 ≥ 3 即通过」** —— 第八轮那行**已作废**；第九轮 Q1 逐字：「不再作门，只作诊断」。
- ⚠ **同时报**：原始 `17/203`（含 `tc32`）—— 只作另报，⛔ 不计主判。
- ⛔ **不许**用语义面的提升**抵**契约面的漏修（第三轮 Q3 必查项②）。

## §3 路线（底座 / 适配器）—— ✅ 第十轮 + 第十一轮已裁

⚠ **本节的锚点是实测的（⛔ 非估计）**：

| 量 | 实测 |
|---|---|
| GPU | **NVIDIA GeForce RTX 4060 Laptop**，显存 total **8188 MiB** / used **1221 MiB** ⇒ **可用 6967 MiB ≈ 6.80 GiB** |
| driver / torch | `596.21` / `torch 2.6.0+cu124`，`cuda.is_available() = True` |
| `transformers` | **5.15.1**（⚠ 5.x）· `sentence-transformers` **6.0.0**（⚠ 已接线，见下） |
| ⛔ **缺** | `peft` · `datasets` · `accelerate` · `bitsandbytes` · `trl` —— **一个都没装** |
| 磁盘 | `C:` 可用 **69 GB** · `D:` 可用 **377 GB** |

> ⚠ **单位订正（顾问第十轮指出）**：我先前写「可用 ≈ **6.97 GB**」是 **MiB/GB 混用**；
> 正确读法 = 6967 MiB ≈ **6.80 GiB**。⚠ 已按它订正本表，⛔ 不是我自己重算的。

### 3.1 底座 = QLoRA 4-bit NF4（第十轮 Q1=(b)）

`Qwen/Qwen2.5-3B-Instruct`，**4-bit NF4 量化 + LoRA**：
`load_in_4bit=True` · `bnb_4bit_quant_type="nf4"` · `bnb_4bit_use_double_quant=True` ·
`bnb_4bit_compute_dtype` = **`torch.float16`**（⚠ 除非自证序列证明 `bfloat16` 更适合；见 §3.4 残留）。

⚠ **它显式解除了**本单早先 Q5 里「⛔ 不得改 QLoRA」那条禁令。
⛔ **其余 Q5 禁令仍然有效**（不换底座型号 / 不改判据 / 不改域 / 不放宽数据边界）。

⚠ **算术（已核）**：3B BF16 权重 ≈ 6.18 GB ≈ **5.76 GiB** ⇒ 6.80 − 5.76 ≈ **1.04 GiB** 余量
⇒ **BF16 全精度 3B 在 8 GB Laptop 上过紧**（这正是第十轮 Q1 弃 (a) 选 (b) 的理由）；
4-bit NF4 权重 ≈ **约 1.9–2.3 GB** ⇒ 余量充足。

### 3.2 安装形状 = 隔离 venv（第十一轮 Q2=(a)）

⚠ **为什么必须隔离**：`src.web_server` **正在跑**（常驻进程），而本机**只有一个** Python 环境
（`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/`）。

| 位置 | 内容 |
|---|---|
| **父环境（⛔ 不装、⛔ 不动）** | `transformers==5.15.1` · `sentence-transformers==6.0.0` · `torch`（父环境现状） |
| **新 venv 内新装** | `peft==0.21.2` · `accelerate==1.15.0` · `bitsandbytes==0.50.2` · `datasets==5.1.0` |
| venv 传递依赖 | `dill==0.4.1` · `huggingface_hub==1.33.0` · `multiprocess==0.70.19` · `xxhash==4.0.1` |

```powershell
python -m venv --system-site-packages C:/Users/<USER>\venvs\train-qlora
C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe -m pip install --upgrade pip
C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe -m pip install "peft==0.21.2" "accelerate==1.15.0" "bitsandbytes==0.50.2" "datasets==5.1.0"
C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe -m pip check
```

**⛔ 不要做（第十一轮逐字）**：① 不要把 `transformers` 降到 `4.46.3` ② 不要往主环境直接装训练栈
③ 不要用 `bitsandbytes==0.45.x` ④ **不要擅自装 `trl`**（要 TRL 必须**单独再次 dry-run**）。

### 3.3 ⭐ 两个事实（决定上面这套，⛔ 缺一不可）

1. **`sentence-transformers 6.0.0` 已安装且已接线** —— 记忆 / 向量嵌入子系统
   （`src/agent/memory.py:105` · `:134`），且是**登记在案的网络出口**
   （`tests/test_tick_path_network_registry.py:403` 逐字「加载型出口（`SentenceTransformer`）**允许，
   但必须被 `HF_HUB_OFFLINE` 兜着**」）。它的元数据逐字 `transformers<6.0.0,>=5.0.0`
   ⇒ **降 `transformers` 会打断一个活着的生产件**。
2. **`pip install --dry-run --report` 实测**（⚠ 只解析，⛔ 不下载、⛔ 不安装、⛔ 不改文件）：
   `Would install` = `accelerate-1.15.0 bitsandbytes-0.50.2 datasets-5.1.0 dill-0.4.1
   huggingface_hub-1.33.0 multiprocess-0.70.19 peft-0.21.2 xxhash-4.0.1`
   ⇒ **`transformers` 不在 would-install 里，也【没有任何 would-uninstall】**
   ⇒ `peft 0.21.2` 可**零改动**配 `transformers 5.15.1`。

⚠ **诚实记录**：第十轮的 **Q2=(c)「把 `transformers` 降到 `4.46.3`」已由第十一轮**逐字废弃
—— 它建立在**我漏报的依赖图**上（与触发第十轮的那件事**同形状**）。⇒ 第十一轮是**重裁**，⛔ 不是「我改它的答案」。

**装完必须复核父环境零改动**（⭐ 「改了文件 ≠ 行为变了」的对偶：从**父环境本身**核，⛔ 不看 mtime）：

```powershell
C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -c "import transformers, sentence_transformers; print(transformers.__version__, sentence_transformers.__version__)"
```
应仍输出 `5.15.1 6.0.0`。

### 3.4 ⭐ 硬门禁：下载 6 GB 权重**之前**必须先跑通运行期自证（第十一轮 Q3）

⚠ **为什么 `pip check` 不够**：它只证「名册不打架」，⛔ **不证**「运行期三者真能协同」
（[[work-style-mechanism-must-be-measured]]：解析成功 ≠ 生效）。
⇒ 照抄第十一轮 Q3 的序列（设 `HF_HUB_OFFLINE=1` ⇒ 六个版本断言 + `assert torch.cuda.is_available()`
⇒ 极小 `LlamaConfig(vocab_size=128, hidden_size=64, intermediate_size=128, num_hidden_layers=2,
num_attention_heads=4, num_key_value_heads=4, max_position_embeddings=64)` ⇒ `save_pretrained`
⇒ `BitsAndBytesConfig(load_in_4bit=True, nf4, double_quant=True)` ⇒ `device_map={"": 0}`
⇒ `prepare_model_for_kbit_training` ⇒ `LoraConfig(r=4, lora_alpha=8, lora_dropout=0.0, bias="none",
task_type="CAUSAL_LM", target_modules=["q_proj","v_proj"])` ⇒ `get_peft_model` ⇒ forward + `loss.backward()`
⇒ `bitsandbytes.optim.PagedAdamW8bit` 走一步）。**逐字见 `docs/audit-20261008/deepseek-mc4-round11-20261008.md` Q3。**

> ⭐ **它是 gate，⛔ 不是 smoke**：第十一轮逐字「**硬门禁：这段失败，不准进入 6 GB 权重下载步骤**」。

⚠ **残留（⛔ 不宣称已消）**：第十轮写 `bnb_4bit_compute_dtype=torch.bfloat16`，第十一轮写 `torch.float16`
「除非你的 GPU 更适合 `bfloat16`」。本机 = RTX 4060 Laptop（Ada Lovelace，BF16 硬件支持）
⇒ **两者皆可用，本轮不定** ⇒ 以自证序列跑通的那个为准，并**把选中的值写进训练日志**。

### 3.5 ⭐ 执行状态（2026-10-08 14:0x–14:1x · **①②③ 已跑完**）

> 一手证据（逐字输出）：`docs/audit-20261008/mc4-step1-2-evidence-20261008.md`。⛔ 本节不重述它。

| 步 | 状态 |
|---|---|
| ① 建 venv + 装 4 包 | ✅ **已完成**（venv `C:/Users/<USER>\venvs\train-qlora`，169 MB；`pip freeze --local` = **恰好那 8 条**） |
| ② §3.4 运行期自证 | ✅ **PASS**（+ **喂靶**：用父环境解释器跑 ⇒ **红 rc=1**）—— 门禁已自证双向，见证据件 §4 |
| ③ 父环境零改动复核 | ✅ **冻结快照改动前后逐字相同**（150 行）；⛔ 不看 mtime |

⭐ **门禁的实现落点 = `scripts/mc4_qlora_smoke.py`**（⚠ 它是**仓内文件**，⛔ 不是一次性脚本）：

```bash
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/mc4_qlora_smoke.py
```

⚠ **仍在冻 / ⛔ 仍未做**：**未下任何 HF 权重 · 未合成数据 · 未开训 · 未接路由 · 未写任何库。**
⇒ **下一步 = 合成训练数据（§4 规则）⇒ 才轮到下权重**（⚠ 顺序按 §3.4：自证已过，下权重不再被门禁挡住）。

## §4 数据合成规则（第九轮 Q4）

1. 合法源 = **生产 `tool_registry` 的公开 JSON Schema**（`src/agent/tools/registry.py`）——
   ⛔ 不人工写「像 eval 的题」。
2. 先把本地错题聚类成 **`contract_failure_taxonomy_v1.yaml`（17 个标签）**。
3. 每标签生成**正例** + **修复对**：对合法 JSON 做**单点破坏**（缺 required / 类型错 / enum 越界 /
   多余键 / JSON 围栏 / 包裹错 / 层级错），target = 修复后的合法 JSON。
4. **去重**：canonical hash（NFKC + lower + strip + 占位符化 + JSON 键排序）与
   **冻结 203 · 原 32 题 · 隐藏集**的 prompt/answer **全部求交，命中即弃**；再 MinHash/Jaccard > 0.9 弃。
5. **⛔ 防把答案键抄进反例**：target 的**键**只能来自 registry schema；**值**只能来自该样本 prompt 的槽位或
   确定性默认器；**⛔ 禁止读冻结集 answer 的任何键/值**；每条 target 必须过 schema validator；
   若 target canonical hash 与任何冻结 answer 相同 ⇒ 弃并重采样。
6. 覆盖：17 标签分层，每标签 **40–80** 条，**总数 ≤ 1200**；正例/修复对约各半。

## §5 预算 / `stop_when`（⛔ 禁 `done_when`）—— ⚠ **第十轮 Q3=(c) 已改**

⚠ **改了什么**：**删掉 `wall_clock_total >= 4h` 这道硬门**。第十轮逐字：
「8GB Laptop + 热节流，墙钟不可控。`≤4h` **不应作为验收门**」…「墙钟**只记日志/软告警**，**不作硬门**」。
⇒ ⭐ **墙钟降级为日志 + 软告警**，⛔ 不再是 `stop_when` 的组成项。

```
stop_when = (disk_peak >= 30GB) or (train_examples >= 1200) or (epoch >= 2)
         or (max_steps >= max_steps_prereg)
```

- `max_steps` 按第十轮给的可抄式子**跑前预注册**（⛔ 不许跑后补）：

```text
steps_per_epoch = ceil(N_train / (per_device_train_batch_size * gradient_accumulation_steps))
max_steps       = steps_per_epoch * epochs
# 若按样本封顶:  max_steps = ceil(B / (per_device_train_batch_size * gradient_accumulation_steps))
# 例（第十轮原文）: N_train=2000, bs=1, ga=16, epochs=3 ⇒ ceil(2000/16)*3 = 125*3 = 375
```

- 达任一 ⇒ **停**，记录状态；⛔ **不加码**、⛔ 不追加轮次、⛔ 不许「再试一个配方看看」。
- ⚠ **墙钟仍要记录**（记日志 + 软告警）—— 它不再拦你，但它仍是「8 GB 卡到底跑不跑得动」的**唯一证据源**：
  ⛔ 删门 ≠ 删观测（[[work-style-tool-layer-degradation-not-absence]] 同族）。
- ⛔ 本单**只给停止条件，⛔ 不给完成条件**（优化类任务无「完成」，只有「停止」）。

## §6 轮次（第九轮 Q5=(b)）—— ⚠ 第十轮已改两处

第一轮不达线 ⇒ ⛔ **不立即永久停**；**允许一次**预注册的配方修正后重跑。

- **允许动**：LoRA 超参（`r/α/dropout/lr/epochs`）· 合成数据配比 · 每标签样本数 · 模板措辞 ·
  变异算子顺序 · 随机种子 · `batch/ga/max_seq_len` —— **但全部仍须在 §5 预算内**。
- **⛔ 不许动**：底座型号（仍 `Qwen/Qwen2.5-3B-Instruct`）· **训练目标面（只格式/契约，⛔ 不碰语义）** ·
  数据源边界（仍只从生产 schema 合成；仍排除 203 尺子/原 32/隐藏集）·
  ⛔ **判据（§2）** · ⛔ 尺 / 隐藏集协议 / `stop_when` 上限。
- **修正须一次性预注册；修正后无论结果如何永久停。**⚠ 若仍不达线 ⇒ 回滚。

### 6.1 ⭐ 第十轮的**两点解除**（逐字，⛔ 未被第十一轮推翻）

1. **`QLoRA` 禁令已解除** ⇒ 「⛔ 不得改 QLoRA」**不再是禁令**（底座现为 **QLoRA 4-bit NF4**，见 §3.1）。
   ⚠ 但**其余那半仍然有效**：⛔ 不得**换小底座**、⛔ 不得**全参微调**。
   ⚠ 第十轮原句在这条上逐字是「(b) **不能**」（= 全精度 BF16 3B 在 8 GB 卡上过紧）。
2. **OOM 降级序（第十轮 Q4=(b)）** = 预注册、**只许向下**、⛔ 降过就不许再往上试：

```
1. 初始：QLoRA，bs=1，ga=16，gradient_checkpointing=True，optim=paged_adamw_8bit，max_seq_len=2048。
2. 开训 OOM：只降 max_seq_len: 2048 → 1024。
3. 若初始已设 1024，则只允许 1024 → 512。
4. 若还 OOM：停/回滚，不再试。
```

   ⚠ 第十轮附带逐字：「`gradient_accumulation_steps` **不是省显存旋钮**，不要靠 `ga 16→32` 救 OOM。
   **降到哪一档就固定，不许自动升档回试。**」

   ⚠⚠ **它与 §6 首段的「一次配方修正重跑」是【两件事】，⛔ 不许合并**：
   - **OOM 降级** = **同一次运行内**的显存适配，预注册、只降、⛔ 不涉及判据；
   - **配方修正重跑** = **判据不达标后**的第二次完整运行（§6 首段），用完即永久停。
   ⇒ ⛔ 拿 OOM 降级去**顶替**那次重跑（或反过来）**都是偷跑** —— 两者各自计数。

## §7 绑定条件与必查项（⛔ 一条都不许省）

**第三轮 4 条件（逐字）**：
1. 训练集**不得含** 203 尺子 / 原 32 题 / 隐藏集的 **prompt + answer**；
2. ⛔ **不得拿云输出当语义 gold**；
3. ⛔ **不扩到语义面、不上生产**；
4. **gate 不过立即停、⛔ 不加码第二轮**。

**第三轮 Q3 必查 6 项**：
1. **模型级零回归**：`c = 0` 且原 32 题那 **3 条反向**（本地对云错）**必须保持本地对**；
2. 契约面 **17/17**，⛔ 不得用语义提升抵契约漏修；
   ⚠ **本条是第三轮原句，⚠ 已被 §2 取代**：可执行口径 = **干净域 16/16**（`tc32` 另报）。
   ⛔ 两条**不可同时成立**（分子 16 vs 17）⇒ ⭐ 按 §2 办，⛔ 不按本条的字面数办。
3. **数据隔离**（= 上述条件 1）；
4. **预注册 artifact 先记后跑**、多 checkpoint，⛔ **不许事后挑**；
5. 本地成本/延迟**记录**，但 ⛔ **不得声明生产 ROI**；
6. **回滚机制**存在且可执行。

**第七轮 `tc32` 抄件**：
```
训练目标集：原始契约面 17 条错题，含 tc32；tc32 保留但标「污染」。
评估：tc32 不进入 C0/S0/E/b/c/net，不计主判，不计 McNemar，不计通过门，不计噪声带回滚。
tc32 修好不计 b、不报喜；tc32 未修好不计 c/E、不罚。
原始 17 条仅另报。
```

**喂靶自证（准则 10）**：判据脚本必须**拿已知坏样本喂一遍**证明它会红：
(1) `乙什么都不做`（`b=0,c=0,net=0`）⇒ **回滚**；
(2) `b=3,c=0`（net=3）⇒ **回滚**（⚠ 这条正是「不许简化成 ≥3」的机械证明，`p=0.125`）；
(3) `b=16,c=0` ⇒ **通过**。⛔ 三条都要贴出运行输出。

## §8 已知残留（⛔ 不许顺滑掉）

**(甲) 降标：8.00pp → 7.88pp。** 判绿线的真出处是 2026-10-06 **顾问件**
`docs/audit-20261006/deepseek-local-train-shape-20261006.md:446`
逐字「净提升≥16/200（8pp）且 McNemar p<0.05」。
⚠ 尺是 `N = 203`：第三轮 Q2 说「保 8pp 须 **17/203 = 8.37pp**」；第四轮 Q1=(b) 剔 `tc32` 后干净分子 **16**
⇒ **16/203 = 7.88pp，是降标**。⇒ 本单的处理：**门写在干净域上（16/16）**，⚠ **并报原始 17/203**；
⇒ **8.37→7.88 这个缺口记为已知残留**，⛔ **不宣称「保住了 8pp」**。

**(乙) 消费者阈值：判绿 ≠ 可切流。** 2026-10-06 **同一件 `:620`** 逐字：
「`min-net-correct 16` **只是可区分下限，不是生产阈值**…判绿**还需消费者阈值**
（如路由切本地要求本地 ≥ 云−2pp）；**没有这个阈值，即使判绿也不切流**」。
⇒ ⛔ **本单只批「训练 + 盲测」**，⛔ **不批接路由/切流**。
⚠ **消费者仍未点名**：`docs/decision-mc-1to4-20261008.md:87` 逐字「⛔ 唯一例外：**用户点名一个非写库消费者**，
或批准生产表加列」—— ⚠ **用户 2026-10-08 的裁决未点名消费者**。⇒ 一个可查的**未收口项**。
⇒ 训练入口处必须**写明这两条触发条件**（使其成为一处可查的声明，⛔ 不是只在对话里说过）。

## §9 回滚机制

- 不达线 ⇒ **删 adapter**，⛔ 不 merge、⛔ 不转 GGUF、⛔ 不接路由。
- 训练**阶段绝不碰 GGUF**（⛔ 量化过的 GGUF 不可训；merge/转换只发生在训练**之后**，且仅当达线）。
- 全程**零生产库写入**（`src/agent/llm_client.py::_CALLS_DB` **无条件** `INSERT INTO llm_calls`
  ⇒ 基线那次用了改道 shim；⚠ **训练/评测同样必须改道**，见 `docs/decision-mc-1to4-20261008.md:201-207`）。

## §10 交付物

1. 预注册 artifact（先记后跑：配方 + 判据 + 域 + 预算，**跑之前**冻结）。
2. 逐题判词（203 × 前后两次）+ `b/c/net/p` 四数 + 原始 `17/203`。
3. §7 六项必查的逐项结果。
4. ⚠ **回滚或收敛的显式状态**（⛔ **不得报 `done`** —— 照 S1 的既有规矩）。

## §11 ⛔ 本单**未批**的事

- ⛔ **接路由 / 切流**（消费者阈值未满足，§8 乙）。
- ⛔ **语义面**的任何改动（22 条）。
- ⛔ **生产库**写入 / 加列 / schema 变更（⚠ 仍冻）。
- ⛔ **约束解码**（L6/L7/L8 那条路）—— 它是**独立待裁课题**，⛔ 不并入本单（L8 会打到 tool_call 53）。
- ⛔ **第二次重跑**（§6：修正一次后**永久停**）。
- ⛔ `slices.json` 文件本身（仍冻）。
