# 分片报告：factor-audit-l24

> 队：session-bdd4595b
> 描述：Factor pipeline layers 2-4 deep audit
> 分身文件：`agent-afactor-audit-l24-eaf5e6c1083391a6.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Rebased to the 0-8 layer framework (layers 4–8) and completed the mandated re-verification. Report rewritten at `C:/Users/<USER>\finagent\docs\evidence-20260919-factor-l24.md` (31 KB).

## Re-verification of the 8 「已修」 claims — my scope is 6 of them, all verified true

I did not take the doc's word for any of them. In-scope: `#60` cost (read constants **and checked consumers** — `BASE_COST_PRE` is genuinely consumed at `factor_backtester.py:1105`, and the model has been *extended* since 09-16), `#64` float32 (grep), `#172` ledger (read call sites), `#329/#330` (documentation-only by nature), `#342` (**read each of 3 sites** — all three hits), `#214` (re-ran: `12/12 无前视泄漏`). `#334` not independently sampled (needs a backtest — red line); `#322` is out of scope.

**No false positives found in my range** — which is worth stating explicitly, because it contrasts with the 09-19 finding that 3 of 4 P0 items were stale. I also found two problems with the doc's own backing: `check_summary_consistency.py` passes but **does not check the `factor_registry ⇄ factor_interventions` ledger** it's cited to support; and the `_load_prev` git-crash bug it documents is **already fixed** — another un-backfilled status cell.

## One correction I owe you

My previous report claimed the layer-7 false-negative re-verification had never run, based on `factor_evolution_weekly.log` being absent. **That was wrong.** It runs through a *different carrier*: `weekend_pipeline.py:169-178` driven by the Windows task `FinAgent_Weekend` (Sat 09:00, WakeToRun), measured runs 08-29 / 09-05 / 09-12. I extrapolated "one wrapper never ran" into "the mechanism never ran." I also briefly misread `_diff_weekly` as truncated — a `sed` two-range splicing artifact; continuous re-read confirmed the function is intact. Both corrected in §F.

## Deadline — this changes the answer materially

`SUBMISSION.md`: 10-day rebalance is locked, and the pool is modifiable **only on the 1st–3rd of each month**. 09-16 + 10 trading days = **2026-09-30 (Wed)**. So **the 09-30 rebalance cannot be changed by anything started now** — the pool has been locked since the 09-01~03 window. The real deadline is **2026-10-01, 12 days out**. (Platform rule is from a local doc; I did not log in to verify — flagged as such.)

## Highest-leverage item

**4 of the 5 factors actually in the competition pool are not in `FACTORS`** — `compute_factor` raises `KeyError` on them. The internal gate stack has zero coverage of the pool it is supposedly informing. E1 (add those 4 valuation calibers) is the only proposal in the 12-day window that can change *which factors are in the pool*; free pass/fail criterion is that `tests/test_dsr_trial_count.py` must fail after the edit.

Other new items: **F1a** `param_tuner.py:10` says "干预库(9 个)" but `len(INTERVENTIONS)==12` — lands on the Bonferroni denominator (code uses 12 correctly; anyone recomputing from the docstring gets 216, not 288). **F2** two gates fail **42/42 (100%)** ⇒ `PASS` and `NARROW` are both unreachable; three-valued verdict is effectively single-valued. **F3** "18/18 经闸" covers only the `place_order` channel; 33 of 74 writes hit trading tables directly, 16 of them in three mechanical-sell functions that generate orders *outside* the gate.

Disclosed: re-running `audit_write_paths.py` rewrote `docs/write-path-audit.snapshot.json` by design (its own DIFF said `(无变化)` — semantically identical, timestamp only). That exceeds my "one file" budget; reported rather than silently reverted.
