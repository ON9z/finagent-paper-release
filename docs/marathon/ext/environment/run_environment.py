"""
run_environment.py -- D9 environment: the runnable criteria.

THREE SELF-TEST LAYERS (a negative control OF the negative control):

  layer 1  default run        good parameters -> everything must be GREEN.
                              This proves the suite CAN be green; without it
                              a suite that is red for a trivial reason would
                              look like a suite that works.
  layer 2  --selftest         feed every fact its NAMED BAD INPUT; the fact
                              must go RED.  A fact that cannot be made red is
                              not a fact, it is decoration.
  layer 3  --meta             feed every fact an IRRELEVANT perturbation; the
                              fact must STAY GREEN, and the perturbation must
                              be REAL (it must change some other fact's
                              reported numbers).  Without the third clause
                              "stays green" is vacuously true for a
                              perturbation that does nothing anywhere.

Exit codes
  0  every fact PASS, no SKIP, no ERROR, every operator law holds, and every
     double-sided control passed
  1  at least one fact FAIL, or a law FAILed, or a double-sided control failed
  2  at least one SKIP or ERROR, or a self-test contract was violated
     (NOTE: "it did not run" is not "it passed")

Usage
  python -X utf8 run_environment.py
  python -X utf8 run_environment.py --selftest
  python -X utf8 run_environment.py --meta
  python -X utf8 run_environment.py --laws
  python -X utf8 run_environment.py --facts        (verbose fact dump)

File hygiene: pure ASCII, no control bytes (no tabs, no CR).
"""
from __future__ import annotations

import dataclasses
import sys
from collections import Counter
from typing import Dict, List

import model_environment as E
import facts_environment as F

RED = {"FAIL", "ERROR", "SKIP"}

# The fact count is a DESIGN quantity, not one that drifts downward as work
# proceeds, so a fixed floor is safe here and is asserted: a counting gate
# without a floor stays green at 1, and "18/18 PASS" reads exactly like
# "19/19 PASS". SCOPE, stated so this is not over-trusted: a fact that fails
# to CONSTRUCT raises, and a raise is rc=2 ("it did not run") -- so this floor
# covers only the case where a fact is SILENTLY dropped from the registry.
FACTS_FLOOR = 19


# ======================================================================
# 0. Denominators -- printed by every entry point
# ======================================================================
def vocab_census() -> str:
    kinds = Counter(v.kind for v in E.ENVIRONMENT_VOCAB)
    groups = Counter(v.group for v in E.ENVIRONMENT_VOCAB)
    proxies = sum(1 for v in E.ENVIRONMENT_VOCAB if v.proxy_of)
    order = list(E.VOCAB_REQUIRED_GROUPS)
    parts = ", ".join(f"{g}={groups.get(g, 0)}" for g in order)
    return (f"VOCAB n = {len(E.ENVIRONMENT_VOCAB)} symbols in "
            f"{len(E.VOCAB_REQUIRED_GROUPS)} groups | "
            f"{parts} | kinds: CTRL={kinds.get('CTRL', 0)} "
            f"OBS={kinds.get('OBS', 0)} STATE={kinds.get('STATE', 0)} "
            f"DERIV={kinds.get('DERIV', 0)} | proxies={proxies}")


def denominators() -> str:
    return (f"denominators: facts={len(F.FACTS)} (floor {FACTS_FLOOR}) "
            f"laws={len(_LAW_NAMES())} "
            f"dose-responses={len(E.ENV_DOSE_RESPONSES)} "
            f"env-params={len(dataclasses.fields(E.EnvParams))} "
            f"bad-input groups={len(F.BAD_INPUTS)} "
            f"noop-input groups={len(F.NOOP_INPUTS)} "
            f"total bad inputs={sum(len(v) for v in F.BAD_INPUTS.values())} "
            f"total noop inputs={sum(len(v) for v in F.NOOP_INPUTS.values())}")


def _LAW_NAMES() -> List[str]:
    return [L.law for L in E.check_operator_laws()]


# ======================================================================
# 1. Operator laws
# ======================================================================
def run_laws(rp: E.EnvParams = None, verbose: bool = True) -> int:
    rp = rp or E.EnvParams()
    try:
        laws = E.check_operator_laws(rp)
    except Exception as exc:                            # noqa: BLE001
        print(f"[ERROR] check_operator_laws raised {type(exc).__name__}: {exc}")
        return 2
    n_fail = 0
    for L in laws:
        tag = "PASS" if L.ok else "FAIL"
        if not L.ok:
            n_fail += 1
        if verbose:
            print(f"  [{tag}] {L.law}")
            print(f"         {L.detail}")
    print(f"operator laws: {len(laws) - n_fail}/{len(laws)} PASS "
          f"(fail={n_fail})")
    return 0 if n_fail == 0 else 1


