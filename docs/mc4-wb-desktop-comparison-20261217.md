# WorkBuddy 桌面第一次 vs 批量采集对比、prompt 补充与冲突裁决（2026-12-17）

## 1. 对比对象
- 第一次：`wbdesk_smoke_600519_2024-06-14`（600519/2024-06-14；prompt 7,502 字符；旧 prompt 无 `conflicts` 字段）。
- 批量：3 条新题（000001/2024-06-14、300750/2024-03-29、600036/2023-12-29；prompt 7,597–7,612 字符；新增 `conflicts` schema）。
- 实测指标（全部由 `_wb_desktop_raw.jsonl` + `_mc4_wb_desktop_audit.py` 重算）：

| 指标 | 第一次 smoke | 批量 3 题 | 判断 |
|---|---|---|---|
| prompt 变化 | 旧模板，无 conflicts | +conflicts 字段（+~106 字符） | 进步：冲突显式化 |
| 结构审计 PASS | 1/1 | 3/3（最小修复后） | 持平（结构完整性好） |
| JSON 直接可解析 | **是** | **0/3**（3/3 需修复裸引号） | **退化** |
| JSON 修复 | 无需 | args 裸引号 7 处、值/推理裸引号等（修复后有效） | 退化；prompt v2 已加严格 JSON 规则 |
| 13 维/weights/prior=100/delta/S1–S11 | 全过 | 全过 | 持平 |
| score=null 维度（诚实未知） | 7/13 | 7/13 ×3 | 持平 |
| conflicts 数 / 未解 | 1 / 1 | 2 / 2、2 / 2、5 / 5 | 进步：发现更多口径/来源冲突并显式记录；但全未解需裁决 |
| tool_call 数 | 2 | 7 / 6 / 3（共 16） | 进步：更多交叉核验；也能识别工具返回未来/忽略日期并丢弃 |
| 工具日期/未来数据丢弃 | 仅 2 次 kline | 3/4/1 条 discarded（data_finance 返回 2026、data_notice 2026、data_kline 忽略 end、mx 混合未来） | 进步：PIT 自检更积极 |
| confidence 口径 | 0.35 | 0.3 / **30** / 0.35 | **退化**：q2 混成 0–100；prompt v2 明确 0–1 两位小数 |
| evidence_id 格式 | 7 处 "unknown" | q1 9 处/q2 0 处（用空串）/q3 7 处 "unknown" | **退化/不一致**：prompt v2 明确 EID 或 ""，`nan` 当 unknown；审计加 soft flag |
| visible trace 字符/段 | 146,076 / 5 段（深度展开） | 20,064/3、19,094/5、17,259/3 | 采集方式差异：新题未逐段点开所有「搜索工具/继续执行」；非模型内容退化 |
| 输出字符 | 19,077 | 14,859 / 17,932 / 16,508 | 新模板输出略短；都保留 S1–S11 与 JSON |

**结论**：进步在「冲突显式化/工具交叉核验/PIT 未来数据丢弃/诚实 unknown」；退化在「严格 JSON 输出（裸引号）/confidence 量纲/evidence_id 格式」。架构与 schema 总体更可审计，但 prompt 需补硬规则。

## 2. Prompt v2 已补（`scripts/_mc4_wb_desktop_prompt.py`，`PROMPT_VERSION=wb_v2_20261217`）
1. **严格 JSON**：字符串内禁裸双引号/裸换行/尾随逗号；`tool_call_log.args` 用简单字符串（`code=...; date=...; period=...; start=...; end=...; fq=...`），不直接嵌未转义 `{"code":...}`；输出前自检可解析。
   - 这直接针对 3/3 新题的裸引号（args/值/中文推理）和修复成本。
2. **confidence 口径**：顶层与逐维均 0–1 两位小数（模板示例 0.0），不得写 0–100。
3. **工具参数名/返回日期**：严格按工具文档参数名（data_kline 用 code/period/start/end/fq）；工具忽略日期/返回未来窗口时整批 discarded，并记录实际 `result_data_date`。
4. **口径/单位规则**：
   - 台账 `money_flow.main_net` 是占成交额百分比（legacy whole_pct_quantized 为整百分点），不是 CNY；工具 CNY 必须除以 `market.amount_raw` 换算成百分比再比；仍不一致写 conflicts 并以台账为权威、不采用工具值。
   - 台账 finance_pit 为单季度口径；工具累计/TTM 字段不可直接比较，只比较 `_Q` 单季字段。
   - 台账 valuation.pe_ttm/pb（新台账提供时）已是 raw close 对齐 TTM，不得用其它口径替换。
