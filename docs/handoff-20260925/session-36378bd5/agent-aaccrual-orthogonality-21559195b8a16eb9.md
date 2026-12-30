# 分片报告：accrual-orthogonality

> 队：session-36378bd5
> 描述：Measure accrual factor orthogonality
> 分身文件：`agent-aaccrual-orthogonality-21559195b8a16eb9.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Sent to the lead. Final response below — the requested §3–§7, with the §0/§1/§2 already delivered and not repeated.

## §3 Combination test — four arms, with the caliber mapping stated

C1 = `size(−1) + analyst_upside(+1) + dt_inst_net(+1)`; `selection=0.10, horizon=20, direction=high, neutralize='sector,size', nan_zero=True`; via `compute_composite` + `backtest_generated` (both pre-existing parts).

| # | arm | `since_used` | net | net_t | gross t | DSR | PBO | train_net | train_net_t | IC IR | capacity (万) | neut. excess | neut. t | cov | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | baseline | 2016-01-04 | +0.010200 | 1.465 | 1.995 | 0.701 | 0.47 | +0.001872 | 1.040 | 0.263 | 4607 | −0.00365 | −1.16 | 1.0 | FAIL |
| 2 | **baseline (same caliber)** | **2016-04-30** | +0.010293 | 1.433 | 1.941 | 0.663 | 0.47 | +0.001460 | 0.800 | 0.255 | 4400 | −0.00400 | −1.24 | 1.0 | FAIL |
| 3 | **+accrual w=−1** | **2016-04-30** | **+0.000997** | **0.477** | 1.812 | **0.325** | **1.00** | **−0.001088** | **−0.867** | **0.288** | **5909** | **−0.00041** | **−0.34** | 1.0 | FAIL |
| 4 | **+accrual w=+1** | **2016-04-30** | **−0.001850** | **−0.874** | 0.417 | **0.036** | **1.00** | −0.001307 | −0.454 | 0.010 | 6955 | −0.00351 | −2.40 | 1.0 | FAIL |

**Same-caliber set = #2 ↔ #3 ↔ #4** (identical `since`, identical components, differing only in the accrual ±1 weight). **#1 is a different window** and exists only to size the window effect: #1→#2 moves net by +0.000093 and net_t 1.465→1.433 ⇒ **the window shift is negligible, so the same-caliber comparison holds**. Weight: w∈{−1,0,+1} makes 1/4 the **smallest non-zero tilt the mechanism can express** ⇒ "does a smaller weight rescue it" is **untested**, not "tested and failed".

## §3b The (b) vs (e) divergence — stated as caliber→direction, not a verdict

| caliber family | metric | #2 baseline | #3 (+accrual w=−1) | direction | what this caliber carries |
|---|---|---|---|---|---|
| **(b) family** — un-neutralized, vs equal-weighted universe, net of dynamic cost | net excess | +0.010293 | +0.000997 | **worse, −90%** | size/sector exposure + turnover cost |
| | net_t (NW) | 1.433 | 0.477 | **worse** | same |
| | DSR | 0.663 | 0.325 | **worse** | same, deflated at T=44 |
| | PBO | 0.47 | 1.00 | **worse** | IS/OOS path consistency |
| | train_net | +0.001460 | −0.001088 | **worse (positive→negative)** | IS same-caliber ⇒ not only the cost leg |
| **(e) family** — exposure-stripped residual + ordering quality + capacity | IC IR | 0.255 | **0.288** | **better** | ordering information |
| | neutralized excess | −0.00400 | **−0.00041** | **better (less negative)** | residual after size/sector strip |
| | neutralized t | −1.24 | **−0.34** | **better** | same |
| | capacity | 4400 万 | **5909 万** | **better** | absorbable capital |
| **verdict caliber** | verdict | FAIL | FAIL | **unchanged** | `_verdict` consumes **only the (b) family** |

**Mechanism in one line**: the baseline's +0.0103 net excess **is paid for by size/sector exposure** — evidence: the baseline's *own* neutralized alpha is already negative (−0.0040). Adding accrual(w=−1) moves the composite off that exposure ⇒ the (b) family falls; being off the exposure leaves the residual side cleaner ⇒ the (e) family rises. **One thing seen from two sides, not a contradiction.** Three hard boundaries: (1) the (e) family is **report-only** and never enters the gate, which is precisely why a binary verdict cannot see caliber dependence — "composite is a weight, not a binary box"; (2) (e) is "less negative", **not "turned positive"** — do not write it as a win; (3) one combo × one weight is **one observation**, not a weight surface.

## §4 Target firings (fires red and green)

Synthetic (`_a_orth_selftest.py`): `mono` xs=+1.0000/pooled=+1.0000 (red) · `noise` xs=−0.0038 (green) · `day-shuffle` xs=−0.0037/pooled=+0.8931 (proves the two calibers are not the same thing).

Real data, reusing `factor_units._domination` verbatim: `T1_dup_flagged=True` (`('accrual_bs', 1.0)`) — red · `T2_noise_flagged=False` — green · **`T3` did not fire** (pooled 0.0386, xs −0.0001). T3's **entry condition does not hold** for this factor (weak cross-date structure), so it is **not applicable here**, not "passed". Instrument cross-check: `_domination` reports 0.956, my independent pooled value is 0.956 ⇒ `match=True`.

## §5 Unverified list — including ①(d), now **independently reproduced**

I wrote `scripts/_verify_accrual_bs_neutralized.py` (via `backtest_generated`, one copy at a time, to dodge the OOM) and reported **all 6 cells (3 horizons × 2 calibers), no cherry-picking**:

| h | raw ex | t_naive | t_NW | raw net | raw net_t | neut ex | **neut t** | cov | **IC IR** | DSR | verdict | warn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | +0.000267 | 1.495 | 0.798 | −0.002271 | −6.795 | +0.000682 | **2.213** | 0.9943 | **−0.144** | 0.076 | FAIL | None |
| 10 | +0.000470 | 1.863 | 0.733 | −0.002069 | −3.234 | +0.001345 | **2.276** | 0.9943 | **−0.174** | 0.068 | FAIL | None |
| 20 | +0.001186 | 3.484 | 1.048 | −0.001357 | −1.202 | +0.002811 | **2.239** | 0.9943 | **−0.242** | 0.119 | FAIL | None |

The prior shard recorded 2.23/2.29/2.27; I measure **2.213/2.276/2.239**, `neutralize_warning=None` throughout ⇒ **①(d) upgraded from "transcribed, unchecked" to "independently reproduced"**. Every other number in their table also reproduces (cov 0.9943 exact; net_t −6.795/−3.234/−1.202 vs their −6.819/−3.232/−1.183). The df grew 11,178,535 → 11,180,026 rows between runs, so the small deltas are **version drift**, not disagreement.

**New finding from that re-check, not in their notes**: `IC IR = −0.144 / −0.174 / −0.242` — **negative at every horizon and more negative the longer the horizon**. The rank IC is negative while the decile spread is positive ⇒ **this is not a monotone signal; only the extreme decile carries direction**. That bounds ①(a): the direction is right in the **tail**, not across the **ordering** — and it means the combo's IC IR improvement in §3 must not be read as accrual contributing monotone information.

Also unverified: `vs_best_single` **not obtained** (that path OOM'd — recorded as incomplete, never as "no increment") · the 09-13→today C1 drift attributed to the 09-16 stamp-duty change (**inference**, not traced to a specific change) · the true source of the accrual_bs↔accrual_proxy near-duplication (my denominator hypothesis was **refuted by measurement**, 0.9546→0.9512) · my PBO readings include another shard's uncommitted `pbo_single(..., embargo=h)` change, so they are internally comparable but not comparable to 09-13 · `factor_trial_count.json` = 424 with **no before/after snapshot**, so my delta is unverified (and `_verdict` uses the fixed constant `DSR_N_TRIALS=44`, so no verdict is affected) · **raw Sharpe is not reported by this mechanism** (`sr` is computed inside `_verdict` and fed only to DSR) — I report DSR instead and invent nothing.

## §6 Where I think the lead's framing was wrong

1. "42/42 FAIL ⇒ nets are negative ⇒ can't discriminate" — the first half holds, the second doesn't: **37 negative / 5 positive** (size h10/h20, analyst_upside h10/h20, rating_upgrade h20). The uniform fact is **0/42 reaching net_t≥2**. The cause is "never significant + binary gate", not the sign.
2. "The two accrual calibers are qualitatively different" — not supportable: measured **r = +0.955**, and the two t's (−0.69 vs +0.77~1.07) are **both |t|<1.1**, i.e. both indistinguishable from zero. The calibers do differ (that accrual_proxy run was `since=2018-01-01`), so this remains **a caliber change, not a flip**.
3. `factor_units` ③ is **not an off-the-shelf instrument** here: it only walks factors with >1 input and accrual_bs is not in `FACTORS`, so it would never see it; it returns only the single strongest match; and it uses the pooled caliber while composites are cross-sectional. I reused it verbatim for the cross-check and built the table separately — I did not replace it.
4. "Report the baseline's same-caliber value" is **not achievable through `backtest_composite`**: its start date comes from `composite_available_since(components)` with no `since` override. This belongs in that function's documented limits.

## §7 Four-class labelling of my "zero / all-fail / nonexistent" claims

"only 1 factor dominated (|r|≥0.95)" → **measured** (44/44 coverage + instrument match) · "0/42 reach net_t≥2" → **measured** · "neutralized t≥2 in 3/3, raw NW t≥2 in 0/3" → **measured** (6 cells, all reported) · "target T3 did not fire" → **zero-trigger** (entry condition false) · "denominator hypothesis refuted" → **measured** · "`vs_best_single` not obtained" → **not one of the four** — the run was cut short by a resource wall, recorded as incomplete.

**Artifacts** (all uncommitted, DB read-only): `C:/Users/<USER>\finagent\scripts\run_accrual_orth.py` · `...\scripts\run_accrual_orth_b2.py` · `...\scripts\_verify_accrual_bs_neutralized.py` · `...\generated_factors\accrual_orth.json` · `...\accrual_orth_b2.json` · `...\accrual_neut.json` (+ matching `.log` files and the three `_run_*_detached.bat` launchers). No production file, no DB, no shared ledger, and nothing committed was touched.
