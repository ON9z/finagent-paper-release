# DeepSeek 顾问 · 第十八轮（把 p3_fewshot_v1 的冻结值算到最优）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc4_round18_20261008.py`（⛔ 未含任何凭据）。
> 触发：用户 2026-10-08「p3_fewshot_v1.json 补写的冻结值**最优**后再给我复制」。
> ⚠ 本轮喂出去的事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。
> ⚠ 关键新事实：我**当场量了**本机 `temperature=0` 的确定性（短前缀 0/6 翻），
> 而设计件赖以立 `R=5` 的那句「会翻」是**转述**，我本轮**没复现**。

## 问

问 DeepSeek（第十八轮）：把 **`p3_fewshot_v1` 的冻结值**算到【最优】—— 判我下列候选，⛔ 别和稀泥。

═══ 0. 我喂给你的事实，**逐条标了性质**（⛔ 实测与转述不许混）═══

【本轮当场实测】(命令与输出都在我手上，可复跑)
F1. 本机 = ollama 0.34.2 · `qwen2.5-3b-instruct:latest`(2.1GB, q4) · RTX 4060 Laptop 8GB。
F2. ⭐ **`temperature=0` 在本机【确定】还是【非确定】** —— 我直接量了：
    6 条**短**提示（每条 <60 token，⛔ **无 few-shot 前缀**）× **5 次**复跑 × 两种写法
    （`seed=0` 与 **不传 seed**）⇒ **两组各 0/6 条题翻过，逐字相同**。
    ⚠⚠ **局限（我不外推）**：真正的 P3 基线 prompt 是 **~10 条 shot + schema**，远长于这次探针
    ⇒ 「长前缀下是否仍确定」**本探针未覆盖**。
F3. 我单独量过：`num_predict=48` 下这批短题**没有一条**因长度截断。

【转述】(来自设计件/顾问，⛔ 我本轮未复现)
F4. 设计件 `docs/mc4-criterion-reanchor-and-separation-design-20261008.md` §3.6 逐字：
    「顾问第十三轮 Q3-E 逐字：R=3 不够，『tc41 在逐字原样复跑里翻过，R=3 的多数票对接近 0.5 的题没有稳定力』。
     ⇒ 每臂 **R = 5 次**，**逐题多数票**。」
    ⚠ 依据是一句**关于复跑会翻**的说法，而 F2 在本机**没有复现**（仅在短前缀范围）。
F5. 设计件 `:320` 逐字：「`193` 与 MANIFEST 的 `192` 差 1：`temperature=0` **非确定**（本文件 §3.6 的 R=5 地板已实测）」
    —— ⚠ 这是**转述**，且它引的 §3.6 里我**找不到那次的原始输出**。
F6. 上一轮顾问（第十六轮）给的补写 JSON 逐字：
    `shots_per_type: 5` · `do_sample:false, temperature:0, top_p:1, seed:0, max_new_tokens:256, **repeats:1**`
    · `shot_source: frozen_shot_bank`（若暂用 203，冻结 ID 且**这些 ID 不得进训练**）
    · 「学生如果也进 P3，**必须用同一 prompt**」。
F7. 门⑤ 的对照量 = 在 **N≥60 的 P3 集**上、相对**冻结 few-shot 基线**的 **`net >= 6`**；
    它的用途逐字是「判『**是能力涨还是只涨分数**』的唯一门」。
F8. 本地基线在 **203 那把尺**上 = `164/203`（tool_call 34/53 · extract 43/50 · classify 39/50 · format 48/50）；
    老师 deepseek-flash = `193/202`。⚠ 这两个都是**别人尺上的数**，与 P3 不同宇宙。

═══ 1. 我自己看到的**不对称风险**（请判对不对；⚠ 方向很重要）═══
偏的方向 = 「**让门更容易过**」（= 更容易宣布『训练涨了能力』），因为对照（基线）偏弱时 `net>=6` 就更容易达到。

