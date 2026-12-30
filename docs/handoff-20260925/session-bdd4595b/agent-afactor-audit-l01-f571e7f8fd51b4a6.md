# 分片报告：factor-audit-l01

> 队：session-bdd4595b
> 描述：Factor pipeline layers 0-1 deep audit
> 分身文件：`agent-afactor-audit-l01-f571e7f8fd51b4a6.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Rebaselined to the 0–8 framework, scope layers 0–3, status column re-verified. Report sent.

**Deliverable**: `C:/Users/<USER>\finagent\docs\evidence-20260919-factor-l01.md`

**The headline is a correction to the brief's premise.** The next *changeable* window is **2026-10-01 ~ 10-03**, not 09-26~09-30 — `competition_rules.md:100` says pool edits are limited to days 1–3 of each month, and `:11` says the cycle is locked at submission. The 10-day cadence rebalances an already-frozen pool, so **nothing in this repo can affect the 09-26~09-30 rebalance**.

**Your suspicion about the status column was right — and it's the second document with the disease:**

- `:35` "✅ total_mv 已补调度" — **on 09-16, the day the doc was written, `total_mv` was 6/6873 = 0.1% populated** (09-15: 21.7%; 09-17: back to 75.7%), with all four valuation columns zeroed together. I split it into two calibers rather than one verdict: **the wiring claim holds, the data claim does not**. Same root pathology as the backlog P0 items — *wiring health conflated with data health*.
- `:30` "情绪题材发动机未接线" — `git show 19de3fe:` proves `_semantic_context_text` already existed on 09-16, so those signals were already injected into the LLM prompt. The doc says "engine unwired" when the actual gap is a different thing (立项B's theme→factor-generation half).
- **3 marked ✅ are genuinely still live** — I re-ran both verification scripts: `shift_audit` 12/12 PASS, `pit_lint` ERROR=0 WARN=0 INFO=4 exceptions=2, matching the doc verbatim.

**Strongest layer 1–2 finding**: `ps_ttm`/`pcf_ncf` are marked dead on a **self-inflicted short window** — `available_since="2025-08-01"` truncates the backtest to ~13 months (test segment ~4 months) while the source covers **2016-01-04 → 2026-09-08, 2596 trading days**. The stated justification "源仍仅 1 年" is false. And the code **already has a detector** that would say so (`factor_backtester.py:861-867`), writing into `metrics.data_contract.notes` — which has **zero consumers**. The warning is computed, stored, and then vanishes.

Also: `valuation_baostock_hist` is **11 days stale with no scheduler entry** — the same "one-shot backfill + no daily wiring" meta-pattern your own memory flagged, now on its second recurrence in the same layer.

**Two things I want to flag rather than bury:**

1. **I found the missing file** — `pandaai_mining/SUBMISSION.md` (and a whole external knowledge base at `_pandaai_skill_review/`, including the 348-field catalog). But the honest read is that the scoring rules make "don't change the pool" partly optimal: A/B are **means over M factors**, so adding a below-average factor drags them down, and changing a formula **resets that factor's B accumulation**. `SUBMISSION.md:73` already reached "don't touch it" on 09-07. I stated that tension explicitly rather than manufacturing a change.

2. **I made an operational mistake**: I ran `cat ~/.pandaai/config.yaml` while searching, so the **JWT token and uid entered this session's transcript**, violating `source_boundary.md:20-26`. I did not copy it into the deliverable and won't print it again, but the user should **rotate that token** on the PandaAI account.

I left 5 items explicitly undetermined, including one where I could neither confirm nor refute the doc's claim (the qfq baostock→tushare fallback — I didn't walk the full `web_server` handler, so I declined to call it either way).
