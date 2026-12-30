# MC-4 全量 adapter：训练 + 评测 记录（2026-10-09 凌晨）

> 目的：回答用户点名的那个分离问题 —— **「训练增益」vs「再量化损失」**。
> 本件是**唯一持久交付物**：adapter 落盘在 `logs/tmp/_mc4/full_adapter`，
> 而 `logs/tmp/` 是 **gitignore 的草稿区**（⚠ 不是备份，见 [[work-style-salvage-must-scan-credentials]]）。

---

## 0. 结论（三句）

1. **训练增益是真的，且跨量化档一致**：`R−B` = **+11**（bf16）/ **+13**（NF4）。
2. **merge 本身零损失**：bf16 上 `M_bf16` 与 `R_bf16` **逐条完全相同**（167=167，203 条 `ok` 与 `why` 文本全同）。
3. ⛔ **「在已量化的底模上 merge、再量化回 NF4」这条路会毁掉训练**：
   `M_nf4 = 145`，比 `R_nf4`(162) 低 **17**，甚至比**没训练的** `B_nf4`(149) 还低 **4**。

⇒ 可执行结论：部署走 **(a) 运行期挂 adapter** 或 **(b) merge 到【未量化的】bf16 底模、再用正规量化器量化一次**；
⛔ **不要**走「dequant→merge→requant」的双重量化路径。后者正是本件实测划掉的那条。

---

## 1. ⛔ 先说三件【不可比】的事（否则本件会被读成它没有的意思）

### 1.1 全仓那个 164/203 基线 **不是本件的对照组**

`evals/frozen/tool_contract_v1/MANIFEST.json` 的 `baseline_20261008`：

| 项 | 值 |
|---|---|
| 臂 | **ollama** Qwen2.5-3B-Instruct **Q4** |
| total | **164/203 (81%)** · tool_call 34/53 · extract 43/50 · classify 39/50 · format 48/50 |

本件是 **transformers + bitsandbytes**，`provider` 字段逐字写着「⛔ 非 ollama、⛔ 非 GGUF/Q4_K_M」。

⭐⭐ **本件新增一条硬证据**：连**全精度、未训练**的 transformers 底模 `B_bf16` 也只有 **156**，
**低于** ollama-Q4 的 164 ⇒ ⭐ 那 8 分差**不可能**是量化精度造成的（全精度反而更低）
⇒ 只可能来自 provider / runtime / template / harness 这一族。
⇒ ⛔ 因此**不得**把任何本件的臂与 164 比，也不得说「训练后追上了 164」。

⚠ 归因**未分离**（provider 与 template 同时变）⇒ 按准则 16 ⛔ 不拿它当锚点。

### 1.2 想接上 164 那个口径，需要一个 **q4 臂**，而它需要 llama.cpp

`_q4` 臂要 `convert_hf_to_gguf.py` + `llama-quantize.exe` ⇒ **需要用户点名 llama.cpp**（⛔ 我不得自行运行）。
⭐ 而 §0 的结论 (b) 正好指向这个臂：**正规量化器**就是它。

### 1.3 本 JSON 的自述字段有**五处会骗人**（⚠ 我先被其中一处骗过一次，全记下来）

| 字段 | 它说的 | 实测 | 出处 |
|---|---|---|---|
| `kind` | 「训练集拟合门禁（N=**32**）」 | 本次语料 = **203** 题 | `scripts/mc4_probe_eval.py:268` **硬编码** |
| `finished_at` | 「已完成」的时刻 | **只跑完 1/2 臂时就已写入** | `:288` = `time.strftime` ⇒ 是"最后一次落盘" |
| 控制台 `S(x)=n/32` | 分母 32 | 实际分母 203 | `:247` 逐字硬编码 `/32` |
| `cond2_pass` | 一个判决 | **同一模型两次运行给出相反值** | 它只用**本次运行内**存在的臂算 delta |
| ⭐ `scale_warning` | 「n=32 / 4 优化步 / 底模 f16 已 **28/32**（天花板）」 | 本次语料 = **203** 题（⛔ 2026-10-10 补入：同一处硬编码块，三份 JSON 逐字相同） | `:270` **硬编码** · ⚠⚠ **半陈旧半有约束力** |

