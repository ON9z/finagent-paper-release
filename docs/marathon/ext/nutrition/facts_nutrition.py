"""
facts_nutrition.py -- D7 nutrition supplement completeness: falsifiable
assertions.

Each fact is `check(ip: NutParams) -> FactResult`, shaped like
    assert_fact(name, source, simulated, published, tolerance)

Status semantics (identical to A3's sim/facts.py, ext/recovery and D13):
    PASS  : the model's number and the published number agree within tolerance
    FAIL  : outside tolerance
    SKIP  : a known precondition is not met  (never silently becomes PASS)
    ERROR : a dependency is unavailable / raised  (never silently becomes PASS)
SKIP and ERROR both make the round non-green.  See run_nutrition.py.

Provenance tiers
    REPRO  : our output matches an INDEPENDENT published quantity
    CONFORM: the model obeys a published parameter/threshold (NOT a
             reproduction -- and when the parameter IS the published value the
             detail says so instead of dressing it as evidence)
    CALIB  : the published value is only a calibration anchor
    PRED   : a measurable prediction THIS model makes (no literature value --
             never disguised as one)
    LIMIT  : a quantified LIMITATION.  LIMIT rows are self-retiring: when
             someone supplies the missing mechanism they go RED, and their
             detail says so verbatim.  That is the design, not a fault.

TWO TRAPS THIS MODULE IS BUILT AROUND
  1. The dosing thresholds of a threshold kernel are the published values
     themselves, so "the knob equals the paper" proves only that the
     configured point has not drifted.  Every dose-response fact therefore
     also asserts an INTERPOLATED point between the two published knots --
     that is a shape claim the knob alone cannot satisfy.
  2. A published null report and "no trial" look identical in a table of
     effects.  They are separated here by the ledger's `basis`, and the
     count of each is asserted (fact n8), so the separation cannot decay
     into a single "no effect" bucket.

ASCII-only source (package hard constraint); the Chinese domain names for
every symbol are in README.md section 1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional

import model_nutrition as R


@dataclass
class FactResult:
    id: str
    name: str
    source: str
    tier: str
    status: str
    sim: str
    published: str
    tol: str
    detail: str
    self_retires_when: str = ""
    # ---- double-sided control, per fact, as FIELDS (not as prose) ----
    bad_input_count: int = 0
    reddened_count: int = 0
    fail_count: int = 0          # strongly red (status FAIL, not a layer ERROR)
    noop_count: int = 0
    noop_green_count: int = 0
    reddened: bool = True
    noop_ok: bool = True
    perturbation_real: bool = True
    witness: str = ""
    control_note: str = ""


def _ok(sid, name, source, tier, sim, pub, tol, detail, retires="") -> FactResult:
    return FactResult(sid, name, source, tier, "PASS", sim, pub, tol, detail,
                      retires)


def _bad(sid, name, source, tier, sim, pub, tol, detail, retires="") -> FactResult:
    return FactResult(sid, name, source, tier, "FAIL", sim, pub, tol, detail,
                      retires)


def _err(sid, name, source, tier, detail) -> FactResult:
    return FactResult(sid, name, source, tier, "ERROR", "-", "-", "-", detail)


def in_band(x: float, lo: float, hi: float) -> bool:
    return lo <= x <= hi


# ======================================================================
# Published constants.  These are EXPECTATIONS, never model inputs -- so they
# do NOT live in NutParams.  If they did, feeding a bad input would perturb the
# expectation and every red would be fake.  (apply_override only touches model
# inputs.)
# ======================================================================
PUB_NITRATE = ("Sports Med 2017 doi:10.1007/s40279-016-0617-7 (PMID 27600147) "
               "-- verbatim: time-trial ES -0.10 (95% CI -0.27 to 0.06, "
               "non-significant); time-to-exhaustion ES 0.33 (0.15 to 0.50, "
               "p<0.01); graded exercise test ES 0.25 (-0.06 to 0.56, "
               "non-significant); the conclusion 'less likely effective for "
               "time-trial performance'")
PUB_NITRATE_TT = (-0.10, -0.27, 0.06)
PUB_NITRATE_TTE = (0.33, 0.15, 0.50)
PUB_NITRATE_GXT = (0.25, -0.06, 0.56)
PUB_NITRATE_ONSET_G_DAY = 3.0       # declared (PRED) onset of the model's row
PUB_NITRATE_SAT_G_DAY = 6.0

PUB_BA = ("ISSN position stand 2015 doi:10.1186/s12970-015-0090-y "
          "(PMID 26175657) -- verbatim: the exercise-duration window is "
          "'1-4 min'; the protocol is '4-6 g/day' of beta-alanine for "
          "'2-4 weeks'; paraesthesia is the commonly reported side effect")
PUB_BA_WINDOW = (1.0, 4.0)
PUB_BA_PROTOCOL_DOSE = (4.0, 6.0)     # the stand's published RANGE, g/day
PUB_BA_PROTOCOL_WEEKS = (2.0, 4.0)    # the stand's published RANGE, weeks

PUB_BICARB = ("ISSN position stand 2021 doi:10.1186/s12970-021-00458-w "
              "(PMID 34503527) -- verbatim: the minimum effective dose is "
              "'0.2 g/kg'; the optimal dose is '0.3 g/kg'; 'ingestion of doses "
              ">=0.4 g/kg is associated with adverse effects'; a dose of "
              "'0.5 g/kg' is where 'the incidence of adverse effects' is "
              "clearly elevated; timing 60-180 min before exercise")
PUB_BICARB_MIN = 0.2
PUB_BICARB_OPT = 0.3
PUB_BICARB_ADVERSE_LO = 0.4
PUB_BICARB_ADVERSE_HI = 0.5

PUB_CREA = ("ISSN position stand 2017 doi:10.1186/s12970-017-0173-z "
            "(PMID 28615996) -- verbatim: 0.03 g/kg/day maintenance and "
            "0.3 g/kg/day loading; the performance benefit is for "
            "'high-intensity' efforts of roughly 0-3 min; body-mass gain is "
            "the commonly cited side effect (no interval read this round)")

PUB_IRON = ("J Sport Health Sci 2025 doi:10.1016/j.jshs.2024.101009 "
            "(PMID 39536912) -- verbatim: supplementation doses 16-100 mg/day "
            "for 36-126 days; endurance performance gain about 2-20%; "
            "VO2max gain about 6-15%; iron deficiency without anaemia is "
            "highly prevalent in female endurance athletes")
PUB_IRON_DOSE = (16.0, 100.0)
PUB_IRON_DAYS = (36.0, 126.0)
PUB_IRON_DOSE_MID = 50.0
PUB_IRON_DAYS_MID = 56.0
PUB_IRON_ID_FEMALE_PCT = 60.0

PUB_IRON_TIME = ("Peeling & McKay 2023 Curr Opin Clin Nutr Metab Care "
                 "doi:10.1097/MCO.0000000000000966 (PMID 37421382) -- "
                 "verbatim: 'a window of enhanced iron absorption ... 30 min "
                 "either side of exercise'; McCormick 2020 Sports Med "
                 "doi:10.1007/s40279-020-01360-2 (PMID 33057935) -- "
                 "post-exercise hepcidin peaks about 3-6 h later and "
                 "'reduced fractional iron absorption ... feedings provided 2 h "
                 "postexercise'")
PUB_IRON_TROUGH = (3.0, 6.0)
PUB_IRON_WINDOW_H = 0.5

PUB_VITD = ("Sports Med 2017 doi:10.1007/s40279-017-0749-4 (PMID 28577257) "
            "-- 13 RCTs / 532 athletes; verbatim: 25(OH)D mean difference "
            "15.2 ng/mL (10.7 to 19.7) at 3000 IU/day and 27.8 ng/mL (16.9 to "
            "38.8) at 5000 IU/day; 'none demonstrated a significant effect' on "
            "physical performance")
PUB_VITD_3000 = (3000.0, 15.2, 10.7, 19.7)
PUB_VITD_5000 = (5000.0, 27.8, 16.9, 38.8)

PUB_MG = ("Cochrane 2020 doi:10.1002/14651858.CD009402.pub3 (PMID 32956536) "
          "-- verbatim: 'We found no RCTs evaluating magnesium for "
          "exercise-associated muscle cramps'")
PUB_MG_N_TRIALS = 0

PUB_ANTOX = ("Sports Med 2020 doi:10.1007/s40279-019-01185-8 (PMID 31531769) "
             "and J Physiol 2025 doi:10.1113/JP288638 (PMID 40433923) -- "
             "verbatim: 'Vitamin treatment blunted the SIT-induced proteome "
             "adaptations' and the high-dose vitamin arm 'did not affect the "
             "training-induced improvement in maximal cycling performance' "
             "(vitamin C about 1 g/day, vitamin E about 235 mg/day)")
PUB_ANTOX_DOSE = (1.0, 2.0)
PUB_ANTOX_MID = 1.5
PUB_ANTOX_BELOW = 0.8

PUB_FAT = ("Burke 2017 J Physiol doi:10.1113/JP273230 (PMID 28012184) -- "
           "verbatim: the high-fat arm was manipulated to 78% of energy from "
           "fat AND below 50 g/day of carbohydrate; whole-body fat oxidation "
           "rose from 1.57 to 1.63 g/min; the race-pace oxygen cost was "
           "'maintained at pre-intervention levels' in the high-fat arm while "
           "the carbohydrate arms improved (HCHO 8.6 to 6.6%, PCHO 5.3%)")
PUB_FAT_PCT = 78.0
PUB_FAT_CHO_MAX_G = 50.0
PUB_FAT_MANIPULATED_MID = 85.0       # inside the 78-90 rising stretch

PUB_PROT = ("Areta 2013 J Physiol doi:10.1113/jphysiol.2012.244897 "
            "(PMID 23459753) -- 80 g of whey in three arms of equal total: "
            "8 x 10 g every 1.5 h, 4 x 20 g every 3 h, 2 x 40 g every 6 h; "
            "verbatim: the 4 x 20 g / 3 h arm gave the greatest myofibrillar "
            "protein synthesis (+31-48%); Moore 2009 Am J Clin Nutr "
            "doi:10.3945/ajcn.2008.26401 (PMID 19056590) -- ~20 g maximised "
            "MPS; Witard 2014 Am J Clin Nutr doi:10.3945/ajcn.112.055517 "
            "(PMID 24257722) -- 20 g gave +49% and 40 g gave +56%, i.e. the "
            "40 g point still rose")
PUB_PROT_TOTAL = 80.0
PUB_PROT_PER_DOSE = 20.0
PUB_PROT_INTERVAL = 3.0
PUB_PROT_MPS_20 = 49.0
PUB_PROT_MPS_40 = 56.0
PUB_PROT_ARMS = {"PULSE": (8, 10.0, 1.5), "INT": (4, 20.0, 3.0),
                 "BOLUS": (2, 40.0, 6.0)}

PUB_GUT = ("Scand J Med Sci Sports 2018 doi:10.1111/sms.12912 "
           "(PMID 28508559) -- verbatim: a two-week gut-training protocol "
           "with 90 g carbohydrate/h reduced gastrointestinal symptoms from "
           "13.0 to 6.0 (score) and increased the tolerated carbohydrate "
           "intake")
PUB_GUT_TRAINED_G_H = 90.0
PUB_GUT_WEEKS = 2.0
PUB_GUT_WEEKS_HALF = 1.0

PUB_EA = ("Appl Physiol Nutr Metab 2024 doi:10.1139/apnm-2023-0418 "
          "(PMID 38194640) -- verbatim: 'An EA below 30 kcal/kg fat free "
          "mass/day increased the chance of experiencing a menstrual "
          "disturbance by 50%.  However, menstrual disturbances were observed "
          "above and below that EA threshold.'")
PUB_EA_REF_KCAL = 30.0
PUB_EA_RISK_AT_REF = 1.50

PUB_A3_L3 = ("docs/marathon/A4-abstractions.md level L3 (thermodynamics: "
             "energy / free energy / substrate oxidation) -- the exogenous-"
             "carbohydrate axis lands on A3's substrate-oxidation state, and "
             "the test is whether that interface can carry an optimum")

PUB_A2_UNITBOX = ("docs/marathon/A2-ontology-units.md:206-212 -- the "
                  "CHO_ox_rate row's g/h label is self-contradictory: the same "
                  "paper's 84-minute depletion figure is consistent with "
                  "5.1 g/min (5.1 x 84 = 428.4 g, close to A3's 450 g store) "
                  "and inconsistent with 5.1 g/h (7.14 g, a 60x gap)")

TOL_STRICT = 1e-9

# The three vocabulary entries this package DECLARES as landing on A3 -- i.e.
# the names whose value exists in A3 and is reused rather than re-derived.
# Listing them here (rather than reading them back from the vocabulary) is what
# makes the declaration checkable in both directions: a new A3 landing appears
# in the model but not here => red.
PUB_A3_LANDINGS = ("GUT_TRAIN_DOSE", "A2_CHO_race", "A2_CHO_ox_rate")
PUB_VOCAB_GROUPS_FLOOR = 13      # the required groups; a floor, not a count of
#   entries -- entries may be added freely, groups may not be lost.


# ======================================================================
# N1 -- the nitrate effect is claimed per TASK TYPE                REPRO
# ======================================================================
def n1_nitrate_task_not_dose(ip: R.NutParams) -> FactResult:
    sid, name = "N1", "nitrate_effect_is_claimed_per_task_type"
    tier, src = "REPRO", PUB_NITRATE
    try:
        tt = R.nitrate_claimed(ip, "TT")
        tte = R.nitrate_claimed(ip, "TTE")
        gxt = R.nitrate_claimed(ip, "GXT")
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"claimed effects at require_sig={ip.require_sig}: TT={tt} TTE={tte} "
         f"GXT={gxt} ; published intervals TT {PUB_NITRATE_TT} TTE "
         f"{PUB_NITRATE_TTE} GXT {PUB_NITRATE_GXT}")
    if (abs(tt - 0.0) <= TOL_STRICT and abs(gxt - 0.0) <= TOL_STRICT
            and abs(tte - PUB_NITRATE_TTE[0]) <= TOL_STRICT):
        return _ok(sid, name, src, tier, f"TT={tt} TTE={tte} GXT={gxt}",
                   "TT -0.10 NS -> 0 ; TTE 0.33 -> 0.33 ; GXT 0.25 NS -> 0",
                   "an interval straddling zero is claimed as EXACTLY 0.0 and "
                   "the significant one keeps its point estimate",
                   s + "  ==> the axis is not 'nitrate works' or 'nitrate does "
                       "not work': TWO of the three published outcomes straddle "
                       "zero and are claimed as zero, and the one that does "
                       "not is kept.  A model keyed on the supplement rather "
                       "than on the outcome would have carried 0.33 into the "
                       "TT row as well.")
    return _bad(sid, name, src, tier, f"TT={tt} TTE={tte} GXT={gxt}",
                "0 / 0.33 / 0", "two zeros at the straddling intervals",
                s + "  ==> a nitrate row that is nonzero for TT or GXT is "
                    "claiming an effect the pooled interval does not support.")
    return _bad(sid, name, src, tier, f"TT={tt} TTE={tte} GXT={gxt}",
                "0 / 0.33 / 0", "two zeros", s)


# ======================================================================
# N2 -- the nitrate dose row's onset is DECLARED, not published    LIMIT
# ======================================================================
def n2_nitrate_onset_not_sourced(ip: R.NutParams) -> FactResult:
    sid, name = "N2", "nitrate_dose_onset_is_declared_not_published"
    tier, src = "LIMIT", PUB_NITRATE + " ; and the model's own row"
    retires = ("when a dose-ranging trial gives the minimum effective nitrate "
               "dose, mark the row LIT and this fact goes red -- that is the "
               "signal to rewrite it.  Until then the onset is a declared "
               "number wearing a dose-response.")
    try:
        dr = ip.drs()["nitrate_dose"]
        z = dr.e(PUB_NITRATE_ONSET_G_DAY)
        mid = dr.e((PUB_NITRATE_ONSET_G_DAY + PUB_NITRATE_SAT_G_DAY) / 2.0)
        full = dr.e(PUB_NITRATE_SAT_G_DAY)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"row ends d_min={dr.d_min} d_sat={dr.d_sat} provenance "
         f"thr={dr.thr_prov} sat={dr.sat_prov} ; e(3.0)={z} e(4.5)={mid} "
         f"e(6.0)={full} ; the source does not publish a minimum effective "
         f"nitrate dose")
    honest = (dr.thr_prov == "PRED" and "declared" in dr.thr_src.lower())
    if honest and z == 0.0 and mid == 0.5 and full == 1.0:
        return _ok(sid, name, src, tier,
                   f"prov {dr.thr_prov}/{dr.sat_prov}, e(4.5)={mid}",
                   "a declared onset must be labelled PRED and must interpolate",
                   "PRED provenance AND the interpolated midpoint is exactly "
                   "0.5 AND the published end is exactly 1.0",
                   s + "  ==> both halves are asserted.  A row that interpolates "
                       "smoothly but is labelled LIT has dressed a declared "
                       "number as literature; a row labelled honestly but whose "
                       "interior is a step has no dose-response at all, only two "
                       "constants.  The interpolated point is what the knob "
                       "cannot satisfy by construction.")
    return _bad(sid, name, src, tier,
                f"prov={dr.thr_prov} e(3.0)={z} e(4.5)={mid} e(6.0)={full}",
                "PRED and 0 / 0.5 / 1.0", "all four", s)


# ======================================================================
# N3 -- beta-alanine's effect lives in a BAND, and a marathon gets 0  REPRO
# ======================================================================
def n3_beta_alanine_band(ip: R.NutParams) -> FactResult:
    sid, name = "N3", "beta_alanine_effect_is_a_band_and_the_marathon_gets_zero"
    tier, src = "REPRO", PUB_BA
    try:
        w = ip.windows()["ba_task_window"]
        vals = {m: w.e(m) for m in (0.5, 1.0, 2.5, 4.0, 4.5, 30.0, 180.0)}
        eff_inside = R.ba_window_effect(2.5, ip)
        eff_marathon = R.ba_window_effect(180.0, ip)
        eff_short = R.ba_window_effect(0.5, ip)
        gate_ok = R.ba_dose_duration_ok(4.0, 4.0, ip)
        gate_low_dose = R.ba_dose_duration_ok(3.0, 4.0, ip)
        gate_shrunk = R.ba_dose_duration_ok(4.0, 1.0, ip)
        proto_dose = R.BA_PROTOCOL_G_DAY
        proto_weeks = R.BA_PROTOCOL_WEEKS
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    band_ok = (vals[0.5] == 0.0 and vals[30.0] == 0.0 and vals[180.0] == 0.0
               and vals[1.0] == 1.0 and vals[2.5] == 1.0 and vals[4.0] == 1.0
               and vals[4.5] == 0.0)
    gate = gate_ok and (not gate_low_dose) and (not gate_shrunk)
    dose_in = PUB_BA_PROTOCOL_DOSE[0] <= proto_dose <= PUB_BA_PROTOCOL_DOSE[1]
    weeks_in = in_band(proto_weeks, PUB_BA_PROTOCOL_WEEKS[0],
                       PUB_BA_PROTOCOL_WEEKS[1])
    s = (f"window ends {w.d_lo}-{w.d_hi} min ; e by duration "
         f"{ {k: v for k, v in vals.items()} } ; effect inside the band "
         f"{eff_inside} for a 0.5 min sprint {eff_short} and for a 180 min "
         f"marathon {eff_marathon} ; gate at 4 g/day x 4 wk={gate_ok} "
         f"at 3 g/day={gate_low_dose} at 1 wk={gate_shrunk} ; protocol "
         f"constants {proto_dose} g/day {proto_weeks} wk against the published "
         f"4-6 g/day 2-4 wk (in range: {dose_in}/{weeks_in})")
    if band_ok and gate and eff_inside > 0.0 and eff_marathon == 0.0 \
            and dose_in and weeks_in:
        return _ok(sid, name, src, tier,
                   f"in-band {eff_inside}, marathon {eff_marathon}, "
                   f"gate(4,4)={gate_ok}",
                   f"band {PUB_BA_WINDOW[0]}-{PUB_BA_WINDOW[1]} min, "
                   f"protocol {PUB_BA_PROTOCOL_DOSE} g/day x "
                   f"{PUB_BA_PROTOCOL_WEEKS} wk",
                   "zero outside the band on BOTH sides, full inside, and the "
                   "protocol constants inside the published ranges",
                   s + "  ==> the band is asserted on BOTH sides: a curve that "
                       "kept rising past 4 min would claim a marathon benefit "
                       "beta-alanine does not have, and a curve that was zero at "
                       "2.5 min would have deleted the axis.  NOTE the gate is a "
                       "range test, not an effect test: the kernel's e() is 0 "
                       "exactly AT its own threshold, so testing e(4.0) > 0 "
                       "would have declared the stand's own protocol "
                       "ineffective.")
    return _bad(sid, name, src, tier,
                f"band_ok={band_ok} gate={gate} in={eff_inside} "
                f"marathon={eff_marathon}",
                "zero outside, full inside, gate open at the protocol",
                "all clauses", s)


# ======================================================================
# N4 -- bicarbonate's published minimum and optimum, and its interior CONFORM
# ======================================================================
def n4_bicarb_min_and_optimum(ip: R.NutParams) -> FactResult:
    sid, name = "N4", "bicarb_published_minimum_and_optimum_are_reproduced"
    tier, src = "CONFORM", PUB_BICARB
    try:
        b = ip.drs()["bicarb_benefit"]
        vals = {d: b.e(d) for d in (0.15, 0.2, 0.25, 0.3, 0.5)}
        prov = (b.thr_prov, b.sat_prov)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"benefit by dose { {k: v for k, v in vals.items()} } g/kg ; row ends "
         f"{b.d_min}/{b.d_sat} provenance {prov}")
    if (vals[0.15] == 0.0 and vals[0.2] == 0.0
            and abs(vals[0.25] - 0.5) <= TOL_STRICT and vals[0.3] == 1.0
            and vals[0.5] == 1.0 and prov == ("LIT", "LIT")):
        return _ok(sid, name, src, tier,
                   f"e(0.2)=0 e(0.25)={vals[0.25]} e(0.3)=1",
                   f"minimum {PUB_BICARB_MIN}, optimum {PUB_BICARB_OPT}",
                   "nothing below the published minimum, half at the midpoint "
                   "between the two published knots, full at the optimum",
                   s + "  ==> the interior point is the load-bearing clause: the "
                       "two knots ARE the published numbers, so matching them "
                       "proves only that the configured points have not drifted.  "
                       "e(0.25) = exactly 0.5 is a shape claim about the "
                       "response between them.")
    return _bad(sid, name, src, tier, f"vals={vals} prov={prov}",
                "0 / 0 / 0.5 / 1 / 1 with both ends LIT", "all", s)


# ======================================================================
# N5 -- bicarbonate's tolerance is an UPPER bound (direction "down") CONFORM
# ======================================================================
def n5_bicarb_tolerance_upper_bound(ip: R.NutParams) -> FactResult:
    sid, name = "N5", "bicarb_tolerance_is_an_upper_bound"
    tier, src = "CONFORM", PUB_BICARB
    try:
        t = ip.drs()["bicarb_tolerance"]
        vals = {d: t.e(d) for d in (0.2, 0.3, 0.4, 0.5, 0.6)}
        cost_mid = R.bicarb_cost(0.4, ip)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"tolerance by dose { {k: v for k, v in vals.items()} } g/kg ; row "
         f"direction={t.direction} ends d_sat={t.d_sat} d_min={t.d_min} ; "
         f"bicarb_cost(0.4)={cost_mid} must be the complement 1-tolerance")
    if (vals[0.2] == 1.0 and vals[0.3] == 1.0
            and abs(vals[0.4] - 0.5) <= TOL_STRICT
            and vals[0.5] == 0.0 and vals[0.6] == 0.0
            and t.direction == "down" and t.polarity < 0
            and abs(cost_mid - 0.5) <= TOL_STRICT):
        return _ok(sid, name, src, tier,
                   f"tol(0.3)=1 tol(0.4)={vals[0.4]} tol(0.5)=0",
                   f"adverse effects from {PUB_BICARB_ADVERSE_LO} g/kg, fully "
                   f"lost at {PUB_BICARB_ADVERSE_HI} g/kg",
                   "full tolerance at and below the optimal dose, half at the "
                   "midpoint of the adverse band, zero at its upper end, and "
                   "direction=down with negative polarity",
                   s + "  ==> this row is where an UPPER bound has to be "
                       "expressible.  A dose-response shaped only as 'the more "
                       "the better' could not state 'above 0.4 g/kg tolerance "
                       "falls' at all, and the model would have had no way to "
                       "notice that its own optimum sits below a published "
                       "adverse threshold.")
    return _bad(sid, name, src, tier, f"vals={vals} dir={t.direction}",
                "1 / 1 / 0.5 / 0 / 0 with direction down", "all", s)


# ======================================================================
# N6 -- the optimum falls out of TWO published curves              REPRO
# ======================================================================
def n6_bicarb_optimum_from_two_curves(ip: R.NutParams) -> FactResult:
    sid, name = "N6", "bicarb_optimum_falls_out_of_two_independent_curves"
    tier, src = "REPRO", (PUB_BICARB + " -- the benefit curve and the adverse-"
                          "effect curve are published separately; the optimum "
                          "below is computed from where they meet, not read "
                          "off the paper")
    try:
        weights = (0.1, 0.2, 0.5, 1.0, 2.0)
        opts = {w: R.bicarb_optimal_dose(replace(ip, bicarb_cost_weight=w))
                for w in weights}
        flat = R.bicarb_optimal_is_flat_in_weight(ip)
        opt_ip = R.bicarb_optimal_dose(ip)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"argmax of benefit - w*cost over {weights}: {opts} ; the optimum at "
         f"the fact's own weight {ip.bicarb_cost_weight} is {opt_ip} ; "
         f"flat across a 10x weight change={flat}")
    if all(abs(o - PUB_BICARB_OPT) <= 1e-9 for o in opts.values()) and flat \
            and abs(opt_ip - PUB_BICARB_OPT) <= 1e-9:
        return _ok(sid, name, src, tier,
                   f"argmax={opt_ip} at weight {ip.bicarb_cost_weight}; "
                   f"flat over {min(weights)}..{max(weights)}",
                   f"published optimal dose {PUB_BICARB_OPT} g/kg, above the "
                   f"published minimum {PUB_BICARB_MIN} g/kg and below the "
                   f"published adverse bound {PUB_BICARB_ADVERSE_LO} g/kg",
                   "the computed optimum equals the published optimum for every "
                   "cost weight INCLUDING the fact's own, and that optimum sits "
                   "strictly between the published minimum and the published "
                   "adverse bound",
                   s + "  ==> this is the CONTRAST that makes fact N7 mean "
                       "something.  Two curves published independently -- one "
                       "for benefit, one for adverse effects -- put their "
                       "optimum exactly on the number a third source calls "
                       "optimal, with no tuning.  A weight cannot be chosen to "
                       "make this come out right: it comes out right for all of "
                       "them.  The fact's own weight is asserted the same way: a "
                       "model whose declared weight does not produce the "
                       "published optimum would be a model whose stated "
                       "calibration and stated answer disagree.  NOTE the "
                       "negative-weight feed is why the clause is EQUALITY and "
                       "not 'inside a band': a cost whose sign is flipped caps "
                       "out at the grid's upper end and would have passed a band "
                       "check while having an optimum the source does not "
                       "publish.")
    return _bad(sid, name, src, tier, f"opts={opts} flat={flat} opt_ip={opt_ip}",
                f"argmax {PUB_BICARB_OPT} for every weight including the fact's "
                f"own", "all weights equal the published optimum", s)


# ======================================================================
# N7 -- exogenous CHO: the optimum is NOT identifiable             PRED
# ======================================================================
def n7_cho_optimum_not_identifiable(ip: R.NutParams) -> FactResult:
    sid, name = "N7", "cho_optimum_is_not_identifiable_from_a3"
    tier, src = "PRED", PUB_A3_L3 + " ; " + PUB_BICARB
    try:
        sat = R.a3_cho_saturation_intake_g_h(ip)
        onset = ip.drs()["gut_cost_ceiling"].d_min
        weights = (0.1, 0.2, 0.25, 0.3, 0.5, 1.0)
        opts = {w: R.cho_optimal_intake_g_h(replace(ip, gut_cost_weight=w))
                for w in weights}
        opt_ip = R.cho_optimal_intake_g_h(ip)
        sens = R.cho_optimum_sensitivity_to_weight(ip)
        factor = sat / onset
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    at_kinks = all(o in (onset, sat) for o in opts.values())
    interior = any(onset < o < sat for o in opts.values())
    depends_on_w = len(set(opts.values())) >= 2
    s = (f"A3 saturates at {sat:.1f} g/h vs the declared GI cost onset "
         f"{onset:.1f} g/h (factor {factor:.2f}x) ; argmax over cost weight "
         f"{opts} ; the fact's own weight {ip.gut_cost_weight} gives {opt_ip} "
         f"; sensitivity to doubling the weight={sens:.1f} g/h")
    if (abs(factor - 2.0) <= 0.05 and at_kinks and not interior
            and depends_on_w and abs(opt_ip - onset) <= 1e-9):
        return _ok(sid, name, src, tier,
                   f"argmax {sorted(set(opts.values()))} -- only kinks, "
                   f"moves by {sens:.0f} g/h; at weight {ip.gut_cost_weight} "
                   f"the argmax is {opt_ip}",
                   "an identifiable optimum would be interior and would not "
                   "move when a declared weight moves",
                   "the argmax is always one of the two kinks, is never "
                   "interior, and moves when the cost weight changes",
                   s + "  ==> the falsifiable prediction, stated so it can "
                       "FAIL: if the optimum were identifiable from A3, "
                       "changing a declared weight would not move it.  It moves "
                       "by 90 g/h.  A3's availability is linear in intake with a "
                       "single ceiling at the oxidation rate (there is no gut "
                       "term anywhere in A3), and a linear benefit plus a cost "
                       "that starts at a declared onset can only produce a kink "
                       "-- never an interior maximum.  So the model's answer of "
                       "90 g/h is an artifact of WHERE THE ONSET WAS DECLARED, "
                       "not a result.  Contrast fact N6, where two published "
                       "curves meet at the published optimum for every weight.")
    return _bad(sid, name, src, tier,
                f"factor={factor:.2f} at_kinks={at_kinks} interior={interior} "
                f"depends={depends_on_w} opt={opt_ip}",
                "factor 2.0, only kinks, not interior, moves with the weight",
                "all clauses", s)


# ======================================================================
# N8 -- the claim discipline is applied at EVERY ledger site      CONFORM
# ======================================================================
def n8_claim_ledger_counts(ip: R.NutParams) -> FactResult:
    sid, name = "N8", "claim_discipline_applied_at_every_ledger_entry"
    tier, src = "CONFORM", ("structural over the package's own ledger, whose "
                            "entries carry the primary sources verbatim")
    try:
        cc = R.claim_counts()
        vals = {c.key: R.claim_value(c, ip.require_sig) for c in R.CLAIM_LEDGER}
        nan = [k for k, v in vals.items() if math.isnan(v)]
        zero = [k for k, v in vals.items()
                if v == 0.0 and not math.isnan(v)]
        straddling = [c.key for c in R.CLAIM_LEDGER
                      if c.basis == "ci" and c.lo <= 0.0 <= c.hi]
        must_zero = set(straddling) | {c.key for c in R.CLAIM_LEDGER
                                       if c.basis in ("null_report",
                                                      "no_trial")}
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"ledger={len(R.CLAIM_LEDGER)} bases={cc} ; zeroed={len(zero)} "
         f"(the discipline says {len(must_zero)}: {sorted(must_zero)}) ; "
         f"NaN={len(nan)} (direction_only={cc.get('direction_only', 0)}: "
         f"{nan}) ; require_sig={ip.require_sig}")
    if (set(zero) == must_zero and len(nan) == cc.get("direction_only", 0)
            and cc == {"ci": 5, "null_report": 2, "no_trial": 1,
                       "direction_only": 3}):
        return _ok(sid, name, src, tier,
                   f"{len(zero)} zeroed, {len(nan)} NaN, {len(R.CLAIM_LEDGER)} "
                   f"entries",
                   "every straddling interval and every null/no-trial entry is "
                   "zero; every direction-only entry is NaN",
                   "the zeroed set EQUALS the independently computed must-zero "
                   "set, and the NaN count equals the direction-only count",
                   s + "  ==> this is a count over the whole ledger, not a spot "
                       "check, and the must-zero set is computed from the "
                       "intervals rather than from the zeroes.  A direction-only "
                       "value is NaN on purpose: the sign was published and the "
                       "magnitude was not, so it can never be added into a total "
                       "by accident -- it disappears from sums instead of "
                       "contributing a fabricated number.")
    return _bad(sid, name, src, tier,
                f"zeroed={sorted(zero)} nan={nan} require_sig={ip.require_sig}",
                "the zeroed set equals the must-zero set", "exact set equality",
                s)


# ======================================================================
# N9 -- vitamin D moves the biomarker and not the outcome          REPRO
# ======================================================================
def n9_vitd_biomarker_vs_outcome(ip: R.NutParams) -> FactResult:
    sid, name = "N9", "vitamin_d_moves_the_biomarker_and_not_the_outcome"
    tier, src = "REPRO", PUB_VITD
    try:
        lo = R.vitd_amd_ng_ml(3000.0, ip)
        hi = R.vitd_amd_ng_ml(5000.0, ip)
        zero = R.vitd_amd_ng_ml(0.0, ip)
        held = R.vitd_amd_ng_ml(9000.0, ip)
        curve = {d: round(R.vitd_amd_ng_ml(d, ip), 4)
                 for d in (1000.0, 3000.0, 4000.0, 5000.0)}
        perf = R.vitd_performance_claim(ip)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    rising = all(curve[a] < curve[b] + 1e-12
                 for a, b in ((1000.0, 3000.0), (3000.0, 4000.0),
                              (4000.0, 5000.0)))
    s = (f"25(OH)D mean difference: 0 IU -> {zero} ; 3000 IU -> {lo} (published "
         f"{PUB_VITD_3000[1]}) ; 5000 IU -> {hi} (published {PUB_VITD_5000[1]}) "
         f"; 9000 IU -> {held} (held flat, NOT extrapolated) ; curve {curve} ; "
         f"performance claim={perf} ; the model's declared effect="
         f"{ip.vitd_perf_effect}")
    if (abs(lo - PUB_VITD_3000[1]) <= TOL_STRICT
            and abs(hi - PUB_VITD_5000[1]) <= TOL_STRICT
            and zero == 0.0 and abs(held - hi) <= TOL_STRICT and rising
            and perf == 0.0 and abs(ip.vitd_perf_effect - perf) <= TOL_STRICT):
        return _ok(sid, name, src, tier,
                   f"biomarker 0->{hi:.1f} ng/mL, performance claim {perf}",
                   f"{PUB_VITD_3000[1]} and {PUB_VITD_5000[1]} ng/mL; "
                   f"'none demonstrated a significant effect'",
                   "both published anchor points reproduced, the biomarker "
                   "rises, beyond the top anchor it is held flat, and the "
                   "declared performance effect equals the claimed one (zero)",
                   s + "  ==> TWO published quantities pointing opposite ways in "
                       "one source: the biomarker interval excludes zero at both "
                       "doses while the performance conclusion is a null.  The "
                       "clause that carries the weight is the last one -- a "
                       "declared effect that differs from what the evidence "
                       "supports reddens, so 'the trials found nothing but let us "
                       "assume a small effect anyway' cannot be smuggled in.  The "
                       "flat-above-5000 clause is the other: the source publishes "
                       "no slope above the top anchor, so the model holds it "
                       "rather than inventing one.")
    return _bad(sid, name, src, tier,
                f"lo={lo:.4f} hi={hi:.4f} held={held:.4f} perf={perf} "
                f"declared={ip.vitd_perf_effect}",
                f"{PUB_VITD_3000[1]} / {PUB_VITD_5000[1]} / 0.0 flat above",
                "all clauses", s)


# ======================================================================
# N10 -- magnesium: the absence is DOCUMENTED, not assumed         LIMIT
# ======================================================================
def n10_magnesium_absence(ip: R.NutParams) -> FactResult:
    sid, name = "N10", "magnesium_absence_is_documented_not_assumed"
    tier, src = "LIMIT", PUB_MG
    retires = ("when an RCT of magnesium for exercise-associated muscle cramps "
               "exists, this row must gain a real dose-response and go red.  "
               "The row exists so that 'there is no evidence' is a recorded "
               "finding with a citation, not a blank cell.")
    try:
        c = R.claim_by_key("magnesium_cramp")
        claimed = R.claim_value(c, ip.require_sig)
        mg_rows = [k for k in ip.drs()
                   if "magnesium" in k.lower() or k.startswith("mg_")]
        quoted = "no rcts" in c.note.lower()
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"ledger entry basis={c.basis} claimed={claimed} ; the source quotes "
         f"the absence verbatim={quoted} (note: {c.note[:60]}...) ; dose-"
         f"responses defined for magnesium={mg_rows} (none may exist) ; "
         f"mg_assume_effect={ip.mg_assume_effect}")
    if (c.basis == "no_trial" and claimed == 0.0 and not mg_rows and quoted
            and not ip.mg_assume_effect):
        return _ok(sid, name, src, tier,
                   f"basis={c.basis}, no dose-response, claimed=0.0",
                   "0 RCTs (Cochrane 2020), so 0.0 and no curve",
                   "the basis is 'no trial' (NOT a null report), the claim is "
                   "zero, no dose-response exists for it, and the model does not "
                   "assume one",
                   s + "  ==> 'no trial' and 'a trial found nothing' are "
                       "different facts about the world and are stored "
                       "differently; fact N8 counts both.  The mg_assume_effect "
                       "knob exists so that the alternative -- quietly giving "
                       "magnesium an effect anyway because runners take it -- is "
                       "expressible and therefore falsifiable.")
    return _bad(sid, name, src, tier,
                f"basis={c.basis} claimed={claimed} rows={mg_rows} "
                f"assume={ip.mg_assume_effect}",
                "no_trial, 0.0, no curve, no assumption", "all clauses", s)


# ======================================================================
# N11 -- protein distribution needs an INTERVAL, at a fixed total  REPRO
# ======================================================================
def n11_protein_distribution(ip: R.NutParams) -> FactResult:
    sid, name = "N11", "protein_distribution_needs_a_three_hour_interval"
    tier, src = "REPRO", PUB_PROT
    try:
        arms = R.prot_arms(ip)
        three = ((8, 10.0), (4, 20.0), (2, 40.0))
        fixed_total = len({n * g for n, g in three}) == 1
        totals = sorted({n * g for n, g in three})
        int_first = arms["INT"] > arms["PULSE"]
        int_bolus = arms["INT"] > arms["BOLUS"]
        ref_arm = R.prot_distribution_score(ip.prot_ref_per_dose,
                                            ip.prot_ref_interval, ip)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"distribution scores { {k: round(v, 4) for k, v in arms.items()} } "
         f"for arms {PUB_PROT_ARMS} ; the three arms' totals are 8x10 = 4x20 = "
         f"2x40 = {totals} g and the model's declared total is "
         f"{ip.prot_total_g} g (fixed total={fixed_total}) ; "
         f"INT beats PULSE={int_first} INT beats BOLUS={int_bolus} ; the "
         f"declared reference pair ({ip.prot_ref_per_dose} g x "
         f"{ip.prot_ref_interval} h) scores {ref_arm:.4f} against the winning "
         f"arm's {arms['INT']:.4f}")
    if int_first and int_bolus and fixed_total \
            and abs(ip.prot_total_g - PUB_PROT_TOTAL) <= TOL_STRICT \
            and abs(ref_arm - arms["INT"]) <= TOL_STRICT:
        return _ok(sid, name, src, tier,
                   f"INT={arms['INT']:.4f} > PULSE={arms['PULSE']:.4f} and "
                   f"BOLUS={arms['BOLUS']:.4f}; ref arm "
                   f"{ip.prot_ref_per_dose}x{ip.prot_ref_interval}="
                   f"{ref_arm:.4f}",
                   "4 x 20 g every 3 h greater than both 8 x 10 g / 1.5 h and "
                   "2 x 40 g / 6 h, at 80 g total",
                   "the published middle arm beats BOTH published alternatives, "
                   "the declared total is the trial's total, and the declared "
                   "reference pair is the winning arm",
                   s + "  ==> the published evidence is an ORDERING, not a curve: "
                       "the trial compared three arms of equal total and one won.  "
                       "The ordering is what is asserted, and it is asserted "
                       "against BOTH other arms -- a model that only beat the "
                       "pulse arm would pass a one-sided check while being wrong "
                       "about the bolus arm.  The equal-total clause is the third: "
                       "a comparison across different totals is not the trial.  "
                       "The reference-pair clause is the fourth and it is the one "
                       "that keeps the DECLARATION and the RESULT tied together: "
                       "without it, a model could declare a reference pair that "
                       "does not win while still passing the ordering, i.e. its "
                       "stated protocol and its computed answer could disagree "
                       "with nothing turning red.")
    return _bad(sid, name, src, tier,
                f"arms={ {k: round(v, 4) for k, v in arms.items()} } "
                f"fixed_total={fixed_total} ref_arm={ref_arm:.4f}",
                "INT highest at an 80 g total and equal to the declared "
                "reference", "all four clauses", s)


# ======================================================================
# N12 -- the per-dose plateau, and the source that disagrees with it CONFORM
# ======================================================================
def n12_protein_plateau_tension(ip: R.NutParams) -> FactResult:
    sid, name = "N12", "protein_per_dose_plateau_and_the_source_that_disagrees"
    tier, src = "CONFORM", PUB_PROT
    try:
        d = ip.drs()["prot_per_dose"]
        vals = {g: d.e(g) for g in (5.0, 10.0, 20.0, 40.0, 60.0)}
        mid = R.prot_per_dose_response((PUB_PROT_PER_DOSE + d.d_min) / 2.0, ip)
        tension = PUB_PROT_MPS_40 > PUB_PROT_MPS_20
        prov = (d.thr_prov, d.sat_prov)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"response by dose { {k: v for k, v in vals.items()} } g ; row ends "
         f"{d.d_min}/{d.d_sat} provenance {prov} ; the published pair 20 g -> "
         f"+{PUB_PROT_MPS_20}% and 40 g -> +{PUB_PROT_MPS_40}% means the 40 g "
         f"point STILL ROSE, so the plateau at {d.d_sat} g conflicts with that "
         f"source (tension recorded={tension})")
    if (vals[5.0] == 0.0 and vals[10.0] == 0.0 and vals[20.0] == 1.0
            and vals[40.0] == 1.0 and vals[60.0] == 1.0 and tension
            and abs(d.d_sat - PUB_PROT_PER_DOSE) <= TOL_STRICT and mid > 0.0):
        return _ok(sid, name, src, tier,
                   f"e(20)=1 e(40)=1 (plateau); response at 15 g={mid:.4f} "
                   f"(scale {ip.prot_mps_scale}); published 40 g still rose "
                   f"(+{PUB_PROT_MPS_40}% vs +{PUB_PROT_MPS_20}%)",
                   f"~20 g maximises MPS (Moore 2009); 40 g gave a larger "
                   f"response (Witard 2014)",
                   "nothing below 10 g, full at 20 g, flat above it, AND the "
                   "conflicting published pair is recorded rather than hidden",
                   s + "  ==> the two sources do not agree and both are in the "
                       "table.  The model takes the plateau because it is the "
                       "one the stand's own framing uses, and RECORDS the "
                       "disagreement here instead of dropping the inconvenient "
                       "paper.  A package that had silently adopted either one "
                       "alone would have had no way to state that the other "
                       "exists.  The nonzero interior point is asserted so that "
                       "the plateau cannot be implemented as a step.")
    return _bad(sid, name, src, tier, f"vals={vals} tension={tension}",
                "0 / 0 / 1 / 1 / 1 with the tension recorded", "all", s)


# ======================================================================
# N13 -- iron's dose and duration ranges, and the interior        CONFORM
# ======================================================================
def n13_iron_ranges(ip: R.NutParams) -> FactResult:
    sid, name = "N13", "iron_dose_and_duration_ranges_with_an_interior_point"
    tier, src = "CONFORM", PUB_IRON
    try:
        dd = ip.drs()["iron_dose"]
        du = ip.drs()["iron_duration"]
        dose_mid = dd.e(PUB_IRON_DOSE_MID)
        days_mid = du.e(PUB_IRON_DAYS_MID)
        gain_course = R.iron_predicted_gain(100.0, ip.iron_course_days, ip)
        gain_short = R.iron_predicted_gain(100.0, 10.0, ip)
        gain_mid = R.iron_predicted_gain(PUB_IRON_DOSE_MID, PUB_IRON_DAYS_MID,
                                         ip)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    expect_mid_dose = (PUB_IRON_DOSE_MID - PUB_IRON_DOSE[0]) / (
        PUB_IRON_DOSE[1] - PUB_IRON_DOSE[0])
    expect_mid_days = (PUB_IRON_DAYS_MID - PUB_IRON_DAYS[0]) / (
        PUB_IRON_DAYS[1] - PUB_IRON_DAYS[0])
    s = (f"dose row {dd.d_min}..{dd.d_sat} mg/day: e(16)={dd.e(16.0)} "
         f"e(50)={dose_mid:.4f} (linear interpolation would give "
         f"{expect_mid_dose:.4f}) e(100)={dd.e(100.0)} ; duration row "
         f"{du.d_min}..{du.d_sat} days: e(36)={du.e(36.0)} e(56)={days_mid:.4f} "
         f"({expect_mid_days:.4f}) e(126)={du.e(126.0)} ; predicted gain over "
         f"the fact's own course of {ip.iron_course_days} d={gain_course:.4f} "
         f"a 10 d course={gain_short} at the mid dose {PUB_IRON_DOSE_MID} mg "
         f"x {PUB_IRON_DAYS_MID} d={gain_mid:.4f}")
    if (dd.e(16.0) == 0.0 and dd.e(100.0) == 1.0
            and abs(dose_mid - expect_mid_dose) <= TOL_STRICT
            and du.e(36.0) == 0.0 and du.e(126.0) == 1.0
            and abs(days_mid - expect_mid_days) <= TOL_STRICT
            and gain_course > 0.0 and gain_short == 0.0):
        return _ok(sid, name, src, tier,
                   f"e(50 mg)={dose_mid:.4f} e(56 d)={days_mid:.4f}, gain over "
                   f"the course={gain_course:.4f}",
                   f"dose {PUB_IRON_DOSE[0]:.0f}-{PUB_IRON_DOSE[1]:.0f} mg/day "
                   f"for {PUB_IRON_DAYS[0]:.0f}-{PUB_IRON_DAYS[1]:.0f} days",
                   "both published ranges reproduced, BOTH interior points "
                   "linear between the knots, the course gives a nonzero gain "
                   "and a 10-day course gives nothing",
                   s + "  ==> both axes of a two-dimensional published range are "
                       "asserted on the interior, so neither is reducible to a "
                       "single constant.  The 10-day clause is a real "
                       "prescription check: supplementation shorter than the "
                       "published minimum course is modelled as no gain, which "
                       "is what the source's own range implies.  The gain itself "
                       "is a NORMALISED product of the two curves -- it is a "
                       "shape, not a percentage, and it is not compared to the "
                       "published 2-20% here because the model has no mapping "
                       "from that shape to a percentage.")
    return _bad(sid, name, src, tier,
                f"dose_mid={dose_mid:.4f} days_mid={days_mid:.4f} "
                f"gain_course={gain_course:.4f} gain_short={gain_short}",
                "ends reproduced and both interior points linear", "all", s)


# ======================================================================
# N14 -- iron's absorption window and its post-exercise trough     REPRO
# ======================================================================
def n14_iron_timing(ip: R.NutParams) -> FactResult:
    sid, name = "N14", "iron_absorption_window_and_post_exercise_trough"
    tier, src = "REPRO", PUB_IRON_TIME
    try:
        peak = R.iron_absorption_multiplier(0.0, ip)
        edge = R.iron_absorption_multiplier(ip.iron_window_h, ip)
        late = R.iron_absorption_multiplier(0.7, ip)
        two = R.iron_absorption_multiplier(2.0, ip)
        six = R.iron_absorption_multiplier(6.0, ip)
        far = R.iron_absorption_multiplier(12.0, ip)
        d0 = R.iron_effective_dose_mg(100.0, 0.0, ip)
        d2 = R.iron_effective_dose_mg(100.0, 2.0, ip)
        persist = R.iron_absorption_multiplier(ip.iron_trough_hi + 100.0, ip)
        lo_hi_ok = ip.iron_trough_lo < ip.iron_trough_hi
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"multiplier: 0 h={peak} at the window edge {ip.iron_window_h} h={edge} "
         f"0.7 h={late} 2 h={two} 6 h={six} 12 h={far} 100 h after the trough "
         f"end={persist} ; effective 100 mg dose at 0 h={d0} at 2 h={d2} ; "
         f"trough {ip.iron_trough_lo}-{ip.iron_trough_hi} h vs the published "
         f"{PUB_IRON_TROUGH} h")
    if (abs(peak - ip.iron_abs_peak) <= TOL_STRICT
            and abs(edge - ip.iron_abs_peak) <= TOL_STRICT
            and abs(two - ip.iron_abs_trough) <= TOL_STRICT
            and abs(six - ip.iron_abs_trough) <= TOL_STRICT
            and abs(far - ip.iron_abs_trough) <= TOL_STRICT
            and abs(persist - ip.iron_abs_trough) <= TOL_STRICT
            and d2 < d0 and peak > two and lo_hi_ok):
        return _ok(sid, name, src, tier,
                   f"peak {peak} at 0 h, {late:.4f} at 0.7 h, trough {two} at "
                   f"2 h persisting to 120 h; 100 mg reads {d0:.1f} vs "
                   f"{d2:.1f} mg",
                   "'30 min either side of exercise' enhanced; hepcidin peak "
                   "3-6 h; reduced absorption 2 h postexercise",
                   "the enhanced window holds at and inside its published "
                   "half-width, the trough holds from the published 2 h mark "
                   "onward, and the effective dose is LOWER at 2 h",
                   s + "  ==> this is the one axis where three sources agree, and "
                       "they agree on a SCHEDULE rather than a magnitude: the "
                       "window is a half-width, the trough is when hepcidin peaks "
                       "and absorption is reduced.  The magnitude of the peak and "
                       "the trough are this package's declared knobs, which is "
                       "why the DIRECTION (2 h is worse than 0 h) is the clause "
                       "that carries information.  NOTE ON SCOPE: the depression "
                       "is modelled as PERSISTING past the peak window (asserted "
                       "at 100 h past its end, and pinned by law N-L8) because no "
                       "source read this round publishes the recovery shape.  The "
                       "consequence is that the knob `iron_trough_hi` MOVES NO "
                       "VALUE once `lo < hi`: every h above `lo` is the trough "
                       "whatever `hi` is.  It is a consistency bound and a "
                       "recorded published window end, NOT a value mover, and it "
                       "is written here rather than dressed up as one.  McCormick "
                       "2020 also recommends alternate-day dosing; that is "
                       "recorded in the vocabulary and deliberately NOT modelled "
                       "-- see README section 8.")
    return _bad(sid, name, src, tier,
                f"peak={peak} edge={edge} two={two} six={six} far={far} "
                f"persist={persist} d0={d0} d2={d2}",
                "peak inside the window, trough from 2 h onward, dose lower "
                "at 2 h", "all", s)


# ======================================================================
# N15 -- energy availability is a graded risk, not a cutoff       LIMIT
# ======================================================================
def n15_ea_graded_risk(ip: R.NutParams) -> FactResult:
    sid, name = "N15", "energy_availability_is_a_graded_risk_not_a_cutoff"
    tier, src = "LIMIT", PUB_EA
    retires = ("when the EA -> risk relation is given a published continuous "
               "form (rather than the 2003 proposal's single number), this row "
               "must be rewritten against that form and the source's own denial "
               "of a cut-off stops being the load-bearing clause.")
    try:
        r_ref = R.ea_risk_ratio(PUB_EA_REF_KCAL, ip)
        r_low = R.ea_risk_ratio(20.0, ip)
        r_high = R.ea_risk_ratio(45.0, ip)
        steps = R.ea_risk_steps_across_reference(ip)
        src_txt = ip.drs()["ea_reference"].thr_src.lower()
        denial = ("above and below" in src_txt) or ("not a cut-off" in src_txt)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"risk ratio at {PUB_EA_REF_KCAL:.0f} kcal/kg FFM/day = {r_ref:.4f} "
         f"(published {PUB_EA_RISK_AT_REF}) ; at 20 = {r_low:.4f} at 45 = "
         f"{r_high:.4f} ; a step across the reference={steps} (must be False) ; "
         f"the model declares it a cutoff={ip.ea_is_cutoff} ; the source's own "
         f"denial is quoted in the row={denial}")
    if (abs(r_ref - PUB_EA_RISK_AT_REF) <= TOL_STRICT and r_low > r_ref > r_high
            and not steps and not ip.ea_is_cutoff and denial):
        return _ok(sid, name, src, tier,
                   f"risk({PUB_EA_REF_KCAL:.0f})={r_ref:.4f}, continuous across "
                   f"it, monotone above and below",
                   f"{PUB_EA_RISK_AT_REF} at the reference value, and "
                   f"disturbances 'above and below' it",
                   "the published 1.50 at the reference AND no step across it "
                   "AND strictly monotone on both sides AND the denial quoted",
                   s + "  ==> four clauses, and the interesting pair is the last "
                       "two.  The number 30 kcal is a published proposal, so "
                       "reproducing 1.5 at it proves little on its own; what "
                       "carries information is that the response does NOT step "
                       "there -- because the source itself says disturbances were "
                       "observed on both sides.  A model built as 'below 30 is "
                       "bad' would have made an athlete at 31 kcal safe, which is "
                       "the opposite of what the source reports.  Both sides of "
                       "the reference are asserted, so a response that was flat "
                       "above it would also redden.")
    return _bad(sid, name, src, tier,
                f"r_ref={r_ref:.4f} r_low={r_low:.4f} r_high={r_high:.4f} "
                f"steps={steps} cutoff={ip.ea_is_cutoff}",
                "1.5 at the reference, no step, monotone both sides",
                "all four", s)


# ======================================================================
# N16 -- antioxidant harm is invisible to a performance test      REPRO
# ======================================================================
def n16_antiox_blind_spot(ip: R.NutParams) -> FactResult:
    sid, name = "N16", "antioxidant_harm_is_invisible_to_a_performance_test"
    tier, src = "REPRO", PUB_ANTOX
    try:
        mid = R.antiox_cost(PUB_ANTOX_MID, ip)
        below = R.antiox_cost(PUB_ANTOX_BELOW, ip)
        perf = R.antiox_performance_claim(ip)
        adapt_nan = R.antiox_adaptation_is_direction_only()
        adapt = R.claim_by_key("antiox_adaptation")
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"suppression at {PUB_ANTOX_MID} g/day = {mid} ; below the published "
         f"range ({PUB_ANTOX_BELOW}) = {below} ; performance claim={perf} and "
         f"the model's declared effect={ip.antiox_perf_effect} ; adaptation "
         f"basis={adapt.basis} is NaN={adapt_nan} (sign published, magnitude "
         f"not: {adapt.note[:50]}...)")
    if (mid > 0.0 and below == 0.0 and perf == 0.0
            and abs(ip.antiox_perf_effect - perf) <= TOL_STRICT
            and adapt_nan and adapt.basis == "direction_only"):
        return _ok(sid, name, src, tier,
                   f"cost at the trial dose {mid}, performance claim {perf}",
                   "the adaptation was blunted while maximal cycling "
                   "performance was unaffected",
                   "a nonzero suppression at the trial dose, exactly zero "
                   "suppression below the published range, a zero performance "
                   "claim matching the declaration, and a NaN adaptation value "
                   "whose basis is direction-only",
                   s + "  ==> TWO published findings that a naive model would "
                       "merge, kept apart.  The performance outcome was a null "
                       "report while the mechanism outcome moved in a known "
                       "DIRECTION with no published magnitude, so the adaptation "
                       "value is NaN: it cannot enter a sum, which is exactly "
                       "right.  The consequence is the headline -- a trial that "
                       "measured only performance would have found nothing, and "
                       "the harm would have been invisible to it.  The clause "
                       "forbidding a declared nonzero performance effect is what "
                       "stops the package from quietly disagreeing with the "
                       "source it cites.")
    return _bad(sid, name, src, tier,
                f"mid={mid} below={below} perf={perf} "
                f"declared={ip.antiox_perf_effect}",
                "cost > 0 at the trial dose, 0 below it, claim 0.0", "all", s)


# ======================================================================
# N17 -- A2's self-contradictory CHO_ox_rate: TWO disagreements   LIMIT
# ======================================================================
def n17_a2_cho_ox_disagreements(ip: R.NutParams) -> FactResult:
    sid, name = "N17", "a2_cho_ox_rate_unit_box_and_the_value_disagreement"
    tier, src = "LIMIT", PUB_A2_UNITBOX
    retires = ("when A2 picks a side for the g/h label, or A3's Params moves to "
               "A2's value (or A2's row moves to A3's), one of the two "
               "disagreements closes and this row must be rewritten.  NOTE it "
               "cannot be closed from inside this package: both artifacts are "
               "read-only to it.")
    try:
        r = R.cho_ox_two_readings(ip)
        within = abs(r["a2_as_g_per_min_store_g"] / ip.base.glycogen_store_g
                     - 1.0)
        side = ip.a2_cho_ox_unit_side
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"(1) UNIT: reading 5.1 as g/min gives {r['a2_as_g_per_min_store_g']:.1f}"
         f" g of store from the 84 min depletion figure, against A3's "
         f"{ip.base.glycogen_store_g:.0f} g ({within * 100:.1f}% off); reading it "
         f"as g/h gives {r['a2_as_g_per_h_store_g']:.2f} g -- a {r['unit_ratio']:.0f}"
         f"x disagreement, and the side is still {side!r}. ; (2) VALUE: A2's row "
         f"carries {r['a2_value']} where A3's parameter carries {r['a3_value']}, "
         f"a factor of {r['a2_over_a3']:.2f}x -- a SECOND, separate "
         f"disagreement with no unit question in it at all.")
    if (side == "unresolved" and abs(r["unit_ratio"] - 60.0) <= TOL_STRICT
            and within <= 0.05
            and r["a2_as_g_per_min_store_g"] > r["a2_as_g_per_h_store_g"]
            and abs(r["a2_over_a3"] - 1.7) <= 1e-9):
        return _ok(sid, name, src, tier,
                   f"unit side {side!r}, {r['unit_ratio']:.0f}x gap, A2/A3 value "
                   f"ratio {r['a2_over_a3']:.2f}",
                   "A2's own box: 5.1 x 84 = 428.4 g, close to the 450 g store; "
                   "and A2's 5.1 against A3's 3.0",
                   "the side is still unresolved AND the box arithmetic is "
                   "reproduced within 5% AND the value disagreement is still "
                   "present",
                   s + "  ==> the model computes BOTH readings and picks "
                       "neither, because A2 declined to pick one and choosing on "
                       "A2's behalf would be inventing a decision that lives in "
                       "another artifact.  Both halves are asserted in both "
                       "directions: flipping the side reddens, and so does making "
                       "the two artifacts agree -- because if they agreed, this "
                       "row would be reporting a stale disagreement.  The second "
                       "half was FOUND by this package's own smoke test, not "
                       "copied from A2, and it is a different defect from the "
                       "unit question.")
    return _bad(sid, name, src, tier,
                f"side={side!r} ratio60={r['unit_ratio']} within={within:.4f} "
                f"a2/a3={r['a2_over_a3']:.4f}",
                "unresolved, 60x, within 5%, 1.70x", "all four clauses", s)


# ======================================================================
# N18 -- the seven A2 rows are supplemented, not edited           CONFORM
# ======================================================================
def n18_a2_rows_supplemented(ip: R.NutParams) -> FactResult:
    sid, name = "N18", "the_seven_a2_rows_are_supplemented_not_redefined"
    tier, src = "CONFORM", ("structural over this package's own vocabulary and "
                            "dose-response registers; A2 is read-only to it")
    try:
        present = R.a2_rows_present()
        redef = R.a2_rows_redefined()
        groups = R.vocab_groups()
        missing = [g for g in R.VOCAB_REQUIRED_GROUPS if g not in groups]
        no_err = R.proxies_missing_err_mode()
        bad_kind = [v.sym for v in R.NUTRITION_VOCAB
                    if v.kind not in R.VALID_KINDS]
        bad_land = [v.sym for v in R.NUTRITION_VOCAB
                    if v.landing not in R.VALID_LANDINGS]
        bad_prov = [k for k, d in ip.drs().items()
                    if d.thr_prov not in R.VALID_PROVENANCE
                    or d.sat_prov not in R.VALID_PROVENANCE]
        prov_kinds = {d.thr_prov for d in ip.drs().values()} | {
            d.sat_prov for d in ip.drs().values()}
        land = R.landings()
        land_n = {k: len(v) for k, v in land.items()}
        land_a3 = sorted(land.get("A3", []))
        a3_land_ok = (land_a3 == sorted(PUB_A3_LANDINGS))
        covered = sum(land_n.values()) == len(R.NUTRITION_VOCAB)
        a3_ok = R.a3_symbols_resolve()
        phantom = tuple(ip.phantom_a3_symbols)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"A2 rows present in the link group={present} ; A2 names given a "
         f"dose-response of their own here={list(redef)} (must be empty) ; "
         f"groups={len(groups)} missing={missing} ; proxies without an "
         f"err_mode={list(no_err)} ; unknown kinds={bad_kind} unknown "
         f"landings={bad_land} unknown provenance={bad_prov} ; provenance kinds "
         f"in use={sorted(prov_kinds)} ; landings={land_n} ; the A3 landings "
         f"are {land_a3} against the declared {sorted(PUB_A3_LANDINGS)} "
         f"(match={a3_land_ok}) with every entry landed exactly once="
         f"{covered} ; A3 symbols resolve={a3_ok} ; phantom A3 hooks="
         f"{list(phantom)}")
    if (present and not redef and not missing and not no_err and not bad_kind
            and not bad_land and not bad_prov and prov_kinds == {"LIT", "PRED"}
            and a3_ok and not phantom and a3_land_ok and covered
            and len(groups) >= PUB_VOCAB_GROUPS_FLOOR):
        return _ok(sid, name, src, tier,
                   f"{len(R.NUTRITION_VOCAB)} entries / {len(groups)} groups, "
                   f"A2 rows linked, none redefined",
                   "A2's seven nutrition rows are referenced, not re-derived; "
                   "every proxy carries the direction it lies in; LIT and PRED "
                   "are both in use",
                   "all seven A2 rows present, none given a dose-response here, "
                   "every required group non-empty, every proxy annotated, no "
                   "unknown kind/landing/provenance, both provenance kinds "
                   "present, every named A3 symbol real, no phantom hook",
                   s + "  ==> the 'none redefined' clause is the whole "
                       "supplement-not-edit contract made executable: adding this "
                       "package's own curve for CHO_race would mean the two "
                       "packages disagree about one quantity with no way to tell "
                       "which is authoritative.  The 'both provenance kinds "
                       "present' clause is asserted the same way D13 asserts it: "
                       "all-PRED cannot distinguish a sourced number from an "
                       "invented one, and all-LIT has fabricated sources.  The "
                       "phantom clause is what makes the A3 boundary falsifiable "
                       "-- inventing a buffering or iron-store state in A3 is a "
                       "named, feedable input rather than a silent temptation.")
    return _bad(sid, name, src, tier,
                f"present={present} redef={list(redef)} missing={missing} "
                f"no_err={list(no_err)} a3_ok={a3_ok}",
                "all clauses", "all clauses", s)


# ======================================================================
# N19 -- creatine's trade is task-dependent                        PRED
# ======================================================================
def n19_creatine_trade(ip: R.NutParams) -> FactResult:
    sid, name = "N19", "creatine_trade_is_task_dependent"
    tier, src = "PRED", PUB_CREA
    try:
        w = ip.windows()["creatine_task_window"]
        gross = ip.drs()["creatine_dose"].e(0.3) * w.e(2.0)
        net_short = R.creatine_net(0.3, ip)
        net_marathon = (ip.drs()["creatine_dose"].e(0.3) * w.e(180.0)
                        - ip.creatine_mass_weight
                        * ip.drs()["creatine_mass_cost"].e(0.3))
        in_win = (w.e(2.0) == 1.0 and w.e(3.0) == 1.0 and w.e(3.5) == 0.0)
        cost_at_load = ip.drs()["creatine_mass_cost"].e(0.3)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"at the published loading dose 0.3 g/kg/day: gross benefit inside the "
         f"window={gross} ; net inside a 2 min effort={net_short} (the mass cost "
         f"bites) ; net for a 180 min marathon={net_marathon} (the cost is paid "
         f"and the window gives nothing) ; mass-cost curve at the loading dose="
         f"{cost_at_load} ; the window is {w.d_lo}-{w.d_hi} min with weight "
         f"{ip.creatine_mass_weight}")
    if (in_win and gross > 0.0 and net_short < gross and net_marathon < 0.0
            and abs(cost_at_load - 1.0) <= TOL_STRICT
            and abs(net_marathon + ip.creatine_mass_weight) <= TOL_STRICT):
        return _ok(sid, name, src, tier,
                   f"gross {gross} -> net {net_short:.3f} inside the window, "
                   f"{net_marathon:.3f} for a marathon",
                   "the performance benefit is for 0-3 min efforts; body-mass "
                   "gain is the commonly cited side effect",
                   "the window is 0-3 min, the cost bites inside it, and for a "
                   "marathon the net is exactly the negative of the mass cost",
                   s + "  ==> the cost and the benefit are not separately "
                       "interesting; the point is that their SUM changes sign "
                       "with the task.  For the effort creatine is for, the "
                       "athlete still gains; for a marathon the athlete pays the "
                       "mass and receives nothing, because the mechanism's window "
                       "does not reach it.  The exact-identity clause is asserted "
                       "so the marathon number cannot be a rounded accident: it "
                       "must equal minus the mass cost, which is what 'the window "
                       "gives nothing' means numerically.")
    return _bad(sid, name, src, tier,
                f"gross={gross} net_short={net_short} net_marathon="
                f"{net_marathon}",
                "net below gross inside the window and negative for a marathon",
                "all clauses", s)


# ======================================================================
# N20 -- gut training moves toward the TRAINED dose, and stops     REPRO
# ======================================================================
def n20_gut_training(ip: R.NutParams) -> FactResult:
    sid, name = "N20", "gut_training_adapts_toward_the_trained_dose_only"
    tier, src = "REPRO", PUB_GUT
    try:
        target = ip.drs()["gut_train_dose"].d_min
        a0 = R.gut_train_adapted_intake_g_h(60.0, 0.0, ip)
        a_full = R.gut_train_adapted_intake_g_h(60.0, PUB_GUT_WEEKS, ip)
        a_half = R.gut_train_adapted_intake_g_h(60.0, PUB_GUT_WEEKS_HALF, ip)
        a_long = R.gut_train_adapted_intake_g_h(60.0, 4.0 * PUB_GUT_WEEKS, ip)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"from an untrained 60 g/h: 0 weeks -> {a0} ; half the published course "
         f"({PUB_GUT_WEEKS_HALF} wk) -> {a_half} ; the published course "
         f"({PUB_GUT_WEEKS} wk) -> {a_full} ; four times the course -> {a_long} "
         f"; the target is the row's own published threshold {target} g/h "
         f"(published trained intake {PUB_GUT_TRAINED_G_H} g/h) ; the model's "
         f"course {ip.gut_train_weeks} wk")
    if (abs(a0 - 60.0) <= TOL_STRICT and a_half < PUB_GUT_TRAINED_G_H
            and abs(a_full - PUB_GUT_TRAINED_G_H) <= TOL_STRICT
            and abs(a_long - PUB_GUT_TRAINED_G_H) <= TOL_STRICT
            and abs(target - PUB_GUT_TRAINED_G_H) <= TOL_STRICT):
        return _ok(sid, name, src, tier,
                   f"60 -> {a_half} at half a course, {a_full} at the course, "
                   f"{a_long} at four times it",
                   f"the trial trained at {PUB_GUT_TRAINED_G_H} g/h for "
                   f"{PUB_GUT_WEEKS} weeks",
                   "no adaptation with no training, less than the full trained "
                   "dose at half the published course, exactly the trained dose "
                   "at the published course, and NO overshoot at four times it",
                   s + "  ==> the upper clause is the one that matters: the "
                       "model must not let extra weeks buy more tolerance than "
                       "the study ever demonstrated.  Training longer than the "
                       "published protocol is not evidence that the gut can do "
                       "more than 90 g/h, and a fit-the-curve model would have "
                       "kept rising.  Both ends are asserted -- no adaptation at "
                       "zero weeks and no overshoot at four times the course.")
    return _bad(sid, name, src, tier,
                f"a0={a0} half={a_half} full={a_full} long={a_long} "
                f"target={target}",
                f"60 / <{PUB_GUT_TRAINED_G_H} / {PUB_GUT_TRAINED_G_H} / "
                f"{PUB_GUT_TRAINED_G_H}", "all four", s)


# ======================================================================
# N21 -- the fat axis is a JOINT manipulation, not a fat dose      LIMIT
# ======================================================================
def n21_fat_joint_manipulation(ip: R.NutParams) -> FactResult:
    sid, name = "N21", "the_fat_axis_is_a_joint_manipulation_not_a_dose"
    tier, src = "LIMIT", PUB_FAT
    retires = ("when a trial manipulates fat availability WITHOUT changing "
               "carbohydrate availability, a fat dose-response becomes "
               "expressible and this row must be rewritten.  The row exists so "
               "that 'the fat effect cannot be separated from the carbohydrate "
               "effect in this source' is a recorded finding.")
    try:
        d = ip.drs()["fat_economy_cost"]
        high = R.fat_economy_cost(PUB_FAT_MANIPULATED_MID, ip)
        low = R.fat_economy_cost(60.0, ip)
        adapt = R.claim_by_key("fat_race_economy")
        txt = (d.thr_src + " " + d.sat_src).lower()
        joint = ("carbohydrate" in txt) or ("cho" in txt)
        ends = (d.d_min, d.d_sat)
    except Exception as exc:                                   # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"cost at {PUB_FAT_MANIPULATED_MID:.0f}% energy from fat = {high} ; at "
         f"60% = {low} (nothing below the manipulated level) ; row ends {ends} "
         f"against the published {PUB_FAT_PCT:.0f}% ; the ledger entry's basis="
         f"{adapt.basis} and its value is NaN (the high-fat arm 'maintained at "
         f"pre-intervention levels' while the carbohydrate arms improved, with "
         f"no interval) ; the row records the co-manipulated carbohydrate="
         f"{joint}")
    if (high > 0.0 and low == 0.0 and math.isnan(adapt.es)
            and adapt.basis == "direction_only" and joint
            and abs(d.d_min - PUB_FAT_PCT) <= TOL_STRICT):
        return _ok(sid, name, src, tier,
                   f"cost {high:.3f} at {PUB_FAT_MANIPULATED_MID:.0f}% fat, "
                   f"{low} at 60%; claim is NaN",
                   f"the high-fat arm was {PUB_FAT_PCT:.0f}% energy from fat AND "
                   f"below {PUB_FAT_CHO_MAX_G:.0f} g/day carbohydrate",
                   "a nonzero cost inside the manipulated range, exactly zero "
                   "below it, a NaN claim whose basis is direction-only, the "
                   "co-manipulated carbohydrate named in the row, and the row's "
                   "onset equal to the published manipulated level",
                   s + "  ==> the source manipulated fat AND carbohydrate in the "
                       "same arm, so no number in it can be attributed to fat "
                       "alone.  A package that gave fat its own clean "
                       "dose-response would be claiming a separation the trial "
                       "does not provide; instead the joint manipulation is named "
                       "in the row and this fact asserts the naming.  The cost "
                       "term is therefore charged to the JOINT manipulation, "
                       "which is why it is weighted as one joint factor rather "
                       "than as a fat effect.")
    return _bad(sid, name, src, tier,
                f"high={high} low={low} basis={adapt.basis} joint={joint} "
                f"ends={ends}",
                f"nonzero at {PUB_FAT_MANIPULATED_MID:.0f}%, zero at 60%, NaN "
                f"claim, joint named, onset {PUB_FAT_PCT:.0f}%", "all clauses",
                s)


FACTS = [
    n1_nitrate_task_not_dose,
    n2_nitrate_onset_not_sourced,
    n3_beta_alanine_band,
    n4_bicarb_min_and_optimum,
    n5_bicarb_tolerance_upper_bound,
    n6_bicarb_optimum_from_two_curves,
    n7_cho_optimum_not_identifiable,
    n8_claim_ledger_counts,
    n9_vitd_biomarker_vs_outcome,
    n10_magnesium_absence,
    n11_protein_distribution,
    n12_protein_plateau_tension,
    n13_iron_ranges,
    n14_iron_timing,
    n15_ea_graded_risk,
    n16_antiox_blind_spot,
    n17_a2_cho_ox_disagreements,
    n18_a2_rows_supplemented,
    n19_creatine_trade,
    n20_gut_training,
    n21_fat_joint_manipulation,
]

FACT_ID = {fn(R.NutParams()).id: fn for fn in FACTS}


# ======================================================================
# FEEDING: each fact's NAMED bad inputs (guideline 10).
#   Only MODEL INPUTS may be perturbed.  The PUB_* constants are
#   EXPECTATIONS -- moving them would produce a fake red.
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    "N1": [{"require_sig": False}],           # every straddling effect un-zeroes
    "N2": [{"drs_override": {"nitrate_dose": {"thr_prov": "LIT"}}},   # dressed
           {"drs_override": {"nitrate_dose": {"d_min": 1.0}}}],      # wrong onset
    "N3": [{"ba_effect_scale": 0.0},          # the whole axis silently vanishes
           {"drs_override": {"ba_task_window": {"d_hi": 60.0}}},   # claims a race
           {"drs_override": {"beta_ala_dose": {"d_min": 5.0}}}],   # protocol out
    "N4": [{"drs_override": {"bicarb_benefit": {"d_min": 0.05}}}],
    "N5": [{"drs_override": {"bicarb_tolerance": {"d_min": 0.6}}},
           {"drs_override": {"bicarb_tolerance": {"d_sat": 0.4}}},
           # a direction flip is rejected by the kernel's own constructor
           # (0.5 < 0.3 is false), so it reddens as a construction-layer ERROR
           # rather than a FAIL -- a red that never reaches the assertion.  It
           # is kept because "the model CANNOT express a tolerance that rises
           # with dose" is itself worth proving, and n5's FAIL count comes from
           # the two feeds above.
           {"drs_override": {"bicarb_tolerance": {"direction": "up"}}}],
    "N6": [{"drs_override": {"bicarb_benefit": {"d_sat": 0.5}}},
           {"bicarb_cost_weight": -1.0}],     # a cost that adds
    "N7": [{"base": {"cho_ox_rate_g_per_min": 1.0}},   # saturation below onset
           {"gut_cost_weight": 0.0},          # the declared onset never bites
           {"gut_cost_weight": -1.0}],
    "N8": [{"require_sig": False}],
    "N9": [{"vitd_perf_effect": 0.4},         # an effect the evidence denies
           {"vitd_biomarker_scale": 2.0}],    # a biomarker twice the anchors
    "N10": [{"mg_assume_effect": True}],      # magnesium given an effect anyway
    "N11": [{"prot_ref_interval": 6.0},       # the bolus arm becomes the winner
            {"prot_ref_per_dose": 10.0},      # the middle arm stops winning
            {"prot_total_g": 100.0}],         # a total the trial never used
    "N12": [{"prot_mps_scale": 0.0},          # the synthesis response vanishes
            {"drs_override": {"prot_per_dose": {"d_sat": 40.0}}}],
    "N13": [{"iron_course_days": 10.0},       # below the published minimum
            {"drs_override": {"iron_dose": {"d_min": 50.0}}}],
    "N14": [{"iron_abs_peak": 0.4},           # the window below its own trough
            {"iron_abs_trough": 1.6},         # a trough above the peak
            {"iron_window_h": 4.0},           # the window swallows the trough
            {"iron_trough_lo": 8.0},          # the trough start past its end
            {"iron_trough_hi": 1.0}],         # the trough ends before it starts
    "N15": [{"ea_is_cutoff": True},           # the source's own denial inverted
            {"ea_risk_scale": 0.0},           # a silently flat risk
            {"ea_cutoff_kcal": 25.0}],        # the published reference moved
    "N16": [{"drs_override": {"antiox_cost": {"d_min": 1.5}}},  # no cost at all
            {"antiox_perf_effect": 0.3}],     # an effect against a null report
    "N17": [{"a2_cho_ox_unit_side": "g_per_min"},   # pick a side unilaterally
            {"base": {"cho_ox_rate_g_per_min": 5.1}},  # make the artifacts agree
            {"base": {"glycogen_store_g": 100.0}}],    # box arithmetic breaks
    "N18": [{"phantom_a3_symbols": ("iron_store",)},   # an invented A3 hook
            {"drs_override": {"nitrate_dose": {"thr_prov": "GUESS"}}}],
    "N19": [{"creatine_mass_weight": -1.0},   # a cost that adds
            {"creatine_mass_weight": 0.0}],   # a free lunch
    "N20": [{"gut_train_weeks": 1.0},         # a one-week course buys the lot
            {"gut_adapt_gain": 0.0},          # adaptation that never arrives
            {"drs_override": {"gut_train_dose": {"d_min": 120.0}}}],
    "N21": [{"fat_joint_weight": 0.0},        # the joint cost removed
            {"drs_override": {"fat_economy_cost": {"d_min": 30.0}}}],
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)


def apply_override(base: R.NutParams, override: Dict) -> R.NutParams:
    """Only MODEL INPUTS may be changed (delegates to the model's own builder).

    An unknown key RAISES (never silently ignored -- an ignored feeding key
    would leave the fact falsely green).
    """
    return R.apply_override(base, override)


# ======================================================================
# NO-OP INPUTS -- each fact's IRRELEVANT perturbation, which must stay green.
# A `{}` no-op would be an identity for that fact, making "stays green"
# vacuously true.  So every entry below must really move SOMETHING: see
# control_audit's perturbation_real, which runs it against ALL facts and
# requires at least one OTHER fact's sim to change.
# ======================================================================
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "N1": [{"ba_effect_scale": 1.5}],
    "N2": [{"iron_window_h": 0.8}],
    "N3": [{"gut_cost_weight": 0.7}],
    "N4": [{"prot_mps_scale": 1.2}],
    "N5": [{"bicarb_cost_weight": 0.9}],
    "N6": [{"fat_joint_weight": 2.0}],
    "N7": [{"prot_ref_per_dose": 25.0}],
    "N8": [{"iron_course_days": 40.0}],
    "N9": [{"gut_cost_weight": 0.6}],
    "N10": [{"creatine_mass_weight": 0.8}],
    "N11": [{"prot_mps_scale": 1.2}],
    "N12": [{"ba_effect_scale": 0.5}],
    "N13": [{"iron_abs_peak": 1.1}],
    "N14": [{"prot_ref_interval": 4.0}],
    "N15": [{"bicarb_cost_weight": 0.8}],
    "N16": [{"gut_train_weeks": 1.5}],
    "N17": [{"iron_abs_trough": 0.4}],
    "N18": [{"iron_abs_trough": 0.6}],
    "N19": [{"fat_joint_weight": 0.5}],
    "N20": [{"fat_joint_weight": 0.7}],
    "N21": [{"iron_abs_peak": 1.1}],
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")     # same ruler as run_nutrition.RED


@dataclass
class FactControl:
    """One fact's double-sided control record, as FIELDS."""
    id: str
    bad_input_count: int
    reddened_count: int
    fail_count: int
    noop_count: int
    noop_green_count: int
    reddened: bool
    noop_ok: bool
    perturbation_real: bool
    witness: str = ""
    note: str = ""

    @property
    def ok(self) -> bool:
        # all three must hold for the fact to count as self-proven:
        #   it can go red (and the red is a STRONG red, not only a layer ERROR)
        #   it stays green under an irrelevant perturbation
        #   that perturbation really moved something (so "stays green" is not
        #   vacuous)
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(ip: R.NutParams) -> Dict[str, FactResult]:
    out: Dict[str, FactResult] = {}
    for fn in FACTS:
        try:
            r = fn(ip)
        except Exception as exc:                               # noqa: BLE001
            out[fn.__name__] = FactResult("??", fn.__name__, "-", "-", "ERROR",
                                          f"raised: {exc!r}", "-", "-", "-")
            continue
        out[r.id] = r
    return out


def _safe_run(fid: str, ip: R.NutParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(ip)
    except Exception as exc:                                   # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(ip: Optional[R.NutParams] = None) -> List[FactControl]:
    """Per-fact DOUBLE-SIDED negative control.  Returns records; changes no
    model behaviour.

    Direction 1 (bad input => must go red): each fact's BAD_INPUTS
    Direction 2 (irrelevant perturbation => must stay green): NOOP_INPUTS
    Plus the evidence clause (perturbation_real): run the no-op against ALL
    facts and require at least one OTHER fact's sim to change, proving that
    "stays green" was not bought with an empty feed.  The witness EXCLUDES the
    fact under test: a perturbation that only moved the fact's own number would
    not show that the perturbation was irrelevant to it.
    """
    ip = ip or R.NutParams()
    base = _run_all(ip)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(ip).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, apply_override(R.NutParams(), ov)).status
                  for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, apply_override(R.NutParams(), ov))
            if r_np.status == "PASS":
                n_green += 1
            cur = _run_all(apply_override(R.NutParams(), ov))
            changed = [k for k in base
                       if k != fid and k in cur and cur[k].sim != base[k].sim]
            if changed:
                witnesses.append(",".join(sorted(changed)))
        reddened = (n_red >= 1 and n_fail >= 1)
        note = ""
        if n_red >= 1 and n_fail == 0:
            note = ("reddened=False: only layer-ERROR reds (the feed never "
                    "reached the assertion) -- never write this as PASS")
        if not bads:
            note = (note + " ; " if note else "") + "no bad input = never shown " \
                "to redden"
        if not noops:
            note = (note + " ; " if note else "") + "no irrelevant perturbation " \
                "= 'it reddens' may be unconditional"
        recs.append(FactControl(
            id=fid, bad_input_count=len(bads), reddened_count=n_red,
            fail_count=n_fail, noop_count=len(noops), noop_green_count=n_green,
            reddened=reddened,
            noop_ok=(len(noops) >= 1 and n_green == len(noops)),
            perturbation_real=bool(witnesses),
            witness=";".join(witnesses), note=note))
    return recs
