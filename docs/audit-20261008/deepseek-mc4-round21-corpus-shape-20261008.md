# DeepSeek 顾问 · 第二十一轮（训练语料生成器的落地形状）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc4_round21_20261008.py`（⛔ 未含任何凭据）。
> 触发：用户 2026-10-08「继续推，然后完成LLM所有相关」；§5 第 −1 步（语料 + 探针）。
> ⚠ 事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。
> ⚠ 关键：上一轮顾问给的 `fp` 公式里有两个键在本仓**不存在**（G1）⇒ 本轮请它裁替代口径。

## 问

问 DeepSeek（第二十一轮）：MC-4 **训练语料生成器**的落地形状。⛔ 别和稀泥，我某个判断错了就直接说错在哪。

═══ 0. 事实，**逐条标了性质**（⛔ 实测与转述不许混）═══

【本轮当场实测】(命令与输出都在我手上, 可复跑)
G1. 203 那把尺的 schema 实测 = `{id, type, input, criteria}`（部分行另有 `no_tool_contract` 53 行 /
    `expect_values` 50 行）。⚠⚠ **`template_id` 与 `slots` 两个键在本仓 203 里【都不存在】**（0/203、0/203）。
    ⇒ 你上一轮（round15 §6.2）写的 `fp(t) = sha256(template_id + canonical(slots) + good_of(t))`
      **按写法跑不了** —— 右边有两个键在数据上不存在（§6.2.1 已实测落盘）。
G2. 型别分布 = `tool_call 53 / extract 50 / classify 50 / format 50`。
G3. ⭐ 本仓**已有**一个「派生模板键」的先例并已落盘：`evals/_gen_mc4_shot_bank_v1.py:tkey()`
    （口径 = `extract` 取**字段名集**、`classify` 取**标签表**），冻结进
    `evals/frozen/mc4_shot_bank_v1.json` 的每条 shot（键名 `derived_template_key`），并在文件头**自称代理**。
G4. P3（能力门，已建）的 6 个模板键 = `{symbol,hold_pct}` · `{symbol,gap_pct}` · `{symbol,stage}` ·
    `[必减,观察,可加]` · `[免披露,需披露,需问询]` · `[可交易,禁交易]`。
G5. 老师（deepseek-flash）**只在 203 上**跑过：本轮实测 **193/202** —— ⚠ 203 里有 **1 条空回复**（`ex17`，
    空回复 ⇒ 分母 202，⛔ 不是 193/203）；**另有 9 条真失败**，逐题 `why` 已在手：
    · `tc17` 工具错（期望 `get_recent_news` 实得 `get_latest_policies`）· `tc53` 工具错（期望 `get_industry_stocks` 实得 `query_iwencai_stocks`）
    · `tc32/tc33/tc34` **参数值错 —— 全部是同一个形状：老师用了中文名而不是枚举**（`channel` 期望 `report`/`announcement`/`investor`，实得 `研报`/`公告`/`投资者关系`）
    · `ex42/ex44/ex45` 字段 `event_type` **过度具体**（期望 `财报披露`/`问询函`/`回购注销`，实得 `三季报披露`/`收到交易所问询函`/`股份回购注销`）
    · `cl33` 标签错（期望 `事件面` 实得 `基本面`）
    ⚠ 本地 3B（q4）基线同轮实测 = **164/203**。⚠⚠ 请特别注意：**9 条失败里 6 条是「映射/形状」错**（枚举名、
    过具体字面量），⛔ 只有 1 条是真语义错（`cl33`）—— 这与 G11 的配比问题**直接相关**。
G6. 语料生成器**尚不存在**（当场列名字：`evals/` 下无 `*corpus*`、无 `tr_*`；`evals/tasks.jsonl` 40 行且**不是 JSONL**，解析失败）。
G7. `good_of` 对**任意新实例** label-exact —— 本轮当场喂靶：4 条手写新实例全绿、同一批喂坏答案全红。
G8. §5 的执行顺序：`−1 语料+探针 → 0 三臂 → 1 零因 → 2 地板 → 3 臂 → 4 判决`。
    你 Q4/Q5 给的最小可跑 = 探针 **32 条（8 条每类）**、完整语料 **N=512 × 3 epoch**（墙钟 ≈ 51 min）。
G9. `scripts/mc4_qlora_smoke.py:106` 逐字 `bnb_4bit_compute_dtype=torch.float16`，`:140` 打印
    「记录本次选中的 compute_dtype = torch.float16（**若日后改 bf16 必须重跑本门**）」；而你 Q5 指定 **compute bf16**。

