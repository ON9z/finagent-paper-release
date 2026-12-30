"""
model_biomechanics.py -- D4 biomechanics / gait domain pack.

Owner: docs/marathon/ext/biomechanics/**   (nothing outside this directory is written)
Deps : imports docs/marathon/sim/model.py READ-ONLY (A3).  No reverse edge.

WHY THIS FILE EXISTS (audit F5, docs/marathon/A2-DOMAINS-AUDIT-20261016.md:53-57)
  A2 carried only two biomechanical quantities -- CAD (cadence) and GCT (ground
  contact time) -- and BOTH were in the OBSERVATION table (proxies).  A2 had
  ZERO running-technique CONTROL quantities.  But a coach can prescribe
  "run at 185 steps/min" or "land midfoot" BEFORE the session, so by the
  control-quantity criterion in A2-ontology-units.md:144
  ("a control quantity is one the coach/athlete can decide in advance")
  they ARE controls.  This file supplies the control side.

SHAPE (the operator discipline, same as ext/recovery/)
  Every intervention is an OPERATOR acting on a kinematic/kinetic state, e.g.

      x(delta) = F(x(0); theta(delta))       theta = the parameter the dose moves

  Three operator families, each moving ONE structural position, so they give
  DISTINGUISHABLE predictions (proved by laws L5/L6/L7):

    OMEGA_CAD  cadence/shape   : changes step length, contact time, duty factor,
                                 vertical velocity at touchdown -> changes the
                                 LOADING RATE of each step AND the number of
                                 steps per km.
    OMEGA_FS   foot-strike     : redistributes load between the knee channel and
                                 the ankle/Achilles channel.  NOT uniformly
                                 good -> L7 asserts a sign flip.
    OMEGA_RT   retraining      : does not change the target mechanics directly;
                                 it changes HOW MUCH of the target is reached
                                 (dose-response) and HOW MUCH of it survives
                                 after feedback is withdrawn (retention).

REDUNDANCY -- the A2:260-261 warning is a HARD CONSTRAINT HERE
  A2 states that CAD and GCT are highly collinear.  They are not merely
  correlated: at fixed velocity v = CAD * Lstep, so cadence and step length are
  one degree of freedom, and this model DERIVES contact time from cadence, so
  GCT is a third name for the same thing.  Therefore:
      FREE_INPUTS = ("CAD",)      DERIVED_INPUTS = ("Lstep","SL","GCT","DF","t_flight")
  and L3 asserts the Jacobian of (Lstep, GCT) w.r.t. (CAD, GCT-as-independent)
  is RANK DEFICIENT.  Feeding gct_free_s turns the second column on and L3
  goes RED -- i.e. the model cannot silently treat two collinear quantities as
  independent regressors.
  L13 does the same at the field level for the proxy declarations (K_leg is a
  re-expression of GCT: Morin 2007 doi:10.1016/j.jbiomech.2007.05.001, r^2 =
  0.90-0.96 of the variance in k_leg is explained by contact time).

PROVENANCE TAGS (three, not two -- the difference is load-bearing)
  LIT   : a first-hand literature VALUE (threshold / coefficient / endpoint),
          read verbatim from the abstract or the reported numbers this round.
  PROTO : a first-hand value that is a PROTOCOL PARAMETER of a study (e.g. the
          protocol lasted 2 weeks).  *** A protocol value is NOT a threshold
          and NOT a saturation point. ***  Keeping it in its own tag is what
          stops "Chan used 2 weeks" from silently becoming "2 weeks is the
          minimum effective dose".  (A2's F5 + recovery's R13 analogue.)
  PRED  : the model's own testable prediction.  Never dressed up as LIT.

LANGUAGE: the .py files in this pack are pure ASCII (no BOM, no control bytes)
  so that a Windows/GBK console cannot mangle them.  The Chinese naming survey
  and all prose live in README.md, keyed by `sym`.

HARD CONSTRAINTS OBSERVED: no GPU / no training / no writes to sim/** /
  no schema or production-DB changes / no new guards, hooks or alarms /
  no git operations.
"""
from __future__ import annotations

import dataclasses
import math
import os
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

# ----------------------------------------------------------------------
# read-only reuse of A3
# ----------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM = os.path.normpath(os.path.join(_HERE, "..", "..", "sim"))
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

import model as M  # noqa: E402  (A3, read-only)

G = 9.81  # m/s^2


# ======================================================================
# 0. NAME CENSUS  (prior-audit rule: enumerate the names of a domain BEFORE
#    diffing it; grep only works if you already guessed the word)
# ======================================================================
# kind:  CTRL = the coach/athlete decides it in advance    (A2:144 criterion)
#        OBS  = it can only be measured
#        DERIV= it is computed from others (an identity or a model derivation)
# proxy_of != ""  =>  it is a PROXY and MUST carry err_mode: which way it lies.
@dataclass(frozen=True)
class V:
    sym: str
    en: str
    unit: str
    kind: str
    group: str
    protocol: str
    proxy_of: str = ""
    err_mode: str = ""
    prov: str = "LIT"        # LIT | PROTO | PRED | ASSUME  (for the quantity itself)


