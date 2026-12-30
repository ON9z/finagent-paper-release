"""
facts_durability.py -- 耐久性（physiological resilience）面的**事实**与其双向负控。

11 条事实 D1..D11，每条：
  · `sim` / `published` / `tol` 是**逐腿的字典**（键=腿标签）⇒ 覆盖是**腿粒度**字段；
  · `leg_tier` 逐腿标 provenance：CALIB / CONFORM / REPRO / PRED / LIMIT / UNVERIFIED
    （⛔ 不写在散文里 —— 本仓纪律：每个能力必须**落成字段**）；
  · `BAD_INPUTS[Dx]`  = 具名坏输入（必须让该事实变红）；
  · `NOOP_INPUTS[Dx]` = **无关扰动**（该事实必须**逐位不变**，且该扰动必须真的动过别的量）。

── provenance 的四个层级（沿模板）────────────────────────────────────
  REPRO  该数**没有**被用来拟合任何参数 ⇒ 是货真价实的跨源检验
  CALIB  该数被用来**解**一个常数 ⇒ 只剩残差，**不是**证据
  CONFORM 参数是**看着这个数**设的 ⇒ 只算量级相容，⛔ 不算证据
  PRED   模型自己的**可证伪预测**（还没有对照数据）
  LIMIT  一条**量化的局限**，自带 `self_retires_when`（缺的机制补上后它会红）
  UNVERIFIED 来自综述转述、一手未核 ⇒ 只作**相容性记录**，⛔ 不作证据（准则 08）
"""
from __future__ import annotations

import math
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import model_durability as D            # noqa: E402

RED_STATUSES = ("FAIL", "ERROR", "SKIP")


# ======================================================================
# 0. FactResult —— ⭐ 每个能力都是一个**字段**
# ======================================================================
@dataclass
class FactResult:
    id: str
    name: str
    source: str
    tier: str                                  # 该事实的**主**层级
    status: str                                # PASS / FAIL / ERROR / SKIP
    sim: Dict[str, Any]                        # 逐腿：模型值
    published: Dict[str, Any]                  # 逐腿：文献值
    tol: Dict[str, str]                        # 逐腿：容许带
    detail: str = ""
    leg_tier: Dict[str, str] = field(default_factory=dict)   # ⭐ 逐腿 provenance
    legs_out: Tuple[str, ...] = ()             # 本次出带的腿
    self_retires_when: str = ""
    # ---- 双向负控（由 control_audit 填）----
    bad_input_count: int = 0
    reddened_count: int = 0
    legs_reddened: int = 0                     # ⭐ **腿粒度**的红数
    legs_total: int = 0
    legs_reddened_false: int = 0               # ⭐ 无关扰动下**误红**的腿数（应为 0）
    fail_count: int = 0
    noop_count: int = 0
    noop_green_count: int = 0
    legs_scale_immune: int = 0                 # 单位/尺度扰动下**纹丝不动**的腿数
    legs_scale_total: int = 0
    reddened: bool = True
    noop_ok: bool = True
    perturbation_real: bool = True
    witness: str = ""
    control_note: str = ""

    @property
    def n_legs(self) -> int:
        return len(self.sim)


def _res(fid: str, name: str, source: str, tier: str,
         checks: List[Tuple[str, float, float, float, Any, str]],
         detail: str = "", self_retires_when: str = "") -> FactResult:
    """checks: [(leg_label, sim_value, lo, hi, published_value, leg_tier), ...]

    ⭐ 逐腿判定：`lo <= sim <= hi` 才算该腿在带内。**任何一条腿出带 ⇒ 整条事实 FAIL**。
    ⛔ `nan` 的 sim ⇒ 该腿记 `SKIP`（**判不了**，⛔ 不是通过）。
    """
    sim: Dict[str, Any] = {}
    pub: Dict[str, Any] = {}
    tol: Dict[str, str] = {}
    lt: Dict[str, str] = {}
    out: List[str] = []
    n_skip = 0
    for label, val, lo, hi, pv, ltr in checks:
        sim[label] = val
        pub[label] = pv
        tol[label] = "[%g, %g]" % (lo, hi)
        lt[label] = ltr
        if isinstance(val, float) and val != val:      # nan
            n_skip += 1
            continue
        if not (lo <= val <= hi):
            out.append(label)
    if n_skip and not out:
        status = "SKIP"
    else:
        status = "FAIL" if out else "PASS"
    return FactResult(fid, name, source, tier, status, sim, pub, tol, detail,
                      leg_tier=lt, legs_out=tuple(out), self_retires_when=self_retires_when)


def legs_out_of_band(r: FactResult) -> List[str]:
    """从**结果对象本体**再判一次（⛔ 不采信 `r.legs_out` 这个缓存字段）——
    与 strength 包同形：缓存与真值不一致时以重算为准。"""
    out = []
    for label, val in r.sim.items():
        if isinstance(val, float) and val != val:
            continue
        lo, hi = _parse_tol(r.tol[label])
        if not (lo <= val <= hi):
            out.append(label)
    return out


def _parse_tol(s: str) -> Tuple[float, float]:
    a, b = s.strip("[]").split(",")
    return float(a), float(b)


def fmt(d: Dict[str, Any], nd: int = 4) -> str:
    parts = []
    for k, v in d.items():
        if isinstance(v, float):
            parts.append("%s=%s" % (k, ("nan" if v != v else ("%.*f" % (nd, v)))))
        else:
            parts.append("%s=%s" % (k, v))
    return "{ " + ", ".join(parts) + " }"


# ======================================================================
# 1. 事实
# ======================================================================
def _pub(p, key: str) -> float:
    return p.pub[key]


# ---------------------------------------------------------------- D1
def d1_re_trajectory(p) -> FactResult:
    """RE 的退化的**形状**：锚在 90 min，**120 min 是样本外**。"""
    ctx = D.CTX_HIGH
    d90 = D.decline_pct("RE", 90.0, ctx, p)
    d120 = D.decline_pct("RE", 120.0, ctx, p)
    abs120 = D.det_at("RE", 120.0, ctx, p)
    pub_abs_pair = (_pub(p, "re_abs_120") / _pub(p, "re_abs_15") - 1.0) * 100.0
    chk = [
        ("RE@90_anchor", d90, 4.15, 4.25, _pub(p, "re_90"), "CALIB"),
        ("RE@120_oos", d120, 4.80, 6.80, _pub(p, "re_120"), "REPRO"),
        ("RE@120_abs", abs120, 223.0, 233.0, _pub(p, "re_abs_120"), "REPRO"),
        ("RE@120_from_ABS_pair_oos", d120, 5.00, 7.00, pub_abs_pair, "REPRO"),
    ]
    det = ("⭐ gamma_RE 是**设计值 1.0**（SMSS 逐字 'more linearly with time'），"
           "rho_RE 只锚在 90 min ⇒ 120 min 那条腿是**真样本外**：模型 %.4f%% vs 文献报的 "
           "%.4f%%，差 %.4f pp ｜ 同一条腿对**论文自己的绝对值对**(%g -> %g) 隐含的 "
           "%.6f%% 差 %.6f pp。⚠ 文献自身两种说法相差 %.4f pp ⇒ 本包把两者**都**列成腿。"
           % (d120, _pub(p, "re_120"), abs(d120 - _pub(p, "re_120")),
              _pub(p, "re_abs_15"), _pub(p, "re_abs_120"),
              pub_abs_pair, abs(d120 - pub_abs_pair),
              abs(_pub(p, "re_120") - pub_abs_pair)))
    return _res("D1", "RE 的退化轨迹（90 min 锚 · 120 min 样本外）",
                D.PUB_SMS70076, "REPRO", chk, det)


