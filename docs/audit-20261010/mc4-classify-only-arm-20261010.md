# MC-4 对照臂：**只喂 classify 语料**（`C_nf4`）—— 2026-10-10

> 本件是 `docs/audit-20261009/mc4-full-train-eval-20261009.md` §4.1 末尾那句
> 「要下机制结论需 **多 seed + 只训 classify 的对照臂**」的**后半**（对照臂）的答案。
> ⛔ 前半（多 seed）**仍未做**。⚠ 本件只回答那一句，⛔ 不重开主语料臂的结论。

---

## 0. 结论（三句）

1. `C_nf4`（classify-only 语料，160 行）在 203 尺子上得 **153/203**，其中 **classify = 37/50**。
2. ⭐ 脚本**动手前**写下的判据落在**第 2 支**（`37 < 38`，**恰好差 1 题**）⇒ 字面上「即便只喂 classify 语料也退化」。
3. ⚠⚠ **但那「1 题」远在本次可实测的噪声地板之内**，而且地板是**本件自己量出来的**：`C_nf4`
   训练语料里 tool_call / extract / format 行数 = **0 / 0 / 0**，而它们的分数却动了 **+4 / +2 / −1**
   ⇒ ⭐ **一个不可能有因果通道的量动了 4 题** ⇒ 4 就是这台机器的**实测噪声地板**。
   ⇒ 本件的可辩护结论是：**语料混合解释了 6 题退化里的 5 题；余下 1 题判不了**（⛔ 不是「判为真」）。

---

## 1. 口径（可复跑）

| 项 | 值 |
|---|---|
| 臂 | `R_nf4`（NF4 底模 + 运行期 Δ，⛔ 不 merge）—— 与服务候选臂同构 |
| 底模 | `Qwen2.5-3B-Instruct@aa8e72537993ba99e69dfaafa59ed015b17504d1` |
| 训练语料 | `logs/tmp/_mc4/corpus_classify_only` · **n_train = 160**（逐行实测 `type` 全 = classify） |
| 尺子 | `evals/frozen/tool_contract_v1/tasks.jsonl` = **203 行**（tc53 / cl50 / ex50 / f50） |
| 解码 | greedy (`do_sample=False`)，`max_new_tokens=256` |
| 适配器 | `logs/tmp/_mc4/classify_only_adapter/adapter_model.safetensors` = **119,801,528 B** |
| 训练超参 | r=16 / alpha=32 / dropout=0.05 / seq=1024 / lr=1e-4 / epochs=3 / grad_accum=16 / warmup_ratio=0.03 / seed=20261008 |
| 训练规模 | n_train **160** · total_opt_steps **30**（⚠ 主语料臂是 512 / **96**）· batch 1 · 4bit NF4 (double_quant, compute=bfloat16) |
| 落盘时刻 | `TRAIN_MANIFEST.json::finished_at` = `2026-10-10T00:16:09` |
| 原始件 | `logs/tmp/_mc4/classify_only_eval.json`（29,099 B） |

⚠ **适配器字节数与主语料臂逐字节相等**（都是 119,801,528）—— 这**不是**异常：LoRA 适配器的大小只由
r / alpha / target_modules 定，与训练数据无关。⇒ ⛔ 别把它当「两次训练其实是同一次」的证据。

### 1.1 ⭐ 本臂的语料与尺子**零重叠**（否则 37/50 是记忆）

⚠ 主语料臂的零重叠是**它自己**的证据（`mc4-full-train-eval-20261009.md` §2.1），
**本臂必须单独量一次**（⛔ 不继承）：

| 检查 | 重合 |
|---|---|
| 训练 160 行的 `id` ∩ 尺子 classify 50 行的 `id` | **0** |
| 用**真的** `evals/run.py:build_prompt` 生成两侧 prompt 后逐条比 | **0**（两侧空串都是 0） |

⇒ 本臂 37/50 是**真 holdout**。

---

## 2. 结果（七个臂，全部**本笔一手复算**，⛔ 不转述）

| 臂 | 语料 | 总 | tool_call /53 | **classify /50** | extract /50 | format /50 |
|---|---|---|---|---|---|---|
| `B_nf4` | 无 adapter | 149 | 25 | **38** | 37 | 49 |
| `R_nf4` | 主语料 512 | 162 | 36 | **32** | 44 | 50 |
| `M_nf4` | 主语料 512 | 145 | 23 | **40** | 33 | 49 |
| `B_bf16` | 无 adapter | 156 | 32 | **39** | 36 | 49 |
| `R_bf16` | 主语料 512 | 167 | 38 | **35** | 44 | 50 |
| `M_bf16` | 主语料 512 | 167 | 38 | **35** | 44 | 50 |
| ⭐ `C_nf4` | **classify-only 160** | **153** | **29** | **37** | **39** | **48** |

派生（相对 `B_nf4`）：

| 对比 | 总 | tc | cl | ex | f |
|---|---|---|---|---|---|
| `R_nf4` − `B_nf4` | **+13** | +11 | **−6** | +7 | +1 |
| `C_nf4` − `B_nf4` | **+4** | +4 | **−1** | +2 | −1 |
| `C_nf4` − `R_nf4` | −9 | −7 | **+5** | −5 | −2 |

