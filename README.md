# FinAgent: A Paper-Trading Research Prototype for Chinese Financial Markets

English | [中文](README.zh.md) | [日本語](README.ja.md)

[![License: MIT + CC BY 4.0](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue)](#license)
[![Verify](https://github.com/ON9z/finagent-paper-release/actions/workflows/verify.yml/badge.svg)](https://github.com/ON9z/finagent-paper-release/actions/workflows/verify.yml)
![Release](https://img.shields.io/badge/release-v0.2.6-blue)
![Status](https://img.shields.io/badge/status-paper--trading%20prototype-orange)

Lifecycle: research release v0.2.6 (2027-01-01; dates in UTC+8). Frozen, errata only. Author: Jiadong Lin (林嘉栋), independent researcher; please use GitHub issues for corrections.

v0.2.1 note: the v0.2.1 patch introduced the 2027-01-01 database fix (`init_db` / `drop_db` / `backup_db` in `src/data/storage/database.py`, and the default database path via `get_data_dir()`); later patches keep it. The `finagent db init` / `db status` / `db backup` commands documented below work from v0.2.1 onward; they were not in the v0.2.0 tag.

> What is this? FinAgent is a research prototype for analysing Chinese financial markets and running paper-trading experiments. It covers A-share stocks, funds, bonds, indices, and convertible bonds: market-data pipelines, technical/regime analysis, a factor-research loop, an LLM orchestration layer, a vector memory store, a dual-account paper-trading simulator, and a local web dashboard. The system trades only simulated accounts — there is no broker connection and no automated live order path; a separate manual record book (`src/agent/live_track.py`) logs fills a human entered at a broker.
>
> Why is it interesting? The more transferable part is the 28-claim conclusions ledger (C01–C28). It records what the programme could and could not establish: some claims retained only in a narrow scope, two instrument-confounded, one retracted, two unverified. The record is mostly negative.

Who this is for: readers interested in LLM-agent orchestration and an audit-style claims ledger for a paper-trading research prototype. It is not a live trading system, and it is not a ready-to-run product without your own data and API keys. Repository size: about 149 MB unpacked (8,907 files; about 57 MB compressed).

## TL;DR

- **What it is.** A sanitized public release of the FinAgent application code (351 Python files under `src/`), tests (465 Python files + 2 fixtures), evaluation code (`evals/`), scripts (1,792 Python files), a large documentation archive (`docs/`, 6,104 files), and aggregate results.
- **What it is not.** Not a live trading system, not a broker integration, not investment advice, and not an alpha or superiority claim. The two research paper accounts are blocked from placing orders (`FAST_TRACK_READ_ONLY = True`); `replay_*` accounts are simulation-only replay accounts.
- **The ledger.** 28 adjudicated claims: 23 retained (within a stated scope; C28 is explicitly exploratory), 2 instrument-confounded (the measuring instrument, not the model, explains the result; C01, C11), 1 retracted (C14), 2 unverified (C02 in the markdown table, C18). Headline cases: C14 retracted (158/164 program-distillation entries hard-coded training stock codes), C11 instrument-confounded (61-factor pre-screen: 44 weak/6 reverse/6 unmeasurable/5 pending; ledger's "0/61 hard-gate passes" is not cited), C28 exploratory (six-arm stock-selection comparison detected no alpha).
- **What is excluded.** Market databases, minute bars, generated factors, frozen evaluation task sets, model weights, credentials, and the old `.git` history. Without them the full pipeline, dashboard, and numeric evaluations cannot be reproduced. Old credentials' rotation is not verified and not claimed.

Start here: 5 minutes → read the [ledger](#the-28-claim-ledger-c01c28); to run things → [Quick start](#quick-start-and-verification); to audit the package → `python -X utf8 verify.py`.

![FinAgent ledger status overview](assets/overview.svg)

## Repository at a glance

| Item | What is in this repository |
|---|---|
| Language / runtime | Python (package metadata requires >=3.11; `verify.py` works on 3.10+ with the standard library) |
| Interfaces | Typer CLI (`finagent ...`, 8 command groups, 28 commands) and a local HTTP dashboard (`python -m src.web_server`, default port 8888) |
| Storage | SQLAlchemy models (28 ORM models, 12 concrete repositories); SQLite databases for market data, minute bars, agent memory, and replay — the databases are not included |
| LLM layer | OpenAI-compatible client configured through environment variables (DeepSeek is the primary provider in the code); no keys are included |
| Trading mode | Paper trading only. Two research paper accounts (`main_paper`, `portfolio_2`) are blocked from placing orders by a read-only guard; `replay_*` accounts are simulation-only; a calendar-driven execution ledger is a paper workflow |
| Evidence | `docs/mc4-conclusion-ledger-20261214.md` and `.jsonl` (C01–C28), plus evaluation code and aggregate results |
| Package check | `python -X utf8 verify.py` (manifest hashes, file types, credentials, PII only — not a scientific rerun) |

## The 28-claim ledger (C01–C28)

The ledger (`docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`, dated 2026-12-14) adjudicates each claim with a defect code (D1–D18, D24), an evidence level (E1–E3), and a status. Status counts (from `scripts/count_ledger.py`; the markdown ledger is generated from the JSONL by `scripts/build_ledger_md.py`):

| Status | Count | IDs |
|---|---:|---|
| Retained (within a stated scope) | 23 | C03–C10, C12, C13 (per-item), C15–C17, C19–C27, C28 (exploratory) |
| Instrument-confounded (the measurement instrument, not the model, confounds the result) | 2 | C01, C11 |
| Retracted | 1 | C14 |
| Unverified | 2 | C02 (markdown table; see note), C18 |

Headline cases (exact ledger text):

- **C14 — retracted (old pipeline).** 158/164 program-distillation entries hard-coded training stock codes (G1 recheck 159/164: code 158, date 72, return_const 61). Defects D11, D16. Execution on a training row proves "the gold can be computed on that row", not generalization; a hard-coded program still passes that check.
- **C11 — instrument-confounded, not cited.** The ledger records "0/61 factor hard-gate passes; LLM stock selection ≈ random", with defect D14 (self-built factor library rejected by the user), level E2. The underlying 61-factor sweep is a pre-screen, not the ten-gate verdict: it reports 44 weak/undecided, 6 reverse, 6 unmeasurable, 5 candidates pending the ten gates and a blind holdout (T=61; 34 monthly decision dates, 2024-01 to 2026-11).
- **C28 — retained (exploratory).** A six-arm stock-selection comparison (50 questions) detected no alpha: e.g. base −0.907 (49), v8r −1.401 (50), p2f1 −0.789 (49); DeepSeek −0.816 CI [−2.71, 1.05]; iWenCai +0.474 CI [−1.67, 2.47]; RankIC ≈ 0 with CIs including 0. The figures are quoted verbatim from the ledger, which records no unit; the number in brackets is n. Defect D13; the ledger notes n=10 dates, underpowered, and downgrades C28 to exploratory.
- **C02 — reconciled after the markdown table was written.** The markdown row says "unverified (not significant)" (v1 0.774 vs 0.677); the JSONL audit block adds b=5, c=2, p=0.4531 and records "已复测(F1)" (already retested, F1): F1 0.935 vs 0.677, b=8, c=0, p=0.0078, n=31, with a risk-coverage regression noted (0.839 vs 0.968). The JSONL is the later record; the reconciliation note cited by the paper (`docs/ledger_reconciliation.md`) is not part of this release.

The markdown ledger is generated from the JSONL by `scripts/build_ledger_md.py`; `scripts/count_ledger.py` prints the normalized counts (28 claims: 23 retained, 2 instrument-confounded, 1 retracted, 2 unverified; the D24 row is a defect entry, not a claim). C02 is counted as unverified per the published status table even though the JSONL audit records the F1 retest.

## Architecture

```mermaid
flowchart TD
    DS[Data sources: Sina, Baostock, Tencent, AKShare, iWenCai, Miaoxiang, Mootdx, ...] --> ST[(SQLite storage: market_data, minute_bars, agent_memory, replay)]
    ST --> AN[Analysis: regime, technical, sector rotation, sentiment, chase filters, ...]
    AN --> AG[Agents & factor stack: Orchestrator 7 stages, TradingDaemon, SignalEngine, Strategist, RiskManager, factor library/backtester]
    AG --> SIM[Paper simulation: PaperBroker, DualPortfolioManager, ExecutionLedger; FAST_TRACK_READ_ONLY guard]
    SIM --> MEM[Memory, reflection, learning, briefing]
    MEM --> IF[CLI + local HTTP API / dashboard]
```

The decision loop (`AgentOrchestrator.run_daily_cycle`) runs `observe → analyze → think → decide → act → reflect → brief`; `act` is dropped outside trading hours. `TradingDaemon` handles intraday scanning.

## What is inside

### Data layer — `src/data/` (62 Python files)
- `sources/`: clients for Sina, Baostock, Tencent, AKShare, iWenCai, Miaoxiang, Mootdx, iTick, TH Finance, and ZZShare, plus `source_chain.py` for fallback.
- `market/`: stocks, indices, funds, ETF scanner, dragon-tiger list, margin trading, northbound flows, block trades, fund holdings, limit-up pools, futures daily/minute helpers, announcements.
- `news/`: scrapers, jieba NLP pipeline, rule-based sentiment, policy extraction.
- `storage/`: SQLAlchemy engine, 28 ORM models, 12 concrete repositories (+ `BaseRepository`).
- Data lives outside the repository. `config/default.yaml` resolves paths from `system.data_root` (redacted to `<EXCLUDED_DATA_ROOT>` here); the expected databases are `market_data.db`, `minute_bars.db`, and `agent_memory.db`. The replay database (`replay.db`) is configured separately in `src/replay/replay_db.py`.

### Analysis — `src/analysis/` (20 Python files)
Market regime detection, technical indicators and ATR stops, sector rotation, fundamentals, market breadth, market structure, sentiment and short-term sentiment, screening, chart maths, northbound analysis, chase filters, limit-up rules, panic extremes, and return attribution.

### Agents and factor research — `src/agent/` (141 Python files)
- **Decision loop**: `AgentOrchestrator.run_daily_cycle` runs the seven stages above. `TradingDaemon` handles intraday scanning. `SignalEngine`, `Strategist`, `RiskManager`, `paper_risk`, `risk_budget`, and `goal_ledger` sit around them.
- **Factor stack**: `factor_library`, `factor_backtester`, `factor_researcher`, `factor_graveyard`, `factor_registry`, `factor_units`, and `finance_pit_factors`. The factor research line is documented separately in the [factor-falsification release](https://github.com/ON9z/factor-falsification-release).
- **Memory and learning**: `memory.py` (SQLite vector memory), `reflector.py`, `learning_officer.py`, `memory_auditor.py`, `attribution.py`, `outcome_attribution.py`, `review_system`, and `briefing.py`.
- **Replay**: `src/replay/` (8 Python files) runs against an isolated replay database (`replay.db`); `replay_*` accounts fill only in this replay engine and are not gated by `FAST_TRACK_READ_ONLY`.

### Paper trading and the execution track — `src/simulation/` (16 Python files), `src/agent/execution_pipeline.py`
- `PaperBroker`, `PaperPortfolio`, `DualPortfolioManager`, `constraints`, `fee_calculator`, `matching`, `metrics`, and `backtester` implement A-share paper-trading rules: T+1, price limits, stamp duty and fees, slippage, and position constraints. Fee model: commission 0.025% (min CNY 5), stamp tax 0.05% on sells, transfer fee 0.001% (stocks with codes starting 0/3/6 on both SSE and SZSE since 2022-04-29; ETFs/funds exempt).
- Research paper accounts:
  - Hunter (`main_paper`, CNY 50,000) — intraday fast-trading path;
  - Validator (`portfolio_2`, CNY 500,000) — post-market analysis path.
- `FAST_TRACK_READ_ONLY = True` blocks order placement for `main_paper` and `portfolio_2` (orders are returned with status `SKIPPED`).
- A parallel, calendar-driven execution track lives in `src/agent/execution_pipeline.py` and `src/simulation/execution_ledger.py`: pre-market IPO reminders, closing-time reverse repo for idle cash (GC001/R-001), post-market settlement, dividend low-volatility rebalancing, panic rebalancing, and IPO-exit handling. It writes an execution ledger (8 `exec_*` tables), is deterministic, and is not a broker integration or a live trading channel.
- `src/agent/live_track.py` is a manual real-fill record book ("Track B", account `live_track`, fills stored in `exec_fills`): a human trades at the broker terminal and records actual fills so slippage and real fees can be compared with the paper cost model. No broker SDK, no automated order API, and no live data from that track are included in this release.

### Interfaces
- CLI (Typer): 8 command groups, 28 commands — `data`, `news`, `sim`, `analyze`, `agent`, `db`, `schedule`, `benchmark`. Examples: `finagent data fetch`, `finagent analyze regime`, `finagent agent briefing`, `finagent sim portfolio`, `finagent db status`, `finagent schedule run-daily`, `finagent benchmark run`.
- Local dashboard: `python -m src.web_server` serves the UI and JSON endpoints under `/api/` (dashboard, market, portfolio, trading day, run daily, memories, briefing, search, quote, scheduler, memory audit, cashflow, compare, goals, PnL, trades, health, …). `docs/ARCHITECTURE.md` describes the process roles: web server + in-process TradingDaemon + scheduler + health monitor. It binds `127.0.0.1:8888` by default with no authentication; set `FINAGENT_WEB_HOST=0.0.0.0` explicitly to expose it (only on a trusted network).

### Evaluation, ledgers, and documentation
- `docs/mc4-conclusion-ledger-20261214.md` / `.jsonl`: the 28-claim ledger described above.
- `research/` holds a small vibe-coding pilot (`research/vibe_coding/`: README, `eval_vibe.py`, `run_api_baseline.py`, `specs.jsonl`, fixtures).
- `evals/` (63 files): the L0 deterministic evaluation set (`evals/README.md`, `evals/run.py`, `evals/tasks.jsonl` — 32 tasks: tool_call 10, extract 8, classify 8, format 6), MC4 exam v3/v4/v5 code, the contract ruler and contract-shape evaluation, and generator scripts (the 61-factor pre-screen script is in `scripts/` as `_mc4_factor_sweep.py`). Frozen replay fixtures (`evals/replays/`) and frozen task datasets containing A-share prices, announcements, or stock mappings are excluded, so the `--replay evals/replays/known_good.jsonl` example in `evals/README.md` does not work as shipped; `--live` requires your own API keys.
- `docs/` is a large research archive (6,104 files, mostly Markdown; 102 subdirectories, 46 at the top level) covering MC4, the LLM lifecycle audit, factor studies, and historical futures-cup notes. It is not one coherent current manual: start from `docs/ARCHITECTURE.md` (a 2026-09-26 snapshot), `docs/mc4-conclusion-ledger-20261214.md`, `docs/mc4-definitions-v2-20261216.md`, `docs/llm-lifecycle-paper-20261029/`, and `docs/PRE_RELEASE-SECURITY.md`. Some archived notes contain superseded claims.
- `tests/` holds 465 Python files (458 `test_*.py`, `conftest.py`, 6 `__init__.py`); `scripts/` holds 1,792 Python files (including `scripts/root_scripts/` for the original top-level scripts).

## Quick start and verification

Package integrity (works from this repository alone; Python 3.10+, standard library only; CI uses 3.12):

```bash
python -X utf8 verify.py
```

Expected output:

```json
{
  "ok": true,
  "package": "finagent",
  "files": 8907,
  "bytes": 148856855,
  "errors": [],
  "error_count": 0
}
```

This checks manifest hashes, forbidden file types/paths, and credential/PII patterns. It does not run the application, tests, or evaluation; a passing check means the package is intact, not that the science has been replicated. On the 2027-01-01 audit machine this took about 59 s for 8,907 files (time is machine-dependent). The helper `scripts/check_overview_svg.py` recomputes the chart counts from the ledger JSONL and is run in CI. Archived notes under `docs/` may contain placeholder machine paths such as `C:/Users/<USER>`; no real username is shipped.

To run the application (requires Python >=3.11 and data not included here). Pick the install line for what you want to do:

| Reader | Install | What you get |
|---|---|---|
| Read the ledger and docs only | nothing | no installation needed |
| Run the CLI and create the schema | `pip install -e .` | core dependencies (typer, rich, pyyaml, python-dotenv, structlog, sqlalchemy, schedule) |
| Fetch market data or use the dashboard | `pip install -e ".[data]"` | adds akshare, pandas, numpy, jieba, httpx |
| Use the LLM layer | `pip install -e ".[llm]"` | adds openai, httpx, jinja2 |
| Run tests / full development | `pip install -e ".[dev,data,llm]"` | adds pytest and the data/llm extras |

```bash
pip install -e .                  # base; add extras as in the table above
cp .env.example .env              # fill in your own API keys; never commit .env
# edit config/default.yaml: system.data_root -> your local data directory
finagent db init                  # create the empty SQLite schema (28 tables) at <data_root>/database/market_data.db
finagent data fetch               # fill market data from the configured sources (network where available)
finagent db status                # show table counts; `finagent db backup` writes <data_root>/backup.db
finagent --help
python -m src.web_server          # local dashboard on http://localhost:8888
```

The market databases, minute bars, replay fixtures, model files, and judge/LLM credentials are excluded. Without them, the full pipeline, web dashboard, and numeric evaluations cannot be reproduced. No live brokerage connection exists.

Smoke test without market data or API keys: `python scripts/demo_coldstart.py` creates a 28-table schema with a few synthetic rows under `FINAGENT_DATA_DIR` (or `--data-dir`), then prints the dashboard command. Expected output: `demo database: ... (28 tables, synthetic rows in stock_daily)` followed by `start the dashboard: python -m src.web_server`. The rows are synthetic and only show that the storage layer starts; they are not market data.

Do not run `finagent schedule run-daily` casually: automatic scheduling was retired, but this manual entry still exists and re-runs the whole pipeline, which can duplicate the in-process scheduler in `web_server` (see the command docstring and ledger A65).

Maintenance: any file change must be followed by recomputing `MANIFEST.json` and updating the expected `verify.py` output above, or CI fails at `verify.py` (see `scripts/` and the release finalisation notes).

Databases and the memory vector store. `finagent db init` creates the empty schema (28 tables) at `<system.data_root>/database/market_data.db`; data-fetch commands fill it from the configured sources. `agent_memory.db` is created on first use by `src/agent/memory.py` — SQLite vector memory whose embeddings come from `sentence-transformers` `paraphrase-multilingual-MiniLM-L12-v2` (384-d), with a deterministic 384-d hash-vector fallback (`_simple_embed`) when sentence-transformers is unavailable; vectors are stored as `.npy` BLOBs. `minute_bars.db` and `replay.db` are local runtime databases as well (none of the four is shipped).

### Cold-start checklist

What works after `pip install -e .` with no data and no API key:
- read the 28-claim ledger and this README (no installation needed);
- `finagent db init` creates the 28-table schema; `finagent db status` shows empty tables;
- `finagent --help` lists the 8 command groups and 28 commands.

What needs your own inputs (not shipped):
- `.env` with `DEEPSEEK_API_KEY` for the LLM features;
- market data: `finagent data fetch`, or point `system.data_root` in `config/default.yaml` at an existing database;
- the dashboard starts on an empty database, but pages stay empty until data is fetched; `evals/` replays need your own fixtures or `--live`.

## What is excluded, and security

- **Market data**: all A-share/futures databases, minute bars, generated factors, caches, frozen evaluation task sets, per-stock dumps, event-return CSVs, and raw factor series.
- **Credentials and history**: `.env*` (only placeholder `.env.example` is present), beta API key/invite files, `*.secret`, and any old `.git` history. `docs/PRE_RELEASE-SECURITY.md` records that the old git history contained API keys; this repository is a clean tree without that history. Whether those old credentials were rotated cannot be verified here, and this repository does not claim they were revoked.
- **Personal and runtime data**: logs, session transcripts, resumes, local user paths, hostnames, emails, platform IDs, and GitHub handles are excluded or redacted. `verify.py` reports only manifest/format/secret/PII checks.
- **Third-party content**: model weights and third-party papers/repositories are not redistributed.
- **Operational note**: the local dashboard binds `127.0.0.1:8888` by default with no authentication and includes endpoints that can trigger a daily run. Setting `FINAGENT_WEB_HOST=0.0.0.0` exposes it on all interfaces; do that only on a trusted network.

## Scope and limitations

- FinAgent is a research prototype using paper accounts only: no live trading system, no brokerage connection, no automated live order path, and this is not investment advice.
- **No alpha claim.** C28 is exploratory (no alpha detected; CIs include 0); C11 is instrument-confounded and not cited. "Not detected" is not proof of absence.
- **No superiority claim over teachers or products.** C03 is descriptive with n=40; C27 reports "not won" and closes the line without claiming failure.
- **No general financial-capability claim.** Face scores are protocol-, prompt-, and schema-specific; there is no single aggregate score.
- **The ledger is not a complete audit.** 28 adjudicated claims vs the 4,373-card audit universe (26 claims had been entered at the 2026-12-14 audit; C27/C28 came later); unledgered docs are historical notes, not results.
- **No reproduction outside the original machine**; numeric reproduction requires the excluded data and external model/API access.
- Code is MIT; documentation is CC BY 4.0.

## Glossary

| Term | Meaning |
|---|---|
| CI | Confidence interval as recorded in the ledger; "CI includes 0" means the interval spans zero |
| CLEL | The conclusions ledger (2026-12-14): 28 adjudicated claims C01–C28 with defect codes, evidence levels and statuses |
| program-distillation | Training a model on programs/procedures generated from a teacher's outputs (C14 covers a v9 program-distillation corpus) |
| face scores | Scores on the four evaluation sets in `scripts/_mc4_v8_eval.py`: A = 30-question multi-operator set (code output schema), B = dev-40, C = OOD-200, D = 50-question compound clean two-family set; they are protocol-, prompt- and schema-specific |
| `D1`–`D18`, `D24` | Defect-register codes in the ledger (each ID maps to one measurement/design defect; see `docs/mc4-conclusion-ledger-20261214.md`) |
| `E1`–`E3` | Evidence-level codes recorded in the ledger (the ledger rule retains a claim only at level ≥ E3) |
| RankIC | Rank information coefficient (rank correlation between a factor score and forward return) used in the C28 selection comparison |

## FAQ

<details>
<summary><b>Is this a live trading bot?</b></summary>

No. There is no broker SDK or order API. `FAST_TRACK_READ_ONLY = True` makes `main_paper` and `portfolio_2` return `SKIPPED` on order placement. `src/agent/live_track.py` only records fills that a human entered manually.
</details>

<details>
<summary><b>Does it make money / have alpha?</b></summary>

There is no alpha claim. C28 (six-arm stock selection) reports no alpha detected with CIs including 0; C11 (61-factor pre-screen) is instrument-confounded and not cited. "Not detected" is not proof that no capability exists.
</details>

<details>
<summary><b>What is the ledger and why 28 claims?</b></summary>

CLEL (2026-12-14): only formally adjudicated claims receive IDs. Each claim carries defect codes (D1–D18, D24), an evidence level (E1–E3), and a status (retained, instrument-confounded, retracted, unverified). Rule: no claim ID, no entry.
</details>

<details>
<summary><b>Why is C14 retracted?</b></summary>

158/164 program-distillation entries hard-coded training stock codes (G1 recheck: 159/164). Passing on a training row proves the program can compute the gold there, not that it generalizes.
</details>

<details>
<summary><b>What does C11 record?</b></summary>

"Factor 0/61 hard-gate passes; LLM stock selection ≈ random", marked instrument-confounded (D14) and not cited. The underlying 61-factor sweep is a pre-screen: 44 weak/undecided, 6 reverse, 6 unmeasurable, 5 candidates pending the ten gates and a blind holdout.
</details>

<details>
<summary><b>Why do the markdown table and JSONL disagree on some claims?</b></summary>

The markdown ledger is generated from the JSONL (`scripts/build_ledger_md.py`), and `scripts/count_ledger.py` prints the normalized counts. For C02 the published status table keeps "unverified (not significant)" while the JSONL audit records the F1 retest (0.935 vs 0.677, b=8, c=0, p=0.0078, n=31) with scope limits (risk coverage 0.839 vs 0.968).
</details>

<details>
<summary><b>Can I reproduce the numbers?</b></summary>

Not from this repository alone. Market data, frozen task sets, replay fixtures, model weights, and credentials are excluded. The code and aggregate results are here; only `verify.py` runs out of the box.
</details>

<details>
<summary><b>Can I run it on my own data?</b></summary>

Yes, with Python >=3.11: `pip install -e ".[dev]"`, copy `.env.example` to `.env`, set `system.data_root` in `config/default.yaml` to your data directory. The pipeline and dashboard need your own databases; unit tests also need the dev dependencies.
</details>

<details>
<summary><b>What happened with the API keys?</b></summary>

The old git history contained keys (documented in `docs/PRE_RELEASE-SECURITY.md`). This release is a clean tree without that history and contains no credentials. Rotation was not verified and is not claimed; the release owner should rotate any old keys.
</details>

<details>
<summary><b>What are the two paper accounts?</b></summary>

Hunter (`main_paper`, CNY 50,000) is the intraday fast-trading path; Validator (`portfolio_2`, CNY 500,000) is the post-market analysis path. Both are paper accounts blocked from order placement by `FAST_TRACK_READ_ONLY`. A separate calendar-driven execution ledger is a paper workflow, not a broker integration.
</details>

## Citation

```bibtex
@software{lin_finagent_2026,
  author  = {Lin, Jiadong},
  title   = {FinAgent: A Paper-Trading Research Prototype for Chinese Financial Markets},
  year    = {2026},
  version = {0.2.6},
  url     = {https://github.com/ON9z/finagent-paper-release},
  note    = {Paper-trading research prototype; C01-C28 claims ledger; no alpha claim}
}
```

The manuscript is titled *FinAgent: A Paper-Trading Prototype for Chinese Financial Markets and What Its Claims Ledger Could Establish* (Jiadong Lin, 林嘉栋). arXiv submission is pending (needs an endorser); no arXiv ID exists yet. Machine-readable citation metadata is in `CITATION.cff`.

## License

Code is released under the MIT License (`LICENSE`); documentation is released under CC BY 4.0 (`LICENSE-CC-BY-4.0`). Scope, exclusions and disclaimers are in `LICENSING.md`. GitHub detects the root `LICENSE` as MIT.

## Related releases

These four repositories are independent releases from one research programme. Counts are not pooled across them.

| Repository | What it is | Area |
|---|---|---|
| FinAgent (this repo) | Paper-trading research prototype for Chinese markets + 28-claim ledger | LLM agents & evaluation governance |
| [RAG Evaluation](https://github.com/ON9z/rag-evaluation-release) | Coverage is not answer correctness: a small RAG evaluation | LLM evaluation & measurement |
| [Factor Falsification](https://github.com/ON9z/factor-falsification-release) | Ten-gate validation of 42 prespecified A-share factor cells: 0 survivors | Factor research |
| [PandaAI Mining](https://github.com/ON9z/pandaai-mining-release) | PandaAI factor-mining exploration: five-factor pool, no alpha claim | Factor research |

The `-release` suffix marks sanitized, versioned public releases of this research programme. An earlier 2026-09-05 snapshot of Factor Falsification is archived at [the legacy snapshot repository](https://github.com/ON9z/factor-falsification-legacy) and is superseded by the `-release` repository. Other work by the same author: [agent-lessons](https://github.com/ON9z/hoh-lun-ong-gow) — failure modes and engineering guidelines for long-horizon AI agent collaboration (active).
