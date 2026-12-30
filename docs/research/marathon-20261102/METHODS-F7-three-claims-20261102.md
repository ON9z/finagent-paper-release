# Methods §M · three statistical facts the corpus leg rests on

> **出处**：本件由支线 agent（研究马拉松）写于 2026-11-02；每个数都由
> `docs/research/marathon-20261102/scripts/s12_methods_numbers.py` **当场跑出**，
> 落盘输出 `docs/research/marathon-20261102/scripts/s12_methods_numbers.out.txt`（rc=0）。
> ⛔ 本件不产生新判据、不碰 GPU/API、不改任何已发布主张。
> ⛔ 三条都**只**在它们的适用条件内成立；每条末尾的 "What this does not say" 是正文的一部分，不可删。

Recovery command for every number below:

```
python -X utf8 docs/research/marathon-20261102/scripts/s12_methods_numbers.py --all
```

---

## M.1 The two-sided sign-flip permutation test cannot return p < 2/2^k

**Setting.** We have k paired blocks. Block *s* contributes a difference Δ_s (here: accuracy
of the v6 model minus accuracy of the v5 model at the same seed, on the same 1095 items). The
estimand is δ = E[Δ]; the unit of inference is the **seed**, not the item. The exact two-sided
test uses T = |mean(Δ)| and enumerates all 2^k sign assignments s ∈ {−1,+1}^k, computing
T(s) = |Σ s_i Δ_i|.

**Theorem.** For any vector Δ ∈ ℝ^k,

    p(Δ) = #{s : |Σ s_i Δ_i| ≥ |Σ Δ_i|} / 2^k ≥ 2 / 2^k.

*Proof.* Take s = (+1,…,+1): the value is |Σ Δ_i|, so this assignment is always counted. Take
s = (−1,…,−1): the value is |−Σ Δ_i| = |Σ Δ_i|, so this assignment is always counted. These are
two distinct assignments. Hence the numerator is at least 2, whatever Δ is. ∎

**Corollary.** At k ≤ 5 the smallest attainable p is 2/32 = 0.0625 > 0.05. No effect size,
however large, and no configuration of signs, can make this test significant at α = 0.05. The
test is *structurally* unable to reject; this is a property of the test, not of the data.

Measured floors (exhaustive enumeration, all-equal Δ — the configuration that attains the floor):

| k | 2^k | hits at floor | p floor | p ≤ 0.05? |
|---:|---:|---:|---:|:--|
| 1 | 2 | 2 | 1.000000 | no |
| 2 | 4 | 2 | 0.500000 | no |
| 3 | 8 | 2 | 0.250000 | no |
| 4 | 16 | 2 | 0.125000 | no |
| 5 | 32 | 2 | 0.062500 | **no** |
| 6 | 64 | 2 | 0.031250 | yes |
| 8 | 256 | 2 | 0.007812 | yes |
| 10 | 1 024 | 2 | 0.001953 | yes |
| 12 | 4 096 | 2 | 0.000488 | yes |

**Counterexample (k = 5).** Δ = [10^9, 10^9, 10^9, 10^9, 10^9]: hits = 2 of 32, p = 0.062500.
Scaling by any factor leaves p unchanged, because the statistic is a rank-like comparison over
sign patterns, not a magnitude threshold. This is the operational form of the corollary: **the
effect can be arbitrarily large and the p-value still cannot cross 0.05.**

**Positive control (k = 8).** Δ = [1,…,1]: hits = 2 of 256, p = 0.0078125 ≤ 0.05. So the floor is
not a ceiling on significance — it is a lower bound on p that k = 8 clears and k = 5 does not.

**Random-Δ check.** 200 random Δ per k (fixed RNG, seed 20261102), each enumerated exactly: the
minimum p equals the floor exactly (k=3: 0.250000; k=5: 0.062500; k=8: 0.007812) and never falls
below it. The floor is attained, not merely approached.