⭐ 最后一条最值得记：`cond2_pass` 第一份文件 = `False`（缺 bf16 臂），第二份 = `True`
⇒ ⚠ 它**不是模型的属性，是本次运行的属性**。

⇒ ⭐ 判据：**读这个 JSON 之前先看 `arms` 有几个键**（键数 = 已完成臂数），
⛔ 不要读 `kind` / `finished_at` / 控制台分母 / 单份 `cond2_pass`。
（= [[work-style-point-in-time-vs-state]] 与「标签与它描述的谓词须由同一变量生成」的合体。）

⚠ 第 5 条 `scale_warning` 与那四条**形状不同，⛔ 不能一删了之**：它的后半
「⛔ 不得把 BNB NF4 的结果冒充 llama.cpp `_q4`」是一条**仍然生效的禁令**
（本件 §5 第 3 条与 §1.2 都靠它）⇒ 它该被**拆分**（陈述句按实测派生 / 禁令原样保留），⛔ 不是删掉。

⛔ 五处都在**别人的机制文件**里，本件**只报不改**（MECH_FROZEN）。
⭐ 拆分与派生的判据（可复跑、**现在会红**）写在
`docs/audit-20261010/mc4-classify-only-arm-20261010.md` §7.1。

---

## 2. 口径（可复跑）

| 项 | 值 |
|---|---|
| 底模 | `Qwen2.5-3B-Instruct@aa8e72537993ba99e69dfaafa59ed015b17504d1` |
| 尺子 | `evals/frozen/tool_contract_v1/tasks.jsonl` = **203 行**（tool_call 53 / classify 50 / extract 50 / format 50） |
| 解码 | greedy (`do_sample=False`)，`max_new_tokens=256` |
| 适配器 | `logs/tmp/_mc4/full_adapter`（`adapter_model.safetensors` = 119,801,528 B） |
| 训练超参 | r=16 / alpha=32 / dropout=0.05 / seq=1024 / lr=1e-4 / epochs=3 / grad_accum=16 / warmup_ratio=0.03 / seed=20261008 |
| 训练规模 | n_train **512** · total_opt_steps **96** · batch 1 · 4bit NF4 (double_quant, compute=bfloat16) |
| 机器 | 单卡 8 GB · `device_map={"":0}` |

### 2.1 训练集与尺子**零重叠**（否则「增益」是记忆，不是泛化）

用**真的** `evals/run.py:build_prompt` 把 203 条尺子各生成一份 prompt
（⚠ 训练侧 `TRAIN_MANIFEST.json` 逐字写 `prompt_source = "evals/run.py:build_prompt (原样)"`
⇒ 两侧**同一个生成器**，⛔ 不能自己拼一个字符串去比），再与 512 条 `train_prompts.jsonl` 比：

| 检查 | 重合 |
|---|---|
| ① 逐字节 | **0** |
| ② 归一化（去掉所有空白） | **0** |
| ③ 只比【首段输入句】（最松的一档） | **0**（尺子侧 203 个首段互不相同） |

⇒ 本次是**真 holdout**。复跑：`logs/tmp/_mc4_overlap_check_20261009.py`（rc=0）。

### 2.2 六个臂的定义（`scripts/mc4_probe_eval.py`；`arm_definition` 原样）

| 臂 | 构造 | 实测结构（`arm_repr_measured`） |
|---|---|---|
| `B_bf16` | BF16 底模，无 adapter | 0 LoRA 模块 · 0 量化层 |
| `R_bf16` | BF16 底模 + 运行期 Δ（不 merge） | **252 LoRA 模块 · lora_active=True** · 0 量化层 |
| `M_bf16` | merge(BF16 base, Δ) | 0 LoRA 模块 · 0 量化层 |
| `B_nf4` | NF4 底模，无 adapter | 252 量化层 · 0 LoRA |
| `R_nf4` | NF4 底模 + 运行期 Δ（不 merge） | 252 量化层 · 252 LoRA · lora_active=True |
| `M_nf4` | merge(dequant_NF4(base), Δ)，**再 requant 回 NF4** | 252 量化层 · 0 LoRA |

⭐ `R_bf16` 与 `M_bf16` 的**实测结构不同**（252 个 LoRA 模块 vs 已并掉）⇒ §0 第 2 条
不是"写了两份同一个东西"，是两次独立构造。

---

## 3. 结果

