"""
facts_biomechanics.py -- D4 biomechanics / gait: the reproduction + limitation set.

One-way dependency:  run_biomechanics.py -> facts_biomechanics.py ->
model_biomechanics.py -> sim/model.py (A3, read-only).

FACT TIERS
  REPRO  : an independent published quantitative relation is reproduced and NO
           parameter is fitted to it (a ratio that cancels the calibration).
  CONFORM: the model obeys a published number / structure.
  PRED   : the model's own testable prediction.  Never dressed up as literature.
  LIMIT  : a QUANTIFIED limitation of the model.  Carries `self_retires_when`,
           i.e. the observation that would retire it.
  (CALIB would mean "the published value is only a calibration anchor and is
   therefore not load-bearing".  Declared: VALR(delta) is CALIBRATED through the
   single PeerJ anchor -- which is why the pack asserts NO fact on that curve at
   the anchor point itself.  Asserting it would be a tautology.)

TAUTOLOGY SCAN (each fact was asked: "what input would make this FALSE?")
  * B1/B2 use RATIOS in which the calibration cancels entirely: at df_exp = 0 the
    touchdown-velocity ratio is (1+delta)^-1 with NO free parameter.  They can be
    made false by df_exp and p_stiff, and both directions are fed.
  * B5's optimum is not true by construction: a zero floor kills the interior
    minimum, and B17 shows the same structure two ways.
  * B7/B9 are STRUCTURAL (a sign flip / a band), and each is fed on BOTH sides.
  * B11's disagreement is not a tautology: it is false as soon as the threshold
    sits below the retrained value (or above both values).
  * The one place where a fact WOULD have been tautological (asserting
    VALR(7.5%) == 77.31 BW/s) is deliberately NOT written as a fact.

Every fact carries a NAMED BAD INPUT (BAD_INPUTS) and an IRRELEVANT perturbation
(NOOP_INPUTS) -- see run_biomechanics.py --selftest for the double-sided control.

PROVENANCE: the tiering follows ext/recovery/.  Each fact names one first-hand
source (DOI) and separates PROV from PRED inside the data structure, not in prose.
"""
from __future__ import annotations

import dataclasses
import math
import os
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import model_biomechanics as R  # noqa: E402

A = R.ANCHORS

# ----------------------------------------------------------------------
# PUBLISHED EXPECTATIONS.  These are NOT model inputs: they are what the
# model is compared against.  A bad input must perturb a MODEL INPUT, never a
# value in this block (otherwise the red would be manufactured).
# ----------------------------------------------------------------------
PUB_PEERJ_DELTA = A["peerj_delta"]                                    # +7.5%
PUB_PEERJ_VZ_RATIO = A["peerj_vz_post"] / A["peerj_vz_pre"]           # 0.9235
PUB_PEERJ_EXC_RATIO = A["peerj_exc_post"] / A["peerj_exc_pre"]        # 0.8961
PUB_PEERJ_K_RATIO = A["peerj_k_post"] / A["peerj_k_pre"]              # 1.1243
PUB_PEERJ_FSA_CHANGE = A["peerj_fsa_post"] - A["peerj_fsa_pre"]       # -4.53 deg
PUB_FARLEY_K_RATIO = A["farley_k_hi"] / A["farley_k_lo"]              # 2.3286
PUB_FARLEY_F_RATIO = A["farley_f_hi"] / A["farley_f_lo"]              # 1.8378
PUB_DAVIS_THR = A["davis_valr_thr"]                                   # 66 BW/s
PUB_BANDA = 0.05      # the published cadence-retraining band, lower end
PUB_BANDB = 0.10      # the published cadence-retraining band, upper end
PUB_CADENCE_BAND_SRC = ("the retraining literature prescribes a 5-10% cadence "
                        "increase: Petri 2026 doi:10.1186/s40798-026-01051-8 "
                        "('increasing cadence by 5-10%'), Figueiredo 2025 "
                        "doi:10.7759/cureus.90322 ('a moderate increase in cadence "
                        "(typically 5-10%)')")
PUB_ALMO_STEP_REL = A["almo_atf_rel_step"]                            # +11%
PUB_ALMO_BW_MILE = A["almo_atf_bw_per_mile"]                          # +47.7 BW
PUB_IMPLIED_BAND = (0.15, 0.45)     # a plausible per-step Achilles impulse, BW*s
PUB_CHAN_HR = A["chan_hr"]                                            # 0.38
PUB_CHAN_WEEKS = A["chan_weeks"]                                      # 2
PUB_CHAN_SRC = ("Chan 2017 AJSM doi:10.1177/0363546517736277 -- 320 novice runners, "
                "2 weeks of gait retraining with real-time visual feedback; "
                "'hazard ratio ... 0.38 (95% CI, 0.25-0.59), indicating a 62% lower "
                "injury risk'")
PUB_BRAMAH_OR_PER_DEG = A["bramah_or_per_deg"]                        # 1.8
PUB_KULMALA_EXCHANGE = (abs(A["kulmala_atf_ffs"] - A["kulmala_atf_rfs"])
                        / abs(A["kulmala_pf_ffs"] - A["kulmala_pf_rfs"]))   # 1.5
PUB_DUNK = None  # placeholder so the block stays easy to scan


# ======================================================================
@dataclass
class FactResult:
    id: str
    name: str
    source: str
    tier: str
    status: str            # PASS | FAIL | SKIP | ERROR
    sim: str
    published: str
    tol: str
    detail: str = ""
    self_retires_when: str = ""
    # ---- double-sided negative control (fields, not prose) ----
    bad_input_count: int = 0
    reddened_count: int = 0
    fail_count: int = 0
    noop_count: int = 0
    noop_green_count: int = 0
    reddened: bool = False
    noop_ok: bool = False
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


# ======================================================================
# B1 -- touchdown vertical velocity (REPRO, no fitted parameter)
# ======================================================================
def b1_touchdown_velocity(p: R.BiomechParams) -> FactResult:
    sid = "B1"
    name = "touchdown vertical velocity falls by 7.0% at +7.5% cadence"
    src = ("PeerJ 2020 doi:10.7717/peerj.9813 -- 'vertical velocities of the centre of "
           "gravity (CoG) (0.706 +- 0.115 m/s vs. 0.652 +- 0.091 m/s, P = 0.002) ... "
           "significantly decreased in the cadence retraining group'")
    ratio = R.ballistic_vz_ratio(p, PUB_PEERJ_DELTA)
    pub = PUB_PEERJ_VZ_RATIO
    tol = 0.010
    sim = f"vz_ratio={ratio:.6f} ({100*(ratio-1):+.3f}%)"
    pub_s = f"vz_ratio={pub:.6f} ({100*(pub-1):+.3f}%)"
    gap = abs(ratio - pub)
    if gap <= tol:
        return _ok(sid, name, src, "REPRO", sim, pub_s, f"+-{100*tol:.1f} pp",
                   f"ballistic flight-time ratio = {ratio:.6f}; |gap| = {100*gap:.3f} pp "
                   f"<= {100*tol:.1f} pp. NO parameter is fitted: at df_exp = "
                   f"{p.df_exp} the ratio is (1+delta)^-1 exactly, because "
                   f"t_flight = T_step - GCT and both scale with cadence in the same "
                   f"way. The assumed baseline cadence and contact time CANCEL, so this "
                   f"is a genuinely independent reproduction.",
                   "a study that measures the touchdown velocity AND the contact time at "
                   "two cadences in the SAME cohort -- that replaces the ballistic ratio "
                   "with a measured one")
    return _bad(sid, name, src, "REPRO", sim, pub_s, f"+-{100*tol:.1f} pp",
                f"|gap| = {100*gap:.3f} pp > {100*tol:.1f} pp -- the modelled "
                f"touchdown velocity does not match the published change.")