5. **冲突状态枚举**：`unresolved` / `resolved_caliber` / `resolved_verified`；每条写 field/ledger_value/tool_value/status/reason/`resolution_evidence`；unresolved 影响维度时该维 `score=null`，不得用矛盾值打分；未核不得标 resolved；多条冲突保留，不取平均/不择优。
6. **evidence_id**：只写真实 EID 或空串 `""`（工具/unknown 证据），不得写 `"unknown"`；台账 `nan` 按 unknown 处理。
7. **provenance/门禁标签**：证据分级来源绑定、追加修正不回改旧台账、未核默认 unresolved/unknown、禁止单源确认/批量放行（采纳顾问意见）。
8. 新台账（`pit_ledger(..., enhanced=True)`）新增经 raw-close 一致性验证的 `valuation.pe_ttm/pb` EID、更正 money_flow 百分比单位与 finance 单季度 basis；`5d_pct_sum` 明确为日百分比算术和（非金额/非加权）。
   - **兼容性**：`enhanced=False` 默认保留旧台账逐字节 hash（600519/2024-06-14 仍为 `1a1b9b95b2b1d14b`、29 EID）；旧 prompt/旧 raw/冻结不受影响；`_mc4_wb_desktop_prompt.py --selftest` 已验证 compat/enhanced。

## 3. 冲突裁决（顾问复核后，`scripts/_mc4_wb_conflict_resolve.py`）
输出：`logs/tmp/_mc4/_wb_conflict_resolutions.jsonl`（10 条）与 `_wb_conflict_evidence.json`；顾问意见见 `docs/mc4-advisor-conflict-review-20261217.md`。

| 类别 | 裁决 | 状态 | 标签 | 依据 |
|---|---|---|---|---|
| 价格 raw vs kline（smoke/Q2） | raw close 经 `stock_daily.close` + `valuation_baostock_hist.close` 一致验证；kline 疑似复权口径，**不判 kline 错**，仅隔离 | `resolved_raw_only` | `price_adjustment_unverified`, `kline_not_for_raw_close` | 1555.0/190.16 两源一致；kline 1420.66/170.07 与本地 qfq 也不完全一致 |
| 资金流 % vs CNY（Q1） | 台账 `% of turnover (legacy whole_pct_quantized)` 经结构（main=super+large=-3+5=2, medium=small=0）与新浪同日 ratioamount 0.021153≈2.0% 核实；但 westock -80,948,449.97 CNY（占成交额 -4.88%）与新浪 +2.1153% 符号相反，主力定义/CNY 口径未对齐 → **保持 unresolved**（顾问裁决：不可全局弃工具） | **unresolved** | `money_flow_unit_legacy`, `westock_sina_definition_conflict`, `main_net_definition_unresolved` | DB + 新浪只读同日数据；西东财历史接口仅保留近120日 |
| 评级计数（Q1） | 台账 90 日计数（不评级1/买入12/增持11）与 DB `analyst_rating` 2024-03-16~2024-06-14 聚合逐项一致；工具无 data_date/窗口未对齐 → 排除该工具值，不参与裁决 | `resolved_verified` | `tool_data_date_missing`, `rating_window_unaligned` | DB 24 条，max report_date 2024-05-12 |
| 估值 PE/PB（Q2/Q3） | 工具 PE/PB 与 `valuation_baostock_hist`（close=raw close）逐位一致：300750 18.9596/4.2311，600036 4.8394/0.7868；旧台账漏列是 omission 非数值矛盾；旧输出不改，新台账追加验证字段/EID | `resolved_verified` | `ledger_v1_omission`, `supersedes_ledger_v1` | 独立本地估值表 + qfq 表同值 |
| 财务单季 vs 累计/TTM（Q3） | 台账 `finance_pit` 2023 四季 income/cash_flow/indicator 均为单季度（季度收入 78.8–90.6B，而年度约 339B）；工具 `_Q` 营收/归母与台账逐值一致，ROE/净利率/EPS/同比累计/TTM 约 3倍 → 口径差异不是数值矛盾；保留单季值，累计不可直接比较 | `resolved_caliber` | `caliber_omission`, `period_type=single_quarter` | DB finance_pit 四季形状 + 工具 `_Q` 吻合 |