| 臂 | total | tool_call /53 | classify /50 | extract /50 | format /50 |
|---|---|---|---|---|---|
| `B_bf16` | **156** | 32 | 39 | 36 | 49 |
| `R_bf16` | **167** | 38 | 35 | 44 | 50 |
| `M_bf16` | **167** | 38 | 35 | 44 | 50 |
| `B_nf4` | **149** | 25 | 38 | 37 | 49 |
| `R_nf4` | **162** | 36 | 32 | 44 | 50 |
| `M_nf4` | **145** | 23 | 40 | 33 | 49 |

### 3.1 派生量（用户要的那个分离）

| 量 | 算式 | 值 |
|---|---|---|
| **训练增益 @bf16** | `R_bf16 − B_bf16` | **+11** |
| **训练增益 @NF4** | `R_nf4 − B_nf4` | **+13** |
| 量化代价（底模） | `B_nf4 − B_bf16` | −7 |
| 量化代价（训练后） | `R_nf4 − R_bf16` | −5 |
| **merge @bf16** | `M_bf16 − R_bf16` | **0**（逐条相同） |
| **merge+再量化 @NF4** | `M_nf4 − R_nf4` | **−17** |
| 该路径的净效果 | `M_nf4 − B_nf4` | **−4** |

### 3.2 一次附带得到的【确定性】证明

`R_bf16` 与 `M_bf16` 是**两次独立构造的模型**，203 条的 `ok` **与 `why` 文本全部逐字相同** ⇒
greedy 解码在本环境中**确定性**（否则不可能逐字一致）。
⇒ ⭐ 副产品：本尺子上**任何**两臂之差都**不是**采样噪声，是构造差异。

### 3.3 两处原始件（⚠ 同一次评测，**增量落盘**，⛔ 不互相覆盖）

| 文件 | 含哪些臂 |
|---|---|
| `logs/tmp/_mc4/full_eval_20261009.json` | `B_nf4`, `R_nf4` |
| `logs/tmp/_mc4/full_eval_rest_20261009.json` | `M_nf4`, `B_bf16`, `R_bf16`, `M_bf16` |

⚠ 跨这两份的 delta（如 `M_nf4 − R_nf4`）**脚本自己算不出来**（它只用同一次运行内的臂）⇒
上表 §3.1 里带跨文件的数**是我算的**，算式已逐条列出。

---

## 4. ⭐ 训练增益是一次【交易】，⛔ 不是全面变好 —— 且它在两档量化上都复现

对 203 条逐条比 `ok`：

| 对照 | 变对 | 变错 | 净 | tool_call | classify | extract | format |
|---|---|---|---|---|---|---|---|
| `B_bf16 → R_bf16` | 21 | 10 | **+11** | +6 | **−4** | +8 | +1 |
| `B_nf4 → R_nf4` | 25 | 12 | **+13** | +11 | **−6** | +7 | +1 |

⭐⭐ **`classify` 在两档量化上都退化**（−4 / −6），而 `extract` 两档都 +7~+8
⇒ 这个"交易"**不是量化伪影**，是**训练本身**的属性。

### 4.1 classify 的退化长什么样（NF4 档 8 条里 7 条可读）

| id | B（原样正确） | R（变成错） |
|---|---|---|
| cl10 | 标签对 | 期望 `利空` 实得 `利好` |
| cl13 | 标签对 | 期望 `中性` 实得 `利好` |
| cl15 | 标签对 | 期望 `中性` 实得 `利好` |
| cl27 | 标签对 | 期望 `资金面` 实得 `事件面` |
| cl41 | 标签对 | 期望 `看多` 实得 `看空` |
| cl46 | 标签对 | 期望 `上升` 实得 `震荡` |
| cl47 | 标签对 | 期望 `下降` 实得 `震荡` |
| cl50 | 标签对 | 期望 `下降` 实得 `震荡` |

⚠ 形态：**方向性标签（上升/下降）被塌向中间档（震荡）**，另有两次塌向 `利好`。
⇒ 像是单适配器在混合语料上**把细粒度标签区分磨平**，同时把 `tool_call`/`extract` 的**格式遵循**学好了。

⛔ **证据强度**：n=203、**单 seed**、8 条退化 ⇒ 这是**现象**，⛔ 不足以下"训练毁了 classify"的机制断言。
要下机制结论需**多 seed + 只训 classify 的对照臂**。

