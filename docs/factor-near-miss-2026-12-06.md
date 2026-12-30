# Factor near-miss report

factors=29  PASS=0

| factor | verdict | gates passed | failed gates |
|---|---|---|---|
| amihud_illiq | FAIL | 8/10 | test动态成本后净超额显著为正(net_t>=2), DSR>=0.95(去膨胀,T=45) |
| gap | FAIL | 7/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), DSR>=0.95(去膨胀,T=45) |
| idio_skewness | FAIL | 7/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), DSR>=0.95(去膨胀,T=45) |
| moneyflow_surge | FAIL | 7/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), DSR>=0.95(去膨胀,T=45) |
| composite | FAIL | 7/11 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), vs最强单分量有增量, DSR>=0.95(去膨胀,T=61) |
| asset_growth | FAIL | 6/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), 置换p<0.05, DSR>=0.95(去膨胀,T=45) |
| debt_to_asset | FAIL | 6/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), 置换p<0.05, DSR>=0.95(去膨胀,T=61) |
| fpit_sale_exp_ratio | FAIL | 6/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), 置换p<0.05, DSR>=0.95(去膨胀,T=61) |
| rating_upgrade | FAIL | 6/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), 置换p<0.05, DSR>=0.95(去膨胀,T=45) |
| close_pos | FAIL | 5/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), train/test同号, 置换p<0.05, DSR>=0.95(去膨胀,T=61) |
| fpit_sue | FAIL | 5/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), train/test同号, 置换p<0.05, DSR>=0.95(去膨胀,T=61) |
| turnover_zscore | FAIL | 5/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), train/test同号, 置换p<0.05, DSR>=0.95(去膨胀,T=45) |
| fpit_nonop_dep | FAIL | 4/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), train/test同号, 子区间符号一致>=0.75, 置换p<0.05, DSR>=0.95(去膨胀,T=61) |
| holder_change | FAIL | 4/10 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), train/test同号, 子区间符号一致>=0.75, 置换p<0.05, DSR>=0.95(去膨胀,T=45) |
| ret_vol | FAIL | 1/5 | test超额>0且|t|>=2, test扣费仍正, 子区间符号一致>=0.75, 置换p<0.05 |
| accrual_proxy | — | 0/0 | — |
| analyst_net_upgrade_momentum | — | 0/0 | — |
| idio_vol | — | 0/0 | — |
| insider_net_persistence | — | 0/0 | — |
| profit_revenue_gap | — | 0/0 | — |
| updown_vol_ratio | — | 0/0 | — |
| accrual_quality | FAIL | 0/0 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), DSR>=0.95(去膨胀,T=176) |
| session_return_split | FAIL | 0/0 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), DSR>=0.95(去膨胀,T=179) |
| asset_growth_neg | FAIL | 0/0 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), 子区间符号一致>=0.75, 置换p<0.05, DSR>=0.95(去膨胀,T=174) |
| flow_price_divergence | FAIL | 0/0 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), 子区间符号一致>=0.75, 置换p<0.05, DSR>=0.95(去膨胀,T=178) |
| inventory_buildup | FAIL | 0/0 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), 子区间符号一致>=0.75, 置换p<0.05, DSR>=0.95(去膨胀,T=177) |
| rel_ret | FAIL | 0/5 | test超额>0且|t|>=2, test扣费仍正, train/test同号, 子区间符号一致>=0.75, 置换p<0.05 |
| insider_accumulation | FAIL | 0/0 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), train/test同号, 子区间符号一致>=0.75, 置换p<0.05, DSR>=0.95(去膨胀,T=180) |
| peg_ratio | FAIL | 0/0 | test超额>0且|t|>=2, test动态成本后净超额显著为正(net_t>=2), train/test同号, 子区间符号一致>=0.75, 置换p<0.05, DSR>=0.95(去膨胀,T=175), 缺失机制随机(覆盖子集无系统偏倚) |
