# A3 — `finance_pit` 独有键普查与新因子候选

- 日期：2026-10-31
- 范围：`<EXCLUDED_DATA_ROOT>/database/market_data.db` · `finance_pit`（只读 `mode=ro`，未改任何 tracked 文件）
- 方法：全量扫 `(table_name, code, statDate)` 去重后的 759,976 行 → 603,355 个报告期组（balance 153,301 / income 151,141 / cash_flow 149,456 / indicator 149,457），`json.loads` 逐键统计非空、首末 statDate、量级分位；再用 `fundamental_indicators` 做跨源对拍。
- 本文所有数字标注：**实测**=本次 SQL/Python 算出；**推断**=由实测推出但未直接验证；**外部**=行业常识/我先验，未在本库验证。

## §0 结论摘要

**最重要的发现不是「有哪些新因子」，而是「127 个键里有 70 个是永久全空的」。**

| 项 | 实测 |
|---|---|
| 四表键名并集 | 127（逐表 71/26/23/18，逐表和 138，去重 11） |
| 非空可用的非元数据键 | **54** |
| 全表 100% 为 null 的键 | **70**（逐表 41/9/17/4 = 71，`minority_interest` 在 balance 与 income 两表同名且均全空，去重后 70） |
| 与 29 因子列**按名字**的交集 | 1（`total_assets`） |
| 与 29 因子列**按概念**重复的可用键 | 13（§2.3 的 12 行） |
| 真正「既非空、又不可由 29 列推出」的键 | **29**，其中 2 个是营收水平量不作因子 ⇒ 候选池 **27**（§2.5） |
| 数据期 | 2016-03-31 ~ 2026-06-30，**42 个季度**；每年 Q1–Q3 完整，**Q4/年报结构性缺失**（详见 §1.1） |

**前 3 名新因子**（完整定义见 §3）：

1. **`sale_exp_ratio` 销售费用率** = `sale_expense_t / total_operating_revenue_t × 100`（单季）。29 列里**没有任何费用率**，是整类缺失的信息；覆盖率 96.6%（68,518/70,932，实测）。
2. **`cash_ratio` 货币资金/总资产** = `cash_equivalents_t / total_assets_t × 100`。29 列里**没有任何现金科目**；覆盖率 100%（71,284/71,289，实测），是困境/财务弹性类信号。
3. **`ap_days` 应付账款周转天数** = `91.25 × accounts_payable_t / operating_cost_t`（单季成本折 91.25 天）。29 列的 `ar_turnover`/`inventory_turnover` 所依赖的应收/存货在 pit 里全空，应付这一侧完全空缺；覆盖率 97.9%（69,432/70,932，要求 AP 与 operating_cost 同时可得，实测）。

> 原打算排第 1 的 `sq_rev_yoy`（单季营收同比）经复核**不算「新信息」**：它与 29 列的 YTD `revenue_growth` 在 Q1 上就是**同一个式子**（r=1.000，仅 2.1% 观测差 >1pp），Q2 r=0.957（原始）/0.865（winsorize），整体 Spearman 0.868（n=126,256，实测）；增量信息集中在 Q3（原始 r=0.535，93.7% 观测差 >1pp）。仍值得做（成本极低、是 SUE 的地基），但降为第 4 档。

**两个必须先知道的坑**（均为实测，不是推断）：
- `indicator.inc_*_annual` **不是年度增速，是环比（QoQ）**。用 pit 的营收逐季重算 QoQ 与之对拍，111,225 个观测的中位差 = 0.000000，p5/p95 = ±0.0046。照字面当「年化/年度」用会直接构造出一个反向因子。
- 所有 income / cash_flow 的金额都是**单季值**，不是年内累计。判据：同一 code-year 里 `Q3 营收 < Q2 营收` 的比例是 **47.8%**（20,011/41,846，实测；累计口径下该比例必须是 0）；另有 `eps_diluted(Q2) − eps_diluted(Q1) = pit eps(Q2)`，中位差 0（n=46,696）。

---

## §1 127 键全表

### §1.1 表的时点机制（实测，决定了所有因子能怎么用）

- `finance_pit` 是 EAV，43 个 `as_of` 快照（2016-03-31 ~ 2026-09-30，季末）。
- **每个 `as_of` 只装「截至该日已公告的最新一期」一个报告期**。例：`000001.SZ` 的 `as_of=2024-12-31` 装的是 `statDate=2024-09-30`；`statDate=2024-12-31` 只出现在 `as_of=2025-03-31` 里。
- 后果：**年报（12-31）只被「3 月底前就披露」的公司捕获**。各年 12-31 的覆盖只有 963~1,325 只，而 Q1/Q2/Q3 是 5,100+ 只。2022 年以来 Q4 组仅 4,253 个，Q1–Q3 有 71,289 个（**5.6%**）。
- 同一 `(code, statDate)` 可横跨两个 `as_of` 出现（晚披露时），但 `payload_hash` 只在 balance 表有 91 组多值（与主控给的上游加字段 schema drift 一致）；income/cash_flow/indicator **无修订**。
- 可用面板：42 个季度（2016Q1–2026Q2），每季 701~5,210 只，平均 3,580 只；2022 年后每季约 5,200 只。
- **对因子设计的直接影响**：所有「同季同比（t vs t−4）」类因子在 Q1–Q3 都能算，不受 Q4 缺失影响；所有「TTM / 四季合计」类因子在 94% 的观测上算不出来。§3 的候选全部按前者设计。

### §1.2 标度反解（两种独立算法，按表族）

不靠字段名，用两条独立路径：

**路径 A（内部恒等式）**
- balance：`total_liability + total_owner_equities ≈ total_assets`。2020 年后 104,609 组，`L/A` 中位 0.407、p99 0.961；`(L+E)/A` 与 1 的偏差：n=104,609，中位 0.0，p99 = 2.22e-16（=双精度浮点噪声）。⇒ 三者在同一标度。
- balance 极值核验：`total_assets` 最大 57.07 万亿元 = 工商银行 601398.SH 2026-06-30（外部：ICBC 总资产约 57 万亿元），**不是万元污染**；`L/A>3` 的 40 组全部是负净资产公司（如 000820.SZ 2020 年），是真实资不抵债。
- income：`(operating_revenue − operating_cost)/operating_revenue×100` 与 `fundamental_indicators.gross_margin` 在 Q1 上的差中位 **−0.000**（n=45,952）；同样 `net_profit/total_operating_revenue×100` 对 `net_margin` 差中位 −9.8e-7（n=46,085），`operating_profit/total_operating_revenue×100` 对 `operating_margin` 差中位 −8.0e-7（n=46,073）。⇒ 金额=元、比率=% ，且分母是 `total_operating_revenue`。
- cash_flow：`fundamental_indicators.cfo_to_assets × total_assets` 与 pit `net_operate_cash_flow` 在 Q1 上对拍，46,424 个观测中位差 **+454 元**（口径取 pit − 反算值；数值量级 1e8~1e10 元，差异来自比率只存 4 位小数）。这条同时**确证了已知实伤：`cfo_to_assets` 存的是小数不是 %**（000001.SZ 2016Q1：0.0221 × 2.681e12 = 59.25e9，pit = 59.27e9，实测；若按 % 解释会差 100 倍）。

