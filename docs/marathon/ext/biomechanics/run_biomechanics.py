"""
run_biomechanics.py -- D4 biomechanics / gait: the entry point (same shape as
ext/recovery/run_recovery.py, which is the template).

USAGE
    python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py
    python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py --selftest
    python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py --lawselftest
    python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py --meta
    python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py --laws

EXIT CODES
    0 : every fact PASS, no SKIP/ERROR, every operator law holds
    1 : at least one fact FAIL (or its law FAIL), or a double-sided control failed
    2 : at least one SKIP/ERROR ("did not run" is NOT "passed"), or the self-test
        contract was violated

THREE-LAYER SELF-TEST (lesson 10, "the negative control of the negative control"):
    layer 1 control      : good params      => all green   (proves it CAN be green)
    layer 2 selftest     : named bad input  => must go red (proves it CAN go red)
    layer 3 meta-selftest: irrelevant pert. => must stay green (proves layer 2's red
        is not automatic).  Without layer 3, a harness that always prints RED would
        pass layer 2.
    layer 2 also covers the OPERATOR LAWS (L1..L15): each law has a named bad input
        (a model input, or a mutation of the model's own code path) and must go red
        under it -- see --lawselftest.

DENOMINATORS: every line that counts prints its denominator next to the count, so a
gate that collapses cannot report itself as green.
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import facts_biomechanics as F      # noqa: E402
import model_biomechanics as R      # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}

# Counting floors (lesson 13 / work-style-counting-guard-must-assert-its-floor).
# The fact and law counts are DESIGN quantities -- they do not drift downward as work
# proceeds -- so a fixed floor is safe here and is asserted on every path that prints
# them: a counting gate with no floor stays green after collapsing to 1, and a gate
# whose denominator is itself the count (`17/17`) stays green after collapsing to 16/16.
# BOTH VALUES ARE THE CURRENT MEASURED COUNTS (2026-10-16), not targets.
FACTS_FLOOR = 17
LAWS_FLOOR = 15


# ----------------------------------------------------------------------
def print_registry() -> None:
    """The name census: what the pack claims to know, with its denominators."""
    kc = R.kind_counts()
    gc = R.group_counts()
    pc = R.prov_counts()
    print("=" * 78)
    print("VOCABULARY -- D4 biomechanics / gait (the name census)")
    print("=" * 78)
    print(f"  total symbols      : {len(R.BIOMECH_VOCAB)}")
    print(f"  by kind            : " + " ".join(f"{k}={v}" for k, v in sorted(kc.items())))
    print(f"  by provenance      : " + " ".join(f"{k}={v}" for k, v in sorted(pc.items())))
    print(f"  by group ({len(gc)}/{len(R.VOCAB_REQUIRED_GROUPS)} required groups): "
          + " ".join(f"{k}={v}" for k, v in sorted(gc.items())))
    missing_groups = [g for g in R.VOCAB_REQUIRED_GROUPS if gc.get(g, 0) == 0]
    print(f"  controls (CTRL)    : {len(R.CTRL_VOCAB)} -> "
          f"{','.join(v.sym for v in R.CTRL_VOCAB)}")
    print(f"  observations (OBS) : {len(R.OBS_VOCAB)} (of which proxies: "
          f"{len(R.PROXY_VOCAB)})")
    print(f"  proxies missing err_mode: {R.proxies_missing_err_mode()} "
          f"(denominator {len(R.PROXY_VOCAB)} proxies)")
    print(f"  controls with NO first-hand effect size: "
          f"{R.no_effect_size_controls()} of {len(R.CTRL_VOCAB)}")
    print(f"  controls with NO determined sign        : "
          f"{R.no_signed_effect_controls()} of {len(R.CTRL_VOCAB)}")
    print(f"  missing required groups (must be [])    : {missing_groups}")
    print(f"  free inputs at the reference point      : "
          f"{R.free_inputs(R.BiomechParams())}")
    print("=" * 78)


# ----------------------------------------------------------------------
def run_laws(p: R.BiomechParams, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("OPERATOR LAWS -- OMEGA_CAD / OMEGA_FS / OMEGA_RT laws and identities")
        print("=" * 78)
    try:
        laws = R.check_operator_laws(p=p)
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
        print(f"{len(laws) - n_bad}/{len(laws)} laws PASS   (denominator = {len(laws)} laws "
              f"; floor {LAWS_FLOOR})")
    if len(laws) < LAWS_FLOOR:
        print(f"  !! law count {len(laws)} < floor {LAWS_FLOOR} -- a law was silently "
              f"dropped from check_operator_laws, so '{len(laws)}/{len(laws)} laws PASS' "
              f"is a count over a shrunken set, NOT a pass")
        return 2
    return 1 if n_bad else 0


# ----------------------------------------------------------------------
def run_suite(p: R.BiomechParams, label: str, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print(f"MARATHON D4 BIOMECHANICS / GAIT -- fact reproduction [{label}]")
        print("=" * 78)
        b = p.base
        print(f"params: v_ref={p.v_ref_m_per_min:.0f} m/min cad0={p.cad0:.0f} "
              f"gct0={p.gct0_s:.3f} s DF0={p.df0():.4f} df_exp={p.df_exp} "
              f"p_stiff={p.p_stiff:.4f} floor={p.floor():.3f} BW/s valr0={p.valr0_bw_s} "
              f"au_per_km={p.au_per_km}")
        print(f"        (A3 read-only: tau1={b.tau1} tau2={b.tau2} "
              f"store={b.glycogen_store_g}g dmg_k={b.dmg_k} cap={b.dmg_capacity})")
        print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    ctl = {c.id: c for c in F.control_audit(p)}               # double-sided control
    n_ctl_bad = 0
    for fn in F.FACTS:
        try:
            r = fn(p)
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
    rc_floor = 2 if total < FACTS_FLOOR else 0
    if total < FACTS_FLOOR:
        print(f"  !! fact count {total} < floor {FACTS_FLOOR} -- a fact was silently "
              f"dropped from FACTS, so '{n_pass}/{total} facts PASS' is a count over a "
              f"shrunken set, NOT a pass")
    rc_laws = run_laws(p, verbose=verbose)
    if verbose:
        print("-" * 78)
        print("CONTROL TABLE -- each fact's double-sided negative control (FIELDS)")
        print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
              f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9}  witness")
        for fid in sorted(ctl, key=lambda x: int(x[1:])):
            c = ctl[fid]
            print(f"  {c.id:<4} {c.bad_input_count:>3} {c.reddened_count:>3} "
                  f"{c.fail_count:>4} {c.noop_count:>4} {c.noop_green_count:>5} "
                  f"{str(c.reddened):>8} {str(c.noop_ok):>7} "
                  f"{str(c.perturbation_real):>9}  {c.witness}")
        print(f"  facts passing all three conditions: "
              f"{sum(1 for c in ctl.values() if c.ok)}/{len(ctl)}"
              f"  (not passing = "
              f"{sorted(k for k, c in ctl.items() if not c.ok)})")
        print("  legend: 'reddened=False' in this column = NOT a pass (a criterion that "
              "cannot go red has no discriminating power).  This line is a LEGEND, not a "
              "verdict; the verdict is the 'facts PASS' line below.")
        print("-" * 78)
        tier_counts: dict = {}
        for fn in F.FACTS:
            t = fn(p).tier
            tier_counts[t] = tier_counts.get(t, 0) + 1
        print(f"{n_pass}/{total} facts PASS   (fail={n_fail} skip={n_skip} error={n_error})"
              f"   [denominator = {total} facts ; floor {FACTS_FLOOR}]")
        print("  by tier: " + " ".join(f"{k}={v}" for k, v in sorted(tier_counts.items())))
        print(f"operator laws rc={rc_laws}")
        print("=" * 78)
    if n_skip or n_error or rc_laws == 2 or rc_floor == 2:
        return 2
    if n_ctl_bad:                      # a fact whose double-sided control failed is
        return 1                       # NOT self-verified
    return 1 if (n_fail or rc_laws == 1) else 0


# ----------------------------------------------------------------------
def check_coverage() -> int:
    """Counting gates (lessons 10 / 13 / 23): the fed-target surface must cover
    EVERY tunable constant.

    (1) every fact must have >= 1 named bad input -- otherwise it is an assertion
        that was never shown to be able to go red;
    (2) every knob of BiomechParams (excluding `base`, whose knobs belong to A3's
        own F1..F10) must be moved by at least one bad input -- otherwise it is an
        unfalsifiable constant written into a deliverable that reads as sourced;
    (3) every key used in BAD_INPUTS / NOOP_INPUTS must resolve to a REAL field --
        a key that resolves to nothing is a fed target that feeds nothing.
    """
    print("=" * 78)
    print("COVERAGE -- is the fed-target surface complete?")
    print("=" * 78)
    rc = 0
    ids = [fn(R.BiomechParams()).id for fn in F.FACTS]
    no_bad = [i for i in ids if i not in F.BAD_INPUTS]
    print(f"  facts               : {len(ids)}  (floor {FACTS_FLOOR})")
    print(f"  facts with bad input: {len(F.BAD_INPUTS)}/{len(ids)}")
    if len(ids) < FACTS_FLOOR:
        print(f"  !! fact count {len(ids)} < floor {FACTS_FLOOR} -- a fact was silently "
              f"dropped from FACTS, so every 'N/N' line below counts a shrunken set")
        rc = 2
    if no_bad:
        print(f"  !! facts with NO named bad input: {no_bad}  => never shown to redden")
        rc = 2
    knobs = [f for f in R.BiomechParams.__dataclass_fields__ if f != "base"]
    base_knobs = set(R.M.Params.__dataclass_fields__)
    touched = set()
    for lst in list(F.BAD_INPUTS.values()) + list(F.NOOP_INPUTS.values()):
        for ov in lst:
            touched.update(ov.keys())
    uncovered = [k for k in knobs if k not in touched]
    print(f"  BiomechParams knobs : {len(knobs)}")
    print(f"  knobs exercised     : {len([k for k in knobs if k in touched])}/{len(knobs)}"
          f" -> {sorted(k for k in knobs if k in touched)}")
    if uncovered:
        print(f"  !! knobs no bad input moves (= unfalsifiable constants): {uncovered}")
        print(f"     of which belong to M.Params (A3's domain): "
              f"{sorted(set(uncovered) & base_knobs)}")
        rc = max(rc, 1)
    # (3) every fed key must resolve
    bad_keys = []
    for fid, lst in list(F.BAD_INPUTS.items()) + list(F.NOOP_INPUTS.items()):
        for ov in lst:
            for k in ov:
                if k not in knobs and k not in base_knobs:
                    bad_keys.append(f"{fid}:{k}")
    if bad_keys:
        print(f"  !! fed keys that resolve to NOTHING: {bad_keys}")
        rc = 2
    else:
        n_keys = sum(len(ov) for lst in F.BAD_INPUTS.values() for ov in lst)
        print(f"  fed keys: all {n_keys} bad-input keys resolve to real fields")
    # (4) every fact must have an irrelevant perturbation as well
    no_noop = [i for i in ids if i not in F.NOOP_INPUTS]
    if no_noop:
        print(f"  !! facts with NO irrelevant perturbation: {no_noop}")
        rc = 2
    print("-" * 78)
    print(f"  coverage rc={rc}  (0=full / 1=uncovered knobs / 2=fact without a bad input "
          f"or a dangling fed key)")
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def selftest() -> int:
    print()
    print("#" * 78)
    print("# SELFTEST -- every fact's own named bad inputs (each MUST go red)")
    print("#" * 78)
    print()
    rc_control = run_suite(R.BiomechParams(), "control (good params)", verbose=False)
    print(f"  control rc={rc_control} (expect 0)")
    rc_cov = check_coverage()
    print()
    print("-" * 78)
    print("PER-FACT NEGATIVE CONTROL  (every injection below must go red)")
    print("-" * 78)
    missing = []
    n_inj = 0
    for fid in sorted(F.BAD_INPUTS, key=lambda x: int(x[1:])):
        fn = F.FACT_ID.get(fid)
        if fn is None:
            print(f"  {fid}: NO SUCH FACT -> RED (as required)")
            missing.append(fid)
            continue
        for override in F.BAD_INPUTS[fid]:
            n_inj += 1
            try:
                bad = F.apply_override(R.BiomechParams(), override)
            except KeyError as exc:
                # a fed key that resolves to NOTHING is not a red: the fact never ran.
                print(f"  {fid}: {override} -> FED KEY DID NOT RESOLVE ({exc}) "
                      f"-- NOT a red")
                missing.append(fid)
                continue
            try:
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
    print(f"  injections run: {n_inj} over {len(F.BAD_INPUTS)} facts")
    print("DOUBLE-SIDED CONTROL -- three conditions per fact (can redden / stays green "
          "under an irrelevant perturbation / that perturbation is real)")
    print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
          f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9} {'ok':>6}")
    ctl = F.control_audit(R.BiomechParams())
    for c in ctl:
        print(f"  {c.id:<4} {c.bad_input_count:>3} {c.reddened_count:>3} {c.fail_count:>4} "
              f"{c.noop_count:>4} {c.noop_green_count:>5} {str(c.reddened):>8} "
              f"{str(c.noop_ok):>7} {str(c.perturbation_real):>9} {str(c.ok):>6}"
              + (f"   {c.note}" if c.note else ""))
    not_ok = [c.id for c in ctl if not c.ok]
    print("-" * 78)
    print(f"  control rc={rc_control} (expect 0) ; coverage rc={rc_cov} (expect 0)")
    if missing or rc_control != 0 or rc_cov != 0 or not_ok:
        print(f"  SELFTEST: FAILED -- facts failing the double-sided control: {not_ok} ; "
              f"facts whose bad input did NOT redden: {sorted(set(missing))}. "
              "Fed-not == not-proven, and it is NOT 'proven able to fail'.")
        return 2
    print(f"  SELFTEST: OK -- all {len(F.FACTS)} facts pass the DOUBLE-SIDED control "
          f"(each reddens under its named bad input, stays green under an irrelevant "
          f"perturbation, and that perturbation demonstrably moved another fact).")
    return 0


# ----------------------------------------------------------------------
# Third layer: the negative control of the negative control.
#   Layer 2 showed "bad input => red".  But a harness that unconditionally prints
#   RED would pass layer 2 as well.  Here each fact gets a perturbation that is
#   IRRELEVANT TO IT and must STAY PASS.
# ----------------------------------------------------------------------
def meta_selftest() -> int:
    print()
    print("#" * 78)
    print("# META-SELFTEST -- direction 2: an irrelevant perturbation must STAY green,")
    print("#                  and the perturbation must be REAL")
    print("#" * 78)
    print()
    ctl = F.control_audit(R.BiomechParams())
    for c in ctl:
        tag = "GREEN (as required)" if c.noop_ok else "RED (!!) -- is the red automatic?"
        real = ("perturbation is real" if c.perturbation_real
                else "EMPTY FEED: this perturbation moved NOTHING => this layer's green "
                     "is vacuously true")
        print(f"  {c.id}: noop_count={c.noop_count} noop_green={c.noop_green_count} -> "
              f"{tag}   [{real}; witness={c.witness or '-'}]")
    print("-" * 78)
    bad = [c.id for c in ctl if not c.noop_ok]
    fake = [c.id for c in ctl if not c.perturbation_real]
    if bad:
        print(f"  META-SELFTEST: FAILED -- {bad} also went RED under an IRRELEVANT "
              "perturbation => the red may be automatic and layer 2 is not trustworthy.")
        return 2
    if fake:
        print(f"  META-SELFTEST: FAILED -- {fake} no-op perturbation moved NOTHING "
              "(== an empty feed) => that 'stays green' claim is vacuously true and "
              "proves nothing.")
        return 2
    print(f"  META-SELFTEST: OK -- all {len(ctl)}/{len(F.FACTS)} facts have >= 1 "
          "irrelevant perturbation, all stay PASS, and every perturbation really moved "
          "at least one OTHER fact => layer 2's red is input-driven, not printed.")
    return 0


# ----------------------------------------------------------------------
# LAW COVERAGE -- the fed-target surface of the LAW layer (lesson 23: a predicate
#   you wrote must be applied everywhere it belongs; lesson 10: the denominator
#   must be printed).
# ----------------------------------------------------------------------
def check_law_coverage() -> int:
    rc = 0
    laws = [R._law_id(r.law) for r in R.check_operator_laws(R.BiomechParams())]
    print("=" * 78)
    print("LAW COVERAGE -- is the fed-target surface of the law layer complete?")
    print("=" * 78)
    print(f"  operator laws        : {len(laws)}  (floor {LAWS_FLOOR})")
    if len(laws) < LAWS_FLOOR:
        print(f"  !! law count {len(laws)} < floor {LAWS_FLOOR} -- a law was silently "
              f"dropped, so every '{len(laws)}/{len(laws)}'-style line below counts a "
              f"shrunken set")
        rc = 2
    have = [k for k in laws if R.LAW_BAD_INPUTS.get(k)]
    print(f"  laws with bad input  : {len(have)}/{len(laws)}")
    if len(have) != len(laws):
        print(f"  !! laws with NO named bad input: {[k for k in laws if k not in have]}")
        rc = 2
    extra = [k for k in R.LAW_BAD_INPUTS if k not in laws]
    if extra:
        print(f"  !! bad inputs aimed at NON-EXISTENT laws: {extra}")
        rc = 2
    # every patch must name a real module-level attribute; every params key must resolve
    dangling, unresolved = [], []
    n_bad = 0
    for law, lst in R.LAW_BAD_INPUTS.items():
        for bad in lst:
            n_bad += 1
            if "patch" in bad:
                attr = bad["patch"][0]
                if attr not in vars(R):
                    dangling.append(f"{law}:{attr}")
            elif "params" in bad:
                try:
                    R.apply_params_override(R.BiomechParams(), bad["params"])
                except KeyError as exc:
                    unresolved.append(f"{law}:{exc}")
            else:
                unresolved.append(f"{law}: neither 'params' nor 'patch'")
    if dangling:
        print(f"  !! patches aimed at names that do not exist: {dangling}")
        rc = 2
    if unresolved:
        print(f"  !! params keys that resolve to NOTHING: {unresolved}")
        rc = 2
    if not dangling and not unresolved:
        print(f"  fed keys: all {n_bad} law bad inputs resolve (params fields or module "
              f"names)")
    print("-" * 78)
    print(f"  law coverage rc={rc}  (0=full / 2=law without a bad input or a dangling "
          f"feed)")
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def law_selftest() -> int:
    print()
    print("#" * 78)
    print("# LAW SELFTEST -- every OPERATOR LAW must be able to go RED (lesson 10)")
    print("#   'it ran and returned True' is not evidence that the assertion was checked;")
    print("#   a law that no input can redden has no discriminating power.")
    print("#" * 78)
    print()
    rc_cov = check_law_coverage()
    print()
    print("-" * 78)
    print("PER-LAW NEGATIVE CONTROL  (each law must go RED under its own bad input)")
    print("-" * 78)
    recs = R.law_control_audit(R.BiomechParams())
    print(f"  {'law':<4} {'bad':>3} {'red':>3} {'err':>3} {'isolated':>8} "
          f"{'reddened':>8}  others also moved")
    print("  legend: 'reddened=False' in this column = NOT a pass (a law that no input "
          "can redden has no discriminating power).  This line is a LEGEND, not a "
          "verdict; the verdict is the 'LAW SELFTEST:' line at the end.")
    # The two states, side by side.  Both the GOOD and the BAD-INPUT detail lines are
    # printed because a witness read on its own is a MUTATED-state number and reads
    # like a statement about the model (2026-10-16: L8's witness 2.1682 / band False is
    # the bad-input state; the model's own value is 0.2710 / True).
    good = {R._law_id(r.law): r.detail for r in R.check_operator_laws(R.BiomechParams())}
    for c in recs:
        print(f"  {c.law:<4} {c.bad_input_count:>3} {c.reddened_count:>3} {c.error_count:>3} "
              f"{c.isolated_count:>8} {str(c.reddened):>8}  {c.others_red or '-'}"
              + (f"   [{c.note}]" if c.note else ""))
        if c.law in good:
            print(f"        witness GOOD (the model's own numbers): {good[c.law]}")
        if c.witness:
            print(f"        witness BAD-INPUT state (must differ from GOOD): {c.witness}")
    not_red = [c.law for c in recs if not c.reddened]
    print("-" * 78)
    print(f"  control: the same run of {len(recs)} laws on good params = "
          f"{'all True' if not not_red else 'SOME RED (!)'}   "
          f"[denominator = {len(recs)} laws]")
    if not_red or rc_cov != 0 or len(recs) != len(R.LAW_BAD_INPUTS):
        print(f"  LAW SELFTEST: FAILED -- laws that did NOT redden: {not_red} "
              f"(reddened=False => NOT a pass: a law that cannot go red proves "
              f"nothing) ; law coverage rc={rc_cov}")
        return 2
    n_iso = sum(1 for c in recs if c.isolated_count >= 1)
    print(f"  LAW SELFTEST: OK -- all {len(recs)}/{len(recs)} laws go RED under their own "
          f"named bad input; {n_iso}/{len(recs)} are reddened by an input that moves that "
          f"law and no other.")
    return 0


# ----------------------------------------------------------------------
def main(argv) -> int:
    if "--selftest" in argv:
        rc_f = selftest()
        rc_l = law_selftest()
        return 0 if (rc_f == 0 and rc_l == 0) else max(rc_f, rc_l)
    if "--lawselftest" in argv:
        return law_selftest()
    if "--meta" in argv:
        return meta_selftest()
    if "--laws" in argv:
        return run_laws(R.BiomechParams())
    print_registry()
    return run_suite(R.BiomechParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
