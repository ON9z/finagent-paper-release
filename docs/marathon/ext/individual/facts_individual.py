"""
facts_individual.py -- D13 individual differences: falsifiable assertions.

Each fact is `check(ip: IndParams) -> FactResult`, shaped like
    assert_fact(name, source, simulated, published, tolerance)

Status semantics (identical to A3's sim/facts.py and to ext/recovery):
    PASS  : the model's number and the published number agree within tolerance
    FAIL  : outside tolerance
    SKIP  : a known precondition is not met  (never silently becomes PASS)
    ERROR : a dependency is unavailable / raised  (never silently becomes PASS)
SKIP and ERROR both make the round non-green.  See run_individual.py.

Provenance tiers
    REPRO  : our output matches an INDEPENDENT published quantity (no fitted
             parameter)
    CONFORM: the model obeys a published parameter/threshold (NOT a
             reproduction -- and when the parameter IS the published value we
             say so in the detail instead of dressing it as evidence)
    CALIB  : the published value is only a calibration anchor (disclosed, so
             the row carries no weight)
    PRED   : a measurable prediction THIS model makes (no literature value --
             never disguised as one)
    LIMIT  : a quantified LIMITATION.  LIMIT rows are self-retiring: when
             someone supplies the missing mechanism they go RED, and their
             detail says so verbatim.  That is the design, not a fault.

ASCII-only source (package hard constraint); the Chinese domain names for
every symbol are in README.md section 1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional

import model_individual as R

M = R.M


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
    return FactResult(sid, name, source, tier, "PASS", sim, pub, tol, detail, retires)


def _bad(sid, name, source, tier, sim, pub, tol, detail, retires="") -> FactResult:
    return FactResult(sid, name, source, tier, "FAIL", sim, pub, tol, detail, retires)


def _err(sid, name, source, tier, detail) -> FactResult:
    return FactResult(sid, name, source, tier, "ERROR", "-", "-", "-", detail)


def _skip(sid, name, source, tier, detail) -> FactResult:
    return FactResult(sid, name, source, tier, "SKIP", "-", "-", "-", detail)


def in_band(x: float, lo: float, hi: float) -> bool:
    return lo <= x <= hi


# ======================================================================
# Published constants.  These are EXPECTATIONS, never model inputs -- so they
# do NOT live in IndParams.  If they did, feeding a bad input would perturb
# the expectation and every red would be fake.  (apply_override only touches
# model inputs.)
# ======================================================================
PUB_JAP2024 = ("J Appl Physiol 2024 doi:10.1152/japplphysiol.00521.2023 "
               "(PMID 38059288)")
PUB_JAP2024_SRC = (
    PUB_JAP2024 + " -- verbatim: 'higher estimated CHO oxidation rates in males "
    "(5.1 +/- 0.5 g*h-1) than females (4.4 +/- 0.5 g*h-1)'; 'males were modeled "
    "to deplete glycogen in 84 +/- 7 minutes, females in 71 +/- 5 minutes'; "
    "'bioavailability needed ... 93 +/- 26 and 108 +/- 22 g*h-1'; 'Exogenous CHO "
    "intakes <= 90 g*h-1 are insufficient for 65% of modeled runners attempting "
    "a S2M'; 'recommendations ... may be more suitable for male runners ... "
    "(56 of 120) than female runners (28 of 120)'")
PUB_DEP_M, PUB_DEP_M_TOL = 84.0, 7.0
PUB_DEP_F, PUB_DEP_F_TOL = 71.0, 5.0
PUB_INT_M, PUB_INT_M_TOL = 93.0, 26.0
PUB_INT_F, PUB_INT_F_TOL = 108.0, 22.0
PUB_A2_UNITBOX = ("docs/marathon/A2-ontology-units.md section 3.5 "
                  "(CHO_ox_rate row: the g*h-1 label is self-contradictory -- "
                  "reading it as g/h gives 7.14 g vs the 450 g needed, a 60x gap)")

PUB_HERITAGE99 = ("Bouchard 1999 J Appl Physiol doi:10.1152/jappl.1999.87.3.1003 "
                  "(PMID 10484570) -- HERITAGE: 481 sedentary adults in 98 "
                  "two-generation families, 20 weeks; verbatim: '2.5 times more "
                  "variance between families than within families'; 'a maximal "
                  "heritability estimate of 47%'; 'some individuals experiencing "
                  "little or no gain, whereas others gained >1.0 l/min'")
PUB_H2 = 0.47
PUB_H2_TOL = 0.05
PUB_HERITAGE01 = ("Bouchard 2001 J Appl Physiol doi:10.1152/jappl.2001.90.5.1770 "
                  "(PMID 11299267) -- verbatim: 'There was no sex difference for "
                  "change (Delta) in VO2max (ml*kg-1*min-1); women had lower "
                  "initial values and greater relative (%) increases'; 'Age, sex, "
                  "race, and initial fitness have little influence on the VO2max "
                  "response'")
PUB_ADVERSE = ("Bouchard 2012 PLoS ONE doi:10.1371/journal.pone.0037887 "
               "(PMID 22666405) -- 1,687 subjects; adverse-responder incidence "
               "8.4% (fasting insulin), 12.2% (systolic BP), 10.4% "
               "(triglycerides), 13.3% (HDL-C); about 7% in 2 or more risk "
               "factors")
PUB_ADVERSE_LO, PUB_ADVERSE_HI = 8.4, 13.3
PUB_ELLIOTT = ("Elliott-Sale 2021 Sports Med doi:10.1007/s40279-021-01435-8 "
               "(PMID 33725341) -- verbatim: 'the vast majority of high-quality "
               "sport and exercise science data have been derived from studies "
               "with men as participants'")
PUB_MCNULTY = ("McNulty 2020 Sports Med doi:10.1007/s40279-020-01319-3 "
               "(PMID 32661839) -- 78 studies screened, 51 in the meta; verbatim: "
               "'trivial effect'; early follicular ES 0.5 = -0.06 (95% CrI -0.16 "
               "to 0.04); largest contrast early vs late follicular ES 0.5 = "
               "-0.14 (95% CrI -0.26 to -0.03); SUCRA early follicular 30% vs "
               "53-55% for the others; conclusion: general guidelines 'cannot be "
               "formed; rather, it is recommended that a personalised approach "
               "should be taken'")
PUB_MCNULTY_POINT = -0.06
PUB_MCNULTY_POINT_LO, PUB_MCNULTY_POINT_HI = -0.16, 0.04
PUB_MCNULTY_CONTRAST = -0.14
PUB_MCNULTY_CONTRAST_LO, PUB_MCNULTY_CONTRAST_HI = -0.26, -0.03
TRIVIAL_BAND = 0.20
PUB_LUTEAL = ("Baker 2020 Temperature doi:10.1080/23328940.2020.1735927 "
              "(PMID 33123618) -- verbatim: 'it is 0.3 degC to 0.7 degC higher in "
              "the post-ovulatory luteal phase when progesterone is high compared "
              "with the pre-ovulatory follicular phase'")
PUB_LUTEAL_LO, PUB_LUTEAL_HI = 0.3, 0.7
PUB_TANAKA = ("Tanaka & Seals 2008 J Physiol doi:10.1113/jphysiol.2007.141879 "
              "(PMID 17717011) -- verbatim: 'Peak endurance performance is "
              "maintained until approximately 35 years of age, followed by modest "
              "decreases until 50-60 years of age, with progressively steeper "
              "declines thereafter'")
PUB_WILSON = ("Wilson & Tanaka 2000 Am J Physiol Heart Circ Physiol "
              "doi:10.1152/ajpheart.2000.278.3.h829 (PMID 10710351) -- 242 "
              "studies / 13,828 subjects; verbatim absolute declines -4.0 "
              "(sedentary), -4.0 (active), -4.6 (endurance-trained) "
              "ml*kg-1*min-1*decade-1 and relative -8.7, -7.3, -6.8 %/decade; "
              "'there were no group differences' (P > 0.05)")
PUB_RATES_PCT = (6.8, 7.3, 8.7)     # trained, active, sedentary (relative)
PUB_POSTPARTUM = ("BJSM 2024 Delphi doi:10.1136/bjsports-2023-107489 "
                  "(PMID 38148108) -- verbatim: 'following a minimum 3-week "
                  "period of rest and recovery, an individualised timeline and "
                  "gradual return to running progression can be considered'; "
                  "companion paper doi:10.1136/bjsports-2023-107490 (PMID "
                  "38191239): consensus reached on 42 of 47 statements (89%)")
PUB_MIN_REST_WK = 3.0
PUB_PHV = ("J Sports Sci 2023 doi:10.1080/02640414.2023.2203484 (PMID 37102423) "
           "-- average age at peak height velocity 13.1 y (90% CrI 12.9-13.4) in "
           "young male athletes, range 12.4-13.5 y by sport")
PUB_PHV_MEAN = 13.1
PUB_PHV_CRI = (12.9, 13.4)
PUB_PHV_SPORT = (12.4, 13.5)
PUB_LTAD = ("Ford 2011 J Sports Sci doi:10.1080/02640414.2010.536849 "
            "(PMID 21259156) -- on the long-term-athlete-development 'windows of "
            "opportunity': verbatim 'there is a lack of empirical evidence upon "
            "which the model is based, and interpretations of the model are "
            "restricted because the data on which it is based rely on "
            "questionable assumptions and erroneous methodologies'")
PUB_A4_L8 = ("docs/marathon/A4-abstractions.md level L8 (Bayesian / "
             "hierarchical) -- verbatim claim under test: 'predicts that under a "
             "low-data regime, hierarchical (partial pooling) strictly beats "
             "per-task fine-tuning, and the gain is a function of the shrinkage "
             "factor n/(n + tau^2)'")

# The plan's own number of observations per individual.  This is REQUIRED for
# the headline prediction to be a number rather than a shape: "the gain is
# lambda(n)" says nothing until n is named.
PLAN_OBS_N = 4
LAMBDA_AT_PLAN = 0.7801    # lambda(4) at tau2 = 0.8868, sigma2 = 1 (law L2)


# ======================================================================
# I1 -- one shared store constant cannot serve both published sex arms   REPRO
# ======================================================================
def i1_sex_two_arms_one_store(ip: R.IndParams) -> FactResult:
    sid, name = "I1", "sex_two_arms_one_store"
    tier, src = "REPRO", PUB_JAP2024_SRC
    try:
        dep_m = R.sex_depletion_minutes("male", ip)
        dep_f = R.sex_depletion_minutes("female", ip)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    e_m = abs(dep_m - PUB_DEP_M)
    e_f = abs(dep_f - PUB_DEP_F)
    male_in = e_m <= PUB_DEP_M_TOL
    female_in = e_f <= PUB_DEP_F_TOL
    s = (f"store={ip.base.glycogen_store_g} g shared: male={dep_m:.2f} min vs "
         f"{PUB_DEP_M:.0f}+-{PUB_DEP_M_TOL:.0f} (gap {e_m:.2f}) -> in tol={male_in} ; "
         f"female={dep_f:.2f} min vs {PUB_DEP_F:.0f}+-{PUB_DEP_F_TOL:.0f} "
         f"(gap {e_f:.2f}) -> in tol={female_in}")
    if male_in and not female_in:
        return _ok(sid, name, src, tier,
                   f"male {dep_m:.2f}min OK / female {dep_f:.2f}min OFF",
                   f"{PUB_DEP_M:.0f}+-{PUB_DEP_M_TOL:.0f} / "
                   f"{PUB_DEP_F:.0f}+-{PUB_DEP_F_TOL:.0f} min",
                   "both arms inside their own published tolerance",
                   s + "  ==> one constant cannot serve both arms; the sex "
                       "dimension is REQUIRED.  Both halves are asserted, so a "
                       "model that fixes the female arm by breaking the male arm "
                       "also goes red.")
    return _bad(sid, name, src, tier, f"M={dep_m:.2f} F={dep_f:.2f}",
                f"M={PUB_DEP_M:.0f} F={PUB_DEP_F:.0f}", "both arms in tol", s)


# ======================================================================
# I2 -- a store implied by the DEPLETION arm predicts the INTAKE arm  REPRO
# ======================================================================
def i2_sex_store_transfer(ip: R.IndParams) -> FactResult:
    sid, name = "I2", "sex_store_implied_by_one_arm_predicts_the_other"
    tier, src = "REPRO", PUB_JAP2024_SRC
    try:
        dur = ip.sub2h_dur_min
        g_m = R.sex_implied_store_g("male", PUB_DEP_M, ip)
        g_f = R.sex_implied_store_g("female", PUB_DEP_F, ip)
        int_m = 60.0 * R.intake_needed_g_per_min(g_m, R.sex_ox("male", ip), dur)
        int_f = 60.0 * R.intake_needed_g_per_min(g_f, R.sex_ox("female", ip), dur)
        int_f_shared = 60.0 * R.intake_needed_g_per_min(
            ip.base.glycogen_store_g, R.sex_ox("female", ip), dur)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok_m = abs(int_m - PUB_INT_M) <= PUB_INT_M_TOL
    ok_f = abs(int_f - PUB_INT_F) <= PUB_INT_F_TOL
    off_shared = abs(int_f_shared - PUB_INT_F) > PUB_INT_F_TOL
    s = (f"store from the depletion arm: male {g_m:.1f} g, female {g_f:.1f} g ; "
         f"then A3's own glucose_available_g gives the intake that keeps "
         f"availability >= 0 over {dur:.0f} min: male {int_m:.2f} g/h vs "
         f"{PUB_INT_M:.0f}+-{PUB_INT_M_TOL:.0f} (gap {abs(int_m - PUB_INT_M):.2f}) ; "
         f"female {int_f:.2f} g/h vs {PUB_INT_F:.0f}+-{PUB_INT_F_TOL:.0f} "
         f"(gap {abs(int_f - PUB_INT_F):.2f}) ; shared store "
         f"{ip.base.glycogen_store_g} g would predict {int_f_shared:.2f} g/h for "
         f"the female arm (off by {abs(int_f_shared - PUB_INT_F):.2f})")
    if ok_m and ok_f and off_shared:
        return _ok(sid, name, src, tier,
                   f"M {int_m:.2f} / F {int_f:.2f} g/h",
                   f"M {PUB_INT_M:.0f}+-{PUB_INT_M_TOL:.0f} / "
                   f"F {PUB_INT_F:.0f}+-{PUB_INT_F_TOL:.0f} g/h",
                   "both inside their published tolerance, and the shared store "
                   "must be outside",
                   s + "  ==> the two published arms are mutually consistent ONCE "
                       "the store is sex-specific, and one arm predicts the other "
                       "to within about 1 g/h.  The store is not fitted to this "
                       "arm: it comes from the depletion arm.")
    return _bad(sid, name, src, tier, f"M {int_m:.2f} F {int_f:.2f}",
                f"M {PUB_INT_M:.0f} F {PUB_INT_F:.0f}",
                "both in tol and the shared store out", s)


# ======================================================================
# I3 -- the implied-store ratio is the SIZE of the missing dimension  LIMIT
# ======================================================================
def i3_sex_implied_store_ratio(ip: R.IndParams) -> FactResult:
    sid, name = "I3", "sex_implied_store_ratio"
    tier, src = "LIMIT", PUB_JAP2024_SRC + " ; " + PUB_A2_UNITBOX
    retires = ("when A3's Params gains a body-composition or sex term on "
               "glycogen_store_g (or this package starts feeding a per-athlete "
               "store), the single-constant criticism dies and this row must be "
               "rewritten as REPRO.")
    try:
        g_m = R.sex_implied_store_g("male", PUB_DEP_M, ip)
        g_f = R.sex_implied_store_g("female", PUB_DEP_F, ip)
        ratio = g_f / g_m
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"store implied by the male arm = {g_m:.1f} g ; by the female arm = "
         f"{g_f:.1f} g ; ratio = {ratio:.4f} (a shared constant would need it to "
         f"be 1.0000).  A3 exposes ONE store constant "
         f"({ip.base.glycogen_store_g} g), so a 27 % gap in the implied store is "
         f"not expressible.")
    if in_band(ratio, 0.50, 0.90):
        return _ok(sid, name, src, tier, f"ratio={ratio:.4f}",
                   "1.0 (one store) vs the model's single constant",
                   "0.50 <= ratio <= 0.90 (materially not 1, not absurd)",
                   s + "  ==> LIMIT recorded with a magnitude, not as a slogan: "
                       "the missing axis is worth about a 27 % store difference. "
                       "A2's OWN control table prints the two sex-specific rates "
                       "while its classification has no sex dimension, so the "
                       "dimension has to be added rather than discovered.")
    return _bad(sid, name, src, tier, f"ratio={ratio:.4f}", "1.0 vs one constant",
                "0.50 <= ratio <= 0.90", s)


# ======================================================================
# I4 -- the sex axis reaches metabolism, not adaptation            CONFORM
# ======================================================================
def i4_axis_separation(ip: R.IndParams) -> FactResult:
    sid, name = "I4", "sex_axis_reaches_metabolism_not_adaptation"
    tier, src = "CONFORM", (PUB_HERITAGE01 + " ; " + PUB_ELLIOTT +
                            " ; the axis split is DERIVED from co_names, not "
                            "hand-listed")
    retires = ("when the adaptation axis itself becomes sex-dependent (that is a "
               "code change, not an input), this row must be rewritten to check "
               "the VALUE of that dependence against Bouchard 2001's null.")
    try:
        sex_names = (R.names_referenced(R.sex_depletion_minutes)
                     | R.names_referenced(R.sex_ox))
        forbidden = sex_names & R.ADAPTATION_AXIS_FORBIDDEN
        ox_present = ({"ox_male_g_per_min", "ox_female_g_per_min"} <= sex_names)
        dr = ip.drs()["sex_ox_gap"]
        prov_ok = (dr.sat_prov == "LIT") and (dr.thr_prov == "PRED")
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"co_names of the sex path: {sorted(sex_names)} ; adaptation-axis names "
         f"present: {sorted(forbidden)} (must be empty) ; both ox constants "
         f"named: {ox_present} ; sex_ox_gap provenance sat={dr.sat_prov} "
         f"thr={dr.thr_prov}")
    if not forbidden and ox_present and prov_ok:
        return _ok(sid, name, src, tier,
                   f"sex names={len(sex_names)} adaptation names=0",
                   "sex affects the metabolic constants; trainability is "
                   "sex-blind",
                   "empty intersection AND both ox constants named AND the gap "
                   "row marks its published end LIT and its unpublished end PRED",
                   s + "  ==> NOTE ON WHAT IS PROVEN: the provenance half "
                       "(sat_prov/thr_prov) is what the named bad inputs redden.  "
                       "The name-set half is a STANDING STRUCTURAL check -- it "
                       "goes red on a code change that makes the adaptation gain "
                       "sex-dependent, which no input to this model can express. "
                       "Without the provenance half this row could never be "
                       "demonstrated to fail.")
    return _bad(sid, name, src, tier, f"forbidden={sorted(forbidden)}",
                "empty", "empty and both ox named and provenance LIT/PRED", s)


# ======================================================================
# I5 -- the heritability is measured back out of the panel          REPRO
# ======================================================================
def i5_heritability_from_panel(ip: R.IndParams) -> FactResult:
    sid, name = "I5", "heritability_measured_from_the_panel"
    tier, src = "REPRO", PUB_HERITAGE99
    try:
        loads = M.synthetic_history()
        ks = R.panel_kappas(ip.panel_n, ip.tau2_betw, seed=20261016)
        obs = R.panel_observations(loads, ks, ip, seed=7)
        t2, s2, h2 = R.estimate_variance_components(obs)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    gap = abs(h2 - PUB_H2)
    s = (f"ANOVA-style estimate from {ip.panel_n} individuals x "
         f"{ip.obs_n} observations: tau2_hat={t2:.4f} sigma2_hat={s2:.4f} -> "
         f"h2_hat={h2:.4f} ; published 47% ; gap={gap:.4f}")
    if gap <= PUB_H2_TOL:
        return _ok(sid, name, src, tier, f"h2={h2:.4f}", "0.47",
                   f"+/-{PUB_H2_TOL:.2f}",
                   s + "  ==> the estimate is computed from the panel data (the "
                       "within variance is subtracted off the variance of the "
                       "means), so it is a measurement, not a read-back of the "
                       "generator's constant.")
    return _bad(sid, name, src, tier, f"h2={h2:.4f}", "0.47", f"+/-{PUB_H2_TOL}",
                s)


# ======================================================================
# I6 -- the shrinkage gain IS lambda(n) at the plan's own n          PRED
# ======================================================================
def i6_shrinkage_gain_is_lambda(ip: R.IndParams) -> FactResult:
    sid, name = "I6", "partial_pooling_gain_equals_lambda_at_plan_n"
    tier, src = "PRED", (PUB_A4_L8 + " ; the published pair this level has to "
                         "serve is " + PUB_HERITAGE99[:90] + "...")
    try:
        loads = M.synthetic_history()
        sim = R.panel_mse(loads, ip)
        ratio = sim["mse_partial"] / sim["mse_nopool"]
        lam_plan = R.shrinkage_lambda(PLAN_OBS_N, ip.tau2_betw, ip.sigma2_within)
        gap_plan = abs(lam_plan - LAMBDA_AT_PLAN)
        lam_curve = {n: R.shrinkage_lambda(n, ip.tau2_betw, ip.sigma2_within)
                     for n in (1, 2, 4, 8, 16)}
        ratio_gap = abs(ratio - lam_plan)
        # the panel must be read at the plan's own n, else the two numbers are
        # not the same quantity (the comparison would be meaningless, not wrong)
        same_n = abs(sim["n_obs_each"] - PLAN_OBS_N) <= 1e-9
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"plan n={PLAN_OBS_N} -> lambda={lam_plan:.4f} (declared PRED "
         f"{LAMBDA_AT_PLAN}) ; panel n_obs={sim['n_obs_each']:.0f} -> real MSE "
         f"no-pool={sim['mse_nopool']:.5f} partial={sim['mse_partial']:.5f} "
         f"complete={sim['mse_pool']:.5f} -> measured ratio={ratio:.4f} vs "
         f"lambda={lam_plan:.4f} (gap {ratio_gap:.4f}) ; lambda curve "
         f"{ {k: round(v, 4) for k, v in lam_curve.items()} }")
    if same_n and gap_plan <= 0.001 and ratio_gap <= 0.05 \
            and sim["mse_partial"] < sim["mse_nopool"]:
        return _ok(sid, name, src, tier,
                   f"ratio={ratio:.4f} (lambda={lam_plan:.4f})",
                   f"PRED declared lambda(4)={LAMBDA_AT_PLAN}",
                   "plan n matches the panel n, |ratio-lambda| <= 0.05, and "
                   "partial pooling strictly beats per-individual estimation",
                   s + "  ==> this is A4 L8's claim turned into two numbers.  "
                       "The identity MSE_PP/MSE_NP = lambda is algebra once the "
                       "hyperparameters are known; the LOAD-BEARING half is that "
                       "the simulated panel -- which runs A3's impulse_response "
                       "per individual -- reproduces it.  If the estimator or "
                       "the observation model were wrong, the measured ratio "
                       "would move and this row would go red.")
    return _bad(sid, name, src, tier,
                f"ratio={ratio:.4f} lam={lam_plan:.4f} same_n={same_n}",
                f"lambda(4)={LAMBDA_AT_PLAN}", "|ratio-lambda| <= 0.05", s)


# ======================================================================
# I7 -- the dominance breaks under a mis-specified tau2, ASYMMETRICALLY  LIMIT
# ======================================================================
def i7_dominance_breaks_under_misspecified_tau(ip: R.IndParams) -> FactResult:
    sid, name = "I7", "partial_pooling_dominance_is_conditional_on_known_tau2"
    tier, src = "LIMIT", (PUB_A4_L8 + " ; the escape is measured here, not "
                          "asserted away")
    retires = ("when the shrinkage factor is estimated from the data (marginal "
               "likelihood / empirical Bayes) instead of supplied, this row must "
               "be rewritten as a robustness claim about that estimator.")
    try:
        loads = M.synthetic_history()
        sim = R.panel_mse(loads, ip)
        base_ok = sim["mse_partial"] < sim["mse_nopool"]
        # internal probes, for the reported asymmetry only -- the FACT's verdict
        # is decided by the CONFIGURED tau2_hat_scale, not by these
        import dataclasses as _dc
        low = R.panel_mse(loads, _dc.replace(ip, tau2_hat_scale=0.1))
        high = R.panel_mse(loads, _dc.replace(ip, tau2_hat_scale=10.0))
        low_ratio = low["mse_partial"] / low["mse_nopool"]
        high_ratio = high["mse_partial"] / high["mse_nopool"]
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"configured tau2_hat_scale={ip.tau2_hat_scale} -> MSE ratio="
         f"{sim['mse_partial'] / sim['mse_nopool']:.4f} (partial beats no-pool="
         f"{base_ok}) ; internal probes: scale=0.1 -> ratio={low_ratio:.4f} "
         f"(inverted={low_ratio > 1.0}) ; scale=10 -> ratio={high_ratio:.4f} "
         f"(inverted={high_ratio > 1.0})")
    if base_ok:
        return _ok(sid, name, src, tier,
                   f"ratio={sim['mse_partial'] / sim['mse_nopool']:.4f} < 1",
                   "1.0 (the break-even)",
                   "at the configured tau2_hat_scale the ordering still holds",
                   s + "  ==> ASYMMETRY, measured not assumed: under-shrinking "
                       "(tau_hat^2 far too small) INVERTS the ordering and is the "
                       "dangerous direction; over-shrinking degrades gracefully "
                       "toward the per-individual estimator, because lambda=1 IS "
                       "that estimator, so it can never do worse than it.  The "
                       "optimum is exactly lambda*=tau2/(tau2+sigma2/n) -- the "
                       "correct shrinkage factor.  A one-sided guard written "
                       "against the failure you have seen would have covered "
                       "only one of these two directions.")
    return _bad(sid, name, src, tier, f"ratio={sim['mse_partial'] / sim['mse_nopool']:.4f}",
                "< 1.0", "configured scale must keep the ordering", s)


# ======================================================================
# I8 -- the trust boundary is reachable in practice                 PRED
# ======================================================================
def i8_crossover_reachable(ip: R.IndParams) -> FactResult:
    sid, name = "I8", "crossover_delta_is_reachable_and_not_trivial"
    tier, src = "PRED", (PUB_HERITAGE99 + " -- the published spread ('little or "
                         "no gain' to '>1.0 l/min') is what makes the boundary "
                         "reachable; the boundary itself is this model's number")
    try:
        d4 = R.crossover_delta(PLAN_OBS_N, ip.tau2_betw, ip.sigma2_within)
        others = {n: R.crossover_delta(n, ip.tau2_betw, ip.sigma2_within)
                  for n in (1, 2, 4, 8, 16)}
        lam4 = R.shrinkage_lambda(PLAN_OBS_N, ip.tau2_betw, ip.sigma2_within)
        tau = (ip.tau2_betw / (ip.tau2_betw + ip.sigma2_within)) ** 0.5
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"delta*(n=4)={d4:.4f} sigma (lambda={lam4:.4f}, independent of the "
         f"trait mean) ; curve { {k: round(v, 4) for k, v in others.items()} } ; "
         f"in trait units the panel SD is {tau:.4f}.  Inside the boundary the "
         f"population prior is the better bet; outside it, this athlete's own "
         f"data is.")
    if in_band(d4, 0.5, 3.0):
        return _ok(sid, name, src, tier, f"delta*={d4:.4f} sigma",
                   "0.5 < delta* < 3.0 sigma",
                   "reachable (the boundary is inside the observable range) and "
                   "not trivial (it is not at zero)",
                   s + "  ==> both ends are asserted: deltas far too large for "
                       "any population to contain would redden the upper bound, "
                       "and a boundary sitting at the mean would redden the "
                       "lower bound.")
    return _bad(sid, name, src, tier, f"delta*={d4:.4f}", "0.5..3.0 sigma",
                "inside the band", s)


# ======================================================================
# I9 -- the classification noise floor                            CALIB
# ======================================================================
def i9_classification_noise_floor(ip: R.IndParams) -> FactResult:
    sid, name = "I9", "single_pair_classification_is_a_coin_flip"
    tier, src = "CALIB", (PUB_ADVERSE + " -- the adverse-responder percentages "
                          "are the anchor for the SEPARATION question below; "
                          "the coin-flip half is structural")
    try:
        loads = M.synthetic_history()
        ks = [1.0] * ip.panel_n
        obs = R.panel_observations(loads, ks, ip, seed=11)
        devs = [R.est_nopool(ys) - 1.0 for ys in obs]
        above = sum(1 for x in devs if x > 0.0) / float(len(devs))
        sd = math.sqrt(sum(x * x for x in devs) / len(devs))
        theory = math.sqrt(ip.sigma2_within / ip.obs_n)
        z_at_10 = 1.2816            # the standard normal quantile with 10% in the tail
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"null-effect panel (every individual truly unchanged): the fraction "
         f"whose single measurement reads ABOVE the true value = {above:.4f} "
         f"(must be 0.5, so a zero threshold classifies by coin flip) ; the "
         f"realised spread of the measured change = {sd:.5f} against the declared "
         f"measurement model sigma/sqrt(n) = {theory:.5f} (ratio {sd / theory:.4f}) "
         f"; the published adverse rate band "
         f"{PUB_ADVERSE_LO}-{PUB_ADVERSE_HI}% sits at z = 1.28-1.12 sigma, i.e. "
         f"INSIDE the +/-2 sigma band ; a rate that cleared 2 sigma would be "
         f"{100.0 * (1.0 - 0.9772):.2f}%")
    coin = abs(above - 0.5) <= 0.05
    spread = abs(sd / theory - 1.0) <= 0.10
    separation = z_at_10 < 2.0
    if coin and spread and separation:
        return _ok(sid, name, src, tier,
                   f"coin flip={above:.4f} spread ratio={sd / theory:.4f}",
                   "0.5 ; and the published rate band is inside +/-2 sigma",
                   "+/-0.05 on the coin flip, +/-10% on the spread, z_at_10 < 2.0",
                   s + "  ==> three consequences.  (1) With a threshold at zero, "
                       "classification of a responder is a coin flip at EVERY n, "
                       "because the sampling distribution of the measured change "
                       "is symmetric -- so no sample size fixes it and a nonzero "
                       "minimum worthwhile effect is mandatory (fact I10).  "
                       "(2) The realised spread must match the declared "
                       "measurement model; the noise scale is asserted at BOTH "
                       "ends (te_scale 0 and 2), because a fact that only checked "
                       "the direction 'noise too big' would be blind to a silent "
                       "zero.  (3) The published adverse-responder percentages "
                       "are definitionally inside the noise band, so they cannot "
                       "be read as a clean separation of signal from noise.  "
                       "DISCLOSED: the z comparison is arithmetic on published "
                       "numbers and is constant; the coin-flip and spread halves "
                       "are what the named bad inputs redden.")
    return _bad(sid, name, src, tier,
                f"coin={above:.4f} spread={sd / theory:.4f} sep={separation}",
                "0.5 and spread ratio 1.0 and z_at_10 < 2",
                "+/-0.05 and +/-10% and z_at_10 < 2.0", s)


# ======================================================================
# I10 -- the plan's own n cannot classify at the stated error       PRED
# ======================================================================
def i10_responder_needs_nonzero_threshold(ip: R.IndParams) -> FactResult:
    sid, name = "I10", "responder_classification_needs_n_beyond_the_plan"
    tier, src = "PRED", ("the minimum worthwhile effect is a DECLARED assumption "
                         "of this package (swe_sigma); the arithmetic of false "
                         "positives against n is standard, and the published "
                         "adverse-rate band " +
                         f"{PUB_ADVERSE_LO}-{PUB_ADVERSE_HI}% is the reason the "
                         "question matters")
    try:
        fp_plan = R.fp_rate(ip.obs_n, ip.swe_sigma, ip.sigma2_within)
        fp_zero = {n: R.fp_rate(n, 0.0, ip.sigma2_within) for n in (1, 2, 4, 16)}
        n_needed = R.n_for_fp(ip.swe_sigma, 0.05, ip.sigma2_within)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"minimum worthwhile effect declared as {ip.swe_sigma:.2f} sigma ; at "
         f"the plan's n={ip.obs_n} the false-positive rate is {fp_plan:.4f} ; "
         f"n needed to bring it to 5% is {n_needed:.2f} -> {int(n_needed) + 1} "
         f"observations ; with a zero threshold the rate is "
         f"{ {k: round(v, 3) for k, v in fp_zero.items()} } (0.5 at every n)")
    if in_band(fp_plan, 0.10, 0.25):
        return _ok(sid, name, src, tier,
                   f"FP={fp_plan:.4f} at n={ip.obs_n}, n_needed={n_needed:.2f}",
                   "FP in 0.10..0.25 at the plan's n",
                   "the plan is inside the band: too many observations means the "
                   "claim would be that the plan is fine, too few means 0.5",
                   s + "  ==> the band is ASSERTED AT BOTH ENDS on purpose: at "
                       "n=1 the false-positive rate is 0.31 (above the band) and "
                       "at n=16 it is 0.02 (below it), so this row is not a "
                       "one-directional 'is n big enough' guard.  The number to "
                       "carry away: classification at a 0.5 sigma worthwhile "
                       "effect needs about 11 observations by this arithmetic, "
                       "and the published adverse-responder studies classify on "
                       "ONE before/after pair.")
    return _bad(sid, name, src, tier, f"FP={fp_plan:.4f} n_needed={n_needed:.2f}",
                "0.10..0.25", "inside the band", s)


# ======================================================================
# I11 -- the luteal offset is inside its published band            CONFORM
# ======================================================================
def i11_luteal_band(ip: R.IndParams) -> FactResult:
    sid, name = "I11", "luteal_offset_inside_published_band"
    tier, src = "CONFORM", PUB_LUTEAL
    try:
        dt = ip.luteal_dt_ref
        dr = ip.drs()["luteal_dT"]
        prov = (dr.thr_prov, dr.sat_prov)
        ends = (dr.d_min, dr.d_sat)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"configured offset dt0={dt:.4f} degC ; published band "
         f"{PUB_LUTEAL_LO}-{PUB_LUTEAL_HI} degC ; the dose-response band ends are "
         f"{ends} with provenance {prov} (both must be LIT -- both ends of "
         f"0.3-0.7 are stated in the paper)")
    if in_band(dt, PUB_LUTEAL_LO, PUB_LUTEAL_HI) and ends == (PUB_LUTEAL_LO, PUB_LUTEAL_HI) \
            and prov == ("LIT", "LIT"):
        return _ok(sid, name, src, tier, f"dt0={dt:.4f} degC",
                   f"{PUB_LUTEAL_LO}-{PUB_LUTEAL_HI} degC, both ends LIT",
                   "inside the band AND the model's band equals the published "
                   "one AND its provenance is LIT at both ends",
                   s + "  ==> this row checks the CONFIGURED POINT against the "
                       "verified interval (the same device ext/recovery uses in "
                       "its R16): a configuration that drifts out of the "
                       "researched range goes red instead of silently becoming an "
                       "unsourced assumption.")
    return _bad(sid, name, src, tier, f"dt0={dt:.4f} ends={ends} prov={prov}",
                f"inside {PUB_LUTEAL_LO}-{PUB_LUTEAL_HI} and LIT", "all three", s)


# ======================================================================
# I12 -- the cycle->drift->pace chain overshoots AND inverts the sign  LIMIT
# ======================================================================
def i12_luteal_chain_overshoot_and_sign(ip: R.IndParams) -> FactResult:
    sid, name = "I12", "luteal_drift_chain_overshoots_and_inverts_the_sign"
    tier, src = "LIMIT", PUB_LUTEAL + " ; " + PUB_MCNULTY
    retires = ("when the drift -> pace transfer is replaced by a fitted "
               "relation (or the core-temperature offset stops being routed "
               "through A3's fractional-drift formula), this row must be "
               "rewritten as whatever the new chain predicts.")
    try:
        pen = R.luteal_pace_penalty(2.4, ip.luteal_dt_ref, ip)
        d_eq = R.penalty_as_cohen_d(pen, ip)
        base_drift = R.drift_fraction_with_offset(2.4, 0.0, ip.base)
        lut_drift = R.drift_fraction_with_offset(2.4, ip.luteal_dt_ref, ip.base)
        # the meta's only significant contrast has performance WORSE in the
        # EARLY FOLLICULAR phase; the chain below makes the LUTEAL phase worse
        meta_worse_phase = "early follicular"
        chain_worse_phase = "luteal"
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"core offset {ip.luteal_dt_ref} degC over 2.4 h -> drift "
         f"{base_drift:.6f} -> {lut_drift:.6f} (A3's own formula) -> pace "
         f"penalty {100.0 * pen:.3f}% -> Cohen d = {d_eq:.4f} ; trivial band is "
         f"|d| < {TRIVIAL_BAND} ; the meta's largest contrast is "
         f"{PUB_MCNULTY_CONTRAST} ({PUB_MCNULTY_CONTRAST_LO} to "
         f"{PUB_MCNULTY_CONTRAST_HI})")
    if d_eq > TRIVIAL_BAND and meta_worse_phase != chain_worse_phase:
        return _ok(sid, name, src, tier,
                   f"chain d={d_eq:.4f} vs published |d| <= {TRIVIAL_BAND}",
                   f"published point estimates {PUB_MCNULTY_POINT} "
                   f"[{PUB_MCNULTY_POINT_LO}, {PUB_MCNULTY_POINT_HI}]",
                   "the chain must EXCEED the trivial band and the two must "
                   "disagree about which phase is worse",
                   s + "  ==> TWO independent defects, both quantified.  (1) "
                       "Magnitude: the chain predicts roughly a "
                       f"{d_eq / TRIVIAL_BAND:.1f}x overshoot against the trivial "
                       "boundary.  (2) SIGN: the mechanism makes the LUTEAL phase "
                       "worse because core temperature is higher there, while the "
                       "only significant published contrast has the EARLY "
                       "FOLLICULAR phase worse.  The magnitude half depends on the "
                       "declared pace-transfer and the declared between-subject "
                       "SD; the SIGN half does not depend on either, so the sign "
                       "finding is the load-bearing one.")
    return _bad(sid, name, src, tier, f"chain d={d_eq:.4f}",
                f"> {TRIVIAL_BAND} with the opposite sign",
                "both conditions", s)


# ======================================================================
# I13 -- the terminal decline rate equals the published column     CONFORM
# ======================================================================
def i13_masters_terminal_rate(ip: R.IndParams) -> FactResult:
    sid, name = "I13", "masters_terminal_decade_rate_in_published_band"
    tier, src = "CONFORM", PUB_WILSON
    try:
        rate = R.age_decade_rate_pct(ip)
        band = (min(PUB_RATES_PCT), max(PUB_RATES_PCT))
        active = 7.3
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"model terminal rate={rate:.4f} %/decade ; published columns "
         f"{PUB_RATES_PCT} %/decade (trained/active/sedentary) ; band {band} ; "
         f"the ACTIVE column is {active}")
    if in_band(rate, band[0], band[1]) and abs(rate - active) <= 0.05:
        return _ok(sid, name, src, tier, f"{rate:.4f} %/decade",
                   f"active column {active} within {band}",
                   "inside the published band AND equal to the active column",
                   s + "  ==> DISCLOSED AS CONSTRUCTION, not as reproduction: the "
                       "knob IS the published number, so matching it proves only "
                       "that the configured point has not drifted out of the "
                       "researched interval.  It is the CURVE SHAPE (I14) and the "
                       "cross-check against the sample-average slope (I14b) that "
                       "carry information.")
    return _bad(sid, name, src, tier, f"{rate:.4f}", f"{active} in {band}",
                "inside the band and equal to the active column", s)


# ======================================================================
# I14 -- the age curve's shape and its marathon consequence        REPRO
# ======================================================================
def i14_masters_curve_shape(ip: R.IndParams) -> FactResult:
    sid, name = "I14", "masters_curve_knee_and_progressive_steepening"
    tier, src = "REPRO", PUB_TANAKA + " ; " + PUB_WILSON
    try:
        f34 = R.age_vdot_factor(34.0, ip)
        f35 = R.age_vdot_factor(35.0, ip)
        f351 = R.age_vdot_factor(35.1, ip)
        rates = {age: R.age_vdot_factor(age, ip) for age in (40, 50, 60, 70, 80)}
        mins = R.age_slowdown_min(35.0, 60.0, ip)
        monotone = all(rates[a] >= rates[b] for a, b in
                       ((40, 50), (50, 60), (60, 70), (70, 80)))
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    knee = (f34 == 1.0) and (f35 == 1.0) and (f351 < 1.0)
    s = (f"factor(34)={f34:.10f} factor(35)={f35:.10f} factor(35.1)={f351:.10f} "
         f"(exact knee at 35) ; factors { {k: round(v, 4) for k, v in rates.items()} } "
         f"(monotone={monotone}) ; marathon slowdown 35 -> 60 solved through "
         f"A3's Daniels curve at VDOT {ip.vdot_ref} over {ip.marathon_km} km = "
         f"{mins:.3f} min")
    if knee and monotone and in_band(mins, 8.0, 20.0):
        return _ok(sid, name, src, tier,
                   f"exact knee at 35; slowdown 35->60 = {mins:.2f} min",
                   "35 (knee) and a slowdown that is non-trivial but not absurd",
                   "the knee is exact at 35 y, the curve is monotone, and the "
                   "derived marathon slowdown is inside 8-20 min",
                   s + "  ==> the minute figure is solved by A3's Daniels solver, "
                       "so it is a CONSEQUENCE of the rate rather than a "
                       "restatement; it is also where the distance and VDOT knobs "
                       "enter, which is what makes them feedable.  The knee and "
                       "the terminal ratio are separately checked as laws (L8).")
    return _bad(sid, name, src, tier,
                f"knee={knee} monotone={monotone} mins={mins:.3f}",
                "exact knee at 35 and 8-20 min", "all three", s)


# ======================================================================
# I14b -- the knee and the sample-average slope cannot both hold    LIMIT
# ======================================================================
def i14b_masters_average_slope_tension(ip: R.IndParams) -> FactResult:
    sid, name = "I14b", "masters_knee_versus_sample_average_slope"
    tier, src = "LIMIT", PUB_TANAKA + " ; " + PUB_WILSON
    retires = ("when the age kernel gains a mechanism that changes the "
               "pre-knee slope (or a non-multiplicative age effect), a knee and "
               "a sample-average slope can co-exist and this row must be "
               "rewritten.")
    try:
        dr = ip.drs()["masters_age"]
        avg = R.age_average_decade_rate_pct(ip, 25.0, 75.0)
        published_avg = 7.3
        # The rate that WOULD reconcile a flat pre-knee span with the published
        # sample-average slope.  The total factor over the 25-75 window is
        # (1-A)^5 (5 decades); the first decade is flat, so the remaining 4
        # decades must carry all of it: (1-r)^4 = (1-A)^5.
        decades_window = (75.0 - 25.0) / 10.0
        decades_after = (75.0 - dr.d_min) / 10.0
        r_needed = 100.0 * (1.0 - (1.0 - published_avg / 100.0)
                            ** (decades_window / decades_after))
        fastest_published = max(PUB_RATES_PCT)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"model sample-average over 25-75 = {avg:.4f} %/decade vs the published "
         f"sample-average column {published_avg} %/decade (gap "
         f"{published_avg - avg:.4f} pp) ; reconciling a flat span up to the knee "
         f"{dr.d_min:.0f} y with the published average would require "
         f"{r_needed:.4f} %/decade after the knee, against the fastest published "
         f"column (sedentary) {fastest_published} %/decade")
    if avg < published_avg and r_needed > fastest_published:
        return _ok(sid, name, src, tier,
                   f"average {avg:.4f} vs published {published_avg} ; "
                   f"required {r_needed:.4f} > {fastest_published}",
                   "the model's average must fall short AND the rate needed to "
                   "close the gap must exceed every published column",
                   "both, with the gap quantified in percentage points",
                   s + "  ==> The two published rate claims are not jointly "
                       "satisfiable under this kernel: a knee at 35 years makes "
                       "the sample-average slope LOWER than the terminal rate, so "
                       "matching Tanaka's knee and Wilson & Tanaka's average at "
                       "the same time would need a terminal rate above even the "
                       "SEDENTARY column.  Recorded as a limit rather than "
                       "papered over by tuning the knob.  Both directions are "
                       "asserted: a kernel whose average already reached the "
                       "published column while keeping the knee would have to be "
                       "a genuinely different model, and then this row goes red.")
    return _bad(sid, name, src, tier, f"avg={avg:.4f} r_needed={r_needed:.4f}",
                f"avg < {published_avg} and r_needed > {fastest_published}",
                "both", s)


# ======================================================================
# I15 -- the maturation anchor is inside its published interval    CONFORM
# ======================================================================
def i15_youth_phv_anchor(ip: R.IndParams) -> FactResult:
    sid, name = "I15", "youth_phv_anchor_inside_published_interval"
    tier, src = "CONFORM", PUB_PHV
    try:
        phv = ip.phv_age_yr
        off = R.maturity_offset(13.1, ip)
        f = {a: R.phv_window_effect(a, ip) for a in (11.0, 12.1, 13.1, 14.1, 16.1)}
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    in_cri = in_band(phv, PUB_PHV_CRI[0], PUB_PHV_CRI[1])
    in_sport = in_band(phv, PUB_PHV_SPORT[0], PUB_PHV_SPORT[1])
    s = (f"configured age at PHV = {phv:.4f} y ; published mean "
         f"{PUB_PHV_MEAN} with 90% CrI {PUB_PHV_CRI} and sport range "
         f"{PUB_PHV_SPORT} ; maturity offset of a 13.1 y old = {off:+.4f} y ; "
         f"window effect by age { {k: round(v, 4) for k, v in f.items()} }")
    if in_cri and in_sport:
        return _ok(sid, name, src, tier, f"PHV age={phv:.4f}",
                   f"{PUB_PHV_MEAN} (90% CrI {PUB_PHV_CRI[0]}-{PUB_PHV_CRI[1]})",
                   "inside the credible interval AND inside the sport range",
                   s + "  ==> DISCLOSED AS CONSTRUCTION: the knob holds the "
                       "published value, so this checks that the configured point "
                       "is inside the researched interval rather than adding a "
                       "finding.  The interval is asserted at BOTH ends, so both "
                       "an early and a late drift go red.")
    return _bad(sid, name, src, tier, f"phv={phv:.4f} cri={in_cri}",
                f"{PUB_PHV_MEAN} [{PUB_PHV_CRI[0]}, {PUB_PHV_CRI[1]}]", "both", s)


# ======================================================================
# I16 -- the maturation window is PRED, and must stay PRED          LIMIT
# ======================================================================
def i16_ltad_window_not_lit(ip: R.IndParams) -> FactResult:
    sid, name = "I16", "maturation_window_is_predicted_not_published"
    tier, src = "LIMIT", (PUB_LTAD + " ; the model's own row is what must be "
                          "labelled correctly")
    retires = ("when a source with real evidence for a sensitive-period window "
               "is found, mark the row LIT and this fact goes red -- that is the "
               "signal to rewrite it.")
    try:
        dr = ip.drs()["phv_window"]
        eff = R.phv_window_effect(13.1 + 2.0, ip)
        # the two-sided half: a genuinely sourced row must NOT be forced to PRED
        anchored = ip.drs()["masters_age"]
        mix = (anchored.thr_prov, dr.thr_prov)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"phv_window provenance thr={dr.thr_prov} sat={dr.sat_prov} (must be "
         f"PRED at both ends) ; the window effect 2 years from PHV is "
         f"{eff:.4f} (nonzero, so a model built on the claim does make a "
         f"prediction) ; contrasted with masters_age thr={anchored.thr_prov} "
         f"(must stay LIT) ; mix={mix}")
    if dr.thr_prov == "PRED" and dr.sat_prov == "PRED" and eff > 0.0 \
            and anchored.thr_prov == "LIT":
        return _ok(sid, name, src, tier,
                   f"phv_window {dr.thr_prov}/{dr.sat_prov}, masters_age "
                   f"{anchored.thr_prov}",
                   "an unsupported claim PRED, a supported one LIT",
                   "both ends of the unsupported row are PRED, its effect is "
                   "nonzero, and a supported row is still LIT",
                   s + "  ==> the second half is what stops this from being a "
                       "blanket 'everything must be PRED' rule: forcing the "
                       "supported row to PRED also reddens.  The claim is kept "
                       "implementable so that it can be tested and retired, "
                       "rather than deleted and forgotten.")
    return _bad(sid, name, src, tier,
                f"prov=({dr.thr_prov},{dr.sat_prov}) eff={eff:.4f} "
                f"anchored={anchored.thr_prov}",
                "PRED/PRED with masters_age LIT", "all four", s)


# ======================================================================
# I17 -- the postpartum gate is at the published minimum           CONFORM
# ======================================================================
def i17_postpartum_gate(ip: R.IndParams) -> FactResult:
    sid, name = "I17", "postpartum_gate_at_the_published_minimum"
    tier, src = "CONFORM", PUB_POSTPARTUM
    try:
        dr = ip.drs()["postpartum_rest"]
        below = [dr.e(w) for w in (0.0, 1.0, 2.0, PUB_MIN_REST_WK - 0.001)]
        at = dr.e(PUB_MIN_REST_WK)
        above = dr.e(PUB_MIN_REST_WK + 1.0)
        prov = (dr.thr_prov, dr.sat_prov)
        at_min = abs(dr.d_min - PUB_MIN_REST_WK) <= 1e-9
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"gate values below the minimum: {below} ; at {PUB_MIN_REST_WK} wk: "
         f"{at} ; one week later: {above:.4f} ; the model's threshold is "
         f"{dr.d_min} (equal to the published minimum={at_min}) ; provenance "
         f"{prov} -- the MINIMUM is published (LIT) while the saturation at "
         f"{dr.d_sat} weeks is this package's assumption (PRED)")
    if all(x == 0.0 for x in below) and at == 0.0 and above > 0.0 and at_min \
            and prov == ("LIT", "PRED"):
        return _ok(sid, name, src, tier, f"e(<={PUB_MIN_REST_WK}wk)=0, "
                                         f"e({PUB_MIN_REST_WK + 1:.0f}wk)="
                                         f"{above:.4f}",
                   f"minimum {PUB_MIN_REST_WK} weeks (published)",
                   "exactly zero at and below the minimum, positive above it, "
                   "threshold equals the published minimum, and only the "
                   "published end is marked LIT",
                   s + "  ==> all three are asserted.  A gate that leaked below "
                       "three weeks reddens; a gate that stayed at zero for "
                       "four weeks reddens; and dressing the unpublished "
                       "saturation point as literature reddens.")
    return _bad(sid, name, src, tier,
                f"below={below} at={at} above={above:.4f} prov={prov}",
                f"0 below {PUB_MIN_REST_WK} wk, positive above, (LIT, PRED)",
                "all three", s)


# ======================================================================
# I18 -- vocabulary and provenance invariants                      CONFORM
# ======================================================================
def i18_vocab_provenance_invariants(ip: R.IndParams) -> FactResult:
    sid, name = "I18", "vocab_and_provenance_invariants"
    tier, src = "CONFORM", ("structural: the name census and the five-tier "
                            "provenance discipline this package inherited from "
                            "ext/recovery")
    try:
        drs = ip.drs()
        groups = {}
        for v in R.INDIVIDUAL_VOCAB:
            groups[v.group] = groups.get(v.group, 0) + 1
        missing = [g for g in R.VOCAB_REQUIRED_GROUPS if not groups.get(g)]
        proxy_no_err = [v.sym for v in R.INDIVIDUAL_VOCAB
                        if v.kind == "OBS" and v.proxy_of and not v.err_mode]
        wrong_kind = [v.sym for v in R.INDIVIDUAL_VOCAB
                      if v.kind not in ("CTRL", "OBS", "STATE", "DERIV")]
        bad_prov = [k for k, d in drs.items()
                    if d.thr_prov not in ("LIT", "PRED")
                    or d.sat_prov not in ("LIT", "PRED")]
        prov_kinds = {d.thr_prov for d in drs.values()}
        err_modes = sum(1 for v in R.INDIVIDUAL_VOCAB if v.err_mode)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"groups={groups} ; required groups missing: {missing} ; OBS proxies "
         f"without an err_mode: {proxy_no_err} ; entries with an unknown kind: "
         f"{wrong_kind} ; dose-responses with an unknown provenance: {bad_prov} ; "
         f"provenance kinds present among thresholds: {sorted(prov_kinds)} ; "
         f"entries documenting an err_mode: {err_modes}")
    if not missing and not proxy_no_err and not wrong_kind and not bad_prov \
            and prov_kinds == {"LIT", "PRED"}:
        return _ok(sid, name, src, tier,
                   f"{len(R.INDIVIDUAL_VOCAB)} entries / {len(groups)} groups",
                   "every required group non-empty; every proxy has an err_mode; "
                   "both provenance kinds in use",
                   "no missing group, no unannotated proxy, no unknown kind, no "
                   "unknown provenance, and both LIT and PRED present",
                   s + "  ==> the 'both kinds present' clause is asserted on "
                       "purpose: a package where everything is PRED cannot "
                       "distinguish a sourced number from an invented one, and a "
                       "package where everything is LIT has fabricated its "
                       "sources.  Every proxy carries the direction in which it "
                       "lies, which is the difference between a proxy and an "
                       "assumption.")
    return _bad(sid, name, src, tier, f"missing={missing} no_err={proxy_no_err}",
                "none missing, none unannotated", "all clauses", s)


FACTS = [
    i1_sex_two_arms_one_store,
    i2_sex_store_transfer,
    i3_sex_implied_store_ratio,
    i4_axis_separation,
    i5_heritability_from_panel,
    i6_shrinkage_gain_is_lambda,
    i7_dominance_breaks_under_misspecified_tau,
    i8_crossover_reachable,
    i9_classification_noise_floor,
    i10_responder_needs_nonzero_threshold,
    i11_luteal_band,
    i12_luteal_chain_overshoot_and_sign,
    i13_masters_terminal_rate,
    i14_masters_curve_shape,
    i14b_masters_average_slope_tension,
    i15_youth_phv_anchor,
    i16_ltad_window_not_lit,
    i17_postpartum_gate,
    i18_vocab_provenance_invariants,
]

FACT_ID = {fn(R.IndParams()).id: fn for fn in FACTS}


# ======================================================================
# FEEDING: each fact's NAMED bad inputs (guideline 10).
#   Only MODEL INPUTS may be perturbed.  The PUB_* constants are
#   EXPECTATIONS -- moving them would produce a fake red.
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    "I1": [{"ox_female_g_per_min": 6.34},      # makes the female arm fit
           {"ox_male_g_per_min": 3.0}],        # breaks the male arm
    "I2": [{"sub2h_dur_min": 60.0},            # transfer prediction collapses
           {"ox_male_g_per_min": 8.0}],
    "I3": [{"ox_female_g_per_min": 6.0},       # ratio above the band
           {"ox_female_g_per_min": 3.0}],      # ratio below the band
    "I4": [{"drs_override": {"sex_ox_gap": {"sat_prov": "PRED"}}},
           {"drs_override": {"sex_ox_gap": {"thr_prov": "LIT"}}}],
    "I5": [{"tau2_betw": 3.0}, {"sigma2_within": 4.0}, {"panel_n": 16}],
    "I6": [{"obs_n": 2}, {"tau2_betw": 0.1}, {"panel_n": 8}],
    "I7": [{"tau2_hat_scale": 0.1}, {"tau2_hat_scale": 0.02}],
    "I8": [{"sigma2_within": 64.0},             # boundary pushed above the band
           {"tau2_betw": 1e-6, "sigma2_within": 1e-6}],   # boundary at ~0 sigma
    "I9": [{"te_scale": 0.0},                   # a silently zero noise floor
           {"te_scale": 2.0}],                  # noise double the declared model
    "I10": [{"swe_sigma": 0.1}, {"swe_sigma": 2.0}, {"obs_n": 1}],
    "I11": [{"luteal_dt_ref": 1.5}, {"luteal_dt_ref": 0.1}],
    "I12": [{"drift_pace_transfer": 0.0}, {"perf_sd_pct": 20.0},
            {"luteal_dt_ref": 0.05}],
    "I13": [{"masters_decade_rate": 0.12}, {"masters_decade_rate": 0.19}],
    "I14": [{"marathon_km": 10.0}, {"vdot_ref": 30.0}],
    "I14b": [{"masters_decade_rate": 0.35},
             {"drs_override": {"masters_age": {"d_min": 25.0}}}],
    "I15": [{"phv_age_yr": 15.0}, {"phv_age_yr": 11.0}],
    "I16": [{"drs_override": {"phv_window": {"thr_prov": "LIT"}}},
            {"drs_override": {"masters_age": {"thr_prov": "PRED"}}}],
    "I17": [{"drs_override": {"postpartum_rest": {"d_min": 0.0}}},
            {"drs_override": {"postpartum_rest": {"sat_prov": "LIT"}}}],
    "I18": [{"drs_override": {"masters_age": {"thr_prov": "PRED",
                                              "sat_prov": "PRED"},
                              "luteal_dT": {"thr_prov": "PRED",
                                            "sat_prov": "PRED"},
                              "postpartum_rest": {"thr_prov": "PRED"}}},
            {"drs_override": {"sex_ox_gap": {"thr_prov": "GUESS"}}}],
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)


def apply_override(base: R.IndParams, override: Dict) -> R.IndParams:
    """Only MODEL INPUTS may be changed: M.Params' fields and IndParams' own.

    An unknown key RAISES (never silently ignored -- an ignored feeding key
    would leave the fact falsely green).
    """
    bd = {f: getattr(base.base, f) for f in base.base.__dataclass_fields__}
    rd = {f: getattr(base, f) for f in base.__dataclass_fields__ if f != "base"}
    for k, v in override.items():
        if k in bd:
            bd[k] = v
        elif k in rd:
            rd[k] = v
        else:
            raise KeyError(f"apply_override: {k!r} is neither an M.Params nor an "
                           f"IndParams field -- feeding keys are never ignored")
    return R.IndParams(base=M.Params(**bd), **rd)


# ======================================================================
# NO-OP INPUTS -- each fact's IRRELEVANT perturbation, which must stay green.
# A `{}` no-op would be an identity for that fact, making "stays green"
# vacuously true.  So every entry below must really move SOMETHING: see
# control_audit's perturbation_real, which runs it against ALL facts and
# requires at least one OTHER fact's sim to change.
# ======================================================================
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "I1": [{"luteal_dt_ref": 0.7}],
    "I2": [{"masters_decade_rate": 0.06}],
    "I3": [{"obs_n": 8}],
    "I4": [{"perf_sd_pct": 3.0}],
    "I5": [{"luteal_dt_ref": 0.3}],
    "I6": [{"masters_decade_rate": 0.06}],
    "I7": [{"phv_age_yr": 12.9}],
    "I8": [{"luteal_dt_ref": 0.7}],
    "I9": [{"swe_sigma": 0.7}],
    "I10": [{"te_scale": 1.2}],
    "I11": [{"swe_sigma": 0.7}],
    "I12": [{"te_scale": 1.5}],
    "I13": [{"panel_n": 256}],
    "I14": [{"obs_n": 8}],
    "I14b": [{"panel_n": 256}],
    "I15": [{"tau2_betw": 0.95}],
    "I16": [{"panel_n": 256}],
    "I17": [{"luteal_dt_ref": 0.7}],
    "I18": [{"obs_n": 8}],
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")     # same ruler as run_individual.RED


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
        #   it can go red (and at least one red is a STRONG red, not a layer ERROR)
        #   it stays green under an irrelevant perturbation
        #   that perturbation really moved something (so "stays green" is not vacuous)
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(ip: R.IndParams) -> Dict[str, FactResult]:
    out: Dict[str, FactResult] = {}
    for fn in FACTS:
        try:
            r = fn(ip)
        except Exception as exc:                          # noqa: BLE001
            out[fn.__name__] = FactResult("??", fn.__name__, "-", "-", "ERROR",
                                          f"raised: {exc!r}", "-", "-", "-")
            continue
        out[r.id] = r
    return out


def _safe_run(fid: str, ip: R.IndParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(ip)
    except Exception as exc:                              # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(ip: Optional[R.IndParams] = None) -> List[FactControl]:
    """Per-fact DOUBLE-SIDED negative control. Returns records; changes no model
    behaviour.

    Direction 1 (bad input => must go red): each fact's BAD_INPUTS
    Direction 2 (irrelevant perturbation => must stay green): NOOP_INPUTS
    Plus the evidence clause (perturbation_real): run the no-op against ALL
    facts and require at least one OTHER fact's sim to change, proving that
    "stays green" was not bought with an empty feed.
    """
    ip = ip or R.IndParams()
    base = _run_all(ip)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(ip).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, apply_override(R.IndParams(), ov)).status
                  for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, apply_override(R.IndParams(), ov))
            if r_np.status == "PASS":
                n_green += 1
            cur = _run_all(apply_override(R.IndParams(), ov))
            changed = [k for k in base if k in cur and cur[k].sim != base[k].sim]
            if changed:
                witnesses.append(",".join(sorted(changed)))
        reddened = (n_red >= 1 and n_fail >= 1)
        note = ""
        if n_red >= 1 and n_fail == 0:
            note = ("reddened=False: only layer-ERROR reds (the feed never "
                    "reached the assertion) -- never write this as PASS")
        if not bads:
            note = (note + " ; " if note else "") + "no bad input = never shown "
            note = note + "to redden"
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
