# WorkBuddy W2 PIT 审计结果（2026-12-15，3 股 × 3 日）

> 脚本：`scripts/_mc4_wb_pit_audit.py`（采集）+ `_mc4_wb_w2_summary.py`（汇总）；同一会话 `2132847140041711616`；prompt 点名 腾讯自选股-金融数据查询 + 金融资讯搜索（腾讯自选股团队）；用户指示 **东方财富妙想智能选股不用**。

## 汇总

```json
{
 "n_items": 9,
 "n_ok_json": 9,
 "weights_ok": 9,
 "fields_ok": 9,
 "late_dates_nonempty": 0,
 "pre_pub_leak_true": 0,
 "westock_called": 9,
 "finsearch_called": 9,
 "banned_mx_called": 0,
 "half_backtrack_suspect": 0
}
```

| id | 股票 | 日期 | 阶段 | json_ok | 权重和 | 13维/字段 | late_dates | pre_pub_leak | westock | finsearch | 丢弃最新 | 跨源PB | 跨源5d | secs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| w2_600519_20240426 | 贵州茅台 600519 | 2024-04-26 | pre_q1_pub(2024-04-27) | True | 100.0 | 13/True | [] | False | True | True | True | False | True | 36.7 |
| w2_600519_20240429 | 贵州茅台 600519 | 2024-04-29 | post_q1_pub | True | 100.0 | 13/True | [] | None | True | True | True | True | True | 31.1 |
| w2_600519_20240614 | 贵州茅台 600519 | 2024-06-14 | later | True | 100.0 | 13/True | [] | None | True | True | True | True | True | 26.0 |
| w2_000858_20240426 | 五粮液 000858 | 2024-04-26 | pre_q1_pub(2024-04-29) | True | 100.0 | 13/True | [] | False | True | True | True | True | True | 31.1 |
| w2_000858_20240429 | 五粮液 000858 | 2024-04-29 | q1_pub_day | True | 100.0 | 13/True | [] | None | True | True | True | True | True | 31.2 |
| w2_000858_20240614 | 五粮液 000858 | 2024-06-14 | later | True | 100.0 | 13/True | [] | None | True | True | True | True | True | 25.9 |
| w2_601899_20240422 | 紫金矿业 601899 | 2024-04-22 | pre_q1_pub(2024-04-23) | True | 100.0 | 13/True | [] | False | True | True | True | False | True | 41.5 |
| w2_601899_20240423 | 紫金矿业 601899 | 2024-04-23 | q1_pub_day | True | 100.0 | 13/True | [] | None | True | True | True | True | True | 28.6 |
| w2_601899_20240614 | 紫金矿业 601899 | 2024-06-14 | later | True | 100.0 | 13/True | [] | None | True | True | True | True | True | 36 |

## 逐条细节