【转述】(⛔ 本轮未复现)
G10. 你 round15 Q1(c) 的**双源形状**：① 手写 N 条新实例（槽位值与 203 不重合）② 每条用 `good_of(task)` 出 `y_hard`
     ③ deepseek-flash **只在它自己过了 `_score_*` 的题上**贡献最终答案 ④ ⛔ 禁止把 deepseek 整段原始输出当目标。
G11. 你 round15 §6.7 的机械含义（我抄的）：`classify` 与「工具辨析」应占**显著权重**，
     ⛔ **不能**按 203 的 `50/50/50/53` 自然比例照搬，否则大量算力花在教模型抄字段。

═══ 1. 请你只答这五问，⛔ 别和稀泥 ═══

H1.（最重要）**「手写 N 条新实例」的诚实落法是什么？**
    逐条手打 512 条 + 32 条不现实。我提的候选形状 = **手写「题面骨架」（受控词表）× 槽位值池**
    （值池与 203 / P3 均不重合），并**逐条断言**「本实例的槽位不在 203 任何一条里」。
    ⚠ 我的顾虑（这正是要你裁的）：这样「模板」就是我写的**骨架字面量**，而 203 的骨架**也是手写的**
    ⇒ **骨架泄漏没有任何机器可查的键**（§6.2.1 已判「模板检查是近似」）。请裁：
    · 这个形状够不够？还是你会要求「骨架必须与 203 的骨架**在语义上**不相似」而给出一个**可执行的**判据？
    · 若我给不出可执行判据 ⇒ 请**明确说**「本仓拿不到骨架级不相交的证据」，⛔ 别让我编一个代理假装是它。

H2. **实例泄漏键 `fp` 的正确形状**（G1 实测原式不可执行）。我提的替代 =
    `fp(t) = sha256(canonical({"input": t["input"], "answer": good_of(t)}))`，`F_train ∩ F_eval = ∅`。
    请裁：对不对？⚠ 它比原式**更严还是更松**？还漏什么（例如「同 input 不同答案」要不要也算泄漏）？

H3. **配比**（G11）：请给一个**机械可写死**的配额（每类条数 + 依据），并给一条**会变红**的判据，
    证明这份配额**不是**照抄 203 的自然比例。⚠ 我给不出「显著权重」的操作定义 —— 请你给。

H4. **老师答案的接入形状**（G10 的 ③④）。⚠ 关键困难：**老师只在新实例之外的 203 上跑过**（G5）
    ⇒ 若我不再跑一次老师，`tr_*` 新实例上**根本没有老师的最终答案** ⇒ ③ 落成**空**。
    请裁：新实例要不要再跑一遍老师？
    · 若跑：请说清**风险**（会不会把老师在那 9 条失败上的错答案教进去 —— 尤其 `tc34`∈KEEP5，
      你上几轮自己判过「在 `tc34` 上蒸馏 = 教模型一份错的标签」）与**最小可接受的跑法**。
    · 若不跑：请说清 §6.1(c)③ 在这份语料里**落成什么**，以及这是否等于**降级**（若是，降级要写进哪里）。

H5. **bf16 冲突**（G9）：请裁「换与不换」各自的代价，以及「重跑那道 smoke 门」的**最小判据**
    （⚠ 我要能写成一条会红的检查，⛔ 不是「跑一遍看着没报错」）。


## 答（逐字，⛔ 未改一字）

先给总裁决，别绕：

- **H1：你的候选只能诚实叫“实例级 held-out”，不能叫“骨架级 held-out”。骨架级不相交，本仓拿不到机器可查证据。**
- **H2：你的替代 `fp` 作为实例级 full key 对一半；但不够，必须再加 `input_fp`。同 input 不同答案必须算泄漏。**
- **H3：配额写死为 `tool_call 208 / classify 160 / extract 96 / format 48`，并给会红的反自然比例检查。**
- **H4：新实例要再跑老师，否则 §6.1(c)③ 就是空，必须写降级；跑也只采 `_score_* == 1 && canonical(teacher)==canonical(good_of)`。**
- **H5：若硬件支持 bf16，换 bf16 并重跑 smoke 门；否则退 fp16 并把 Q5 的 bf16 标记为不可执行。不能“看着没报错”。**

---

## H1. 手写 N 条新实例的诚实落法

你的候选形状：

> 手写题面骨架 + 受控词表槽位值池 + 断言槽位不在 203

**够不够？**  
**作为实例级 held-out：够。**  
**作为模板/骨架级 held-out：不够，而且本仓现在拿不到证据。**

原因很直接：203 的 schema 是 `{id,type,input,criteria}`，**没有 `slots`**。所以“断言本实例槽位不在 203 任何一条里”目前不可执行，除非你先补一个 203 的 shadow slots 文件。否则这只是口供，不是检查。

诚实落法我建议写成：