## 4. 清洗结果（最新：2026-12-17 02:35 v2d 实采后）
- **10/10 WorkBuddy 样本 → `CANDIDATE_FLAGGED`（待人工/QC 复核，不自动入训）**：
  - 含 v2d 验证样本 `wbdesk_v2d_000001_2024-06-14`（6 tools、data_fund_flow discarded、0 unresolved、资金面按台账%评分2）。
  - `wbdesk_smoke_600519_2024-06-14`：price flags
  - `wbdesk_batch_300750_2024-03-29`：price + ledger_v1_omission flags
  - `wbdesk_batch_600036_2023-12-29`：price + valuation + single-quarter flags
  - `wbdesk_batch_000001_2024-06-14`、`wbdesk_v2_000001`、`wbdesk_v2b_000001`、`wbdesk_v2b_300750`、`wbdesk_v2b_600036`、`wbdesk_v2c_000001`：均带 `definition_unresolved_but_tool_excluded` / `westock_definition_official_unavailable` 等资金流 flags（v2c 另有 ledger-only flag）。
- `_wb_conflict_resolutions.jsonl` **20 条全部 resolved-like**（含 5 条 `resolved_tool_excluded_official_unavailable`、1 条 derived window caliber）。
- `v4_wb_desktop_cases.jsonl` 10 条同步；仍**没有任何 WorkBuddy step_records 进入训练**；旧被误隔离样本已恢复为候选带 flag。