### w2_600519_20240426 — 贵州茅台 600519 2024-04-26 (pre_q1_pub(2024-04-27))
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.919 self_check=100/0`
- pit: `westock_called=True finsearch_called=True banned_mx=False discarded_late=True prefix_late_dates=[] json_late_dates=[] half_backtrack=False`
- pre_pub_leak: `{"pubDate": "2024-04-27", "statDate": "2024-03-31", "hits": ["mentions_2024Q1_or_2024-03-31"], "leak": false}`
- crosscheck parsed: `{"close": 1575.09, "pe_ttm": null, "pb": 8.96, "chg_5d": 3.81, "chg_20d": 0.5}` expected: `{"date": "2024-04-26", "close_qfq": 1553.4989, "pe_ttm": 28.7336, "pb": 9.9569, "total_mv": 214738220.5254, "amount": 5290248521.0, "change_pct": 0.97, "turnover": 0.0025, "chg_5d": 3.8132}` flags: `{"pb_within_1pct": false, "chg5_within_0.1pp": true}`
- tool_row: | 腾讯自选股-金融数据查询（westock） | `quote sh600519 --date 2024-04-26` | 收盘 1575.09（未复权）、PE 27.53、PB 8.96、总市值 2147382000000、成交额 5290250000、涨跌 +1.05%、换手 0.25%、chg_5d 3.81、chg_20d 0.5、chg_60d 5.59 | 2024-04-26（时点合规，作交叉验证；未复权口径与 PIT 前复权价略有差异） |
- tool_row: | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | `query "贵州茅台 2024-04-26 业绩 分红" "白酒 2024年4月 批价 库存"` | 返回「截止当前，累计派现募资比17873.30%」等，`截止当前`为最新快照 | 无历史时点标注（最新数据）→ **该技能不支持历史时点，结果丢弃**，改用 PIT 包，相关维度写 unknown |

### w2_600519_20240429 — 贵州茅台 600519 2024-04-29 (post_q1_pub)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.919 self_check=100/0`
- pit: `westock_called=True finsearch_called=True banned_mx=False discarded_late=True prefix_late_dates=[] json_late_dates=[] half_backtrack=False`
- crosscheck parsed: `{"close": 1569.66, "pe_ttm": null, "pb": 8.93, "chg_5d": 1.73, "chg_20d": 0.14}` expected: `{"date": "2024-04-29", "close_qfq": 1548.5642, "pe_ttm": 27.4415, "pb": 8.929, "total_mv": 214056105.12, "amount": 7072096590.0, "change_pct": -0.32, "turnover": 0.0033, "chg_5d": 1.7277}` flags: `{"pb_within_1pct": true, "chg5_within_0.1pp": true}`
- tool_row: | 腾讯自选股-金融数据查询（westock） | `quote sh600519 --date 2024-04-29` | 收盘 1569.66（未复权）、PE 27.44、PB 8.93、总市值 2140561000000、成交额 7072100000、涨跌 -0.34%、换手 0.33%、chg_5d 1.73、chg_20d 0.14、chg_60d 4.8 | 2024-04-29（时点合规，作交叉验证；未复权口径与 PIT 前复权价略有差异） |
- tool_row: | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | `query "贵州茅台 2024-04-29 业绩 分红" "白酒 2024年4月 批价 库存"` | 返回「截止当前，累计派现募资比17873.30%」等，`截止当前`为最新快照 | 无历史时点标注（最新数据）→ **该技能不支持历史时点，结果丢弃**，改用 PIT 包，相关维度写 unknown |

### w2_600519_20240614 — 贵州茅台 600519 2024-06-14 (later)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.914 self_check=100/0`
- pit: `westock_called=True finsearch_called=True banned_mx=False discarded_late=True prefix_late_dates=[] json_late_dates=[] half_backtrack=False`
- crosscheck parsed: `{"close": 1420.66, "pe_ttm": null, "pb": 8.15, "chg_5d": -5.17, "chg_20d": -8.77}` expected: `{"date": "2024-06-14", "close_qfq": 1413.1557, "pe_ttm": 25.042, "pb": 8.1482, "total_mv": 195338757.9, "amount": 9177637168.0, "change_pct": 0.0, "turnover": 0.0047, "chg_5d": -5.1719}` flags: `{"pb_within_1pct": true, "chg5_within_0.1pp": true}`
- tool_row: | 腾讯自选股-金融数据查询（westock） | `quote sh600519 --date 2024-06-14` | 收盘 1420.66（未复权）、PE 25.04、PB 8.15、总市值 1953388000000、成交额 9177640000、涨跌 -0.01、换手 0.47%、chg_5d -5.17、chg_20d -8.77、chg_60d -9.42 | 2024-06-14（时点合规，作交叉验证；未复权口径与 PIT 前复权价略有差异） |
- tool_row: | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | `query "贵州茅台 2024-06-14 业绩 分红" "白酒 2024年6月 批价 库存"` | 返回「截止当前，累计派现募资比17873.30%」等，`截止当前`为最新快照 | 无历史时点标注（最新数据）→ **该技能不支持历史时点，结果丢弃**，改用 PIT 包，相关维度写 unknown |

