# MC-4 数据流水线：全来源统一适用清单（2026-12-17）

> 口头回答订正：**框架里早就有数据处理章节**（主框架 §7/§8、§15.2、§20.3；`docs/mc4-deepseek-cot-distill-v2-20261216.md` §2），并且还有防作弊/脏数据补充（`docs/mc4-anti-cheat-dirty-data-v1-20261216.md`）。本轮新增的 `_mc4_dirty_data_clean.py`、`_mc4_adapt_iw_deep.py` **不是新发明一套，也不只服务 i问财**：它们是现有 `raw → clean → audit → step_records → buckets` 流水线的来源适配器补充；同一套硬闸/审计/切步/分组 split/去重/模板坍缩/负池双面规则适用于**所有相关来源**。

## 1. 统一流水线（所有来源共用）

`raw（原文+元数据+hash+N/A 标记） → clean（只做格式/键映射；不改数字/EID、不摘要、不压缩） → audit（规则硬闸/软 flag + 独立复算 + 已知坏样本必红；可选已校准 judge） → step_records（S1–S11 语义切步、target 只算当前步、prefix 原文、静态 suffix 无未来、seq 硬闸不截断、S5 structured/prose 标注） → buckets（题级/独立组/不把 step 当独立 n） → split（题级 + stock/date 分组；跨 split 近重从 train 删） → 进入训练候选池（未核项标 pending）`

**任何来源在进入训练前都必须全部满足：**
1. 来源登记（teacher/source/prompt_sha/date/as_of/hash/context_dirty/expert/tool log 说明）；
2. 通过对应 audit 硬闸（PIT/日期、EID 台账、数值/单位/公式复算、weights/prior=100、13 维/排序、S1–S11、反绝对化、冲突 unresolved 隔离、空答/编造/模板复制/跨题 context_dirty）；
3. 只在 `step_records` 审核通过后入桶；`self_check` 只自报、不信任；
4. 题级/stock-date 分组 split 零重叠；去重（sha1 + 5-gram Jaccard≥0.8；train 内近重删除，test 重复审计）；
5. 负例/拒答双面；回放/unknown/拒答/负例按 v2.1 正式配比（12% schema/Call1 + 78% CoT step + 10%，子配额 4/4/2）；
6. 数值/口径/人工抽检未完成 ⇒ 只能标候选，不得写成「已入训/已泛化/已覆盖」。

## 2. 当前来源 × 处理脚本 × 实测状态（2026-12-17 23:40 核对，可重算）

| 来源 | 原始/素材 | 适配/清洗 | 审计/硬闸 | 切步/产出 | 当前状态 |
|---|---|---|---|---|---|
| DeepSeek API content CoT（可审计 S1–S11，非 PIT 辅助） | `_ds_teacher_clean.jsonl` 94（cot 47/memo 47）、`_v2_teacher_clean.jsonl` 48（memo 40/cot 8） | `_mc4_teacher_clean.py`（content only，不改数字/EID，不摘要；保存 reasoning_hash/len 但不把隐藏 `reasoning_content` 入训） | `_mc4_cot_audit_v3.py`（规则硬/软+selftest）、`_mc4_pit_gate.py`；历史实测 92 条：QUARANTINE30/WARN39/PASS23，legacy_qfq 隔离 | `_mc4_step_records.py`（S5 dimension_blocks/prose 识别、静态 suffix、只 target 计 loss）、`_mc4_step_buckets.py`（题级/步级分开）；`_v3_step_records.jsonl` 旧快照 748（source：iw 650/ds 98；含旧 iw，全 train，只作历史）；v3 CoT train 20q/367 steps、dev 5q/92 steps | **历史/辅助**；仅 PASS 项可作补充；PIT 主表另走 PIT gate；不能称主训完成 |
| DeepSeek audit-extension（Call1/Call2 S1–S11） | `dsz_*` 采集（`_mc4_ds_audit_collect.py`） | raw 不存 reasoning 明文；记录 model/prompt_sha/pit_hash/finish_reason/truncated/parse_fail/retry/usage/cache_hit | `_mc4_audit_schema_adapter.py`、EID/数值/公式/权重/排序/Call1↔Call2 一致性 | `step_records_*`（`_mc4_step_records.py`） | 采集/审计状态按最新 manifest；未过闸不入 D1 |
| i问财 **deep** 多 horizon | `_v3_horizon_iw_deep.jsonl` **58**（旧40+12-17新18；fast 禁入训；历史选股输出不作标签） | `_mc4_dirty_data_clean.py`：`_v3_horizon_iw_deep_clean.jsonl` + `_audit.jsonl` | **58/58 PASS**（修语境误报：唯一确定的正面证据/日程；`确定上涨/确定收益` 仍红；EID/日期/绝对词/空答独立检查） | `_mc4_adapt_iw_deep.py`：`v4_iw_deep_step_records.jsonl` **665**（**train 470/41题、dev 195/17题；stock overlap=0；max tokens 2976；S5 prose**）；`v4_iw_deep_questions.jsonl` | **候选语料**；数值/口径/人工抽检 pending（`人工处理任务\03_i问财58条抽检表.csv`）；不称已入训/泛化 |
| WorkBuddy 桌面 final JSON + UI 可见深度思考 + tool log | `_wb_desktop_raw.jsonl` **10 条**（smoke + batch3 + v2 + v2b×3 + v2c + v2d；新任务、股票研究专家、非浏览器） | `_mc4_wb_desktop_audit.py`（独立审计/最小JSON修复/soft_flags）；`_mc4_wb_desktop_collect.py` 采集；`_mc4_wb_conflict_resolve.py` 20 条裁决全 resolved-like；visible trace 66,830/38,148 已点开 | 10/10 结构 PASS；`_mc4_dirty_data_clean.py` → **10/10 CANDIDATE_FLAGGED**（含 5 条 tool_excluded_official_unavailable；保留 definition_unresolved_but_tool_excluded 等 flags） | 尚无合格 step_records（待人工复核 `人工处理任务\01_WorkBuddy复核结果.csv`；v2d 6 tools/data_fund_flow discarded/0 unresolved） | **候选带 flag**；旧 W1g/W2/W2b context_dirty=1 隔离；tool 值排除不等于定义已核 |
| WorkBuddy 旧同会话 W1g/W2/W2b | `_wb_w2_items.jsonl` 10、`_wb_recent_items.jsonl` 9 | `context_dirty=1` 标记 | 不得进 D1/train/正式盲测 | — | **排除**；仅 D2/D3/red-team |
| 回放/负例/拒答池 | `_v2_teacher_negative.jsonl` 48、`_v2_cot_negative_v2.jsonl` 12、`_v3_refusal_pool.jsonl` 40 | 同流水线清洗/标注原因 | 污染负例不进拒答训练；负池/拒答双面评测；类型见 CoT v2 §3 12 类负例 | 按正式配比 4%/4%/2%（最小30/30/15）候选 | **候选**；未校准 judge 不单独生成负例 |
| PIT 台账 / 盲测 / 校准 / 独立验证 / 多 horizon 池 | `_v3_blind_prompts_ob_pit.jsonl` 135、`_calib30_pit_prompts.jsonl` 30、`_val30_pit_prompts.jsonl` 30、`_v3_horizon_pool_pit_v2.jsonl` 60 | 只评测/采集题集，不入训 | PIT gate、stock/date/pair/prompt_sha 零重叠；`_v3_freeze_pit_20261217.json` active | calib30/val30 输出已生成；blind135 schema 输出 270 条已生成（preflight 57→72 strict json；hit_max 5/28）；CoT blind 生成中；错误分桶 `docs/mc4-preflight-error-buckets-20261217.md` | **评测/题集**；人工双标/judge 未做；`_v4_freeze_2_0` active=false；不把题面/输出混入训练 |
| legacy_qfq / 旧非 PIT 草稿 | 旧冻结保留；`legacy_qfq` 标记 | 隔离 | 不入主表；不得覆盖旧冻结 | — | **历史隔离** |

