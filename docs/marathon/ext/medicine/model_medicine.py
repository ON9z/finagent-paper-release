"""
model_medicine.py -- MEDICINE / INJURY / REHAB (D8): operators on A3 states + survival kernel

OWNERSHIP: docs/marathon/ext/medicine/** (B3).  This directory NEVER writes docs/marathon/sim/**.
DEPENDENCY: imports A3 `docs/marathon/sim/model.py` READ-ONLY (`import model as M`).
            Every operator below lands on some M function; A3's equations are NOT copied here.

WHY THIS FILE EXISTS
--------------------
A2-DOMAINS-AUDIT-20261016.md: D8 (medicine / injury / rehab) currently carries ONLY the A3
state quantity `DAM_*` -- there is no control quantity and no dynamics.  A domain with only a
state and no control cannot answer "what should the coach decide beforehand", so this file
writes every intervention as an OPERATOR on an A3 state and every measurable as an OBSERVABLE.

Three tables, one vocabulary (see MED_VOCAB):
    CTRL  = a quantity a coach / athlete / physician can DECIDE BEFORE THE FACT
    OBS   = a quantity that can only be MEASURED (never set)
    STATE = an A3 state variable (read-only mirror)
    DERIV = derived from the above
Every OBS that stands in for a CTRL MUST carry `proxy_of` + `err_mode` (which way it lies).

INJURY AS TIME-TO-EVENT  (the bridge to A4 / reliability theory)
---------------------------------------------------------------
An injury is not a scalar that goes up and down; it is an EVENT at an unknown time.  A3 gives
the accumulated damage `D_t` (a state); the observable is the FIRST CROSSING TIME

    T = inf{ t : D_t >= D_event }        (right-censored if no crossing inside the study)

so the whole domain plugs into survival / reliability theory:

    hazard            lambda(t | z) = lambda0(t) * exp( sum_i beta_i * z_i(t) )
    Weibull baseline  lambda0(t) = (k / eta) * (t / eta) ** (k - 1)
                      H0(t) = (t / eta) ** k          S0(t) = exp(-H0(t))
    hazard ratio      HR = exp( beta * (z1 - z0) )

THREE HARD RULES (written as code, not as prose)
------------------------------------------------
1. `DoseResponse.e(d)` must be monotone non-decreasing, `0 <= e <= e_max`, `e(d<=d_min)==0`,
   `e(d>=d_sat)==e_max`.
2. THRESHOLD IDENTITY: at `d <= d_min` the operator output must equal the baseline ELEMENT-WISE
   (not "approximately").
3. SATURATION IDENTITY: at `d >= d_sat` the output must equal the output at `d == d_sat`
   ELEMENT-WISE.
Deleting the threshold makes rule 2 go red immediately -- that is the executable version of
the phrase "minimum effective dose".

ASCII NOTE: this file is pure ASCII by construction (hard constraint for this package).  The
Chinese vocabulary table lives in README.md; the `cn` field here carries the English label.
"""
from __future__ import annotations

import dataclasses
import math
import os
import random
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

# ----------------------------------------------------------------------
# READ-ONLY reuse of A3's simulator.  Nothing under sim/ is written here.
# ----------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM = os.path.normpath(os.path.join(_HERE, "..", "..", "sim"))
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

import model as M  # noqa: E402  (A3, read-only)


# ======================================================================
# 0. NAME CENSUS (lesson 24) -- LIST the names of the domain BEFORE searching
# ======================================================================
# A grep only works once you guessed the word.  This table is the LIST, not a search result.
# kind: CTRL = control (decided beforehand) | OBS = observable | STATE = A3 state | DERIV = derived
# proxy_of: non-empty => this OBS is a PROXY for a control; err_mode says WHICH WAY it lies.
@dataclass(frozen=True)
class V:
    sym: str
    cn: str
    unit: str
    kind: str
    group: str
    protocol: str
    proxy_of: str = ""
    err_mode: str = ""


