"""
facts_medicine.py -- falsifiable assertions for the medicine / injury / rehab domain (D8).

Each fact is `check(rp: MedParams) -> FactResult`, shaped as
    assert_fact(name, source, simulated, published, tolerance)

Status semantics (identical to A3 `sim/facts.py`)
    PASS  : |sim - published| inside tolerance (every numeric comparison is TWO-SIDED)
    FAIL  : outside tolerance
    SKIP  : a known precondition is not met (NEVER silently becomes PASS)
    ERROR : a dependency is unavailable / raised (NEVER silently becomes PASS)
Both SKIP and ERROR make the whole run non-green.  See run_medicine.py.

Provenance tiers (one more than A3: LIMIT)
    REPRO  : the model output agrees with an INDEPENDENTLY published quantitative relation
             (no fitted parameter)
    CONFORM: the model obeys a published parameter / threshold (NOT the same as reproducing it)
    CALIB  : the published value is only a CALIBRATION anchor (disclosed => the fact carries
             no weight)
    PRED   : a testable prediction made by THIS model (no literature value, and never dressed
             up as one)
    LIMIT  : a QUANTIFIED LIMITATION of this model -- the fact asserts "the limitation exists
             and is this big".  LIMIT facts are SELF-RETIRING: filling the gap turns them red,
             and their detail says verbatim to rewrite them as REPRO.  This is by design, not a
             fault.  (`self_retires_when` records the condition.)

SOURCES: every `PUB_*` constant below carries the abstract sentence VERBATIM.  Anything that
could not be read first-hand is labelled UNVERIFIED and never used as a numeric anchor.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional

import model_medicine as R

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
    # ---- (3) every fact must clear a TWO-SIDED negative control (going red is not enough:
    #          a permanently-red fact has no discriminating power either) ----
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


def _ok(sid, name, source, tier, sim, pub, tol, detail, retires="") -> FactResult:
    return FactResult(sid, name, source, tier, "PASS", sim, pub, tol, detail, retires)


def _bad(sid, name, source, tier, sim, pub, tol, detail, retires="") -> FactResult:
    return FactResult(sid, name, source, tier, "FAIL", sim, pub, tol, detail, retires)


def _err(sid, name, source, tier, detail) -> FactResult:
    return FactResult(sid, name, source, tier, "ERROR", "-", "-", "-", detail)


def _skip(sid, name, source, tier, detail) -> FactResult:
    return FactResult(sid, name, source, tier, "SKIP", "-", "-", "-", detail)


# ======================================================================
# PUBLISHED CONSTANTS -- these are NOT model inputs; they are EXPECTATIONS, so they must never
# appear in MedParams.  Otherwise "feeding a bad input" would perturb the expectation and turn
# a green result into a fake red.  Bad inputs may only perturb MODEL INPUTS (see apply_override).
# ======================================================================
PUB_WADA = "WADA 2026 Prohibited List (official PDF, fetched this round)"
PUB_WADA_SRC = (PUB_WADA + " (S3 verbatim: 'The presence in urine of salbutamol in excess of "
                "1000 ng/mL or formoterol in excess of 40 ng/mL is not consistent with "
                "therapeutic use' ; 'Inhaled salbutamol: maximum 1600 micrograms over 24 hours "
                "in divided doses not to exceed 600 micrograms over 8 hours' ; 'Inhaled "
                "formoterol: maximum delivered dose of 54 micrograms over 24 hours ... not to "
                "exceed 36 micrograms over 12 hours' ; In-Competition period: 'commencing just "
                "before midnight (at 11:59 p.m.) on the day before a Competition ... until the "
                "end of the Competition' ; 'The List is updated annually ... The effective date "
                "of the List is 01 January 2026.')")
PUB_KIM = "Kim 2012 NEJM doi:10.1056/NEJMoa1106468"
PUB_KIM_SRC = (PUB_KIM + " (verbatim: 'Of 10.9 million runners, 59 ... had cardiac arrest "
               "(incidence rate, 0.54 per 100,000 participants; 95% CI, 0.41 to 0.70)' ; "
               "marathons '1.01' vs half-marathons '0.27' ; 'Of the 59 cases of cardiac arrest, "
               "42 (71%) were fatal (incidence, 0.39 per 100,000; 95% CI, 0.28 to 0.52)')")
PUB_VIDEBAEK = "Videbaek 2015 Sports Med doi:10.1007/s40279-015-0333-8"
PUB_VIDEBAEK_SRC = (PUB_VIDEBAEK + " (verbatim: 'Running-related injuries per 1000 h of running "
                    "ranged from a minimum of 2.5 ... to a maximum of 33.0 in a study of novice "
                    "runners. The meta-analyses revealed a weighted injury incidence of 17.8 "
                    "(95% CI 16.7-19.1) in novice runners and 7.7 (95% CI 6.9-8.7) in "
                    "recreational runners.')")
PUB_JSH = "JSH 2021 doi:10.1016/j.jshs.2021.04.001"
PUB_JSH_SRC = (PUB_JSH + " (verbatim: 'overall injury incidence and prevalence were 40.2% +- "
               "18.8% and 44.6% +- 18.4%' ; incidence 'Achilles tendinopathy (10.3%), medial "
               "tibial stress syndrome (9.4%), patellofemoral pain syndrome (6.3%), plantar "
               "fasciitis (6.1%), ankle sprains (5.8%)' ; prevalence 'PFPS (16.7%), MTSS "
               "(9.1%), plantar fasciitis (7.9%), ITBS (7.9%), Achilles (6.6%)')")
PUB_NIELSEN = "Nielsen 2014 JOSPT doi:10.2519/jospt.2014.5164"
PUB_NIELSEN_SRC = (PUB_NIELSEN + " (verbatim: exposure bands '<10% or regression, 10% to 30%, "
                   "or more than 30%' ; 874 novice runners, 202 injuries ; 'no statistically "
                   "significant differences in injury rates were found across the 3 exposure "
                   "groups' ; distance-related injuries 'hazard ratio = 1.59; 95% confidence "
                   "interval: 0.96, 2.66; P = .07')")
PUB_IMPELLIZZERI = "Impellizzeri 2020 IJSPP doi:10.1123/ijspp.2019-0864"
PUB_IMPELLIZZERI_SRC = (PUB_IMPELLIZZERI + " (verbatim: 'it is an inaccurate metric (failing to "
                        "normalize the numerator by the denominator even when uncoupled), it is "
                        "an ambiguous metric, and it is not consistently and unidirectionally "
                        "related to injury risk. Conclusion: There is no evidence supporting "
                        "the use of ACWR')")
PUB_MATHCOUPLE = "BJSM 2019 doi:10.1136/bjsports-2017-098110"
PUB_MATHCOUPLE_SRC = (PUB_MATHCOUPLE + " (title verbatim: 'Mathematical coupling causes "
                      "spurious correlation within the conventional acute-to-chronic workload "
                      "ratio calculations')")
PUB_JCM2022 = "JCM 2022 doi:10.3390/jcm11195945"
PUB_JCM2022_SRC = (PUB_JCM2022 + " (verbatim: 'The ACWR ratio ... is no better than a synthetic "
                   "ACWR created from a random denominator to predict the probability of "
                   "injury')")
PUB_DELOSLO = "Delaware-Oslo doi:10.1136/bjsports-2016-096031"
PUB_DELOSLO_SRC = (PUB_DELOSLO + " (verbatim: 'Pass RTS criteria were defined as scores >90 on "
                   "all tests, failure as failing any.' ; '38.2% of those who failed RTS criteria "
                   "suffered reinjuries versus 5.6% of those who passed' ; 'The reinjury rate was "
                   "significantly reduced by 51% for each month RTS was delayed until 9 months "
                   "after surgery, after which no further risk reduction was observed.')")
PUB_PLOS = "PLoS One 2026 doi:10.1371/journal.pone.0342934 (protocol)"
PUB_PLOS_SRC = (PUB_PLOS + " (verbatim: high-load group 'start the treatment with calf exercises "
               "with 55% of 1 repetition maximum (1RM) and progressively increase the exercise "
               "load in 12 weeks to 90% 1RM' ; 'The RM load will be reassessed every 2 weeks')")
PUB_LOUCKS = "Loucks 2006 JCEM doi:10.1210/jc.2006-0570"
PUB_LOUCKS_SRC = (PUB_LOUCKS + " (verbatim: 'energy availabilities of 45 and 10 kcal/kg of "
                  "fat-free mass per day for 5 d')")
PUB_FASEB = "FASEB J 2024 doi:10.1096/fj.202401780r"
PUB_FASEB_SRC = (PUB_FASEB + " (verbatim: OEA '51.9 +- 2.0' vs LEA '22.3 +- 1.5' kcal/kg FFM/d "
                "for 14 days ; '20-min time trial endurance performance was impaired by 7.8% "
                "(delta -16.8 W, 95% CI: -23.3 to -10.4, p < .001) which persisted following 3 "
                "days refueling')")
PUB_CDN2025 = "Curr Dev Nutr 2025 doi:10.1016/j.cdnut.2025.106007"
PUB_CDN2025_SRC = (PUB_CDN2025 + " (verbatim: '63% of participants met criteria for low EA "
                   "(<30 kcal/kg FFM/d)')")
PUB_FN2026 = "Front Nutr 2026 doi:10.3389/fnut.2026.1858754"
PUB_FN2026_SRC = (PUB_FN2026 + " (verbatim: mean EA 33.3 +- 7.0 kcal/kg FFM, 'above the "
                  "threshold for physiological disruption, remains below the optimal level of "
                  "45 kcal/kg FFM')")
PUB_OWENS2018 = "Owens 2018 Sports Med doi:10.1007/s40279-017-0841-9"
PUB_OWENS2018_SRC = (PUB_OWENS2018 + " (verbatim: 'data have consistently failed to demonstrate "
                     "any relationship between serum 25[OH]D and bone health' ; 'toxic effects "
                     "only occur when serum 25[OH]D concentrations are greater than 180 nmol/l' ; "
                     "'In the absence of any pathology, screening may be unnecessary')")
PUB_OWENS2017 = "Owens 2017 MSSE doi:10.1249/mss.0000000000001105"
PUB_OWENS2017_SRC = (PUB_OWENS2017 + " (verbatim: '46 elite professional European athletes ... "
                     "received either 35,000 or 70,000 IU/wk vitamin D3 for 12 wk' ; 'High-dose "
                     "vitamin D3 supplementation (70,000 IU/wk) may be detrimental for its "
                     "intended purposes because of increased 24,25[OH]2D production.')")
PUB_FENDO2026 = "Front Endocrinol 2026 doi:10.3389/fendo.2026.1870408"
PUB_FENDO2026_SRC = (PUB_FENDO2026 + " (verbatim: SACN 2016 defines deficiency as <25 nmol/L; "
                     "the position statement argues to raise the threshold to <50 nmol/L) "
                     "-- the deficiency cut-off is CONTESTED between authorities")
PUB_BLOODADV = "Blood Advances 2026 doi:10.1182/bloodadvances.2026020870"
# RESOLVED (WebSearch 2026-10-16): the DOI resolves to Blood Advances 2026;10(17):5914-5915,
# an EDITORIAL by Njoku F and Gordeuk VR.  An editorial is a COMMENTARY, not a data source:
# it stays out of every numeric anchor, exactly as the TITLE-ONLY marking required.
PUB_BLOODADV_SRC = (PUB_BLOODADV + " (editorial, Njoku F & Gordeuk VR, Blood Advances "
                    "2026;10(17):5914-5915; commentary, NOT a data source)")
PUB_EJAP2022 = ("Eur J Appl Physiol 2022 doi:10.1007/s00421-022-05048-5 "
                 "(Alfaro-Magallanes VM et al., IronFEMME Study Group)")
PUB_EJAP2022_SRC = (PUB_EJAP2022 + " (title verbatim: 'Menstrual cycle affects iron "
                    "homeostasis and hepcidin following interval running exercise in "
                    "endurance-trained women', Eur J Appl Physiol 2022;122(12):2683-2694. "
                    "CAVEAT: a Correction was issued for this paper "
                    "(doi:10.1007/s00421-022-05064-5) because the wrong figures appeared as "
                    "Figs 1 and 2 -- so no number is taken from its figures)")
PUB_IJH2025 = ("Int J Hematol 2025 doi:10.1007/s12185-025-04048-3 "
                "(Grover P, Sampagar A)")
PUB_IJH2025_SRC = (PUB_IJH2025 + " (title verbatim: 'Efficacy of alternate day versus daily "
                  "oral iron therapy in children with iron deficiency anemia: a randomized "
                  "controlled trial', Int J Hematol 2025;122(6):893-900. TWO SCOPE CAVEATS: "
                  "the population is CHILDREN (6 months - 10 years, n=40) and the comparator "
                  "arm is TWICE-DAILY, not once-daily (the title says 'daily') => it supports "
                  "the DIRECTION, it does not supply an adult-athlete effect size)")
PUB_STOFFEL = ("Stoffel NU et al., Lancet Haematol 2017 doi:10.1016/S2352-3026(17)30182-5 "
                "(two open-label RCTs, iron-depleted women)")
PUB_STOFFEL_SRC = (PUB_STOFFEL + " (verbatim: cumulative fractional iron absorption "
                   "'16.3% on consecutive days vs 21.8% on alternate days' (p=0.0013); "
                   "cumulative total 131.0 mg vs 175.3 mg (p=0.0010); serum hepcidin higher on "
                   "consecutive days (p=0.0031))")
PUB_MCCORMICK = ("McCormick R et al., Int J Sport Nutr Exerc Metab 2020 "
                 "doi:10.1123/ijsnem.2019-0303 (athletes, Part 2)")
PUB_MCCORMICK_SRC = (PUB_MCCORMICK + " (athlete arm of the dosing-interval question: "
                     "alternate-day oral iron produced comparable ferritin gains with half the "
                     "total iron and less GI distress)")
PUB_SEXDIFF = "Sports Med 2020 doi:10.1007/s40279-020-01412-7"
PUB_SEXDIFF_SRC = (PUB_SEXDIFF + " (verbatim: overall '20.8 per 100 female' vs '20.4 per 100 "
                   "male' ; 'no differences between sexes for overall injuries ... (RR 0.99, 95% "
                   "CI 0.90-1.10, n = 24)' ; 'Female sex was associated with a more frequent "
                   "occurrence of bone stress injury (RR (for males) 0.52, 95% CI 0.36-0.76, "
                   "n = 5) while male runners had higher risk for Achilles tendinopathies (RR "
                   "1.86, 95% CI 1.25-2.79, n = 2)')")
PUB_SILBERNAGEL = "Silbernagel 2007 AJSM doi:10.1177/0363546506298279"
PUB_SILBERNAGEL_SRC = (PUB_SILBERNAGEL + " (verbatim: 'No negative effects could be "
                       "demonstrated from continuing Achilles tendon-loading activity, such as "
                       "running and jumping, with the use of a pain-monitoring model' ; VISA-A-S "
                       "57->85 exercise vs 57->91 active-rest at 12 mo) -- the PAPER and the "
                       "MODEL NAME are confirmed (Silbernagel KG, Thomee R, Eriksson BI, "
                       "Karlsson J, AJSM 2007;35(6):897-906, WebSearch 2026-10-16), but its "
                       "NUMERIC criterion is still UNVERIFIED: 'pain <=5/10, must subside by "
                       "the next morning' appears only in SECONDARY summaries (patient-education "
                       "pages), never in the abstract or in the indexed text of the 2007 paper "
                       "=> no number of this fact is taken from it")
PUB_A2 = "docs/marathon/A2-DOMAINS-AUDIT-20261016.md (D8 row: A2 carries only the state DAM_*)"

# literature anchors as numbers
PUB_INC_MIN_H, PUB_INC_MAX_H = 2.5, 33.0        # per 1000 h (Videbaek)
PUB_NOVICE_INC, PUB_NOVICE_LO, PUB_NOVICE_HI = 17.8, 16.7, 19.1
PUB_REC_INC, PUB_REC_LO, PUB_REC_HI = 7.7, 6.9, 8.7
PUB_CA_INC = 0.54                                # per 100000 participants
PUB_CA_FATAL_INC = 0.39
PUB_CA_CASES, PUB_CA_FATAL = 59, 42
PUB_NIELSEN_HR, PUB_NIELSEN_LO, PUB_NIELSEN_HI, PUB_NIELSEN_P = 1.59, 0.96, 2.66, 0.07
PUB_DELOSLO_FAIL_FRAC, PUB_DELOSLO_PASS_FRAC = 0.382, 0.056
PUB_DELOSLO_HR = 0.16
PUB_VITD_TOX_NMOL = 180.0
PUB_VITD_OPT_IU, PUB_VITD_HIGH_IU = 35000.0, 70000.0
PUB_EA_LEA, PUB_EA_OEA = 22.3, 51.9
PUB_EA_TOL = 1.5


# ======================================================================
# M1 -- WADA dose ceilings bind JOINTLY                          REPRO
# ======================================================================
def m1_wada_dose_ceiling_joint(rp: R.MedParams) -> FactResult:
    sid, name = "M1", "WADA inhaled-beta2 ceilings bind jointly (24h AND 8h)"
    j = R.wada_joint_ceiling(rp)
    sim = (f"salbutamol 3x8h={j['salbutamol_3x8h_ug']:.0f} vs 24h cap "
           f"{j['salbutamol_24h_cap_ug']:.0f} (binds={j['salbutamol_jointly_binds']}); "
           f"formoterol 2x12h={j['formoterol_2x12h_ug']:.0f} vs 24h cap "
           f"{j['formoterol_24h_cap_ug']:.0f} (binds={j['formoterol_jointly_binds']}); "
           f"list_year={rp.wada_list_year}")
    pub = "both ceilings exceeded by the per-window maximum => they bind JOINTLY; list 2026"
    tol = "boolean; list year exact"
    ok = (j["salbutamol_jointly_binds"] and j["formoterol_jointly_binds"]
          and rp.wada_list_year == 2026)
    if not ok:
        return _bad(sid, name, PUB_WADA_SRC, "REPRO", sim, pub, tol,
                    "a maximal per-window dose no longer exceeds the 24 h ceiling, or the "
                    "Prohibited List year is stale => the prescription is NOT bound by both "
                    "rules, or is bound by the wrong year's rules")
    return _ok(sid, name, PUB_WADA_SRC, "REPRO", sim, pub, tol,
               "3 x 600 ug (the 8 h maximum) = 1800 > 1600, and 2 x 36 ug (the 12 h maximum) = "
               "72 > 54: the 24 h ceiling is unreachable from per-window maximal dosing, so a "
               "prescriber must satisfy BOTH inequalities; the List is re-issued annually "
               "(effective 01 Jan 2026), so the ceiling is a date-scoped quantity, not a "
               "constant")


# ======================================================================
# M2 -- the In-Competition window is anchored to 23:59 the day before  REPRO
# ======================================================================
def m2_wada_in_competition_window(rp: R.MedParams) -> FactResult:
    sid, name = "M2", "In-Competition window anchored at 23:59 the day before the race"
    v = R.wada_dose_relative_verdicts(absolute_day_rule=rp.wada_event_window_absolute_day,
                                      window_start_minute=rp.wada_window_start_minute)
    sim = (f"A(same 12h gap, race 09:00)={v['A_same_gap_out']} "
           f"B(same 12h gap, race 20:00)={v['B_same_gap_in']} "
           f"C(23:59 prev day)={v['C_edge_in']} D(23:58 prev day)={v['D_edge_out']} "
           f"start_min={rp.wada_window_start_minute}")
    pub = "A=False, B=True (same gap, opposite verdicts); C=True, D=False (start edge)"
    tol = "boolean quad, exact"
    ok = (v["A_same_gap_out"] is False and v["B_same_gap_in"] is True
          and v["C_edge_in"] is True and v["D_edge_out"] is False)
    if not ok:
        return _bad(sid, name, PUB_WADA_SRC, "REPRO", sim, pub, tol,
                    "the dose-time verdict no longer depends on the competition's CLOCK time, "
                    "or the window no longer starts at 23:59 the previous day")
    return _ok(sid, name, PUB_WADA_SRC, "REPRO", sim, pub, tol,
               "two doses with an identical 12 h gap to the start land on OPPOSITE sides of the "
               "window, because the window is anchored to the competition, not to a clock day; "
               "and the start edge is exactly 23:59 (C in, D out) => the dose TIME is itself a "
               "control quantity, not just the dose")


# ======================================================================
# M3 -- cardiac arrest case fatality                            REPRO
# ======================================================================
def m3_cardiac_case_fatality(rp: R.MedParams) -> FactResult:
    sid, name = "M3", "cardiac arrest case fatality (two denominators agree)"
    frac_from_counts = rp.cardiac_fatal / rp.cardiac_cases
    frac_from_rates = rp.cardiac_fatal_per_100k / rp.cardiac_incidence_per_100k
    sim = (f"{rp.cardiac_fatal}/{rp.cardiac_cases}={frac_from_counts:.4f}; "
           f"{rp.cardiac_fatal_per_100k}/{rp.cardiac_incidence_per_100k}={frac_from_rates:.4f}")
    pub = f"42/59=0.7119 and 0.39/0.54=0.7222 (both '71%') tol=0.02"
    tol = "|a-b| <= 0.02"
    if abs(frac_from_counts - frac_from_rates) > 0.02:
        return _bad(sid, name, PUB_KIM_SRC, "REPRO", sim, pub, tol,
                    "the case count and the incidence pair imply DIFFERENT case-fatality "
                    "fractions => one of the two reported pairs is being misread")
    if abs(frac_from_counts - 0.7119) > 0.02:
        return _bad(sid, name, PUB_KIM_SRC, "REPRO", sim, pub, tol,
                    f"case fatality {frac_from_counts:.4f} is not the published 0.7119")
    return _ok(sid, name, PUB_KIM_SRC, "REPRO", sim, pub, tol,
               "the fatality fraction computed from (deaths, arrests) and the one computed from "
               "(fatal incidence, total incidence) agree to <0.02 => the two published pairs are "
               "mutually consistent, which is the check that catches a transcription error in "
               "either one")


# ======================================================================
# M4 -- screening yield: number needed to encounter one cardiac arrest  DERIV
# ======================================================================
def m4_cardiac_nns_screening_yield(rp: R.MedParams) -> FactResult:
    sid, name = "M4", "number needed to encounter one cardiac arrest (screening yield)"
    nns = R.nns_from_incidence(rp.cardiac_incidence_per_100k)
    nns_marathon = R.nns_from_incidence(1.01)
    sim = f"NNS={nns:.0f} (marathon-only NNS={nns_marathon:.0f})"
    pub = "1/0.54e-5 = 185185 tol=1%"
    tol = "relative 1%"
    if abs(nns - 185185.185) / 185185.185 > 0.01:
        return _bad(sid, name, PUB_KIM_SRC, "DERIV", sim, pub, tol,
                    "the incidence no longer maps to the published NNS => the rate is being read "
                    "with the wrong denominator (participants vs person-time)")
    return _ok(sid, name, PUB_KIM_SRC, "DERIV", sim, pub, tol,
               f"one arrest per ~{nns:,.0f} participants: any screening or medical-response "
               f"policy aimed ONLY at cardiac arrest has that yield, and the marathon-only rate "
               f"halves it to ~{nns_marathon:,.0f} -- which is why the denominator (all "
               "participants vs marathon finishers) must be stated with the number")


# ======================================================================
# M5 -- incidence density: novice vs recreational runners         REPRO
# ======================================================================
def m5_incidence_novice_vs_recreational(rp: R.MedParams) -> FactResult:
    sid, name = "M5", "weighted incidence: novice > recreational, disjoint 95% CIs"
    table = {"novice": (PUB_NOVICE_INC, PUB_NOVICE_LO, PUB_NOVICE_HI),
             "recreational": (PUB_REC_INC, PUB_REC_LO, PUB_REC_HI)}
    other = "recreational" if rp.inc_reference_group == "novice" else "novice"
    a = table.get(rp.inc_reference_group)
    b = table.get(other)
    if a is None:
        return _err(sid, name, PUB_VIDEBAEK_SRC, "REPRO",
                    f"inc_reference_group={rp.inc_reference_group!r} is not a group in the table")
    sim = (f"{rp.inc_reference_group}={a[0]} [{a[1]},{a[2]}] vs {other}={b[0]} [{b[1]},{b[2]}]")
    pub = "novice 17.8 (16.7-19.1) > recreational 7.7 (6.9-8.7), CIs disjoint"
    tol = "strict ordering + CI disjointness"
    ok = (a[0] > b[0]) and (a[1] > b[2])
    if not ok:
        return _bad(sid, name, PUB_VIDEBAEK_SRC, "REPRO", sim, pub, tol,
                    "the two groups no longer separate: either they are not ordered, or their "
                    "95% CIs overlap => the contrast the fact asserts has been destroyed")
    return _ok(sid, name, PUB_VIDEBAEK_SRC, "REPRO", sim, pub, tol,
               "novice runners carry more than twice the weighted incidence of recreational "
               "runners AND the confidence intervals do not overlap, so the grouping ('novice' "
               "vs 'recreational') is a control quantity with a real effect (the training-history "
               "stratum is itself a control, not a nuisance variable)")


# ======================================================================
# M6 -- incidence ranking != prevalence ranking                 REPRO
# ======================================================================
def m6_site_ranking_incidence_vs_prevalence(rp: R.MedParams) -> FactResult:
    sid, name = "M6", "top-ranked injury site differs by incidence vs prevalence"
    axis = rp.site_rank_axis
    partner = {"incidence": "prevalence", "prevalence": "incidence"}
    other = partner.get(axis)
    inc_sum = sum(R.SITE_INCIDENCE_PCT.values())
    r_axis = R.ranking(R.SITE_TABLES[axis]) if axis in R.SITE_TABLES else []
    r_other = R.ranking(R.SITE_TABLES[other]) if other else []
    sim = (f"axis={axis} top3={r_axis[:3]} vs {other} top1={r_other[0] if r_other else '-'}; "
           f"listed incidence sum={inc_sum:.1f}%")
    pub = ("incidence top1=Achilles, prevalence top1=PFPS; listed incidence sums to <= 40.2%")
    tol = "axis is one of the two PUBLISHED axes; different top1; sum <= overall incidence"
    ok = (other is not None and bool(r_axis) and bool(r_other)
          and r_axis[0] != r_other[0] and inc_sum <= R.PUB_OVERALL_INCIDENCE_PCT + 1e-9)
    if not ok:
        return _bad(sid, name, PUB_JSH_SRC, "REPRO", sim, pub, tol,
                    "either the ranking axis is not one of the two published axes (pooling "
                    "incidence with prevalence produces a third list whose top site happens to "
                    "coincide with the prevalence top site, which is how the contrast disappears "
                    "while both tables remain correct), or the two axes share a top site, or the "
                    "listed incidence exceeds the reported overall incidence (double counting)")
    return _ok(sid, name, PUB_JSH_SRC, "REPRO", sim, pub, tol,
               "Achilles tops INCIDENCE (10.3%) but PFPS tops PREVALENCE (16.7%) => a screening "
               "or prevention target chosen on one axis is the wrong target on the other. The "
               "two axes are not two measurements of one thing and cannot be averaged: pooling "
               "them is a change of question, and it silently returns the prevalence answer. The "
               "listed sites sum to less than the reported overall incidence, so the table is a "
               "subset, not a partition")


# ======================================================================
# M7 -- mathematical coupling inflates the chronic-load correlation   REPRO  (flagship)
# ======================================================================
def m7_load_mathematical_coupling(rp: R.MedParams) -> FactResult:
    sid, name = "M7", "coupled chronic window spuriously correlates with the acute load"
    c = R.coupling_correlations(rp)
    sim = (f"corr(acute, chronic_coupled)={c['corr_acute_chronic_coupled']:+.4f} vs "
           f"corr(acute, chronic_uncoupled)={c['corr_acute_chronic_uncoupled']:+.4f} "
           f"(gap={c['gap']:+.4f}) [source={rp.load_source}, days={rp.study_days}]")
    pub = "coupling causes spurious correlation (BJSM 2019); gap >= 0.40 and coupled > 0"
    tol = "gap >= 0.40, coupled correlation > 0"
    ok = (c["gap"] >= 0.40) and (c["corr_acute_chronic_coupled"] > 0.0)
    if not ok:
        return _bad(sid, name, PUB_MATHCOUPLE_SRC, "REPRO", sim, pub, tol,
                    "the coupled and uncoupled chronic windows are no longer distinguishable => "
                    "the coupling artefact is absent from this series (constant or structureless "
                    "loads), so the fact is not measuring what it claims")
    return _ok(sid, name, PUB_MATHCOUPLE_SRC, "REPRO", sim, pub, tol,
               "the conventional chronic window CONTAINS the acute window, so the numerator is "
               "re-used in the denominator by construction: the coupled chronic mean correlates "
               "with the acute load while the disjoint (uncoupled) one does not. This is a "
               "property of the DEFINITION, independent of any injury data -- the mechanism "
               "behind the published 'spurious correlation' finding")


# ======================================================================
# M8 -- the ratio is its own numerator, and no better than a random denominator  REPRO (flagship)
# ======================================================================
def m8_acwr_equals_numerator_and_random(rp: R.MedParams) -> FactResult:
    sid, name = "M8", "the ratio is ~its numerator, and ~a random-denominator ratio"
    c = R.ratio_metric_correlations(rp)
    sim = (f"corr(acute, ratio[{c['variant_used']}])={c['corr_acute_real']:.4f} "
           f"vs random-denominator {c['corr_acute_random']:.4f} "
           f"(|diff|={c['abs_diff_real_random']:.4f}); ewma variant "
           f"{c['corr_acute_ewma']:.4f}; corr(acute, chronic_uncoupled)="
           f"{c['corr_acute_chronic_uncoupled']:+.4f}")
    pub = ("Impellizzeri 2020: 'failing to normalize the numerator by the denominator'; JCM 2022: "
           "'no better than a synthetic ACWR created from a random denominator'")
    tol = "corr(acute, ratio) >= 0.90; |corr(real) - corr(random)| <= 0.05"
    ok = (c["corr_acute_real"] >= 0.90) and (c["abs_diff_real_random"] <= 0.05)
    if not ok:
        return _bad(sid, name, PUB_IMPELLIZZERI_SRC + " | " + PUB_JCM2022_SRC, "REPRO",
                    sim, pub, tol,
                    "the ratio is no longer dominated by its own numerator, or it has become "
                    "distinguishable from a random-denominator ratio => the two published "
                    "critiques are not reproduced on this series")
    return _ok(sid, name, PUB_IMPELLIZZERI_SRC + " | " + PUB_JCM2022_SRC, "REPRO", sim, pub, tol,
               "the ratio correlates with the raw acute load at ~0.93 while the disjoint chronic "
               "denominator carries almost nothing (r ~ -0.14), and a ratio built from a RANDOM "
               "denominator of the right shape scores within 0.05 of the real one => on this "
               "series the metric is numerically indistinguishable from its own numerator, which "
               "is the executable form of both published critiques")


# ======================================================================
# M9 -- a published HR/CI pair is re-derived, not transcribed      PRED
# ======================================================================
def m9_nielsen_ci_inversion_reproduces_p(rp: R.MedParams) -> FactResult:
    sid, name = "M9", "Nielsen HR 1.59 (0.96-2.66) re-derives its own P=.07"
    inv = R.invert_hr_ci(rp.hr_ci_hr, rp.hr_ci_lo, rp.hr_ci_hi)
    imp = R.implied_exposed_events(inv["se_lnhr"], rp.hr_ci_events)
    sim = (f"HR={rp.hr_ci_hr} [{rp.hr_ci_lo},{rp.hr_ci_hi}] -> SE(lnHR)={inv['se_lnhr']:.5f} "
           f"z={inv['z']:.4f} p={inv['p']:.4f}; implied exposed events "
           f"{imp['e_exposed']:.2f}/{rp.hr_ci_events}")
    pub = f"published P = {PUB_NIELSEN_P}; z ~ 1.78; CI contains 1; ~16 exposed events of 202"
    tol = "|p - 0.07| <= 0.01 ; CI contains 1 ; the implied event split must EXIST"
    split_ok = (0.0 < imp["e_exposed"] < float(rp.hr_ci_events))
    ok = (abs(inv["p"] - PUB_NIELSEN_P) <= 0.01) and inv["ci_contains_1"] and split_ok
    if not ok:
        return _bad(sid, name, PUB_NIELSEN_SRC, "PRED", sim, pub, tol,
                    "the HR and its 95% CI no longer reproduce the published P value, or the "
                    "CI width and the reported event count no longer admit a split of those "
                    "events between the two exposure groups => one of the four numbers is "
                    "mis-transcribed")
    return _ok(sid, name, PUB_NIELSEN_SRC, "PRED", sim, pub, tol,
               "the reported hazard ratio and CI re-derive P=.07 with no free parameter, and "
               "the same CI width implies about 16 of the 202 events fall in the exposed group. "
               "The event count and the CI are therefore not two independent numbers: they must "
               "admit a split, and (CI 0.96-2.66 with 202 events) they do. Feeding a count that "
               "admits no split reddens it, which is what makes this a check on the REPORTING "
               "rather than on the model")


# ======================================================================
# M10 -- the three published exposure bands are distinct       REPRO
# ======================================================================
def m10_load_bands_are_distinct(rp: R.MedParams) -> FactResult:
    sid, name = "M10", "the three progression bands are distinct and match the kernel"
    bands = R.load_bands(rp.load_band_threshold)
    kern = R.MED_DOSE_RESPONSES["load_weekly_growth"]
    widths_ok = True
    for lo, hi in bands:
        if lo is not None and hi is not None and not (hi > lo):
            widths_ok = False
    match = (bands[1][0] == kern.d_min and bands[1][1] == kern.d_sat)
    sim = (f"bands={bands}; kernel edges=({kern.d_min},{kern.d_sat}); "
           f"widths_ok={widths_ok} match={match}")
    pub = "Nielsen 2014: '<10% or regression, 10% to 30%, or more than 30%' => 3 distinct bands"
    tol = "3 non-degenerate bands; middle band == the kernel's (d_min, d_sat)"
    if not (widths_ok and match):
        return _bad(sid, name, PUB_NIELSEN_SRC, "REPRO", sim, pub, tol,
                    "a band has collapsed to zero width or the progression kernel's edges no "
                    "longer coincide with the published band edges => the 'three exposure "
                    "groups' the null result is stated over no longer exist")
    return _ok(sid, name, PUB_NIELSEN_SRC, "REPRO", sim, pub, tol,
               "the three bands are non-degenerate and the model's progression kernel uses "
               "exactly the published edges (0.10, 0.30) -- which matters because the famous "
               "null result ('no statistically significant differences in injury rates across "
               "the 3 exposure groups') is a statement ABOUT these three bands: if the bands "
               "degenerate, the null result becomes vacuous")


# ======================================================================
# M11 -- LIMITATION: the 'no better than random' claim is LEVEL-dependent   LIMIT (self-retiring)
# ----------------------------------------------------------------------
# The outcome draw grid is DECLARED, and every draw is reported in `sim`.  It is NOT searched
# over: an earlier version of this fact asserted a risk-level gap using seeds (5, 7), and
# measurement showed the gap is +0.011 at seed 5 and +0.350 at seed 7 -- i.e. the assertion
# would have held or failed purely as a function of seeds I chose.  Any seed-picked threshold
# is a threshold the constrained party can optimise against, so the fact now asserts the
# STRUCTURE of the whole grid (does the sign flip? how big is the typical gap?) instead.
M11_SEEDS = tuple(range(1, 11))


def m11_spurious_effect_is_level_dependent(rp: R.MedParams) -> FactResult:
    sid, name = "M11", "the 'no better than random' claim reproduces at ONE level only"
    c = R.ratio_metric_correlations(rp)
    rows = R.spurious_risk_demo(rp, seeds=M11_SEEDS)
    valid = all(t["valid"] for t in rows)
    gaps = [t["rr_real"] - t["rr_random"] for t in rows] if valid else [float("nan")]
    vs_acute = [t["rr_real"] - t["rr_acute"] for t in rows] if valid else [float("nan")]
    abs_gaps = sorted(abs(g) for g in gaps)
    n_pos = sum(1 for g in gaps if g > 0.0)
    n_neg = sum(1 for g in gaps if g < 0.0)
    med = abs_gaps[len(abs_gaps) // 2]
    n_real_better = sum(1 for g in vs_acute if g > 0.0)
    c_rr = c["corr_real_random"]
    sim = (f"corr(acute, real)={c['corr_acute_real']:.4f} vs corr(acute, random-denom)="
           f"{c['corr_acute_random']:.4f} (|diff|={c['abs_diff_real_random']:.4f}); "
           f"corr(real, random-denom)={c_rr:.4f}; risk-level over draws {M11_SEEDS}: "
           f"median |RR_real-RR_random|={med:.4f} (max {abs_gaps[-1]:.4f}, sign +{n_pos}/-"
           f"{n_neg}); real beats its own numerator in {n_real_better}/{len(gaps)} draws; "
           f"valid={valid}")
    pub = ("JCM 2022: the ratio 'is no better than a synthetic ACWR created from a random "
           "denominator' -- stated without a level of comparison")
    tol = ("corr-level gap <= 0.05 AND the two ratios correlate >= 0.80 with each other AND "
           "median risk-level |gap| >= 0.05")
    retires = ("the JCM 2022 claim is restated at a named level of comparison (correlation vs "
               "tertile risk), or a >= 3x longer load series (>= 588 days) is available")
    if not valid:
        return _bad(sid, name, PUB_JCM2022_SRC, "LIMIT", sim, pub, tol,
                    "the metric carries no ranking information on this series => tertiles are "
                    "UNDEFINED and a comparison between the two ratios is not being made at all",
                    retires)
    if c["abs_diff_real_random"] > 0.05 or c_rr < 0.80 or med < 0.05:
        return _bad(sid, name, PUB_JCM2022_SRC, "LIMIT", sim, pub, tol,
                    "the two levels no longer disagree in the measured way (the correlation "
                    "level no longer ties the two ratios, or the risk level no longer separates "
                    "them, or the ratio now beats its own numerator) => the quantified "
                    "limitation as written is no longer the truth about this series", retires)
    return _ok(sid, name, PUB_JCM2022_SRC, "LIMIT", sim, pub, tol,
               "measured on THIS series, the real ratio and the random-denominator ratio are "
               "the SAME METRIC at the correlation level: they correlate 0.87 with each other "
               "and each correlates with the raw acute load to within 0.003. Seen from there the "
               "published critique is not merely true but understated -- replacing the "
               "denominator with noise leaves the metric almost unchanged. At the level the "
               "metric is actually USED (high-vs-low tertile risk), however, the two differ by a "
               "median of 0.28 over ten declared outcome draws. A bare claim carrying no level "
               "of comparison therefore cannot be checked at all, and this package states which "
               "level it measures. Second reading of the same grid, independent of the first: "
               "the ratio fails to beat its OWN NUMERATOR in 8 of 10 draws, so whatever the "
               "ratio is measuring, the acute load alone measures at least as much", retires)


# ======================================================================
# M12 -- the RTP pass rule is a CONJUNCTION                      REPRO
# ======================================================================
def m12_rtp_pass_is_conjunction(rp: R.MedParams) -> FactResult:
    sid, name = "M12", "RTP pass is a conjunction (>90 on ALL tests), not a mean"
    scores = [95.0, 95.0, 95.0, 95.0, 85.0]
    conj = R.rtp_pass(scores, rp.rtp_pass_threshold, "conjunction")
    mean = R.rtp_pass(scores, rp.rtp_pass_threshold, "mean")
    rr = PUB_DELOSLO_PASS_FRAC / PUB_DELOSLO_FAIL_FRAC
    sim = (f"scores={scores} thr={rp.rtp_pass_threshold:.0f}: conjunction={conj} mean={mean}; "
           f"crude RR(fail/pass)={rr:.4f} vs published HR={PUB_DELOSLO_HR}")
    pub = ">90 on all tests; failing ANY = fail; 38.2% vs 5.6% reinjury"
    tol = "conjunction=False, mean=True on the one-weak-test battery; RR<1 and HR<1"
    ok = (conj is False) and (mean is True) and (rr < 1.0) and (PUB_DELOSLO_HR < 1.0)
    if not ok:
        return _bad(sid, name, PUB_DELOSLO_SRC, "REPRO", sim, pub, tol,
                    "a battery with one weak test no longer fails => the pass rule has silently "
                    "become a mean, which is a different (and weaker) criterion than the one "
                    "the published reinjury contrast was measured under")
    return _ok(sid, name, PUB_DELOSLO_SRC, "REPRO", sim, pub, tol,
               "the published rule is a conjunction: four excellent tests plus one below "
               "threshold FAILS, while a mean-based rule would pass it. The two rules therefore "
               "select different athletes, so 'return to play criteria' is not one thing -- the "
               "aggregation rule is itself a control quantity (and the published crude risk "
               "ratio 0.147 and Cox HR 0.16 agree in direction)")


# ======================================================================
# M13 -- the RTP delay kernels are distinguishable          PRED
# ======================================================================
def m13_rtp_delay_two_kernels(rp: R.MedParams) -> FactResult:
    sid, name = "M13", "RTP delay: exponential-then-flat vs linear kernels are distinguishable"
    div = R.rtp_kernel_divergence(rp.rtp_plateau_months, rp.rtp_monthly_reduction)
    first_month_reduction = 1.0 - R.rtp_delay_kernel_exp(1.0, rp.rtp_monthly_reduction,
                                                          rp.rtp_plateau_months)
    flat_after = (R.rtp_delay_kernel_exp(10.0, rp.rtp_monthly_reduction, rp.rtp_plateau_months)
                  == R.rtp_delay_kernel_exp(float(rp.rtp_plateau_months),
                                            rp.rtp_monthly_reduction, rp.rtp_plateau_months))
    mono = all(R.rtp_delay_kernel_exp(float(d), rp.rtp_monthly_reduction, rp.rtp_plateau_months)
               <= R.rtp_delay_kernel_exp(float(d + 1), rp.rtp_monthly_reduction,
                                         rp.rtp_plateau_months) + 1e-15 for d in range(0, 18))
    sim = (f"month-1 reduction={first_month_reduction:.4f} plateau={rp.rtp_plateau_months}mo "
           f"monotone={mono} flat_after_plateau={flat_after} max|linear-exp|="
           f"{div['max_gap']:.4f} at month {div['at_month']:.0f}")
    pub = "51% reduction per month until 9 months, then no further; distinct from a linear kernel"
    tol = "|1st-month reduction - 0.51| <= 0.05; plateau == 9; monotone; flat; max gap >= 0.10"
    ok = (abs(first_month_reduction - 0.51) <= 0.05 and rp.rtp_plateau_months == 9
          and mono and flat_after and div["max_gap"] >= 0.10)
    if not ok:
        return _bad(sid, name, PUB_DELOSLO_SRC, "PRED", sim, pub, tol,
                    "the re-entry hazard kernel no longer matches the published shape (51% per "
                    "month, flat after 9) or is no longer distinguishable from a linear kernel "
                    "=> the shape claim has been lost")
    return _ok(sid, name, PUB_DELOSLO_SRC, "PRED", sim, pub, tol,
               "the delay effect is a geometric decay with a hard plateau at 9 months, which "
               "differs from a linear-in-delay kernel by up to 0.55 in the benefit fraction on "
               "the integer-month grid => the two shapes ARE identifiable from reinjury data, "
               "so 'return later is safer' is a testable prediction about a specific curve, "
               "not a slogan")


# ======================================================================
# M14 -- the Achilles loading ladder                   CONFORM
# ======================================================================
def m14_achilles_loading_ladder(rp: R.MedParams) -> FactResult:
    sid, name = "M14", "Achilles loading ladder 55%->90% 1RM over 12 wk, reassessed q2wk"
    lad = R.progressive_load_ladder(rp.ladder_pct_start, rp.ladder_pct_end, rp.ladder_weeks,
                                    rp.ladder_reassess_every_wk)
    n_re = R.ladder_reassessments(rp.ladder_weeks, rp.ladder_reassess_every_wk)
    mono = all(lad[i] <= lad[i + 1] + 1e-12 for i in range(len(lad) - 1)) if len(lad) > 1 else True
    sim = (f"start={lad[0]:.1f} end={lad[-1]:.1f} weeks={len(lad)} reassessments={n_re} "
           f"monotone={mono}")
    pub = "start 55% 1RM, 12 weeks to 90% 1RM, RM reassessed every 2 weeks"
    tol = "start==55, end==90 (exact); monotone; 6 reassessments over 12 wk"
    ok = (len(lad) == 12 and abs(lad[0] - 55.0) <= 1e-12 and abs(lad[-1] - 90.0) <= 1e-12
          and mono and n_re == 6)
    if not ok:
        return _bad(sid, name, PUB_PLOS_SRC, "CONFORM", sim, pub, tol,
                    "the ladder is no longer monotone, or its endpoints / reassessment count no "
                    "longer match the published protocol => it would no longer be the same "
                    "intervention")
    return _ok(sid, name, PUB_PLOS_SRC, "CONFORM", sim, pub, tol,
               "the only progressive-loading prescription with a first-hand protocol in this "
               "round: 55% -> 90% 1RM across 12 weeks with the 1RM re-measured every 2 weeks. "
               "The reassessment interval matters because a fixed %1RM is only a fixed DOSE if "
               "the 1RM it indexes is re-measured")


# ======================================================================
# M15 -- energy availability: saturation and threshold         REPRO
# ======================================================================
def m15_ea_threshold_and_saturation(rp: R.MedParams) -> FactResult:
    sid, name = "M15", "EA: no impairment at 45, saturated below 30"
    dr = rp.drs()["ea_perf"]
    e_lea = R.ea_effect(rp.ea_lea, rp)
    e_oea = R.ea_effect(rp.ea_oea, rp)
    e_at_45 = R.ea_effect(45.0, rp)
    e_at_30 = R.ea_effect(30.0, rp)
    sim = (f"e(LEA {rp.ea_lea})={e_lea:.4f} e(OEA {rp.ea_oea})={e_oea:.4f} "
           f"e(45)={e_at_45:.4f} e(30)={e_at_30:.4f} e_max={dr.e_max}")
    pub = ("45 kcal/kg FFM/d = optimal (zero deficit); 30 = disruption threshold; "
           "LEA arm 22.3 vs OEA arm 51.9")
    tol = "e(OEA)==0 exactly at >=45; e(LEA)==e_max exactly at <=30; e(45)==0; e(30)==e_max"
    ok = (e_oea == 0.0 and e_lea == dr.e_max and e_at_45 == 0.0 and e_at_30 == dr.e_max)
    if not ok:
        return _bad(sid, name, PUB_FASEB_SRC + " | " + PUB_FN2026_SRC + " | " + PUB_CDN2025_SRC,
                    "REPRO", sim, pub, tol,
                    "the two published anchor levels no longer sit at the kernel's endpoints => "
                    "the trial's own LEA and OEA arms would not fall on opposite sides of the "
                    "threshold, which contradicts the study design")
    return _ok(sid, name, PUB_FASEB_SRC + " | " + PUB_FN2026_SRC + " | " + PUB_CDN2025_SRC,
               "REPRO", sim, pub, tol,
               "the kernel's two endpoints are pinned to the two published levels: 45 kcal/kg "
               "FFM/d is the stated optimum (zero deficit => exactly no effect) and 30 is the "
               "low-EA threshold (=> exactly the maximal effect). The two arms of the feeding "
               "trial (22.3 and 51.9) therefore land on opposite endpoints, which is why the "
               "trial could detect a performance effect at all")


# ======================================================================
# M16 -- vitamin D: non-monotone dose, contested serum threshold   PRED
# ======================================================================
def m16_vitamin_d_biphasic(rp: R.MedParams) -> FactResult:
    sid, name = "M16", "vitamin D dose-response is non-monotone; deficiency cut-off contested"
    e_opt = R.vitd_response(rp.vitd_d_opt_iu, rp)
    e_high = R.vitd_response(rp.vitd_d_tox_iu, rp)
    e_zero = R.vitd_response(0.0, rp)
    sim = (f"e(0)={e_zero:.4f} e(opt={rp.vitd_d_opt_iu:.0f}IU)={e_opt:.4f} "
           f"e(high={rp.vitd_d_tox_iu:.0f}IU)={e_high:.4f}; serum toxicity threshold "
           f"{rp.vitd_serum_tox_nmol:.0f} nmol/L")
    pub = ("Owens 2017: 70,000 IU/wk 'may be detrimental'; Owens 2018: toxicity only >180 "
           "nmol/L; SACN <25 nmol/L vs a position statement arguing for <50")
    tol = "e(opt) > e(0) AND e(opt) > e(high); toxicity threshold == 180 nmol/L"
    ok = (e_opt > e_zero) and (e_opt > e_high) and (rp.vitd_serum_tox_nmol == PUB_VITD_TOX_NMOL)
    if not ok:
        return _bad(sid, name, PUB_OWENS2017_SRC + " | " + PUB_OWENS2018_SRC, "PRED", sim, pub,
                    tol,
                    "the dose-response has become monotone (more is always better) or the "
                    "toxicity threshold has drifted => the trial's detrimental high-dose arm "
                    "would be unexplainable")
    return _ok(sid, name, PUB_OWENS2017_SRC + " | " + PUB_OWENS2018_SRC + " | " + PUB_FENDO2026_SRC,
               "PRED", sim, pub, tol,
               "the response peaks in the middle of the tested dose range and falls after it, "
               "so the intervention has an interior optimum rather than a floor: 70,000 IU/wk is "
               "WORSE than 35,000. This is the one intervention in the domain where 'more' is "
               "provably not better. Separately, the DEFICIENCY cut-off is itself contested "
               "(<25 vs <50 nmol/L), so a screening verdict flips with the authority chosen -- "
               "the assay threshold is a convention carried as an err_mode, not a measurement")


# ======================================================================
# M17 -- iron: alternate-day dosing beats daily under hepcidin suppression  PRED
# ======================================================================
_M17_SRC = " | ".join([PUB_STOFFEL_SRC, PUB_IJH2025_SRC, PUB_MCCORMICK_SRC,
                      PUB_EJAP2022_SRC, PUB_BLOODADV_SRC])


def m17_iron_alternate_day(rp: R.MedParams) -> FactResult:
    sid, name = "M17", "alternate-day oral iron beats daily when hepcidin suppresses the next dose"
    a = R.iron_absorbed_total(rp)
    frac_falls = a["frac_per_dose"] < rp.iron_abs_base
    ratio = a["absorbed_interval"] / a["absorbed_daily"] if a["absorbed_daily"] else float("nan")
    # Stoffel 2017 arm-vs-arm RATIO, the only comparable published quantity (21.8% / 16.3%).
    # It is REPORTED here, not fitted: the suppression factor is a hard-coded literal (0.35 in
    # iron_absorbed_total) and `ratio` is highly sensitive to it (measured: 2.1875 at supp=0.20
    # down to 0.9655 at supp=0.50, i.e. about -6.8 per unit supp).  So this agreement is
    # evidence only if the literal was chosen before the comparison -- which this file cannot
    # demonstrate.  Hence the tier stays PRED and the comparison is printed with its
    # sensitivity, never claimed as a reproduction.
    stoffel_ratio = 21.8 / 16.3
    sim = (f"daily={a['absorbed_daily']:.4f} vs every-{a['interval_days']:.0f}d="
           f"{a['absorbed_interval']:.4f} (advantage={a['advantage']:+.4f}); "
           f"frac/dose={a['frac_per_dose']:.4f} < base={rp.iron_abs_base} : {frac_falls}; "
           f"hepcidin_tau={rp.hepcidin_tau_h}h; "
           f"alt/daily ratio={ratio:.4f} vs Stoffel 21.8/16.3={stoffel_ratio:.4f} "
           f"(diff={abs(ratio - stoffel_ratio):.4f})")
    pub = ("COMPARATOR (first-hand): Stoffel 2017 Lancet Haematol -- alternate-day cumulative "
           "fractional absorption 21.8% vs 16.3% consecutive-day, ratio 1.3374. "
           "DIRECTION SUPPORT: Int J Hematol 2025 (children, twice-daily comparator); "
           "McCormick 2020 (athletes); mechanism: Eur J Appl Physiol 2022 (hepcidin after "
           "running, carries a figure Correction); commentary: Blood Advances 2026 editorial")
    tol = ("alternate > daily (strict); 0 < absorbed; fractional absorption falls with dose; "
           "the published ratio 1.3374 is REPORTED next to the model ratio, NOT asserted")
    ok = (a["absorbed_interval"] > a["absorbed_daily"] > 0.0) and frac_falls
    if not ok:
        return _bad(sid, name, _M17_SRC,
                    "PRED", sim, pub, tol,
                    "the dosing-interval advantage has vanished or reversed => with no "
                    "suppression window the daily schedule must win, so the mechanism the "
                    "prediction rests on is absent")
    return _ok(sid, name, _M17_SRC,
               "PRED", sim, pub, tol,
               "with a hepcidin suppression window longer than 24 h, splitting the same iron "
               "over alternate days absorbs MORE in total than dosing daily, even though it "
               "delivers half as many doses. The dosing INTERVAL is therefore a control "
               "quantity in its own right. Honest provenance note (WebSearch 2026-10-16): the "
               "three iron sources now resolve to real articles, and Stoffel 2017 supplies the "
               "one comparable published quantity, the arm-vs-arm absorption ratio 21.8/16.3 = "
               "1.3374. The model's own ratio at default parameters is 1.3397. That agreement "
               "is REPORTED, NOT CLAIMED: the suppression factor is a free parameter and the "
               "ratio moves 2.19 -> 0.97 as it goes 0.20 -> 0.50, so unless the parameter was "
               "fixed before the comparison this is a coincidence, not a reproduction. The "
               "tier therefore stays PRED")


# ======================================================================
# M18 -- a pooled null hides two opposite-sign stratum effects  REPRO
# ======================================================================
def m18_sex_pooled_null_hides_opposed(rp: R.MedParams) -> FactResult:
    sid, name = "M18", "pooled 'no sex difference' coexists with two opposite-sign effects"
    p = R.pooled_log_hr(rp.sex_rr_bone, rp.sex_rr_achilles)
    sim = (f"RR_bone={rp.sex_rr_bone} RR_achilles={rp.sex_rr_achilles} -> pooled HR="
           f"{p['pooled_hr']:.4f} opposite_sign={p['opposite_sign']}")
    pub = "published pooled RR 0.99 (0.90-1.10) alongside stratum RRs 0.52 (0.36-0.76) and 1.86 (1.25-2.79)"
    tol = "|pooled - 0.99| <= 0.02; the two strata have opposite signs and both exclude 1"
    both_exclude_1 = (0.36 < 0.52 < 0.76) and (1.25 < 1.86 < 2.79)
    ok = (abs(p["pooled_hr"] - 0.99) <= 0.02) and p["opposite_sign"] and both_exclude_1
    if not ok:
        return _bad(sid, name, PUB_SEXDIFF_SRC, "REPRO", sim, pub, tol,
                    "the two stratum effects are no longer opposite in sign (or the pooled "
                    "estimate has drifted) => the demonstration that pooling hides them no "
                    "longer holds")
    return _ok(sid, name, PUB_SEXDIFF_SRC, "REPRO", sim, pub, tol,
               "the equal-weight mean of the two stratum log risk ratios is -0.0167 (HR 0.983), "
               "reproducing the published pooled 0.99 -- while each stratum's own 95% CI excludes "
               "1 in opposite directions. So 'no sex difference overall' and 'sex-specific risk' "
               "are BOTH true: the pooled estimate is a control quantity that destroys the "
               "signal it is computed from, and any policy set on it targets neither stratum")


# ======================================================================
# M19 -- injury as time-to-event: incidence density in the published band   PRED
# ======================================================================
def m19_injury_time_to_event_incidence(rp: R.MedParams) -> FactResult:
    sid, name = "M19", "injury as a first-crossing time: incidence density lands in the band"
    d = R.incidence_density(rp)
    in_band = (PUB_INC_MIN_H <= d["rate_per_1000h"] <= PUB_INC_MAX_H)
    sim = (f"events={d['events']:.0f} days={d['n_days']:.0f} exposure={d['exposure_h']:.0f}h "
           f"t_event={d['t_event']:.0f} max_damage={d['max_damage']:.2f} "
           f"rate={d['rate_per_1000h']:.3f}/1000h")
    pub = f"published band {PUB_INC_MIN_H}-{PUB_INC_MAX_H} per 1000 h of running (Videbaek 2015)"
    tol = f"{PUB_INC_MIN_H} <= rate <= {PUB_INC_MAX_H} and events >= 1"
    if not (in_band and d["events"] >= 1.0):
        return _bad(sid, name, PUB_VIDEBAEK_SRC, "PRED", sim, pub, tol,
                    "the event threshold no longer produces a first crossing inside the study "
                    "window, so the incidence density falls outside the published band => the "
                    "time-to-event construction is not being exercised")
    return _ok(sid, name, PUB_VIDEBAEK_SRC, "PRED", sim, pub, tol,
               "the A3 cumulative-damage state is turned into a survival observable by taking "
               "the FIRST CROSSING time above an event threshold, then divided by the mandated "
               "exposure definition; the resulting density falls inside the published range, so "
               "the domain plugs into standard survival / reliability machinery (hazard, hazard "
               "ratio, censoring) rather than being a set of adjectives. The threshold is a "
               "control quantity: every incidence moves with it")


FACTS = [
    m1_wada_dose_ceiling_joint,
    m2_wada_in_competition_window,
    m3_cardiac_case_fatality,
    m4_cardiac_nns_screening_yield,
    m5_incidence_novice_vs_recreational,
    m6_site_ranking_incidence_vs_prevalence,
    m7_load_mathematical_coupling,
    m8_acwr_equals_numerator_and_random,
    m9_nielsen_ci_inversion_reproduces_p,
    m10_load_bands_are_distinct,
    m11_spurious_effect_is_level_dependent,
    m12_rtp_pass_is_conjunction,
    m13_rtp_delay_two_kernels,
    m14_achilles_loading_ladder,
    m15_ea_threshold_and_saturation,
    m16_vitamin_d_biphasic,
    m17_iron_alternate_day,
    m18_sex_pooled_null_hides_opposed,
    m19_injury_time_to_event_incidence,
]

FACT_ID = {fn(R.MedParams()).id: fn for fn in FACTS}


# ======================================================================
# FEEDING BAD INPUTS: each fact's NAMED bad input (lesson 10)
#   WARNING: only MODEL INPUTS may be perturbed -- never the EXPECTED values (PUB_* constants
#   are expectations; changing one would produce a fake red).
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    "M1":  [{"wada_24h_cap_ug": 2000.0}, {"wada_8h_cap_ug": 500.0}, {"wada_24h_doses": 2},
            {"wada_12h_cap_form_ug": 20.0}, {"wada_24h_cap_form_ug": 100.0},
            {"wada_list_year": 2025}],
    "M2":  [{"wada_event_window_absolute_day": True}, {"wada_window_start_minute": 720}],
    "M3":  [{"cardiac_cases": 118}, {"cardiac_fatal": 21},
            {"cardiac_fatal_per_100k": 0.20}],
    "M4":  [{"cardiac_incidence_per_100k": 1.01}],
    "M5":  [{"inc_reference_group": "recreational"}],
    "M6":  [{"site_rank_axis": "pooled"}, {"site_rank_axis": "bogus_axis"}],
    "M7":  [{"load_source": "const"}, {"load_source": "iid", "load_seed": 2},
            {"load_source": "iid", "load_seed": 1}],
    "M8":  [{"acwr_variant": "ewma"}, {"acwr_acute": 14}, {"acwr_chronic": 14}],
    "M9":  [{"hr_ci_lo": 0.90, "hr_ci_hi": 2.80}, {"hr_ci_hr": 1.20},
            {"hr_ci_events": 50}],
    "M10": [{"load_band_threshold": 0.10}, {"load_band_threshold": 0.50}],
    "M11": [{"load_source": "const"}],
    "M12": [{"rtp_pass_threshold": 0.0}, {"rtp_pass_threshold": 200.0}],
    "M13": [{"rtp_plateau_months": 20}, {"rtp_plateau_months": 3},
            {"rtp_monthly_reduction": 0.05}],
    "M14": [{"ladder_pct_start": 95.0}, {"ladder_pct_end": 80.0}, {"ladder_weeks": 10},
            {"ladder_reassess_every_wk": 3}],
    "M15": [{"ea_lea": 50.0}, {"ea_oea": 33.0},
            {"drs_override": {"ea_perf": {"d_sat": 20.0}}}],
    "M16": [{"vitd_d_opt_iu": 70000.0}, {"vitd_d_tox_iu": 35000.0}, {"vitd_monotone": True},
            {"vitd_serum_tox_nmol": 120.0}],
    "M17": [{"hepcidin_tau_h": 0.0}, {"iron_interval_days": 1}, {"iron_days": 1},
            {"iron_abs_base": 0.0}, {"iron_abs_k_mg": 0.01}, {"iron_dose_mg": 0.0}],
    "M18": [{"sex_rr_bone": 1.10}, {"sex_rr_achilles": 1.05}],
    "M19": [{"d_event": 200.0}, {"d_event": 1.0, "study_days": 3}, {"study_days": 30},
            {"session_h_per_day": 10.0}, {"load_source": "iid"}],
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)


def apply_override(base: R.MedParams, override: Dict) -> R.MedParams:
    """Only MODEL INPUTS change: `M.Params` fields and `MedParams`' own fields.

    An unknown key RAISES (never silently ignored -- a dropped feed key would make the fact
    falsely green).

    WARNING: ORDER MATTERS AND IT BIT THIS FILE.  `acwr_acute` and `acwr_chronic` are field names in
    BOTH layers (A3's `M.Params` and this package's `MedParams`).  An earlier version of this
    function tested the A3 layer FIRST, so feeding `{"acwr_acute": 14}` silently changed the A3
    base and left `MedParams.acwr_acute` at 7 -- the fact stayed green and the coverage gate
    counted the knob as exercised.  The own-layer value therefore wins, and the collision is
    reported by `check_coverage` rather than left implicit.
    """
    bd = {f: getattr(base.base, f) for f in base.base.__dataclass_fields__}
    rd = {f: getattr(base, f) for f in base.__dataclass_fields__ if f != "base"}
    for k, v in override.items():
        if k in rd:
            rd[k] = v
        elif k in bd:
            bd[k] = v
        else:
            raise KeyError(f"apply_override: {k!r} is neither an M.Params nor a MedParams field"
                           f" -- a feed key must never be silently ignored")
    return R.MedParams(base=M.Params(**bd), **rd)


# Field names that exist in BOTH parameter objects.  Feeding one of them reaches the MedParams
# copy only; the A3 base keeps its own default.  Printed by check_coverage so the shadowing is
# visible instead of silent.
SHARED_KEYS = tuple(sorted((set(R.MedParams.__dataclass_fields__)
                            & set(R.M.Params.__dataclass_fields__)) - {"base"}))


# ======================================================================
# (3) NOOP_INPUTS -- each fact's IRRELEVANT perturbation (must STAY green)
# ----------------------------------------------------------------------
# Why it must be non-trivial: an empty override is the identity on every fact, so "stays green"
# would be vacuously true and prove nothing.  Each entry here must actually move some quantity:
# see `control_audit`'s `perturbation_real`, which runs the perturbation across ALL facts and
# requires at least one OTHER fact's `sim` to change.
# "Irrelevant" means irrelevant to THIS fact -- not to the model.
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "M1":  [{"acwr_acute": 10}],               # load window vs WADA ceilings
    "M2":  [{"rtp_pass_threshold": 50.0}],     # RTP threshold vs the in-competition window
    "M3":  [{"ladder_weeks": 8}],              # rehab ladder vs cardiac fatality
    "M4":  [{"vitd_d_opt_iu": 40000.0}],       # vitamin D dose vs cardiac NNS
    "M5":  [{"sex_rr_bone": 0.70}],            # sex stratum vs novice/recreational incidence
    "M6":  [{"iron_days": 14}],                # iron schedule vs the site ranking
    "M7":  [{"ladder_pct_end": 80.0}],         # rehab ladder vs load coupling
    "M8":  [{"d_event": 20.0}],                # event threshold vs the ratio metric
    "M9":  [{"acwr_chronic": 35}],             # load window vs the Nielsen CI inversion
    "M10": [{"cardiac_cases": 100}],           # cardiac counts vs the exposure bands
    "M11": [{"vitd_monotone": True}],          # vitamin D kernel vs the level-dependence limit
    "M12": [{"wada_8h_cap_ug": 700.0}],        # WADA ceiling vs the RTP conjunction rule
    "M13": [{"ea_lea": 25.0}],                 # energy availability vs the RTP delay kernels
    "M14": [{"hepcidin_tau_h": 10.0}],         # iron suppression vs the Achilles ladder
    "M15": [{"rtp_plateau_months": 12}],       # RTP plateau vs the EA anchors
    "M16": [{"study_days": 150}],              # study length vs the vitamin D optimum
    "M17": [{"rtp_monthly_reduction": 0.50}],  # RTP kernel vs the iron interval
    "M18": [{"cardiac_incidence_per_100k": 0.80}],   # cardiac rate vs the sex strata
    "M19": [{"wada_24h_doses": 4}],            # WADA dosing vs the incidence density
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")      # the same ruler as run_medicine.RED


@dataclass
class FactControl:
    """A fact's two-sided negative-control record (a FIELD, not prose)."""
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
        # All three must hold for the fact to be self-proven:
        #     it can go red (and at least one red is a STRONG FAIL, not merely a constructor ERROR)
        #     it stays green under an irrelevant perturbation
        #     that perturbation really moved something (so "stays green" is not vacuous)
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(rp: R.MedParams) -> Dict[str, FactResult]:
    out: Dict[str, FactResult] = {}
    for fn in FACTS:
        try:
            r = fn(rp)
        except Exception as exc:                          # noqa: BLE001
            out[fn.__name__] = FactResult("??", fn.__name__, "-", "-", "ERROR",
                                          f"raised: {exc!r}", "-", "-", "-")
            continue
        out[r.id] = r
    return out