C1. **`repeats:1`（F6）与 `R=5 逐题多数票`（F4）直接冲突。**
    若**臂**做 5 次多数票（多数票会**降噪**）、而**基线**只跑 1 次 ⇒ 基线**系统性偏弱** ⇒ 门偏松。
    ⭐ 我的候选：**基线也必须 `repeats=5` + 逐题多数票**（⛔ 不能只动一边）
    ➜ 但如果 F2 在长前缀下也成立（temp=0 确定），R=5 对双方都是**空操作** ⇒ 那时**关键是对称性**，取 1 或 5 都行。
    ⚠ 请你判：**该怎么冻**？并请在「temp=0 确定」与「temp=0 不确定」**两个世界**下分别说对错。

C2. **`max_new_tokens:256`（F6）我未验截断。**
    若基线答案被截断 ⇒ 基线偏弱 ⇒ **同方向偏**（门松）。
    ⭐ 我的候选：`512` + 一条**硬断言**「**`finish_reason=='length'` 的条数必须 = 0**，否则抬高重跑」。
    ⚠ 请判最优值与验法。⚠ 并注意：这条断言若写成「**平均长度 < 上限**」就**恒真**，请给**会变红**的形状。

C3. **`shots_per_type:5` 也是补写**（第十六轮原话：「你贴的原文没有给 shot 数…因此任何具体值都是补写」）。
    ⭐「最优」我倾向**不是拍一个数**，而是：在一个**与 P3 不相交**的集上**扫** shot 数 ⇒ 取最优 ⇒ **冻结** ⇒ 再在 P3 上**只跑一次**。
    ⚠ 但候选扫描集如果是 **203**，而 shots 又取自 203，则「在 203 上扫 shot 数」**有循环成分**（shots 本身在评测集里）。
    ⚠ 请裁：扫哪个集（203 / 专门 dev 集 / 别的）· 扫哪些值 · **值不值得**（还是拍 5 更诚实——因为扫过的数无法再称「冻结前的补写」）。

C4. **请你穷举其余会让对照不对称的自由度**（每个都要给**机械判据**，即「什么输入下它会变红」）。
    我已想到但没定的：shot 的**顺序** · **标签均衡**（每类几条）· shot 是否**随机抽**（若是，抽的种子要不要冻）·
    prompt 里 schema 的**呈现形式**（F6 自己说「原文你没贴，我不知道」⇒ 是补写）· **截断/超长输入怎么处理** ·
    学生臂与基线**是否逐字同 prompt 同解码** · **打分器**是否同一个 `good_of` · 基线与臂是否**同一批机器/同一 batch 设置**
    （⚠ 本机 batch 变化是否会让贪心解码漂移，见 F5 的存疑）· 还有哪些我没想到的？

═══ 2. 我要的产出 ═══
Q1. C1 判：`repeats` / 聚合方式**怎么冻**（两个世界分别说）。
Q2. C2 判：`max_new_tokens` **最优值** + **会变红的**验法。
Q3. C3 判：shot 数的「最优」= **拍值**还是**扫后冻**？扫哪个集？值不值得？
Q4. C4：**穷举**其余不对称自由度 + **每条的机械判据**（会变红的那种）。⛔ 不要给「注意一下」这种不可执行的建议。
Q5. ⭐ 最后给我一份**可复跑的最终 JSON 字段表**：字段名 + **值** + 每个值**一句话理由** + 每个值配一条**变红条件**。
    ⛔ 别和稀泥：**若你认为我上面某个候选是错的，直接说错在哪。**


## 答（逐字，⛔ 未改一字）

结论先砸出来：

