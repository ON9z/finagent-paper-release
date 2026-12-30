"""
model_gear.py -- Running-shoe mechanics as a COMPUTABLE term in the marathon
training dynamics.

Owner: A7 (装备 / 跑鞋面) in team MARATHON-FORMAL.
Scope: docs/marathon/ext/gear/**   (this module NEVER writes anywhere)

Read-only reuse of A3, as required by the task:
    import model            # docs/marathon/sim/model.py  -- IMPORT ONLY
We never write docs/marathon/sim/**.  The coupling into A3 goes through A3's own
public entry `model.impulse_response(loads, ...)`: a shoe changes the metabolic
cost of a given EXTERNAL session, i.e. it scales the load input `w_t`; we let A3
propagate that.  (See `loads_with_shoe` / `a3_ctl_steady`.)

Design rule inherited from the team goal (docs/marathon/GOAL.md):
    a layer earns its place only if it produces a NUMBER that a published number
    can falsify.  Nothing here is an adjective: every claim is an equation, a
    monotonicity constraint on a derivative, or an inequality with a tolerance.

--------------------------------------------------------------------------------
UNITS
    Base dimensions L (length), M (mass), T (time); everything else is derived
    from UNIT_BASE, and every equation is checked by `check_dimensions()`.
    `%` / `AU` / `rad` / `1` are DECLARED dimensionless -- a declared blindness,
    not a claim (see README "定义域与已知盲区").

PROVENANCE TIERS (same vocabulary as A3's sim/README.md)
    CANON  : first-hand abstract read 2026-10-16 (Europe PMC / Crossref REST)
    SECOND : value taken from a secondary document inside this repo
    CALIB  : the number is an INPUT to this model, fitted to a CANON value --
             the fact that pins it therefore has NO independent falsification
             power, and says so
    ASSUME : no source found -- an explicit modelling assumption
    UNCITED: no first-hand source obtained -- written as UNCITED, NEVER as
             "no literature exists"
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional, Sequence, Tuple

# ----------------------------------------------------------------------
# Read-only import of A3's simulator (docs/marathon/sim/model.py).
# If it cannot be imported we record WHY; callers must degrade to ERROR (rc=2),
# never to a silent PASS -- "did not run" is not "passed".
# ----------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM_DIR = os.path.join(os.path.dirname(os.path.dirname(_HERE)), "sim")

A3_IMPORT_ERROR: Optional[str] = None
M = None
try:                                                       # pragma: no cover
    if _SIM_DIR not in sys.path:
        sys.path.insert(0, _SIM_DIR)
    import model as M                                   # noqa: F401  (A3, read-only)
except Exception as _exc:                                   # noqa: BLE001
    M = None
    A3_IMPORT_ERROR = f"{type(_exc).__name__}: {_exc}"


# ======================================================================
# 1. Unit algebra (dimensions, NOT scale)
# ======================================================================
_SUP = {"⁰": 0, "¹": 1, "²": 2, "³": 3, "⁴": 4,
        "⁵": 5, "⁶": 6, "⁷": 7, "⁸": 8, "⁹": 9, "⁻": -1}

UNIT_BASE: Dict[str, Dict[str, int]] = {
    "1": {}, "%": {}, "AU": {}, "rad": {}, "pct": {},
    "g": {"M": 1}, "kg": {"M": 1},
    "m": {"L": 1}, "mm": {"L": 1}, "km": {"L": 1}, "cm": {"L": 1},
    "s": {"T": 1}, "ms": {"T": 1}, "min": {"T": 1}, "h": {"T": 1},
    "day": {"T": 1}, "wk": {"T": 1},
    "J": {"M": 1, "L": 2, "T": -2}, "kJ": {"M": 1, "L": 2, "T": -2},
    "N": {"M": 1, "L": 1, "T": -2}, "kN": {"M": 1, "L": 1, "T": -2},
    "W": {"M": 1, "L": 2, "T": -3},
    "L": {"L": 3}, "mL": {"L": 3}, "kPa": {"M": 1, "L": -1, "T": -2},
    "step": {}, "bpm": {"T": -1},
}


class UnitError(ValueError):
    pass


def _pow_dim(base: Dict[str, int], k: int) -> Dict[str, int]:
    return {d: k * e for d, e in base.items() if k * e}


def _mul(a: Dict[str, int], b: Dict[str, int], sign: int = 1) -> Dict[str, int]:
    out = dict(a)
    for d, e in b.items():
        out[d] = out.get(d, 0) + sign * e
    return {d: e for d, e in out.items() if e}


def _factor_dim(tok: str) -> Dict[str, int]:
    """`m` / `mL` / `kg⁻¹` / `1` -> dimension vector (superscripts only)."""
    tok = tok.strip()
    if not tok:
        raise UnitError("empty unit factor")
    name, k, i = tok, 1, len(tok)
    while i > 1:
        ch = tok[i - 1]
        if ch == "⁻":
            name, k = tok[:i - 1], -1
            break
        if ch in _SUP:
            name, k = tok[:i - 1], _SUP[ch]
            i -= 1
            continue
        break
    if name not in UNIT_BASE:
        raise UnitError(f"unknown unit token {name!r} in {tok!r}")
    return _pow_dim(UNIT_BASE[name], k)


def dim_of(unit: str) -> Dict[str, int]:
    """`·` products, one `/` level.

    `mL·kg⁻¹·m⁻¹` -> {'L':2,'M':-1}   (matches A2's RE)
    `N·m·rad⁻¹`   -> {'M':1,'L':2,'T':-2}
    """
    if not unit or not unit.strip():
        raise UnitError("empty unit string")
    s = unit.replace(" ", "")
    if s.count("/") > 1:
        raise UnitError(f"more than one '/' level in {unit!r}")
    num, den = s.split("/") if "/" in s else (s, "")
    d: Dict[str, int] = {}
    for tok in [t for t in num.split("·") if t]:
        d = _mul(d, _factor_dim(tok), +1)
    for tok in [t for t in den.split("·") if t]:
        d = _mul(d, _factor_dim(tok), -1)
    return d


def dim_str(d: Dict[str, int]) -> str:
    return "1" if not d else "·".join(f"{k}^{v}" for k, v in sorted(d.items()))


# ======================================================================
# 2. The shoe as a set of quantities (unit + measurement protocol)
# ======================================================================
@dataclass(frozen=True)
class Q:
    sym: str
    name: str
    kind: str          # control | state | observable | derived
    unit: str
    protocol: str
    tier: str
    source: str


SHOE_CONTROL: Tuple[Q, ...] = (
    Q("LBS", "纵向弯曲刚度 longitudinal bending stiffness", "control", "N·m·rad⁻¹",
      "三点弯曲：绕足横轴(跖趾关节线)加载，取力矩–角度曲线 0–20° 段的斜率；≥3 试样取均值",
      "CANON",
      "Kim et al. 2026 Front Bioeng Biotechnol 14:1797727 doi:10.3389/fbioe.2026.1797727"
      " —— 三点弯曲 FEA 建模 LBS；原文：过高 LBS 会削弱表现并可能增加损伤风险"),
    Q("m_shoe", "单只鞋质量", "control", "g",
      "电子天平，单只（左右取均值）；⛔ 必须写明鞋码，跨码比较无效",
      "CANON",
      "Rodrigo-Carranza 2020 Front Physiol 11:573660 doi:10.3389/fphys.2020.573660"
      "（+100 g/只 条件）"),
    Q("stack_h", "堆叠高度(后跟) stack height", "control", "mm",
      "World Athletics 口径：地面→鞋内底后跟面，垂直于鞋底平面",
      "CANON",
      "Kettner 2026 Sports Med Open 12:51 doi:10.1186/s40798-026-01020-1"
      "（逐字：'World Athletics imposed a 40 mm limit'）"),
    Q("DROP", "跟差 heel-to-toe drop", "control", "mm",
      "同 stack_h 协议测前掌堆叠高度；DROP = 后跟 − 前掌",
      "ASSUME", "协议由本模块定义（WA 只给后跟口径）；数值无一手出处"),
    Q("ER", "能量回馈率 energy return", "control", "%",
      "循环压缩：ER = 卸载释放能量 / 加载吸收能量 × 100；McCulloch 2026 在 0.25 s⁻¹ "
      "应变率下测单轴拉伸/受限+无受限压缩/简单剪切；整鞋级标准为 ASTM F1976"
      "（⚠ 本次只核到它被文献引用，⛔ 未读标准原文）",
      "CANON",
      "McCulloch, Delp & Kuhl 2026 Eng Comput 42:175 doi:10.1007/s00366-026-02398-y"
      "（实测 ER 83.3±1.5% vs 88.9±1.8%）"),
    Q("EPS_eff", "压缩下有效泊松比", "state", "1",
      "受限压缩下的侧向变形比；超低密度弹性体泡沫实测 ≈ 0",
      "CANON", "McCulloch 2026 同上（'effective Poisson's ratio close to zero'）"),
    Q("has_plate", "是否含刚性嵌入板", "control", "1",
      "0/1；WA 规则限一块嵌入板",
      "UNCITED", "⛔ 未核：WA 的 40 mm 与单板条款本次只从 Kettner 2026 的转述读到"),
    Q("mileage_km", "该双鞋累计里程", "state", "km",
      "同一跑者的累计跑步距离（手表/APP）",
      "UNCITED",
      "Waśkiewicz 2025 Front Bioeng Biotechnol 13:1642555 doi:10.3389/fbioe.2025.1642555"
      "（定性：鞋材在比赛条件下退化）；⛔ 衰减系数【未标定】"),
)

SHOE_DERIVED: Tuple[Q, ...] = (
    Q("ETA_meta", "meta-elastic 传递效率", "derived", "1",
      "**自建**：中底回弹能量中在支撑相窗口内被送回质心、替代肌肉负功的那一份；"
      "可观测代理 = k_leg 与 GCT 的联动（Needles 2026 三鞋同向共变）",
      "ASSUME", "自建；⛔ 无一手标定值 —— 只作【结构项】入场，不对外产生预测"),
    Q("c_shoe", "鞋的代谢代价乘子", "derived", "1",
      "该鞋单位距离代谢代价 / 参照鞋单位距离代谢代价；由 LBS/m/stack/ER 算出（§4）",
      "ASSUME", "本模块定义"),
    Q("delta_re", "经济性改善量 = 1 − c_shoe", "derived", "1",
      "与 A2 的 RE 相容：RE_shoe = RE_ref / (1 − delta_re)",
      "ASSUME", "本模块定义"),
)

SHOE_OBS: Tuple[Q, ...] = (
    Q("GCT", "触地时间", "observable", "ms",
      "可穿戴/惯性传感器（A2 已有符号，本模块沿用 A2 协议，不另发明）",
      "SECOND", "A2-ontology-units.md（⚠ 与 CAD 高度共线）"),
    Q("k_leg", "腿刚度", "observable", "kN·m⁻¹",
      "跑台测力台：峰值 GRF / 腿长压缩量",
      "CANON", "Needles 2026 EJAP 126(8):4507-4519 doi:10.1007/s00421-026-06257-y"),
    Q("vLT2", "乳酸阈速度", "observable", "m·min⁻¹",
      "A2 协议：递增试验插值 / 30 min 计时后段配速",
      "SECOND", "A2-ontology-units.md"),
)

ALL_GEAR_Q: Tuple[Q, ...] = SHOE_CONTROL + SHOE_DERIVED + SHOE_OBS
SYMBOL_UNITS: Dict[str, str] = {q.sym: q.unit for q in ALL_GEAR_Q}
SYMBOL_UNITS.update({
    "LBS_opt": "N·m·rad⁻¹", "LBS_ref": "N·m·rad⁻¹", "G_max": "1",
    "alpha_mass": "1/g", "p_v": "1", "c_stack": "1/mm", "g_er": "1",
    "ER_ref": "%", "ER_max": "%", "stack_ref": "mm", "m_ref": "g",
    "k_gct": "1", "k_kleg": "1",
    # ⚠ 单位解析器支持「· 链 + 一层 /」，⛔ 不支持括号。
    # `rad/(N·m)` 要写成等价的平铺形式 `rad·N⁻¹·m⁻¹`（见 README 已知盲区）。
    "a_plate": "1", "b_plate": "rad·N⁻¹·m⁻¹",
    "m_add": "g", "v": "m·min⁻¹", "delta_v": "m·min⁻¹", "GCT_0": "ms",
    "t_race": "min", "t_race_shoe": "min", "w_t": "AU", "w_t_shoe": "AU",
    "P_mass": "1", "P_stack": "1", "G_plate": "1", "G_foam": "1",
})

# ---- published constants, verbatim from the first-hand abstracts ---------
PUB_RC_MASS_85 = 0.0740     # CANON  RC2020: control -> +100 g/shoe, @85% VT2
PUB_RC_MASS_95 = 0.1021     # CANON  RC2020: same, @95% VT2
PUB_RC_V85, PUB_RC_V95 = 0.85, 0.95
PUB_RC_TTE_PCT = 0.22       # CANON  RC2020: TTE ~22% (~42 s) shorter with +100 g
PUB_HOOG_NP_NS = 0.0416     # CANON  Hoogkamer 2018: NP vs NS, MASS-MATCHED
PUB_HOOG_NP_AB = 0.0401     # CANON  Hoogkamer 2018: NP vs AB, MASS-MATCHED
PUB_MCC_ER_LO, PUB_MCC_ER_HI = 83.3, 88.9        # CANON  McCulloch 2026
PUB_MCC_ER_LO_SD, PUB_MCC_ER_HI_SD = 1.5, 1.8
PUB_ALEXE_VLT2_LO, PUB_ALEXE_VLT2_HI = 0.5, 0.6  # CANON  Alexe 2026, km/h
PUB_NEEDLES = (             # CANON  Needles 2026, AFT vs traditional spikes
    ("NDF", 2.1, 6.1, 1.5),   # (shoe, dRE %, dk_leg %, dGCT %)
    ("OCS", 2.3, 4.5, 2.2),
    ("NVN", 1.9, 8.9, 2.3),
)

# ---- the mass ANCHOR: an independent consensus, NOT RC2020's point estimate ----
# ⚠⚠ 2026-10-16 订正（本条由一次【样本外】对拍抓出，见 facts GG10）：
#   旧实现把 alpha_mass 锚在 RC-2020 的【点估计】7.40%/100 g 上。
#   独立试验 Franz 2012 (PMID 22367745) 给出 "~1% per 100 g per foot"，
#   独立试验 Coifman, Kram & Riemer 2024 (PMID 37659891) 给出 11%/1000 g（男, 足）。
#   ⚠ 归属订正（2026-10-16）：这篇 2024 Appl Ergon 的作者是 Coifman/Kram/Riemer，
#     ⛔ 不是 Rodrigo-Carranza —— 初稿按作者姓氏前缀把两者混成一个名字，
#     而那是【真有其人】的同域作者 ⇒ 错得看不出来。常量因此从 PUB_RC24_* 改名
#     PUB_COIF24_*（名字会到处被读，⛔ 不能留一个指着错人的标识符）。
#   ⇒ 旧锚点把量级高估约 7.4×。根因 = 拿【一个试验的点估计】当【通用量级】的校准目标。
#   ⛔⛔ 这里曾写过一条【已撤回】的理由：「RC-2020 的 95% CI ≈ [1.36, 13.44] pp，它其实不排斥 ~1%」。
#     数算对了，读法错了：下界 1.36 > 1.0 ⇒ 它【排除】1%（按最保守的 r=0 口径也是如此；
#     换成任何正相关区间只会更窄）。⇒ 那句话【不构成】换锚点的理由，⛔ 不许再引用。
#   ⇒ 真理由：旁边有两条独立研究说 ~1%（Franz 2012；Coifman 2024 男 1.10%），
#     RC-2020 的 7.40% 是三条里的离群值 ⇒ 它被降格为【发表冲突的一方】，见 README §7。
#   ⇒ 现在：量级锚在独立共识上；p_v 仍取自 RC-2020 的【比值】（比值对共模偏置免疫，
#     ⚠ 而这条"免疫"本身是【未测的 ASSUME】，已记 U9）。
#   ⭐ 旧锚点没有被删：它 = ALPHA_RC_POINT_ESTIMATE，并充当 GG10 的【具名坏输入】
#     ⇒ 那次证伪被永久接进自证回路，⛔ 不是被抹掉。
PUB_FRANZ_PCT_PER_100G = 0.0100    # CANON  Franz 2012 PMID 22367745 逐字:
                                   #   "~1% for each 100 g added per foot"
PUB_FRANZ_VREL_ANCHOR = 0.85       # ASSUME Franz 不报 VT2；其 3.35 m/s 视为阈下
PUB_COIF24_FOOT_PCT_PER_1000G_M = 0.11   # CANON PMID 37659891 男, foot (@3 m/s)
PUB_COIF24_FOOT_PCT_PER_1000G_F = 0.16   # CANON 同, 女
PUB_COIF24_VREL = 0.80             # ASSUME 其 3 m/s 视为阈下
PUB_GEAR_INDEP_TOL_PP = 0.030      # ⭐ 预注册兜底容差（README §10.3，⛔ 事后不许改）

_P_V = math.log(PUB_RC_MASS_95 / PUB_RC_MASS_85) / math.log(PUB_RC_V95 / PUB_RC_V85)
ALPHA_RC_POINT_ESTIMATE = PUB_RC_MASS_85 / (100.0 * PUB_RC_V85 ** _P_V)
_ALPHA = PUB_FRANZ_PCT_PER_100G / (100.0 * PUB_FRANZ_VREL_ANCHOR ** _P_V)


# ======================================================================
# 3. Parameters
# ======================================================================
@dataclass
class GearParams:
    # -- structural switches (used as named bad inputs; §facts BAD_INPUTS) --
    plate_shape: str = "interior"  # "interior" | "monotone"
    wire: str = "load"             # "load" | "off" | "inverted"
    ordinary_lbs: Tuple[float, float] = (15.0, 18.0)   # GG7 ordinary-shoe pair
    needles: Tuple[Tuple[str, float, float, float], ...] = PUB_NEEDLES
    loo_tol_pp: float = 0.50       # GG6 tolerance, in percentage points
    hoog_delta: float = PUB_HOOG_NP_NS   # GG5's published delta_re (bad-input knob)
    unit_overrides: Dict[str, str] = field(default_factory=dict)   # GG0

    # -- D2 plate: interior optimum (ASSUME shape; CANON sign) -----------
    lbs_opt: float = 45.0          # ASSUME  optimum LBS (N·m·rad⁻¹)
    lbs_ref: float = 15.0          # ASSUME  reference-shoe LBS; plate term == 0 here
    g_plate_max: float = PUB_HOOG_NP_NS   # CALIB -> Hoogkamer 2018 (GG1)

    # -- D1 mass: additive, super-linear in relative intensity -----------
    alpha_mass: float = _ALPHA     # CALIB  1/g, -> Franz 2012 独立共识（见上）
                                   #   ⛔ 旧值 ALPHA_RC_POINT_ESTIMATE 是【已被证伪】
                                   #   的口径，现只作 GG10 的具名坏输入
    p_v: float = _P_V              # CALIB  强度指数 -> RC 2020 的【比值】（ASSUME 共模）
    m_ref: float = 210.0           # ASSUME  reference shoe mass (g/shoe)

    # -- D4 stack: ZERO effect on economy (conforms to the published null)
    c_stack: float = 0.0           # CONFORM -> Kettner 2026 / Alexe 2026 (GG8)
    stack_ref: float = 30.0        # ASSUME
    load_impact_pct_maximalist: float = 0.107    # CANON Alexe 2026 (injury axis)
    load_rate_pct_maximalist: float = 0.123      # CANON Alexe 2026 (injury axis)
    load_rate_sign_kettner: float = -1.0         # CANON Kettner 2026 (⚠ CONFLICT)

    # -- D3 foam ---------------------------------------------------------
    g_er: float = 0.0              # ASSUME  NOT fitted (see GG4 / README 归口)
    er_ref: float = 55.0           # ASSUME
    er_max: float = 100.0          # physical ceiling

    # -- observable couplings --------------------------------------------
    k_gct_per_re: float = 0.0      # ASSUME; GG6 shows a single slope is falsified
    k_kleg_per_re: float = 0.0     # ASSUME

    # -- control law ------------------------------------------------------
    theta_spec: float = 0.15       # ASSUME  specificity-block trigger
    m_cap_km: float = 400.0        # ASSUME  durability cap on the plated pair
    v_spec_rel: float = 0.90       # ASSUME

    # -- evaluation conditions -------------------------------------------
    ref_vlt2_kmh: float = 12.0     # ASSUME  reference threshold speed (GG5)
    mass_matched: bool = True      # Hoogkamer's comparison WAS mass-matched


@dataclass(frozen=True)
class Shoe:
    name: str
    m_shoe: float        # g / shoe
    lbs: float           # N·m·rad⁻¹
    stack_h: float       # mm
    er: float            # %
    has_plate: bool = False
    mileage_km: float = 0.0


CLASS_S0, CLASS_S1, CLASS_S2 = "S0", "S1", "S2"

DEMO_SHOES: Dict[str, Shoe] = {
    # ── 鞋类字母表（控制律的输出） ────────────────────────────────────
    CLASS_S0: Shoe("S0  厚底(38mm) 无碳板训练鞋 310 g", 310.0, 15.0, 38.0, 55.0, False, 120.0),
    "S0t":    Shoe("S0t 薄底(24mm) 无碳板训练鞋 310 g [质量配对]", 310.0, 15.0, 24.0, 55.0, False, 120.0),
    "S0l":    Shoe("S0l 薄底(24mm) 无碳板训练鞋 290 g [轻 20 g]", 290.0, 15.0, 24.0, 55.0, False, 120.0),
    CLASS_S1: Shoe("S1  碳板 + 高回弹竞速鞋 210 g", 210.0, 45.0, 39.0, 88.9, True, 60.0),
    CLASS_S2: Shoe("S2  轻量平底 170 g", 170.0, 12.0, 18.0, 50.0, False, 40.0),
}


# ======================================================================
# 4. The dynamics
# ======================================================================
def _raw_plate(x: float) -> float:
    """raw(x) = 1 − (x−1)², x = LBS/LBS_opt.  Interior optimum at x = 1."""
    return 1.0 - (x - 1.0) ** 2


def plate_term(lbs: float, p: GearParams) -> float:
    """D2.  G_plate = G_max · [raw(x) − raw(x_ref)] / [1 − raw(x_ref)]   [1]

    Normalised so `plate_term(lbs_ref) == 0` (the reference shoe earns nothing)
    and `plate_term(lbs_opt) == G_max`.

    d/dLBS = G_max/[1−raw(x_ref)] · (−2(x−1)/LBS_opt)
      => benefit rises for LBS < LBS_opt, falls for LBS > LBS_opt,
      => net HARM for x > 2 (an over-stiff plate is worse than a plain shoe).
    Exactly one sign change.
    """
    x, xr = lbs / p.lbs_opt, p.lbs_ref / p.lbs_opt
    if p.plate_shape == "monotone":
        # the NAIVE model: "stiffer is always better" -- no optimum at all.
        # Only reachable as a named bad input (facts_gear.BAD_INPUTS["GG3"]).
        return p.g_plate_max * (1.0 - math.exp(-lbs / p.lbs_opt))
    denom = 1.0 - _raw_plate(xr)
    if denom == 0.0:
        raise ValueError("plate_term: degenerate LBS_ref (denominator 0)")
    return p.g_plate_max * (_raw_plate(x) - _raw_plate(xr)) / denom


def d_plate_d_lbs(lbs: float, p: GearParams) -> float:
    if p.plate_shape == "monotone":
        return p.g_plate_max * math.exp(-lbs / p.lbs_opt) / p.lbs_opt
    xr = p.lbs_ref / p.lbs_opt
    denom = 1.0 - _raw_plate(xr)
    return -2.0 * p.g_plate_max * (lbs / p.lbs_opt - 1.0) / (p.lbs_opt * denom)


def mass_term(m_add: float, v_rel: float, p: GearParams) -> float:
    """D1.  P_mass = alpha_mass · m_add · v_rel^p_v   [1]   (m_add in g)

    alpha_mass in 1/g ⇒ dimensionless product.  alpha_mass > 0, p_v > 0 ⇒
    strictly worse with mass, and MORE so at higher relative intensity: the
    intensity coupling is MEASURED (RC 2020), not asserted.
    """
    if v_rel <= 0:
        raise ValueError("mass_term: v_rel must be > 0")
    return p.alpha_mass * m_add * (v_rel ** p.p_v)


def stack_term(stack_h: float, p: GearParams) -> float:
    """D4.  P_stack = c_stack · max(0, stack_h − stack_ref)   [1]

    Economy axis ONLY.  c_stack = 0 conforms to the published null (no
    significant running-economy effect of sole thickness).
    """
    return p.c_stack * max(0.0, stack_h - p.stack_ref)


def foam_term(er: float, p: GearParams) -> float:
    """D3.  G_foam = g_er · max(0, ER − ER_ref).  ER > er_max is rejected."""
    if er > p.er_max:
        raise ValueError(f"foam_term: ER={er}% > ceiling {p.er_max}%")
    return p.g_er * max(0.0, er - p.er_ref)


def cost_multiplier(shoe: Shoe, p: GearParams, v_rel: float = 1.0) -> float:
    """c_shoe: metabolic cost per metre, relative to the reference shoe."""
    m_add = 0.0 if p.mass_matched else (shoe.m_shoe - p.m_ref)
    return (1.0
            + mass_term(m_add, v_rel, p)
            + stack_term(shoe.stack_h, p)
            - plate_term(shoe.lbs, p)
            - foam_term(shoe.er, p))


def re_gain(shoe: Shoe, p: GearParams, v_rel: float = 1.0) -> float:
    """delta_re = 1 − c_shoe  (positive = better economy)."""
    return 1.0 - cost_multiplier(shoe, p, v_rel)


def loading_signature(shoe: Shoe, p: GearParams) -> Dict[str, float]:
    """The INJURY axis, deliberately kept OFF the economy axis.

    ⚠ Both 2026 reviews are stored so the CONFLICT between them is visible in
    the output instead of being averaged into a single number.
    """
    maximalist = max(0.0, shoe.stack_h - p.stack_ref) > 0.0 and not shoe.has_plate
    return {
        "impact_load_pct_alexe": p.load_impact_pct_maximalist if maximalist else 0.0,
        "loading_rate_pct_alexe": p.load_rate_pct_maximalist if maximalist else 0.0,
        "loading_rate_sign_kettner": p.load_rate_sign_kettner if maximalist else 0.0,
    }


# ---- economy gain -> speed / time -------------------------------------
def speed_gain(v: float, delta_re: float) -> float:
    """Same metabolic rate, better economy: v' = v/(1 − delta_re).  Δv in m/min."""
    if not -1.0 < delta_re < 1.0:
        raise ValueError("speed_gain: delta_re out of range")
    return v / (1.0 - delta_re) - v


def implied_vlt2_kmh(delta_re: float, target_dv_kmh: float) -> float:
    """Which vLT2 makes the model produce this published absolute gain?

    Δv = v/(1−δ) − v = v·δ/(1−δ)   =>   v = Δv·(1−δ)/δ
    """
    if not 0.0 < delta_re < 1.0:
        raise ValueError("implied_vlt2_kmh: delta_re must be in (0,1)")
    return target_dv_kmh * (1.0 - delta_re) / delta_re


def time_gain_frac(delta_re: float) -> float:
    """Fraction of race time saved at fixed metabolic cost: −δ/(1+δ)."""
    return -delta_re / (1.0 + delta_re)


def race_time_with_shoe(t_base_min: float, delta_re: float) -> float:
    return t_base_min * (1.0 + time_gain_frac(delta_re))


# ---- coupling into A3 -------------------------------------------------
def loads_with_shoe(loads: Sequence[float], c_shoe: float) -> List[float]:
    """The whole coupling: the SAME external session costs `c_shoe` as much."""
    return [c_shoe * w for w in loads]


def a3_trace(loads: Sequence[float], c_shoe: float = 1.0) -> List["M.DayState"]:
    if M is None:
        raise RuntimeError(f"A3 model unavailable: {A3_IMPORT_ERROR}")
    return M.impulse_response(loads_with_shoe(loads, c_shoe), tau1=42.0, tau2=12.0)


def a3_ctl_steady(loads: Sequence[float], c_shoe: float = 1.0) -> float:
    tr = a3_trace(loads, c_shoe)
    if not tr:
        raise ValueError("a3_ctl_steady: empty load sequence")
    return tr[-1].ctl


def a3_synthetic_loads(seed: int = 7, base: float = 60.0) -> List[float]:
    if M is None:
        raise RuntimeError(f"A3 model unavailable: {A3_IMPORT_ERROR}")
    return M.synthetic_history(seed=seed, base=base)


# ======================================================================
# 5. THE CONTROL LAW -- "when to wear the carbon plate"
# ======================================================================
V_SPEC_BASE, V_SPEC_PEAK, V_SPEC_TAU = 0.02, 0.30, 3.0


def v_frac_hi(t_to_race_wk: float) -> float:
    """Fraction of weekly volume run at >= 0.90·vLT2 vs weeks-to-race.

    ASSUME-shaped: this is a PLAN model, not a published relation.  It exists so
    the switch time is DERIVED from the plan shape, not asserted.
    """
    return min(1.0, max(0.0, V_SPEC_BASE
                       + (V_SPEC_PEAK - V_SPEC_BASE) * math.exp(-t_to_race_wk / V_SPEC_TAU)))


def t_switch_wk(p: GearParams) -> float:
    """First week (counting back from the race) whose specific volume reaches
    `theta_spec`.  Derived from `v_frac_hi`, never asserted."""
    if p.theta_spec <= V_SPEC_BASE:
        return float("inf")
    if p.theta_spec >= V_SPEC_PEAK:
        return 0.0
    return -V_SPEC_TAU * math.log((p.theta_spec - V_SPEC_BASE) / (V_SPEC_PEAK - V_SPEC_BASE))


HIGH_SPEED_SESSIONS = ("REP", "SPRINT", "ACC", "STRIDES")   # A2 SES_type


def control_law(ses_type: str, v_rel: float, is_race: bool, t_to_race: float,
                shoe_mileage_km: Dict[str, float], p: GearParams) -> Tuple[str, str]:
    """s*(u) = shoe class.  Returns (class, which rule fired).

    HARD gate first -- the plated pair is mileage-budgeted (durability):
        S1 unavailable for TRAINING once mileage >= m_cap_km.
        A race is EXEMPT from the cap (you still race in your best shoe).
        ⚠ That exemption is a DECISION, not a measurement -- written down as such.
    Then, first match wins:
        R1 is_race                         -> S1
        R2 V_frac_hi(t) >= theta_spec      -> S1   [specificity block]
        R3 SES_type in HIGH_SPEED_SESSIONS -> S2
        R4 otherwise                       -> S0
    """
    if is_race:
        return CLASS_S1, "R1 比赛日（里程上限豁免 —— 这是决定，不是测量）"
    if shoe_mileage_km.get(CLASS_S1, 0.0) >= p.m_cap_km:
        return CLASS_S0, (f"R0 硬闸：S1 已 {shoe_mileage_km.get(CLASS_S1):.0f} km "
                          f">= 上限 {p.m_cap_km:.0f} km ⇒ 训练不可用 S1")
    if v_frac_hi(t_to_race) >= p.theta_spec:
        return CLASS_S1, (f"R2 专项块：V_frac_hi({t_to_race:.1f} wk)="
                          f"{v_frac_hi(t_to_race):.3f} >= {p.theta_spec:.2f}")
    if ses_type in HIGH_SPEED_SESSIONS:
        return CLASS_S2, f"R3 高速课型 {ses_type}"
    return CLASS_S0, "R4 默认：厚底无碳板训练鞋"


def _dv_kmh(a: Shoe, b: Shoe, p: GearParams) -> float:
    """Speed difference (km/h) between two shoes at vLT2, INSIDE ONE regime.

    Both shoes are evaluated under the SAME params.  Mixing a mass-matched shoe
    with a non-matched one would silently attribute a MASS difference to the
    wrong cause -- it did, in the first version of this function.
    """
    v = p.ref_vlt2_kmh * 1000.0 / 60.0
    return (speed_gain(v, re_gain(a, p)) - speed_gain(v, re_gain(b, p))) * 60.0 / 1000.0


def law_forced_difference(p: GearParams) -> List[Dict[str, str]]:
    """GOAL R2: a mapping must state what it FORBIDS and what measurable
    difference it FORCES.  Each entry carries its own falsifier.

    ⚠ 2026-10-16 订正：原版把量级同时报在「A = RC-2020 点估计」与「B = 系数/10」两个口径下，
    因为当时那个 ~1%/100 g 的常引值【取不到一手出处】。现在它取到了（Franz 2012 逐字；
    PMID 37659891 实测）⇒ 两个口径塌缩成一个：**装船的系数就是独立共识**。
    旧的（已被证伪的）口径没有被删，它继续作为对照报出（pOld）—— 读者需要看到
    那个 7× 的错若留在模型里会把可测差别放大成什么。
    """
    s1, s0, s0t, s0l = (DEMO_SHOES[CLASS_S1], DEMO_SHOES[CLASS_S0],
                        DEMO_SHOES["S0t"], DEMO_SHOES["S0l"])
    pM = replace(p, mass_matched=True)                    # Hoogkamer 2018 design
    pNow = replace(p, mass_matched=False)                 # as shipped
    pOld = replace(p, mass_matched=False,
                   alpha_mass=ALPHA_RC_POINT_ESTIMATE)    # ⛔ 已证伪口径，仅作对照
    dv_match = _dv_kmh(s1, s0, pM)
    dv_now, dv_old = _dv_kmh(s1, s0, pNow), _dv_kmh(s1, s0, pOld)
    dv_thick_thin = _dv_kmh(s0, s0t, pM)                  # ONLY the stack differs
    dv_20g = _dv_kmh(s0l, s0, pNow)
    dv_20g_old = _dv_kmh(s0l, s0, pOld)
    d1 = re_gain(s1, p)
    return [
        {"id": "FD1",
         "claim": (f"S1 vs S0 的阈值速度差 @vLT2={p.ref_vlt2_kmh:.0f} km/h -- "
                   f"质量配对时 {dv_match:+.3f} km/h (delta_re={d1*100:.2f}%)；"
                   f"把质量也计入（装船口径）落 {dv_now:+.3f} km/h；"
                   f"⛔ 已被证伪的旧口径会给出 {dv_old:+.2f} km/h "
                   f"({dv_old/max(abs(dv_now),1e-9):.1f}x) —— 这个倍数就是 GG10 若没抓到时"
                   f"会一直留在模型里的错"),
         "published": (f"经济性 2.6-4.2% (Alexe 2026, 14 研究)；"
                       f"vLT2 +{PUB_ALEXE_VLT2_LO} 到 +{PUB_ALEXE_VLT2_HI} km/h"),
         "falsified_if": ("同一天同协议阈值测试：质量配对的 S1 vs S0 若 <= +0.2 km/h "
                           "(板/中底通道无效)，或若 > +1.0 km/h (质量通道被夸大)")},
        {"id": "FD2",
         "claim": (f"只有【厚度】不同且质量配对时 S0 vs S0t 的 delta_v = "
                   f"{dv_thick_thin:+.4f} km/h -- 恰好 0，且在任何质量口径下都成立；"
                   f"对照：只有【20 g】不同时 S0l vs S0 给 {dv_20g:+.4f} km/h (非 0；"
                   f"⛔ 旧口径会把它夸大到 {dv_20g_old:+.4f})"),
         "published": "鞋底厚度对经济性无显著效应 (Kettner 2026；Alexe 2026 碳板鞋垫零效应)",
         "falsified_if": "质量配对的 厚底 vs 薄底 出现 >= +0.3 km/h (= 厚度真的买到了经济性)"},
        {"id": "FD3",
         "claim": (f"同配速下穿 S1 使 A3 的日负载 w_t 下降 {d1*100:.2f}% => 42 d CTL "
                   f"同比例下降 (与质量口径无关：S1 是 210 g = 参照质量)"),
         "published": "可直接从平台读出的 A2 CTL (42 d EWMA)",
         "falsified_if": "配速不变而 CTL 不变 (= 鞋没有接线进动力学)"},
    ]


# ======================================================================
# 6. Dimension check (a real residual, not a label)
# ======================================================================
EQUATIONS: Tuple[Tuple[str, str, str, str], ...] = (
    ("E1", "1", "( 1 )", "ER 定义：无量纲"),
    ("E2", "P_mass", "( alpha_mass · m_add )",
     "⭐ 若 alpha_mass 写成纯数（丢掉 1/g）⇒ RHS 带 M ⇒ 变红"),
    ("E3", "G_plate", "( G_max )", "plate 项是分数"),
    ("E4", "P_stack", "( c_stack · stack_h )", "⭐ c_stack 单位 1/mm，乘 mm 回无量纲"),
    ("E5", "G_foam", "( g_er · ER )", "ER 以 % 计（%∈1）"),
    ("E6", "c_shoe", "( 1 + P_mass + P_stack - G_plate - G_foam )",
     "⭐ 四项必须同量纲，否则加法不合法"),
    ("E7", "delta_v", "( v · 1 )", "v' = v/(1−d) ⇒ 增量同量纲"),
    ("E8", "GCT_0", "( GCT · ( 1 + k_gct ) )", "GCT 联动"),
    ("E9", "k_leg", "( k_leg · ( 1 + k_kleg ) )", "腿刚度联动"),
    ("E10", "w_t_shoe", "( c_shoe · w_t )", "接线到 A3：鞋只能通过无量纲 c_shoe 改负载"),
    ("E11", "LBS_opt", "( a_plate / ( 2 · b_plate ) )",
     "⭐⭐ 最有价值的一条：b_plate 单位 rad/(N·m) ⇒ 1/b 才是 N·m·rad⁻¹；写成纯数就红"),
    ("E12", "t_race_shoe", "( t_race · 1 )", "成绩换算为时间"),
    ("E13", "1", "( ER / ER_max )", "ER 上限无量纲"),
)


def _eval_expr(expr: str, units: Dict[str, str]) -> Dict[str, int]:
    """Evaluate `( tok op tok ... )` where tok = symbol | integer, op ∈ {·, /, +, −}.

    A symbol's dimension comes from `units`, so changing a symbol's DECLARED unit
    changes the residual -- that is what makes this a real check.
    An integer coefficient is dimensionless and therefore invisible, exactly like
    A2's own E10 (`0.01 / W`).
    """
    s = expr.strip()
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1]
    s = s.replace("·", ".")
    toks: List[str] = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            i += 1
            continue
        if ch in "+-./()":
            toks.append(ch)
            i += 1
            continue
        j = i
        while j < len(s) and not s[j].isspace() and s[j] not in "+-./()":
            j += 1
        toks.append(s[i:j])
        i = j
    terms: List[Tuple[int, Dict[str, int]]] = []
    cur_sign, pending, div_next = 1, {}, False
    for t in toks:
        if t == "/":                           # division applies to the NEXT symbol
            div_next = True
            continue
        if t in "+-":
            if pending:
                terms.append((cur_sign, pending))
                pending = {}
            cur_sign = 1 if t == "+" else -1
            continue
        if t in (".", "(", ")"):
            continue
        if t.isdigit():
            continue                           # numeric coefficient: dimensionless
        if t not in units:
            raise UnitError(f"unknown symbol {t!r} in {expr!r}")
        pending = _mul(pending, dim_of(units[t]), -1 if div_next else +1)
        div_next = False
    if pending:
        terms.append((cur_sign, pending))
    dims: Dict[str, int] = {}
    for sgn, d in terms:
        dims = _mul(dims, d, sgn)
    return dims