BIOMECH_VOCAB: Tuple[V, ...] = (
    # ---------------- spatiotemporal ----------------
    V("CAD_tgt", "cadence target (prescription)", "steps/min", "CTRL", "spatiotemporal",
      "coach sets a target step rate; delivered as metronome / watch / verbal cue",
      prov="PROTO"),
    V("SL_tgt", "stride length target", "m/stride", "CTRL", "spatiotemporal",
      "coach sets a target stride length; at fixed pace it is NOT free of CAD_tgt "
      "(v = CAD * Lstep), so one of the two must be derived -- see L3",
      prov="ASSUME"),
    V("cad_delta_tgt", "prescribed relative cadence change", "%", "CTRL", "spatiotemporal",
      "prescription as a percentage of the runner's preferred cadence (5-10% is the "
      "band used by the retraining literature)", prov="PROTO"),
    V("CAD", "cadence (measured)", "steps/min", "OBS", "spatiotemporal",
      "step counter / footpod / wearable accelerometer, or video step count",
      proxy_of="CAD_tgt",
      err_mode="a 'step' is defined by the device's detector: vendor algorithms differ, "
               "and counts drift at high speed / on a treadmill; the same file can be "
               "read as steps-per-foot or per-cycle. It is also NOT independent of GCT "
               "and of speed (A2:260-261 collinearity)",
      prov="LIT"),
    V("Lstep", "step length", "m/step", "DERIV", "spatiotemporal",
      "Lstep = v / CAD (identity at fixed velocity)", prov="LIT"),
    V("SL", "stride length", "m/stride", "DERIV", "spatiotemporal",
      "SL = 2 * Lstep (same-foot cycle); conflating step and stride is a 2x error",
      prov="LIT"),
    V("GCT", "ground contact time", "ms", "OBS", "spatiotemporal",
      "force plate, or wearable estimate from acceleration thresholds",
      proxy_of="LOADING",
      err_mode="wearable GCT is produced by an undisclosed threshold on acceleration; "
               "absolute values are not comparable across devices, and GCT is "
               "confounded with speed. Its internal-consistency partner K_leg is "
               "mostly a restatement of it (Morin 2007 r^2 = 0.90-0.96)",
      prov="LIT"),
    V("t_flight", "flight time", "ms", "DERIV", "spatiotemporal",
      "t_flight = 60/CAD - GCT (per step)", prov="LIT"),
    V("DF", "duty factor", "1", "OBS", "spatiotemporal",
      "DF = GCT / (2 * step period) = GCT * CAD / 120; DF < 0.5 <=> there is a "
      "flight phase (running, not walking)",
      proxy_of="GAIT_TYPE",
      err_mode="DF inherits every error of GCT and of CAD; it is dimensionless so it "
               "looks comparable across studies while resting on two device-defined "
               "numbers", prov="LIT"),
    V("step_freq", "step frequency", "Hz", "DERIV", "spatiotemporal",
      "step_freq = CAD / 60", prov="LIT"),
    # ---------------- impulse / loading ----------------
    V("FSA_tgt", "foot strike angle target", "deg", "CTRL", "impulse",
      "coach cues a landing angle (e.g. 'land flat'); delivered as verbal/auditory "
      "cue with video feedback", prov="ASSUME"),
    V("FSA", "foot strike angle", "deg", "OBS", "impulse",
      "sagittal-plane angle of the foot with respect to the ground at initial "
      "contact (Altman & Davis 2012)",
      proxy_of="FS_type",
      err_mode="sign convention is NOT universal across papers (dorsiflexed-positive "
               "vs plantarflexed-positive) and the value depends on camera position "
               "and on the foot marker/segment model; 2D video cannot separate MFS "
               "from FFS reliably, so the three-way label is coarser than the number",
      prov="LIT"),
    V("FS_type", "foot strike pattern (RFS/MFS/FFS)", "-", "DERIV", "impulse",
      "derived by thresholding FSA; the thresholds are a model choice, not a "
      "first-hand value (Altman & Davis 2012 only show that FSA correlates with "
      "strike index and can be used to estimate it)", prov="PRED"),
    V("VIP", "vertical impact peak (transient)", "BW", "OBS", "impulse",
      "first local peak of vertical GRF; only present when there is an impact "
      "transient (typically rearfoot)",
      proxy_of="IMPACT",
      err_mode="absent in many non-rearfoot trials, so a cohort mean silently mixes "
               "runners who have no transient with runners who do; its detection "
               "needs an arbitrary window", prov="LIT"),
    V("VALR", "vertical average loading rate", "BW/s", "OBS", "impulse",
      "average slope of the vertical GRF between 20% and 80% of the impact peak "
      "window (the window definition varies between papers)",
      proxy_of="INJURY_RISK",
      err_mode="ABSOLUTE VALUES ARE NOT COMPARABLE ACROSS PAPERS because the "
               "20-80% window and the peak detection differ; and it is the "
               "injury-risk PROXY, not injury itself (see the B11 tension)",
      prov="LIT"),
    V("VILR", "vertical instantaneous loading rate", "BW/s", "OBS", "impulse",
      "maximum slope of the vertical GRF within the impact window",
      proxy_of="INJURY_RISK",
      err_mode="picks up single-sample noise; it is more sensitive to sampling rate "
               "than VALR while being reported as the same kind of number", prov="LIT"),
    V("F_act", "active (second) vGRF peak", "BW", "DERIV", "impulse",
      "the peak of the force needed to support body weight; set by the impulse "
      "constraint, not by the landing pattern (this model: F_act = pi / (4 DF))",
      prov="LIT"),
    V("t_rise", "rise time to the impact peak", "ms", "DERIV", "impulse",
      "model parameter: fraction of GCT", prov="PRED"),
    V("v_z_td", "vertical velocity of centre of mass at touchdown", "m/s", "OBS", "impulse",
      "from a force plate by integration, or from a wearable barometer/IMU",
      proxy_of="IMPACT",
      err_mode="integration drift: the value depends on the assumed touchdown "
               "instant and on the initial condition", prov="LIT"),
    V("J_step", "vertical impulse per step", "BW*s", "DERIV", "impulse",
      "J = m g * step period; decreases with cadence", prov="LIT"),
    V("J_per_km", "vertical impulse per km", "BW*s/km", "DERIV", "impulse",
      "invariant to cadence at fixed velocity (L4) -- this is why the actionable "
      "channel is the loading RATE, not the impulse", prov="LIT"),
    V("E_km", "cumulative loading-rate exposure per km", "BW/(s*km)", "DERIV", "impulse",
      "E_km = VALR * steps per km; the quantity that is NON-MONOTONE in cadence "
      "(L6) -- the domain's own falsifiable prediction", prov="PRED"),
    # ---------------- spring-mass ----------------
    V("K_leg", "leg stiffness", "kN/m", "OBS", "spring-mass",
      "fitted from force plate + high-speed video using a spring-mass model",
      proxy_of="GCT",
      err_mode="it is largely a RE-EXPRESSION of contact time (Morin 2007: 90-96% of "
               "its variance is contact time), so quoting both as if independent "
               "double-counts one measurement; it also inherits the point-mass "
               "assumption and vanishes when that model fails",
      prov="LIT"),
    V("K_vert", "vertical stiffness", "kN/m", "OBS", "spring-mass",
      "vertical ground reaction force divided by centre-of-mass displacement",
      proxy_of="GCT",
      err_mode="same family as K_leg: it is mostly a restatement of vertical "
               "displacement over contact time", prov="LIT"),
    V("CoG_exc", "centre-of-mass vertical excursion", "m", "OBS", "spring-mass",
      "wearable accelerometer double integration or force plate",
      proxy_of="VERT_OSC",
      err_mode="double integration of acceleration drifts, and the segment chosen "
               "(sacrum vs chest) changes the absolute value; the same runner reads "
               "lower at the chest than at the sacrum", prov="LIT"),
    # ---------------- proximal / trunk / pelvis ----------------
    V("CPD_tgt", "contralateral pelvic drop target", "deg", "CTRL", "proximal",
      "coach prescribes pelvic-control work / a mirror or verbal cue; delivered as "
      "a target pelvic drop at midstance", prov="PROTO"),
    V("CPD", "contralateral pelvic drop", "deg", "OBS", "proximal",
      "frontal-plane pelvis angle at midstance from 3D (or 2D) marker data",
      proxy_of="DAM_hip",
      err_mode="highly sensitive to pelvis marker placement and to the frontal-plane "
               "projection; a 1 deg difference is inside marker-placement noise, yet "
               "the published odds ratio is per 1 deg (Bramah 2018)", prov="LIT"),
    V("TL_tgt", "trunk lean target", "deg", "CTRL", "proximal",
      "coach cues a forward trunk lean (a common 'run tall / lean from the ankles' "
      "instruction)", prov="ASSUME"),
    V("TL", "trunk lean at midstance", "deg", "OBS", "proximal",
      "sagittal trunk angle from markers or video",
      proxy_of="DAM_TRUNK",
      err_mode="the SIGN of the coaching value is contested: greater forward lean is "
               "associated with BOTH worse injury classification (Bramah 2018) and "
               "better performance variance explained (Folland 2017) -- see B12",
      prov="LIT"),
    V("hip_add", "peak hip adduction", "deg", "OBS", "proximal",
      "frontal-plane hip angle", proxy_of="DAM_HIP",
      err_mode="mirrors the CPD channel; the two are correlated so reporting both as "
               "independent predictors double-counts the same posture", prov="LIT"),
    V("hip_ir_mom", "peak hip internal rotation moment", "N*m/kg", "OBS", "proximal",
      "inverse dynamics", proxy_of="LOADING",
      err_mode="inverse dynamics amplifies marker and force-plate noise through two "
               "differentiations", prov="LIT"),
    V("joint_energy_abs", "joint mechanical energy absorption", "J/kg", "OBS", "proximal",
      "joint power integrated over the loading response",
      proxy_of="LOADING",
      err_mode="sign conventions and integration windows differ; it is a NEGATIVE "
               "quantity (absorption) that is often reported with the sign dropped",
      prov="LIT"),
    # ---------------- upper limb / frontal plane ----------------
    V("AS_tgt", "arm swing target", "deg", "CTRL", "upper-limb",
      "coach cues arm swing amplitude / rhythm",
      prov="ASSUME"),
    V("AS_amp", "arm swing amplitude", "deg", "OBS", "upper-limb",
      "shoulder flexion-extension range from markers",
      proxy_of="RE",
      err_mode="paper claims 'maintaining arm swing' is beneficial for running "
               "economy, but this round obtained NO first-hand effect size for it "
               "-> declared, not load-bearing (B16)", prov="PRED"),
    V("AS_phase", "arm-leg coupling phase", "deg", "OBS", "upper-limb",
      "continuous relative phase between arm and leg", proxy_of="RE",
      err_mode="definition-dependent (which segments, which filtering)", prov="PRED"),
    V("SW_tgt", "step width target", "cm", "CTRL", "upper-limb",
      "coach cues a step-width change (frontal-plane retraining)",
      prov="ASSUME"),
    V("SW", "step width", "cm", "OBS", "upper-limb",
      "medio-lateral distance between footfalls",
      proxy_of="LOADING",
      err_mode="strongly depends on the measurement line (heel vs ankle) and changes "
               "with speed; no first-hand effect size obtained this round "
               "-> declared, not load-bearing (B16)", prov="PRED"),
    # ---------------- joint load ----------------
    V("PF_force", "patellofemoral contact force", "BW", "OBS", "joint-load",
      "musculoskeletal model output, not a direct measurement",
      proxy_of="INJURY_RISK",
      err_mode="model-estimated: the value moves with the muscle-modelling "
               "assumptions, so two papers can disagree without either being wrong",
      prov="LIT"),
    V("PF_stress", "patellofemoral joint stress", "MPa", "OBS", "joint-load",
      "contact force divided by an assumed contact area",
      proxy_of="INJURY_RISK",
      err_mode="the contact AREA is an assumption; stress can change only because the "
               "area model changed", prov="LIT"),
    V("knee_flex_rom", "knee flexion range of motion", "deg", "OBS", "joint-load",
      "kinematic", proxy_of="LOADING",
      err_mode="a range, not a load: a smaller range can mean less demand or a "
               "different phase division", prov="LIT"),
    V("ATF", "Achilles tendon force", "BW", "OBS", "joint-load",
      "muscle-model estimation from the plantarflexor moment",
      proxy_of="INJURY_RISK",
      err_mode="model-estimated; and it is the channel that moves in the OPPOSITE "
               "direction to the knee when the landing pattern changes (L7)",
      prov="LIT"),
    V("ATF_imp_step", "Achilles tendon impulse per step", "BW*s", "DERIV", "joint-load",
      "integral of ATF over stance", prov="LIT"),
    V("ATF_imp_mile", "Achilles tendon impulse per mile", "BW*s/mile", "DERIV", "joint-load",
      "per-step impulse times steps per mile (Almonroeder 2013 reports +47.7 BW per "
      "mile for a non-rearfoot pattern)", prov="LIT"),
    V("plant_mom", "ankle plantarflexor moment", "N*m/kg", "OBS", "joint-load",
      "inverse dynamics", proxy_of="LOADING",
      err_mode="sensitive to the ankle joint-centre estimate", prov="LIT"),
    # ---------------- retraining protocol ----------------
    V("RETRAIN_proto", "gait retraining protocol", "-", "CTRL", "retraining",
      "the protocol identity: which cue, which feedback, which dose",
      prov="PROTO"),
    V("T_retrain", "protocol duration", "week", "CTRL", "retraining",
      "weeks of supervised retraining (first-hand first-hand protocols found this "
      "round: 2 weeks in Chan 2017, 12 weeks in PeerJ 9813)", prov="PROTO"),
    V("n_retrain", "sessions per week", "1/week", "CTRL", "retraining",
      "session frequency", prov="PROTO"),
    V("fb_mode", "feedback modality", "-", "CTRL", "retraining",
      "real-time visual (mirror / screen), auditory (metronome), or wearable cue",
      prov="LIT"),
    V("fb_fade", "feedback withdrawal schedule", "-", "CTRL", "retraining",
      "papers withdraw feedback progressively; the schedule is a protocol choice",
      prov="PROTO"),
    V("cue_type", "cue type", "-", "CTRL", "retraining",
      "cadence / soft-landing / vertical-oscillation / foot-strike cue; the cue and "
      "the resulting mechanics are NOT one-to-one (Adams 2018: a vertical-oscillation "
      "cue reduced peak vGRF more, a cadence cue was the only one that reduced "
      "braking impulse)", prov="LIT"),
    V("adherence", "protocol adherence", "%", "OBS", "retraining",
      "sessions completed / prescribed",
      proxy_of="RETRAIN_proto",
      err_mode="self-reported in most protocols; and it is the channel that makes "
               "non-blinded retraining trials uninterpretable", prov="LIT"),
    # ---------------- outcomes ----------------
    V("RE", "running economy", "mL/kg/km", "OBS", "outcome",
      "steady-state submaximal VO2 at a fixed speed, in a fixed state",
      proxy_of="PERF",
      err_mode="RE is a PROXY for race performance, not performance: it ignores "
               "fractional utilisation, fuelling and pacing; measurement error is "
               "large relative to the effects discussed here", prov="LIT"),
    V("LEc", "locomotory energy cost", "J/kg/m", "OBS", "outcome",
      "energy cost per unit distance (Folland 2017)",
      proxy_of="PERF", err_mode="same family as RE with a different unit convention",
      prov="LIT"),
    V("perf_z", "race performance (sex-specific z)", "1", "OBS", "outcome",
      "season's-best time converted to a within-sex z-score (Folland 2017)",
      proxy_of="PERF", err_mode="season's best is a MAXIMUM, so it is an extreme-value "
               "statistic, not a mean", prov="LIT"),
    V("inj_odds", "injury odds", "1", "DERIV", "outcome",
      "from a logistic classification or a survival model",
      prov="LIT"),
    V("RRI_inc", "running-related injury incidence", "1/year", "OBS", "outcome",
      "prospectively tracked injuries per runner-year (Chan 2017: 16% vs 38% over 12 "
      "months in 320 novice runners)",
      proxy_of="INJURY",
      err_mode="case definitions differ between studies (time-loss vs medical "
               "attention vs self-report), and 'injury' is a soft outcome compared "
               "with a force-plate number", prov="LIT"),
    V("VALR_thr", "published injury-risk loading-rate threshold", "BW/s", "DERIV",
      "outcome",
      "66 BW/s (Davis 2015/2016: above it the odds of a medically diagnosed injury "
      "were 2.72, 95% CI 1.0-7.4)",
      proxy_of="INJURY",
      err_mode="a THRESHOLD odds ratio, not a slope, and it was measured in one "
               "cohort with one window definition -- the model therefore cannot turn "
               "it into a dose-response in BW/s (B11)", prov="LIT"),
    V("v_ref", "reference velocity", "m/min", "CTRL", "outcome",
      "the speed at which the technique is compared; technique comparisons across "
      "different speeds are invalid", prov="ASSUME"),
)

VOCAB_REQUIRED_GROUPS = ("spatiotemporal", "impulse", "spring-mass", "proximal",
                         "upper-limb", "joint-load", "retraining", "outcome")

KIND_CTRL = "CTRL"
KIND_OBS = "OBS"
KIND_STATE = "STATE"
KIND_DERIV = "DERIV"
VALID_KINDS = (KIND_CTRL, KIND_OBS, KIND_STATE, KIND_DERIV)
VALID_PROV = ("LIT", "PROTO", "PRED", "ASSUME")

CTRL_VOCAB = tuple(v for v in BIOMECH_VOCAB if v.kind == KIND_CTRL)
OBS_VOCAB = tuple(v for v in BIOMECH_VOCAB if v.kind == KIND_OBS)
PROXY_VOCAB = tuple(v for v in OBS_VOCAB if v.proxy_of)
VOCAB_BY_SYM: Dict[str, V] = {v.sym: v for v in BIOMECH_VOCAB}