- **C1：你对。** 冻结必须是：**基线也 `repeats=5` + 逐题多数票**。只给臂 5、基线 1，**错**，门偏松。  
- **C2：方向对，但 `512` 不是“拍”出来的最优。** 最终可冻 `512` 作为安全下限；但必须先在与 P3 同长 prompt 的 dev 上量 `P100`，若 `2*P100 > 512` 就抬高。断言必须是 `done_reason=="length"` 条数 = 0，不是平均长度。  
- **C3：扫后冻优于拍，但只能扫专门 dev。用 203 扫是错的。** 而且如果 P3 是四类，`shots_per_type:5` 很可能直接错：总 shot=20，与 F2/F4 的“~10 条 shot”冲突。应冻 `shots_total≈10` + 每类计数，不是裸 `5/type`。  
- **C4：你漏了 `num_ctx`、`num_batch`、`model_digest`、`stop`、normalizer、parse error policy、retry、concurrency、adapter/量化、上下文复用等。** 下面穷举。  
- **Q5：最终字段表在最后。**

---

## Q1. `repeats` / 聚合怎么冻

### 冻结值
```text
repeats = 5
seed = 0
aggregate = per_item_majority_good_of
majority_threshold = >=3/5
baseline 和 student arm 必须完全相同
```

### “temp=0 长前缀确定”世界
若你用**真正的 P3 同长 prompt**、同样 `num_ctx/num_batch/num_gpu/num_thread`，跑 5 次逐字相同，那么：

- `R=1` 双方：可以，不偏。
- `R=5` 双方：可以，多数票是空操作。
- `基线 R=1`、`臂 R=5`：在“完全确定”下也不偏，因为 5 次相同；但这会掩盖隐藏非确定，**不建议**作为正式协议。

所以：**若没做全长度确定性探针，不能进这个世界的结论。**

### “temp=0 长前缀不确定”世界
- `R=1` 双方：期望上对称，但方差大，`net>=6` 容易被噪声推过或推不过。
- `R=5` 双方 + 逐题多数票：最低可接受。
- `基线 R=1`、`臂 R=5`：**错**。多数票系统性降噪，基线偏弱，门偏松。
- `R=5` 不是统计最优，只是地板。若门临界且 5 次仍大量翻，升到 `R=9/11`，但必须双方同时升。

**最终判：冻 `R=5` 双方。`seed=0`。若你声称“temp=0 确定所以 R=1 也行”，必须交出全长度 prompt 的 5 次 raw log；否则红。**

---

## Q2. `max_new_tokens` 最优值 + 会变红的验法

### 冻结值
```text
max_new_tokens = num_predict = 512
```

理由：`256` 未验；`48` 的 F3 不能外推到长 prompt/长输出；`512` 对 JSON/tool_call/classify/extract 足够，且比 `1024` 省。若 dev 同长 prompt 上实测 `P100 > 256`，则改：
```text
max_new_tokens = max(512, ceil(2 * P100))
```
冻结前改，P3 不要再改。

### 会变红的验法
每条输出记录：

```text
done_reason / finish_reason
eval_count
prompt_eval_count
```

硬断言：

```text
count(done_reason == "length") == 0
max(eval_count) < max_new_tokens
prompt_eval_count + eval_count < num_ctx   # 任一条
```

任一条红，就抬高 `num_predict`，**基线+臂全部重跑**。  
⛔ 不要写 `平均长度 < 上限`，那几乎恒真。  
⛔ 不要只重跑被截断的那一条；那会造成不对称。

---

## Q3. `shots_per_type` 的最优

**最优是“扫后冻”，但前提是扫集必须是专门 dev。**  
机械规则：

- 扫集：`dev`，N≥60。
- 必须满足：`dev ∩ P3 = ∅`，`dev ∩ train = ∅`，`dev ∩ frozen_shot_bank = ∅`。
- **203 不能用来扫 shot 数**，因为若 shots 来自 203，shot 本身就在评测集里，循环。
- 扫值：不要只扫 `shots_per_type`。应冻：
  ```text
  shots_total: 10
  shots_per_type_counts: 预先均衡分配
  ```
  若 P3 四类，例如 `3/3/2/2`；若 P3 两类，才可 `5/5`。