MED_VOCAB: Tuple[V, ...] = (
    # ---------------- epidemiology ----------------
    V("inj_site", "injury anatomical site", "site", "OBS", "epidemiology",
      "clinical diagnosis, coded (Achilles / MTSS / PFPS / plantar fascia / ITBS / hamstring / ...)",
      proxy_of="", err_mode="site coding depends on the case definition in use"),
    V("inj_tissue", "injured tissue type", "class", "OBS", "epidemiology",
      "tendon / bone / muscle / joint / ligament",
      proxy_of="", err_mode="overuse vs acute is retrospective; recall biases toward memorable events"),
    V("inj_case_def", "case definition used to COUNT an injury", "days lost", "CTRL", "epidemiology",
      "decide BEFORE the season: time-loss vs any-symptom vs medical-attention definition"),
    V("exposure_def", "exposure definition counted per session", "h", "CTRL", "epidemiology",
      "decide BEFORE the season what counts as an exposure hour (running only vs all sport)"),
    V("inc_rate", "incidence per 1000 h of running", "n/1000 h", "DERIV", "epidemiology",
      "inc_rate = events / exposure_h * 1000; denominator is the MANDATED exposure definition"),
    V("prev", "injury prevalence", "1", "OBS", "epidemiology",
      "cross-sectional; a different quantity from incidence (see fact M6)"),
    V("inc_overuse", "overuse share of injuries", "1", "OBS", "epidemiology",
      "diagnosis-based; depends on inj_case_def",
      proxy_of="inj_tissue", err_mode="single-source retrospective coding; both directions"),
    # ---------------- load management ----------------
    V("wk_load", "weekly training load prescription", "AU/wk", "CTRL", "loadmgmt",
      "the plan the coach writes; the denominator of every load ratio"),
    V("acwr_rule", "acute:chronic workload ratio rule", "1", "CTRL", "loadmgmt",
      "if used at all: WHICH windows and WHETHER the chronic window includes the acute one",
      proxy_of="", err_mode="a ratio whose numerator is re-used in its denominator is mathematically coupled (fact M7)"),
    V("acute_win", "acute window length", "day", "CTRL", "loadmgmt",
      "decide: 7 d (Gabbett) vs 14 d (some rugby codes)"),
    V("chronic_win", "chronic window length", "day", "CTRL", "loadmgmt",
      "decide: 28 d (Gabbett) vs 21/42 d"),
    V("wr_coupled", "is the acute window INSIDE the chronic window", "bool", "CTRL", "loadmgmt",
      "decide: coupled (numerator reused) vs uncoupled (disjoint windows)"),
    V("mono", "training monotony", "1", "CTRL", "loadmgmt",
      "monotony = mean(wk load) / sd(wk load) within the week"),
    V("strain", "training strain", "AU", "CTRL", "loadmgmt",
      "strain = weekly load * monotony"),
    V("growth_cap", "weekly progression cap", "fraction/wk", "CTRL", "loadmgmt",
      "decide BEFORE the block: the maximum allowed week-on-week increase"),
    V("acwr_val", "ACWR value", "1", "DERIV", "loadmgmt",
      "acwr_val = acute_win mean / chronic_win mean; the SAMPLING RULE is a control quantity"),
    # ---------------- rehab ----------------
    V("load_prog", "progressive loading prescription", "%1RM/week", "CTRL", "rehab",
      "decide: start %1RM, weekly increment, total weeks"),
    V("ecc_dose", "eccentric exercise dose", "sets x reps", "CTRL", "rehab",
      "decide: the eccentric volume per session"),
    V("pain_gate", "pain-monitoring gate", "VAS + next-morning rule", "CTRL", "rehab",
      "decide the continue/back-off rule BEFORE starting; see README unverified note"),
    V("rehab_vol", "training volume maintained during rehab", "km/wk", "CTRL", "rehab",
      "decide: whether to keep running during tendon rehab"),
    V("isom_test", "isometric strength test", "N", "OBS", "rehab",
      "hand-held dynamometry; protocol-dependent",
      proxy_of="load_prog", err_mode="joint angle and warm-up change the number; not interchangeable across clinics"),
    V("func_score", "patient-reported function score", "score", "OBS", "rehab",
      "VISA-A / VISA-P / KOOS etc.",
      proxy_of="load_prog", err_mode="ceiling effect near full recovery; patient expectation biases upward"),
    # ---------------- return to play ----------------
    V("rtp_battery", "RTP test battery composition", "test list", "CTRL", "rtp",
      "decide which tests count; the composition IS the criterion"),
    V("rtp_thr", "RTP pass threshold per test", "score", "CTRL", "rtp",
      "decide the number; Delaware-Oslo used > 90 on all tests"),
    V("rtp_rule", "conjunctive vs mean pass rule", "bool", "CTRL", "rtp",
      "decide: pass = ALL tests above threshold, or MEAN above threshold"),
    V("rtp_delay", "delay from surgery to return", "month", "CTRL", "rtp",
      "decide the earliest return date"),
    V("rtp_level", "return level", "level 1-4", "CTRL", "rtp",
      "decide the target: training vs full competition"),
    V("reinjury", "reinjury rate", "1", "OBS", "rtp",
      "follow-up dependent; the outcome the RTP policy is judged by"),
    # ---------------- screening / comorbidity ----------------
    V("pps_plan", "pre-participation screening plan", "panel", "CTRL", "screening",
      "decide the panel BEFORE the season (history / ECG / echo / labs)"),
    V("screen_int", "screening interval", "month", "CTRL", "screening",
      "decide how often the panel repeats"),
    V("ecg", "whether 12-lead ECG is included", "bool", "CTRL", "screening",
      "decide: history alone vs history + ECG (the yield differs by orders of magnitude)"),
    V("aed_plan", "on-course medical response plan", "plan", "CTRL", "screening",
      "decide: AED locations, responder density, response time"),
    V("syncope_hx", "personal/family history of syncope", "bool", "OBS", "screening",
      "self-report; the cheapest screening item and the least specific",
      proxy_of="pps_plan", err_mode="both: under-reported (denial) and over-reported (anxiety)"),
    # ---------------- cardiac ----------------
    V("ca_inc", "cardiac arrest incidence", "per 100000 participants", "OBS", "cardiac",
      "numerator = arrests, denominator = participants (NOT person-time)"),
    V("ca_fatal", "case fatality of cardiac arrest", "1", "OBS", "cardiac",
      "deaths / arrests; a DIFFERENT denominator from ca_inc"),
    V("nns", "number needed to encounter one event", "n", "DERIV", "cardiac",
      "nns = 1 / ca_inc; the yield of any screening or response plan aimed at that event"),
    # ---------------- iron ----------------
    V("iron_dose", "iron supplement dose", "mg elemental", "CTRL", "iron",
      "decide: dose per administration"),
    V("iron_route", "iron route", "oral/IV", "CTRL", "iron",
      "decide: oral vs intravenous"),
    V("iron_int", "iron dosing interval", "day", "CTRL", "iron",
      "decide: daily vs alternate-day; the interval IS a control quantity (fact M17)"),
    V("hepcidin", "hepcidin", "nmol/L", "OBS", "iron",
      "rises ~3-6 h after an oral dose and suppresses the next dose for ~24 h",
      proxy_of="iron_int", err_mode="assay-dependent reference range; single time point misses the diurnal peak"),
    V("ferritin", "serum ferritin", "ug/L", "OBS", "iron",
      "acute-phase reactant",
      proxy_of="iron_dose", err_mode="FALSELY HIGH in inflammation/infection (a low iron store can hide)"),
    V("hb", "haemoglobin", "g/L", "OBS", "iron",
      "population-dependent cut-offs; falls LATE relative to ferritin",
      proxy_of="iron_dose", err_mode="stays normal in iron-deficient non-anaemic states => underestimates the gap"),
    # ---------------- vitamin D ----------------
    V("vitd_dose", "vitamin D supplement dose", "IU/wk", "CTRL", "vitd",
      "decide: dose; the response is NON-MONOTONE (fact M16)"),
    V("s25ohd", "serum 25(OH)D", "nmol/L", "OBS", "vitd",
      "the marker people screen; its link to bone health in healthy athletes is not established",
      proxy_of="vitd_dose", err_mode="assay-standardisation differs between labs; season drives the value more than the dose"),
    V("vitd_tox", "vitamin D toxicity threshold", "nmol/L", "OBS", "vitd",
      "reported toxic only above 180 nmol/L; the DEFICIENCY threshold itself is contested (fact M16)",
      proxy_of="vitd_dose", err_mode="the deficiency cut-off is disputed between authorities => the screening verdict flips with the authority chosen"),
    # ---------------- RED-S / energy availability ----------------
    V("ea", "energy availability target", "kcal/kg FFM/day", "CTRL", "reds",
      "decide the fuelling target; 45 is the stated optimal, 30 the disruption threshold"),
    V("ei", "energy intake", "kcal/day", "CTRL", "reds",
      "decide: the food plan"),
    V("eee", "exercise energy expenditure", "kcal/day", "OBS", "reds",
      "estimated from devices/diaries",
      proxy_of="ei", err_mode="wearable EE is biased by mode and intensity; under-reporting of intake and over-reporting of EE compound"),
    V("lea", "low energy availability flag", "bool", "DERIV", "reds",
      "lea = ea < lea_thr; the flag inherits the threshold's uncertainty"),
    V("lea_thr", "low-EA threshold", "kcal/kg FFM/day", "OBS", "reds",
      "the IOC/SACN style cut-off; a CONVENTION, not a measurement",
      proxy_of="ea", err_mode="a hard cut-off applied to a continuous, noisy quantity => misclassifies both ways near the line"),
    V("rmr_ratio", "resting metabolic rate ratio", "1", "OBS", "reds",
      "measured RMR / predicted RMR",
      proxy_of="lea", err_mode="prediction equation choice moves the denominator; a low ratio is neither sensitive nor specific"),
    V("menstr", "menstrual status", "class", "OBS", "reds",
      "self-report; a RED-S consequence and a screening item",
      proxy_of="ea", err_mode="self-report; hormonal-contraception users are systematically misclassified"),
    V("bmd", "bone mineral density", "g/cm2", "OBS", "reds",
      "DXA; the endpoint that matters, measured too late to be a control target",
      proxy_of="ea", err_mode="site selection and machine change the number; a single Z-score hides the trajectory"),
    # ---------------- doping ----------------
    V("wada_class", "prohibited class applicability", "class", "CTRL", "doping",
      "decide from the WADA Prohibited List: is this substance in S0-S9 / M1-M3 / P1 at all"),
    V("tue", "therapeutic use exemption", "bool", "CTRL", "doping",
      "decide BEFORE treating: apply for a TUE"),
    V("incomp_win", "in-competition window", "time", "CTRL", "doping",
      "commences 23:59 on the day before the competition => the DOSE TIME relative to that instant is a control quantity"),
    V("dose_ceiling", "permitted inhaled dose ceiling", "ug/24h", "CTRL", "doping",
      "decide the prescribed inhaled dose; the 24 h and 8 h/12 h ceilings bind JOINTLY (fact M1)"),
    V("sample", "urine drug concentration", "ng/mL", "OBS", "doping",
      "the decision variable at the laboratory; a threshold on it is not the same as a dose limit",
      proxy_of="dose_ceiling", err_mode="hydration and timing shift the concentration at a fixed dose => a threshold can be crossed without any dose change"),
    # ---------------- survival / damage state ----------------
    V("dmg_state", "A3 cumulative damage state", "AU", "STATE", "survival",
      "A3 `D_t` from M.damage_series -- read-only"),
    V("tte", "time to injury event", "day", "OBS", "survival",
      "T = first crossing time of dmg_state above D_event; censored if no crossing"),
    V("censored", "censoring indicator", "bool", "OBS", "survival",
      "1 = no event observed inside the study window; dropping it biases every estimate upward"),
    V("haz", "hazard rate", "1/day", "DERIV", "survival",
      "lambda(t|z); the instantaneous event rate given survival to t"),
    V("hr", "hazard ratio", "1", "DERIV", "survival",
      "HR = exp(beta*(z1-z0)); the effect size a load-management policy is judged by"),
    V("surv", "survival function", "1", "DERIV", "survival",
      "S(t) = exp(-H(t))"),
    V("d_event", "event damage threshold", "AU", "CTRL", "survival",
      "decide: the dmg_state level counted as an injury event; EVERY incidence depends on it"),
)