# ---------------------------------------------------------------- D2
def d2_shape_linear_vs_curved(p) -> FactResult:
    """形状：RE 线性 vs V̇O2peak 加速。⭐ 设计值 gamma_RE=1.0 必须与数据隐含的 1.12198 相容。"""
    ctx = D.CTX_HIGH
    implied_re = math.log(_pub(p, "re_120") / _pub(p, "re_90")) / math.log(4.0 / 3.0)
    ratio = (D.decline_pct("VO2peak", 120.0, ctx, p) / D.decline_pct("RE", 120.0, ctx, p))
    pub_ratio = _pub(p, "vo2_120") / _pub(p, "re_120")
    chk = [
        ("gamma_RE_design_vs_implied", p.gamma("RE"), 0.75, 1.25, implied_re, "CONFORM"),
        ("gamma_VO2peak", p.gamma("VO2peak"), 2.80, 2.96, D.LEGS["VO2peak"].gamma, "CALIB"),
        ("accel_ratio_VO2_over_RE@120", ratio, 1.15, 1.35, pub_ratio, "REPRO"),
    ]
    det = ("⭐ 「RE 线性」是**结构断言**：设计值 1.0 与数据隐含的 %.6f 差 %.6f —— "
           "**在带内**（这是这条断言唯一可能变红的途径：把 gamma_scale 拧走）。"
           "gamma_VO2peak=%.6f 是**解出来的**（CALIB，剩余自由度 0，⛔ 不是证据）；"
           "真正可证伪的是**比值**那条腿：模型 %.6f vs 文献 %.6f。"
           % (implied_re, abs(p.gamma("RE") - implied_re), D.LEGS["VO2peak"].gamma,
              ratio, pub_ratio))
    return _res("D2", "轨迹形状：RE 近线性 · V̇O2peak 加速", D.PUB_SMS70076 + " ; " + D.PUB_JONES,
                "CONFORM", chk, det)


# ---------------------------------------------------------------- D3
def d3_london_cohort_cross_leg(p) -> FactResult:
    """**跨腿、跨队列**：同一个 κ 用在三条腿上，看哪条对得上。"""
    ctx = D.CTX_LOW
    vo2_90 = D.decline_pct("VO2peak", 90.0, ctx, p)
    slt_90 = D.decline_pct("sLT", 90.0, ctx, p)
    re_90 = D.decline_pct("RE", 90.0, ctx, p)
    pub_vo2 = (1 - _pub(p, "london_vo2_post90") / _pub(p, "london_vo2_fresh")) * 100.0
    pub_slt = (1 - _pub(p, "london_slt_post90") / _pub(p, "london_slt_fresh")) * 100.0
    chk = [
        ("VO2peak@90_london", vo2_90, 5.70, 5.95, pub_vo2, "CALIB"),
        ("sLT@90_london", slt_90, 4.00, 7.50, pub_slt, "REPRO"),
        ("RE_london_gap_pp", abs(re_90 - _pub(p, "london_re_90")), 3.0, 1e9,
         ">= 3 (LIMIT)", "LIMIT"),
    ]
    det = ("⭐ 三条腿**共用一个** κ（只由 V̇O2max 驱动）：V̇O2peak 腿是 κv 的**解**（CALIB），"
           "sLT 腿是**跨腿样本外**（模型 %.4f%% vs 文献 %.4f%%，高估 %.4f×），"
           "RE 腿**对不上**：模型 %.4f%% vs 文献「unchanged (p>0.05)」⇒ 差 %.4f pp 且**方向相反**。"
           "⚠ 这是本包目前**最大的一处不一致**，也是「单一标量 κ」被**第二次**证伪"
           "（第一次见 D5）。"
           % (slt_90, pub_slt, slt_90 / pub_slt, re_90, abs(re_90 - _pub(p, "london_re_90"))))
    return _res("D3", "跨腿一致性（伦敦马拉松队列：低 V̇O2peak、高 RE 韧性）",
                D.PUB_EJSC70073, "REPRO", chk, det,
                self_retires_when="κ 拆成**逐腿**之后（RE 腿有自己的 κ 通道），"
                                  "`RE_london_gap_pp` 会掉到 3 pp 以下 ⇒ 本条自废。")


# ---------------------------------------------------------------- D4
def d4_fitness_channel(p) -> FactResult:
    """κ 的**体能通道**：V̇O2max 越低，同一个 90 min 衰减越大。"""
    vo2_smss = D.decline_pct("VO2peak", 90.0, D.CTX_HIGH, p)
    vo2_lon = D.decline_pct("VO2peak", 90.0, D.CTX_LOW, p)
    chk = [
        ("VO2peak@90_smss", vo2_smss, 3.00, 3.20, _pub(p, "vo2_90"), "CALIB"),
        ("VO2peak@90_london", vo2_lon, 5.70, 5.95,
         (1 - _pub(p, "london_vo2_post90") / _pub(p, "london_vo2_fresh")) * 100.0, "CALIB"),
        ("kappa_vo2_exp", p.kappa_vo2_exp, 5.60, 6.20, D.DurabilityParams.kappa_vo2_exp, "CALIB"),
        ("vo2_fresh_ratio", p.kappa_ref_vo2 / _pub(p, "london_vo2_fresh"), 1.05, 1.20,
         D.PUB["smss_vo2_ref"] / D.PUB["london_vo2_fresh"], "CONFORM"),
    ]
    det = ("两条腿**都是** CALIB：κv 就是被它们解出来的（自由度 0）。⭐ 本条真正可证伪的地方是"
           "「**同一条腿、同一个时长、两个队列**」这个**配对结构** —— 它把队列差异与腿差异、"
           "时长差异分开了（若把 London 的 90 min 换成 60 min 再比，κv 会变成 %.4f ⇒ 见 §未核）。"
           % (math.log(((1 - D.PUB["london_vo2_post90"] / D.PUB["london_vo2_fresh"]) * 100) / 3.1)
              / math.log(63.1 / 56.7) * 1.0))
    return _res("D4", "κ 的体能通道（V̇O2max 63.1 vs 56.7，同腿同时长）",
                D.PUB_SMS70076 + " ; " + D.PUB_EJSC70073, "CALIB", chk, det)


# ---------------------------------------------------------------- D5
def d5_longrun_channel_sign(p) -> FactResult:
    """⭐ **符号检验**：按成绩配对后，**体能通道单独预测的方向是反的**。"""
    obs = _pub(p, "re_sdt_90") / _pub(p, "re_ldt_90")
    kS = D.kappa("RE", D.CTX_SDT, p)
    kL = D.kappa("RE", D.CTX_LDT, p)
    fS = (p.kappa_ref_vo2 / _pub(p, "msse_vo2_sdt")) ** p.kappa_vo2_exp
    fL = (p.kappa_ref_vo2 / _pub(p, "msse_vo2_ldt")) ** p.kappa_vo2_exp
    chk = [
        ("obs_ratio_SDT_over_LDT", obs, 1.50, 2.50, 6.0 / 3.1, "REPRO"),
        ("model_ratio_BOTH_channels", kS / kL, 1.50, 2.50, 6.0 / 3.1, "CALIB"),
        ("model_ratio_FITNESS_ONLY", fS / fL, 0.00, 0.999,
         "< 1.0 ⇒ **方向相反**", "PRED"),
    ]
    det = ("⭐ 配对研究：SDT 的 V̇O2max **更高**（58.9 vs 56.6）却退化**更多**（6.0%% vs 3.1%%）。"
           "**只**有体能通道时模型给 %.6f < 1 ⇒ **符号是反的**；加上周最长跑通道后 model 给 "
           "%.6f，与观测 %.6f 一致。⇒ 「κ 只有一个标量、且只由体能驱动」这条假设被**证伪**。"
           "⚠ 诚实声明：加上 long-run 通道后的**比值**是 CALIB（κlr 由它解出）⇒ 只有**符号**"
           "那条腿是 PRED 级内容。"
           % (fS / fL, kS / kL, obs))
    return _res("D5", "κ 的周最长跑通道（SDT/LDT 配对 · **符号检验**）",
                D.PUB_MSSE3840, "REPRO", chk, det)


