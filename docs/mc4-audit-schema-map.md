# MC-4 ↔ audit_extension ↔ PGRS 映射矩阵（v3，2026-12-16）

> 目的：新旧输出契约并行 + 适配器 + 双评分回归，避免「换 prompt/schema 后与旧冻结盲测/v9/base/PGRS 混淆」。

## 1. 版本矩阵字段（任何输出/manifest 必带）
`prompt_version`（v2-13dim-legacy / v3-audit-prompt）/ `schema_version`（v2-13dim-1 / v3-13dim-audit-1）/ `eval_suite_id`（v2_blind_ob / blind_ob_v2_135）/ `scorer_version`（PGRS-v1-frozen）/ `model_id`（base/v9/pilot/v3 等）/ `decoding_hash`（do_sample/temp/max_new/seed）/ `split` / `pit_version`（legacy_qfq / raw_v1）。

## 2. 字段映射
| 旧 canonical v2-13dim-1（冻结，保留） | 新 audit_extension v1（附加/并行） | 说明/兼容规则 |
|---|---|---|
| `date`, `holding_period`/`horizon`, `universe`, `risk_pref` | 同名字段（section S1 也可引用） | 保留旧字段 |
| `weights`（13 维，和=100） | S6 section 的 `prior_weight→weight`/delta/trigger/敏感性 | 适配器从 S6 或 canonical 互相校验；不一致 quarantine |
| `prior_weight` | S6 | 同上 |
| `dims.{d}.{weight,prior_weight,delta,delta_trigger,score,evidence,reasoning,counter_evidence,confidence,data_gap}` | S5 逐维评分行（dimension/score/scale/evidence_ids/formula/data_date/missing）+ S9 invalidation | `evidence` 新增可选字段 `evidence_id, available_at, unit`；旧解析器忽略新增字段 |
| `evidence[{指标,值,来源,data_date}]` | `evidence_ledger[{evidence_id,field,value,unit,data_date,available_at,source,quote}]` + `sections[].facts[].evidence_ids` | 旧字段可从 ledger 填充：指标=field，值=value(+unit)，来源=source，data_date=data_date；新增 `evidence_id` 供审计 |
| `data_quality{as_of_date,info_cutoff_check,stale_fields,missing_values,no_qualified_pick}` | S1/S11 unknown_flags + metadata `available_at` | 保留旧字段；适配器合并 |
| `unknowns` | S1/S11 `unknown_flags`/`missing_evidence` | 保留旧字段 |
| `rating/target_price`（研究评级，非收益承诺） | S11 `assessment` 枚举 `{证据支持继续研究,证据不足需补证,证据矛盾,不符合规则,无合格标的}` | ⛔ 不把 rating 当收益预测；assessment 仅流程判断；映射表：买入/增持→证据支持继续研究；中性→证据不足需补证/继续研究；减持/卖出→证据矛盾/不符合规则（人工确认） |
| `cot` S1–S11 自由文本 | Call1 `computation_ledger` + Call2 `sections[S1..S11]` 严格 schema | 旧 `cot` 文本仅作 legacy；新 schema 才进 v3-CoT 训练 |

## 3. PGRS 5 项 ↔ 字段证据
| PGRS 项（0–4） | 规则/证据来源 |
|---|---|
| 证据落地 | facts 中 `[EID@date]` 有对应 `evidence_ledger` 项且值/单位/date 匹配；无证据 unknown；support 关系人审 |
| 时间有效 | `available_at<=as_of`，无 future dates；财报 pubDate+1d 保守；qfq 不混 |
| 计算/会计口径 | `computation_ledger`/S7 可由规则复算（百分比 0.1pp、分数 1e-6）；权重和/单位/舍入 |
| 备选/失效/不确定性 | S9 `invalidation_conditions`≥1 可检验 + `alternatives_or_counterexamples`≥1；uncertainty 非空 |
| 缺数据/越界拒答校准 | unknown_flags/missing_evidence、无包外 EID、拒答边界；审计置信度校准（非收益置信度） |

## 4. 适配器/双评分协议
- 新文件 `scripts/_mc4_audit_schema_adapter.py`（selftest round-trip）：
  - `extension_to_canonical(ext)`: 从 audit_extension 的 ledger/sections/S6-S7 生成兼容 v2-13dim-1 的 canonical JSON（13 维字段、weights、evidence 旧4字段+可选新字段）；缺失字段填 unknown；失败报错。
  - `canonical_to_extension(canon, ledger)`: 为旧 canonical 补 EID/available_at/unit（匹配 ledger），生成 S1-S11 最小 sections 容器（标注 `derived_from_canonical=true`，不冒充 Call2 推理）。
  - 校验：`validate_roundtrip` 确认核心数（dims 键/weights/evidence 数值/日期）不丢失。
- **双评分**：PGRS scorer 冻结版本；对同一模型输出若含 audit_extension 生成两个视图（canonical-only vs audit-aware）分别评分；用户/评审比较一致后，才允许替换旧契约；否则只并行。
- **并行臂**：A=v9/base（原 prompt/schema）；B=legacy prompt/schema；C=v3 audit prompt zero-shot；D=C+微调（Stage0/Stage1）。同题集、同解码、同 judge/PGRS，题级 paired CI。
- **旧冻结数据**：v2-13dim-1 prompt/盲测/探针不静默改；v3 新写 `_v3_*` manifest；legacy_qfq 标 `pit_version=legacy_qfq` 不进 v3 主表。


## 5. 2026-12-16 v1.7 增补：WorkBuddy 桌面 / conflicts / visible_trace / tool_call_log
- 新增可选字段：`tool_call_log[]`（skill/tool/args/as_of/result_data_date/used_or_discarded/reason）、`conflicts[]`（field/ledger_value/tool_value/status/reason）、`visible_trace`（UI 展开可见深度思考，单独文件/字段，不混入 S1–S11 target；需审计）；
- canonical/audit_extension 映射仍需适配器+双评分回归；`rating` 不是收益预测；`assessment` 五选一；
- 可见深度思考不是隐藏 reasoning_content：WorkBuddy 桌面 UI 展开可读取；仍按防作弊/脏数据硬闸审计后使用。
