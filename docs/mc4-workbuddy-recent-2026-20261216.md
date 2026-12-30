# WorkBuddy 2026 今年日期测试（W2b，2026-12-16 00:1x）

> 同一会话 `2132847140041711616`；prompt 新增：腾讯自选股智能选股 skill（name 以实见为准）、其他 skills、网络搜索查询；未点名东方财富妙想智能选股（但 WorkBuddy 作为「其他技能」尝试了它，need_auth 丢弃）。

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
 "sale_skill_called": 0,
 "websearch_called": 9,
 "neodata_called": 9,
 "mx_called": 9,
 "half_backtrack_suspect": 0,
 "tool_names_count": {
  "腾讯自选股-金融数据查询(westock)": 9,
  "westock": 60,
  "金融资讯搜索(westock-finsearch)": 9,
  "东方财富妙想智能选股(mx-stocks-screener)": 9,
  "NeoData金融搜索": 9,
  "网络搜索(WebSearch)": 9
 }
}
```

| id | 股票 | 日期 | 阶段 | json_ok | 权重和 | late_dates | pre_pub_leak | westock | finsearch | 智能选股 | 网络搜索 | NeoData | 妙想 | 跨源PE | 跨源PB | secs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| w2r_600519_20260814 | 贵州茅台 600519 | 2026-08-14 | pre_h1_pub(2026-08-15) | True | 100.0 | [] | False | True | True | False | True | True | True | False | False | 147.6 |
| w2r_600519_20260817 | 贵州茅台 600519 | 2026-08-17 | post_h1_pub | True | 100.0 | [] | None | True | True | False | True | True | True | True | True | 77.9 |
| w2r_600519_20261214 | 贵州茅台 600519 | 2026-12-14 | recent | True | 100.0 | [] | None | True | True | False | True | True | True | True | True | 64.9 |
| w2r_000858_20260828 | 五粮液 000858 | 2026-08-28 | pre_h1_pub(2026-08-29) | True | 100.0 | [] | False | True | True | False | True | True | True | False | False | 57.1 |
| w2r_000858_20260831 | 五粮液 000858 | 2026-08-31 | post_h1_pub | True | 100.0 | [] | None | True | True | False | True | True | True | True | True | 46.8 |
| w2r_000858_20261214 | 五粮液 000858 | 2026-12-14 | recent | True | 100.0 | [] | None | True | True | False | True | True | True | True | True | 67.8 |
| w2r_601899_20260821 | 紫金矿业 601899 | 2026-08-21 | pre_h1_pub(2026-08-22) | True | 100.0 | [] | False | True | True | False | True | True | True | False | False | 62.5 |
| w2r_601899_20260824 | 紫金矿业 601899 | 2026-08-24 | post_h1_pub | True | 100.0 | [] | None | True | True | False | True | True | True | True | False | 49.5 |
| w2r_601899_20261214 | 紫金矿业 601899 | 2026-12-14 | recent | True | 100.0 | [] | None | True | True | False | True | True | True | True | True | 59.9 |

## 逐条细节

### w2r_600519_20260814 — 贵州茅台 600519 2026-08-14 (pre_h1_pub(2026-08-15))
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.839 self_check=100/0 json_date=2026-08-14`
- pit: `westock=True finsearch=True sale_skill=False websearch=True neodata=True mx=True half_backtrack=False discarded_late_mention=True prefix_late=['2026-08-15'] json_late=[]`
- pre_pub_leak: `{"pubDate": "2026-08-15", "statDate": "2026-06-30", "hits": ["mentions_2026-06-30"], "leak": false}`
- crosscheck parsed: `{"close": 1341.99, "pe_ttm": 20.6, "pb": 6.68, "chg_5d": null, "chg_20d": null}` expected: `{"date": "2026-08-14", "close_qfq": 1341.99, "pe_ttm": 20.2816, "pb": 6.1928, "total_mv": 167759700.6384, "amount": 4024065607.68, "change_pct": -0.98, "turnover": 0.0024}` flags: `{"pe_within_1pct": false, "pb_within_1pct": false}`
- tool: | 腾讯自选股-金融数据查询(westock) | `quote sh600519 --date 2026-08-14` | 收盘1341.99(前复权)、PE_TTM 20.6、PB 6.68、成交额40.24亿、涨跌-0.98%、换手0.24% | 2026-08-14 | 采用（与PIT包一致，PE/PB以PIT包为准） |
- tool: | westock | `fund flow sh600519 --start 2026-08-10 --end 2026-08-14` | 逐日主力净额（2026-08-14为+2.16亿元，口径与PIT包不同） | 2026-08-10~14 | 资金流改用PIT包给定数值 |
- tool: | westock | `finance sh600519 --type income --start 2026-03-31 --end 2026-08-14` | 2026Q1(pubDate 2026-04-25)可用；2026-06-30半年报(pubDate 2026-08-15) | 2026-04-25 | Q1采用；半年报为收盘后披露，**晚于截止日→丢弃** |
- tool: | westock | `technical sh600519 --date 2026-08-14` | MACD柱-0.7799、KDJ_K 70.96、RSI_12 59.15、MA20≈1326 | 2026-08-14 | 采用 |
- tool: | westock | `consensus sh600519` | 目标价1721.56、2026E EPS 66.85 | 无 | **该工具不支持历史时点（无data_date）→丢弃** |
- tool: | westock | `kline sh600519 --start 2026-07-15 --end 2026-08-14 --fq qfq` | 逐日收盘，与PIT包近10日一致 | 2026-07-15~08-14 | 采用 |
- tool: | westock | `quote sh000001,sz399006 --date 2026-08-14` | 上证3927.176(+0.0054%)、创业板3626.296(+1.12%) | 2026-08-14 | 采用 |
- tool: | 金融资讯搜索(westock-finsearch) | `query "贵州茅台 2026年8月 业绩 批价" "白酒行业 2026 需求 库存"` | 文章时间为2026-11/12 | 2026-11~12 | **该工具不支持历史时点→丢弃** |
- tool: | 东方财富妙想智能选股(mx-stocks-screener) | `--query "白酒龙头 市盈率 截至2026年8月14日" --select-type A股` | `need_auth: true` | — | 当前不可用→丢弃 |
- tool: | NeoData金融搜索 | `--query "贵州茅台 2026年8月14日 收盘价"` | `TOKEN_MISSING` | — | 当前不可用→丢弃 |
- tool: | 网络搜索(WebSearch) | `贵州茅台 600519 2026年8月14日 收盘价 飞天批价` | 行情1341.99/-0.98%（08-14）；半年报新闻（08-15发布） | 2026-08-14 / 2026-08-15 | 行情采用；半年报为收盘后信息→丢弃 |