# ======================================================================
# B2 -- leg stiffness at +7.5% cadence, from FARLEY'S exponent (REPRO)
# ======================================================================
def b2_stiffness_from_farley(p: R.BiomechParams) -> FactResult:
    sid = "B2"
    name = "leg stiffness rises 10.6% at +7.5% cadence, from Farley's own exponent"
    src = ("PeerJ 2020 doi:10.7717/peerj.9813 (the change: 'lower extremity stiffness "
           "significantly increased (34.34 +- 7.08 kN/m vs. 38.61 +- 6.51 kN/m, "
           "P = 0.048)') x Farley & Gonzalez 1996 doi:10.1016/0021-9290(95)00029-1 "
           "('the stiffness of the leg spring increased by 2.3-fold from 7.0 to "
           "16.3 kN/m between the lowest and highest stride frequencies' over "
           "'26% below to 36% above the preferred stride frequency')")
    ratio = R.stiff_from_farley(p, PUB_PEERJ_DELTA)
    pub = PUB_PEERJ_K_RATIO
    tol = 0.025
    sim = f"k_ratio={ratio:.6f} ({100*(ratio-1):+.3f}%), p={p.p_stiff:.4f}"
    pub_s = f"k_ratio={pub:.6f} ({100*(pub-1):+.3f}%)"
    gap = abs(ratio - pub)
    exp = math.log(PUB_FARLEY_K_RATIO) / math.log(PUB_FARLEY_F_RATIO)
    det = (f"Farley's endpoints give the exponent p = ln({PUB_FARLEY_K_RATIO:.4f}) / "
           f"ln({PUB_FARLEY_F_RATIO:.4f}) = {exp:.4f} (no fitting); applying it to "
           f"PeerJ's +7.5% gives {100*(ratio-1):+.3f}% vs PeerJ's own "
           f"{100*(pub-1):+.3f}%. Two INDEPENDENT studies, zero fitted parameters; "
           f"|gap| = {100*gap:.3f} pp. A stride-frequency ratio and a step-rate ratio "
           f"differ by a constant factor, which cancels in the log ratio.")
    if gap <= tol:
        return _ok(sid, name, src, "REPRO", sim, pub_s, f"+-{100*tol:.1f} pp", det,
                   "a direct measurement of leg stiffness at two cadences in a "
                   "retraining cohort (PeerJ reports it before/after, not vs cadence)")
    return _bad(sid, name, src, "REPRO", sim, pub_s, f"+-{100*tol:.1f} pp",
                det + f" |gap| = {100*gap:.3f} pp > {100*tol:.1f} pp.",
                "a direct measurement of leg stiffness at two cadences in a "
                "retraining cohort (PeerJ reports it before/after, not vs cadence)")


# ======================================================================
# B3 -- the four routes to the same exponent DISAGREE (LIMIT)
# ======================================================================
def b3_exponent_routes_disagree(p: R.BiomechParams) -> FactResult:
    sid = "B3"
    name = "four published quantities imply four different duty-factor exponents"
    src = ("Farley & Gonzalez 1996 doi:10.1016/0021-9290(95)00029-1 x PeerJ 2020 "
           "doi:10.7717/peerj.9813 (three of its own reported changes)")
    routes = R.exponent_routes(p)
    spread = R.route_spread(routes)
    indep = abs(routes["farley"] - routes["peerj_k"])
    sim = (", ".join(f"{k}={v:+.6f}" for k, v in routes.items())
           + f"; spread={spread:.6f}; indep_gap={indep:.6f}")
    pub_s = "one exponent should satisfy all four quantities"
    tol = "spread > 0.10 and |farley - peerj_k| > 0.05"
    det = (f"Solving the model for the duty-factor exponent that each published change "
           f"REQUIRES: from Farley's stiffness exponent {routes['farley']:+.4f}, from "
           f"PeerJ's own stiffness change {routes['peerj_k']:+.4f} (both independent of "
           f"the assumed duty factor), from PeerJ's touchdown velocity "
           f"{routes['peerj_vz']:+.4f} and from PeerJ's CoG excursion "
           f"{routes['peerj_exc']:+.4f}. Spread = {spread:.4f}. The two routes that do "
           f"NOT depend on any assumed parameter still differ by {indep:.4f}. "
           f"=> a single spring-mass + ballistic description cannot satisfy all four; "
           f"at least one measurement or one structural assumption is wrong, and with "
           f"only these quantities the model cannot say which.")
    if spread > 0.10 and indep > 0.05 and None not in routes.values():
        return _ok(sid, name, src, "LIMIT", sim, pub_s, tol, det,
                   "a study that measures contact time (or duty factor) DIRECTLY at "
                   "two cadences; that converts the exponent from an inference into a "
                   "measurement and the four routes collapse to one two-way check")
    return _bad(sid, name, src, "LIMIT", sim, pub_s, tol,
                det + f" | the routes are consistent here (spread={spread:.4f}, "
                      f"indep_gap={indep:.4f}) -- if that ever happens with real "
                      f"first-hand data the limitation is retired.")


# ======================================================================
# B4 -- the SAME study's own two numbers contradict each other (LIMIT)
# ======================================================================
def b4_peerj_internal_tension(p: R.BiomechParams) -> FactResult:
    sid = "B4"
    name = "PeerJ's own velocity and excursion changes imply different exponents"
    src = ("PeerJ 2020 doi:10.7717/peerj.9813 -- both numbers are from the SAME "
           "measurement session ('vertical velocities of the CoG (0.706 +- 0.115 m/s vs. "
           "0.652 +- 0.091 m/s)' and 'vertical excursions of the CoG (0.077 +- 0.01 m "
           "vs. 0.069 +- 0.008 m)')")
    rows = []
    for g in (0.30, 0.36, 0.42):
        # g is the target DUTY FACTOR; recover the corresponding baseline contact
        # time at the reference cadence (DF = GCT*CAD/120) and re-solve the routes.
        q = dataclasses.replace(p, gct0_s=g * 120.0 / p.cad0)
        rr = R.exponent_routes(q)
        rows.append((round(q.df0(), 3), rr["peerj_vz"], rr["peerj_exc"]))
    gaps = [(a, b) for _, a, b in rows]
    sim = "; ".join(f"DF0={d}: vz={a:+.4f} exc={b:+.4f} gap={a-b:+.4f}"
                    for d, a, b in rows)
    pub_s = "the two changes must imply the same exponent"
    tol = "exc < vz at every DF0 and |gap| > 0.05"
    ok = all((a is not None and b is not None and b < a and (a - b) > 0.05)
             for a, b in gaps)
    det = ("Under the ballistic model the CoG excursion is the SQUARE of the touchdown "
           "velocity, so the two published ratios over-determine one exponent. They "
           "imply " + ", ".join(f"{a:+.4f} vs {b:+.4f} at DF0={d}" for d, a, b in rows)
           + ". The excursion-implied exponent is negative (the excursion fell MORE "
             "than the square of the velocity change allows) while the velocity-implied "
             "one is positive, and the sign of that disagreement survives every "
             "plausible duty factor.")
    if ok:
        return _ok(sid, name, src, "LIMIT", sim, pub_s, tol, det,
                   "a direct measurement of the CoG excursion AND the touchdown "
                   "velocity in the same step (force plate + marker data), which would "
                   "show whether the quadratic ballistic relation holds in a "
                   "retraining cohort at all")
    return _bad(sid, name, src, "LIMIT", sim, pub_s, tol, det + " | the two routes AGREE "
                "here, so the tension is a property of the published pair, not the model.")


