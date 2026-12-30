# `p3_fewshot_v1` 的**最优冻结值**（2026-10-08）

> 触发：用户 2026-10-08「p3_fewshot_v1.json 补写的冻结值**最优**后再给我复制」。
> ⚠ 这不是「照抄上一轮顾问的补写」，而是把最优**算出来**。走 [[work-style-decision-update-process]] 五步：
> ① 我的思考（C1–C4 三个偏置方向）⇒ ② 顾问第十八轮（`docs/audit-20261008/deepseek-mc4-round18-fewshot-freeze-20261008.md`）
> ⇒ ③ **本机实测三项**（temp=0 确定性 / 截断 / **num_ctx 溢出方向**）⇒ ④ 二次思考（下 §3 逐条判顾问）
> ⇒ ⑤ 终值（§4）。
>
> ⚠ **外网检索这一路本轮【降级】**：`wigolo` 的 engine pool 报 `degraded=true`（bing 单引擎、其余全超时），
> 检索**返回空**。⇒ 我**换成本机实测**（对本问题比读文档更定），⛔ 不把「搜不到」写成「没有文献」。

---

## 1. 一句话

**顾问判「基线也必须 R=5」是对的（我原来的 `repeats=1` 是错的）；它担心的「`5/type` 会变成 20 shot」在本案不成立
（P3 只有两类）；而它和我都没量过的 `num_ctx`，我实测出 ollama 溢出时是【从头丢、且塌到一半】。**

---

## 2. 本机实测（三项，⛔ 均当场跑、当场读）

### 2.1 `temperature=0` 的确定性 —— 短前缀下**确定**

6 条短提示（<60 token，**无 few-shot 前缀**）× 5 次 × 两种写法（`seed=0` / 不传 seed）
⇒ **各 0/6 条翻**，逐字相同。⚠ **⛔ 不外推到长前缀**（真正的基线 prompt 是 10 shot + schema）。

### 2.2 截断 —— `done_reason` 才是判据

`num_predict=48` 下三条提示 `done_reason=stop`（`eval_count` 19 / 8 / 2）⇒ 未截断。
⚠ 我**先前把这条当推断喂给了顾问**（当时没测过 `done_reason`）⇒ 现已补测，结论成立。

### 2.3 ⭐⭐ `num_ctx` 溢出 —— **从头丢，且塌到 `num_ctx/2`**（顾问和我都没量过）

探针：`logs/tmp/_due1008/_probe_num_ctx_truncation.py`。手法 = 把暗号只放在 prompt **最前**，
用填充文本撑爆 context，看暗号是被**从头截**还是**从尾截**；另配「大 ctx 不溢出」的**对照**（准则 05 双向夹逼）。

| `num_ctx` | filler | `prompt_eval_count` | `num_ctx/2` | 溢出? | 暗号在? |
|---|---|---|---|---|---|
| 128 | 400 | 66 | 64 | 是 | **否** |
| 512 | 400 | 258 | 256 | 是 | **否** |
| 2048 | 400 | 1026 | 1024 | 是 | **否** |
| 4096 | 400 | 2050 | 2048 | 是 | **否** |
| 4096 | 800 | 2050 | 2048 | 是 | **否** |
| **4096** | **200** | **2268** | 2048 | **否**（2268 < 4096） | **是** |
| 8192 | 400 | 4468 | 4096 | 否 | 是 |
| 16384 | 400 | 4468 | 8192 | 否 | 是 |

⭐ **两条结论（都可机械判）**：
1. **阈值 = `num_ctx`**（不是 `num_ctx/2`）—— `4096/200` 给了 2268，**超过半值 2048 却没截**。
2. **一旦越界，不是渐进截断，是「塌到 ≈ `num_ctx/2`」**（1026≈1024 / 2050≈2048 / 258≈256 / 66≈64 全中）
   ⇒ **前一半被整段丢掉** ⇒ shot 前缀在最前 ⇒ **10 条 shot 一起没了** ⇒ 基线塌成 zero-shot
   ⇒ **基线系统性偏弱 ⇒ 门⑤ 偏松**。⭐ 这正是我担心的那个偏置方向，**实测坐实**。

