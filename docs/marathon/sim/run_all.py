"""
run_all.py -- entry point for the marathon dynamics simulator.

Usage
    python -X utf8 docs/marathon/sim/run_all.py              # run all facts
    python -X utf8 docs/marathon/sim/run_all.py --selftest   # negative control

Exit codes
    0 : every fact PASSed (no SKIP, no ERROR)
    1 : at least one fact FAILed
    2 : at least one fact was SKIP/ERROR (an entry condition was not met --
        'did not run' is NOT 'passed'), or the selftest contract was violated
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import model as M          # noqa: E402
import facts as F          # noqa: E402


def run_suite(params: M.Params, label: str) -> int:
    print("=" * 78)
    print(f"MARATHON SIMULATOR -- fact reproduction [{label}]")
    print("=" * 78)
    print(f"params: riegel_k={params.riegel_k} tau1={params.tau1} tau2={params.tau2} "
          f"tau_W'={params.tau_wprime_min} ox={params.cho_ox_rate_g_per_min} "
          f"daniels={params.daniels_enabled}")
    print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    for fn in F.FACTS:
        try:
            r = fn(params)
        except Exception as exc:                                   # noqa: BLE001
            r = F.FactResult("??", fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                             f"uncaught: {exc!r}")
        print(f"[{r.status:5s}] {r.id:<3s} {r.name}: "
              f"sim={r.sim} published={r.published} tol={r.tol}")
        print(f"          source({r.tier}): {r.source}")
        print(f"          {r.detail}")
        if r.status == "PASS":
            n_pass += 1
        elif r.status == "FAIL":
            n_fail += 1
        elif r.status == "SKIP":
            n_skip += 1
        else:
            n_error += 1
    total = len(F.FACTS)
    print("-" * 78)
    print(f"{n_pass}/{total} PASS   (fail={n_fail} skip={n_skip} error={n_error})")
    print("=" * 78)
    if n_skip or n_error:
        return 2
    return 1 if n_fail else 0


def selftest() -> int:
    """Negative control, PER FACT.

    A fact is only shown to be falsifiable once it has been fed a NAMED input
    that turns it red.  One global bad config is NOT enough: a fact that stays
    green under it may simply be a tautology.  Here every fact F1..F10 gets its
    own targeted fault injections (facts.BAD_INPUTS) and every one must go red.
    """
    print()
    print("#" * 78)
    print("# SELFTEST -- per-fact fault injection (each fact fed a named bad input)")
    print("#" * 78)
    print()
    rc_control = run_suite(M.Params(), "control (good params)")
    print()
    print("-" * 78)
    print("PER-FACT NEGATIVE CONTROL  (every injection below MUST go red)")
    print("-" * 78)

    fn_by_id = {fn(M.Params()).id: fn for fn in F.FACTS}
    red = {"FAIL", "ERROR", "SKIP"}
    missing = []
    for fid in sorted(F.BAD_INPUTS):
        fn = fn_by_id.get(fid)
        if fn is None:
            print(f"  {fid}: NO SUCH FACT -> RED (as required)")
            missing.append(fid)
            continue
        for override in F.BAD_INPUTS[fid]:
            bad = F.apply_override(M.Params(), override)
            try:
                r = fn(bad)
            except Exception as exc:                               # noqa: BLE001
                r = F.FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                                 f"uncaught: {exc!r}")
            ok = r.status in red
            tag = "RED (as required)" if ok else "GREEN (!!)"
            print(f"  {fid}: {override} -> status={r.status:5s} {tag}")
            if not ok:
                missing.append(fid)

    print("-" * 78)
    covered = sorted(F.BAD_INPUTS)
    print(f"  facts with a named bad input : {len(covered)}/{len(F.FACTS)} "
          f"-> {','.join(covered)}")
    print(f"  control rc={rc_control} (expect 0)")
    if missing or rc_control != 0 or len(covered) != len(F.FACTS):
        print("  SELFTEST: FAILED -- some fact was NOT shown to go red "
              "(unfed == unproven, not 'proven failable').")
        return 2
    print("  SELFTEST: OK -- all "
          f"{len(F.FACTS)} facts each went red on their own named bad input, "
          "and the control stayed green.")
    return 0


def main(argv) -> int:
    if "--selftest" in argv:
        return selftest()
    return run_suite(M.Params(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