**路径 B（跨源逐值对拍）**
- `total_assets`：pit 与 `fundamental_indicators.total_assets` 在同 code/statDate 上**逐元相等（≤1 元）147,949 / 150,183 = 98.5%**（全样本）；不等的是少数公司口径微调。
- `debt_to_asset`：`L/A×100` 与 fundamentals 的差中位 **2.4e-7**（n=150,115，全样本）。⇒ 元 + % 同时被两条路径锁定。
- `eps`：pit `eps` 是单季，fundamentals `eps_diluted` 是 YTD；Q2 差分对拍中位差 0（n=46,696，全样本）。

**结论**：balance/income/cash_flow 的所有金额 = **元**；indicator 的 roe/margin/growth = **%**；eps = **元/股**。未发现任何键存在万元/千元混写。

### §1.3 全表

> 覆盖 = 非空组数 / 该表去重报告期组数。p50 为「非零值绝对值」的中位数（最多 2 万样本）。「全空」= 全部 603,355 个组里该键 100% 为 `null`/`NaN`/空串。

| # | 表 | 键 | 中文含义 | 单位 | 存量/流量 | 覆盖(非空/组) | 首/末 statDate | p50(\|值\|) |
|---|----|----|----------|------|-----------|----------------|------------------|-------------|
| 1 | balance | `code` | 股票代码 | 文本 | 标识 | 100.0% | 2005-03-31 ~ 2026-06-30 | — |
| 2 | balance | `pubDate` | 公告日 | 日期 | 标识 | 100.0% | 2005-03-31 ~ 2026-06-30 | — |
| 3 | balance | `statDate` | 报告期 | 日期 | 标识 | 100.0% | 2005-03-31 ~ 2026-06-30 | — |
| 4 | balance | `total_assets` | 资产总计 | 元 | 存量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 79.32亿 |
| 5 | balance | `total_owner_equities` | 所有者权益合计 | 元 | 存量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 38.39亿 |
| 6 | balance | `total_liability` | 负债合计 | 元 | 存量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 36.36亿 |
| 7 | balance | `cash_equivalents` | 货币资金 | 元 | 存量 | 99.9% | 2005-03-31 ~ 2026-06-30 | 9.95亿 |
| 8 | balance | `fixed_assets` | 固定资产 | 元 | 存量 | 99.9% | 2005-03-31 ~ 2026-06-30 | 10.25亿 |
| 9 | balance | `salaries_payable` | 应付职工薪酬 | 元 | 存量 | 99.6% | 2005-03-31 ~ 2026-06-30 | 4301.26万 |
| 10 | balance | `intangible_assets` | 无形资产 | 元 | 存量 | 99.2% | 2005-06-30 ~ 2026-06-30 | 2.32亿 |
| 11 | balance | `total_current_assets` | 流动资产合计 | 元 | 存量 | 97.8% | 2005-03-31 ~ 2026-06-30 | 35.73亿 |
| 12 | balance | `total_current_liability` | 流动负债合计 | 元 | 存量 | 97.8% | 2005-03-31 ~ 2026-06-30 | 25.08亿 |
| 13 | balance | `total_non_current_assets` | 非流动资产合计 | 元 | 存量 | 97.8% | 2005-03-31 ~ 2026-06-30 | 30.44亿 |
| 14 | balance | `deferred_tax_assets` | 递延所得税资产 | 元 | 存量 | 97.0% | 2005-06-30 ~ 2026-06-30 | 5737.46万 |
| 15 | balance | `total_non_current_liability` | 非流动负债合计 | 元 | 存量 | 96.4% | 2005-03-31 ~ 2026-06-30 | 5.74亿 |
| 16 | balance | `other_current_assets` | 其他流动资产 | 元 | 存量 | 95.8% | 2005-03-31 ~ 2026-06-30 | 8414.38万 |
| 17 | balance | `accounts_payable` | 应付账款 | 元 | 存量 | 93.1% | 2005-03-31 ~ 2026-06-30 | 5.00亿 |
| 18 | balance | `other_non_current_assets` | 其他非流动资产 | 元 | 存量 | 80.5% | 2005-03-31 ~ 2026-06-30 | 6259.38万 |
| 19 | balance | `notes_payable` | 应付票据 | 元 | 存量 | 63.3% | 2005-06-30 ~ 2026-06-30 | 2.00亿 |
| 20 | balance | `investment_property` | 投资性房地产 | 元 | 存量 | 49.2% | 2007-03-31 ~ 2026-06-30 | 5488.95万 |
| 21 | balance | `dividend_payable` | 应付股利 | 元 | 存量 | 31.4% | 2005-03-31 ~ 2026-06-30 | 424.51万 |
| 22 | balance | `treasury_stock` | 库存股 | 元 | 存量 | 30.8% | 2009-09-30 ~ 2026-06-30 | 5673.80万 |
| 23 | balance | `interest_payable` | 应付利息 | 元 | 存量 | 28.3% | 2007-03-31 ~ 2026-06-30 | 241.28万 |
| 24 | balance | `other_non_current_financial_assets` | 其他非流动金融资产 | 元 | 存量 | 25.2% | 2018-06-30 ~ 2026-06-30 | 5402.65万 |
| 25 | balance | `contract_assets` | 合同资产 | 元 | 存量 | 23.3% | 2018-03-31 ~ 2026-06-30 | 4094.65万 |
| 26 | balance | `development_expenditure` | 开发支出 | 元 | 存量 | 21.1% | 2008-09-30 ~ 2026-06-30 | 2167.24万 |
| 27 | balance | `bonds_payable` | 应付债券 | 元 | 存量 | 18.9% | 2005-06-30 ~ 2026-06-30 | 9.98亿 |
| 28 | balance | `interest_receivable` | 应收利息 | 元 | 存量 | 16.8% | 2005-06-30 ~ 2026-06-30 | 236.78万 |
| 29 | balance | `dividend_receivable` | 应收股利 | 元 | 存量 | 10.8% | 2005-06-30 ~ 2026-06-30 | 813.49万 |
| 30 | balance | `reinsurance_receivables` | 应收分保账款 | 元 | 存量 | 1.0% | 2015-03-31 ~ 2026-03-31 | 4.59亿 |
| 31 | balance | `accounts_receivable` | 应收账款（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 32 | balance | `advance_receipts` | 预收款项（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 33 | balance | `capital_reserve` | 资本公积（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 34 | balance | `construction_in_progress` | 在建工程（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 35 | balance | `contract_liabilities` | 合同负债（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 36 | balance | `deferred_income` | 递延收益（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 37 | balance | `deferred_tax_liabilities` | 递延所得税负债（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 38 | balance | `derivative_financial_assets` | 衍生金融资产（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 39 | balance | `derivative_financial_liabilities` | 衍生金融负债（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 40 | balance | `estimated_liability` | 预计负债（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 41 | balance | `goodwill` | 商誉（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 42 | balance | `inventory` | 存货（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 43 | balance | `long_term_deferred_expenses` | 长期待摊费用（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 44 | balance | `long_term_equity_investment` | 长期股权投资（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 45 | balance | `long_term_loan` | 长期借款（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 46 | balance | `long_term_payable` | 长期应付款（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 47 | balance | `minority_interest` | 少数股东权益（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 48 | balance | `non_current_asset_due_within_one_year` | 一年内到期的非流动资产（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 49 | balance | `non_current_debt_investment` | 债权投资（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 50 | balance | `other_current_liabilities` | 其他流动负债（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 51 | balance | `other_non_current_equity_investment` | 其他权益工具投资（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 52 | balance | `other_non_current_liabilities` | 其他非流动负债（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 53 | balance | `other_non_current_receivables` | 其他非流动应收款（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 54 | balance | `other_payables` | 其他应付款（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 55 | balance | `other_receivables` | 其他应收款（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 56 | balance | `owners_equity_including_minority_interest` | 所有者权益合计(含少数股东)（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 57 | balance | `paid_in_capital` | 实收资本(股本)（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 58 | balance | `premium_receivables` | 应收保费（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 59 | balance | `prepayments` | 预付款项（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 60 | balance | `reinsurance_contract_reserve_receivables` | 应收分保合同准备金（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 61 | balance | `settlement_provisions` | 结算备付金（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 62 | balance | `short_term_loan` | 短期借款（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 63 | balance | `statutory_welfare_reserve` | 法定盈余公积（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 64 | balance | `sub_receivables` | 应收分保款（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 65 | balance | `surplus_reserve` | 盈余公积（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 66 | balance | `taxes_payable` | 应交税费（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 67 | balance | `total_liability_and_owner_equities` | 负债和所有者权益总计（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 68 | balance | `trading_financial_assets` | 交易性金融资产（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 69 | balance | `trading_financial_liabilities` | 交易性金融负债（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 70 | balance | `undistributed_profit` | 未分配利润（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 71 | balance | `using_assets` | 使用权资产（全空） | 元 | 存量 | 0.0% | — ~ — | — |
| 72 | income+indicator | `operating_profit` | 营业利润 (income/indicator 两表同名不同口径) | 元 | 单季流量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 7764.27万 |
| 73 | income | `total_profit` | 利润总额 | 元 | 单季流量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 7982.83万 |
| 74 | income | `np_parent_company_owners` | 归母净利润 | 元 | 单季流量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 6186.88万 |
| 75 | income | `net_profit` | 净利润(含少数股东) | 元 | 单季流量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 6713.15万 |
| 76 | income | `total_operating_revenue` | 营业总收入 | 元 | 单季流量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 8.75亿 |
| 77 | income | `total_operating_cost` | 营业总成本 | 元 | 单季流量 | 99.9% | 2005-03-31 ~ 2026-06-30 | 8.00亿 |
| 78 | income | `operating_revenue` | 营业收入 | 元 | 单季流量 | 99.9% | 2005-03-31 ~ 2026-06-30 | 8.62亿 |
| 79 | income | `financial_expense` | 财务费用 | 元 | 单季流量 | 97.7% | 2005-03-31 ~ 2026-06-30 | 1345.75万 |
| 80 | income | `operating_cost` | 营业成本 | 元 | 单季流量 | 97.6% | 2005-03-31 ~ 2026-06-30 | 6.17亿 |
| 81 | income | `sale_expense` | 销售费用 | 元 | 单季流量 | 96.0% | 2005-03-31 ~ 2026-06-30 | 2574.94万 |
| 82 | income | `non_operating_expense` | 营业外支出 | 元 | 单季流量 | 94.6% | 2005-03-31 ~ 2026-06-30 | 71.64万 |
| 83 | income | `investment_income` | 投资收益 | 元 | 单季流量 | 87.3% | 2005-03-31 ~ 2026-06-30 | 521.81万 |
| 84 | income | `asset_impairment_loss` | 资产减值损失(正=损失) | 元 | 单季流量 | 78.7% | 2007-03-31 ~ 2026-06-30 | 508.15万 |
| 85 | income | `exchange_income` | 汇兑收益 | 元 | 单季流量 | 3.2% | 2014-09-30 ~ 2026-06-30 | 434.35万 |
| 86 | income | `deduct_minority_profit` | 扣减少数股东损益（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 87 | income | `deduct_parent_net_profit` | 扣减归母净利润（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 88 | income | `income_tax` | 所得税费用（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 89 | income | `management_expense` | 管理费用（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 90 | income | `non_operating_income` | 营业外收入（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 91 | income | `operating_tax` | 税金及附加（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 92 | income | `research_expense` | 研发费用（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 93 | income | `unconfirmed_investment_loss` | 未确认投资损失（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 94 | cash_flow | `net_operate_cash_flow` | 经营活动现金流量净额 | 元 | 单季流量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 1.38亿 |
| 95 | cash_flow | `net_invest_cash_flow` | 投资活动现金流量净额 | 元 | 单季流量 | 99.6% | 2005-06-30 ~ 2026-06-30 | 8532.56万 |
| 96 | cash_flow | `net_finance_cash_flow` | 筹资活动现金流量净额 | 元 | 单季流量 | 95.8% | 2005-03-31 ~ 2026-06-30 | 1.21亿 |
| 97 | cash_flow | `absorb_investment` | 吸收投资收到的现金（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 98 | cash_flow | `begin_cash_balance` | 期初现金及现金等价物余额（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 99 | cash_flow | `buy_construct_long_term_assets` | 购建长期资产支付的现金（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 100 | cash_flow | `cash_and_equivalents_increase` | 现金及现金等价物净增加额（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 101 | cash_flow | `cash_dividend_internal` | 分配股利利润或偿付利息支付的现金（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 102 | cash_flow | `cash_received_borrower` | 客户贷款及垫款净增加额(推断)（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 103 | cash_flow | `dispose_long_term_assets` | 处置长期资产收回的现金净额（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 104 | cash_flow | `end_cash_balance` | 期末现金及现金等价物余额（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 105 | cash_flow | `exchange_rate_effect` | 汇率变动对现金的影响（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 106 | cash_flow | `net_finance_cash_inflows` | 筹资活动现金流入小计（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 107 | cash_flow | `net_finance_cash_outflows` | 筹资活动现金流出小计（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 108 | cash_flow | `net_invest_cash_inflows` | 投资活动现金流入小计（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 109 | cash_flow | `net_invest_cash_outflows` | 投资活动现金流出小计（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 110 | cash_flow | `net_operate_cash_inflows` | 经营活动现金流入小计（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 111 | cash_flow | `net_operate_cash_outflows` | 经营活动现金流出小计（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 112 | cash_flow | `sale_goods_services` | 销售商品提供劳务收到的现金（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 113 | cash_flow | `sub_loan_received` | 保户质押贷款净增加额(推断)（全空） | 元 | 单季流量 | 0.0% | — ~ — | — |
| 114 | indicator | `roe` | 净资产收益率(单季) | % | 单季比率 | 100.0% | 2005-03-31 ~ 2026-06-30 | 1.91 |
| 115 | indicator | `adjusted_profit` | 扣非净利润(单季) | 元 | 单季流量 | 100.0% | 2005-03-31 ~ 2026-06-30 | 5487.30万 |
| 116 | indicator | `net_profit_to_total_revenue` | 净利润/营业总收入(单季) | % | 单季比率 | 99.9% | 2005-03-31 ~ 2026-06-30 | 8.2 |
| 117 | indicator | `net_profit_margin` | 销售净利率(单季) | % | 单季比率 | 99.9% | 2005-03-31 ~ 2026-06-30 | 8.24 |
| 118 | indicator | `eps` | 每股收益(单季) | 元/股 | 单季流量 | 99.6% | 2005-03-31 ~ 2026-06-30 | 0.0729 |
| 119 | indicator | `inc_net_profit_annual` | 净利润环比增速(QoQ,名字误导) | % | 单季比率 | 99.4% | 2005-03-31 ~ 2026-06-30 | 66.1 |
| 120 | indicator | `inc_revenue_annual` | 营收环比增速(QoQ,名字误导) | % | 单季比率 | 99.3% | 2005-03-31 ~ 2026-06-30 | 18.3 |
| 121 | indicator | `inc_net_profit_year_on_year` | 归母净利润单季同比 | % | 单季比率 | 98.8% | 2005-03-31 ~ 2026-06-30 | 53.5 |
| 122 | indicator | `inc_revenue_year_on_year` | 营收单季同比 | % | 单季比率 | 98.6% | 2005-03-31 ~ 2026-06-30 | 18.3 |
| 123 | indicator | `gross_profit_margin` | 毛利率(单季) | % | 单季比率 | 97.7% | 2005-03-31 ~ 2026-06-30 | 21.6 |
| 124 | indicator | `adjusted_profit_to_total_profit` | 扣非净利润/利润总额（全空） | % | 单季比率 | 0.0% | — ~ — | — |
| 125 | indicator | `adjusted_profit_to_total_revenue` | 扣非净利润/营业总收入（全空） | % | 单季比率 | 0.0% | — ~ — | — |
| 126 | indicator | `net_profit_to_total_profit` | 净利润/利润总额（全空） | % | 单季比率 | 0.0% | — ~ — | — |
| 127 | indicator | `operating_profit_to_total_profit` | 营业利润/利润总额（全空） | % | 单季比率 | 0.0% | — ~ — | — |

