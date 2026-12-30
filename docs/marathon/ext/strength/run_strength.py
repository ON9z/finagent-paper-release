"""
run_strength.py -- the executable criterion for the strength extension.

THE ONE COMMAND (from the repository root):

    python -X utf8 docs/marathon/ext/strength/run_strength.py --selftest

Exit codes (A3's convention, reused)
    0  every fact PASSed under the good configuration AND every named bad input
       went red AND every no-op input left its fact bit-identical
    1  at least one fact FAILed, OR at least one named bad input survived, OR at
       least one no-op input moved its fact
    2  at least one fact SKIPped / ERRORed -- i.e. SOMETHING DID NOT RUN -- OR
       the registered fact count fell below FACTS_FLOOR (a fact was silently
       dropped, e.g. by a conditional registration: the denominator shrank with
       the numerator and no other assertion sees it).
       'did not run' is NOT 'passed' (criterion 10); an unhandled exception is
       reported as ERROR and forces rc=2 rather than crashing the suite.

Modes
    (default)      run the 10 facts under the default (good) parameters
    --selftest     good run + the three negative-control stages, with the fields
                   bad_input_count / reddened_count / noop_count / legs_reddened
    --coverage     print ONLY the coverage fields (no prose) -- cheap to grep
    --calib        print the Storen 2008 calibration residuals
    --facts S3,S7  restrict to a subset (debugging only)

WHAT THE THREE CONTROL STAGES PROVE (criterion 10, both directions)
    STAGE 2  bad input   : a NAMED fault on a parameter that IS on this fact's
                           path must turn the fact red.  Proves the fact can fail.
    STAGE 2b no-op input : a NAMED perturbation of a parameter that is OFF this
                           fact's path must leave it BIT-IDENTICAL.  Proves the
                           fact is not red for free (a permanently-red fact has
                           no discriminating power either).
    STAGE 2c scale input : a PURE MAGNITUDE change.  Recorded per leg, because an
                           assertion of SHAPE / PROPORTION is invariant under a
                           pure scale change by construction, so a scale fault
                           can never falsify it -- its falsifier must change the
                           shape.  `scale_moved: false` on a shape leg is the
                           expected reading, not a gap.

The per-LEG field `reddened: true/false` is printed for every leg of every fact.
A leg with `reddened: false` is one that NO named bad input can push out of its
band; it is asserted but carries no falsifiable content and must never be quoted
as a passed test.  (A parameter sweep over all 49 SParams fields says which legs
are unmovable by ANY parameter -- `--coverage` also prints that count.)

No GPU, no training run, no network: this file only imports model_strength.py
(which imports A3's sim/model.py read-only).
"""
from __future__ import annotations

import argparse
import os
import sys
from dataclasses import replace

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import model_strength as MS          # noqa: E402
import facts_strength as F           # noqa: E402


# The fact count is a DESIGN quantity (S1..S10 today), not one that drifts
# downward as work proceeds, so a FIXED floor is safe here and is asserted: a
# counting gate with no floor stays green after collapsing to 1.
#
# The hole this closes is narrow and must be stated as narrowly as it is closed:
# a fact dropped by a CONDITIONAL registration (e.g. the FACT list built as
# `[...] + ([s11] if COND else [])`) would otherwise print "9/9 PASS" and stay
# ALL GREEN -- the denominator shrinks with the numerator and no assertion sees
# it.  A construction failure still raises and is reported rc=2 by the __main__
# guard, so it is already covered; this floor only covers the SILENT removal.
FACTS_FLOOR = 10


def facts_registered():
    """(count, floor, breached) -- ONE producer for the floor predicate.

    `selftest`, `coverage_only`, `summarize` and the printed field all call this,
    so the number written is the number tested (criterion 32).
    """
    n = len(F.FACTS)
    return n, FACTS_FLOOR, (n < FACTS_FLOOR)


def _floor_breach_rc() -> int:
    """0 if the registration meets the floor, else 2 (SOMETHING DID NOT RUN)."""
    n, floor, breached = facts_registered()
    if not breached:
        return 0
    print("rc=2  registered facts %d < design floor %d -- a fact was DROPPED "
          "(conditional registration?) so it did NOT run; 'did not run' is NOT "
          "'passed'.  Update FACTS_FLOOR only when the design count really "
          "changes." % (n, floor))
    return 2


