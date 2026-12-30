# DeepSeek 咨询（A129 第二次 · 带实测反例）

- 时间：2026-10-06 01:05:16
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，6528 字符

---

先给结论：你的判断 1、2、3 基本成立，但措辞要收紧。

1. 不是“云端没有 schema 可迁”，而是“本仓唯一可连的云 provider=deepseek，不支持 `json_schema`”。第 1 步按字面执行会停机，成立。  
2. `chat_structured` 仍值得做，但核心不是 schema，而是：**信封 + 本地校验 + 失败拒绝 + 可观测降级**。  
3. 本任务不下沉本地，成立。但结论写成“没有证据支持下沉，且有稳定反例”，不要写成“本地更差”作为普适结论。

---

## Q1. 能力探测 vs 硬编码表

**建议：混合，不要二选一。**

形状：

```text
CapabilityKey = (provider, model, base_url, api_version, requested_format)
CapabilityState = SUPPORTED | UNSUPPORTED | UNKNOWN
```

- **静态表**：只当 seed，不当真理。按 `provider+model` 写，不按 provider 名写。  
  当前可写：`deepseek-flash` / `deepseek-v4-pro` 对 `response_format=json_schema` 为 `UNSUPPORTED`。
- **运行时观测**：覆盖 seed。  
  - HTTP 2xx 且返回可用 => `SUPPORTED`
  - HTTP 400 且 body 明确含 `response_format` + `unavailable/unsupported/not support` => `UNSUPPORTED`
  - 401/403/404/429/5xx/timeout/网络不可达 => `UNKNOWN` 或 `TRANSIENT_ERROR`，**不得写成 UNSUPPORTED**
- **缓存**：  
  - `SUPPORTED`: TTL 7d  
  - `UNSUPPORTED`: TTL 1h~24h，短，防腐烂  
  - `UNKNOWN`: TTL 5min，可重试  
- **热路径策略**：  
  - `SUPPORTED` => 发 `json_schema`  
  - `UNSUPPORTED` => 直接 `json_object` + 本地 schema 校验  
  - `UNKNOWN` => 写库路径保守走 `json_object` + 本地校验，探测放旁路，别拿生产写库请求当探测包

### 两种纯方案的失败模式

**硬编码表**
- 腐烂：provider 后来支持了；模型别名变了；base_url/区域/API 版本变了；企业代理差异。
- 失败结果：要么永远降级，要么误判 supported 后 400，若调用方没有 fallback 就停机。

**纯首跑探测**
- 把网络抖动、429、5xx、401、超时读成“不支持”。
- 负缓存把一次抖动放大成长期降级。
- 把“schema 本身写错导致 400”读成“provider 不支持 schema”。
- 失败结果：不该降级时降级，或该降级时误判支持。

### `degraded=True` 逐字定义

```text
degraded = True 当且仅当：本次调用返回了 content（非 None）且 ok=True，
但未获得调用方请求的完整结构化保证。至少满足以下之一：
(1) requested_mode == "json_schema" 且 actual_mode != "json_schema"；
(2) requested_mode == "json_schema" 且 capability != "supported" 导致主动降级；
(3) 首次校验失败，retry 后最终成功（attempts > 1）；
(4) schema_valid == False 且调用方按策略接受该结果（仅允许非写库路径）。
否则 degraded = False。
对于写生产库调用点，degraded 仅用于观测与告警，不构成写库许可；
写库许可 = ok=True 且 schema_valid=True 且 normalize_for_write 后必填字段齐全。
```

---

## Q2. 写生产库校验失败：选 (a)，但校验器要“必需严格、额外宽容”

对 `announcement_parser` 写生产库：**选 (a) 拒绝写**。  
理由：你已经证明云语义 100%，本地语义有稳定偏置；如果这里再允许 `degraded` 写库，你只是把“静默写坏”从 `.get()` 换成“打标写坏”。打标救不了坏数据。

但校验器不能太紧，否则“多云出来的键”会误拒真正常应答。建议档位：

| 维度 | 建议 |
|---|---|
| 必需键 | 严格，缺一即失败 |
| 类型 | 严格，但允许 `importance: 3.0` 这类无损整数化 |
| 枚举 | 严格，`sentiment` 必须在枚举内，先 strip |
| 范围 | 严格，`importance` 必须是 1..5 整数 |
| 空串 | 拒绝，`summary=""` 视为失败 |
| null | 必需字段为 null，拒绝 |
| 键序 | 忽略 |
| 额外键 | **忽略，不判失败**，只记 warning |
| `additionalProperties: False` | **本地写库 gate 不要用** |

更准确说：分两个 schema。

```text
provider_wire_schema：发给支持 json_schema 的 provider 时，可以严格，甚至 additionalProperties: False
validator_gate_schema：本地校验用，required/type/enum/range 严格，additionalProperties 不设 False
```

如果用 Pydantic，写库路径用：

```python
model_config = ConfigDict(extra="ignore")
```

不要用 `extra="forbid"`。

### 可复跑判据

建一个固定 fixture：

```text
tests/fixtures/validator_contract/
  accept/
    valid_min.json
    valid_extra_keys.json
    valid_key_order.json
    valid_importance_float_integral.json
    valid_whitespace.json
  reject/
    missing_importance.json
    sentiment_not_enum.json
    importance_out_of_range.json
    importance_non_integral.json
    importance_string.json
    summary_empty.json
    summary_null.json
    not_json_object.json
```

