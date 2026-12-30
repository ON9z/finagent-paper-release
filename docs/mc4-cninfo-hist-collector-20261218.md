# 路线 B：CNINFO 历史公告采集器（2026-12-18）

## 已做
- 新增 `scripts/_mc4_cninfo_ann_hist_collect.py`：
  - `--selftest`：PASS（标题 `<em>` 清理、毫秒→CST、去重键）。
  - `--smoke`：live 查询 `立案`/2024：`totalRecordNum=259`，返回历史公告（示例 `300125` 2024-12-31 16:36:11 立案告知书；`603716` 2024-12-31 立案调查进展）。
  - 关键词全市场历史查询：`column` 全市场共用（实测 sse/szse 同 total；记录在案），每页 30，`seDate` 按年，分页到 `hasMore=false`/total；限速默认 0.5s；追加 JSONL + progress 断点续跑 + `announcementId+keyword+year` 幂等去重；不写生产 DB。
- 已启动后台采集（2018–2026，默认 14 个严格风险关键词），日志：`logs/tmp/_mc4/_cninfo_ann_hist_collect.log`；输出：
  - `logs/tmp/_mc4/_cninfo_ann_hist_keyword_raw.jsonl`
  - `logs/tmp/_mc4/_cninfo_ann_hist_keyword_progress.json`
  - `logs/tmp/_mc4/_cninfo_ann_hist_keyword_summary.json`（结束时生成）
- 源口径记录：CNINFO `hisAnnouncement/query` 返回 `announcementTime` 毫秒；部分带真实时分（如 16:36:11），部分为 00:00（仅日期）；标签/特征侧保守 `available_at` 采用下一交易日，不使用模糊当日时间。

## 关键词（v1 默认）
立案、行政处罚、监管措施、警示函、风险警示、退市、业绩预告修正、业绩快报修正、更正公告、会计差错更正、保留意见、无法表示意见、否定意见、非标准审计意见。

## 后续（采完后）
1. 统计每类年度/公司去重事件数、日期覆盖、重复公告；人工抽检 30–50 条。
2. 结合 `finance_pit` 长历史构造 `(stock, as_of)` 面板与未来 H 天事件标签；严格正例需 ≥150、负例 ≥750、多年 train/calib/test 零重叠；否则按 stop_when 不训练。
3. 时间对齐硬闸：公告/财报 `available_at≤as_of`；不用当前快照回填历史；未决样本盲测防记忆。
4. 通过后跑规则+SQL、XGBoost/Logistic、DeepSeek+工具链、base Qwen 强基线；有 headroom 才考虑 7B QLoRA（证据抽取/冲突/拒答）。

## 未核/风险
- `column` 忽略是否长期稳定；采集 summary 会保留每条记录来源；若后续接口变更或 403/429 立即停并记录，不绕过。
- 关键词检索是标题匹配（`isHLtitle=true`），可能漏正文事件或含误报；正式标签待人工复核与二次通路核验。
- 采集尚在运行；最终条数与严格事件去重数以 summary/后续审计为准。
