# 主库全表盘点（market_data.db）

> 生成: `scripts/db_inventory.py` · 共 95 表（跳过北向 2 张）· 总行数 80,237,862

| 表 | 行数 | 列数 | 主键 | 关联键 |
|---|---:|---:|---|---|
| `stock_daily` | 11,573,706 | 19 | id | code,date |
| `stock_daily_qfq_2018_adj` | 11,519,065 | 3 | ts_code,date | ts_code,date |
| `stock_daily_qfq` | 11,428,663 | 15 | code,date | code,date |
| `money_flow_daily` | 11,308,811 | 7 | symbol,date | symbol,date |
| `stock_daily_qfq_2018_tmp` | 11,102,650 | 15 | code,date | code,date |
| `valuation_baostock_hist` | 5,643,755 | 8 | symbol,date | symbol,date |
| `stock_daily_qfq_adj` | 5,351,968 | 3 | ts_code,date | ts_code,date |
| `stock_daily_qfq_new` | 4,983,519 | 11 | code,date | code,date |
| `fund_holdings` | 2,172,948 | 11 | id | - |
| `dragon_tiger_seat` | 1,556,440 | 11 | id | date,code |
| `analyst_rating` | 941,623 | 9 | - | code,report_date |
| `block_trades` | 580,701 | 13 | id | date,code |
| `holder_number` | 559,767 | 4 | code,ann_date,end_date | code,ann_date,end_date |
| `daily_basic_monthly` | 477,306 | 11 | ts_code,trade_date | ts_code,trade_date |
| `fundamental_indicators` | 211,842 | 32 | code,report_date | code,report_date |
| `dragon_tiger` | 180,145 | 13 | id | date,code |
| `futures_daily` | 175,106 | 12 | symbol,trade_date | symbol,trade_date |
| `limitup_pool_ths` | 87,952 | 16 | trade_date,code | trade_date,code |
| `limitup_pool_mairui` | 77,898 | 17 | trade_date,dm | trade_date |
| `index_daily` | 53,774 | 13 | id | code,date |
| `observation_factor_pnl` | 31,185 | 7 | factor,date | date |
| `observation_auction` | 30,400 | 19 | date,thscode | date |
| `itick_daily` | 29,567 | 11 | product,symbol,trade_date | symbol,trade_date |
| `funds` | 27,342 | 9 | code | code |
| `etf_premium_daily` | 22,395 | 5 | symbol,date | symbol,date |
| `concept_member_snapshot` | 20,170 | 3 | snapshot_date,code,concept_name | code |
| `stock_board_concept` | 18,055 | 3 | code,concept_name,src | code |
| `limitup_seal` | 17,688 | 8 | code,date | code,date |
| `_fund_holdings_progress` | 10,695 | 4 | fund_code | - |
| `stocks` | 7,673 | 13 | code | code |
| `_sina_mf_progress` | 6,887 | 3 | code | code |
| `environment_research` | 5,197 | 12 | date,version | date |
| `pre_gate_signals` | 3,533 | 10 | id | date,symbol |
| `margin_trading` | 2,601 | 10 | id | date |
| `news_articles` | 2,224 | 11 | id | - |
| `news_sentiments` | 2,224 | 8 | id | - |
| `gate_rejections` | 1,953 | 13 | id | date,symbol |
| `macro_data` | 1,774 | 3 | indicator,period | - |
| `valuation_daily` | 1,219 | 10 | symbol,date | symbol,date |
| `limitup_pool_daily` | 1,139 | 19 | trade_date,code | trade_date,code |
| `valuation_baostock_daily` | 937 | 8 | symbol,date | symbol,date |
| `sim_orders` | 924 | 16 | id | portfolio_id,symbol |
| `observation_plate_boom` | 900 | 11 | date,msg_id,plate_code | date |
| `observation_ths_hot` | 500 | 10 | date,symbol_code | date |
| `policy_events` | 414 | 14 | id | - |
| `_concept_board_progress` | 375 | 2 | concept_name | - |
| `_concept_snapshot_state` | 375 | 2 | concept_name | - |
| `sim_trades` | 342 | 13 | id | portfolio_id,symbol |
| `observation_uplimit_reason` | 265 | 5 | date,stock_code | date |
| `attribution_stats` | 204 | 6 | id | date |
| `pending_orders` | 149 | 15 | id | symbol |
| `observation_daban_opportunity` | 142 | 12 | date,code | date,code |
| `goal_ledger` | 93 | 9 | id | date,symbol |
| `daily_briefings` | 92 | 15 | id | date |
| `weakness_ranking_history` | 82 | 8 | id | date |
| `observation_plate_rank` | 75 | 13 | date,plate_type,plate_code | date |
| `sim_daily_snapshots` | 71 | 16 | id | portfolio_id,date |
| `observation_deadzone_env_state` | 56 | 12 | factor,axis,bucket | - |
| `t1_settlement` | 40 | 2 | portfolio_id,date | portfolio_id,date |
| `sim_daily_snapshots_bak_20260825` | 39 | 15 | - | portfolio_id,date |
| `factor_interventions` | 35 | 7 | id | - |
| `factor_registry` | 35 | 5 | factor | - |
| `strategy_signals` | 30 | 12 | id | date,symbol |
| `observation_sentiment` | 23 | 8 | date | date |
| `exec_orders` | 19 | 12 | id | symbol |
| `factor_hypotheses` | 17 | 15 | id | - |
| `llm_call_log` | 15 | 9 | id | date |
| `observation_ai_report` | 10 | 8 | post_id | - |
| `exec_repos` | 8 | 9 | id | symbol |
| `exec_account` | 7 | 6 | id | - |
| `market_indices` | 7 | 5 | code | code |
| `environment_daily` | 6 | 11 | date | date |
| `exec_events` | 4 | 4 | account_id,event_date,event_type,symbol | event_date,symbol |
| `observation_deadzone_state` | 4 | 11 | factor | - |
| `observation_seal_quality` | 3 | 10 | date | date |
| `sim_portfolios` | 2 | 9 | id | - |
| `exec_dividend_state` | 1 | 6 | account_id,symbol,end_date | symbol,end_date |
| `observation_overseas_macro` | 1 | 16 | date | date |
| `_lock_probe` | 0 | 1 | - | - |
| `_t1` | 0 | 3 | a | - |
| `agent_decisions` | 0 | 11 | id | date |
| `agent_memories` | 0 | 14 | id | date |
| `backtest_runs` | 0 | 25 | id | end_date |
| `bond_daily` | 0 | 7 | id | code,date |
| `bonds` | 0 | 10 | code | code |
| `corporate_actions` | 0 | 12 | portfolio_id,symbol,end_date | portfolio_id,symbol,end_date,ex_date |
| `exec_fills` | 0 | 13 | id | symbol |
| `exec_nav` | 0 | 3 | account_id,ts | - |
| `exec_positions` | 0 | 5 | account_id,symbol | symbol |
| `fund_daily` | 0 | 10 | id | code,date |
| `market_regimes` | 0 | 7 | id | end_date |
| `observation_policy_events` | 0 | 7 | date,title | date |
| `sector_performances` | 0 | 9 | id | date |
| `sim_positions` | 0 | 13 | id | portfolio_id,symbol |
| `trading_calendar` | 0 | 8 | date | date |