### §1.4 全空键明细（并集 70 个；逐表计数 41+9+17+4 = 71，因 `minority_interest` 跨表重复）

- **balance（41）**：`accounts_receivable`、`inventory`、`goodwill`、`prepayments`、`other_receivables`、`construction_in_progress`、`short_term_loan`、`long_term_loan`、`taxes_payable`、`paid_in_capital`、`capital_reserve`、`surplus_reserve`、`undistributed_profit`、`deferred_tax_liabilities`、`trading_financial_assets`、`trading_financial_liabilities`、`derivative_financial_assets`、`derivative_financial_liabilities`、`long_term_equity_investment`、`other_non_current_equity_investment`、`non_current_debt_investment`、`using_assets`、`contract_liabilities`、`advance_receipts`、`estimated_liability`、`deferred_income`、`long_term_deferred_expenses`、`long_term_payable`、`other_payables`、`other_current_liabilities`、`other_non_current_liabilities`、`settlement_provisions`、`sub_receivables`、`premium_receivables`、`reinsurance_contract_reserve_receivables`、`statutory_welfare_reserve`、`owners_equity_including_minority_interest`、`total_liability_and_owner_equities`、`non_current_asset_due_within_one_year`、`other_non_current_receivables`、`minority_interest`（与 income 表同名，两处均全空）。
- **income（9）**：`management_expense`、`research_expense`、`income_tax`、`operating_tax`、`non_operating_income`、`minority_interest`、`deduct_minority_profit`、`deduct_parent_net_profit`、`unconfirmed_investment_loss`。
- **cash_flow（17）**：`net_operate_cash_inflows`、`net_operate_cash_outflows`、`net_invest_cash_inflows`、`net_invest_cash_outflows`、`net_finance_cash_inflows`、`net_finance_cash_outflows`、`sale_goods_services`、`buy_construct_long_term_assets`、`dispose_long_term_assets`、`absorb_investment`、`cash_dividend_internal`、`begin_cash_balance`、`end_cash_balance`、`cash_and_equivalents_increase`、`exchange_rate_effect`、`sub_loan_received`、`cash_received_borrower`。
- **indicator（4）**：`operating_profit_to_total_profit`、`net_profit_to_total_profit`、`adjusted_profit_to_total_profit`、`adjusted_profit_to_total_revenue`。