VOCAB_REQUIRED_GROUPS = ("epidemiology", "loadmgmt", "rehab", "rtp", "screening",
                         "cardiac", "iron", "vitd", "reds", "doping", "survival")


# Weibull baseline parameters -- MODEL CONSTANTS, not knobs: the survival identities below must
# hold for ANY (k, eta), so exposing them as knobs would only create an unfalsifiable constant.
WEIBULL_K = 1.4
WEIBULL_ETA_D = 120.0

# Body-site tables, read verbatim this round (JSH 2021 doi:10.1016/j.jshs.2021.04.001):
#   incidence  : 'Achilles tendinopathy (10.3%), medial tibial stress syndrome (9.4%),
#                 patellofemoral pain syndrome (6.3%), plantar fasciitis (6.1%), ankle
#                 sprains (5.8%)'
#   prevalence : 'PFPS (16.7%), MTSS (9.1%), plantar fasciitis (7.9%), ITBS (7.9%),
#                 Achilles (6.6%)'
# They live here (not in facts_medicine) because they are DATA the model ranks; the EXPECTATION
# that the two rankings differ at rank 1 is what the fact asserts.
SITE_INCIDENCE_PCT = {"Achilles": 10.3, "MTSS": 9.4, "PFPS": 6.3,
                      "plantar_fascia": 6.1, "ankle_sprain": 5.8}
SITE_PREVALENCE_PCT = {"PFPS": 16.7, "MTSS": 9.1, "plantar_fascia": 7.9,
                       "ITBS": 7.9, "Achilles": 6.6}
SITE_TABLES = {
    "incidence": SITE_INCIDENCE_PCT,
    "prevalence": SITE_PREVALENCE_PCT,
    # WRONG AXIS, kept so the fact can be FED it: pooling the two axes is not a third axis -- it
    # is the single change that destroys the contrast the fact asserts (both "axes" then rank the
    # same table and share a top-ranked site).  A fact that cannot be fed its own defect is not
    # a falsifiable fact.
    "pooled": {k: SITE_INCIDENCE_PCT.get(k, 0.0) + SITE_PREVALENCE_PCT.get(k, 0.0)
               for k in set(SITE_INCIDENCE_PCT) | set(SITE_PREVALENCE_PCT)},
}
PUB_OVERALL_INCIDENCE_PCT = 40.2
PUB_OVERALL_INCIDENCE_TOL = 18.8


# ======================================================================
# 1. DOSE-RESPONSE: threshold + saturation
# ======================================================================
@dataclass(frozen=True)
class DoseResponse:
    """Piecewise-linear dose-response.  NOT a sigmoid -- a sigmoid has no real threshold and
    so cannot answer "below what dose is there NO effect" (lesson 06: a criterion must have an
    input that makes it false)."""
    key: str
    channel: str          # PERF | INJ | ABS | DET  -- which quantity it acts on
    dose_unit: str
    d_min: float          # threshold: d <= d_min => effect EXACTLY 0
    d_sat: float          # saturation: d >= d_sat => effect EXACTLY e_max
    e_max: float
    thr_prov: str         # LIT | PRED
    thr_src: str
    sat_prov: str
    sat_src: str
    polarity: int = +1    # +1: more dose = better   -1: more dose = worse

    def e(self, d: float) -> float:
        if d is None or d != d:                      # NaN guard
            raise ValueError(f"{self.key}: NaN dose")
        if d <= self.d_min:
            return 0.0
        if d >= self.d_sat:
            return self.e_max
        return self.e_max * (d - self.d_min) / (self.d_sat - self.d_min)

    def __post_init__(self) -> None:
        if not (self.d_min < self.d_sat):
            raise ValueError(f"{self.key}: need d_min < d_sat")
        if self.e_max <= 0:
            raise ValueError(f"{self.key}: need e_max > 0")


# ----------------------------------------------------------------------
# provenance labels:
#   LIT  = first-hand literature (the abstract text was READ verbatim this round; see README)
#   PRED = a testable prediction made by THIS model (never dressed up as a literature value)
# ----------------------------------------------------------------------
MED_DOSE_RESPONSES: Dict[str, DoseResponse] = {
    # ---- energy availability (RED-S) ----
    "ea_perf": DoseResponse(
        key="ea_perf", channel="PERF", dose_unit="kcal/kg FFM/day DEFICIT below 45",
        d_min=0.0, d_sat=15.0, e_max=0.15,
        thr_prov="LIT",
        thr_src="Front Nutr 2026 doi:10.3389/fnut.2026.1858754 (verbatim: 'remains below the "
                "optimal level of 45 kcal/kg FFM') => at EA 45 the deficit is ZERO, so zero "
                "deficit is the threshold: no impairment at or above 45",
        sat_prov="LIT",
        sat_src="Curr Dev Nutr 2025 doi:10.1016/j.cdnut.2025.106007 (verbatim: '63% of "
                "participants met criteria for low EA (<30 kcal/kg FFM/d)') => a 15 kcal/kg "
                "deficit (EA 30) is the disruption point, i.e. impairment saturates there",
        polarity=-1),
    # ---- vitamin D dose (the response is non-monotone; the kernel below is the RISING part only) ----
    "vitd_dose": DoseResponse(
        key="vitd_dose", channel="PERF", dose_unit="IU/week",
        d_min=0.0, d_sat=35000.0, e_max=1.0,
        thr_prov="PRED", thr_src="model prediction: no threshold below zero dose (there is no "
                                 "'safe minimum' in the published dose comparison)",
        sat_prov="LIT",
        sat_src="Owens 2017 MSSE doi:10.1249/mss.0000000000001105 -- the two arms were "
                "'35,000 or 70,000 IU/wk vitamin D3 for 12 wk' and the HIGH arm was detrimental "
                "=> 35000 is the peak of the dose axis in that trial",
        polarity=+1),
    # ---- iron: a single oral dose saturates fractional absorption ----
    "iron_dose": DoseResponse(
        key="iron_dose", channel="ABS", dose_unit="mg elemental",
        d_min=0.0, d_sat=200.0, e_max=1.0,
        thr_prov="PRED", thr_src="model prediction: no threshold (any absorbed iron is absorbed)",
        sat_prov="PRED",
        sat_src="model prediction: fractional absorption saturates by 200 mg elemental "
                "(the healthevidence/BSG style 200 mg single-dose ceiling); limited by the "
                "enteral DMT1 pathway => NOT a literature constant, flagged for testing",
        polarity=+1),
    # ---- load progression bands ----
    "load_weekly_growth": DoseResponse(
        key="load_weekly_growth", channel="INJ", dose_unit="fraction/wk",
        d_min=0.10, d_sat=0.30, e_max=1.0,
        thr_prov="LIT",
        thr_src="Nielsen 2014 JOSPT doi:10.2519/jospt.2014.5164 -- the exposure bands were "
                "verbatim '<10% or regression, 10% to 30%, or more than 30%' => lower edge 10%",
        sat_prov="LIT",
        sat_src="Nielsen 2014 (same three bands) => the highest published band starts at 30%",
        polarity=-1),
    # ---- return-to-play delay ----
    "rtp_delay": DoseResponse(
        key="rtp_delay", channel="INJ", dose_unit="month since surgery",
        d_min=0.0, d_sat=9.0, e_max=1.0,
        thr_prov="LIT",
        thr_src="Delaware-Oslo doi:10.1136/bjsports-2016-096031 -- immediate return carries the "
                "highest risk => no lower threshold, 0 months is the worst point",
        sat_prov="LIT",
        sat_src="Delaware-Oslo (verbatim: 'significantly reduced by 51% for each month RTS was "
                "delayed until 9 months after surgery, after which no further risk reduction') "
                "=> the plateau is exactly 9 months",
        polarity=+1),
    # ---- screening interval ----
    "screen_int": DoseResponse(
        key="screen_int", channel="DET", dose_unit="month",
        d_min=6.0, d_sat=24.0, e_max=1.0,
        thr_prov="PRED", thr_src="model prediction: screening more often than every 6 months has "
                                 "no additional yield for the events in this domain",
        sat_prov="PRED",
        sat_src="model prediction: beyond 24 months the coverage loss saturates (fully uncovered)",
        polarity=+1),
}


