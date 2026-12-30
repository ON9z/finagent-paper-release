"""Recompute the C1-3 comparison and the two instrument-level findings.

Reads only the two run artefacts (base arm B_nf4, teacher r1) and recomputes
every number the paper quotes from them:

  1. the item-level 2x2 and exact McNemar
  2. cluster-level counts per industry, design effect, sign test,
     exact Wilcoxon signed-rank, cluster sign-flip permutation
  3. which vote each teacher field comes from (`ok` = majority of three,
     `why` = the third sample)
  4. the four-seed standard deviation and the arithmetic of the quoted
     +-11.17 band (which reproduces as 1.96*se, the normal-approximation
     half-width; the t-based band from the same four seeds is 18.1).
     Earlier versions of this file printed "no standard multiplier
     reproduces it" -- see the assertion at the end for why that was wrong.

Self-tests first, because every statistic below can silently become a
constant:
  * McNemar on 3/3 discordant pairs must be exactly 1.0, and on 0/10 must be
    2/2**10 -- a function that always returns 0.5 must not pass;
  * the design effect on 16 equal clusters must be 0, and on a synthetic
    two-level set must exceed 1;
  * the exact Wilcoxon on differences (+1,+2,+3) must be 0.25 two-sided.

Negative control for the empty-cluster guard: `INJECT_EMPTY_TIE=1` reintroduces the
original bug (an emptied cluster scored as d == 0, i.e. a tie). The run must then
die with "buckets say 16 clusters, the surviving item set says 15" and exit 3.
Run it whenever the guard changes -- a guard that cannot produce that red line is
only restating the code.

Exit: 0 = measured, self-tests passed. 3 = cannot measure / self-test failed.
"""
from __future__ import annotations

import json
import math
import os
import statistics
import sys
from collections import Counter, defaultdict
from math import comb

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, "logs", "tmp", "_mc4", "_ruler_runs",
                    "s20261020_base_v3_arm-B_nf4.json")
TEA = os.path.join(ROOT, "logs", "tmp", "_mc4", "hard_ruler_v3",
                   "deepseek-flash_teacher_r1.json")


def die(msg: str) -> None:
    print("[cannot measure] " + msg)
    raise SystemExit(3)


def mcnemar_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def deff(counts: list[int], k: int) -> float:
    p = sum(counts) / (k * len(counts))
    if p in (0.0, 1.0):
        return float("nan")
    return statistics.variance([x / k for x in counts]) / (p * (1 - p) / k)


def wilcoxon_exact(diffs: list[int]) -> tuple[float, float, float]:
    """Two-sided exact signed-rank p, average ranks for ties."""
    d = [x for x in diffs if x != 0]
    n = len(d)
    if n == 0:
        return float("nan"), 0.0, 0.0
    absd = sorted(abs(x) for x in d)
    rank_of = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and absd[j + 1] == absd[i]:
            j += 1
        r = (i + 1 + j + 1) / 2.0
        for t in range(i, j + 1):
            rank_of.setdefault(absd[t], []).append(r)
        i = j + 1
    pool = {k: list(v) for k, v in rank_of.items()}
    pairs = [(abs(x), pool[abs(x)].pop(), 1 if x > 0 else 0) for x in d]
    obs = sum(r for _, r, s in pairs if s)
    tot = 2 ** n
    ge = le = 0
    for mask in range(tot):
        s = sum(pairs[i][1] for i in range(n) if (mask >> i) & 1)
        ge += s >= obs - 1e-9
        le += s <= obs + 1e-9
    # two-sided = twice the smaller tail, and the observed value is IN the
    # tail (dropping its point mass is what made a first version report
    # 0.2963 instead of 0.3069 on this data)
    p = min(1.0, 2 * min(ge, le) / tot)
    return p, obs, sum(r for _, r, _ in pairs) - obs


def permutation_cluster(diffs: list[int]) -> tuple[float, int]:
    obs = abs(sum(diffs))
    tot = 0
    hit = 0
    n = len(diffs)
    for mask in range(2 ** n):
        s = sum(diffs[i] if (mask >> i) & 1 else -diffs[i] for i in range(n))
        tot += 1
        if abs(s) >= obs:
            hit += 1
    return hit / tot, obs


