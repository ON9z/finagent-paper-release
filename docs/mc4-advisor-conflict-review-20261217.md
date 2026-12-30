# 顾问复核：WorkBuddy 冲突裁决与 prompt 补充（2026-12-17）

> 调用：DeepSeek `deepseek-flash`，温度 0.0；问题=5 类冲突裁决是否成立 + quarantine 放行门槛 + prompt 补充。原始响应：`logs/tmp/_mc4/_advisor_conflict_review_20261217.json`（A 部分，finish=length，末句截断）与 `_advisor_conflict_review_bc_20261217.json`（B/C，finish=stop）。以下为咨询意见要点，**不是自动执行结论**；执行状态见 `docs/mc4-wb-desktop-comparison-20261217.md`。

## A. 逐类裁决意见

| 类 | 顾问结论 | 要求的标签/处置 |
|---|---|---|
| 1 价格（raw close vs kline） | 部分成立，不能按“弃用 kline”直接结案；ledger/stock_daily/baostock raw close 一致，可保留 raw ledger；kline=1420.66/170.07 明显复权口径，本地 qfq 也不一致，复权基准/来源未核 | 降级 `resolved_raw_only`；kline 仅隔离 `kline_not_for_raw_close`，不得用于 raw close，不得全局认定 kline 错；flag `price_adjustment_unverified`、`kline_not_for_raw_close` |
| 2 资金流（台账 % vs 工具 CNY） | **过强**；台账 2.0 与结构自洽且与新浪 2.1153% 属量化/取整差，可保留 `% of turnover(legacy)`；但 westock -80,948,449.97 CNY 与新浪符号相反，可能是“主力”成分定义不同，不能仅因对不上就全局弃用工具值；台账 2.0% 也不能当 CNY | **保持 `unresolved`**（CNY/主力定义维度）；仅台账字段可标 `resolved_unit_legacy`；flag `money_flow_unit_legacy`、`westock_sina_definition_conflict`、`main_net_definition_unresolved`；westock 值隔离备查 |
| 3 评级计数 | 基本成立但表述降级：DB 与台账窗口聚合一致；westock ratingCnt=2 且无 data_date，不能作为同窗口反证 | 可 `resolved_verified`（窗口含端/去重/映射已核）；写“排除该工具值/不参与裁决”，不写“弃用工具”；flag `tool_data_date_missing`、`rating_window_unaligned` |
| 4 估值 PE/PB | 成立但必须带漏项标签和补录：PE/PB 与 baostock 逐位吻合、close=raw；旧台账漏列是 omission 不是数值错误 | `resolved_verified`；保留 `ledger_v1_omission`；旧输出不改，新台账新增 PE/PB 记录/EID；不得静默移出隔离 |
| 5 财务单季 vs 累计/TTM | 成立为口径差异，但必须字段级标 caliber；单季 ROE 3.83/净利率 47.1/EPS 1.5122/yoy 1.46 与累计/TTM 不同口径不是冲突 | `resolved_caliber`；保留单季值；标 `period_type=single_quarter`、是否年化、单位；旧台账未标保留 `caliber_omission`；不可直接比较累计/TTM |

## B. quarantine 放行意见

- **可以，但需分级放行，不能整体离开隔离。**
- 评级：可转 candidate，须带 `resolved_verified` + 来源 DB + 已排除工具值标记。
- 资金流（第 2 类）：**维持 quarantine / pending_candidate**，带 `unresolved:westock_definition_conflict` 与 CNY 口径待对齐，**禁止进入正式候选**。
- 估值（第 4 类）：可转 candidate，但须带 `ledger_v1_omission` 与 `supersedes_ledger_v1`；追加修正记录，不回填旧台账。
- 价格（第 1 类）：只能带 `downgrade:kline_adjust_unverified` 候选；财务（第 5 类）须字段级 `period_type` 落标后才可进入。
- 门槛：每条有 provenance、标签和复核人，**禁止批量整体提升**。

## C. prompt 补充意见

1. 证据分级与来源绑定，禁止跨源推断。
2. 未验证即标 `unresolved`，不得默认成立。
3. 币种、单位、口径逐字段标注（如 `period_type`）。
4. 台账修正用追加 + `supersedes`，禁止静默改写旧记录。
5. 多源冲突时保留冲突，不取平均、不择优、不覆盖。
6. 输出必带 provenance 与置信标签，禁止无来源断言。
7. 门禁状态由标签驱动：quarantine → candidate → verified。
8. 禁止用未核复权数据或未来数据作结论。
- 避免有害写法：避免“大致/可能”模糊结论、单源即确认、工具值当权威、批量放行、隐去未核标记。