def dose_response(key: str) -> DoseResponse:
    return MED_DOSE_RESPONSES[key]


@dataclass
class MedParams:
    """A3's `Params` PLUS the medicine-facing knobs.

    DESIGN CONSTRAINT (lesson 10): every constant for which THIS model has no literature value
    must live here -- otherwise it can be neither fed a bad input nor falsified.  Every field
    below must appear in at least one entry of `facts_medicine.BAD_INPUTS` (asserted by
    run_medicine.check_coverage).
    """
    base: M.Params = field(default_factory=M.Params)
    # ---- load series source (the coupling / ratio facts read this) ----
    load_source: str = "synthetic"      # synthetic | iid | const
    load_seed: int = 7
    study_days: int = 196
    acwr_acute: int = 7
    acwr_chronic: int = 28
    acwr_variant: str = "coupled"       # coupled | uncoupled | ewma  -- WHICH variant is "the metric"
    load_band_threshold: float = 0.30   # upper band edge; lower edge is pinned to 0.10 by LIT
    # ---- WADA ceilings ----
    wada_24h_cap_ug: float = 1600.0     # salbutamol 24 h ceiling (verbatim from the 2026 List)
    wada_8h_cap_ug: float = 600.0       # salbutamol 8 h ceiling
    wada_24h_doses: int = 3             # doses allowed inside 24 h by the 8 h rule
    wada_24h_cap_form_ug: float = 54.0  # formoterol 24 h ceiling
    wada_12h_cap_form_ug: float = 36.0  # formoterol 12 h ceiling
    wada_list_year: int = 2026          # the List is issued annually; a stale year is non-compliant
    wada_event_window_absolute_day: bool = False   # BAD RULE: treat the window as the calendar day
    wada_window_start_minute: int = 1439           # 23:59 on the day before the competition
    site_rank_axis: str = "incidence"              # incidence | prevalence -- WHICH axis ranks
    # ---- cardiac ----
    cardiac_incidence_per_100k: float = 0.54
    cardiac_fatal_per_100k: float = 0.39
    cardiac_cases: int = 59
    cardiac_fatal: int = 42
    # ---- return to play ----
    rtp_plateau_months: int = 9
    rtp_monthly_reduction: float = 0.49   # B(d) = 1 - 0.49**d  => 51% reduction in month 1
    rtp_pass_threshold: float = 90.0
    # ---- Achilles loading ladder ----
    ladder_pct_start: float = 55.0
    ladder_pct_end: float = 90.0
    ladder_weeks: int = 12
    ladder_reassess_every_wk: int = 2
    # ---- energy availability ----
    ea_lea: float = 22.3                # the LEA arm's measured EA (FASEB J 2024)
    ea_oea: float = 51.9                # the OEA arm's measured EA (same trial)
    # ---- vitamin D ----
    vitd_d_opt_iu: float = 35000.0
    vitd_d_tox_iu: float = 70000.0
    vitd_monotone: bool = False          # BAD KERNEL: pretend higher is always better
    vitd_serum_tox_nmol: float = 180.0   # Owens 2018: toxicity only above 180 nmol/L
    # ---- iron ----
    iron_dose_mg: float = 100.0
    iron_days: int = 28
    iron_interval_days: int = 2
    hepcidin_tau_h: float = 30.0         # suppression window after an oral dose, hours
    iron_abs_base: float = 0.20
    iron_abs_k_mg: float = 80.0
    # ---- sex stratification ----
    sex_rr_bone: float = 0.52            # males vs females, bone stress injury
    sex_rr_achilles: float = 1.86        # males vs females, Achilles tendinopathy
    # ---- incidence comparison arm ----
    inc_reference_group: str = "novice"  # novice | recreational -- WHICH arm is the reference
    # ---- published effect size to be RE-DERIVED (Nielsen 2014) ----
    hr_ci_hr: float = 1.59               # distance-related injury hazard ratio
    hr_ci_lo: float = 0.96
    hr_ci_hi: float = 2.66
    hr_ci_events: int = 202              # 874 novice runners / 202 injuries over 1 year
    # ---- survival ----
    d_event: float = 25.0                # dmg_state level counted as an injury event
    session_h_per_day: float = 1.0       # exposure kept by each training day
    # ---- meta (for feeding bad inputs) ----
    drs_override: Dict[str, Dict] = field(default_factory=dict)

    def drs(self) -> Dict[str, DoseResponse]:
        return dose_responses(**self.drs_override)


def dose_responses(**over: Dict) -> Dict[str, DoseResponse]:
    """A copy of the registry with PER-KEY field overrides (bad-input feeding only)."""
    out: Dict[str, DoseResponse] = {}
    for k, dr in MED_DOSE_RESPONSES.items():
        o = over.get(k)
        out[k] = dataclasses.replace(dr, **o) if o else dr
    return out


# ======================================================================
# 2. LOAD SERIES + THE COUPLING ARTEFACT
# ======================================================================
def loads_from_params(rp: "MedParams") -> List[float]:
    """The training-load series the whole load-management group is computed on.

    `synthetic` re-uses A3's own generator (so no new load model is invented here);
    `iid` and `const` exist so the coupling facts can be fed a decisive negative control.
    """
    if rp.load_source == "synthetic":
        return list(M.synthetic_history(seed=rp.load_seed, base=60.0))[:rp.study_days]
    if rp.load_source == "iid":
        r = random.Random(rp.load_seed)
        return [max(0.0, 60.0 + 20.0 * r.gauss(0.0, 1.0)) for _ in range(rp.study_days)]
    if rp.load_source == "const":
        return [60.0] * rp.study_days
    raise ValueError(f"load_source: unknown {rp.load_source!r}")


def window_means(loads: Sequence[float], win: int) -> List[Optional[float]]:
    """Trailing mean over `win` days; None until the window is full."""
    out: List[Optional[float]] = []
    for i in range(len(loads)):
        if i + 1 < win:
            out.append(None)
        else:
            out.append(sum(loads[i + 1 - win:i + 1]) / win)
    return out


def chronic_uncoupled(loads: Sequence[float], acute: int, chronic: int) -> List[Optional[float]]:
    """The chronic mean EXCLUDING the acute window (disjoint => no mathematical coupling)."""
    span = chronic - acute
    out: List[Optional[float]] = []
    for i in range(len(loads)):
        if i + 1 < chronic:
            out.append(None)
        else:
            out.append(sum(loads[i + 1 - chronic:i + 1 - acute]) / span)
    return out


def corr(x: Sequence[float], y: Sequence[float]) -> float:
    """Pearson correlation over the pairwise-complete part.  Zero variance => 0.0 (defined)."""
    pts = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    n = len(pts)
    if n < 3:
        return 0.0
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    sx = math.sqrt(sum((p[0] - mx) ** 2 for p in pts))
    sy = math.sqrt(sum((p[1] - my) ** 2 for p in pts))
    if sx == 0.0 or sy == 0.0:
        return 0.0
    return sum((p[0] - mx) * (p[1] - my) for p in pts) / (sx * sy)


def coupling_correlations(rp: Optional["MedParams"] = None) -> Dict[str, float]:
    """The mathematical-coupling measurement (fact M7).

    Returns corr(acute, chronic_coupled) and corr(acute, chronic_uncoupled).  The coupled
    chronic window CONTAINS the acute window, so the numerator is re-used in the denominator
    by construction -- that is the spurious correlation, and it is a property of the
    DEFINITION, not of the data.
    """
    rp = rp or MedParams()
    loads = loads_from_params(rp)
    acute = window_means(loads, rp.acwr_acute)
    chron_c = window_means(loads, rp.acwr_chronic)
    chron_u = chronic_uncoupled(loads, rp.acwr_acute, rp.acwr_chronic)
    return {
        "corr_acute_chronic_coupled": corr(acute, chron_c),
        "corr_acute_chronic_uncoupled": corr(acute, chron_u),
        "gap": corr(acute, chron_c) - corr(acute, chron_u),
    }