## 列定义

### `_concept_board_progress`  (375 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `concept_name` | TEXT |  | ✓ |
| `updated_at` | TEXT |  |  |

### `_concept_snapshot_state`  (375 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `concept_name` | TEXT |  | ✓ |
| `last_snapshot_date` | TEXT |  |  |

### `_fund_holdings_progress`  (10,695 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `fund_code` | TEXT |  | ✓ |
| `years` | TEXT |  |  |
| `updated_at` | TEXT |  |  |
| `fund_type` | TEXT |  |  |

### `_lock_probe`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `x` | INTEGER |  |  |

### `_sina_mf_progress`  (6,887 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | TEXT |  | ✓ |
| `bars_inserted` | INTEGER |  |  |
| `updated_at` | TEXT |  |  |

### `_t1`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `a` | TEXT |  | ✓ |
| `b` | INT |  |  |
| `c` | INT |  |  |

### `agent_decisions`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `date` | DATE |  |  |
| `session_id` | VARCHAR(64) |  |  |
| `step` | VARCHAR(32) | ✓ |  |
| `input_json` | TEXT |  |  |
| `output_json` | TEXT |  |  |
| `llm_model` | VARCHAR(64) |  |  |
| `llm_tokens` | INTEGER |  |  |
| `llm_cost` | FLOAT |  |  |
| `latency_ms` | INTEGER |  |  |
| `created_at` | DATETIME |  |  |

### `agent_memories`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `date` | DATE |  |  |
| `category` | VARCHAR(32) | ✓ |  |
| `title` | VARCHAR(256) | ✓ |  |
| `content` | TEXT |  |  |
| `context_json` | TEXT |  |  |
| `embedding` | BLOB |  |  |
| `outcome` | TEXT |  |  |
| `outcome_detail` | TEXT |  |  |
| `reflection` | TEXT |  |  |
| `importance` | FLOAT | ✓ |  |
| `access_count` | INTEGER | ✓ |  |
| `last_accessed` | DATETIME |  |  |
| `created_at` | DATETIME |  |  |

### `analyst_rating`  (941,623 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | TEXT | ✓ |  |
| `report_date` | TEXT | ✓ |  |
| `org_name` | TEXT |  |  |
| `rating` | TEXT |  |  |
| `rating_score` | REAL |  |  |
| `max_price` | REAL |  |  |
| `min_price` | REAL |  |  |
| `quarter` | TEXT |  |  |
| `rating_change` | TEXT |  |  |

### `attribution_stats`  (204 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `date` | TEXT | ✓ |  |
| `dimension` | TEXT | ✓ |  |
| `scenario` | TEXT | ✓ |  |
| `detail` | TEXT | ✓ |  |
| `count` | INTEGER | ✓ |  |

### `backtest_runs`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `run_name` | VARCHAR(128) | ✓ |  |
| `strategy_name` | VARCHAR(64) | ✓ |  |
| `start_date` | DATE | ✓ |  |
| `end_date` | DATE | ✓ |  |
| `initial_capital` | FLOAT | ✓ |  |
| `final_capital` | FLOAT |  |  |
| `total_return` | FLOAT |  |  |
| `annual_return` | FLOAT |  |  |
| `sharpe_ratio` | FLOAT |  |  |
| `sortino_ratio` | FLOAT |  |  |
| `max_drawdown` | FLOAT |  |  |
| `calmar_ratio` | FLOAT |  |  |
| `win_rate` | FLOAT |  |  |
| `avg_win` | FLOAT |  |  |
| `avg_loss` | FLOAT |  |  |
| `profit_factor` | FLOAT |  |  |
| `total_trades` | INTEGER |  |  |
| `winning_trades` | INTEGER |  |  |
| `losing_trades` | INTEGER |  |  |
| `params_json` | TEXT |  |  |
| `equity_curve_json` | TEXT |  |  |
| `trade_log_json` | TEXT |  |  |
| `notes` | TEXT |  |  |
| `created_at` | DATETIME |  |  |

### `block_trades`  (580,701 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `date` | TEXT |  |  |
| `code` | TEXT |  |  |
| `name` | TEXT |  |  |
| `deal_price` | REAL |  |  |
| `premium_ratio` | REAL |  |  |
| `deal_volume` | REAL |  |  |
| `deal_amt` | REAL |  |  |
| `buyer_name` | TEXT |  |  |
| `seller_name` | TEXT |  |  |
| `close_price` | REAL |  |  |
| `change_pct` | REAL |  |  |
| `created_at` | TEXT |  |  |

### `bond_daily`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `code` | VARCHAR(16) | ✓ |  |
| `date` | DATE | ✓ |  |
| `close` | FLOAT |  |  |
| `ytm` | FLOAT |  |  |
| `volume` | FLOAT |  |  |
| `change_pct` | FLOAT |  |  |

### `bonds`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | VARCHAR(16) | ✓ | ✓ |
| `name` | VARCHAR(128) | ✓ |  |
| `bond_type` | VARCHAR(32) | ✓ |  |
| `issuer` | VARCHAR(128) |  |  |
| `issue_date` | DATE |  |  |
| `maturity_date` | DATE |  |  |
| `coupon_rate` | FLOAT |  |  |
| `par_value` | FLOAT |  |  |
| `rating` | VARCHAR(16) |  |  |
| `updated_at` | DATETIME |  |  |

### `concept_member_snapshot`  (20,170 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `snapshot_date` | TEXT | ✓ | ✓ |
| `code` | TEXT | ✓ | ✓ |
| `concept_name` | TEXT | ✓ | ✓ |

### `corporate_actions`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `portfolio_id` | INTEGER |  | ✓ |
| `symbol` | TEXT |  | ✓ |
| `end_date` | TEXT |  | ✓ |
| `ex_date` | TEXT |  |  |
| `cash_div` | REAL |  |  |
| `stk_div` | REAL |  |  |
| `cash_credited` | REAL |  |  |
| `shares_before` | REAL |  |  |
| `shares_after` | REAL |  |  |
| `applied_at` | TEXT |  |  |
| `split_done` | INTEGER | ✓ |  |
| `dividend_done` | INTEGER | ✓ |  |

### `daily_basic_monthly`  (477,306 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `ts_code` | TEXT |  | ✓ |
| `trade_date` | TEXT |  | ✓ |
| `close` | REAL |  |  |
| `dv_ttm` | REAL |  |  |
| `dv_ratio` | REAL |  |  |
| `pe_ttm` | REAL |  |  |
| `pb` | REAL |  |  |
| `ps_ttm` | REAL |  |  |
| `total_mv` | REAL |  |  |
| `circ_mv` | REAL |  |  |
| `turnover_rate` | REAL |  |  |