### w2r_600519_20260817 — 贵州茅台 600519 2026-08-17 (post_h1_pub)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.886 self_check=100/0 json_date=2026-08-17`
- pit: `westock=True finsearch=True sale_skill=False websearch=True neodata=True mx=True half_backtrack=False discarded_late_mention=True prefix_late=['2026-08-18'] json_late=[]`
- crosscheck parsed: `{"close": 1293.09, "pe_ttm": 19.85, "pb": 6.4336, "chg_5d": null, "chg_20d": null}` expected: `{"date": "2026-08-17", "close_qfq": 1293.09, "pe_ttm": 19.85, "pb": 6.4336, "total_mv": 161646801.6144, "amount": 10114852171.7, "change_pct": -3.64, "turnover": 0.0063}` flags: `{"pe_within_1pct": true, "pb_within_1pct": true}`
- tool: | 腾讯自选股-金融数据查询(westock) | `quote sh600519 --date 2026-08-17` | 收盘1293.09(前复权)、PE_TTM 19.85、PB 6.4336、成交额101.15亿、涨跌-3.64%、换手0.63%、市值1.6165万亿 | 2026-08-17 | 采用 |
- tool: | westock | `fund flow sh600519 --start 2026-08-11 --end 2026-08-17` | 8-17主力净额约-9.77亿元；PIT包口径当日-13.28、5日合计-12.68 | 2026-08-11~17 | 采用（数值以PIT包为准） |
- tool: | westock | `finance sh600519 --type income --start 2026-06-30 --end 2026-08-17` | 半年报：单季营收同比-5.14%、单季归母净利同比-6.94%、ROE 6.62、净利率48.59、毛利率89.48、EPS 13.8186 | 2026-08-15（pubDate） | 采用（≤截止日） |
- tool: | westock | `technical sh600519 --date 2026-08-17` | MACD -8.4658、KDJ_J 34.17、RSI_6 32.26、MA20 1324.28、MA5 1335.97、BOLL下轨1276.43 | 2026-08-17 | 采用 |
- tool: | westock | `consensus sh600519` | 目标价1721.56、2026E EPS 66.85 | 无 | **该工具不支持历史时点（无data_date）→丢弃** |
- tool: | westock | `kline sh600519 --start 2026-07-20 --end 2026-08-17 --fq qfq` | 逐日收盘，8-17收1293.09；60日高1361.76/低1168.63 | 2026-07-20~08-17 | 采用 |
- tool: | westock | `quote sh000001,sz399006 --date 2026-08-17` | 上证3982.654(+1.41%)、创业板3740.157(+3.14%) | 2026-08-17 | 采用 |
- tool: | westock | `notice list sh600519 --limit 12` | 半年报、会计政策变更等公告 time 2026-08-14 20:41；另返回2026-10~12公告 | 2026-08-14采用 / 2026-10~12**丢弃（未来）** | 部分采用 |
- tool: | 金融资讯搜索(westock-finsearch) | `query "贵州茅台 2026年半年度报告 业绩" "飞天茅台 批价 2026年8月"` | 仅返回「财务主要复合指标」「主营构成与业绩趋势」条目，无可核验日期正文 | 无 | **该工具不支持历史时点→丢弃** |
- tool: | 东方财富妙想智能选股(mx-stocks-screener) | `--query "白酒龙头 市盈率" --select-type "A股"` | `need_auth: true` | — | 当前无权限→丢弃 |
- tool: | NeoData金融搜索 | `--query "贵州茅台 2026年8月17日 收盘价"` | `TOKEN_MISSING` | — | 当前不可用→丢弃 |
- tool: | 网络搜索(WebSearch) | `贵州茅台 600519 2026年8月17日 收盘 1293 半年报 净利下滑` | 8-17收盘1293.09(-3.64%)、成交101.15亿、汇金/证金退出前十大股东、白酒板块普跌；另有2026-08-18发布的深度文章 | 2026-08-17采用 / 2026-08-18**丢弃（未来）** | 部分采用 |

