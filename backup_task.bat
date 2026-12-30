@echo off
REM FinAgent daily backup + money flow + margin collection (15:30)
REM ============================================================================
REM KEEP THIS FILE PURE ASCII. cmd.exe parses .bat with the OEM codepage
REM (GBK/936 on zh-CN Windows). UTF-8 non-ASCII bytes desync the parser and can
REM swallow the next ASCII char -- observed 2026-09-18 as "'cho' is not
REM recognized" (= `echo` lost its leading `e`), which silently broke the whole
REM backup chain (FinAgent_Backup LastTaskResult=255). Chinese rationale notes
REM used to live here; they were MOVED to docs/backup-task-notes.md, not deleted.
REM ============================================================================
cd /d "C:/Users/<USER>\finagent"
if errorlevel 1 (
    echo [FAIL] cd to finagent dir failed >> "C:/Users/<USER>\finagent\backup_log.txt" 2>&1
    exit /b 1
)

REM MOVED 2026-09-22: the critical backup call that used to sit HERE now runs near
REM the bottom, just before the weekly block. It copies market_data.db via the SQLite
REM online backup API against a DB under active write, so it can take HOURS.
REM Measured: 09-20 -> 2.5 min (15:30:01..15:32:37). 09-21 -> 4h11m (15:30:05..19:41:15).
REM The task limit is PT2H => on 09-21 the task was killed at 17:30 and EVERY LINE
REM BELOW THIS POINT NEVER RAN (all 3 integrity sentinels, money flow, margin,
REM valuation, baostock valuation, minute history, turnover, t3_daily, weekly --all).
REM Evidence: in the 27,792-line backup_log.txt the string "2026-09-21" appears
REM exactly ONCE -- inside the backup's own header. Nothing else logged that day.
REM Full rationale: docs/backup-task-notes.md section 4. KEEP THIS FILE PURE ASCII.
REM ---------------------------------------------------------------------------
REM Data integrity check (2026-09-19). WHY: the cross-code contamination found
REM this day (2,552 rows in stock_daily_qfq + 44 in stock_daily) sat in the DB
REM with NOTHING checking it -- the detection was a one-off manual scan. This
REM runs the same class of checks daily, right after the backup.
REM   * OBSERVE mode on purpose: NO --strict => its exit code can never break
REM     the backup chain. It reports invariants (zero-baseline, e.g. high<low,
REM     amount=0 with trades) plus observed counts (turnover=0 on ETFs, cross-
REM     table code gaps, same-day cross-code bar duplicates).
REM   * --days 3 covers yesterday fully ingested (qfq_daily finishes ~18:30;
REM     this runs 15:30 => it verifies the PREVIOUS session, a 1-day lag).
REM   * Details: scripts/data_integrity_sentinel.py docstring.
REM ---------------------------------------------------------------------------
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "scripts\data_integrity_sentinel.py" --days 3 >> "backup_log.txt" 2>&1
REM Also check stock_daily: the `or 0` fabrication class lives THERE (measured 208 rows
REM in the last 30 trading days, pre_close<=0 mostly), while stock_daily_qfq is clean.
REM Different tables, different baselines -- do not compare the two counts.
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "scripts\data_integrity_sentinel.py" --table stock_daily --days 3 >> "backup_log.txt" 2>&1
REM 09-20 fix #105 (half 2): the two calls above only look at the last 3 days, so
REM a defect that polluted a period >3 days ago is INVISIBLE -- #229 (STAR-board
REM volume x100) was only found by a hand-run full-DB scan. --full-history runs
REM the zero-baseline invariants over the WHOLE table, no date window.
REM Measured cost 2026-09-20: 47.8s for all 8 main tables (stock_daily ~22s).
REM Baseline at wiring time: stock_daily 56,409 / stock_daily_qfq 610 violations
REM (the #104 fabricated-zero stock; dropping to 0 once backfill_turnover_from_qfq
REM is applied). Do NOT be surprised by rc=1 until that repair ships.
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "scripts\data_integrity_sentinel.py" --full-history >> "backup_log.txt" 2>&1
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "collect_money_flow.py" >> "backup_log.txt" 2>&1
REM 09-17 fix #97: used to run margin_collect.py -> MarginFetcher (eastmoney
REM RPTA_RZRQ_LSHJ), which has NO short-selling field. Old code hardcoded
REM short_balance=0.0 and omitted total_balance => wrote "unknown" as "zero",
REM faking 10 days (09-02..09-15) of zero short balance. Switched to akshare
REM macro_china_market_margin_sh/_sz: complete fields, idempotent INSERT OR
REM REPLACE, single call, no per-date loop, no ban risk. margin_collect.py is
REM kept on disk but no longer scheduled. Details: docs/backup-task-notes.md
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "backfill_margin_2016.py" >> "backup_log.txt" 2>&1
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "collect_valuation.py" >> "backup_log.txt" 2>&1
REM Trading-day guard: baostock server is down on weekends/holidays. Skip baostock steps when not a trading day.
set IS_TRADE=0
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -c "from src.data.sources.sina_client import SinaClient; from datetime import date; sc=SinaClient(cache_enabled=True); cal=sc.get_trade_calendar(); today=str(date.today()); ok=today in set(cal.iloc[:,0].astype(str)) if cal is not None else date.today().weekday()<5; exit(0 if ok else 1)" 2>nul
if %errorlevel% equ 0 set IS_TRADE=1