# ======================================================================
# 3. THE RATIO METRIC: is the numerator ever normalised?  (fact M8)
# ======================================================================
def acwr(loads: Sequence[float], acute: int, chronic: int, variant: str
         ) -> List[Optional[float]]:
    """The acute:chronic ratio in three variants.

    coupled   : chronic window INCLUDES the acute window (the conventional, coupled rule)
    uncoupled : chronic window EXCLUDES the acute window
    ewma      : exponentially weighted chronic denominator (span convention, lambda=2/(N+1))
    """
    if variant == "coupled":
        a = window_means(loads, acute)
        c = window_means(loads, chronic)
    elif variant == "uncoupled":
        a = window_means(loads, acute)
        c = chronic_uncoupled(loads, acute, chronic)
    elif variant == "ewma":
        a = window_means(loads, acute)
        c = list(M.ewma(loads, chronic))
    else:
        raise ValueError(f"acwr variant: unknown {variant!r}")
    out: List[Optional[float]] = []
    for x, y in zip(a, c):
        if x is None or y is None or y == 0.0:
            out.append(None)
        else:
            out.append(x / y)
    return out


def acwr_random_denominator(rp: "MedParams") -> List[Optional[float]]:
    """The SAME numerator divided by a RANDOM chronic load of the correct shape.

    This is the executable form of the published critique that the ratio is no better than a
    ratio built from a random denominator (JCM 2022 doi:10.3390/jcm11195945).
    """
    loads = loads_from_params(rp)
    acute = window_means(loads, rp.acwr_acute)
    chron = window_means(loads, rp.acwr_chronic)
    n = len(chron)
    out: List[Optional[float]] = []
    for i, x in enumerate(acute):
        c = chron[n - 1 - i] if n else None      # SAME pool, SAME window length, pairing destroyed
        if x is None or c is None or c == 0.0:
            out.append(None)
        else:
            out.append(x / c)
    return out


def ratio_metric_correlations(rp: Optional["MedParams"] = None) -> Dict[str, float]:
    """corr(acute, ratio) for the real variant, the ewma variant and the random-denominator
    variant -- plus corr(acute, chronic_uncoupled) as the "does the denominator carry signal"
    reference (fact M8)."""
    rp = rp or MedParams()
    loads = loads_from_params(rp)
    acute = window_means(loads, rp.acwr_acute)
    variants = {
        "coupled": acwr(loads, rp.acwr_acute, rp.acwr_chronic, "coupled"),
        "uncoupled": acwr(loads, rp.acwr_acute, rp.acwr_chronic, "uncoupled"),
        "ewma": acwr(loads, rp.acwr_acute, rp.acwr_chronic, "ewma"),
    }
    real = variants[rp.acwr_variant]
    rnd = acwr_random_denominator(rp)
    chron_u = chronic_uncoupled(loads, rp.acwr_acute, rp.acwr_chronic)
    return {
        "corr_acute_real": corr(acute, real),
        "corr_acute_random": corr(acute, rnd),
        "corr_acute_ewma": corr(acute, variants["ewma"]),
        "corr_acute_chronic_uncoupled": corr(acute, chron_u),
        "abs_diff_real_random": abs(corr(acute, real) - corr(acute, rnd)),
        "corr_real_random": corr(real, rnd),
        "variant_used": rp.acwr_variant,
    }


# ======================================================================
# 4. TIME-TO-EVENT: A3 damage -> first crossing -> incidence density
# ======================================================================
def damage_series_len(rp: "MedParams") -> List[float]:
    """A3's cumulative damage `D_t` for this load series (read-only reuse)."""
    loads = loads_from_params(rp)
    st = M.damage_series(loads, k=rp.base.dmg_k, cap=rp.base.dmg_capacity,
                         p=rp.base.dmg_exponent, recovery=rp.base.dmg_recovery)
    return [s.damage for s in st]


def first_crossing(series: Sequence[float], threshold: float) -> Optional[int]:
    """T = index of the FIRST element >= threshold, or None if never (right-censored)."""
    for i, v in enumerate(series):
        if v >= threshold:
            return i
    return None


def incidence_density(rp: "MedParams") -> Dict[str, float]:
    """Injury incidence per 1000 h of exposure, computed from first-crossing times.

    exposure_h uses the MANDATED exposure definition (`session_h_per_day` x training days),
    so the number is only interpretable together with that definition.
    """
    loads = loads_from_params(rp)
    d = damage_series_len(rp)
    n = len(d)
    t_event = first_crossing(d, rp.d_event)
    events = 1 if t_event is not None else 0
    exposure_h = n * rp.session_h_per_day
    rate = (events / exposure_h * 1000.0) if exposure_h > 0 else float("nan")
    max_d = max(d) if d else 0.0
    return {"events": float(events), "n_days": float(n),
            "exposure_h": exposure_h, "rate_per_1000h": rate, "max_damage": max_d,
            "t_event": float(t_event) if t_event is not None else -1.0}


def weibull_hazard(t: float, k: float, eta: float) -> float:
    if t <= 0.0:
        return 0.0
    return (k / eta) * (t / eta) ** (k - 1.0)


def weibull_cumhaz(t: float, k: float, eta: float) -> float:
    if t <= 0.0:
        return 0.0
    return (t / eta) ** k


def weibull_surv(t: float, k: float, eta: float) -> float:
    return math.exp(-weibull_cumhaz(t, k, eta))


def cumhaz_numeric(t: float, k: float, eta: float, n: int = 4000) -> float:
    """Numeric integral of the hazard -- the identity partner of the closed form."""
    if t <= 0.0:
        return 0.0
    h = t / n
    acc = 0.0
    for i in range(n):
        acc += weibull_hazard((i + 0.5) * h, k, eta)
    return acc * h


def hazard_ratio(beta: float, z1: float, z0: float) -> float:
    """HR = exp(beta * (z1 - z0)).  z1 == z0 => exactly 1."""
    return math.exp(beta * (z1 - z0))


def invert_hr_ci(hr: float, lo: float, hi: float) -> Dict[str, float]:
    """Recover (SE of ln HR, z, two-sided p) from a published HR and its 95% CI.

    This is what makes the published effect sizes FALSIFIABLE inside this package: the p value
    is not copied, it is recomputed from the reported CI, so a transcription error in either
    the point estimate or the CI shows up as a p value that no longer rounds to the paper's.
    """
    se_hi = (math.log(hi) - math.log(hr)) / 1.96
    se_lo = (math.log(hr) - math.log(lo)) / 1.96
    se = 0.5 * (se_hi + se_lo)
    z = math.log(hr) / se if se > 0 else float("nan")
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return {"se_lnhr": se, "z": z, "p": p,
            "ci_contains_1": bool(lo < 1.0 < hi),
            "ratio_hi_lo": hi / lo}


def implied_exposed_events(se_lnhr: float, n_events: int) -> Dict[str, float]:
    """From 1/E1 + 1/E0 = SE^2 with E1 + E0 = n_events, recover the exposed event count.

    Used to check that a reported HR/CI pair is even self-consistent with the reported event
    count (fact M9).  Returns -1.0 in the fraction when no real solution exists.
    """
    if se_lnhr <= 0 or n_events <= 0:
        return {"f_exposed": -1.0, "e_exposed": -1.0}
    s = n_events * se_lnhr * se_lnhr          # f(1-f) = 1/s
    disc = 1.0 - 4.0 / s
    if disc < 0.0:
        return {"f_exposed": -1.0, "e_exposed": -1.0}
    f = 0.5 * (1.0 - math.sqrt(disc))
    return {"f_exposed": f, "e_exposed": f * n_events}


def load_bands(upper_edge: float) -> List[Tuple[Optional[float], Optional[float]]]:
    """The three published weekly-progression exposure bands, as (low, high) half-open pairs.

    The lower edge 0.10 is pinned by the literature (Nielsen 2014); the upper edge is a knob so
    the band-degeneracy assertion can be fed a bad input.
    """
    return [(None, 0.10), (0.10, upper_edge), (upper_edge, None)]


def ranking(table: Dict[str, float], descending: bool = True) -> List[str]:
    """Rank sites by a published table; ties broken by name so the order is deterministic."""
    return [k for k, _ in sorted(table.items(),
                                 key=lambda kv: (-kv[1] if descending else kv[1], kv[0]))]


