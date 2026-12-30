@echo off
rem P0 factor-family synthesis layer -- detached launcher.
rem NOTE: keep this file pure ASCII (cmd parses .bat as OEM codepage).
cd /d C:/Users/<USER>\finagent
set PYTHONPATH=C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m scripts.backtest_factor_families > generated_factors\factor_families_run.log 2>&1
