# FinAgent research prototype release (sanitized)

Source code, tests, scripts, research notes, documentation, evaluation code, and aggregate results for FinAgent, a paper-trading research prototype for Chinese financial markets. No live trading, no brokerage connection, no investment advice.

## Excluded
All futures/A-share market data (`D:/FinAgentData`, `generated_factors/`, `data/`, frozen task datasets, per-stock dumps, event-return CSVs, raw factor series); `.git` history; `.env*`, beta keys/invites, secrets; logs; backups; caches; screenshots; binary documents; third-party model weights. Personal identifiers were redacted in copied text.

## Status
Claims are governed by the C01–C28 ledger; C14 is retracted, C11 instrument-confounded, C28 exploratory. A read-only guard blocks order placement for `main_paper`/`portfolio_2` (`replay_*` exempt).

Verify with `python -X utf8 verify.py`.
