@echo off
REM FinAgent mairui limitup pool (hslt/ztgc) -- daily incremental pull.
REM ============================================================================
REM KEEP THIS FILE PURE ASCII. cmd.exe parses .bat with the OEM codepage
REM (GBK/936 on zh-CN Windows). UTF-8 non-ASCII bytes desync the parser and can
REM swallow the next ASCII char -- observed 2026-09-18 as "'cho' is not
REM recognized" (= `echo` lost its leading `e`), which silently broke the whole
REM backup chain (FinAgent_Backup LastTaskResult=255). Rationale notes for THIS
REM file live in docs/evidence-20260919-mairui-liveness.md, not here.
REM ============================================================================
REM WHY THIS FILE EXISTS
REM   limitup_pool_mairui had ZERO scheduling: its only driver was a session
REM   cron, which dies with the session. Result = a 348-trading-day gap
REM   (2025-02-13 -> 2026-07-15, 21% of the table, inside the split=0.7 test window).
REM
REM *** THIS IS THE ALTERNATE PATH AND IS NOT REGISTERED. ***
REM   Primary schedule = in-process scheduler event `mairui_ztgc` @18:40
REM   (src/agent/scheduler.py SCHEDULE + handler in src/web_server.py).
REM   Register THIS task only if the primary proves unreliable. Criterion:
REM   /api/health -> events_status.mairui_ztgc is failed/skipped on 2 or more
REM   CONSECUTIVE trading days. Do NOT enable both: the 500/day quota is shared
REM   across processes and the collector's 30-min lock is the only guard against
REM   double-burning it (and a 429 has no Retry-After = the day is over).
REM
REM QUOTA / BEHAVIOUR
REM   500 requests/day (free tier). Default no-arg mode scans every trading day
REM   from 2020-01-01 and skips dates already in the table, so a multi-day
REM   outage self-heals; steady state is 1 request per trading day. The
REM   collector self-filters non-trading days (0 HTTP), records usage in
REM   logs/mairui_quota.json, holds logs/.mairui_ztgc.lock for 30 min, and stops
REM   on 429 (no Retry-After = daily quota gone; next-day resume is idempotent).
REM   `-u` keeps stdout unbuffered so the log mtime is a trustworthy signal
REM   (see the 2026-09-19 itick false-stall: a block-buffered child froze its
REM   log for 49 min while it was in fact still writing to the DB).
REM ============================================================================
cd /d "C:/Users/<USER>\finagent"
if errorlevel 1 (
    echo [FAIL] cd to finagent dir failed >> "C:/Users/<USER>\finagent\logs\mairui_ztgc.log" 2>&1
    exit /b 1
)
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -u -m src.data.market.limitup_pool_mairui >> "C:/Users/<USER>\finagent\logs\mairui_ztgc.log" 2>&1
exit /b %errorlevel%
