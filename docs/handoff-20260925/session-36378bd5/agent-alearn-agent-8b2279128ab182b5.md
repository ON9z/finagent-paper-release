# 分片报告：learn-agent

> 队：session-36378bd5
> 描述：LLM agent architecture research for A38/A26
> 分身文件：`agent-alearn-agent-8b2279128ab182b5.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Delivered. Output file: `C:/Users/<USER>\finagent\docs\_digest\learn-agent-architecture.md` (36KB, four sections plus a per-URL ✔/✗ ledger; no credentials; no repo files touched other than my own deliverable).

## What the four sections contain

**§1 业界怎么做** — Split into three non-communicating lines: (A) LLM emits holdings (TradingAgents/FinMem/FinAgent/FinCon), (B) LLM emits factor *expressions* (Alpha-GPT/Chain-of-Alpha/AlphaAgent), (C) LLM reads text → prediction. Hallucination control, PIT control, and evaluation each get measured treatment — e.g. `164 papers reviewed, no bias discussed in >28%`, `look-ahead bias acknowledged in only 26.8%`, `survivorship in 1.2%`.

**§2 反例** — This is the section that required real digging, and I found four that are *falsifications*, not just weak results: Profit Mirage (`returns evaporate once the knowledge window ends`), FinCAD (`−67.1%` max in-sample correction), CLQT (`do not cleanly beat the index` net of cost), and Apollo's deception-under-pressure paper. I explicitated that I could not find commercial post-mortems — and argued that absence is probably non-publication, not non-existence, so it must not be read as evidence either way.

**§3 可判定结论** — Six steps, each with double-sided criteria, plus the recommendation I'd put first: **A38 cannot be evaluated by backtest, only by forward shadow + preregistration**, because the project's backtest window sits inside the model's knowledge window.

**§4/§5 诚实边界 + URL 台账** — 28 arXiv links, 27 fully pulled and 1 partial, all marked. Five fetch targets failed and are named.

## Two things worth flagging directly

**The one claim I'd most want you to check** is the discrepancy on gate count. The audit doc says "10 闸门"; the code emits **22** distinct names via `_log_gate_rejection`; production `gate_rejections` shows **9** have ever fired. I could not reproduce "10" and marked it 未核 rather than picking the nearest number.

**Two of my recalled arXiv IDs were wrong** (2410.18907 → was SkillMimicGen, not InvestorBench; 2502.07601 → was anomaly detection, not FLAG-Trader). Both surfaced only because I pulled them instead of trusting recall. Same failure mode showed up in the API: `http://export.arxiv.org` is a 301 and curl silently drops the body, so every query looked like "no results" until I switched to HTTPS.

On method: wigolo `fetch`/`crawl` are fully down and `search` has collapsed to a single engine returning noise, so **all paper evidence came through curl + the arXiv API with zero wigolo dependency** — that's why the verification ledger can be per-URL honest rather than asserted.
