# 防作弊/脏数据硬闸 v1（2026-12-16）

## 蒸馏对象边界
- D1 候选：经审计的 S1–S11/证据/计算/反例/unknown + 经核验的工具取数/校验步骤；WorkBuddy UI 可见「深度思考」可作为 visible_trace 单独保存并审计，不是隐藏私有思维。
- D2/D3：工具白名单/参数/日期过滤/拒答规则 → 规则/RAG/审计器，不压权重。
- ⛔ 不蒸：隐藏 reasoning_content、平台 UI/重试噪声、无溯源推荐/结论、未解决冲突当事实、答案 alone、跨题 context_dirty。

## 硬闸（任一失败→QUARANTINE，不进 SFT/盲测）
1. PIT/日期：evidence data_date/available_at≤as_of；tool_call as_of/result_data_date≤as_of；未来/最新/无日期/半回溯结果必须丢弃并写 unknown。
2. 证据：EID 必须存在于台账；数值/单位/日期匹配；工具调用可复述并与 ledger/DB 交叉核验；编造 EID/工具结果/无来源数字 = FAIL。
3. 契约/计算：JSON 可解析；13 维；weights/prior=100；delta=weight-prior；delta_trigger；score 1–5 或 null；S1–S11 完整；counter_evidence 非空；独立脚本复算，不信 self_check。
4. 冲突：价格/复权/单位与台账冲突写 conflicts status=unresolved，对应 score=null/unknown；不得静默选边。
5. 泄漏/污染：新任务 context 检查、同题/跨题残留、与冻结盲测/训练/校准/验证集 stock/date/prompt 零重叠；空答/截断/模板复制/绝对词（上下文判定）隔离/负池。
6. 工具权限：只用当前工作台已加载/授权 MCP/skills（含腾讯自选股-金融数据查询、东方财富妙想智能选股）；工具失败/无授权写 unknown；禁止浏览器 WorkBuddy/live 无日期 WebSearch。

## 已知坏样本（必须判红）
未来 data_date、编造 EID、伪造工具记录、weights/prior≠100、缺 S9、空答/截断、context_dirty=1、fake visible_trace、未解决冲突当事实、旧阈值/旧错误百分比。


## 2026-12-17 23:5x 补充：工具值排除裁决（v2d/下游）
- WorkBuddy 工具 `data_fund_flow` 的 `MainNetFlow` 官方字段/分档定义未公布：允许为追溯调用，但只能写入 `tool_call_log` 标 `discarded`、不得用于计算/评分/结论/阻塞 conflicts；下游 `_mc4_wb_conflict_resolve.py` 标 `resolved_tool_excluded_official_unavailable`，保留 `definition_unresolved_but_tool_excluded` 等 flags；不称定义已核。
- 不靠 prompt 硬禁工具：v2c 曾硬禁，导致模型不愿调用工具且绕圈；v2d 允许工具调用但下游排除不可比工具值。
- `json.loads` 成功≠schema 通过；所有硬闸仍按原规则独立复算。
