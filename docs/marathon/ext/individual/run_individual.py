"""
run_individual.py -- D13 individual differences: entry point (same shape as
A3's sim/run_all.py and as ext/recovery/run_recovery.py).

Usage
    python -X utf8 docs/marathon/ext/individual/run_individual.py
    python -X utf8 docs/marathon/ext/individual/run_individual.py --selftest
    python -X utf8 docs/marathon/ext/individual/run_individual.py --meta
    python -X utf8 docs/marathon/ext/individual/run_individual.py --laws

Exit codes
    0 : every fact PASSes, NOTHING is SKIP/ERROR, and every operator law holds
    1 : at least one fact FAILs (or an operator law FAILs), or a fact failed its
        double-sided control (an unproven fact is not a passing fact)
    2 : at least one SKIP/ERROR ("did not run" is NOT "passed"), or a selftest
        contract was violated, or the coverage gate failed

Three selftest layers (guideline 10, "the negative control of the negative
control")
  layer 1 control      : good params            -> all green   (it CAN be green)
  layer 2 selftest     : each fact's NAMED bad input -> must go red (it CAN go red)
  layer 3 meta-selftest: each fact's IRRELEVANT perturbation -> must STAY green
                         (layer 2's red is not automatic)
  Without layer 3 a harness that unconditionally prints RED would pass layer 2.
"""
from __future__ import annotations

import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import facts_individual as F     # noqa: E402
import model_individual as R     # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}

# The fact count is a DESIGN quantity, not one that drifts downward as work
# proceeds, so a fixed floor is safe here and is ASSERTED.
#
# Why it is needed: the report line reads "N/N facts PASS" where N == len(FACTS).
# That N is a RELATIVE quantity.  A fact that silently stops being registered
# (a conditional that no longer fires) turns 19/19 into 18/18 -- which still
# reads as all-green, with no failure anywhere.  A counting gate without a floor
# stays green at 1.
#
# Scope: this catches SILENT deregistration only.  A construction failure raises,
# which exits rc=2 as "did not run" -- that path is already covered.
FACTS_FLOOR = 19


def _fact_sort_key(fid: str):
    """Numeric-aware ordering that survives suffixed ids such as 'I14b'.

    The template's int(x[1:]) raises on a suffix; a raised sort key inside the
    reporting path would be a crash in the one place whose job is to report.
    """
    m = re.match(r"^([A-Za-z]+)(\d+)([A-Za-z]*)$", fid)
    return (m.group(1), int(m.group(2)), m.group(3)) if m else (fid, 0, "")