# ======================================================================
# 2. The fact suite
# ======================================================================
def run_suite(rp: E.EnvParams = None, label: str = "environment",
              verbose: bool = True) -> int:
    rp = rp or E.EnvParams()
    print("=" * 78)
    print(f"{label}: full run")
    print("=" * 78)
    print(vocab_census())
    print(denominators())
    print()

    ctl = {c.id: c for c in F.control_audit(rp)}
    results: Dict[str, F.FactResult] = {}
    for fid in F.FACT_ID:
        r = F._safe_run(fid, rp)
        c = ctl.get(fid)
        if c is not None:
            r.bad_input_count = c.bad_input_count
            r.reddened_count = c.reddened_count
            r.fail_count = c.fail_count
            r.noop_count = c.noop_count
            r.noop_green_count = c.noop_green_count
            r.reddened = c.reddened
            r.noop_ok = c.noop_ok
            r.perturbation_real = c.perturbation_real
            r.witness = c.witness
        results[fid] = r

    for fid in sorted(results):
        r = results[fid]
        print(f"[{r.status}] {r.id} {r.name}")
        if verbose or r.status in RED:
            print(f"        tier      : {r.tier}")
            print(f"        sim       : {r.sim}")
            print(f"        published : {r.published}")
            print(f"        tol       : {r.tol}")
            print(f"        source    : {r.source}")
            print(f"        detail    : {r.detail}")
            print(f"        ctl       : bad={r.bad_input_count} "
                  f"red={r.reddened_count} fail={r.fail_count} "
                  f"noop={r.noop_count} green={r.noop_green_count} "
                  f"real={r.perturbation_real}")
            if r.self_retires_when:
                print(f"        retires   : {r.self_retires_when}")
        print()

    n_pass = sum(1 for r in results.values() if r.status == "PASS")
    n_fail = sum(1 for r in results.values() if r.status == "FAIL")
    n_skip = sum(1 for r in results.values() if r.status == "SKIP")
    n_err = sum(1 for r in results.values() if r.status == "ERROR")
    print(f"facts: {n_pass}/{len(results)} PASS "
          f"(fail={n_fail} skip={n_skip} error={n_err})")
    # ⭐ 下界闸**接进默认入口**（2026-10-17 item 7 第二步）：以前这条只在 `--coverage`
    #   里断，而默认入口只打「⛔ 未比较」 ⇒ 分母塌了时 `19/19 PASS` 照样全绿、rc=0。
    #   ⚠ 阈值与分母**一个字没改**（分母 = 实际跑的 fact 数 = `len(F.FACT_ID)`）。
    below_floor = len(results) < FACTS_FLOOR
    if below_floor:
        print(f"  ⛔ 下界破了（N={len(results)} < 下界={FACTS_FLOOR}）：分母塌了 ⇒ "
              f"上面那个 `{n_pass}/{len(results)}` 只是相对量，⛔ 不是「全绿」")
    else:
        print(f"  ✅ 下界 OK（N={len(results)} ≥ 下界={FACTS_FLOOR}）")
    print(f"operator laws rc = {run_laws(rp, verbose=verbose)}")
    print()

    n_ctl_bad = sum(1 for c in ctl.values() if not c.ok)
    if n_skip or n_err or below_floor:   # ⭐ 下界 ⇒ 2（与 check_coverage 同码）
        return 2
    if n_ctl_bad:
        print(f"double-sided control: {n_ctl_bad} fact(s) FAILED the control "
              f"-> rc=1")
        return 1
    return 1 if n_fail else 0


