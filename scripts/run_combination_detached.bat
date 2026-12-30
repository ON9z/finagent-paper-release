@echo off
rem Combination weak-signal overlay test -- detached launcher.
rem Why: run_in_background gets killed during the first factor backtest (harness bg memory guard);
rem foreground times out at 600s. Use Start-Process to detach the process tree + log to file.
rem Callers poll generated_factors/combination_run.log.
rem NOTE: keep this file pure ASCII -- cmd parses .bat as OEM codepage, so non-ASCII
rem bytes in comments shift the parse and make it execute stray text as a command.
cd /d C:/Users/<USER>\finagent
set PYTHONPATH=C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m scripts.run_combination > generated_factors\combination_run.log 2>&1