# ----------------------------------------------------------------------
def run_suite(p: MS.SParams, label: str, only=None, verbose: bool = True):
    """Run every fact under `p`.  Returns the list of FactResult."""
    idxs = [i for i in range(len(F.FACTS))
            if (only is None or F.FACT_IDS[i] in only)]
    if verbose:
        print("=" * 78)
        print("STRENGTH EXTENSION -- %s   (A2 12 STR_type x A3 state vector)"
              % label)
        print("=" * 78)
    out = []
    for i in idxs:
        r = F.run_one(i, p)
        out.append(r)
        if not verbose:
            continue
        print(r.line())
        for k, v in r.sim.items():
            mark = "ok " if _in_band(r, k) else "!! "
            print("      %s%-28s %-14s  want %s   published: %s"
                  % (mark, k, "%.5g" % v, r.tol[k], r.published[k]))
        if r.detail:
            print("      -> %s" % r.detail)
        print()
    return out


def _in_band(r, k):
    lo, hi = r.tol[k].strip("[]").split(",")
    return float(lo) <= r.sim[k] <= float(hi)


def summarize(results):
    n_pass = sum(1 for r in results if r.status == "PASS")
    n_fail = sum(1 for r in results if r.status == "FAIL")
    n_bad = sum(1 for r in results if r.status in ("SKIP", "ERROR"))
    n_reg, floor, breached = facts_registered()
    print("-" * 78)
    print("TOTAL %d facts: PASS=%d FAIL=%d SKIP/ERROR=%d"
          % (len(results), n_pass, n_fail, n_bad))
    print("facts registered: %d  (design floor %d)%s"
          % (n_reg, floor,
             "" if n_reg == len(results) else "   <- subset run (--facts)"))
    if breached:
        rc = _floor_breach_rc()
        print("-" * 78)
        return rc
    if n_bad:
        print("rc=2  (a fact did NOT run -- this is not a pass)")
    elif n_fail:
        print("rc=1  (at least one fact FAILed)")
    else:
        print("rc=0  (all facts pass; this is NOT a claim that the model is right)")
    print("      negative controls (bad input / no-op / per-leg): --selftest")
    print("-" * 78)
    return 2 if n_bad else (1 if n_fail else 0)


# ----------------------------------------------------------------------
def _coverage(only=None):
    """Run the three negative-control stages.  Returns a dict of fields plus the
    per-leg tables.  Pure computation -- printing is the caller's job, so
    --selftest and --coverage can never disagree (one producer, criterion 32)."""
    base = MS.SParams()
    idxs = [i for i in range(len(F.FACTS))
            if (only is None or F.FACT_IDS[i] in only)]

    bad_fed = bad_red = noop_fed = noop_same = 0
    survivors, noop_movers = [], []
    leg_red, leg_scale = {}, {}          # (fid, leg) -> bool
    for i in idxs:
        fid = F.FACT_IDS[i]
        good = F.run_one(i, base)
        legs = list(good.tol.keys())
        for lg in legs:
            leg_red[(fid, lg)] = False
            leg_scale[(fid, lg)] = False
        for spec in F.BAD_INPUTS.get(fid, []):
            bad_fed += 1
            r = F.run_one(i, F.bad_params(base, spec.get("params", {})),
                          **spec.get("kwargs", {}))
            red = r.status in ("FAIL", "ERROR", "SKIP")
            if red:
                bad_red += 1
                if r.status == "FAIL":
                    for lg in F.legs_out_of_band(r):
                        leg_red[(fid, lg)] = True
                else:                       # ERROR: the whole fact is red
                    for lg in legs:
                        leg_red[(fid, lg)] = True
            else:
                survivors.append((fid, spec["name"]))
        for spec in F.NOOP_INPUTS.get(fid, []):
            noop_fed += 1
            r = F.run_one(i, F.noop_params(base, spec["params"]),
                          **spec.get("kwargs", {}))
            if r.sim == good.sim and r.status == good.status:
                noop_same += 1
            else:
                noop_movers.append((fid, spec["name"]))
        for spec in F.SCALE_INPUTS:
            r = F.run_one(i, F.noop_params(base, spec["params"]))
            for lg in legs:
                if r.sim.get(lg) != good.sim.get(lg):
                    leg_scale[(fid, lg)] = True

    # --- WITNESS for the no-ops.  "Stays green" is only evidence if the
    # perturbation is NON-TRIVIAL: if it is inert *everywhere*, the green was
    # guaranteed a priori and proves nothing.  So for each fact we record which
    # OTHER facts the SAME perturbation bit-moves.  An empty witness list means
    # the no-op is a do-nothing and must NOT be counted as a self-proof.
    all_sim = {gid: F.run_one(j, base).sim
               for j, gid in enumerate(F.FACT_IDS)}
    _nocache, noop_witness, noop_inert = {}, {}, []
    for i in idxs:
        fid = F.FACT_IDS[i]
        for spec in F.NOOP_INPUTS.get(fid, []):
            key = tuple(sorted((k, v[1]) for k, v in spec["params"].items()))
            if key not in _nocache:
                p2 = F.noop_params(base, spec["params"])
                moved = set()
                for j, gid in enumerate(F.FACT_IDS):
                    if F.run_one(j, p2).sim != all_sim[gid]:
                        moved.add(gid)
                _nocache[key] = moved
            wit = sorted(_nocache[key] - {fid})
            noop_witness[fid] = wit
            if not wit:
                noop_inert.append((fid, spec["name"]))

    legs_total = len(leg_red)
    legs_red = sum(1 for v in leg_red.values() if v)
    n_reg, floor, breached = facts_registered()
    return dict(facts_registered=n_reg, facts_floor=floor,
                facts_below_floor=breached,
                legs_total=legs_total, legs_reddened=legs_red,
                legs_reddened_false=legs_total - legs_red,
                noop_witness=noop_witness, noop_inert=noop_inert,
                bad_input_count=bad_fed, reddened_count=bad_red,
                noop_count=noop_fed, noop_identical_count=noop_same,
                survivors=survivors, noop_movers=noop_movers,
                leg_red=leg_red, leg_scale=leg_scale)