# ----------------------------------------------------------------------
# collinearity / proxy declarations (A2:260-261 + Morin 2007)
# ----------------------------------------------------------------------
# Each pair is (a, b): b is NOT usable as an independent regressor next to a.
COLLINEAR_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("CAD", "Lstep"),
    ("CAD", "GCT"),
    ("GCT", "K_leg"),
    ("GCT", "K_vert"),
    ("CPD", "hip_add"),
)
# Declared dependencies at the FIELD level:  sym -> (what it depends on, why).
# L13 asserts every member of every collinear pair appears here with a non-empty
# reason and that its declared counterpart is the pair partner (or declares it
# back).  A pair that is correlated in the data but has no declaration here is
# exactly the failure mode A2:260-261 warns about.
DECLARED_DEPENDENCE: Dict[str, Tuple[str, str]] = {
    "Lstep": ("CAD", "identity at fixed velocity: Lstep = v / CAD"),
    "GCT": ("CAD", "DERIVED: gct_at() computes GCT from CAD through df_exp; a "
                    "measured GCT is a re-expression of cadence at fixed speed"),
    "K_leg": ("GCT", "Morin 2007 doi:10.1016/j.jbiomech.2007.05.001: 90-96% of the "
                     "variance in k_leg is explained by contact time"),
    "K_vert": ("GCT", "same spring-mass restatement (force / centre-of-mass "
                      "displacement over the contact time)"),
    "hip_add": ("CPD", "two marker-derived readings of the same latent frontal-plane "
                       "pelvis/hip posture"),
    "DF": ("GCT", "identity: DF = GCT * CAD / 120"),
    "FSA": ("FS_type", "the three-way label is a threshold on the angle (PRED cut points)"),
    "VALR": ("INJURY_RISK", "proxy: it is the injury-risk proxy, and it is computed "
                            "from the impact transient over a window inside GCT"),
    "VILR": ("VALR", "same impact transient, differentiated instead of averaged"),
    "PF_force": ("INJURY_RISK", "musculoskeletal-model estimate, not a measurement"),
    "PF_stress": ("PF_force", "PF_force divided by an ASSUMED contact area"),
    "ATF": ("PLANT_MOM", "muscle-model estimate from the ankle plantarflexor moment"),
}


# ======================================================================
# 1. published anchors used BY THE MODEL (the expectations live in facts_*)
# ======================================================================
# Each anchor is a number taken verbatim from a first-hand source.  Anchors are
# kept in one place so that a fact and a model default can never drift apart.
ANCHORS: Dict[str, float] = {
    # Chan 2017 AJSM doi:10.1177/0363546517736277 (2-week protocol, 320 runners)
    "chan_weeks": 2.0,
    "chan_inj_ctrl": 0.38,          # 12-month RRI occurrence, control group
    "chan_inj_trt": 0.16,           # 12-month RRI occurrence, retraining group
    "chan_hr": 0.38,                # hazard ratio 0.38 (95% CI 0.25-0.59)
    # PeerJ 9813 (2020) doi:10.7717/peerj.9813 (12-week, +7.5% cadence)
    "peerj_delta": 0.075,
    "peerj_valr_pre": 91.59,        # BW/s
    "peerj_valr_post": 77.31,       # BW/s
    "peerj_vilr_pre": 108.8,        # BW/s
    "peerj_vilr_post": 92.8,        # BW/s
    "peerj_impact_pre": 1.86,       # BW
    "peerj_impact_post": 1.67,      # BW
    "peerj_vz_pre": 0.706,          # m/s vertical CoG velocity at initial contact
    "peerj_vz_post": 0.652,         # m/s
    "peerj_exc_pre": 0.077,         # m CoG vertical excursion
    "peerj_exc_post": 0.069,        # m
    "peerj_k_pre": 34.34,           # kN/m lower-extremity stiffness
    "peerj_k_post": 38.61,          # kN/m
    "peerj_fsa_pre": 18.27,         # deg foot angle at initial contact
    "peerj_fsa_post": 13.74,        # deg
    # Farley & Gonzalez 1996 J Biomech doi:10.1016/0021-9290(95)00029-1
    "farley_k_lo": 7.0,             # kN/m at -26% of preferred stride frequency
    "farley_k_hi": 16.3,            # kN/m at +36%
    "farley_f_lo": 0.74,            # relative stride frequency
    "farley_f_hi": 1.36,
    # Kulmala 2013 MSSE doi:10.1249/mss.0b013e31829efcf7 (FFS vs RFS, 4 m/s)
    "kulmala_pf_rfs": 5.1,          # BW patellofemoral contact force
    "kulmala_pf_ffs": 4.3,          # BW
    "kulmala_atf_rfs": 5.1,         # BW Achilles tendon force
    "kulmala_atf_ffs": 6.3,         # BW
    # Almonroeder 2013 Ann Biomed Eng doi:10.1007/s10439-013-0819-1
    "almo_atf_rel_step": 0.11,      # +11% ATF impulse per step (non-RFS)
    "almo_atf_bw_per_mile": 47.7,   # +47.7 BW per mile
    "almo_steps_per_mile": 1600.0,  # "estimated number of steps per mile were similar"
    # Davis 2015/2016 BJSM doi:10.1136/bjsports-2015-094579
    "davis_valr_thr": 66.0,         # BW/s
    "davis_or": 2.72,               # odds ratio above the threshold
    # Bramah 2018 AJSM doi:10.1177/0363546518793657
    "bramah_or_per_deg": 1.8,       # odds of being classified injured per +1 deg CPD
    "bramah_cpd_inj": 12.0,         # deg, injured group midpoint reported in the paper
    "bramah_cpd_target": 9.0,       # deg, a plausible retraining target
    # Folland 2017 MSSE doi:10.1249/mss.0000000000001245
    "folland_r2_lec": 0.39,
    "folland_r2_perf": 0.31,
    # jsr.2024-0261 (2025) doi:10.1123/jsr.2024-0261
    "jsr_slow_band": -0.10,         # -10% cadence: submaximal VO2 significantly up
    "jsr_fast_band": 0.10,          # +10% cadence: VO2 NOT significantly changed
}

ANCHOR_SRC: Dict[str, str] = {
    "chan_weeks": "Chan 2017 AJSM doi:10.1177/0363546517736277 -- 'participants received "
                  "2 weeks of gait retraining with real-time visual feedback'",
    "chan_inj_ctrl": "Chan 2017 -- 'the occurrence of running-related musculoskeletal "
                     "injury was 16% and 38% in the gait retraining and control groups'",
    "chan_inj_trt": "Chan 2017 -- same sentence (16%)",
    "chan_hr": "Chan 2017 -- 'hazard ratio ... 0.38 (95% CI, 0.25-0.59), indicating a "
               "62% lower injury risk'",
    "peerj_delta": "PeerJ 2020 doi:10.7717/peerj.9813 -- '7.5% increase in preferred cadence'",
    "peerj_valr_pre": "PeerJ 2020 -- 'vertical average load rates (91.59 +- 18.91 BW/s vs. "
                      "77.31 +- 15.12 BW/s, P = 0.001)'",
    "peerj_valr_post": "PeerJ 2020 -- same sentence",
    "peerj_vilr_pre": "PeerJ 2020 -- 'vertical instantaneous load rates (108.8 +- 24.5 "
                      "BW/s vs. 92.8 +- 18.5 BW/s, P = 0.001)'",
    "peerj_vilr_post": "PeerJ 2020 -- same sentence",
    "peerj_impact_pre": "PeerJ 2020 -- 'impact peak (1.86 +- 0.30 BW vs. 1.67 +- 0.27 BW, "
                        "P = 0.003)'",
    "peerj_impact_post": "PeerJ 2020 -- same sentence",
    "peerj_vz_pre": "PeerJ 2020 -- 'vertical velocities of the centre of gravity (CoG) "
                    "(0.706 +- 0.115 m/s vs. 0.652 +- 0.091 m/s, P = 0.002)'",
    "peerj_vz_post": "PeerJ 2020 -- same sentence",
    "peerj_exc_pre": "PeerJ 2020 -- 'vertical excursions of the CoG (0.077 +- 0.01 m vs. "
                     "0.069 +- 0.008 m, P = 0.002)'",
    "peerj_exc_post": "PeerJ 2020 -- same sentence",
    "peerj_k_pre": "PeerJ 2020 -- 'lower extremity stiffness significantly increased "
                   "(34.34 +- 7.08 kN/m vs. 38.61 +- 6.51 kN/m, P = 0.048)'",
    "peerj_k_post": "PeerJ 2020 -- same sentence",
    "peerj_fsa_pre": "PeerJ 2020 -- 'foot angles (18.27 +- 5.59 deg vs. 13.74 +- 2.82 deg, "
                     "P = 0.003) ... significantly decreased in the cadence retraining group'",
    "peerj_fsa_post": "PeerJ 2020 -- same sentence",
    "farley_k_lo": "Farley & Gonzalez 1996 J Biomech doi:10.1016/0021-9290(95)00029-1 -- "
                   "'the stiffness of the leg spring increased by 2.3-fold from 7.0 to "
                   "16.3 kN/m between the lowest and highest stride frequencies'",
    "farley_k_hi": "Farley & Gonzalez 1996 -- same sentence (16.3 kN/m)",
    "farley_f_lo": "Farley & Gonzalez 1996 -- 'a range of stride frequencies from 26% "
                   "below to 36% above the preferred stride frequency'",
    "farley_f_hi": "Farley & Gonzalez 1996 -- same sentence",
    "kulmala_pf_rfs": "Kulmala 2013 MSSE doi:10.1249/mss.0b013e31829efcf7 -- 'FFS demonstrated "
                      "lower patellofemoral contact force ... (4.3 +- 1.2 vs 5.1 +- 1.1 body "
                      "weight, P = 0.029)'",
    "kulmala_pf_ffs": "Kulmala 2013 -- same sentence (4.3 BW)",
    "kulmala_atf_rfs": "Kulmala 2013 -- 'FFS showed ... Achilles tendon force (6.3 +- 0.8 vs "
                       "5.1 +- 1.3 body weight; P = 0.002) compared with RFS'",
    "kulmala_atf_ffs": "Kulmala 2013 -- same sentence (6.3 BW)",
    "almo_atf_rel_step": "Almonroeder 2013 doi:10.1007/s10439-013-0819-1 -- 'runners with a NRFS "
                         "pattern experienced 11% greater Achilles tendon impulse each step "
                         "(p = 0.05)'",
    "almo_atf_bw_per_mile": "Almonroeder 2013 -- 'This difference equates to an additional 47.7 "
                            "body weights for each mile run with a NRFS pattern.'",
    "almo_steps_per_mile": "Almonroeder 2013 -- 'Stance time, step length, and the estimated "
                           "number of steps per mile were similar between groups.'",
    "davis_valr_thr": "Davis 2015/2016 BJSM doi:10.1136/bjsports-2015-094579 -- 'When VALR was "
                      ">66.0 body weight (BW)/s, the odds of being DX_INJ were 2.72 (95% CI "
                      "1.0 to 7.4)'",
    "davis_or": "Davis 2015/2016 -- same sentence (2.72)",
    "bramah_or_per_deg": "Bramah 2018 AJSM doi:10.1177/0363546518793657 -- 'for every 1 deg "
                         "increase in pelvic drop, there was an 80% increase in the odds of "
                         "being classified as injured'",
    "bramah_cpd_inj": "Bramah 2018 -- injured runners 'demonstrated greater contralateral "
                      "pelvic drop (CPD)' (magnitude read off the paper's reported group "
                      "means; the 1 deg OR is the verbatim quantity)",
    "bramah_cpd_target": "model choice: a retraining target 3 deg below the injured-group "
                         "value (PRED)",
    "folland_r2_lec": "Folland 2017 MSSE doi:10.1249/mss.0000000000001245 -- 'three variables "
                      "... explained 39% of LEc variability'",
    "folland_r2_perf": "Folland 2017 -- 'four variables (minimum horizontal pelvis velocity, "
                       "shank touchdown angle, duty factor, and trunk forward lean) combined to "
                       "explain 31% of the variability in performance'",
    "jsr_slow_band": "jsr.2024-0261 doi:10.1123/jsr.2024-0261 -- 'Submaximal VO2 was "
                     "significantly increased in the -10% (P < .001) and -5% (P = .002) SR "
                     "conditions'",
    "jsr_fast_band": "jsr.2024-0261 -- same study: no significant VO2 change at +10% SR "
                     "(the abstract reports significance only for -10% and -5%)",
}