> 注：上列按「100% 全空」口径统计（census 实测 nonnull=0）。这意味着 **存货、应收账款、商誉、管理费用、研发费用、所得税、短期/长期借款、经营现金流明细** 这些最经典的因子原料，在本表中**一格都没有**。想做应收账款周转、存货周转、应计利润、商誉减值，`finance_pit` 无法交付；仓里另有 `ths_*_statements` 三张表可能是替代源，本次未评估（见 §5）。

---

## §2 与 29 因子列的差集与剔除

### §2.1 29 列清单（实测，`PRAGMA table_info(fundamental_indicators)`）

`roe_avg, roe_weighted, gross_margin, net_margin, operating_margin, roa, capital_remuneration, asset_remuneration, revenue_growth, profit_growth, equity_growth, asset_growth, ar_turnover, inventory_turnover, total_asset_turnover, current_ratio, quick_ratio, debt_to_asset, equity_ratio, cfo_to_sales, cfo_to_np, cfo_to_assets, eps_diluted, bvps, ocfps, capex_ps, total_assets, main_biz_profit, deducted_net_profit`（+ `code`, `report_date`, `pub_date`）。

注意：`ar_turnover`/`inventory_turnover`/`quick_ratio` 在 29 列里名字存在，但 2016-03-31 的 000001 样例行里是 `None`；按主控口径它们仍算「已有列」。**它们依赖的 `accounts_receivable`/`inventory` 在 pit 里全空，所以这两类因子无论从哪边都做不了。**

