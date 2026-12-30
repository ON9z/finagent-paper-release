"""
model.py -- Marathon training dynamics in computable form.

Pure Python 3 (standard library only).  No GPU.  No imports from the finagent
repo.  Every parameter carries a provenance tag; the full provenance table
lives in README.md (section "出处与通路状态").

Design rule (from the team goal): a model earns its place only if it can
produce a NUMBER that a published number can falsify.  Nothing here is a
metaphor; everything is a function of numbers.

Sections
  1. Riegel race-time power law
  2. Daniels VDOT equations (VO2max <-> race time)
  3. Banister / Coggan impulse-response  (CTL / ATL / TSB)
  4. Critical power and W'bal (Skiba)
  5. Glycogen dynamics (store / oxidation / supercompensation)
  6. Accumulated structural damage (nonlinear, with recovery)
  7. ACWR -- four algorithms
  8. Cardiac drift
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

# ----------------------------------------------------------------------
# Provenance tiers used throughout
#   CANON   : canonical journal / textbook relation (name given, online
#             re-verification blocked on 2026-10-14 -- see README)
#   SECOND  : value taken from a secondary document inside this repo
#   ASSUME  : no source found; value is an explicit modelling assumption
# ----------------------------------------------------------------------


@dataclass
class Params:
    """All tunable constants.  Defaults are the 'good' configuration."""

    # -- 1. Riegel ------------------------------------------------------
    riegel_k: float = 1.06                 # CANON  Riegel 1981

    # -- 2. Daniels -----------------------------------------------------
    daniels_enabled: bool = True           # entry-condition switch
    daniels_dists_km: Tuple[float, ...] = (5.0, 10.0, 21.0975, 42.195)  # F2 fit set
    # FAULT-INJECTION knob: multiplies the published %VO2max curve.  Always
    # 1.0 in normal runs; only --selftest moves it, to prove F1/F2/F3 are
    # falsifiable (an assertion that cannot be made to fail is not a test).
    fault_pctmax_scale: float = 1.0

    # -- 3. Banister / Coggan (days) -----------------------------------
    tau1: float = 42.0                     # CANON  fitness  (30-50 d)
    tau2: float = 12.0                     # CANON  fatigue  (10-15 d)

    # -- 4. Critical power / W' ----------------------------------------
    cp_watts: float = 250.0                # ASSUME runner CP
    w_prime_kj: float = 20.0               # CANON  typical W' 15-25 kJ
    tau_wprime_min: float = 6.0            # CANON  low-intensity recovery 5-10 min

    # -- 5. Glycogen ----------------------------------------------------
    glycogen_store_g: float = 450.0        # CANON  muscle glycogen 300-500 g
    cho_ox_rate_g_per_min: float = 3.0     # CANON  ~180 g/h at marathon pace
    supercomp_factor: float = 2.0          # CANON  Bergstrom & Hultman doubling

    # -- 6. Damage ------------------------------------------------------
    dmg_k: float = 0.02                    # ASSUME
    dmg_capacity: float = 100.0            # ASSUME  load the tissue tolerates
    dmg_exponent: float = 1.5              # ASSUME  nonlinearity
    dmg_recovery: float = 0.08             # ASSUME  per-day repair fraction

    # -- 7. ACWR --------------------------------------------------------
    acwr_acute: int = 7
    acwr_chronic: int = 28
    acwr_threshold: float = 1.5            # CANON  Gabbett 2016 sweet-spot rule

    # -- 8. Cardiac drift ----------------------------------------------
    drift_hr_base: float = 160.0           # ASSUME  70 % HRmax
    drift_bpm_per_degc: float = 11.0       # CANON  HR ~ +10-15 bpm per +1 C core
    drift_core_rise_per_h: float = 0.45    # CANON  core temp rise ~0.4-0.5 C/h


# ======================================================================
# 1. Riegel race-time power law
# ======================================================================
def riegel_time(t1_min: float, d1_km: float, d2_km: float, k: float = 1.06) -> float:
    """T2 = T1 * (d2/d1)^k.  Riegel (1981), American Scientist 69:285-291."""
    if t1_min <= 0 or d1_km <= 0 or d2_km <= 0:
        raise ValueError("riegel_time: non-positive input")
    return t1_min * (d2_km / d1_km) ** k


# ======================================================================
# 2. Daniels VDOT equations
#    VO2(ml/kg/min) as a function of velocity v (m/min)
#    %VO2max sustainable as a function of race duration T (min)
#    Daniels' Running Formula (4th ed., 2014)
# ======================================================================
def daniels_vo2(v_m_per_min: float) -> float:
    return -4.60 + 0.182258 * v_m_per_min + 0.000104 * v_m_per_min ** 2


def daniels_pct_max(t_min: float, scale: float = 1.0) -> float:
    """%VO2max sustainable for `t_min`.

    `scale` is a FAULT-INJECTION multiplier.  It is 1.0 in every normal run and
    is used only by the negative control (`--selftest`) to prove that the
    assertions depending on this published curve are falsifiable at all.
    """
    return scale * (0.8
                    + 0.1894393 * math.exp(-0.012778 * t_min)
                    + 0.2989558 * math.exp(-0.1932605 * t_min))


def daniels_time_for_vdot(vdot: float, dist_km: float,
                          pct_scale: float = 1.0,
                          lo: float = 3.0, hi: float = 400.0) -> float:
    """Race time (min) a VDOT-`vdot` runner records over `dist_km`.

    Solves  VO2(velocity) = vdot * %VO2max(T)  by bisection.
    Raises on a bracketing failure (entry condition not met).
    """
    if vdot <= 0 or dist_km <= 0:
        raise ValueError("daniels_time_for_vdot: non-positive input")

    def h(t: float) -> float:
        return daniels_vo2(dist_km * 1000.0 / t) - vdot * daniels_pct_max(t, pct_scale)

    a, b = h(lo), h(hi)
    if a * b > 0:
        raise RuntimeError("daniels: no sign change in bracket -> no solution")
    for _ in range(200):
        m = 0.5 * (lo + hi)
        hm = h(m)
        if a * hm <= 0:
            hi, b = m, hm
        else:
            lo, a = m, hm
        if hi - lo < 1e-9:
            break
    return 0.5 * (lo + hi)


def daniels_distance_table(vdot: float,
                           dists_km: Sequence[float] = (5.0, 10.0, 21.0975, 42.195),
                           pct_scale: float = 1.0,
                           ) -> List[Tuple[float, float]]:
    """[(distance_km, time_min), ...] from the Daniels equations."""
    return [(d, daniels_time_for_vdot(vdot, d, pct_scale)) for d in dists_km]


def fit_power_law_exponent(table: Sequence[Tuple[float, float]]) -> float:
    """Least-squares exponent k in T = a * d^k  (log-log OLS slope).

    This is the SAME functional form Riegel proposed; fitting it to a
    *Daniels*-generated table is an independent cross-check of k ~= 1.06.
    """
    pts = [(math.log(d), math.log(t)) for d, t in table if d > 0 and t > 0]
    n = len(pts)
    if n < 2:
        raise ValueError("fit_power_law_exponent: need >= 2 points")
    sx = sum(p[0] for p in pts)
    sy = sum(p[1] for p in pts)
    sxx = sum(p[0] * p[0] for p in pts)
    sxy = sum(p[0] * p[1] for p in pts)
    denom = n * sxx - sx * sx
    if abs(denom) < 1e-12:
        raise ValueError("fit_power_law_exponent: degenerate input")
    return (n * sxy - sx * sy) / denom


# ======================================================================
# 3. Banister / Coggan impulse-response
#    CTL_t = CTL_{t-1} + (w_t - CTL_{t-1}) / tau1
#    ATL_t = ATL_{t-1} + (w_t - ATL_{t-1}) / tau2
#    TSB_t = CTL_{t-1} - ATL_{t-1}
# ======================================================================
@dataclass
class DayState:
    day: int
    load: float
    ctl: float
    atl: float
    tsb: float


def impulse_response(loads: Sequence[float], tau1: float = 42.0,
                     tau2: float = 12.0, ctl0: float = 0.0,
                     atl0: float = 0.0) -> List[DayState]:
    out: List[DayState] = []
    ctl, atl = float(ctl0), float(atl0)
    for i, w in enumerate(loads, start=1):
        prev_ctl, prev_atl = ctl, atl
        ctl = prev_ctl + (w - prev_ctl) / tau1
        atl = prev_atl + (w - prev_atl) / tau2
        out.append(DayState(day=i, load=float(w), ctl=ctl, atl=atl,
                            tsb=prev_ctl - prev_atl))
    return out


def block_then_taper(block_weeks: int, block_load: float,
                     taper_loads: Sequence[float],
                     tau1: float = 42.0, tau2: float = 12.0) -> List[DayState]:
    """`block_weeks` of constant load, then a taper given as per-day loads."""
    loads = [block_load] * (7 * block_weeks) + list(taper_loads)
    return impulse_response(loads, tau1=tau1, tau2=tau2)


# ======================================================================
# 4. Critical power and W'bal (Skiba et al.)
#    above CP : W'bal decreases by (P - CP) * dt
#    below CP : W'bal rebuilds toward W' exponentially, time-constant tau
# ======================================================================
@dataclass
class WbalSample:
    t_s: float
    power: float
    wbal_kj: float


def wbal_series(powers: Sequence[float], dt_s: float, cp: float,
                w_prime: float, tau_min: float) -> List[WbalSample]:
    if dt_s <= 0:
        raise ValueError("wbal_series: dt must be > 0")
    w = float(w_prime)
    out: List[WbalSample] = []
    t = 0.0
    for p in powers:
        if p >= cp:
            w -= (p - cp) * dt_s / 1000.0          # W*s -> kJ
        else:
            frac = 1.0 - math.exp(-dt_s / (tau_min * 60.0))
            w += (w_prime - w) * frac
        w = min(w, float(w_prime))
        w = max(w, 0.0)
        t += dt_s
        out.append(WbalSample(t_s=t, power=float(p), wbal_kj=w))
    return out


def wbal_recovery_time_fraction(w_prime: float, wbal0: float, tau_min: float,
                                target_frac: float) -> float:
    """Minutes for W'bal to climb from wbal0 back to target_frac*W'."""
    if not 0.0 <= target_frac < 1.0:
        raise ValueError("target_frac must be in [0,1)")
    deficit0 = w_prime - wbal0
    target_deficit = w_prime * (1.0 - target_frac)
    if deficit0 <= target_deficit:
        return 0.0
    if target_deficit <= 0:
        raise ValueError("unreachable target")
    ln = math.log(deficit0 / target_deficit)
    return tau_min * ln


# ======================================================================
# 5. Glycogen dynamics
# ======================================================================
def glycogen_time_to_depletion(store_g: float, ox_g_per_min: float) -> float:
    """Minutes until the muscle store reaches zero at a constant oxidation rate."""
    if ox_g_per_min <= 0:
        raise ValueError("glycogen: oxidation rate must be > 0")
    return store_g / ox_g_per_min


def wall_distance_km(store_g: float, ox_g_per_min: float,
                     pace_min_per_km: float) -> float:
    """Distance at which glycogen hits zero ('the wall')."""
    if pace_min_per_km <= 0:
        raise ValueError("wall_distance_km: pace must be > 0")
    return glycogen_time_to_depletion(store_g, ox_g_per_min) / pace_min_per_km


def supercompensated_store(base_g: float, factor: float) -> float:
    """Store after depletion + high-CHO refeed (Bergstrom & Hultman doubling)."""
    return base_g * factor


def glucose_available_g(store_g: float, t_min: float,
                        ox_g_per_min: float, intake_g_per_min: float) -> float:
    return store_g - max(0.0, (ox_g_per_min - intake_g_per_min)) * t_min


# ======================================================================
# 6. Accumulated structural damage (nonlinear, with recovery)
#    D_t = D_{t-1} + k*max(0, w-cap)^p - r*D_{t-1}
# ======================================================================
@dataclass
class DamageState:
    day: int
    load: float
    damage: float


def damage_series(loads: Sequence[float], k: float = 0.02, cap: float = 100.0,
                  p: float = 1.5, recovery: float = 0.08,
                  d0: float = 0.0) -> List[DamageState]:
    d = float(d0)
    out: List[DamageState] = []
    for i, w in enumerate(loads, start=1):
        overload = max(0.0, w - cap)
        d = d + k * overload ** p - recovery * d
        d = max(d, 0.0)
        out.append(DamageState(day=i, load=float(w), damage=d))
    return out


# ======================================================================
# 7. ACWR -- four algorithms
# ======================================================================
def _mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def acwr_rolling_coupled(loads: Sequence[float], acute: int = 7,
                         chronic: int = 28) -> List[Optional[float]]:
    """acute_window_sum / chronic_window_sum, chronic INCLUDES the acute days."""
    out: List[Optional[float]] = []
    for i in range(len(loads)):
        if i + 1 < chronic:
            out.append(None)
            continue
        acute_sum = sum(loads[i + 1 - acute:i + 1])
        chronic_sum = sum(loads[i + 1 - chronic:i + 1])
        chronic_mean = chronic_sum / chronic
        out.append(acute_sum / acute / chronic_mean if chronic_mean > 0 else None)
    return out


def acwr_rolling_uncoupled(loads: Sequence[float], acute: int = 7,
                           chronic: int = 28) -> List[Optional[float]]:
    """acute mean / chronic mean where chronic EXCLUDES the acute window."""
    out: List[Optional[float]] = []
    for i in range(len(loads)):
        if i + 1 < chronic:
            out.append(None)
            continue
        acute_mean = _mean(loads[i + 1 - acute:i + 1])
        chronic_mean = _mean(loads[i + 1 - chronic:i + 1 - acute])
        out.append(acute_mean / chronic_mean if chronic_mean > 0 else None)
    return out


def ewma(loads: Sequence[float], span_days: float) -> List[float]:
    """EWMA with a *span* parameter, lambda = 2/(N+1).

    This is the convention of Williams et al. (2017), the source used by the
    ACWR comparison literature -- NOT the exponential time-constant form.
    """
    if span_days <= 0:
        raise ValueError("ewma: span must be > 0")
    a = 2.0 / (span_days + 1.0)
    out: List[float] = []
    prev = 0.0
    for w in loads:
        prev = prev + (w - prev) * a
        out.append(prev)
    return out


def acwr_ewma(loads: Sequence[float], acute: int = 7,
              chronic: int = 28) -> List[Optional[float]]:
    a_series = ewma(loads, acute)
    c_series = ewma(loads, chronic)
    return [(a / c if c > 0 else None) for a, c in zip(a_series, c_series)]


def weekly_growth_flags(loads: Sequence[float],
                        threshold: float = 0.30) -> List[bool]:
    """Week-over-week total-load growth >= threshold."""
    weeks = [sum(loads[i:i + 7]) for i in range(0, len(loads) - 6, 7)]
    flags: List[bool] = []
    for i in range(len(weeks)):
        if i == 0 or weeks[i - 1] <= 0:
            flags.extend([False] * 7)
        else:
            flags.extend([((weeks[i] - weeks[i - 1]) / weeks[i - 1]) >= threshold] * 7)
    return flags[:len(loads)]


def acwr_flag_rate(series: Sequence[Optional[float]],
                   threshold: float = 1.5) -> Tuple[float, int]:
    vals = [v for v in series if v is not None]
    if not vals:
        raise ValueError("acwr_flag_rate: no valid days")
    n_flag = sum(1 for v in vals if v >= threshold)
    return n_flag / len(vals), len(vals)


def weekly_flag_rate(loads: Sequence[float], threshold: float = 0.30) -> float:
    flags = weekly_growth_flags(loads, threshold)
    if not flags:
        raise ValueError("weekly_flag_rate: no data")
    return sum(1 for f in flags if f) / len(flags)


# ---- synthetic, deterministic training history -----------------------
def synthetic_history(seed: int = 7, base: float = 60.0) -> List[float]:
    """Deterministic, realistic recreational history: 28 weeks, 3:1 loading.

    Weekly multipliers encode the textbook 3-build + 1-deload rhythm, with two
    hard blocks.  The post-deload reload is exactly the pattern ACWR is meant
    to flag, and is why the weekly-growth rule fires.  Fully deterministic
    (LCG jitter only) so the whole suite is reproducible.
    """
    mults = [
        1.0, 1.0, 0.6, 1.5, 1.0, 0.6, 1.5, 1.0,
        0.6, 2.0, 1.0, 1.0, 1.0, 0.6, 1.5, 1.0,
        0.6, 2.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0,
        1.0, 1.0, 1.0, 1.0,
    ]
    state = seed & 0x7FFFFFFF
    loads: List[float] = []
    for i in range(len(mults) * 7):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        jitter = ((state >> 8) % 21) - 10           # +/-10
        dow = i % 7
        if dow == 0:
            day = 0.35 * base                        # recovery day
        elif dow in (2, 5):
            day = 1.45 * base                         # quality days
        else:
            day = base + jitter
        loads.append(max(0.0, day * mults[i // 7]))
    return loads


# weeks whose multiplier is a hard block (used by F10's overload window)
SYNTH_OVERLOAD_WEEKS = (3, 6, 9, 14, 17)
SYNTH_STEADY_MAX_WEEK = 21      # steady window = weeks 0..(this-1) that are == 1.0


# ======================================================================
# 8. Cardiac drift
#    Core temperature rises with duration; HR rises ~11 bpm per +1 C.
#    drift(t) = (HR(t) - HR0) / HR0
# ======================================================================
def cardiac_drift_fraction(hours: float, hr_base: float = 160.0,
                           bpm_per_degc: float = 11.0,
                           core_rise_per_h: float = 0.45,
                           core_plateau_c: float = 1.0) -> float:
    """Fractional HR rise after `hours` at constant external load."""
    if hours < 0:
        raise ValueError("cardiac_drift: hours must be >= 0")
    core = min(core_rise_per_h * hours, core_plateau_c)
    return (bpm_per_degc * core) / hr_base