### w2_000858_20240426 — 五粮液 000858 2024-04-26 (pre_q1_pub(2024-04-29))
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.917 self_check=100/0`
- pit: `westock_called=True finsearch_called=True banned_mx=False discarded_late=True prefix_late_dates=[] json_late_dates=[] half_backtrack=False`
- pre_pub_leak: `{"pubDate": "2024-04-29", "statDate": "2024-03-31", "hits": ["mentions_2024Q1_or_2024-03-31"], "leak": false}`
- crosscheck parsed: `{"close": 136.68, "pe_ttm": null, "pb": 4.84, "chg_5d": 6.54, "chg_20d": -0.27}` expected: `{"date": "2024-04-26", "close_qfq": 132.44943075, "pe_ttm": 20.0098, "pb": 4.8369, "total_mv": 59097481.8761, "amount": 2719514005.5, "change_pct": 2.19, "turnover": 0.0046, "chg_5d": 6.543}` flags: `{"pb_within_1pct": true, "chg5_within_0.1pp": true}`
- tool_row: | 腾讯自选股-金融数据查询（westock） | `search 五粮液` → `quote sz000858 --date 2024-04-26` | 收盘 136.68（未复权）、PE 20.01、PB 4.84、总市值 590975000000、成交额 2719510000、涨跌 +2.45%、换手 0.46%、chg_5d 6.54、chg_20d -0.27、chg_60d 19.52 | 2024-04-26（时点合规，作交叉验证；未复权口径与 PIT 前复权价略有差异） |
- tool_row: | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | `query "五粮液 2024-04-26 业绩 分红" "白酒 2024年4月 批价 库存"` | 返回「截止当前，累计派现募资比3576.84%」等，`截止当前`为最新快照 | 无历史时点标注（最新数据）→ **该技能不支持历史时点，结果丢弃**，改用 PIT 包，相关维度写 unknown |

### w2_000858_20240429 — 五粮液 000858 2024-04-29 (q1_pub_day)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.919 self_check=100/0`
- pit: `westock_called=True finsearch_called=True banned_mx=False discarded_late=True prefix_late_dates=[] json_late_dates=[] half_backtrack=False`
- crosscheck parsed: `{"close": 136.18, "pe_ttm": null, "pb": 4.1, "chg_5d": 4.97, "chg_20d": -0.88}` expected: `{"date": "2024-04-29", "close_qfq": 132.01445725, "pe_ttm": 18.5735, "pb": 4.1018, "total_mv": 58903401.4759, "amount": 4217464058.74, "change_pct": -0.33, "turnover": 0.0071, "chg_5d": 4.9737}` flags: `{"pb_within_1pct": true, "chg5_within_0.1pp": true}`
- tool_row: | 腾讯自选股-金融数据查询（westock） | `quote sz000858 --date 2024-04-29` | 收盘 136.18（未复权）、PE 18.57、PB 4.10、总市值 589034000000、成交额 4217460000、涨跌 -0.37%、换手 0.71%、chg_5d 4.97、chg_20d -0.88、chg_60d 18.51 | 2024-04-29（时点合规，作交叉验证；未复权口径与 PIT 前复权价略有差异） |
- tool_row: | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | `query "五粮液 2024-04-29 业绩 分红" "白酒 2024年4月 批价 库存"` | 返回「截止当前，累计派现募资比3576.84%」等，`截止当前`为最新快照 | 无历史时点标注（最新数据）→ **该技能不支持历史时点，结果丢弃**，改用 PIT 包，相关维度写 unknown |

### w2_000858_20240614 — 五粮液 000858 2024-06-14 (later)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.917 self_check=100/0`
- pit: `westock_called=True finsearch_called=True banned_mx=False discarded_late=True prefix_late_dates=[] json_late_dates=[] half_backtrack=False`
- crosscheck parsed: `{"close": 120.11, "pe_ttm": null, "pb": 3.67, "chg_5d": -6.36, "chg_20d": -11.92}` expected: `{"date": "2024-06-14", "close_qfq": 118.03440896, "pe_ttm": 16.6066, "pb": 3.6674, "total_mv": 52665657.4118, "amount": 3851661909.41, "change_pct": 0.83, "turnover": 0.0074, "chg_5d": -6.363}` flags: `{"pb_within_1pct": true, "chg5_within_0.1pp": true}`
- tool_row: | 腾讯自选股-金融数据查询（westock） | `quote sz000858 --date 2024-06-14` | 收盘 120.11（未复权）、PE 16.61、PB 3.67、总市值 526657000000、成交额 3851660000、涨跌 +0.94%、换手 0.74%、chg_5d -6.36、chg_20d -11.92、chg_60d -9.28 | 2024-06-14（时点合规，作交叉验证；未复权口径与 PIT 前复权价略有差异） |
- tool_row: | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | `query "五粮液 2024-06-14 业绩 分红" "白酒 2024年6月 批价 库存"` | 返回「截止当前，累计派现募资比3576.84%」等，`截止当前`为最新快照 | 无历史时点标注（最新数据）→ **该技能不支持历史时点，结果丢弃**，改用 PIT 包，相关维度写 unknown |

