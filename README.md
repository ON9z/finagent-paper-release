# FinAgent: A Paper-Trading Research Prototype for Chinese Financial Markets

**English** | [中文](README.zh.md) | [日本語](README.ja.md)

![License](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue) ![verify](https://img.shields.io/badge/verify.py-passing-brightgreen) ![status](https://img.shields.io/badge/status-paper--trading%20prototype-orange)

FinAgent is a research prototype for analysing Chinese financial markets and running paper-trading experiments. It covers A-share stocks, funds, bonds, indices, and convertible bonds. It uses simulated accounts only: there is no broker connection and no live order path. This repository publishes the sanitized application code, tests, scripts, evaluation code, documentation archive, and aggregate results, together with a 28-claim ledger that records what the programme could and could not establish.

## At a glance

| Item | What is in this repository |
|---|---|
| Language / runtime | Python (package metadata requires >=3.11; `verify.py` works on 3.10+ with the standard library) |
| Interfaces | Typer CLI (`finagent ...`) and a local HTTP dashboard (`python -m src.web_server`, default `localhost:8888`) |
| Storage | SQLite databases for market data, minute bars, agent memory, and replay; **the databases are not included** |
| LLM layer | OpenAI-compatible client configured through environment variables (DeepSeek is the primary provider in the code); **no keys are included** |
| Trading mode | Paper trading only. Two research paper accounts are blocked from placing orders by a read-only guard; a separate calendar-driven execution ledger is a paper workflow |
| Evidence | `docs/mc4-conclusion-ledger-20261214.md` and `.jsonl` (C01–C28), plus evaluation code and aggregate results |
| Package check | `python -X utf8 verify.py` (manifest, file types, credentials, PII only—not a scientific rerun) |

## Architecture

```
data sources                  storage                    analysis                 decision / agents
Sina, Baostock, Tencent  ->  SQLite (market_data,   ->  regime, technical,   ->  Orchestrator (7 stages)
AKShare, iWenCai,             minute_bars,               sector, sentiment,       TradingDaemon (intraday)
Miaoxiang, Mootdx, ...        agent_memory, replay)      chase filters, ...       SignalEngine, Strategist,
        |                            |                                               RiskManager, factor stack
        v                            v                                                        |
  source_chain fallback        SQLAlchemy models                                                  v
                                                                                       paper simulation
                                                                                       PaperBroker / Portfolio
                                                                                       DualPortfolioManager
                                                                                       ExecutionLedger (calendar)
                                                                                              |
                                                                                              v
                                                                                       memory / reflection
                                                                                       CLI + local HTTP API
```

## What is inside

### Data layer — `src/data/`
- `sources/`: clients for Sina, Baostock, Tencent, AKShare, iWenCai, Miaoxiang, Mootdx, iTick, TH Finance, and ZZShare, plus `source_chain.py` for fallback.
- `market/`: stocks, indices, funds, ETF scanner, dragon-tiger list, margin trading, northbound flows, block trades, fund holdings, limit-up pools, futures daily/minute helpers, announcements.
- `news/`: scrapers, jieba NLP pipeline, rule-based sentiment, policy extraction.
- `storage/`: SQLAlchemy engine, 28 ORM models, 13 repositories.
- Data lives outside the repository. `config/default.yaml` resolves paths from `system.data_root` (redacted to `<EXCLUDED_DATA_ROOT>` here); the expected databases are `market_data.db`, `minute_bars.db`, `agent_memory.db`, and `replay.db`.

### Analysis — `src/analysis/`
Market regime detection, technical indicators and ATR stops, sector rotation, fundamentals, market breadth, market structure, sentiment and short-term sentiment, screening, chart maths, northbound analysis, chase filters, limit-up rules, panic extremes, and return attribution.

### Agents and factor research — `src/agent/`
- **Decision loop**: `AgentOrchestrator.run_daily_cycle` runs `observe → analyze → think → decide → act → reflect → brief`. `TradingDaemon` handles intraday scanning. `SignalEngine`, `Strategist`, `RiskManager`, `paper_risk`, `risk_budget`, and `goal_ledger` sit around them.
- **Factor stack**: `factor_library`, `factor_backtester`, `factor_researcher`, `factor_graveyard`, `factor_registry`, `factor_units`, and `finance_pit_factors`. The factor research line is documented separately in the [factor-falsification release](https://github.com/ON9z/factor-falsification-release).
- **Memory and learning**: `memory.py` (SQLite vector memory), `reflector.py`, `learning_officer.py`, `memory_auditor.py`, `attribution.py`, `outcome_attribution.py`, `review_system`, and `briefing.py`.

### Paper trading and the execution track — `src/simulation/`, `src/agent/execution_pipeline.py`
- `PaperBroker`, `PaperPortfolio`, `DualPortfolioManager`, `constraints`, `fee_calculator`, `matching`, `metrics`, and `backtester` implement A-share paper-trading rules: T+1, price limits, stamp duty and fees, slippage, and position constraints.
- Research paper accounts:
  - Hunter (`main_paper`, CNY 50,000) — intraday fast-trading path;
  - Validator (`portfolio_2`, CNY 500,000) — post-market analysis path.
- `FAST_TRACK_READ_ONLY = True` blocks order placement for `main_paper` and `portfolio_2`. `replay_*` accounts are simulation-only replay accounts, not a live path.
- A parallel, calendar-driven **execution track** lives in `src/agent/execution_pipeline.py` and `src/simulation/execution_ledger.py`: pre-market IPO reminders, closing-time reverse repo for idle cash (GC001/R-001), post-market settlement, dividend low-volatility rebalancing, panic rebalancing, and IPO-exit handling. It writes an execution ledger (`exec_*` tables) and is deterministic; it is not a broker integration and not a live trading channel.

### Interfaces
- CLI (Typer): `data`, `news`, `sim`, `analyze`, `agent`, `db`, `schedule`, `benchmark`. Examples: `finagent data fetch`, `finagent analyze regime`, `finagent agent briefing`, `finagent sim portfolio`, `finagent db status`, `finagent schedule run-daily`, `finagent benchmark run`.
- Local dashboard: `python -m src.web_server` serves the UI and JSON endpoints under `/api/` (dashboard, market, portfolio, trading day, run daily, memories, briefing, search, quote, scheduler, memory audit, cashflow, compare, goals, PnL, …). `docs/ARCHITECTURE.md` describes the process roles: web server + in-process TradingDaemon + scheduler + health monitor.

### Evaluation, ledgers, and documentation
- `docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`: 28 adjudicated claims (C01–C28) with defect codes, evidence levels, and statuses. Statuses include retained within a stated scope (some explicitly exploratory), instrument-confounded (the measurement instrument, not the model, confounds the result), retracted, and unverified.
- Key ledger facts: C14 is retracted (158/164 program-distillation entries wrote hard-coded training stock codes; execution on a training row does not prove generalization); C11 is instrument-confounded and not cited (the ledger records 0/61 on a factor hard gate, while the underlying sweep is a pre-screen with 44 weak/undecided, 6 reverse, 6 unmeasurable, and 5 candidates pending); C28 is exploratory (no alpha detected in a six-arm stock-selection comparison).
- `evals/` contains evaluation code and generators; frozen task datasets containing A-share prices, announcements, or stock mappings are excluded.
- `docs/` is a large research archive (over 6,000 files, mostly Markdown) covering MC4, the LLM lifecycle audit, factor studies, and historical futures-cup notes. It is not one coherent current manual: start from `docs/ARCHITECTURE.md` (a 2026-09-26 snapshot), `docs/mc4-conclusion-ledger-20261214.md`, `docs/mc4-definitions-v2-20261216.md`, `docs/llm-lifecycle-paper-20261029/`, and `docs/PRE_RELEASE-SECURITY.md`. Some archived notes contain superseded claims.
- `tests/` holds 465 test modules, `scripts/` holds the research and operator scripts (including `scripts/root_scripts/` for the original top-level scripts).

## Quick start and verification

Package integrity (works from this repository alone):

```bash
python -X utf8 verify.py
```

This prints JSON with `ok`, file count, byte count, and errors. It checks manifest hashes, forbidden file types/paths, and credential/PII patterns. It does not run the application, tests, or evaluation.

To run the application (requires Python >=3.11 and data not included here):

```bash
pip install -e .                  # or: pip install -e ".[dev]"
cp .env.example .env              # fill in your own API keys; never commit .env
# edit config/default.yaml: system.data_root -> your local data directory
finagent --help
python -m src.web_server          # local dashboard on http://localhost:8888
```

The market databases, minute bars, model files, and judge/LLM credentials are excluded. Without them, the full pipeline, web dashboard, and numeric evaluations cannot be reproduced. No live brokerage connection exists.

## What is excluded, and security

- **Market data**: all A-share/futures databases, minute bars, generated factors, caches, frozen evaluation task sets, per-stock dumps, event-return CSVs, and raw factor series.
- **Credentials and history**: `.env*` (only placeholder `.env.example` is present), beta API key/invite files, `*.secret`, and any old `.git` history. `docs/PRE_RELEASE-SECURITY.md` records that the old git history contained API keys; this repository is a clean tree without that history. Whether those old credentials were rotated cannot be verified here, and this repository does not claim they were revoked.
- **Personal and runtime data**: logs, session transcripts, resumes, local user paths, hostnames, emails, platform IDs, and GitHub handles are excluded or redacted. `verify.py` reports only manifest/format/secret/PII checks.
- **Third-party content**: model weights and third-party papers/repositories are not redistributed.

## Scope and non-claims

FinAgent is a research prototype using paper accounts only. Nothing here is investment advice, a live trading system, or an alpha claim. The ledger records some claims as retained only within a narrow scope, some as instrument-confounded, one as retracted, and some as unverified; those statuses are part of the result. Code is MIT; documentation is CC BY 4.0.

Related releases: [RAG evaluation](https://github.com/ON9z/rag-evaluation-release) · [factor-falsification](https://github.com/ON9z/factor-falsification-release) · [PandaAI](https://github.com/ON9z/pandaai-mining-release).