# ---------------------------------------------------------------- D6
def d6_sex_is_per_leg(p) -> FactResult:
    """⭐ **κ 必须逐腿**：3 h 处 **TT** 的性别差 = 10×，而 **RE** 的性别差 = 0。"""
    gap_re = (D.decline_pct("RE", 180.0, D.CTX_F, p)
              - D.decline_pct("RE", 180.0, D.CTX_M, p))
    ratio_tt = (D.decline_pct("TT", 180.0, D.CTX_F, p)
                / D.decline_pct("TT", 180.0, D.CTX_M, p))
    # ⭐ 判别子：把 κ 折叠成跨腿标量时，RE 上会**凭空长出**一个性别差
    p_bad = D.DurabilityParams(**{**{k: getattr(p, k)
                                     for k in p.__dataclass_fields__},
                                  "kappa_single_leg": True})
    gap_re_single = (D.decline_pct("RE", 180.0, D.CTX_F, p_bad)
                     - D.decline_pct("RE", 180.0, D.CTX_M, p_bad))
    chk = [
        ("RE_sex_gap_pp@180", gap_re, -0.50, 0.50, 0.0, "REPRO"),
        ("TT_sex_ratio_F_over_M@180", ratio_tt, 0.05, 0.20,
         _pub(p, "tt_female_180") / _pub(p, "tt_male_180"), "CALIB"),
        ("single_kappa_RE_gap_pp", abs(gap_re_single), 1.00, 1e9,
         "> 1 pp ⇒ **单一 κ 会凭空造出 RE 性别差**", "PRED"),
    ]
    det = ("⭐ 文献：女 **TT** 退化只有男的 1/10（-1%% vs -10%%），而 **RE 退化男女相同**。"
           "模型里 RE 的性别差 = %r（因为 sex 通道**只**挂在 TT/NM 腿上）；"
           "把 κ 折叠成单一标量后 RE 的性别差变成 %.5f pp ⇒ 与文献**直接冲突**。"
           "⚠ `TT_sex_ratio` 那条腿是 CALIB（κ_sex 由它解出），可证伪的是**并列结构**"
           "（RE 的 0 与 TT 的 0.1 必须**同时**成立）。" % (gap_re, abs(gap_re_single)))
    return _res("D6", "κ 必须**逐腿**（性别通道只作用在 TT/NM 上）", D.PUB_SMS70299,
                "REPRO", chk, det)


# ---------------------------------------------------------------- D7
def d7_kappa_spread(p) -> FactResult:
    """Jones 的**个体离散**：2 h 后 CP 平均降 10%，跨度 <1% .. ~32%。"""
    cp120 = D.decline_pct("CP", 120.0, D.CTX_HIGH, p)
    span = p.kappa_spread_max / p.kappa_spread_min
    lo_cp = p.kappa_spread_min * cp120
    hi_cp = p.kappa_spread_max * cp120
    mean_ratio = cp120 / _pub(p, "jones_cp_mean")
    chk = [
        ("CP_mean@120", cp120, 9.90, 10.10, _pub(p, "jones_cp_mean"), "CALIB"),
        ("CP_individual_span_x", span, 31.9, 32.1,
         _pub(p, "jones_cp_max") / _pub(p, "jones_cp_min"), "CONFORM"),
        ("CP_individual_lo", lo_cp, 0.99, 1.01, _pub(p, "jones_cp_min"), "CONFORM"),
        ("CP_individual_hi", hi_cp, 31.9, 32.1, _pub(p, "jones_cp_max"), "CONFORM"),
        ("CP_would_be_zero_at_kappa", p.kappa_spread_min, 0.01, 1e9,
         "> 0（文献下限是 <1%，⛔ 不是 0）", "CONFORM"),
        # ⭐ 计数闸（带**分母**）：有几条**独立**的文献证据说明 κ 不是单一标量
        ("n_kappa_directions", float(p.n_kappa_directions), 3.0, 3.0,
         "= 3 / 3（long-run · sex · cohort）", "REPRO"),
    ]
    det = ("⚠ **诚实声明**：跨度端点 [%.2f, %.2f] 是我**照着** Jones 的 <1%%..~32%% **设**的 "
           "⇒ 这四条腿全是 CONFORM，**不是**证据。本条的真实内容有两条："
           "① κ 的下限**严格为正** ⇒ 模型里**不存在**「完全不退化」的个体（若把 "
           "kappa_spread_min 设成 0，`CP_would_be_zero_at_kappa` 会红）；"
           "② Jones 是**骑行 CP**、本包是**跑步**腿部 ⇒ 它的唯一用途是给 κ 的**量级**兜底，"
           "⛔ 不能拿来当跑步腿的验证。" % (p.kappa_spread_min, p.kappa_spread_max))
    return _res("D7", "κ 的个体离散（Jones 2024 · 骑行 CP @2 h）", D.PUB_JONES,
                "CONFORM", chk, det)