def coverage_fields(cov) -> str:
    """The fields, in one printable block (this is what --coverage emits)."""
    return "\n".join([
        "  facts_registered                 : %d  (design floor %d)%s"
        % (cov["facts_registered"], cov["facts_floor"],
           "  !! BELOW FLOOR" if cov["facts_below_floor"] else ""),
        "  bad_input_count                  : %d" % cov["bad_input_count"],
        "  reddened_count                   : %d/%d"
        % (cov["reddened_count"], cov["bad_input_count"]),
        "  noop_count                       : %d" % cov["noop_count"],
        "  noop_identical_count             : %d/%d"
        % (cov["noop_identical_count"], cov["noop_count"]),
        "  legs_total                       : %d" % cov["legs_total"],
        "  legs_reddened                    : %d" % cov["legs_reddened"],
        "  legs_reddened_false              : %d" % cov["legs_reddened_false"],
        "  legs_scale_immune                : %d"
        % sum(1 for v in cov["leg_scale"].values() if not v),
        "  noop_witness_count               : %d/%d"
        % (cov["noop_count"] - len(cov["noop_inert"]), cov["noop_count"]),
    ])


def _print_leg_table(cov, verbose):
    if not verbose:
        return
    print()
    print("#" * 78)
    print("# STAGE 4 -- PER-LEG COVERAGE.  'reddened' = some NAMED bad input")
    print("#   pushed this leg out of its band.  'scale_moved' = a pure magnitude")
    print("#   change moves it.  A shape leg with scale_moved:false is EXPECTED.")
    print("#" * 78)
    cur = None
    for (fid, lg), red in cov["leg_red"].items():
        if fid != cur:
            cur = fid
            print("  %s" % fid)
        print("     %-30s reddened: %-5s  scale_moved: %s"
              % (lg, "true" if red else "false",
                 "true" if cov["leg_scale"][(fid, lg)] else "false"))


def _print_leg_coverage_false(cov):
    miss = [(f, l) for (f, l), v in cov["leg_red"].items() if not v]
    if not miss:
        return
    print()
    print("  !! legs with reddened: false -- NOT falsifiable by any named bad "
          "input; they are asserted but carry NO testable content:")
    for f, l in miss:
        print("     %s / %s" % (f, l))