# ======================================================================
# 5. RETURN TO PLAY: the conjunction rule and the delay kernels
# ======================================================================
def rtp_pass(scores: Sequence[float], threshold: float, rule: str = "conjunction") -> bool:
    """Delaware-Oslo (doi:10.1136/bjsports-2016-096031): pass = scores > 90 on ALL tests,
    failure = FAILING ANY.  `rule="mean"` is the degenerate alternative the conjunction fact
    must be able to tell apart."""
    if rule == "conjunction":
        return all(s > threshold for s in scores)
    if rule == "mean":
        return (sum(scores) / len(scores)) > threshold
    raise ValueError(f"rtp rule: unknown {rule!r}")


def rtp_delay_kernel_linear(d: float, plateau: float) -> float:
    """Kernel A: benefit of delaying rises LINEARLY then flattens."""
    if d <= 0.0:
        return 0.0
    if d >= plateau:
        return 1.0
    return d / plateau


def rtp_delay_kernel_exp(d: float, monthly_keep: float, plateau: float) -> float:
    """Kernel B: the benefit is 1 - keep**d (geometric), flat after `plateau` months.

    `monthly_keep = 0.49` encodes the published '51% reduction for each month until 9 months'.
    """
    if d <= 0.0:
        return 0.0
    dd = d if d < plateau else plateau
    return 1.0 - monthly_keep ** dd


def rtp_kernel_divergence(plateau: float, monthly_keep: float,
                          d_max: int = 18) -> Dict[str, float]:
    """Max |A(d) - B(d)| over the integer month grid -- how identifiable the two shapes are."""
    worst = 0.0
    at = 0
    for d in range(0, d_max + 1):
        gap = abs(rtp_delay_kernel_linear(float(d), plateau)
                  - rtp_delay_kernel_exp(float(d), monthly_keep, plateau))
        if gap > worst:
            worst = gap
            at = d
    return {"max_gap": worst, "at_month": float(at)}


# ======================================================================
# 6. REHAB LADDER, ENERGY AVAILABILITY, VITAMIN D, IRON
# ======================================================================
def progressive_load_ladder(start_pct: float, end_pct: float, weeks: int,
                            reassess_every_wk: int) -> List[float]:
    """Weekly %1RM prescription from `start_pct` to `end_pct` over `weeks`, reassessed every
    `reassess_every_wk` weeks (the PLoS One 2026 Achilles protocol shape)."""
    if weeks <= 0:
        return []
    if weeks == 1:
        return [start_pct]
    step = (end_pct - start_pct) / (weeks - 1)
    return [start_pct + step * i for i in range(weeks)]


def ladder_reassessments(weeks: int, every: int) -> int:
    if every <= 0:
        raise ValueError("ladder_reassess_every_wk must be > 0")
    return weeks // every


def ea_effect(ea: float, rp: Optional["MedParams"] = None) -> float:
    """Impairment fraction at a given energy availability.

    The kernel is written in DEFICIT units (dose = 45 - EA) so it stays monotone increasing in
    its own dose: 0 deficit (EA 45, the stated optimum) has no effect; a 15 kcal/kg deficit
    (EA 30, the disruption threshold) saturates it.
    """
    rp = rp or MedParams()
    dr = rp.drs()["ea_perf"]
    return dr.e(45.0 - ea)


def vitd_response(iu: float, rp: Optional["MedParams"] = None) -> float:
    """NON-MONOTONE vitamin D response: rises to a peak at `d_opt` then FALLS.

    A monotone kernel is available for feeding a bad input (`vitd_monotone=True`), which is how
    the non-monotonicity assertion is proven to be able to fail.
    """
    rp = rp or MedParams()
    d_opt = rp.vitd_d_opt_iu
    d_tox = rp.vitd_d_tox_iu
    if rp.vitd_monotone:
        return min(1.0, iu / d_opt) if d_opt > 0 else 0.0
    if iu <= 0.0:
        return 0.0
    if iu <= d_opt:
        return iu / d_opt
    if d_tox <= d_opt:               # degenerate: no falling branch defined => clamp at peak
        return 1.0
    frac = (iu - d_opt) / (d_tox - d_opt)
    return max(0.0, 1.0 - frac)


def iron_absorbed_total(rp: Optional["MedParams"] = None) -> Dict[str, float]:
    """Cumulative absorbed iron over `iron_days` at a FIXED total dose schedule.

    Mechanism: fractional absorption falls with dose, and an oral dose suppresses the NEXT dose
    for ~`hepcidin_tau_h` hours.  Hence a longer dosing interval can win even though it gives
    fewer doses -- which is the control-quantity point (fact M17).
    """
    rp = rp or MedParams()
    f_frac = rp.iron_abs_base * math.exp(-rp.iron_dose_mg / rp.iron_abs_k_mg)
    def run(interval_days: int) -> float:
        total = 0.0
        last = -10 ** 9
        for day in range(rp.iron_days):
            if day - last >= interval_days:
                gap_h = (day - last) * 24.0
                supp = 1.0 if gap_h >= rp.hepcidin_tau_h else 0.35
                total += f_frac * supp
                last = day
        return total
    daily = run(1)
    alt = run(max(1, rp.iron_interval_days))
    return {"frac_per_dose": f_frac, "absorbed_daily": daily, "absorbed_interval": alt,
            "interval_days": float(max(1, rp.iron_interval_days)),
            "advantage": alt - daily}


def tertile_risk_ratio(metric: Sequence[Optional[float]], outcome: Sequence[float],
                       n_groups: int = 3, min_per_group: int = 5) -> Dict[str, float]:
    """High-vs-low tertile risk ratio for a candidate risk metric.

    Returns `valid=False` when the metric carries NO ranking information (constant, or too few
    usable points, or an empty reference/contrast group).  That case matters: a tertile split of
    a constant metric is not a "null result", it is an UNDEFINED question, and conflating the
    two is how a spurious metric gets reported as protective.
    """
    pts = [(float(m), float(o)) for m, o in zip(metric, outcome) if m is not None]
    dead = {"valid": False, "rr": float("nan"), "se_lnrr": float("nan"),
            "lo": float("nan"), "hi": float("nan"), "contains_1": False,
            "n_low": 0, "n_high": 0, "reason": "degenerate metric (no ranking information)"}
    if len(pts) < n_groups * min_per_group:
        dead["reason"] = f"too few usable points ({len(pts)})"
        return dead
    vals = [m for m, _ in pts]
    if max(vals) - min(vals) <= 1e-12:
        return dead
    pts.sort(key=lambda t: t[0])
    k = len(pts) // n_groups
    lo_g, hi_g = pts[:k], pts[-k:]
    r_lo = sum(o for _, o in lo_g) / len(lo_g)
    r_hi = sum(o for _, o in hi_g) / len(hi_g)
    e_lo = sum(o for _, o in lo_g)
    e_hi = sum(o for _, o in hi_g)
    if r_lo <= 0.0 or e_lo <= 0.0 or e_hi <= 0.0:
        dead["reason"] = f"empty reference or contrast group (events lo={e_lo:.0f} hi={e_hi:.0f})"
        return dead
    rr = r_hi / r_lo
    se = math.sqrt(1.0 / e_hi + 1.0 / e_lo)
    lo = math.exp(math.log(rr) - 1.96 * se)
    hi = math.exp(math.log(rr) + 1.96 * se)
    return {"valid": True, "rr": rr, "se_lnrr": se, "lo": lo, "hi": hi,
            "contains_1": bool(lo < 1.0 < hi), "n_low": k, "n_high": k, "reason": ""}


