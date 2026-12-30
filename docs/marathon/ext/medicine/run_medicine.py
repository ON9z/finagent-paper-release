"""
run_medicine.py -- entry point for D8 MEDICINE / INJURY / REHAB (same shape as A3 sim/run_all.py
and docs/marathon/ext/recovery/run_recovery.py).

ASCII NOTE: this file is PURE ASCII, while the template it mirrors (run_recovery.py) prints
Chinese.  Deliverable constraint for this package is "code in pure ASCII", so every printed
label below is English.  The Chinese vocabulary table lives in README.md, which is not code.

USAGE
    python -X utf8 docs/marathon/ext/medicine/run_medicine.py              # facts + operator laws
    python -X utf8 docs/marathon/ext/medicine/run_medicine.py --selftest   # named bad input / fact
    python -X utf8 docs/marathon/ext/medicine/run_medicine.py --meta       # negative control x2
    python -X utf8 docs/marathon/ext/medicine/run_medicine.py --laws       # operator laws only
    python -X utf8 docs/marathon/ext/medicine/run_medicine.py --coverage   # coverage gates only

EXIT CODES
    0 : every fact PASSes, with NO SKIP/ERROR, and every operator law holds
    1 : at least one fact FAILs (or a law FAILs, or a two-sided control is not satisfied)
    2 : at least one SKIP/ERROR ("did not run" is NOT "passed"), or a selftest/coverage contract
        is violated

-- THREE SELFTEST LAYERS (lesson 10's "negative control of the negative control") ------------
  layer 1 control      : good params            => all green   (proves it CAN be green)
  layer 2 selftest     : named bad input, each  => must go red  (proves it CAN go red)
  layer 3 meta-selftest: irrelevant perturbation=> must stay green (proves layer 2's red is not
                         automatic)
  A harness that unconditionally prints RED also passes layer 2 -- layer 3 is what catches it.

-- DENOMINATORS ("the N in N/N") --------------------------------------------------------------
  facts denominator = len(FACTS) (a design quantity, floor 19).  This file prints THE
  DENOMINATOR AND ITS DECOMPOSITION: VOCAB entry count / VOCAB group count / MedParams knob
  count / dose-response count / law count.  Printing only the numerator lets a gate stay green
  after collapsing to 1.
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import facts_medicine as F      # noqa: E402
import model_medicine as R      # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}

# The fact count is a DESIGN quantity, not one that drifts downward as work proceeds, so a fixed
# floor is safe here and is asserted: a counting gate without a floor stays green at 1.
FACTS_FLOOR = 19
GROUPS_FLOOR = 11


# ----------------------------------------------------------------------
def _denominators() -> None:
    """Print the FULL denominator set, so 'N/N' can never be read off the numerator alone."""
    own = [f for f in R.MedParams.__dataclass_fields__ if f != "base"]
    print(f"denominators: facts={len(F.FACTS)} (floor {FACTS_FLOOR}) | "
          f"VOCAB={len(R.MED_VOCAB)} entries in {len(R.VOCAB_REQUIRED_GROUPS)} groups "
          f"(floor {GROUPS_FLOOR}) | MedParams knobs={len(own)} | "
          f"MED_DOSE_RESPONSES={len(R.MED_DOSE_RESPONSES)} | operator laws="
          f"{len(R.check_operator_laws(params=R.MedParams().base))}")


# ----------------------------------------------------------------------
def run_laws(rp: R.MedParams, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("OPERATOR LAWS -- operator families Omega_E / Omega_S / Omega_C / Omega_I: "
              "monotonicity and identities")
        print("=" * 78)
    try:
        laws = R.check_operator_laws(params=rp.base)
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ERROR: check_operator_laws raised {exc!r}")
        return 2
    n_bad = 0
    for L in laws:
        if not L.ok:
            n_bad += 1
        if verbose:
            print(f"[{'PASS' if L.ok else 'FAIL'}] {L.law}")
            print(f"        {L.detail}")
    if verbose:
        print("-" * 78)
        print(f"{len(laws) - n_bad}/{len(laws)} laws PASS")
    return 1 if n_bad else 0


# ----------------------------------------------------------------------
def run_suite(rp: R.MedParams, label: str, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print(f"MARATHON MEDICINE / INJURY / REHAB -- fact reproduction [{label}]")
        print("=" * 78)
        _denominators()
        b = rp.base
        print(f"params: tau1={b.tau1} tau2={b.tau2} dmg_recovery={b.dmg_recovery} "
              f"load_source={rp.load_source} days={rp.study_days} "
              f"acwr={rp.acwr_acute}/{rp.acwr_chronic} ({rp.acwr_variant}) "
              f"d_event={rp.d_event} session_h={rp.session_h_per_day}")
        print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    ctl = {c.id: c for c in F.control_audit(rp)}              # two-sided control, field-level
    n_ctl_bad = 0
    for fn in F.FACTS:
        try:
            r = fn(rp)
        except Exception as exc:                              # noqa: BLE001
            r = F.FactResult("??", fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                             f"uncaught: {exc!r}")
        c = ctl.get(r.id)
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
            r.control_note = c.note
            if not c.ok:
                n_ctl_bad += 1
        if verbose:
            print(f"[{r.status:5s}] {r.id:<3s} {r.name}: "
                  f"sim={r.sim} published={r.published} tol={r.tol}")
            print(f"          source({r.tier}): {r.source}")
            print(f"          {r.detail}")
            if r.self_retires_when:
                print(f"          self_retires_when: {r.self_retires_when}")
            if c is not None:
                print(f"          ctl: bad_input_count={c.bad_input_count} "
                      f"reddened_count={c.reddened_count} (FAIL {c.fail_count}) | "
                      f"noop_count={c.noop_count} noop_green={c.noop_green_count} | "
                      f"reddened={c.reddened} noop_ok={c.noop_ok} "
                      f"perturbation_real={c.perturbation_real}"
                      + (f" witness={c.witness}" if c.witness else ""))
                if c.note:
                    print(f"          ctl_note: {c.note}")
        if r.status == "PASS":
            n_pass += 1
        elif r.status == "FAIL":
            n_fail += 1
        elif r.status == "SKIP":
            n_skip += 1
        else:
            n_error += 1
    total = len(F.FACTS)
    # ⭐ 两条下界闸**接进默认入口**（2026-10-17 item 7 第二步）：以前它们只在 `--coverage`
    #   里断，而默认入口只打「⛔ 未比较」 ⇒ 分母/组数塌了时 `19/19 PASS` 照样全绿、rc=0。
    #   ⚠ 阈值与分母**一个字没改**；两条**同时**接（准则 17：只接一条 = 半个修复）。
    below_floor = (total < FACTS_FLOOR
                   or len(R.VOCAB_REQUIRED_GROUPS) < GROUPS_FLOOR)
    rc_laws = run_laws(rp, verbose=verbose)
    if verbose:
        print("-" * 78)
        print("CONTROL TABLE -- two-sided negative control per fact (a FIELD, not prose)")
        print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
              f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9}  witness")
        for fid in sorted(ctl, key=lambda x: int(x[1:])):
            c = ctl[fid]
            print(f"  {c.id:<4} {c.bad_input_count:>3} {c.reddened_count:>3} "
                  f"{c.fail_count:>4} {c.noop_count:>4} {c.noop_green_count:>5} "
                  f"{str(c.reddened):>8} {str(c.noop_ok):>7} "
                  f"{str(c.perturbation_real):>9}  {c.witness}")
        print(f"  * three-condition facts: {sum(1 for c in ctl.values() if c.ok)}/{len(ctl)}"
              f"  (not all = {sorted(k for k, c in ctl.items() if not c.ok)})")
        print("    reddened=False => must NOT be written as PASS (a fact that cannot go red has "
              "no discriminating power)")
        print("-" * 78)
        print(f"{n_pass}/{total} facts PASS   (fail={n_fail} skip={n_skip} error={n_error})")
        print(f"  ^ denominator = {total} = len(FACTS), floor {FACTS_FLOOR}; "
              f"VOCAB denominator = {len(R.MED_VOCAB)} entries / "
              f"{len(R.VOCAB_REQUIRED_GROUPS)} groups, floor {GROUPS_FLOOR}")
        if below_floor:
            print(f"  ⛔ 下界破了（N={total}/下界={FACTS_FLOOR}；"
                  f"groups={len(R.VOCAB_REQUIRED_GROUPS)}/下界={GROUPS_FLOOR}）："
                  f"分母塌了 ⇒ 上面那个 `{n_pass}/{total}` 只是相对量，⛔ 不是「全绿」")
        else:
            print(f"  ✅ 下界 OK（N={total} ≥ 下界={FACTS_FLOOR}；"
                  f"groups={len(R.VOCAB_REQUIRED_GROUPS)} ≥ 下界={GROUPS_FLOOR}）")
        print(f"operator laws rc={rc_laws}")
        print("=" * 78)
    if n_skip or n_error or rc_laws == 2 or below_floor:   # ⭐ 下界 ⇒ 2（与 check_coverage 同码）
        return 2
    if n_ctl_bad:                      # two-sided control failed => fact not self-proven => rc=1
        return 1
    return 1 if (n_fail or rc_laws == 1) else 0


# ----------------------------------------------------------------------
def check_coverage() -> int:
    """Three COUNTING GATES (same family as lessons 10/13): the feeding surface must cover
    EVERY adjustable constant.

    (1) every fact must have >=1 named bad input -- otherwise it is an assertion that was never
        proven able to go red.
    (2) every MODEL KNOB of `MedParams` must be moved by at least one bad input -- otherwise it
        is an unfalsifiable constant written into the deliverable where it reads as
        "evidence-backed".
    (3) every VOCAB group must hold >=1 entry, and the entry/group counts must clear FIXED
        floors -- otherwise the gate stays green after collapsing to 1.

    WARNING on (2): the naive "was this key touched" criterion is BLIND to bad inputs that stay
    green, and a green feed is equivalent to an empty feed.  This gate therefore also requires
    that some bad input carrying the key actually moved its own fact into RED, and it prints any
    field name shared between the two parameter objects rather than shadowing it silently.
    """
    print("=" * 78)
    print("COVERAGE -- feeding-surface coverage")
    print("=" * 78)
    rc = 0
    ids = [fn(R.MedParams()).id for fn in F.FACTS]
    no_bad = [i for i in ids if i not in F.BAD_INPUTS]
    print(f"  facts               : {len(ids)}  (floor {FACTS_FLOOR})")
    print(f"  facts with bad input: {len(F.BAD_INPUTS)}/{len(ids)} -> "
          f"{','.join(sorted(F.BAD_INPUTS))}")
    if len(ids) < FACTS_FLOOR:
        print(f"  !! fact count {len(ids)} < floor {FACTS_FLOOR}")
        rc = 2
    if no_bad:
        print(f"  !! facts with no named bad input: {no_bad}  => never proven able to go red")
        rc = 2

    # (3) VOCAB group coverage + entry floors
    present = sorted({v.group for v in R.MED_VOCAB})
    missing_groups = [g for g in R.VOCAB_REQUIRED_GROUPS if g not in present]
    print(f"  VOCAB entries       : {len(R.MED_VOCAB)}  (floor: 1 per group)")
    print(f"  VOCAB groups        : {len(present)}/{len(R.VOCAB_REQUIRED_GROUPS)} "
          f"(floor {GROUPS_FLOOR}) -> {present}")
    if missing_groups:
        print(f"  !! empty group (required but has no entry): {missing_groups}")
        rc = 2
    if len(R.VOCAB_REQUIRED_GROUPS) < GROUPS_FLOOR:
        print(f"  !! VOCAB group count {len(R.VOCAB_REQUIRED_GROUPS)} < floor {GROUPS_FLOOR}")
        rc = 2
    kinds = {}
    for v in R.MED_VOCAB:
        kinds[v.kind] = kinds.get(v.kind, 0) + 1
    print(f"  VOCAB kinds         : {kinds}")
    if not kinds.get("CTRL"):
        print("  !! no CTRL quantity at all => this domain has only STATE => STOP-1 holds")
        rc = 2

    # (2) knob coverage, split into "touched" vs "actually reddened"
    knobs = [f for f in R.MedParams.__dataclass_fields__ if f != "base"]
    touched, reddened_keys = set(), set()
    for fid, lst in F.BAD_INPUTS.items():
        fn = F.FACT_ID.get(fid)
        for ov in lst:
            try:
                st = fn(F.apply_override(R.MedParams(), ov)).status
            except Exception as exc:                          # noqa: BLE001
                st = f"RAISED:{exc!r}"
            for k in ov:
                touched.add(k)
                if st in RED:
                    reddened_keys.add(k)
                if k == "drs_override":
                    for sub, kv in (ov[k] or {}).items():
                        for kk in kv:
                            touched.add(f"{sub}.{kk}")
                            if st in RED:
                                reddened_keys.add(f"{sub}.{kk}")
    base_knobs = set(R.M.Params.__dataclass_fields__)
    uncovered = [k for k in knobs if k not in touched]
    never_red = [k for k in knobs if k in touched and k not in reddened_keys]
    print(f"  MedParams knobs     : {len(knobs)}")
    print(f"  knobs touched       : {sum(1 for k in knobs if k in touched)}/{len(knobs)}")
    print(f"  knobs REDDENED      : {sum(1 for k in knobs if k in reddened_keys)}/{len(knobs)}")
    if F.SHARED_KEYS:
        print(f"  note: field names present in BOTH M.Params and MedParams: {list(F.SHARED_KEYS)}")
        print("     => feeding one moves ONLY the MedParams copy; the A3 base keeps its default.")
        print("        (this was once written the other way round, so the acwr_acute/acwr_chronic "
              "feed silently missed)")
    if uncovered:
        print(f"  !! knobs never moved by any bad input (unfalsifiable constants): {uncovered}")
        print(f"     of which {sorted(set(uncovered) & base_knobs)} belong to M.Params (A3's domain)")
        rc = max(rc, 1)
    if never_red:
        print(f"  !! knobs moved ONLY by bad inputs that stayed GREEN (= empty feed): {never_red}")
        rc = max(rc, 1)
    print("    source of this red-check: a key counts as covered ONLY if some bad input carrying "
          f"it moved its own fact into {sorted(RED)}")
    # drs_override sub-keys must resolve to real DoseResponse fields
    valid_fields = {"key", "channel", "dose_unit", "d_min", "d_sat", "e_max",
                    "thr_prov", "thr_src", "sat_prov", "sat_src", "polarity"}
    bad_sub = []
    for lst in F.BAD_INPUTS.values():
        for ov in lst:
            for sub, kv in (ov.get("drs_override") or {}).items():
                if sub not in R.MED_DOSE_RESPONSES:
                    bad_sub.append(f"{sub} (no such DoseResponse)")
                for kk in kv:
                    if kk not in valid_fields:
                        bad_sub.append(f"{sub}.{kk} (no such field)")
    if bad_sub:
        print(f"  !! a bad input targets a non-existent dose-response / field: {bad_sub}")
        rc = 2
    else:
        print("  drs_override targets: all resolve to real DoseResponse fields")
    print("-" * 78)
    print(f"  coverage rc={rc}  (0=full / 1=uncovered or empty-fed knob / 2=fact without bad "
          f"input, or count below floor)")
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def selftest() -> int:
    print()
    print("#" * 78)
    print("# SELFTEST -- each fact's own named bad inputs (EVERY one must go red)")
    print("#" * 78)
    print()
    _denominators()
    rc_control = run_suite(R.MedParams(), "control (good params)", verbose=False)
    print(f"  control rc={rc_control} (expect 0)")
    rc_cov = check_coverage()
    print()
    print("-" * 78)
    print("PER-FACT NEGATIVE CONTROL  (every injection below must go red)")
    print("-" * 78)
    missing = []
    for fid in sorted(F.BAD_INPUTS):
        fn = F.FACT_ID.get(fid)
        if fn is None:
            print(f"  {fid}: NO SUCH FACT -> RED (as required)")
            missing.append(fid)
            continue
        for override in F.BAD_INPUTS[fid]:
            try:
                bad = F.apply_override(R.MedParams(), override)
                r = fn(bad)
            except Exception as exc:                          # noqa: BLE001
                r = F.FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                                 f"uncaught: {exc!r}")
            ok = r.status in RED
            print(f"  {fid}: {override} -> status={r.status:5s} "
                  f"{'RED (as required)' if ok else 'GREEN (!!)'}")
            if not ok:
                missing.append(fid)
    print("-" * 78)
    print("DOUBLE-SIDED CONTROL -- the three conditions per fact "
          "(can go red / stays green under an irrelevant feed / the feed is real)")
    print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
          f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9} {'ok':>6}")
    ctl = F.control_audit(R.MedParams())
    for c in ctl:
        print(f"  {c.id:<4} {c.bad_input_count:>3} {c.reddened_count:>3} {c.fail_count:>4} "
              f"{c.noop_count:>4} {c.noop_green_count:>5} {str(c.reddened):>8} "
              f"{str(c.noop_ok):>7} {str(c.perturbation_real):>9} {str(c.ok):>6}"
              + (f"   {c.note}" if c.note else ""))
    not_ok = [c.id for c in ctl if not c.ok]
    print("-" * 78)
    print(f"  control rc={rc_control} (expect 0) ; coverage rc={rc_cov} (expect 0)")
    if missing or rc_control != 0 or rc_cov != 0 or not_ok:
        print(f"  SELFTEST: FAILED -- facts that did not clear the two-sided control: {not_ok}; "
              "not fed == not proven, NOT 'proven able to fail'.")
        return 2
    print(f"  SELFTEST: OK -- all {len(F.FACTS)} facts clear the TWO-SIDED control (red under "
          "their bad input, green under an irrelevant perturbation, and that perturbation really "
          "moved another quantity).")
    print(f"  denominators: facts={len(F.FACTS)} (floor {FACTS_FLOOR}) | "
          f"VOCAB={len(R.MED_VOCAB)} entries / {len(R.VOCAB_REQUIRED_GROUPS)} groups "
          f"(floor {GROUPS_FLOOR}) | bad inputs={sum(len(v) for v in F.BAD_INPUTS.values())} | "
          f"irrelevant perturbations={sum(len(v) for v in F.NOOP_INPUTS.values())}")
    return 0


# ----------------------------------------------------------------------
# LAYER 3: negative control of the negative control.
#   Layer 2 proved "bad input => red".  But a harness that UNCONDITIONALLY prints RED also
#   passes layer 2.  Here each fact is fed a perturbation irrelevant TO IT and must stay PASS.
#   If layer 2's red were automatic, this layer would go red on the spot.
# ----------------------------------------------------------------------
def meta_selftest() -> int:
    """Direction 2 + physical evidence: each fact's no-op perturbation must STAY green, and that
    perturbation must really move something (otherwise 'stays green' is bought with an empty
    feed, which is vacuously true and proves nothing)."""
    print()
    print("#" * 78)
    print("# META-SELFTEST -- direction 2: an irrelevant perturbation must STAY GREEN, and must "
          "be REAL")
    print("#" * 78)
    print()
    ctl = F.control_audit(R.MedParams())
    for c in ctl:
        tag = "GREEN (as required)" if c.noop_ok else "RED (!!) -- is the red automatic?"
        real = ("perturbation is real" if c.perturbation_real
                else "EMPTY FEED: this perturbation moved nothing => this layer's green is "
                     "vacuously true")
        print(f"  {c.id}: noop_count={c.noop_count} noop_green={c.noop_green_count} -> "
              f"{tag}   [{real}; witness={c.witness or '-'}]")
    print("-" * 78)
    bad = [c.id for c in ctl if not c.noop_ok]
    fake = [c.id for c in ctl if not c.perturbation_real]
    if bad:
        print(f"  META-SELFTEST: FAILED -- {bad} also went red under an IRRELEVANT perturbation "
              "=> the red may be automatic and the selftest conclusion cannot be trusted.")
        return 2
    if fake:
        print(f"  META-SELFTEST: FAILED -- the no-op for {fake} moved NOTHING (equivalent to an "
              "empty feed) => 'stays green' is vacuously true and proves nothing.")
        return 2
    print(f"  META-SELFTEST: OK -- {len(ctl)}/{len(F.FACTS)} facts each have >=1 irrelevant "
          "perturbation, all stay PASS, and every perturbation really moved at least one OTHER "
          "fact => layer 2's red is INPUT-DRIVEN, not unconditionally printed by the harness.")
    return 0


# ----------------------------------------------------------------------
def main(argv) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--meta" in argv:
        return meta_selftest()
    if "--laws" in argv:
        return run_laws(R.MedParams())
    if "--coverage" in argv:
        return check_coverage()
    # default = the working run: facts + laws
    return run_suite(R.MedParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