### §2.2 名字差集 = 126（与主控一致），但其中 70 个是全空

按名字，pit 127 键 − 29 列 = 126（唯交集 `total_assets`）。但可用性上要再砍：

| 类别 | 数量 | 处置 |
|---|---|---|
| 元数据 `code/statDate/pubDate` | 3 | 非因子 |
| 全空键 | 70 | **剔除（无数据）** |
| 非空键 | 54 | 逐个判「可否由 29 列构造性推出」 |
| ├ 构造性重复 | 13 | 剔除 |
| ├ 覆盖率不足 | 12 | 剔除（给数） |
| └ 覆盖率足够且非重复 | **29**（27 + 2 个营收水平量） | 27 个进入候选池 |

### §2.3 构造性重复（12 行 = 13 个键；用 29 列能推出，或概念就是同一件事）

| pit 键 | 可由什么推出 | 实测依据 |
|---|---|---|
| `total_assets` | 就是 29 列的同名列 | 逐元相等 98.5%（147,949/150,183） |
| `total_liability` | `total_assets × debt_to_asset / 100` | 反算差中位 2.4e-7（n=150,115） |
| `total_owner_equities` | `total_assets − total_liability` | A=L+E 恒等式 |
| `operating_cost` | `revenue × (1 − gross_margin/100)` | 毛利率公式对拍 diff 0.000 |
| `net_profit` | `roa × 平均总资产` 的近似；且 `net_margin × revenue` | 近似（未逐值验证） |
| `operating_profit` | `operating_margin × revenue`（29 列已有该比率） | Q1 度量对拍 diff −8e-7 |
| `indicator.roe` | `roe_avg` / `roe_weighted` | 概念同，单季 vs YTD 口径差 |
| `indicator.adjusted_profit` | `deducted_net_profit` | 000001 2016Q1 两者 = 6.075e9 |
| `net_profit_to_total_revenue` / `net_profit_margin` | `net_margin` | Q1 对拍 diff −9.8e-7（n=46,085） |
| `eps` | `eps_diluted` 的单季差分 | 差分中位 0（n=46,696） |
| `gross_profit_margin` | `gross_margin` | Q1 对拍 diff 0.000 |
| `net_operate_cash_flow` | `cfo_to_assets × total_assets`（或 cfo_to_sales × revenue） | 中位差 +454 元（n=46,424） |

补充：
- `total_operating_revenue` / `operating_revenue` 的**绝对水平**不在 29 列里，但 29 列已有 `revenue_growth`；单独造「营收规模」因子无 alpha 意义（规模因子用市值即可），故不作为候选，**但它的单季同比是候选 F1**。
- `indicator.inc_*_year_on_year` 与 29 列的 `profit_growth`/`revenue_growth` **概念同、口径不同**（单季 vs YTD）。实测 `inc_revenue_year_on_year` vs `revenue_growth`：n=141,380，winsorize(1/99) 后 r=0.841，63.7% 观测差 >1pp（原始 r 仅 0.094，被极端值主导，不可用）⇒ 按「新口径」而非「新信息」保留，文档里必须标明这一点。

### §2.4 覆盖率不足而剔除（给数，均为 2022 年以来 Q1–Q3 口径）

按「全期覆盖 <50%」剔除 11 个，另加 1 个临界键（`investment_property`，全期 49.2% / 近三年 51.1%）共 12 个：

| 键 | 全期覆盖 | 近三年覆盖(Q1–Q3) | 说明 |
|---|---|---|---|
| `reinsurance_receivables` | 1.0% | — | 仅保险 |
| `exchange_income` | 3.2% | — | 只有金融/外贸公司 |
| `interest_receivable` | 16.8% | 7.5% | 新准则后基本停用 |
| `dividend_receivable` | 10.8% | — | 只有持股收息的公司 |
| `bonds_payable` | 18.9% | 17.2% | 只有发债主体 |
| `development_expenditure` | 21.1% | 20.3% | 只有资本化研发的公司 |
| `contract_assets` | 23.3% | 37.1% | 2018 新准则，且偏建筑/工程 |
| `other_non_current_financial_assets` | 25.2% | — | 2018 后新增科目 |
| `interest_payable` | 28.3% | 9.6% | 新准则后并入其他应付款，2018 后急降 |
| `treasury_stock` | 30.8% | 39.5% | 只有回购公司 |
| `dividend_payable` | 31.4% | 28.3% | 时点性极强 |
| `investment_property` | 49.2% | 51.1% | 临界，可用但样本腰斩 |

### §2.5 进入候选池的 27 个键（另有 2 个营收水平量不作因子）

**balance（13）**：`cash_equivalents, fixed_assets, intangible_assets, total_current_assets, total_current_liability, total_non_current_assets, total_non_current_liability, accounts_payable, deferred_tax_assets, salaries_payable, other_current_assets, other_non_current_assets, notes_payable`
**income（10）**：`total_profit, np_parent_company_owners, total_operating_cost, financial_expense, sale_expense, non_operating_expense, investment_income, asset_impairment_loss` + 2 个营收水平量 `total_operating_revenue, operating_revenue`（不作因子）
**cash_flow（2）**：`net_invest_cash_flow, net_finance_cash_flow`
**indicator（4，均为口径新品）**：`inc_net_profit_year_on_year, inc_revenue_year_on_year, inc_net_profit_annual, inc_revenue_annual`

