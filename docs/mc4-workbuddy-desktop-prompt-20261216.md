# WorkBuddy 桌面 v56b 适配 Prompt（2026-12-16）

> 构造器：`scripts/_mc4_wb_desktop_prompt.py`；烟雾 prompt：`logs/tmp/_mc4/_wb_desktop_smoke_prompt.txt`（sha256 见 manifest）。
> 本版相对 v56b：加入 PIT EID 台账、工具调用协议、`tool_call_log`、`conflicts`、允许无证据 score=null、self_check 只自报、可见深度思考另存 visible_trace；标题按用户改为「本工作台当前可用技能和连接器（按实际可见填写）」，去掉“未加载/未授权/不可用的不调用”句。

## 关键约定
- 13 维固定；weights/prior 各=100；delta=weight-prior；delta≠0 必填 trigger；evidence 非空；counter_evidence 必填；score 1–5 或 null（仅无证据）；
- 工具只读、带 as_of/date；只采用 result_data_date≤as_of；未来/最新/无日期丢弃并写 unknown；工具失败写 unknown 不编造；
- 冲突写 `conflicts` 且 status=unresolved，不静默选边；台账 EID 为 as_of 权威口径；工具结果交叉核验；
- 最终只输出一个 JSON（工具调用记录写 JSON 的 `tool_call_log`，不要 JSON 外表格）；如需可见过程放入 `cot`/`visible_trace`（由 UI 展开捕获另存）；
- `self_check` 仅自报，独立脚本复算；禁止绝对化词；允许无合格标的。

## JSON 字段（新增/保留）
`date, holding_period, universe, risk_pref, assessment, rating, target_price, confidence, weights, prior_weight, dims{13维: weight, prior_weight, delta, delta_trigger, score, evidence[], reasoning, counter_evidence, confidence, data_gap}, tool_call_log[{skill,tool,args,as_of,result_data_date,used_or_discarded,reason}], conflicts[{field,ledger_value,tool_value,status,reason}], unknowns[], data_quality, self_check, cot(S1–S11)`

完整逐字模板见 `docs/mc4-wb-desktop-smoke-20261216.md`/`scripts/_mc4_wb_desktop_prompt.py` 的 `build_prompt()`；烟雾结果审计 PASS。