---

## 3. ⭐⭐ 判据落点（判据是**动手前**写的，⛔ 不是事后凑的）

`logs/tmp/_mc4/classify_only_arm_20261010.py` 的文档串，逐字：

> 若 `C_nf4`(classify-only 语料训练) 的 classify 分 **≥ B_nf4(38)** ⇒ 训练本身**不伤** classify
> ⇒ 那条退化**来自语料混合**（干扰）；若 `C_nf4` classify **< B_nf4(38)** ⇒ 即便只喂 classify 语料也退化
> ⇒ 「磨平细粒度标签」是**这个语料/超参组合**的属性

实测 `C_nf4` classify = **37** ⇒ 落**第 2 支**，**恰好低 1 题**。

### 3.1 ⚠ 但「差 1 题」在本机器上**判不了** —— 因为地板是量出来的

⭐ 本臂**训练语料里 tool_call / extract / format 各 0 行**。一份**只含 classify** 的语料，
**不可能**有因果通道去改 tool_call 的作答。然而实测：tool_call **25 → 29（+4）**、extract **37 → 39（+2）**、
format **49 → 48（−1）**。

⇒ ⭐⭐ 结论只有一句：**这台机器上，单个臂的分数有 ≈ ±4 题的实测抖动**（本件自己量的，⛔ 不是假设）。
⇒ ⇒ 那个「差 1 题」**落在抖动里**，⛔ **不能**当作「训练伤 classify」的证据。

⚠ 并且**反向也对**：同一个地板**同时**意味着「`B_nf4` 的 38」本身也带 ±4 ⇒ ⛔ 不许用
`38 − 37 = 1` 这个差值做任何方向的判决（[[work-style-mc-floor-vs-threshold]] 的同族病）。

### 3.2 另一条**独立**的反例：这个效应**不是臂不变量**

`M_nf4`（主语料）classify = **40** > `B_nf4` = **38**。⇒ 同一份主语料，**换一条合并路径**（merge 后 requant）
classify 反而**涨 2**。

⇒ ⭐ 「混合语料磨平细粒度标签」**不能**写成一条机制断言 —— 它在 merge 路径上是**反号**的。
（⚠ 这可能同是噪声，但**它至少证明**：把 `R_nf4` 的 −6 归因给「语料」会漏掉「臂的构造路径」这个更大的变量。）

---

## 4. ⭐ 语料与尺子的**关系**（用**语料自己的 MANIFEST** 一手读数）

⚠ 这一步是为 §5 服务的：它决定了「+13 增益」该被读成**泛化**还是**记忆**。
全部读自 `evals/frozen/mc4_corpus_v1/MANIFEST.json`（⛔ 不转述别处的概括）：

| 字段 | 值 | 它判什么 |
|---|---|---|
| `disclosure.exact_collision_203` | **0** | 逐字节撞尺子：**零** |
| `disclosure.S_train_intersect_S_203` | **`empty`** | 归一化契约行骨架：**不相交**（`skeleton_keys_train` 225 / `skeleton_keys_203` 158） |
| `disclosure.slot_value_disjoint` | **`true`** | 槽位取值域：不相交（域=全部声明槽位；13 个工具带 enum/const 的 key = 0 个） |
| `disclosure.heldout_instance` | **`true`** | 实例级 holdout：成立 |
| ⚠ `disclosure.heldout_template` | **`"unverified"`** | 模板级 holdout：**未核** |
| ⚠ `disclosure.heldout_skeleton` | **`"unverified"`** | **标注**为未核 —— ⚠ 而上面 `S_train∩S_203 = empty` 是**算出来的** ⇒ ⚠ 两者粒度不同，⛔ 别互相覆盖 |
| ⚠ `disclosure.shadow_kind` | **「派生代理（由 203 criteria/expect_values 的实取值集合构成，⛔ 非人工标注 slots）」** | ⭐ **语料是从 203 尺子【派生】出来的** |
| `leak.eval_tasks` | **263** | 查漏时覆盖的评测题数 = 203 + 60（P3） |
| `degradations` | `teacher_final_answer_not_available_for_new_instances` · `corpus_is_single_source_good_of_only` | 语料**自己声明**的两条后退 |

⇒ ⭐⭐ **可辩护的读法**（一句话）：
`R_nf4` 的 +13 **不是**对 203 的记忆（0 逐字节撞、骨架不相交、槽位域不相交），
**但也⛔不是**「对未见任务形状的泛化」—— 语料**自己**写着它是从 203 的 criteria/expect_values **派生**的。
⇒ 它买到的是一次 **「同任务形状分布内的实例级 holdout 增益」**。⚠ 而**模板级**是否 holdout，**语料自己标未核**。

---

## 5. ⛔ 本件不能支撑的结论