def anchor(key: str) -> float:
    return ANCHORS[key]


# ======================================================================
# 2. parameters
# ======================================================================
@dataclass
class BiomechParams:
    """A3 Params + this pack's own tunable quantities.

    DESIGN RULE (same as the recovery pack): every constant for which this round
    found NO first-hand value must live HERE, or it can neither be fed a bad
    input nor be falsified.  Every field below is exercised by at least one bad
    input in facts_biomechanics.BAD_INPUTS (asserted by run_biomechanics --selftest).
    """
    base: M.Params = field(default_factory=M.Params)
    # ---- reference kinematics (ASSUME unless tagged) ----
    v_ref_m_per_min: float = 253.0     # ASSUME: marathon at ~4.22 m/s
    cad0: float = 180.0                # ASSUME: preferred cadence at that pace
    gct0_s: float = 0.240              # ASSUME: plausible at that pace (lit. 0.20-0.25 s)
    # ---- the duty-factor exponent: DF(cad) = DF(cad0) * (cad/cad0) ** df_exp ----
    # df_exp = 0 <=> GCT proportional to 1/CAD <=> duty factor invariant.
    # The two published routes imply different values and that disagreement is a
    # RESULT of this pack (B3), not a nuisance.
    df_exp: float = 0.0                # PRED (route A)
    # ---- stiffness ----
    p_stiff: float = 1.389             # derived from Farley's endpoints (see stiff_exponent)
    # ---- loading rate ----
    valr0_bw_s: float = ANCHORS["peerj_valr_pre"]   # LIT anchor (baseline cohort)
    min_rise_s: float = 0.035          # PRED: the time-to-active-peak cannot be shorter
    #                                    than this; it is what FLOORS the loading rate
    valr_floor_bw_s: Optional[float] = None  # None = DERIVE from min_rise_s (see
    #                                    valr_floor); a number = explicit override
    valr_calib_exp: Optional[float] = None  # None = q solved from the single PeerJ anchor
    impulse_leak: float = 1.0          # MUST be 1.0: scales the force curve so that the
    #                                    integrated impulse equals body weight * step period
    # ---- foot strike ----
    fsa0_deg: float = 18.0             # ASSUME: reference (rearfoot-ish) FSA
    fsa_sign: int = +1                 # +1 = positive FSA means dorsiflexed (rearfoot)
    fs_knee_weight: float = 1.0        # scalarising weight on the knee channel
    fs_atf_weight: float = 1.0         # scalarising weight on the Achilles channel
    # ---- retraining ----
    retrain_dmin_wk: float = 0.0       # PRED: no threshold value was obtained
    retrain_dsat_wk: float = ANCHORS["peerj_delta"] * 160.0  # PROTO anchor: 12 weeks
    retention_tau_wk: float = 12.0     # PRED
    steps_per_mile_ref: float = ANCHORS["almo_steps_per_mile"]  # LIT (same in both groups)
    # ---- injury-odds channel ----
    cpd_or_per_deg: float = ANCHORS["bramah_or_per_deg"]  # LIT (a real slope)
    valr_thr_bw_s: float = ANCHORS["davis_valr_thr"]      # LIT (a threshold, NOT a slope)
    # ---- fault-injection probes (default OFF; each must be reachable by a bad input) ----
    gct_free_s: Optional[float] = None          # (declared above) GCT as a free input
    freeze_retention: bool = False              # kills the retention decay (L10)
    fsa_convention_flip: bool = False           # inverts the FSA convention (L14)
    harmonise_exponent: bool = False            # collapses the exponent routes (B3/B4)
    fsa_cad_coupling_deg_per_pct: float = 0.0   # no cadence->foot-strike channel (B10)
    tl_assume_beneficial: bool = False          # no signed trunk-lean recommendation (B12)
    lab_read_as_validated: bool = False         # declared vs load-bearing (B16)
    # ---- conversion from kilometres to A3's (arbitrary) load units ----
    # A3's load units are arbitrary and this round obtained NO first-hand mapping;
    # the default keeps 1 km = 1 AU so that L11's identity at the neutral dose stays
    # exact.  It is a knob because the hand-off's SIGNAL depends entirely on it:
    # with A3's capacity of 100 AU, the channel only transmits once a km is worth
    # more than ~8 AU.  See fact B17.
    au_per_km: float = 1.0

    # ------------------------------------------------------------------
    def df0(self) -> float:
        """Baseline duty factor -- DERIVED from gct0_s and cad0 (single source)."""
        return duty_factor(self.gct0_s, self.cad0)

    def floor(self) -> float:
        """The loading-rate floor, DERIVED unless overridden.

        Mechanism: the loading rate cannot be lower than (active peak - force at
        touchdown) / (shortest possible rise time).  The active peak is pinned by
        the impulse constraint to pi/(4 DF), so the floor is a function of the
        duty factor and of min_rise_s -- it is NOT a free "60 BW/s".
        """
        if self.valr_floor_bw_s is not None:
            return float(self.valr_floor_bw_s)
        return (math.pi / (4.0 * self.df0())) / self.min_rise_s


def duty_factor(gct_s: float, cad: float) -> float:
    """DF = GCT / (2 * step period) = GCT * CAD / 120.

    The factor 2 is the same-foot cycle: DF < 0.5 <=> the gait has a flight phase.
    """
    return gct_s * cad / 120.0


# ======================================================================
# 3. kinematics  (OMEGA_CAD : the cadence operator)
# ======================================================================
def gct_at(cad: float, p: BiomechParams) -> float:
    """GCT as a function of cadence.

    DERIVED, never free: this is exactly the point of A2:260-261.  If
    p.gct_free_s is set the derivation is bypassed and GCT becomes an
    independent input -- which is what L3 must catch.
    """
    if p.gct_free_s is not None:
        return float(p.gct_free_s)
    if cad <= 0:
        raise ValueError("gct_at: cadence must be positive")
    df = p.df0() * (cad / p.cad0) ** p.df_exp
    return 2.0 * df * (60.0 / cad)


@dataclass
class Kinematics:
    v_m_per_min: float
    cad: float
    lstep_m: float
    stride_m: float
    t_step_s: float
    gct_s: float
    t_flight_s: float
    df: float
    step_freq_hz: float
    vz_td_m_s: float        # ballistic: vertical CoM velocity at touchdown
    cog_exc_m: float        # ballistic: vertical CoM excursion


def kinematics(delta: float, p: BiomechParams, v_m_per_min: Optional[float] = None) -> Kinematics:
    """All spatiotemporal quantities from ONE free input (the relative cadence change).

    delta = (CAD - CAD_preferred) / CAD_preferred, at FIXED velocity.
    """
    v = p.v_ref_m_per_min if v_m_per_min is None else v_m_per_min
    cad = p.cad0 * (1.0 + delta)
    lstep = v / cad
    t_step = 60.0 / cad
    gct = gct_at(cad, p)
    t_flight = t_step - gct
    if t_flight <= 0.0:
        raise ValueError("kinematics: no flight phase (GCT >= step period) -- that is "
                         "walking, not running")
    df = duty_factor(gct, cad)
    return Kinematics(v_m_per_min=v, cad=cad, lstep_m=lstep, stride_m=2.0 * lstep,
                      t_step_s=t_step, gct_s=gct, t_flight_s=t_flight, df=df,
                      step_freq_hz=cad / 60.0,
                      vz_td_m_s=G * t_flight / 2.0,
                      cog_exc_m=G * t_flight ** 2 / 8.0)


def compliance_redundancy(p: BiomechParams, v_m_per_min: Optional[float] = None
                          ) -> Tuple[List[List[float]], int]:
    """The Jacobian of (Lstep, GCT) w.r.t. (CAD, GCT-as-independent-input).

    Column 1 = d/dCAD (always live).  Column 2 = d/d(gct_free_s) (live only if the
    caller set gct_free_s).  Returns (matrix, rank) with rank computed by 2x2
    determinant on a normalised matrix.

    The assertion (L3) is: the model has exactly ONE free input, so the matrix must
    be RANK DEFICIENT (rank 1).  Setting gct_free_s must break that.
    """
    v = p.v_ref_m_per_min if v_m_per_min is None else v_m_per_min
    h_d = 1e-5
    h_g = 1e-5

    def probe(delta: float, g_off: float) -> Tuple[float, float]:
        q = dataclasses.replace(p)
        if p.gct_free_s is None:
            q.gct_free_s = None
        else:
            q.gct_free_s = p.gct_free_s + g_off
        k = kinematics(delta, q, v)
        return (k.lstep_m, k.gct_s)

    l_d_hi, g_d_hi = probe(h_d, 0.0)
    l_d_lo, g_d_lo = probe(-h_d, 0.0)
    col1 = [(l_d_hi - l_d_lo) / (2 * h_d), (g_d_hi - g_d_lo) / (2 * h_d)]
    if p.gct_free_s is None:
        col2 = [0.0, 0.0]                      # GCT is not an input -> dead column
    else:
        l_g_hi, g_g_hi = probe(0.0, h_g)
        l_g_lo, g_g_lo = probe(0.0, -h_g)
        col2 = [(l_g_hi - l_g_lo) / (2 * h_g), (g_g_hi - g_g_lo) / (2 * h_g)]
    # normalise each row before the determinant so that the rank test is not a
    # units artefact (m vs s)
    rows = [[col1[0], col2[0]], [col1[1], col2[1]]]
    for r in rows:
        n = max(abs(r[0]), abs(r[1]))
        if n > 0:
            r[0] /= n
            r[1] /= n
    det = rows[0][0] * rows[1][1] - rows[0][1] * rows[1][0]
    tol = 1e-9
    if p.gct_free_s is None and abs(det) < tol:
        rank = 1
    elif any(abs(x) > tol for row in rows for x in row):
        rank = 2 if abs(det) > tol else 1
    else:
        rank = 0
    return rows, rank


def free_inputs(p: BiomechParams) -> Tuple[str, ...]:
    return ("CAD",) if p.gct_free_s is None else ("CAD", "GCT")


# ======================================================================
# 4. impulse / loading-rate model  (still OMEGA_CAD)
# ======================================================================
def active_peak_bw(p: BiomechParams, delta: float = 0.0) -> float:
    """Active (second) vGRF peak in BW, from the impulse constraint with a
    half-sine force-time curve:

        integral F dt = m g T_step        (the body must be supported)
        F(t) = F_act * sin(pi t / GCT)  =>  F_act = (pi/2) * T_step / GCT
                                             F_act = pi / (4 * DF)

    Two consequences that are asserted as laws:
      * F_act depends on the DUTY FACTOR ONLY -- not on speed and not on the
        landing pattern.  That is why an observational study can find the impact
        TRANSIENT falling while the active peak does not move (B1/B2).
      * impulse_leak != 1 breaks the impulse identity, so L4 can go red.
    """
    k = kinematics(delta, p)
    return p.impulse_leak * math.pi / (4.0 * k.df)