QUOTED = 11.17
SEEDS = [220, 213, 222, 216]
# Tolerance = half of the last printed digit of the quoted value (0.045%),
# i.e. "reproduces" means "equals it at the precision it was quoted to".
# The runner-up (t(.975,4)*sd = 11.192) sits 4x further out, so the choice of
# tolerance is not load-bearing: any tol in [0.034%, 0.198%) gives the same set.
BAND_TOL = 0.00045


def resolve_band(seed_counts: list[int], quoted: float,
                 tol: float = BAND_TOL) -> tuple[dict[str, float], list[str]]:
    """Which of the nameable multipliers reproduces the quoted band?

    Returns (candidates, hits). The candidate list must contain the whole
    family the paper can name, or a "no candidate reproduces it" verdict is a
    statement about this list rather than about the number -- which is exactly
    how the previous version of this file produced a false negative: it left
    out 1.96*se and printed that the band had no formula.
    """
    sd = statistics.stdev(seed_counts)
    se = sd * math.sqrt(2)  # SE of the difference between two single runs
    cands = {
        "1.96*se  (normal, sd known)": 1.96 * se,
        "t(.975,3)*se  (sd from 4 runs)": 3.182446 * se,
        "t(.975,3)*sd": 3.182446 * sd,
        "t(.975,4)*sd": 2.776445 * sd,
        "sd*sqrt(2)  (the SE, not a half-width)": se,
        "range": 9.0,
    }
    hits = [n for n, v in cands.items()
            if abs(v - quoted) / quoted <= tol]
    return cands, hits


def selftest() -> None:
    ok = True
    if abs(mcnemar_two_sided(3, 3) - 1.0) > 1e-12:
        print("self-test FAILED: McNemar(3,3) != 1.0"); ok = False
    if abs(mcnemar_two_sided(0, 10) - 2 / 2 ** 10) > 1e-12:
        print("self-test FAILED: McNemar(0,10) != 2/1024"); ok = False
    if mcnemar_two_sided(0, 40) > 1e-9:
        print("self-test FAILED: McNemar(0,40) not small"); ok = False
    if abs(deff([7] * 16, 15)) > 1e-12:
        print("self-test FAILED: deff on equal clusters != 0"); ok = False
    if deff([0, 0, 0, 0, 15, 15, 15, 15], 15) <= 1.0:
        print("self-test FAILED: deff on bimodal clusters <= 1"); ok = False
    p, wpos, wneg = wilcoxon_exact([1, 2, 3])
    if abs(p - 0.25) > 1e-12 or (wpos, wneg) != (6.0, 0.0):
        print("self-test FAILED: Wilcoxon(+1,+2,+3) != 0.25 (W+=6)"); ok = False
    # The band matcher must (a) resolve the quoted value to exactly the
    # normal-approximation candidate and (b) return NO hit for a value no
    # candidate produces. Without (b) it is just returning the nearest one.
    _, h = resolve_band([220, 213, 222, 216], 11.17)
    if len(h) != 1 or not h[0].startswith("1.96*se"):
        print("self-test FAILED: +-11.17 resolved to %r" % (h,)); ok = False
    _, h_bad = resolve_band([220, 213, 222, 216], 13.50)
    if h_bad:
        print("self-test FAILED: a value with no candidate (13.50) resolved "
              "to %r -- the matcher returns the nearest, not the value" % (h_bad,))
        ok = False
    _, h_flat = resolve_band([200, 200, 200, 200], 11.17)
    if h_flat:
        print("self-test FAILED: zero-spread seeds resolved to %r" % (h_flat,))
        ok = False
    print("self-tests: %s" % ("all passed" if ok else "FAILED"))
    if not ok:
        die("a statistic is constant or wrong on a known-good input")