# ----------------------------------------------------------------------
def selftest(only=None, verbose=True) -> int:
    """Two-sided self-proof (criterion 10 + the team-lead's negative-control
    requirement: red on a known bad, UNCHANGED on a known no-op)."""
    base = MS.SParams()

    print("#" * 78)
    print("# STAGE 1 -- good configuration (every fact must be PASS)")
    print("#" * 78)
    good = run_suite(base, "STAGE 1: default SParams", only)
    n_fail_good = sum(1 for r in good if r.status != "PASS")
    print("STAGE 1: %d/%d facts PASS" % (len(good) - n_fail_good, len(good)))

    cov = _coverage(only)

    print()
    print("#" * 78)
    print("# STAGE 2 -- every named bad input, fed to ITS OWN fact (must go RED)")
    print("#" * 78)
    for i, fid in enumerate(F.FACT_IDS):
        if only is not None and fid not in only:
            continue
        faults = F.BAD_INPUTS.get(fid, [])
        if not faults:
            print("  %-4s NO NAMED BAD INPUT -- fact is not covered" % fid)
            continue
        for spec in faults:
            r = F.run_one(i, F.bad_params(base, spec.get("params", {})),
                          **spec.get("kwargs", {}))
            verdict = "RED  " if r.status in ("FAIL", "ERROR", "SKIP") else "GREEN"
            print("  %s  %-4s %-38s status=%-5s  sim=%s"
                  % (verdict, fid, spec["name"], r.status, F._fmt(r.sim)))
            if verdict == "GREEN":
                print("        !! this fault did NOT turn its fact red -- the "
                      "fact is NOT guards-verified against it")

    print()
    print("#" * 78)
    print("# STAGE 2b -- NO-OP inputs (OFF-path parameter moved; must be")
    print("#   BIT-IDENTICAL -- proves the fact is not red for free).")
    print("#   'witness' = OTHER facts the SAME perturbation does move; with no")
    print("#   witness the perturbation is inert and the green proves nothing.")
    print("#" * 78)
    for i, fid in enumerate(F.FACT_IDS):
        if only is not None and fid not in only:
            continue
        g = F.run_one(i, base)
        for spec in F.NOOP_INPUTS.get(fid, []):
            r = F.run_one(i, F.noop_params(base, spec["params"]),
                          **spec.get("kwargs", {}))
            same = (r.sim == g.sim and r.status == g.status)
            wit = cov["noop_witness"].get(fid, [])
            print("  %s  %-4s %-24s sim_identical=%-5s witness=%s"
                  % ("SAME " if same else "MOVED", fid, spec["name"],
                     same, ",".join(wit) if wit else "NONE(inert)"))
            if not same:
                print("        !! a no-op input MOVED this fact -- it is not "
                      "insensitive to the parameter it claims to ignore")
            if not wit:
                print("        !! the no-op perturbation is INERT everywhere -- "
                      "the green was guaranteed a priori, not a test")

    print()
    print("#" * 78)
    print("# STAGE 2c -- SCALE-ONLY inputs (pure magnitude change, all facts)")
    print("#" * 78)
    print("  fed: %s" % ", ".join(s["name"] for s in F.SCALE_INPUTS))

    _print_leg_table(cov, verbose)

    print()
    print("#" * 78)
    print("# STAGE 3 -- the good sample again, AFTER the faults (no state leak)")
    print("#" * 78)
    again = run_suite(base, "STAGE 3: default SParams, re-run", only) if verbose \
        else [F.run_one(i, base) for i in range(len(F.FACTS))
              if (only is None or F.FACT_IDS[i] in only)]
    n_bad_again = sum(1 for r in again if r.status != "PASS")

    print()
    print("=" * 78)
    print("SELFTEST SUMMARY")
    print("  facts with a named bad input     : %d/%d"
          % (sum(1 for fid in F.FACT_IDS if F.BAD_INPUTS.get(fid)), len(good)))
    print("  facts with a named no-op input   : %d/%d"
          % (sum(1 for fid in F.FACT_IDS if F.NOOP_INPUTS.get(fid)), len(good)))
    print("  good sample green (stage 1)      : %d/%d"
          % (len(good) - n_fail_good, len(good)))
    print("  good sample green (stage 3)      : %d/%d"
          % (len(again) - n_bad_again, len(again)))
    print(coverage_fields(cov))
    if cov["survivors"]:
        print("  SURVIVORS (faults that did NOT flip their fact): %s"
              % ", ".join("%s/%s" % s for s in cov["survivors"]))
    if cov["noop_movers"]:
        print("  NO-OP MOVERS (parameters that were NOT off-path): %s"
              % ", ".join("%s/%s" % s for s in cov["noop_movers"]))
    _print_leg_coverage_false(cov)
    print("=" * 78)

    if cov["facts_below_floor"]:
        return _floor_breach_rc()
    if n_fail_good or n_bad_again:
        print("rc=1  the GOOD configuration is not green -> the model, not the "
              "guard, is what is broken")
        return 1
    if cov["survivors"]:
        print("rc=1  at least one named bad input survived")
        return 1
    if cov["noop_movers"]:
        print("rc=1  at least one no-op input moved its fact")
        return 1
    if cov["noop_inert"]:
        print("rc=1  %d no-op input(s) are INERT everywhere (no witness) -- a "
              "'stays green' with no witness is not a self-proof: %s"
              % (len(cov["noop_inert"]),
                 ", ".join("%s/%s" % s for s in cov["noop_inert"])))
        return 1
    n_uncovered = sum(1 for fid in F.FACT_IDS
                      if (only is None or fid in only)
                      and (not F.BAD_INPUTS.get(fid)
                           or not F.NOOP_INPUTS.get(fid)))
    if n_uncovered:
        print("rc=1  %d fact(s) have no named bad input and/or no named no-op "
              "input -> no negative control" % n_uncovered)
        return 1
    if cov["legs_reddened_false"]:
        print("rc=0  every fact green, every named bad input red, every no-op "
              "input identical -- BUT %d leg(s) are reddened:false (listed "
              "above) and carry NO falsifiable content."
              % cov["legs_reddened_false"])
        return 0
    print("rc=0  every fact green under the good configuration, every named bad "
          "input red, every no-op input bit-identical, every leg reddened:true")
    return 0


