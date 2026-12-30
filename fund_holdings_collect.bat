@echo off
REM FinAgent fund holdings quarterly collection (after disclosure: Apr/Aug/Oct/Mar)
cd /d "C:/Users/<USER>\finagent"
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" "fund_holdings_collect.py" >> "fund_holdings_log.txt" 2>&1
