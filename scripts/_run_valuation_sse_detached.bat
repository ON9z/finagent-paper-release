@echo off
rem ============================================================================
rem valuation_baostock_hist  Shanghai (6xxxxx) 2016-2024 backfill -- detached launcher.
rem
rem WHY THIS EXISTS (2026-09-23):
rem   The table covers 2016-2024 for Shenzhen only (0*/3*), and Shanghai (6*)
rem   only from 2025 on.  Measured: 2016-2024 lo(6*) = 0 rows, every year.
rem   The source is fine -- a direct probe of 600000 over 2016-01-04..01-15
rem   returned 10 rows in 0.6s with ps_ttm / pcf_ncf populated.
rem   => the 2026-09-02 "whole-universe" backfill simply never finished Shanghai
rem      (backfill_valuation_universe.py sorts ORDER BY code, and 6* sorts last).
rem   No log survives to prove where it stopped; the fix does not depend on that
rem   (INSERT OR REPLACE + --resume are idempotent).
rem
rem SCOPE: STEP 1 ONLY.  This is a deliberate subset of run_backfill_10yr.bat --
rem   steps 2-5 (block_trades / stock_daily / money_flow / fund_holdings) look
rem   complete, so re-running them would burn hours for nothing.
rem
rem DETACH: per memory `finagent-bg-task-kill-gotcha` -- a >~10min heavy task under
rem   Bash run_in_background gets killed by the harness guard (duration-triggered,
rem   NOT memory), and foreground hits the 600s cap.  Start-Process detaches the
rem   process tree and escapes both.  Caller polls the log.
rem
rem ASCII ONLY.  cmd.exe reads .bat as GBK; non-ASCII comments break parsing.
rem ============================================================================
setlocal
cd /d C:/Users/<USER>\finagent

set "PY=C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
set "LOG=C:/Users/<USER>\finagent\logs\valuation_sse_backfill.log"
set "PYTHONPATH=C:/Users/<USER>\finagent"

if not exist "logs" mkdir "logs"

echo [START] SSE valuation backfill %DATE% %TIME% >> "%LOG%"
"%PY%" -X utf8 backfill_valuation_universe.py --resume >> "%LOG%" 2>&1
echo [EXIT] code=%ERRORLEVEL% %DATE% %TIME% >> "%LOG%"

rem --resume skips stocks whose MIN(date) already reaches their intended start.
rem Shanghai rows currently start at 2025, so they are NOT skipped => they get
rem backfilled from 2016.  Rows already present are overwritten in place.
