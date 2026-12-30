# 2.16 风险事件标签审计（2026-12-18，S0）

## 数据与规则快照
- CNINFO 历史采集：51,706 行 / 46,745 唯一公告（2018-01-03..2026-12-18；14 关键词；126 个 keyword-year 查询全部完成）。
- 规则聚合（修正后，`_mc4_redflag_hist_label_build.py`）：`_redflag_hist_events.jsonl`；`_redflag_hist_label_summary.json`。
- 已修规则误报（来自抽样审阅）：
  - investigation 排除「结案」「公安机关」；
  - penalty 排除「最近五年…」「未被/不存在/没有…处罚/监管」；
  - audit_opinion 排除「无保留意见」「已消除」「审核报告」；
  - risk_warning 排除「撤销/申请撤销」；correction 不计入 major（仅 prior_any 计数）。
- 仍未解决的规则风险（必须人工抽检后处理）：
  1. 同一事件多条「进展/风险提示」公告导致重复计数（episode 合并待正式实现）；
  2. penalty 含「监管措施/警示函」等多种严重度，是否全部算 major 需预注册确认；
  3. audit_opinion 的「专项说明」不等于审计意见本身，需核对；
  4. investigation 包含实控人/董事长个人被立案（是否算公司重大风险，需定义）；
  5. `unmatched_titles` 9,807 条为关键词命中但规则未归类，抽样多为「最近五年未被/被处罚情况」「撤销风险警示」「无保留意见」等应排除项，但需确认无真正漏标。

## 人工抽检表（新建，不覆盖旧表）
路径：`C:/Users/<USER>\finagent\人工处理任务\05_风险事件标签抽检_20261218.csv`
- 50 行：42 条规则 strict 事件（6 类各 7 条，seed=20261218）+ 8 条 unmatched 关键词命中；
- 列：序号/样本类型/announcementId/代码/公告日期/规则类别/命中关键词/标题/链接/人工结论/问题类型/备注/复核人/复核日期；
- 需人工回答：正确 / 误报 / 重复 / 需修正；误报/重复/漏标/其他。
- 未完成前：当前标签只作 candidate，不作金标；不得据它宣称能力或训练结论。

## 负例核验（待执行）
- 计划：抽 100–200 个当前负例，在 as_of+180 天窗口用 CNINFO 单股历史复核是否有被漏掉的 major 事件；统计漏报率；未核负例标 candidate。
- 未完成前：负例精度未知，模型指标（PR-AUC/ROC）只能解释为「相对当前 candidate 标签」。

## 当前 grouped split（D32 修复后，候选标签口径）
来源：`_redflag_panel_grouped_manifest.json`（overlap_errors=[]）
- train: n=14,381, stocks=1,721, pos_first=645, pos_any=1,291
- calib: n=3,528, stocks=1,774, pos_first=204, pos_any=358
- test: n=7,020, stocks=1,772, pos_first=280 (3.99%), pos_any=564 (8.03%)
- 股价/日期零重叠；公司 hash 与日期块匹配。
- 预注册：`docs/mc4-redflag-prereg-grouped-20261218.md`（先于 LLM/训练 confirmatory；旧 74,547 行无 grouped 指标仅 exploratory）。

## 状态
- 规则/面板/分组/预注册已完成；人工抽检与负例核验仍 pending；DeepSeek grouped 小样基线运行中（仅 exploratory，不写 gate 结论）。

## 2026-12-18 23:29 顾问复核（DeepSeek research，50 条）
- 提问：`logs/tmp/_mc4/_advisor_redflag_audit50_20261218_q.md`
- 答复：`logs/tmp/_mc4/_advisor_redflag_audit50_20261218_a.md`
- 逐条结构化结果（新建，不覆盖人工原表）：`人工处理任务/05_风险事件标签抽检_20261218_顾问复核.csv`
- 50 条结论：**正确 23、重复 20、误报 4、需修正 3**（42 条 strict_rule 中：正确15/重复20/误报4/需修正3；8 条 unmatched 均判正确=维持排除）。
- 误报：30（非标准无保留审计意见）、36（权益分派预案更正后）、39（IPO上市公告书更正）、40（关联交易补充更正）。
- 重复：1,2,4–7,15–22,24–26,31,32,35（进展/继续实施/第N次提示/修订版/监事会转述）。
- 需修正：27（潜在重大违法强制退市→risk_warning/delisting_risk，非实际delisting）、34（泛“非标准审计意见”需正文确认三严重类）、42（泛年报更正需正文确认会计重述）。
- 顾问建议：先修规则（排除进展/N次提示/非标无保留/常规更正；区分潜在退市与实际退市；episode 首次事件合并；报告期去重）重建标签，再训练；当前标签含重复/误报会污染正例。
- 依据此建议：已停止基于旧标签的 CoT teacher 生成与 v2 评测任务（保留已生成 partial/log）；下一轮先修规则/重建 episode/first-event/重新 split+预注册再训练。
