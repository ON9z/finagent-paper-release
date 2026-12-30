@echo off
REM FinAgent evening collection (18:30) - dragon tiger + block trade + money flow re-run
REM (eastmoney data disclosed after 17:00, too late for 15:30 backup)
cd /d "C:/Users/<USER>\finagent"
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" "dragon_tiger_collect.py" >> "backup_log.txt" 2>&1
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" "block_trade_collect.py" >> "backup_log.txt" 2>&1
REM Money flow re-run: the 15:30 run often fires before web_server daily-bar write finishes
REM (coverage crash 10.2%% on 08-24). By 18:30 daily bars are done; idempotent
REM INSERT OR REPLACE backfills the missing rows. Fixes the 08-24 timing race.
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" "collect_money_flow.py" >> "backup_log.txt" 2>&1
REM ETF premium for the #28 chase filter (premium > 5% veto).
REM 2026-10-05 source switch (U16=B): the old IOPV collector's upstream
REM (akshare fund_etf_spot_em -> eastmoney push2) died ~2026-09-18, so
REM etf_premium_daily froze (now DORMANT_BY_DESIGN). Use the NAV-caliber
REM collector instead; it writes etf_premium_nav_daily (THS ETF list, 1 req).
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" "collect_etf_premium_nav.py" >> "backup_log.txt" 2>&1
REM --- mairui limit-down pool + broken-limit pool (added 2026-10-01; plan 8.2.1) ---
REM --days 1 = daily increment and idempotent: an already-collected day costs 0 requests.
REM DO NOT drop --days 1: the no-arg form backfills every missing day (up to --limit 400).
REM Shares the 500/day mairui quota with the 18:40 ztgc event; each run needs <=1 request.
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m src.data.market.limitup_pool_dtgc --days 1 >> "backup_log.txt" 2>&1
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m src.data.market.limitup_pool_zbgc --days 1 >> "backup_log.txt" 2>&1
