# `market_data.db` 有日期列的表 —— cadence 分类表（`freshness_sentinel` 预填 day-1 基线用）

> **来源**：`disk-and-stale-diag` 队员的**只读**交付（全程 `mode=ro` + `timeout=30`，未复制生产库，未写任何文件）。
> 本文件是**转述落盘**（team-lead），目的：关键结论**不该只活在对话或 `%TEMP%` 里**。
> 采样时刻：**2026-09-20 16:0x**。表数/行数会随写入变化 —— 引用时请附时刻。

## 0. 为什么要有这张表
`scripts/freshness_sentinel.py` 原是**手工维护的白名单**：不在名单上的表**零输出** ⇒
**沉默与「正常」不可区分**。实测 **102 张表 / 61 张有日期列 / 51 张非空 / 原显式点名 13 张**
⇒ **38 张零覆盖**。本表就是给「默认拒绝（deny-by-default）」预填 day-1 基线用的。

## ⚠️ 0.1 三条**必须先读**的警告
1. **「38」是覆盖缺口数，不是已确认缺陷数。** 两者不要混。
2. **`判据层级` = `未验(仅未点名)` 的行，不得写成结论。** 它们只被证明「哨兵没点名」，
   **写者没查过**。预填时必须进**显式 `UNVERIFIED` 桶**（理由写「只知未被点名，写者未查」），
   不能按 cadence 归进 `DAILY`/`DORMANT` —— 那等于拿未验冒充已定性。
3. **源表里有两处自相矛盾，转述时原样保留，请落笔前先裁**：
   - **`observation_policy_events` 同时出现在 D（DORMANT）与 F（真空表）**。它实测 0 行，
     但有写者 `policy_position.py`（读方在买入路径、被 `FAST_TRACK_READ_ONLY` 闸死）。
     ⇒ 「0 行」与「有生产者」两个属性都真，**归类需裁决**（建议：真空表 + 注明生产者存在）。
   - **「未验」共 **12** 张，但只逐一点名了 **9** 张**（`daily_briefings`、`attribution_stats`、
     `weakness_ranking_history`、`gate_rejections`、`pre_gate_signals`、`strategy_signals`、
     `sim_daily_snapshots`、`t1_settlement`、`llm_call_log`）。**余下 3 张未逐一点名 ⇒ 未核。**

---

## A. `DAILY`（交易日应有）— 35 张