if "%IS_TRADE%"=="1" (
    REM Baostock incremental (P0-P3): valuation cross-check + 5min history backfill
    REM 09-19 fix: `backfill_qfq_daily.py --days 30` was REMOVED from here.
    REM It was a SECOND writer of stock_daily_qfq -- same script as the scheduler
    REM (src/web_server.py:1557, qfq_daily), with no cross-process lock, so the two
    REM pipelines fought over market_data.db's single WAL write lock and produced
    REM "database is locked" (P0-1). qfq is owned by the scheduler alone now.
    REM Details: docs/backup-task-notes.md section 2, docs/evidence-20260919-p01.md
    "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "collect_valuation_baostock.py" >> "backup_log.txt" 2>&1
    "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "backfill_minute_history.py" --days 30 >> "backup_log.txt" 2>&1
    REM Turnover enrichment (sina kline has no turnover -> backfill from baostock, fraction scale)
    "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "scripts\backfill_turnover.py" --latest >> "backup_log.txt" 2>&1
)
REM Macro data (monthly): collect on first day of month
powershell -NoProfile -Command "if((Get-Date).Day -eq 1){exit 0}else{exit 1}"
if %errorlevel%==0 (
    "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "collect_macro.py" >> "backup_log.txt" 2>&1
)
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "t3_daily.py" >> "backup_log.txt" 2>&1

REM LLM call health, unattended daily. WHY here and not only in the SessionStart hook:
REM   the SessionStart hook fires ONLY when a human opens a session, so an LLM failure
REM   could go unseen for days -- that violates "the alarm lives inside the writer"
REM   (the writer is the LLM call, which runs every day). Placed ABOVE the backup copy
REM   so a slow copy can never starve it. See check_pending.py :: check_llm_calls().
REM ASCII ONLY -- cmd.exe reads this file in the GBK code page.
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "scripts\check_pending.py" --llm-only >> "backup_log.txt" 2>&1

REM Critical backup (P0 models + agent_memory + market_data). MOVED here from the top
REM on 2026-09-22 -- see the note at the top of this file. Placing it LAST means a slow
REM copy can no longer starve the collectors and the integrity sentinels above.
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "backup_data.py" >> "backup_log.txt" 2>&1

REM Weekly full backup on Friday (includes minute_bars + VACUUM)
powershell -NoProfile -Command "if((Get-Date).DayOfWeek -eq 'Friday'){exit 0}else{exit 1}"
if %errorlevel%==0 (
    "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "backup_data.py" --all >> "backup_log.txt" 2>&1
    "C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "vacuum_db.py" >> "backup_log.txt" 2>&1
)