def spurious_risk_demo(rp: Optional["MedParams"] = None,
                       seeds: Sequence[int] = (5, 7)) -> List[Dict[str, float]]:
    """Ask the candidate metric to predict an outcome that is generated ONLY by the acute load.

    The truth is therefore "the acute load causes the injury".  If the RATIO (acute / chronic)
    scores as well as, or better than, the acute load itself, the ratio has not added
    information -- it has merely re-expressed its own numerator.  The random-denominator arm
    is the published negative control (JCM 2022).
    """
    rp = rp or MedParams()
    loads = loads_from_params(rp)
    acute = window_means(loads, rp.acwr_acute)
    ratio_real = acwr(loads, rp.acwr_acute, rp.acwr_chronic, "coupled")
    ratio_rand = acwr_random_denominator(rp)
    base = [a for a in acute if a is not None]
    mu = sum(base) / len(base) if base else 0.0
    out: List[Dict[str, float]] = []
    for sd in seeds:
        rng = random.Random(sd)
        outcome = []
        for a in acute:
            p = 1.0 / (1.0 + math.exp(-0.05 * ((a if a is not None else mu) - mu)))
            outcome.append(1.0 if rng.random() < p else 0.0)
        t_acute = tertile_risk_ratio(acute, outcome)
        t_real = tertile_risk_ratio(ratio_real, outcome)
        t_rand = tertile_risk_ratio(ratio_rand, outcome)
        out.append({
            "seed": float(sd),
            "rr_acute": t_acute["rr"], "rr_real": t_real["rr"], "rr_random": t_rand["rr"],
            "valid": bool(t_acute["valid"] and t_real["valid"] and t_rand["valid"]),
        })
    return out


def pooled_log_hr(rr_a: float, rr_b: float) -> Dict[str, float]:
    """Equal-weight pooling of two stratum log risk ratios (fact M18).

    The point: two individually significant, OPPOSITE-SIGN stratum effects pool to ~null, which
    is exactly how a pooled 'no sex difference' can coexist with real sex-specific effects.
    """
    la, lb = math.log(rr_a), math.log(rr_b)
    mean = 0.5 * (la + lb)
    return {"ln_rr_a": la, "ln_rr_b": lb, "mean_ln": mean, "pooled_hr": math.exp(mean),
            "opposite_sign": bool(la * lb < 0.0)}


def nns_from_incidence(inc_per_100k: float) -> float:
    """Number needed to encounter one event, from a per-100000 incidence."""
    if inc_per_100k <= 0.0:
        return float("inf")
    return 1.0 / (inc_per_100k / 100000.0)


def wada_joint_ceiling(rp: Optional["MedParams"] = None) -> Dict[str, float]:
    """Do the 8 h/12 h ceilings and the 24 h ceiling bind JOINTLY?

    Salbutamol: 600 ug per 8 h x 3 doses in 24 h = 1800 > 1600 => the 24 h cap is unreachable
    from 3 maximal 8-hourly doses => BOTH caps constrain the prescription.
    Formoterol: 36 ug per 12 h x 2 = 72 > 54 => likewise.
    """
    rp = rp or MedParams()
    sal_3x8h = rp.wada_24h_doses * rp.wada_8h_cap_ug
    form_2x12h = 2.0 * rp.wada_12h_cap_form_ug
    return {"salbutamol_3x8h_ug": sal_3x8h, "salbutamol_24h_cap_ug": rp.wada_24h_cap_ug,
            "salbutamol_jointly_binds": bool(sal_3x8h > rp.wada_24h_cap_ug),
            "formoterol_2x12h_ug": form_2x12h, "formoterol_24h_cap_ug": rp.wada_24h_cap_form_ug,
            "formoterol_jointly_binds": bool(form_2x12h > rp.wada_24h_cap_form_ug)}


def wada_in_competition(comp_start_minute: int, dose_minute: int, dose_day_offset: int,
                        absolute_day_rule: bool = False,
                        window_start_minute: int = 1439) -> bool:
    """Is a dose inside the In-Competition window?

    WADA 2026 (verbatim): the In-Competition period commences "just before midnight (at 11:59
    p.m.) on the day before a Competition".  So the window is anchored to the COMPETITION, not
    to the clock day: a dose 12 h before an 09:00 start (21:00 the previous day) is BEFORE the
    window, while a dose 12 h before a 15:00 start (03:00 race day) is INSIDE it.
    """
    if absolute_day_rule:
        return dose_day_offset >= 0
    # Minute axes are anchored at 00:00 on race day (day 0).  The In-Competition period
    # commences at 23:59 on the day BEFORE the competition => absolute minute -1.
    window_start_abs = -1440 + window_start_minute
    dose_abs = dose_day_offset * 1440 + dose_minute
    return dose_abs >= window_start_abs


def wada_dose_relative_verdicts(absolute_day_rule: bool = False,
                                window_start_minute: int = 1439) -> Dict[str, bool]:
    """Four dose/competition alignments that pin down WHERE the In-Competition window starts.

    A and B have the SAME 12 h gap from dose to start but land on opposite sides of the window,
    because the window is anchored to 23:59 the day before the COMPETITION, not to a clock day.
    C and D sit one minute apart around that anchor and must therefore disagree.
    """
    kw = {"absolute_day_rule": absolute_day_rule, "window_start_minute": window_start_minute}
    # A: race 09:00 (540); dose 21:00 the previous day (day -1, minute 1260) -> 12 h before
    a = wada_in_competition(540, 1260, -1, **kw)
    # B: race 20:00 (1200); dose 08:00 on race day (day 0, minute 480) -> also 12 h before
    b = wada_in_competition(1200, 480, 0, **kw)
    # C: dose 23:59 the previous day (day -1, minute 1439) -> exactly at the window start
    c = wada_in_competition(540, 1439, -1, **kw)
    # D: dose 23:58 the previous day (day -1, minute 1438) -> one minute before it
    d = wada_in_competition(540, 1438, -1, **kw)
    return {"A_same_gap_out": a, "B_same_gap_in": b, "C_edge_in": c, "D_edge_out": d,
            "same_gap_verdicts_differ": (a != b), "edge_verdicts_differ": (c != d)}


# ======================================================================
# 7. OPERATOR FAMILIES  Omega_E / Omega_S / Omega_C / Omega_I
# ======================================================================
@dataclass
class OpTrace:
    label: str
    dose: float
    values: List[float]


def op_gain_perf(x: float, dose: float, dr: DoseResponse) -> float:
    """Omega_E (gain): scale the signal by (1 + e(dose)) -- changes MAGNITUDE only."""
    return x * (1.0 + dr.e(dose))


def op_shift_threshold(x: float, dose: float, dr: DoseResponse, delta: float = 5.0) -> float:
    """Omega_S (threshold shift): move the kernel's d_min by `delta`, then apply Omega_E.

    With the default `delta > 0` this is a DIFFERENT family from Omega_E; the two agree exactly
    when the shift lands entirely below the dose.
    """
    shifted = dataclasses.replace(dr, d_min=dr.d_min + delta, d_sat=dr.d_sat + delta)
    return x * (1.0 + shifted.e(dose))


def op_ceiling_damage(loads: Sequence[float], dose: float, dr: DoseResponse,
                      rp: Optional["MedParams"] = None, kind: str = "tolerance") -> List[float]:
    """Omega_C (ceiling): change the damage capacity (tolerance) or the repair rate."""
    rp = rp or MedParams()
    e = dr.e(dose)
    if kind == "tolerance":
        cap = rp.base.dmg_capacity * (1.0 + e)
        rec = rp.base.dmg_recovery
    elif kind == "repair":
        cap = rp.base.dmg_capacity
        rec = rp.base.dmg_recovery * (1.0 + e)
    else:
        raise ValueError(f"op_ceiling_damage kind: unknown {kind!r}")
    st = M.damage_series(loads, k=rp.base.dmg_k, cap=cap, p=rp.base.dmg_exponent, recovery=rec)
    return [s.damage for s in st]


def op_incidence_density(times: Sequence[Optional[float]], exposure_h: float, dose: float,
                         dr: DoseResponse) -> float:
    """Omega_I (incidence density): the dose acts ONLY on the exposure denominator.

    This is the family that changes a RATE without changing any count -- the one people forget,
    and the reason a control quantity (the exposure definition) can move an incidence.
    """
    n_events = sum(1 for t in times if t is not None)
    denom = exposure_h * (1.0 + dr.e(dose))
    if denom <= 0.0:
        return float("nan")
    return n_events / denom * 1000.0


# ======================================================================
# 8. OPERATOR LAWS -- every one of these can go red
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