| table | rows | MAX | lag | 生产者 → invoker | 判据层级 |
|---|---|---|---|---|---|
| stock_daily | 11,580,556 | 09-18 | 0 | `src/data/pipeline.py` → post_market 15:05 | 已验(三位置) |
| stock_daily_qfq | 11,435,546 | 09-18 | 0 | `backfill_qfq_daily.py` → qfq_daily 16:30 | 已验(三位置) |
| money_flow_daily | 11,333,498 | 09-18 | 0 | `collect_money_flow.py` → backup_task.bat:47 | 已验(三位置) |
| index_daily | 53,786 | 09-18 | 0 | pipeline → post_market | 已验(写者+invoker) |
| block_trades | 580,786 | 09-18 | 0 | `src/data/market/block_trade.py` → post_market | 已验(写者+invoker) |
| dragon_tiger | 180,203 | 09-18 | 0 | `dragon_tiger.py:807` → pipeline post_market | 已验(写者+invoker) |
| **dragon_tiger_seat** | **1,556,933** | 09-18 | 0 | 同模块 `:824` `fetch_dragon_tiger_seats` → 同一 post_market | 已验(写者+invoker) |
| futures_daily | 175,116 | 09-18 | 0 | `futures_daily.py` → futures_daily 16:00 | 已验(三位置) |
| observation_auction | 34,100 | 09-18 | 0 | `auction_collector.py` → auction_collect 09:30 | 已验(三位置) |
| observation_factor_pnl | 31,185 | 09-17 | 1 | `factor_pnl_tracker.py` → factor_pnl 16:05 | 已验(三位置) |
| itick_daily | 103,837 | 09-19 | 日历 | `itick_daily.py` → itick_daily 09:20 | 已验(三位置) |
| daily_briefings | 95 | 09-18 | 0 | pre_market | **未验(仅未点名)** |
| attribution_stats | 248 | 09-18 | 0 | `attribution.py` → ? | **未验(仅未点名)** |
| weakness_ranking_history | 90 | 09-18 | 0 | `attribution.py` → ? | **未验(仅未点名)** |
| gate_rejections | 2,557 | 09-18 | 0 | `trading_daemon.py` | **未验(仅未点名)** |
| pre_gate_signals | 3,573 | 09-18 | 0 | `trading_daemon.py` | **未验(仅未点名)** |
| strategy_signals | 31 | 09-18 | 0 | `trading_daemon.py`/`replay` | **未验(仅未点名)** |
| sim_daily_snapshots | 73 | 09-18 | 0 | `portfolio.py` → 交易路径（**被闸**） | **未验(仅未点名)** |
| t1_settlement | 42 | 09-18 | 0 | `portfolio.py` → 交易路径（**被闸**） | **未验(仅未点名)** |
| limitup_pool_daily | 1,217 | 09-18 | 0 | `limitup_pool.py` → **pipeline.py:599 post_market** | 已验(写者+invoker) |
| limitup_pool_ths | 88,029 | 09-18 | 0 | `limitup_pool_ths.py` → **pipeline.py:606 post_market** | 已验(写者+invoker) |
| **limitup_pool_mairui** | 100,350 | 09-18 | 0 | `limitup_pool_mairui.py` → **mairui_ztgc 18:40**（总账 A14）+ `mairui_task.bat` | 已验(三位置) |
| etf_premium_daily | 24,016 | 09-18 | 0 | `collect_etf_premium.py` → **evening_collect.bat:13** | 已验(写者+invoker) |
| margin_trading | 2,602 | 09-17 | 1 | `margin_fetcher.py`/`backfill_margin_2016.py` → backup_task.bat | 已验(写者+invoker)（**T-1 源**）|
| observation_daban_opportunity | 219 | 09-18 | 0 | `short_term_sentiment.py:654` → **web_server.py:1942**（zzshare_semantic 18:30） | 已验(三位置) |
| observation_seal_quality | 4 | 09-18 | 0 | `:450` → **web_server.py:1941**（同一事件） | 已验(三位置) |
| observation_sentiment | 24 | 09-18 | 0 | `:285` → **web_server.py:1940**（同一事件） | 已验(三位置) |
| observation_plate_rank | 90 | 09-18 | 0 | `zzshare_semantic_collector.py` → zzshare_semantic 18:30 | 已验(三位置) |
| observation_ths_hot | 600 | 09-18 | 0 | 同上 | 已验(三位置) |
| observation_uplimit_reason | 344 | 09-18 | 0 | 同上 | 已验(三位置) |
| environment_daily | 7 | 09-18 | 0 | `environment_encoder.write_daily` → **pipeline.py:588 post_market** | 已验(写者+invoker) |
| **observation_overseas_macro** | **1** | **09-12** | 5 | `record_overseas_macro` → **web_server.py:1842**（pre_market） | 已验(三位置) — **静默故障，见 §G** |
| exec_orders | 21 | 09-18 | 0 | `execution_ledger.py` ← `execution_pipeline.py:274-313` | 已验(写者+invoker) |
| exec_repos | 9 | 09-18 | 0 | 同上 | 已验(写者+invoker) |
| llm_call_log | 16 | 09-18 | 0 | `orchestrator.py` | **未验(仅未点名)** |

## B. `EVENT_GATED`（天然稀疏，**lag 无意义**）— 1 张
| table | rows | MAX | lag | 说明 | 判据层级 |
|---|---|---|---|---|---|
| observation_plate_boom | 909 | 09-16 | 2 | `zzshare_semantic_collector.py:229-258` 只在 API 真有爆点时才 `INSERT OR IGNORE`；09-17/18 采集器**跑了**（web_server 日志各 4 条）只是无事件 | 已验(三位置) |

