@echo off
REM Eastmoney board membership daily snapshot (user 2026-12-06 approved, 16:00 task).
REM 7,142 stocks x 1 slist request, ~1.1s/stock with jitter => ~2-2.5h.
REM slist is reachable; clist is IP-blocked. Resume: rows already dated today are skipped.
REM Consecutive network errors => rc4 abort (no immediate retry).
cd /d "C:/Users/<USER>\finagent"
if not exist "logs" mkdir "logs"
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m scripts.skill_guard --entry scripts/collect_em_board_membership.py >> "logs\em_board_membership.log" 2>&1
if errorlevel 1 exit /b 2
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 scripts\collect_em_board_membership.py --sleep 0.7 >> "logs\em_board_membership.log" 2>&1
