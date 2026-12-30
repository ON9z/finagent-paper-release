# WorkBuddy 桌面批量采集结果（2026-12-17 00:34）

> 入口：已打开的桌面 `WorkBuddy-app.exe`（非浏览器）；每题应用内新建任务；专家=**股票研究专家**（经专家页→股票研究专家→召唤→提示确认；采集脚本用底部绿色专家图标像素复核）；模型=Hy4 flash。
> 工具：`scripts/_mc4_wb_desktop_collect.py`（selftest PASS）；prompt：`scripts/_mc4_wb_desktop_prompt.py`（含 PIT 台账/EID、tool_call_log、conflicts、score 允许 null）；审计：`scripts/_mc4_wb_desktop_audit.py`；脏数据隔离：`scripts/_mc4_dirty_data_clean.py`。
> 输出/可见深度思考分开保存：Ctrl+A/C 取最终输出；滚动顶部点「已完成 XmXs」展开可见深度思考后再次 Ctrl+A/C 保存 `visible_trace`（不是隐藏私有思维）。

## 1. 本次新采 3 题（加上此前 smoke 共 4 条 raw）

| id | 标的 / as_of | 台账 hash | 处理时长 | final output 字符 | visible trace 字符 / 继续执行段 | 结构审计 | JSON 最小修复 | 未解决冲突（QUARANTINE_D1 原因） |
|---|---|---|---:|---:|---:|---|---|---|
| `wbdesk_batch_000001_2024-06-14` | 平安银行 000001 / 2024-06-14 | 633053e1ec239b62 | 2m24s | 14,859 | 20,064 / 3 | PASS | true（args 裸引号） | `money_flow.main_net.2024-06-14`（台账 +2.0 原单位 vs 工具 −80,948,449.97 CNY，方向相反）；`analyst_rating_counts_90d`（工具无 data_date 且数量不一致） |
| `wbdesk_batch_300750_2024-03-29` | 宁德时代 300750 / 2024-03-29 | c761725acbdf594e | 2m32s | 17,932 | 19,094 / 5 | PASS | true（args 裸引号） | `market.close_raw`（台账 190.16 vs 工具 170.07，疑似复权口径）；`valuation.PE/PB`（台账口径未核 unknown，工具 PE/PB 不采用） |
| `wbdesk_batch_600036_2023-12-29` | 招商银行 600036 / 2023-12-29 | b149f75a247016a9 | 2m9s | 16,508 | 17,259 / 3 | PASS | true（args 裸引号） | `估值.PE/PB`（台账 unknown vs 工具 PE 4.84/PB 0.79）；`finance.indicator.roe`（单季 3.83% vs 工具累计/加权/TTM）；`net_profit_margin`（47.1% vs 44.17%）；`eps`（1.5122 vs 4.44/5.7486）；`inc_net_profit_year_on_year`（1.46% vs 1.6959/6.5169） |

加上此前 smoke `wbdesk_smoke_600519_2024-06-14`（贵州茅台 2024-06-14，output 19,077 字符；visible trace 146,076/5 段，1 个价格口径冲突），`_wb_desktop_raw.jsonl` 现共 **4 条**。

## 2. 审计/清洗结果（实测）

- `_mc4_wb_desktop_audit.py`：4/4 结构审计 **PASS**，issues=[]；13 维/weights/prior=100/delta/S1–S11/未来日期/编造 EID/绝对词/工具日期均过独立复算，`self_check` 只记录不采信。
  - 3 条新样本 JSON 都有**裸引号**（模型把 `tool_call_log.args`、评级计数对象原样放进 JSON 字符串）；审计脚本只做**最小 JSON 修复**（转义嵌套对象值中的裸引号，不改数字/EID/字段名），并在 audit 标 `json_repaired=true`；raw 保留不改。