# ======================================================================
# B5 -- the NON-MONOTONE optimum (PRED: the domain's own prediction)
# ======================================================================
def b5_nonmonotone_optimum(p: R.BiomechParams) -> FactResult:
    sid = "B5"
    name = ("per-km loading-rate exposure is NON-MONOTONE in cadence: an interior "
            "optimum exists above the runner's preferred cadence")
    src = ("model's own prediction (PRED). Its two ingredients are first-hand: the "
           "per-step rate falls with cadence (PeerJ 2020 doi:10.7717/peerj.9813) while "
           "the number of steps per km rises (arithmetic identity v = CAD * Lstep)")
    d_star, interior = R.optimal_delta(p)
    e0 = R.exposure_per_km(0.0, p)
    e_hi = R.exposure_per_km(1.0, p)
    e_star = R.exposure_per_km(d_star, p) if interior else float("nan")
    sim = (f"delta*={d_star if d_star is None else round(d_star,6)} interior={interior} "
           f"E(0)={e0:.4f} E(delta*)={e_star:.4f} E(1.0)={e_hi:.4f}")
    pub_s = "no published value (PRED)"
    tol = "0.10 <= delta* <= 0.25 and E(delta*) < E(0)"
    det = (f"E_km(delta) = VALR(delta) * steps_per_km(delta); the first factor falls, the "
           f"second rises, so distinct cadences produce the same exposure from opposite "
           f"sides. Interior optimum at delta* = "
           f"{'None' if d_star is None else format(100*d_star, '.2f') + '%'}, where "
           f"E = {e_star:.1f} against {e0:.1f} at the preferred cadence and {e_hi:.1f} at "
           f"+100%. The optimum is NOT identified by this round's data: it rides on "
           f"min_rise_s (the shortest possible time to the active peak), for which no "
           f"first-hand value was obtained, and across the admissible floor interval it "
           f"moves. What IS robust is that the optimum exists and lies better than the "
           f"preferred cadence.")
    if interior and d_star is not None and 0.10 <= d_star <= 0.25 and e_star < e0:
        return _ok(sid, name, src, "PRED", sim, pub_s, tol, det,
                   "a directly measured VALR-vs-cadence curve over +0% to +20% in one "
                   "cohort, which would measure the floor instead of inferring it")
    return _bad(sid, name, src, "PRED", sim, pub_s, tol,
                det + " | the model is monotone or the optimum is outside the band at "
                      "these parameters.")


# ======================================================================
# B6 -- crossing the published injury-risk threshold (PRED)
# ======================================================================
def b6_threshold_crossing(p: R.BiomechParams) -> FactResult:
    sid = "B6"
    name = ("the prescribed 5-10% cadence band does NOT reach the published "
            "injury-risk loading-rate threshold from this baseline")
    src = ("Davis 2015/2016 BJSM doi:10.1136/bjsports-2015-094579 ('When VALR was >66.0 "
           "body weight (BW)/s, the odds of being DX_INJ were 2.72') x PeerJ 2020 "
           "doi:10.7717/peerj.9813 baseline (91.59 BW/s) x " + PUB_CADENCE_BAND_SRC)
    d_cross = R.delta_to_reach_valr(PUB_DAVIS_THR, p)
    sim = f"delta_to_reach_66BW_s={d_cross:.6f} ({100*d_cross:+.3f}%)"
    pub_s = (f"published cadence band = [{100*PUB_BANDA:.0f}%, {100*PUB_BANDB:.0f}%]")
    tol = "0.15 <= delta_cross <= 0.35"
    det = (f"A cohort sitting at the PeerJ baseline (91.59 BW/s) needs "
           f"{100*d_cross:+.1f}% cadence to fall below Davis's 66 BW/s. Every published "
           f"protocol band is [5%, 10%], so the model predicts that a coach following "
           f"the literature cannot move this runner below the published risk threshold "
           f"with cadence alone. Two first-hand numbers, one arithmetic consequence.")
    if 0.15 <= d_cross <= 0.35:
        return _ok(sid, name, src, "PRED", sim, pub_s, tol, det,
                   "a cohort whose baseline VALR is only slightly above 66 BW/s (the "
                   "crossing then falls inside the protocol band and this stops being a "
                   "gap)")
    return _bad(sid, name, src, "PRED", sim, pub_s, tol,
                det + f" | delta_cross = {100*d_cross:.2f}% is outside the asserted band.")


# ======================================================================
# B7 -- foot strike has no scalar verdict (CONFORM, a sign flip)
# ======================================================================
def b7_foot_strike_sign_flip(p: R.BiomechParams) -> FactResult:
    sid = "B7"
    name = ("changing the landing pattern is NOT uniformly good: the knee channel falls "
            "while the Achilles channel rises, and the verdict flips with the weighting")
    src = ("Kulmala 2013 MSSE doi:10.1249/mss.0b013e31829efcf7 -- 'FFS demonstrated lower "
           "patellofemoral contact force ... (4.3 +- 1.2 vs 5.1 +- 1.1 body weight, "
           "P = 0.029) ... At the ankle level, FFS showed higher plantarflexor moment "
           "(3.12 +- 0.40 vs 2.54 +- 0.37 N*m*kg-1; P = 0.001) and Achilles tendon force "
           "(6.3 +- 0.8 vs 5.1 +- 1.3 body weight; P = 0.002)'")
    c = R.fs_channels(p)
    flip = R.fs_verdict_flip_weight_ratio(p)
    kw, aw = p.fs_knee_weight, p.fs_atf_weight
    if kw == 0.0 or aw == 0.0:
        # a degenerate weighting: the scalar is driven by ONE channel only, so the
        # verdict can no longer flip with the ratio -- which is exactly what the bad
        # inputs are meant to expose.
        lo = hi = R.fs_channels(p)
    else:
        lo = R.fs_channels(dataclasses.replace(p, fs_atf_weight=aw * 0.5))
        hi = R.fs_channels(dataclasses.replace(p, fs_atf_weight=aw * 2.0))
    sim = (f"pf_rel={c.pf_rel:+.6f} atf_rel={c.atf_rel:+.6f} "
           f"exchange={c.knee_achilles_exchange:.4f} flip_w_ratio={flip:.6f} "
           f"w_knee={kw} w_atf={aw} "
           f"verdict(w_atf/2)={lo.verdict_sign} verdict(w_atf*2)={hi.verdict_sign}")
    pub_s = f"one operation cannot improve both channels (exchange = {PUB_KULMALA_EXCHANGE:.2f})"
    tol = "pf_rel < 0 < atf_rel ; 0.1 < flip < 10 ; the two verdicts differ"
    det = (f"The same operation (rearfoot -> forefoot) moves the patellofemoral force "
           f"{100*c.pf_rel:+.1f}% and the Achilles force {100*c.atf_rel:+.1f}%. A single "
           f"scalar verdict exists only if the channels are weighted: the sign flips at "
           f"w_atf/w_knee = {flip:.3f}, i.e. whenever the Achilles channel is weighted "
           f"less than {100*flip:.0f}% of the knee channel the answer is 'better', and "
           f"above that it is 'worse'. => 'is forefoot better?' is not a question the "
           f"domain can answer without naming the weighting; the model refuses to. "
           f"(The flip ratio itself is fixed by the published pair, not by a knob; the "
           f"clause the bad inputs attack is the verdict difference, and a degenerate "
           f"weighting on either channel destroys it.)")
    if c.pf_rel < 0.0 < c.atf_rel and 0.1 < flip < 10.0 and lo.verdict_sign != hi.verdict_sign:
        return _ok(sid, name, src, "CONFORM", sim, pub_s, tol, det,
                   "a published study that reports the two channels with a stated "
                   "weighting (e.g. a functional outcome that trades them off)")
    return _bad(sid, name, src, "CONFORM", sim, pub_s, tol,
                det + " | the channels do not trade off at these settings.")