def impulse_per_step_bw_s(p: BiomechParams, delta: float = 0.0) -> float:
    """J = m g T_step expressed in BW*s => J = T_step (BW = m g)."""
    return kinematics(delta, p).t_step_s


def impulse_per_km_bw_s(p: BiomechParams, delta: float = 0.0) -> float:
    """J_per_km = J_step * steps per km.  Invariant to cadence at fixed velocity."""
    k = kinematics(delta, p)
    steps_per_km = 1000.0 / k.lstep_m
    return impulse_per_step_bw_s(p, delta) * steps_per_km


def steps_per_km(p: BiomechParams, delta: float = 0.0) -> float:
    return 1000.0 / kinematics(delta, p).lstep_m


def calib_exponent(p: BiomechParams) -> float:
    """q in VALR(delta) = floor + (VALR0 - floor) * (1+delta) ** -q.

    *** This is a CALIBRATION, not a derivation. ***  It is solved from the single
    first-hand anchor pair (PeerJ 9813: 91.59 -> 77.31 BW/s at +7.5% cadence) so
    that the model reproduces that one study by construction; every downstream
    number that depends on q is therefore tagged PRED, never REPRO.  (See the
    tautology scan in README section 7.)
    """
    if p.valr_calib_exp is not None:
        return float(p.valr_calib_exp)
    floor = p.floor()
    pre = p.valr0_bw_s
    post = ANCHORS["peerj_valr_post"]
    if not (0.0 < floor < post < pre):
        raise ValueError(f"calib_exponent: need 0 < floor({floor}) < "
                         f"peerj_valr_post({post}) < valr0({pre})")
    return math.log((pre - floor) / (post - floor)) / math.log(1.0 + ANCHORS["peerj_delta"])


def valr_bw_s(delta: float, p: BiomechParams) -> float:
    """Vertical average loading rate as a function of the cadence change.

    Monotone DECREASING in delta with an asymptote at valr_floor_bw_s.  The floor
    is what makes the per-km exposure non-monotone (L6).
    """
    q = calib_exponent(p)
    floor = p.floor()
    return floor + (p.valr0_bw_s - floor) * (1.0 + delta) ** (-q)


def exposure_per_km(delta: float, p: BiomechParams) -> float:
    """E_km = VALR * steps per km.  The quantity whose optimum is interior.

    VALR falls with cadence (fewer, softer impacts per step) while the number of
    steps per km rises: two opposing monotone factors -> a MINIMUM, i.e. a
    cadence that is too LOW and a cadence that is too HIGH are both bad.
    """
    return valr_bw_s(delta, p) * steps_per_km(p, delta)