⭐ **2026-10-10 追加：后半（对照臂）已做** ⇒ `docs/audit-20261010/mc4-classify-only-arm-20261010.md`。
一句话：`C_nf4`（classify-only 语料 160 行）classify = **37/50**，判据落在**第 2 支、恰好差 1 题**，
⚠ **但本件自己量出本机单臂抖动 ≈ ±4 题**（该语料 tool_call/extract 行数 = 0/0，而两者各动了 +4/+2）
⇒ 那 1 题**判不了**；且 `M_nf4` classify = **40** > `B_nf4` 38 ⇒ 该效应**不是臂不变量**。
⚠ **前半（多 seed）仍未做。**

---

## 5. ⛔ 本件不能支撑的结论

1. ⛔ **不能**说"训练让模型变好到某百分比" —— 增益依赖**尺子**（203 题，且
   `derivation_disclosure` 自己记着 known_good/known_bad 是**生成器造的**，⛔ 非人工金标）。
2. ⛔ **不能**把任何臂与 164 比较（§1.1）。
3. ⛔ **不能**把 bnb NF4 的结果冒充 llama.cpp `_q4`（`:270` 原文点名禁止）。
4. ⛔ **不能**断言"量化吃掉了训练增益" —— 恰恰相反，本件实测**训练增益跨量化档稳定**（+11/+13）；
   吃掉增益的是**特定的 merge→再量化路径**（§3.1 最后两行）。
5. ⛔ **不能**由本件决定最终部署形态 —— (a) 与 (b) 哪条更优，取决于 `_q4` 臂（需 llama.cpp）。

---

## 6. 复跑命令

```bash
# 训练（已完成，退出码 0）
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/mc4_qlora_train.py \
  --corpus evals/frozen/mc4_corpus_v1 --out logs/tmp/_mc4/full_adapter --config full

# 评测（⚠ 必须显式 --out：脚本默认 --out 会覆盖一份既有件）
# 第一轮
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/mc4_probe_eval.py \
  --adapter logs/tmp/_mc4/full_adapter --corpus evals/frozen/tool_contract_v1 \
  --arms B_nf4,R_nf4 --out logs/tmp/_mc4/full_eval_20261009.json
# 第二轮
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/mc4_probe_eval.py \
  --adapter logs/tmp/_mc4/full_adapter --corpus evals/frozen/tool_contract_v1 \
  --arms M_nf4,B_bf16,R_bf16,M_bf16 --out logs/tmp/_mc4/full_eval_rest_20261009.json
```

⚠ 提交流程下 `logs/tmp/` 不进库 ⇒ 要长期留存的**只有本文件**。

### 6.1 ⭐ 两份原始 JSON 已**抢救入仓**（2026-10-09 04:3x）

| 仓内路径 | 字节 | sha256 前 16 |
|---|---|---|
| `docs/audit-20261009/mc4-raw-full_eval_20261009.json` | 56,634 | `6216816d7539f5a2` |
| `docs/audit-20261009/mc4-raw-full_eval_rest_20261009.json` | 111,755 | `a103cd2e9a0c6889` |

- ⚠ **抢救前已扫凭据**（见 [[work-style-salvage-must-scan-credentials]]）：唯一命中是
  `max_new_tokens` 被 `token` 模式误配，⛔ **无凭据**。
- ⚠ **抢救后逐字节比对源**：两份均 `True`（⛔ 不是"看起来一样"）。
- ⚠ git 收不收是**按路径跑 `git add --dry-run` 实测的**（⛔ 不认 `check-ignore`）⇒ 两条都 `add`。
- ⇒ ⭐ 从此 §3 的表**可由仓内件独立复算**；`logs/tmp/` 里那两份降级为草稿副本。

---

## 7. 未核清单（诚实上限）

- [ ] `_q4` 臂（需用户点名 llama.cpp）⇒ 才可谈 §0 结论 (b) 的实际代价
- [ ] 多 seed / classify 专用对照臂 ⇒ 才可谈 classify 退化的机制
- [ ] ollama Q4 vs transformers 的 8 分差，归因未分离（§1.1）
- [x] ~~两份 JSON 是否入仓~~ ⇒ **已入仓**（§6.1，2026-10-09）