合计 27 个候选池键 + 2 个营收水平量。注：`total_operating_cost` 是「营业总成本」聚合值（含税金/费用），29 列推不出，但单独作因子价值低，只作为 F5/F6 的分母备选。

---

## §3 新因子候选（13 个）

统一的实现约定（所有候选共用）：
- 面板键 = `(code 去后缀, statDate)`；去重（同一报告期可能出现在两个 `as_of`，payload 相同）。
- 「单季」= 本表原值，**不要再做 YTD 差分**。
- 极值：先按 `|x|` 的 1%/99% winsorize，再行业中性化（除非注明「不需要」）。
- 分母保护：分母 ≤0 或 < 1e6 元 → 置空，不要用 0 填。
- 行业中性化依据：`stocks.industry_sw_l1`（申万一级 32 类；2026-03-31 有 5,191/5,204 只有行业）。⚠ 这是**当前**分类的单快照，历史时点用同一分类（见 §5）。

### F1 `sq_rev_yoy` — 单季营收同比
- **经济含义**：剔除 YTD 平滑后的营收动量；季度级别的需求拐点比半年报更早可见。
- **定义**：`100 × (TR_t / TR_{t−4} − 1)`，`TR = total_operating_revenue`（单季），`t−4` = 上年同季。
- **新不新（复核后）**：29 列的 `revenue_growth` 是 **YTD 累计同比**。实测（n=126,256）：Q1 两者**完全同式**（r=1.000，仅 2.1% 观测差 >1pp，差异来自 fundamentals 的营收口径微调）；Q2 原始 r=0.957 / winsorize 0.865，91.5% 差 >1pp；Q3 原始 r=0.535 / winsorize 0.777，93.7% 差 >1pp；整体 pooled r=0.952、winsorize 0.877、Spearman 0.868。⇒ **不是新信息类别，只是 Q3 的动量刷新**；若只做 Q1，它与 `revenue_growth` 等价。
- **口径陷阱**：① `TR_{t−4} ≤ 0` 或缺失 → 置空；② 用 `operating_revenue` 会漏掉其他业务收入，跨行业不一致，**统一用 `total_operating_revenue`**；③ Q4 观测需要上年 Q4，94% 缺失 → Q4 基本不可用；④ 极值（重组/并表）winsorize。
- **样本**：2016Q1–2026Q2，42 季；2022 年后约 69,000 组（每期约 5,200 只），每年 3 个可用季度。
- **行业标准化**：**需要**（成长股/周期股增速系统性不同）。

### F2 `sq_np_yoy` — 单季归母净利同比
- **经济含义**：盈利动量/盈利意外的基础版。
- **定义**：`100 × (PA_t − PA_{t−4}) / |PA_{t−4}|`，`PA = np_parent_company_owners`（单季）。当 `PA_{t−4} ≤ 0` → 置空（负基数下「同比」无经济意义）。
- **替代稳健式**（建议同时算一版）：`100 × (PA_t − PA_{t−4}) / total_assets_t`，即「资产标准化利润变化」，无符号爆炸问题，可覆盖负基数子集。
- **口径陷阱**：① 分母为负/近零；② 与 `profit_growth`（YTD）概念重叠但口径不同；③ 与 `indicator.inc_net_profit_year_on_year` 高度重复（后者就是该式的现成字段），若已用后者则不必重复造。
- **样本**：同 F1，约 5,100 只/期。
- **行业标准化**：需要（同 F1）。

### F3 `sale_exp_ratio` — 销售费用率
- **经济含义**：销售效率/渠道成本/品牌护城河；费用率抬升常领先于毛利率见顶。29 列里**没有任何费用率**。
- **定义**：`100 × sale_expense_t / total_operating_revenue_t`（单季）。
- **口径陷阱**：① 银行/保险**不披露销售费用 → NaN**，必须剔除金融或强制行业内中性化；② 营收极小值放大会炸，先 winsorize；③ 单季费用有季节性（Q1 高），跨时点比较要用同季或行业中位。
- **样本**：2022 年后 68,518/70,932 Q1–Q3 组（96.6%）。
- **行业标准化**：**强需要**。实测（2022 年以来 Q1–Q3，各行业中位数，仅计 n≥30 的行业）从有色金属 0.35% 到医药生物 18.60%，跨行业差 18.25pp。

### F4 `fin_exp_ratio` — 财务费用率（利息负担）
- **经济含义**：净财务成本对利润的侵蚀；负值 = 净利息收入（现金充裕）。
- **定义**：`100 × financial_expense_t / total_operating_revenue_t`（**保留符号**）。
- **口径陷阱**：① 符号本身有经济含义，**禁止取绝对值**；② 金融业 NaN；③ 地产/建筑杠杆天然高，必须行业内中性化；④ 5%–95% 分位 −3.95% ~ +8.70%（n=69,432），尾部需 winsorize。
- **样本**：98.0% Q1–Q3。
- **行业标准化**：需要（房地产 5.4% vs 食品饮料 −0.1%）。

### F5 `inv_income_dep` — 投资收益依赖度
- **经济含义**：利润中来自非核心、低持续性的投资收益占比；高依赖 = 盈余质量差。A 股「扣非」异象的连续化版本。
- **定义**：`100 × investment_income_t / |total_profit_t|`，要求 `|total_profit_t| > 0.01 × total_assets_t`。
- **口径陷阱**：① `total_profit≈0` 爆炸 → 用资产下限门槛；② `investment_income` 可正可负（联营亏损）；③ 缺失 10.1% —— 若按 0 处理必须打 `imputed` 标记，不要静默填 0。
- **样本**：63,746/70,932（89.9%）Q1–Q3。
- **行业标准化**：**强需要**（非银金融 63.91% vs 食品饮料 1.26%，n=62,723）。

### F6 `nonop_dep` — 营业外依赖度
- **经济含义**：政府补助/处置损益等非经营性项目占比，盈余质量。
- **定义**：`100 × (total_profit_t − operating_profit_t) / |total_profit_t|`，同样的分母门槛。
- **口径陷阱**：① 金融业该式≈0，无区分度，**应剔除金融**；② 与 F5 有重叠但不相同（F5 是投资收益，F6 是营业外收支）；③ 分母符号。
- **样本**：100%。
- **行业标准化**：中等（中位 −0.03%，16.3% 观测 |值|>5%，n=69,665）。