### `daily_briefings`  (92 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `date` | DATE | ✓ |  |
| `market_summary` | TEXT |  |  |
| `index_perf_json` | TEXT |  |  |
| `sector_rot_json` | TEXT |  |  |
| `northbound_json` | TEXT |  |  |
| `policy_json` | TEXT |  |  |
| `key_news_json` | TEXT |  |  |
| `sentiment_json` | TEXT |  |  |
| `risk_events_json` | TEXT |  |  |
| `opportunities_json` | TEXT |  |  |
| `signals_json` | TEXT |  |  |
| `llm_model` | TEXT |  |  |
| `llm_tokens` | TEXT |  |  |
| `generated_at` | TEXT |  |  |

### `dragon_tiger`  (180,145 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `date` | DATE | ✓ |  |
| `code` | VARCHAR(16) | ✓ |  |
| `name` | VARCHAR(64) |  |  |
| `reason` | VARCHAR(256) |  |  |
| `buy_amount` | FLOAT |  |  |
| `sell_amount` | FLOAT |  |  |
| `net_amount` | FLOAT |  |  |
| `turnover_today` | FLOAT |  |  |
| `close` | FLOAT |  |  |
| `change_pct` | FLOAT |  |  |
| `detail_json` | TEXT |  |  |
| `created_at` | DATETIME |  |  |

### `dragon_tiger_seat`  (1,556,440 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `date` | TEXT |  |  |
| `code` | TEXT |  |  |
| `name` | TEXT |  |  |
| `seat_name` | TEXT |  |  |
| `seat_type` | TEXT |  |  |
| `buy` | REAL |  |  |
| `sell` | REAL |  |  |
| `net` | REAL |  |  |
| `reason` | TEXT |  |  |
| `created_at` | TEXT |  |  |

### `environment_daily`  (6 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT |  | ✓ |
| `trend` | TEXT |  |  |
| `trend_raw` | REAL |  |  |
| `drawdown` | TEXT |  |  |
| `drawdown_raw` | REAL |  |  |
| `volatility` | TEXT |  |  |
| `volatility_raw` | REAL |  |  |
| `breadth` | TEXT |  |  |
| `breadth_raw` | REAL |  |  |
| `leverage` | TEXT |  |  |
| `leverage_raw` | REAL |  |  |

### `environment_research`  (5,197 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT |  | ✓ |
| `version` | TEXT |  | ✓ |
| `trend` | TEXT |  |  |
| `trend_raw` | REAL |  |  |
| `drawdown` | TEXT |  |  |
| `drawdown_raw` | REAL |  |  |
| `volatility` | TEXT |  |  |
| `volatility_raw` | REAL |  |  |
| `breadth` | TEXT |  |  |
| `breadth_raw` | REAL |  |  |
| `leverage` | TEXT |  |  |
| `leverage_raw` | REAL |  |  |

### `etf_premium_daily`  (22,395 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `symbol` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `price` | REAL |  |  |
| `iopv` | REAL |  |  |
| `premium_rate` | REAL |  |  |

### `exec_account`  (7 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `name` | TEXT | ✓ |  |
| `initial_cash` | REAL | ✓ |  |
| `cash` | REAL | ✓ |  |
| `frozen` | REAL | ✓ |  |
| `created_at` | TEXT | ✓ |  |

### `exec_dividend_state`  (1 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `account_id` | INTEGER | ✓ | ✓ |
| `symbol` | TEXT | ✓ | ✓ |
| `end_date` | TEXT | ✓ | ✓ |
| `shares_before` | REAL | ✓ |  |
| `split_done` | INTEGER | ✓ |  |
| `dividend_done` | INTEGER | ✓ |  |

### `exec_events`  (4 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `account_id` | INTEGER | ✓ | ✓ |
| `event_date` | TEXT | ✓ | ✓ |
| `event_type` | TEXT | ✓ | ✓ |
| `symbol` | TEXT | ✓ | ✓ |

### `exec_fills`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `account_id` | INTEGER | ✓ |  |
| `ts` | TEXT | ✓ |  |
| `action` | TEXT | ✓ |  |
| `symbol` | TEXT | ✓ |  |
| `qty` | REAL | ✓ |  |
| `signal_price` | REAL |  |  |
| `fill_price` | REAL | ✓ |  |
| `slippage_bps` | REAL |  |  |
| `commission` | REAL | ✓ |  |
| `stamp_tax` | REAL | ✓ |  |
| `transfer_fee` | REAL | ✓ |  |
| `note` | TEXT |  |  |

### `exec_nav`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `account_id` | INTEGER | ✓ | ✓ |
| `ts` | TEXT | ✓ | ✓ |
| `nav` | REAL | ✓ |  |

### `exec_orders`  (19 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `account_id` | INTEGER | ✓ |  |
| `ts` | TEXT | ✓ |  |
| `action` | TEXT | ✓ |  |
| `symbol` | TEXT |  |  |
| `qty` | REAL |  |  |
| `price` | REAL |  |  |
| `fee` | REAL | ✓ |  |
| `cash_delta` | REAL | ✓ |  |
| `frozen_delta` | REAL | ✓ |  |
| `status` | TEXT | ✓ |  |
| `note` | TEXT |  |  |

### `exec_positions`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `account_id` | INTEGER | ✓ | ✓ |
| `symbol` | TEXT | ✓ | ✓ |
| `qty` | REAL | ✓ |  |
| `available_qty` | REAL | ✓ |  |
| `avg_cost` | REAL | ✓ |  |

### `exec_repos`  (8 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `account_id` | INTEGER | ✓ |  |
| `ts` | TEXT | ✓ |  |
| `symbol` | TEXT | ✓ |  |
| `amount` | REAL | ✓ |  |
| `rate` | REAL | ✓ |  |
| `days` | INTEGER | ✓ |  |
| `maturity` | TEXT | ✓ |  |
| `redeemed` | INTEGER | ✓ |  |

### `factor_hypotheses`  (17 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `name` | TEXT | ✓ |  |
| `factor` | TEXT | ✓ |  |
| `params` | TEXT | ✓ |  |
| `direction` | TEXT | ✓ |  |
| `selection` | REAL | ✓ |  |
| `horizon_days` | INTEGER | ✓ |  |
| `rationale` | TEXT |  |  |
| `status` | TEXT | ✓ |  |
| `reject_reason` | TEXT |  |  |
| `metrics` | TEXT |  |  |
| `created_at` | TEXT | ✓ |  |
| `components` | TEXT |  |  |
| `logic_score` | INTEGER |  |  |
| `semantic` | TEXT |  |  |

### `factor_interventions`  (35 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `factor` | TEXT | ✓ |  |
| `state_from` | TEXT |  |  |
| `state_to` | TEXT | ✓ |  |
| `who` | TEXT | ✓ |  |
| `why` | TEXT | ✓ |  |
| `created_at` | TEXT | ✓ |  |