def coverage_only(only=None) -> int:
    cov = _coverage(only)
    print("STRENGTH EXTENSION -- coverage fields (negative controls)")
    print(coverage_fields(cov))
    _print_leg_coverage_false(cov)
    if cov["facts_below_floor"]:
        return _floor_breach_rc()
    bad = cov["survivors"] or cov["noop_movers"] or cov["noop_inert"]
    print("rc=%d  %s" % (1 if bad else 0,
                         "a negative control failed" if bad else
                         "every named bad input red, every no-op bit-identical, "
                         "every no-op witnessed non-trivial"))
    return 1 if bad else 0


# ----------------------------------------------------------------------
# THE MACHINERY'S OWN SELF-PROOF.  A negative-control stage that can never fail
# is worthless, so feed it a KNOWN-BAD sample of ITSELF and show it goes red.
# ----------------------------------------------------------------------
def feed_guard() -> int:
    """Inject a KNOWN-BAD sample and require the REAL assertion -- selftest's own
    rc -- to go red.  Measuring `_coverage`'s fields alone would prove only that
    a detector exists, not that the exit code depends on it (criterion 09:
    wiring is not effect; criterion 10: the guard must fail on a known bad)."""
    import contextlib
    import io
    print("=" * 78)
    print("FEED-GUARD -- a known-bad sample, fed to the REAL selftest rc path")
    print("=" * 78)
    rc = 0

    def run_with(patch_bad=None, patch_noop=None):
        saved_b, saved_n = dict(F.BAD_INPUTS), dict(F.NOOP_INPUTS)
        try:
            if patch_bad:
                F.BAD_INPUTS.update(patch_bad)
            if patch_noop:
                F.NOOP_INPUTS.update(patch_noop)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                return selftest({"S1", "S2"}, verbose=False), buf.getvalue()
        finally:
            F.BAD_INPUTS.clear()
            F.BAD_INPUTS.update(saved_b)
            F.NOOP_INPUTS.clear()
            F.NOOP_INPUTS.update(saved_n)

    # (0) CONTROL: with no injection the same call must be GREEN.  Without this
    #     the three reds below would also be produced by a permanently-red rc.
    rc0, _ = run_with()
    print("  (0) no injection            -> rc=%d  (expected 0)" % rc0)
    if rc0 != 0:
        rc = 1
        print("      !! the control run is not green -- the three reds below "
              "would prove nothing")

    # (a) a 'named bad input' that is in fact a NO-OP.
    rca, _ = run_with(patch_bad={"S1": [dict(
        name="KNOWNBAD_fault_is_actually_a_noop", params=dict(risk_exp=1.4))]})
    print("  (a) bad input is a no-op    -> rc=%d  (expected 1)" % rca)
    rc = rc or (0 if rca == 1 else 1)
    if rca != 1:
        print("      !! the exit code did NOT react to a surviving fault")

    # (b) a 'no-op input' that is in fact ON-PATH.
    rcb, _ = run_with(patch_noop={"S1": [dict(
        name="KNOWNBAD_noop_is_actually_on_path", params=dict(k_adapt=("x", 0.5)))]})
    print("  (b) no-op is actually on-path -> rc=%d  (expected 1)" % rcb)
    rc = rc or (0 if rcb == 1 else 1)
    if rcb != 1:
        print("      !! the exit code did NOT react to a moved no-op")

    # (c) a fact with NO named bad input.
    rcc, _ = run_with(patch_bad={"S2": []})
    print("  (c) fact has no bad input   -> rc=%d  (expected 1)" % rcc)
    rc = rc or (0 if rcc == 1 else 1)
    if rcc != 1:
        print("      !! the exit code did NOT notice an uncovered fact")

    # (d) a 'no-op' whose perturbation is INERT everywhere (multiplying a
    #     parameter by 1.0 moves nothing) -- a 'stays green' with no witness.
    rcd, _ = run_with(patch_noop={"S1": [dict(
        name="KNOWNBAD_noop_is_inert", params=dict(risk_exp=("x", 1.0)))]})
    print("  (d) no-op is inert anywhere -> rc=%d  (expected 1)" % rcd)
    rc = rc or (0 if rcd == 1 else 1)
    if rcd != 1:
        print("      !! the exit code did NOT react to an unwitnessed no-op")

    # (e) a fact SILENTLY REMOVED from the registration -- the exact hole the
    #     floor closes.  BOTH lists are popped so the suite still RUNS cleanly:
    #     if only F.FACTS shrank, FACT_IDS would index past the end and the run
    #     would die as rc=2 for the wrong reason (a crash, not the floor), which
    #     would make this sample prove nothing about the floor.  With everything
    #     else green, rc=2 here is attributable to the floor alone.
    saved_facts, saved_ids = list(F.FACTS), list(F.FACT_IDS)
    try:
        F.FACTS.pop()
        F.FACT_IDS.pop()
        rce, oute = run_with()
    finally:
        F.FACTS[:] = saved_facts
        F.FACT_IDS[:] = saved_ids
    print("  (e) fact silently dropped   -> rc=%d  (expected 2)" % rce)
    rc = rc or (0 if rce == 2 else 1)
    if rce != 2:
        print("      !! the exit code did NOT react to a fact dropped below "
              "the floor -- the denominator shrank with the numerator")

    print("-" * 78)
    print("rc=%d  %s" % (rc, "green on the control, red on all FIVE known-bad "
                             "samples" if rc == 0 else
                             "THE GUARD IS BLIND TO A KNOWN-BAD INPUT"))
    return rc


