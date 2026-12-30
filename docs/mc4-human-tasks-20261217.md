> **2026-12-17 13:27 更新**：本文件是技术版；已生成白话易操作版，请优先打开：`C:/Users/<USER>\finagent\人工处理任务\00_总览.md`（CSV 表格与说明都在该文件夹，路径均为 C:\ 完整路径）。

# MC-4 需要你人工做的事（2026-12-17 13:00 更新）

> 现在真正需要你/你指派的人做的只有下面 4 项 + 1 个后续拍板；资金流定义问题已按后期数据处理关闭（不再需要你查）。所有文件路径均可直接打开。

## 1. 【现在就能做】WorkBuddy 10 条候选人工/QC 复核签字

**对象**：`logs/tmp/_mc4/_wb_desktop_clean_audit.jsonl` 中 10 条 `CANDIDATE_FLAGGED`（全部待人工/QC，不自动入训）。
**模板（已生成 10 行）**：`logs/tmp/_mc4/_human_task_wb_review.csv`

**详细步骤**：
1. 打开 `docs/mc4-wb-desktop-comparison-20261217.md` 第 3–4 节，确认你对各类裁决（价格 raw_only、评级/估值 verified、财务/衍生窗口 caliber、资金流 tool_excluded_official_unavailable）的 flags 是否认可。
2. 打开 `logs/tmp/_mc4/_wb_conflict_resolutions.jsonl`（20 条全部 resolved-like）和 `logs/tmp/_mc4/_wb_conflict_evidence.json` 查看证据。
3. 逐条检查原文：
   - 最终 JSON：优先 `logs/tmp/_mc4/_wb_desktop_batch/<id>_output.txt`；smoke 的 output 在 `logs/tmp/_mc4/_wb_desktop_raw.jsonl` 中按 id 查；
   - 可见深度思考：`logs/tmp/_mc4/_wb_desktop_batch/<id>_visible_trace.txt`；smoke 用 `logs/tmp/_mc4/_wb_desktop_smoke_visible_trace.txt`；
   - 检查：是否用了矛盾工具值评分（尤其 v2d 的 data_fund_flow 必须 discarded）、是否把 unknown 硬编分、13维/weights/prior=100/S1–S11 是否明显乱写、冲突 reason 与原文是否一致。
4. 在 `logs/tmp/_mc4/_human_task_wb_review.csv` 每行填：
   - `decision`：`accept_as_candidate` / `reject` / `recollect`；
   - `reviewer`：真实姓名或代号；`date`：日期；`notes`：理由（reject/recollect 必填具体原因）。
   - `accept_as_candidate` 仍不等于直接进训练，只是候选通过 QC。
5. 把填好的 CSV 保存并告诉我；我按你的决定更新 `v4_wb_desktop_cases.jsonl` 与状态板。
**验收**：10 行均有 reviewer+date+decision。

## 2. 【现在就能安排】2 名独立标注员 + 1 名仲裁者（校准30 / 独立验证30）

**现在输出已就绪，可以开始标注**：
- 校准集（先做这个，用于 judge 校准）：
  - 盲化对（给标注员）：`logs/tmp/_mc4/_calib30_pit_template_filled.jsonl`（30 行，`output_left/output_right` 已填）
  - 私有左右映射（**不要给标注员**）：`logs/tmp/_mc4/_calib30_pit_slot_map.json`
  - preflight 状态：`logs/tmp/_mc4/_calib30_pit_output_preflight.json`（base JSON parse 9/30，schema pilot 18/30；hit_max_new 3/8；30 对均 both_nonempty_different）
- 独立验证集（校准之后做）：
  - 盲化对：`logs/tmp/_mc4/_val30_pit_outputs_template_filled.jsonl`（30 行）
  - 私有映射（**不要给标注员**）：`logs/tmp/_mc4/_val30_pit_outputs_slot_map.json`
  - preflight：`logs/tmp/_mc4/_val30_pit_outputs_preflight.json`
- 额外对照（暂不主标）：`logs/tmp/_mc4/_calib30_pit_outputs_cot_template_filled.jsonl`、`logs/tmp/_mc4/_val30_pit_outputs_cot_template_filled.jsonl`（CoT pilot 在完整 memo 契约下 JSON parse 很低：calib 4/30、val 3/30；先记失败类型，不混入主校准）。

**详细步骤**：
1. 你指定并告诉我：**标注员 A、标注员 B**（独立、互不讨论）、**仲裁者 C**；记录姓名/ID。
2. 把以下材料发给 A、B：
   - 指南：`docs/mc4-calibration-annotation-guide-20261216.md`（先读 §3 流程与 §4 PGRS 5 项 0–4 评分表）；
   - 盲化文件：`logs/tmp/_mc4/_calib30_pit_template_filled.jsonl`（复制成个人工作副本，如 `logs/tmp/_mc4/_human_calib30_A.jsonl` / `_B.jsonl`）；
   - **不要给** slot_map（模型身份映射）。