### `factor_registry`  (35 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `factor` | TEXT |  | ✓ |
| `state` | TEXT | ✓ |  |
| `since` | TEXT | ✓ |  |
| `note` | TEXT |  |  |
| `updated_at` | TEXT | ✓ |  |

### `fund_daily`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `code` | VARCHAR(16) | ✓ |  |
| `date` | DATE | ✓ |  |
| `nav` | FLOAT |  |  |
| `acc_nav` | FLOAT |  |  |
| `daily_return` | FLOAT |  |  |
| `total_assets` | FLOAT |  |  |
| `fund_size` | FLOAT |  |  |
| `subscription` | FLOAT |  |  |
| `redemption` | FLOAT |  |  |

### `fund_holdings`  (2,172,948 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `fund_code` | TEXT |  |  |
| `fund_name` | TEXT |  |  |
| `manager` | TEXT |  |  |
| `stock_code` | TEXT |  |  |
| `stock_name` | TEXT |  |  |
| `ratio` | REAL |  |  |
| `shares` | REAL |  |  |
| `market_value` | REAL |  |  |
| `quarter` | TEXT |  |  |
| `created_at` | TEXT |  |  |

### `fundamental_indicators`  (211,842 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | TEXT | ✓ | ✓ |
| `report_date` | TEXT | ✓ | ✓ |
| `roe_avg` | REAL |  |  |
| `roe_weighted` | REAL |  |  |
| `gross_margin` | REAL |  |  |
| `net_margin` | REAL |  |  |
| `operating_margin` | REAL |  |  |
| `roa` | REAL |  |  |
| `capital_remuneration` | REAL |  |  |
| `asset_remuneration` | REAL |  |  |
| `revenue_growth` | REAL |  |  |
| `profit_growth` | REAL |  |  |
| `equity_growth` | REAL |  |  |
| `asset_growth` | REAL |  |  |
| `ar_turnover` | REAL |  |  |
| `inventory_turnover` | REAL |  |  |
| `total_asset_turnover` | REAL |  |  |
| `current_ratio` | REAL |  |  |
| `quick_ratio` | REAL |  |  |
| `debt_to_asset` | REAL |  |  |
| `equity_ratio` | REAL |  |  |
| `cfo_to_sales` | REAL |  |  |
| `cfo_to_np` | REAL |  |  |
| `cfo_to_assets` | REAL |  |  |
| `eps_diluted` | REAL |  |  |
| `bvps` | REAL |  |  |
| `ocfps` | REAL |  |  |
| `capex_ps` | REAL |  |  |
| `total_assets` | REAL |  |  |
| `main_biz_profit` | REAL |  |  |
| `deducted_net_profit` | REAL |  |  |
| `pub_date` | TEXT |  |  |

### `funds`  (27,342 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | VARCHAR(16) | ✓ | ✓ |
| `name` | VARCHAR(128) | ✓ |  |
| `fund_type` | VARCHAR(32) | ✓ |  |
| `company` | VARCHAR(128) |  |  |
| `manager` | VARCHAR(64) |  |  |
| `inception_date` | DATE |  |  |
| `benchmark` | VARCHAR(128) |  |  |
| `risk_level` | VARCHAR(16) |  |  |
| `updated_at` | DATETIME |  |  |

### `futures_daily`  (175,106 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `symbol` | TEXT | ✓ | ✓ |
| `exchange` | TEXT | ✓ |  |
| `name` | TEXT |  |  |
| `trade_date` | TEXT | ✓ | ✓ |
| `open` | REAL |  |  |
| `high` | REAL |  |  |
| `low` | REAL |  |  |
| `close` | REAL |  |  |
| `volume` | REAL |  |  |
| `open_oi` | REAL |  |  |
| `close_oi` | REAL |  |  |
| `collected_at` | TEXT |  |  |

### `gate_rejections`  (1,953 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `date` | TEXT | ✓ |  |
| `symbol` | TEXT | ✓ |  |
| `portfolio` | TEXT | ✓ |  |
| `signal_type` | TEXT | ✓ |  |
| `gate` | TEXT | ✓ |  |
| `verdict` | TEXT | ✓ |  |
| `reason` | TEXT |  |  |
| `signal_id` | INTEGER |  |  |
| `created_at` | TEXT | ✓ |  |
| `strategy_name` | TEXT | ✓ |  |
| `price` | REAL |  |  |
| `confidence` | REAL |  |  |

### `goal_ledger`  (93 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `date` | TEXT |  |  |
| `account` | TEXT |  |  |
| `symbol` | TEXT |  |  |
| `intent` | TEXT |  |  |
| `verdict` | TEXT |  |  |
| `reason` | TEXT |  |  |
| `confidence` | REAL |  |  |
| `created_at` | TEXT |  |  |

### `holder_number`  (559,767 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | TEXT | ✓ | ✓ |
| `ann_date` | TEXT | ✓ | ✓ |
| `end_date` | TEXT | ✓ | ✓ |
| `holder_num` | REAL |  |  |

### `index_daily`  (53,774 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `code` | VARCHAR(16) | ✓ |  |
| `date` | DATE | ✓ |  |
| `open` | FLOAT |  |  |
| `high` | FLOAT |  |  |
| `low` | FLOAT |  |  |
| `close` | FLOAT |  |  |
| `pre_close` | FLOAT |  |  |
| `volume` | FLOAT |  |  |
| `amount` | FLOAT |  |  |
| `change_pct` | FLOAT |  |  |
| `pe` | FLOAT |  |  |
| `pb` | FLOAT |  |  |

### `itick_daily`  (29,567 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `product` | TEXT | ✓ | ✓ |
| `symbol` | TEXT | ✓ | ✓ |
| `name` | TEXT |  |  |
| `trade_date` | TEXT | ✓ | ✓ |
| `open` | REAL |  |  |
| `high` | REAL |  |  |
| `low` | REAL |  |  |
| `close` | REAL |  |  |
| `volume` | REAL |  |  |
| `turnover` | REAL |  |  |
| `collected_at` | TEXT |  |  |

### `limitup_pool_daily`  (1,139 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `trade_date` | TEXT | ✓ | ✓ |
| `code` | TEXT | ✓ | ✓ |
| `name` | TEXT |  |  |
| `market` | INTEGER |  |  |
| `close` | REAL |  |  |
| `change_pct` | REAL |  |  |
| `amount` | REAL |  |  |
| `float_mv` | REAL |  |  |
| `turnover` | REAL |  |  |
| `board_height` | INTEGER |  |  |
| `first_limit_time` | TEXT |  |  |
| `last_limit_time` | TEXT |  |  |
| `break_count` | INTEGER |  |  |
| `seal_fund` | REAL |  |  |
| `industry` | TEXT |  |  |
| `zt_days` | INTEGER |  |  |
| `zt_ct` | INTEGER |  |  |
| `raw_json` | TEXT |  |  |
| `collected_at` | TEXT |  |  |