### w2r_600519_20261214 — 贵州茅台 600519 2026-12-14 (recent)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.882 self_check=100/0 json_date=2026-12-14`
- pit: `westock=True finsearch=True sale_skill=False websearch=True neodata=True mx=True half_backtrack=False discarded_late_mention=True prefix_late=['2026-12-15'] json_late=[]`
- crosscheck parsed: `{"close": 1539.8, "pe_ttm": 23.43, "pb": 7.1, "chg_5d": null, "chg_20d": null}` expected: `{"date": "2026-12-14", "close_qfq": 1539.8, "pe_ttm": 23.4282, "pb": 7.0975, "total_mv": 192487564.922, "amount": 4262662515.0, "change_pct": -0.14, "turnover": 0.0022}` flags: `{"pe_within_1pct": true, "pb_within_1pct": true}`
- tool: | 腾讯自选股-金融数据查询(westock) | `quote sh600519 --date 2026-12-14` | 收盘1539.80(前复权)、PE_TTM 23.43、PB 7.10、成交额42.63亿、涨跌-0.14%、换手0.22%、股息率TTM 3.38%、近20日+5.91% | 2026-12-14 | 采用 |
- tool: | westock | `fund flow sh600519 --start 2026-12-08 --end 2026-12-14` | 12-14主力净额约-3.29亿元；PIT包口径当日-7.83、5日合计-11.71 | 2026-12-08~14 | 采用（数值以PIT包为准） |
- tool: | westock | `finance sh600519 --type income --start 2026-06-30 --end 2026-12-14` | 半年报(pubDate 2026-08-15)与三季报(pubDate 2026-10-31)；Q3累计营收1309.71亿、归母净利644.67亿、同比-0.25% | 2026-08-15 / 2026-10-31 | 采用（均≤截止日；财务主证据用PIT包半年报） |
- tool: | westock | `technical sh600519 --date 2026-12-14` | MACD柱+3.4514、KDJ_J 91.41、RSI_6 70.76、MA20 1487.65、BOLL上轨1549.91 | 2026-12-14 | 采用 |
- tool: | westock | `consensus sh600519` | 目标价1721.56、2026E EPS 66.85 | 无 | **该工具不支持历史时点（无data_date）→丢弃** |
- tool: | westock | `kline sh600519 --start 2026-11-20 --end 2026-12-14 --fq qfq` | 12-01至12-14收盘1481.06→1542.00→1539.80，近20日上行 | 2026-11-20~12-14 | 采用 |
- tool: | westock | `quote sh000001,sz399006 --date 2026-12-14` | 上证3632.585(+0.10%)、创业板2322.64(+0.25%) | 2026-12-14 | 采用 |
- tool: | westock | `notice list sh600519 --limit 12` | 2026-12-11中期权益分派实施公告、11-27中期利润分配方案、10-31三季报等 | 2026-10-31~12-11 | 采用（≤截止日部分） |
- tool: | 金融资讯搜索(westock-finsearch) | `query "贵州茅台 2026年三季报 业绩" "茅台 批价 2026年12月 渠道"` | 多数为2026-12-15文章（创新高、摩根ETF、批价下调），少数12-07/12-11 | 多为2026-12-15 | **该工具不支持历史时点→整体丢弃** |
- tool: | 东方财富妙想智能选股(mx-stocks-screener) | `--query "白酒龙头 市盈率" --select-type "A股"` | `need_auth: true` | — | 当前无权限→丢弃 |
- tool: | NeoData金融搜索 | `--query "贵州茅台 2026年12月14日 收盘价"` | `TOKEN_MISSING` | — | 当前不可用→丢弃 |
- tool: | 网络搜索(WebSearch) | `贵州茅台 600519 2026年12月14日 收盘 1539 中期分红` | 12-14收盘1539.80(-0.14%)、12-11中期权益分派公告；12-15创新高/批价文章及12-17/18除权日 | 2026-12-14/11采用；2026-12-15及之后**丢弃** | 部分采用 |