```json
{
  "id": "tr_tc_0001",
  "type": "tool_call",
  "skeleton_id": "sk_tc_enum_v1",
  "slots": {"tool": "get_recent_news", "channel": "report"},
  "input": "...",
  "y_hard": "<good_of(task)>"
}
```

配套三个文件：

1. `skeleton_registry.json`：你手写的骨架 ID 与骨架字面量。
2. `slot_pool_v1.json`：每个类型的槽位值池。
3. `203_slots_shadow.jsonl`：给 203 每条人工/半自动补 slots。  
   没有这个，就不能机器断言“新槽位不在 203”。

可执行检查只有两类：

- `exact_skeleton_collision`：训练骨架字面量是否精确等于 203 骨架字面量。这个能查，但只能查精确碰撞。
- `slot_value_disjoint`：训练 slots 值集合与 `203_slots_shadow` 的值集合是否相交。这个能查，但前提是 shadow 存在且可信。

**骨架语义不相似的可执行判据：没有。**  
n-gram、Jaccard、embedding 距离都只是代理，不能证明语义不相交。你可以做人工双盲审计，但那是人工记录，不是机器可查的键。  
所以明确说：**本仓拿不到“骨架级不相交”的证据。**  
你的落盘里只能写：

```json
{"heldout_instance": true, "heldout_template": "unverified", "heldout_skeleton": "unverified"}
```

不能写 `skeleton_disjoint: true`。

---

## H2. 实例泄漏键 `fp` 的正确形状

原式：

```python
sha256(template_id + canonical(slots) + good_of(t))
```

**错。**  
因为 `template_id` 和 `slots` 在 203 里是 `0/203`、`0/203`，右边两个键不存在，按写法跑不了。

你的替代：

```python
sha256(canonical({"input": t["input"], "answer": good_of(t)}))
```

**作为 full key：可以，但不够。**

正确形状至少要两个键：

```python
input_fp(t) = sha256(canonical({"type": t["type"], "input": normalize(t["input"])}))
full_fp(t)  = sha256(canonical({
    "type": t["type"],
    "input": normalize(t["input"]),
    "answer": canon_answer(good_of(t))
}))
```

要求：

```python
I_train ∩ I_eval = ∅
F_train ∩ F_eval = ∅
```

其中 `I_*` 是 `input_fp` 集合，`F_*` 是 `full_fp` 集合。

**同 input 不同答案要不要算泄漏？要。**  
而且必须由 `input_fp` 拦截。模型见过同一个题面，评估题面就被污染了。只看 `full_fp` 会漏掉“同 input 不同 answer”。

它比原式更严还是更松？分层看：

- 对**实例级**：比原式更严，因为包含完整 input。
- 对**模板级**：比原式更松，因为它完全不编码 `template_id` / `slots`。两个同模板同槽不同措辞的样本，`full_fp` 会当成不同。
- 原式如果可执行，是模板泄漏键；你的替代不是。

还漏什么？

- `criteria` 若评估标准会影响判分，应放进 `full_fp` 或单独检查。
- `no_tool_contract` / `expect_values` 若影响判分，也要纳入 canonical。
- `canonical` 必须写死：JSON 排序键、NFC、strip、空白折叠、answer 按类型规范化。否则空格和键顺序会造成假不重复。

结论：你的替代可以作为 `full_fp`，但必须补 `input_fp`。并且不要把它冒充骨架/模板泄漏键。

---

## H3. 配比：机械可写死配额

取完整语料 `N = 512`。

| 类型 | 条数 | 比例 | 依据 |
|---|---:|---:|---|
| `tool_call` | 208 | 40.625% | G5 的 9 条失败里 5 条是 tool_call：`tc17/tc53/tc32/tc33/tc34`，且 `tc32-34` 是枚举映射错 |
| `classify` | 160 | 31.250% | G11 指定 classify 显著权重；P3 里三个标签表模板键需要覆盖 |
| `extract` | 96 | 18.750% | G5 里 3 条失败，但主要是“过度具体”的规范化问题，少量高质样本可覆盖 |
| `format` | 48 | 9.375% | G5 里 0 条失败，降权 |

合计 512。  
`tool_call + classify = 368 / 512 = 71.875%`。  
203 自然比例投影到 512 约为：`tool_call 134 / extract 126 / classify 126 / format 126`。  
这份配额不是照抄自然比例。

“显著权重”的操作定义写死为：

```python
assert quota == {"tool_call": 208, "classify": 160, "extract": 96, "format": 48}
assert quota["tool_call"] / 512 >= 0.375
assert quota["classify"] / 512 >= 0.25
assert (quota["tool_call"] + quota["classify"]) / 512 >= 0.70
assert quota["format"] / 512 <= 0.12
assert quota["extract"] / 512 <= 0.20
assert max_abs(train_pct - natural_203_pct) >= 0.14
```