- 选择规则预注册：在 dev 上最大化**冻结 few-shot 基线的绝对分**，平局选更小 `shots_total`。
- 扫完冻结，然后 P3 只跑一次。

若没有专门 dev：**拍 `shots_total=10` + 均衡分配，比拍 `shots_per_type=5` 诚实。**  
因为 `shots_per_type:5` 在四类下总 shot=20，与 F2/F4 的“~10 条 shot”冲突。**这个候选如果 P3 是四类，是错的。**

---

## Q4. 其余不对称自由度穷举 + 机械判据

机械总原则：所有运行写 `run_manifest.json`；基线和臂逐字段 diff；任一 diff 红。

| 自由度 | 机械判据：什么输入下变红 |
|---|---|
| 模型 tag/digest | `model_digest != frozen_digest`，或 model 字符串含 `:latest` 且无 digest |
| Ollama 版本 | `ollama_version != 0.34.2` |
| GPU/CPU offload | `num_gpu/main_gpu/tensor_split/low_vram` 与冻结值不等 |
| 线程/批 | `num_thread/num_batch/f16_kv` 与冻结值不等 |
| 上下文窗口 | `prompt_eval_count + eval_count >= num_ctx` 任一条 |
| 解码参数 | `temperature/top_p/top_k/min_p/repeat_penalty/presence/frequency/stop/seed` base vs arm 不等 |
| 输出长度 | `done_reason=="length"` 条数 >0；或 `max(eval_count) >= max_new_tokens` |
| 重复聚合 | 任一臂 `repeats != 5`；R 为偶数；不是逐题多数票；阈值不是 3/5 |
| best-of | 出现“取 5 次最好”而不是多数票 |
| 题集 ID | base/arm `sample_ids_hash` 不等 |
| 题集顺序 | `sample_order_sha256` 不等 |
| N | `n_pairs < 60` |
| 指标宇宙 | 用 203/192/193 的数去算 P3 门 |
| 门公式 | 不是配对 `sum(arm_i - base_i)` |
| 门阈值 | `gate_threshold != 6` |
| 打分器 | base/arm `good_of_sha256` 不等 |
| normalizer | base/arm `normalizer_sha256` 不等 |
| parser | base/arm parser 版本不等 |
| parse error | `parse_errors_dropped > 0` |
| retry | 逐题 retry，而不是整轮 abort 重跑 |
| timeout | `timeout_count > 0` |
| 并发 | `concurrency > 1` |
| prompt 模板 | `prompt_template_sha256` 不等 |
| system prompt | `system_sha256` 不等 |
| schema 呈现 | `schema_sha256` 不等，含空白/字段顺序 |
| shot 来源 | 不是 `frozen_shot_bank` |
| shot IDs | 实际 `shot_ids_hash` 不等于冻结 |
| shot 顺序 | `shot_order_sha256` 不等 |
| shot 标签 | `shot_labels_sha256` 不等 |
| shot 计数/均衡 | `sum(per_type_counts) != shots_total`；实际计数不等 |
| 随机抽 shot | 无冻结 seed，或每次抽出的 IDs 不同 |
| 超长输入 | `input_truncated == true`，或超过 `num_ctx` 策略 |
| 学生臂 prompt | base/arm `prompt_sha256` 不等 |
| 学生臂解码 | base/arm `options_sha256` 不等 |
| adapter | 基线 adapter 非 null，或学生 adapter sha 不等于冻结 |
| 量化 | `quantization != q4` 或无记录 |
| KV cache 类型 | `f16_kv` 等与冻结不等 |
| 数据泄漏 | `P3∩train`、`P3∩shot`、`shot∩train` 任一非空 |
| dev 扫描泄漏 | `dev∩(P3∪shot∪train)` 非空 |
| 非确定探针 | 无全长度 raw log 却声称 temp=0 确定 |
| 单边降噪 | 只有臂 `R=5`，基线 `R=1` |
| 上下文复用 | `context_reuse == true` 或复用历史 messages |
| 运行顺序 | `run_order_sha256` 不等 |
| keep_alive | `OLLAMA_KEEP_ALIVE/keep_alive` 不等 |
| 环境变量 | `OLLAMA_NUM_PARALLEL/CUDA_VISIBLE_DEVICES` 不等 |