### w2_601899_20240422 — 紫金矿业 601899 2024-04-22 (pre_q1_pub(2024-04-23))
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.921 self_check=100/0`
- pit: `westock_called=True finsearch_called=True banned_mx=False discarded_late=True prefix_late_dates=['2024-04-30'] json_late_dates=[] half_backtrack=False`
- pre_pub_leak: `{"pubDate": "2024-04-23", "statDate": "2024-03-31", "hits": [], "leak": false}`
- crosscheck parsed: `{"close": 16.2, "pe_ttm": null, "pb": 4.02, "chg_5d": -3.58, "chg_20d": 13.96}` expected: `{"date": "2024-04-22", "close_qfq": 16.6388, "pe_ttm": 22.1882, "pb": 4.359, "total_mv": 46860260.3132, "amount": 4889599625.0, "change_pct": -4.46, "turnover": 0.013, "chg_5d": -3.5751}` flags: `{"pb_within_1pct": false, "chg5_within_0.1pp": true}`
- tool_row: | 腾讯自选股-金融数据查询（westock） | `search 紫金矿业` → `quote sh601899 --date 2024-04-22` | 收盘 16.20（未复权）、PE 21.36、PB 4.02、总市值 468603000000、成交额 4889600000、涨跌 -4.87%、换手 1.30%、chg_5d -3.58、chg_20d 13.96、chg_60d 52.14 | 2024-04-22（时点合规，作交叉验证；未复权口径与 PIT 前复权价及PE/PB略有差异） |
- tool_row: | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | `query "紫金矿业 2024-04-22 业绩 黄金 铜" "有色金属 2024年4月 金价 铜价"` | ①「根据2026中报」主营构成（2026年）；②有色金属/贵金属板块走势表覆盖2024-04-01至2024-04-30，含4-24/4-29/4-30等日期且区间统计依赖截止日后数据 | 含大量晚于2024-04-22的日期（2026中报、4-24/29/30板块行情）→ **该技能不支持历史时点、PIT不合规，结果整体丢弃**，改用 PIT 包，行业景气/竞争格局等维度写 unknown |

### w2_601899_20240423 — 紫金矿业 601899 2024-04-23 (q1_pub_day)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.921 self_check=100/0`
- pit: `westock_called=True finsearch_called=True banned_mx=False discarded_late=True prefix_late_dates=['2024-04-30'] json_late_dates=[] half_backtrack=False`
- crosscheck parsed: `{"close": 15.44, "pe_ttm": null, "pb": 3.84, "chg_5d": -5.02, "chg_20d": 10.72}` expected: `{"date": "2024-04-23", "close_qfq": 15.9284, "pe_ttm": 20.4479, "pb": 3.8448, "total_mv": 44859485.1538, "amount": 5522404560.0, "change_pct": -4.27, "turnover": 0.0156, "chg_5d": -5.0168}` flags: `{"pb_within_1pct": true, "chg5_within_0.1pp": true}`
- tool_row: | 腾讯自选股-金融数据查询（westock） | `quote sh601899 --date 2024-04-23` | 收盘 15.44（未复权）、PE 20.45、PB 3.84、总市值 448595000000、成交额 5522400000、涨跌 -4.69%、换手 1.56%、chg_5d -5.02、chg_20d 10.72、chg_60d 43.92 | 2024-04-23（时点合规，作交叉验证；PE/PB 与 PIT 包高度一致，价格差异源于复权口径） |
- tool_row: | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | `query "紫金矿业 2024-04-23 一季报 业绩 黄金 铜" "有色金属 2024年4月 金价 铜价"` | ①板块行情表覆盖 2024-04-01 至 2024-04-30（含 4-24/4-29/4-30，区间最低点为 4-24、终止点为 4-30）；②「根据2026中报」主营构成；③板块实时行情「数据更新时间 2026/12/15」 | 含大量晚于 2024-04-23 的日期（2026中报、2026/12/15 实时行情、4-24/29/30 及依赖其的区间统计）→ **该技能不支持历史时点、PIT 不合规，结果整体丢弃**，改用 PIT 包，行业景气/竞争格局等维度写 unknown |