如果谁照抄 203 自然比例，这组检查会红：  
`tool_call < 0.375`、`classify < 0.25`、`tool_call+classify < 0.70`、`format > 0.12`、`max_abs` 也不达标。

探针仍可 `32 条 = 8 条/类`，因为探针是要测四类覆盖，不参与训练配额。

---

## H4. 老师答案接入形状

**结论：新实例要再跑一遍老师。**  
不跑，G10 的 ③ 在新实例上就是空。训练目标仍可来自 `good_of`，但双源降成单源，必须写降级。

最小可接受跑法：

1. 先冻结新实例的 `good_of(task)`，生成 `y_hard`。
2. 对新实例跑 deepseek-flash，保存原始输出，但**原始输出不进入训练**。
3. 计算：
   ```python
   score = _score_*(task, teacher_final)
   eq = canonical(teacher_final) == canonical(good_of(task))
   ```
4. 只有同时满足：
   ```python
   teacher_final 非空 and score == 1 and eq == True
   ```
   才写 `teacher_answer = teacher_final`；否则写 `teacher_answer: null`。
5. 训练目标仍用 `y_hard = good_of(task)`。老师答案只作为通过验证/风格参考，不能拿原始输出当目标。
6. 已知失败形状，尤其 `tc34` 所属的 KEEP5 形状，若老师输出与 `good_of` 不等价，直接丢弃。你上几轮自己判过“在 `tc34` 上蒸馏 = 教模型一份错的标签”，这个判断对新生成的 tc34-like 实例同样成立。
7. 设红检查：若任何一行 `teacher_final != good_of` 却进入训练目标，生成器直接 fail。若某类型老师采纳率低于阈值，例如 `tool_call < 0.70` 或 `classify < 0.70`，则该类型老师答案整体不接入，全部写 `null`。

风险：老师在新实例上犯错，但评分器若过松，会教错。缓解是双条件：`_score_* == 1` **且** canonical 等价。只过 `_score_*` 不够。

若你不跑：

- ③ 在新实例上落成 `teacher_answer: null` / `teacher_pass: false`。
- 训练语料只有 `good_of` 单源。
- **等于降级。**
- 降级写进冻结 manifest，例如：
  ```json
  {
    "teacher_answer_source": "absent",
    "degradations": [
      "teacher_final_answer_not_available_for_new_instances",
      "corpus_is_single_source_good_of_only"
    ]
  }
  ```
  并让 `check_corpus_manifest.py` 在要求双源的模式下变红。不要只在聊天里说。

---

## H5. bf16 冲突

G9 说 `mc4_qlora_smoke.py:106` 硬编码：

```python
bnb_4bit_compute_dtype=torch.float16
```

而 Q5 指定 compute bf16。冲突必须裁。

**裁决：若 `torch.cuda.is_bf16_supported()` 为真，换 bf16，并重跑 smoke 门。若硬件不支持，保持 fp16，并把 Q5 的 bf16 指定标记为不可执行。**

换 bf16 的代价：

- 要改 smoke 脚本和训练配置。
- 旧 fp16 门结果不能直接当同一门通过。
- 需要重新冻结 bf16 基线。

不换的代价：

- Q5 的 bf16 与 G9 的 fp16 冲突。
- 若训练实际用 bf16，smoke 门覆盖的是另一条路径。
- 若训练实际用 fp16，则 Q5 作废，必须写 manifest。

重跑 smoke 门的最小判据，写成会红的检查：

```python
# scripts/check_mc4_smoke_bf16.py
assert torch.cuda.is_bf16_supported(), "hardware 不支持 bf16，不能强上"
assert source_contains("bnb_4bit_compute_dtype=torch.bfloat16"), "源码仍不是 bf16"
assert runtime_selected_compute_dtype == torch.bfloat16, "运行时 dtype 不是 bf16"
assert all(math.isfinite(loss) for loss in first_10_losses), "出现 NaN/Inf"
assert abs(step0_loss_bf16 - step0_loss_fp16) / max(1.0, abs(step0_loss_fp16)) <= 0.05, "与 fp16 基线偏离过大"
assert adapter_file_exists_after_one_step, "一步后 adapter 未落盘"
assert peft_model_loads(adapter_path), "adapter 不可加载"
assert probe32_acc_bf16 >= probe32_acc_fp16 - 1, "32 条探针掉超过 1 条"
```

任何一条 false，门红，训练入口拒绝启动。  
这才叫“重跑门”，不是跑一遍看着没报错。

---

一句收束：**H1 不能声称骨架不相交；H2 必须补 input_fp；H3 按 208/160/96/48 写死；H4 要么跑老师并严格双条件采纳，要么写降级；H5 换 bf16 就重跑门，不换就承认 Q5 作废。**