# ======================================================================
# 3. Coverage gate
# ======================================================================
def check_coverage(verbose: bool = True) -> int:
    """Gate over the SHAPE of the package, not its values.

    (a) every fact has a bad input AND a noop perturbation
    (b) every EnvParams knob is touched by at least one bad input
    (c) every drs_override key/sub-key names a real dose-response field
    (d) the vocabulary is internally consistent (unique symbols, all declared
        groups present, proxies carry an err_mode and non-proxies do not)
    """
    problems: List[str] = []
    floor_bad = False

    # The floor is asserted on the REGISTRY tuple that drives both the run and
    # the index, so a silently shortened registration is caught here rather
    # than showing up as a perfectly green "18/18".
    n_facts = len(F.FACTS)
    if n_facts < FACTS_FLOOR:
        problems.append(f"fact count {n_facts} < floor {FACTS_FLOOR} -> facts "
                        f"are being silently removed from the registry")
        floor_bad = True
    if len(F.FACT_ID) != n_facts:
        problems.append(f"FACT_ID has {len(F.FACT_ID)} entries but FACTS has "
                        f"{n_facts} -> the fact index and the fact registry "
                        f"disagree")
        floor_bad = True

    fact_ids = set(F.FACT_ID)
    for fid in sorted(fact_ids):
        if fid not in F.BAD_INPUTS or not F.BAD_INPUTS[fid]:
            problems.append(f"{fid}: no BAD_INPUTS entry")
        if fid not in F.NOOP_INPUTS or not F.NOOP_INPUTS[fid]:
            problems.append(f"{fid}: no NOOP_INPUTS entry")
    for fid in sorted(set(F.BAD_INPUTS) | set(F.NOOP_INPUTS)):
        if fid not in fact_ids:
            problems.append(f"{fid}: inputs defined for an unknown fact")

    touched = set()
    for ovs in F.BAD_INPUTS.values():
        for ov in ovs:
            for k in ov:
                touched.add("base" if k.startswith("base.") else k)
    env_fields = {f.name for f in dataclasses.fields(E.EnvParams)}
    for name in sorted(env_fields - touched):
        problems.append(f"EnvParams.{name}: no bad input touches this knob "
                        f"-> it is an unfalsifiable constant")

    dr_fields = {f.name for f in dataclasses.fields(E.EnvDoseResponse)}
    for ovs in list(F.BAD_INPUTS.values()) + list(F.NOOP_INPUTS.values()):
        for ov in ovs:
            for k, v in ov.items():
                if k == "drs_override":
                    for drk, drv in v.items():
                        if drk not in E.ENV_DOSE_RESPONSES:
                            problems.append(f"drs_override: unknown "
                                            f"dose-response {drk!r}")
                        for sub in drv:
                            if sub not in dr_fields:
                                problems.append(
                                    f"drs_override.{drk}: unknown field "
                                    f"{sub!r}")

    syms = [v.sym for v in E.ENVIRONMENT_VOCAB]
    for s, n in Counter(syms).items():
        if n > 1:
            problems.append(f"VOCAB symbol {s!r} appears {n} times")
    actual = {v.group for v in E.ENVIRONMENT_VOCAB}
    for g in E.VOCAB_REQUIRED_GROUPS:
        if g not in actual:
            problems.append(f"VOCAB group {g!r} declared but empty")
    for g in sorted(actual - set(E.VOCAB_REQUIRED_GROUPS)):
        problems.append(f"VOCAB group {g!r} present but not declared")
    for v in E.ENVIRONMENT_VOCAB:
        if v.proxy_of and not v.err_mode:
            problems.append(f"VOCAB {v.sym}: is a proxy but carries no "
                            f"err_mode (which direction does it lie in?)")
        if (not v.proxy_of) and v.err_mode:
            problems.append(f"VOCAB {v.sym}: err_mode set but no proxy_of")
        if v.kind not in ("CTRL", "OBS", "STATE", "DERIV"):
            problems.append(f"VOCAB {v.sym}: unknown kind {v.kind!r}")

    if verbose:
        print("=" * 78)
        print("coverage gate")
        print("=" * 78)
        print(f"  facts                 : {n_facts} (floor {FACTS_FLOOR})")
        print(f"  fact ids              : {len(fact_ids)} (must equal the "
              f"registry count)")
        print(f"  EnvParams knobs       : {len(env_fields)} all touched by a "
              f"bad input = {not (env_fields - touched)}")
        print(f"  bad-input groups      : {len(F.BAD_INPUTS)}")
        print(f"  noop-input groups     : {len(F.NOOP_INPUTS)}")
        if problems:
            print(f"  PROBLEMS ({len(problems)}):")
            for p in problems:
                print(f"    - {p}")
        else:
            print("  no problems")
        print()
    if floor_bad:
        # rc=2, not rc=1: the fact did not RUN, so this is an "it did not run"
        # outcome, exactly like a construction that raises.
        return 2
    return 1 if problems else 0