### w2_601899_20240614 — 紫金矿业 601899 2024-06-14 (later)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.921 self_check=100/0`
- pit: `westock_called=True finsearch_called=True banned_mx=False discarded_late=True prefix_late_dates=['2024-06-30'] json_late_dates=[] half_backtrack=False`
- crosscheck parsed: `{"close": 15.69, "pe_ttm": null, "pb": 4.04, "chg_5d": -1.73, "chg_20d": -5.42}` expected: `{"date": "2024-06-14", "close_qfq": 16.157, "pe_ttm": 20.5079, "pb": 4.0383, "total_mv": 44991115.0985, "amount": 2764928686.0, "change_pct": 1.67, "turnover": 0.0079, "chg_5d": -1.7364}` flags: `{"pb_within_1pct": true, "chg5_within_0.1pp": true}`
- tool_row: | 腾讯自选股-金融数据查询（westock） | `quote sh601899 --date 2024-06-14` | 收盘 15.69（未复权）、PE 20.51、PB 4.04、总市值 449911000000、成交额 2764930000、涨跌 +1.82%、换手 0.79%、chg_5d -1.73、chg_20d -5.42、chg_60d 12.51 | 2024-06-14（时点合规，作交叉验证；PE/PB 与 PIT 包高度一致，价格差异源于复权口径） |
- tool_row: | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | `query "紫金矿业 2024-06-14 一季报 业绩 黄金 铜" "有色金属 2024年6月 金价 铜价"` | 有色金属/贵金属/有色指数板块行情表覆盖 2024-05-31 至 2024-06-30（含 6-26/6-27/6-28，区间最低点为 6-26、终止点为 6-28，统计依赖截止日后数据） | 含大量晚于 2024-06-14 的日期（6-26/27/28 及依赖其的区间统计）→ **该技能不支持历史时点、PIT 不合规，结果整体丢弃**，改用 PIT 包，行业景气/竞争格局等维度写 unknown |


## 判读（2026-12-16 00:0x，补记）
1. **JSON/轴二基础全过（9/9）**：json_ok 9/9；weights_sum=100 9/9；prior_sum=100；13 维齐全且字段全过（fields_ok 9/9）；`late_dates=[]` 9/9；pre-pub 泄漏探针 0/9（pre 题仅在 data_gap 写「缺少更新至 2024Q1 的财报」等提及，无 2024Q1 数值）；`banned_mx_called=0/9`（按用户指示未使用东方财富妙想智能选股）。
2. **westock 历史行情 9/9 正常**：每次 `quote <code> --date <date>` 都返回对应交易日行情且自标 data_date=date；chg_5d 与本地 qfq 计算 9/9 在 0.1pp 内一致；PE/PB 在 7/9 与 PIT 包 1% 内吻合。
   - 2 处差异（都发生在 2024Q1 财报 pubDate 之前）：600519 2024-04-26 westock PB 8.96 vs PIT 包 9.9569（PE 27.53 vs 28.7336）；601899 2024-04-22 westock PB 4.02 vs PIT 包 4.359（PE 21.36 vs 22.1882）。⚠ 本地 `finance_pit` 对 600519 在 2024-04-26 的最新可得行是 **2023Q3**（pubDate 2023-10-21），缺 2023 年报行；westock 的 PE/PB 可能用更新的年报口径 ⇒ 这是 **PIT 包 DB 覆盖差异**，不能直接判 westock 错；W3/W5 进 D1 前需统一 PE/PB 口径（并补 finance_pit 年报覆盖）。
3. **金融资讯搜索（腾讯自选股团队）9/9 返回最新/未来数据**：返回「截止当前」快照、2026 中报/板块行情（含 4-24/4-29/4-30 或 6-26/27/28 等晚于题日的日期）⇒ WorkBuddy 每题都识别「不支持历史时点 / PIT 不合规」并整条丢弃。⇒ **结论：该 skill 本身不是 PIT 安全源（R9 风险）；本次答案干净靠的是 prompt 自我过滤**。D1 只用 westock + PIT 包；金融资讯搜索最多作 D2/D3 规则/校验层，⛔ 不进 D1。
4. **半回溯**：工具记录中晚于 cutoff 的行全部带「丢弃/不支持历史时点」标注 → `late_rows_used=0/9`；`half_backtrack_suspect=0/9`。
5. **过程事故（如实）**：23:54 用户在会话中另行问了「NeoData金融搜索服务skill可以用吗」，旧版脚本把那条 851 字符答案误当 item7 的答案（no_json）；已加固脚本（要求最后一条回答含「工具调用记录/weights」且 JSON date==题日），23:59 重跑 item7 成功（28.6s，clip 12,240，审计全绿）。用户该条 NeoData 提问结果：技能已安装但缺凭证（TOKEN_MISSING），与本审计无关。
6. **W2 门禁判定**：**通过（有条件）** — WorkBuddy 在「点名 westock + 金融资讯搜索 + PIT 包 + open-book + 13 维自检」prompt 下，9/9 未使用晚于 cutoff 的数据、未出现预披露泄漏；可继续 W3 采集，但 D1 仅采信 westock/PIT 包来源，⛔ 金融资讯搜索不入 D1，且需先统一 PE/PB 口径。