3. 每人对 30 题逐题填写：
   - `pgr_left`、`pgr_right`：5 项各 0–4 整数（证据落地/时间有效/计算会计口径/备选失效不确定性/缺数据越界拒答校准，键名按指南/模板即可）；
   - `label`：`A胜` / `B胜` / `平`（A=左，B=右）；
   - `rationale`：引用具体句子/数字/缺失点；
   - `annotator_id`、`round` 填真实值；不改 `output_left/output_right/prompt`。
4. A、B 完成后分别交回文件；仲裁者 C 只复核 `label` 不一致的题（或全部抽检），看双方理由与原文重新裁决，写入第三份文件（可复制模板成交回文件）。
5. 把 A/B 文件、仲裁文件路径告诉我；我运行：
   `python -X utf8 scripts/_mc4_judge_kappa.py --src <pairs.jsonl> --out <kappa.json> --mode human`
   计算 Krippendorff α（主，≥0.70）、Cohen κ、accuracy、混淆矩阵、95%CI。
6. α≥0.70 后，再在同一校准集跑 LLM judge 与仲裁标签比较；要求 κ≥0.60、macro-F1≥0.70、acc≥0.75；不达标不上线自动 judge。校准集不要混入主盲测/训练。

**验收**：每人 30 题完整、可追溯到人、有 rationale；α 实测；不一致题有仲裁记录。

## 3. 【现在就能做】i问财 deep 40 条人工抽检（数值/口径）

**对象**：`logs/tmp/_mc4/_v3_horizon_iw_deep_clean.jsonl`（40/40 仅规则审计 PASS；数值/口径/人工抽检 pending）。
**模板（已生成 40 行）**：`logs/tmp/_mc4/_human_task_iw_spotcheck.csv`
**Prompt/台账**：`logs/tmp/_mc4/_v3_horizon_pool_pit.jsonl` 与 `_v3_horizon_pool_pit_v2.jsonl`（按 id 对齐）。

**详细步骤**：
1. 打开 `logs/tmp/_mc4/_human_task_iw_spotcheck.csv`；建议按 horizon 分层抽 10–15 条（或全 40 条；每条约 2–3 分钟）。
2. 对每条按 id 打开对应 prompt 的 EID 台账，核对：
   - 引用 EID 的值/单位/data_date 是否与台账一致（无编造 EID、无未来日期）；
   - 算术/比较/排序是否正确；
   - 是否有绝对化表述、编造数字、结论超出证据。
3. 在 CSV 填 `verdict`（pass/fail）、`issue_type`（numeric/unit/date/logic/other）、`notes`（fail 写具体句/数）、`reviewer`、`date_checked`。
4. 保存并告诉我 CSV 路径；抽检完成前它们仍只是“规则候选”，不能当训练合格。

**验收**：至少分层 10–15 条有 reviewer/日期/决定；全过也需注明抽检比例。

## 4. 【需要你现在确认】i问财 deep 下一批：是否现在用今日额度/换号

- 今天日期 2026-12-17；`logs/tmp/_mc4/_iw_chat_quota_2026-12-17.json` 尚未生成（今日额度尚未使用/未建账本）。
- 候选池已备：`logs/tmp/_mc4/_v3_horizon_pool_pit_v2.jsonl`（60 条，6 horizon×10；与盲测/校准/验证零重叠）。
- 脚本：`scripts/_mc4_iw_deep_collect.py --run --n 18 --max-deep 18 --pool logs/tmp/_mc4/_v3_horizon_pool_pit_v2.jsonl`（只 deep；fast 禁入训；先 `--dry-run` 查配额/选题；账本先记账）。
- **你需要做的**：
  1. 确认当前浏览器/账号已登录好（或告诉我要换新账号；不要给我 cookie/密码）；
  2. 告诉我“可用今日额度 / 先换号 / 暂不跑”；
  3. 我根据你的确认先 dry-run，再采集并走同一 dirty clean/audit；历史选股输出不作标签。

## 5. 【后续拍板】LLM judge 与下一步训练

在人工标注完成后需要你确认：
1. 校准30/验证30 的标注员与仲裁者人选（同第 2 项）；
2. judge 实测达标后是否上线（模型/版本/预算）；
3. 3 条/10 条 WorkBuddy `CANDIDATE_FLAGGED` 经你签字后是否进入后续 SFT 候选；
4. 当前 `v3_blind135_pit_outputs_schema` 主盲测生成中（12:59 启动，base vs schema pilot）；完成后是否继续做下一臂/下一轮训练。
