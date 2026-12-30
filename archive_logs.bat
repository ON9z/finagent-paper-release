@echo off
REM FinAgent daily log archive prune (keep 3 days) - scheduled by FinAgent_LogArchive 23:50
cd /d "C:/Users/<USER>\finagent"
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" "archive_logs.py" >> "archive_logs.txt" 2>&1
