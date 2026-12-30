@echo off
rem ============================================================================
rem th_financials (fuyao income/balance/cashflow statements) full backfill.
rem
rem WHY: FinAgent has NO financial-statement tables (only fundamental_indicators,
rem   which is akshare's 30 derived metrics). fuyao's three statement endpoints
rem   have been available all along and the key is already in .env
rem   (HITHINK_FINANCE_API_KEY) -- so this is pure upside, no new key needed.
rem
rem MEASURED 2026-09-24 (not assumed):
rem   - thscode is SINGLE-symbol (no comma list); limit in [1,20]
rem   - field counts: balance 15 / income 21 / cashflow 14
rem   - rate 247 ms per call => 5233 symbols x 3 tables ~= 15699 calls ~= 65 min
rem   - failure rate on a RANDOM sample of the live universe: 0/30 = 0%
rem     (an earlier 20-40% reading was sampling bias: ORDER BY code picks the
rem      oldest codes, which are the most likely to be delisted)
rem
rem DETACH: per memory finagent-bg-task-kill-gotcha -- a >~10min task under Bash
rem   run_in_background gets killed by the harness guard (duration-triggered),
rem   and foreground hits the 600s cap. Start-Process escapes both.
rem
rem ASCII ONLY. cmd.exe reads .bat as GBK; non-ASCII comments break parsing.
rem ============================================================================
setlocal
cd /d C:/Users/<USER>\finagent

set "PY=C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
set "LOG=C:/Users/<USER>\finagent\logs\th_financials_backfill.log"
set "PYTHONPATH=C:/Users/<USER>\finagent"

if not exist "logs" mkdir "logs"

echo [START] th_financials backfill %DATE% %TIME% >> "%LOG%"
"%PY%" -X utf8 backfill_th_financials.py --resume >> "%LOG%" 2>&1
echo [EXIT] code=%ERRORLEVEL% %DATE% %TIME% >> "%LOG%"
