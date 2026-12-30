# Research column pruning + novelty subsample (working-tree patch)

Status: **applied in the working tree, NOT committed**. The two source files carry
pre-existing uncommitted work from earlier windows (2026-10-31/11-28) — the last
commit touching them is 2026-10-08. Committing the whole files would sweep ~700
lines of someone else's in-flight work, so the R0b edits below live in the working
tree only and are documented here.

⛔ **Do not re-apply this patch.** It is already in the working tree. When the
owner window of `src/agent/factor_backtester.py` /
`src/agent/factor_researcher.py` commits those files, these hunks should ride
along. The committed modules (`src/research/inputs.py`,
`scripts/bench_factor_bt.py`) are self-contained on HEAD; the bench needs this
patch applied at runtime.

## Why

Measured (2026-12-03/04): `factor_generation` (22:00, cap 1200MB) and
`factor_researcher_propose` (23:15, cap 1000MB) died every night with
`MEMCAP_ABORT rss=1003/1006/1207/1234MB`. The whole-market panel is 58 columns
≈5.4GB; a single-process peak was 7.9–8.6GB. Column pruning + a 1/5-day novelty
panel is the fix (with `mem_guard --min-free-mb` as a pre-spawn floor; the
`mem_guard` half is committed).

## `src/agent/factor_backtester.py` (working tree)

1. `FactorBacktester.__init__(..., columns: set[str] | None = None,
   sample_every: int = 1)`; `_data()` passes both to `_load_qfq` and includes
   them in the cache key.
2. `_load_qfq(c, pit_columns="all", columns=None, sample_every=1)`:
   - `columns=None` ⇒ existing behaviour (all families, all columns);
   - `columns=set(...)` ⇒ only join families that produce those columns;
     `PRICE_CORE_COLUMNS` (`open/close/pre_close/change_pct/volume/amount/
     total_mv/**close_nom**`) always load; unrequested families never read their
     tables. **`close_nom` is unconditional** (Fix round 2 · F2): without it U1's
     VWAP ref falls back to qfq close and U3 is skipped entirely, so the pruned
     arm's `data_contract` was silently weaker than the full arm's.
   - `sample_every=n>1` ⇒ keep every n-th trading day, pushed into SQL via a
     temp date table (avoids SQLite variable limits); the |daily return|>30%
     breakpoint guard is skipped in that mode (its 30% threshold only makes
     sense for adjacent trading days; the subsample is screening-only).
   - a zero-row chunked read returns an **empty frame with the normal column
     names/dtypes** instead of letting `pd.concat([])` raise.
   - `_unit_scale_check`: U1's detail names the ref column; U3 writes an explicit
     `skipped: ...` check when `close_nom` is absent / no valid latest row
     (never silently omits the check).
3. Exports `PRICE_CORE_COLUMNS` and `FAMILY_OUTPUTS: dict[str, tuple[str,...]]`.
4. The ETF/fund `5`/`1` prefix filter moved from a post-read pandas frame copy
   (`df[~df["code"].str.startswith(...)]`, ~1.3GB transient) into the base SQL
   (`substr(code,1,1) NOT IN ('5','1')`) — same rows.
5. Memory-only changes in `_backtest_series` (values unchanged, verified):
   - a pruned one-shot instance passes `data.pop("df")` so the full panel loses
     its last reference at `df = df.loc[keep, cols]`;
   - `_add_calendar_aligned_forward` drops `df`/`entry`/`fwd` right after each
     merge is consumed; `_backtest_series` transfers ownership of the filtered
     frame into that call;
   - before the daily loop, columns not in `KEEP` are dropped in place; `KEEP`
     itself is filtered to the columns actually present (missing columns no
     longer KeyError);
   - `_data_contract`'s industry note slices first instead of converting the
     whole 11.9M-row column to `object`.
6. `correlation_pairs(threshold=0.7, every=1)` (prompt-only advisory):
   - skips the `df[date>=since]` full-frame copy when the panel already starts at
     `available_since`;
   - `every>1` row-subsamples before `factor_corr_pairs`.
7. **F3 (composite reuse)**: `backtest_composite` increments `_hold_panel` for
   the whole call, so its own `_backtest_series` does not pop the panel and each
   `vs_best_single` component `self.backtest` reuses it; `_release_after_composite()`
   releases at the end. `_data_builds` counts real panel builds (cache hits do
   not increment); the F4 test asserts a composite builds **1**.
