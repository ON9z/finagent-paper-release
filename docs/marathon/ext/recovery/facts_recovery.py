"""
facts_recovery.py -- 恢复/营养/保养面的**可证伪断言**。

每条 fact 是 `check(rp: RecParams) -> FactResult`，形如
    assert_fact(name, source, simulated, published, tolerance)

状态语义（与 A3 的 `sim/facts.py` 逐字一致）
    PASS  : |sim - published| 在容差内（数值一律**双向**夹逼）
    FAIL  : 超出容差
    SKIP  : 已知前提不满足（⛔ 绝不静默变成 PASS）
    ERROR : 依赖不可用 / 抛异常（⛔ 绝不静默变成 PASS）
SKIP 与 ERROR 都会让整轮非绿。见 run_recovery.py。

出处分级（比 A3 多一级 LIMIT —— 见下）
    REPRO  : 本模型输出与**独立**发表的定量关系吻合（无拟合参数）
    CONFORM: 模型遵守一条发表参数/阈值（⛔ 不等于"复现"）
    CALIB  : 发表值只是**标定锚**（已披露 ⇒ 该条不承重）
    PRED   : 本模型作出的**可测预测**（⛔ 没有文献值，⛔ 不许伪装成文献值）
    LIMIT  : ⭐ 本模型的一条**已量化的限制** —— 断言的是"限制确实存在、且幅度是这么多"。
             ⚠ LIMIT 类 fact 是**自退役**的：一旦有人补上缺失的机制，它**会变红**，
               而它的 detail 里逐字写着"变红时应当把它改写成 REPRO"。这是设计，不是故障。
               （`self_retires_when` 字段逐条记下那个条件。）
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import model_recovery as R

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
    # ---- ③ 每条事实必须过的**双向负控**（⛔ 只红不算自证：恒红的事实同样没有区分力）----
    bad_input_count: int = 0      # 喂了几条"应当变红"的输入
    reddened_count: int = 0       # 其中**真的**变红（非 PASS）的条数
    fail_count: int = 0           # 其中**强红**（status=FAIL，⛔ 不是构造层 ERROR）的条数
    noop_count: int = 0           # 喂了几条"应当保持绿"的无关扰动
    noop_green_count: int = 0     # 其中真的保持 PASS 的条数
    reddened: bool = True         # ⭐ 喂不红 ⇒ **必须写 False**（⛔ 不许写成 PASS）
    noop_ok: bool = True
    perturbation_real: bool = True  # 那条 no-op **确实动过某个量**（⛔ 否则 == 喂了空，恒真）
    witness: str = ""             # 被那条 no-op 真的改变了的**别的** fact（扰动是真的的物证）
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
# 发表值常数（⛔ 这些**不是**模型输入 —— 它们是**期望**，故不许出现在 RecParams 里，
#   否则"喂靶"就会去扰动期望、变成假红。喂靶只许扰动**模型输入**。见 apply_override。）
# ======================================================================
PUB_JAP2024 = "J Appl Physiol 2024 doi:10.1152/japplphysiol.00521.2023"
PUB_JAP2024_SRC = (PUB_JAP2024 + " (逐字: 'males were modeled to deplete glycogen in "
                   "84 +- 7 minutes, females in 71 +- 5 minutes' ; "
                   "'bioavailability needed ... 93 +- 26 and 108 +- 22 g*h-1')")
PUB_DEP_M, PUB_DEP_M_TOL = 84.0, 7.0
PUB_DEP_F, PUB_DEP_F_TOL = 71.0, 5.0
PUB_INT_M, PUB_INT_M_TOL = 93.0, 26.0
PUB_INT_F, PUB_INT_F_TOL = 108.0, 22.0
PUB_BOSQUET_WK, PUB_BOSQUET_TOL_D = 14.0, 3.5
PUB_BOSQUET_SRC = ("Bosquet 2007 MSSE doi:10.1249/mss.0b013e31806010e0 (逐字: 'The optimal "
                   "strategy ... is a tapering intervention of 2-wk duration (overall effect = "
                   "0.59 +/- 0.33, P < 0.001), where the training volume is exponentially "
                   "decreased by 41-60%')")
PUB_CRAVEN = ("Craven 2022 Sports Med doi:10.1007/s40279-022-01706-y (逐字: control = 'normal "
              "sleep, > 6 h in any 24 h period' ; intervention = 'sleep loss, <= 6 h sleep in "
              "any 24 h period' ; mean dP = -7.56%, 95% CI -11.9 to -3.13)")
PUB_MILEWSKI = ("Milewski 2014 J Pediatr Orthop doi:10.1097/bpo.0000000000000151 (逐字: "
                "'Athletes who slept on average <8 hours per night were 1.7 times (95% "
                "confidence interval, 1.0-3.0; P=0.04) more likely to have had an injury')")
PUB_VANDONGEN = ("Van Dongen 2003 SLEEP 26(2):117-126 doi:10.1093/sleep/26.2.117 (逐字: "
                 "'restriction of sleep periods to 4 h or 6 h per night over 14 consecutive "
                 "days resulted in significant cumulative, dose-dependent deficits')")
PUB_MAH = ("Mah 2011 SLEEP doi:10.5665/sleep.1132 (逐字: 'Total objective nightly sleep time "
           "increased during sleep extension compared to baseline by 110.9 +/- 79.7 min "
           "(P < 0.001). Subjects demonstrated a faster timed sprint following sleep extension "
           "(16.2 +/- 0.61 sec at baseline vs. 15.5 +/- 0.54 sec)')")
PUB_ROBERTS = ("Roberts 2015 J Physiol doi:10.1113/JP270570 (逐字: 'Isokinetic work (19%), "
               "type II muscle fibre cross-sectional area (17%) and the number of myonuclei per "
               "fibre (26%) increased in the ACT group ... Strength and muscle mass increased "
               "more in the ACT group than in the CWI group (P < 0.05)')")
PUB_ACSM = ("ACSM Position Stand 2007 MSSE doi:10.1249/mss.0b013e31802ca597 (逐字: 'prevent "
            "excessive (>2% body weight loss from water deficit) dehydration ... to avert "
            "compromised performance')")
PUB_A2 = "docs/marathon/A2-ontology-units.md §3.5 (CHO_ox_rate 行)"

CWI_BAND = (19.0, 26.0)          # Roberts 2015 的三个人体测值 19 / 17 / 26 %
CWI_TOL_PCT = 3.0


# ======================================================================
# R1 -- 糖原耗竭时间（男）            REPRO
# ======================================================================
def r1_cho_depletion_male(rp: R.RecParams) -> FactResult:
    sid, name = "R1", "cho_depletion_time_male"
    tier, src = "REPRO", PUB_JAP2024_SRC
    try:
        g = rp.base.glycogen_store_g                      # A3 自己的常数 450 g
        ox = rp.ox_male_g_per_min                         # 发表的氧化率（模型输入）
        sim = R.cho_depletion_minutes(g, ox)              # 落到 A3 的 t = G/ox
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    gap = abs(sim - PUB_DEP_M)
    s = (f"t=G/ox=({g} g)/({ox} g/min)={sim:.2f} min ; published={PUB_DEP_M:.0f}+-{PUB_DEP_M_TOL:.0f} "
         f"min ; gap={gap:.2f} min")
    if gap <= PUB_DEP_M_TOL:
        return _ok(sid, name, src, tier, f"{sim:.2f}min", f"{PUB_DEP_M:.0f}+-{PUB_DEP_M_TOL:.0f}min",
                   f"+/-{PUB_DEP_M_TOL:.0f}min",
                   s + "  ⚠ 读数：本式实为「A3 的糖原常数 450 g 是否与发表(率,耗竭)对隐含的"
                       "428.4 g 相容」—— 两两独立，⛔ 不是同义反复。")
    return _bad(sid, name, src, tier, f"{sim:.2f}min", f"{PUB_DEP_M:.0f}", f"+/-{PUB_DEP_M_TOL:.0f}", s)


# ======================================================================
# R2 -- 赛中所需外源碳水（男, sub-2h）  REPRO
# ======================================================================
def r2_cho_intake_male_sub2h(rp: R.RecParams) -> FactResult:
    sid, name = "R2", "cho_intake_needed_male_sub2h"
    tier, src = "REPRO", PUB_JAP2024_SRC
    try:
        sim = R.cho_intake_needed_g_per_h(rp.base.glycogen_store_g, rp.ox_male_g_per_min,
                                          rp.cho_dur_min)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    gap = abs(sim - PUB_INT_M)
    s = (f"deficit=(ox*T-G)/T=({rp.ox_male_g_per_min}*{rp.cho_dur_min:.0f}-"
         f"{rp.base.glycogen_store_g})/{rp.cho_dur_min:.0f}min={sim:.2f} g/h ; "
         f"published={PUB_INT_M:.0f}+-{PUB_INT_M_TOL:.0f} g/h ; gap={gap:.2f}")
    if gap <= PUB_INT_M_TOL:
        return _ok(sid, name, src, tier, f"{sim:.2f}g/h", f"{PUB_INT_M:.0f}+-{PUB_INT_M_TOL:.0f}g/h",
                   f"+/-{PUB_INT_M_TOL:.0f}g/h",
                   s + "  ⚠ 已披露假设：摄入 1:1 顶替内源（absorb_frac=1.0），"
                       "即**不建模**外源氧化上限 —— 这正是 A2 把 CHO_ox_rate 标成 g·h⁻¹ 时漏掉的那个量。")
    return _bad(sid, name, src, tier, f"{sim:.2f}g/h", f"{PUB_INT_M:.0f}", f"+/-{PUB_INT_M_TOL:.0f}", s)


# ======================================================================
# R3 -- A3 没有性别维度 ⇒ 女臂落在容差外        LIMIT（自退役）
# ======================================================================
def r3_cho_sex_dimension_absent(rp: R.RecParams) -> FactResult:
    sid, name = "R3", "cho_sex_dimension_absent_in_A3"
    tier, src = "LIMIT", PUB_JAP2024_SRC
    retires = ("A3 的 Params 增加一个性别/体成分维度、或本文件改按性别喂 store_g 时，"
               "本 fact 应变红 ⇒ 届时改写成 REPRO。")
    try:
        g = rp.base.glycogen_store_g
        dep_f = R.cho_depletion_minutes(g, rp.ox_female_g_per_min)
        int_f = R.cho_intake_needed_g_per_h(g, rp.ox_female_g_per_min, rp.cho_dur_min)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    gap_dep = abs(dep_f - PUB_DEP_F)
    gap_int = abs(int_f - PUB_INT_F)
    # 断言「限制存在」：两条女臂都必须**显著**超容差（> 2x tol）
    present = gap_dep > 2 * PUB_DEP_F_TOL and gap_int > 2 * PUB_INT_F_TOL
    s = (f"女臂 depletion={dep_f:.2f} min vs {PUB_DEP_F:.0f}+-{PUB_DEP_F_TOL:.0f} "
         f"(gap={gap_dep:.2f} > 2*tol={2*PUB_DEP_F_TOL:.0f}) ; "
         f"女臂 intake={int_f:.2f} g/h vs {PUB_INT_F:.0f}+-{PUB_INT_F_TOL:.0f} "
         f"(gap={gap_int:.2f} > 2*tol={2*PUB_INT_F_TOL:.0f})")
    if present:
        return _ok(sid, name, src, tier,
                   f"dep {dep_f:.1f}min / int {int_f:.1f}g/h",
                   f"dep {PUB_DEP_F:.0f}+-{PUB_DEP_F_TOL:.0f} / int {PUB_INT_F:.0f}+-{PUB_INT_F_TOL:.0f}",
                   "限制存在 (gap > 2x tol)",
                   s + "  ⚠ 根因**不是**参数拟合差：A3 的 Params 里根本没有性别/体成分字段；"
                       "发表文自己的男女隐含糖原量是 428 g vs 312 g（回算），"
                       "而模型只有单一常数。⇒ 这是**结构缺项**，不是数值误差。", retires)
    return _bad(sid, name, src, tier, f"dep {dep_f:.1f} / int {int_f:.1f}",
                f"dep {PUB_DEP_F:.0f} / int {PUB_INT_F:.0f}", "gap > 2x tol",
                s + "  ⇒ 限制似乎已被补上/或参数被改动；按 self_retires_when 处理。", retires)


# ======================================================================
# R4 -- 减量最优时长 @ tau2=7 复现 Bosquet 的 2 周      REPRO
# ======================================================================
def r4_taper_optimal_coggan_tau2(rp: R.RecParams) -> FactResult:
    sid, name = "R4", "taper_optimum_reproduces_bosquet_2wk"
    tier = "REPRO"
    src = (PUB_BOSQUET_SRC + " ; tau2=7 d 取自 Coggan PMC 的 TSB 约定（独立于 Bosquet）")
    try:
        # ⚠ 必须**读** rp.tau2_coggan，⛔ 不许写死 7.0 ——
        #   写死 ⇒ 喂靶扰动 tau2 打不中本断言 ⇒ 本 fact 假绿（2026-10-16 实伤，被 --selftest 抓住）
        t_star = R.taper_optimal_duration(rp.base.tau1, rp.tau2_coggan)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    gap = abs(t_star - PUB_BOSQUET_WK)
    s = (f"T*=离散精确解(tau1={rp.base.tau1}, tau2={rp.tau2_coggan})={t_star:.3f} d ; "
         f"published={PUB_BOSQUET_WK:.0f} d ; gap={gap:.3f} d")
    if gap <= PUB_BOSQUET_TOL_D:
        return _ok(sid, name, src, tier, f"{t_star:.2f}d", f"{PUB_BOSQUET_WK:.0f}d",
                   f"+/-{PUB_BOSQUET_TOL_D:.1f}d",
                   s + "  ⭐ 无拟合参数：tau2=7 来自 Coggan 的 PMC 约定，与 Bosquet 的元分析无关。")
    return _bad(sid, name, src, tier, f"{t_star:.2f}d", f"{PUB_BOSQUET_WK:.0f}d",
                f"+/-{PUB_BOSQUET_TOL_D:.1f}d", s)


# ======================================================================
# R5 -- A3 的 tau2=12 ⇒ 最优时长**对不上** 2 周（可判别的分支）   LIMIT（自退役）
# ======================================================================
def r5_taper_optimal_a3_tau2(rp: R.RecParams) -> FactResult:
    sid, name = "R5", "taper_optimum_a3_tau2_misses_bosquet"
    tier, src = "LIMIT", PUB_BOSQUET_SRC
    retires = ("A3 把 tau2 从 12 d 改到 ~7 d（即 P1.5 的 tau2 归一裁定落地）时，本 fact 变红。")
    try:
        t12 = R.taper_optimal_duration(rp.base.tau1, rp.base.tau2)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    gap = abs(t12 - PUB_BOSQUET_WK)
    s = (f"A3 tau2={rp.base.tau2} ⇒ T*={t12:.3f} d vs published {PUB_BOSQUET_WK:.0f} d ; "
         f"gap={gap:.3f} d > tol {PUB_BOSQUET_TOL_D:.1f} d")
    if gap > PUB_BOSQUET_TOL_D:
        return _ok(sid, name, src, tier, f"{t12:.2f}d", f"{PUB_BOSQUET_WK:.0f}d",
                   f"超容差 {gap:.2f}d",
                   s + "  ⭐ 与 R4 构成**可判别的一对**：同一公式、只换 tau2，一支进容差一支不进。"
                       "⇒ 这是喂给 P1.5（tau2 口径归一）的一条独立证据，⛔ 不是本文件的结论。", retires)
    return _bad(sid, name, src, tier, f"{t12:.2f}d", f"{PUB_BOSQUET_WK:.0f}d",
                f"+/-{PUB_BOSQUET_TOL_D:.1f}d",
                s + "  ⇒ A3 的 tau2 似乎已被改动；按 self_retires_when 处理。", retires)


# ======================================================================
# R6 -- ⭐ 同一个控制量、两个通道、两个**不同**阈值        PRED（旗舰）
# ======================================================================
def r6_sleep_two_thresholds(rp: R.RecParams) -> FactResult:
    sid, name = "R6", "sleep_differentiated_thresholds_6h_vs_8h"
    tier = "PRED"
    src = (f"阈值一手出处：表现通道 <- {PUB_CRAVEN} ; 损伤通道 <- {PUB_MILEWSKI}。"
           "⚠ '两通道阈值不同' 这一**组合**命题 ⛔ 无任何一文直接给过 ⇒ 它是本模型的预测。")
    try:
        e6 = R.sleep_channel_effects(6.0, rp, rp.drs())
        e8 = R.sleep_channel_effects(8.0, rp, rp.drs())
        e4 = R.sleep_channel_effects(4.0, rp, rp.drs())
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    # 断言（三条都须成立）：
    #  (a) t_sleep=6.0 ⇒ 表现通道**恰好** 0（在它的阈值上）
    #  (b) t_sleep=6.0 ⇒ 损伤通道 > 0（8 h 才是它的阈值）
    #  (c) t_sleep=8.0 ⇒ 两通道都恰好 0（参考零线）
    #  (d) t_sleep=4.0 ⇒ 两通道都 > 0 且损伤通道 > 表现通道
    a = abs(e6["perf_channel_e"]) <= 1e-15
    b = e6["inj_channel_e"] > 0.0
    c = abs(e8["perf_channel_e"]) <= 1e-15 and abs(e8["inj_channel_e"]) <= 1e-15
    d = e4["perf_channel_e"] > 0 and e4["inj_channel_e"] > e4["perf_channel_e"]
    s = (f"t=6.0h: perf_e={e6['perf_channel_e']:.6f} (==0:{a}) inj_e={e6['inj_channel_e']:.4f} "
         f"(>0:{b}) ; t=8.0h: perf={e8['perf_channel_e']:.6f} inj={e8['inj_channel_e']:.6f} "
         f"(both 0:{c}) ; t=4.0h: perf={e4['perf_channel_e']:.4f} "
         f"inj={e4['inj_channel_e']:.4f} (inj>perf:{d})")
    if a and b and c and d:
        return _ok(sid, name, src, tier,
                   f"e_perf@6h=0, e_inj@6h={e6['inj_channel_e']:.4f}", "阈值 6h / 8h",
                   "恰好 0 / 严格 >0",
                   s + "  ⭐ **可测预测**：把 t_sleep 从 6.0 h 提到 8.0 h，"
                       "模型给出的**表现**通道收益**恰好为 0**（6 h 已达该通道阈值），"
                       "而**损伤**通道收益 > 0（8 h 才是它的阈值）。"
                       "⇒ 直接判据：「7 h 睡眠比 6 h 更能防伤，但不更能提成绩」。")
    return _bad(sid, name, src, tier,
                f"perf@6h={e6['perf_channel_e']:.6f}, inj@6h={e6['inj_channel_e']:.6f}",
                "perf 阈值 6h / inj 阈值 8h", "恰好 0 / 严格 >0", s)


# ======================================================================
# R7 -- 硬阈值在 6 h 处**给不出** Van Dongen 的 6 h 臂缺陷     LIMIT
# ======================================================================
def r7_hard_threshold_vs_vandongen(rp: R.RecParams) -> FactResult:
    sid, name = "R7", "hard_threshold_cannot_reproduce_vandongen_6h_arm"
    tier = "LIMIT"
    src = f"{PUB_VANDONGEN} ; 阈值口径 <- {PUB_CRAVEN}"
    retires = ("核从「硬阈值」改成「阈值以下也渐变」时（即 e(d) 在 d<d_min 上非零），本 fact 变红。")
    try:
        loads = M.synthetic_history()[:14]                # Van Dongen 用 14 连续天
        drs = rp.drs()
        atl = {}
        for t_sleep in (4.0, 6.0, 8.0):
            eff = R.sleep_channel_effects(t_sleep, rp, drs)
            tr = R.op_tau_atl(loads, eff["deficit_h"], drs["sleep_perf"], rp.base)
            atl[t_sleep] = sum(tr.atl)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    d_4_8 = atl[4.0] - atl[8.0]
    d_6_8 = atl[6.0] - atl[8.0]
    # 断言「限制存在」：模型把 6 h 与 8 h 判成**逐位相同**（差恰好 0），
    #   而 Van Dongen 逐字说 4 h **或** 6 h 都产生累积缺陷 ⇒ 模型在 6 h 处与文献相反。
    limitation = abs(d_6_8) <= 1e-12 and d_4_8 > 1e-9
    s = (f"14 d 累积 ATL : 4h={atl[4.0]:.4f} 6h={atl[6.0]:.4f} 8h={atl[8.0]:.4f} ; "
         f"Δ(4h,8h)={d_4_8:.4f} (>0:{d_4_8 > 1e-9}) ; Δ(6h,8h)={d_6_8:.2e} (==0:{limitation})")
    if limitation:
        return _ok(sid, name, src, tier, f"ATL 4/6/8h = {atl[4.0]:.2f}/{atl[6.0]:.2f}/{atl[8.0]:.2f}",
                   "4h 与 6h **都**产生缺陷", "限制存在 (Δ(6h,8h)==0)",
                   s + "  ⚠ 这是**硬阈值**与**剂量-响应**的正面冲突：Craven 的切点是 6 h，"
                       "硬阈值把 6.0 h 判成零效应，而 Van Dongen 的 6 h 臂**有**缺陷。"
                       "⇒ 「最小有效剂量」（硬阈值）这条语言在 6 h 附近**判不了**；"
                       "要同时装下两者，e(d) 必须在 d<d_min 上也有非零梯度。", retires)
    return _bad(sid, name, src, tier, f"Δ(6h,8h)={d_6_8:.3e}", "应 == 0",
                "限制存在 (Δ(6h,8h)==0)",
                s + "  ⇒ 硬阈值限制似乎已被改掉（核变成渐变了）；按 self_retires_when 处理。", retires)


# ======================================================================
# R8 -- 核是**单侧**的，被 Mah 2011 证伪          LIMIT
# ======================================================================
def r8_sleep_kernel_is_onesided(rp: R.RecParams) -> FactResult:
    sid, name = "R8", "sleep_kernel_is_onesided__falsified_by_Mah2011"
    tier = "LIMIT"
    src = f"{PUB_MAH} ; 核 <- {PUB_CRAVEN} / {PUB_MILEWSKI}（两者都只给**亏欠**侧）"
    retires = ("把 rp.sleep_ext_gain 设成 > 0（即核改成双侧）时，本 fact 变红。")
    try:
        e9 = R.sleep_channel_effects(9.0, rp, rp.drs())
        e12 = R.sleep_channel_effects(12.0, rp, rp.drs())
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    # Mah：平均睡眠 +110.9 min（≈+1.85 h/night）后冲刺变快 ⇒ 延伸侧**必须有**效应
    onesided = (abs(e9["perf_channel_e"]) <= 1e-15 and abs(e12["perf_channel_e"]) <= 1e-15
                and abs(e9["inj_channel_e"]) <= 1e-15 and abs(e12["inj_channel_e"]) <= 1e-15)
    s = (f"sleep_ext_gain={rp.sleep_ext_gain} ; 延伸臂效应: t=9h "
         f"perf={e9['perf_channel_e']:.2e} inj={e9['inj_channel_e']:.2e} ; t=12h "
         f"perf={e12['perf_channel_e']:.2e} inj={e12['inj_channel_e']:.2e} ; "
         f"全为 0:{onesided}")
    if onesided:
        return _ok(sid, name, src, tier,
                   "延伸臂效应恒为 0 (对 t_sleep=9h,12h)",
                   "Mah: 睡眠 +110.9 min ⇒ 冲刺 16.2→15.5 s (P<0.001)",
                   "限制存在 (延伸侧恒 0)",
                   s + "  ⚠⚠ 本核是**单侧**的（准则 18：只照见过的失败造守卫 = **单向守卫**）"
                       "—— 两个一手源（Craven / Milewski）都只切**亏欠**侧，"
                       "我就把核造成了下界型，于是它对**延伸侧全盲**。Mah 2011 是那条反面证据。"
                       "⇒ 本文件⛔ 不因此改参数（那会引入一个无出处的常数），只**记账**。", retires)
    return _bad(sid, name, src, tier, f"ext_gain={rp.sleep_ext_gain}", "应恒为 0",
                "限制存在 (延伸侧恒 0)",
                s + "  ⇒ 核已被改成双侧；按 self_retires_when 处理（那一步需要一条延伸侧的出处）。",
                retires)


# ======================================================================
# R9 -- 单位审计：发表标签 g·h⁻¹ 与它自己的耗竭时间**差 60 倍**   REPRO(一致性)
# ======================================================================
def r9_cho_label_unit_audit(rp: R.RecParams) -> FactResult:
    sid, name = "R9", "cho_ox_rate_label_g_per_h_is_self_inconsistent"
    tier = "REPRO"
    src = (f"{PUB_JAP2024_SRC} ; 同一个错标也出现在 {PUB_A2}（CHO_ox_rate: 'g·h⁻¹', "
           "男 5.1±0.5 / 女 4.4±0.5）—— ⚠ 仓内文档与一手摘要**逐字同错**。")
    try:
        rate = rp.ox_male_g_per_min
        per_min_total = rate * PUB_DEP_M                     # 按 g·min⁻¹ 读 → 耗掉多少 g
        per_hour_total = rate * (PUB_DEP_M / 60.0)           # 按 g·h⁻¹  读 → 耗掉多少 g
        if rp.label_read_as_per_min:                         # 入口条件探针
            per_min_total, per_hour_total = per_hour_total, per_min_total
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    need = rp.base.glycogen_store_g
    ratio = per_min_total / per_hour_total if per_hour_total else float("inf")
    # 断言：按 g·min⁻¹ 读出的总量必须**生理学上成立**（与 A3 的 450 g 同量级），
    #       而按 g·h⁻¹ 读出的总量必须**小一个数量级以上**（即不可能）。
    ok = (300.0 <= per_min_total <= 600.0) and ratio > 10.0 and per_hour_total < 0.1 * need
    s = (f"以 {PUB_DEP_M:.0f} min 耗竭计：按 g/min 读 ⇒ {per_min_total:.1f} g（应 ~450 g）；"
         f"按 g/h 读 ⇒ {per_hour_total:.2f} g（要 {need:.0f} g）; 比值={ratio:.1f}x")
    if ok:
        return _ok(sid, name, src, tier,
                   f"g/min 读法需 {per_min_total:.1f} g", f"标签写作 g·h⁻¹；实需 {need:.0f} g",
                   f"比值 > 10x (实测 {ratio:.0f}x)",
                   s + "  ⇒ **标签必为 g·min⁻¹**：按 g·h⁻¹ 读，一位 sub-2h 马拉松选手全程只需"
                       "7.14 g 碳水，这**自相矛盾**。⭐ 同一错标已抄进 A2 §3.5 ⇒ 消费侧若按"
                       "g·h⁻¹ 取数会把碳水**低估 60 倍**。")
    return _bad(sid, name, src, tier, f"{per_min_total:.1f}g vs {per_hour_total:.2f}g",
                f"{need:.0f}g", f"比值 > 10x", s + "  ⇒ 审计入口条件被翻转/参数被改动。")


# ======================================================================
# R10 -- 冷疗钝化适应（**符号**）        REPRO(序)
# ======================================================================
def r10_cwi_blunts_adaptation_sign(rp: R.RecParams) -> FactResult:
    sid, name = "R10", "cwi_blunts_adaptation_sign"
    tier, src = "REPRO", PUB_ROBERTS
    try:
        loads = M.synthetic_history()
        drs = rp.drs()
        base = R.op_gain_ctl(loads, 0.0, drs["cwi_gain"], rp.base)
        cwi = R.op_gain_ctl(loads, 15.0, drs["cwi_gain"], rp.base)
        mono = all(b <= a + 1e-12 for a, b in zip(base.ctl, cwi.ctl))
        strict = cwi.ctl[-1] < base.ctl[-1] - 1e-9
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"CTL_end 对照={base.ctl[-1]:.3f} -> CWI={cwi.ctl[-1]:.3f} ; "
         f"kappa={cwi.theta['kappa']:.3f} ; 逐点不增:{mono} ; 末端严格更低:{strict}")
    if mono and strict:
        return _ok(sid, name, src, tier, f"CTL_end {base.ctl[-1]:.2f}->{cwi.ctl[-1]:.2f}",
                   "ACT 组增幅 > CWI 组 (P<0.05)", "序关系（方向）",
                   s + "  ⭐ 只断言**方向**：Roberts 的一手结果是序（ACT 增益更大，P<0.05），"
                       "本模型给出同一方向。幅度是 R11 的事，且那条已披露为 CALIB。")
    return _bad(sid, name, src, tier, f"mono={mono} strict={strict}", "单调且末端更低", "序关系", s)


# ======================================================================
# R11 -- 冷疗钝化的**幅度**（已披露为标定锚）    CALIB
# ======================================================================
def r11_cwi_magnitude_band(rp: R.RecParams) -> FactResult:
    sid, name = "R11", "cwi_magnitude_band__CALIB"
    tier, src = "CALIB", PUB_ROBERTS
    try:
        loads = M.synthetic_history()
        drs = rp.drs()
        base = R.op_gain_ctl(loads, 0.0, drs["cwi_gain"], rp.base)
        cwi = R.op_gain_ctl(loads, 15.0, drs["cwi_gain"], rp.base)
        pct = 100.0 * (base.ctl[-1] - cwi.ctl[-1]) / base.ctl[-1]
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    lo, hi = CWI_BAND
    inside = lo - CWI_TOL_PCT <= pct <= hi + CWI_TOL_PCT
    s = (f"模型 CTL 降幅={pct:.2f}% ; 发表三测值={lo:.0f}/{17:.0f}/{hi:.0f}% ; "
         f"带={lo}±{CWI_TOL_PCT:.0f} ~ {hi}+{CWI_TOL_PCT:.0f}%")
    if inside:
        return _ok(sid, name, src, tier, f"{pct:.1f}%", f"{lo:.0f}-{hi:.0f}%",
                   f"+/-{CWI_TOL_PCT:.0f}%",
                   s + "  ⛔ **本条不承重**：`cwi_gain.e_max=0.25` 是我照 Roberts 的 "
                       "19/17/26% 取的标定锚 ⇒ 「25% 落在 [19,26]」**部分是同义反复**。"
                       "承重的是 R10（方向），⛔ 不是本条。")
    return _bad(sid, name, src, tier, f"{pct:.1f}%", f"{lo:.0f}-{hi:.0f}%",
                f"+/-{CWI_TOL_PCT:.0f}%", s)


# ======================================================================
# R12 -- 水合阈值（遵守发表阈值）        CONFORM
# ======================================================================
def r12_hydration_threshold(rp: R.RecParams) -> FactResult:
    sid, name = "R12", "hydration_threshold_2pct_body_mass"
    tier, src = "CONFORM", PUB_ACSM
    try:
        dr = rp.drs()["hyd_perf"]
        below, at, just_above = dr.e(1.99), dr.e(2.00), dr.e(2.01)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = abs(below) <= 1e-15 and abs(at) <= 1e-15 and just_above > 0.0
    s = (f"e(1.99%)={below:.2e} e(2.00%)={at:.2e} e(2.01%)={just_above:.2e} ; "
         f"d_min={dr.d_min}% (thr_prov={dr.thr_prov})")
    if ok:
        return _ok(sid, name, src, tier, "e(1.99%)=e(2.00%)=0", ">2% body-mass loss", "阈值恰好 2%",
                   s + "  ⚠ CONFORM ⛔ **不是** REPRO：阈值 2% 是**直接取自** ACSM 的，"
                       "故本条只证「模型遵守了它」，不证「模型算出了它」。"
                       "且 ACSM 只给阈值、**不给斜率** ⇒ 本模型的斜率是 PRED。")
    return _bad(sid, name, src, tier, f"e(1.99%)={below:.2e}", "0", "阈值恰好 2%", s)


# ======================================================================
# R13 -- 出处分离是**结构性**的（模型值 vs 文献值分开放）   CONFORM
# ======================================================================
def r13_provenance_separation_is_structural(rp: R.RecParams) -> FactResult:
    sid, name = "R13", "provenance_tags_present_and_both_kinds_exist"
    tier = "CONFORM"
    src = ("交付判据：「模型预测 vs 文献值必须分开标」—— 本条把它变成**字段级**断言，"
           "从而可被喂靶（准则：复核产出必须是字段，不是散文）")
    try:
        drs = rp.drs()
        tags = {k: (dr.thr_prov, dr.sat_prov) for k, dr in drs.items() if k != "taper_len"}
        bad_tags = {k: t for k, t in tags.items()
                    if t[0] not in ("LIT", "PRED") or t[1] not in ("LIT", "PRED")}
        n_lit = sum(1 for t in tags.values() if "LIT" in t)
        n_pred = sum(1 for t in tags.values() if "PRED" in t)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (not bad_tags) and n_lit >= 1 and n_pred >= 1
    s = (f"{len(tags)} 条剂量-响应全部带 LIT/PRED 标签:{not bad_tags} ; "
         f"含 LIT 的={n_lit} 含 PRED 的={n_pred} ; 非法标签={bad_tags}")
    if ok:
        return _ok(sid, name, src, tier, f"{len(tags)} 条带标签", "LIT 与 PRED 各自 >=1",
                   "字段级（可喂靶）",
                   s + "  ⇒ 两条通路**在数据结构上**分开：`_prov=LIT` 的走文献值路线，"
                       "`_prov=PRED` 的走模型预测路线，README 的表由本字段自动分栏。")
    return _bad(sid, name, src, tier, str(bad_tags), "无非法标签且两类均 >=1", "字段级（可喂靶）", s)


# ======================================================================
# R14 -- 量的最优是**角点**，给不出 41-60% 内点最优   LIMIT（自退役）
# ======================================================================
def r14_volume_optimum_is_corner(rp: R.RecParams) -> FactResult:
    sid, name = "R14", "volume_optimum_is_a_corner_not_41_60pct"
    tier, src = "LIMIT", PUB_BOSQUET_SRC
    retires = ("给线性冲量-响应模型加上一条**非线性**（rp.volume_curvature > 0）时，本 fact 变红。")
    try:
        T = int(round(R.taper_optimal_duration_exact(
            rp.base.tau1, rp.base.tau2, rp.taper_block_weeks * 7, rp.taper_f_vol)))
        f_star, interior, curve = R.taper_volume_optimum(
            100.0, rp.taper_block_weeks, T, rp.base,
            fs=[i / 100.0 for i in range(0, 101, 5)], curvature=rp.volume_curvature)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    corner = (not interior) and f_star == 0.0
    s = (f"f*={f_star:.2f} interior={interior} ; perf(f=0)={curve[0.0]:.2f} "
         f"perf(f=0.5)={curve[0.5]:.2f} perf(f=1)={curve[1.0]:.2f} ; "
         f"curvature={rp.volume_curvature}")
    if corner:
        return _ok(sid, name, src, tier, f"f*={f_star:.2f} (角点)", "41-60% (内点)",
                   "模型给不出内点",
                   s + "  ⚠ 这是**结构**结论不是实验发现：perf(f) 对 f 仿射 ⇒ ∂perf/∂f ∝ (B-A) < 0 "
                       "与 f 无关 ⇒ 最优必在边界，且方向是**把量砍到 0**。"
                       "⇒ 文献的 41-60% 内点最优**在本模型里不可表达**；"
                       "要表达它必须加非线性（A4 的 L1 已证：线性动力学 + 凸代价 ⇒ 只能 bang-bang）。", retires)
    return _bad(sid, name, src, tier, f"f*={f_star:.2f} interior={interior}",
                "41-60% (内点)", "模型给不出内点",
                s + "  ⇒ 模型已获得非线性；按 self_retires_when 处理。", retires)


# ======================================================================
# R15 -- 冷疗的**另一个算子**：疲劳通量臂 Ω_R      PRED
# ⚠ 冷疗在 A4/本文件里是**双算子**：Ω_R 压 ATL、Ω_G 钝化适应。R10/R11 只证了后者。
#   本条补前者 —— 否则 `cwi_R_max_au` 就是一个**零消费者的旋钮**（准则：零消费者=死代码）。
# ======================================================================
def r15_cwi_recovery_flux_arm(rp: R.RecParams) -> FactResult:
    sid, name = "R15", "cwi_recovery_flux_arm__PRED"
    tier = "PRED"
    src = ("Roberts 2015 J Physiol doi:10.1113/JP270570 只给**适应侧**的效应量；"
           "CWI 的**疲劳通量侧**本轮**未取得**一手效应量（通道状态见 README §出处）——"
           "⚠ 据此**只**能说「本轮未取得」，⛔ **不许**写成「文献里没有」。"
           "⇒ 本条是**模型预测**（d_min=5 min / d_sat=15 min / R_max 均为 PRED），⛔ 不是文献值。")
    try:
        loads = M.synthetic_history()
        drs = rp.drs()
        base = R.op_R_atl(loads, 0.0, drs["cwi_atl"], rp.base, R_max=rp.cwi_R_max_au)
        cwi = R.op_R_atl(loads, 15.0, drs["cwi_atl"], rp.base, R_max=rp.cwi_R_max_au)
        mono = all(b <= a + 1e-12 for a, b in zip(base.atl, cwi.atl))
        strict = cwi.atl[-1] < base.atl[-1] - 1e-9
        floored = min(cwi.atl) >= -1e-12
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"R_max={rp.cwi_R_max_au} AU/day ; ATL_end {base.atl[-1]:.4f} -> {cwi.atl[-1]:.4f} ; "
         f"逐点不增:{mono} 末端严格更低:{strict} 下界 0 未被击穿:{floored}")
    if mono and strict and floored:
        return _ok(sid, name, src, tier, f"ATL_end {base.atl[-1]:.3f}->{cwi.atl[-1]:.3f}",
                   "PRED（本轮未取得一手效应量）", "单调 + 末端严格更低 + 下界 0",
                   s + "  ⭐ 与 R10/R11 合读：**同一个干预、两个方向相反的算子** —— "
                       "Ω_R 让 ATL 降（短期恢复），Ω_G 让 CTL 增益降（长期适应被钝化）。"
                       "⇒ 直接判据：赛后立刻冰浴**当赛期**有利、**当训练期**有害。")
    return _bad(sid, name, src, tier, f"mono={mono} strict={strict} floored={floored}",
                "单调 + 末端严格更低 + 下界 0", "单调 + 末端严格更低 + 下界 0", s)


# ======================================================================
# R16 -- T* 与「块长」「削减比例」的耦合（可分离性）      PRED
# ======================================================================
def r16_taper_block_and_volume_coupling(rp: R.RecParams) -> FactResult:
    sid, name = "R16", "taper_Tstar_couples_to_block_length_and_f__PRED"
    tier = "PRED"
    src = (PUB_BOSQUET_SRC + " —— ⚠ 它给的是**联合**最优点（2 周 **且** 41-60%），"
           "⛔ 没有把两轴拆开 ⇒ 「T* 在量轴上可分离吗」是一个**本模型作出的可测预测**。")
    try:
        blk = int(rp.taper_block_weeks)
        fs = (0.20, 0.45, 0.60)
        Ts = [R.taper_optimal_duration_exact(rp.base.tau1, rp.base.tau2,
                                             block_days=blk * 7, f_vol=f) for f in fs]
        spread = max(Ts) - min(Ts)
        shift = Ts[1] - R.taper_optimal_duration(rp.base.tau1, rp.base.tau2)
        in_span = fs[0] <= rp.taper_f_vol <= fs[-1]
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = spread > 0.5 and shift > 1.0 and in_span
    s = (f"块={blk} 周 ; T*(f) over f in {fs} = {[round(x, 2) for x in Ts]} ; "
         f"spread={spread:.3f} d (>0.5) ; 有限块 vs 理想化 shift={shift:.3f} d (>1.0) ; "
         f"配置的 taper_f_vol={rp.taper_f_vol} 在已核区间内:{in_span}")
    if ok:
        return _ok(sid, name, src, tier,
                   f"spread={spread:.2f}d shift={shift:.2f}d",
                   "PRED（文献只给联合最优点）", ">0.5d / >1.0d / 配置点在校核区间内",
                   s + "  ⭐ **可测预测**：理想化块下 T* 与 f **无关**（f 被约掉），"
                       "而**有限**块下 T* 随 f 移动 ⇒ 「2 周最优」这条结论**只在块跑满稳态时**严格成立。"
                       "⚠ 并且本条把**配置点** `taper_f_vol` 本身当成被核对象 —— "
                       "它若漂到已核区间之外，本条立刻变红（一个未被核的配置点 = 一条隐性假设）。")
    return _bad(sid, name, src, tier, f"spread={spread:.2f} shift={shift:.2f} in_span={in_span}",
                ">0.5d / >1.0d / 在区间内", ">0.5d / >1.0d / 配置点在校核区间内", s)


FACTS = [
    r1_cho_depletion_male,
    r2_cho_intake_male_sub2h,
    r3_cho_sex_dimension_absent,
    r4_taper_optimal_coggan_tau2,
    r5_taper_optimal_a3_tau2,
    r6_sleep_two_thresholds,
    r7_hard_threshold_vs_vandongen,
    r8_sleep_kernel_is_onesided,
    r9_cho_label_unit_audit,
    r10_cwi_blunts_adaptation_sign,
    r11_cwi_magnitude_band,
    r12_hydration_threshold,
    r13_provenance_separation_is_structural,
    r14_volume_optimum_is_corner,
    r15_cwi_recovery_flux_arm,
    r16_taper_block_and_volume_coupling,
]

FACT_ID = {fn(R.RecParams()).id: fn for fn in FACTS}

# ⭐ 事实条数的**下界**（= 本包实测条数）。⛔ 不加下界的计数闸塌到 1 也全绿 ——
#   而上面那行 `16/16` 里的 16 是 `len(FACTS)`（**相对量**）：某条 fact 若因
#   `FACTS` 被**条件性静默移除**（= 从列表里拿掉，而不抛异常），就会打成 `15/15 PASS`
#   仍然全绿。⇒ 故条数本身必须是一条**会红的断言**。
#   ⚠ 边界（⛔ 别当大缺陷）：构造失败会**抛** ⇒ 走 rc=2（"没跑"），本下界只覆盖
#   「条件性静默移除」这一种；条数若**向上**漂（新增 fact），本闸不报（设计如此：
#   它是**下界**，⛔ 不是"必须恰好等于 16"）。
#   形状照 `docs/marathon/ext/medicine/run_medicine.py:50` 的 FACTS_FLOOR。
FACTS_FLOOR = 16


# ======================================================================
# 喂靶：每条 fact 的**具名坏输入**（准则 10）
#   ⚠ 只许扰动**模型输入**，⛔ 不许扰动**期望值**（PUB_* 常数是期望，改了就是假红）。
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    "R1":  [{"ox_male_g_per_min": 8.0}, {"ox_male_g_per_min": 3.0},
            {"glycogen_store_g": 900.0}],
    "R2":  [{"cho_dur_min": 84.0}, {"ox_male_g_per_min": 3.0}, {"cho_dur_min": 240.0}],
    "R3":  [{"ox_female_g_per_min": 6.2}, {"glycogen_store_g": 312.0}],
    "R4":  [{"tau2_coggan": 20.0}, {"tau2_coggan": 3.0}, {"tau1": 5.0}],
    "R5":  [{"tau2": 7.0}, {"tau2": 6.0}],
    "R6":  [{"drs_override": {"sleep_perf": {"d_min": 0.0}}},
            {"drs_override": {"sleep_inj": {"d_min": 2.0}}},
            {"sleep_ref_h": 10.0}],
    "R7":  [{"drs_override": {"sleep_perf": {"d_min": 0.0}}}],
    "R8":  [{"sleep_ext_gain": 0.30, "sleep_ext_tau": 10.0}],
    "R9":  [{"label_read_as_per_min": True}],
    # ⚠ 下面第 ①② 条的 d_min≥d_sat / e_max=0 **违反 DoseResponse 自己的不变量** ⇒
    #   它们红在**构造层**（status=ERROR），⛔ 不是红在被断言的命题上。
    #   ⭐ 故必须补第 ③ 条：**结构合法**、但让"末端严格更低"这条**恰好不成立**的输入
    #   （d_min=15 ⇒ 剂量 15 min 落在阈值之下 ⇒ e=0 ⇒ kappa=1 ⇒ 与对照逐位相同）。
    #   判据：一条只靠 ERROR 变红的 fact，它的**断言本身**从未被证明会红。
    "R10": [{"drs_override": {"cwi_gain": {"d_min": 999.0}}},
            {"drs_override": {"cwi_gain": {"e_max": 0.0}}},
            {"drs_override": {"cwi_gain": {"d_min": 15.0, "d_sat": 20.0}}}],
    "R11": [{"drs_override": {"cwi_gain": {"e_max": 0.60}}},
            {"drs_override": {"cwi_gain": {"d_min": 999.0}}}],
    "R12": [{"drs_override": {"hyd_perf": {"d_min": 0.0}}},
            {"drs_override": {"hyd_perf": {"d_min": 4.0}}}],
    "R13": [{"drs_override": {"sleep_perf": {"thr_prov": "GUESS"}}}],
    "R14": [{"volume_curvature": 0.5}],
    "R15": [{"cwi_R_max_au": 0.0},
            {"drs_override": {"cwi_atl": {"d_min": 999.0}}}],
    "R16": [{"taper_block_weeks": 60}, {"taper_f_vol": 0.9}],
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)


def apply_override(base: R.RecParams, override: Dict) -> R.RecParams:
    """⛔ 只改**模型输入**：`M.Params` 的字段与 `RecParams` 自己的字段；⛔ 不动期望常数。

    未知键**抛异常**（⛔ 不静默忽略 —— 一个被忽略的喂靶键会让该 fact 假绿）。
    """
    bd = {f: getattr(base.base, f) for f in base.base.__dataclass_fields__}
    rd = {f: getattr(base, f) for f in base.__dataclass_fields__ if f != "base"}
    for k, v in override.items():
        if k in bd:
            bd[k] = v
        elif k in rd:
            rd[k] = v
        else:
            raise KeyError(f"apply_override: {k!r} 既不是 M.Params 也不是 RecParams 的字段"
                           f" —— ⛔ 喂靶键不许被静默忽略")
    return R.RecParams(base=M.Params(**bd), **rd)


# ======================================================================
# ③ NOOP_INPUTS —— 每条事实的**无关扰动**（应当**保持绿**）
# ----------------------------------------------------------------------
# ⚠ 为什么必须**非平凡**：若 no-op 写成 `{}`（空覆盖），它对该事实**恒等**
#   ⇒ 「保持绿」是**恒真**的，什么都没证到（这正是 A5R 那条 `build(L=0)==treat` 的病）。
#   ⇒ 本表的每一条都**必须真的动过某个量**：见 `control_audit` 的 `perturbation_real`
#     —— 它会拿这条扰动去跑**全部**事实，要求**至少一条别的**事实的 `sim` 变了。
#       ⭐「无关」= 对**本事实**无关，⛔ 不是对**模型**无关。
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "R1":  [{"sleep_ext_gain": 0.30}],        # 睡眠旋钮 vs 碳水耗竭
    "R2":  [{"tau2": 7.0}],                   # 疲劳时间常数 vs 赛时碳水需求
    "R3":  [{"tau1": 60.0}],                  # 适应时间常数 vs 性别维度缺口
    "R4":  [{"cho_dur_min": 240.0}],          # 赛时长短 vs 减量最优时长
    "R5":  [{"tau2_coggan": 5.0}],            # Coggan 口径 vs A3 口径（⭐ 反向隔离 R4/R5）
    "R6":  [{"cho_dur_min": 90.0}],           # 碳水时长 vs 睡眠双阈值
    "R7":  [{"cho_dur_min": 240.0}],          # 碳水时长 vs 硬阈值缺陷
    "R8":  [{"cwi_R_max_au": 1.0}],           # 冷疗通量 vs 睡眠核单侧性
    "R9":  [{"tau1": 60.0}],                  # 适应时间常数 vs 单位审计
    "R10": [{"cho_dur_min": 240.0}],          # 碳水时长 vs 冷疗钝化方向
    "R11": [{"sleep_ref_h": 9.0}],            # 睡眠参考 vs 冷疗钝化幅度
    "R12": [{"volume_curvature": 0.5}],       # 减量曲率 vs 水合阈值
    "R13": [{"ox_male_g_per_min": 3.5}],      # 氧化率 vs 出处标签结构
    "R14": [{"ox_male_g_per_min": 3.0}],      # 氧化率 vs 减量量-最优
    "R15": [{"tau2_coggan": 5.0}],            # Coggan 口径 vs 冷疗通量臂
    "R16": [{"ox_male_g_per_min": 3.0}],      # 氧化率 vs T*-块长耦合
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")      # 与 run_recovery.RED 同一把尺子


@dataclass
class FactControl:
    """一条事实的双向负控记录（⭐ 落成**字段**，⛔ 不只在散文里说）。"""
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
        # ⭐ 三个条件**同时**成立才算这条事实被自证：
        #     能红（且至少一条是**强红** FAIL，⛔ 不是只靠构造层 ERROR）
        #     无关扰动下能绿
        #     那条扰动**确实动过某个量**（⛔ 不是空喂 ⇒ 「能绿」不是恒真）
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(rp: R.RecParams) -> Dict[str, FactResult]:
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


def _safe_run(fid: str, rp: R.RecParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(rp)
    except Exception as exc:                              # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(rp: Optional[R.RecParams] = None) -> List[FactControl]:
    """⭐ 逐条事实跑**双向**负控。返回记录，⛔ 不改任何模型行为。

    方向 1（坏输入 ⇒ 必须红）：每条事实的 `BAD_INPUTS`
    方向 2（无关扰动 ⇒ 必须绿）：每条事实的 `NOOP_INPUTS`
    ⭐ 附加物证（perturbation_real）：把 no-op 扰动拿到**全部**事实下跑一遍，
      要求 ≥1 条**别的**事实的 `sim` 变了 ⇒ 证「保持绿」不是**空喂**换来的恒真。
    """
    rp = rp or R.RecParams()
    base = _run_all(rp)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(rp).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, apply_override(R.RecParams(), ov)).status for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, apply_override(R.RecParams(), ov))
            if r_np.status == "PASS":
                n_green += 1
            # —— 这条扰动**真的动过什么**吗？（拿它跑全部事实，看谁变了）
            cur = _run_all(apply_override(R.RecParams(), ov))
            changed = [k for k in base
                       if k in cur and cur[k].sim != base[k].sim]
            if changed:
                witnesses.append(",".join(sorted(changed)))
        reddened = (n_red >= 1 and n_fail >= 1)
        note = ""
        if n_red >= 1 and n_fail == 0:
            note = ("⛔ reddened=False：只靠构造层 ERROR 变红（喂靶**未走到断言**）"
                    "⇒ ⛔ 不许写成 PASS")
        if not bads:
            note = (note + " ; " if note else "") + "⛔ 无坏输入 = 从未被证明会红"
        if not noops:
            note = (note + " ; " if note else "") + "⛔ 无无关扰动 = 「能红」可能是恒红"
        recs.append(FactControl(
            id=fid, bad_input_count=len(bads), reddened_count=n_red, fail_count=n_fail,
            noop_count=len(noops), noop_green_count=n_green,
            reddened=reddened,
            noop_ok=(len(noops) >= 1 and n_green == len(noops)),
            perturbation_real=bool(witnesses),
            witness=";".join(witnesses), note=note))
    return recs