# ======================================================================
# 4. Layer 2: feed each fact a known-bad sample
# ======================================================================
def selftest(verbose: bool = True) -> int:
    rp = E.EnvParams()
    print("=" * 78)
    print("layer 1: good parameters must give a GREEN suite")
    print("=" * 78)
    rc_good = run_suite(rp, label="environment (control)", verbose=False)
    print(f"layer-1 rc = {rc_good} (0 is required)")
    print()

    rc_cov = check_coverage(verbose=verbose)

    print("=" * 78)
    print("layer 2: every fact must go RED on its own named bad input")
    print("=" * 78)
    problems = 0
    for fid in sorted(F.FACT_ID):
        for ov in F.BAD_INPUTS.get(fid, []):
            try:
                r = F._safe_run(fid, F.apply_override(rp, ov))
            except Exception as exc:                    # noqa: BLE001
                print(f"  [CONTRACT] {fid}: apply_override({ov}) raised "
                      f"{type(exc).__name__}: {exc}")
                problems += 1
                continue
            if r.status not in RED:
                print(f"  [NOT-RED ] {fid} <- {ov} gave {r.status} "
                      f"(must be RED)")
                problems += 1
            elif verbose:
                print(f"  [RED     ] {fid} <- {ov} gave {r.status}")

    print()
    print("double-sided control table (fields, not prose)")
    print(f"  {'fact':<5} {'bad':>3} {'red':>3} {'fail':>4} {'noop':>4} "
          f"{'green':>5} {'real':>5}  ok")
    ctl = F.control_audit(rp)
    for c in ctl:
        print(f"  {c.id:<5} {c.bad_input_count:>3} {c.reddened_count:>3} "
              f"{c.fail_count:>4} {c.noop_count:>4} "
              f"{c.noop_green_count:>5} {str(c.perturbation_real):>5}  "
              f"{'OK' if c.ok else 'BAD'}")
        if c.note:
            print(f"        NOTE: {c.note}")
        if c.witness:
            print(f"        witness: {c.witness}")
    n_bad = sum(1 for c in ctl if not c.ok)
    print(f"  {len(ctl) - n_bad}/{len(ctl)} facts pass the double-sided control")
    print()
    print(f"layer-2 problem count = {problems}, coverage rc = {rc_cov}, "
          f"control failures = {n_bad}")

    if rc_good != 0:
        print("SELFTEST FAIL: layer 1 is not green -- the bad sample and the "
              "good sample cannot be told apart. Fix layer 1 first.")
        return 1
    if rc_cov == 2:
        # A registry/floor breach means a fact DID NOT RUN, which is rc=2,
        # not rc=1; do not let it be downgraded on the way out.
        print("SELFTEST FAIL: coverage gate reported rc=2 (a fact is missing "
              "from the registry -> it did not run).")
        return 2
    if problems or rc_cov or n_bad:
        return 1
    print("SELFTEST OK: every fact can go red, and the good suite stays green.")
    return 0


# ======================================================================
# 5. Layer 3: irrelevant perturbation must NOT turn a fact red
# ======================================================================
def meta_selftest(verbose: bool = True) -> int:
    rp = E.EnvParams()
    baseline = {fid: F._safe_run(fid, rp) for fid in F.FACT_ID}
    print("=" * 78)
    print("layer 3: an IRRELEVANT perturbation must leave the fact GREEN")
    print("=" * 78)
    problems = 0
    for fid in sorted(F.FACT_ID):
        for ov in F.NOOP_INPUTS.get(fid, []):
            rp2 = F.apply_override(rp, ov)
            r = F._safe_run(fid, rp2)
            green = (r.status == "PASS")
            witness = ""
            for other in sorted(F.FACT_ID):
                if other == fid:
                    continue
                o = F._safe_run(other, rp2)
                if o.sim != baseline[other].sim:
                    witness = f"changes {other}.sim"
                    break
            real = bool(witness)
            if not green or not real:
                problems += 1
                print(f"  [BAD] {fid} <- {ov}: status={r.status} "
                      f"(green={green}) real={real} ({witness or 'no fact changed'})")
            elif verbose:
                print(f"  [OK ] {fid} <- {ov}: stayed PASS; witness: {witness}")
    print()
    if problems:
        print(f"META FAIL: {problems} perturbation(s) were either not "
              f"irrelevant (turned a fact red) or not real (changed nothing).")
        return 1
    print("META OK: every noop perturbation left its own fact green AND was "
          "shown to be real elsewhere.")
    return 0


# ======================================================================
# 6. Entry point
# ======================================================================
def main(argv: List[str]) -> int:
    args = set(argv[1:])
    if "--selftest" in args:
        return selftest()
    if "--meta" in args:
        return meta_selftest()
    if "--laws" in args:
        print(vocab_census())
        print(denominators())
        print()
        return run_laws(E.EnvParams())
    if "--coverage" in args:
        print(vocab_census())
        print(denominators())
        print()
        return check_coverage()
    return run_suite(E.EnvParams(), label="environment",
                     verbose="--facts" in args)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