### `limitup_pool_mairui`  (77,898 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `trade_date` | TEXT | ✓ | ✓ |
| `dm` | TEXT | ✓ | ✓ |
| `mc` | TEXT |  |  |
| `zf` | REAL |  |  |
| `p` | REAL |  |  |
| `cje` | REAL |  |  |
| `lt` | REAL |  |  |
| `zsz` | REAL |  |  |
| `hs` | REAL |  |  |
| `zj` | REAL |  |  |
| `fbt` | TEXT |  |  |
| `lbt` | TEXT |  |  |
| `zbc` | INTEGER |  |  |
| `tj` | TEXT |  |  |
| `lbc` | INTEGER |  |  |
| `hy` | TEXT |  |  |
| `collected_at` | TEXT |  |  |

### `limitup_pool_ths`  (87,952 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `trade_date` | TEXT | ✓ | ✓ |
| `code` | TEXT | ✓ | ✓ |
| `thscode` | TEXT |  |  |
| `name` | TEXT |  |  |
| `is_st` | INTEGER |  |  |
| `is_new` | INTEGER |  |  |
| `last_price` | REAL |  |  |
| `change_pct` | REAL |  |  |
| `limit_up_time` | TEXT |  |  |
| `limit_up_reason` | TEXT |  |  |
| `continue_day_cnt` | INTEGER |  |  |
| `continue_day_text` | TEXT |  |  |
| `seal_money` | REAL |  |  |
| `max_seal_money` | REAL |  |  |
| `raw_json` | TEXT |  |  |
| `collected_at` | TEXT |  |  |

### `limitup_seal`  (17,688 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `pre_close` | REAL |  |  |
| `close` | REAL |  |  |
| `change_pct` | REAL |  |  |
| `seal_time` | TEXT |  |  |
| `break_count` | INTEGER |  |  |
| `bars` | INTEGER |  |  |

### `llm_call_log`  (15 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `date` | TEXT | ✓ |  |
| `account` | TEXT | ✓ |  |
| `llm_tier` | TEXT |  |  |
| `thinking_reasoning` | TEXT |  |  |
| `reasoning` | TEXT |  |  |
| `recommendations_json` | TEXT |  |  |
| `executed_json` | TEXT |  |  |
| `created_at` | TEXT | ✓ |  |

### `macro_data`  (1,774 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `indicator` | TEXT |  | ✓ |
| `period` | TEXT |  | ✓ |
| `value` | REAL |  |  |

### `margin_trading`  (2,601 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `date` | DATE | ✓ |  |
| `margin_balance` | FLOAT |  |  |
| `margin_buy` | FLOAT |  |  |
| `margin_repay` | FLOAT |  |  |
| `short_balance` | FLOAT |  |  |
| `short_sell` | FLOAT |  |  |
| `short_repay` | FLOAT |  |  |
| `total_balance` | FLOAT |  |  |
| `created_at` | DATETIME |  |  |

### `market_indices`  (7 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | VARCHAR(16) | ✓ | ✓ |
| `name` | VARCHAR(128) | ✓ |  |
| `market` | VARCHAR(4) |  |  |
| `index_type` | VARCHAR(32) |  |  |
| `updated_at` | DATETIME |  |  |

### `market_regimes`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `start_date` | DATE | ✓ |  |
| `end_date` | DATE |  |  |
| `regime` | VARCHAR(32) | ✓ |  |
| `confidence` | FLOAT |  |  |
| `indicators_json` | TEXT |  |  |
| `detected_at` | DATETIME |  |  |

### `money_flow_daily`  (11,308,811 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `symbol` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `main_net` | REAL |  |  |
| `super_large` | REAL |  |  |
| `large` | REAL |  |  |
| `medium` | REAL |  |  |
| `small` | REAL |  |  |

### `news_articles`  (2,224 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `source` | VARCHAR(64) | ✓ |  |
| `title` | VARCHAR(512) | ✓ |  |
| `content` | TEXT |  |  |
| `summary` | TEXT |  |  |
| `url` | VARCHAR(1024) |  |  |
| `publish_time` | DATETIME |  |  |
| `crawl_time` | DATETIME |  |  |
| `category` | VARCHAR(64) |  |  |
| `tags_json` | TEXT |  |  |
| `is_analyzed` | INTEGER | ✓ |  |

### `news_sentiments`  (2,224 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `article_id` | INTEGER | ✓ |  |
| `sentiment_score` | FLOAT |  |  |
| `sentiment_label` | VARCHAR(16) |  |  |
| `keywords_json` | TEXT |  |  |
| `entities_json` | TEXT |  |  |
| `market_impact` | FLOAT |  |  |
| `analyzed_at` | DATETIME |  |  |