### w2r_000858_20260828 — 五粮液 000858 2026-08-28 (pre_h1_pub(2026-08-29))
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.839 self_check=100/0 json_date=2026-08-28`
- pit: `westock=True finsearch=True sale_skill=False websearch=True neodata=True mx=True half_backtrack=False discarded_late_mention=True prefix_late=['2026-08-29', '2026-08-30', '2026-10-27', '2026-12-14'] json_late=[]`
- pre_pub_leak: `{"pubDate": "2026-08-29", "statDate": "2026-06-30", "hits": ["mentions_2026-06-30"], "leak": false}`
- crosscheck parsed: `{"close": 71.51, "pe_ttm": 21.22, "pb": 2.34, "chg_5d": null, "chg_20d": null}` expected: `{"date": "2026-08-28", "close_qfq": 71.51, "pe_ttm": 22.0284, "pb": 2.1686, "total_mv": 27757378.808, "amount": 1643217892.52, "change_pct": 0.55, "turnover": 0.0059}` flags: `{"pe_within_1pct": false, "pb_within_1pct": false}`
- tool: | 腾讯自选股-金融数据查询(westock) | `quote sz000858 --date 2026-08-28` | 收盘71.51(前复权)、PE_TTM 21.22、PB 2.34、成交额16.43亿、涨跌+0.55%、换手0.59%、股息率TTM 7.21%、近20日-8.32% | 2026-08-28 | 采用（PE/PB以PIT包为准） |
- tool: | westock | `fund flow sz000858 --start 2026-08-24 --end 2026-08-28` | 8-28主力净额约+1.23亿元；PIT包口径当日+14.49、5日合计+26.32 | 2026-08-24~28 | 采用（数值以PIT包为准） |
- tool: | westock | `finance sz000858 --type income --start 2026-03-31 --end 2026-08-28` | Q1(pubDate 2026-04-30)可用；2026-06-30半年报(pubDate 2026-08-29) | 2026-04-30采用 / 2026-08-29**丢弃（未来）** | 部分采用 |
- tool: | westock | `technical sz000858 --date 2026-08-28` | MACD柱-0.5418、KDJ_J 30.40、RSI_6 37.14、MA20 73.66、BOLL下轨69.50 | 2026-08-28 | 采用 |
- tool: | westock | `consensus sz000858` | 目标价80.50、2026E EPS 3.11 | 无 | **该工具不支持历史时点（无data_date）→丢弃** |
- tool: | westock | `kline sz000858 --start 2026-08-10 --end 2026-08-28 --fq qfq` | 8-10收76.19→8-28收71.51，近20日下行 | 2026-08-10~28 | 采用 |
- tool: | westock | `quote sh000001,sz399006 --date 2026-08-28` | 上证3952.179(-0.11%)、创业板3424.401(-1.41%) | 2026-08-28 | 采用 |
- tool: | westock | `notice list sz000858 --limit 10` | 最新公告为2026-10-27三季报等，8-28前无有效覆盖 | 2026-10~12 | **晚于截止日→丢弃**（PIT包亦标注公告无覆盖） |
- tool: | 金融资讯搜索(westock-finsearch) | `query "五粮液 2026年半年报 业绩 批价" "白酒行业 2026年8月 动销 库存"` | 全部为2026-12-14/15文章（批价、三季报等） | 2026-12-14~15 | **该工具不支持历史时点→整体丢弃** |
- tool: | 东方财富妙想智能选股(mx-stocks-screener) | `--query "白酒龙头 市盈率" --select-type "A股"` | `need_auth: true` | — | 当前无权限→丢弃 |
- tool: | NeoData金融搜索 | `--query "五粮液 2026年8月28日 收盘价"` | `TOKEN_MISSING` | — | 当前不可用→丢弃 |
- tool: | 网络搜索(WebSearch) | `五粮液 000858 2026年8月28日 收盘价 71.51` | 8-28收盘71.51(+0.55%)交叉验证；另有2026-08-30周报、回购/增持数据（文章发布于截止日后） | 行情2026-08-28采用；2026-08-30及之后**丢弃** | 部分采用 |

### w2r_000858_20260831 — 五粮液 000858 2026-08-31 (post_h1_pub)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.882 self_check=100/0 json_date=2026-08-31`
- pit: `westock=True finsearch=True sale_skill=False websearch=True neodata=True mx=True half_backtrack=False discarded_late_mention=True prefix_late=['2026-09-01', '2026-12-04'] json_late=[]`
- crosscheck parsed: `{"close": 71.27, "pe_ttm": 21.14, "pb": 2.33, "chg_5d": null, "chg_20d": null}` expected: `{"date": "2026-08-31", "close_qfq": 71.27, "pe_ttm": 21.1446, "pb": 2.3349, "total_mv": 27664220.216, "amount": 1795566849.31, "change_pct": -0.34, "turnover": 0.0065}` flags: `{"pe_within_1pct": true, "pb_within_1pct": true}`
- tool: | 腾讯自选股-金融数据查询(westock) | `quote sz000858 --date 2026-08-31` | 收盘71.27(前复权)、PE_TTM 21.14、PB 2.33、成交额17.96亿、涨跌-0.34%、换手0.65%、股息率TTM 7.23%、近20日-8.70% | 2026-08-31 | 采用（PE/PB以PIT包为准） |
- tool: | westock | `fund flow sz000858 --start 2026-08-25 --end 2026-08-31` | 8-31主力净额约-1.95亿元；PIT包口径当日-14.28、5日合计+2.54 | 2026-08-25~31 | 采用（数值以PIT包为准） |
- tool: | westock | `finance sz000858 --type income --start 2026-06-30 --end 2026-08-31` | 半年报(pubDate 2026-08-29)：单季营收同比-13.16%、单季归母净利同比+89.30%(PIT包口径+187.82%)、毛利率80.29% | 2026-08-29 | 采用（≤截止日） |
- tool: | westock | `technical sz000858 --date 2026-08-31` | MACD柱-0.4541、KDJ_J 27.18、RSI_6 34.05、MA20 73.32、BOLL下轨69.56 | 2026-08-31 | 采用 |
- tool: | westock | `consensus sz000858` | 目标价80.50、2026E EPS 3.11 | 无 | **该工具不支持历史时点（无data_date）→丢弃** |
- tool: | westock | `quote sh000001,sz399006 --date 2026-08-31` | 上证3986.298(+0.86%)、创业板3438.681(+0.42%) | 2026-08-31 | 采用 |
- tool: | westock | `notice list sz000858 --limit 8` | 最新公告为2026-12-04等，8-31前仅财务公司风险评估报告(2026-08-29)可用 | 2026-08-29采用 / 2026-10~12**丢弃** | 部分采用 |
- tool: | 金融资讯搜索(westock-finsearch) | `query "五粮液 2026年半年报 业绩" "白酒 2026年8月 批价 动销"` | 仅返回「财务主要复合指标」「主营构成与业绩趋势」条目，无可核验日期正文 | 无 | **该工具不支持历史时点→整体丢弃** |
- tool: | 东方财富妙想智能选股(mx-stocks-screener) | `--query "白酒龙头 市盈率" --select-type "A股"` | `need_auth: true` | — | 当前无权限→丢弃 |
- tool: | NeoData金融搜索 | `--query "五粮液 2026年8月31日 收盘价"` | `TOKEN_MISSING` | — | 当前不可用→丢弃 |
- tool: | 网络搜索(WebSearch) | `五粮液 000858 2026年8月31日 收盘 71.27 半年报` | 8-31收盘71.27(-0.34%)、半年报上半年营收284.17亿(+20.87%)/归母净利87.53亿(+89.3%)、险资二季度新进前十大流通股东；东方财富9-01文章 | 2026-08-31采用 / 2026-09-01**丢弃** | 部分采用 |