# ---------------------------------------------------------------- D8
def d8_measurability(p) -> FactResult:
    """⭐ **哪条腿测得出**：把「可识别」做成**三值**，并把「测不出」做成一个**时长**。"""
    ctx = D.CTX_HIGH
    te_lo_re, te_hi_re = D.measurable_pct("RE", p)
    te_lo_vo, te_hi_vo = D.measurable_pct("VO2peak", p)
    snr_re = abs(D.decline_pct("RE", 90.0, ctx, p)) / te_hi_re
    # ⭐ 用**最有利**的 TE 读法（te_lo）来断「测不出」——这是**强**的那一侧
    snr_vo_fav = abs(D.decline_pct("VO2peak", 90.0, ctx, p)) / te_lo_vo
    mi_vo = D.min_identifiable_minutes("VO2peak", p)
    mi_slt = D.min_identifiable_minutes("sLT", p)
    # ⚠ min_identifiable_minutes 返回 (t_at_te_hi, t_at_te_lo) —— 先高后低（与 sort 方向相反）。
    #   我第一版按 (lo, hi) 解包，于是判据恒为 0（=恒假）⇒ D8 在好配置下也红。
    t_at_te_hi_slt, t_at_te_lo_slt = (mi_slt if mi_slt else (float("nan"), float("nan")))
    crosses = 1.0 if (t_at_te_lo_slt == t_at_te_lo_slt
                      and t_at_te_lo_slt < 90.0 < t_at_te_hi_slt) else 0.0
    no_te = float(sum(1 for k in D.LEG_KEYS if D.measurable_pct(k, p)[0] != D.measurable_pct(k, p)[0]))
    # ⭐ ICC（个体间可分辨性）是**另一个**测量学量，⛔ 不与 TE 混。见 model.icc_band 的 docstring。
    n_icc_hi = float(sum(1 for k in D.LEG_KEYS
                         if D.icc_band(k, p)[0] == D.icc_band(k, p)[0]
                         and D.icc_band(k, p)[0] >= 0.5))
    icc_re_lo = D.icc_band("RE", p)[0]
    chk = [
        ("snr_RE@90", snr_re, 1.00, 1e9, "> 1 ⇒ 可识别", "REPRO"),
        ("snr_VO2peak@90_at_FAVOURABLE_te", snr_vo_fav, 0.00, 0.999,
         "< 1 ⇒ 即使按最有利读法也**测不出**", "REPRO"),
        ("min_ident_VO2peak_t_hi", mi_vo[0], 90.0, 1e9, "> 90 min", "REPRO"),
        ("min_ident_VO2peak_t_lo", mi_vo[1], 90.0, 1e9, "> 90 min", "REPRO"),
        ("sLT_band_straddles_90min", crosses, 1.0, 1.0, "= 1 ⇒ 90 min 处**判不了**", "LIMIT"),
        ("legs_without_any_TE", no_te, 3.0, 3.0, "= 3 / %d" % len(D.LEG_KEYS), "LIMIT"),
        # ⭐ ICC 那条**计数腿**带分母：六条腿里只有 RE 的 ICC 下界 ≥ 0.5
        ("n_legs_with_ICC_lo_ge_0.5", n_icc_hi, 1.0, 1.0,
         "= 1 / %d（只有 RE）" % len(D.LEG_KEYS), "REPRO"),
        ("RE_ICC_lo", icc_re_lo, 0.50, 0.55, 0.52, "CONFORM"),
    ]
    det = ("⭐ TE 的**读法**在文献里没有声明（EJSC 70178 只写 'TE: 3.5-4.6'）⇒ 本包把 TE 记成"
           "**带**，并把可识别性做成三值。结论（**跨读法稳健**）：RE 在 90 min 处**可识别**"
           "（SNR %.3f）；**V̇O2peak 即使按最有利的 TE 读法也测不出**（SNR %.3f < 1），"
           "它的最小可识别时长 = [%.2f, %.2f] min，**两端都 > 90**；sLT 的带**横跨 90 min**"
           "（%.2f ~ %.2f）⇒ **判不了**；TT / FU_LT / CP 三条腿**根本没发表过**变化量的 TE ⇒ "
           "一律**判不了**（%d/%d）。⛔ 「判不了」⛔ 不写成「不可识别」。"
           "另：ICC（能不能分辨**个体之间**）是**第三个**量 —— 六条腿里只有 RE 的 ICC "
           "下界 ≥ 0.5（= %.2f）⇒ 「RE 的退化**能被稳定测出**」这句话只在 RE 上成立。"
           % (snr_re, snr_vo_fav, mi_vo[0], mi_vo[1],
              t_at_te_lo_slt, t_at_te_hi_slt, int(no_te), len(D.LEG_KEYS), icc_re_lo))
    return _res("D8", "**哪条腿测得出**：三值可识别性 + 最小可识别时长",
                D.PUB_EJSC70178 + " ; " + D.PUB_SMS70080, "LIMIT", chk, det,
                self_retires_when="文献补齐 TT / FU_LT / CP 的**变化量** TE，或 EF 报告 sLT 的 TE 单位"
                                  "⇒ `legs_without_any_TE` 与 `sLT_band_straddles_90min` 会红。")


# ---------------------------------------------------------------- D9
def d9_cohort_band(p) -> FactResult:
    """**队列均值带** vs **个体带**：队列带必须**严格窄于**个体带（否则模型被证伪）。"""
    ctx = D.CTX_HIGH
    lo_ind = p.kappa_spread_min * p.rho_pct("RE")      # 0.1 * 4.2
    hi_ind = p.kappa_spread_max * p.rho_pct("RE")      # 3.2 * 4.2
    mod = {
        "smss": D.decline_pct("RE", 90.0, D.CTX_HIGH, p),
        "msse_LDT": D.decline_pct("RE", 90.0, D.CTX_LDT, p),
        "msse_SDT": D.decline_pct("RE", 90.0, D.CTX_SDT, p),
    }
    # ⚠⚠ **本包最贵的一处自查**：EJSC 70073 的 RE 腿**只有 p 值、没有点估计**，
    #    PUB["london_re_90"] 里那个 0.0 是个**占位符**。我第一版把它当队列值扔进 min()
    #    ⇒ 那条「队列最小值掉到个体带之外」的 LIMIT **是被占位符满足的**，⛔ 不是证据
    #    （准则 06 同族：一条判据若能被一个占位值满足，它就量不到它声称在量的东西）。
    #    现在把它**记成一个具名的、可喂靶的、会自废的字段**（见 self_retires_when）。
    london_re = _pub(p, "london_re_90")
    is_placeholder = 1.0 if london_re == 0.0 else 0.0
    n_point = len(mod) + (1 - int(is_placeholder))
    # ⚠ 观察值必须读 p.pub，⛔ 不能用上面那个**模型算出来**的 mod 字典冒充观察。
    #   （第一版我拿了 cohorts[...] 的 max = 15.42 —— 那是我自己模型的输出 —— 冒充观察 ⇒ 判据恒假。）
    obs_max = max(_pub(p, "re_90"), _pub(p, "re_sdt_90"), _pub(p, "re_ldt_90"))
    mod_max = max(mod.values())
    mod_min = min(mod.values())
    declared_ok = 1.0 if int(p.n_studies_re_band) == len(mod) + 1 else 0.0
    chk = [
        ("OBS_cohort_max_over_individual_hi", obs_max / hi_ind, 0.05, 1.00,
         obs_max, "REPRO"),
        ("MODEL_cohort_max_over_individual_hi", mod_max / hi_ind, 1.0, 1e9,
         "> 1 ⇒ 模型自己造出的队列值**冲出**了它自己的个体带", "LIMIT"),
        ("n_cohorts", float(len(mod) + 1), 4.0, 4.0,
         "= 4（3 个模型队列 + 1 个文献队列）", "REPRO"),
        # ⭐ 「我说有 4 个队列」与「代码里真的有 4 个」必须一致（分母不许是自述）
        ("n_cohorts_declared_equals_coded", declared_ok, 1.0, 1.0,
         "= 1 ⇒ 声明的队列数 == 实际编入的队列数", "CONFORM"),
        ("individual_band_lo", lo_ind, 0.40, 0.44, 0.42, "CONFORM"),
        ("individual_band_hi", hi_ind, 13.40, 13.50, 13.44, "CONFORM"),
        ("n_cohorts_with_point_estimate", float(n_point), 3.0, 3.0,
         "= 3 / 4（london 的 RE 腿只有 p 值）", "LIMIT"),
        ("min_point_estimate_over_individual_lo", mod_min / lo_ind, 1.0, 1e9,
         "> 1 ⇒ 有**点估计**的队列全都落在个体带内", "REPRO"),
        ("london_RE_is_placeholder_zero", is_placeholder, 1.0, 1.0,
         "= 1 ⇒ 该腿**只有 p 值**，PUB 里的 0.0 是占位符 ⛔ 不是观测", "LIMIT"),
        # ⭐ κlr 的**锚点**是承重的：把 kappa_ref_lr 从 100 挪到 200，本条腿从 0.5271 掉到 0.1249
        ("kappa_lr_anchor_is_load_bearing", mod["smss"] / mod["msse_LDT"], 0.50, 0.55,
         "= 0.5271（参照队列 / LDT 队列）", "CONFORM"),
        ("extrap_180min_RE_pct", D.decline_pct("RE", 180.0, ctx, p), 7.0, 16.0,
         "7-16 —— ⛔ **未核**（综述转述）", "UNVERIFIED"),
    ]
    det = ("⭐ 两条腿问的是**两个不同的东西**，⛔ 别混："
           "① **观察**到的队列最大 %.4f 是否落在个体带 [%.4f, %.4f] 内 ⇒ %.4f **< 1，成立**；"
           "② 而**模型自己**造出的队列最大 %.4f ⇒ %.4f **> 1，装不下**。"
           "⚠⚠ 第 ② 条是本包**第三处**「单一全局 κ 跨度不够用」的证据"
           "（前两处：D5 符号、D6 凭空长出的 RE 性别差）—— 当队列的**训练特征**被折进 κ 之后，"
           "它要求 κ≈%.3f，而 Jones 给的个体上限只有 %.2f。"
           "⚠ 另一条：**队列最小值**（有点估计的三条）%.4f 是**在**个体带内的（%.4f > 1）"
           "—— 我第一版把 london 腿的**占位符 0.0** 当成队列值，于是那条 LIMIT 是**占位符**满足的。"
           "⛔ 现改为具名字段 `london_RE_is_placeholder_zero`。"
           "⚠ 最后一条腿的区间来自**综述转述**，一手**未核** ⇒ 只作相容性记录，⛔ 不作证据（准则 08）。"
           % (obs_max, lo_ind, hi_ind, obs_max / hi_ind, mod_max, mod_max / hi_ind,
              mod_max / (hi_ind / p.kappa_spread_max), p.kappa_spread_max, mod_min,
              mod_min / lo_ind))
    return _res("D9", "队列均值带 ⊂ 个体带？ + 180 min 外推的相容性",
                # ⚠ 本条的腿跨**四个**来源，⛔ 只写 Jones 会让「个体带」的出处冒充全部出处：
                #   个体带 [0.42, 13.44] ← Jones 2024；3 个队列 ← SMSS 70076 / MSSE 3991；
                #   london 腿 ← EJSC 70073；180 min 那条 ← 综述转述（UNVERIFIED）。
                D.PUB_JONES
                + " ; cohort 值来自 " + D.PUB_SMS70076 + " 与 " + D.PUB_MSSE3840
                + " ; london 腿来自 " + D.PUB_EJSC70073
                + " ; <UNVERIFIED: A2-DOMAINS-EXTERNAL-20261016.md §2.1>", "REPRO", chk, det,
                self_retires_when="EJSC 70073（或任何一手研究）报告 RE 的**点估计** ⇒ "
                                  "`london_RE_is_placeholder_zero` 与 `n_cohorts_with_point_estimate` "
                                  "会红，本条自废并重解。")


