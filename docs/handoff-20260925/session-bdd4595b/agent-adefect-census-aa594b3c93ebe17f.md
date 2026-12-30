# 分片报告：defect-census

> 队：session-bdd4595b
> 描述：FinAgent defect census and classification
> 分身文件：`agent-adefect-census-aa594b3c93ebe17f.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

v2 delivered. Both requirements are in `docs/evidence-20260919-defect-census.md` (540 lines, sections now numbered §0–§9 in reading order).

## What the 0-8 audit merge produced

Its status column came out **much cleaner than the master ledger** — 15 of 18 entries re-verified as correct, 1 needing revision, 3 conflicting with the ledger's own labels. That is a **counter-example to the premise** you gave me, and I think it's the most useful thing this round produced:

- `backlog-master`: 37 status errors (26 should say ✅已修)
- `0-8 audit`: 15/18 correct, and it self-disclosed its own weak spots

The difference is whether an actual reconciliation run happened before the status was written — the 0-8 audit's §四 is literally titled "P0 复核结果（2026-09-16，**实跑对账**）" with two script outputs attached; the ledger's status column was written *before* the work and never backfilled. So the rule generalizes to "did you run it?", not "which document".

The one 0-8 entry needing revision is itself instructive: 第1层 "`total_mv` 停更 09-01 **已补调度** ✅" — it did recover to baseline on 09-17 (5,208/6,878), then **regressed on 09-18 to 3,231/4,901**. Fixed-and-broken-again, same root as #171.

## Two new classes

**F 状态列失真 — 38 处**, cross-cutting so it doesn't inflate the 47 live defects. **G 声明与实际不符 — 6 live instances**, each with a grep-level falsification (hardcoded "99.8%" vs actual 71.1%; the non-existent akshare fallback; "9 interventions" vs measured 12 landing on the Bonferroni denominator; a declared panic-mode propagation with zero callers).

## One correction you should know about

**The `_REJECT_SOURCES` example is no longer live.** The writer self-corrected it at 01:04–01:07 — *before* this census started. `factor_researcher.py:807-820` now reads "本表当前无任何运行时消费者" and "原注释…**不实**，在此订正". The class is real (G1–G6), but that specific instance is closed.

What it exposes is worth its own line item though: not a false comment, but **one mapping living in three hardcoded places** — the dead tuple, `_resolve_rejected_status`'s Python branches, and the migration script's SQL predicates — while the named constants that actually run (`ST_REJECT_SCHEMA`/`ST_REJECT_A4`, with tests) are a fourth. Its own docstring admits "两处必须同步改".

I also corrected two of my own errors in the file: an early claim that `backlog-master` ran to #2537 (`#2537` is a memory-archive ID, not a defect number), and a §8 heading I clobbered mid-edit. Both are flagged in place rather than quietly removed.