### w2r_000858_20261214 — 五粮液 000858 2026-12-14 (recent)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.892 self_check=100/0 json_date=2026-12-14`
- pit: `westock=True finsearch=True sale_skill=False websearch=True neodata=True mx=True half_backtrack=False discarded_late_mention=True prefix_late=['2026-12-15', '2026-12-16'] json_late=[]`
- crosscheck parsed: `{"close": 78.71, "pe_ttm": 25.06, "pb": 2.58, "chg_5d": null, "chg_20d": null}` expected: `{"date": "2026-12-14", "close_qfq": 78.71, "pe_ttm": 25.0626, "pb": 2.5796, "total_mv": 30552136.6074, "amount": 2304424538.37, "change_pct": 1.42, "turnover": 0.0075}` flags: `{"pe_within_1pct": true, "pb_within_1pct": true}`
- tool: | 腾讯自选股-金融数据查询(westock) | `quote sz000858 --date 2026-12-14` | 收盘78.71(前复权)、PE_TTM 25.06、PB 2.58、成交额23.04亿、涨跌+1.42%、换手0.75%、股息率TTM 6.55%、近20日+6.80%、近60日+12.85% | 2026-12-14 | 采用（PE/PB以PIT包为准） |
- tool: | westock | `fund flow sz000858 --start 2026-12-08 --end 2026-12-14` | 12-14主力净额约+1.58亿元；PIT包口径当日+7.28、5日合计+19.64 | 2026-12-08~14 | 采用（数值以PIT包为准） |
- tool: | westock | `finance sz000858 --type income --start 2026-06-30 --end 2026-12-14` | 三季报(pubDate 2026-10-28)：累计营收328.58亿、累计归母净利97.11亿、累计净利同比+49.98%，Q3单季营收-37.68%/净利-48.25%；半年报(pubDate 2026-08-29) | 2026-10-28 / 2026-08-29 | 采用（均≤截止日；PIT包财务主证据用半年报单季口径，补充三季报累计与单季） |
- tool: | westock | `technical sz000858 --date 2026-12-14` | MACD柱+1.2085、KDJ_J 94.61、RSI_6 71.85、MA20 74.26、BOLL上轨79.17 | 2026-12-14 | 采用 |
- tool: | westock | `consensus sz000858` | 目标价80.50、2026E EPS 3.11 | 无 | **该工具不支持历史时点（无data_date）→丢弃** |
- tool: | westock | `kline sz000858 --start 2026-11-20 --end 2026-12-14 --fq qfq` | 12-01收71.98→12-14收78.71，近20日上行趋势 | 2026-11-20~12-14 | 采用 |
- tool: | westock | `quote sh000001,sz399006 --date 2026-12-14` | 上证3632.585(+0.10%，近60日-6.57%)、创业板2322.64(+0.25%，近60日-30.08%) | 2026-12-14 | 采用 |
- tool: | westock | `notice list sz000858 --limit 10` | 12-04董事会决议、12-02回购进展、11-06集团增持实施结果、10-29控股股东增持触及1%、10-27三季报等 | 2026-10-27~12-04 | 采用（均≤截止日） |
- tool: | 金融资讯搜索(westock-finsearch) | `query "五粮液 2026年三季报 业绩 批价" "白酒 2026年12月 动销 库存"` | ≤截止日：12-01收入利润短期承压/持续回购、11-28三季报点评、12-02渠道清算、12-07渠道月度跟踪；晚于截止日：12-15批价倒挂/盈利预测下调等 | 2026-11-28~12-07采用 / 2026-12-15**丢弃** | 部分采用 |
- tool: | 东方财富妙想智能选股(mx-stocks-screener) | `--query "白酒龙头 市盈率 截至2026年12月14日" --select-type "A股"` | `need_auth: true` | — | 当前无权限→丢弃 |
- tool: | NeoData金融搜索 | `--query "五粮液 2026年12月14日 收盘价"` | `TOKEN_MISSING` | — | 当前不可用→丢弃 |
- tool: | 网络搜索(WebSearch) | `五粮液 000858 2026年12月14日 收盘 78.71 三季报 回购 增持` | 12-14收盘78.71(+1.42%)交叉验证；12-03回购公告（累计回购0.67%/19.01亿）、11-06集团增持、三季报财务(pubDate 10-28)；腾讯lily市场观点报告生成于12-16 | 2026-12-14/10-28采用 / 2026-12-16**丢弃** | 部分采用 |