# ---------------------------------------------------------------- D10
def d10_unit_invariance(p) -> FactResult:
    """**单位不变性**：相对退化是无量纲的 ⇒ 换单位表达**逐位**不变。

    ⚠ 本条的坏输入**必须是 `p.abs_add_units`** —— 我第一版把绝对项**写死成字面量**
    (`abs_add=10.0`) 塞进探测器那条腿，于是喂靶面上的 `abs_add_units` **根本不在本事实的
    通路上**：喂 `{"abs_add_units": 0.0}` 时本事实**纹丝不动**（准则 09：接线 ≠ 生效）。
    现在三条腿都读参数，那条「加绝对项」的探测腿则用**字面量** —— 它量的是
    「**参数说的**绝对项」与「**字面量**绝对项」之间的差 ⇒ 参数一旦真的起作用，这条腿自己就红。
    """
    ctx = D.CTX_HIGH
    r1 = (D.det_at("RE", 120.0, ctx, p, unit_scale=1.0)
          / D.det_at("RE", 0.0, ctx, p, unit_scale=1.0))
    r2 = (D.det_at("RE", 120.0, ctx, p, unit_scale=1000.0)
          / D.det_at("RE", 0.0, ctx, p, unit_scale=1000.0))
    # ⭐ 字面量绝对项（10.0，与参数无关）—— 它是「本判据会不会在什么输入下都为真」的探测器
    r_lit = (D.det_at("RE", 120.0, ctx, p, unit_scale=1.0, abs_add=10.0)
             / D.det_at("RE", 0.0, ctx, p, unit_scale=1.0, abs_add=10.0))
    delta = abs(r1 - r_lit)
    chk = [
        ("ratio_scale1", r1, 1.055, 1.057, 1.056, "REPRO"),
        ("ratio_scale1000", r2, 1.055, 1.057, 1.056, "REPRO"),
        ("bitwise_identical", 1.0 if r1 == r2 else 0.0, 1.0, 1.0, "= 1 (逐位相同)", "REPRO"),
        # ⭐ 探测腿：`p.abs_add_units` **真的**在通路上时，它与字面量绝对项**不同** ⇒ delta > 0。
        #   喂 `{"abs_add_units": 10.0}` ⇒ 两者相等 ⇒ delta = 0 ⇒ 本条红（那条坏输入确实生效过）。
        ("abs_term_sensitivity_delta", delta, 1e-6, 1e9,
         "> 0 ⇒ 判据**真的**在量不变性，而不是恒真", "REPRO"),
    ]
    det = ("⭐ 前三条腿断言不变性；**第四条**是**探测器**：它要求「给决定因子加一个绝对项之后，"
           "比值**确实**变了」—— 没有它，前三条在一个**恒真**的实现上也全绿"
           "（准则 06/10：一个在什么输入下都为真的检查，等于没有检查）。"
           "实测 delta = %.6f（r1=%.6f, r_literal=%.6f）。"
           "⚠ 第三条（逐位相同）是**真的逐位**（`==`），⛔ 不是 `abs(a-b) < 1e-9`。"
           % (delta, r1, r_lit))
    return _res("D10", "单位不变性（相对退化是无量纲的；含**探测器**腿）",
                "结构断言（本包）", "REPRO", chk, det)


# ---------------------------------------------------------------- D11
_MARATHON = os.path.normpath(os.path.join(_HERE, "..", ".."))
_A3_SRC_DEFAULT = os.path.join(_MARATHON, "sim", "model.py")
_A2_SRC = os.path.join(_MARATHON, "a2_ontology.py")


def _a3_source(p) -> Optional[str]:
    """读 A3 源（**只读**）。`a3_src_path` 非空时改读那一份（⇒ 可以让本事实提前变红）。"""
    path = p.a3_src_path or _A3_SRC_DEFAULT
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None                       # ⇒ 该腿记 nan（SKIP），⛔ 不假装通过


def _a2_sets():
    """⭐ **当场**从 a2_ontology 读符号表（⛔ 不采信手抄的常数）。读不到 ⇒ None。"""
    if _MARATHON not in sys.path:
        sys.path.insert(0, _MARATHON)
    try:
        import a2_ontology as _A2      # noqa: PLC0415
    except Exception:                  # noqa: BLE001
        return None
    return (set(q.sym for q in _A2.ALL_Q), set(_A2.SIM_IMPLEMENTED),
            len(_A2.ALL_Q), len(_A2.SIM_IMPLEMENTED))


