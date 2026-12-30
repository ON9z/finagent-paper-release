# 分片报告：p5-state

> 队：session-36378bd5
> 描述：Probe #5 state and tests
> 分身文件：`agent-ap5-state-14a3f6c937c34cf7.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Report delivered to `team-lead` via SendMessage (the earlier plain-text version wasn't visible to teammates — that was my error).

Summary of what the probe found:

**The item is already closed.** `trading_daemon.py:2096 _should_force_liquidate` stores a **calendar** `date` and compares with a plain `!= today` (`:2111`), written back at `:615`. It cross-day resets by inequality, not date arithmetic. The regression test `tests/test_liquidated_today_reset.py` exists and passes (8 passed, ran it), covering "Day2 still fires" in `test_cross_day_reset`.

**The requested change is a no-op.** `current_trade_date` has **0 occurrences repo-wide**; the real abstraction is `src/utils/calendar.py get_calendar()`. And trade-day semantics are already enforced upstream — `_tick:454` returns early via `_is_trading_day_cached(today)`, so the flag can only ever hold a trading day, and a pure `!=` comparison fires for any later date (weekend/holiday included).

**Class-wide census (8 same-class "once per day" mechanisms)** — notably `orchestrator._safe_reduction_already_done` (`orchestrator.py:1350`) already keys on the **trade date** and deliberately uses DB persistence because "内存 global_state 在进程重启后归零"; `scheduler._last_run` (`scheduler.py:389`) persists to disk. The daemon's flag is the in-memory outlier. Also `RiskManager._trade_count_today` (`risk_manager.py:46/149/206`) is never reset in production — `reset_daily()` is called only from tests.

**Three premise corrections worth the lead's attention:** (1) the named symbol doesn't exist; (2) the change can't turn anything green; (3) there's a second, unrecorded reason E1 never bit — `FinAgent_0800_restart_daily` (verified present, next run 2026/9/25 08:00) `taskkill`s web_server daily, so every in-memory daily flag is zeroed by process death.

Four items marked **未核** (whether the 08:00 restart actually succeeded today; mid-window restart frequency; whether `RiskManager` is a live gate; and whether partial liquidation failure + unconditional flag-set is reachable) — none written up as conclusions. No files were written or modified.