def main() -> int:
    for p in (BASE, TEA):
        if not os.path.exists(p):
            die("missing input: " + p)
    selftest()

    base = json.load(open(BASE, encoding="utf-8"))
    tea = json.load(open(TEA, encoding="utf-8"))["recs"]
    recs_b = base["detailed"]["B_nf4"]
    B = {r["id"]: bool(r["ok"]) for r in recs_b}
    T = {r["id"]: bool(r["ok"]) for r in tea}
    if set(B) != set(T):
        die("id sets differ (%d vs %d); paired comparison impossible"
            % (len(B), len(T)))

    both = sum(1 for i in B if B[i] and T[i])
    only_t = sum(1 for i in B if not B[i] and T[i])
    only_b = sum(1 for i in B if B[i] and not T[i])
    neither = len(B) - both - only_t - only_b
    print("items n=%d  base_ok=%d  teacher_ok=%d  both=%d  only_teacher=%d  "
          "only_base=%d  neither=%d"
          % (len(B), sum(B.values()), sum(T.values()), both, only_t, only_b, neither))
    print("item-level exact McNemar two-sided p = %.6g  (PSEUDO-REPLICATED)"
          % mcnemar_two_sided(only_t, only_b))

    ind = {r["id"]: r["industry"] for r in tea}
    per = defaultdict(lambda: [0, 0])
    for i in B:
        per[ind[i]][0] += B[i]
        per[ind[i]][1] += T[i]
    k = len(B) // len(per)
    if k * len(per) != len(B):
        die("clusters are not equal-sized in items; design effect undefined")
    rows = sorted(per.items(), key=lambda kv: kv[1][0] - kv[1][1])
    diffs = [x - y for _, (x, y) in rows]
    w = sum(1 for d in diffs if d > 0)
    l = sum(1 for d in diffs if d < 0)
    t = sum(1 for d in diffs if d == 0)
    print("clusters=%d  items per cluster=%d  base_wins=%d  losses=%d  ties=%d"
          % (len(per), k, w, l, t))
    for name, (x, y) in rows:
        print("  %-12s base=%2d teacher=%2d diff=%+d" % (name, x, y, x - y))
    for arm, col in (("base", 0), ("teacher", 1)):
        counts = [v[col] for v in per.values()]
        print("%s cluster counts=%s deff=%.3f effective_n=%.1f"
              % (arm, counts, deff(counts, k), len(B) / deff(counts, k)))
    print("cluster sign test two-sided p = %.4f" % mcnemar_two_sided(w, l))
    pw, wp, wn = wilcoxon_exact(diffs)
    print("cluster exact Wilcoxon p = %.4f (W+=%.1f W-=%.1f, n=%d nonzero)"
          % (pw, wp, wn, w + l))
    pp, obs = permutation_cluster(diffs)
    print("cluster sign-flip permutation p = %.4f (|sum diff|=%d over %d sign patterns)"
          % (pp, obs, 2 ** len(diffs)))

    # which vote does each teacher field come from?
    ok_major = sum(1 for r in tea
                   if bool(r["ok"]) == (sum(bool(v) for v in r["ok_votes"]) >= 2))
    ok_v3 = sum(1 for r in tea if bool(r["ok"]) == bool(r["ok_votes"][2]))
    why_v3 = sum(1 for r in tea
                 if (not str(r["why"]).startswith(("工具错", "参数不匹配")))
                 == bool(r["ok_votes"][2]))
    print("teacher field provenance: ok==majority %d/%d  ok==third vote %d/%d  "
          "why-outcome==third vote %d/%d"
          % (ok_major, len(tea), ok_v3, len(tea), why_v3, len(tea)))
    print("ok==majority is an identity (ok is defined as the majority), "
          "so it measures nothing; the informative pair is ok vs third vote")

    # failure attribution by tool name, on the third-vote calibre
    def toolname(why: str) -> str:
        for marker in ("实得 '", '实得 "'):
            if marker in why:
                quote = marker[-1]
                return why.split(marker, 1)[1].split(quote, 1)[0]
        return ""

    tb = Counter(toolname(r["why"]) for r in recs_b if not r["ok"])
    tt = Counter(toolname(r["why"]) for r in tea if not r["ok_votes"][2])
    print("third-vote failures naming query_iwencai_stocks: base=%d teacher=%d"
          % (tb.get("query_iwencai_stocks", 0), tt.get("query_iwencai_stocks", 0)))
    print("teacher-side failures on the %d only-base items: %d are that tool"
          % (only_b, sum(1 for i in B if B[i] and not T[i]
                         and "query_iwencai_stocks" in str(
                             next(r["why"] for r in tea if r["id"] == i)))))

    # what the ruler says about itself, before anything is computed
    meta_path = os.path.join(ROOT, "logs", "tmp", "_mc4", "hard_ruler_v3", "META.json")
    if os.path.exists(meta_path):
        meta = json.load(open(meta_path, encoding="utf-8"))
        mde = meta["mde"]["value"]
        obs_diff = abs(sum(B.values()) - sum(T.values())) / len(B)
        print("ruler self-declaration: mde=%.6f (n=%d)  observed |diff|=%.6f  "
              "below_mde=%s" % (mde, meta["mde"]["n"], obs_diff, obs_diff < mde))
        print("ruler role (verbatim): %s" % meta["role"])
        # The declared MDE is the paired form MDE(N;pi)=Z*sqrt(pi/N) evaluated at
        # pi = PI_MAX = 2/3, a distribution-free UPPER BOUND on the discordance
        # rate (a5_llm_instantiation.py PI_MAX_SOURCE). This run's actual pi is
        # much smaller, so the same formula gives a smaller floor -- and the
        # observed difference is then ABOVE it. One number cannot settle the
        # question; all three readings have to be shown.
        Z_SUM_AEFF = 2.8015852181129683
        discordant = only_t + only_b
        pi_obs = discordant / len(B)
        n_eff = round(len(B) / deff([v[1] for v in per.values()], k))
        print("  MDE readings (MDE = %.13f * sqrt(pi/n)):" % Z_SUM_AEFF)
        for lbl, pi, nn in (("pi = 2/3, the declared upper bound", 2 / 3, len(B)),
                            ("pi = %d/%d = %.4f, this run's b+c"
                             % (discordant, len(B), pi_obs), pi_obs, len(B)),
                            ("pi = 2/3 at effective n (deff-adjusted)", 2 / 3, n_eff)):
            m = Z_SUM_AEFF * math.sqrt(pi / nn)
            print("    %-42s pi=%.6f n=%3d  MDE=%.6f  obs-MDE=%+.6f  below=%s"
                  % (lbl, pi, nn, m, obs_diff - m, obs_diff < m))
        print("    => the 'below the floor' sentence holds only against the")
        print("       declared UPPER-BOUND pi and is reversed at the measured pi;")
        print("       the verdict cannot rest on this leg alone.")

    # magnet pull, counted on a stated definition
    def raw_tool(r):
        try:
            return json.loads(r["raw"]).get("tool")
        except (ValueError, TypeError):
            return None

    magnet = "query_iwencai_stocks"
    tea_mag = sum(1 for r in tea if raw_tool(r) == magnet)
    tea_mag_fail = sum(1 for r in tea if raw_tool(r) == magnet and not r["ok"])
    base_mag = sum(1 for r in recs_b if toolname(r["why"]) == magnet)
    print("magnet pulls: teacher emitted %d/240 (of which failing %d)  "
          "base emitted on %d/240 (all failing; base artifact stores no raw call)"
          % (tea_mag, tea_mag_fail, base_mag))
    # raw and why are both the THIRD sample, so these two counts are the same
    # set by construction. Printing the overlap keeps anyone from reading the
    # agreement as two measurements confirming each other.
    third_vote_fail_naming = {r["id"] for r in tea
                              if not r["ok_votes"][2] and magnet in str(r["why"])}
    raw_emitted = {r["id"] for r in tea if raw_tool(r) == magnet}
    print("  identity check: raw-emitted magnet %d, third-vote failures naming it "
          "%d, overlap %d of %d -- agreement here is definitional (raw and why are "
          "both the third sample), not corroboration"
          % (len(raw_emitted), len(third_vote_fail_naming),
             len(raw_emitted & third_vote_fail_naming), len(raw_emitted)))

    # why "remove the magnet items and recompute" is not allowed: the grouping
    # is defined by the teacher's own output, and the mirror image is just as
    # significant
    base_why = {r["id"]: toolname(r["why"]) for r in recs_b}
    teacher_fail_magnet = [r["id"] for r in tea
                           if raw_tool(r) == magnet and not r["ok"]]
    base_fail_magnet = [i for i in B if not B[i] and base_why[i] == magnet]
    for label, drop in (("remove TEACHER emitted-magnet-and-failed items",
                         teacher_fail_magnet),
                        ("remove BASE failed-on-magnet items",
                         base_fail_magnet)):
        keep = [i for i in B if i not in set(drop)]
        nb = sum(B[i] for i in keep)
        nt = sum(T[i] for i in keep)
        ob = sum(1 for i in keep if B[i] and not T[i])
        ot = sum(1 for i in keep if T[i] and not B[i])
        wins = losses = ties = 0
        emptied = []
        # Negative control: INJECT_EMPTY_TIE=1 puts the original bug back (an
        # emptied cluster is scored as d == 0, i.e. a tie). The guard below must
        # then go red; if it stays green it is only restating an identity.
        injected = os.environ.get("INJECT_EMPTY_TIE") == "1"
        for c in per:
            ids = [i for i in keep if ind[i] == c]
            if not ids and not injected:
                # a cluster can lose EVERY item to the deletion; it then has no
                # difference to count. Counting it as a tie (d == 0) inflates the
                # cluster count and the tie count by one, which is what an earlier
                # version of this script did (16 clusters / 4 ties instead of
                # 15 / 3).
                emptied.append(c)
                continue
            d = sum(B[i] for i in ids) - sum(T[i] for i in ids)
            wins += d > 0
            losses += d < 0
            ties += d == 0
        print("  %-50s dropped=%3d n=%3d base=%3d teacher=%3d  "
              "McNemar p=%.3g  clusters base_wins=%d losses=%d ties=%d "
              "(clusters=%d, emptied=%s)"
              % (label, len(drop), len(keep), nb, nt,
                 mcnemar_two_sided(ot, ob), wins, losses, ties,
                 len(per) - len(emptied), ",".join(emptied) or "none"))
        # The two sides of this assert must be counted from DIFFERENT places, or
        # it is an identity: the left from the item set (how many of the 16
        # industries still have at least one surviving item), the right from the
        # bucket counts. `len(wins+losses+ties) + len(emptied) == len(per)` would
        # stay green under the bug, because the bug moves a cluster from the
        # emptied list into the ties list and the sums match either way.
        nonempty_from_items = len({ind[i] for i in keep})
        if wins + losses + ties != nonempty_from_items:
            die("%s: buckets say %d clusters, the surviving item set says %d "
                "(an emptied cluster was scored as a tie)"
                % (label, wins + losses + ties, nonempty_from_items))
        if len(emptied) != len(per) - nonempty_from_items:
            die("%s: %d emptied clusters named, the item set says %d"
                % (label, len(emptied), len(per) - nonempty_from_items))

    sd = statistics.stdev([220, 213, 222, 216])
    cands, hits = resolve_band([220, 213, 222, 216], QUOTED, BAND_TOL)
    print("four seeds 220/213/222/216: mean=%.2f sd=%.4f se(diff)=%.4f"
          % (statistics.mean([220, 213, 222, 216]), sd,
             sd * math.sqrt(2)))
    for name, v in cands.items():
        print("  %-40s %8.3f   rel.dev %5.3f%%"
              % (name, v, 100.0 * abs(v - QUOTED) / QUOTED))
    # This used to print "no standard multiplier reproduces it" as a hard-coded
    # string while the candidate list omitted 1.96*se -- a negative conclusion
    # produced by an incomplete enumeration. It is now an assertion, and the
    # enumeration above is the whole family the paper can name.
    if len(hits) != 1:
        die("+-%.2f resolves to %d of the candidates at %.3f%% tolerance: %s"
            % (QUOTED, len(hits), 100 * BAND_TOL, ", ".join(hits) or "none"))
    print("=> RESOLVED: +-%.2f = %s" % (QUOTED, hits[0]))
    # Two-directional control: a value no candidate is near must stay
    # unresolved, or the matcher is simply returning the nearest candidate.
    control = 7.0
    leaked = [n for n, v in cands.items()
              if abs(v - control) / control <= BAND_TOL]
    if leaked:
        die("the matcher resolved the control %.2f as %s; it is matching "
            "the nearest candidate, not the quoted value" % (control, leaked))
    print("   control %.2f unresolved over the same list (as required)" % control)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