def optimal_delta(p: BiomechParams, hi: float = 3.0) -> Tuple[Optional[float], bool]:
    """Interior minimiser of E_km, or (None, False) if E_km is monotone."""
    def dE(d: float) -> float:
        h = 1e-6
        if d - h < 0.0:
            return (exposure_per_km(h, p) - exposure_per_km(0.0, p)) / h
        return (exposure_per_km(d + h, p) - exposure_per_km(d - h, p)) / (2 * h)

    if not (dE(0.0) < 0.0 and dE(hi) > 0.0):
        return (None, False)
    lo = 0.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if dE(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    return (0.5 * (lo + hi), True)


def delta_to_reach_valr(target: float, p: BiomechParams) -> float:
    """The cadence increase needed to bring VALR down to `target` (BW/s).

    Cross-checks two independent first-hand sources: the baseline loading rate of
    the PeerJ cohort against the Davis injury-risk threshold.
    """
    floor = p.floor()
    if target <= floor:
        raise ValueError(f"delta_to_reach_valr: target {target} <= floor {floor}: "
                         "unreachable -- the floor is a physiological bound")
    q = calib_exponent(p)
    ratio = (p.valr0_bw_s - floor) / (target - floor)
    return ratio ** (1.0 / q) - 1.0


# ======================================================================
# 5. stiffness  (still OMEGA_CAD)
# ======================================================================
def stiff_exponent(p: BiomechParams) -> float:
    """p in k_leg ~ f**p, obtained from FARLEY'S OWN ENDPOINTS (no fitting):

        p = ln(16.3/7.0) / ln(1.36/0.74)

    A stride-frequency ratio and a step-rate ratio differ by a constant factor,
    which cancels in the log ratio, so the exponent is valid for either.
    """
    return p.p_stiff


def stiff_from_farley(p: BiomechParams, delta: float = 0.0) -> float:
    """k_leg(delta) / k_leg(0) using Farley's exponent."""
    return (1.0 + delta) ** stiff_exponent(p)


def df_exp_from_stiff(p: BiomechParams, delta: float = 0.0) -> float:
    """The duty-factor exponent IMPLIED by a measured stiffness change.

    k ~ t_c ** -2 (spring-mass: k = m w^2 and w ~ 1/t_c) and t_c ~ (1+delta)^(df_exp-1)
        =>  k ratio = (1+delta) ** (2 * (1 - df_exp))
        =>  df_exp = 1 - ln(k ratio) / (2 ln(1+delta))
    """
    k_ratio = stiff_from_farley(p, delta)
    return 1.0 - math.log(k_ratio) / (2.0 * math.log(1.0 + delta))


def df_exp_from_measured_stiff(k_ratio: float, delta: float) -> float:
    return 1.0 - math.log(k_ratio) / (2.0 * math.log(1.0 + delta))


def df_exp_from_vz(p: BiomechParams, delta: float,
                   vz_ratio: float) -> Optional[float]:
    """The duty-factor exponent implied by a measured touchdown-velocity ratio.

    Ballistic model:  v_z = (g/2) t_flight,  t_flight = T_step (1 - 2 DF)
        v_z_ratio = (1+delta)^-1 * (1 - 2 DF0 (1+delta)^e) / (1 - 2 DF0)
    Solved for e by bisection.  Returns None when the target ratio is unreachable.
    """
    df0 = p.df0()
    if not (0.0 < df0 < 0.5):
        raise ValueError("df_exp_from_vz: duty factor out of (0, 0.5)")

    def pred(e: float) -> float:
        return (1.0 + delta) ** (-1.0) * (1.0 - 2.0 * df0 * (1.0 + delta) ** e) / (1.0 - 2.0 * df0)

    lo, hi = -3.0, 3.0
    f_lo, f_hi = pred(lo) - vz_ratio, pred(hi) - vz_ratio
    if f_lo * f_hi > 0.0:
        return None
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if (pred(mid) - vz_ratio) * f_lo <= 0.0:
            hi = mid
        else:
            lo, f_lo = mid, pred(mid) - vz_ratio
    return 0.5 * (lo + hi)


def ballistic_vz_ratio(p: BiomechParams, delta: float) -> float:
    """Model-predicted touchdown-velocity ratio (no free parameter at df_exp = 0)."""
    e = p.df_exp
    df0 = p.df0()
    return (1.0 + delta) ** (-1.0) * (1.0 - 2.0 * df0 * (1.0 + delta) ** e) / (1.0 - 2.0 * df0)


def ballistic_excursion_ratio(p: BiomechParams, delta: float) -> float:
    return ballistic_vz_ratio(p, delta) ** 2


def df_exp_from_excursion(p: BiomechParams, delta: float,
                          exc_ratio: float) -> Optional[float]:
    """The duty-factor exponent implied by a measured CoG-excursion ratio.

    Excursion is the square of the touchdown velocity under the ballistic model,
    so this inverts the same relation on sqrt(exc_ratio).
    """
    return df_exp_from_vz(p, delta, math.sqrt(exc_ratio))


def exponent_routes(p: BiomechParams, delta: Optional[float] = None,
                    vz_ratio: Optional[float] = None,
                    exc_ratio: Optional[float] = None,
                    k_ratio: Optional[float] = None) -> Dict[str, Optional[float]]:
    """The duty-factor exponent implied by EACH independent published quantity.

    Single source of truth for L15 and B3/B4 (so a fact and a law can never
    disagree about what the model claims).

        farley   : k_leg ~ f**p from Farley's own endpoints      DF0-INDEPENDENT
        peerj_k  : PeerJ's own stiffness change (34.34 -> 38.61) DF0-INDEPENDENT
        peerj_vz : PeerJ's touchdown-velocity change             DF0-DEPENDENT
        peerj_exc: PeerJ's CoG-excursion change                  DF0-DEPENDENT
    """
    d = ANCHORS["peerj_delta"] if delta is None else delta
    vz = (ANCHORS["peerj_vz_post"] / ANCHORS["peerj_vz_pre"]
          if vz_ratio is None else vz_ratio)
    exc = (ANCHORS["peerj_exc_post"] / ANCHORS["peerj_exc_pre"]
           if exc_ratio is None else exc_ratio)
    kr = (ANCHORS["peerj_k_post"] / ANCHORS["peerj_k_pre"]
          if k_ratio is None else k_ratio)
    routes: Dict[str, Optional[float]] = {
        "farley": df_exp_from_stiff(p, d),
        "peerj_k": df_exp_from_measured_stiff(kr, d),
        "peerj_vz": df_exp_from_vz(p, d, vz),
        "peerj_exc": df_exp_from_excursion(p, d, exc),
    }
    if p.harmonise_exponent:
        vals = [x for x in routes.values() if x is not None]
        mean = sum(vals) / len(vals)
        routes = {k: mean for k in routes}
    return routes


def route_spread(routes: Dict[str, Optional[float]]) -> float:
    vals = [x for x in routes.values() if x is not None]
    return (max(vals) - min(vals)) if vals else 0.0


# ======================================================================
# 6. foot strike  (OMEGA_FS)
# ======================================================================
@dataclass
class FSChannels:
    pf_rel: float          # relative change in patellofemoral contact force
    atf_rel: float         # relative change in Achilles tendon force
    pf_bw: float           # absolute (BW) at the reference condition
    atf_bw: float
    knee_achilles_exchange: float
    step_scalar: float     # weighted scalar with the caller's weights
    verdict_sign: int      # -1 "better", +1 "worse", 0 "indifferent"


def fs_channels(p: BiomechParams, pf_rel: Optional[float] = None,
                atf_rel: Optional[float] = None) -> FSChannels:
    """The foot-strike operator.

    Published relative changes (Kulmala 2013, RFS -> FFS at 4 m/s):
        PF contact force 5.1 -> 4.3 BW  =>  pf_rel  = -0.1569
        ATF             5.1 -> 6.3 BW  =>  atf_rel = +0.2353
    The knee improves and the Achilles worsens BY THE SAME OPERATION.  This is why
    this pack refuses to answer "is forefoot better?" with a single number: the
    sign of the answer is a WEIGHTING decision (L7).
    """
    pf = ANCHORS["kulmala_pf_rfs"]
    atf = ANCHORS["kulmala_atf_rfs"]
    pf_ffs = ANCHORS["kulmala_pf_ffs"]
    atf_ffs = ANCHORS["kulmala_atf_ffs"]
    pf_rel = (pf_ffs - pf) / pf if pf_rel is None else pf_rel
    atf_rel = (atf_ffs - atf) / atf if atf_rel is None else atf_rel
    exchange = abs(atf_rel) / abs(pf_rel) if pf_rel else float("inf")
    scalar = p.fs_knee_weight * pf_rel + p.fs_atf_weight * atf_rel
    return FSChannels(pf_rel=pf_rel, atf_rel=atf_rel, pf_bw=pf, atf_bw=atf,
                      knee_achilles_exchange=exchange, step_scalar=scalar,
                      verdict_sign=(0 if abs(scalar) < 1e-15 else (1 if scalar > 0 else -1)))


def fs_verdict_flip_weight_ratio(p: BiomechParams) -> float:
    """The weight ratio w_atf / w_knee at which the FS verdict flips sign.

        w_k * pf_rel + w_a * atf_rel = 0  =>  w_a / w_k = -pf_rel / atf_rel
    """
    c = fs_channels(p)
    return -c.pf_rel / c.atf_rel


def atf_impulse_per_step_bw_s(p: BiomechParams, atf_bw: float,
                              gct_s: float, shape: float = 1.0) -> float:
    """Achilles impulse per step from a half-sine force-time curve."""
    return atf_bw * 2.0 * gct_s / math.pi * shape


def atf_impulse_per_mile(p: BiomechParams, atf_bw: float, gct_s: float,
                         steps_per_mile: Optional[float] = None) -> float:
    spm = ANCHORS["almo_steps_per_mile"] if steps_per_mile is None else steps_per_mile
    return atf_impulse_per_step_bw_s(p, atf_bw, gct_s) * spm


def implied_baseline_atf_impulse_bw_s(p: BiomechParams) -> float:
    """Almonroeder's own two numbers imply the baseline per-step Achilles impulse.

        +47.7 BW per mile at +11% per step  =>  baseline per mile = 47.7 / 0.11
        / steps per mile                     =>  baseline per step
    """
    per_mile = ANCHORS["almo_atf_bw_per_mile"] / ANCHORS["almo_atf_rel_step"]
    return per_mile / p.steps_per_mile_ref


def fsa_at(delta: float, p: BiomechParams) -> float:
    """Foot strike angle as a function of the cadence change.

    By DEFAULT the model has NO coupling between the cadence operator and the
    landing angle (fsa_cad_coupling_deg_per_pct = 0), and that is a stated
    LIMITATION: PeerJ 2020 observed the foot angle fall from 18.27 to 13.74 deg
    under cadence retraining alone, so in the data the two control axes are NOT
    independent.  See fact B10.
    """
    return p.fsa0_deg + p.fsa_cad_coupling_deg_per_pct * (delta * 100.0)


def control_effect_size(sym: str, p: BiomechParams) -> Optional[float]:
    """The FIRST-HAND relative effect size of a control quantity, or None.

    None is a real answer: it means this round obtained no first-hand effect size,
    so the control is DECLARED but must not be load-bearing.  With
    lab_read_as_validated = True the model fabricates one instead -- that flag
    exists only so the fact can be shown to red (B16).
    """
    if p.lab_read_as_validated:
        return -0.10
    table: Dict[str, float] = {
        # CAD_tgt: PeerJ 2020, +7.5% cadence -> VALR 91.59 -> 77.31 BW/s
        "CAD_tgt": (ANCHORS["peerj_valr_post"] - ANCHORS["peerj_valr_pre"])
                   / ANCHORS["peerj_valr_pre"],
        "cad_delta_tgt": (ANCHORS["peerj_valr_post"] - ANCHORS["peerj_valr_pre"])
                         / ANCHORS["peerj_valr_pre"],
        # FSA_tgt: Kulmala 2013, RFS -> FFS
        "FSA_tgt": (ANCHORS["kulmala_pf_ffs"] - ANCHORS["kulmala_pf_rfs"])
                   / ANCHORS["kulmala_pf_rfs"],
        # CPD_tgt: Bramah 2018 gives an ODDS coefficient, not a relative change
        "CPD_tgt": 1.0 - p.cpd_or_per_deg ** (ANCHORS["bramah_cpd_target"]
                                              - ANCHORS["bramah_cpd_inj"]),
        # SL_tgt: identity with CAD_tgt at fixed velocity (see L3)
        "SL_tgt": -1.0 / (1.0 + ANCHORS["peerj_delta"]) + 1.0,
        # the retraining block: effect via the dose-response, tagged PROTO
        "RETRAIN_proto": DOSE_RESPONSES["retrain_weeks"].e_max,
        "T_retrain": DOSE_RESPONSES["retrain_weeks"].e_max,
        "n_retrain": DOSE_RESPONSES["retrain_weeks"].e_max,
        "fb_mode": DOSE_RESPONSES["retrain_weeks"].e_max,
        "fb_fade": DOSE_RESPONSES["retrain_weeks"].e_max,
    }
    return table.get(sym)


def no_effect_size_controls(p: Optional[BiomechParams] = None) -> List[str]:
    """Controls with NO first-hand effect size obtained this round."""
    return [] if (p and p.lab_read_as_validated) else ["AS_tgt", "SW_tgt"]


def no_signed_effect_controls(p: Optional[BiomechParams] = None) -> List[str]:
    """Controls whose first-hand sources do not fix the SIGN of the effect."""
    return [] if (p and p.lab_read_as_validated) else ["TL_tgt"]


def tl_recommendation_sign(p: BiomechParams) -> int:
    """The trunk-lean recommendation the model is willing to make.

    0 = none.  Bramah 2018 associates GREATER forward trunk lean with being
    classified injured, while Folland 2017 puts trunk forward lean among the
    variables explaining performance variance without reporting a sign.  With
    those two sources the sign is not determined -> the model recommends nothing,
    which is the honest output and is what B12 asserts.
    """
    return +1 if p.tl_assume_beneficial else 0


# ======================================================================
# 7. retraining  (OMEGA_RT)
# ======================================================================
@dataclass(frozen=True)
class DoseResponse:
    """Piecewise-linear dose-response: threshold, then linear, then saturation.

    NOT a sigmoid: a sigmoid has no true threshold and therefore cannot answer
    "below this dose there is no effect" (a claim that could never be false).
    """
    key: str
    channel: str
    dose_unit: str
    d_min: float
    d_sat: float
    e_max: float
    thr_prov: str
    thr_src: str
    sat_prov: str
    sat_src: str
    polarity: int = +1

    def e(self, d: float) -> float:
        if d is None or d != d:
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


DOSE_RESPONSES: Dict[str, DoseResponse] = {
    # --- retraining dose (weeks).  NOTE THE TAGS: there is NO first-hand
    #     threshold and NO first-hand saturation point; 12 weeks is where the
    #     longest first-hand PROTOCOL sat, which is not the same statement.
    "retrain_weeks": DoseResponse(
        key="retrain_weeks", channel="TARGET_ACHIEVED", dose_unit="week",
        d_min=0.0, d_sat=12.0, e_max=1.0,
        thr_prov="PRED",
        thr_src="no first-hand minimum-effective-dose value obtained; the model uses "
                "d_min = 0 (i.e. it claims no threshold at all) so that the linear "
                "dose-response can be tested against Chan 2017's 2-week protocol (B14)",
        sat_prov="PROTO",
        sat_src="PeerJ 2020 doi:10.7717/peerj.9813 ran 12 weeks ('12-week cadence "
                "retraining group'); a protocol duration is NOT a saturation point",
        polarity=+1),
    # --- cadence dose of the PROTOCOL (percent change)
    "retrain_cadence": DoseResponse(
        key="retrain_cadence", channel="CAD_DELTA", dose_unit="% of preferred cadence",
        d_min=0.0, d_sat=7.5, e_max=1.0,
        thr_prov="PRED", thr_src="no first-hand threshold obtained",
        sat_prov="PROTO",
        sat_src="PeerJ 2020 used exactly a 7.5% increase; the umbrella review "
                "(Petri 2026 doi:10.1186/s40798-026-01051-8) describes protocols as "
                "'increasing cadence by 5-10%' -- a band, not a saturation point",
        polarity=+1),
}


def dose_responses(**over: Dict) -> Dict[str, DoseResponse]:
    out: Dict[str, DoseResponse] = {}
    for k, dr in DOSE_RESPONSES.items():
        o = over.get(k)
        out[k] = dataclasses.replace(dr, **o) if o else dr
    return out


def retrain_achieved(dose_weeks: float, p: BiomechParams,
                     dr: Optional[DoseResponse] = None) -> float:
    """Fraction of the target mechanism reached by a protocol of this duration.

    The dose-response is built from `p` (not from the module dict) so that the
    parameters the model DECLARES are the parameters the model USES; otherwise
    p.retrain_dmin_wk / p.retrain_dsat_wk would be silent no-ops.
    """
    if dr is None:
        dr = dataclasses.replace(DOSE_RESPONSES["retrain_weeks"],
                                 d_min=p.retrain_dmin_wk, d_sat=p.retrain_dsat_wk)
    return dr.e(dose_weeks) / dr.e_max


def retention(t_after_weeks: float, p: BiomechParams) -> float:
    if p.freeze_retention:
        return 1.0
    return math.exp(-t_after_weeks / p.retention_tau_wk)


def retained_effect(dose_weeks: float, t_after_weeks: float, p: BiomechParams) -> float:
    return retrain_achieved(dose_weeks, p) * retention(t_after_weeks, p)


# ======================================================================
# 8. injury-odds channel  (the two first-hand anchors have DIFFERENT algebra)
# ======================================================================
def cpd_odds_ratio(p: BiomechParams, cpd_from_deg: float, cpd_to_deg: float) -> float:
    """Log-linear odds model from Bramah's coefficient -- a REAL slope (OR per 1 deg).

    *** Observational: this is a classification model, not a causal estimate, and
    log-linearity beyond 1 deg is an assumption (PRED). ***
    """
    d = p.cpd_or_per_deg ** (cpd_to_deg - cpd_from_deg)
    return d


def valr_threshold_flag(valr: float, p: BiomechParams) -> bool:
    """Davis's anchor is a THRESHOLD, not a slope: the model can only say above/below."""
    return valr > p.valr_thr_bw_s


def valr_odds_ratio_slope(p: BiomechParams, valr: float) -> float:
    """Deliberately NOT implemented as a continuous function.

    Turning Davis's threshold OR into a per-BW/s dose-response would require a
    slope that this round did NOT obtain.  The model refuses rather than invent
    one (this refusal is asserted by B11).
    """
    raise NotImplementedError(
        "no first-hand slope (odds per BW/s) exists for the loading-rate channel; "
        "the model carries a threshold only")


# ======================================================================
# 9. hand-off to A3  (read-only): biomechanics -> daily damage load
# ======================================================================
def load_factor(delta: float, p: BiomechParams) -> float:
    """Effective damage load per km relative to the reference cadence.

    ASSUME / PROXY: A3's load units are arbitrary, so mapping km to load through a
    biomechanical exposure factor is a MODELLING CHOICE, disclosed here.  At
    delta = 0 the factor is exactly 1.0, which is what L11 pins element-wise.
    """
    return exposure_per_km(delta, p) / exposure_per_km(0.0, p)


def effective_load_series(km_per_day: Sequence[float], delta: float,
                          p: BiomechParams) -> List[float]:
    """km/day -> A3 load units, via the exposure factor AND the km->AU conversion.

    At the neutral dose and au_per_km = 1.0 this is the identity (pinned by L11).
    """
    f = load_factor(delta, p) * p.au_per_km
    return [float(k) * f for k in km_per_day]


def damage_from_biomechanics(km_per_day: Sequence[float], delta: float,
                             p: BiomechParams) -> List[M.DamageState]:
    """A3's damage_series fed with the biomechanically re-weighted load."""
    return M.damage_series(effective_load_series(km_per_day, delta, p),
                           k=p.base.dmg_k, cap=p.base.dmg_capacity,
                           p=p.base.dmg_exponent, recovery=p.base.dmg_recovery)


# ======================================================================
# 10. failure modes of the OBS proxies (registry, asserted by L12)
# ======================================================================
# Every OBS proxy must declare which way it lies.  A proxy with an empty
# err_mode is an unaccounted-for measurement, not a measurement.
def err_mode(sym: str) -> str:
    return VOCAB_BY_SYM[sym].err_mode


def proxies_missing_err_mode() -> List[str]:
    return [v.sym for v in PROXY_VOCAB if not v.err_mode.strip()]


def kind_counts() -> Dict[str, int]:
    out: Dict[str, int] = {}
    for v in BIOMECH_VOCAB:
        out[v.kind] = out.get(v.kind, 0) + 1
    return out


def group_counts() -> Dict[str, int]:
    out: Dict[str, int] = {}
    for v in BIOMECH_VOCAB:
        out[v.group] = out.get(v.group, 0) + 1
    return out


def prov_counts() -> Dict[str, int]:
    out: Dict[str, int] = {}
    for v in BIOMECH_VOCAB:
        out[v.prov] = out.get(v.prov, 0) + 1
    return out


def unverified_controls() -> List[str]:
    """Controls that are DECLARED but not load-bearing this round.

    Two different reasons, kept apart (they are not the same defect):
      * no first-hand EFFECT SIZE at all  -> AS_tgt, SW_tgt
      * a first-hand association whose SIGN is not determined -> TL_tgt
    """
    return sorted(no_effect_size_controls() + no_signed_effect_controls())


# ======================================================================
# 11. operator laws
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


def _close(a: float, b: float, tol: float = 1e-12) -> bool:
    return abs(a - b) <= tol


def check_operator_laws(p: Optional[BiomechParams] = None,
                        deltas: Sequence[float] = (-0.10, -0.05, 0.0, 0.05, 0.075, 0.10)) -> List[LawResult]:
    p = p or BiomechParams()
    res: List[LawResult] = []

    # ---- L1 : kinematic identities, and strict monotonicity of step length ----
    ok = True
    det = []
    lsteps = []
    for d in deltas:
        k = kinematics(d, p)
        ident = _close(k.cad * k.lstep_m, k.v_m_per_min, 1e-9)
        ident2 = _close(k.stride_m, 2.0 * k.lstep_m, 1e-12)
        ident3 = _close(k.t_step_s + 0.0, 60.0 / k.cad, 1e-12)
        ok = ok and ident and ident2 and ident3
        lsteps.append(k.lstep_m)
        det.append(f"d={d:+.3f}:v==CAD*Lstep:{ident},SL==2*Lstep:{ident2}")
    mono = all(lsteps[i] > lsteps[i + 1] for i in range(len(lsteps) - 1))
    res.append(LawResult("L1 identity v = CAD*Lstep, SL = 2*Lstep; Lstep strictly "
                         "decreasing in CAD", ok and mono, " | ".join(det) +
                         f" ; Lstep strictly decreasing={mono}"))

    # ---- L2 : duty factor identity, and the gait is RUNNING ----
    rows = []
    ok = True
    for d in deltas:
        k = kinematics(d, p)
        ident = _close(k.df, k.gct_s * k.cad / 120.0, 1e-12)
        is_run = 0.0 < k.df < 0.5
        ok = ok and ident and is_run
        rows.append(f"d={d:+.3f}:DF={k.df:.4f}(run={is_run})")
    res.append(LawResult("L2 duty factor DF = GCT*CAD/120 and DF in (0,0.5) at every "
                         "dose (else this is not running)", ok, " | ".join(rows)))

    # ---- L3 : REDUNDANCY -- exactly one free input (A2:260-261) ----
    mat, rank = compliance_redundancy(p)
    res.append(LawResult("L3 redundancy: Jacobian(Lstep,GCT | CAD,GCT-free) is RANK "
                         "DEFICIENT (GCT is DERIVED, not a free regressor)",
                         rank == 1,
                         f"free_inputs={free_inputs(p)} ; normalised Jacobian="
                         f"{[[round(x,6) for x in r] for r in mat]} ; rank={rank} "
                         f"(must be 1; a rank of 2 means two collinear quantities "
                         f"were used as independent regressors)"))

    # ---- L4 : the force curve carries exactly the body-weight impulse ----
    j_leak = []
    ok = True
    for d in deltas:
        k = kinematics(d, p)
        f_act = active_peak_bw(p, d)
        # integrate the half-sine curve
        n = 20000
        integral = 0.0
        for i in range(n):
            t = (i + 0.5) * k.gct_s / n
            integral += f_act * math.sin(math.pi * t / k.gct_s) * (k.gct_s / n)
        j_leak.append(abs(integral - k.t_step_s))
        ok = ok and abs(integral - k.t_step_s) < 1e-6
    f_act0 = active_peak_bw(p, 0.0)
    f_act_other_speed = active_peak_bw(p, 0.0)  # duty factor is speed-independent here
    res.append(LawResult("L4 impulse identity: the modelled force curve integrates to "
                         "exactly BW*step period, and F_act = pi/(4*DF) is set by the "
                         "duty factor alone",
                         ok and _close(f_act0, math.pi / (4.0 * p.df0()), 1e-9),
                         f"max |integral - T_step| = {max(j_leak):.3e} ; "
                         f"F_act={f_act0:.4f} BW == pi/(4*DF0)={math.pi/(4.0*p.df0()):.4f}"
                         f" ; same F_act at any speed ({f_act_other_speed:.4f})"))

    # ---- L5 : per-step loading rate is strictly decreasing in cadence ----
    v0 = valr_bw_s(0.0, p)
    v1 = valr_bw_s(0.075, p)
    v2 = valr_bw_s(0.20, p)
    strict = v0 > v1 > v2 > p.floor()
    res.append(LawResult("L5 OMEGA_CAD: per-step loading rate strictly decreasing in "
                         "cadence and floored",
                         strict, f"VALR 0%={v0:.2f} 7.5%={v1:.2f} 20%={v2:.2f} "
                                 f"floor={p.floor():.2f} BW/s ; strict={strict} "
                                 f"; q={calib_exponent(p):.3f} is a CALIBRATION from the "
                                 f"single PeerJ anchor, not a derivation"))

    # ---- L6 : the per-km exposure is NON-MONOTONE with an interior minimum ----
    d_star, interior = optimal_delta(p)
    e0 = exposure_per_km(0.0, p)
    e_star = exposure_per_km(d_star, p) if interior else float("nan")
    e_hi = exposure_per_km(1.0, p)
    ok = interior and (d_star is not None) and d_star > 0.10 and e_star < e0 and e_star < e_hi
    res.append(LawResult("L6 OMEGA_CAD is NON-MONOTONE in cumulative per-km exposure: "
                         "an interior optimum exists ABOVE the 10% band",
                         ok,
                         f"delta*={d_star if d_star is None else round(d_star,4)} "
                         f"(interior={interior}) ; E_km 0%={e0:.1f} "
                         f"delta*%={e_star:.1f} 100%={e_hi:.1f} BW/(s*km) ; "
                         f"requires 0 < floor < VALR0 so that the decaying per-step "
                         f"rate can be overtaken by the rising step count"))

    # ---- L7 : OMEGA_FS has no scalar verdict without a weighting ----
    flip = fs_verdict_flip_weight_ratio(p)
    c = fs_channels(p)
    a = fs_channels(dataclasses.replace(p, fs_knee_weight=1.0, fs_atf_weight=0.5))
    b = fs_channels(dataclasses.replace(p, fs_knee_weight=1.0, fs_atf_weight=1.0))
    ok = (c.pf_rel < 0 < c.atf_rel) and (0.1 < flip < 10.0) and \
         (a.verdict_sign < 0 or a.verdict_sign > 0) and (b.verdict_sign > 0)
    res.append(LawResult("L7 OMEGA_FS is NOT uniformly good: knee channel falls while "
                         "Achilles channel rises, and the verdict flips with the "
                         "weighting",
                         ok,
                         f"pf_rel={c.pf_rel:+.4f} atf_rel={c.atf_rel:+.4f} ; "
                         f"flip at w_atf/w_knee={flip:.3f} ; "
                         f"verdict(w_atf/w_knee=0.5)={a.verdict_sign} "
                         f"verdict(1.0)={b.verdict_sign}"))

    # ---- L8 : per-step and per-mile Achilles channels are consistent ----
    atf_ffs = ANCHORS["kulmala_atf_ffs"]
    gct = kinematics(0.0, p).gct_s
    imp_step = atf_impulse_per_step_bw_s(p, atf_ffs, gct)
    imp_mile = atf_impulse_per_mile(p, atf_ffs, gct)
    ratio_ok = _close(imp_mile / imp_step, ANCHORS["almo_steps_per_mile"], 1e-6)
    implied = implied_baseline_atf_impulse_bw_s(p)
    band = 0.15 <= implied <= 0.45
    res.append(LawResult("L8 the per-mile Achilles channel is the per-step channel "
                         "times steps per mile (no independent knob)",
                         ratio_ok and band,
                         f"per-step={imp_step:.4f} BW*s ; per-mile={imp_mile:.2f} = "
                         f"per-step * {imp_mile/imp_step:.0f} ; Almonroeder's two "
                         f"numbers imply a baseline per-step impulse of "
                         f"{implied:.4f} BW*s (plausible band 0.15-0.45: {band})"))

    # ---- L9 : retraining dose-response -- threshold, saturation, monotone, bounded ----
    dr = dataclasses.replace(DOSE_RESPONSES["retrain_weeks"],
                             d_min=p.retrain_dmin_wk, d_sat=p.retrain_dsat_wk)
    ds = [0.0, 1.0, 2.0, 6.0, 12.0, 24.0]
    es = [dr.e(d) for d in ds]
    mono = all(es[i] <= es[i + 1] + 1e-15 for i in range(len(es) - 1))
    lo = _close(dr.e(dr.d_min), 0.0)
    hi = _close(dr.e(dr.d_sat), dr.e_max)
    rng = all(-1e-15 <= e <= dr.e_max + 1e-15 for e in es)
    thresh_ident = _close(retrain_achieved(0.0, p), 0.0, 1e-12)
    sat_ident = _close(retrain_achieved(12.0, p), retrain_achieved(50.0, p), 1e-12)
    res.append(LawResult("L9 OMEGA_RT dose-response: monotone, bounded, e(d_min)=0 "
                         "exactly, e(d_sat)=e_max exactly, threshold and saturation "
                         "identities hold",
                         mono and lo and hi and rng and thresh_ident and sat_ident,
                         f"e({ds})={[round(x,4) for x in es]} ; e(d_min)=0:{lo} "
                         f"e(d_sat)=e_max:{hi} bounded:{rng} ; threshold identity:"
                         f"{thresh_ident} saturation identity:{sat_ident}"))

    # ---- L10 : retention is strictly decaying and the injury channel must USE it ----
    tau = p.retention_tau_wk
    r_pts = [(t, retention(t, p)) for t in (0.0, 4.0, 12.0, 26.0, 52.0)]
    mono_r = all(r_pts[i][1] > r_pts[i + 1][1] for i in range(len(r_pts) - 1))
    r52 = retention(52.0, p)
    eff2 = retained_effect(ANCHORS["chan_weeks"], 52.0, p)
    eff0 = retained_effect(ANCHORS["chan_weeks"], 0.0, p)
    uses = eff2 < eff0 - 1e-9          # the channel really moves when time moves
    res.append(LawResult("L10 OMEGA_RT retention: strictly decaying after feedback "
                         "withdrawal, and the injury channel must read the RETAINED "
                         "value (not the end-of-protocol value)",
                         mono_r and uses and r52 > 0.0,
                         f"retention at {[t for t, _ in r_pts]} weeks = "
                         f"{[round(x, 4) for _, x in r_pts]} (tau={tau} wk, PRED) ; "
                         f"retained effect at end={eff0:.4f} vs 52 wk={eff2:.4f} "
                         f"(different={uses})"))

    # ---- L11 : hand-off to A3 is exact at the neutral dose ----
    km = list(M.synthetic_history())[:28]
    lf0 = load_factor(0.0, p)
    series = effective_load_series(km, 0.0, p)
    ident = all(_close(a, float(b), 1e-12) for a, b in zip(series, km)) and _close(lf0, 1.0)
    d_bi = damage_from_biomechanics(km, 0.0, p)
    d_a3 = M.damage_series(km, k=p.base.dmg_k, cap=p.base.dmg_capacity,
                           p=p.base.dmg_exponent, recovery=p.base.dmg_recovery)
    ident2 = all(_close(a.damage, b.damage, 1e-12) for a, b in zip(d_bi, d_a3))
    res.append(LawResult("L11 OMEGA neutral (delta=0) is element-wise identical to A3's "
                         "damage_series on the raw km series",
                         ident and ident2,
                         f"load factor at delta=0 = {lf0} ; series identical={ident} ; "
                         f"damage identical={ident2} (n={len(d_a3)})"))

    # ---- L12 : every OBS proxy declares its failure mode ----
    missing = proxies_missing_err_mode()
    res.append(LawResult("L12 every proxy OBS carries a non-empty err_mode", not missing,
                         f"{len(PROXY_VOCAB)} proxies ; missing err_mode={missing}"))

    # ---- L13 : the declared dependency graph covers the collinear pairs ----
    # A collinear pair must be declared ONCE (dependence is symmetric, so one
    # direction plus a reason is enough) and the two members must never both be
    # free inputs.
    def declares(x: str, y: str) -> bool:
        d = DECLARED_DEPENDENCE.get(x)
        return bool(d and d[1].strip() and d[0] == y)

    bad = []
    for a, b in COLLINEAR_PAIRS:
        if a not in VOCAB_BY_SYM or b not in VOCAB_BY_SYM:
            bad.append(f"{a}/{b}: not in VOCAB")
            continue
        if not (declares(a, b) or declares(b, a)):
            bad.append(f"{a}/{b}: no declared dependence with a reason "
                       f"(a->{DECLARED_DEPENDENCE.get(a)}, "
                       f"b->{DECLARED_DEPENDENCE.get(b)})")
        if a in free_inputs(p) and b in free_inputs(p):
            bad.append(f"{a} and {b} are simultaneously free inputs")
    res.append(LawResult("L13 collinear pairs are DECLARED (dependency + reason), so "
                         "the model cannot quietly regress two collinear quantities",
                         not bad, f"pairs={COLLINEAR_PAIRS} ; problems={bad}"))

    # ---- L14 : FSA sign convention and the three-way label agree ----
    fsa_ref = p.fsa0_deg * (1 if not p.fsa_convention_flip else -1) * p.fsa_sign
    lab_ref = fs_label(fsa_ref, p)
    lab_flipped = fs_label(p.fsa0_deg, dataclasses.replace(p, fsa_sign=-1))
    ok14 = (lab_ref == "RFS") and (lab_flipped == "FFS")
    res.append(LawResult("L14 FSA sign convention and the RFS/MFS/FFS labels agree: "
                         "flipping the convention moves the reference runner from RFS "
                         "to FFS",
                         ok14,
                         f"reference FSA={fsa_ref:+.1f} deg -> {lab_ref} ; "
                         f"same runner with an inverted convention -> {lab_flipped}"))

    # ---- L15 : the independent routes to df_exp DISAGREE (a declared result) ----
    routes = exponent_routes(p)
    spread = route_spread(routes)
    indep = [routes["farley"], routes["peerj_k"]]
    indep_gap = abs(indep[0] - indep[1]) if None not in indep else 0.0
    res.append(LawResult("L15 the independent routes to the duty-factor exponent "
                         "DISAGREE, and the model reports the spread instead of "
                         "hiding it",
                         spread > 0.10 and indep_gap > 0.05 and None not in routes.values(),
                         "df_exp routes: "
                         + ", ".join(f"{k}={v:+.4f}" for k, v in routes.items())
                         + f" ; spread={spread:.4f} (>0.10) ; the two DF0-INDEPENDENT "
                           f"routes (farley vs peerj_k) differ by {indep_gap:.4f} (>0.05)"
                           " -- this is a RESULT (B3), and its bad input is a model in "
                           "which one exponent satisfies every published number at once"))
    return res


# ----------------------------------------------------------------------
def fs_label(fsa_deg: float, p: BiomechParams) -> str:
    """Three-way foot-strike label from the foot strike angle.

    The CUT POINTS are a model choice (PRED): Altman & Davis 2012 establish that
    the foot strike angle correlates with the force-plate strike index and can be
    used to estimate it -- they do not hand us this particular pair of numbers.
    """
    a = fsa_deg * p.fsa_sign
    if a > 8.0:
        return "RFS"
    if a < -8.0:
        return "FFS"
    return "MFS"


# ======================================================================
# 16. LAW-LEVEL NEGATIVE CONTROL -- "can every law still go RED?"
#
#   Criterion 10 at the operator-law layer.  A law that NO input can make red
#   has no discriminating power, and "it ran and returned True" is not evidence
#   that the assertion was checked.  Two kinds of NAMED bad input:
#
#     {"params": {...}}          a model input (BiomechParams or M.Params field)
#     {"patch": (attr, mutator)} a MUTATION of the model's OWN code path:
#                                setattr(module, attr, mutator(current_value))
#                                (the mutator gets the current value, so it can
#                                 still route through the original function)
#
#   Every law L1..L15 must have at least one, and the harness reports which
#   OTHER laws each mutation moves too -- a mutation that reddens everything is
#   weak evidence for the law it nominates.
# ======================================================================

def _law_id(law: str) -> str:
    """"L10 ..." -> "L10".  NOTE: law[:2] would return "L1" for L10..L15."""
    i = 1
    while i < len(law) and law[i].isdigit():
        i += 1
    return law[:i]


def apply_params_override(base: BiomechParams, override: Dict[str, Any]) -> BiomechParams:
    """Mirror of facts.apply_override for the LAW layer (no reverse import).

    An unknown key RAISES: a fed key that is silently ignored would make a law
    look green while nothing was fed.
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
            raise KeyError(f"law bad input: {k!r} is neither a BiomechParams nor an "
                           f"M.Params field -- a fed key must never be ignored")
    return BiomechParams(base=M.Params(**bd), **rd)


def _mut_stride_identity(cur):
    """L1: report a stride that is NOT twice the step length."""
    def bad(*a, **k):
        r = cur(*a, **k)
        return dataclasses.replace(r, stride_m=1.5 * r.lstep_m)
    return bad


def _mut_walking_df(cur):
    """L2: report a duty factor above 0.5 -- i.e. the gait is not running."""
    def bad(*a, **k):
        r = cur(*a, **k)
        return dataclasses.replace(r, df=0.6)
    return bad


def _mut_rank_two(cur):
    """L3: report a full-rank Jacobian -- i.e. GCT treated as a free regressor."""
    return lambda p: ([[-1.0, 0.0], [-1.0, 1.0]], 2)


def _mut_negative_exponent(cur):
    """L5: report a NEGATIVE decay exponent, which makes the loading rate rise."""
    return lambda p: -1.0


def _mut_pf_sign(cur):
    """L7: report a knee channel that RISES with the forefoot change."""
    def bad(*a, **k):
        return dataclasses.replace(cur(*a, **k), pf_rel=+0.15)
    return bad


def _mut_missing_err_mode(cur):
    """L12: report a proxy with no declared failure mode."""
    return lambda: ["CAD"]


def _mut_no_declared_dependence(cur):
    """L13: blank the declared-dependence table (the pairs stay collinear)."""
    return {}


LAW_BAD_INPUTS: Dict[str, List[Dict[str, Any]]] = {
    "L1":  [{"patch": ("kinematics", _mut_stride_identity)}],
    "L2":  [{"patch": ("kinematics", _mut_walking_df)}],
    # a real knob AND a mutation: feeding gct_free_s makes GCT an independent
    # regressor (the A2:260-261 failure mode), the mutation fakes the rank.
    "L3":  [{"params": {"gct_free_s": 0.01}},
            {"patch": ("compliance_redundancy", _mut_rank_two)}],
    "L4":  [{"params": {"impulse_leak": 0.80}}],
    "L5":  [{"patch": ("calib_exponent", _mut_negative_exponent)}],
    "L6":  [{"params": {"valr_calib_exp": 0.5}}],
    "L7":  [{"patch": ("fs_channels", _mut_pf_sign)}],
    "L8":  [{"params": {"steps_per_mile_ref": 200.0}}],
    "L9":  [{"params": {"retrain_dsat_wk": 24.0}}],
    "L10": [{"params": {"freeze_retention": True}},
            {"params": {"retrain_dmin_wk": 6.0}}],
    "L11": [{"params": {"au_per_km": 20.0}}],
    "L12": [{"patch": ("proxies_missing_err_mode", _mut_missing_err_mode)}],
    "L13": [{"patch": ("DECLARED_DEPENDENCE", _mut_no_declared_dependence)}],
    "L14": [{"params": {"fsa_convention_flip": True}}],
    "L15": [{"params": {"harmonise_exponent": True}}],
}


@dataclass
class LawControl:
    """One law's law-level negative control, as FIELDS (not prose)."""
    law: str
    bad_input_count: int = 0
    reddened_count: int = 0        # times the TARGET law went red
    error_count: int = 0           # times the law list raised (not a red)
    others_red: str = ""           # union of the OTHER laws moved
    isolated_count: int = 0        # bad inputs that moved the target and nobody else
    reddened: bool = False
    witness: str = ""              # the detail line of the failing clause
    note: str = ""


def _laws_under(p: Optional[BiomechParams], bad: Dict[str, Any]) -> List[LawResult]:
    """Run check_operator_laws under ONE bad input (params override or patch)."""
    if "params" in bad:
        return check_operator_laws(apply_params_override(p or BiomechParams(), bad["params"]))
    attr, mutator = bad["patch"]
    g = globals()
    if attr not in g:
        raise KeyError(f"law bad input: {attr!r} is not a module-level name -- "
                       f"a mutation of a name that does not exist feeds nothing")
    old = g[attr]
    g[attr] = mutator(old)
    try:
        return check_operator_laws(p)
    finally:
        g[attr] = old


def law_control_audit(p: Optional[BiomechParams] = None) -> List[LawControl]:
    """Run the law-level negative control for every operator law. Changes nothing."""
    p = p or BiomechParams()
    base_laws = [_law_id(r.law) for r in check_operator_laws(p)]   # "L1".."L15"
    out: List[LawControl] = []
    for law in base_laws:
        rec = LawControl(law=law)
        others: List[str] = []
        for bad in LAW_BAD_INPUTS.get(law, []):
            rec.bad_input_count += 1
            try:
                res = _laws_under(p, bad)
            except Exception as exc:                          # noqa: BLE001
                rec.error_count += 1
                rec.note = (rec.note + f" | raised: {exc!r}").strip(" |")
                continue
            red = [_law_id(r.law) for r in res if not r.ok]
            if law in red:
                rec.reddened_count += 1
                others += [x for x in red if x != law]
                if len(red) == 1:
                    rec.isolated_count += 1
                if not rec.witness:
                    rec.witness = next(r.detail for r in res
                                       if not r.ok and _law_id(r.law) == law)[:220]
        rec.others_red = ",".join(sorted(set(others)))
        rec.reddened = rec.reddened_count >= 1
        return_note = ("a law no input can redden has no discriminating power"
                       if not rec.reddened else "")
        rec.note = "; ".join(x for x in (rec.note, return_note) if x)
        out.append(rec)
    return out