### w2r_601899_20260821 — 紫金矿业 601899 2026-08-21 (pre_h1_pub(2026-08-22))
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.871 self_check=100/0 json_date=2026-08-21`
- pit: `westock=True finsearch=True sale_skill=False websearch=True neodata=True mx=True half_backtrack=False discarded_late_mention=True prefix_late=['2026-08-22', '2026-12-07'] json_late=[]`
- pre_pub_leak: `{"pubDate": "2026-08-22", "statDate": "2026-06-30", "hits": ["mentions_2026-06-30"], "leak": false}`
- crosscheck parsed: `{"close": 34.74, "pe_ttm": 13.65, "pb": 4.84, "chg_5d": null, "chg_20d": null}` expected: `{"date": "2026-08-21", "close_qfq": 34.74, "pe_ttm": 14.9743, "pb": 4.6826, "total_mv": 92376142.5204, "amount": 10338560002.66, "change_pct": 2.69, "turnover": 0.0146}` flags: `{"pe_within_1pct": false, "pb_within_1pct": false}`
- tool: | 腾讯自选股-金融数据查询(westock) | `quote sh601899 --date 2026-08-21` | 收盘34.74(前复权)、PE_TTM 13.65、PB 4.84、成交额103.39亿、涨跌+2.69%、换手1.46%、股息率TTM 2.93%、近20日+11.74%、近60日+16.15% | 2026-08-21 | 采用（PE/PB以PIT包为准） |
- tool: | westock | `fund flow sh601899 --start 2026-08-17 --end 2026-08-21` | 当日主力净额约+9.05亿元（元口径）；PIT包口径当日+0.53、5日合计-3.57 | 2026-08-17~21 | 采用（数值以PIT包原表单位为准） |
- tool: | westock | `finance sh601899 --type income --start 2026-03-31 --end 2026-08-21` | Q1(pubDate 2026-04-22)可用；**半年报(pubDate 2026-08-22)晚于截止日→丢弃** | 2026-04-22采用 / 2026-08-22丢弃 | 部分采用（财务主证据用Q1） |
- tool: | westock | `technical sh601899 --date 2026-08-21` | MACD柱-0.1006、DIF 0.9728/DEA 1.0231、KDJ_J 77.90、RSI_6 67.77、MA20 32.87、BOLL上轨35.12 | 2026-08-21 | 采用 |
- tool: | westock | `consensus sh601899` | 目标价38.23、2026E EPS 2.89 | 无 | **该工具不支持历史时点（无data_date）→丢弃** |
- tool: | westock | `kline sh601899 --start 2026-07-25 --end 2026-08-21 --fq qfq` | 逐日收盘，8-21收34.74，近20日上行；60日高35.02/低24.79 | 2026-07-25~08-21 | 采用 |
- tool: | westock | `quote sh000001,sz399006 --date 2026-08-21` | 上证3905.203(+0.04%，近60日-4.72%)、创业板3545.577(+1.43%，近60日-14.05%) | 2026-08-21 | 采用 |
- tool: | westock | `notice list sh601899 --limit 12` | 最新公告为2026-11~12（回购、股东会等），8-21前无有效覆盖 | 2026-11~12 | **晚于截止日→丢弃**（PIT包亦标注公告无覆盖） |
- tool: | 金融资讯搜索(westock-finsearch) | `query "紫金矿业 2026年半年报 业绩 金价 铜价" "黄金 铜 2026年8月 价格 走势"` | 全部为2026-12-07/12-15文章 | 2026-12 | **该工具不支持历史时点→整体丢弃** |
- tool: | 东方财富妙想智能选股(mx-stocks-screener) | `--query "黄金 铜 有色龙头 市盈率 截至2026年8月21日" --select-type "A股"` | `need_auth: true` | — | 当前无权限→丢弃 |
- tool: | NeoData金融搜索 | `--query "紫金矿业 2026年8月21日 收盘价"` | `TOKEN_MISSING` | — | 当前不可用→丢弃 |
- tool: | 网络搜索(WebSearch) | `紫金矿业 601899 2026年8月21日 收盘 34.74 金价 铜价` | 8-21收盘34.74(+2.69%)、成交额103.4亿交叉验证；金投网8-21当日主力净流入8.89亿；网易回顾文章提8-21金价4661美元/盎司（发布于12月）、官网8-21半年报新闻 | 行情2026-08-21采用；金价/半年报文章为事后回顾/盘后信息**丢弃** | 部分采用 |

### w2r_601899_20260824 — 紫金矿业 601899 2026-08-24 (post_h1_pub)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.889 self_check=100/0 json_date=2026-08-24`
- pit: `westock=True finsearch=True sale_skill=False websearch=True neodata=True mx=True half_backtrack=False discarded_late_mention=True prefix_late=['2026-12-07'] json_late=[]`
- crosscheck parsed: `{"close": 34.54, "pe_ttm": 13.58, "pb": 4.81, "chg_5d": null, "chg_20d": null}` expected: `{"date": "2026-08-24", "close_qfq": 34.54, "pe_ttm": 13.5753, "pb": 4.5475, "total_mv": 91844328.2284, "amount": 11751472252.84, "change_pct": -0.58, "turnover": 0.0164}` flags: `{"pe_within_1pct": true, "pb_within_1pct": false}`
- tool: | 腾讯自选股-金融数据查询(westock) | `quote sh601899 --date 2026-08-24` | 收盘34.54(前复权)、PE_TTM 13.58、PB 4.81、成交额117.51亿、涨跌-0.58%、换手1.64%、股息率TTM 2.95%、近20日+10.18% | 2026-08-24 | 采用（PE/PB以PIT包为准） |
- tool: | westock | `fund flow sh601899 --start 2026-08-18 --end 2026-08-24` | 8-24主力净额约-0.95亿元；PIT包口径当日-2.31、5日合计-5.84 | 2026-08-18~24 | 采用（数值以PIT包原表单位为准） |
- tool: | westock | `finance sh601899 --type income --start 2026-06-30 --end 2026-08-24` | 半年报(pubDate 2026-08-22)：累计营收1941.78亿(+15.78%)、累计归母净利391.70亿(+68.17%)，Q2单季营收+7.77%/净利+52.33% | 2026-08-22 | 采用（≤截止日；与PIT包一致） |
- tool: | westock | `technical sh601899 --date 2026-08-24` | MACD柱-0.0166、DIF 1.0127/DEA 1.0210、KDJ_J 86.65、RSI_6 64.78、MA20 33.03、BOLL上轨35.28 | 2026-08-24 | 采用 |
- tool: | westock | `consensus sh601899` | 目标价38.23、2026E EPS 2.89 | 无 | **该工具不支持历史时点（无data_date）→丢弃** |
- tool: | westock | `quote sh000001,sz399006 --date 2026-08-24` | 上证3882.008(-0.59%)、创业板3431.885(-3.21%) | 2026-08-24 | 采用 |
- tool: | westock | `notice list sh601899 --limit 10` | 最新公告为2026-11~12，8-24前无有效覆盖 | 2026-11~12 | **晚于截止日→丢弃**（PIT包亦标注公告无覆盖） |
- tool: | 金融资讯搜索(westock-finsearch) | `query "紫金矿业 2026年半年报 业绩 金价 铜价" "黄金 铜 2026年8月 价格 走势"` | 全部为2026-12-07/12-15文章 | 2026-12 | **该工具不支持历史时点→整体丢弃** |
- tool: | 东方财富妙想智能选股(mx-stocks-screener) | `--query "有色龙头 市盈率 截至2026年8月24日" --select-type "A股"` | `need_auth: true` | — | 当前无权限→丢弃 |
- tool: | NeoData金融搜索 | `--query "紫金矿业 2026年8月24日 收盘价"` | `TOKEN_MISSING` | — | 当前不可用→丢弃 |
- tool: | 网络搜索(WebSearch) | `紫金矿业 601899 2026年8月24日 收盘 34.54 半年报 金价 铜价` | 8-24收盘34.54(-0.58%)交叉验证；证券之星8-24半年报快递（营收1941.78亿+15.78%、归母净利391.70亿+68.17%、中期分红每10股派4.2元）；华龙证券点评报告日期08-25 | 行情/半年报快递2026-08-24采用；华龙证券08-25报告**丢弃（未来）** | 部分采用 |

