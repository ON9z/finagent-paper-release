@echo off
rem Independent re-check of the prior shard's neutralized-t claim (h=5/10/20).
rem Detached: bg guard kills long runs; foreground times out at 600s.
rem NOTE: keep this file pure ASCII -- cmd parses .bat as OEM codepage.
cd /d C:/Users/<USER>\finagent
set PYTHONPATH=C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -u -m scripts._verify_accrual_bs_neutralized --out generated_factors\accrual_neut.json > generated_factors\accrual_neut.log 2>&1