---

## Q5. 最终 JSON 字段表

下面这张表就是 `p3_fewshot_v1` 的可复跑冻结字段。未知 sha 必须冻结前填入；不填就视为未冻结。

| 字段 | 冻结值 | 一句话理由 | 变红条件 |
|---|---|---|---|
| `protocol_id` | `"p3_fewshot_v1"` | 固定协议名 | 日志中缺失或不等 |
| `model` | `"qwen2.5:3b-instruct"` | 去掉 `latest` | 含 `:latest` 或无 digest |
| `model_digest` | `<sha256>` | 防 latest 漂移 | 实际 digest != 冻结 |
| `ollama_version` | `"0.34.2"` | F1 本机版本 | 实际版本不等 |
| `temperature` | `0` | 贪心 | !=0 |
| `do_sample` | `false` | 不采样 | !=false |
| `top_p` | `1` | 不额外截断 | !=1 |
| `top_k` | `1` | 强制贪心 | !=1 |
| `min_p` | `0` | 不额外截断 | !=0 |
| `repeat_penalty` | `1.0` | 不惩罚 | !=1.0 |
| `presence_penalty` | `0` | 不惩罚 | !=0 |
| `frequency_penalty` | `0` | 不惩罚 | !=0 |
| `stop` | `[]` 或冻结列表 | 防单边早停 | base/arm stop hash 不等 |
| `seed` | `0` | 可复跑 | base/arm seed 不等 |
| `repeats` | `5` | 双方对称降噪 | 任一臂 !=5；R 偶数 |
| `aggregate` | `"per_item_majority_good_of"` | 先判分再逐题多数票 | 任一臂不是该聚合 |
| `majority_threshold` | `">=3/5"` | 奇数多数票 | !=3/5 |
| `max_new_tokens` | `512` | 防截断安全下限 | 有 `length` 截断 |
| `num_predict` | `512` | Ollama 对应字段 | !=512 或与 max_new_tokens 不等 |
| `num_ctx` | `8192` | 防长前缀静默截断 | `prompt_eval_count+eval_count>=num_ctx` |
| `num_batch` | `512` | 固定批处理 | 实际不等 |
| `num_gpu` | `999`/全 offload | 固定 GPU offload | 实际 offload 配置不等 |
| `num_thread` | `<pin>` | 固定 CPU 线程 | 实际不等 |
| `concurrency` | `1` | 防并发/batch 交互 | >1 |
| `run_order_sha256` | `<sha256>` | 固定运行顺序 | 不等 |
| `sample_ids_hash` | `<sha256>` | 基线与臂同一 P3 样本 | base/arm 不等 |
| `n_pairs_min` | `60` | 门⑤要求 | `<60` |
| `gate_universe` | `"P3"` | 不用 203 尺 | 用 203/192/193 算门 |
| `gate_formula` | `"sum(arm_i - base_i)"` | 配对净胜 | 公式 hash 不等 |
| `gate_threshold` | `6` | F7 | !=6 |
| `scorer_sha256` | `<sha256>` | 同一个 `good_of` | base/arm 不等 |
| `normalizer_sha256` | `<sha256>` | 同一后处理 | base/arm 不等 |
| `parse_error_policy` | `"count_as_fail_no_drop"` | 不静默丢失败 | `parse_errors_dropped>0` |
| `retry_policy` | `"abort_and_rerun_all_on_error"` | 防逐题重试偏置 | per-item retry >0 |
| `shot_source` | `"frozen_shot_bank"` | 固定 shot 来源 | 动态抽取 |
| `shots_total` | `10` | 对齐 ~10 shot | !=10，除非 dev 扫描后重冻 |
| `shots_per_type_counts` | 均衡到 total=10；四类如 `3/3/2/2` | 防 `5/type` 变 20 shot | `sum(counts)!=shots_total` |
| `shot_ids_hash` | `<sha256>` | 冻结具体 ID | 实际 shot IDs 不等 |
| `shot_order_sha256` | `<sha256>` | 顺序固定 | 不等 |
| `shot_labels_sha256` | `<sha256>` | 标签固定 | 不等 |
| `schema_sha256` | `<sha256>` | schema 逐字冻结 | 不等 |
| `prompt_template_sha256` | `<sha256>` | role/分隔/空白冻结 | base/arm 不等 |
| `same_prompt_required` | `true` | F6 学生同 prompt | base/arm prompt hash 不等 |
| `same_decode_required` | `true` | 解码同配置 | base/arm options hash 不等 |
| `shot_train_intersection_empty` | `true` | shots 不进训练 | `shot_ids∩train_ids` 非空 |
| `p3_shot_intersection_empty` | `true` | 防评测泄漏 | `p3_ids∩shot_ids` 非空 |
| `p3_train_intersection_empty` | `true` | 防训练泄漏 | `p3_ids∩train_ids` 非空 |
| `determinism_probe` | `"full_length_dev_5x_raw"` | F2 不能外推长前缀 | 无 raw log 却声称确定 |
| `nondeterminism_policy` | `"if any flip: both arms R=5 majority"` | 非确定世界对称 | 只给一臂 R=5 |
| `shot_scan` | `null` 或 `<dev_scan_meta>` | 若扫，必须 dev | `dev∩(P3∪shot∪train)` 非空 |
| `length_truncations` | `0` | C2 硬断言 | `>0` |
| `max_output_tokens_lt_max_new_tokens` | `true` | 防上限处伪 stop | `max(eval_count)>=max_new_tokens` |
| `prompt_eval_plus_eval_lt_num_ctx` | `true` | 防输入截断 | 任一条 `>=num_ctx` |
| `errors` | `0` | 无静默失败 | `>0` |
| `missing_outputs` | `0` | 无缺失 | `>0` |
| `base_arm_options_sha256_equal` | `true` | 解码对称 | 不等 |
| `base_arm_sample_ids_equal` | `true` | 同题 | 不等 |
| `adapter_base` | `null` | 基线无 adapter | 非 null |
| `adapter_student` | `<sha256>` | 学生 adapter 冻结 | 实际不等 |
| `base_model_digest` | 同 `model_digest` | 同底座 | 不等 |
| `quantization` | `"q4"` | F1 | 无记录或不等 |
| `f16_kv` | `<pin>` | KV cache 固定 | 不等 |
| `low_vram` | `<pin>` | 显存策略固定 | 不等 |
| `main_gpu` | `<pin>` | GPU 固定 | 不等 |
| `tensor_split` | `<pin>` | 多卡策略固定 | 不等 |
| `keep_alive` | `<pin>` | 模型驻留固定 | 不等 |
| `OLLAMA_NUM_PARALLEL` | `<pin>` | 防并发漂移 | 不等 |
| `OLLAMA_KEEP_ALIVE` | `<pin>` | 防加载漂移 | 不等 |
| `CUDA_VISIBLE_DEVICES` | `<pin>` | 固定 GPU | 不等 |

最终一句：**`p3_fewshot_v1` 最优可执行冻结 = 双方 `R=5` 多数票、`max_new_tokens=512`、`num_ctx=8192`、`shots_total=10` 均衡、P3 门只跑一次、所有 manifest 字段 base/arm 全等；任一 hash 不等或任一 `length` 截断，整轮作废重跑。**