## C. `PERIODIC` — 1 张
| table | rows | MAX | lag | 说明 | 判据层级 |
|---|---|---|---|---|---|
| daily_basic_monthly | 477,306 | 08-31 | 14 | 月频；写者 `backfill_daily_basic_dv.py`（**一次性回补**）→ **无月度接线** | 已验(写者+invoker) |

## D. `DORMANT / 无每日生产者` — 9 张
| table | rows | MAX | lag | 生产者现状 | 判据层级 |
|---|---|---|---|---|---|
| valuation_baostock_hist | 5,643,755 | 09-08 | 8 | 设计休眠（`backfill_valuation_hist_recent.py:4` 明示）| 已验(三位置) |
| valuation_baostock_daily | 937 | 09-15 | 3 | `collect_valuation_baostock.py` → **backup_task.bat:68**（T-1，链断所致）| 已验(三位置) |
| valuation_daily | 1,219 | 09-17 | 1 | `collect_valuation.py` → backup_task.bat | 已验(写者+invoker) |
| northbound_flow | 2,743 | 09-01 | 13 | 写者全是 `backfill_*.py`，**无任何调度/bat/ps1 入口** | 已验(写者+invoker) |
| limitup_seal | 17,688 | 08-28 | 15 | 唯一写者 `backfill_limitup_5min.py`（一次性回补），**无接线** | 已验(写者+invoker) |
| futures_member_ranking | 210,869 | 09-18 | 0 | 唯一写者 `tqsdk_ranking_pull.py`（**手工长跑**），无调度 | 已验(三位置) |
| goal_ledger | 93 | 08-27 | 16 | 写者调用点 `trading_daemon.py:1681`，**只在 `if direction=='BUY'` 分支内** | 已验(三位置) ⚠ **源表结论已被推翻，见 §I.1** |
| environment_research | 5,197 | 09-11 | 5 | `environment_encoder backfill`（**手工子命令**，`daily` 才写 environment_daily）| 已验(写者+invoker) |
| **observation_policy_events** | 0 | — | — | 写者 `policy_position.py`，读方在买入路径（被闸）| 已验(写者+invoker) ⚠ **同时列在 F** |

## E. `NON_SENSOR`（进度/临时/备份 — 显式排除）— 6 张
`_market_cap_progress`(2,604) ｜ `sim_daily_snapshots_bak_20260825`(39) ｜
`stock_daily_qfq_2018_adj`(11,519,065) ｜ `stock_daily_qfq_2018_tmp`(11,102,650) ｜
`stock_daily_qfq_adj`(5,368,662) ｜ `stock_daily_qfq_new`(5,004,348)

> ⚠ `stock_daily_qfq_2018_*` 那族是**正在进行的数据修复目标**（见记忆 `finagent-qfq-crosscode-corruption`），
> **不是垃圾表** —— 显式排除时必须写明理由，否则会被下一个人当废物清掉。

## F. 真空表（10 张，COUNT=0）
`agent_decisions` ｜ `agent_memories`（⚠ `market_data.db` 内是**空壳**；活库在独立 `agent_memory.db`）｜
`bond_daily` ｜ `exec_fills` ｜ `exec_nav` ｜ `fund_daily` ｜ `northbound_stock` ｜
**`observation_policy_events`**（⚠ **同时列在 D**）｜ `sector_performances` ｜ `trading_calendar`

> **未判**：`exec_fills`/`exec_nav` 是「设计上只记 orders/repos」还是「写路径没接通」—— 未核。

## G. 源表里那条**当前的静默故障**（已修，此处留档）
`observation_overseas_macro`：`SCHEMA` 与 `INSERT` 点名 **18 列**，活表只有 **16 列**
（缺 `au_futures_close`/`ag_futures_close`）。`CREATE TABLE IF NOT EXISTS` 对已存在的表是空操作
⇒ 后加的两列**从未迁移** ⇒ `INSERT` 必然抛，而调用点是 `except Exception: pass`。
表内只有 **1 行**（`2026-09-12` 上线当天手工测试）⇒ 此后每个交易日的 `pre_market` 调用都在失败。
**已修 `4c5e128`**（迁移 + 去吞异常）。⚠ **迁移尚未执行** —— 下一次 `record_overseas_macro()` 才补列。

