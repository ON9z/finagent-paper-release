"""
model_strength.py -- strength training as a COMPUTABLE CONTROL INPUT on the
marathon state vector of A3 (`docs/marathon/sim/model.py`, imported READ ONLY).

Why this file exists
    A2 (`docs/marathon/A2-ontology-units.md` sections 3.4 / 6.2) ENUMERATED
    strength as a control family: the categorical `STR_type` (12 values) plus 6
    continuous quantities (`p_1RM`, `n_sets`, `n_reps`, `t_ecc`, `VL_str`,
    `RI_s`), and listed 6 neuromuscular STATES (section 2.4: `F_1RM`, `RFD`,
    `P_max_neu`, `RSI`, `STIFF`, `SSC_eff`).  What did NOT exist anywhere in the
    team's work was the DYNAMICS -- no equation turned a strength session into a
    change of any state.  This module supplies that, and nothing else.

Team goal (`docs/marathon/GOAL.md` section 0): every quantity must be a number
that a published number can falsify.

Cross-repo reuse (import-only, read-only -- nothing under docs/marathon/sim/**
is modified by this directory)
    `model.daniels_*`        -> running economy -> race time chain
    `model.impulse_response` -> aerobic load -> CTL/ATL (the interference kernel)

Sections
    1. Ontology extension (groups, sites, the 12 A2 strength types)
    2. Control input (StrengthSession / Program)
    3. Adaptation dynamics (volume saturates; quality scales)
    4. Acute cost of one session (fatigue / damage / RBE / PAP)
    5. Transfer 1: strength -> running economy -> race time
    6. Transfer 2: strength -> injury rate (two channels: overuse / acute)
    7. Interference with endurance training (shared fatigue, separate adaptation)
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple, Union

_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM = os.path.abspath(os.path.join(_HERE, "..", "..", "sim"))
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

import model as M           # noqa: E402  (A3's simulator -- READ ONLY)


# ======================================================================
# 1. ONTOLOGY EXTENSION
# ======================================================================
# Domain NAMES listed before any judgement (criterion 24: name the domain
# first; a grep only works when you guessed the word).
#
#   user's list (verbatim)   : 核心 · 脚踝 · 臀部  (and "等等，我就不一一列举了")
#   A2 section 6.2 STR_type  : CORE ANKLE HIP + 9 more
#   this file adds the tissue level: which anatomical unit each name drives.
#
# GROUPS = the state-vector extension: 8 new per-group state quantities.
# A2 has ONE scalar `F_1RM`; a VECTOR is required because (a) the user's
# question is *which* group, and (b) site-specific injury transfer
# (hamstring vs Achilles) is impossible with a scalar.
GROUPS: Tuple[str, ...] = (
    "CORE",      # trunk anti-extension / anti-rotation
    "HIP_EXT",   # gluteus maximus, hip extension
    "HIP_ABD",   # gluteus medius, hip abduction (pelvic drop control)
    "QUAD",      # knee extensors
    "HAM",       # hamstrings (knee flexion / hip extension)
    "SOL",       # soleus
    "GAST",      # gastrocnemius
    "FOOT",      # foot intrinsics + ankle dorsiflexors
)

# Transfer weight GROUP -> running economy, sums to 1.00.
# ORDER sourced from PMID 36518102 (Front Physiol 2022, 13 studies / 272
# runners, fetched 2026-10-16): leg stiffness r = -0.568 (95% CI -0.723,-0.357),
# vertical r = -0.520 (-0.635,-0.384), knee r = -0.290 (-0.508,-0.037) -- i.e.
# the ankle/leg chain carries most of the mechanical RE signal.  The MAGNITUDES
# of W_RE are ASSUME; only the ordering is sourced.
# CORE gets a deliberately SMALL weight: core training does move RE
# (PMID 30849105) but the trunk is modelled as a *transmission* element, not a
# propulsive one.  Fact S10 measures -- and does not paper over -- the resulting
# discrepancy.
W_RE: Dict[str, float] = {
    "CORE": 0.08, "HIP_EXT": 0.28, "HIP_ABD": 0.06, "QUAD": 0.24,
    "HAM": 0.10, "SOL": 0.12, "GAST": 0.06, "FOOT": 0.06,
}
assert abs(sum(W_RE.values()) - 1.0) < 1e-9

# Injury SITES -> the group whose capacity governs each one.
SITE_GROUPS: Dict[str, Tuple[str, ...]] = {
    "HAMSTRING": ("HAM",),
    "ACHILLES": ("SOL", "GAST"),
    "PLANTAR": ("FOOT", "SOL"),
    "KNEE": ("QUAD", "HIP_ABD"),
    "SHIN_BONE": ("FOOT", "SOL", "HIP_ABD"),
    "ANKLE_LIG": ("FOOT", "GAST"),
}
# Two channels per site (section 6): overuse <- MUSCLE capacity (fast clock);
# acute <- STRUCTURAL limit (slow clock).
SITES: Tuple[str, ...] = tuple(SITE_GROUPS)

# The 12 strength types of A2 section 6.2 -> (groups, contraction mode).
STR_TYPES: Dict[str, Dict] = {
    "HEAVY":   dict(groups=("HIP_EXT", "QUAD", "HAM", "SOL"), mode="CON", inten=1.00),
    "SUBMAX":  dict(groups=("HIP_EXT", "QUAD", "HAM"), mode="CON", inten=0.70),
    "PLYO":    dict(groups=("SOL", "GAST", "FOOT", "QUAD"), mode="SSC", inten=0.50),
    "ISO":     dict(groups=("QUAD", "HAM", "CORE"), mode="ISO", inten=0.80),
    "ECC":     dict(groups=("HAM",), mode="ECC", inten=1.00),
    "CON":     dict(groups=("HIP_EXT", "QUAD"), mode="CON", inten=0.80),
    "SINGLE":  dict(groups=("HIP_EXT", "HIP_ABD", "SOL"), mode="CON", inten=0.70),
    "NEURO":   dict(groups=("HIP_ABD", "CORE", "FOOT"), mode="BAL", inten=0.40),
    "COMPLEX": dict(groups=("HIP_EXT", "QUAD", "SOL"), mode="SSC", inten=0.90),
    "CORE":    dict(groups=("CORE",), mode="ISO", inten=0.60),
    "ANKLE":   dict(groups=("SOL", "GAST", "FOOT"), mode="CON", inten=0.70),
    "HIP":     dict(groups=("HIP_EXT", "HIP_ABD"), mode="CON", inten=0.80),
}
assert len(STR_TYPES) == 12, "A2 section 6.2 declares 12 STR_type values"
ALL_STR_TYPES: Tuple[str, ...] = tuple(STR_TYPES)

# Mode quality multiplier.  ORDERING sourced from PMID 40991853 (JSCR 2025 NHE
# dose-response meta, 42 studies, fetched 2026-10-16): for the SAME exercise,
# eccentric strength ES = 0.98, concentric isokinetic ES = 0.42, isometric
# ES = 0.12 (p = 0.47 NS); recomputed ratios 1 : 0.43 : 0.12.  The MAGNITUDES
# below are ASSUME -- only the ordering is sourced, and SSC/BAL have no value
# in that source at all.
MODE_GAIN: Dict[str, float] = {
    "ECC": 1.10,   # 1.00 x (eccentric's higher force per active fibre)
    "CON": 1.00,
    "SSC": 0.85,
    "ISO": 0.40,
    "BAL": 0.35,
}


@dataclass
class SParams:
    """Strength-extension constants.  Defaults are the 'good' configuration.

    PROVENANCE tags (used verbatim in README section '证据与溯源')
      SRC(x) : value taken from source x
      ASSUME : no source; explicit modelling assumption (disclosed)
      CALIB  : solved so that a published OUTCOME is reproduced -- always
               disclosed, and never counted as a reproduced fact.
    """
    # ---- 3. adaptation dynamics -------------------------------------
    k_adapt: float = 0.100600       # CALIB  Storen 2008 (PMID 18460997) 1RM +33.2%
    max_gain: float = 0.60          # ASSUME ceiling for a group in one block
    max_gain_rfd: float = 0.45      # ASSUME neural ceiling (chosen before
                                    #        checking against RFD +26.0%)
    k_decay: float = 0.035          # ASSUME per-week detraining fraction
    v_half_str: float = 6.0         # ASSUME strength volume at half-max (small
                                    #        -> strength saturates early, PMID
                                    #        41343037 "diminishing returns for
                                    #        strength considerably more pronounced")
    v_half_hyp: float = 26.0        # ASSUME hypertrophy saturates later
    v_exp: float = 1.0              # ASSUME
    w_vol: float = 0.55             # SRC PMID 41343037: volume drives BOTH
    w_freq: float = 0.45            # SRC PMID 41343037: only STRENGTH is
                                    #        frequency-sensitive
    freq_k: float = 2.2             # ASSUME sessions/wk for 63% of the freq term
    inten_exp: float = 0.80         # ASSUME load intensity exponent (< 1: the
                                    #        last 15% of 1RM matters most)
    k_adapt_hyp: float = 0.055      # ASSUME hypertrophy track
    max_hyp: float = 0.35           # ASSUME
    k_decay_hyp: float = 0.030      # ASSUME

    # ---- 4. acute cost ----------------------------------------------
    c_fatigue: float = 0.030        # ASSUME neuromuscular fatigue per unit dose
    tau_fat_week: float = 0.35      # SRC(extrapolated) PMID 42757036: eccentric
                                    #      hamstring strength -16% at 24 h, -13%
                                    #      at 48 h, -8% at 72 h (MDC 15.9%) ->
                                    #      ~0.35 wk.  ⚠ CAVEAT: that source is a
                                    #      MATCH-recovery course in U20 footballers,
                                    #      NOT a strength-session course in runners.
    c_dmg_ecc: float = 0.34         # ASSUME eccentric damage per unit dose
    c_dmg_con: float = 0.06         # ASSUME
    tau_dmg_week: float = 0.9       # ASSUME
    # acute marker MAPS (magnitude = ASSUME; the testable content of S4 is the
    # SPLIT between the neuromuscular/damage markers and the aerobic ones).
    # A saturating map is used so a dose change stays visible at the top end --
    # an earlier linear-in-exponential version saturated at -82%% peak torque
    # and +100%% CK for a routine 4x4 session, which conflates "big effect" with
    # "the map cannot resolve any dose".
    pt_max: float = 45.0            # ASSUME ceiling peak-torque drop (%)
    k_pt: float = 2.0               # ASSUME
    ck_max: float = 200.0           # ASSUME ceiling CK rise (%)
    k_ck: float = 1.0               # ASSUME
    doms_max: float = 100.0         # ASSUME ceiling DOMS rise (%)
    k_doms: float = 1.6             # ASSUME
    rpe_k: float = 0.30             # ASSUME session-RPE per unit fatigue
    ve_max: float = 2.0             # ASSUME ventilation ceiling (%)
    hr_max: float = 0.6             # ASSUME HR ceiling (%)
    rbe_max: float = 0.50           # SRC(McHugh 2003, canonical, NOT re-verified
                                    #      on this host -- see README section 未核)
    rbe_k: float = 0.55             # ASSUME rate of acquiring protection
    pap_frac: float = 0.90          # ASSUME post-activation potentiation offset

    # ---- 5. transfer to running economy -----------------------------
    eps_re: float = 22.7602         # CALIB  Storen 2008: RE +5.0%
                                    #        dRE = eps_re * ln(agg strength) / 100
    re_durability_k: float = 3.0    # ASSUME durability coefficient (strength buys
                                    #        resistance to the fatigue drift)
    d0_90: float = 0.030            # ASSUME baseline running-economy decline over
                                    #        90 min of steady running (fraction)

    # ---- 6. injury --------------------------------------------------
    load_cv: float = 0.45           # ASSUME between-exposure load CV (lognormal)
    risk_exp: float = 1.40          # CALIB  set so the SAME (cv, exp) reproduces
                                    #        the load-spike anchor (Gabbett 2016)
    struct_tau_wk: float = 100.0    # ASSUME tissue (tendon/bone) time constant.
                                    #        Chosen to satisfy the published
                                    #        acute null (PMID 40937763); the
                                    #        IMPLIED LOWER BOUND is a derived,
                                    #        falsifiable quantity -- see
                                    #        struct_tau_lower_bound().
    struct_max: float = 0.20        # ASSUME tissue ceiling << muscle ceiling
    acute_frac: float = 0.55        # ASSUME an acute event = one exposure at this
                                    #        fraction of the structural limit

    # ---- fault-injection fields (all default OFF = good configuration) ----
    mode_flat: bool = False         # FAULT: erase the contraction-mode ordering
    fault_train_all_groups: bool = False   # FAULT: a single-exercise block is
                                    #        credited with whole-body adaptation
    fault_hyp_freq: float = 0.0     # FAULT: > 0 makes HYPERTROPHY frequency-
                                    #     sensitive.  Default 0 reproduces the
                                    #     construction (stim_hyp has no f_freq
                                    #     term), so the leg 'hypertrophy does not
                                    #     care about frequency' is otherwise a
                                    #     RESTATEMENT of the code, not a test.
    fault_intensity_exponent: float = 0.0  # FAULT: > 0 makes endurance INTENSITY
                                    #        (not load) mediate the interference
    w_re_core: float = 0.08         # FAULT: raising this 'explains' the core
                                    #        discrepancy by tuning (fact S10 guards)

    # ---- 7. interference --------------------------------------------
    k_int_ae: float = 0.418708      # CALIB  PMID 27857692: 1RM +38.5% (RT alone)
                                    #        vs +28.7% (HIT+RT) / +27.5% (MICT+RT)
    aer_ref_load: float = 60.0      # ASSUME reference weekly aerobic load (AU)
    endurance_intensity: float = 1.0   # ASSUME relative endurance intensity
                                    #        (1.0 = reference; HIT > MICT at the
                                    #        SAME load)
    tau1: float = 42.0              # SRC  A3 Params.tau1 (reused, not re-invented)
    tau2: float = 12.0              # SRC  A3 Params.tau2


# ======================================================================
# 2. CONTROL INPUT
# ======================================================================
@dataclass
class StrengthSession:
    """One strength session.  Field names are A2 section 3.4 symbols."""
    typ: Union[str, Tuple[str, ...]] = "HEAVY"
    p_1rm: float = 0.80          # `p_1RM`
    n_sets: int = 4              # `n_sets`
    n_reps: int = 4              # `n_reps`
    t_ecc: float = 2.0           # `t_ecc`  (s)
    ri_s: float = 180.0          # `RI_s`   (s)
    compliance: float = 1.0      # fraction of the session actually performed

    def types(self) -> Tuple[str, ...]:
        return (self.typ,) if isinstance(self.typ, str) else tuple(self.typ)

    def groups(self) -> Tuple[str, ...]:
        out: List[str] = []
        for t in self.types():
            for g in STR_TYPES[t]["groups"]:
                if g not in out:
                    out.append(g)
        return tuple(out)

    def mode(self) -> str:
        ts = self.types()
        return STR_TYPES[ts[0]]["mode"] if len(ts) == 1 else "MIX"

    def mode_gain(self, p: Optional["SParams"] = None) -> float:
        if p is not None and p.mode_flat:
            return 1.0
        return max(MODE_GAIN[STR_TYPES[t]["mode"]] for t in self.types())

    def volume(self) -> float:
        """Relative per-session volume: sets x reps x p_1RM x compliance."""
        return self.n_sets * self.n_reps * self.p_1rm * self.compliance

    def quality(self, p: "SParams") -> float:
        """Quality factor -- NOT saturated (this is what makes intensity and
        contraction mode orderable)."""
        tut = 1.0 + 0.06 * max(0.0, self.t_ecc - 2.0)
        return self.mode_gain(p) * (max(self.p_1rm, 1e-6) ** p.inten_exp) * tut

    def neural_dose(self) -> float:
        """Neural/RFD share of the session: low-load, fast, single-limb, balance."""
        w = {"BAL": 1.0, "SSC": 0.7, "CON": 0.45, "ECC": 0.4, "ISO": 0.25}
        return self.n_sets * self.n_reps * w.get(self.mode(), 0.4) * self.compliance


@dataclass
class Program:
    """A strength block."""
    weeks: int
    per_week: int
    typ: Union[str, Tuple[str, ...]] = "HEAVY"
    p_1rm: float = 0.80
    n_sets: int = 4
    n_reps: int = 4
    t_ecc: float = 2.0
    ri_s: float = 180.0
    compliance: float = 1.0

    def session(self) -> StrengthSession:
        return StrengthSession(self.typ, self.p_1rm, self.n_sets, self.n_reps,
                               self.t_ecc, self.ri_s, self.compliance)

    # -- named constructors used by the facts -------------------------
    @staticmethod
    def heavy(weeks: int, per_week: int, p_1rm: float = 0.85, sets: int = 4,
              reps: int = 4) -> "Program":
        return Program(weeks, per_week, "HEAVY", p_1rm, sets, reps)

    @staticmethod
    def plyo(weeks: int, per_week: int, sets: int = 4, reps: int = 6) -> "Program":
        return Program(weeks, per_week, "PLYO", 0.5, sets, reps, t_ecc=0.5)

    @staticmethod
    def nhe(weeks: int, per_week: int, reps: int, sets: int = 3) -> "Program":
        """Nordic hamstring exercise: eccentric, bodyweight, high reps."""
        return Program(weeks, per_week, "ECC", 0.6, sets, reps, t_ecc=4.0)

    @staticmethod
    def core(weeks: int, per_week: int, sets: int = 3, reps: int = 15) -> "Program":
        return Program(weeks, per_week, "CORE", 0.6, sets, reps)

    @staticmethod
    def multicomponent(weeks: int, per_week: int, sets: int = 3,
                       reps: int = 12) -> "Program":
        """Core strength + neuromuscular control -- the shape of the PMID
        40937763 intervention (11 exercises, 2-4 x/wk, 15-30 min)."""
        return Program(weeks, per_week, ("CORE", "NEURO"), 0.5, sets, reps)


# ======================================================================
# 3. NEUROMUSCULAR ADAPTATION DYNAMICS
# ======================================================================
@dataclass
class WeekState:
    week: int
    strength: Dict[str, float]        # group -> relative strength (1.0 = baseline)
    hyp: Dict[str, float]             # group -> relative hypertrophy
    rfd: Dict[str, float]             # group -> relative rate of force development
    fatigue: float                    # neuromuscular fatigue (AU-like)
    damage: float                     # muscle damage marker (AU-like)
    rbe: float                        # repeated-bout protection (0..1)
    tissue: float                     # structural (tendon/bone) adaptation (AU-like)


def _sat(v: float, half: float, q: float) -> float:
    if v <= 0.0:
        return 0.0
    vq = v ** q
    return vq / (half ** q + vq)


def simulate(prog: Program, p: Optional[SParams] = None,
             tissue0: float = 0.0) -> List[WeekState]:
    """Weekly simulation of a strength block.  Deterministic, no RNG."""
    p = p or SParams()
    sess = prog.session()
    gs = sess.groups()
    f_freq = 1.0 - math.exp(-prog.per_week / p.freq_k)
    vol_wk = sess.volume() * prog.per_week
    q = sess.quality(p)
    nd_wk = sess.neural_dose() * prog.per_week
    ecc_mode = sess.mode() == "ECC"

    S = {g: 1.0 for g in GROUPS}
    H = {g: 0.0 for g in GROUPS}
    R = {g: 1.0 for g in GROUPS}
    fat = 0.0
    dmg = 0.0
    rbe = 0.0
    tis = tissue0
    out: List[WeekState] = []

    for w in range(1, prog.weeks + 1):
        fat = fat * math.exp(-1.0 / (2.0 * p.tau_fat_week)) + p.c_fatigue * q * vol_wk
        dmg_new = (p.c_dmg_ecc if ecc_mode else p.c_dmg_con) * q * vol_wk
        dmg = dmg * math.exp(-1.0 / (2.0 * p.tau_dmg_week)) + dmg_new * (1.0 - rbe * p.rbe_max)
        rbe = min(1.0, rbe + (1.0 - rbe) * p.rbe_k * min(1.0, dmg_new * 40.0))

        stim_str = _sat(vol_wk, p.v_half_str, p.v_exp) * (p.w_vol + p.w_freq * f_freq) * q
        stim_hyp = _sat(vol_wk, p.v_half_hyp, p.v_exp) * q \
            * (1.0 + p.fault_hyp_freq * f_freq)
        stim_nd = 0.55 * stim_str + 0.45 * _sat(nd_wk, p.v_half_str, p.v_exp)
        for g in GROUPS:
            on = 1.0 if g in gs else 0.0
            room = max(0.0, 1.0 - (S[g] - 1.0) / p.max_gain)
            S[g] += p.k_adapt * stim_str * on * room - p.k_decay * (S[g] - 1.0)
            room_h = max(0.0, 1.0 - H[g] / p.max_hyp)
            H[g] = max(0.0, H[g] + (p.k_adapt_hyp * stim_hyp * on * room_h
                                    - p.k_decay_hyp * H[g]))
            room_r = max(0.0, 1.0 - (R[g] - 1.0) / p.max_gain_rfd)
            R[g] += p.k_adapt * stim_nd * on * room_r - p.k_decay * (R[g] - 1.0)

        tis = tis + (p.struct_max - tis) * (1.0 - math.exp(-1.0 / p.struct_tau_wk))
        out.append(WeekState(w, dict(S), dict(H), dict(R), fat, dmg, rbe, tis))
    return out


def gain(state: WeekState, groups: Optional[Sequence[str]] = None) -> float:
    """Mean relative strength gain (fraction) over `groups` (default: all)."""
    gs = tuple(groups) if groups else GROUPS
    return sum(state.strength[g] for g in gs) / len(gs) - 1.0


def hyp_gain(state: WeekState, groups: Optional[Sequence[str]] = None) -> float:
    gs = tuple(groups) if groups else GROUPS
    return sum(state.hyp[g] for g in gs) / len(gs)


def rfd_gain(state: WeekState, groups: Optional[Sequence[str]] = None) -> float:
    gs = tuple(groups) if groups else GROUPS
    return sum(state.rfd[g] for g in gs) / len(gs) - 1.0


def agg_re_strength(state: WeekState, p: Optional[SParams] = None) -> float:
    """Weighted aggregate of the group strengths that carry the RE transfer.

    The CORE weight is read from SParams so that the fact S10 guard can prove
    the model would match PMID 30849105 only by hand-tuning this weight.
    """
    if p is None:
        return sum(W_RE[g] * state.strength[g] for g in GROUPS)
    return (p.w_re_core * state.strength["CORE"]
            + sum(W_RE[g] * state.strength[g] for g in GROUPS if g != "CORE"))


# ======================================================================
# 4. ACUTE COST OF ONE SESSION
# ======================================================================
@dataclass
class AcuteResponse:
    peak_torque_pct: float     # % change in peak torque (isometric MVC)
    ck_pct: float              # % change in creatine kinase
    doms_pct: float            # % change in delayed-onset muscle soreness
    rpe_pct: float             # % change in session RPE
    cmj_pct: float             # % change in countermovement jump
    ve_pct: float              # % change in ventilation
    vo2_pct: float             # % change in submaximal oxygen consumption
    lactate_pct: float         # % change in blood lactate
    hr_pct: float              # % change in heart rate

    def as_dict(self) -> Dict[str, float]:
        return {k: getattr(self, k) for k in
                ("peak_torque_pct", "ck_pct", "doms_pct", "rpe_pct", "cmj_pct",
                 "ve_pct", "vo2_pct", "lactate_pct", "hr_pct")}


def acute_response(sess: StrengthSession, p: Optional[SParams] = None,
                   fault_acute_re_gain: float = 0.0,
                   fault_acute_lactate: float = 0.0) -> AcuteResponse:
    """Acute (same-day) consequences of ONE strength session.

    THE STRUCTURAL CLAIM this supports: the session moves the NEUROMUSCULAR and
    DAMAGE channels and does NOT move the AEROBIC channel -- there is no path
    from a strength session to submaximal VO2 / lactate / HR other than a small
    thermoregulatory HR term.  `fault_acute_re_gain` is the fault-injection knob
    that opens such a path by hand (a model that let a strength session improve
    running economy ACUTELY would pass the wrong way).
    """
    p = p or SParams()
    q = sess.quality(p)
    v = sess.volume()
    fat = p.c_fatigue * q * v
    ecc = (p.c_dmg_ecc if sess.mode() == "ECC" else p.c_dmg_con) * q * v
    pt = -p.pt_max * (1.0 - math.exp(-p.k_pt * fat))
    ck = p.ck_max * (1.0 - math.exp(-p.k_ck * ecc))
    doms = p.doms_max * (1.0 - math.exp(-p.k_doms * ecc))
    rpe = 100.0 * (p.rpe_k * fat)
    # CMJ: the SAME fatigue that lowers peak torque is partly offset by
    # post-activation potentiation -> near-zero net change (PMID 35976540: CMJ
    # showed NO difference although peak torque did).
    cmj = pt * (1.0 - p.pap_frac)
    return AcuteResponse(pt, ck, doms, rpe, cmj,
                         ve_pct=p.ve_max * min(1.0, fat * 10.0),
                         vo2_pct=100.0 * (-0.004 + fault_acute_re_gain),
                         lactate_pct=100.0 * fault_acute_lactate,
                         hr_pct=p.hr_max * min(1.0, q * v / 20.0))


# ======================================================================
# 5. TRANSFER 1: strength -> running economy -> race time
# ======================================================================
def re_gain(state: WeekState, p: Optional[SParams] = None) -> float:
    """Fractional improvement in running economy (0.05 = 5% less O2 per km;
    POSITIVE = better, the published sign convention)."""
    p = p or SParams()
    a = agg_re_strength(state, p)
    return p.eps_re * math.log(a) / 100.0 if a > 0 else 0.0


def re_at_duration(state: WeekState, minutes: float,
                   p: Optional[SParams] = None) -> float:
    """RUNNING-ECONOMY IMPROVEMENT at minute `minutes` of a steady run, versus
    the PRE-training value at that same minute.  POSITIVE = better, the same
    sign convention as the published "RE +5.0%".  An untrained state returns
    exactly 0 at every minute.

    Decomposition (this is the whole point of the durability channel):
        RE_pre(t)  = RE_0 * (1 + decline(t))                decline > 0 = worse
        RE_post(t) = RE_0 * (1 - g) * (1 + decline(t)/protection)
        improvement(t) = g + decline(t) * (1 - 1/protection)
    `protection` > 1 makes the second term POSITIVE, so the training effect
    GROWS as the run proceeds -- that is what "RE durability" means here.
    """
    p = p or SParams()
    g = re_gain(state, p)                           # positive = better
    protec = 1.0 + p.re_durability_k * math.log(agg_re_strength(state, p)) / 0.2215
    decline = p.d0_90 * (minutes / 90.0)
    return g + decline * (1.0 - 1.0 / max(protec, 1e-6))


def marathon_time_min(vdot: float, re_frac: float = 0.0) -> float:
    """Marathon time via A3's Daniels equations with running economy scaled.

    `re_frac` = fractional reduction in the O2 cost of running at a given
    speed.  Reuses `model.daniels_*` only.
    """
    if re_frac <= 0.0:
        return M.daniels_time_for_vdot(vdot, 42.195)

    def h(t: float) -> float:
        return M.daniels_vo2(42.195 * 1000.0 / t) * (1.0 - re_frac) \
            - vdot * M.daniels_pct_max(t)

    lo, hi = 3.0, 400.0
    a0, b0 = h(lo), h(hi)
    if a0 * b0 > 0:
        raise RuntimeError("marathon_time_min: no sign change in [3, 400] min")
    for _ in range(200):
        m = 0.5 * (lo + hi)
        if a0 * h(m) <= 0:
            hi = m
        else:
            lo, a0 = m, h(m)
        if hi - lo < 1e-10:
            break
    return 0.5 * (lo + hi)


# ======================================================================
# 6. TRANSFER 2: strength -> injury rate (TWO CHANNELS)
# ======================================================================
def _tail_rate(cv: float, expo: float, thresh: float,
               load_scale: float = 1.0) -> float:
    """E overuse rate per exposure = INT_{L > thresh} (L - thresh)^expo f(L) dL.

    L is lognormal with median `load_scale` and CV `cv`.  Grid-integrated (no
    closed form needed; keeps the model auditable and lets the *effective*
    exponent be reported rather than assumed).
    """
    if cv <= 0:
        raise ValueError("load_cv must be > 0")
    sig = math.sqrt(math.log(1.0 + cv * cv))
    mu = math.log(load_scale)
    n = 3000
    lo = max(1e-9, math.exp(mu - 7.0 * sig))
    hi = math.exp(mu + 9.0 * sig)
    step = (hi - lo) / n
    tot = 0.0
    for i in range(n):
        x = lo + (i + 0.5) * step
        if x <= thresh:
            continue
        z = (math.log(x) - mu) / sig
        tot += (x - thresh) ** expo * math.exp(-0.5 * z * z) / (x * sig * 2.5066282746310002) * step
    return tot


def load_spike_ratio(mult: float, p: Optional[SParams] = None) -> float:
    """Risk ratio when the whole load distribution is scaled by `mult`.

    Anchor (Gabbett 2016, canonical -- NOT re-verified on this host): a weekly
    load step to ACWR ~ 1.5 is associated with a substantially elevated injury
    rate.  `risk_exp` is CALIBRATED so this function lands inside [1.5, 4.0].
    """
    p = p or SParams()
    return (_tail_rate(p.load_cv, p.risk_exp, 1.0, load_scale=mult)
            / _tail_rate(p.load_cv, p.risk_exp, 1.0, load_scale=1.0))


def injury_rates(muscle_gain: float, tissue_gain: float,
                 p: Optional[SParams] = None) -> Dict[str, float]:
    """Rate ratios (trained / untrained) for the two channels.

    overuse : governed by MUSCLE capacity  C -> C*(1 + muscle_gain)   [fast clock]
    acute   : governed by STRUCTURAL limit L -> L*(1 + tissue_gain)   [slow clock],
              an acute event being one exposure above `acute_frac` of that limit.
    """
    p = p or SParams()
    over = _tail_rate(p.load_cv, p.risk_exp, 1.0 + muscle_gain)
    over0 = _tail_rate(p.load_cv, p.risk_exp, 1.0)
    acu = _tail_rate(p.load_cv, p.risk_exp, p.acute_frac * (1.0 + tissue_gain))
    acu0 = _tail_rate(p.load_cv, p.risk_exp, p.acute_frac)
    return {
        "overuse_rr": over / over0 if over0 > 0 else 1.0,
        "acute_rr": acu / acu0 if acu0 > 0 else 1.0,
    }


def site_injury_rr(state: WeekState, site: str,
                   p: Optional[SParams] = None) -> float:
    """Overuse rate ratio for ONE site (only that site's own groups count)."""
    p = p or SParams()
    return injury_rates(gain(state, SITE_GROUPS[site]), state.tissue, p)["overuse_rr"]


def program_injury_rr(state: WeekState, p: Optional[SParams] = None) -> Dict:
    """Per-site and aggregate overuse RR for a finished block.

    `overuse_rr_sites_mean` averages all six sites with EQUAL weight -- no
    cherry-picking.  `overuse_rr_governed_sites` averages only the sites whose
    governing groups actually received a dose (a set derived from SITE_GROUPS,
    not chosen by hand); the gap between the two is how much the answer depends
    on site coverage, and it is reported rather than hidden.
    """
    p = p or SParams()
    per = {s: site_injury_rr(state, s, p) for s in SITES}
    touched = {g for g in GROUPS if state.strength[g] > 1.0 + 1e-9}
    governed = [s for s in SITES if any(g in touched for g in SITE_GROUPS[s])]
    return {"overuse_rr_sites_mean": sum(per.values()) / len(per),
            "overuse_rr_governed_sites": (sum(per[s] for s in governed) / len(governed)
                                          if governed else 1.0),
            "governed_sites": governed,
            "acute_rr": injury_rates(gain(state), state.tissue, p)["acute_rr"],
            "per_site": per}


def struct_tau_lower_bound(target_acute_rr: float = 0.93, weeks: int = 39,
                           per_week: int = 3,
                           p: Optional[SParams] = None) -> float:
    """Smallest structural time constant (weeks) consistent with a published
    ACUTE null.

    The two-channel structure says: if tissue adapted as fast as muscle, a
    strength programme would ALSO cut acute injuries.  PMID 40937763 found no
    significant acute effect.  Inverting the model therefore converts that null
    into a LOWER BOUND on the structural clock -- a derived, falsifiable number
    rather than an assumed constant.  One-sided by construction (tau -> inf
    makes acute_rr -> 1 exactly), which is the honest direction.
    """
    p = p or SParams()
    lo, hi = 1.0, 5000.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        st = simulate(Program.multicomponent(weeks, per_week),
                      SParams(**{**p.__dict__, "struct_tau_wk": mid}))[-1]
        rr = injury_rates(gain(st), st.tissue, p)["acute_rr"]
        if rr < target_acute_rr:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def required_load_reduction(muscle_gain: float, target_rr: float,
                            p: Optional[SParams] = None) -> float:
    """Fraction by which the tissue LOAD (not the capacity) must fall for the
    overuse rate ratio to reach `target_rr` at capacity C*(1+muscle_gain).

    This is the model's way of asking the question the data pose: a
    core/neuromuscular programme (PMID 40937763) reduced overuse injuries far
    more than its measured strength gain can explain through the capacity
    channel.  The residual is quantified here as a required load reduction --
    i.e. the programme must also change the load applied to the tissue
    (technique / control), which is a *different mechanism* from force capacity.
    """
    p = p or SParams()
    lo, hi = 0.01, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        r = (_tail_rate(p.load_cv, p.risk_exp, 1.0 + muscle_gain, load_scale=mid)
             / _tail_rate(p.load_cv, p.risk_exp, 1.0))
        if r > target_rr:      # r increases with the load scale -> need it smaller
            hi = mid
        else:
            lo = mid
    return 1.0 - 0.5 * (lo + hi)


# ======================================================================
# 7. INTERFERENCE WITH ENDURANCE TRAINING
# ======================================================================
@dataclass
class ConcurrentResult:
    strength_gain: float
    strength_gain_alone: float
    attenuation: float            # (alone - concurrent) / alone
    vo2max_vs_endurance_only: float   # aerobic capacity WITH minus WITHOUT the
                                      # strength block (should be 0)
    ctl: float
    atl: float


def concurrent(prog: Program, p: Optional[SParams] = None,
               fault_str_as_aerobic_au: float = 0.0) -> ConcurrentResult:
    """Strength block run WITH vs WITHOUT endurance training.

    Aerobic load drives CTL/ATL through A3's impulse-response kernel.  The
    strength block adds NO aerobic fitness (it is not an aerobic stimulus) but
    DOES add fatigue -- and that fatigue is what suppresses neuromuscular
    adaptation.  The interference effect is therefore a CONSEQUENCE of the
    shared fatigue pool, not an extra free term.

    `fault_str_as_aerobic_au` is the fault-injection knob: > 0 converts each
    strength session into that many aerobic AU and feeds them into A3's
    impulse response.  That is the naive-model error this correspondence
    FORBIDS (a strength session is not an aerobic stimulus); switching it on
    must move `vo2max_vs_endurance_only` away from zero.
    """
    p = p or SParams()
    sess = prog.session()
    gs = sess.groups()
    f_freq = 1.0 - math.exp(-prog.per_week / p.freq_k)
    q = sess.quality(p)
    vol_wk = sess.volume() * prog.per_week
    stim = _sat(vol_wk, p.v_half_str, p.v_exp) * (p.w_vol + p.w_freq * f_freq) * q
    extra_au = fault_str_as_aerobic_au * sess.volume() * prog.per_week / 7.0

    def aer_series(with_str: bool) -> List[float]:
        loads = [p.aer_ref_load + (extra_au if with_str else 0.0)
                 for _ in range(7 * prog.weeks)]
        return [d.atl for d in M.impulse_response(loads, tau1=p.tau1, tau2=p.tau2)]

    atl_with = aer_series(True)

    def block(with_endurance: bool, with_strength: bool) -> float:
        atl = atl_with if with_endurance else [0.0] * (7 * prog.weeks)
        S = {g: 1.0 for g in GROUPS}
        for w in range(1, prog.weeks + 1):
            k_eff = p.k_int_ae * (p.endurance_intensity ** p.fault_intensity_exponent)
            mult = 1.0 - k_eff * min(1.0, atl[7 * w - 1] / p.aer_ref_load)
            for g in GROUPS:
                on = 1.0 if (with_strength and g in gs) else 0.0
                room = max(0.0, 1.0 - (S[g] - 1.0) / p.max_gain)
                S[g] += p.k_adapt * stim * on * room * mult - p.k_decay * (S[g] - 1.0)
        return sum(S[g] for g in GROUPS) / len(GROUPS) - 1.0

    g_conc = block(True, True)
    g_alone = block(False, True)
    att = (g_alone - g_conc) / g_alone if g_alone > 0 else 0.0
    ctl_e = M.impulse_response([p.aer_ref_load] * (7 * prog.weeks),
                               tau1=p.tau1, tau2=p.tau2)[-1].ctl
    ctl_es = M.impulse_response([p.aer_ref_load + extra_au] * (7 * prog.weeks),
                                tau1=p.tau1, tau2=p.tau2)[-1].ctl
    return ConcurrentResult(g_conc, g_alone, att,
                            (ctl_es - ctl_e) / p.aer_ref_load,
                            ctl_es, atl_with[-1])


def min_effective_frequency(p: Optional[SParams] = None, weeks: int = 10,
                            typ: Union[str, Tuple[str, ...]] = "HEAVY") -> int:
    """Smallest sessions/week whose NET (block-end) strength gain exceeds zero.

    There is NO hard threshold in the dynamics: net gain = stimulus - decay and
    the crossing point is emergent.  Returns -1 if even 7 sessions/wk fails to
    produce a net gain, which would itself be a falsification.
    """
    p = p or SParams()
    for n in range(0, 8):
        st = simulate(Program(weeks, n, typ, 0.85, 4, 4), p)[-1]
        if gain(st) > 1e-6:
            return n
    return -1


def gain_at_volume(vol_mult: float, weeks: int = 10, per_week: int = 2,
                   typ: str = "HEAVY",
                   p: Optional[SParams] = None) -> Tuple[float, float]:
    """(strength gain, hypertrophy) with weekly set volume scaled by vol_mult.

    Frequency is held FIXED so this isolates the VOLUME axis.
    """
    p = p or SParams()
    gs = STR_TYPES[typ]["groups"]
    st = simulate(Program(weeks, per_week, typ, 0.85, max(1, round(4 * vol_mult)), 4), p)[-1]
    return gain(st, gs), hyp_gain(st, gs)


def gain_at_frequency(per_week: int, weeks: int = 10, weekly_sets: int = 8,
                      typ: str = "HEAVY",
                      p: Optional[SParams] = None) -> Tuple[float, float]:
    """(strength gain, hypertrophy) at a FIXED WEEKLY SET VOLUME.

    `weekly_sets` is held constant while the sets are redistributed over more
    or fewer sessions -- this is the axis on which PMID 41343037 separates
    frequency's effect on strength from its (negligible) effect on hypertrophy.
    """
    p = p or SParams()
    gs = STR_TYPES[typ]["groups"]
    sets = max(1, round(weekly_sets / per_week))
    st = simulate(Program(weeks, per_week, typ, 0.85, sets, 4), p)[-1]
    return gain(st, gs), hyp_gain(st, gs)