# ----------------------------------------------------------------------
# TAUTOLOGY SCAN.  Class-1 blind spot named by the team lead: an assertion of
# the form 'X equals X's own construction'.  The operational test is a PARAMETER
# SWEEP -- if no single parameter value can push a leg out of its band, that leg
# is a restatement of the code, not a test of the world.
# ----------------------------------------------------------------------
def _sweep_candidates(base):
    for k, v in base.__dict__.items():
        if isinstance(v, bool):
            yield k, [not v]
        elif isinstance(v, (int, float)):
            yield k, ([0.0, v * 100.0, v * 0.001] if v else [100.0, v + 1.0])


_KW_SWEEP = [("fault_acute_re_gain", [-0.5, 0.5]),
             ("fault_acute_lactate", [0.5]),
             ("fault_str_as_aerobic_au", [1.0])]


def tautology_scan(verbose=True) -> int:
    base = MS.SParams()
    print("=" * 78)
    print("TAUTOLOGY SCAN -- per leg, can ANY single-parameter change move it?")
    print("  a leg that NO parameter can move is 'X compared with its own")
    print("  construction': asserted by construction, not tested.")
    print("=" * 78)
    n_legs = n_unmovable = 0
    rows = []
    for i, fid in enumerate(F.FACT_IDS):
        good = F.run_one(i, base)
        movable = set()
        for k, vals in _sweep_candidates(base):
            for nv in vals:
                try:
                    r = F.run_one(i, replace(base, **{k: nv}))
                except Exception:                                  # noqa: BLE001
                    continue
                movable |= F.legs_out_of_band(r)
        for k, vals in _KW_SWEEP:
            for nv in vals:
                try:
                    r = F.run_one(i, base, **{k: nv})
                except Exception:                                  # noqa: BLE001
                    continue
                movable |= F.legs_out_of_band(r)
        for lg in good.tol:
            n_legs += 1
            ok = lg in movable
            if not ok:
                n_unmovable += 1
            rows.append((fid, lg, ok))
        if verbose:
            bad = [lg for lg in good.tol if lg not in movable]
            print("  %-4s unmovable legs: %s" % (fid, bad if bad else "none"))
    print("-" * 78)
    print("  legs_total                          : %d" % n_legs)
    print("  legs_unmovable_by_any_param         : %d" % n_unmovable)
    print("  (a leg with reddened:false but movable here means the NAMED bad")
    print("   inputs under-cover it -- add a fault; it is not a tautology.)")
    if n_unmovable:
        print("rc=1  %d leg(s) are tautological by construction:" % n_unmovable)
        for fid, lg, ok in rows:
            if not ok:
                print("     %s / %s" % (fid, lg))
        return 1
    print("rc=0  every leg is movable by at least one parameter -- no leg is a "
          "restatement of its own construction")
    return 0