## 3. 脚本分工（来源适配器 ≠ 新规则）

- 通用入口/规则：`_mc4_teacher_clean.py`（content-only clean）、`_mc4_cot_audit_v3.py`（DeepSeek/通用 CoT 规则审计）、`_mc4_step_records.py`（S1–S11 step 切分）、`_mc4_step_buckets.py`、`_mc4_pit_gate.py`、`_mc4_split_manifest_v2.py`、`_mc4_audit_schema_adapter.py`。
- 本轮新增来源适配器：
  - `_mc4_dirty_data_clean.py`：i问财 deep 40 + WorkBuddy desktop smoke 的脏数据隔离；**其规则（未来日期、绝对词、EID/数值、空答、工具/冲突、context_dirty）对所有来源同样适用**。
  - `_mc4_adapt_iw_deep.py`：i问财 deep 的 S1–S11 文本→step_records；**切步/prefix/suffix/seq/stock split 规则与通用 `_mc4_step_records.py` 一致；不是 i问财专用规则**。
- WorkBuddy：`_mc4_wb_desktop.py` / `_mc4_wb_desktop_collect.py`（采集）/ `_mc4_wb_desktop_audit.py`（独立审计）/ `_mc4_wb_desktop_prompt.py`（模板）。
- 状态盘点：`scripts/_mc4_data_pipeline_status.py` 读取所有相关文件并输出 `logs/tmp/_mc4/_data_pipeline_status.json`，防止只盯 i问财、漏掉其它源。

## 4. 仍需补的（不伪报）

- WorkBuddy 10 条：均 CANDIDATE_FLAGGED 待人工复核；flags 保留；未签字不训练。
- i问财 deep 58 条：clean/audit 58/58、adapt 665 step_records；数值/口径/人工抽检 pending（03_i问财58条抽检表.csv）。
- DeepSeek/v3 旧语料：以冻结 manifest/hash 为准；D17 grouped split 已零重叠（`_v3_d1_grouped_split.json`）；D16 trainer 修复 selftest PASS。
- 校准30/验证30/blind135：输出已生成，人工双标与 judge 校准未做；`_v4_freeze_2_0` active=false。
- 负例/拒答/回放池：候选，按 12/78/10→4/4/2 审计补足；未校准 judge 不生成负例。
- 人工：2 名标注员 + 1 仲裁、i问财 58 抽检、WorkBuddy 复核仍待用户安排。


## 2026-12-17 23:5x 最新状态（真值以 `_data_pipeline_status.json` 为准）
- i问财 deep raw 58（旧 40 + 12-17 新 18）；clean/audit 仍 40、v4 adapt 仍 40 条旧数据 → 新增 18 待 clean/audit/adapt；fast 禁入训。
- WorkBuddy raw/clean 10 条全 `CANDIDATE_FLAGGED`，待人工复核；20 条裁决全 resolved-like（5 条 tool-excluded official unavailable）。
- calib30/val30、blind135 schema 输出与 preflight 已生成；blind135 CoT 生成中（12-17 23:05 起）。

- 2026-12-17 23:39：i问财 deep 58 已 clean 58/58 PASS 并 adapt 为 665 step_records（train470/dev195，候选仅规则层）；WorkBuddy 10 candidate 待人工；D16 修复/D17 grouped split 已落盘（见 e2e/defect register）。