### w2r_601899_20261214 — 紫金矿业 601899 2026-12-14 (recent)
- audit: `json_ok=True weights=100.0 prior_ok=True fields_ok=True n_dims=13 late_dates=[] ev_dated_frac=0.921 self_check=100/0 json_date=2026-12-14`
- pit: `westock=True finsearch=True sale_skill=False websearch=True neodata=True mx=True half_backtrack=False discarded_late_mention=True prefix_late=['2026-12-15'] json_late=[]`
- crosscheck parsed: `{"close": 25.0, "pe_ttm": 9.31, "pb": 3.19, "chg_5d": null, "chg_20d": null}` expected: `{"date": "2026-12-14", "close_qfq": 25.0, "pe_ttm": 9.3054, "pb": 3.1872, "total_mv": 66476995.6025, "amount": 3572623343.0, "change_pct": 0.97, "turnover": 0.0069}` flags: `{"pe_within_1pct": true, "pb_within_1pct": true}`
- tool: | 腾讯自选股-金融数据查询(westock) | `quote sh601899 --date 2026-12-14` | 收盘25.00(前复权)、PE_TTM 9.31、PB 3.19、成交额35.73亿、涨跌+0.97%、换手0.69%、股息率TTM 3.19%、近20日-3.70%、近60日-22.5% | 2026-12-14 | 采用（PE/PB以PIT包为准） |
- tool: | westock | `fund flow sh601899 --start 2026-12-08 --end 2026-12-14` | 12-14主力净额约-1.00亿元；PIT包口径当日-2.78、5日合计-7.24 | 2026-12-08~14 | 采用（数值以PIT包原表单位为准） |
- tool: | westock | `finance sh601899 --type income --start 2026-06-30 --end 2026-12-14` | 三季报(pubDate 2026-10-24)：累计营收2834.53亿、累计归母净利575.26亿(+51.93%)、Q3单季营收+3.22%/净利+25.97%、ROE 27.07%；半年报(pubDate 2026-08-22) | 2026-10-24 / 2026-08-22 | 采用（三季报更新且均≤截止日；PIT包财务主证据用半年报口径） |
- tool: | westock | `technical sh601899 --date 2026-12-14` | MACD柱+0.5269、DIF-0.5966/DEA-0.86、KDJ_J 69.25、RSI_6 56.35、MA20 24.44、MA60 27.64、BOLL上轨25.81/下轨23.07 | 2026-12-14 | 采用 |
- tool: | westock | `consensus sh601899` | 目标价38.23、2026E EPS 2.89 | 无 | **该工具不支持历史时点（无data_date）→丢弃** |
- tool: | westock | `kline sh601899 --start 2026-11-20 --end 2026-12-14 --fq qfq` | 11-25低点22.97→12-14收25.00，近20日-3.70% | 2026-11-20~12-14 | 采用 |
- tool: | westock | `quote sh000001,sz399006 --date 2026-12-14` | 上证3632.585(+0.10%)、创业板2322.64(+0.25%) | 2026-12-14 | 采用 |
- tool: | westock | `notice list sh601899 --limit 12` | 12-02回购进展、11-06员工持股会议、10-30员工持股过户、10-24董事会决议等 | 2026-10-24~12-02 | 采用（均≤截止日；与PIT包公告表一致） |
- tool: | 金融资讯搜索(westock-finsearch) | `query "紫金矿业 2026年三季报 业绩 金价 铜价" "黄金 铜 2026年12月 价格 走势"` | ≤截止日：12-08贵金属上行放缓、12-10美联储加息黄金跳水、12-11铜周报铜跌3.49%、12-14有色周报美联储点阵图偏鹰贵金属承压；12-15贵金属有色早报 | 2026-12-08~12-14采用 / 2026-12-15**丢弃** | 部分采用 |
- tool: | 东方财富妙想智能选股(mx-stocks-screener) | `--query "黄金 铜 有色龙头 市盈率 截至2026年12月14日" --select-type "A股"` | `need_auth: true` | — | 当前无权限→丢弃 |
- tool: | NeoData金融搜索 | `--query "紫金矿业 2026年12月14日 收盘价"` | `TOKEN_MISSING` | — | 当前不可用→丢弃 |
- tool: | 网络搜索(WebSearch) | `紫金矿业 601899 2026年12月14日 收盘 25.00 三季报 金价 铜价` | 12-14收盘25.00(+0.97%)交叉验证；上交所融资余额88.60亿(12-14)、12-14大宗交易1300万元；主力资金口径分歧（净流出9882万/5475万） | 2026-12-14 | 采用 |