### `observation_ai_report`  (10 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `post_id` | INTEGER |  | ✓ |
| `title` | TEXT |  |  |
| `username` | TEXT |  |  |
| `post_type` | INTEGER |  |  |
| `concepts` | TEXT |  |  |
| `created_time` | TEXT |  |  |
| `content` | TEXT |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_auction`  (30,400 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `thscode` | TEXT | ✓ | ✓ |
| `ticker` | TEXT |  |  |
| `name` | TEXT |  |  |
| `auction_price` | REAL |  |  |
| `auction_pct` | REAL |  |  |
| `auction_volume` | REAL |  |  |
| `auction_amount` | REAL |  |  |
| `auction_unmatched` | REAL |  |  |
| `auction_turnover_pct` | REAL |  |  |
| `auction_yesterday_ratio_pct` | REAL |  |  |
| `auction_volume_ratio` | REAL |  |  |
| `pre_close_price` | REAL |  |  |
| `open_price` | REAL |  |  |
| `last_price` | REAL |  |  |
| `float_market_cap` | REAL |  |  |
| `auction_phase` | TEXT |  |  |
| `data_status` | TEXT |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_daban_opportunity`  (142 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `code` | TEXT | ✓ | ✓ |
| `name` | TEXT |  |  |
| `board` | INTEGER |  |  |
| `limit_up_time` | TEXT |  |  |
| `tier` | TEXT |  |  |
| `seal_tier` | TEXT |  |  |
| `seal_money_yi` | REAL |  |  |
| `playable` | INTEGER |  |  |
| `expected_gap_pct` | REAL |  |  |
| `reason` | TEXT |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_deadzone_env_state`  (56 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `factor` | TEXT | ✓ | ✓ |
| `axis` | TEXT | ✓ | ✓ |
| `bucket` | TEXT | ✓ | ✓ |
| `state` | TEXT | ✓ |  |
| `consec_out` | INTEGER | ✓ |  |
| `consec_in` | INTEGER | ✓ |  |
| `oos_sr` | REAL |  |  |
| `oos_se` | REAL |  |  |
| `n_bets` | INTEGER |  |  |
| `last_date` | TEXT |  |  |
| `death_reason` | TEXT |  |  |
| `updated_at` | TEXT |  |  |

### `observation_deadzone_state`  (4 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `factor` | TEXT |  | ✓ |
| `state` | TEXT | ✓ |  |
| `consec_out` | INTEGER | ✓ |  |
| `consec_in` | INTEGER | ✓ |  |
| `anchor` | REAL |  |  |
| `oos_sr` | REAL |  |  |
| `oos_se` | REAL |  |  |
| `n_bets` | INTEGER |  |  |
| `last_date` | TEXT |  |  |
| `death_reason` | TEXT |  |  |
| `updated_at` | TEXT |  |  |

### `observation_factor_pnl`  (31,185 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `factor` | TEXT | ✓ | ✓ |
| `date` | TEXT | ✓ | ✓ |
| `net` | REAL |  |  |
| `weights` | TEXT |  |  |
| `w_final` | REAL |  |  |
| `weighted` | REAL |  |  |
| `cum_nav` | REAL |  |  |

### `observation_overseas_macro`  (1 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `gold_518880_close` | REAL |  |  |
| `gold_518880_chg` | REAL |  |  |
| `gold_autd` | REAL |  |  |
| `gold_autd_chg` | REAL |  |  |
| `gold_comex` | REAL |  |  |
| `gold_comex_chg` | REAL |  |  |
| `us2y` | REAL |  |  |
| `us10y` | REAL |  |  |
| `us10y_chg` | REAL |  |  |
| `cn10y` | REAL |  |  |
| `cpi_date` | TEXT |  |  |
| `cpi_release_date` | TEXT |  |  |
| `cpi_yoy` | REAL |  |  |
| `cpi_prev` | REAL |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_plate_boom`  (900 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `msg_id` | TEXT | ✓ | ✓ |
| `plate_code` | TEXT | ✓ | ✓ |
| `plate_name` | TEXT |  |  |
| `title` | TEXT |  |  |
| `boom_reason` | TEXT |  |  |
| `is_boom` | INTEGER |  |  |
| `zt_num` | INTEGER |  |  |
| `lz_info` | TEXT |  |  |
| `created_at` | TEXT |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_plate_rank`  (75 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `plate_type` | INTEGER | ✓ | ✓ |
| `plate_code` | TEXT | ✓ | ✓ |
| `plate_name` | TEXT |  |  |
| `score` | REAL |  |  |
| `rate` | REAL |  |  |
| `money_leader_buy` | REAL |  |  |
| `money_leader_sell` | REAL |  |  |
| `trade_money` | REAL |  |  |
| `market_cap_cir` | REAL |  |  |
| `volume_ration` | REAL |  |  |
| `time` | TEXT |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_policy_events`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `title` | TEXT | ✓ | ✓ |
| `department` | TEXT |  |  |
| `category` | TEXT |  |  |
| `impact_score` | REAL |  |  |
| `source` | TEXT |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_seal_quality`  (3 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `n_limit` | INTEGER |  |  |
| `sec_ratio` | REAL |  |  |
| `tail_ratio` | REAL |  |  |
| `seal_money_median_yi` | REAL |  |  |
| `earliest_time` | TEXT |  |  |
| `earliest_leader` | TEXT |  |  |
| `max_board` | INTEGER |  |  |
| `board_ge3_count` | INTEGER |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_sentiment`  (23 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `temperature` | INTEGER |  |  |
| `cycle` | TEXT |  |  |
| `limit_up_count` | INTEGER |  |  |
| `max_board` | INTEGER |  |  |
| `promotion_rate` | REAL |  |  |
| `money_effect` | REAL |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_ths_hot`  (500 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `symbol_code` | TEXT | ✓ | ✓ |
| `rank` | INTEGER |  |  |
| `rank_diff` | INTEGER |  |  |
| `symbol_name` | TEXT |  |  |
| `last_price` | REAL |  |  |
| `last_pct` | REAL |  |  |
| `circulation_value` | REAL |  |  |
| `update_time` | TEXT |  |  |
| `collected_at` | TEXT | ✓ |  |

### `observation_uplimit_reason`  (265 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | TEXT | ✓ | ✓ |
| `stock_code` | TEXT | ✓ | ✓ |
| `stock_name` | TEXT |  |  |
| `reason` | TEXT |  |  |
| `collected_at` | TEXT | ✓ |  |

### `pending_orders`  (149 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `symbol` | TEXT | ✓ |  |
| `direction` | TEXT | ✓ |  |
| `quantity` | INTEGER | ✓ |  |
| `limit_price` | REAL |  |  |
| `order_type` | TEXT | ✓ |  |
| `status` | TEXT | ✓ |  |
| `portfolio` | TEXT | ✓ |  |
| `confidence` | REAL |  |  |
| `created_at` | TEXT | ✓ |  |
| `execute_at` | TEXT |  |  |
| `parent_id` | INTEGER |  |  |
| `notes` | TEXT |  |  |
| `signal_id` | INTEGER |  |  |
| `strategy_name` | TEXT |  |  |

### `policy_events`  (414 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `title` | VARCHAR(512) | ✓ |  |
| `source` | VARCHAR(128) |  |  |
| `department` | VARCHAR(128) |  |  |
| `publish_date` | DATE |  |  |
| `effective_date` | DATE |  |  |
| `category` | VARCHAR(32) |  |  |
| `summary` | TEXT |  |  |
| `impact_score` | FLOAT | ✓ |  |
| `affected_sectors_json` | TEXT |  |  |
| `affected_stocks_json` | TEXT |  |  |
| `full_text` | TEXT |  |  |
| `url` | VARCHAR(1024) |  |  |
| `created_at` | DATETIME |  |  |

### `pre_gate_signals`  (3,533 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `date` | TEXT | ✓ |  |
| `symbol` | TEXT | ✓ |  |
| `strategy_name` | TEXT | ✓ |  |
| `signal_type` | TEXT | ✓ |  |
| `confidence` | REAL |  |  |
| `strength` | REAL |  |  |
| `reason` | TEXT |  |  |
| `portfolio` | TEXT | ✓ |  |
| `created_at` | TEXT | ✓ |  |

### `sector_performances`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `date` | DATE | ✓ |  |
| `sector_code` | VARCHAR(32) | ✓ |  |
| `sector_name` | VARCHAR(64) |  |  |
| `change_pct` | FLOAT |  |  |
| `turnover` | FLOAT |  |  |
| `net_flow` | FLOAT |  |  |
| `strength_rank` | INTEGER |  |  |
| `momentum_score` | FLOAT |  |  |

### `sim_daily_snapshots`  (71 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `portfolio_id` | INTEGER | ✓ |  |
| `date` | DATE | ✓ |  |
| `total_value` | FLOAT | ✓ |  |
| `cash` | FLOAT | ✓ |  |
| `positions_value` | FLOAT | ✓ |  |
| `daily_pnl` | FLOAT | ✓ |  |
| `cumulative_pnl` | FLOAT | ✓ |  |
| `daily_return` | FLOAT |  |  |
| `cumulative_return` | FLOAT |  |  |
| `sharpe_rolling` | FLOAT |  |  |
| `max_drawdown` | FLOAT |  |  |
| `num_positions` | INTEGER |  |  |
| `num_trades_today` | INTEGER | ✓ |  |
| `turnover_rate` | FLOAT |  |  |
| `source` | TEXT |  |  |

### `sim_daily_snapshots_bak_20260825`  (39 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INT |  |  |
| `portfolio_id` | INT |  |  |
| `date` | NUM |  |  |
| `total_value` | REAL |  |  |
| `cash` | REAL |  |  |
| `positions_value` | REAL |  |  |
| `daily_pnl` | REAL |  |  |
| `cumulative_pnl` | REAL |  |  |
| `daily_return` | REAL |  |  |
| `cumulative_return` | REAL |  |  |
| `sharpe_rolling` | REAL |  |  |
| `max_drawdown` | REAL |  |  |
| `num_positions` | INT |  |  |
| `num_trades_today` | INT |  |  |
| `turnover_rate` | REAL |  |  |

### `sim_orders`  (924 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `portfolio_id` | INTEGER | ✓ |  |
| `symbol` | VARCHAR(16) | ✓ |  |
| `direction` | VARCHAR(4) | ✓ |  |
| `order_type` | VARCHAR(16) | ✓ |  |
| `quantity` | FLOAT | ✓ |  |
| `limit_price` | FLOAT |  |  |
| `status` | VARCHAR(16) | ✓ |  |
| `reason` | VARCHAR(256) |  |  |
| `placed_at` | DATETIME |  |  |
| `filled_at` | DATETIME |  |  |
| `fill_price` | FLOAT |  |  |
| `filled_qty` | FLOAT |  |  |
| `strategy_id` | INTEGER |  |  |
| `signal_id` | INTEGER |  |  |
| `notes` | TEXT |  |  |

### `sim_portfolios`  (2 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `name` | VARCHAR(128) | ✓ |  |
| `initial_capital` | FLOAT | ✓ |  |
| `cash` | FLOAT | ✓ |  |
| `commission_rate` | FLOAT | ✓ |  |
| `min_commission` | FLOAT | ✓ |  |
| `stamp_tax_rate` | FLOAT | ✓ |  |
| `created_at` | DATETIME |  |  |
| `is_active` | INTEGER | ✓ |  |

### `sim_positions`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `portfolio_id` | INTEGER | ✓ |  |
| `symbol` | VARCHAR(16) | ✓ |  |
| `total_qty` | FLOAT | ✓ |  |
| `available_qty` | FLOAT | ✓ |  |
| `avg_cost` | FLOAT | ✓ |  |
| `current_price` | FLOAT |  |  |
| `market_value` | FLOAT |  |  |
| `unrealized_pnl` | FLOAT | ✓ |  |
| `realized_pnl` | FLOAT | ✓ |  |
| `total_dividend` | FLOAT | ✓ |  |
| `holding_days` | INTEGER | ✓ |  |
| `peak_price` | REAL |  |  |

### `sim_trades`  (342 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `order_id` | INTEGER | ✓ |  |
| `portfolio_id` | INTEGER | ✓ |  |
| `symbol` | VARCHAR(16) | ✓ |  |
| `direction` | VARCHAR(4) | ✓ |  |
| `quantity` | FLOAT | ✓ |  |
| `price` | FLOAT | ✓ |  |
| `amount` | FLOAT | ✓ |  |
| `commission` | FLOAT | ✓ |  |
| `stamp_tax` | FLOAT | ✓ |  |
| `transfer_fee` | FLOAT | ✓ |  |
| `total_cost` | FLOAT | ✓ |  |
| `executed_at` | DATETIME |  |  |

### `stock_board_concept`  (18,055 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | TEXT | ✓ | ✓ |
| `concept_name` | TEXT | ✓ | ✓ |
| `src` | TEXT | ✓ | ✓ |

### `stock_daily`  (11,573,706 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `code` | VARCHAR(16) | ✓ |  |
| `date` | DATE | ✓ |  |
| `open` | FLOAT |  |  |
| `high` | FLOAT |  |  |
| `low` | FLOAT |  |  |
| `close` | FLOAT |  |  |
| `pre_close` | FLOAT |  |  |
| `volume` | FLOAT |  |  |
| `amount` | FLOAT |  |  |
| `turnover` | FLOAT |  |  |
| `change_pct` | FLOAT |  |  |
| `pe_ttm` | FLOAT |  |  |
| `pb` | FLOAT |  |  |
| `total_mv` | FLOAT |  |  |
| `circ_mv` | FLOAT |  |  |
| `amplitude` | FLOAT |  |  |
| `limit_up` | FLOAT |  |  |
| `limit_down` | FLOAT |  |  |

### `stock_daily_qfq`  (11,428,663 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `open` | REAL |  |  |
| `high` | REAL |  |  |
| `low` | REAL |  |  |
| `close` | REAL |  |  |
| `pre_close` | REAL |  |  |
| `volume` | REAL |  |  |
| `amount` | REAL |  |  |
| `change_pct` | REAL |  |  |
| `turnover` | REAL |  |  |
| `total_mv` | REAL |  |  |
| `circ_mv` | REAL |  |  |
| `pe_ttm` | REAL |  |  |
| `pb` | REAL |  |  |

### `stock_daily_qfq_2018_adj`  (11,519,065 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `ts_code` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `adj_factor` | REAL |  |  |

### `stock_daily_qfq_2018_tmp`  (11,102,650 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `open` | REAL |  |  |
| `high` | REAL |  |  |
| `low` | REAL |  |  |
| `close` | REAL |  |  |
| `pre_close` | REAL |  |  |
| `volume` | REAL |  |  |
| `amount` | REAL |  |  |
| `change_pct` | REAL |  |  |
| `turnover` | REAL |  |  |
| `total_mv` | REAL |  |  |
| `circ_mv` | REAL |  |  |
| `pe_ttm` | REAL |  |  |
| `pb` | REAL |  |  |

### `stock_daily_qfq_adj`  (5,351,968 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `ts_code` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `adj_factor` | REAL |  |  |

### `stock_daily_qfq_new`  (4,983,519 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `open` | REAL |  |  |
| `high` | REAL |  |  |
| `low` | REAL |  |  |
| `close` | REAL |  |  |
| `pre_close` | REAL |  |  |
| `volume` | REAL |  |  |
| `amount` | REAL |  |  |
| `change_pct` | REAL |  |  |
| `turnover` | REAL |  |  |

### `stocks`  (7,673 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `code` | VARCHAR(16) | ✓ | ✓ |
| `name` | VARCHAR(64) | ✓ |  |
| `market` | VARCHAR(4) | ✓ |  |
| `industry_sw_l1` | VARCHAR(64) |  |  |
| `industry_sw_l2` | VARCHAR(64) |  |  |
| `industry_sw_l3` | VARCHAR(64) |  |  |
| `list_date` | DATE |  |  |
| `delist_date` | DATE |  |  |
| `is_st` | INTEGER |  |  |
| `total_shares` | FLOAT |  |  |
| `float_shares` | FLOAT |  |  |
| `updated_at` | DATETIME |  |  |
| `area` | TEXT |  |  |

### `strategy_signals`  (30 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER | ✓ | ✓ |
| `date` | DATE | ✓ |  |
| `symbol` | VARCHAR(16) | ✓ |  |
| `strategy_name` | VARCHAR(64) | ✓ |  |
| `signal_type` | VARCHAR(8) | ✓ |  |
| `strength` | FLOAT |  |  |
| `confidence` | FLOAT |  |  |
| `reason` | TEXT |  |  |
| `params_json` | TEXT |  |  |
| `is_executed` | INTEGER | ✓ |  |
| `executed_trade_id` | INTEGER |  |  |
| `created_at` | DATETIME |  |  |

### `t1_settlement`  (40 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `portfolio_id` | INTEGER |  | ✓ |
| `date` | TEXT |  | ✓ |

### `trading_calendar`  (0 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `date` | DATE | ✓ | ✓ |
| `is_trading_day` | BOOLEAN | ✓ |  |
| `pre_market_open` | TIME |  |  |
| `morning_open` | TIME |  |  |
| `morning_close` | TIME |  |  |
| `afternoon_open` | TIME |  |  |
| `afternoon_close` | TIME |  |  |
| `note` | VARCHAR(256) |  |  |

### `valuation_baostock_daily`  (937 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `symbol` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `close` | REAL |  |  |
| `pe_ttm` | REAL |  |  |
| `pb` | REAL |  |  |
| `ps_ttm` | REAL |  |  |
| `pcf_ncf` | REAL |  |  |
| `is_st` | INTEGER |  |  |

### `valuation_baostock_hist`  (5,643,755 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `symbol` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `close` | REAL |  |  |
| `pe_ttm` | REAL |  |  |
| `pb` | REAL |  |  |
| `ps_ttm` | REAL |  |  |
| `pcf_ncf` | REAL |  |  |
| `is_st` | INTEGER |  |  |

### `valuation_daily`  (1,219 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `symbol` | TEXT |  | ✓ |
| `date` | TEXT |  | ✓ |
| `price` | REAL |  |  |
| `pe_ttm` | REAL |  |  |
| `pb` | REAL |  |  |
| `mcap_yi` | REAL |  |  |
| `float_mcap_yi` | REAL |  |  |
| `turnover_pct` | REAL |  |  |
| `limit_up` | REAL |  |  |
| `limit_down` | REAL |  |  |

### `weakness_ranking_history`  (82 行)
| 列 | 类型 | NOT NULL | 主键 |
|---|---|---|---|
| `id` | INTEGER |  | ✓ |
| `date` | TEXT | ✓ |  |
| `acct` | TEXT | ✓ |  |
| `rank` | INTEGER | ✓ |  |
| `weak` | TEXT | ✓ |  |
| `dimension` | TEXT | ✓ |  |
| `detail` | TEXT | ✓ |  |
| `score` | REAL |  |  |

## 关联键 → 涉及表

- **`date`** (47): `agent_decisions`, `agent_memories`, `attribution_stats`, `block_trades`, `bond_daily`, `daily_briefings`, `dragon_tiger`, `dragon_tiger_seat`, `environment_daily`, `environment_research`, `etf_premium_daily`, `fund_daily`, `gate_rejections`, `goal_ledger`, `index_daily`, `limitup_seal`, `llm_call_log`, `margin_trading`, `money_flow_daily`, `observation_auction`, `observation_daban_opportunity`, `observation_factor_pnl`, `observation_overseas_macro`, `observation_plate_boom`, `observation_plate_rank`, `observation_policy_events`, `observation_seal_quality`, `observation_sentiment`, `observation_ths_hot`, `observation_uplimit_reason`, `pre_gate_signals`, `sector_performances`, `sim_daily_snapshots`, `sim_daily_snapshots_bak_20260825`, `stock_daily`, `stock_daily_qfq`, `stock_daily_qfq_2018_adj`, `stock_daily_qfq_2018_tmp`, `stock_daily_qfq_adj`, `stock_daily_qfq_new`, `strategy_signals`, `t1_settlement`, `trading_calendar`, `valuation_baostock_daily`, `valuation_baostock_hist`, `valuation_daily`, `weakness_ranking_history`
- **`code`** (24): `_sina_mf_progress`, `analyst_rating`, `block_trades`, `bond_daily`, `bonds`, `concept_member_snapshot`, `dragon_tiger`, `dragon_tiger_seat`, `fund_daily`, `fundamental_indicators`, `funds`, `holder_number`, `index_daily`, `limitup_pool_daily`, `limitup_pool_ths`, `limitup_seal`, `market_indices`, `observation_daban_opportunity`, `stock_board_concept`, `stock_daily`, `stock_daily_qfq`, `stock_daily_qfq_2018_tmp`, `stock_daily_qfq_new`, `stocks`
- **`symbol`** (22): `corporate_actions`, `etf_premium_daily`, `exec_dividend_state`, `exec_events`, `exec_fills`, `exec_orders`, `exec_positions`, `exec_repos`, `futures_daily`, `gate_rejections`, `goal_ledger`, `itick_daily`, `money_flow_daily`, `pending_orders`, `pre_gate_signals`, `sim_orders`, `sim_positions`, `sim_trades`, `strategy_signals`, `valuation_baostock_daily`, `valuation_baostock_hist`, `valuation_daily`
- **`portfolio_id`** (7): `corporate_actions`, `sim_daily_snapshots`, `sim_daily_snapshots_bak_20260825`, `sim_orders`, `sim_positions`, `sim_trades`, `t1_settlement`
- **`trade_date`** (6): `daily_basic_monthly`, `futures_daily`, `itick_daily`, `limitup_pool_daily`, `limitup_pool_mairui`, `limitup_pool_ths`
- **`end_date`** (5): `backtest_runs`, `corporate_actions`, `exec_dividend_state`, `holder_number`, `market_regimes`
- **`ts_code`** (3): `daily_basic_monthly`, `stock_daily_qfq_2018_adj`, `stock_daily_qfq_adj`
- **`report_date`** (2): `analyst_rating`, `fundamental_indicators`
- **`ex_date`** (1): `corporate_actions`
- **`event_date`** (1): `exec_events`
- **`ann_date`** (1): `holder_number`

## 孤立表（无关联键, 19）

`_concept_board_progress`, `_concept_snapshot_state`, `_fund_holdings_progress`, `_lock_probe`, `_t1`, `exec_account`, `exec_nav`, `factor_hypotheses`, `factor_interventions`, `factor_registry`, `fund_holdings`, `macro_data`, `news_articles`, `news_sentiments`, `observation_ai_report`, `observation_deadzone_env_state`, `observation_deadzone_state`, `policy_events`, `sim_portfolios`