**Why this is in the methods section.** It is the reason the pre-registration fixes k = 8 blocks,
not k = 5. At the pre-registered MDE, k = 6 would also clear α on paper, but the design adopted
8 for margin on σ̂ (which has only df = 2); k = 5 was excluded outright by this theorem.

**What this does not say.** (i) It does not say the test is valid — that needs the symmetric
null (exchangeability of signs), which is a substantive assumption about how seeds vary.
(ii) It does not say p ≥ 2/2^k is tight for a *given* Δ; the bound is attained only by Δ with
all entries the same sign, and generic Δ give larger p. (iii) It says nothing about power; a
floor below α is necessary, not sufficient.

---

## M.2 A rule that compares one treatment to the maximum of k controls has false-positive rate 1/(k+1)

**Rule.** Declare an effect when the treatment statistic exceeds max(control_1, …, control_k).

**Derivation.** Under H0 (no effect), the k+1 statistics are exchangeable. Exchangeability makes
each of them equally likely to be the largest; the k+1 events are also exhaustive and disjoint up
to ties. Hence P(the designated member is the largest) = 1/(k+1). ∎

The result is exact for continuous statistics, independent of the sample size n, and independent
of the effect size — under H0 there is no effect size to speak of. It depends only on k.

Measured (200 000 replications, fixed RNG, seed 20261102, continuous statistics):

| k | 1/(k+1) | Monte Carlo | difference |
|---:|---:|---:|---:|
| 1 | 0.5000 | 0.5019 | +0.0019 |
| 2 | 0.3333 | 0.3325 | −0.0008 |
| 3 | 0.2500 | 0.2495 | −0.0005 |
| 5 | 0.1667 | 0.1653 | −0.0014 |
| 10 | 0.0909 | 0.0908 | −0.0001 |

**n-independence (k = 2).** With discrete binomial statistics the rule fires only on strict
inequality, so ties make it conservative: at n = 10 the rate is 0.2459 with a tie probability of
0.1873; at n = 10 000 the rate is 0.3303 with a tie probability of 0.0063. The upper bound 1/3
holds in both, and the 1000-fold change in n moves the rate only toward the bound, not past it.

**Non-vacuity.** Shifting the treatment by 0, 1 and 3 standard deviations gives firing rates
0.3323 → 0.6320 → 0.9689. The rule is neither always-false nor always-true, so 1/(k+1) is a
genuine error rate and not a statement about a constant.

**Where it bites.** Two published rules in this programme have this shape. §5.12's R1 rule
compares the corpus pair's flip count to the larger of two seed-pair counts, and §4.6's retention
verdict compares the v5→v6 loss count to the worst of two same-corpus seed pairs.

