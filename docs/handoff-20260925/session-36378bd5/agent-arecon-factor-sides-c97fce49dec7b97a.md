# 分片报告：recon-factor-sides

> 队：session-36378bd5
> 描述：因子单侧挖掘现状
> 分身文件：`agent-arecon-factor-sides-c97fce49dec7b97a.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Recon complete. Report written to `C:/Users/<USER>/finagent/docs/_recon/recon-factor-structure.md` (the only file I wrote — everything else was read-only, DB via `mode=ro`).

## Headline finding

The premise in the task doesn't survive contact with the code. **`direction` has been a two-sided, mandatory positional parameter since at least the 09-15 baseline commit, with no forcing point anywhere** (`factor_backtester.py:1116-1120`, symmetric implementation at `:1191-1194`). All 44 factors have a registered canonical direction (`high 28 / low 16`), and `check_direction_complete()` returns `[]`.

But **no factor has ever actually been backtested on both sides** — measured on five independent paths, all zero, including a full sweep of 2,590 rows across 11 JSON stores / 36 factors and a separate DB query on `factor_hypotheses` (14 factors). So the accurate shape is **capability present, calling surface one-sided** — neither "by design" nor "omission."

The real one-sidedness lives in three other places: the **verdict gates** (`_verdict:961,966-968` require `excess>0` / `net>0`, so an "avoid the bad tail" signal can only FAIL — this is the user's permanent criticism ②, and the requirement is written down at `factor_library.py:483` while the implementation is empty); a **researcher lock** on mirror directions (`factor_researcher.py:305-307`, which has never fired — 0 `rejected@res:A4` rows out of 17); and the **generator's single-direction batch** default.

## Two corrections to the brief

- The ⚠ warning "IC is two-sided so the backtest may already evaluate both sides" needs inverting: `ic` is sign-symmetric but **feeds only the `ic_ir` report field, not a single verdict gate**.
- "接线≠生效" lands on the other half here: the 2 wired factors genuinely work; it's the 44 research-side factors that have **zero consumers** — `factor_library` appears in 12 files, all research/audit, and 0 in `trading_daemon`/`orchestrator`/`signal_generator`/`hunter_strategy`/`execution_pipeline`/`panic_rebalance`.

Also: `FACTORS = 44` is the correct number (the 33/28/11 variants in memory are stale); `live` = 0; and the generator has produced **0 survivors and hasn't run in 12 days** (last audit entry 09-12 22:57) — so "0 survived" may partly reflect "never ran" rather than "can't work."

Unverified items and a strength-labelled recommendation list are in §④/§⑥ of the report. I flagged one thing I could not resolve and recommend routing back to the user: I could not find the phrase "只能挖一侧" anywhere in `docs/` or the code, so I measured all three candidate readings rather than guessing which one was meant.