## 2026-12-17 追加：Prompt v2（`wb_v2_20261217`）
- 触发：3 条新题出现 JSON 裸引号、confidence 量纲不一（30 vs 0.3）、evidence_id 写 `"unknown"`、工具参数名/日期错用、以及大量单季度 vs 累计/TTM、百分比 vs CNY、raw vs 复权口径冲突。
- 新增规则：严格 JSON/args 简单字符串、confidence 0–1 两位小数、严格工具参数名/返回日期丢弃、口径单位规则、冲突 status 枚举（`unresolved|resolved_caliber|resolved_verified`）+ `resolution_evidence`、evidence_id 只能真实 EID 或 `""`、nan=unknown、追加修正不回改旧台账。
- 台账升级：`pit_ledger(..., enhanced=True)` 追加经 raw-close 一致性验证的 `valuation.pe_ttm/pb` EID、更正 `money_flow.main_net` 为 `% of turnover (legacy whole_pct_quantized)`（5d 改 `derived.money_flow_5d_pct_sum` 明确非金额）、`finance_pit` 标 `单季度` basis。默认 `enhanced=False` 保留旧 hash（兼容冻结）；`--selftest` 验证 compat/enhanced PASS。
- 对比与冲突裁决见 `docs/mc4-wb-desktop-comparison-20261217.md` 与 `docs/mc4-advisor-conflict-review-20261217.md`。旧 4 条 raw/prompt 不改。
- v2 受控测试（2026-12-17 01:05，`wbdesk_v2_000001_2024-06-14`）：JSON 直接可解析、json_repaired=false、audit soft_flags=[]、confidence 0.35、tool args 简单字符串、估值用 E009/E010 评分；价格冲突 resolved_caliber，资金流仍 unresolved 且资金面 score=null；因资金流 unresolved 仍 QUARANTINE_D1。说明 v2 修好格式/口径/冲突表达，外部工具定义冲突仍需单独对齐。
- **v2b（`wb_v2b_20261217`）**：按用户要求把 **000001 资金流定义/单位对齐**在 prompt **前后各强调一次**：
  - 前（硬性信息边界 7）：台账 `money_flow.main_net`=占成交额百分比（`% of turnover`；legacy 整百分点），不是 CNY/亿元/金额；westock MainNetFlow 是 CNY、定义未对齐，不得直接比较；只能按 `MainNetFlow_CNY / E003 amount_raw × 100` 换算；仍符号/量级不一致 ⇒ conflicts `unresolved` + field 标口径 + 资金面 score=null；不得标 resolved/采用工具值。
  - 后（提交前强制自检 G）：再次强制核对单位标注、换算公式、unresolved 与 score=null；未写算式即视为未对齐。
  - selftest 断言两处各出现 1 次且 `% of turnover`/`MainNetFlow` 各≥2 次：PASS；prompt 11,990 字符/31 EID；示例 `logs/tmp/_mc4/_wb_desktop_batch/prompt_v2b_000001_2024-06-14.txt`（sha256 `b282d7a9b064813e0faa5998c0621206c1cb637643c545e6adee191b239f165c`）。
  - **v2b 实际重采（2026-12-17 01:20–01:33，3 题）**：`wbdesk_v2b_000001_2024-06-14`（out 17,254/visible 17,765，conf 0.35）、`wbdesk_v2b_300750_2024-03-29`（out 16,269/visible 16,535，conf 0.35）、`wbdesk_v2b_600036_2023-12-29`（out 17,843/visible 18,200，conf 0.45）：均 JSON direct parse、soft_flags=[]、估值用 E009/E010 评分、600036 财务单季度不再报冲突；但三题均按双强调把 money_flow 标 `(占成交额百分比 vs CNY)` unresolved + 资金面 score=null（300750 换算 +1.3165% vs 台账 -2.0%；600036 同法），价格 kline 冲突亦 unresolved；均 `QUARANTINE_D1_UNRESOLVED_CONFLICT`。raw/cases 8 条。
  - **v2c（`wb_v2c_20261217`）**：用户确认 westock MainNetFlow 分档/供应商定义官方未提供和公布 ⇒ prompt v2c 禁止调用 `mcp__westock-mcp__data_fund_flow`，资金流只用台账 `money_flow.main_net` EID（% of turnover）；前后两处强调保留；prompt 12,039 字符/31 EID（sha `d29c26a5...`），selftest PASS。重采 `wbdesk_v2c_000001_2024-06-14`：out 14,261；**补抓 visible trace 66,830 字符**（点开 已完成 1m48s→深度思考 后获得；1 个深度思考块、0 工具续段）；JSON direct、soft_flags=[]、`conflicts=[]`、`tool_call_log=[]`；资金面用台账 E021-E026 评分2（2.0% of turnover 等），无 unresolved；dirty clean 标 `CANDIDATE_FLAGGED`（flag `money_flow_ledger_only_official_definition_unavailable`，待人工/QC 复核）。
  - **v2d（`wb_v2d_20261217`，2026-12-17 02:24）**：采纳“后期数据处理”方案：不硬禁 data_fund_flow；允许为溯源调用，但 MainNetFlow/CNY 字段只能写 `tool_call_log.discarded`（reason 官方未公布/不可比），不得用于计算/评分/结论、不得写成阻塞 conflicts；资金面只按台账 `money_flow.main_net` EID（% of turnover）；其它工具仍可正常调用；prompt 12,031 字符/31 EID，selftest PASS。下游 `_mc4_wb_conflict_resolve.py` 把 5 条资金流冲突改判 `resolved_tool_excluded_official_unavailable`（保留 flags）；dirty clean 9/9 CANDIDATE_FLAGGED。
  - **v2d 实采验证（02:30–02:35，`wbdesk_v2d_000001_2024-06-14`）**：out 16,691；手动展开 visible trace 38,148/5 段；JSON direct、soft_flags=[]；6 次工具调用，data_fund_flow 记 discarded（官方定义未公布不可比，不评分/不写阻塞冲突）；价格与 derived 窗口冲突均为 resolved_caliber，0 unresolved；资金面按台账 E021-E026 评分2；dirty clean CANDIDATE_FLAGGED；raw/cases 10 条。


## 2026-12-17 23:5x 最终版本说明
- 当前 prompt 默认 `wb_v2d_20261217`：不硬禁 `data_fund_flow`，允许调用但只能 discarded/不评分/不阻塞 conflicts；两处资金流强调保留。
- 历史版本 v1/v2/v2b/v2c 保留；v2c 硬禁已被证明导致绕圈（模型不愿调工具），不得回退为默认。
- preflight 的 `json_parse_ok` 仅 `json.loads` 成功，不是 schema/质量。