8. Minor: `_unit_scale_check` U1 detail includes `ref=<column>` and U3 emits an
   explicit `skipped: ...` check instead of silently omitting.

## `src/agent/factor_researcher.py` (working tree)

1. `_backtest_one` builds **one** `FactorBacktester(columns=required_*)` per
   hypothesis (signature kept `(bt, h, horizon)` for the existing test doubles).
2. Novelty screen uses `FactorBacktester(columns=None, sample_every=5)`
   (`SCREEN_SAMPLE_EVERY`), logs `full_panel=True`; the accepted result dict
   carries `"novelty_subsample": {"every_days": 5, "note": "corr on ~1/5 trading
   days"}`.
3. Screening artifacts are lazy: `_LazyDefaultFactors` computes one default
   factor at a time for `_screening` (with the old `default_factor_frame()`
   try/except **degradation restored**: a failed panel/factor is skipped, not a
   batch crash); `_LazyPastSeries` does the same for past factors. Neither holds
   a materialized frame.
4. Before a verdict backtest: `bt.release_panel()`; the next screening reloads
   the same 1/5 panel.
5. The prompt-only `correlation_pairs` uses `PROMPT_CORR_STRIDE=5` (1/25 rows);
   `_screening`'s pairwise correlations still use the full 1/5 panel and the same
   `compute_factor` calls.
6. A4/冗余 reject rows append `（novelty screen on ~1/5 trading days）` to
   `reject_reason`, so downstream does not read a subsample correlation as a
   full-panel measurement.

## Tests

- `tests/test_factor_backtester_columns.py` is **committed** (Fix round 2 F4).
  It has a module-level guard: if `FactorBacktester.__init__` has no `columns`
  parameter ⇒ `pytest.skip("requires working-tree column-pruning patch")`
  (clean HEAD = 1 skipped, no false red). On the patched tree it runs:
  unrequested-family read proof, `sample_every`, a **full-family empty-table
  synthetic DB** (40 stocks × 160 dates) asserting `columns=None` vs pruned
  `verdict`/`excess_t`/`ic_mean`/`n_dates` are `==`, and the composite
  `_data_builds == 1` assertion.
- `tests/test_mc1_direction_class.py` / `tests/test_rejected_status_enum.py`:
  their `FactorBacktester` stubs accept `**kwargs` (`columns/sample_every/
  correlation_pairs(every=…)`). Stay in the working tree (only needed with this
  patch).

## How to verify in the current tree

```bat
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 -m pytest ^
  tests/test_factor_backtester_columns.py tests/test_research_inputs.py -q

C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 ^
  scripts/bench_factor_bt.py --variant pruned

C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 -m ^
  src.utils.mem_guard --max-rss-mb 4500 --min-free-mb 0 -- ^
  C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 ^
  scripts/prove_researcher_backtest.py
```

`scripts/prove_researcher_backtest.py` monkeypatches only the LLM response with
a schema/A4-passing hypothesis, runs the real `run(1)` against the real DB, and
asserts `_backtest_one` executed and a row landed in `factor_hypotheses`; it
prints the process RSS peak.

Real measured results with this patch: pruned full-market bench
**3569.5 MB** with `close_nom` in the core (2987.7 before F2; the +582 MB is the
`stock_daily` join), same verdict/test fields; a fundamental-family backtest
(`debt_to_asset`, real `_backtest_one` proof) peaks **4163 MB** tree RSS →
researcher cap **4500**; subset-DB invariance equal across four revisions; real
`factor_researcher --propose` rc=0 (A4-rejected, no memory failure). Fix round 2
proof: `scripts/prove_researcher_backtest.py` (real DB, real backtest, one row).

## `src/web_server.py` (also working tree only)

Three edits (Fix round 2 · F1/F2): `factor_generation` cap 12000 +
`--min-free-mb 13000` (**deferred**: this job cannot be pruned, so on a 16 GB box
it exits rc=76 by design — ⛔ not fixed); `factor_researcher_propose` cap **4500**
+ `--min-free-mb 5000` (a fundamental-family proof peaked 4163 MB tree RSS under
the initial 4000 cap → 4500). Both commands go through the committed wrapper
**`scripts/run_budgeted.py`** (rc 76/77/80 → `DEFERRED ...` + exit 0; rc 75 →
exit 1), so a deliberate defer is not recorded as a failed job. On this machine
the researcher will **defer every night while available < 5000 MB** — that is
intended; it only runs once memory is freed. See
`docs/patches/factor-memcap-web_server.md`. Effective on the next web_server
restart.
