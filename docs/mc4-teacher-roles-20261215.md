# 教师角色与两轨边界（2026-12-15，计划 v65b §19）

## 1. 教师角色表（限定用途/数据流；禁止同对象两角色混用）
| 教师 | 阶段一角色 | 可进 SFT？ | 不可做 | 风险披露 |
|---|---|---|---|---|
| **DeepSeek-flash（open-book + PIT 包）** | 阶段一**唯一 CoT/流程/证据接地老师**（docx §8） | ✅ 仅作过程/格式/证据接地监督（evidence data_date≤date；audit 已过） | ⛔ 不作为结果/alpha 标签；⛔ 不称「PIT 干净标签」 | R16 参数记忆不可控（cutoff 未公开）→ 教师 LAP/闭卷探针；「非 PIT」= 参数记忆不可控，**非「不入训」** |
| i问财 fast | 禁入训 | ⛔ | 未来 data_date 系统性泄漏（27/48 记录；151 条证据） | 仅作对照/负样本来源 |
| i问财 deep | 结构老师候选（S1–S11 CoT） | ⚠ 需脱敏（late_date_mentions 3–10 处、abs_word 1–2） | ⛔ 未清洗不入训 | CoT 文本日期需逐条改/相对化 |
| WorkBuddy 股票专家 + 腾讯自选股/同花顺/NeoData skills | 阶段二多教师候选（先 W0–W2 审计；见 `docs/mc4-workbuddy-teacher-20261215.md`） | 待审计：过 W2 PIT 才可 D1；否则仅 D2/D3 显式规则 | ⛔ 平台编排/重试/无溯源推荐池 | R9 半回溯、R6 平台漂移、R7 skill 稀释 |
| 价量 fixture（`_mc4_phase1_fixture.py`） | 轴一/alpha 评估轨（非教师） | — | — | 非 LLM |

## 2. 阶段一 DeepSeek 训练记录（6→5 条，cutoff 过滤后）
`date <= 2024-06-30` 过滤（排除 2025-03-17 h=60）后：
| id | horizon | date | 用途 |
|---|---|---|---|
| ds_v2_pro_json_1 | 1 | 2023-03-15 | 过程/格式/证据接地 |
| ds_v2_pro_json_5 | 5 | 2023-08-15 | 同上 |
| ds_v2_pro_json_10 | 10 | 2023-11-15 | 同上 |
| ds_v2_pro_json_20 | 20 | 2024-01-15 | 同上 |
| ds_v2_pro_json_30 | 30 | 2024-04-15 | 同上 |
- 全部来自 open-book PIT 包 + audit（json_ok/weights/日期）；**不用于结果标签**。
- 被排除：ds_v2_pro_json_60（2025-03-17 > 2024-06-30）→ holdout/test；ds_v2_120/240 本就在 dev/test split；blind_* 盲测 4 条不入训。
- 语料：`v2_d1_raw` 70 样本（65 维块 + 5 weights 对），seq 3072，max token ≤3072（实测无超限）。
- **pilot 声明**：`_adapter_v2d1_pilot` 仅「流程/仪器试点」（84→70 样本训练），**非正式训练结果、不参与停训规则、不作能力结论**。

## 3. 两轨交叉表（训练轨 vs 评估/门控轨；同一时间切分/hash；blind 不反馈训练）
| 项 | 训练轨 | 评估/门控轨 |
|---|---|---|
| 数据时间 | date ≤ 2024-06-30（Qwen cutoff≈2024-06-30，**未核官方**，待核） | blind 2024-07-15/2024-10-15/2025-05-15/2025-09-15（全 post-cutoff）；dev 2025-07-15；test 2025-11-14 |
| 角色 | D1 语料（step 块 + weights 对；禁压缩） | 13 维行为门 blind / 探针 / 轴一 fixture / cutoff 双边 / LAP |
| 是否反馈训练 | — | ⛔ 不反馈 |
| hash | `_v2_d1_manifest.json`（raw_sha256、rule_version d1_build_v2.1） | `_v2_blind_manifest_ob.json`、`_v2_blind_probes_manifest.json`、split manifest |
| 备注 | 行为门只作验收，不参与训练 | 同时间切分对齐，报告交叉表 |

## 4. v1.5（2026-12-16）订正
- **WorkBuddy 降级为 D2/D3 规则/工具能力来源，不进 D1**：用户裁定保持单窗口（`2132847140041711616`）⇒ W2/W2b 18 题全部 `context_dirty=1`（同会话历史含前题答案/工具结果）；W2 字段级 PIT 通过 ≠ 上下文干净。仅抽取工具白名单/date 过滤 SOP/拒答条件/能力矩阵；⛔ 不产 D1/盲测训练数据。
- **D1-CoT 老师 = DeepSeek CoT（待审后入 step_records）**：12 条 CoT（9 条 cot_analysis CLEAN，含 S1–S11）此前从未进 D1；经 `_mc4_cot_pipeline` 审核切 step 后，只对 target_step 计 loss。DeepSeek 仍非 PIT 干净标签（R16 参数记忆）。
- **当前 D1 70 样本更正**：全部是 5 条 DeepSeek memo 的 13 维字段块/weights 对（D1-schema），独立 memo n=5，不是 CoT 语料；pilot `v2d1_pilot_train4` 只作 smoke。