# ----------------------------------------------------------------------
def run_laws(ip: R.IndParams, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("OPERATOR LAWS -- monotonicity and identities of the operator family")
        print("=" * 78)
    try:
        laws = R.check_operator_laws(params=ip.base)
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
def run_suite(ip: R.IndParams, label: str, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print(f"MARATHON D13 INDIVIDUAL DIFFERENCES -- fact reproduction [{label}]")
        print("=" * 78)
        b = ip.base
        print(f"params: store={b.glycogen_store_g}g "
              f"ox(M/F)={ip.ox_male_g_per_min}/{ip.ox_female_g_per_min} g/min "
              f"tau2={ip.tau2_betw} sigma2={ip.sigma2_within} "
              f"panel_n={ip.panel_n} obs_n={ip.obs_n} "
              f"luteal_dt={ip.luteal_dt_ref}degC "
              f"masters_rate={ip.masters_decade_rate} phv={ip.phv_age_yr}y")
        print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    ctl = {c.id: c for c in F.control_audit(ip)}          # double-sided, field-level
    n_ctl_bad = 0
    for fn in F.FACTS:
        try:
            r = fn(ip)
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
            print(f"[{r.status:5s}] {r.id:<4s} {r.name}: "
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
    # Floor over BOTH registration surfaces, before anything is reported.
    # This module registers its facts twice -- FACTS (the list that is run) and
    # FACT_ID (the {id: builder} lookup).  A gate reading only one of them is not
    # fed by a deletion on the other, so "it went red" would hold by construction
    # rather than by the perturbation.
    n_reg = min(len(F.FACTS), len(F.FACT_ID))
    if min(n_reg, total) < FACTS_FLOOR:
        n_error += 1
        print(f"  !! fact registration {n_reg} / ran {total} < floor {FACTS_FLOOR} "
              f"(FACTS={len(F.FACTS)} FACT_ID={len(F.FACT_ID)}) -- a fact was "
              f"silently deregistered, and '{total}/{total} facts PASS' would "
              f"still have read as all-green")
    rc_laws = run_laws(ip, verbose=verbose)
    if verbose:
        print("-" * 78)
        print("CONTROL TABLE -- per-fact double-sided control (as FIELDS, not prose)")
        print(f"  {'id':<5} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
              f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9}  witness")
        for fid in sorted(ctl, key=_fact_sort_key):
            c = ctl[fid]
            print(f"  {c.id:<5} {c.bad_input_count:>3} {c.reddened_count:>3} "
                  f"{c.fail_count:>4} {c.noop_count:>4} {c.noop_green_count:>5} "
                  f"{str(c.reddened):>8} {str(c.noop_ok):>7} "
                  f"{str(c.perturbation_real):>9}  {c.witness}")
        print(f"  facts passing all three conditions: "
              f"{sum(1 for c in ctl.values() if c.ok)}/{len(ctl)}"
              f"  (not passing = {sorted(k for k, c in ctl.items() if not c.ok)})")
        print("    reddened=False => must NOT be reported as PASS "
              "(an assertion never shown to go red has no discriminating power)")
        print("-" * 78)
        print(f"{n_pass}/{total} facts PASS   (fail={n_fail} skip={n_skip} "
              f"error={n_error} ; floor={FACTS_FLOOR})")
        print(f"operator laws rc={rc_laws}")
        print("=" * 78)
    if n_skip or n_error or rc_laws == 2:
        return 2
    if n_ctl_bad:          # a fact that failed its double-sided control is UNPROVEN
        return 1
    return 1 if (n_fail or rc_laws == 1) else 0


# ----------------------------------------------------------------------
def check_coverage() -> int:
    """Two COUNTING gates (guideline 10 / 13 family): the feeding surface must
    cover every tunable constant.

    (1) Every fact needs >= 1 NAMED bad input -- otherwise it is an assertion
        never shown to be able to fail.
    (2) Every model knob in IndParams must be moved by some bad input --
        otherwise it is an unfalsifiable constant that still reads as sourced.
    """
    print("=" * 78)
    print("COVERAGE -- feeding-surface check")
    print("=" * 78)
    rc = 0
    ids = [fn(R.IndParams()).id for fn in F.FACTS]
    no_bad = [i for i in ids if i not in F.BAD_INPUTS]
    print(f"  facts               : {len(ids)}  (floor {FACTS_FLOOR})")
    print(f"  facts with bad input: {len(F.BAD_INPUTS)}/{len(ids)} -> "
          f"{','.join(sorted(F.BAD_INPUTS))}")
    if min(len(ids), len(F.FACT_ID)) < FACTS_FLOOR:
        print(f"  !! fact registration {len(ids)} (FACTS) / {len(F.FACT_ID)} "
              f"(FACT_ID) < floor {FACTS_FLOOR} -- a fact was silently "
              f"deregistered; the '{len(ids)}/{len(ids)} PASS' line is a "
              f"relative quantity and would still read as all-green")
        rc = 2
    if no_bad:
        print(f"  !! facts with no named bad input: {no_bad}  => never shown to "
              f"be able to fail")
        rc = 2
    knobs = [f for f in R.IndParams.__dataclass_fields__ if f != "base"]
    touched = set()
    for lst in F.BAD_INPUTS.values():
        for ov in lst:
            for k in ov:
                touched.add(k)
                if k == "drs_override":
                    for sub, kv in (ov[k] or {}).items():
                        for kk in kv:
                            touched.add(f"{sub}.{kk}")
    base_knobs = set(R.M.Params.__dataclass_fields__)
    uncovered = [k for k in knobs if k not in touched]
    print(f"  IndParams knobs     : {len(knobs)} -> {sorted(knobs)}")
    print(f"  knobs exercised     : {sorted(k for k in knobs if k in touched)}")
    if uncovered:
        print(f"  !! knobs no bad input ever moves (= unfalsifiable constants): "
              f"{uncovered}")
        print(f"    of which {sorted(set(uncovered) & set(base_knobs))} belong to "
              f"M.Params (A3's domain, covered by A3's own F1..F10)")
        rc = max(rc, 1)
    # drs_override sub-keys must land on DoseResponse fields that really exist.
    # NOTE: "direction" is in this list because this package's DoseResponse has
    # that field and the recovery template's does not -- a missing entry would
    # make a legitimate feeding key look like a typo, i.e. the gate would report
    # a false contract violation.
    valid_fields = {"key", "channel", "dose_unit", "d_min", "d_sat", "e_max",
                    "thr_prov", "thr_src", "sat_prov", "sat_src", "polarity",
                    "direction"}
    bad_sub = []
    for lst in F.BAD_INPUTS.values():
        for ov in lst:
            for sub, kv in (ov.get("drs_override") or {}).items():
                if sub not in R.DOSE_RESPONSES:
                    bad_sub.append(f"{sub} (no such DoseResponse)")
                for kk in kv:
                    if kk not in valid_fields:
                        bad_sub.append(f"{sub}.{kk} (no such field)")
    if bad_sub:
        print(f"  !! bad input targets a nonexistent dose-response/field: {bad_sub}")
        rc = 2
    else:
        print(f"  drs_override targets: all resolve to real DoseResponse fields")
    print("-" * 78)
    print(f"  coverage rc={rc}  (0=full / 1=uncovered knob / 2=a fact has no bad "
          f"input or a key points at nothing)")
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def selftest() -> int:
    print()
    print("#" * 78)
    print("# SELFTEST -- each fact's own NAMED bad input (every one must go red)")
    print("#" * 78)
    print()
    rc_control = run_suite(R.IndParams(), "control (good params)", verbose=False)
    print(f"  control rc={rc_control} (expect 0)")
    rc_cov = check_coverage()
    print()
    print("-" * 78)
    print("PER-FACT NEGATIVE CONTROL  (every injection below must go red)")
    print("-" * 78)
    missing = []
    for fid in sorted(F.BAD_INPUTS, key=_fact_sort_key):
        fn = F.FACT_ID.get(fid)
        if fn is None:
            print(f"  {fid}: NO SUCH FACT -> RED (as required)")
            missing.append(fid)
            continue
        for override in F.BAD_INPUTS[fid]:
            try:
                bad = F.apply_override(R.IndParams(), override)
                r = fn(bad)
            except Exception as exc:                          # noqa: BLE001
                r = F.FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-",
                                 "-", f"uncaught: {exc!r}")
            ok = r.status in RED
            print(f"  {fid}: {override} -> status={r.status:5s} "
                  f"{'RED (as required)' if ok else 'GREEN (!!)'}")
            if not ok:
                missing.append(fid)
    print("-" * 78)
    print("DOUBLE-SIDED CONTROL -- each fact's three conditions (can redden / stays "
          "green under an irrelevant perturbation / that perturbation is real)")
    print(f"  {'id':<5} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
          f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9} {'ok':>6}")
    ctl = F.control_audit(R.IndParams())
    for c in ctl:
        print(f"  {c.id:<5} {c.bad_input_count:>3} {c.reddened_count:>3} "
              f"{c.fail_count:>4} {c.noop_count:>4} {c.noop_green_count:>5} "
              f"{str(c.reddened):>8} {str(c.noop_ok):>7} "
              f"{str(c.perturbation_real):>9} {str(c.ok):>6}"
              + (f"   {c.note}" if c.note else ""))
    not_ok = [c.id for c in ctl if not c.ok]
    print("-" * 78)
    print(f"  control rc={rc_control} (expect 0) ; coverage rc={rc_cov} (expect 0)")
    if missing or rc_control != 0 or rc_cov != 0 or not_ok:
        print(f"  SELFTEST: FAILED -- facts that did not pass the double-sided "
              f"control: {not_ok}; not fed == not proven, NOT 'proven fallible'.")
        return 2
    print(f"  SELFTEST: OK -- all {len(F.FACTS)} facts pass the DOUBLE-SIDED control "
          "(red under their bad input, green under an irrelevant perturbation, and "
          "that perturbation really moved something else).")
    return 0


# ----------------------------------------------------------------------
# Layer 3: the negative control of the negative control.
#   Layer 2 proved "bad input => red".  A harness that unconditionally prints
#   RED passes layer 2.  Here each fact gets a perturbation IRRELEVANT to it
#   and must still PASS.  If layer 2's red were automatic, this layer reddens.
# ----------------------------------------------------------------------
def meta_selftest() -> int:
    print()
    print("#" * 78)
    print("# META-SELFTEST -- direction 2: an irrelevant perturbation must STAY "
          "green, and must be REAL")
    print("#" * 78)
    print()
    ctl = F.control_audit(R.IndParams())
    for c in ctl:
        tag = "GREEN (as required)" if c.noop_ok else "RED (!!) -- is the red automatic?"
        real = ("perturbation is real" if c.perturbation_real
                else "!! EMPTY FEED: this perturbation moved nothing => the green "
                     "here is vacuous")
        print(f"  {c.id}: noop_count={c.noop_count} "
              f"noop_green={c.noop_green_count} -> {tag}   "
              f"[{real}; witness={c.witness or '-'}]")
    print("-" * 78)
    bad = [c.id for c in ctl if not c.noop_ok]
    fake = [c.id for c in ctl if not c.perturbation_real]
    if bad:
        print(f"  META-SELFTEST: FAILED -- {bad} went red under an IRRELEVANT "
              "perturbation => the red may be automatic and the selftest "
              "conclusion is untrustworthy.")
        return 2
    if fake:
        print(f"  META-SELFTEST: FAILED -- {fake} have a no-op that moved NOTHING "
              "(= empty feed) => 'stays green' was vacuously true and proved "
              "nothing.")
        return 2
    print(f"  META-SELFTEST: OK -- {len(ctl)}/{len(F.FACTS)} facts each have >= 1 "
          "irrelevant perturbation, all stay PASS, and every perturbation really "
          "moved at least one OTHER fact => layer 2's red is input-driven, not "
          "printed unconditionally.")
    return 0


# ----------------------------------------------------------------------
def main(argv) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--meta" in argv:
        return meta_selftest()
    if "--laws" in argv:
        return run_laws(R.IndParams())
    return run_suite(R.IndParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
