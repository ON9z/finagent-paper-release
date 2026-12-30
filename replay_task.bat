@echo off
REM FinAgent replay (19:15 weekdays) - crocodile (post-market) + hunter (intraday) replay + reconciliation
cd /d "C:/Users/<USER>\finagent"
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" "replay_daily.py" >> "replay_log.txt" 2>&1
