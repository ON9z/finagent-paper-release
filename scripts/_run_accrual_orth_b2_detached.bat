@echo off
rem accrual_bs same-caliber combination test (compute_composite + backtest_generated).
rem Why detached: harness bg guard kills long runs; foreground times out at 600s.
rem Why backtest_generated and not backtest_composite: this box has 16 GB physical and a
rem concurrent production job (factor_pnl_tracker rebuild) holds up to 9 GB, so
rem backtest_composite's vs_best_single loop (4 concurrent full-df copies, OOM at
rem factor_backtester.py:1174) does not fit. backtest_generated does ONE _backtest_series
rem per call -> memory-feasible. Same 11-gate verdict path, same compute_composite.
rem NOTE: keep this file pure ASCII -- cmd parses .bat as OEM codepage.
cd /d C:/Users/<USER>\finagent
set PYTHONPATH=C:/Users/<USER>\finagent
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -u -m scripts.run_accrual_orth_b2 --out generated_factors\accrual_orth_b2.json --only C1 > generated_factors\accrual_orth_b2.log 2>&1
