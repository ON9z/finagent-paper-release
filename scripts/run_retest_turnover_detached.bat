@echo off
rem Turnover-reduction + short-leg removal retest (idio_vol/amihud) -- detached launcher.
rem NOTE: keep this file pure ASCII (cmd parses .bat as OEM codepage).
cd /d C:/Users/<USER>\finagent
set PYTHONPATH=C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m scripts.retest_turnover_liquidity > generated_factors\retest_turnover_run.log 2>&1