| # | 不能说的 | 为什么 |
|---|---|---|
| 1 | 「训练**毁了** classify」 | §3.1 地板 ±4 > 差值 1；§3.2 `M_nf4` 反号 |
| 2 | 「classify 退化**来自语料混合**」 | 分支 2 落点 + 地板 ⇒ 只能说「混合解释了 6 题里的 ≈5 题，余 1 题判不了」 |
| 3 | 「+13 是**泛化**」 | §4：语料是**派生**的；模板级 holdout 未核 |
| 4 | 「`C_nf4` 的 tool_call +4 说明 classify 语料**帮**了工具调用」 | 无因果通道 ⇒ 这是**噪声**的度量，⛔ 不是效应 |
| 5 | 「这就是 llama.cpp `_q4` 的结果」 | ⛔ 这是 BNB NF4，⛔ 不是 GGUF Q4_K_M（见 §6 第 3 条） |

---

## 6. 复跑命令

```bash
# ① 训练（已跑，退出码 0；finished_at = 2026-10-10T00:16:09）
#    语料 = logs/tmp/_mc4/corpus_classify_only（160 行，sha256 见 TRAIN_MANIFEST.json）
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scripts/mc4_qlora_train.py --corpus logs/tmp/_mc4/corpus_classify_only --out logs/tmp/_mc4/classify_only_adapter --config full

# ② 评测（⚠ 必须显式 --out：脚本默认 --out 会覆盖一份既有件）
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scripts/mc4_probe_eval.py --adapter logs/tmp/_mc4/classify_only_adapter --arms R_nf4 --out logs/tmp/_mc4/classify_only_eval.json

# ③ 复算本件全部派生量（七臂 + 语料-尺子关系）
#    见 "本笔复算" —— ⚠ 未落成脚本，是一次性只读 python -c（⚠ 这是本件的诚实上限）
```

⛔ **`_q4` 臂仍未跑**（区别于本件与全文）：它要 `D:\llama_cpp\...\convert_hf_to_gguf.py` 与
`llama-quantize.exe`，⚠ **用户从未点名过这两个外部件** ⇒ 归 A/D 类，⛔ 不自行动手。

---

## 7. 未核清单（诚实上限）

1. ⚠ **单 seed**：本件与主语料臂都是 seed=20261008 一次 ⇒ ⛔ **没有** seed 重复给出的方差估计。
   §3.1 的 ±4 是**跨类型**代理（语料不可能触达的那三类），⛔ **不是** seed 重复。**多 seed 仍未做。**
2. ⚠ **模板级 holdout 未核**（§4）—— 这是语料**自己**标的 `unverified`，⛔ 不是我漏核。
3. ⚠ §6③ 的复算**没有落成脚本**（一次性 `python -c`）⇒ 与
   [[work-style-review-output-must-be-a-field]] 的要求**只达成一半**（产出了字段，未产出可复跑件）。
4. ⚠ §1.3 之外的**第五个**自述骗人字段（见下）。

### 7.1 追加：`scale_warning` 是**第五个**陈旧自述字段（⚠ `mc4-full-train-eval-20261009.md` §1.3 只列了四个）

`mc4-full-train-eval-20261009.md` §1.3 的四处 = `kind` / `finished_at` / 控制台 `S(x)=n/32` / `cond2_pass`。
本笔实测：**`scale_warning` 不在那四处里，而它同样是硬编码的 N=32 字面量**，三份 JSON **逐字相同**：

> 顾问第 24 轮 G4：n=32 / 4 优化步 / 单 seed / 底模 f16 已 28/32（天花板）⇒ 本件只出**现象提示**…

出处 = `scripts/mc4_probe_eval.py:270`（与 `:268` 的 `kind`、`:247` 的控制台 `/32` 同一处硬编码块）。
⚠ 已验证：三份文件的 `kind` 与 `scale_warning` **逐字相同**，而**真正管用的 `corpus` 字段是对的**
（`evals/frozen/tool_contract_v1`）⇒ 判据仍是 §1.3 那句：**读这个 JSON 前先看 `arms` 有几个键**。

⚠⚠ **但 `scale_warning` 与那四个的形状不同，⛔ 不能一删了之**：它是**半陈旧、半有约束力**的 ——
前半（n=32 / 28-32 天花板）对 203 运行是**假的**，后半
「⛔ 不得把 BNB NF4 的结果冒充 llama.cpp `_q4`」是一条**仍然生效的禁令**。
⇒ ⛔ 因此**本件只报不改**（⛔ 连同 §1.3 四处，都在别人的机制文件 `scripts/mc4_probe_eval.py` 里 ⇒ MECH_FROZEN）。

**做完判据**（可复跑）：`kind` / `scale_warning` 的 N=32 字面量**能从实测规模派生**而不是硬编码，
且 203 题的运行落盘里的这两个字段**不再自称 N=32**。
复跑核验：对任一渲染出的 JSON 断言
`json.load(f)['arm_definition']` 的臂数 == `len(json.load(f)['arms'])`，且 `kind` 中不出现 `N=32`。
⚠ **本判据现在会红**（三份文件全部含 `N=32`）—— 这是它**不是恒真**的证据。