def d11_a3_gap(p) -> FactResult:
    """⭐ **缺口事实**：A2 声明了 DURA，A3 **零**实现（A3 侧是**当场实测**，⛔ 不是手抄常数）。"""
    nan = float("nan")
    src = _a3_source(p)
    a2 = _a2_sets()
    tok = float(len(re.findall(r"\bDURA\b", src))) if src is not None else nan
    sub = float(len(re.findall(r"dura", src, re.I))) if src is not None else nan
    in_a2 = (1.0 if "DURA" in a2[0] else 0.0) if a2 else nan
    dur_sim = (1.0 if "DURA" in a2[1] else 0.0) if a2 else nan
    n_a2 = float(a2[2]) if a2 else nan
    n_sim = float(a2[3]) if a2 else nan
    dm_a2 = (1.0 if int(p.pub["a2_all_q"]) == n_a2 else 0.0) if a2 else nan
    dm_dura = (1.0 if (1.0 if "DURA" in a2[0] else 0.0) == float(p.pub["a2_dura_count"])
               else 0.0) if a2 else nan
    dm_sim = (1.0 if int(p.pub["a2_sim_implemented"]) == n_sim else 0.0) if a2 else nan
    dm_a3 = (1.0 if float(p.pub["a3_dura_count"]) == tok else 0.0) if src is not None else nan
    unwired = (1.0 if (a2 and src is not None and "DURA" in a2[0] and tok == 0.0)
               else (nan if (a2 is None or src is None) else 0.0))
    chk = [
        ("DURA_in_A2", in_a2, 1.0, 1.0, "= 1（a2_ontology.ALL_Q 逐字含 `DURA`）", "REPRO"),
        ("DURA_in_A2_SIM_IMPLEMENTED", dur_sim, 0.0, 0.0,
         "= 0 ⇒ A2 **自己**说它没实现", "REPRO"),
        ("DURA_token_in_A3", tok, 0.0, 0.0,
         r"= 0（sim/model.py 的 `\bDURA\b` **词元**命中）", "REPRO"),
        # ⭐ 量具分离：**错的量具**在同一个文件上会假阳性 ⇒ 把它记成一个数，⛔ 不是一句提醒
        ("A3_substring_dura_hits", sub, 1.0, 1e9,
         "≥ 1 ⇒ ⚠ 忽略大小写的**子串** `dura` 是**错的量具**：它命中的是英文单词 "
         "'duration'（`:96`/`:435` 的注释）⇒ 拿它当量具会误判「A3 里有 2 处耐久性」", "LIMIT"),
        ("A2_ALL_Q_measured", n_a2, 100.0, 130.0, "= 112（本轮**当场** len(ALL_Q)）", "REPRO"),
        ("A2_SIM_IMPLEMENTED_measured", n_sim, 10.0, 20.0,
         "= 13（本轮**当场** len(SIM_IMPLEMENTED)）", "REPRO"),
        # ⭐ 手抄常数**不许**免检：声明值必须等于当场实测值（否则说明 A2/A3 漂了而我抄的是旧数）
        ("declared_equals_measured_A2_ALL_Q", dm_a2, 1.0, 1.0,
         "= 1 ⇒ PUB['a2_all_q'] 与当场实测一致", "CONFORM"),
        ("declared_equals_measured_A2_DURA", dm_dura, 1.0, 1.0,
         "= 1 ⇒ PUB['a2_dura_count'] 与当场实测一致", "CONFORM"),
        ("declared_equals_measured_A2_SIM", dm_sim, 1.0, 1.0,
         "= 1 ⇒ PUB['a2_sim_implemented'] 与当场实测一致", "CONFORM"),
        ("declared_equals_measured_A3_DURA", dm_a3, 1.0, 1.0,
         "= 1 ⇒ PUB['a3_dura_count'] 与当场实测一致", "CONFORM"),
        ("DURA_declared_but_unwired", unwired, 1.0, 1.0,
         "= 1 ⇒ **声明了但没落地**", "LIMIT"),
    ]
    det = ("当场实测（⛔ 不是手抄）：A2 的 ALL_Q 有 %d 个符号、其中 `DURA` 在（%s），"
           "A2 的 SIM_IMPLEMENTED 有 %d 个、**不含** DURA；`sim/model.py` 的 `\\bDURA\\b` "
           "词元命中 %s 次。⚠⚠ **量具警告**：把量具换成「忽略大小写的子串 `dura`」，同一个"
           "文件会命中 %s 次 —— 而那 %s 次**全部**是英文单词 'duration'（`:96` 与 `:435` 的"
           "注释）⇒ 用子串就会得出「A3 里有 2 处耐久性」的**假阳性**。⇒ ⭐ **本包是 DURA 的"
           "第一份实现，且它**不**接在 A3 的比赛时间方程上**。"
           "⚠ 声明值（PUB 里的 a2_dura_count / a2_all_q / a2_sim_implemented / a3_dura_count）"
           "与当场实测的对拍见上面**四条** `declared_equals_measured_*` 腿；"
           "⚠ 把 `a3_src_path` 指向任何**逐字含 `DURA`** 的源文件（例如 `a2_ontology.py`）"
           "⇒ `DURA_token_in_A3` 会红 —— 那就是本条 `self_retires_when` 的**可执行**版本。"
           "要并入 A2 的符号清单见 README §9。"
           % (int(n_a2) if n_a2 == n_a2 else -1, D.PUB_SRC["a2_dura_count"].split("；")[0],
              int(n_sim) if n_sim == n_sim else -1,
              ("%d" % int(tok)) if tok == tok else "nan",
              ("%d" % int(sub)) if sub == sub else "nan",
              ("%d" % int(sub)) if sub == sub else "nan"))
    return _res("D11", "缺口：DURA 在 A2 已声明、在 A3 **零实现**",
                "本轮**当场实测**：import a2_ontology + 读 sim/model.py", "LIMIT", chk, det,
                self_retires_when="A3 的 sim/model.py 出现 `DURA` 词元（DURA 进入 SIM_IMPLEMENTED）"
                                  "⇒ `DURA_token_in_A3` / `DURA_declared_but_unwired` 会红；"
                                  "⭐ 这条现在**可执行**：喂 `{\"a3_src_path\": \"<含 DURA 的源>\"}` 当场红。")


FACTS: List[Callable[[D.DurabilityParams], FactResult]] = [
    d1_re_trajectory, d2_shape_linear_vs_curved, d3_london_cohort_cross_leg,
    d4_fitness_channel, d5_longrun_channel_sign, d6_sex_is_per_leg,
    d7_kappa_spread, d8_measurability, d9_cohort_band, d10_unit_invariance,
    d11_a3_gap,
]

FACT_ID: Dict[str, Callable[[D.DurabilityParams], FactResult]] = {
    "D%d" % (i + 1): fn for i, fn in enumerate(FACTS)
}


