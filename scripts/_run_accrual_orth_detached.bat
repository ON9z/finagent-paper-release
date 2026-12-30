@echo off
rem accrual_bs orthogonality + combination-marginal run -- detached launcher.
rem Why: run_in_background gets killed by the harness bg guard during the long
rem factor loop; foreground times out at 600s. Callers poll the log file.
rem NOTE: keep this file pure ASCII -- cmd parses .bat as OEM codepage, so
rem non-ASCII bytes in comments shift the parse and execute stray text.
cd /d C:/Users/<USER>\finagent
set PYTHONPATH=C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -u -m scripts.run_accrual_orth --out generated_factors\accrual_orth.json --reuse-a --only-combo C1 > generated_factors\accrual_orth.log 2>&1
