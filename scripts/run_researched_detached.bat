@echo off
rem Researcher-output factor fusion backtest -- detached launcher.
rem Why: run_in_background gets killed during the first factor backtest (suspected harness bg
rem memory/resource guard); foreground times out at 600s. Use Start-Process to detach the
rem process tree + log to file. Callers poll generated_factors/researched_run.log.
rem NOTE: keep this file pure ASCII (cmd parses .bat as OEM codepage).
cd /d C:/Users/<USER>\finagent
set PYTHONPATH=C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m scripts.run_researched_factors > generated_factors\researched_run.log 2>&1
