# 老师 CoT/输出除杂与脏数据修复管线（2026-12-15）

> 用户 15:20 点名：「蒸馏老师后的思维链记得除杂、处理脏数据、错误信息，完善修复优化信息，等等！」
> 脚本：`scripts/_mc4_teacher_clean.py`（`--selftest` 9 项已知坏样本闭环 / `--run`）
> 输入 `logs/tmp/_mc4/_rich_teacher_out_v2.jsonl` → 输出 `_v2_teacher_clean.jsonl` + `_v2_teacher_qc_summary.json`
> D1 语料构建 `_mc4_v2_d1_corpus.py` 已改为**只读 cleaned 文件中 eligible_for_D1=True 的记录**（`--include-ineligible` 可覆盖）。

## 1. 原则（⛔ 不编造、⛔ 不自欺）
- **不生成/不改写老师的事实性内容**；只做：结构修复、经审计的删改、重算核对、显式 flag。
- **⛔ 不相信老师自报的 self_check**：实测重启后新 prompt 加了 `self_check:{weights_sum:100,dates_after_cutoff:0}`，但实际 weights 和仍 99/103/105/108/111/113/115、且有越界 data_date ⇒ 8 条 `self_report_false`。一切以实测重算为准（`self_check_recomputed`）。
- 每条记录三态：`CLEAN` / `REPAIRED`（有修复动作，保留 repairs 清单）/ `QUARANTINE`（不可用），并给 `eligible_for_D1`。

## 2. 检查与修复清单（每项对应实测脏数据）
| 脏数据/错误 | 处理 | 实测（23 条，15:21） |
|---|---|---|
| markdown fence / JSON 后尾随文字 | 剥 fence、raw_decode 取首个对象，记 `trailing_text_ignored` | 12 条 |
| 尾逗号 / 控制字符 / 截断 JSON | 最小修复 + 补右括号；仍失败 ⇒ QUARANTINE | 0 条触发 |
| evidence 别名（parameter/value/source） | 归一为 指标/值/来源 | 已归一 |
| 中文日期（2023年3月27日 / 2023-03中旬） | 归一 YYYY-MM-DD / YYYY-MM | 已归一 |
| **data_date 晚于题日（用未来信息）** | 删除该条证据（`dropped_leaked_evidence`），删空则写 unknown 占位 + data_gap | 17 条记录共 86 条证据（最多单条 18 条） |
| weights 和 ≠ 100（99–115）或小数 | 最大余数法整数化归一到 100，保留 `weights_repaired_from`（raw） | 14 条 |
| prior_weight 和 ≠ 100 | 同上 | 14 条 |
| self_check 自报与实测不符 | flag `self_report_false(claims,actual)`，重算写入 `self_check_recomputed` | 8 条 |
| dims 占位符键（"维度"）/ 非 dict / 缺维度 | → QUARANTINE | 2 条（retail_missing_1/5） |
| score 越界（1–5 外，如 6/7/8，源于 missing 题改成 0–10 口径） | flag `score_bad`，该条不 eligible | 18 条 |
| 字段缺失（data_gap 等）、counter_evidence 空、delta≠0 无 trigger | 记 issues，不全的该条不 eligible | 25 处 / 1 处 / 7 处 |
| 重复/退化（如 54k "parameter" 循环） | 压缩比 <0.08 或 40-gram 最高频占比 >0.25 ⇒ QUARANTINE + `repetition` | 0 条（此前零售 pick 的退化件已被删） |
| UI 噪声（溯源/您满意吗） | 剥除 | 0 条 |
| 结论 vs 加权分矛盾（Σweight×score/100） | flag `conclusion_score_conflict` | 0 条 |
| CoT（deep 思考） | 检查 S1…S11 是否缺步、出现「必然」、文本中出现晚于题日的日期串 | 3 条 CoT：late_date_mentions 3/10/3，1 条含「必然」；无缺步 |

## 3. 输出与汇总（15:21 快照，batch2 未完，之后会重跑）
- 23 条：CLEAN 3 · REPAIRED 18 · QUARANTINE 2；**eligible_for_D1 = 16**。
- D1 语料（cleaned eligible → step-level：「题面 + 只输出某维度 JSON」/ weights 对）实测：16 条记录 → 186 样本（170 维 + 16 weights），token 1030–1791，seq 1792 下丢弃 38 条超长（下次可试 seq 2048 或保留丢弃）。
- 待做（18:00 后 API 可用时）：语义层复核（用 DeepSeek 做 judge：自相矛盾/伪精确数字/不可观测因子/前后文不一致），结果只作 flag 与过滤，不自动改写事实内容。