# ======================================================================
# B8 -- the per-mile Achilles channel is consistent with the published pair
# ======================================================================
def b8_per_mile_achilles_channel(p: R.BiomechParams) -> FactResult:
    sid = "B8"
    name = ("Almonroeder's two published numbers imply a per-step Achilles impulse "
            "inside the physiological band")
    src = ("Almonroeder 2013 doi:10.1007/s10439-013-0819-1 -- 'runners with a NRFS "
           "pattern experienced 11% greater Achilles tendon impulse each step (p = "
           "0.05) ... This difference equates to an additional 47.7 body weights for "
           "each mile run with a NRFS pattern.' and 'the estimated number of steps per "
           "mile were similar between groups'")
    implied = R.implied_baseline_atf_impulse_bw_s(p)
    lo_b, hi_b = PUB_IMPLIED_BAND
    sim = f"implied_baseline_atf_impulse={implied:.6f} BW*s (steps/mile={p.steps_per_mile_ref:.1f})"
    pub_s = (f"band [{lo_b:.2f}, {hi_b:.2f}] BW*s -- a plausible per-step Achilles "
             f"impulse for a treadmill runner")
    tol = f"{lo_b:.2f} <= implied <= {hi_b:.2f}"
    det = (f"+{PUB_ALMO_BW_MILE:.1f} BW per mile at +{100*PUB_ALMO_STEP_REL:.0f}% per step "
           f"implies a baseline of {PUB_ALMO_BW_MILE/PUB_ALMO_STEP_REL:.2f} BW of "
           f"Achilles impulse per mile, which over {p.steps_per_mile_ref:.0f} steps is "
           f"{implied:.4f} BW*s per step. The paper's own three quantities are therefore "
           f"mutually consistent and the implied impulse is physiologically plausible.")
    if lo_b <= implied <= hi_b:
        return _ok(sid, name, src, "CONFORM", sim, pub_s, tol, det,
                   "a first-hand measurement of the per-step Achilles impulse")
    return _bad(sid, name, src, "CONFORM", sim, pub_s, tol,
                det + f" | implied impulse {implied:.4f} BW*s is outside the band.")


# ======================================================================
# B9 -- the reference runner's configuration is self-consistent
# ======================================================================
def b9_reference_configuration(p: R.BiomechParams) -> FactResult:
    sid = "B9"
    name = ("reference configuration: step length, duty factor, active peak above the "
            "published impact peak, one free input, rearfoot label")
    src = ("PeerJ 2020 doi:10.7717/peerj.9813 (impact peak 1.86 BW at 91.59 BW/s, a "
           "prevailing rearfoot cohort) x Bovalino 2021 doi:10.1186/s40798-021-00369-9 "
           "('79% of long-distance overground runners rearfoot strike early, with "
           "prevalence rising to 86% with increased distance') x Altman & Davis 2012 "
           "doi:10.1016/j.gaitpost.2011.09.104 (FSA = 'the angle of the foot with respect "
           "to the ground in the sagittal plane')")
    k = R.kinematics(0.0, p)
    f_act = R.active_peak_bw(p, 0.0)
    gap = f_act - A["peerj_impact_pre"]
    label = R.fs_label(p.fsa0_deg * (-1 if p.fsa_convention_flip else 1), p)
    fin = R.free_inputs(p)
    sim = (f"Lstep={k.lstep_m:.6f} m SL={k.stride_m:.6f} m DF={k.df:.6f} "
           f"F_act={f_act:.6f} BW F_act-VIP={gap:.6f} BW label={label} free={fin}")
    pub_s = ("Lstep in [1.25, 1.55] m ; DF in (0, 0.5) ; F_act > VIP=1.86 BW and the gap "
             "in (0.10, 0.70) BW ; label = RFS ; free inputs = (CAD,)")
    tol = "all five clauses"
    ok = (1.25 <= k.lstep_m <= 1.55 and 2.5 <= k.stride_m <= 3.1
          and 0.0 < k.df < 0.5
          and f_act > A["peerj_impact_pre"] and 0.10 < gap < 0.70
          and label == "RFS" and fin == ("CAD",))
    det = (f"At {p.v_ref_m_per_min:.0f} m/min and {p.cad0:.0f} steps/min the step is "
           f"{k.lstep_m:.3f} m (stride {k.stride_m:.3f} m) and the duty factor is "
           f"{k.df:.3f}, i.e. a flight phase exists. The impulse constraint with a "
           f"half-sine force curve pins the ACTIVE peak to pi/(4*DF) = {f_act:.3f} BW, "
           f"which must sit ABOVE the published impact transient of "
           f"{A['peerj_impact_pre']:.2f} BW for the transient to be a transient "
           f"(gap {gap:+.3f} BW). The reference runner is labelled {label} and the model "
           f"has exactly one free input, {fin}.")
    if ok:
        return _ok(sid, name, src, "CONFORM", sim, pub_s, tol, det,
                   "a measured duty factor (or contact time) for the reference cohort: "
                   "the assumed baseline is then replaced by a measurement, and the "
                   "reference configuration stops being an assumption")
    return _bad(sid, name, src, "CONFORM", sim, pub_s, tol,
                det + " | at least one clause fails.",
                "a measured duty factor (or contact time) for the reference cohort: "
                "the assumed baseline is then replaced by a measurement, and the "
                "reference configuration stops being an assumption")


# ======================================================================
# B10 -- the cadence operator has NO channel to the landing angle (LIMIT)
# ======================================================================
def b10_no_cadence_footstrike_channel(p: R.BiomechParams) -> FactResult:
    sid = "B10"
    name = ("the cadence operator has no channel to the foot strike angle, so the model "
            "cannot reproduce PeerJ's landing-angle change")
    src = ("PeerJ 2020 doi:10.7717/peerj.9813 -- 'foot angles (18.27 +- 5.59 deg vs. "
           "13.74 +- 2.82 deg, P = 0.003) ... significantly decreased in the cadence "
           "retraining group' (a CADENCE intervention that moved the LANDING angle)")
    model_change = R.fsa_at(PUB_PEERJ_DELTA, p) - R.fsa_at(0.0, p)
    gap = abs(model_change - PUB_PEERJ_FSA_CHANGE)
    sim = f"model_dFSA={model_change:+.6f} deg  published_dFSA={PUB_PEERJ_FSA_CHANGE:+.2f} deg  gap={gap:.6f} deg"
    pub_s = f"published change = {PUB_PEERJ_FSA_CHANGE:+.2f} deg"
    tol = "2.0 < gap < 6.0 deg"
    det = (f"The model's cadence operator moves the loading rate, the flight time and "
           f"the step count, but it has NO term that moves the landing angle "
           f"(fsa_cad_coupling_deg_per_pct = {p.fsa_cad_coupling_deg_per_pct}), so it "
           f"predicts {model_change:+.2f} deg against the published "
           f"{PUB_PEERJ_FSA_CHANGE:+.2f} deg. The discrepancy is the point: in the data "
           f"the two control axes are NOT independent, so the model's separation of "
           f"OMEGA_CAD and OMEGA_FS is an idealisation, and the discrepancy is the "
           f"measured size of that idealisation.")
    if 2.0 < gap < 6.0:
        return _ok(sid, name, src, "LIMIT", sim, pub_s, tol, det,
                   "a study that manipulates cadence with the landing angle "
                   "instrumented step-by-step, giving the coupling a measured slope")
    return _bad(sid, name, src, "LIMIT", sim, pub_s, tol,
                det + f" | gap = {gap:.2f} deg is outside (2.0, 6.0).")


