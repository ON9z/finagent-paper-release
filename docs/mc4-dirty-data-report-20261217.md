# 脏数据处理报告（2026-12-17 00:04）

> 工具：`scripts/_mc4_dirty_data_clean.py --run`；只读 raw，输出 clean/audit；不改 raw。
>
> **全来源适用声明（2026-12-17 补）**：本报告里的 i问财 deep / WorkBuddy 桌面只是**来源适配器**的实测样例；执行框架里的流水线（主框架 §7/§20.3、`docs/mc4-deepseek-cot-distill-v2-20261216.md` §2）**不是只针对 i问财**——DeepSeek content CoT、i问财 deep、WorkBuddy 桌面、负例/拒答/回放池、PIT 校准/验证/盲测题集（只评测不入训）全部走同一 `raw→clean→audit→step_records→buckets→split` 与同一硬闸。全来源状态板见 `docs/mc4-data-pipeline-sources-20261217.md`（`scripts/_mc4_data_pipeline_status.py` 生成 `logs/tmp/_mc4/_data_pipeline_status.json`）。

## 结果
- **i问财 deep 多 horizon 40 条**（`_v3_horizon_iw_deep.jsonl`，旧账号20+新账号20）：
  - 规则审计后 **40/40 PASS**（无 empty_answer / 无编造 EID / S1–S11 齐 / 无实际绝对词 / 无未来证据日期）。
  - 初始误报 2 条已修正：`h2pit_60_1` 的 2023-04-27 是“available_at/pubDate 才进入可用时点/排除项”说明；`h2pit_5_2` 的“确定”是“确定日程”非绝对化收益断言。
  - 输出：`logs/tmp/_mc4/_v3_horizon_iw_deep_clean.jsonl`、`_v3_horizon_iw_deep_audit.jsonl`。
  - ⚠ 仍只做规则层；数值/公式复算、单位口径、人工抽检未做，不能称全部为训练合格。
- **WorkBuddy 桌面 smoke 1 条**（600519/2024-06-14）：
  - 结构与工具审计 PASS，但存在 **unresolved price conflict**（工具 close 1420.66 vs 台账 raw 1555.0，qfq 参数疑似未生效）；
  - 按脏数据规则：**QUARANTINE_D1**（不进 D1 训练/正样本；作为冲突/负例/复核案例保留）；对应维度保持 score=null/unknown；
  - final JSON 与 visible_trace（5 段可见深度思考）分存；`logs/tmp/_mc4/_wb_desktop_clean_audit.jsonl`。
- 旧 WorkBuddy 同会话 W1g/W2/W2b 仍为 `context_dirty=1`，保持隔离；legacy_qfq/未核 PIT 继续隔离；不混入 D1/正式盲测。
- 早期误报修正已写入脚本 selftest（已知坏样本仍必红：未来日期/编造 EID/缺段/绝对词）。

## 适配/优化结果（2026-12-17 00:06）
工具：`scripts/_mc4_adapt_iw_deep.py --run`（selftest PASS）。
- i问财 deep 40 条清洗后适配为 S1–S11 step_records：**459 条**（train 320 / dev 139；28/12 题；stock-group split，train/dev stock overlap=0）。
  - 输出：`logs/tmp/_mc4/v4_iw_deep_steps_train.jsonl`、`v4_iw_deep_steps_dev.jsonl`、`v4_iw_deep_step_records.jsonl`、`v4_iw_deep_questions.jsonl`、`v4_iw_deep_adapt_manifest.json`。
  - max total tokens **2976**（seq3072 safety96，0 超限、0 丢弃）；S5 40/40 标为 `prose`（不冒充维度原子）；无 target 截断；静态 suffix 不含未来步骤；prefix 原文滑窗不摘要。
  - **状态：候选语料（PASS_RULE_ONLY；numeric/calibre/human 抽检 pending）**，未当正式训练集。
- WorkBuddy 多次采集（smoke/批量/v2/v2b×3/v2c×1/v2d×1，共 10 条）：JSON + visible_trace 分存（v2c 66,830 字符；v2d 38,148/5段）；v2d 实采确认 data_fund_flow 被调用但记 discarded、不用于评分/不写阻塞冲突，6 tools；dirty clean 后 **10/10 条 CANDIDATE_FLAGGED（待人工/QC 复核，不自动入训）**；`v4_wb_desktop_cases.jsonl` 10 条；`_wb_desktop_clean_audit.jsonl` 10 条；裁决 `_wb_conflict_resolutions.jsonl` 20 条全部 resolved-like（含 5 条 `resolved_tool_excluded_official_unavailable`）。详见 `docs/mc4-wb-desktop-comparison-20261217.md`。
- 未核/待做：数值/公式/口径复算与人工抽检；未解决冲突样本的复核/替换；legacy/旧 W1g/W2/W2b dirty 仍隔离；没有把候选语料宣布为泛化证据。


## 2026-12-17 23:5x 追加待办
- i问财 deep 新增 18 条（raw 58）尚未跑 `_mc4_dirty_data_clean.py`/`_mc4_adapt_iw_deep.py`；旧 clean 仍 40，禁止把 58 当全部已清洗。
- WorkBuddy 10 条 `CANDIDATE_FLAGGED` 待人工 `人工处理任务\01_WorkBuddy复核结果.csv` 签字；未签字不训练。
- 工具值排除是下游裁决；官方定义仍未公布，保留 flags。
