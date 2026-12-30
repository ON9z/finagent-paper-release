@echo off
REM ============================================================================
REM Curriculum + due-gate ("learning marathon" daily application)
REM   Named by the user 2026-10-09: "remember to do it, and fold it into the
REM   daily plan (no process conflicts; early morning is fine)".
REM
REM Basis: docs/curriculum-and-verification-layer-20260928.md section 8 row 3.
REM   That doc says this item is "pending a DAILY trigger" and EXPLICITLY forbids
REM   a session cron (ledger A74: "the only driver is a session cron that dies
REM   with the session => it goes silently dark when due").
REM
REM Why 05:10 (the "no process conflicts" the user asked for):
REM   Measured on this host, the only FinAgent tasks in the early morning are
REM   02:00 DB-Optimize (weekly) / 03:30 IC_Eval (weekly) / 03:40 FundHoldings
REM   (monthly); the next one is 07:30 preflight. So 04:00-07:30 is a gap.
REM
REM This file is READ-ONLY with respect to the system: no DB connection, no
REM production writes, no process restarts. Its only writes go under logs/.
REM Exit codes from curriculum_gate.py: 0=ok/degrade/overdue, 1=ledger
REM unreadable ("did not run" is NOT "passed"), 2=budget violated.
REM ============================================================================
cd /d "C:/Users/<USER>\finagent"
REM No timestamp echo here on purpose: %date%/%time% emit GBK on this host and
REM would make this otherwise-UTF-8 log mixed-encoding, and a Python one-liner
REM cannot carry %s / %Y (cmd expands %...% first). The gate's own header line
REM ("curriculum_gate --- YYYY-MM-DD") and the ts field in
REM logs/curriculum_gate_decisions.jsonl already date every run.
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 "scripts\curriculum_gate.py" >> "logs\curriculum_gate_daily.log" 2>&1