# ======================================================================
# B11 -- the loading-rate threshold does not explain the RCT (LIMIT, headline)
# ======================================================================
def b11_threshold_vs_rct(p: R.BiomechParams) -> FactResult:
    sid = "B11"
    name = ("the only first-hand loading-rate -> injury bridge (a 66 BW/s threshold) "
            "predicts NO reclassification in the cohort where an RCT halved injuries")
    src = ("Davis 2015/2016 doi:10.1136/bjsports-2015-094579 (threshold 66 BW/s, OR 2.72) "
           "x Chan 2017 doi:10.1177/0363546517736277 (" + PUB_CHAN_SRC + ") x PeerJ 2020 "
           "doi:10.7717/peerj.9813 (retrained value 77.31 BW/s)")
    pre = A["peerj_valr_pre"]
    post = A["peerj_valr_post"]
    flag_pre = R.valr_threshold_flag(pre, p)
    flag_post = R.valr_threshold_flag(post, p)
    unaccounted = 1.0 - PUB_CHAN_HR
    refused = False
    try:
        R.valr_odds_ratio_slope(p, post)
    except NotImplementedError:
        refused = True
    sim = (f"thr={p.valr_thr_bw_s:.1f} BW/s flag(91.59)={flag_pre} flag(77.31)={flag_post} "
           f"slope_refused={refused} unaccounted_injury_reduction={unaccounted:.6f}")
    pub_s = (f"Chan's hazard ratio = {PUB_CHAN_HR:.2f} (a {100*unaccounted:.0f}% lower "
             f"injury risk in the retrained group)")
    tol = "flag at both values = True (no reclassification) and the slope must be refused"
    det = (f"Both the baseline (91.59 BW/s) and the retrained value (77.31 BW/s) sit ABOVE "
           f"the published {p.valr_thr_bw_s:.0f} BW/s threshold, so the model's only "
           f"first-hand loading-rate risk bridge classifies both as elevated and "
           f"predicts no reduction at all -- while the RCT measured a "
           f"{100*unaccounted:.0f}% reduction. There is no first-hand slope (odds per "
           f"BW/s) to turn the threshold into a dose-response, and the model REFUSES to "
           f"invent one. This is the 'proxy -> injury outcome' link that the audit "
           f"(A2:260) says is missing: the model can show that the link, as far as "
           f"first-hand data goes, DISAGREES with the intervention evidence.")
    if flag_pre and flag_post and refused:
        return _ok(sid, name, src, "LIMIT", sim, pub_s, tol, det,
                   "a prospective study reporting the odds (or hazard) as a CONTINUOUS "
                   "function of the loading rate -- that would give the slope and make "
                   "the level of the threshold irrelevant")
    return _bad(sid, name, src, "LIMIT", sim, pub_s, tol,
                det + " | at these parameters the threshold channel is not vacuous.")


# ======================================================================
# B12 -- the sign of the trunk-lean cue is NOT determined (LIMIT)
# ======================================================================
def b12_trunk_lean_sign_undetermined(p: R.BiomechParams) -> FactResult:
    sid = "B12"
    name = "the model refuses to recommend a trunk-lean direction"
    src = ("Bramah 2018 doi:10.1177/0363546518793657 ('injured runners demonstrated "
           "greater contralateral pelvic drop (CPD) and forward trunk lean at "
           "midstance') x Folland 2017 doi:10.1249/mss.0000000000001245 ('four variables "
           "(minimum horizontal pelvis velocity, shank touchdown angle, duty factor, and "
           "trunk forward lean) combined to explain 31% of the variability in "
           "performance')")
    sign = R.tl_recommendation_sign(p)
    sim = f"tl_recommendation_sign={sign}"
    pub_s = "no signed first-hand effect on the PERFORMANCE side; the injury side gives +1"
    tol = "sign == 0"
    det = ("One first-hand source associates GREATER forward trunk lean with being "
           "classified injured; the other puts trunk lean among the predictors of "
           "performance WITHOUT reporting its sign. A coach hears 'lean forward' as "
           "advice; with these two sources the sign is simply not determined, so the "
           "model emits 0 (no recommendation) instead of a guess. The declared control "
           "TL_tgt exists in the vocabulary and is NOT load-bearing.")
    if sign == 0:
        return _ok(sid, name, src, "LIMIT", sim, pub_s, tol, det,
                   "a study reporting the SIGNED association between trunk lean and "
                   "either outcome")
    return _bad(sid, name, src, "LIMIT", sim, pub_s, tol,
                det + f" | sign = {sign}: a direction is being asserted without a source.")


# ======================================================================
# B13 -- the pelvic-drop channel (PRED, from a real published slope)
# ======================================================================
def b13_cpd_channel(p: R.BiomechParams) -> FactResult:
    sid = "B13"
    name = "a 3 degree contralateral pelvic drop reduction multiplies the injury odds by 0.17"
    src = ("Bramah 2018 doi:10.1177/0363546518793657 -- 'CPD was found to be the most "
           "important variable predicting the classification ... for every 1 deg increase "
           "in pelvic drop, there was an 80% increase in the odds of being classified as "
           "injured'")
    or_3 = R.cpd_odds_ratio(p, A["bramah_cpd_inj"], A["bramah_cpd_target"])
    or_1 = R.cpd_odds_ratio(p, A["bramah_cpd_inj"], A["bramah_cpd_inj"] - 1.0)
    or_5 = R.cpd_odds_ratio(p, A["bramah_cpd_inj"], A["bramah_cpd_inj"] - 5.0)
    sim = (f"OR_per_deg={p.cpd_or_per_deg:.4f} OR(-1deg)={or_1:.6f} OR(-3deg)={or_3:.6f} "
           f"OR(-5deg)={or_5:.6f}")
    pub_s = "a multiplicative odds model with a published per-degree coefficient"
    tol = "0.05 <= OR(-3deg) <= 0.25 and OR strictly decreasing in the degrees removed"
    det = (f"This is the ONLY control in the pack whose first-hand source is a real slope "
           f"(an odds ratio per degree) rather than a threshold or a relative change, so "
           f"it can produce a continuous dose-response: 1 deg = x{or_1:.3f}, 3 deg = "
           f"x{or_3:.3f}, 5 deg = x{or_5:.3f}. PRED, not LIT: Bramah's model is a "
           f"cross-sectional classification, not a causal estimate, and log-linearity is "
           f"assumed. With that caveat it is the strongest actionable statement the pack "
           f"can make about a proximal control.")
    if 0.05 <= or_3 <= 0.25 and or_5 < or_3 < or_1 < 1.0:
        return _ok(sid, name, src, "PRED", sim, pub_s, tol, det,
                   "a prospective pelvic-retraining trial reporting an injury odds ratio")
    return _bad(sid, name, src, "PRED", sim, pub_s, tol,
                det + f" | OR(-3deg) = {or_3:.4f} is outside the asserted band.")


