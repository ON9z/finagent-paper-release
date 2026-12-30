@echo off
REM FinAgent weekly factor IC evaluation (Saturday)
cd /d "C:/Users/<USER>\finagent"
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" "ic_eval_weekly.py" >> "ic_report.txt" 2>&1