> ⚠ **口径订正（`freshness-sentinel-fix` 实测纠正 team-lead 的转述）**：
> team-lead 转述过「该表 lag 读不出来」—— **不成立**，它的 `max` 可读、lag=**5td**。
> 正确表述是：**单看 lag 分不清「从没成功」/「刚上线」/「事件驱动」**，
> 所以是**枚举（deny-by-default）把它暴露出来**，不是 lag。**这正是本机制的立项理由。**

---

## I. 后续核查推翻了源表的两处（**2026-09-20 晚，`freshness-sentinel-fix` 实测**）

### I.1 ⚠️ `goal_ledger`：**「被闸死」不成立**（源表 D 段该结论作废）
- 写者调用点在 `trading_daemon.py:1681`，**只在 `if direction=='BUY'` 内**；而 `FAST_TRACK_READ_ONLY` 的闸门判在 **`:1696` —— 在写者之后**。
  ⇒ **「被闸死（09-05）」这个机制不成立。**
- **真机制**：`strategy_signals` 里**最后一个 BUY 恰是 08-27**，此后**逐日全 SELL**（09-18 n=1 SELL；09-15/14/11/09/08/07 各 1–2 条 SELL）
  ⇒ `MAX=08-27` **与最后一个 BUY 同日** ⇒ 源表标的那个「时间上不可能」的事实**解决了：停更与闸门无关**。
- **残留（未核，不冒充结论）**：09-04 / 09-17 各有 1 条 BUY 进了 `pre_gate_signals`（生成于 `:1359`，早于闸门循环），
  却**没有**产出 `goal_ledger` 行 ⇒ 那 1 条在 `:1680` 之前被拦；而 `gate_rejections` 里**没有** `blacklist`/`pending_buy`/`rebuy_dedup`
  ⇒ **不是那四个前置闸**。**具体哪一处拦的 —— 未核。**

### I.2 **写者的第三种形态 = ORM**（比「库模块写者」更隐蔽）
`daily_briefings` 的写者是 **`s.add(DailyBriefing(...))`**（`briefing.py:364`），**表名只活在 `models.py:738 __tablename__`**
⇒ **任何 SQL 关键词扫描都看不见**。它的 `find_producers` 命中（`web_server.py:420`）是**「一处提及」的巧合，不是写者证据**。

**⇒ 写者形态共三类**（扫描器的可见性依次下降）：
1. `.bat` / `scheduler.py` / `web_server.py` 里拉起的**脚本名**
2. 库模块里的 **SQL 语句**（`INSERT`/`to_sql`/`executemany`…）—— `find_producers` 结构上必漏
3. **ORM 的 `__tablename__`** —— **连 SQL 语句都没有，任何关键词扫描都盲**

### I.3 `UNVERIFIED` 桶已清空（9/9 全落 `DAILY`）
逐张三位置判据（写者 + invoker）见提交 `75ebbf2`；容差按**当日实测密度**定标（7 张 → 0；`sim_daily_snapshots` 18/20、`t1_settlement` 17/21 ⇒ 1）。
**桶保留为空**（不是删桶）—— **空桶的数量本身是状态**；机制仍在，留给未来的未验行。
⚠ 清空桶会让「参数化测试静默收 0 个用例（绿着但没在测）」⇒ 已改用**合成成员**测机制 + 加回归锁「这 9 张不许回到桶里」。

## H. 源交付的**未核清单**（原样保留，不美化）
- 上述 `未验(仅未点名)` 的 **12 张**：**只做了「哨兵未点名」这一件事，未验生产者**（9 张已逐一点名，余 3 张未点名）。
- `exec_fills`/`exec_nav` 真空成因**未判**。
- `goal_ledger` MAX=08-27 **早于**闸门 09-05，**原因未查明**。
- 全程只读：未写任何文件、未碰 `scripts/freshness_sentinel.py`、未复制库。
- **表总数**：源数 **102**，另一队员数 **100** —— **差 2，未核**。
