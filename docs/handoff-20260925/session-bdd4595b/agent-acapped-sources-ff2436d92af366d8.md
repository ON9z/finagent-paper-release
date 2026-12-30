# 分片报告：capped-sources

> 队：session-bdd4595b
> 描述：Backfill unused endpoints from mairui and tqsdk
> 分身文件：`agent-acapped-sources-ff2436d92af366d8.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Deliverable complete. Summary of what I did and found:

## Deliverable
`C:/Users/<USER>\finagent\docs\evidence-20260919-capped-sources.md` — endpoint × value × priority table (each tied to a specific wrongly-killed factor from `docs/falsified-registry.md`), mairui quota plan, tqsdk pre-expiry grab list, commands + acceptance criteria, antiban parameters, and an explicit "can't determine" list. Six reusable probe scripts under `C:/Users/<USER>\finagent\scripts\_probe_*`.

## Key findings

**Two corrections to premises I was handed:**
1. **While I was probing, another agent backfilled `limitup_pool_mairui` at 12:25:18** (334 days / 22,452 rows, proven by `collected_at` grouping). The gap is down from 348 days to **14** (2025-05-23 → 2025-06-12).
2. **My own first count was wrong.** I reported the limit-up code union as 10,132; mairui's `dm` carries `sh`/`sz` prefixes and THS's `code` does not, so a cross-table union nearly doubles. Normalized true value: **5,522**.

**Highest-value unused endpoints:**
- `hslt/dtgc` — carries `zj` = **limit-down seal money**, which no other source in the project has (2020-01-02 onward). Serves B6 (panic rebound), which currently only has a *price* proxy.
- `hslt/zbgc` — the break-board pool, **mutually exclusive** with ztgc's `zbc>0` (47,785 rows). Directly dissolves C7's "can't backtest 6 years" wall — east-money's `limitup_pool_daily` retains only **20 trading days**.
- `hsstock/lup/auction/{code}` — **1 call = that stock's full history** (two stocks verified, both starting 2014-07-08). I confirmed `ov`/`bp` semantics by bit-exact match against the local THS `observation_auction` table; `cv`/`fv` remain undetermined, so net increment is only one field → recommended deferral, not because it's worthless but because nothing consumes it.

**tqsdk (expires 09-28):** the minute-line pull is **dead, 45.4h stale** by log-mtime — 64 symbols never pulled, 9 half-pulled. The script's incompleteness predicate is correct, so this is purely a dead process, not a code defect. Also found three untouched capabilities: `query_symbol_ranking` (futures member-position rankings, history from ≈2020-08 — a genuinely new domain), specific-contract K-lines (enables term structure/carry), and working `query_edb_data`.

Two things I want to flag rather than bury: I initially mis-derived the `bp` field by using same-day volume as the denominator, and only got a clean identity after switching to the previous day's — noted in the doc as a warning. And I nearly filed the `circ_mv`/`total_mv` all-NULL columns as a defect before checking that valuation actually lives in `valuation_daily`; I left it as an open ownership question instead. Nothing was written to the database, no long-running backfill was started, and no credentials were printed.