# ======================================================================
# 2. 具名坏输入 / 无关扰动
# ======================================================================
# ⭐ 每条事实都**必须**有 ≥1 个具名坏输入 —— 否则它是一条"从未被证明会红"的断言。
# ⚠ `apply_override` 对未知键**抛 KeyError**：一个被静默忽略的喂靶键
#   会让事实**假绿**（本仓纪律：喂靶面必须打空就报错）。
BAD_INPUTS: Dict[str, List[Dict[str, Any]]] = {
    "D1": [
        {"name": "衰减率整体放大 20%", "params": {"rho_scale": 1.2}},
        {"name": "参考时长从 90 改成 60 min（口径漂移）", "params": {"t_ref_min": 60.0}},
        {"name": "给决定因子加绝对项（破坏单位不变性）",
         "params": {"unit_scale": 1000.0, "abs_add_units": 10.0}},
        {"name": "拐点从 0 抬到 45 min（前 45 min 假装无衰减）", "params": {"t0_min": 45.0}},
        {"name": "逐腿覆盖 RE 的衰减率 4.2 → 20", "params": {"leg_override": {"RE": {"rho_pct": 20.0}}}},
    ],
    "D2": [
        {"name": "形状指数整体乘 2（把 RE 从线性拧成加速）", "params": {"gamma_scale": 2.0}},
        {"name": "曲线模式改 linear（把 V̇O2peak 的加速抹平）", "params": {"curve_mode": "linear"}},
        {"name": "结构护栏压到 5%（两条腿都被削平 ⇒ 加速比塌成 1）",
         "params": {"dec_cap_pct": 5.0}},
    ],
    "D3": [
        {"name": "把体能参照点从 63.1 抬到 70（错认队列）", "params": {"kappa_ref_vo2": 70.0}},
        {"name": "把 κ 的体能指数关掉（体能不再影响韧性）", "params": {"kappa_vo2_exp": 1.0}},
    ],
    "D4": [
        {"name": "体能指数置 1（丢掉整条体能通道）", "params": {"kappa_vo2_exp": 1.0}},
        {"name": "体能指数放大到 12（过度敏感）", "params": {"kappa_vo2_exp": 12.0}},
    ],
    "D5": [
        {"name": "把周最长跑通道关掉（只剩体能通道）", "params": {"kappa_lr_exp": 0.0}},
        {"name": "把周最长跑通道反向（越练越脆）", "params": {"kappa_lr_exp": -2.077540300220704}},
    ],
    "D6": [
        {"name": "把 κ 折叠成跨腿共享的单一标量", "params": {"kappa_single_leg": True}},
        {"name": "性别系数改成 1.0（男女一样韧）", "params": {"kappa_sex_tt": 1.0}},
    ],
    "D7": [
        {"name": "κ 的下限压到 1e-9（允许「几乎不退化」的个体）",
         "params": {"kappa_spread_min": 1e-9}},
        {"name": "个体跨度缩到 1×（没有个体差异）",
         "params": {"kappa_spread_min": 1.0, "kappa_spread_max": 1.0}},
        {"name": "把 κ 的独立方向数改成 1（假装只有一个方向）",
         "params": {"n_kappa_directions": 1}},
    ],
    "D8": [
        {"name": "把 V̇O2peak 的 TE 压到 1.0%（假装它很可测）",
         "params": {"te_override_pct": {"VO2peak": 1.0}}},
        {"name": "把 RE 的 TE 放大到 20%（假装 RE 不可测）",
         "params": {"te_override_pct": {"RE": 20.0}}},
        {"name": "把 sLT 的 ICC 抬到 0.90（假装它也能分辨个体）",
         "params": {"icc_override": {"sLT": 0.90}}},
    ],
    "D9": [
        {"name": "把队列最低值抬到个体下限之上（抹掉那处不一致）",
         "params": {"pub": dict(D.PUB, london_re_90=5.0)}},
        {"name": "个体上限抬高到 20.0%（队列带假装更窄）",
         "params": {"kappa_spread_max": 4.761905}},
        {"name": "周最长跑参照点从 100 改到 200 min（κlr 的锚点不是自由的）",
         "params": {"kappa_ref_lr": 200.0}},
        {"name": "把声明队列数改成 5（说的和编的不是一回事）",
         "params": {"n_studies_re_band": 5}},
    ],
    "D10": [
        {"name": "把绝对项**真的**接到参数上（10 个单位的常数项）⇒ 不变性被破坏",
         "params": {"abs_add_units": 10.0}},
    ],
    "D11": [
        {"name": "伪造 A2 里没有 DURA（a2_dura_count=0）⇒ 声明值与当场实测不符",
         "params": {"pub": dict(D.PUB, a2_dura_count=0.0)}},
        {"name": "伪造 A3 已经接上了耐久性（a3_dura_count=1）⇒ 声明值与当场实测不符",
         "params": {"pub": dict(D.PUB, a3_dura_count=1.0)}},
        {"name": "伪造 A2 符号总数（a2_all_q=99）⇒ 声明值与当场实测不符",
         "params": {"pub": dict(D.PUB, a2_all_q=99.0)}},
        {"name": "伪造 A2 已实现数（a2_sim_implemented=20）⇒ 声明值与当场实测不符",
         "params": {"pub": dict(D.PUB, a2_sim_implemented=20.0)}},
        # ⭐⭐ `self_retires_when` 的**可执行**版本：把被测对象换成一个**逐字含 `DURA` 词元**
        #    的源文件（A2 自己就是）⇒ 「A3 零实现」这个缺口当场消失，两条腿必须红。
        {"name": "把被测的 A3 源换成 a2_ontology.py（逐字含 `DURA` 词元）⇒ 缺口当场消失",
         "params": {"a3_src_path": _A2_SRC}},
    ],
}

# ⭐ 无关扰动：**该事实必须保持绿**，但扰动必须**真的动过别的量**（witness）。
#    ⛔ 只喂坏输入会把「自检全绿」做成「杀光真样本」的假象（见 README §7）。
NOOP_INPUTS: Dict[str, Dict[str, Any]] = {
    "D1": {"name": "改性别系数（D1 不读 sex 通道）", "params": {"kappa_sex_tt": 0.05}},
    "D2": {"name": "改 V̇O2max 参照点（D2 只读形状）", "params": {"kappa_ref_vo2": 61.0}},
    "D3": {"name": "改 TE 覆盖（D3 不读测量学）", "params": {"te_override_pct": {"RE": 9.0}}},
    "D4": {"name": "改周最长跑参照（D4 只读体能通道）", "params": {"kappa_ref_lr": 80.0}},
    "D5": {"name": "改性别系数（D5 只读 long-run + fitness）", "params": {"kappa_sex_tt": 0.05}},
    "D6": {"name": "改周最长跑参照（D6 只读 sex 通道）", "params": {"kappa_ref_lr": 80.0}},
    "D7": {"name": "改 TE 覆盖（D7 只读 κ 跨度与 CP 腿）", "params": {"te_override_pct": {"RE": 9.0}}},
    "D8": {"name": "改 κ 跨度端点（D8 只读测量学）",
           "params": {"kappa_spread_min": 0.2, "kappa_spread_max": 2.0}},
    "D9": {"name": "改 TE 覆盖（D9 不读测量学）", "params": {"te_override_pct": {"sLT": 2.0}}},
    "D10": {"name": "改 κ 的**个体跨度**（D10 只比同一条腿在两个单位下的比值）",
            "params": {"kappa_spread_min": 1.5}},
    "D11": {"name": "改衰减率（D11 只读 A2/A3 缺口计数）", "params": {"rho_scale": 1.5}},
}

# ⭐ 尺度/单位类扰动：作用在**无量纲**结论上时必须纹丝不动（0 条腿变）
SCALE_INPUTS: List[Dict[str, Any]] = [
    {"name": "单位 x1000", "params": {"unit_scale": 1000.0}},
    {"name": "单位 x0.001", "params": {"unit_scale": 0.001}},
]


# ======================================================================
# 3. 覆盖检查：两条**计数闸**
# ======================================================================
def coverage_gaps() -> Dict[str, Any]:
    """① 每条 fact 有 ≥1 个具名坏输入 · ② DurabilityParams 每个旋钮都被动过 ·
    ③ 每条输入的键都真实存在 · ④ **事实自己声明的 id 与登记表的键一致**
    （⛔ 静默忽略的键会让「保持绿」变恒真；⛔ 位置推出的 id 会在增删事实时静默错位）。"""
    # ⚠ 这里**不许**再用 `["D%d" % (i+1) for i in range(len(FACTS))]` —— 那是**按位置**推 id：
    #   一边加/删/重排一条事实，所有 id 就整体错位，而每个 fact 在 `_res("D7", ...)` 里
    #   **各自**声明过自己的 id ⇒ 两个定义会在没人察觉时分歧（本仓「按位置取列」的同族）。
    ids = list(FACT_ID)
    params = D.DurabilityParams()
    id_mismatch = []
    for k, fn in FACT_ID.items():
        try:
            got = fn(params).id
        except Exception as exc:                              # noqa: BLE001
            got = "<raises %r>" % (exc,)
        if got != k:
            id_mismatch.append("%s -> %s" % (k, got))
    no_bad = [i for i in ids if not BAD_INPUTS.get(i)]
    knob_fields = [f for f in D.DurabilityParams.__dataclass_fields__ if f != "base"]
    touched = set()
    for lst in BAD_INPUTS.values():
        for ov in lst:
            for k in ov.get("params", {}):
                touched.add(k)
    unknown_keys: List[str] = []
    valid = set(knob_fields)
    for src in (BAD_INPUTS, NOOP_INPUTS):
        items = src.values() if isinstance(src, dict) else src
        for ov in items:
            if isinstance(ov, list):          # BAD_INPUTS 的值是**列表**
                ov = {"params": {k: v for o in ov for k, v in o.get("params", {}).items()}}
            if isinstance(ov, dict) and "params" in ov:
                ov = ov["params"]
            for k in (ov or {}):
                if k not in valid:
                    unknown_keys.append(k)
    # ⚠ 这里**不许**再有 `and k != "pub"` 之类的白名单 —— 一个被白名单挡住的旋钮
    #   永远进不了 uncovered，而闸看起来仍然在工作（准则 13 的同族）。
    uncovered = [k for k in knob_fields if k not in touched]
    pub_touched = "pub" in touched
    return dict(ids=ids, no_bad=no_bad, knob_fields=knob_fields,
                touched=sorted(touched), uncovered=uncovered,
                unknown_keys=sorted(set(unknown_keys)), pub_touched=pub_touched,
                id_mismatch=id_mismatch)