⭐ **由此得到的判据形状**（比顾问的 `prompt_eval+eval >= num_ctx` 更早、更准）：
把**同一条 prompt**在**两个不同 `num_ctx`** 下各跑一次 ⇒ **`prompt_eval_count` 必须相等**
（它只由 prompt 内容定，与 `num_ctx` 无关）。不等 ⇒ 小的那个已溢出被截。**这条会变红**（本题里 4096 vs 8192 给 2050 vs 4468）。

### 2.4 模型身份（⛔ 是承重字段，不是形式）

本机 `qwen2.5-3b-instruct:latest` @ `26db174627abcd5ccab6bfff3ee2f812a3384c1d416d2af0740fe33f10a09e66`（Q4_K_M / 3.4B）。
⚠ **本机同时存在两个同族 tag**：`qwen25-3b-chatml:latest`（`eecf5d0dc3a3…`）与 `qwen25-3b-ctx8192:latest`（`72323e580c0f…`）
⇒ **只冻 tag 不冻 digest，跑错一个就是另一份权重**。ollama 版本实测 `0.34.2`。

---

## 3. 逐条判顾问（二次思考；⛔ 不和稀泥）

| 顾问判 | 我判 | 依据 |
|---|---|---|
| **C1 我对**：基线也必须 `R=5` 多数票 | ✅ **采纳** | 只给臂 R=5、基线 R=1 ⇒ 多数票单边降噪 ⇒ 基线偏弱 ⇒ 门偏松。**改补写值**（原 `repeats:1` 与 §3.6 直接冲突）。 |
| `max_new_tokens=512`（原 256 未验） | ✅ **采纳** | 256 未验截断；512 作安全下限，且配 `done_reason=='length'` 计数 = 0 的硬断言。⛔ 不写「平均长度 < 上限」（恒真）。 |
| `num_ctx=8192` | ✅ **采纳并加强** | 我实测出越界是**塌一半** ⇒ 判据改成「同 prompt 两 ctx 下 `prompt_eval_count` 必须相等」。 |
| **`5/type` 在四类下会变 20 shot ⇒ 错** | ⛔ **不成立（本案）** | 设计件 `:407-409` 逐字：类型**只造 `extract`/`classify`**、配比 **30+30** ⇒ **P3 是两类** ⇒ `5/type` **就是** `total=10`。它是拿 `:26` 的 **203 四类**串了位。⚠ 但采纳其**加固写法**：显式写 `shots_total:10` + 每类计数，让算术**看得见**。 |
| Q3「扫后冻 > 拍，只能扫专门 dev」 | ⚠ **原则对，本案建议【不扫】** | 见 §5。 |
| Q4 那张 ~40 行的不对称自由度表 | ✅ **采纳** | 我漏了 `num_ctx`/`num_batch`/`model_digest`/`stop`/`normalizer`/parse-error 策略/retry/concurrency/adapter/`keep_alive`/env 等。 |
| `model: "qwen2.5:3b-instruct"` | ⛔ **改** | 本机真 tag 是 `qwen2.5-3b-instruct:latest`，**不是**它写的那个 ⇒ 用**本机实测的 tag + digest**。 |
| `do_sample: false` | ⚠ **记一笔** | 那是 **HF** 的参数，ollama `/api/generate` 无此键（会被忽略）⇒ 语义靠 `temperature=0 + top_k=1` 落实。 |

---

## 4. 终值（可复跑；`<冻结前填>` = 必须在跑 P3 **之前**填入，不填即视为未冻结）

