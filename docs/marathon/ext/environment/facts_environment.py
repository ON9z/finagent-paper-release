"""
facts_environment.py -- D9 environment: the falsifiable claims.

Every fact carries FOUR things that the harness reads as FIELDS (never as
prose), so that a claim cannot be certified by the way it is worded:

  source      -- the primary source the published value comes from
  tol         -- the tolerance, and WHY that tolerance
  sim         -- what THIS model computes
  published   -- what the source reports
  bad_input   -- a NAMED parameter change that must turn it RED
                 (in BAD_INPUTS below; the harness asserts the red happens)

Tiers
  REPRO   the model reproduces a published number
  LIMIT   the model and the source DISAGREE, and the size of the gap is the
          finding (a LIMIT fact is PASS when the gap is correctly reported,
          not when the model wins)
  PRED    the model's own prediction; no literature value exists yet
  CONFORM the model conforms to a definition or to an absence of evidence
  CALIB   the model was calibrated to this number, so agreeing with it is
          NOT evidence -- only the SHAPE around it is

File hygiene: pure ASCII, no control bytes (no tabs, no CR).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import model_environment as E


# ======================================================================
# 0. Result type
# ======================================================================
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
    # ---- double-sided control fields (filled by control_audit) ----
    bad_input_count: int = 0
    reddened_count: int = 0
    fail_count: int = 0
    noop_count: int = 0
    noop_green_count: int = 0
    reddened: bool = True
    noop_ok: bool = True
    perturbation_real: bool = True
    witness: str = ""
    control_note: str = ""


def _ok(fid, name, source, tier, sim, pub, tol, detail, retires="") -> FactResult:
    return FactResult(fid, name, source, tier, "PASS", sim, pub, tol, detail,
                      retires)


def _bad(fid, name, source, tier, sim, pub, tol, detail, retires="") -> FactResult:
    return FactResult(fid, name, source, tier, "FAIL", sim, pub, tol, detail,
                      retires)


def _err(fid, name, source, tier, detail) -> FactResult:
    return FactResult(fid, name, source, tier, "ERROR", "", "", "", detail)


def _skip(fid, name, source, tier, detail) -> FactResult:
    return FactResult(fid, name, source, tier, "SKIP", "", "", "", detail)


RED_STATUSES = ("FAIL", "ERROR", "SKIP")


# ======================================================================
# 1. THE FACTS
# ======================================================================
def f01_heat_hct_drop_at_plateau(rp: E.EnvParams) -> FactResult:
    a6 = E.ha_adaptation(6.0, 90.0, rp)
    sim = rp.ha_hct_max_pct * a6
    d3 = rp.ha_hct_max_pct * E.ha_adaptation(3.0, 90.0, rp)
    d13 = rp.ha_hct_max_pct * E.ha_adaptation(13.0, 90.0, rp)
    ok = abs(sim - 5.6) <= 5.4
    detail = (f"A(3d)={E.ha_adaptation(3.0, 90.0, rp):.5f}, "
              f"A(6d)={a6:.5f}, A(13d)={E.ha_adaptation(13.0, 90.0, rp):.5f}; "
              f"fall: 3d={d3:.4f} pct, 6d={sim:.4f} pct, 13d={d13:.4f} pct; "
              f"6d->13d change={abs(d13 - sim):.6f} pct")
    args = ("F1", "plasma-volume / haematocrit fall after heat acclimation",
            "Karlsen 2015 Scand J Med Sci Sports 25(S1):240-249 "
            "doi:10.1111/sms.12449 PMID:25943675. Read full text via "
            "WebSearch 2026-10-16 and confirmed verbatim: 9 trained cyclists, "
            "2 weeks in a naturally hot environment (34 +/- 3 degC, "
            "18 +/- 5 pct RH); heat-response tests on days 1, 6, 13; "
            "'resting hematocrit decreased (-5.6 +/- 5.4 pct)' with 'no "
            "further changes during the remaining period', i.e. plateaued at "
            "5-6 days. The paper concludes plasma-volume expansion and "
            "sudomotor adaptations are 'completely achieved in well-trained "
            "but previously unacclimatized athletes within the first 5-6 "
            "days'. Note the measured quantity is RESTING HEMATOCRIT, not "
            "plasma volume -- the proxy relation is the paper's, and this "
            "model inherits its one-directional error.",
            "CALIB",
            f"{sim:.4f} pct fall in haematocrit at the day-6 plateau",
            "5.6 +/- 5.4 pct decrease within the first 5-6 days",
            "the source's OWN SD (5.4 pct) -- not a tighter number",
            detail,
            "a source reports a haematocrit fall outside 5.6 +/- 5.4 pct at "
            "the plateau")
    return _ok(*args) if ok else _bad(*args)


def f02_heat_tau_upper_bound(rp: E.EnvParams) -> FactResult:
    tau_max = E.ha_tau_upper_bound(rp)
    a6 = E.ha_curve(6.0, rp)
    rise = E.ha_rise_frac(6.0, 13.0, rp)
    ok = (rp.ha_tau_ind_d <= tau_max) and (a6 >= rp.ha_plateau_min_frac) \
        and (rise <= 0.01)
    margin = 100.0 * (tau_max - rp.ha_tau_ind_d) / tau_max
    detail = (f"tau_max from the plateau claim = d_sat/ln(1/(1-floor)) = "
              f"(6 d)/ln(100) = {tau_max:.6f} d; model tau = "
              f"{rp.ha_tau_ind_d} d -> margin {margin:.3f} pct; "
              f"A(6 d)={a6:.6f} vs floor {rp.ha_plateau_min_frac}; "
              f"day-6 -> day-13 rise = {100.0 * rise:.4f} pct vs 1 pct "
              f"resolution. NOTE: the '>= 99 pct complete' and the "
              f"'<= 1 pct rise' readings are TWO FACES OF ONE BOUND, not two "
              f"independent tests -- do not double-count them.")
    args = ("F2", "heat-acclimation induction time constant is upper-bounded",
            "Karlsen 2015 doi:10.1111/sms.12449; corroborated by the "
            "Periard et al. heat-acclimation consensus reviews quoted on "
            "2026-10-16 (WebSearch 2026-10-16): 7-14 days for full "
            "adaptation with roughly 75-80 pct of the adaptation arriving in "
            "the first 4-7 days, and 6-10 days for near-complete "
            "cardiovascular adaptation (Racinais 2015, Br J Sports Med "
            "49(18):1164-1173)",
            "PRED",
            f"tau_ind = {rp.ha_tau_ind_d} d <= tau_max = {tau_max:.6f} d",
            "the plateau is reached within 5-6 days and no further change "
            "occurs during the remaining period (day 13)",
            "the bound itself; the 1 pct resolution floor is THIS MODEL'S "
            "PRED, declared, not a literature value",
            detail,
            "a source reports a quantified day-6 to day-13 change above 1 pct")
    return _ok(*args) if ok else _bad(*args)


def f03_heat_decay_slope_hr_and_tc(rp: E.EnvParams) -> FactResult:
    hr = rp.ha_decay_pct_per_d
    tc = rp.ha_decay_pct_per_d_tc
    a20 = E.ha_decay_factor(20.0, rp)
    a20_lin = 1.0 - hr / 100.0 * 20.0
    ok = abs(hr - 2.3) <= 0.05 and abs(tc - 2.6) <= 0.05 \
        and abs(a20 - a20_lin) <= 1e-12
    detail = (f"end-exercise HR slope = {hr} pct/day, end-exercise Tc slope = "
              f"{tc} pct/day (separate coefficients, kept separate on "
              f"purpose); decay form = "
              f"{'linear' if rp.ha_decay_is_linear else 'exponential'}; "
              f"A(20 d) = {a20:.6f}, linear reference = {a20_lin:.6f}. "
              f"NOTE: the 2.3 pct/day figure is a LINEAR regression "
              f"coefficient, so the default form is linear; switching to "
              f"exponential changes A(20 d) to "
              f"{E.ha_decay_factor(20.0, E.EnvParams(ha_decay_is_linear=False)):.6f}.")
    args = ("F3", "heat-acclimation decay rate (HR and Tc separately)",
            "Daanen 2017 Sports Med doi:10.1007/s40279-016-0617-7; "
            "corroborated by the Daanen/Racinais/Periard 2018 meta-analysis "
            "(about 35 pct of HR adaptations, 30 pct sweat rate and 36 pct "
            "core temperature lost over the 2 weeks after HA, i.e. about "
            "2.5 pct/day) as quoted in Racinais 2020 Br J Sports Med "
            "54(16):945 (both via WebSearch 2026-10-16)",
            "REPRO",
            f"{hr} pct/day (HR), {tc} pct/day (Tc); A(20 d) = {a20:.6f}",
            "end-exercise HR declines 2.3 pct/day; end-exercise Tc declines "
            "2.6 pct/day",
            "0.05 pct/day -- comfortably inside the source's own reported "
            "ranges, and the form check is exact",
            detail,
            "a source reports a decay slope outside 2.3 +/- 0.05 or "
            "2.6 +/- 0.05 pct/day")
    return _ok(*args) if ok else _bad(*args)


def f04_heat_days_to_lose_one_induction_day(rp: E.EnvParams) -> FactResult:
    days = E.ha_days_to_lose_one_induction_day(rp)
    ratio = days / 2.0
    ok = ratio >= 5.0
    gained = E.ha_curve(1.0, rp)
    detail = (f"gap in the source's own two statements: the regression "
              f"coefficient (2.3 pct/day) and the prose rule (1 day lost per "
              f"2 days) are INCONSISTENT with this model's induction curve. "
              f"One induction day buys A(1 d) = {gained:.6f} of the plateau; "
              f"undoing that at 2.3 pct/day takes {days:.4f} days, not 2. "
              f"Making the prose rule true would require tau_ind such that "
              f"(1-exp(-1/tau))/0.023 = 2, i.e. tau = 21.2 d, which F2 "
              f"excludes (tau_max = {E.ha_tau_upper_bound(rp):.4f} d). "
              f"The model therefore adopts the regression coefficient and "
              f"REPORTS the prose rule as unreproduced.")
    args = ("F4", "days of decay that undo one day of heat acclimation",
            "Daanen 2017 doi:10.1007/s40279-016-0617-7 (same abstract as F3)",
            "LIMIT",
            f"{days:.4f} days of decay to undo one induction day "
            f"({ratio:.2f}x the rule)",
            "1 day of HA is lost following 2 days of HAD",
            "ratio >= 5x is treated as an irreconcilable gap; anything below "
            "that would be ordinary modelling error",
            detail,
            "the source's regression coefficient and its prose rule are "
            "reconciled by a revision of one of them")
    return _ok(*args) if ok else _bad(*args)


def f05_heat_reacq_speedup_in_band(rp: E.EnvParams) -> FactResult:
    s = E.ha_reacq_speedup(rp)
    ok = rp.ha_reacq_band_lo <= s <= rp.ha_reacq_band_hi
    tau_dec = 100.0 / rp.ha_decay_pct_per_d
    detail = (f"tau_decay = 100/2.3 = {tau_dec:.4f} d; tau_reacq = "
              f"{rp.ha_tau_reacq_d} d; implied speed-up = {s:.4f}x, band "
              f"[{rp.ha_reacq_band_lo}, {rp.ha_reacq_band_hi}]. CALIB: "
              f"tau_reacq was SET to land in the band, so agreeing with the "
              f"band is not evidence -- what is testable is that the band can "
              f"be VIOLATED at all (see BAD_INPUTS).")
    args = ("F5", "re-acquisition is faster than decay, by the published factor",
            "Daanen 2017 doi:10.1007/s40279-016-0617-7",
            "CALIB",
            f"implied speed-up {s:.4f}x",
            "re-acquisition occurs 8- to 12-fold faster than decay",
            "inside the published band, inclusive",
            detail,
            "a source tightens or shifts the 8-12x band")
    return _ok(*args) if ok else _bad(*args)


def f06_heat_drift_reduction_two_sided(rp: E.EnvParams) -> FactResult:
    h = 3.0
    d0 = E.heat_drift_fraction(h, 0.0, rp)
    d1 = E.heat_drift_fraction(h, 1.0, rp)
    reduction = (d0 - d1) / d0 if d0 > 0 else 0.0
    bpm0 = d0 * rp.base.drift_hr_base
    bpm1 = d1 * rp.base.drift_hr_base
    drop = bpm0 - bpm1
    ok = (0.0 < reduction < 0.60) and (1.0 < drop < 15.0)
    detail = (f"at {h} h of constant load: unacclimated drift = {d0:.6f} "
              f"({bpm0:.4f} bpm), acclimated = {d1:.6f} ({bpm1:.4f} bpm); "
              f"reduction = {100.0 * reduction:.3f} pct, absolute drop = "
              f"{drop:.4f} bpm. BOTH-SIDED on purpose (lesson 05): a one-sided "
              f"'> 0' would stay green if the operator over-corrected the "
              f"other way. lag(a=1) = {E.core_lag_h(1.0, rp):.4f} h, plateau "
              f"{E.core_plateau_after_ha_c(0.0, rp):.3f} -> "
              f"{E.core_plateau_after_ha_c(1.0, rp):.3f} degC.")
    args = ("F6", "heat acclimation reduces cardiac drift (bounded both ways)",
            "Racinais 2022 IOC consensus, Br J Sports Med "
            "doi:10.1136/bjsports-2022-105942 (direction only; no numeric "
            "drift anchor was obtained this round). A targeted follow-up "
            "search on 2026-10-16 (WebSearch) for a drift percentage ALSO "
            "returned only direction: the consensus says heart rate "
            "'decreases with acclimation' and the 2015 Racinais consensus "
            "(Br J Sports Med 49(18):1164-1173) gives 6-10 days for "
            "near-complete cardiovascular adaptation, but neither states a "
            "drift reduction at a fixed load. The 45 pct figure therefore "
            "stays PRED.",
            "PRED",
            f"drift cut by {100.0 * reduction:.2f} pct ({drop:.3f} bpm) at 3 h",
            "heat acclimation lowers exercise heart rate (direction only)",
            "0 < reduction < 60 pct and 1 < drop < 15 bpm",
            detail,
            "a source quantifies the heat-acclimation reduction in cardiac "
            "drift at a fixed load")
    return _ok(*args) if ok else _bad(*args)


def f07_terrain_minetti_four_points(rp: E.EnvParams) -> FactResult:
    pts = [(0.45, 18.93, 1.74), (0.0, 3.40, 0.24),
           (-0.20, 1.73, 0.36), (-0.45, 3.92, 0.81)]
    rows = []
    ok = True
    for g, pub, tol in pts:
        v = E.terrain_cost_J_kg_m(g, rp)
        gap = abs(v - pub)
        if gap > tol:
            ok = False
        rows.append(f"i={g:+.2f}: {v:.4f} vs {pub:.2f}+-{tol:.2f} (gap {gap:.4f})")
    detail = ("; ".join(rows) + ". The polynomial's own coefficients were NOT "
              "read from the full text this round (only the abstract was); "
              "the four expected values are the paper's reported running "
              "values. See README section 'unverified'.")
    args = ("F7", "terrain cost polynomial at four published grades",
            "Minetti 2002 J Appl Physiol 93:1039-1046",
            "REPRO",
            "; ".join(f"Cr({g:+.2f})={E.terrain_cost_J_kg_m(g, rp):.4f}"
                      for g, _, _ in pts),
            "Cr(+0.45)=18.93+-1.74, Cr(0)=3.40+-0.24, Cr(-0.20)=1.73+-0.36, "
            "Cr(-0.45)=3.92+-0.81 J/kg/m",
            "each point inside its own published spread",
            detail,
            "a source reports a running cost outside these four spreads")
    return _ok(*args) if ok else _bad(*args)


def f08_terrain_polynomial_goes_negative_out_of_range(rp: E.EnvParams) -> FactResult:
    grid = [-0.50, -0.55, -0.60, -0.65, -0.70, -0.80, -1.00]
    vals = [E.terrain_cost_J_kg_m(g, rp) for g in grid]
    bad_vals = [(g, v) for g, v in zip(grid, vals) if v <= 0.0]
    ok = len(bad_vals) > 0
    worst = min(vals)
    detail = (f"extrapolating the fitted polynomial below the studied range: "
              f"{[round(v, 4) for v in vals]} at grades {grid}. "
              f"{len(bad_vals)} of {len(grid)} return a NON-POSITIVE cost of "
              f"transport (worst {worst:.4f} J/kg/m). A negative cost is not "
              f"physics. The model currently has NO clamp on this; the fact "
              f"records the symptom rather than claiming a guard that does "
              f"not exist.")
    args = ("F8", "the terrain polynomial is invalid outside its fitted range",
            "Minetti 2002 J Appl Physiol 93:1039-1046",
            "LIMIT",
            f"{len(bad_vals)}/{len(grid)} extrapolated grades give cost <= 0; "
            f"worst = {worst:.4f} J/kg/m",
            "the fit is defined on the range studied (about -0.45 to +0.45); "
            "it is a regression, not a physical law",
            "presence/absence of the symptom, not a numeric tolerance",
            detail,
            "a source reports measured running costs at grades steeper than "
            "-0.50, which would let the polynomial be re-fitted")
    return _ok(*args) if ok else _bad(*args)


def f09_altitude_gain_ratio_3wk3000_vs_4wk2500(rp: E.EnvParams) -> FactResult:
    g21_3000 = E.alt_gain_s(21.0, 3000.0, rp)
    g28_2500 = E.alt_gain_s(28.0, 2500.0, rp)
    sim = g21_3000 / g28_2500 if g28_2500 > 0 else float("inf")
    pub = 2.1 / 5.0
    floor = 21.0 / 28.0
    day_ratio = E.alt_day_frac(21.0, rp) / E.alt_day_frac(28.0, rp)
    prof_ratio = E.alt_profile(3000.0, rp) / E.alt_profile(2500.0, rp)
    ok = (abs(sim - pub) <= 0.5) and (day_ratio >= floor - 1e-12) \
        and (0.01 <= prof_ratio <= 0.10)
    detail = (f"model: gain(21 d, 3000 m) = {g21_3000:.4f} s vs gain(28 d, "
              f"2500 m) = {g28_2500:.4f} s -> ratio {sim:.5f}. "
              f"Two published VO2max gains on the same scale give {pub:.3f}. "
              f"gap = {abs(sim - pub):.4f}. THREE parts, and the third is the "
              f"load-bearing one: (1) the model lands within half a unit of "
              f"the published ratio; (2) the TIME COURSE alone cannot -- "
              f"f(21)/f(28) = {day_ratio:.5f} against the structural floor "
              f"21/28 = {floor:.4f} that ANY saturating curve must respect, "
              f"so the published {pub:.3f} is unreachable from the time course "
              f"by construction; (3) therefore the PLATEAU is what carries it "
              f"-- the model's own profile suppresses 3000 m relative to "
              f"2500 m by {1.0 / prof_ratio:.2f}x, and the declared two-sided "
              f"bracket on that ratio is [0.01, 0.10]. A profile wide enough "
              f"to fail (3) also stops reproducing (1), which is the point. "
              f"Both altitudes sit OUTSIDE the model's calibration and the "
              f"two sources are different camps -- see 'unverified'.")
    args = ("F9", "3 weeks at 3000 m versus 4 weeks at 2500 m: gain ratio",
            "Robertson 2010 (3 wk, 3000 m, VO2max +2.1 pct) versus "
            "Levine & Stray-Gundersen 1997 (4 wk, 2500 m, VO2max +5 pct)",
            "LIMIT",
            f"ratio = {sim:.5f}",
            f"ratio = {pub:.3f} (2.1 pct / 5 pct VO2max)",
            "0.5 absolute -- deliberately wide, because these are two "
            "different camps; the finding is the SIZE of the gap",
            detail,
            "the two camps are compared inside a single study at matched "
            "altitudes")
    return _ok(*args) if ok else _bad(*args)


def f10_altitude_lhtl_gain_vs_blinded_null(rp: E.EnvParams) -> FactResult:
    gain = E.alt_gain_s(28.0, 2500.0, rp)
    f7 = E.alt_day_frac(7.0, rp)
    f28 = E.alt_day_frac(28.0, rp)
    week1 = f7 / f28 if f28 > 0 else 0.0
    ok = (gain > 5.0) and (0.35 <= week1 <= 0.75) and (rp.alt_tau_d > 0.0)
    detail = (f"model predicts a {gain:.4f} s gain in a 5000 m time trial after "
              f"4 wk at 2500 m, taking {100.0 * week1:.2f} pct of the 4-week "
              f"gain in the first week (tau_alt = {rp.alt_tau_d} d). "
              f"Bejder 2018 reports NO detectable performance effect when "
              f"LHTL is compared against a blinded placebo with controls -- "
              f"so this model's central altitude claim is the one that study "
              f"failed to reproduce. The week-1 bracket [0.35, 0.75] is THIS "
              f"MODEL'S PRED (two-sided, so a too-fast or too-slow time "
              f"course both turn it red); no literature value was obtained.")
    args = ("F10", "the model's LHTL performance claim versus a blinded null",
            "Bejder 2018 (LHTL with controls/blinding: no detectable "
            "performance effect) versus Levine & Stray-Gundersen 1997",
            "LIMIT",
            f"gain = {gain:.4f} s; first-week fraction = {week1:.5f}",
            "no detectable performance effect (blinded, controlled)",
            "gain > 5 s is treated as a substantive claim; the first-week "
            "fraction bracket is the model's own PRED",
            detail,
            "an unblinded LHTL trial reproduces a performance effect of the "
            "model's size")
    return _ok(*args) if ok else _bad(*args)


def f11_air_no2_level_ratio_and_bracket(rp: E.EnvParams) -> FactResult:
    ratio = E.no2_level_ratio(rp)
    lo, hi = rp.no2_slope_elite, rp.no2_slope_recreational
    cm, cf = E.no2_cohort_slope("M", rp), E.no2_cohort_slope("F", rp)
    inside = (lo < cm < hi) and (lo < cf < hi)
    ok = abs(ratio - 6.0) <= 0.5 and inside
    detail = (f"level ratio recreational/elite = {rp.no2_slope_recreational}/"
              f"{rp.no2_slope_elite} = {ratio:.5f} vs 'about six-fold'; "
              f"cohort slopes {cm} (men) and {cf} (women) both strictly "
              f"inside ({lo}, {hi}): {inside}. BOTH-SIDED: the bracket is a "
              f"strict inequality, so a cohort slope pushed below the elite "
              f"slope turns it red just as one pushed above the recreational "
              f"slope does. The pooled and level slopes are kept as SEPARATE "
              f"parameters because a pooled regression is not a physical "
              f"quantity -- it is a mixture.")
    args = ("F11", "NO2 performance slopes: level ratio and cohort bracket",
            "Donaldson 2026 Sports Med Open doi:10.1186/s40798-026-01099-6",
            "REPRO",
            f"ratio {ratio:.5f}; cohort 1.43/1.56 inside (0.34, 2.12)",
            "recreational about six-fold larger than elite (2.12 vs 0.34 "
            "min per ug/m3); pooled slopes 1.43 (men) and 1.56 (women)",
            "0.5 on the ratio; a strict bracket for the cohort slopes",
            detail,
            "a source reports a level ratio outside 6 +/- 0.5 or a cohort "
            "slope outside the elite-recreational bracket")
    return _ok(*args) if ok else _bad(*args)


def f12_air_pm25_ci_straddles_zero_vs_no2(rp: E.EnvParams) -> FactResult:
    pm_contains = rp.pm25_ci_lo < 0.0 < rp.pm25_ci_hi
    pm_point_inside = rp.pm25_ci_lo <= rp.pm25_min_per_ugm3 <= rp.pm25_ci_hi
    no2_excludes = (rp.no2_ci_lo_male > 0.0) and (rp.no2_ci_hi_male > rp.no2_ci_lo_male)
    ok = pm_contains and pm_point_inside and no2_excludes
    detail = (f"PM2.5 point estimate {rp.pm25_min_per_ugm3} min per ug/m3 with "
              f"95 pct CI [{rp.pm25_ci_lo}, {rp.pm25_ci_hi}]: contains zero = "
              f"{pm_contains}, point estimate inside its own CI = "
              f"{pm_point_inside}. NO2 male CI [{rp.no2_ci_lo_male}, "
              f"{rp.no2_ci_hi_male}] excludes zero = {no2_excludes}. The "
              f"CONTRAST is the fact: A2 lists PM25 and NO2 as two DIRECT "
              f"observations, and in the largest marathon cohort one of them "
              f"has an effect indistinguishable from zero while the other "
              f"does not.")
    args = ("F12", "PM2.5 effect indistinguishable from zero; NO2 effect not",
            "Donaldson 2026 Sports Med Open doi:10.1186/s40798-026-01099-6",
            "LIMIT",
            f"PM2.5 CI [{rp.pm25_ci_lo}, {rp.pm25_ci_hi}] contains 0",
            "PM2.5: -0.13 min per ug/m3 (95 pct CI -0.67 to 0.40); "
            "NO2 men: 1.43 (95 pct CI 0.66 to 2.21)",
            "strict: the PM2.5 CI must straddle zero and the NO2 CI must not",
            detail,
            "a larger cohort separates the PM2.5 effect from zero")
    return _ok(*args) if ok else _bad(*args)


def f13_air_ventilation_scales_inhaled_dose(rp: E.EnvParams) -> FactResult:
    ve_ratio = rp.ve_elite_l_min / rp.ve_avg_l_min
    dep_ratio = rp.pm10_dep_elite_ug_h / rp.pm10_dep_avg_ug_h
    gap = abs(ve_ratio - dep_ratio)
    ok = gap <= 0.05
    detail = (f"elite/average minute ventilation = {rp.ve_elite_l_min}/"
              f"{rp.ve_avg_l_min} = {ve_ratio:.5f}; elite/average deposited "
              f"PM10 mass = {rp.pm10_dep_elite_ug_h}/{rp.pm10_dep_avg_ug_h} = "
              f"{dep_ratio:.5f}; gap = {gap:.5f}. Deposition scales "
              f"essentially 1:1 with ventilation at a fixed concentration, "
              f"which is why the model carries `dose_inhaled` as concentration "
              f"* ventilation * time rather than as concentration alone. The "
              f"two ratios come from the SAME measurement in the source, so "
              f"this is a consistency check on the source's own numbers as "
              f"much as on the model.")
    args = ("F13", "inhaled pollutant dose scales with ventilation, not time",
            "Zoladz 2021 (reported ventilation and deposited PM10 dose for "
            "elite and average marathon runners at 50 ug/m3)",
            "REPRO",
            f"ventilation ratio {ve_ratio:.5f} vs deposition ratio "
            f"{dep_ratio:.5f}",
            "elite 115 L/min and 83 ug/h; average 62 L/min and 45 ug/h",
            "0.05 on the ratio difference",
            detail,
            "a source reports ventilation and deposition ratios that diverge "
            "by more than 0.05")
    return _ok(*args) if ok else _bad(*args)


def f14_wind_pugh_anchor_and_prediction(rp: E.EnvParams) -> FactResult:
    anchor = E.wind_cost_frac(21.5 / 3.6, 0.0, rp)
    sprint = E.wind_cost_frac(10.0, 0.0, rp)
    vo2_anchor = E.vo2_running_mlkgmin(21.5 / 3.6, rp)
    ok = abs(anchor - 0.08) <= 1e-9 and abs(sprint - 0.16) <= 0.03 \
        and (45.0 <= vo2_anchor <= 75.0)
    k = E.wind_k(rp)
    detail = (f"V'O2 at 21.5 km/h = {vo2_anchor:.4f} mL/kg/min, checked "
              f"against a DECLARED plausibility bracket [45, 75] -- without "
              f"that third clause the speed-V'O2 slope and the rest intercept "
              f"are almost harmless, because k is re-fitted and absorbs them "
              f"both. The bracket is wide on purpose: it rejects nonsense "
              f"(a 9 or an 88 mL/kg/min runner) and nothing else. "
              f"k is DERIVED, not fitted freely: it is pinned by the single "
              f"published point (8 pct at 21.5 km/h), giving k = {k:.6f} "
              f"mL/kg/min per (m/s)^{rp.wind_exp:.0f}. The 100 m sprint value "
              f"is then a genuine PREDICTION and lands at {100.0 * sprint:.3f} "
              f"pct against about 16 pct published -- a gap of "
              f"{abs(100.0 * sprint - 16.0):.3f} percentage points. An earlier "
              f"draft solved for k AND the V'O2 intercept jointly from the two "
              f"published fractions, which put resting V'O2 at 8.67 "
              f"mL/kg/min -- physiologically impossible. The intercept is "
              f"therefore fixed on physiological grounds and the sprint gap is "
              f"REPORTED, not tuned away.")
    args = ("F14", "wind cost: quadratic form, anchored at one published point",
            "Pugh 1970 J Physiol doi:10.1113/jphysiol.1970.sp009097",
            "REPRO",
            f"anchor {100.0 * anchor:.4f} pct at 21.5 km/h; sprint "
            f"{100.0 * sprint:.3f} pct at 10 m/s",
            "oxygen cost rises as the square of wind velocity; 8 pct at "
            "21.5 km/h; about 16 pct for a 100 m sprint",
            "exact on the anchor (1e-9, it defines k); 3 percentage points on "
            "the sprint",
            detail,
            "a source reports the wind-cost exponent as other than 2 at "
            "running speeds")
    return _ok(*args) if ok else _bad(*args)


def f15_altitude_hour_dose_out_of_consensus_band(rp: E.EnvParams) -> FactResult:
    dose = E.alt_hour_dose(2500.0, rp.alt_h_day_assumed, 28.0)
    lo_h = E.alt_hours_for_hour_dose(rp.alt_kmh_lo, 2500.0, 28.0)
    hi_h = E.alt_hours_for_hour_dose(rp.alt_kmh_hi, 2500.0, 28.0)
    above = dose > rp.alt_kmh_hi
    wellformed = rp.alt_kmh_lo < rp.alt_kmh_hi
    ok = above and (hi_h < 12.0) and wellformed
    detail = (f"canonical protocol: 2500 m x {rp.alt_h_day_assumed} h/day x "
              f"28 d = {dose:.1f} km*h, against the consensus band "
              f"[{rp.alt_kmh_lo}, {rp.alt_kmh_hi}] km*h -> "
              f"{'ABOVE' if above else 'not above'} the band. To land inside "
              f"the band the daily time at altitude would have to be "
              f"{lo_h:.3f} to {hi_h:.3f} h/day -- BELOW the 12-16 h/day at "
              f"which 'live high' is usually defined. So either the canonical "
              f"protocol over-doses, or the band and the definition disagree. "
              f"The model does not resolve this; it records it.")
    args = ("F15", "canonical LHTL hour-dose falls outside the consensus band",
            "Bonato 2023 (narrative review synthesising the altitude hour-dose "
            "band) versus Levine & Stray-Gundersen 1997 (the canonical "
            "protocol). The km*h metric itself traces to Gore/Ashenden, "
            "J Appl Physiol 2015 viewpoint 'Time for a new metric for "
            "hypoxic dose?', whose worked examples include 3 h/day x 5 "
            "day/wk for 4 weeks at 4500-5000 m (about 270 km*h) being "
            "inadequate to raise haemoglobin mass, and 2 weeks continuous at "
            "2500 m natural altitude being about equal to 3 weeks LHTL at "
            "3000 m when exposure hours are matched. Wilber 2007 (Int J "
            "Sports Physiol Perform 2(3):223) and the CASEM altitude "
            "consensus independently give 2000-2500 m for >=4 weeks at "
            ">=22 h/day for terrestrial altitude, and 2500-3000 m for "
            "12-16 h/day simulated. All of the latter were read via "
            "WebSearch 2026-10-16.",
            "LIMIT",
            f"{dose:.1f} km*h; band-fitting hours = {lo_h:.3f}-{hi_h:.3f} h/day",
            "consensus hour-dose band 578-687 km*h; the hour thresholds "
            "quoted by the same literature are >=22 h/day (terrestrial) and "
            "12-16 h/day (simulated)",
            "'outside the band' is a strict inequality; the 12 h/day "
            "boundary is the conventional 'live high' definition",
            detail,
            "a consensus source states the band in different units, or "
            "publishes a live-high protocol inside 8.3-9.8 h/day")
    return _ok(*args) if ok else _bad(*args)


def f16_cold_wind_chill_calibration_and_domain(rp: E.EnvParams) -> FactResult:
    val = E.wind_chill_c(-10.0, 30.0, rp)
    guard_t = guard_v = False
    try:
        E.wind_chill_c(15.0, 30.0, rp)
    except ValueError:
        guard_t = True
    try:
        E.wind_chill_c(-10.0, 3.0, rp)
    except ValueError:
        guard_v = True
    ok = (abs(val - (-20.0)) <= 1.0) and guard_t and guard_v
    detail = (f"model: {val:.4f} degC at -10 degC and 30 km/h, against "
              f"-20 degC on the published chart. Domain guards fire: "
              f"T_amb > 10 degC -> {guard_t}; v < 4.8 km/h -> {guard_v}. "
              f"The guard is part of the fact, because a wind-chill INDEX is "
              f"a flux index for a bare face at 1.4 m, not a temperature, and "
              f"extrapolating it outside its domain is the common error the "
              f"model refuses to make.")
    args = ("F16", "wind-chill index: calibration and domain refusal",
            "Osczevski & Bluestein 2005 Bull Am Meteorol Soc 86:1453-1458 "
            "doi:10.1175/bams-86-10-1453",
            "REPRO",
            f"{val:.4f} degC at (-10 degC, 30 km/h); guards {guard_t}/{guard_v}",
            "about -20 degC on the Environment Canada chart; defined only for "
            "T_amb <= 10 degC and v >= 4.8 km/h",
            "1.0 degC, i.e. the chart's own rounding step",
            detail,
            "a chart revision changes the -20 degC entry")
    return _ok(*args) if ok else _bad(*args)


def f17_heat_wbgt_dry_vs_humid_crossing(rp: E.EnvParams) -> FactResult:
    humid = E.wbgt_outdoor(35.0, 28.0, 40.0, rp)
    dry = E.wbgt_outdoor(35.0, 20.0, 40.0, rp)
    r_humid = E.wbgt_ehi_risk(humid, rp)
    r_dry = E.wbgt_ehi_risk(dry, rp)
    dr = E._dr("wbgt_ehi", rp)
    # The fact is the CROSSING, not saturation: 31.1 degC sits mid-ramp, so
    # asserting risk == 1.0 would be asserting the wrong thing (and it made
    # this fact fail on its own baseline before the assertion was fixed).
    ok = (r_humid > 0.0) and (r_dry == 0.0) \
        and (humid >= dr.d_min) and (dry < dr.d_min)
    detail = (f"same dry-bulb (35 degC) and globe (40 degC), different wet "
              f"bulb: humid (T_wb 28) -> WBGT {humid:.3f} -> risk "
              f"{r_humid:.4f}; dry (T_wb 20) -> WBGT {dry:.3f} -> risk "
              f"{r_dry:.4f}. Threshold {dr.d_min} degC. The SAME ambient "
              f"temperature therefore lands on OPPOSITE sides of the "
              f"exertional-heat-illness threshold -- which is why A2's single "
              f"`T_amb` observation cannot carry this domain, and why `T_wb` "
              f"and `T_g` are listed separately.")
    args = ("F17", "WBGT: humidity moves the same temperature across the "
            "EHI threshold",
            "Cooper 2016 J Athl Train doi:10.4085/1062-6050-51.8.08 "
            "(threshold) and the standard outdoor WBGT weights",
            "PRED",
            f"humid WBGT {humid:.3f} (risk {r_humid:.1f}); dry WBGT "
            f"{dry:.3f} (risk {r_dry:.1f})",
            "EHI risk increases substantially at WBGT >= 27.8 degC",
            "exact on both sides of the threshold -- the fact is the CROSSING",
            detail,
            "a source reports that WBGT does not separate dry and humid heat "
            "of equal dry-bulb temperature")
    return _ok(*args) if ok else _bad(*args)


def f18_humidity_sauna_route_is_time_gated(rp: E.EnvParams) -> FactResult:
    g25 = E.ha_session_gate(25.0, rp)
    g45 = E.ha_session_gate(45.0, rp)
    g90 = E.ha_session_gate(90.0, rp)
    g120 = E.ha_session_gate(120.0, rp)
    eff = E.ha_effective_days(7.0, 45.0, rp)
    ok = (g25 == 0.0) and (g90 == 1.0) and (g120 == 1.0) and (0.0 < g45 < 1.0) \
        and (abs(eff - 7.0 * g45) <= 1e-12)
    dr = E._dr("ha_sess_min", rp)
    detail = (f"session-length gate: {dr.d_min} min -> {g25:.6f} (exactly 0), "
              f"45 min -> {g45:.6f}, {rp.ha_sess_min_ref} min -> {g90:.6f} "
              f"(exactly 1), 120 min -> {g120:.6f} (clamped at 1). Seven days "
              f"of 45-min sauna therefore buys {eff:.6f} effective exposure "
              f"days. The floor at {dr.d_min} min is THIS MODEL'S PRED (no "
              f"literature threshold was obtained); what is testable is the "
              f"SHAPE -- exactly zero below, exactly one above, linear "
              f"between.")
    args = ("F18", "humid-heat (sauna) route to acclimation is time-gated",
            "post-exercise sauna bathing as a heat-acclimation route; the "
            "session-length floor is this model's own PRED",
            "PRED",
            f"gate(25 min)={g25:.4f}, gate(45)={g45:.4f}, gate(90)={g90:.4f}",
            "no literature threshold value obtained this round",
            "exact at both ends (0.0 below the floor, 1.0 at the reference); "
            "strict interior between",
            detail,
            "a source reports a session-length threshold for heat acclimation, "
            "which would replace the PRED floor")
    return _ok(*args) if ok else _bad(*args)


def f19_travel_controls_have_no_dose_response(rp: E.EnvParams) -> FactResult:
    channels = {dr.channel for dr in E.ENV_DOSE_RESPONSES.values()}
    has_travel = "TRAVEL" in channels
    n_ctrl = sum(1 for v in E.ENVIRONMENT_VOCAB
                 if v.group == "travel" and v.kind == "CTRL")
    consistent = (rp.travel_channel_claimed == has_travel)
    ok = (not has_travel) and consistent and (n_ctrl >= 5)
    detail = (f"travel CTRL quantities listed = {n_ctrl}; dose-response "
              f"channels present = {sorted(channels)}; a travel channel "
              f"exists = {has_travel}; the model CLAIMS one = "
              f"{rp.travel_channel_claimed}; claim matches reality = "
              f"{consistent}. This fact is a CONSISTENCY GUARD, not a "
              f"physiological claim: it exists so that the model's refusal to "
              f"quantify travel cannot quietly become an unmarked omission. "
              f"SCOPE, stated precisely because the first draft of this "
              f"string was too broad: what is absent is a PERFORMANCE "
              f"dose-response. A chronobiological RE-ENTRAINMENT heuristic "
              f"does exist and is widely cited (about 1 day of recovery per "
              f"time zone crossed, with eastward travel slower than "
              f"westward). That heuristic is a phase-shift rate, not a "
              f"dose-response on race performance, and it is not fitted to "
              f"any outcome this model predicts, so no TRAVEL channel is "
              f"added. Recording it here keeps this fact from being read as "
              f"'nothing is known about travel'.")
    args = ("F19", "travel/time-zone controls carry no quantified dose-response",
            "Janse van Rensburg 2021 (verbatim: 'evidence on optimal "
            "assessment and management is lacking'); against the "
            "chronobiological consensus rate of about 1 day per time zone "
            "crossed (Travel Medicine ch.42; Borden Institute, Military "
            "Preventive Medicine ch.15) -- both via WebSearch 2026-10-16",
            "CONFORM",
            f"{n_ctrl} travel CTRL quantities; 0 travel dose-responses; claim="
            f"{rp.travel_channel_claimed}",
            "a re-entrainment heuristic exists (about 1 day per time zone, "
            "asymmetric east vs west); a PERFORMANCE dose-response does not",
            "exact consistency between the claim flag and the presence of a "
            "channel",
            detail,
            "a source fits a travel quantity to a performance or "
            "re-entrainment outcome, which would let a travel channel be "
            "added")
    return _ok(*args) if ok else _bad(*args)


FACTS = (
    f01_heat_hct_drop_at_plateau,
    f02_heat_tau_upper_bound,
    f03_heat_decay_slope_hr_and_tc,
    f04_heat_days_to_lose_one_induction_day,
    f05_heat_reacq_speedup_in_band,
    f06_heat_drift_reduction_two_sided,
    f07_terrain_minetti_four_points,
    f08_terrain_polynomial_goes_negative_out_of_range,
    f09_altitude_gain_ratio_3wk3000_vs_4wk2500,
    f10_altitude_lhtl_gain_vs_blinded_null,
    f11_air_no2_level_ratio_and_bracket,
    f12_air_pm25_ci_straddles_zero_vs_no2,
    f13_air_ventilation_scales_inhaled_dose,
    f14_wind_pugh_anchor_and_prediction,
    f15_altitude_hour_dose_out_of_consensus_band,
    f16_cold_wind_chill_calibration_and_domain,
    f17_heat_wbgt_dry_vs_humid_crossing,
    f18_humidity_sauna_route_is_time_gated,
    f19_travel_controls_have_no_dose_response,
)

FACT_ID: Dict[str, object] = {fn(E.EnvParams()).id: fn for fn in FACTS}


# ======================================================================
# 2. NAMED BAD INPUTS
# ======================================================================
# Every entry must turn its own fact RED.  A key of the form "base.<field>"
# reaches into A3's own Params; anything else must be a field of EnvParams.
# `drs_override` is written as a nested dict.
BAD_INPUTS: Dict[str, List[Dict]] = {
    "F1": [{"ha_hct_max_pct": 12.0}],
    "F2": [{"ha_tau_ind_d": 1.5},
           {"ha_plateau_min_frac": 0.999}],
    "F3": [{"ha_decay_pct_per_d": 1.0},
           {"ha_decay_pct_per_d_tc": 0.0},
           {"ha_decay_is_linear": False}],
    "F4": [{"ha_tau_ind_d": 21.2}],
    # The band has two edges, so it needs a sample on each side: 9.0 puts the
    # upper edge BELOW the model's 9.995x, and the well-formed {20, 25} band
    # puts the lower edge ABOVE it. Without the second one ha_reacq_band_lo
    # is an untouched constant (the coverage gate caught exactly that).
    "F5": [{"ha_tau_reacq_d": 2.0},
           {"ha_reacq_band_hi": 9.0},
           {"ha_reacq_band_lo": 20.0, "ha_reacq_band_hi": 25.0}],
    "F6": [{"ha_tc_setpoint_drop_c": 0.0},
           {"base.drift_core_rise_per_h": 0.20}],
    "F7": [{"minetti_intercept": 4.0}],
    "F8": [{"minetti_intercept": 120.0}],
    "F9": [{"alt_sigma_m": 2000.0},
           {"alt_sigma_m": 500.0},
           {"alt_sigma_m": 300.0},
           {"alt_centre_m": 3000.0},
           {"alt_profile_override": "monotone"}],
    "F10": [{"alt_amp_s": 0.1},
            {"alt_centre_m": 100.0},
            {"alt_tau_d": 1.0},
            {"alt_tau_d": 60.0}],
    "F11": [{"no2_slope_recreational": 8.0},
            {"no2_slope_elite": 0.10},
            {"no2_slope_cohort_male": 3.0},
            {"no2_slope_cohort_female": 3.0}],
    "F12": [{"pm25_ci_hi": -0.05},
            {"pm25_ci_lo": 0.10},
            {"pm25_min_per_ugm3": 5.0},
            {"no2_ci_lo_male": -1.0},
            {"no2_ci_hi_male": -5.0}],
    "F13": [{"pm10_dep_elite_ug_h": 100.0},
            {"pm10_dep_avg_ug_h": 10.0},
            {"ve_elite_l_min": 80.0},
            {"ve_avg_l_min": 200.0}],
    "F14": [{"wind_exp": 3.0},
            {"wind_cost_at_21p5_pct": 12.0},
            {"vo2_slope": 1.0},
            {"vo2_rest_mlkgmin": 30.0}],
    "F15": [{"alt_h_day_assumed": 8.0},
            {"alt_kmh_hi": 1000.0},
            {"alt_kmh_lo": 2000.0}],
    # (F15's third entry inverts the band, so its WELL-FORMEDNESS clause is
    #  what fires -- see the `wellformed` term in f15.)
    "F16": [{"wc_calibration_offset_c": 5.0}],
    "F17": [{"wbgt_w_wb": 0.0, "wbgt_w_g": 0.0, "wbgt_w_amb": 1.0},
            {"drs_override": {"wbgt_ehi": {"d_min": 40.0, "d_sat": 60.0}}}],
    "F18": [{"drs_override": {"ha_sess_min": {"d_min": 100.0,
                                              "d_sat": 200.0}}},
            {"ha_sess_min_ref": 200.0}],
    "F19": [{"travel_channel_claimed": True}],
}

# Each entry must leave its own fact GREEN.  Whether it perturbs the fact's
# own reported numbers is NOT the test -- the test is the two below, checked
# as fields by run_environment.py --meta:
#   (1) the fact stays green, and
#   (2) the perturbation is REAL: it must change some OTHER fact's sim.
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "F1": [{"ha_tc_setpoint_drop_c": 0.6}],
    "F2": [{"ha_decay_pct_per_d": 2.6}],
    "F3": [{"ha_tau_ind_d": 1.1}],
    "F4": [{"ha_hct_max_pct": 4.0}],
    "F5": [{"ha_tau_ind_d": 1.30}],
    "F6": [{"ha_hct_max_pct": 6.5}],
    "F7": [{"alt_sigma_m": 300.0}],
    "F8": [{"alt_centre_m": 2100.0}],
    "F9": [{"minetti_intercept": 3.4}],
    "F10": [{"no2_slope_elite": 0.40}],
    "F11": [{"pm25_ci_lo": -0.5}],
    "F12": [{"alt_sigma_m": 450.0}],
    "F13": [{"minetti_intercept": 3.7}],
    "F14": [{"alt_h_day_assumed": 15.0}],
    "F15": [{"wc_calibration_offset_c": 1.0}],
    "F16": [{"travel_channel_claimed": True}],
    "F17": [{"pm10_dep_elite_ug_h": 90.0}],
    "F18": [{"ve_avg_l_min": 70.0}],
    "F19": [{"ha_tau_reacq_d": 5.0}],
}


# ======================================================================
# 3. Applying an override
# ======================================================================
def apply_override(base: E.EnvParams, override: Dict) -> E.EnvParams:
    """Return a copy of `base` with `override` applied.

    Raises KeyError on an unknown key.  Silently ignoring a typo would turn
    a bad input into a no-op and make the whole control layer lie.
    """
    import dataclasses
    valid = {f.name for f in dataclasses.fields(E.EnvParams)}
    base_fields = {f.name for f in dataclasses.fields(type(base.base))}
    kwargs = {f.name: getattr(base, f.name)
              for f in dataclasses.fields(E.EnvParams) if f.name != "base"}
    base_kwargs = {}
    for k, v in override.items():
        if k.startswith("base."):
            sub = k[5:]
            if sub not in base_fields:
                raise KeyError(f"apply_override: no such A3 Params field {k!r}")
            base_kwargs[sub] = v
        else:
            if k not in valid:
                raise KeyError(f"apply_override: no such EnvParams field {k!r}")
            kwargs[k] = v
    new_base = dataclasses.replace(base.base, **base_kwargs) if base_kwargs \
        else base.base
    kwargs.pop("drs_override", None)
    kwargs.pop("alt_profile_override", None)
    out = E.EnvParams(base=new_base,
                      drs_override=dict(base.drs_override or {}),
                      alt_profile_override=base.alt_profile_override,
                      **kwargs)
    if "drs_override" in override:
        merged = dict(out.drs_override)
        for dr_key, dr_val in override["drs_override"].items():
            if dr_key not in E.ENV_DOSE_RESPONSES:
                raise KeyError(f"apply_override: no such dose-response {dr_key!r}")
            for sub in dr_val:
                if sub not in {f.name for f in dataclasses.fields(E.EnvDoseResponse)}:
                    raise KeyError(
                        f"apply_override: no such dose-response field "
                        f"{dr_key}.{sub!r}")
            merged[dr_key] = {**merged.get(dr_key, {}), **dr_val}
        out.drs_override = merged
    if "alt_profile_override" in override:
        out.alt_profile_override = override["alt_profile_override"]
    return out


# ======================================================================
# 4. Running
# ======================================================================
def _run_one(fn, rp: E.EnvParams) -> FactResult:
    return fn(rp)


def _safe_run(fid: str, rp: E.EnvParams) -> FactResult:
    fn = FACT_ID.get(fid)
    if fn is None:
        return _err(fid, "(unknown)", "-", "-", f"no fact function for {fid!r}")
    try:
        return fn(rp)
    except Exception as exc:                       # noqa: BLE001
        return _err(fid, getattr(fn, "__name__", fid), "-", "-",
                    f"{type(exc).__name__}: {exc}")


def _run_all(rp: Optional[E.EnvParams] = None) -> Dict[str, FactResult]:
    rp = rp or E.EnvParams()
    return {fid: _safe_run(fid, rp) for fid in FACT_ID}


# ======================================================================
# 5. Double-sided control
# ======================================================================
@dataclass
class FactControl:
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
        return self.reddened and self.noop_ok and self.perturbation_real


def control_audit(rp: Optional[E.EnvParams] = None) -> List[FactControl]:
    """Run BOTH directions for every fact and report them as FIELDS.

      direction 1: feed each named bad input -> the fact MUST go RED, and at
                   least one of them must be a STRONG red (status FAIL), not
                   merely a constructor-layer ERROR.
      direction 2: feed each noop perturbation -> the fact MUST stay GREEN,
                   AND that perturbation must be REAL (it must change some
                   OTHER fact's reported numbers).  Without this third check
                   "stays green" is vacuously true for a perturbation that
                   changes nothing anywhere.
    """
    rp = rp or E.EnvParams()
    baseline = {fid: _run_all(rp)[fid] for fid in FACT_ID}
    out: List[FactControl] = []

    for fid in FACT_ID:
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        red = 0
        fails = 0
        for ov in bads:
            r = _safe_run(fid, apply_override(rp, ov))
            if r.status in RED_STATUSES:
                red += 1
            if r.status == "FAIL":
                fails += 1

        green = 0
        real = False
        witness = ""
        for ov in noops:
            rp2 = apply_override(rp, ov)
            r = _safe_run(fid, rp2)
            if r.status == "PASS":
                green += 1
            # is the perturbation real?  compare every OTHER fact's sim
            for other in FACT_ID:
                if other == fid:
                    continue
                o = _safe_run(other, rp2)
                if o.sim != baseline[other].sim:
                    real = True
                    witness = (f"{ov} changes {other}.sim")
                    break
            if real:
                break

        reddened = (red > 0) and (fails > 0)
        noop_ok = (len(noops) > 0) and (green == len(noops))
        note = ""
        if red > 0 and fails == 0:
            note = ("RED ONLY VIA ERROR/SKIP: no strong FAIL -- a "
                    "constructor-layer exception is NOT an assertion-layer "
                    "red (this is the exact bug the recovery package's "
                    "selftest caught).")
        if len(noops) == 0:
            note = "NO NOOP PERTURBATION DEFINED -- direction 2 not exercised."
        if not real and noops:
            note = ("PERTURBATION NOT REAL: the noop changes no other fact's "
                    "sim, so 'stays green' proves nothing.")
        out.append(FactControl(
            id=fid,
            bad_input_count=len(bads), reddened_count=red, fail_count=fails,
            noop_count=len(noops), noop_green_count=green,
            reddened=reddened, noop_ok=noop_ok, perturbation_real=real,
            witness=witness, note=note))
    return out