# ======================================================================
# 4. 注入
# ======================================================================
def apply_override(base: D.DurabilityParams, override: Dict[str, Any]) -> D.DurabilityParams:
    """⛔ 未知键**抛 KeyError** —— 一个被静默忽略的喂靶键会让事实**假绿**。"""
    import dataclasses
    valid = set(D.DurabilityParams.__dataclass_fields__)
    bad = [k for k in override if k not in valid]
    if bad:
        raise KeyError("apply_override: 未知键 %r（有效键：%s）" % (bad, sorted(valid)))
    return dataclasses.replace(base, **override)


def run_one(idx: str, p: D.DurabilityParams) -> FactResult:
    fn = FACT_ID.get(idx)
    if fn is None:
        return FactResult(idx, "<no such fact>", "-", "-", "SKIP", {}, {}, {},
                          "no such fact id")
    try:
        return fn(p)
    except Exception as exc:                                  # noqa: BLE001
        return FactResult(idx, fn.__name__, "-", "-", "ERROR", {}, {}, {},
                          "uncaught: %r" % (exc,))


def _run_all(p: D.DurabilityParams) -> Dict[str, FactResult]:
    return {i: run_one(i, p) for i in FACT_ID}


# ======================================================================
# 5. 双向负控（字段级）
# ======================================================================
@dataclass
class FactControl:
    id: str
    bad_input_count: int = 0
    reddened_count: int = 0
    fail_count: int = 0
    legs_total: int = 0
    legs_reddened: int = 0
    legs_reddened_false: int = 0
    noop_count: int = 0
    noop_green_count: int = 0
    legs_scale_total: int = 0
    legs_scale_immune: int = 0
    reddened: bool = False
    noop_ok: bool = False
    perturbation_real: bool = False
    witness: str = ""
    note: str = ""

    @property
    def ok(self) -> bool:
        return self.reddened and self.noop_ok and self.perturbation_real

    @property
    def legs_identified(self) -> str:
        return "%d/%d red, %d false" % (self.legs_reddened, self.legs_total,
                                        self.legs_reddened_false)


def control_audit(base: Optional[D.DurabilityParams] = None) -> List[FactControl]:
    """对每条事实：
      ① 喂**具名坏输入** ⇒ 必须变红（status ∈ RED），并记**腿粒度**的红数；
      ② 喂**无关扰动**   ⇒ 必须**逐位不变**（sim 字典相等），
         且该扰动必须**真的动过至少一条别的事实**（witness）—— 否则「保持绿」是空喂的恒真。
    """
    base = base or D.DurabilityParams()
    ref = _run_all(base)
    out: List[FactControl] = []
    for fid in sorted(FACT_ID, key=lambda x: int(x[1:])):
        c = FactControl(id=fid, legs_total=ref[fid].n_legs)
        for ov in BAD_INPUTS.get(fid, []):
            c.bad_input_count += 1
            try:
                r = run_one(fid, apply_override(base, ov["params"]))
            except Exception as exc:                          # noqa: BLE001
                c.fail_count += 1
                continue
            if r.status in RED_STATUSES:
                c.reddened_count += 1
                if r.status == "FAIL":
                    c.fail_count += 1
            c.legs_reddened = max(c.legs_reddened, len(legs_out_of_band(r)))
        c.reddened = c.reddened_count > 0
        # ---- ② 无关扰动 ----
        nv = NOOP_INPUTS.get(fid)
        if nv:
            c.noop_count = 1
            try:
                p2 = apply_override(base, nv["params"])
            except KeyError as exc:
                c.note = "no-op 键名打空：%r" % (exc,)
                out.append(c)
                continue
            r2 = run_one(fid, p2)
            same = (r2.sim == ref[fid].sim and r2.status == ref[fid].status)
            if same:
                c.noop_green_count = 1
            # 误红：无关扰动下**出带**的腿（应为 0）
            c.legs_reddened_false = len(legs_out_of_band(r2)) if not same else 0
            # witness：这次扰动**真的动过**哪些别的量？
            moved = []
            all2 = _run_all(p2)
            for other in FACT_ID:
                if other == fid:
                    continue
                if all2[other].sim != ref[other].sim or all2[other].status != ref[other].status:
                    moved.append(other)
            c.witness = ("%s: %s" % (nv["name"], ",".join(sorted(moved)) if moved else ""))
            c.perturbation_real = bool(moved)
        c.noop_ok = c.noop_count > 0 and c.noop_green_count == c.noop_count
        # ---- ③ 尺度类扰动（只对有 unit_scale 语义的腿有意义）----
        for ov in SCALE_INPUTS:
            r3 = run_one(fid, apply_override(base, ov["params"]))
            c.legs_scale_total += ref[fid].n_legs
            c.legs_scale_immune += sum(
                1 for k in ref[fid].sim
                if ref[fid].sim[k] == r3.sim.get(k))
        out.append(c)
    return out


# ======================================================================
# 6. 触发**构造层**错误（status=ERROR）的输入 —— 与 FAIL 分开记账
# ======================================================================
def construction_errors() -> List[Tuple[str, str]]:
    """返回 [(描述, 异常)]：这些输入必须在**构造层**就炸（status=ERROR），
    ⛔ 而 ERROR **不算**「证明了断言会红」（见 README §7 类③）。"""
    out = []
    try:
        D.DurabilityParams(t_ref_min=30.0, t0_min=30.0)
        D.shape(45.0, D.DurabilityParams(t_ref_min=30.0, t0_min=30.0), 1.0)
        out.append(("t_ref == t0 ⇒ shape 应当抛 ValueError", "NO RAISE"))
    except ValueError as exc:
        out.append(("t_ref == t0 ⇒ shape 抛 ValueError", repr(exc)))
    except Exception as exc:                                  # noqa: BLE001
        out.append(("t_ref == t0", "unexpected %r" % (exc,)))
    # ⚠ 这条**刻意不放进 BAD_INPUTS**：`kappa_spread_min = 0` 会在构造层炸出
    #   ZeroDivisionError ⇒ status=ERROR。⚠ ERROR **不算**「证明了断言会红」
    #   —— 它只证明「这个输入没法用」。所以 D7 的坏输入改用 1e-9（能走到断言层），
    #   而把 0.0 这个**看起来更有力**的输入记在这里（准则 08：判不了就写判不了）。
    try:
        p = D.DurabilityParams(kappa_spread_min=0.0)
        D.kappa_span(p)
        out.append(("kappa_spread_min == 0 ⇒ kappa_span 应当抛 ZeroDivisionError", "NO RAISE"))
    except ZeroDivisionError as exc:
        out.append(("kappa_spread_min == 0 ⇒ 构造层 ZeroDivisionError（⇒ ⛔ 当坏输入无效）",
                    repr(exc)))
    return out
