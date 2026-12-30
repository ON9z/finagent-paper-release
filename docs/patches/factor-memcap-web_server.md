# Factor jobs: subprocess RSS ceiling (web_server worktree edits)

Status: **applied in the working tree, not committed**. `src/web_server.py`
carries another window's uncommitted feature (the `factor_researcher_propose`
scheduler block), so staging that path would sweep ~240 foreign lines. These
edits take effect on the next web_server restart (the 08:00 restart task does
that).

Why: `logs/factor_generation.log` and `logs/factor_researcher.log` record
4.4–4.9 GiB `MemoryError`/`ArrayMemoryError` allocations from the nightly
factor backtests on this 8 GB laptop.

Guard: `src/utils/mem_guard.py` (committed) runs a command under a process-tree
RSS ceiling (rc 75 `MEMCAP_ABORT`) and, with `--min-free-mb N`, refuses to spawn
when available memory is below N (rc 76 `MEMFLOOR_ABORT`; rc 77 fail-closed
without psutil).

## Fix round 2 (2026-12-06): 22:00 generation is DEFERRED, 23:15 researcher is fixed

Measured baseline (2026-12-03/04): both jobs died with
`MEMCAP_ABORT rss=1003/1006/1207/1234MB` under the original 1200/1000 MB caps.

- **22:00 `factor_generation` = ⛔ NOT FIXED / intentionally deferred.**
  This job runs *arbitrary LLM-written code* over the raw panel; it may read any
  raw column, so it cannot be column-pruned per hypothesis and there is no
  windowed/sampled generation panel yet. On this 16 GB laptop routine available
  memory is below the floor, so it will exit **rc=76** (`MEMFLOOR_ABORT`) before
  spawning. That is deliberate: the job **defers** instead of dying mid-panel.
  ⛔ It must not be reported as fixed until a windowed/sampled generation panel
  exists.
- **23:15 `factor_researcher_propose` = fixed**, with column pruning + a
  1/5-trading-day novelty screen + `close_nom` in the price core (so the data
  contract is not silently weaker than the full-panel arm). Cap **4500 MB**,
  floor **5000 MB**. Measured: the price-only pruned backtest peaks 3569.5 MB;
  a **fundamental-family** hypothesis (`debt_to_asset`, proving the real
  `_backtest_one` path) peaks **4163 MB** tree RSS under the 4000 cap → the cap
  must be 4500. Evidence: `scripts/prove_researcher_backtest.py`.

## Edit 1 — factor_generation (22:00) — DEFERRED

Before:
```python
_fr = subprocess.run(
    [py, "-X", "utf8", "-m", "scripts.run_factor_generation",
     "--count", "5", "--out-dir", str(_fg_out)],
    cwd=str(_fg_root), capture_output=True, text=True,
    encoding="utf-8", errors="replace", timeout=2700)
```
After (R0b Fix round 2 — cap 12000, floor 13000 ⇒ normally a deliberate defer):
```python
_fg_budget = [py, "-X", "utf8", "-m", "scripts.run_budgeted",
              "--cap-mb", "12000", "--min-free-mb", "13000", "--"]
_fr = subprocess.run(
    _fg_budget + [
        py, "-X", "utf8", "-m", "scripts.run_factor_generation",
        "--count", "5", "--out-dir", str(_fg_out)],
    cwd=str(_fg_root), capture_output=True, text=True,
    encoding="utf-8", errors="replace", timeout=2700)
```
⚠ On a 16 GB box with ordinary load, `available` is well below 13000 MB ⇒ this
job **defers every night**. `scripts.run_budgeted` maps the mem_guard floor rc
**76** (also 77/80) to `DEFERRED reason=rc76 ...` + **exit 0**, so the scheduler
does not mark a deliberate defer as failed. `⛔ 不声称已修复.`

## Edit 2 — factor_researcher_propose (23:15) — fixed

Before:
```python
_frr = subprocess.run(
    [_py, "-X", "utf8", "-m", "src.agent.factor_researcher",
     "--propose", str(_frr_n)],
    cwd=str(_frr_root), capture_output=True, text=True,
    encoding="utf-8", errors="replace", timeout=2400)
```
After (R0b Fix round 2 — cap 4500, floor 5000; the 4000 cap aborted a
fundamental-family proof at 4163 MB):
```python
_frr_budget = [_py, "-X", "utf8", "-m", "scripts.run_budgeted",
               "--cap-mb", "4500", "--min-free-mb", "5000", "--"]
_frr = subprocess.run(
    _frr_budget + [
        _py, "-X", "utf8", "-m", "src.agent.factor_researcher",
        "--propose", str(_frr_n)],
    cwd=str(_frr_root), capture_output=True, text=True,
    encoding="utf-8", errors="replace", timeout=2400)
```

### Deferral semantics (committed wrapper `scripts/run_budgeted.py`)

The scheduler raises on any non-zero rc. The wrapper decides what a non-zero rc
means:

| child rc | meaning | wrapper |
|---|---|---|
| 76 / 77 / 80 | free-memory floor / no psutil / research env | `DEFERRED reason=rc..` → exit **0** |
| 75 | real `MEMCAP_ABORT` | `MEMCAP rc=75` → exit **1** |
| other | pass through | unchanged |

On this 16 GB machine `available` is typically 2.6–2.8 GB, i.e. **below the
researcher floor of 5000 MB** ⇒ `factor_researcher_propose` will
**defer every night (exit 0 + `DEFERRED reason=rc76`)**. That is intended: it
runs only after memory is freed. It must not be read as a failed job.
`tests/test_run_budgeted.py` locks the rc mapping (76/77/80→0, 75→1, others
pass through).

## Edit 3 — generic mairui pool runner (`_run_mairui_pool_event`)

Unchanged (2000 MB, no floor).

Before:
```python
_r = subprocess.run([py, "-X", "utf8", "-m", module] + list(extra),
                    cwd=cwd, stdout=_f, stderr=subprocess.STDOUT,
                    timeout=1500)
```
After:
```python
_memcap = [py, "-X", "utf8", "-m", "src.utils.mem_guard",
           "--max-rss-mb", "2000", "--"]
_r = subprocess.run(
    _memcap + [py, "-X", "utf8", "-m", module] + list(extra),
    cwd=cwd, stdout=_f, stderr=subprocess.STDOUT,
    timeout=1500)
```

A cap hit surfaces as child rc 75 (`MEMCAP_ABORT` in the log); the scheduler
already treats any non-zero rc as failed/empty. A floor hit surfaces as rc 76
(`MEMFLOOR_ABORT`) before any child exists — for the 22:00 generation job that
is the intended, declared state.