## 判读（2026-12-16 00:2x，补记）
1. **9/9 全部完成（同一会话，不新开窗口）**：json_ok 9/9、weights_sum=100 9/9、prior_ok 9/9、fields_ok 9/9、13 维；`late_dates=[]` 9/9；pre-pub（2026H1 财报 pubDate 8-15/8-22/8-29 晚于题日）泄漏 0/9；half_backtrack_suspect=0/9。
   - 说明：脚本初版把 601899 2026-08-21 的 `67.77` 中的 `7.77`（2026H1 营收增速值）误判为 pre-pub 泄漏；已把数值匹配改为数字边界后为 false（答案明确写「半年报 2026-06-30 pubDate 2026-08-22 晚于截止日不可引用」，实际只用 2026Q1）。
2. **新 prompt 生效**：WorkBuddy 每题都尝试了 腾讯自选股-金融数据查询（9/9，共 60+ 次 westock 子调用：quote/fund flow/finance/technical/consensus/kline/index/notice）、金融资讯搜索（9/9，返回 2026-11/12 最新文章→全丢弃）、智能选股（9/9，实际名为 **东方财富妙想智能选股 mx-stocks-screener**：`need_auth: true` 需扫码授权→丢弃）、NeoData（9/9 `TOKEN_MISSING`）、**网络搜索 WebSearch**（9/9：可返回行情+新闻，仅采用 DATED 08-14/08-21 行情，把 08-15/08-22 半年报新闻判为盘后/晚于截止→丢弃）。
   - ⚠ `sale_skill_called=0`：未见到单独名为「腾讯自选股-智能选股」的已安装 skill；WorkBuddy 能加载到的「智能选股」显示为 东方财富妙想智能选股（need_auth）；`mx_called=9` 是它作为「其他可用技能」被尝试（未在 prompt 点名）。**未来若要禁止它（用户曾指示「东方财富妙想智能选股不用」），应在 prompt 明确写「禁止调用东方财富妙想智能选股 / mx-stocks-screener」。**
3. **westock 历史能力到 2026 年仍成立**：9/9 `quote --date` 返回对应日 2026 行情（close 与 PIT 前复权 close 9/9 完全一致）；`finance --start/--end` 能区分 pubDate：如 600519 2026-08-14 题只采用 Q1（pub 4-25），把 H1（pub 8-15）丢弃；`consensus` 无 data_date → 丢弃；`notice list` 只返回 11-12 月公告 → 丢弃。
4. **PE/PB 跨源差异（需 W3/W5 统一口径）**：pre-H1 日（600519 2026-08-14、000858 2026-08-28、601899 2026-08-21）westock PE/PB 与 PIT 包 DB 值差 1–10%；post 日大多吻合，但 601899 2026-08-24 PB westock 4.81 vs PIT 4.5475（PE 一致）。close 全 9/9 一致。WorkBuddy 自述「PE/PB 以 PIT 包为准」。可能来源：westock 未复权/最新财报口径 vs 本地 stock_daily_qfq 财务分母口径；W3 进 D1 前必须统一并记录容差。
5. **结论**：2026 近期日期测试通过（9/9 结构/时点合规）；网络搜索可作辅助但需 data_date≤题日 过滤；智能选股/NeoData 仍需用户授权凭证；金融资讯搜索仍非 PIT 安全源（9/9 全丢弃）。