def _allclose(a: Sequence[float], b: Sequence[float], tol: float = 1e-12) -> bool:
    if len(a) != len(b):
        return False
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def check_operator_laws(loads: Optional[Sequence[float]] = None,
                        params: Optional[M.Params] = None) -> List[LawResult]:
    out: List[LawResult] = []
    loads = list(loads) if loads is not None else list(M.synthetic_history(seed=7, base=60.0))
    rp = MedParams(base=params) if params is not None else MedParams()
    drs = rp.drs()

    # ---- L1: dose-response monotone / bounded / exact endpoints ----
    bad1: List[str] = []
    for key, dr in drs.items():
        probe = sorted([dr.d_min - 1.0, dr.d_min, 0.0, dr.d_min + 1e-9,
                        (dr.d_min + dr.d_sat) / 2.0, dr.d_sat, dr.d_sat + 1e9])
        es = [dr.e(d) for d in probe]
        if any(es[i] > es[i + 1] + 1e-15 for i in range(len(es) - 1)):
            bad1.append(f"{key}: not monotone")
        if any(e < -1e-15 or e > dr.e_max + 1e-15 for e in es):
            bad1.append(f"{key}: out of [0, e_max]")
        if dr.e(dr.d_min) != 0.0:
            bad1.append(f"{key}: e(d_min) != 0")
        if dr.e(dr.d_sat) != dr.e_max:
            bad1.append(f"{key}: e(d_sat) != e_max")
    out.append(LawResult("L1 dose-response monotone + exact endpoints",
                         not bad1, "; ".join(bad1) if bad1 else
                         f"{len(drs)} kernels: monotone, bounded, e(d_min)==0, e(d_sat)==e_max"))

    # ---- L2: Omega_S THRESHOLD identity (element-wise, not approximate) ----
    dr = drs["load_weekly_growth"]
    x0, dose_lo = 100.0, dr.d_min - 0.5
    a = [op_shift_threshold(x0, dose_lo, dr, delta=0.0)]
    b = [x0]
    out.append(LawResult("L2 Omega_S threshold identity (d<=d_min => baseline)",
                         _allclose(a, b),
                         f"dose {dose_lo} <= d_min {dr.d_min}: output {a[0]} vs baseline {b[0]}"))

    # ---- L3: Omega_S SATURATION identity (against the SHIFTED saturation point) ----
    delta_s = 2.0
    sat_shift = dr.d_sat + delta_s
    a = [op_shift_threshold(x0, sat_shift + 5.0, dr, delta=delta_s)]
    b = [op_shift_threshold(x0, sat_shift, dr, delta=delta_s)]
    out.append(LawResult("L3 Omega_S saturation identity (d>=d_sat => d==d_sat)",
                         _allclose(a, b),
                         f"dose {sat_shift + 5.0} vs shifted d_sat {sat_shift}: {a[0]} vs {b[0]}"))

    # ---- L4a: Omega_I at dose 0 is the identity ----
    times = [0.0 for _ in range(4)] + [None] * 6
    r0 = op_incidence_density(times, 100.0, 0.0, dr)
    r_base = 4 / 100.0 * 1000.0
    out.append(LawResult("L4a Omega_I dose=0 is the identity",
                         abs(r0 - r_base) <= 1e-12,
                         f"rate {r0} vs baseline {r_base}"))

    # ---- L4b: Omega_I monotone (rate falls as the denominator grows) ----
    seq = [op_incidence_density(times, 100.0, d, dr) for d in (0.0, 20.0, 25.0, 30.0, 45.0)]
    ok = all(seq[i] >= seq[i + 1] - 1e-15 for i in range(len(seq) - 1))
    out.append(LawResult("L4b Omega_I monotone (non-increasing rate in dose)", ok,
                         f"rates {['%.3f' % v for v in seq]}"))

    # ---- L5: Omega_E monotone in dose ----
    seq = [op_gain_perf(1.0, d, dr) for d in (0.0, 15.0, 22.5, 30.0, 45.0)]
    ok = all(seq[i] <= seq[i + 1] + 1e-15 for i in range(len(seq) - 1))
    out.append(LawResult("L5 Omega_E monotone in dose", ok, f"values {['%.4f' % v for v in seq]}"))

    # ---- L6: Omega_C monotone in dose ----
    seq = [max(op_ceiling_damage(loads, d, dr, rp, "tolerance")) for d in (0.0, 30.0, 45.0)]
    ok = all(seq[i] >= seq[i + 1] - 1e-9 for i in range(len(seq) - 1))
    out.append(LawResult("L6 Omega_C monotone (higher tolerance => lower peak damage)", ok,
                         f"peak damage {['%.4f' % v for v in seq]}"))

    # ---- L7: Omega_S is NOT Omega_E at the same dose ----
    d_star = 0.25
    se = op_shift_threshold(x0, d_star, dr, delta=0.05)
    ee = op_gain_perf(x0, d_star, dr)
    out.append(LawResult("L7 Omega_S != Omega_E at the same dose", abs(se - ee) > 1e-12,
                         f"shift {se} vs gain {ee} at dose {d_star}"))

    # ---- L8a: Weibull closed form == numeric integral ----
    k, eta = WEIBULL_K, WEIBULL_ETA_D
    t = 80.0
    closed = weibull_cumhaz(t, k, eta)
    num = cumhaz_numeric(t, k, eta)
    out.append(LawResult("L8a Weibull H0(t) closed form == numeric integral",
                         abs(closed - num) <= 1e-6 * max(1.0, closed),
                         f"H0({t}) closed {closed:.10f} vs numeric {num:.10f}"))

    # ---- L8b: Cox HR identity ----
    ok = (abs(hazard_ratio(0.0, 2.0, 1.0) - 1.0) <= 1e-15
          and abs(hazard_ratio(0.7, 2.0, 2.0) - 1.0) <= 1e-15)
    out.append(LawResult("L8b Cox HR identity (z1==z0 => 1; beta==0 => 1)", ok,
                         f"HR(beta=0)={hazard_ratio(0.0,2.0,1.0)} "
                         f"HR(z1==z0)={hazard_ratio(0.7,2.0,2.0)}"))

    # ---- L8c: S(t)=exp(-H), decreasing, S(0)=1 ----
    ss = [weibull_surv(float(i), k, eta) for i in range(0, 200, 10)]
    ok = (abs(ss[0] - 1.0) <= 1e-15
          and all(ss[i] >= ss[i + 1] - 1e-15 for i in range(len(ss) - 1)))
    out.append(LawResult("L8c S(t)=exp(-H(t)), S(0)=1, non-increasing", ok,
                         f"S(0)={ss[0]} S(190)={ss[-1]:.6f}"))

    # ---- L9: RTP kernels distinguishable ----
    div = rtp_kernel_divergence(rp.rtp_plateau_months, rp.rtp_monthly_reduction)
    monoB = all(rtp_delay_kernel_exp(float(d), rp.rtp_monthly_reduction, rp.rtp_plateau_months)
                <= rtp_delay_kernel_exp(float(d + 1), rp.rtp_monthly_reduction,
                                        rp.rtp_plateau_months) + 1e-15 for d in range(0, 18))
    flatB = (rtp_delay_kernel_exp(10.0, rp.rtp_monthly_reduction, rp.rtp_plateau_months)
             == rtp_delay_kernel_exp(float(rp.rtp_plateau_months), rp.rtp_monthly_reduction,
                                     rp.rtp_plateau_months))
    out.append(LawResult("L9 RTP kernels: exp monotone + flat after plateau + distinguishable",
                         monoB and flatB and div["max_gap"] >= 0.10,
                         f"max|A-B|={div['max_gap']:.4f} at month {div['at_month']:.0f}; "
                         f"monotone={monoB} flat_after_plateau={flatB}"))

    # ---- L10: mathematical coupling is a property of the DEFINITION ----
    chronic = rp.acwr_chronic
    acute = rp.acwr_acute
    coupled_idx = set(range(chronic))
    acute_idx_rel = set(range(acute))            # the acute window is the LAST `acute` days
    contains = acute_idx_rel.issubset(coupled_idx)
    uncoupled_span = set(range(acute, chronic))
    disjoint = uncoupled_span.isdisjoint(acute_idx_rel)
    out.append(LawResult("L10 coupling: coupled chronic CONTAINS the acute window; "
                         "uncoupled is disjoint",
                         contains and disjoint,
                         f"acute window inside coupled: {contains}; "
                         f"disjoint from uncoupled span: {disjoint}"))
    return out
