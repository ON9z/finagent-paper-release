# 分片报告：guardian-a7-impl

> 队：session-bdd4595b
> 描述：Implement A7 guardian fixes
> 分身文件：`agent-aguardian-a7-impl-38f944b888571418.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

§3.5 is fully covered by `C:/Users/<USER>\finagent\tests\test_force_restart_reclaim.py` — `test_refuses_restart_when_old_thread_will_not_die`:65 (returns False, no second thread), `test_force_restart_does_not_touch_last_tick`:115 (§3's "key" invariant), and the docstring at :71 documents the process-wide `active_count()` race that was replaced with a set-difference check. Nothing outstanding there.

## Closed — stopping at the preparation state as ruled

**Committed**
- `C:/Users/<USER>\finagent\scripts\watchdog_ctl.py` (new, 222 lines) — `beca847`, approved
- `C:/Users/<USER>\finagent\tests\test_watchdog_budget.py` (new, 211 lines, 16 tests)
- `C:/Users/<USER>\finagent\docs\lessons-taxonomy.md` — `cd222d0` (count backfill 45→46; my memory file caused the drift and the guard is a pre-commit hard gate that blocks everyone)

**Deliberately not landed, all gated on the watchdog stop window**
- `(h)` liveness honesty — measured gap: daemon-missing ⇒ `frozen: False` ⇒ `watchdog_probe.py` exits 0 where §5 wants 1. Landing it alone turns that 0 into 1 while the budget is unwired, and `_DAEMON_SPAWN_FAILS` (`src/web_server.py:27`) is a process-local global that resets on the kill ⇒ unbounded kill storm.
- probe exit code 3 / `.runtime_state.json` — old `.bat` reads `errorlevel >= 2` as HANG (`watchdog.bat:36`) and kills, inverting post-market avoidance.
- §4 step 6 (`allow_reuse_address = False` + `server_close()`) — never implemented; only a comment at `src/web_server.py:1657`, and `server_close()` has zero hits. Not a live defect (the msvcrt lock covers the application layer), but the `src/web_server.py:2886` comment claiming it releases the old socket is false since `BaseServer` has no `__del__`.
- `watchdog.bat` — untouched, verified running (PID 12152).

**Verification on record**
- Feed-target: `pace`-without-measurement mutant FAILED `test_pace_returns_1_when_sleep_is_noop` (`assert 0 == 1`); no-budget mutant FAILED 5 tests including `test_budget_trips_at_twelve` (`assert 0 == 11` where `11 = EXIT_TRIP`) and the storm invariant. Real module 16 passed.
- `pace 5` → real 5.105s rc=0. Twelve synthetic restarts → `ALLOW×6 / BACKOFF 30 / BACKOFF 60×4 / TRIP`, 13th stays TRIP.
- `pytest -q` → 927 passed, 1 xfailed; 928 collected vs the 912 baseline.
- `doc_consistency_check.py` → all consistent (I fixed the drift my memory addition caused rather than leaving the gate blocking the team).

**Nothing pending on my side.** Two notes I'd flag if you revisit A7: the plan now carries your §8 correction block, and one item there is still unowned — `src/web_server.py:2886`'s misleading comment, which §8.3 says should be fixed in the same batch as §4 step 6.