### F7 `cash_ratio` — 货币资金/总资产
- **经济含义**：流动性/财务弹性/困境风险；现金充裕的公司在冲击中更抗跌。
- **定义**：`100 × cash_equivalents_t / total_assets_t`（点存量）。
- **口径陷阱**：① 银行/保险的「货币资金」含存放央行/拆借，与制造业不可比 → **剔除金融或行业内中性化**；② 强季节性（年末回款）。
- **样本**：100%（71,284/71,289）。
- **行业标准化**：**强需要**（银行 6.04% vs 非银金融 20.46%，差 14.42pp）。

### F8 `wc_ratio` — 净营运资本/总资产
- **经济含义**：短期偿债缓冲与经营周期；负值=营运资本赤字。
- **定义**：`100 × (total_current_assets_t − total_current_liability_t) / total_assets_t`。
- **口径陷阱**：① 银行/非银不披露流动/非流动划分 → NaN 1.9%；② 负值普遍（p5 −16.2%，p50 26.4%，p95 69.5%，n=69,917，实测）；③ 与 29 列的 `current_ratio` **不是同一信息**——给定比率无法反解分子分母之差。
- **样本**：98.1%。
- **行业标准化**：**强需要**（国防军工 43.77% vs 煤炭 −3.84%）。

### F9 `ap_days` — 应付账款周转天数
- **经济含义**：占用上游资金的能力；拉长既可能是议价力，也可能是支付困难（困境前兆）。
- **定义**：`91.25 × accounts_payable_t / operating_cost_t`（单季成本折 91.25 天）。
- **口径陷阱**：① `operating_cost` 对金融为 NaN；② 单季成本有季节性，跨期比较用同季；③ AP 缺失 1.9%；④ 用 `total_operating_cost` 会混入费用，口径不干净，**用 `operating_cost`**。
- **样本**：97.9%（69,432/70,932 Q1–Q3，AP 与 operating_cost 同时可得的组）。
- **行业标准化**：**强需要**（AP/资产：建筑装饰 22.38% vs 非银金融 0.27%）。

### F10 `intang_ratio` — 无形资产/总资产
- **经济含义**：资产质量与摊销/减值压力；重资产特许权/土地占比。
- **定义**：`100 × intangible_assets_t / total_assets_t`。
- **口径陷阱**：① 中国报表「无形资产」大量是**土地使用权**（公用事业/地产），不是技术资产 → 必须行业内中性化；② `goodwill` 全空，**做不了纯商誉因子**；③ `development_expenditure` 只 20.3%，不要合并进主式。
- **样本**：99.5%。
- **行业标准化**：**强需要**（煤炭 12.32% vs 银行 0.05%）。

### F11 `icf_ratio` — 投资活动现金流/总资产
- **经济含义**：资本开支/扩张强度，过度投资的代理。
- **定义**：`100 × net_invest_cash_flow_t / total_assets_t`（负=净流出）。
- **口径陷阱**：① 单季极不平滑（并购、理财到期会剧烈摆动）；② 金融业的投资现金流主要是证券投资 → 剔除金融；③ 与 `asset_growth` 重叠但不同（后者是存量增速）。
- **样本**：99.8%。
- **行业标准化**：需要。

### F12 `ncf_ratio` — 筹资活动现金流/总资产
- **经济含义**：外部融资依赖度；持续为正 = 靠外部输血，隐含摊薄/债务风险。
- **定义**：`100 × net_finance_cash_flow_t / total_assets_t`。
- **口径陷阱**：① 分红与借款混在同一净额；② 季节性（Q1 借款高峰）；③ 96.8% 覆盖，缺失偏金融。
- **样本**：96.8%。
- **行业标准化**：需要。

### F13 `sue` — 标准化预期外盈余
- **经济含义**：PEAD（盈余公告后漂移）的经典载体。
- **定义**：`SUE_t = (EPS_t − EPS_{t−4}) / σ_t`，`σ_t = std(EPS_{t−4k} − EPS_{t−8−4k}, k=0..3)`（至少 3 个同季差分，`σ < 0.01 元` 时置空）。`EPS` 取 `indicator.eps`（单季，元/股）。
- **口径陷阱**：① 需要 t−16 起的历史 → **最早约 2020Q1**；② 亏损公司差分符号含义弱；③ Q4 观测的 t−4 常缺失；④ 分母过小 → winsorize。
- **样本**（实测，2026-03-31）：5 点口径（t、t−4…t−16 五期 eps 全可得）4,500 只，其中 σ≥0.01 的 4,180 只；4 点口径（3 个差分）4,813 只。
- **行业标准化**：横截面 winsorize + 行业内排序（非强制但建议）。
- **成本**：中（需按 code 排序做 4 季/8 季移位）。

---

## §4 排序与前 3 名

### §4.1 排序（实现成本 / 预期价值）

| 排名 | 因子 | 实现成本 | 覆盖率 | 与 29 列的新信息 | 预期价值（先验，未回测） |
|---|---|---|---|---|---|
| 1 | F3 `sale_exp_ratio` | 极低（单比值） | 96.6% | **高**（29 列无任何费用率） | 高（效率/护城河） |
| 2 | F7 `cash_ratio` | 极低（单比值） | 100% | 高（29 列无现金科目） | 中高（质量/困境） |
| 3 | F9 `ap_days` | 极低（单比值） | 97.9% | **高**（应收/存货全空，应付侧无替代） | 中（营运资本/议价力） |
| 4 | F1 `sq_rev_yoy` | 极低（单键 + 4 季移位） | 96%+ | **低**（Q1 与 `revenue_growth` 同式；整体 Spearman 0.868） | 中（只在 Q3 有增量） |
| 5 | F2 `sq_np_yoy` | 低（同 F1） | 96%+ | 中（已有 profit_growth / inc_*_yoy） | 中高但重复度高 |
| 6 | F8 `wc_ratio` | 低 | 98.1% | 中（与 current_ratio 相关） | 中 |
| 7 | F5 `inv_income_dep` | 低 | 89.9% | 高 | 中（盈余质量） |
| 8 | F11 `icf_ratio` | 低 | 99.8% | 中高 | 中 |
| 9 | F4 `fin_exp_ratio` | 低 | 98% | 中（杠杆已在 29 列） | 中低 |
| 10 | F10 `intang_ratio` | 低 | 99.5% | 中 | 中低 |
| 11 | F12 `ncf_ratio` | 低 | 96.8% | 中高 | 中低 |
| 12 | F13 `sue` | 中 | ~80%（4,180/5,204） | 高 | 高但成本高 |
| 13 | F6 `nonop_dep` | 低 | 100% | 中 | 低（与 F5 重叠，且金融业该式≈0） |