# ======================================================================
# B14 -- a linear dose-response cannot hold Chan's 2-week protocol (LIMIT)
# ======================================================================
def b14_dose_response_vs_chan(p: R.BiomechParams) -> FactResult:
    sid = "B14"
    name = "the linear retraining dose-response buys only 17% of the target in a 2-week protocol"
    src = ("Chan 2017 doi:10.1177/0363546517736277 (a 2-week protocol produced a large "
           "immediate effect: 'A significant reduction was found in the vertical loading "
           "rates ... (P < .001, Cohen's d > 0.99)') x PeerJ 2020 doi:10.7717/peerj.9813 "
           "(a 12-week protocol)")
    dr = dataclasses.replace(R.DOSE_RESPONSES["retrain_weeks"],
                             d_min=p.retrain_dmin_wk, d_sat=p.retrain_dsat_wk)
    a2 = R.retrain_achieved(PUB_CHAN_WEEKS, p, dr)
    a12 = R.retrain_achieved(12.0, p, dr)
    sim = (f"achieved(2wk)={a2:.6f} achieved(12wk)={a12:.6f} "
           f"d_min={p.retrain_dmin_wk} d_sat={p.retrain_dsat_wk} "
           f"sat_prov={dr.sat_prov}")
    pub_s = ("a 2-week protocol produced a large biomechanical effect (Cohen's d > 0.99) "
             "while the model's own dose-response attributes that dose only a fraction")
    tol = "0.05 <= achieved(2wk) <= 0.25 and achieved(12wk) >= 0.95"
    det = (f"No first-hand minimum-effective-dose and no first-hand saturation point was "
           f"obtained, so the model uses a plain linear ramp from "
           f"{p.retrain_dmin_wk} to {p.retrain_dsat_wk} weeks (the upper end is a PROTOCOL "
           f"duration from PeerJ 2020, not a saturation point). That ramp attributes "
           f"{100*a2:.1f}% of the target to Chan's 2-week protocol, whose measured effect "
           f"was large. A linear dose-response is therefore inconsistent with the RCT, "
           f"and the gap is quantified here rather than hidden.")
    if 0.05 <= a2 <= 0.25 and a12 >= 0.95:
        return _ok(sid, name, src, "LIMIT", sim, pub_s, tol, det,
                   "a controlled comparison of a 1-week and a 2-week protocol (that "
                   "would give a point below the 2-week one and show the shape)")
    return _bad(sid, name, src, "LIMIT", sim, pub_s, tol,
                det + f" | achieved(2wk) = {a2:.4f}, achieved(12wk) = {a12:.4f}.")


# ======================================================================
# B15 -- the retained mechanics are gone long before the injury benefit is (LIMIT)
# ======================================================================
def b15_retention_gap(p: R.BiomechParams) -> FactResult:
    sid = "B15"
    name = ("the model's retained mechanics are ~0.2% at 12 months while the RCT's "
            "injury benefit persisted")
    src = ("Chan 2017 doi:10.1177/0363546517736277 (the injury benefit was still present "
           "at 12 months: " + PUB_CHAN_SRC + ") x the model's retention decay "
           "(retention_tau_wk, PRED)")
    kept = R.retained_effect(PUB_CHAN_WEEKS, 52.0, p)
    frac52 = R.retention(52.0, p)
    sim = (f"retention(52wk)={frac52:.6f} retained_effect(2wk protocol, 52wk)={kept:.6f} "
           f"tau={p.retention_tau_wk}")
    pub_s = (f"Chan 2017: the {100*(1-PUB_CHAN_HR):.0f}% injury reduction was measured at "
             f"12 months, i.e. long after feedback was withdrawn")
    tol = "0.001 <= retained_effect(2wk, 52wk) <= 0.05"
    det = (f"The protocol's achieved fraction decays exponentially with tau = "
           f"{p.retention_tau_wk} weeks (PRED), leaving {100*kept:.2f}% of the target at "
           f"52 weeks. If the injury benefit flowed from the mechanics, the benefit should "
           f"have vanished too; the RCT measured it intact. => whatever persisted was not "
           f"the mechanics. The packing declares this instead of quietly reporting the "
           f"mechanics channel as if it explained the outcome.")
    if 0.001 <= kept <= 0.05:
        return _ok(sid, name, src, "LIMIT", sim, pub_s, tol, det,
                   "a study that measures the biomechanics AT the follow-up point: if the "
                   "mechanics are still changed at 12 months this limitation disappears")
    return _bad(sid, name, src, "LIMIT", sim, pub_s, tol,
                det + f" | retained effect = {kept:.4f} is outside (0.001, 0.05).")


# ======================================================================
# B16 -- declared but NOT load-bearing (LIMIT: provenance separation is structural)
# ======================================================================
def b16_declared_not_loadbearing(p: R.BiomechParams) -> FactResult:
    sid = "B16"
    name = ("controls with no first-hand effect size are DECLARED and flagged, not "
            "silently used")
    src = ("Moore 2016 doi:10.1007/s40279-016-0474-4 -- 'intrinsic factors that appeared "
           "beneficial for RE were ... maintaining arm swing ... Several other modifiable "
           "biomechanical factors presented inconsistent relationships with RE.' "
           "(a direction, with NO effect size) x Bramah 2018 / Folland 2017 (the "
           "trunk-lean sign conflict, see B12)")
    none_list = R.no_effect_size_controls(p)
    nosign_list = R.no_signed_effect_controls(p)
    sizes = {s: R.control_effect_size(s, p) for s in ("CAD_tgt", "FSA_tgt", "CPD_tgt",
                                                      "AS_tgt", "SW_tgt", "TL_tgt")}
    sim = (f"no_effect_size={none_list} no_signed_effect={nosign_list} "
           + " ".join(f"{k}={v}" for k, v in sizes.items()))
    pub_s = ("a first-hand effect size for arm-swing amplitude and for step width; "
             "nothing obtained this round")
    tol = ("no_effect_size == ['AS_tgt','SW_tgt'] and no_signed_effect == ['TL_tgt'] "
           "and control_effect_size is None for all three")
    ok = (none_list == ["AS_tgt", "SW_tgt"] and nosign_list == ["TL_tgt"]
          and sizes["AS_tgt"] is None and sizes["SW_tgt"] is None
          and sizes["TL_tgt"] is None and R.tl_recommendation_sign(p) == 0)
    det = ("The vocabulary declares arm-swing amplitude and step width as controls, and "
           "the model returns None for their effect size because this round obtained no "
           "first-hand value for either. A control with no effect size is a NAME, not a "
           "lever: it is declared here, flagged here, and it is load-bearing in no fact "
           "(this is the structural-provenance discipline applied to a control list). "
           "The trunk-lean control is separated out because its defect is different: it "
           "HAS an association but no determined sign (B12).")
    if ok:
        return _ok(sid, name, src, "LIMIT", sim, pub_s, tol, det,
                   "first-hand effect sizes for arm-swing amplitude and step width in "
                   "running economy or injury")
    return _bad(sid, name, src, "LIMIT", sim, pub_s, tol,
                det + f" | the flag lists are {none_list} / {nosign_list}.")


# ======================================================================
# B17 -- the A3 hand-off is WIRED but carries NO signal at the default capacity
# ======================================================================
_BLOCK_KM = ([6.0, 8.0, 10.0, 12.0, 0.0, 14.0, 8.0] * 12)[:84]     # a 12-week block


