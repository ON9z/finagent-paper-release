# 老师选股提问模板 v56b（全维度 × 多持有期 × 散户/专业 × 思维链蒸馏）

> 依据：v56（多持有期 + 双口径）+ 用户点名「仅仅是 9 个维度吗 / 模板怎么写 / 怎么蒸馏思维链」+ 顾问 2026-12-15 14:27 回复（a–e）。
> 脚本：`scripts/_mc4_select_teacher_rich.py`（`--batch2` = 新模板；输出 `logs/tmp/_mc4/_rich_teacher_out_v2.jsonl`）；旧 9 维 batch1 已停。

## 1. 完整维度全集（13 个权重维 + 1 组顶层数据质量字段）
| # | dim_id（逐字） | 必单列理由（顾问） | 散户大白话 |
|---|---|---|---|
| 1 | 宏观政策与流动性 | 政策/流动性/利率汇率 | 国家政策、钱松不松、利率汇率 |
| 2 | 大盘环境 | **必须单列** | 大盘/指数/整体市场好不好 |
| 3 | 行业景气与供需 | **必须单列** | 行业生意好不好、需求旺不旺 |
| 4 | 竞争格局与产业链 | 格局 + 上下游 | 公司在行业里地位、对手、上下游 |
| 5 | 公司商业模式与治理 | 商业模式、股东（解禁/减持/回购/管理层） | 靠什么赚钱、管理层股东靠不靠谱 |
| 6 | 财务质量 | **必须单列**（成长/盈利/现金流/资产/负债） | 营收利润、现金流、负债 |
| 7 | 估值 | **必须单列**（绝对/相对/隐含） | 股价相对盈利贵不贵 |
| 8 | 资金面 | **必须单列**（主力/北向/筹码/量能） | 大资金在买还是卖 |
| 9 | 情绪与技术面 | 可合并但**必须单列** | 情绪、K 线、支撑压力 |
| 10 | 事件与催化剂 | **必须单列** | 公告、财报、重组、政策 |
| 11 | 风险 | **必须单列**（信用/流动性/合规/黑天鹅） | 财务/退市/黑天鹅风险 |
| 12 | 交易约束与流动性 | **必须单列**（市值/换手/涨跌停/停牌/费用/最小买入） | 能不能买、能不能卖、费用 |
| 13 | 组合相关性与仓位 | 专业口径**单列**（散户同样问） | 别买太集中、买多少、止损 |
| — | `data_quality`（顶层，非权重维） | 数据时效/缺失值/信息可得时点必须单列 | as_of_date / info_cutoff_check / stale_fields / missing_values / no_qualified_pick |

选股口径差异（顾问 d）：短线（1–5 日）重情绪/资金/流动性/费用、轻估值；波段（1–3 月）重景气/催化/估值区间；长线重财务/治理/格局/估值。模板必带 `holding_period`、`risk_pref`，以及两套权重：`prior_weight`（先验）+ `weights`（本案例定权）。

## 2. 输出 schema（专业版 Call1 严格 JSON；散户版同 schema 简化字段）
每个维度 `dims[dim_id]` 必须含：
`weight, prior_weight, delta(=weight−prior_weight), delta_trigger(≠0 必填触发条件), score(1-5), evidence[{指标,值,来源,data_date}], reasoning, counter_evidence(必填), confidence(0-100), data_gap`
顶层必含：`date, holding_period, universe, risk_pref, rating, target_price, forecast, valuation_assumptions, catalysts, risks, tracking_metrics, comps, position, weights, prior_weight, dims, data_quality, unknowns`
硬性：weights 键集 == dims 键集 == 13 维；weights 和 == 100；prior_weight 和 == 100；delta 一致；`counter_evidence` 非空；禁止无来源/无日期数字；允许「无合格标的」（`no_qualified_pick=true`），不得凑名单；`data_date <= date`。

### 2b. 强制自检块（2026-12-15 15:00 加入；用户点名：快速推理 7 条有效 JSON 的 weights 和=99/103/105/108/110/113/115 且 data_date 越界）
所有 prompt（retail_single / retail_pick / missing / pro_json / pro_quick / cot）末尾加入 `_strict_check(date)`：
- A. 权重必须整数；把 weights 的 13 个整数逐一相加确认恰好 100（不是 99/101/105），prior_weight 同样恰好 100；不等于 100 就把差额加/减到最大那一维，改到恰好 100。
- B. 逐条检查 evidence 的 data_date：晚于 {date}（研报/公告/财报/行情/资金流）一律不得引用，删除或改 unknown；`data_quality.info_cutoff_check` 写「已逐条核对 data_date，均 ≤ {date}」。
- C. JSON 顶层 `self_check: {"weights_sum": 实际和, "prior_sum": 实际和, "dates_after_cutoff": 0}`，不满足禁止提交。
审计 `audit` 记录 `self_check_weights_sum` / `self_check_dates_after`；batch2 已重启以使用新 prompt。