### §4.2 前 3 名及理由

1. **F3 销售费用率**：29 列完全空白的一整类信息，覆盖率 96.6%（68,518/70,932，实测），单比值实现；A 股「费用率改善 → 利润率抬升」的传导比利润本身更平滑。行业离散度已被实测（有色金属 0.35% ↔ 医药生物 18.60%），必须中性化，但这恰好说明它是有效截面变量。
2. **F7 货币资金/总资产**：100% 覆盖（71,284/71,289，实测）、零口径争议（只要剔除/中性化金融）、与 29 列无交集；是少见的「便宜且干净」的质量因子。
3. **F9 应付账款周转天数**：29 列的 `ar_turnover`/`inventory_turnover` 依赖的应收/存货在 pit 里全空，应付侧没有任何替代列；覆盖率 97.9%（69,432/70,932，实测），单比值实现。行业离散度最大的一类（AP/资产：建筑装饰 22.38% ↔ 非银金融 0.27%）。

### §4.3 为什么不是别的

- **不是 F1 单季营收同比**（原第 1，复核后降为第 4）：与 29 列的 `revenue_growth` 在 Q1 是**同一个式子**（r=1.000，2.1% 观测差 >1pp），Q2 r=0.865（winsorize），整体 Spearman 0.868。它的增量只集中在 Q3（原始 r=0.535、93.7% 差 >1pp）。成本虽最低，但「新信息」这一条不成立，不能占前 3。
- **不是 F2**：与 29 列的 `profit_growth` 及 indicator 的 `inc_net_profit_year_on_year` 概念重复度过高；且负基数处理更麻烦。
- **不是 F4 财务费用率**：29 列已有 `debt_to_asset`，杠杆信息大半被覆盖；且金融/地产的口径断层最严重（房地产 p50 5.4% vs 食品饮料 −0.1%）。
- **不是 F8 营运资本**：与 `current_ratio` 相关，且银行整段缺失，边际价值低于 F7。
- **不是 F13 SUE**：先验价值高，但需要 4–8 季移位、样本从 2020 才开始、亏损公司处理复杂——**成本/价值比不如前 3**，建议作为第二批。
- **不是 F10 无形资产**：中国报表的无形资产大量是土地使用权（煤炭 12.32% vs 银行 0.05%，实测），行业中性化后剩余信号弱。
- **明确排除**：`asset_impairment_loss`（资产减值）本来是最有 A 股特色的候选，但**减值集中在年报，而 Q4 覆盖率只有 5.6%**，主信号恰好落在缺失区，故不入候选。

---

## §5 我没做的 / 判不了的

1. **没有跑任何回测、IC、分层测试**。§3/§4 里所有「预期价值」都是先验判断（**推断**），没有任何实测 alpha 证据。前 3 名只保证「可算、干净、与现有列不同」，不保证赚钱。
2. **没有验证 Q4 缺失是否可回补**。我只测到「每个 as_of 只装一期、年报只在 3 月底前的快照里」这个机制（实测），没有去查上游是否支持按报告期重取；也没有用 `fundamental_indicators`（它有完整 Q4）去反推单季 Q4——`fundamental_indicators` 只有比率和 `deducted_net_profit`/`main_biz_profit` 两个水平量，**不足以反推大多数科目的 Q4 单季值**（推断）。
3. **`inc_*_annual = QoQ` 的结论是强实测但非全样本**：用 111,225 条可算 QoQ（需要上一季度；Q1 的环比需要上年 Q4，而 Q4 结构性缺失，所以 Q1 样本大幅缩水）对拍，中位差 0、p5/p95 ±0.0046；没有逐条验证每一条。
4. **70 个全空键没有去别的接口确认「上游是否真的没有」**。我只能说「在这 43 个快照的 payload 里 100% 是 null」（实测），不能断言上游不存在该字段（判不了）。
5. **没有评估替代数据源**：仓里 `ths_balance_sheets`（56,356 行）、`ths_income_statements`（46,819 行）、`ths_cash_flow_statements` 可能补上存货/应收/商誉/管理费用，本次按任务范围未读、未比对覆盖率。
6. **行业中性化用的是当前行业分类单快照**（`stocks.industry_sw_l1`，32 类，2026-03-31 覆盖 5,191/5,204）。历史时点没有分类快照，回测会有轻微前视/错分（推断）；`stocks` 里 1,909/8,663 条行业为空（含退市），已退市股在历史横截面上会丢行业。
7. **没有做股票池清洗**：未剔除 ST、未剔除上市不足 N 期、未处理停牌；`stocks.is_st` 存在但本次未用。
8. **`total_assets` 98.5% 逐元相等的另外 1.5% 没有逐个归因**（000016.SZ、000020.SZ、000038.SZ 等是小幅口径差异，实测样本），不能说「全部一致」。
9. **没有验证 `payload_hash` 91 组多值对因子计算的影响**（只确认了它们全部在 balance 表；实测）。由于我按 `(code, statDate)` 取任意一行，这 91 组里若新旧 payload 字段集不同，可能有个别键的覆盖被我高估/低估（判不了，量级 91/153,301）。
10. **没有检查 2016 年以前那 28 个稀疏 statDate**（2005–2015，仅 1–8 只股票）的可用性；本文所有样本量口径按 2016Q1 起算。
11. **旧版「相关 0.289 / 60.9%」已作废并替换（更正记录）**。复核时用正确的 t−4 重算（n=126,256），得到 pooled Pearson 0.952 / winsorize(1/99) 0.877 / Spearman 0.868，63.5% 观测差 >1pp；Q1 与 `revenue_growth` 是同一式子（r=1.000）。0.289 在 pooled、分季度、分年度、逐期横截面四种口径下都复现不出来，判定为旧测量错误；§4 排名已据此从「F1 第 1」改为「F3/F7/F9 前三、F1 第 4」。
12. **行业最值的口径已统一**：§3 全部改为「2022 年以来 Q1–Q3、各行业科目的中位数、仅计观测数 n≥30 的行业」（实测）。旧版本的行业数字（美容护理 22.1%、非银金融 57.4% 等）用同一口径复现不出，已全部替换；行业结论的方向（离散度巨大、必须中性化）不变。
13. **本次复核覆盖了 13 个候选的覆盖率、F3–F10 的行业最值、F1 的相关性、F13 的样本量**（均为全样本重算）。没有复核的是实现细节级的量：F2 的负基数子集大小、F5 的资产门槛过滤后的最终样本、F6 分行业后的剩余信号强度——这些只给了口径，没有给数。