**⛔ What 1/(k+1) is *not*.** It is the error rate of the **rank** rule ("treatment strictly
exceeds every control"), not of the rule these two claims actually run. The published rule is a
*binary* one: a binomial tail p computed against the maximum control **rate**, declared significant
at p < 0.05. The two coincide only approximately, and the rank quantity is an **upper bound** on the
rule's false-positive rate — a treatment can be strictly the largest and still fall short of p < 0.05.

Measured directly by simulating that rule (5 pairs, n = 884/941/1015/1009/1015, R = 500 000,
seed 20261102), under three null rates in turn — pooled 16/2024, worst single pair 14/1015, and the
Clopper–Pearson 95% upper bound:

| quantity | pooled 0.00791 | worst pair 0.01379 | CP95 0.01198 |
|---|---:|---:|---:|
| **rank** rate, designated pair (upper bound) | 0.2886 | 0.3003 | 0.2976 |
| **rule** rate, designated pair (p < 0.05) | 0.0646 | 0.0615 | 0.0625 |
| **rule** rate, any of 3 generation steps | 0.1552 | 0.1483 | 0.1454 |

Two things follow. (a) The rule's error rate is ≈ 0.062 per comparison and ≈ 0.15 for the verdict as
a whole — roughly 6× and 15× nominal α, still a real defect, but about 4.5× *smaller* than the rank
bound. (b) It is nearly invariant to which null rate is assumed, so the choice of floor does not drive
the finding. What survives from the paragraph above is the narrower point: a binomial p computed
against a floor chosen as the *maximum of the controls* is a **conditional** p, and quoting it as the
rule's error rate understates the rule's own rate whatever that rate is.

**What this does not say.** (i) It does not say the rule is never useful — pre-registering a
single control pair fixes k and makes 1/(k+1) a known cost. (ii) It does not convert a reported
conditional p into a wrong number; it says the wrong quantity is being quoted as the error rate.
(iii) With ties the rate is ≤ 1/(k+1), so 1/(k+1) is the worst case, not the typical case.

---

## M.3 Same-seed reruns are bit-identical — and that is **n = 1**

Two independent same-seed replications exist on disk at seed 20261019. Both are byte-identical,
adapter and greedy outputs:

| pair | digest | bytes |
|---|---|---:|
| `distill_v2_magnet_v2_arm_7b` vs `arms_aa_20261026` (A/A) | md5 `4c58037e2de23c038ee1172947814b3c` (both) | 161 533 192 each |
| `arms_v6_20261030` vs `arms_v6_r1_20261031` | sha256 `534910a902901ce001e6a4b7f9800dcce48eefb8983016ab0a94aa7bd8e24efa` (both) | 161 533 192 each |
| decode side: the two `details_raw.jsonl` | sha256 `9861ee29e2f4087e…` (both) | 209 446 each |

Negative control: a known-different pair (v6 vs v5 adapters) hashes to
`534910a9…` vs `57e5c566…`, so the equality check is not satisfied by construction.

**The counted quantity, stated the way it must be stated:**

    n_replicates = 2   (two independent same-seed retrains, each bit-identical)
    n_seeds      = 1   (both at seed 20261019)

What this licenses: *at this seed, training and greedy decoding show no observable run-to-run
noise.* Consequently the score spread between runs that differ **only in seed** is seed variance,
not execution noise.

**What this does not say — and must not be written otherwise.** With one seed, reproducibility
across seeds is untested, and seed cannot be separated from anything else that is constant
within the seed. The sentence "reproducibility is established" (or any equivalent) is **not
supported by n = 1** and is excluded from the paper's wording. The positive statement is scoped
to the seed; the general statement is not made.

---

## M.4 Claim → number → recomputing script

| claim | number | how it is recomputed | dies on a known-bad input? |
|---|---|---|---|
| M.1 floor 2/2^k | 0.0625 at k=5, 0.007812 at k=8 | `s12_methods_numbers.py --claim 1` (exhaustive enumeration) | yes — the k=5 counterexample is itself a failing case for the naive "large effect ⇒ small p" expectation, and the script dies (rc=11/12/13/14) if the floor is violated |
| M.2 FPR 1/(k+1) | 0.3325 at k=2 (MC); 0.2459/0.3303 across n | `s12_methods_numbers.py --claim 2` | yes — the 3-sd shift must raise the rate to ≈0.97; the script dies (rc=21) if it does not |
| M.3 bit reproducibility | 2 identical pairs, 1 seed | `s12_methods_numbers.py --claim 3` (streaming digests) | yes — the v5/v6 negative control must differ; the script dies (rc=33) if it does not |

Each section also asserts its own premises and prints `rc=0` only when every assertion holds.
The full run is byte-stable: fixed RNG seed 20261102, no wall-clock or path-dependent quantity
enters any printed number.

---

## M.5 Failure log — errors caught in these measurements, kept on the record

Three defects were caught while producing the numbers above. They are kept here because a method
section that reports only its successes cannot be audited. Each entry names the mechanism, not just
the correction.

**F-1 · A distributional parameter shared between arms (caught by the author, no test caught it).**
In the first version of the M.2 shift experiment, the same shifted sampler was passed as *both* the
control draw and the treatment draw, so the "treatment" and the "controls" were drawn from one
distribution. The script printed a firing rate of 0.33 at σ = 0, σ = 1 and σ = 3 — flat — while the
accompanying sentence asserted the rate "rises with the shift". **The numbers were computed; the
sentence was hand-written.** The fix separates the two samplers *and* makes the verdict a computed
quantity: `rise = rates[-1] > rates[0]` must hold or the script exits rc=21. The reported
0.3323 → 0.6320 → 0.9689 comes only from the fixed version.

**F-2 · An upper bound reported as if it were the rule (caught by review, 2026-11-02).**
The rule under audit is a binomial tail test against the maximum control rate. What had been
measured was the *rank* event "treatment strictly exceeds all controls", and the result — 0.289 —
was labelled "the rule-level FPR" and quoted as such. The bound and the rule differ by a factor of
about 4.5: the same simulation puts the rule at 0.062 (see M.2's table). The direction of the
finding survived; its magnitude did not. **Lesson: a bound is a statement about a different object
than the quantity it bounds, and the two must not share a name.** The repair is structural — the
script now computes both and asserts `rule ≤ rank` in every calibration, exiting rc=9 if the
relation fails, so the label can no longer drift from the computation.

**F-3 · A known-bad control that was wrong itself (caught by the control harness, 2026-11-02).**
The expected-power gate used "all eight block differences equal" as its known-must-not-reject
sample, on the intuition that equal values are permutation-invariant. They are not: the sign-flipped
mean still varies with the number of positive signs, so the sample returned p = 2/256 rather than
p = 1, and the run exited rc=20 with **no gate verdict** — the later numbers were still computed but
were explicitly marked unusable for a judgment. Only Δ ≡ 0 is invariant. Replaced
with a mixed-sign sample whose mean is exactly zero. **The control failed first, which is the only
reason the gate never printed a verdict from a broken tester.**

---

## M.6 Correction, 2026-11-02 03:0x — 原判基于一档错尾，已订正

**Scope.** The `rank` row of the M.2 table stands unchanged. The two `rule` rows **do not**: they
were computed against a rejection threshold built from the wrong tail. They are left in place,
unedited (append-only), and are superseded by the table below. Nothing else in M.2 changes.

**The defect.** The instrument — `logs/tmp/_mc4/_agentB_antiforget_20261101.py`, function
`binom_sf` — defines `binom_sf(k) = P(X ≥ k)` (literally `sum(range(k, n+1))`). The threshold I
used was built with `scipy.stats.binom.sf(k)`, which is `P(X > k)`. So my threshold was
`min{k : P(X>k) < 0.05}` where the rule's own threshold is `min{k : P(X≥k) < 0.05}`. The two differ
by exactly one probability atom, and the old one is always the smaller: **the rule I simulated was
one count more liberal than the rule the paper actually runs.**

**Why it was not visible.** Only one value of k per calibration separates the two thresholds, so a
spot check almost never lands on it — in the point-by-point probe below, 3 of 21 sampled rows
diverge and the other 18 agree. The atom sitting on the boundary carries 2.7–3.0 percentage points
of probability at these floors (pooled: P(13)=0.0642 vs P(14)=0.0343; worst pair: 0.0751 vs 0.0467;
CP95: 0.0682 vs 0.0407) — small enough to read as Monte Carlo wobble, large enough to move the
answer by exactly the amount it moved it.

### M.6.1 Old / new, all three null-rate calibers

Same simulation (5 pairs, n = 884/941/1015/1009/1015, R = 500 000, seed 20261102, common random
numbers). Only the tail definition of the threshold changed.

| quantity | pooled 0.00791 | worst pair 0.01379 | CP95 0.01198 |
|---|---:|---:|---:|
| **rank** rate, designated pair (upper bound — unaffected) | 0.2886 | 0.3004 | 0.2977 |
| **rule** rate, designated pair — **old tail P(X>k)** (superseded) | 0.0646 | 0.0615 | 0.0625 |
| **rule** rate, designated pair — **corrected tail P(X≥k)** | **0.0396** | **0.0422** | **0.0416** |
| **family** rate, any of 3 generation steps — **old** (superseded) | 0.1552 | 0.1483 | 0.1454 |
| **family** rate, any of 3 generation steps — **corrected** | **0.0995** | **0.1028** | **0.0984** |
| rejection threshold k\* — old → corrected | 13 → 14 | 20 → 21 | 18 → 19 |

⚠ The `rank` column differs from the row printed in M.2 by ≤ 0.0001 on two calibers
(0.3003 → 0.3004, 0.2976 → 0.2977). That is a code-state difference, not this fix: the current
script is deterministic (two consecutive runs are byte-identical) and the rank quantity never
touched the threshold table. Both readings are well inside one Monte Carlo se (≈ 0.00065).

### M.6.2 What the corrected numbers say

1. **At the rule level the rule is conservative, not anti-conservative.** 0.0396–0.0422 < α = 0.05
   in all three calibrations. The M.2 sentence "≈ 6× nominal α" is withdrawn.
   ⚠ **This holds at the *calibrated* k\*, and k\* was itself calibrated from the data.** The three
   calibrations reject at k\* = 14 / 21 / 19 (M.6.1, last row), and the null rate quoted above is the
   error rate *of that threshold*. ⛔ It must not be read as "this counting rule is conservative at
   any threshold": move k\* one atom and the number changes, because the threshold was chosen as the
   smallest k with P(X ≥ k) < α under an estimated p₀. So the statement is conditional — *given the
   calibrated k\**, the rule's size is 0.0396–0.0422. The selection of k\* is part of what is being
   measured, not a fixed design constant.
2. **The rank statement survives but is a statement about a different object.** 0.2886–0.3004 ≫
   the rule's 0.0396–0.0422, so "the rank rate is an upper bound on the rule rate" is confirmed on
   the corrected numbers (`rule ≤ rank` asserted in every caliber; rc=9 otherwise).
3. **The family level is still ≈ 2α — and this is *not* the tail defect.** 0.0984–0.1028 for "at
   least one of three generation steps reaches p < 0.05" is ordinary multiplicity across three
   correlated comparisons, not an error of the tail. ⛔ The two must not be merged into one
   sentence: "rule level < α" and "family level ≈ 2α" are both true and they are different claims.
4. **C145's own p was never wrong.** The reported p = 0.0161 recomputes under the instrument's own
   tail as 0.016046 at p0 = 14/1015 (difference 5.4 × 10⁻⁵, a rounding place). What was wrong was
   my *calibration* of the rule's error rate, not the paper's p-value.

### M.6.3 Point-by-point probe (threshold-centred window, instrument function called directly)

Every row recomputes `p` from the instrument's own `binom_sf`; the threshold table is **not**
reused. Window is `k* − 3 … k* + 3` per caliber — a fixed window (20…26) misses two of the three
boundaries, which is how the original error escaped a spot check.

| p0 caliber | k | n | p (instrument, P(X≥k)) | instrument rejects | my threshold | I reject | old rule rejects | agree |
|---|---:|---:|---:|---|---:|---|---|---|
| pooled 16/2024 | 11 | 1015 | 0.185691 | False | 14 | False | False | ✓ |
| pooled 16/2024 | 12 | 1015 | 0.112783 | False | 14 | False | False | ✓ |
| pooled 16/2024 | 13 | 1015 | 0.064178 | False | 14 | False | **True** | ✓ |
| pooled 16/2024 | 14 | 1015 | 0.034297 | True | 14 | True | True | ✓ |
| pooled 16/2024 | 15 | 1015 | 0.017256 | True | 14 | True | True | ✓ |
| pooled 16/2024 | 16 | 1015 | 0.008195 | True | 14 | True | True | ✓ |
| pooled 16/2024 | 17 | 1015 | 0.003682 | True | 14 | True | True | ✓ |
| worst pair 14/1015 | 18 | 1015 | 0.171311 | False | 21 | False | False | ✓ |
| worst pair 14/1015 | 19 | 1015 | 0.115816 | False | 21 | False | False | ✓ |
| worst pair 14/1015 | 20 | 1015 | 0.075089 | False | 21 | False | **True** | ✓ |
| worst pair 14/1015 | 21 | 1015 | 0.046722 | True | 21 | True | True | ✓ |
| worst pair 14/1015 | 22 | 1015 | 0.027924 | True | 21 | True | True | ✓ |
| worst pair 14/1015 | 23 | 1015 | 0.016046 | True | 21 | True | True | ✓ |
| worst pair 14/1015 | 24 | 1015 | 0.008873 | True | 21 | True | True | ✓ |
| CP95 16/2024 | 16 | 1015 | 0.166227 | False | 19 | False | False | ✓ |
| CP95 16/2024 | 17 | 1015 | 0.108977 | False | 19 | False | False | ✓ |
| CP95 16/2024 | 18 | 1015 | 0.068178 | False | 19 | False | **True** | ✓ |
| CP95 16/2024 | 19 | 1015 | 0.040746 | True | 19 | True | True | ✓ |
| CP95 16/2024 | 20 | 1015 | 0.023289 | True | 19 | True | True | ✓ |
| CP95 16/2024 | 21 | 1015 | 0.012746 | True | 19 | True | True | ✓ |
| CP95 16/2024 | 22 | 1015 | 0.006688 | True | 19 | True | True | ✓ |

Corrected caliper: **0 / 21 rows diverge. Old caliper: 3 / 21 — exactly the atom below each
threshold (k = 13, 20, 18).**

### M.6.4 The two controls (so this table cannot be green by construction)

- **Control A — the check runs the instrument's own function.** The script imports
  `_agentB_antiforget_20261101.py` by path and compares the threshold table against *its*
  `binom_sf` at 200 sampled (caliber, k) grid points: it must reject at k\* and not reject at
  k\* − 1, or must not reject at the top of the range. Result: **200/200 agree.**
- **Control B — negative control on the wrong tail.** The same 200 points recomputed with
  `P(X>k)` diverge from the instrument: **200/200 diverge.** So control A is sensitive to exactly
  the error it is meant to catch; a green control A cannot be produced by a rewrite that shares the
  instrument's bug.

### M.6.5 Re-adjudication of C145

**C145's bucket: `HIT-DOWNGRADE` → `NEAR-MISS`.** The stated defect was that the published rule's
false-positive rate is several times nominal. At the rule level it is not: 0.0396–0.0422 < 0.05. On
the corrected tail the downgrade does not stand, and the record now says so in the claim note:
**「原判基于一档错尾，已订正」**.

What survives, and is narrower:
- the reported p = 0.0161 is **conditional on the max-selected floor** — that is a real property of
  the published rule and does not depend on the tail;
- the family-level rate (any of three generation steps) is ≈ 0.10, i.e. ≈ 2α, but that is
  multiplicity, and it is a defect of the *verdict as a whole*, not of the designated comparison;
- the design-level reservation (single seed pair; direction replicated by C188) is unaffected by
  this correction and is recorded separately.

Bucket distribution after the re-run: `{HOMONYM: 7, CLEAR: 48, NEAR-MISS: 4, HIT-HEDGED: 2}`,
`HIT-DOWNGRADE = 0`.

**Reproduce.** `python -X utf8 scripts/s11_claims_audit_f7.py` under Python 3.11.9 (scipy is absent
from the default 3.14 interpreter; under 3.14 the run dies before printing, it does not silently
pass). Output `scripts/s11_claims_audit_f7.out.txt`, rc = 0.