执行：

```bash
pytest tests/test_structured_validator.py -q
```

验收线：

```text
false_reject_count == 0   # 对 accept/ 全部通过
false_accept_count == 0   # 对 reject/ 全部拒绝
```

写库调用点规则：

```text
ok=True 且 schema_valid=True 且 normalize_for_write 通过 => 写
schema_valid=False => 不写，记 structured_deadletter，raw + errors + trace_id 落盘
retry：仅对 parse_error / missing_required / enum / range / type 重试一次
网络错、timeout、429、5xx：走传输重试，不计入 schema retry
额外键 warning：不重试、不拒绝、不写额外字段，只取白名单字段
```

---

## Q3. 本地系统性语义偏置：容量 + rubric 混合，但最小实验可判

你的证据只能支持：在“减持计划/监管函”这两个案上，本地稳定把应关注变化压到 1。不能推“本地=75%”。这点我同意。

判断：**不是纯容量不够，也不是纯 prompt 可修**。  
- 业绩预亏/重大重组它能给 5，说明极端语义它能识别。  
- 减持/监管函稳定给 1，说明中间档“需关注但非重大”的 rubric 锚点缺失，3B 的严重度先验又偏粗。  
- 中间档是 3B 最容易塌缩的地方。

**值不值得修？**  
如果本地不下沉生产写库，只为 A129 机制落地：**不值得把修 prompt 作为完成条件**。  
如果未来打算把本地用于 shadow、预标注、草稿、非写库路径：值得做一个 bounded 最小实验。没这个计划就 park。

### 最小实验，不 fine-tune

- 不要只用原 8 case，防止 prompt 过拟合。
- 造 dev/holdout：减持、监管函各 5 条改写，另加 10 条控制案，共 20 条 × 3 rep。
- Prompt 变体：
  - V0：原 `_SYSTEM/_PROMPT`
  - V1：加中间档锚点：`3=需关注但非重大，如减持计划、监管函、问询函、一般诉讼；1=无实质影响；5=重大重组/业绩预亏`
  - V2：先输出 `impact_type` 再输出 `importance`，让模型先分类后打分
  - V3：两步调用：先判 `is_material_change`，再给 1..5
- 指标：
  - 减持/监管函 holdout：mean importance、`importance>=3` 比例
  - 控制案：相对 V0 的漂移
  - 跨 rep 方差

判定线：

```text
若 V1 或 V3 在 holdout 上 mean importance >= 2.7，且 >=80% 样本 >=3，
且控制案 mean 漂移 <=0.5 => prompt/rubric 可修。
若仍 <=1.5，或只对原 case 有效、改写无效 => 容量/先验问题，别在生产写库上修。
```

---

## Q4. Shadow double-run 该比什么

现在云端拿不到 schema，本地结构 24/24，所以 **struct 率没有信息量**。  
Shadow 要比：**同一 case，云 primary vs 本地 shadow 的字段级语义分歧**。

### 产出字段

```text
ShadowRecord:
  trace_id
  case_id
  doc_id
  event_type
  prompt_hash
  schema_version
  ts

  primary:
    provider, model, requested_mode, actual_mode
    schema_valid, degraded, attempts
    importance, sentiment, summary

  shadow:
    provider, model, requested_mode, actual_mode
    schema_valid, degraded, attempts
    importance, sentiment, summary

  diff:
    importance_delta = shadow.importance - primary.importance
    importance_abs = abs(importance_delta)
    sentiment_same = shadow.sentiment == primary.sentiment
    sentiment_polarity_flip = 正负翻转
    summary_similarity optional

  flags:
    high_importance_gap = importance_abs >= 2
    polarity_flip = sentiment_polarity_flip
    shadow_lower = importance_delta < 0
    shadow_higher = importance_delta > 0
```

聚合：

```text
ShadowAgg:
  event_type
  n
  mean_importance_delta
  median_importance_delta
  sign_consistency = max(count(delta>0), count(delta<0)) / n
  pct_abs_gap_ge2
  sentiment_flip_rate
  primary_schema_invalid_rate
  shadow_schema_invalid_rate
```

### 判定规则

```text
1. primary.schema_valid=False 或 primary.ok=False：
   告警写库主路径，不做语义比较。

2. shadow.schema_valid=False：
   该条排除出语义比较。

3. 单次高分歧：
   importance_abs >= 2 或 sentiment_polarity_flip=True
   => 进人工复核队列。

4. 系统性偏置：
   event_type 样本 n >= 20，
   sign_consistency >= 0.8，
   abs(mean_importance_delta) >= 1.0
   => 打 flag：local_bias(event_type)。

5. 总体不可用信号：
   pct_abs_gap_ge2 > 10% 或 sentiment_flip_rate > 5%
   => 本地不进入任何非写库可信路径。

6. 不看 aggregate struct rate 当成功指标。
```

Shadow 的目的不是切流，是产出**分歧清单**和**类别偏置表**，用来判断本地能不能用于非写库，或是否要修 prompt。

---

## Q5. A129 的“完成”

A129 完成 = `chat_structured` 的信封/能力探测/降级/本地校验/重试机制落地，并有一条可复跑证据证明：deepseek 对 `json_schema` 返回 400 时自动降级到 `json_object`、本地校验失败时写生产库路径拒绝写；同时把“当前不切本地写库”这个决定、实测依据和复审触发条件落盘。  
⛔ 不是“本地通过金色集”。
