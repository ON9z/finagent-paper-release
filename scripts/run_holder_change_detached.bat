@echo off
rem #268 holder_change (shareholder count) smoke test + full-gate backtest -- detached launcher.
rem NOTE: keep this file pure ASCII (cmd parses .bat as OEM codepage).
cd /d C:/Users/<USER>\finagent
set PYTHONPATH=C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m scripts.backtest_holder_change > generated_factors\holder_change_run.log 2>&1