- 独立审计对工具返回日期判定：`result_data_date` 有多个日期时取最大值比较；`used_or_discarded` 含 `丢弃/discard/未采用` 等视为未使用；晚于 as_of 且未丢弃才报错（已加 selftest 坏样本：未来日期工具结果 used 必红）。
- `_mc4_dirty_data_clean.py --run`（2026-12-17 00:50 更新，加入 `_wb_conflict_resolutions.jsonl` 裁决 sidecar 后）：
  - **CANDIDATE_FLAGGED 3 条**：smoke 600519（flags `price_adjustment_unverified,kline_not_for_raw_close`）、batch 300750（flags `kline_not_for_raw_close,ledger_v1_omission,price_adjustment_unverified,supersedes_ledger_v1`）、batch 600036（flags `caliber_omission,ledger_v1_omission,period_type=single_quarter,supersedes_ledger_v1`）；均**待人工/QC 复核，不自动入训**。
  - **QUARANTINE_D1_UNRESOLVED_CONFLICT 1 条**：batch 000001（money_flow 主力定义/CNY 符号冲突仍未解；评级计数已验证；按顾问意见不整体放行）。
  - `v4_wb_desktop_cases.jsonl` 同步状态/标签；清洗文件 `_wb_desktop_clean_audit.jsonl`。详见 `docs/mc4-wb-desktop-comparison-20261217.md`。
  - 2026-12-17 01:05 追加 prompt v2 受控重采测试 `wbdesk_v2_000001_2024-06-14`：JSON direct parse 成功、soft_flags=[]、confidence 0.35、估值用 E009/E010 评分、资金流仍 unresolved 且 score=null ⇒ 仍 `QUARANTINE_D1_UNRESOLVED_CONFLICT`；raw 现 5 条，cases 5 条。
  - 2026-12-17 01:20–01:33 v2b 重采 3 题（000001/300750/600036）：均 JSON direct、soft_flags=[]、估值用 E009/E010 评分、600036 财务单季度口径不再报冲突；但资金流均按双强调输出 `(占成交额百分比 vs CNY)` unresolved + 资金面 score=null，价格 kline 冲突亦 unresolved；全部 `QUARANTINE_D1_UNRESOLVED_CONFLICT`。raw/cases 现 8 条（3 CANDIDATE_FLAGGED + 5 QUARANTINE）。
  - 2026-12-17 02:07 官方未提供 westock 定义 → prompt v2c 禁止调用 data_fund_flow，重采 `wbdesk_v2c_000001_2024-06-14`：conflicts=[]、tool_call_log=[]、资金面按台账 % of turnover 评分2；dirty clean `CANDIDATE_FLAGGED`（flag money_flow_ledger_only_official_definition_unavailable）。raw/cases 9 条（4 CANDIDATE_FLAGGED + 5 QUARANTINE）。
- i问财 deep 40 条仍 40/40 PASS（规则层），与本次 WorkBuddy 数据分开管理。

## 3. 结论与边界（不夸大）

- 本轮只完成 **3 道新题**（单模型 Hy4 flash、单题单次），**不能称覆盖/泛化/已入训**。
- 2026-12-17 02:24 后期数据处理后：**9/9 WorkBuddy 样本为 `CANDIDATE_FLAGGED`（待人工/QC 复核）**；旧 5 条资金流冲突改判 `resolved_tool_excluded_official_unavailable`，保留 flags；所有 9 条仍未切 step_records 入训练。
- WorkBuddy 输出稳定给出 13 维/S1–S11/tool_call_log/conflicts，且如实把多个 PIT/口径冲突记为 unresolved、把未知维度 score=null；这符合防作弊要求，但冲突/漏项必须逐条裁决，不能静默选边。
- prompt v2（`wb_v2_20261217`）+ enhanced ledger 已就绪（新增已验证 PE/PB EID、更正 money_flow 百分比单位与 finance 单季度 basis、严格 JSON/confidence/evidence_id/冲突枚举规则）；旧 prompt/旧台账由 `enhanced=False` 保持兼容。
- visible trace 抓取说明：本次通过点开「已完成 XmXs」展开顶层可见深度思考；3 条新题分别 3/5/3 个「继续执行」段；未逐条点开全部「搜索工具/继续执行」子段（smoke 曾展开 5 段 146k），因此这两个字段规模小于 smoke，不能写成“已抓全所有 UI 工具输出”。最终 JSON 与 visible trace 已分存。
- 下一步（待决定/补证）：Q1 资金流定义/单位需对齐；其余 3 条带 flags 需人工/QC 复核；建议用 prompt v2 + enhanced ledger 重采验证。