```json
{
  "protocol_id": "p3_fewshot_v1",
  "frozen_at": "2026-10-08",
  "role": "能力门⑤ 的冻结 few-shot 基线；对照量 net>=6，域 = P3",

  "model": {
    "tag": "qwen2.5-3b-instruct:latest",
    "digest": "26db174627abcd5ccab6bfff3ee2f812a3384c1d416d2af0740fe33f10a09e66",
    "quant": "Q4_K_M",
    "ollama_version": "0.34.2",
    "note": "本机另有 qwen25-3b-chatml / qwen25-3b-ctx8192 两个同族 tag ⇒ digest 冻结承重"
  },

  "shots": {
    "source": "frozen_shot_bank",
    "total": 10,
    "per_type": {"extract": 5, "classify": 5},
    "p3_is_2_class": true,
    "constraints": ["shot_ids ∩ P3 = ∅", "shot_ids ∩ train = ∅", "shot 模板 ∩ P3 模板 = ∅",
                    "暂用 203 时：冻结其 ID，且这些 ID 不得进训练"],
    "order": "冻结的显式顺序（有序 shot_ids）",
    "sampling": "不随机抽；若必须抽则冻结 seed"
  },

  "prompt": {
    "system_sha256": "<冻结前填>",
    "template_sha256": "<冻结前填>",
    "schema_sha256": "<冻结前填>",
    "same_prompt_required": true
  },

  "decode": {
    "temperature": 0, "top_p": 1, "top_k": 1, "min_p": 0,
    "repeat_penalty": 1.0, "presence_penalty": 0, "frequency_penalty": 0,
    "seed": 0,
    "repeats": 5,
    "aggregate": "per_item_majority_good_of",
    "majority_threshold": ">=3/5",
    "max_new_tokens": 512,
    "num_predict": 512,
    "num_ctx": 8192,
    "num_batch": 512,
    "concurrency": 1,
    "stop": []
  },

  "symmetry": {
    "base_arm_same_prompt": true,
    "base_arm_same_decode": true,
    "base_arm_same_scorer": true,
    "base_arm_same_repeats": true,
    "adapter_base": null
  },

  "gate": {"universe": "P3", "n_pairs_min": 60, "formula": "sum(arm_i - base_i)", "threshold": 6},

  "red_conditions": [
    "count(done_reason=='length') > 0 或 max(eval_count) >= max_new_tokens",
    "同一 prompt 在两个 num_ctx 下 prompt_eval_count 不相等（= 溢出被从头截，实测塌到 num_ctx/2）",
    "任一 manifest 字段 base/arm 不等（prompt / options / scorer / sample_ids / repeats）",
    "P3∩train、P3∩shot、shot∩train 任一非空",
    "任一臂 repeats != 5，或不是逐题多数票（best-of 不算）"
  ],

  "known_补写": [
    "shots_total=10 / 5+5 —— 原文没写 shot 数（设计件 :416 逐字「任何具体值都是补写」）",
    "max_new_tokens=512 —— 原补写 256，未验截断；512 为安全下限",
    "num_ctx=8192 —— 原文没写",
    "repeats=5 —— 原补写 repeats=1，与 §3.6 的 R=5 冲突 ⇒ ⭐ 本条【改了补写值】"
  ]
}
```

---

## 5. `shots` 要不要「扫后冻」—— 我的判：**本案不扫**

顾问的原则（扫后冻 > 拍）对，但它自己的**选择规则**是「在 dev 上**最大化基线的绝对分**」= 把门**变难** = 保守方向。
本案我判**不扫**，四条理由：

1. **P3 只有两类** ⇒ `5/type` 与「总 10」是**同一个数**，顾问担心的错法不成立。
2. **扫需要一个「与 P3 ∪ train ∪ shot bank 三方都不相交」的 dev 集**；而设计件 `:413` 又要求
   **P3 模板与 shot 模板都不相交** ⇒ 再要一个不相交 dev 集 ⇒ **成本 ≈ 再造一个 P3（60 条人工金标）**。
3. **边际收益 < 成本**：`5/type` 已是保守规则的一个合理点；扫出来最多挪 1–2 条 shot。
4. ⚠ **扫有隐性代价**：一旦在某个集上选了数，那个集就**进过选择通路**，**不能再干净地用于别的判据**。

⇒ ⭐ **冻 `5/type`（=10），并把「未扫」如实写成【已知的补写】**（已进 JSON 的 `known_补写`）。
⚠ 若要翻成「扫后冻」，那是**改冻结协议**（须在跑 P3 **之前**另开预注册修订），⛔ 不是执行既有冻结。

---

## 6. 本笔【未做】

⛔ 未建 `p3_fewshot_v1.json` 文件 · ⛔ 未建 dev 集 · ⛔ 未建 shot bank · ⛔ 未训练 · ⛔ 未建语料 ·
⛔ 未写库 · ⛔ 未改任何机制 · ⛔ 未提交。
