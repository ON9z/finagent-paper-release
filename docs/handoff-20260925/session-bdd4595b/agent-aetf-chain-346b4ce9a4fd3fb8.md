# 分片报告：etf-chain

> 队：session-bdd4595b
> 描述：ETF source chain and anti-ban
> 分身文件：`agent-aetf-chain-346b4ce9a4fd3fb8.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

All 5 items are done. Summary:

## The item that mattered most: I had shipped a 100× unit error
The batch snapshot feeds Eastmoney's `换手率` (a **percent**, 2.66) into `stock_daily.turnover`, whose column convention is a **fraction** (0.0266 — per `screening.py:72-75` and `baostock_client.py:201`'s `/100`). I checked this before writing the downstream analysis, confirmed against baostock's raw `turn` (510300: 2.66 vs 2.656929; 159915: 9.26 vs 9.263704; 510050: 6.23 vs 6.227615), and fixed it with two unit-gate tests including a dimensional self-check (`fraction < 1`).

## The 5 items
1. **itick** — closed as "token invalid ⇒ source currently unavailable". My earlier `len≈32` was a guess; your measured 64 is authoritative. Four contradictory in-repo claims located; `pull_itick_all.py:12` and `data_source_registry.py:35-36` are the wrong ones. `itick_daily` silent-daily-failure confirmed (`scheduler.py:40`, absent from `_TRADING_DAY_EVENTS` at `:69-70`).
2. **Health wiring** — two points: `pipeline.py` computes a **per-run delta** (not cumulative) into `result["sina_kline"]`, which lands in the `DailyPipeline complete` log; `web_server.py` `/api/health` scores it. Both fail-safe, statically pinned.
3. **Removed both dead links** from the ETF chain, stock chain keeps them (double-locked). Found and fixed a **vacuous guard** of my own: the initial slice took everything after the *last* `_etf_sources`, i.e. just `)`, making the assertion trivially true.
4. **etf_em added at the tail** — but measurement shows it is unreliable: normal at 12:15, then all windows `ConnectionError` after ~10 calls, still dead 20 min later. Circuit-breakered; unit factors marked **unverified** since the endpoint never let me sample it.
5. **turnover downstream** — of 187 `turnover` lines, **0 places** use `turnover == 0` as an "ETF has no data" sentinel; **4 places** have values feeding gates/ranks. I also traced your memory lead-in (`finagent-data-sources:66`) and it is about minute-bars-as-existence-evidence, not a turnover sentinel — so it does not bear on this change.

## Needs your call
`build_activity_pool` has no ETF exclusion while its docstring says "6000+ stocks", and `trading_daemon.py:844-845` merges it into `portfolio_symbols`. With real turnover, **~630 ETFs (38.9%)** newly qualify. Fixing it is a trading-path change, so I did not touch it.

Test counts: 491 passed total, my file 21. The baseline itself moved 446→470 mid-session from concurrent agents — I've timestamped both figures in the doc rather than presenting one as fixed.