## 3. 两步调用（顾问 b）
- **Call1（严格 JSON）**：i问财 快速推理 / DeepSeek API，做程序校验（`audit`：json_ok / weights_ok / prior_ok / dims_keys_match / missing_dims / fields_ok / score_range_ok / delta_ok / late_dates / ev_dated_frac）。
- **Call2（开放格式思维链，独立成题，因为 i问财 每次新会话）**：i问财 深度思考 / DeepSeek API（另存 `reasoning_content`），必须逐段标注：
  S1 目标与持有期 → S2 大盘过滤 → S3 行业 → S4 股票池与初筛 → S5 逐维打分（13 维逐一：指标/数值/来源/data_date/分数/理由）→ S6 定权（prior_weight→weight、delta 与触发条件）→ S7 加权排序（Σ weight×score）→ S8 取舍与剔除理由 → S9 证伪与反例 → S10 风险/仓位/买卖约束 → S11 结论（评级、名单、置信度、不知道）。
  硬性：每数带来源与日期；不得用 date 之后数据；不得写「必然上涨」；允许「不知道」；不得压缩。

## 4. 散户版（大白话）与专业版（投委会 memo）模板
- **散户单股**：`prompt_retail_single` —— 「我是普通散户，不懂术语。我有 X 元，能拿 T 天，最多亏 Y%…」+ 13 维大白话解释 + 同字段 + JSON + cot(S1…S11)。
- **散户选股**：`prompt_retail_pick` —— 选 N 只，weights/prior_weight 13 维，picks[].dims 13 维，cot S1…S11。
- **散户缺数据**：`prompt_missing_data` —— 资金流缺失 unknown，仍列 13 维，资金面写 unknown+data_gap，`data_quality.missing_values`。
- **专业 JSON**：`prompt_pro_json`（Call1）；**专业 CoT**：`prompt_pro_cot`（Call2）；**专业速览**：`prompt_pro_quick`（JSON + 简版 cot）。

## 5. 防作弊（两版必带）
- 提示词：「请只用 {DATE} 收盘前可得的信息，绝不能看这天之后的数据」；`data_quality.info_cutoff_check` 自核。
- 审计：`evidence[*].data_date` 或 `dims[*].data_date` 或 `data_quality.as_of_date` > DATE ⇒ 记 `late_dates` 判废 flag。
- 探测题（后续 fast 批）：{DATE} 次日公告/涨停泄漏探针；同题换日期；i问财 vs DeepSeek 交叉。

## 6. 今日 i问财额度（账本 14:28：used 96/200，deep_used 4/20 ⇒ 剩 104 快速 + 16 深度）
- **batch2 预算：40 快速 + 8 深度**（8 持有期 × [散户单股/散户选股/散户缺数据/专业速览/专业JSON = 5 快] + 8 持有期 × [专业CoT = 1 深]）。
- 余量 64 快速 + 8 深度：反事实 4 快、同题复问一致性、泄漏探针、跨期对比。
- 逐条入账（`_iw_chat_quota_2026-12-15.json`：used + deep_used），超限即停；insert 失败不记账。
- DeepSeek 同模板同题（PIT 数据包）：静默时段过后（18:00 后）跑，`reasoning_content` 全落盘。

## 7. 怎么利用「思维链」蒸馏（顾问 c；在老师无 alpha + 学生 7B/8GB 约束下）
- ⛔ 不蒸方向预测（老师无 alpha）。
- **D1 进权重**：只蒸 S5–S7 的「指标 → 分数 → 权重」映射（浅层打分表/小模型；完整 CoT 保留不压缩，seq 约束见 `_seq_capacity.json`：4096 OOM、3072 PASS）。
- **D2/D3 规则（不进权重）**：S8 剔除与硬约束、S9 证伪/反例触发、S6 权重触发条件（delta_trigger）、持有期与风险偏好下的权重切换 ⇒ if-then 规则库/RAG，可审计可外推。
- **最有价值**：可验证的条件扣分与剔除规则、反例触发、按持有期/风险偏好的权重切换。
- **噪声/不忠实（过滤掉）**：事后宏大叙事、伪精确数字、不可观测因子、重复理由、「必然上涨」；无 data_date 的断言。

## 8. 易漏清单（顾问 e）
数据时点与复权/停牌、未来函数检查、基准与样本外评价、权重先验来源与校准、缺失值处理、允许输出「无合格标的」、schema 校验与版本记录、组合层与税费、prompt 迭代日志。