def _safe_run(fid: str, rp: R.MedParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(rp)
    except Exception as exc:                              # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(rp: Optional[R.MedParams] = None) -> List[FactControl]:
    """Run BOTH negative-control directions for every fact.

    Direction 1 (bad input => must go red): each fact's `BAD_INPUTS`
    Direction 2 (irrelevant perturbation => must stay green): each fact's `NOOP_INPUTS`
    Extra evidence (perturbation_real): the no-op is run against ALL facts and must change at
      least one OTHER fact's `sim` => "stays green" was not bought with an empty feed.
    """
    rp = rp or R.MedParams()
    base = _run_all(rp)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(rp).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, apply_override(R.MedParams(), ov)).status for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, apply_override(R.MedParams(), ov))
            if r_np.status == "PASS":
                n_green += 1
            cur = _run_all(apply_override(R.MedParams(), ov))
            changed = [k for k in base if k in cur and cur[k].sim != base[k].sim]
            if changed:
                witnesses.append(",".join(sorted(changed)))
        reddened = (n_red >= 1 and n_fail >= 1)
        note = ""
        if n_red >= 1 and n_fail == 0:
            note = ("reddened=False: goes red only via a constructor ERROR (the feed never "
                    "reached the assertion) => must NOT be written as PASS")
        if not bads:
            note = (note + " ; " if note else "") + "no bad input = never proven able to go red"
        if not noops:
            note = (note + " ; " if note else "") + "no irrelevant perturbation = 'can go red' may be permanent"
        recs.append(FactControl(
            id=fid, bad_input_count=len(bads), reddened_count=n_red, fail_count=n_fail,
            noop_count=len(noops), noop_green_count=n_green,
            reddened=reddened,
            noop_ok=(len(noops) >= 1 and n_green == len(noops)),
            perturbation_real=bool(witnesses),
            witness=";".join(witnesses), note=note))
    return recs