# ----------------------------------------------------------------------
def calib_report() -> int:
    """The calibration residuals, printed so the certificate is visible."""
    p = MS.SParams()
    st = MS.simulate(MS.Program.heavy(8, 3, 0.85, 4, 4), p)[-1]
    sq = ("HIP_EXT", "QUAD")
    print("STAGE 0 -- calibration certificate (CALIB tier, NOT evidence)")
    print("  solved constants: k_adapt=%.6f  eps_re=%.4f  risk_exp=%.2f  "
          "k_int_ae=%.6f" % (p.k_adapt, p.eps_re, p.risk_exp, p.k_int_ae))
    print("  Storen 2008 1RM gain : sim %+.4f  published %+.3f  residual %+."
          "4f" % (MS.gain(st, sq), 0.332, MS.gain(st, sq) - 0.332))
    print("  Storen 2008 RE  gain : sim %+.4f  published %+.3f  residual %+."
          "4f" % (MS.re_gain(st, p), 0.050, MS.re_gain(st, p) - 0.050))
    print("  Storen 2008 RFD gain : sim %+.4f  published %+.3f  (NOT solved)"
          % (MS.rfd_gain(st, sq), 0.260))
    c = MS.concurrent(MS.Program.heavy(10, 3), p)
    print("  PMID 27857692 attenu.: sim %+.4f  published 0.255-0.286 (SOLVED)"
          % c.attenuation)
    print("  load-spike 1.5x RR   : sim %.3f   band [1.5, 4.0] (SOLVED on the "
          "Gabbett anchor)" % MS.load_spike_ratio(1.5, p))
    print("  -> every number above was USED to set a constant; none of them is "
          "counted as a reproduced fact.")
    print("rc=0  report only; the CALIB tier is deliberately NOT a reproduced fact")
    return 0


# ----------------------------------------------------------------------
def main(argv) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--coverage", action="store_true")
    ap.add_argument("--feed-guard", action="store_true",
                    help="feed the negative-control machinery a known-bad sample "
                         "of itself and require rc=1")
    ap.add_argument("--tautology", action="store_true",
                    help="sweep every parameter; a leg no parameter can move is "
                         "a restatement of the code, not a test")
    ap.add_argument("--calib", action="store_true")
    ap.add_argument("--facts", type=str, default="")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    only = set(x.strip().upper() for x in a.facts.split(",") if x.strip()) or None
    if only:
        bad = only - set(F.FACT_IDS)
        if bad:
            print("unknown fact id(s): %s (known: %s)"
                  % (sorted(bad), F.FACT_IDS))
            return 2
    if a.calib:
        return calib_report()
    if a.coverage:
        return coverage_only(only)
    if a.feed_guard:
        return feed_guard()
    if a.tautology:
        return tautology_scan(verbose=not a.quiet)
    if a.selftest:
        return selftest(only, verbose=not a.quiet)
    return summarize(run_suite(MS.SParams(), "default SParams", only))


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except SystemExit:
        raise
    except BaseException as exc:                                   # noqa: BLE001
        # A crash in the RUNNER is not a pass either.  rc=2 = 'did not run'.
        print("rc=2  the suite itself did not complete: %r" % (exc,))
        sys.exit(2)