def b17_a3_handoff_is_silent(p: R.BiomechParams) -> FactResult:
    sid = "B17"
    name = ("the biomechanics -> A3 damage hand-off is wired, but at A3's default "
            "capacity it carries ZERO signal (wiring != effect)")
    src = ("A3 docs/marathon/sim/model.py -- damage_series(loads, k, cap, p, recovery) = "
           "max(0, w - cap)**p, with dmg_capacity = 100.0 by default x this pack's "
           "exposure factor (load_factor)")
    au_ref = R.effective_load_series(_BLOCK_KM, 0.0, p)
    au_opt = R.effective_load_series(_BLOCK_KM, PUB_PEERJ_DELTA, p)
    d_ref = R.damage_from_biomechanics(_BLOCK_KM, 0.0, p)
    d_opt = R.damage_from_biomechanics(_BLOCK_KM, PUB_PEERJ_DELTA, p)
    zero_ref = all(abs(x.damage) <= 1e-12 for x in d_ref)
    zero_opt = all(abs(x.damage) <= 1e-12 for x in d_opt)
    f_ref = R.load_factor(0.0, p)
    f_opt = R.load_factor(PUB_PEERJ_DELTA, p)
    rel_gap = abs(f_ref - f_opt) / f_ref
    cap2 = max(au_ref) * 0.5      # a capacity BELOW half the largest day: the only
    #                               regime in which A3's damage model transmits anything
    p2 = dataclasses.replace(p, base=dataclasses.replace(p.base, dmg_capacity=cap2))
    d_low_ref = R.damage_from_biomechanics(_BLOCK_KM, 0.0, p2)
    d_low_opt = R.damage_from_biomechanics(_BLOCK_KM, PUB_PEERJ_DELTA, p2)
    low_delta = d_low_ref[-1].damage - d_low_opt[-1].damage
    sim = (f"factor(0)={f_ref:.6f} factor(+7.5%)={f_opt:.6f} rel_gap={rel_gap:.6f} "
           f"max_au={max(au_ref):.1f} cap={p.base.dmg_capacity} "
           f"damage_identically_zero={zero_ref and zero_opt} "
           f"damage_delta_at_cap{cap2:.0f}={low_delta:.6f}")
    pub_s = "no published value (PRED): the channel is a modelling choice, disclosed"
    tol = ("zero damage at the default capacity for BOTH cadences, the exposure factors "
           "differ by >= 5%, and at a capacity below half the largest day the retrained "
           "block has strictly less damage")
    det = (f"Feeding the biomechanical exposure factor into A3's damage model is WIRED "
           f"(it runs and returns numbers), but with 1 km = {p.au_per_km:.1f} AU the "
           f"largest day is {max(au_ref):.1f} AU against A3's capacity of "
           f"{p.base.dmg_capacity:.0f} AU, so every daily load sits below the threshold "
           f"and damage is IDENTICALLY ZERO under both cadences -- while the two exposure "
           f"factors differ by {100*rel_gap:.1f}%. The channel only starts transmitting "
           f"once a km is worth more than about "
           f"{p.base.dmg_capacity/max(_BLOCK_KM):.1f} AU (or the capacity is dropped "
           f"below {max(au_ref):.0f} AU; at capacity {cap2:.0f} the retrained block ends "
           f"{low_delta:+.4f} lower). Wiring is not effect, and the assumption 1 km = "
           f"{p.au_per_km:.0f} AU -- against A3's own synthetic_history(base=60.0), which "
           f"is consistent with 6 AU/km for a 10 km run -- is the model's own and is the "
           f"thing to attack.")
    if zero_ref and zero_opt and rel_gap >= 0.05 and low_delta > 0.0:
        return _ok(sid, name, src, "LIMIT", sim, pub_s, tol, det,
                   "a first-hand scaling from kilometres to A3's load units (or an A3 "
                   "capacity calibrated to a real training block); then the channel "
                   "carries signal and the zero can be retired")
    return _bad(sid, name, src, "LIMIT", sim, pub_s, tol,
                det + f" | zero_ref={zero_ref} zero_opt={zero_opt} "
                      f"rel_gap={rel_gap:.4f} low_delta={low_delta:.4f}.")


# ======================================================================
FACTS = [
    b1_touchdown_velocity,
    b2_stiffness_from_farley,
    b3_exponent_routes_disagree,
    b4_peerj_internal_tension,
    b5_nonmonotone_optimum,
    b6_threshold_crossing,
    b7_foot_strike_sign_flip,
    b8_per_mile_achilles_channel,
    b9_reference_configuration,
    b10_no_cadence_footstrike_channel,
    b11_threshold_vs_rct,
    b12_trunk_lean_sign_undetermined,
    b13_cpd_channel,
    b14_dose_response_vs_chan,
    b15_retention_gap,
    b16_declared_not_loadbearing,
    b17_a3_handoff_is_silent,
]

FACT_ID = {fn(R.BiomechParams()).id: fn for fn in FACTS}


# ======================================================================
# BAD INPUTS -- one or more NAMED bad inputs per fact (criterion 10).
#   NOTE: only MODEL INPUTS may be perturbed; the PUB_* block above is an EXPECTATION
#     and perturbing it would manufacture the red.
#   NOTE: a fact that only reddens through a constructor-layer ERROR (status ERROR)
#     has never been proven to redden -- so at least one input per fact is
#     STRUCTURALLY LEGAL and still makes the asserted proposition false.
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    # df_exp moves the touchdown velocity in BOTH directions (two-sided)
    "B1":  [{"df_exp": 0.30}, {"df_exp": -0.30}],
    # p_stiff moves the stiffness ratio in BOTH directions (two-sided)
    "B2":  [{"p_stiff": 1.0}, {"p_stiff": 2.5}],
    # a model in which one exponent explains everything: the spread vanishes
    "B3":  [{"harmonise_exponent": True}],
    "B4":  [{"harmonise_exponent": True}],
    # the floor is what creates the interior minimum: kill it and there is none
    "B5":  [{"valr_floor_bw_s": 0.0}, {"valr_calib_exp": 0.5}, {"min_rise_s": 0.070},
            {"min_rise_s": 0.030}],
    # a cohort whose baseline is only just above the threshold (crossing inside the
    # band) and a cohort whose post value is below it (crossing vanishes)
    "B6":  [{"valr0_bw_s": 77.5}, {"valr_floor_bw_s": 65.0},
            {"valr_calib_exp": 30.0}],
    # weighting the two channels so that they no longer trade off (two-sided)
    "B7":  [{"fs_atf_weight": 0.0}, {"fs_knee_weight": 0.0}],
    # steps per mile so small / so large that the implied impulse leaves the band
    "B8":  [{"steps_per_mile_ref": 200.0}, {"steps_per_mile_ref": 5000.0}],
    # each of the five clauses of the reference configuration, broken in turn
    "B9":  [{"impulse_leak": 0.80}, {"impulse_leak": 1.30}, {"v_ref_m_per_min": 400.0},
            {"cad0": 140.0}, {"gct0_s": 0.40}, {"fsa0_deg": -18.0}, {"fsa_sign": -1},
            {"fsa_convention_flip": True}, {"gct_free_s": 0.30}],
    # a cadence->landing-angle coupling would 'fix' the missing channel (two-sided)
    "B10": [{"fsa_cad_coupling_deg_per_pct": -0.604},
            {"fsa_cad_coupling_deg_per_pct": 0.604}],
    # a threshold above both values = a vacuous channel; a threshold below both = a
    # channel that reclassifies and therefore no disagreement with the RCT
    "B11": [{"valr_thr_bw_s": 100.0}, {"valr_thr_bw_s": 80.0}],
    "B12": [{"tl_assume_beneficial": True}],
    # a coefficient of 1 removes the effect; 3 pushes it out of the band (two-sided)
    "B13": [{"cpd_or_per_deg": 1.0}, {"cpd_or_per_deg": 3.0}],
    # a saturation at 2 weeks claims the full effect at 2 weeks; a threshold at 2
    # weeks claims NO effect at 2 weeks (two-sided)
    "B14": [{"retrain_dsat_wk": 2.0}, {"retrain_dmin_wk": 2.0}],
    # a tau of 0.2 weeks leaves nothing; freezing retention leaves everything
    "B15": [{"retention_tau_wk": 0.2}, {"freeze_retention": True}],
    "B16": [{"lab_read_as_validated": True}],
    # a capacity below the daily load (or a km worth more AU) makes the channel
    # transmit -- i.e. the ZERO is a property of A3's capacity, not of the model
    "B17": [{"dmg_capacity": 8.0}, {"au_per_km": 20.0}],
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)


