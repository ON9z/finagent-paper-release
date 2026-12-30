"""
facts_strength.py -- published quantitative facts that the strength extension
must reproduce, each with a TOLERANCE and a PRIMARY SOURCE, and each with a
NAMED BAD INPUT that must turn it red (criterion 10).

Fact tiers (disclosed per fact, never guessed by the reader)
    REPRO   : the number was NOT used to set any parameter.  Cross-source test.
    CONFORM : a parameter was set with this number (or its direction) in view.
              Parameter-range consistency, NOT independent evidence.
    CALIB   : the number WAS used to solve a constant.  Reported only so the
              residual is visible; it is NOT evidence for the model.

Every `sim` value is computed at call time from model_strength.py -- no number
is copied from a previous run (criterion 32: the value measured must be the
value written).

Confounds deliberately removed, and how
    S3 mode leg    : CON and PLYO train DIFFERENT group sets.  Load, sets,
                     reps and frequency are held identical, so the residual
                     difference is (contraction mode) x (which groups are
                     trained).  The published comparison is between MODALITIES,
                     so this is faithful to the source -- and it is written
                     down here so it is not read as a pure mode effect.
    S3 intensity   : p_1RM enters BOTH the quality factor and the session
                     volume.  The two arms are therefore matched on WEEKLY
                     VOLUME (4 sets x 4 reps x 0.69 == 3 sets x 4 reps x 0.92),
                     so the residual difference is the quality exponent alone.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict, List

import model_strength as MS


@dataclass
class FactResult:
    id: str
    name: str
    source: str
    tier: str            # REPRO | CONFORM | CALIB
    status: str          # PASS | FAIL | ERROR | SKIP
    sim: Dict
    published: Dict
    tol: Dict
    detail: str = ""

    def line(self) -> str:
        return ("[%s] %-4s %-26s tier=%-7s sim=%s published=%s tol=%s"
                % (self.status, self.id, self.name, self.tier,
                   _fmt(self.sim), _fmt(self.published), _fmt(self.tol)))


def _fmt(d: Dict) -> str:
    parts = []
    for k, v in d.items():
        parts.append("%s=%s" % (k, ("%.5g" % v) if isinstance(v, float) else v))
    return "{" + ", ".join(parts) + "}"


def _res(fid, name, source, tier, checks, detail=""):
    """checks: list of (label, sim_value, lo, hi, published_value)."""
    sim, pub, tol = {}, {}, {}
    ok = True
    for label, val, lo, hi, pv in checks:
        sim[label] = val
        pub[label] = pv
        tol[label] = "[%g, %g]" % (lo, hi)
        if not (lo <= val <= hi):
            ok = False
    return FactResult(fid, name, source, tier, "PASS" if ok else "FAIL",
                      sim, pub, tol, detail)


# ======================================================================
# S1 -- calibration certificate (CALIB tier; NOT evidence)
# ======================================================================
def s1_calibration_panel(p: MS.SParams, **kw) -> FactResult:
    """The two constants that were SOLVED are reported with their residual.

    The third leg is the same study's RFD result, which solved nothing -- it is
    the only independent leg here.  The study's VO2max and body-mass nulls are
    checked in S8, where their fault-injection knob lives (putting them here
    would make them unreachable-by-fault, i.e. tautologies).
    """
    st = MS.simulate(MS.Program.heavy(8, 3, 0.85, 4, 4), p)[-1]
    sq = ("HIP_EXT", "QUAD")
    g1 = MS.gain(st, sq)
    rfd_ratio = MS.rfd_gain(st, sq) / g1 if g1 else 0.0
    return _res("S1", "storen2008_calibration_panel",
                "PMID 18460997 (Storen 2008 MSSE, n=17, 8 wk, 4x4RM x3/wk)",
                "CALIB",
                [("oneRM_gain_frac", g1, 0.3319, 0.3321, "0.332 (SOLVED)"),
                 ("RE_gain_frac", MS.re_gain(st, p), 0.0499, 0.0501,
                  "0.050 (SOLVED)"),
                 ("RFD_over_1RM", rfd_ratio, 0.783 * 0.75, 0.783 * 1.25,
                  "0.783 (NOT solved)")],
                detail="legs 1-2 are the certificate for k_adapt=%s / eps_re=%s: "
                       "the residual is by construction and is NOT counted as a "
                       "reproduced fact.  leg 3 (RFD/1RM %s vs published 0.783) "
                       "is the only out-of-sample leg of this study, and it is "
                       "over-predicted by %.0f%%."
                       % (p.k_adapt, p.eps_re, "%.3f" % rfd_ratio,
                          100.0 * (rfd_ratio / 0.783 - 1.0)))


# ======================================================================
# S2 -- the 2-8% running-economy band (REPRO: no parameter set from it)
# ======================================================================
def s2_re_transfer_band(p: MS.SParams, **kw) -> FactResult:
    prog = MS.Program.heavy(10, 2, 0.80, 4, 5)
    re10 = MS.re_gain(MS.simulate(prog, p)[-1], p)
    re1 = MS.re_gain(MS.simulate(MS.Program.heavy(10, 1, 0.85, 4, 4), p)[-1], p)
    t0 = MS.marathon_time_min(50.0, 0.0)
    t1 = MS.marathon_time_min(50.0, re10)
    return _res("S2", "re_transfer_band",
                "PMID 29249083 (Blagrove 2018 Sports Med, 24 studies): RE "
                "improved 2-8% vs a running-only control", "REPRO",
                [("RE_frac_10wk_2perwk", re10, 0.02, 0.08, "2-8% band"),
                 ("RE_frac_10wk_1perwk", re1, 0.02, 0.08, "2-8% band")],
                detail="marathon time via A3's Daniels chain, VDOT 50: "
                       "%.3f -> %.3f min (%+.3f min, %+.2f%%) -- the number a "
                       "stopwatch can falsify."
                       % (t0, t1, t1 - t0, 100.0 * (t1 - t0) / t0))


# ======================================================================
# S3 -- dose moderators (CONFORM: orderings; the published CIs are unbounded)
# ======================================================================
def s3_dose_moderators(p: MS.SParams, **kw) -> FactResult:
    # (a) MODALITY: identical load / sets / reps / frequency
    con = MS.re_gain(MS.simulate(MS.Program(10, 3, "CON", 0.80, 4, 4), p)[-1], p)
    ssc = MS.re_gain(MS.simulate(MS.Program(10, 3, "PLYO", 0.80, 4, 4, 0.5),
                                 p)[-1], p)
    # (b) INTENSITY: weekly volume matched exactly (4x4x0.69 == 3x4x0.92)
    hi = MS.re_gain(MS.simulate(MS.Program(10, 3, "HEAVY", 0.92, 3, 4), p)[-1], p)
    lo = MS.re_gain(MS.simulate(MS.Program(10, 3, "HEAVY", 0.69, 4, 4), p)[-1], p)
    # (c) DURATION
    lng = MS.re_gain(MS.simulate(MS.Program(12, 3, "HEAVY", 0.85, 4, 4), p)[-1], p)
    sht = MS.re_gain(MS.simulate(MS.Program(6, 3, "HEAVY", 0.85, 4, 4), p)[-1], p)
    return _res("S3", "dose_moderators",
                "PMID 36370207 (Sports Med Open 2022, 22 studies).  ORDERINGS "
                "are the sourced part: heavy>plyo, >=90%>lower, 10-14wk>6-8wk",
                "CONFORM",
                [("modality_ratio_CON_over_SSC", (con / ssc) if ssc else 0.0,
                  1.15, 2.50, "g 0.32/0.13 = 2.46"),
                 ("intensity_ratio_hi_over_lo", (hi / lo) if lo else 0.0,
                  1.05, 2.50, "g 0.31/0.17 = 1.82"),
                 ("duration_ratio_12_over_6", (lng / sht) if sht else 0.0,
                  1.05, 3.50, "g 0.45/0.21 = 2.14")],
                detail="the published 95%% CIs are UNBOUNDED in the informative "
                       "direction (e.g. the high-load CI -1.05 to 0.70 crosses "
                       "0), so only the SIGN of each contrast is testable from "
                       "that source.  The ratios above are asserted as "
                       "ORDERINGS inside deliberately loose bands, and those "
                       "bands are NOT derived from the source's point estimates.")


# ======================================================================
# S4 -- acute signature after ONE strength session (CONFORM)
# ======================================================================
def s4_acute_signature(p: MS.SParams, **kw) -> FactResult:
    fault_re = float(kw.get("fault_acute_re_gain", 0.0))
    fault_lac = float(kw.get("fault_acute_lactate", 0.0))
    r = MS.acute_response(MS.StrengthSession("HEAVY", 0.85, 4, 4), p,
                          fault_acute_re_gain=fault_re,
                          fault_acute_lactate=fault_lac).as_dict()
    D = 5.0   # operational threshold for "an effect", declared here, in %
    checks = [
        ("peak_torque_pct", r["peak_torque_pct"], -60.0, -D, "deleterious p=0.003"),
        ("ck_pct", r["ck_pct"], D, 400.0, "deleterious p<0.0001"),
        ("doms_pct", r["doms_pct"], D, 400.0, "deleterious p<0.0001"),
        ("rpe_pct", r["rpe_pct"], D, 200.0, "deleterious p<0.0001"),
        ("cmj_abs_pct", abs(r["cmj_pct"]), 0.0, D, "NO difference"),
        ("ve_abs_pct", abs(r["ve_pct"]), 0.0, D, "NO difference"),
        ("vo2_abs_pct", abs(r["vo2_pct"]), 0.0, D, "NO difference"),
        ("lactate_abs_pct", abs(r["lactate_pct"]), 0.0, D, "NO difference"),
        ("hr_abs_pct", abs(r["hr_pct"]), 0.0, D, "NO difference"),
    ]
    return _res("S4", "acute_signature",
                "PMID 35976540 (Sports Med Open 2022: 13 of 6532 references "
                "meta-analysed; effect threshold declared at %.0f%%)" % D,
                "CONFORM", checks,
                detail="the MAGNITUDES are ASSUME (the meta reports p-values, "
                       "not effect sizes); the testable content is the SPLIT: "
                       "neuromuscular / damage markers move, aerobic markers do "
                       "not.  'no difference' is operationalised as "
                       "|delta| < %.0f%%, which is this file's choice, not the "
                       "paper's." % D)


# ======================================================================
# S5 -- dose-response shape (CONFORM)
# ======================================================================
def s5_dose_response_shape(p: MS.SParams, **kw) -> FactResult:
    g05, h05 = MS.gain_at_volume(0.5, p=p)
    g1, h1 = MS.gain_at_volume(1.0, p=p)
    g2, h2 = MS.gain_at_volume(2.0, p=p)
    curv_str = (g2 - g1) / (g1 - g05) if (g1 - g05) > 1e-12 else 9.9
    curv_hyp = (h2 - h1) / (h1 - h05) if (h1 - h05) > 1e-12 else 9.9
    f1 = MS.gain_at_frequency(1, p=p)
    f4 = MS.gain_at_frequency(4, p=p)
    df_hyp = abs(f4[1] - f1[1]) / f1[1] if f1[1] > 1e-12 else 9.9
    return _res("S5", "dose_response_shape",
                "PMID 41343037 (Pelland 2026 Sports Med, 67 studies / 2058 "
                "participants): volume slope > 0 posterior 100% for BOTH; "
                "diminishing returns considerably more pronounced for STRENGTH; "
                "frequency 100% for strength, <100% (negligible) for hypertrophy",
                "CONFORM",
                [("volume_slope_strength", g2 - g1, 1e-9, 1.0, "> 0 (100%)"),
                 ("volume_slope_hypertrophy", h2 - h1, 1e-9, 1.0, "> 0 (100%)"),
                 ("strength_curvature", curv_str, 0.0, 0.999, "< 1"),
                 ("hypertrophy_curvature", curv_hyp, 0.0, 0.999, "< 1"),
                 ("strength_curvature_lt_hyper", curv_str, 0.0, curv_hyp * 0.999,
                  "strength more pronounced"),
                 ("freq_slope_strength", f4[0] - f1[0], 1e-9, 1.0, "> 0 (100%)"),
                 ("freq_effect_hypertrophy_rel", df_hyp, 0.0, 0.15, "negligible")],
                detail="curvature = [g(2V)-g(V)] / [g(V)-g(V/2)] on the VOLUME "
                       "axis at FIXED frequency; the frequency axis holds WEEKLY "
                       "SET VOLUME constant.  Minimum effective frequency "
                       "(emergent -- there is no threshold constant in the "
                       "code) = %d sessions/wk."
                       % MS.min_effective_frequency(p, 10))


# ======================================================================
# S6 -- two-channel injury (REPRO: the magnitude was never used as a target)
# ======================================================================
def s6_injury_two_channel(p: MS.SParams, **kw) -> FactResult:
    st = MS.simulate(MS.Program.multicomponent(39, 3), p)[-1]
    r = MS.program_injury_rr(st, p)
    lb = MS.struct_tau_lower_bound(p=p)
    spike = MS.load_spike_ratio(1.5, p)
    gov = r["overuse_rr_governed_sites"]
    return _res("S6", "injury_two_channel",
                "PMID 40937763 (Naderi 2026 RCT, n=264, 39 wk): overuse 4.04 vs "
                "7.61 per 1000 h; acute = no significant difference", "REPRO",
                [("overuse_rr_governed_sites", gov, 0.30, 0.90,
                  "recomputed 4.04/7.61 = 0.531"),
                 ("acute_rr", r["acute_rr"], 0.85, 1.10, "NS (~1.0)"),
                 ("overuse_minus_acute", gov - r["acute_rr"], -1.0, -0.02,
                  "overuse falls, acute does not"),
                 ("struct_tau_lower_bound_wk", lb, 40.0, 400.0,
                  "derived here, NOT published"),
                 ("load_spike_rr_at_1.5x", spike, 1.5, 4.0,
                  "Gabbett 2016 ACWR>1.5 anchor")],
                detail="the abstract reports overall RRI 4.62 vs 8.71 /1000 h "
                       "(IRR 0.53, 95%% CI 0.37-0.77) and overuse 4.04 vs 7.61 "
                       "/1000 h, 'representing 47%% and 54%% risk reductions, "
                       "respectively'.  RECOMPUTED here: 4.62/8.71 = %.4f (47%%) "
                       "and 4.04/7.61 = %.4f (%.0f%%) -- so the paper's own two "
                       "rate pairs BOTH give 47%%, and the 54%% is not derivable "
                       "from any number in the abstract.  The target used below "
                       "is the recomputed %.3f for OVERUSE, which is the channel "
                       "this model has.  Sites mean over all six sites (equal "
                       "weight) = %.3f; the gap to the governed-site figure is "
                       "the site-coverage effect, printed rather than hidden."
                       % (4.62 / 8.71, 4.04 / 7.61, 100.0 * (1.0 - 4.04 / 7.61),
                          4.04 / 7.61, r["overuse_rr_sites_mean"]))


# ======================================================================
# S7 -- site specificity of the Nordic hamstring exercise (REPRO)
# ======================================================================
def s7_site_specificity_nhe(p: MS.SParams, **kw) -> FactResult:
    if p.fault_train_all_groups:
        prog = MS.Program(10, 2, ("ECC", "PLYO", "HEAVY"), 0.6, 3, 9, 4.0)
    else:
        prog = MS.Program.nhe(10, 2, 9)
    st = MS.simulate(prog, p)[-1]
    per = {s: MS.site_injury_rr(st, s, p) for s in MS.SITES}
    ham, ach = per["HAMSTRING"], per["ACHILLES"]
    return _res("S7", "site_specificity_nhe",
                "PMID 30808663 (van Dyk 2019 BJSM, 8459 athletes, 15 studies): "
                "NHE risk ratio 0.49, 95% CI 0.32-0.74", "REPRO",
                [("hamstring_rr", ham, 0.32, 0.74, "0.49 [0.32, 0.74]"),
                 ("achilles_rr_untrained_site", ach, 0.95, 1.05,
                  "1.00 (not a target)")],
                detail="the tolerance IS the published 95%% CI -- no invented "
                       "band.  Full six-site table: %s"
                       % ", ".join("%s=%.3f" % (s, per[s]) for s in MS.SITES))


# ======================================================================
# S8 -- interference with endurance training (CONFORM; two legs structural)
# ======================================================================
def s8_interference(p: MS.SParams, **kw) -> FactResult:
    fault_au = float(kw.get("fault_str_as_aerobic_au", 0.0))
    prog = MS.Program.heavy(10, 3)
    c = MS.concurrent(prog, p, fault_str_as_aerobic_au=fault_au)
    lo = MS.concurrent(prog, replace(p, endurance_intensity=0.8))
    hi = MS.concurrent(prog, replace(p, endurance_intensity=1.4))
    return _res("S8", "interference",
                "PMID 27857692: 1RM +38.5% (RT alone) vs +28.7% (HIT+RT) / "
                "+27.5% (MICT+RT); PMID 18460997: VO2max and body mass "
                "unchanged in the same runners who gained strength", "CONFORM",
                [("attenuation", c.attenuation, 0.20, 0.34, "0.255 - 0.286"),
                 ("vo2max_vs_endurance_only_abs",
                  abs(c.vo2max_vs_endurance_only), 0.0, 0.01, "no difference"),
                 ("HIT_vs_MICT_attenuation_gap",
                  abs(hi.attenuation - lo.attenuation), 0.0, 0.01,
                  "endurance intensity does not mediate it")],
                detail="leg 1 is CALIBRATED (k_int_ae) -- consistency, not "
                       "evidence.  legs 2-3 are STRUCTURAL: a strength session "
                       "carries no aerobic stimulus, so it cannot move aerobic "
                       "fitness; and the fatigue pool it shares with running is "
                       "not an intensity-dependent term.  Each is falsified by "
                       "its own named fault.")


# ======================================================================
# S9 -- running-economy durability (CONFORM)
# ======================================================================
def s9_re_durability(p: MS.SParams, **kw) -> FactResult:
    st = MS.simulate(MS.Program.heavy(10, 2, 0.85, 4, 5), p)[-1]
    i0 = MS.re_at_duration(st, 0, p)
    i15 = MS.re_at_duration(st, 15, p)
    i90 = MS.re_at_duration(st, 90, p)
    ctl = MS.simulate(MS.Program(10, 0), p)[-1]
    ctl90 = MS.re_at_duration(ctl, 90, p)
    return _res("S9", "re_durability",
                "PMID 40016936 (Zanini 2025 MSSE, RCT n=28, 10 wk maximal "
                "strength + plyometrics 2x/wk): RE over 90 min -2.1% (E+S) vs "
                "+0.6% (E), interaction p=0.003", "CONFORM",
                [("improvement_90_minus_15", i90 - i15, 0.005, 0.20,
                  "durability gain grows with duration"),
                 ("improvement_at_15_positive", i15, 0.005, 0.20,
                  "still better than before training"),
                 ("durability_term_0_to_90", i90 - i0, 0.010, 0.040,
                  "size of the durability channel"),
                 ("control_abs_improvement_90", abs(ctl90), 0.0, 0.02,
                  "+0.6% (within noise of 0)")],
                detail="NOT comparable head-to-head with the published "
                       "headline: Zanini does not report the FRESH-state RE "
                       "change, so their 90-min figure cannot be decomposed "
                       "into fresh gain vs durability gain.  This fact therefore "
                       "tests the durability TERM only, and says so.  Trained: "
                       "%+.4f (0 min) -> %+.4f (15) -> %+.4f (90)."
                       % (i0, i15, i90))


# ======================================================================
# S10 -- cross-source discrepancy, and the guard against tuning it away
# ======================================================================
def s10_cross_source_discrepancies(p: MS.SParams, **kw) -> FactResult:
    core = MS.re_gain(MS.simulate(MS.Program.core(8, 3), p)[-1], p)
    pub_core = 2.4 / 52.4                       # 52.4 -> 50.0 mL/kg/min
    gap = pub_core - core
    st39 = MS.simulate(MS.Program.multicomponent(39, 3), p)[-1]
    need = MS.required_load_reduction(MS.gain(st39), 0.531, p)
    return _res("S10", "cross_source_discrepancies",
                "PMID 30849105 (Hung 2019 PLoS One: 8 wk core training 3x/wk, "
                "VO2 at stage 4 52.4 -> 50.0 mL/kg/min = -%.2f%%, within-group) "
                "+ the PMID 40937763 aggregate magnitude" % (100 * pub_core),
                "CONFORM",
                [("core_RE_gap_frac", gap, 0.030, 0.100,
                  "model %.4f vs study %.4f" % (core, pub_core)),
                 ("required_load_reduction_frac", need, 0.03, 0.25,
                  "residual the capacity channel cannot explain")],
                detail="this fact asserts that the model DOES NOT match, and it "
                       "goes red if the mismatch is tuned away (e.g. by raising "
                       "SParams.w_re_core).  It is a guard against silent "
                       "calibration, not a success claim.  model core-only RE "
                       "= %.4f (%.2f%%), study = %.4f (%.2f%%)."
                       % (core, 100 * core, pub_core, 100 * pub_core))


FACTS = [s1_calibration_panel, s2_re_transfer_band, s3_dose_moderators,
         s4_acute_signature, s5_dose_response_shape, s6_injury_two_channel,
         s7_site_specificity_nhe, s8_interference, s9_re_durability,
         s10_cross_source_discrepancies]

FACT_IDS = ["S%d" % (i + 1) for i in range(len(FACTS))]

# ----------------------------------------------------------------------
# NAMED BAD INPUTS.  Each entry: name, optional SParams overrides, optional
# kwargs for the fact function.  Every fact has >= 1, and every one of them
# must turn ITS OWN fact red -- run_strength.py --selftest proves it and prints
# the evidence.
# ----------------------------------------------------------------------
BAD_INPUTS: Dict[str, List[Dict]] = {
    "S1": [
        dict(name="k_adapt_halved", params=dict(k_adapt=0.050)),
        dict(name="eps_re_zeroed", params=dict(eps_re=0.0)),
        dict(name="rfd_ceiling_crushed", params=dict(max_gain_rfd=0.05)),
    ],
    "S2": [
        dict(name="transfer_switched_off", params=dict(eps_re=0.0)),
        dict(name="transfer_doubled", params=dict(eps_re=45.0)),
    ],
    "S3": [
        dict(name="contraction_mode_erased", params=dict(mode_flat=True)),
        dict(name="intensity_blind", params=dict(inten_exp=0.0)),
        dict(name="ceiling_reached_in_6wk", params=dict(max_gain=0.05)),
    ],
    "S4": [
        dict(name="acute_RE_improvement_fault",
             kwargs=dict(fault_acute_re_gain=-0.10)),
        dict(name="damage_pathway_removed",
             params=dict(c_dmg_ecc=0.0, c_dmg_con=0.0)),
        dict(name="peak_torque_effect_erased", params=dict(pt_max=0.5)),
        dict(name="rpe_effect_erased", params=dict(rpe_k=0.0)),
        dict(name="potentiation_removed", params=dict(pap_frac=0.0)),
        dict(name="ventilation_ceiling_absurd", params=dict(ve_max=50.0)),
        dict(name="hr_ceiling_absurd", params=dict(hr_max=20.0)),
        dict(name="lactate_path_opened",
             kwargs=dict(fault_acute_lactate=0.5)),
    ],
    "S5": [
        dict(name="strength_never_saturates", params=dict(v_half_str=500.0)),
        dict(name="frequency_ignored", params=dict(w_freq=0.0)),
        dict(name="volume_response_flat", params=dict(v_exp=0.0)),
        dict(name="hypertrophy_becomes_frequency_sensitive",
             params=dict(fault_hyp_freq=3.0)),
    ],
    "S6": [
        dict(name="tissue_adapts_as_fast_as_muscle",
             params=dict(struct_tau_wk=11.0)),
        dict(name="risk_exponent_absurd", params=dict(risk_exp=4.0)),
        dict(name="load_distribution_made_wild", params=dict(load_cv=3.0)),
        dict(name="risk_exponent_flattened", params=dict(risk_exp=0.2)),
    ],
    "S7": [
        dict(name="single_exercise_credited_whole_body",
             params=dict(fault_train_all_groups=True)),
        dict(name="no_strength_adaptation", params=dict(k_adapt=0.0)),
    ],
    "S8": [
        dict(name="strength_counted_as_aerobic_AU",
             kwargs=dict(fault_str_as_aerobic_au=1.0)),
        dict(name="endurance_intensity_mediates_interference",
             params=dict(fault_intensity_exponent=1.5)),
        dict(name="interference_effect_removed", params=dict(k_int_ae=0.0)),
    ],
    "S9": [
        dict(name="durability_channel_off", params=dict(re_durability_k=0.0)),
        dict(name="no_strength_adaptation", params=dict(k_adapt=0.0)),
        dict(name="re_weights_unnormalised", params=dict(w_re_core=0.0)),
    ],
    "S10": [
        dict(name="core_weight_tuned_to_match", params=dict(w_re_core=0.60)),
        dict(name="load_distribution_made_wild", params=dict(load_cv=3.0)),
    ],
}


# ----------------------------------------------------------------------
# NO-OP INPUTS.  Each entry names an OFF-PATH parameter -- one that does not
# enter this fact's computation at all -- and moves it.  The fact must come out
# BIT-IDENTICAL.  This is the other half of criterion 10: a bad input proves the
# fact CAN go red, a no-op proves it is not red for free (a permanently-red fact
# has no discriminating power either).  `("x", k)` means `base_field * k`, so the
# claim survives a change of default.
# ----------------------------------------------------------------------
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "S1": [dict(name="injury_clock_moved", params=dict(risk_exp=("x", 3.0)))],
    "S2": [dict(name="injury_clock_moved", params=dict(risk_exp=("x", 3.0)))],
    "S3": [dict(name="injury_clock_moved", params=dict(risk_exp=("x", 3.0)))],
    "S4": [dict(name="injury_clock_moved", params=dict(risk_exp=("x", 3.0)))],
    "S5": [dict(name="injury_clock_moved", params=dict(risk_exp=("x", 3.0)))],
    "S6": [dict(name="re_coefficient_moved", params=dict(eps_re=("x", 3.0)))],
    "S7": [dict(name="re_coefficient_moved", params=dict(eps_re=("x", 3.0)))],
    "S8": [dict(name="injury_clock_moved", params=dict(risk_exp=("x", 3.0)))],
    "S9": [dict(name="injury_clock_moved", params=dict(risk_exp=("x", 3.0)))],
    "S10": [dict(name="acute_ceiling_moved", params=dict(pt_max=("x", 3.0)))],
}


# ----------------------------------------------------------------------
# SCALE-ONLY INPUTS, applied to EVERY fact.  Each multiplies one LINEAR
# magnitude constant and changes nothing else.  Purpose (the second class of
# blind spot named by the team lead): an assertion of SHAPE / PROPORTION is
# invariant under a pure scale change, so a scale fault can NEVER falsify it.
# The per-leg table in run_strength.py records, for every leg, whether any
# scale-only input moves it -- `scale_moved: false` on a shape leg is EXPECTED
# and means "its falsifier must change the shape, not the magnitude".
# ----------------------------------------------------------------------
SCALE_INPUTS: List[Dict] = [
    dict(name="%s_%s" % (f, d), params={f: ("x", m)})
    for f, m, d in [
        ("eps_re", 10.0, "x10"), ("eps_re", 0.1, "div10"),
        ("k_adapt", 10.0, "x10"), ("k_adapt", 0.1, "div10"),
        ("k_adapt_hyp", 10.0, "x10"), ("k_adapt_hyp", 0.1, "div10"),
        ("k_int_ae", 10.0, "x10"), ("k_int_ae", 0.1, "div10"),
        ("pt_max", 10.0, "x10"), ("pt_max", 0.1, "div10"),
        ("ck_max", 10.0, "x10"), ("ck_max", 0.1, "div10"),
        ("doms_max", 10.0, "x10"), ("doms_max", 0.1, "div10"),
        ("ve_max", 10.0, "x10"), ("ve_max", 0.1, "div10"),
        ("hr_max", 10.0, "x10"), ("hr_max", 0.1, "div10"),
        ("rpe_k", 10.0, "x10"), ("rpe_k", 0.1, "div10"),
        ("struct_max", 10.0, "x10"), ("struct_max", 0.1, "div10"),
    ]
]


def run_one(idx: int, p: MS.SParams, **kw) -> FactResult:
    """Run fact `idx` under parameters `p`.  Never fails silently: an exception
    becomes an ERROR result (rc=2 downstream), because 'it did not run' is NOT
    'it passed' (criterion 10)."""
    fn = FACTS[idx]
    try:
        return fn(p, **kw)
    except Exception as exc:                                   # noqa: BLE001
        return FactResult(FACT_IDS[idx], fn.__name__, "", "?", "ERROR",
                          {}, {}, {}, repr(exc))


def bad_params(base: MS.SParams, overrides: Dict) -> MS.SParams:
    """Build a faulted parameter set.  Unknown field names raise loudly."""
    for k in overrides:
        if not hasattr(base, k):
            raise KeyError("bad input names a non-existent SParams field: %s" % k)
    return replace(base, **overrides)


def noop_params(base: MS.SParams, overrides: Dict) -> MS.SParams:
    """Like bad_params, but `("x", k)` is read as `base_field * k` so a no-op
    stays a no-op if a default changes."""
    out = {}
    for k, spec in overrides.items():
        if not hasattr(base, k):
            raise KeyError("no-op names a non-existent SParams field: %s" % k)
        if isinstance(spec, tuple) and len(spec) == 2 and spec[0] == "x":
            out[k] = getattr(base, k) * spec[1]
        else:
            out[k] = spec
    return replace(base, **out)


def legs_out_of_band(r: FactResult) -> set:
    """The leg labels of `r` that fell outside their tolerance band."""
    bad = set()
    for k, v in r.sim.items():
        lo, hi = (float(x) for x in r.tol[k].strip("[]").split(","))
        if not (lo <= v <= hi):
            bad.add(k)
    return bad
