# FinAgent: A Paper-Trading Prototype and What Its Claims Ledger Records

**English** | [中文](README.zh.md) | [日本語](README.ja.md)

![License](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue) ![verify](https://img.shields.io/badge/verify.py-passing-brightgreen) ![status](https://img.shields.io/badge/status-paper--trading%20prototype-orange)

FinAgent is a research prototype for Chinese-market analysis and paper trading. It uses simulated accounts only, has no broker connection, and has no live order path. This repository publishes sanitized code, documentation, evaluation code, and aggregate results, plus a 28-claim ledger that records what the programme could and could not establish.

## What the ledger records
- Two paper accounts exist: Hunter (CNY 50,000) and Validator (CNY 500,000). Order placement is blocked by a read-only guard for `main_paper`/`portfolio_2`; the `replay_*` accounts are simulation-only replay accounts, not a live path.
- 28 claims carry defect codes, evidence levels, and statuses: retained within a stated scope (some explicitly exploratory), **instrument-confounded** (the measurement instrument, not the model, confounds the result), retracted, or unverified.
- One result is retracted (C14): 158/164 program-distillation entries wrote hard-coded training stock codes. Execution on a training row does not prove generalization.
- The ledger records 0/61 on a factor hard gate but marks it instrument-confounded and not cited (C11). The underlying sweep is a pre-screen: 44 weak/undecided, 6 reverse, 6 unmeasurable, and 5 candidates pending ten gates and a blind holdout.
- A six-arm stock-selection comparison detected no alpha (C28, exploratory). The paper claims no live trading, alpha, superiority over another system, or general financial capability.

## What is inside
- `src/`, `tests/`, `scripts/`, `evals/` (evaluation code; market-data task sets excluded), `docs/` (research notes and ledgers), `config/` templates.
- `docs/PRE_RELEASE-SECURITY.md` records the old git-history credential risk. This repository is a clean tree: no old `.git` history, market data, credentials, logs, or personal data. Whether old credentials were rotated cannot be verified from here, and this repository does not claim they were revoked.
- Package check: `python -X utf8 verify.py` (Python 3.10+, standard library only) checks the manifest hashes, forbidden file types/paths, and secret/PII patterns. It prints a JSON result (`ok: true`, file count, byte count, errors). It does not recompute retrieval metrics or judge scores; the green badge means the package is intact, not that the science has been independently replicated.

## What you can and cannot reuse
You can read the prototype, its tests, the evaluation code, and the adjudicated ledger, and run the package check. You cannot reproduce the numeric results without the licensed market data and external model/API access that are excluded. Paper trading only; no investment advice; no live trading. Code is MIT; documentation is CC BY 4.0.
Related: [RAG evaluation](https://github.com/ON9z/rag-evaluation-release) · [factor-falsification](https://github.com/ON9z/factor-falsification-release) · [PandaAI](https://github.com/ON9z/pandaai-mining-release).