def apply_override(base: R.BiomechParams, override: Dict) -> R.BiomechParams:
    """Only MODEL INPUTS may be overridden: M.Params fields and BiomechParams fields.

    An unknown key RAISES (never silently ignored -- an ignored key would make the
    fact look green while nothing was fed).
    """
    bd = {f: getattr(base.base, f) for f in base.base.__dataclass_fields__}
    rd = {f: getattr(base, f)
          for f in base.__dataclass_fields__ if f != "base"}
    for k, v in override.items():
        if k in rd:
            rd[k] = v
        elif k in bd:
            bd[k] = v
        else:
            raise KeyError(f"apply_override: {k!r} is neither a BiomechParams nor a "
                           f"M.Params field -- a fed key must never be ignored")
    return R.BiomechParams(base=R.M.Params(**bd), **rd)


# ======================================================================
# NOOP INPUTS -- an IRRELEVANT perturbation per fact: it must stay GREEN.
#   NOTE: it must be non-trivial: each of these really does move the model (the
#     `perturbation_real` field re-runs it against EVERY fact and requires at
#     least one OTHER fact's sim to change).  "Irrelevant" means irrelevant to
#     THIS fact, not to the model.
# ======================================================================
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "B1":  [{"p_stiff": 2.0}],                # stiffness knob vs touchdown velocity
    "B2":  [{"df_exp": 0.20}],                # duty-factor exponent vs stiffness
    "B3":  [{"min_rise_s": 0.045}],           # rise time vs exponent routes
    "B4":  [{"cpd_or_per_deg": 2.0}],         # pelvic drop vs PeerJ tension
    "B5":  [{"p_stiff": 2.0}],                # stiffness vs the cadence optimum
    "B6":  [{"cpd_or_per_deg": 2.0}],         # pelvic drop vs threshold crossing
    "B7":  [{"cpd_or_per_deg": 2.0}],         # pelvic drop vs foot-strike channels
    "B8":  [{"tl_assume_beneficial": True}],  # trunk-lean flag vs Achilles impulse
    "B9":  [{"valr0_bw_s": 95.0}],            # baseline loading rate vs kinematics
    "B10": [{"cpd_or_per_deg": 2.0}],         # pelvic drop vs the missing channel
    "B11": [{"p_stiff": 2.0}],                # stiffness vs the RCT disagreement
    "B12": [{"cpd_or_per_deg": 2.0}],         # pelvic drop vs the trunk-lean sign
    "B13": [{"tl_assume_beneficial": True}],  # trunk-lean flag vs the CPD channel
    "B14": [{"retention_tau_wk": 24.0}],      # retention vs the dose-response
    "B15": [{"retrain_dsat_wk": 6.0}],        # dose-response vs retention
    "B16": [{"cpd_or_per_deg": 2.0}],         # pelvic drop vs the declared-control flag
    "B17": [{"cpd_or_per_deg": 2.0}],         # pelvic drop vs the A3 hand-off
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")     # the same ruler as run_biomechanics.RED


@dataclass
class FactControl:
    """One fact's double-sided negative control (FIELDS, not prose)."""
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
        # all three must hold: it CAN redden (with at least one STRUCTURAL fail),
        # it stays green under an irrelevant perturbation, and that perturbation
        # really moved something (so the green is not vacuous).
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(p: R.BiomechParams) -> Dict[str, FactResult]:
    out: Dict[str, FactResult] = {}
    for fn in FACTS:
        try:
            r = fn(p)
        except Exception as exc:                              # noqa: BLE001
            out[fn.__name__] = FactResult("??", fn.__name__, "-", "-", "ERROR",
                                          f"raised: {exc!r}", "-", "-", "-")
            continue
        out[r.id] = r
    return out


def _safe_run(fid: str, p: R.BiomechParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(p)
    except Exception as exc:                                  # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(p: Optional[R.BiomechParams] = None) -> List[FactControl]:
    """Run the double-sided negative control for every fact.  Changes nothing."""
    p = p or R.BiomechParams()
    base = _run_all(p)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(p).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        unres: List[str] = []
        st_bad: List[str] = []
        for ov in bads:
            try:
                bp = apply_override(R.BiomechParams(), ov)
            except KeyError as exc:
                # A fed key that resolves to nothing is an ERROR, NOT a red: `reddened`
                # needs >= 1 FAIL, so a typo in the registry can never satisfy this
                # control -- and it must not crash the audit either (an uncaught
                # exception here would hide the whole table behind a traceback).
                st_bad.append("ERROR")
                unres.append(str(exc))
                continue
            st_bad.append(_safe_run(fid, bp).status)
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            try:
                noop_p = apply_override(R.BiomechParams(), ov)
            except KeyError as exc:
                unres.append(str(exc))
                continue
            r_np = _safe_run(fid, noop_p)
            if r_np.status == "PASS":
                n_green += 1
            cur = _run_all(noop_p)
            # STRICTER than "something moved": the fact ITSELF is excluded, so the
            # witness must be ANOTHER fact's sim -- otherwise a perturbation that only
            # touches the fact's own printed numbers would count as "real".
            changed = [k for k in base
                       if k != fid and k in cur and cur[k].sim != base[k].sim]
            if changed:
                witnesses.append(",".join(sorted(changed)))
        reddened = (n_red >= 1 and n_fail >= 1)
        note = ""
        if n_red >= 1 and n_fail == 0:
            note = ("reddened=False: it only reddens through a constructor-layer ERROR, "
                    "so the asserted proposition was never reached -- NOT a pass")
        if not bads:
            note = (note + " ; " if note else "") + "no bad input = never proven to redden"
        if not noops:
            note = (note + " ; " if note else "") + "no irrelevant perturbation"
        if unres:
            note = (note + " ; " if note else "") + (
                "fed key did not resolve (counted as ERROR, so it can never be the red "
                "that satisfies this control): " + " | ".join(sorted(set(unres))))
        recs.append(FactControl(
            id=fid, bad_input_count=len(bads), reddened_count=n_red, fail_count=n_fail,
            noop_count=len(noops), noop_green_count=n_green,
            reddened=reddened,
            noop_ok=(len(noops) >= 1 and n_green == len(noops)),
            perturbation_real=bool(witnesses),
            witness=";".join(witnesses), note=note))
    return recs