def check_dimensions(units: Optional[Dict[str, str]] = None) -> List[str]:
    """Residuals for EQUATIONS.  A symbol that cannot be parsed is reported as a
    residual (loud), NEVER skipped (silent) -- 'did not run' is not 'passed'."""
    units = dict(SYMBOL_UNITS) if units is None else units
    errs: List[str] = []
    for eid, lhs, rhs, note in EQUATIONS:
        try:
            dl, dr = _eval_expr(lhs, units), _eval_expr(rhs, units)
        except UnitError as exc:
            errs.append(f"[DIM] {eid}: {exc}  ({note})")
            continue
        if dl != dr:
            errs.append(f"[DIM] {eid}: 量纲不合 LHS={dim_str(dl)} ≠ RHS={dim_str(dr)}  ({note})")
    return errs


# ======================================================================
# 7. Monotonicity constraints (the model's structural assertions)
# ======================================================================
def monotonicity_violations(p: GearParams) -> List[str]:
    bad: List[str] = []
    d = 1e-4

    # (a) heavier is worse, strictly, at every relative intensity
    for v_rel in (0.7, 0.85, 1.0, 1.1):
        for m in (180.0, 210.0, 260.0, 320.0):
            if mass_term(m + d, v_rel, p) <= mass_term(m, v_rel, p):
                bad.append(f"[MONO-a] 质量代价在 m={m}, v_rel={v_rel} 未递增")

    # (b) exactly ONE sign change in dG/dLBS (interior optimum)
    grid = [i * p.lbs_opt / 30.0 for i in range(1, 91)]        # x in (0.033, 3.0]
    signs: List[int] = []
    for lb in grid:
        g = d_plate_d_lbs(lb, p)
        s = 1 if g > 0 else (-1 if g < 0 else 0)
        if s and (not signs or signs[-1] != s):
            signs.append(s)
    changes = sum(1 for a, b in zip(signs, signs[1:]) if a != b)
    if changes != 1:
        bad.append(f"[MONO-b] dG/dLBS 变号 {changes} 次，应为恰好 1（内点最优）")

    # (c) stack height alone must not buy economy
    for st in (20.0, 30.0, 40.0, 55.0):
        if stack_term(st, p) < -1e-12:
            bad.append(f"[MONO-c] 堆叠高度 {st} mm 买到了经济性（文献：无显著效应）")

    # (d) higher ER must not hurt, all else equal
    for er in (55.0, 70.0, 85.0, 95.0):
        if foam_term(er + 1.0, p) < foam_term(er, p) - 1e-12:
            bad.append(f"[MONO-d] 更高 ER 在 {er}% 被惩罚")

    # (e) the shoe must be able to come out BOTH beneficial and harmful
    pm = replace(p, mass_matched=False)
    good = re_gain(DEMO_SHOES[CLASS_S1], p)
    heavy = re_gain(Shoe("heavy S1", 420.0, 45.0, 39.0, 88.9, True, 60.0), pm, v_rel=1.15)
    if good <= 0.0:
        bad.append(f"[MONO-e] 参照竞速鞋不是增益（delta_re={good:+.4f}）")
    if heavy >= 0.0:
        bad.append(f"[MONO-e] 没有任何可容许的鞋是有害的（delta_re={heavy:+.4f}）"
                   f" —— 只能说「更好」的模型无法被证伪")
    return bad


def with_params(p: GearParams, **kw) -> GearParams:
    """Pure parameter patch (no global state, so a probe cannot leak)."""
    return replace(p, **kw)


def report_lines(p: Optional[GearParams] = None) -> List[str]:
    p = p or GearParams()
    out = [f"A3 import: {'OK  ' + _SIM_DIR if M is not None else 'FAILED -- ' + str(A3_IMPORT_ERROR)}"]
    pm = replace(p, mass_matched=False)
    for cls in (CLASS_S0, "S0t", "S0l", CLASS_S1, CLASS_S2):
        s = DEMO_SHOES[cls]
        c, cm = cost_multiplier(s, p), cost_multiplier(s, pm)
        out.append(f"  {cls:3s} m={s.m_shoe:4.0f} g LBS={s.lbs:4.1f} stack={s.stack_h:3.0f} mm"
                   f" ER={s.er:5.1f}% plate={int(s.has_plate)}"
                   f" | 质量配对 delta_re={1-c:+.4f}"
                   f" | 对 210g 参照 delta_re={1-cm:+.4f}")
    return out