## 5. 仍待解决/未核
- 资金流定义：官方未公布 → 已按后期数据处理排除工具值，保留 flag；不再要求人工查定义。
- 条件：9 条均需人工/QC 复核；旧台账漏列 PE/PB 只能通过新台账重采，不回填旧输出。
- 2026-12-17 01:05 已做 **prompt v2 受控重采测试**（同 000001/2024-06-14）：
  - prompt 10,915 字符 / 31 EID（enhanced ledger hash `76524939e14c975c`）；耗时 3m52s（略慢于 v1 2m24s，因 prompt/台账更长）；输出 19,553 字符，visible trace 20,139/3 段。
  - **JSON 直接可解析，json_repaired=false**（修复了 3/3 裸引号退化）；audit `soft_flags=[]`（confidence=0.35 合规、无 evidence_id "unknown"）；tool args 均为简单字符串（如 `code=sz000001; period=day; start=...; end=...; fq=不复权`）。
  - 冲突按新枚举：价格/复权口径写 `resolved_caliber` 并带 `resolution_evidence`（data_quote 与 E001/E002/E003/E004 一致；kline 8.73 不采用）；资金流仍 `unresolved`（换 CNY→% 后 +2.0% vs -4.88% 符号相反），**资金面 score=null**；估值使用新台账 E009/E010（PE 4.222555/PB 0.475306）并给 4 分（v1 为 null）。
  - 因仍存在 money_flow 未解冲突，dirty clean 标 `QUARANTINE_D1_UNRESOLVED_CONFLICT`（不是失败，是保持隔离）；说明 v2 修好了格式/口径/冲突表达，但不能替外部工具定义冲突收口。
  - raw 现 5 条（原 4 + v2 测试 1）；`v4_wb_desktop_cases.jsonl` 5 条。
  - **v2b 补充（2026-12-17 01:16）**：按用户要求把资金流定义/单位对齐在 prompt **前后各强调一次**（硬性信息边界 7 前置 + 提交前强制自检 G 后置；明确 `% of turnover` vs CNY、换算公式、不一致必须 unresolved/资金面 score=null）；`wb_v2b_20261217`，prompt 11,990 字符/31 EID，selftest PASS。
  - **v2b 实际重采（2026-12-17 01:20，`wbdesk_v2b_000001_2024-06-14`）**：耗时约 2m33s；out 17,254 / visible 17,765/3；JSON direct parse、json_repaired=false、audit soft_flags=[]、confidence=0.35、3 次工具调用且 args 全为简单字符串。**资金流冲突严格按两次强调输出**：field=`money_flow.main_net.2024-06-14（占成交额百分比 vs CNY）`；ledger `+2.0 % of turnover[E021]`；tool `-80948449.97 CNY`；resolution_evidence 写出换算 `-80948449.97/1657433954.94×100=-4.8838%`，符号/量级不一致 → `status=unresolved`、`资金面 score=null`、`data_gap` 说明；估值使用 E009/E010 评分4。价格冲突也被模型保守标 `unresolved`（kline 不复权 last=8.73 vs quote 10.18/台账 10.18；未用矛盾值评分）。audit PASS；因资金流 unresolved，dirty clean 仍 `QUARANTINE_D1_UNRESOLVED_CONFLICT`。
  - **v2b 追加 300750/600036（2026-12-17 01:30–01:33）**：`wbdesk_v2b_300750_2024-03-29`（out 16,269/visible 16,535，4 tools，conf 0.35）、`wbdesk_v2b_600036_2023-12-29`（out 17,843/visible 18,200，5 tools，conf 0.45）；均 JSON direct、soft_flags=[]；**估值均用 E009/E010 评分（3/4分）**；600036 财务冲突因新台账单季度 basis 消失（模型正确引用单季值、nan→unknown）；但两题都调用 `data_fund_flow`，按双强调输出 `money_flow...(占成交额百分比 vs CNY)` unresolved + 资金面 score=null；价格 kline 冲突亦标 unresolved（未用矛盾值）；均 `QUARANTINE_D1_UNRESOLVED_CONFLICT`。raw/cases 现 8 条；裁决 18 条（13 resolved-like / 5 unresolved：000001 v1/v2/v2b + v2b 300750/600036 资金流）。
  - **v2c 处置（2026-12-17 02:04–02:07 / 02:15 补抓 trace）**：用户确认 westock MainNetFlow 分档/供应商定义官方未提供和公布。按选项 B 升级 prompt `wb_v2c_20261217`：禁止调用 `mcp__westock-mcp__data_fund_flow`；资金流只用台账 `money_flow.main_net` EID（% of turnover）；两处强调保留。重采 `wbdesk_v2c_000001_2024-06-14`：out 14,261；**补抓真实可见深度思考（点开已完成 1m48s→深度思考）：visible 66,830 字符**（早先 14,266 是没点开就复制，仅等于 output，属采集失误；已修正采集脚本判据）；1 个深度思考块、0 工具续段；JSON direct、soft_flags=[]、conflicts=[]、tool_call_log=[]；资金面基于台账 E021-E026 评分2（+2.0%/-7.0%等，明确 % of turnover 非 CNY），无 unresolved；dirty clean 转 `CANDIDATE_FLAGGED`（flag `money_flow_ledger_only_official_definition_unavailable`，待人工/QC）。可见 trace 显示模型自愿不调用工具（认为 ledger 权威且 live 工具可能返回未来数据），非 prompt 完全禁工具；仍属交叉核验缺失。raw/cases 现 9 条。
  - **v2d + 后期数据处理（2026-12-17 02:24）**：采纳用户意见——**不靠 prompt 硬禁 data_fund_flow，改为下游数据处理排除工具值**：
    - prompt v2d `wb_v2d_20261217`（12,031 字符/31 EID，selftest PASS）：允许为溯源调用 data_fund_flow，但 MainNetFlow/CNY 字段只能写 `tool_call_log` 标 `discarded`、reason 写官方定义未公布/不可比；不得用于计算/评分/结论、不写成阻塞 conflicts；资金面只按台账 money_flow.main_net EID（% of turnover）；其它工具仍可正常调用交叉核验。
    - `_mc4_wb_conflict_resolve.py` 将 5 条资金流冲突改判为 `resolved_tool_excluded_official_unavailable`（台账经 DB/Sina 核实；工具值排除；保留 `definition_unresolved_but_tool_excluded` 等 flags，不称定义已核）；裁决 18 条全部 resolved-like（0 unresolved）。
    - `_mc4_dirty_data_clean.py`：9/9 WorkBuddy 样本转 **CANDIDATE_FLAGGED**（待人工/QC，不自动入训）；raw/cases 9 条；旧样本 flag 保留。
  - **v2d 实采验证（2026-12-17 02:30–02:35，`wbdesk_v2d_000001_2024-06-14`）**：out 16,691；手动展开后 visible trace **38,148 字符 / 5 个「继续执行」段**；JSON direct、soft_flags=[]、audit PASS；**6 次工具调用**（data_kline×4/data_quote/data_fund_flow）：data_fund_flow 被调用但记录 `discarded`、reason「官方字段/分档定义未公布，与台账%不可比，不采用、不评分、不写阻塞conflicts」；价格冲突 resolved_caliber（quote 10.18 vs kline 8.73）；derived r5/r20/high/low 窗口差异 resolved_caliber；**conflicts 2 条均已 resolved_caliber，0 unresolved**；资金面按台账 E021-E026 评分2，估值 E009/E010 评分4；dirty clean `CANDIDATE_FLAGGED`（保留 money_flow_ledger_only_official_definition_unavailable 等 flag）。说明 v2d 在保留工具交叉核验与 provenance 的同时不再被 data_fund_flow 阻塞。
